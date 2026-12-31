"""As configurações: ler, conferir e salvar."""
import json
from helpers import key_shape
from shared import ai_memory
from shared import google_limits
import os
import re
import secrets
import threading
import urllib.request
from datetime import datetime

from integrations import crawl4ai
from integrations import echo_devices
from integrations import house_speakers
from ai import answer_care, central
from services import arrival_rules
from services import alarm_clock
from integrations import mcp_client
from ai import model_list
from ai import openrouter
from services import coding_queue
from services import rounds
from services import last_one_out
from services import outside_keys
from services import page_reading
from ai import house_voice
from integrations import whatsapp
from ai import home_ai, mcp_server, memory, providers, screen_chat
import context
from data import backup, store
from integrations import alexa_devices, browser_bridge, sensors
from services import from_phone, home_alerts, notices, public_door, round_steps, telegram_inbox
from services import number_options, quiet_hours
from services.number_options import COPIES, NUMBERS
from shared import house_numbers
import settings
from board import catalog
from board import settings as board_settings
from board import now
from board import nasa
from board import photos
import contextlib

# ---------------------------------------------------------------- configuração
READER_FIELDS = ("reader_on", "reader_engine", "crawl4ai_place", "crawl4ai_url", "crawl4ai_key")  # o que muda a rota da página no central.json


def _due_dates_of(c):
    """O prazo do aviso de cada ronda, {id da ronda: dias} (0: sem aviso). O da Ronda da casa, sem escolha, é o
    ronda_dias de antes (30 de início); as outras começam sem aviso."""
    days = lambda n: isinstance(n, int) and not isinstance(n, bool) and 0 <= n <= 365
    p = {str(k): v for k, v in c["ronda_prazos"].items() if days(v) and re.fullmatch(r"[a-z0-9_]{1,20}", str(k))} if isinstance(c.get("ronda_prazos"), dict) else {}
    if "casa" not in p:
        p["casa"] = c["ronda_dias"] if days(c.get("ronda_dias")) else 30
    return p


def kwh_from_gerencia():
    """O preço do kWh é o da Conta de luz do GerencIA,
    que vem no correria.json dele (0: sem o GerencIA ligado aqui ou sem o preço lá)."""
    for a in context.APPS.item_list():
        if a["app"] == "gerencia":
            return kwh_price(a.get("kwh_preco"), silenced=True)
    return 0


def kwh_price(v, silenced=False):
    """O preço do kWh em reais (de 0,01 a 10; aceita «0,95» e «R$ 0,95»); 0 é nenhum. Fora disso, ValueError."""
    if v in (None, "", 0) or isinstance(v, bool):
        return 0
    try:
        n = float(re.sub(r"[^0-9,.-]", "", v).replace(",", ".")) if isinstance(v, str) else float(v)
    except (TypeError, ValueError):
        n = -1
    if n == 0:
        return 0
    if not 0.01 <= n <= 10:
        if silenced:
            return 0
        raise ValueError("O preço do kWh fica entre R$ 0,01 e R$ 10,00 (na conta de luz: o total dividido pelos kWh).")
    return round(n, 4)


def _who_receives(v):
    """As pessoas (person.*) guardadas de um aviso no celular, até 30."""
    return [p for p in v if isinstance(p, str) and settings.PERSON_RE.match(p)] if isinstance(v, list) else []


def _leeway_valid(v):
    return isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= alarm_clock.SLACK_MAX


