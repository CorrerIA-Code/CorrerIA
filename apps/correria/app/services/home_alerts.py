"""Os avisos da casa: o app que parou, a correção urgente, a saída, as caixas de som e o despertador."""
from shared.depois import depois
from shared import administra
import http.client
import json
import os
from shared import pessoas_cor
import time
import urllib.request
from datetime import datetime, timedelta

from integrations import alertas_ha
from integrations import apps
from services import aprovar
from services import botoes
from integrations import caixas
from services import chegada
from services import despertador
from shared import ws_ha
from services import rondas
from services import saiu
from services import vigia
from ai import mcp_server
import context
from data import store
from integrations import home_assistant
from services import config, notices, state
import settings
from board import settings as board_settings
from board import states
from board import now

# ---------- O app da família que parou de responder (vigia.py) ----------
VIGIA = vigia.Vigia(os.path.join(settings.DATA_DIR, "apps_parados.json"), settings.log)


def _sino(servico, **dados):
    """Um aviso do sino do Home Assistant (create ou dismiss): foi aceito?"""
    try:
        home_assistant.ha_post("/services/persistent_notification/" + servico, dados)
        return True
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
        settings.log("Home Assistant:", e)
        return False


def vigiar_apps():
    """A cada 5 minutos (e quando a chave muda): quem respondeu agora. Com um app travado, a resposta demora: a chave é lida de
    novo depois dela."""
    if not settings.TOKEN:
        return None
    tirar = lambda app: _sino("dismiss", notification_id=f"correria_parado_{app}")  # noqa: E731
    try:
        if config.ler_config()["avisa_parado"]:
            respostas = context.FERR.respondem()
            if config.ler_config()["avisa_parado"]:
                return VIGIA.conferir(respostas, lambda app, texto: _sino("create", notification_id=f"correria_parado_{app}", title="CorrerIA", message=texto), tirar)
        VIGIA.parar(tirar)
    except Exception as e:  # noqa: BLE001
        settings.log("Módulos parados:", e)
    return None


# A versão da casa contra as duas listas oficiais (alertas_ha.py), lidas uma vez por dia, e só com o aviso ligado ou com o quadro Casa em dia na tela
ALERTAS_HA = alertas_ha.Alertas(os.path.join(settings.DATA_DIR, "alertas_ha.json"), settings.log)
TITULO_URGENTE = "⚠️ Atualize o Home Assistant hoje"
_versao_ha = {"t": 0.0, "v": ""}


def versao_ha(forcar=False):
    """A versão do Home Assistant da casa, guardada por 5 minutos; sem a resposta dele, vazio (e nada se diz dela)."""
    if forcar or time.time() - _versao_ha["t"] >= 300:
        try:
            v = str((home_assistant.ha_get("/config") or {}).get("version") or "")
        except Exception as e:  # noqa: BLE001 (o Home Assistant reiniciando)
            settings.log(f"Correção urgente do Home Assistant: não consegui ver a versão da casa ({e})")
            v = ""
        _versao_ha.update(t=time.time(), v=v)
    return _versao_ha["v"]


def correcao_urgente(forcar=False):
    """{corrigido, seguranca} da correção grave que falta na versão da casa, ou None. Não sai para a internet: vale o que o
    conferir_urgente leu."""
    v = versao_ha(forcar) if settings.TOKEN else ""
    return ALERTAS_HA.para(v) if v else None


def quem_administra(forcar=True):
    """As pessoas da casa que administram o Home Assistant e têm celular, [{nome, celulares…}]."""
    usuarios = ws_ha.perguntar(settings.HA_WS, settings.TOKEN, {"type": "config/auth/list"})
    return [p for p in notices.pessoas_com_celular(forcar) if p["usuario"] and p["celulares"] and administra.administra(lambda _: usuarios, p["usuario"])]


