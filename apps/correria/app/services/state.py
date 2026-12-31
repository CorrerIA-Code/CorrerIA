"""O que a tela recebe ao abrir."""
import os
import re
import socket

from ai import tools_correria as tools
from ai import ai_correria as ia
from services.number_options import COPIES
from services import rounds
from ai import answer, mcp_server, providers, screen_chat
import context
from data import message_log, store, tables
from integrations import alexa_devices, home_assistant, sensors
from services import coding, config, from_phone, government_emails, home_alerts, house_search, notices, outside_keys, page_watch, parcel_tracking, public_door, round_steps, telegram_inbox, topic_follow
import settings
from board import catalog
from board import nasa
from board import photos
from board import screen
from shared import safe_files

# ---------------------------------------------------------------- a tela (porta 8099, pelo painel)

def shortcut(host=None):
    """O caminho deste app no Home Assistant (/app/<slug>), para o Atalho no celular (Configurações › Aparência): pelo nome
    do contêiner (a1b2c3d4-correria → /app/a1b2c3d4_correria). CORRERIA_HOST troca o nome (testes); fora do Home
    Assistant, None (o cartão não aparece)."""
    host = host if host is not None else (os.environ.get("CORRERIA_HOST") or socket.gethostname())
    return "/app/" + host.replace("-", "_") if re.fullmatch(r"[a-z0-9]+-correria", host or "") else None


PANEL_RE = re.compile(r"^/api/hassio_ingress/[A-Za-z0-9_-]{8,128}$")


def _from_cronologia():
    d = safe_files.read_dict(os.path.join(settings.SHARE_DIR, "cronologia", "integracao.json"))
    return str(d.get("tela") or "").rstrip("/"), str(d.get("versao") or "")


def panel_version():
    """A versão da CronologIA que desenha a Tela cheia."""
    return public_door.version_tuple(_from_cronologia()[1])


def dashboard():
    """O painel da CronologIA na Tela cheia, ao lado da Conversa: o endereço dela no navegador (a tela do share/cronologia/integracao.json)
    com ?painel=1; None sem o endereço. Na CronologIA que sabe, também &conversa=1: os botões da Conversa e do Sair ficam no alto do
    painel, e a Conversa aberta fica no lugar da folha."""
    view, version = _from_cronologia()
    if not PANEL_RE.fullmatch(view):
        return None
    return view + "/?painel=1" + ("&conversa=1" if public_door.version_tuple(version) >= (1, 97, 0) else "")


LOG_PAGE = 30  # as últimas mensagens de cada canal que vêm de início