def _config_of(c):
    """As configurações inteiras, a partir do que está guardado em c (de nada, as de início)."""
    out = {"numero_id": str(c.get("numero_id") or ""), "token": str(c.get("token") or ""), "segredo": str(c.get("segredo") or ""),
           "verificacao": str(c.get("verificacao") or ""), "endereco": str(c.get("endereco") or ""), "ligado": c.get("ligado") is not False,
           "mcp": c.get("mcp") is True, "sensores": c.get("sensores") is True, "tunel": c.get("tunel") is True,
           # O endereço público do conector MCP é dele (o do webhook pode ser outro, como o Duck DNS com a porta 8443 para a Meta e um domínio pelo
           # túnel da Cloudflare para as IAs); quem atualiza começa com o mesmo nos dois
           "endereco_mcp": str(c["endereco_mcp"] or "") if isinstance(c.get("endereco_mcp"), str) else str(c.get("endereco") or ""),
           # A casa do Home Assistant (o Assist) como um app, ligada de início; a Conversa da tela cheia recolhe sozinha depois de recolher minutos
           # sem uso (de 1 a COLLECT_MAX; 3 de início)
           "casa": c.get("casa") is not False, "recolher": c.get("recolher") if integer(c.get("recolher"), 1, settings.COLLECT_MAX) else 3,
           # Desligadas de início (migrate_options)
           "cheia": c.get("cheia") is True, "rondas_on": c.get("rondas_on") is True,
           # Os Quadros ligam e desligam; desligados de início (migrate_options: quem já usava, ligados)
           "quadros_on": c.get("quadros_on") is True,
           # O Procurar na casa toda, desligado de início
           "procurar_on": c.get("procurar_on") is True,
           # O que se compartilha do celular, e o bloco do MemorIA que recebe as folhas ("": o «Do celular»)
           "mandar_on": c.get("mandar_on") is True,
           "mandar_bloco": c["mandar_bloco"][:80] if isinstance(c.get("mandar_bloco"), str) else "",
           # O YouTube da Tela cheia, desligado de início; a chave grátis da YouTube Data API v3 (a busca pelo nome) só aqui, nunca na tela
           "youtube_on": c.get("youtube_on") is True,
           "telegram_on": c.get("telegram_on") is True,  # O bot da casa; o token e quem conversa ficam no telegram.json (/data, 600), fora do config e do backup
           "radio_on": c.get("radio_on") is True,  # A rádio pela internet, desligada de início; as favoritas ficam no banco
           "spotify_on": c.get("spotify_on") is True,  # O Spotify da Tela cheia; o acesso fica no spotify.json (/data, 600), fora do config e do backup
           **outside_keys.saved(c),  # As chaves dos serviços grátis de fora, só aqui; na tela, só o fim
           "tavily_on": c.get("tavily_on") is not False,  # Só vale com a chave: a pessoa desliga sem apagar
           # O Leitor de página, desligado de início: quem lê (vazio: o Chrome daqui e, sem ele, o Crawl4AI) e onde está o Crawl4AI (em casa, o endereço e a
           # senha dele; na nuvem, a chave, no outside_keys)
           "reader_on": c.get("reader_on") is True, "reader_engine": c["reader_engine"] if c.get("reader_engine") in page_reading.ENGINES else "",
           "crawl4ai_place": c["crawl4ai_place"] if c.get("crawl4ai_place") in crawl4ai.PLACES else "cloud", "crawl4ai_url": str(c.get("crawl4ai_url") or ""),
           "crawl4ai_token": str(c.get("crawl4ai_token") or "") if crawl4ai.TOKEN_RE.match(str(c.get("crawl4ai_token") or "")) else "",
           "air_on": c.get("air_on") is True,  # A qualidade do ar junto da previsão do tempo; desligada de início
           # O botão Visita da Tela cheia, desligado de início, e o dia em que alguém o tocou (vale até a meia-noite): a voz do Home Assistant
           # pergunta aos apps: desligada; ligada, só vê, e o voz_fora são os apps de fora
           "voz_on": c.get("voz_on") is True, "voz_muda": c.get("voz_muda") is True,
           "voz_fora": [a for a in house_voice.APPS if a in c["voz_fora"]] if isinstance(c.get("voz_fora"), list) else list(house_voice.OUT_START),
           "visita_on": c.get("visita_on") is True, "visita": str(c.get("visita") or ""),
           "youtube_chave": str(c.get("youtube_chave") or "") if key_shape.ANY_KEY.match(str(c.get("youtube_chave") or "")) else "",
           "youtube_limite": google_limits.own_limit(c.get("youtube_limite")),  # As buscas por dia que a pessoa pôs; None: o limite da tabela
           # O Chrome virtual dentro do CorrerIA (no amd64), desligado de início
           "chrome_on": c.get("chrome_on") is True,
           # O Gemini Notebook, desligado de início; o login e os tokens ficam no notebook.json (/data, 600), fora do config e do backup
           "notebook_on": c.get("notebook_on") is True,
           # As Listas em planilhas (a conta do Google), desligadas de início; as escolhas ficam no planilhas.json, e o login no google.json (/data,
           # 600), fora do config e do backup. As agendas do site, no agendas.json, e o login do Outlook, no microsoft.json, do mesmo jeito
           "planilhas_on": c.get("planilhas_on") is True,
           # A ordem dos Gráficos (vazia: a de sempre) e os cartões escondidos (Hoje nos apps e os da casa; o de um quadro se esconde pela chave dele
           # nos Quadros)
           "graficos_ordem": card_list(c.get("graficos_ordem")), "graficos_ocultos": card_list(c.get("graficos_ocultos")),
           # E a do Relatório, à parte (a mesma na tela e no PDF)
           "relatorio_ordem": card_list(c.get("relatorio_ordem"), REPORT_RE), "relatorio_ocultos": card_list(c.get("relatorio_ocultos"), REPORT_RE),
           # O Criar backup sozinho, um por semana, ligado de início
           "backup_auto": c.get("backup_auto") is not False,
           **{key: house_numbers.get(COPIES, c, key) for key in COPIES},
           # O aviso no sino de um app que parou, ligado de início, e o de um modelo novo no celular, desligado
           "avisa_parado": c.get("avisa_parado") is not False, "modelo_aviso": c.get("modelo_aviso") is True, "modelo_para": _who_receives(c.get("modelo_para")),
           # A correção urgente do Home Assistant, no celular de quem administra; desligado de início
           "urgente_aviso": c.get("urgente_aviso") is True, "acesso_aviso": c.get("acesso_aviso") is True,  # O acesso estranho do MCP
           "mcp_telas": c.get("mcp_telas") is True,  # As telas dentro do Claude
           "prog_ia": c["prog_ia"] if c.get("prog_ia") in coding_queue.PROGRAMS else "auto",  # A IA de início e os projetos não liberados
        "prog_fora": [x for x in c.get("prog_fora") or [] if isinstance(x, str) and re.fullmatch(r"[0-9a-f]{12}", x)][:500] if isinstance(c.get("prog_fora"), list) else [],
        "alexa_compras": c.get("alexa_compras") is True,  # As listas da Alexa iguais às dos apps
        "alexa_tarefas": c["alexa_tarefas"] if isinstance(c.get("alexa_tarefas"), str) and echo_devices.LIST_ID.fullmatch(c["alexa_tarefas"]) else "",
        "mcps": mcp_client.clean(c.get("mcps")),  # Os MCPs de fora; o endereço e o token nunca saem daqui
           # Saiu e esqueceu ligado: desligado de início; o que conta (tudo), quem recebe e o que pode ficar ligado: o Despertador de amanhã,
           # desligado de início; o Horário, quanto antes do compromisso e quem recebe
           "desp_on": c.get("desp_on") is True, "desp_para": _who_receives(c.get("desp_para")),
           "desp_hora": c["desp_hora"] if round_steps.TIME_RE.match(str(c.get("desp_hora") or "")) else "21:00",
           "desp_folga": c["desp_folga"] if _leeway_valid(c.get("desp_folga")) else alarm_clock.SLACK,
           # Chegou em casa: desligado de início; cada chegada é {id, pessoa, lugar, ate, dias, para, descansa}
           "chegada_on": c.get("chegada_on") is True, "chegadas": arrival_rules.clean(c.get("chegadas")),
           "saiu_aviso": c.get("saiu_aviso") is True, "saiu_para": _who_receives(c.get("saiu_para")),
           "saiu_conta": [t for t in last_one_out.KINDS if t in c["saiu_conta"]] if isinstance(c.get("saiu_conta"), list) else list(last_one_out.KINDS),
           "saiu_fora": [x for x in c["saiu_fora"] if isinstance(x, str) and catalog.ID_RE.match(x)][:100] if isinstance(c.get("saiu_fora"), list) else [],
           # Falar nas caixas da casa: desligado de início; em quais, o quê, com o sininho antes e o horário de silêncio
           "falar_on": c.get("falar_on") is True, "falar_sino": c.get("falar_sino") is True,
           "falar_onde": [x for x in c["falar_onde"] if isinstance(x, str) and house_speakers.ID.fullmatch(x)] if isinstance(c.get("falar_onde"), list) else [],
           "falar_que": [t for t in house_speakers.KINDS if t in c["falar_que"]] if isinstance(c.get("falar_que"), list) else list(house_speakers.BASIC),
           **({"falar_de": c["falar_de"], "falar_ate": c["falar_ate"]} if all(isinstance(c.get(k), str) and (c[k] == "" or house_speakers.HOUR.fullmatch(c[k])) for k in ("falar_de", "falar_ate"))
              else {"falar_de": house_speakers.SRC, "falar_ate": house_speakers.UNTIL}),
           # O mais novo da lista de modelos de cada um: troca sozinho; desligado de início, e só com a chave
           **{f"{q}_novo": c.get(f"{q}_novo") is True and bool(c.get(f"{q}_chave")) for q in settings.KEY_RE},
           # Do OpenRouter: mostrar também os modelos que gastam crédito, e a outra IA que responde quando o limite do dia acaba (vazio: nenhuma)
           "openrouter_pagos": c.get("openrouter_pagos") is True,
           "openrouter_reserva": other if (other := str(c.get("openrouter_reserva") or "")) in settings.WHO_ANSWERS and other != "openrouter" else "",
           # As chaves do Gemini, do Claude, do ChatGPT e do OpenRouter só aqui (na tela, só o fim), o modelo de cada um e a central dos outros apps (ligada de
           # início: «Os apps podem usar estas chaves»), com os limites de cada app
           **{f"{q}_chave": str(c.get(f"{q}_chave") or "") if rx.match(str(c.get(f"{q}_chave") or "")) else "" for q, rx in settings.KEY_RE.items()},
           # O modelo é qualquer um no formato certo (a lista vem do provedor); quem já usava continua no que tem
           **{f"{q}_modelo": c[f"{q}_modelo"] if model_list.is_valid(q, c.get(f"{q}_modelo")) else model_list.default_model(q) for q in settings.KEY_RE},
           "central_apps": c.get("central_apps") is not False, "central_limites": central.limits(c.get("central_limites")),
           # Quem responde na Conversa (a da tela e a do WhatsApp): a IA do Home Assistant (ha, de início) ou o Claude direto, com a chave daqui
           "conversa_ia": c["conversa_ia"] if c.get("conversa_ia") in settings.WHO_ANSWERS else "ha",
           "sentido": c["sentido"] if isinstance(c.get("sentido"), bool) else None,  # None = o padrão (uses_google)
           # A IA é o básico daqui (a Conversa e o WhatsApp), ligada de início; o conector MCP e a Tela cheia não dependem dela
           "ia_on": c.get("ia_on") is not False,
           # As conversas paradas há mais de tantos dias saem sozinhas (0: nunca; 30 de início)
           "capricho": c["capricho"] if c.get("capricho") in answer_care.CARES else "medio",  # quanto a IA pensa antes de responder
           # O Não avisar entre, para o CorrerIA e o CronologIA (services/quiet_hours.py)
           **({"quieto_de": c["quieto_de"], "quieto_ate": c["quieto_ate"]} if all(isinstance(c.get(k), str) and (c[k] == "" or house_speakers.HOUR.fullmatch(c[k])) for k in ("quieto_de", "quieto_ate"))
              else {"quieto_de": quiet_hours.FROM, "quieto_ate": quiet_hours.UNTIL}),
           # Os números que a casa escolhe nas Opções (services/number_options.py)
           "numeros": {k: house_numbers.get(NUMBERS, c.get("numeros") if isinstance(c.get("numeros"), dict) else {}, k) for k in NUMBERS},
           "apagar_dias": c.get("apagar_dias") if integer(c.get("apagar_dias"), 0, settings.DELETE_MAX) else 30,
           # Avisar quando um cômodo fica sem ronda há mais de tantos dias (0: nunca; 30 de início; até 365). O aviso no celular: a que
           # horas (de meia em meia hora; 09:00 de início) e quem recebe (person.*)
           "ronda_hora": c["ronda_hora"] if round_steps.TIME_RE.match(str(c.get("ronda_hora") or "")) else "09:00",
           "ronda_para": _who_receives(c.get("ronda_para")),
           # O aviso no celular tem a chave dele, desligada de início; uma casa que já tinha quem recebe fica com ele ligado
           "ronda_aviso": c["ronda_aviso"] if isinstance(c.get("ronda_aviso"), bool) else bool(c.get("ronda_para")),
           "ronda_dias": _due_dates_of(c).get("casa", 0), "ronda_prazos": _due_dates_of(c),
           # O Resumo do dia e o da semana (aos domingos) no celular, desligados de início; o horário e quem recebe
           "resumo": c.get("resumo") is True, "resumo_semana": c.get("resumo_semana") is True,
           "resumo_hora": c["resumo_hora"] if round_steps.TIME_RE.match(str(c.get("resumo_hora") or "")) else "07:30",
           "resumo_para": _who_receives(c.get("resumo_para")),
           # O Aprovar no celular, desligado de início, e Quem aprova (vazio: quem conectou a IA que pede)
           "aprovar": c.get("aprovar") is True,
           "aprovar_para": _who_receives(c.get("aprovar_para")),
           # O WhatsApp liga e desliga como o conector MCP; quem já tinha configurado continua ligado
           "whatsapp": c["whatsapp"] if isinstance(c.get("whatsapp"), bool) else None,  # None: ligado se já está configurado (wa_enabled)
           # a IA que conversa (uma entidade ai_task do Home Assistant); vazio: a padrão de lá (Configurações › Sistema › IA)
           "ia_entidade": str(c.get("ia_entidade") or "") if settings.IA_RE.match(str(c.get("ia_entidade") or "")) else "",
           # A IA que pesquisa na internet (a da conversa da tela); vazio: a mesma de conversar. E a que lê as fotos e os PDFs da Conversa; cada uma,
           # uma IA do Home Assistant, o Claude API, o Gemini API ou o ChatGPT API
           "ia_pesquisa": str(c.get("ia_pesquisa") or "") if settings.AI_CHOICE_RE.match(str(c.get("ia_pesquisa") or "")) else "",
           "ia_fotos": str(c.get("ia_fotos") or "") if settings.AI_CHOICE_RE.match(str(c.get("ia_fotos") or "")) else "",
           # A fala para texto (Integrações › Falar), a do WhatsApp e a do microfone; vazio: a automática
           "fala": str(c.get("fala") or "") if settings.STT_RE.match(str(c.get("fala") or "")) else "",
           # a cor do app, da casa toda (como nos outros apps): uma das 12 da família; a Cor do dia, ligada até desligar
           "cor": c.get("cor") if c.get("cor") in COLORS else "", "cor_dia": c.get("cor_dia") is not False,
           # O Quadro da Tela cheia (as listas de sensores que se alternam no painel)
           "quadro": board_settings.clear(c.get("quadro")),
           "pessoas": {k: whatsapp.only_digits(v) for k, v in (c.get("pessoas") or {}).items() if settings.PERSON_RE.match(str(k)) and whatsapp.only_digits(v)}}
    return out