def avisar_urgente(u):
    """O aviso no celular de quem administra; diz se algum recebeu. O toque abre as Atualizações do Home Assistant."""
    try:
        alvos = [cel for p in quem_administra() for cel in p["celulares"]]
    except Exception as e:  # noqa: BLE001
        settings.log("Correção urgente do Home Assistant: não consegui ver quem administra:", e)
        return False
    return bool(notices.mandar_aviso(list(dict.fromkeys(alvos)), TITULO_URGENTE, alertas_ha.frase(u), "correria-urgente", grupo="correria-urgente", canal="Correção urgente", tela="/config/updates"))


def conferir_urgente():
    """De hora em hora (e ao ligar o aviso), num fio: lê as listas com mais de um dia e avisa uma vez de cada correção."""
    c = config.ler_config()
    if not settings.TOKEN or not (c["urgente_aviso"] or c["quadros_on"] and any(l["ligada"] and l.get("pronta") == "casa_em_dia" for l in c["quadro"]["listas"])):
        return
    ALERTAS_HA.conferir()
    if config.ler_config()["urgente_aviso"]:
        u = correcao_urgente(True)
        ALERTAS_HA.avisar(u, lambda: avisar_urgente(u))


# As regras em saiu.py
SAIDA = saiu.Saida(os.path.join(settings.DATA_DIR, "saiu.json"), opcoes=depois(config, "ler_config"), gente=lambda: home_assistant.pelo_modelo(saiu.GENTE, saiu.dos_estados),
                   estados=lambda: [s for s in home_assistant.ha_get("/states") or [] if isinstance(s, dict)], previsao=depois(states, "previsao_da_chuva"), pessoas=lambda: notices.pessoas_com_celular(True),
                   mandar=lambda cel, corpo: mcp_server.mandar_aprovar(cel, corpo, saiu.CANAL), apagar=lambda luzes: home_assistant.ha_post("/services/light/turn_off", {"entity_id": luzes}),
                   ouvir=lambda *a: ws_ha.ouvir(settings.HA_WS, settings.TOKEN, aprovar.EVENTO, *a), url=depois(state, "atalho"), log=settings.log)


# As caixas e o que elas falam, em caixas.py
CAIXAS = caixas.Caixas(os.path.join(settings.DATA_DIR, "caixas.json"), opcoes=depois(config, "ler_config"), estados=lambda: home_assistant.ha_get("/states") or [],
                       registro=lambda: ws_ha.perguntar(settings.HA_WS, settings.TOKEN, {"type": "config/entity_registry/list"}) or [],
                       motores=lambda: (ws_ha.perguntar(settings.HA_WS, settings.TOKEN, {"type": "tts/engine/list", "language": "pt-BR", "country": "BR"}) or {}).get("providers") or [],
                       chamar=lambda servico, corpo: home_assistant.ha_post("/services/" + servico, corpo, timeout=30), log=settings.log)
# Os botões dos avisos que esperam a resposta por dias (botoes.py); cada assunto registra o dele no BOTOES.fazer
BOTOES = botoes.Botoes(os.path.join(settings.DATA_DIR, "botoes.json"), ouvir=lambda *a: ws_ha.ouvir(settings.HA_WS, settings.TOKEN, aprovar.EVENTO, *a), log=settings.log)
CAIXAS_EXEMPLO = {"caixas": [{"id": "notify.echo_da_cozinha_speak", "nome": "Echo da cozinha", "tipo": "alexa", "sino": "notify.echo_da_cozinha_announce"},
                             {"id": "media_player.caixa_da_sala", "nome": "Caixa da sala", "tipo": "voz"}], "voz": ("tts.exemplo", "pt-BR")}


def cronologia_agora():
    """As linhas do «agora» do CronologIA, ou None sem ele (desligado, de antes ou fora do ar)."""
    a = next((x for x in context.APPS.lista() if x["app"] == "cronologia"), None)
    try:
        if a and any(f["nome"] == "agora" for f in context.APPS.ferramentas(a)["ferramentas"]):
            v = now._ler_json(context.APPS.usar(a, "agora", {}, None, "CorrerIA", timeout=8))
            return v["linhas"] if isinstance(v, dict) and isinstance(v.get("linhas"), list) else None
    except Exception as e:  # noqa: BLE001
        settings.log("Falar nas caixas: o CronologIA não respondeu:", e)
    return None