def app_state(key=None, log_size=0):
    """O que a tela mostra. key: o login de quem está na tela, para dizer o que ele não leu na Conversa; log_size: quantas das últimas mensagens de cada
    canal, quando a pessoa pediu mais que LOG_PAGE."""
    log_size = max(LOG_PAGE, log_size)
    c = config.load_config()
    nums = c["pessoas"]
    people_list = [{"id": p["id"], "nome": p["nome"], "numero": nums.get(p["id"], "")} for p in home_assistant.ha_people()]
    people_list += [{"id": k, "nome": k[7:].replace("_", " ").title(), "numero": v, "fora": True} for k, v in nums.items() if k not in {p["id"] for p in people_list}]
    cc = public_door.certificate()
    item_list = context.APPS.public_items()
    every_one = context.TOOL_DEF.every_one()
    for a in item_list:  # o que cada app faz pelo CorrerIA: quantas ferramentas (e quantas gravam)
        fs = [f for f in every_one if f["app"]["app"] == a["app"] and f["nome"] != tools.ASK]
        a.update(ferramentas=len(fs), gravam=sum(1 for f in fs if f["grava"]), erro=context.TOOL_DEF.errors.get(a["app"], ""))
        # O que as ferramentas do app recebem (a foto para uma tarefa): a tela mostra o clipe por isso também
        a["guarda"] = sorted({t for f in fs for t in (f.get("anexo") or [])})
    return {
        "versao": settings.VERSION,
        "config": {"numero_id": c["numero_id"], "token": config._end(c["token"]), "segredo": config._end(c["segredo"]), "verificacao": c["verificacao"],
                   "endereco": c["endereco"], "webhook": (c["endereco"] + "/webhook") if c["endereco"] else "", "ligado": c["ligado"], "whatsapp": config.wa_enabled(c)},
        "mcp": {"ligado": c["mcp"], "endereco": c["endereco_mcp"], "url": (c["endereco_mcp"] + "/mcp") if c["endereco_mcp"] else "",
                # O endereço público do conector é dele: o certificado confere com ele, não com o do webhook
                "cert_confere": public_door._address_cert(cc, c["endereco_mcp"])["cert_confere"],
                "pedidos": mcp_server.AUT.open_items() if c["mcp"] else [], "conexoes": [dict(x, leu=mcp_server.ACCESSES.public_item(x["id"], x["criado"])) for x in mcp_server.AUT.connections()],
                "avisa": c["acesso_aviso"], "telas": c["mcp_telas"]},
        "voz": mcp_server.voice_state(c),
        "celular": {"on": c["mandar_on"], "bloco": c["mandar_bloco"], "onde": from_phone.where_to_store(), "quantos": len(from_phone.SENT_ITEMS.is_waiting(key)) if c["mandar_on"] else 0},
        "procurar": {"on": c["procurar_on"], "apps": [{"app": a["app"], "nome": a["nome"]} for a in house_search.find_in_apps()]},
        "ia": settings.STATE["ia"] or {"ok": None, "erro": "", "em": None, "simulada": context.AGENT.simulated, "nome": home_assistant.ai_name(c)},
        "ias": {"lista": home_assistant.ha_ais(), "escolhida": c["ia_entidade"], "pesquisa": c["ia_pesquisa"], "fotos": c["ia_fotos"]},
        # «Quem responde na Conversa»: as opções (o Claude direto só com a chave dele) e o modelo de cada uma
        "conversa_ia": {"escolhida": answer.who_answers(c), "opcoes": [{"id": q, "nome": n, **({"modelo": context.MODELS.name(q, c[f"{q}_modelo"])} if q != "ha" else {}),
                                                                 # o que o OpenRouter não faz: pesquisar e, em alguns modelos, ler fotos
                                                                 **({"pesquisa": False, "imagens": context.MODELS.reads_photos(q, c[f"{q}_modelo"])} if q == "openrouter" else {})}
                                                                for q, n in settings.WHO_ANSWERS.items() if q == "ha" or c[f"{q}_chave"]],
                        "sentido": {"pode": bool(c["gemini_chave"]), "ligado": answer.semantic_enabled(c)}},
        "sensores": {"ligado": c["sensores"], "lista": sensors.valid_sensors(c)},
        # A casa do Home Assistant (o Assist); disponivel: só dentro do Home Assistant. O preço do kWh é o da Conta de luz do GerencIA
        # (kwh_gerencia: o GerencIA está ligado aqui)
        "casa": {"ligado": c["casa"], "disponivel": bool(settings.TOKEN), "kwh_preco": config.kwh_from_gerencia(),
                 "kwh_gerencia": any(a["app"] == "gerencia" for a in context.APPS.item_list())},
        "recolher": c["recolher"], "numeros": c["numeros"], "quieto": {"de": c["quieto_de"], "ate": c["quieto_ate"]}, "capricho": c["capricho"], "arquivo_mb": answer.file_mb(c), "apagar_dias": c["apagar_dias"], "cheia": c["cheia"], "ia_on": c["ia_on"],
        # O YouTube da Tela cheia (ligado) e a chave da busca (só o fim, ••••1234)
        "youtube": dict({"ligado": c["youtube_on"], "chave": config._end(c["youtube_chave"])},
                        **({"cota": context.YT.quota_today(settings.now_iso()[:10])} if c["youtube_chave"] else {})),
        "telegram": telegram_inbox.on_screen(c, log_size),
        "radio": {"on": c["radio_on"], "site": tables.address("radio_browser_site")},
        "spotify": {"on": c["spotify_on"]}, "air": context.AIR.card(), "services": outside_keys.card(c, ["safe_browsing"] if context.SAFE_BROWSING.is_stopped else []), "tavily": context.TAVILY.card(),
        "leitor": context.CENTRAL.pages.card(c, [{"nome": u["nome"], "hoje": u["hoje"]} for u in context.CENTRAL.used() if u["servico"] == "pagina" and u["hoje"]]),
        "graficos": {"ordem": c["graficos_ordem"], "ocultos": c["graficos_ocultos"]},
        "relatorio": {"ordem": c["relatorio_ordem"], "ocultos": c["relatorio_ocultos"]},
        # O Chrome virtual (disponivel: só no amd64; motivo: o porquê, fora dele)
        "chrome": context.CHROME.state(),
        # O Gemini Notebook (o cliente só pelo fim; nenhum token volta)
        "notebook": dict(context.NB.public_item(), ligado=c["notebook_on"]),
        # A conta do Google (o e-mail só pelo começo) e cada lista: a última vez, o link e o erro
        "google": dict(context.PLAN.public_item(every_one), ligado=c["planilhas_on"]),
        "emails": government_emails.screen_emails(key),
        "rastreio": parcel_tracking.on_screen(), "paginas": page_watch.card(), "assuntos": topic_follow.card(),
        "agendas": context.CALENDARS.public_item(), "outlook": public_door.screen_outlook(),
        # As chaves do Gemini e do Claude (só o fim), a central dos apps e o custo das chamadas diretas
        "central": providers.hub_state(c), "custo_ia": providers.state_cost(),
        # O Quadro da Tela cheia (disponivel: dentro do Home Assistant, ou no computador, com os sensores de exemplo)
        "quadro": dict(c["quadro"], disponivel=bool(settings.TOKEN or settings.DEV), usar=c["quadros_on"], tempos=list(catalog.SECONDS), max_sensores=catalog.MAX_READY,
                       max_listas=catalog.MAX_LIST_COUNT, max_pronta=catalog.MAX_READY, some_visita=sorted(catalog.VISIT_DISAPPEARS), modelos=screen.board_models(),
                       limites=tables.for_boards(),  # os campos dos quadros que avisam a partir de um número
                       placar_off=screen.board_disabled("placar"),  # As Recompensas desligadas na CronologIA
                       nasa=nasa.status(),
                       fotos=photos.screen_state(),  # Quantas fotos há, de onde vêm e o que falta
                       escondidos=sorted(catalog.OF_DEVICES) if context.CALENDARS.base == "site" else [],
                       proprios=sorted(catalog.VIS)),  # Os quadros com desenho próprio
        # As rondas: o prazo do aviso, os cômodos atrasados (conferidos de hora em hora) e as últimas 30 do histórico
        "rondas": {"ligado": config.enabled_rounds(c), "escolha": c["rondas_on"], "avisar_dias": c["ronda_dias"], "prazos": c["ronda_prazos"], "hora": c["ronda_hora"], "para": c["ronda_para"], "celular": c["ronda_aviso"],
                   **notices._overdue_for_screen(settings.STATE.get("rondas_atrasadas")),
                   "historico": [{"ronda": rounds.ROUNDS[x["ronda"]]["nome"], "onde": x.get("onde") or "", "em": x["em"], "pessoa": x.get("pessoa") or "", "perguntas": x.get("perguntas") or 0} for x in round_steps.rounds_history()[-30:][::-1]]},
        "resumo": {"dia": c["resumo"], "semana": c["resumo_semana"], "hora": c["resumo_hora"], "para": c["resumo_para"]},
        "aprovar": {"ligado": c["aprovar"], "para": c["aprovar_para"]},
        "pronto": bool(c["numero_id"] and c["token"] and c["segredo"]),
        "conta": settings.STATE["conta"],
        "webhook": {"https": bool(cc), "certificado": os.path.basename(cc[0]) if cc else "", "porta": settings.WEBHOOK_PORT,
                    "verificado_em": settings.STATE["verificado_em"], "ultimo": settings.STATE["ultimo_webhook"],
                    "assinatura_errada": settings.STATE["assinatura_errada"], "saude": public_door.healths(c),
                    # De quem é o certificado (e se é do endereço público) e a última conexão de fora
                    **public_door._address_cert(cc, c["endereco"]), "fora": dict(public_door.OUT_MARK),
                    # O túnel da Cloudflare (ligado na tela, a porta aberta e a última conexão por ele)
                    "tunel": {"ligado": c["tunel"], "porta": settings.TUNNEL_PORT, "aberto": bool(public_door.TUNNEL_SERVER["s"]), "em": public_door.tunnel_at(),
                              "ip": public_door.ip_ha() if c["tunel"] else ""}},  # O IP de verdade no texto do Cloudflared
        "pessoas": people_list,
        "apps": item_list,
        "apps_desligados": context.APPS.disabled(),  # Os da família sem a opção CorrerIA ligada
        # O menu do Adicionar pelo CorrerIA: os 7 apps da família, cada um com ligado, tela, painel e novos (sem a chave)
        "adicionar": home_assistant.add_with_screen(),  # Sem a tela no arquivo, a do Supervisor
        # O Falar de Integrações: a escolhida (ou a automática) para o microfone e para os áudios do WhatsApp
        "fala": context.SPEECH.status("ogg", c["fala"]),
        "fala_tela": tables.with_speech_notices(context.SPEECH.status("wav", c["fala"])),
        "fala_escolha": c["fala"],
        "preco_whatsapp": tables.whatsapp_price(),
        "registro": message_log.latest("whatsapp", log_size),
        "registro_mcp": [dict(r, texto=ia.without_ids(r.get("texto"))) for r in message_log.latest("mcp", log_size)],  # Também nas gravadas antes
        "registro_total": message_log.totals(),
        "dados": store.notice_data(),  # Um arquivo dos dados que estragou
        "sem_banco": bool(store.DATABASE.failed),
        "backup_auto": c["backup_auto"], **{key: c[key] for key in COPIES},
        "avisos": {"parado": c["avisa_parado"], "modelo": c["modelo_aviso"], "para": c["modelo_para"], "urgente": c["urgente_aviso"],
                   **({"urgente_sem_ler": stale} if (stale := home_alerts.urgent_stale_since()) else {}),
                   "saiu": {"on": c["saiu_aviso"], "conta": c["saiu_conta"], "para": c["saiu_para"], "fora": c["saiu_fora"]},
                   "chegada": {"on": c["chegada_on"]},
                   "desp": {"on": c["desp_on"], "hora": c["desp_hora"], "folga": c["desp_folga"], "para": c["desp_para"]}},
        "caixas": {"on": c["falar_on"], "onde": c["falar_onde"], "que": c["falar_que"], "sino": c["falar_sino"], "de": c["falar_de"], "ate": c["falar_ate"]},
        "prog": coding.PROG.summary(),
        "alexa": dict(alexa_devices.ALEXA.summary(), compras=c["alexa_compras"], tarefas=c["alexa_tarefas"]),
        "aparencia": {"cor": c["cor"], "cor_dia": c["cor_dia"]},
        "atalho": shortcut(),
        "uso_ia": store.USAGE.summary(),
        "uso_pedido": answer.usage_request(),  # O tamanho dos últimos pedidos à IA
        "painel": (pn := dashboard()),
        "painel_cabecalho": bool(pn and pn.endswith("&conversa=1")),
        # O botão Visita é da CronologIA (pode: ela o tem)
        "visita": {"ligada": c["visita_on"], "agora": screen.visit_now(c), "pode": bool(pn) and panel_version() >= (1, 252, 0)},
        **({"nao_lidas": screen_chat.unread(key)} if key else {}),
    }