def stored_config():
    """O que está gravado, sem criar o token que falta: para quem é chamado no meio de uma gravação (a cópia de 10 em 10 minutos)."""
    return _config_of(store.read_json(settings.CONFIG_FILE))


def load_config():
    out = stored_config()
    if len(out["verificacao"]) < 16:  # o token de verificação que a Meta manda de volta ao cadastrar o webhook
        with _VERIF_LOCK:  # dois pedidos na primeira vez não gravam dois tokens (um deles não valeria)
            v = str(store.read_json(settings.CONFIG_FILE).get("verificacao") or "")
            if len(v) < 16 and store.did_not_open(settings.CONFIG_FILE):
                v = _VERIF_PROVISIONAL  # Nada por cima do que não abriu
            elif len(v) < 16:
                v = secrets.token_urlsafe(18)
                write_config(dict(out, verificacao=v))
            out["verificacao"] = v
    return out


_VERIF_LOCK = threading.Lock()
_VERIF_PROVISIONAL = secrets.token_urlsafe(18)


def integer(v, src, until):
    """Um número inteiro (o True não é o 1) de `de` a `ate`."""
    return isinstance(v, int) and not isinstance(v, bool) and src <= v <= until


# A Ordem dos cartões dos Gráficos, para a casa toda. Os cartões: hoje (Hoje nos apps), q:<id> (um quadro) e casa:<id> (um gráfico da casa)
CARD_RE = re.compile(r"^(hoje|cotas|uso_ia|q:[A-Za-z0-9_-]{1,80}|casa:[a-z0-9_]{1,60})$")  # o hoje, as cotas, o Uso da IA, um quadro ou um gráfico da casa
# Os do Relatório: os números, as atrasadas, os gráficos (os das rondas e os da casa) e o histórico
REPORT_RE = re.compile(r"^(resumo|atrasadas|rondas|comodos|pessoas|historico|casa:[a-z0-9_]{1,60})$")
MAX_CARDS = 5000  # só contra um pedido malfeito