def falar_nas_caixas():
    """De 5 em 5 minutos: o remédio que passou da hora e, uma vez por dia, a ronda atrasada."""
    c = config.ler_config()
    if not settings.TOKEN or not c["falar_on"]:
        return
    if CAIXAS.fala("remedio"):
        linhas = cronologia_agora()
        if linhas is not None:
            CAIXAS.remedios(linhas)
    if config.rondas_ligadas(c) and any(c["ronda_prazos"].values()):
        CAIXAS.ronda_atrasada(c["ronda_hora"], lambda: notices.texto_do_aviso(notices.conferir_rondas()))


def ronda_acabou(rid, onde, pessoa):
    """Uma ronda concluída, na tela ou no WhatsApp: a lista das atrasadas se refaz, e as caixas contam o resultado."""
    atras = notices.conferir_rondas()
    if settings.TOKEN:
        CAIXAS.dizer("ronda", caixas.frase_ronda(rondas.RONDAS[rid]["nome"], onde, str((pessoa or {}).get("nome") or ""), list(dict.fromkeys(a["onde"] or a.get("nome") or "" for a in atras))))


def caixas_tela():
    """GET /api/caixas: as caixas da casa, se há voz para as que não são Echo, e o que dá para falar com o que está ligado."""
    try:
        v = CAIXAS.ver(True) if settings.TOKEN else CAIXAS_EXEMPLO if settings.DEV else {"caixas": [], "voz": None}
    except Exception as e:  # noqa: BLE001
        settings.log("Falar nas caixas:", e)
        raise ValueError("O Home Assistant não respondeu. Espere um pouco e tente de novo.") from e
    c = config.ler_config()
    pode = [t for t, da in (("remedio", any(a["app"] == "cronologia" for a in context.APPS.lista())), ("ronda", config.rondas_ligadas(c)), ("ronda_atrasada", config.rondas_ligadas(c) and any(c["ronda_prazos"].values()))) if da]
    return {"caixas": [{"id": x["id"], "nome": x["nome"], "tipo": x["tipo"], "sino": bool(x.get("sino")), "fora": bool(x.get("fora"))} for x in v["caixas"]], "voz": bool(v["voz"]), "pode": pode}


# O Despertador de amanhã; as regras em despertador.py
DESP_ARQ = os.path.join(settings.DATA_DIR, "despertador.json")  # o dia do último aviso e quem já recebeu


def agenda_de_amanha(agora):
    """Os compromissos de amanhã do CronologIA; None sem ele, ou sem a resposta."""
    a = next((x for x in context.APPS.lista() if x["app"] == "cronologia"), None)
    dia = (agora.date() + timedelta(days=1)).isoformat()
    v = now._ler_json(context.APPS.usar(a, "agenda", {"de": dia, "ate": dia, "limite": 500}, None, "CorrerIA", timeout=10)) if a else None
    return v["eventos"] if isinstance(v, dict) and isinstance(v.get("eventos"), list) else None