def card_list(v, rx=CARD_RE):
    """A lista de cartões guardada (dos Gráficos ou, com o REPORT_RE, do Relatório): só os ids que valem, sem repetir, até MAX_CARDS."""
    out = []
    for x in v if isinstance(v, list) else []:
        if isinstance(x, str) and rx.match(x) and x not in out:
            out.append(x)
    return out[:MAX_CARDS]


def wa_enabled(c):
    """O WhatsApp ligado no CorrerIA: o que a pessoa escolheu ou, sem escolha, ligado se já está configurado."""
    return c["whatsapp"] if isinstance(c.get("whatsapp"), bool) else bool(c["numero_id"] and c["token"])


COLORS = ("vermelho", "coral", "laranja", "ouro", "verde", "menta", "turquesa", "azul", "indigo", "lilas", "rosa", "grafite")


def write_config(c):
    store.write_file(settings.CONFIG_FILE, json.dumps(c, ensure_ascii=False, indent=1))
    now._now_of.clear()
    now._now_cache.update(t=0.0, v=None)  # Uma lista ligada nas Configurações aparece no Agora na hora


def _end(secret):
    return ("••••" + secret[-4:]) if len(secret) >= 8 else ("••••" if secret else "")


def clean_address(e, mcp=False):
    """O endereço público (https://casa-exemplo.duckdns.org:8443), sem /webhook (o do conector: sem /mcp) nem barra no fim."""
    e = str(e or "").strip()
    if not e:
        return ""
    if not re.match(r"^https?://", e):
        e = "https://" + e
    u = urllib.parse.urlparse(e)
    if not u.hostname or " " in e:
        raise ValueError("Endereço inválido. Ex.: " + ("https://correria.casa-exemplo.com.br" if mcp else "https://casa-exemplo.duckdns.org:8443"))
    full_path = re.sub(r"/mcp/?$" if mcp else r"/webhook/?$", "", u.path.rstrip("/"))
    return f"{u.scheme}://{u.netloc}{full_path}"