def avisar_despertador(agora=None):
    """Na véspera, no Horário (e por mais 2 horas, se o Home Assistant ou o CronologIA não respondem): um aviso por pessoa de Quem recebe."""
    c, agora = config.ler_config(), agora or datetime.now().astimezone()
    hoje, passou = agora.date().isoformat(), agora.hour * 60 + agora.minute - int(c["desp_hora"][:2]) * 60 - int(c["desp_hora"][3:])
    if not settings.TOKEN or not c["desp_on"] or not c["desp_para"] or not 0 <= passou < despertador.JANELA:
        return None
    d = store.ler_json(DESP_ARQ)
    if d.get("dia") == hoje:
        return None
    t = notices.tentativa(d.get("tentando"), agora)
    if not t:
        return None
    foram, falta, n = t.setdefault("foram", []), False, 0
    try:
        gente = [p for p in notices.pessoas_com_celular(True) if p["id"] in c["desp_para"] and p["celulares"]]
        eventos = agenda_de_amanha(agora) if gente else []
        cels = despertador.celulares([x for x in home_assistant.ha_get("/states") or [] if isinstance(x, dict)], agora) if eventos else {}
        falta = eventos is None
        for p in gente if eventos else []:
            x = cels.get(p["id"])
            f = despertador.frase(x, despertador.primeiro(eventos, x["nome"], (agora.date() + timedelta(days=1)).isoformat()), c["desp_folga"], agora) if x and p["id"] not in foram else ""
            if f and notices.mandar_aviso(p["celulares"], despertador.TITULO, f, despertador.TAG, grupo=despertador.TAG, canal=despertador.CANAL):
                foram.append(p["id"])
                n += 1
            elif f:
                falta = True
    except Exception as e:  # noqa: BLE001 - o que não respondeu: tenta de novo em 10 minutos
        settings.log("Despertador de amanhã:", repr(e))
        falta = True
    store.gravar_arquivo(DESP_ARQ, json.dumps({**({} if falta else {"dia": hoje}), "tentando": t}))
    return n


# As regras em chegada.py
def _descansa_hoje(nome, dia):
    """Feriado, férias da casa ou dia sem aula na agenda? None: o CronologIA não respondeu. Sem ele, nada descansa."""
    a = next((x for x in context.APPS.lista() if x["app"] == "cronologia"), None)
    if not a:
        return False
    le = lambda f, args: context.APPS.usar(a, f, args, None, "CorrerIA", timeout=10)  # noqa: E731
    try:
        fer = (now._ler_json(le("resumo", {})) or {}).get("ferias") or {}
        if str(fer.get("de") or "9") <= dia <= str(fer.get("ate") or ""):
            return True
        if chegada.descanso((now._ler_json(le("agenda", {"de": dia, "ate": dia, "limite": 500})) or {}).get("eventos") or [], nome):
            return True
    except Exception as e:  # noqa: BLE001
        settings.log("Chegou em casa: o CronologIA não respondeu:", type(e).__name__)
        return None
    try:  # sem os Feriados ligados lá, a ferramenta recusa: não há feriado para descansar
        return dia in str(le("feriados", {"de": dia, "ate": dia}))
    except apps.ErroFerramenta:
        return False
    except Exception as e:  # noqa: BLE001
        settings.log("Chegou em casa: o CronologIA não disse os feriados:", type(e).__name__)
        return None


def saiu_tela():
    """Para a tela: o que está ligado ou aberto agora (e conta ou não) e quem está sem localização."""
    c, est = config.ler_config(), states.quadro_estados()[0]
    if not est:
        raise ValueError("O Home Assistant não respondeu. Espere um pouco e tente de novo.")
    conta = [*c["saiu_conta"], *(["aberturas"] if "chuva" in c["saiu_conta"] else [])]
    agora = [{"id": x["id"], "nome": x["nome"], "tipo": x["tipo"]} for x in saiu.coisas(est, conta)]
    nomes = {s.get("entity_id"): board_settings._nome_de(s) for s in est}
    agora += [{"id": x, "nome": nomes.get(x, x), "tipo": ""} for x in c["saiu_fora"] if x not in [a["id"] for a in agora]]  # para dar para pôr de volta
    q = SAIDA.quem() if settings.TOKEN else {"em": ["Ana"], "fora": ["Beto"], "mudas": [], "sem": []}
    return {"agora": agora, **({"sem": q["sem"], "mudas": q["mudas"], "ninguem": not (q["em"] or q["fora"] or q["mudas"])} if q else {})}