def save_config(body):
    with settings.LOCK:
        c = load_config()
        if "numero_id" in body:
            n = whatsapp.only_digits(body.get("numero_id"))
            if body.get("numero_id") and not n:
                raise ValueError("O ID do número de telefone tem só números.")
            c["numero_id"] = n
        for k in ("token", "segredo"):
            v = str(body.get(k) or "").strip()
            if v:  # vazio: fica o que estava (a tela nunca recebe o valor de volta)
                if len(v) < 8 or " " in v:
                    raise ValueError("Esse token parece incompleto." if k == "token" else "Essa chave secreta parece incompleta.")
                if k == "segredo" and v != c[k]:
                    settings.STATE["assinatura_errada"] = None  # A chave nova; o aviso volta só se a próxima mensagem não conferir
                c[k] = v
        if "endereco" in body:
            c["endereco"] = clean_address(body.get("endereco"))
        if "endereco_mcp" in body:  # O do conector MCP, separado do do webhook
            c["endereco_mcp"] = clean_address(body.get("endereco_mcp"), mcp=True)
        if "ligado" in body:
            c["ligado"] = body.get("ligado") is not False
        if "mcp" in body:
            c["mcp"] = body.get("mcp") is True
        if "tunel" in body:
            c["tunel"] = body.get("tunel") is True
        if "whatsapp" in body:
            c["whatsapp"] = body.get("whatsapp") is True
        if "sensores" in body:
            c["sensores"] = body.get("sensores") is True
        if "casa" in body:
            c["casa"] = body.get("casa") is not False
        if "fala" in body:  # A fala para texto (vazio: a automática)
            if not isinstance(body.get("fala"), str) or not settings.STT_RE.match(body["fala"]):
                raise ValueError("Essa fala para texto não existe.")
            c["fala"] = body["fala"]
        if "quadro" in body:
            c["quadro"] = board_settings.check(body.get("quadro"))
        if "quadro_mudar" in body:  # Só o que mudou (a tela manda assim), na lista de agora
            c["quadro"] = board_settings.apply(c["quadro"], body["quadro_mudar"])
        for k in ("cheia", "rondas_on", "ia_on", "quadros_on", "procurar_on", "mandar_on", "youtube_on", "spotify_on", "telegram_on", "radio_on", "visita_on", "voz_on", "voz_muda", "mcp_telas", "chrome_on", "notebook_on", "backup_auto", "avisa_parado", "modelo_aviso", "urgente_aviso", "acesso_aviso", "saiu_aviso", "desp_on", "falar_on", "falar_sino", "gemini_novo", "claude_novo", "chatgpt_novo", "planilhas_on", "air_on", "tavily_on", "reader_on", "openrouter_pagos"):  # Os Quadros; O YouTube; O Chrome virtual; O Gemini Notebook; O Criar backup sozinho
            if k in body:
                if not isinstance(body[k], bool):
                    raise ValueError("Ligado ou desligado.")
                c[k] = body[k]
        for key, spec in COPIES.items():
            if key in body:
                if house_numbers.valid(spec, body[key]) is None:
                    raise ValueError(house_numbers.range_text(spec))
                c[key] = body[key]
        if "alexa_compras" in body:
            if not isinstance(body["alexa_compras"], bool):
                raise ValueError("Ligado ou desligado.")
            c["alexa_compras"] = body["alexa_compras"]
        if "alexa_tarefas" in body:
            if not isinstance(body["alexa_tarefas"], str) or body["alexa_tarefas"] and not echo_devices.LIST_ID.fullmatch(body["alexa_tarefas"]):
                raise ValueError("Escolha uma lista do ResolvIA.")
            c["alexa_tarefas"] = body["alexa_tarefas"]
        if "voz_fora" in body:  # Os apps que não respondem por voz
            if not isinstance(body["voz_fora"], list) or any(a not in house_voice.APPS for a in body["voz_fora"]):
                raise ValueError("Módulo desconhecido.")
            c["voz_fora"] = [a for a in house_voice.APPS if a in body["voz_fora"]]
        if "visita" in body:  # Chegou ou saiu a visita
            if not isinstance(body["visita"], bool):
                raise ValueError("Ligado ou desligado.")
            if body["visita"] and not c["visita_on"]:
                raise ValueError("Ligue antes a Visita em casa, em Configurações › Opções › Tela cheia.")
            c["visita"] = datetime.now().strftime("%Y-%m-%d") if body["visita"] else ""
        if "recolher" in body:
            if not integer(body.get("recolher"), 1, settings.COLLECT_MAX):
                raise ValueError(f"De 1 a {settings.COLLECT_MAX} minutos.")
            c["recolher"] = body.get("recolher")
        if "capricho" in body:
            if body["capricho"] not in answer_care.CARES:
                raise ValueError("Capricho da resposta: " + ", ".join(answer_care.CARES) + ".")
            c["capricho"] = body["capricho"]
        if "numeros" in body:
            c["numeros"] = dict(c["numeros"])
            for k, v in (body["numeros"] if isinstance(body["numeros"], dict) else {"": None}).items():
                house_numbers.change(NUMBERS, c["numeros"], k, v)
        if "apagar_dias" in body:
            if not integer(body.get("apagar_dias"), 0, settings.DELETE_MAX):
                raise ValueError(f"De 1 a {settings.DELETE_MAX} dias, ou 0 para guardar sempre.")
            c["apagar_dias"] = body.get("apagar_dias")
        # A Ordem dos cartões dos Gráficos e a do Relatório
        for k, rx in (("graficos_ordem", CARD_RE), ("graficos_ocultos", CARD_RE), ("relatorio_ordem", REPORT_RE), ("relatorio_ocultos", REPORT_RE)):
            if k in body:
                if not isinstance(body[k], list) or len(body[k]) > MAX_CARDS or card_list(body[k], rx) != body[k]:
                    raise ValueError("Essa ordem dos cartões não vale.")
                c[k] = body[k]
        for k in ("resumo", "resumo_semana"):
            if k in body:
                if not isinstance(body.get(k), bool):
                    raise ValueError("O resumo liga ou desliga.")
                c[k] = body[k]
        if "resumo_hora" in body:
            if not round_steps.TIME_RE.match(str(body.get("resumo_hora") or "")):
                raise ValueError("O horário vale de meia em meia hora (07:00, 07:30…).")
            c["resumo_hora"] = body["resumo_hora"]
        if "ronda_aviso" in body:
            if not isinstance(body["ronda_aviso"], bool):
                raise ValueError("O aviso das rondas liga ou desliga.")
            c["ronda_aviso"] = body["ronda_aviso"]
        if "ronda_hora" in body:
            if not round_steps.TIME_RE.match(str(body.get("ronda_hora") or "")):
                raise ValueError("O horário vale de meia em meia hora (09:00, 09:30…).")
            c["ronda_hora"] = body["ronda_hora"]
        if "mandar_bloco" in body:
            if not isinstance(body["mandar_bloco"], str) or len(body["mandar_bloco"]) > 80:
                raise ValueError("O bloco do MemorIA que recebe as folhas.")
            c["mandar_bloco"] = body["mandar_bloco"].strip()
        if "desp_hora" in body:
            if not round_steps.TIME_RE.match(str(body.get("desp_hora") or "")):
                raise ValueError("O horário vale de meia em meia hora (21:00, 21:30…).")
            c["desp_hora"] = body["desp_hora"]
        if "desp_folga" in body:
            if not _leeway_valid(body["desp_folga"]):
                raise ValueError(f"Quanto antes do compromisso: de 0 a {alarm_clock.SLACK_MAX} minutos.")
            c["desp_folga"] = body["desp_folga"]
        for k, all_items in (("saiu_conta", last_one_out.KINDS), ("saiu_fora", None)):
            if k in body:
                v = body[k]
                if not isinstance(v, list) or not all(isinstance(x, str) and (x in all_items if all_items else catalog.ID_RE.match(x)) for x in v):
                    raise ValueError("O que conta: " + ", ".join(last_one_out.KINDS) + "." if all_items else "O que pode ficar ligado: os aparelhos do Home Assistant.")
                c[k] = [x for x in all_items or dict.fromkeys(v) if x in v]
        if "falar_onde" in body:
            v = body["falar_onde"]
            if not isinstance(v, list) or not all(isinstance(x, str) and house_speakers.ID.fullmatch(x) for x in v):
                raise ValueError("Escolha as caixas da lista.")
            c["falar_onde"] = list(dict.fromkeys(v))
        if "falar_que" in body:
            v = body["falar_que"]
            if not isinstance(v, list) or not all(x in house_speakers.KINDS for x in v):
                raise ValueError("O que falar: " + ", ".join(house_speakers.KINDS) + ".")
            c["falar_que"] = [t for t in house_speakers.KINDS if t in v]
        for key in ("falar", "quieto"):  # o silêncio das caixas e o Não avisar entre: os dois juntos; vazios, sem silêncio
            if f"{key}_de" in body or f"{key}_ate" in body:
                src, until = str(body.get(f"{key}_de") or ""), str(body.get(f"{key}_ate") or "")
                if (src or until) and not (house_speakers.HOUR.fullmatch(src) and house_speakers.HOUR.fullmatch(until) and src != until):
                    raise ValueError("O horário de silêncio vai de uma hora até outra, como 22:00 e 07:00.")
                c[f"{key}_de"], c[f"{key}_ate"] = src, until
        for k in ("resumo_para", "ronda_para", "modelo_para", "saiu_para", "desp_para"):  # quem recebe cada aviso; O do modelo novo; O de quem saiu
            if k in body:
                to = body[k]
                if not isinstance(to, list) or not all(isinstance(p, str) and settings.PERSON_RE.match(p) for p in to) or len(to) > 30:
                    raise ValueError("Quem recebe: escolha pessoas da casa.")
                c[k] = list(dict.fromkeys(to))
        if "ronda_dias" in body:  # o prazo da Ronda da casa; O de cada ronda vem em ronda_prazo
            n = body.get("ronda_dias")
            if not isinstance(n, int) or isinstance(n, bool) or not 0 <= n <= 365:
                raise ValueError("Escolha de 1 a 365 dias, ou nunca.")
            c["ronda_prazos"] = dict(c["ronda_prazos"], casa=n)
        if "ronda_prazo" in body:  # {ronda, dias}: o aviso de cada ronda (0 desliga)
            pz = body.get("ronda_prazo") if isinstance(body.get("ronda_prazo"), dict) else {}
            rid, n = str(pz.get("ronda") or ""), pz.get("dias")
            if rid not in rounds.ROUNDS:
                raise ValueError("Essa ronda não existe mais.")
            if not isinstance(n, int) or isinstance(n, bool) or not 0 <= n <= 365:
                raise ValueError("Escolha de 1 a 365 dias.")
            c["ronda_prazos"] = dict(c["ronda_prazos"], **{rid: n})
        if "ia_entidade" in body:
            e = str(body.get("ia_entidade") or "")
            if not settings.IA_RE.match(e):
                raise ValueError("IA desconhecida.")
            c["ia_entidade"] = e
            settings.STATE["ia"] = None  # o que deu certo ou errado era da outra IA
        for k in ("ia_pesquisa", "ia_fotos"):  # A IA para pesquisar na internet; E a para ler fotos e PDFs
            if k in body:
                e = str(body.get(k) or "")
                if not settings.AI_CHOICE_RE.match(e):
                    raise ValueError("IA desconhecida.")
                if e in settings.KEY_RE and not (str(body.get(f"{e}_chave") or "").strip() or c[f"{e}_chave"]):
                    raise ValueError(home_ai.missing_key(e))
                if k == "ia_pesquisa" and e == "openrouter":
                    raise ValueError(openrouter.NO_SEARCH)
                c[k] = e
        if "cor" in body:  # escolher uma cor desliga a Cor do dia (a tela manda os dois)
            if body.get("cor") not in COLORS:
                raise ValueError("Cor desconhecida.")
            c["cor"] = body.get("cor")
        if "cor_dia" in body:
            c["cor_dia"] = body.get("cor_dia") is not False
        if "youtube_chave" in body:  # A chave do YouTube, já conferida (youtube.testar_chave); vazio apaga
            v = str(body.get("youtube_chave") or "")
            if v and not key_shape.ANY_KEY.match(v):
                raise ValueError("Cole a chave inteira, sem espaço no meio.")
            c["youtube_chave"] = v
        if "youtube_limite" in body:
            c["youtube_limite"] = google_limits.own_limit(body["youtube_limite"])
            if body["youtube_limite"] is not None and not c["youtube_limite"]:
                raise ValueError("O limite é um número de buscas por dia.")
        c.update(outside_keys.changes(body))
        for k, options in (("reader_engine", page_reading.ENGINES), ("crawl4ai_place", crawl4ai.PLACES)):
            if k in body:
                if body[k] not in options:
                    raise ValueError("Escolha quem lê as páginas.")
                c[k] = body[k]
        if "crawl4ai_url" in body:  # Só pelo /api/leitor/casa, já testados
            c["crawl4ai_url"], c["crawl4ai_token"] = str(body["crawl4ai_url"] or ""), str(body.get("crawl4ai_token") or "")
        # As chaves das IAs (já testadas: hub_key), o modelo de cada uma e a central dos apps
        for prov, rx in settings.KEY_RE.items():
            if f"{prov}_chave" in body:
                v = str(body.get(f"{prov}_chave") or "").strip()
                if v and not rx.match(v):
                    raise ValueError("Essa chave parece incompleta.")
                c[f"{prov}_chave"] = v
            if f"{prov}_modelo" in body:  # Um dos que o campo mostra
                if body[f"{prov}_modelo"] not in [m["id"] for m in context.MODELS.item_list(prov, c[f"{prov}_modelo"], c["openrouter_pagos"])]:
                    raise ValueError("Modelo desconhecido.")
                c[f"{prov}_modelo"] = body[f"{prov}_modelo"]
        if not c["openrouter_pagos"] and not openrouter.is_free(c["openrouter_modelo"]):  # sem os pagos, o escolhido volta para o grátis
            c["openrouter_modelo"] = openrouter.FREE
        if "openrouter_reserva" in body:  # Quem responde quando o limite do dia do OpenRouter acaba (vazio: ninguém)
            other = str(body["openrouter_reserva"] or "")
            if other and (other == "openrouter" or other not in settings.WHO_ANSWERS):
                raise ValueError("Escolha quem responde quando o limite acabar.")
            if other not in ("", "ha") and not c[f"{other}_chave"]:
                raise ValueError(home_ai.missing_key(other))
            c["openrouter_reserva"] = other
        if "conversa_ia" in body:  # Quem responde na Conversa (o Claude direto só com a chave dele)
            q = body.get("conversa_ia")
            if q not in settings.WHO_ANSWERS:
                raise ValueError("Escolha quem responde na Conversa.")
            if q != "ha" and not c[f"{q}_chave"]:
                raise ValueError(home_ai.missing_key(q))
            c["conversa_ia"] = q
        if "central_apps" in body:
            c["central_apps"] = body.get("central_apps") is not False
        if "sentido" in body:  # Escolher as ferramentas pelo sentido (a pergunta vai ao Google)
            c["sentido"] = body.get("sentido") is True
        if "central_limites" in body:
            new_ones = body.get("central_limites") if isinstance(body.get("central_limites"), dict) else {}
            if any(k not in central.LIMIT_OPTIONS or v not in central.LIMIT_OPTIONS[k] for k, v in new_ones.items()):
                raise ValueError("Limite desconhecido.")
            c["central_limites"] = dict(c["central_limites"], **new_ones)
        if "aprovar" in body:  # Só pela tela: nenhuma IA liga nem escolhe quem aprova (options_text)
            if not isinstance(body["aprovar"], bool):
                raise ValueError("O Aprovar no celular liga ou desliga.")
            c["aprovar"] = body["aprovar"]
        if "aprovar_para" in body:
            to = body.get("aprovar_para")
            if not isinstance(to, list) or not all(isinstance(p, str) and settings.PERSON_RE.match(p) for p in to) or len(to) > 30:
                raise ValueError("Quem aprova: escolha pessoas da casa.")
            c["aprovar_para"] = list(dict.fromkeys(to))
        write_config(c)
    if any(k in body for k in ("numero_id", "token")):
        settings.STATE.update(conta=None, conta_em=None)
    if "tavily_key" in body:  # Outra chave, outra conta do mês
        context.TAVILY.reset()
        if c["tavily_key"]:
            context.TAVILY.sync()
    if body.get("air_on"):
        context.AIR.turned_on()
    if "telegram_on" in body:
        telegram_inbox.INBOX.restart()
    if "voz_on" in body:  # Apresenta o CorrerIA ao Home Assistant, ou tira, na hora
        mcp_server.VOICE_WAKE.set()
    if "sensores" in body:  # cria ou tira os sensores na hora
        threading.Thread(target=sensors.publish_app_sensors if c["sensores"] else sensors.remove_app_sensors, daemon=True).start()
    if any(k in body for k in (*providers.HUB_KEYS, *READER_FIELDS)):  # O central.json dos outros apps muda junto
        providers.publish_central(c)
    for prov in model_list.RECURRINGS:  # A lista de modelos sai com a chave; e a escolha tira o aviso do que saiu do ar
        if f"{prov}_chave" in body and not c[f"{prov}_chave"]:
            context.MODELS.delete(prov)
        elif f"{prov}_modelo" in body:
            context.MODELS.chose(prov)
    if "capricho" in body:
        answer_care.use_care(c["capricho"])
    if "numeros" in body or "quieto_de" in body:
        number_options.publish(c)
    if "apagar_dias" in body:  # As velhas saem na hora, com uma versão guardada antes
        if screen_chat.count_stale():
            backup.version_before("conversas")
        screen_chat.clear_stale_conversations()
    if "ronda_dias" in body or "ronda_prazo" in body:  # Confere na hora (a tela já recebe os atrasados do prazo novo)
        mcp_server._try(notices.check_rounds)
    if "tunel" in body:  # Abre ou fecha a porta do túnel na hora
        public_door.start_tunnel(c["tunel"])
    if "chrome_on" in body:  # Desligado, o Chrome virtual desliga na hora; Atualiza chrome.json dos apps
        if not c["chrome_on"]:
            context.CHROME.stop("a opção foi desligada: desligando")
        browser_bridge.publish_chrome(c)
    if "notebook_on" in body:  # O estado.json dos apps diz na hora se o notebook vale
        context.NB.write_state()
    if "avisa_parado" in body:  # Desligado, os avisos de app parado saem do sino na hora
        threading.Thread(target=home_alerts.watch_apps, daemon=True).start()
    if body.get("urgente_aviso"):  # Ligado, confere agora, sem esperar a próxima hora
        threading.Thread(target=home_alerts.check_urgent, daemon=True).start()
    if body.get("mandar_on"):
        from_phone.listen_phone()
    if "alexa_compras" in body or "alexa_tarefas" in body:
        alexa_devices.ALEXA.wakes.set()
    if any(k in body for k in ("quadro", "quadro_mudar", "quadros_on", "cheia")):  # O quadro Fotos entrou, saiu, ligou, desligou ou trocou de álbum
        photos.PHOTO_ALBUM.wakes.set()
        nasa.PHOTO.wake.set()
    if "saiu_aviso" in body:  # Ligado, já olha quem está em casa; desligado, o aviso aberto sai dos celulares
        threading.Thread(target=home_alerts.EXIT.back, args=(True,), daemon=True).start()
    return c


def enabled_rounds(c=None):
    """As Rondas valem com a chave delas e a IA ligadas (cada etapa lê os apps com a IA)."""
    c = c or load_config()
    return c["rondas_on"] and c["ia_on"]


AI_DISABLED = "A IA do CorrerIA está desligada (no Home Assistant, CorrerIA › Configurações › Integrações › IA)."


def migrate_options():
    """A Tela cheia e as Rondas começam desligadas; uma casa que já usava fica como estava (uma vez só): a Tela cheia,
    quem já mexeu nas opções dela (o Recolher ou o Quadro); as Rondas, quem já fez uma ou ligou um aviso."""
    c = store.read_json(settings.CONFIG_FILE)
    if not c or ("cheia" in c and "rondas_on" in c and "quadros_on" in c):
        return
    if "quadros_on" not in c:  # Uma casa que já usava via os quadros nos Gráficos (as prontas vêm ligadas)
        c["quadros_on"] = True
    if "cheia" not in c:
        c["cheia"] = "recolher" in c or "quadro" in c
    if "rondas_on" not in c:
        c["rondas_on"] = bool(store.read_json(settings.ROUNDS_FILE).get("historico")) or any(v for v in (c.get("ronda_prazos") or {}).values()) \
            or bool(c.get("ronda_dias"))
    write_config(c)


def migrate_memories():
    """As lembranças que o CorrerIA guardava em /data vão para a memória de todos, uma vez; os arquivos de antes saem."""
    v = store.read_json(memory.MEMORIES_FILE).get("lista")
    if isinstance(v, list) and v:
        try:
            n = ai_memory.do_merge(v, "CorrerIA", memory.MEMORY_FILE)
            settings.log(f"Memória da IA: {n} {'frase foi' if n == 1 else 'frases foram'} para a memória compartilhada.")
        except ai_memory.MemoryFailure as e:
            settings.log("Memória da IA:", e)   # fica onde está; tenta de novo no próximo início
            return
    for file in (memory.MEMORIES_FILE, memory.MEMORIES_SHARE):
        with contextlib.suppress(OSError):
            os.remove(file)
    return None