def testar_saiu(usuario):
    """O Testar no meu celular: o que o aviso diria se todos saíssem agora. Sem o botão, que não teria o que fazer."""
    eu, c = notices._meu_celular(usuario), config.ler_config()
    texto = saiu.teste(saiu.coisas(SAIDA.estados(), c["saiu_conta"], c["saiu_fora"]))
    if not notices.mandar_aviso(eu["celulares"], saiu.TITULO, texto, saiu.TAG + "-teste", grupo=saiu.TAG, canal=saiu.CANAL):
        raise ValueError("O Home Assistant não aceitou o aviso.")
    return {"ok": True, "celulares": len(eu["celulares"])}


def despertador_tela():
    """Para a tela: quem tem um celular que não conta o despertador (o iPhone, ou o sensor desligado no Android)."""
    est = states.quadro_estados()[0]
    if not est:
        raise ValueError("O Home Assistant não respondeu. Espere um pouco e tente de novo.")
    return {"sem": [p for p, x in despertador.celulares(est, datetime.now().astimezone()).items() if not x["sabe"]]}


def testar_despertador(usuario):
    """O Testar no meu celular: o que o aviso diria agora sobre amanhã."""
    eu, agora = notices._meu_celular(usuario), datetime.now().astimezone()
    try:
        eventos = agenda_de_amanha(agora)
    except Exception as e:  # noqa: BLE001 - o app fora do ar, a chave trocada
        settings.log("Despertador de amanhã:", repr(e))
        eventos = None
    if eventos is None:
        raise ValueError("O CronologIA não respondeu. Espere um pouco e tente de novo.")
    x = despertador.celulares([s for s in home_assistant.ha_get("/states") or [] if isinstance(s, dict)], agora).get(eu["id"]) or {"nome": eu["nome"], "sabe": False, "certo": True, "alarme": None, "bateria": None}
    texto = despertador.teste(x, despertador.primeiro(eventos, x["nome"], (agora.date() + timedelta(days=1)).isoformat()), config.ler_config()["desp_folga"], agora)
    if not notices.mandar_aviso(eu["celulares"], despertador.TITULO, texto, despertador.TAG + "-teste", grupo=despertador.TAG, canal=despertador.CANAL):
        raise ValueError("O Home Assistant não aceitou o aviso.")
    return {"ok": True, "celulares": len(eu["celulares"])}


def quem_recebe_urgente():
    """Com o aviso ligado (ou o do acesso estranho), {urgente: os nomes de quem administra e tem celular}, para a tela dizer aonde ele
    chega.
     Sem a resposta do Home Assistant, nada."""
    c = config.ler_config()
    if not settings.TOKEN or not (c["urgente_aviso"] or c["acesso_aviso"]):
        return {}
    try:
        return {"urgente": [p["nome"] for p in quem_administra(False)]}
    except Exception as e:  # noqa: BLE001
        settings.log("Não consegui ver quem administra:", e)
        return {}


def pessoas_do_aviso(usuario):
    """Para a tela: {pessoas: [{id, nome, celular, eu, cor?}]} ou {erro}. A `cor` é a da CronologIA (o `pessoas` do
    share/cronologia/integracao.json), achada pelo nome (pessoas_cor.py, o mesmo nos outros apps); sem achar, sem `cor`."""
    try:
        cores = pessoas_cor.ler(os.path.join(settings.SHARE_DIR, "cronologia", "integracao.json"))
        return {**quem_recebe_urgente(), "pessoas": [dict({"id": p["id"], "nome": p["nome"], "celular": bool(p["celulares"]), "eu": bool(usuario) and p["usuario"] == usuario},
                                 **({} if p["usuario"] else {"sem_login": True}),  # Sem login, a pessoa não aprova
                                 **({"cor": c} if (c := pessoas_cor.cor_de(p["nome"], cores)) else {})) for p in notices.pessoas_com_celular()]}
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
        settings.log("Não consegui ver os celulares das pessoas:", e)
        return {"erro": "Não consegui ver as pessoas da casa."}
