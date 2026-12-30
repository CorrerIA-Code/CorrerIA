"""Os avisos da casa: o app que parou, a correção urgente, a saída, as caixas de som e o despertador."""
from shared.late_call import after
from shared import admin_only
from shared import misnamed_files
import http.client
import json
import os
from shared import people_colors
import time
import urllib.request
from datetime import datetime, timedelta

from integrations import ha_alerts
from integrations import apps
from services import approvals
from services import notice_buttons
from integrations import house_speakers
from services import arrival_rules
from services import alarm_clock
from shared import ws_ha
from services import rounds
from services import last_one_out
from services import app_watch
from ai import mcp_server
import context
from data import store
from integrations import home_assistant
from services import config, notices, state
import settings
from board import settings as board_settings
from board import states
from board import now

# ---------- O app da família que parou de responder (app_watch.py) ----------
WATCHMAN = app_watch.AppWatcher(os.path.join(settings.DATA_DIR, "apps_parados.json"), settings.log)


def _bell(service, **data):
    """Um aviso do sino do Home Assistant (create ou dismiss): foi aceito?"""
    try:
        home_assistant.ha_post("/services/persistent_notification/" + service, data)
        return True
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
        settings.log("Home Assistant:", e)
        return False


def watch_apps():
    """A cada 5 minutos (e quando a chave muda): quem respondeu agora. Com um app travado, a resposta demora: a chave é lida de
    novo depois dela."""
    if not settings.TOKEN:
        return None
    remove = lambda app: _bell("dismiss", notification_id=f"correria_parado_{app}")  # noqa: E731
    try:
        if config.load_config()["avisa_parado"]:
            responses = context.TOOL_DEF.they_answer()
            if config.load_config()["avisa_parado"]:
                return WATCHMAN.check(responses, lambda app, text: _bell("create", notification_id=f"correria_parado_{app}", title="CorrerIA", message=text), remove)
        WATCHMAN.stop(remove)
    except Exception as e:  # noqa: BLE001
        settings.log("Módulos parados:", e)
    return None


# A versão da casa contra as duas listas oficiais (ha_alerts.py), lidas uma vez por dia, e só com o aviso ligado ou com o quadro Casa em dia na tela
ALERTAS_ARQ = os.path.join(settings.DATA_DIR, "alertas_ha.json")
misnamed_files.take_back(ALERTAS_ARQ, os.path.join(settings.DATA_DIR, "ha_alerts.json"), lambda old, new: {**old, **new}, log=settings.log)
HA_ALERTS = ha_alerts.Alerts(ALERTAS_ARQ, settings.log)
URGENT_TITLE = "⚠️ Atualize o Home Assistant hoje"
_ha_version = {"t": 0.0, "v": ""}


def ha_version(force=False):
    """A versão do Home Assistant da casa, guardada por 5 minutos; sem a resposta dele, vazio (e nada se diz dela)."""
    if force or time.time() - _ha_version["t"] >= 300:
        try:
            v = str((home_assistant.ha_get("/config") or {}).get("version") or "")
        except Exception as e:  # noqa: BLE001 (o Home Assistant reiniciando)
            settings.log(f"Correção urgente do Home Assistant: não consegui ver a versão da casa ({e})")
            v = ""
        _ha_version.update(t=time.time(), v=v)
    return _ha_version["v"]


def urgent_fix(force=False):
    """{corrigido, seguranca} da correção grave que falta na versão da casa, ou None. Não sai para a internet: vale o que o
    check_urgent leu."""
    v = ha_version(force) if settings.TOKEN else ""
    return HA_ALERTS.to(v) if v else None


def urgent_stale_since():
    """Desde que dia o app não consegue ler as listas, com o aviso ou o quadro ligado; vazio com tudo em dia."""
    return HA_ALERTS.stale_since() if settings.TOKEN and _urgent_is_used(config.load_config()) else ""


def who_manages(force=True):
    """As pessoas da casa que administram o Home Assistant e têm celular, [{nome, celulares…}]."""
    users = ws_ha.ask(settings.HA_WS, settings.TOKEN, {"type": "config/auth/list"})
    return [p for p in notices.people_with_phone(force) if p["usuario"] and p["celulares"] and admin_only.manages(lambda _: users, p["usuario"])]


def notify_urgent(u):
    """O aviso no celular de quem administra; diz se algum recebeu. O toque abre as Atualizações do Home Assistant."""
    try:
        targets = [cel for p in who_manages() for cel in p["celulares"]]
    except Exception as e:  # noqa: BLE001
        settings.log("Correção urgente do Home Assistant: não consegui ver quem administra:", e)
        return False
    return bool(notices.send_notice(list(dict.fromkeys(targets)), URGENT_TITLE, ha_alerts.sentence(u), "correria-urgente", group="correria-urgente", channel="Correção urgente", screen="/config/updates"))


def _urgent_is_used(c):
    return c["urgente_aviso"] or c["quadros_on"] and any(l["ligada"] and l.get("pronta") == "casa_em_dia" for l in c["quadro"]["listas"])


def check_urgent():
    """De hora em hora (e ao ligar o aviso), num fio: lê as listas com mais de um dia e avisa uma vez de cada correção."""
    c = config.load_config()
    if not settings.TOKEN or not _urgent_is_used(c):
        return
    HA_ALERTS.check()
    if config.load_config()["urgente_aviso"]:
        u = urgent_fix(True)
        HA_ALERTS.notify(u, lambda: notify_urgent(u))


# As regras em last_one_out.py
EXIT = last_one_out.LastOneOut(os.path.join(settings.DATA_DIR, "saiu.json"), options=after(config, "load_config"), folks=lambda: home_assistant.by_model(last_one_out.FOLKS, last_one_out.of_states),
                   states=lambda: [s for s in home_assistant.ha_get("/states") or [] if isinstance(s, dict)], forecast=after(states, "rain_forecast"), people_list=lambda: notices.people_with_phone(True),
                   do_send=lambda cel, body: mcp_server.send_for_approval(cel, body, last_one_out.CHANNEL), delete=lambda lights: home_assistant.ha_post("/services/light/turn_off", {"entity_id": lights}),
                   listen=lambda *a: ws_ha.listen(settings.HA_WS, settings.TOKEN, approvals.EVENT, *a), url=after(state, "shortcut"), log=settings.log)


# As caixas e o que elas falam, em house_speakers.py
SPEAKERS = house_speakers.Speakers(os.path.join(settings.DATA_DIR, "caixas.json"), options=after(config, "load_config"), states=lambda: home_assistant.ha_get("/states") or [],
                       registry=lambda: ws_ha.ask(settings.HA_WS, settings.TOKEN, {"type": "config/entity_registry/list"}) or [],
                       devices=lambda: ws_ha.ask(settings.HA_WS, settings.TOKEN, {"type": "config/device_registry/list"}) or [],
                       engines=lambda: (ws_ha.ask(settings.HA_WS, settings.TOKEN, {"type": "tts/engine/list", "language": "pt-BR", "country": "BR"}) or {}).get("providers") or [],
                       call_fn=lambda service, body: home_assistant.ha_post("/services/" + service, body, timeout=30), log=settings.log)
# Os botões dos avisos que esperam a resposta por dias (notice_buttons.py); cada assunto registra o dele no BOTOES.fazer
BUTTONS = notice_buttons.Buttons(os.path.join(settings.DATA_DIR, "botoes.json"), listen=lambda *a: ws_ha.listen(settings.HA_WS, settings.TOKEN, approvals.EVENT, *a), log=settings.log)
SAMPLE_SPEAKERS = {"caixas": [{"id": "notify.echo_da_cozinha_speak", "nome": "Echo da cozinha", "tipo": "alexa", "sino": "notify.echo_da_cozinha_announce"},
                             {"id": "media_player.caixa_da_sala", "nome": "Caixa da sala", "tipo": "voz"},
                             {"id": "media_player.som_do_quintal", "nome": "Som do quintal", "tipo": "voz", "outra": True}], "voz": ("tts.exemplo", "pt-BR")}


def cronologia_now():
    """As linhas do «agora» do CronologIA, ou None sem ele (desligado, de antes ou fora do ar)."""
    a = next((x for x in context.APPS.item_list() if x["app"] == "cronologia"), None)
    try:
        if a and any(f["nome"] == "agora" for f in context.APPS.tools(a)["ferramentas"]):
            v = now._read_json(context.APPS.use(a, "agora", {}, None, "CorrerIA", timeout=8))
            return v["linhas"] if isinstance(v, dict) and isinstance(v.get("linhas"), list) else None
    except Exception as e:  # noqa: BLE001
        settings.log("Falar nas caixas: o CronologIA não respondeu:", e)
    return None


def speak_on_speakers():
    """De 5 em 5 minutos: o remédio que passou da hora e, uma vez por dia, a ronda atrasada."""
    c = config.load_config()
    if not settings.TOKEN or not c["falar_on"]:
        return
    if SPEAKERS.speech("remedio"):
        rows = cronologia_now()
        if rows is not None:
            SPEAKERS.medicines(rows)
    if config.enabled_rounds(c) and any(c["ronda_prazos"].values()):
        SPEAKERS.late_round(c["ronda_hora"], lambda: notices.notice_text(notices.check_rounds()))


def round_ended(rid, where, person):
    """Uma ronda concluída, na tela ou no WhatsApp: a lista das atrasadas se refaz, e as caixas contam o resultado."""
    behind = notices.check_rounds()
    if settings.TOKEN:
        SPEAKERS.say("ronda", house_speakers.round_sentence(rounds.ROUNDS[rid]["nome"], where, str((person or {}).get("nome") or ""), list(dict.fromkeys(a["onde"] or a.get("nome") or "" for a in behind))))


def speakers_screen():
    """GET /api/caixas: as caixas da casa, se há voz para as que não são Echo, e o que dá para falar com o que está ligado."""
    try:
        v = SPEAKERS.view(True) if settings.TOKEN else SAMPLE_SPEAKERS if settings.DEV else {"caixas": [], "voz": None}
    except Exception as e:  # noqa: BLE001
        settings.log("Falar nas caixas:", e)
        raise ValueError("O Home Assistant não respondeu. Espere um pouco e tente de novo.") from e
    c = config.load_config()
    can = [t for t, of_it in (("remedio", any(a["app"] == "cronologia" for a in context.APPS.item_list())), ("ronda", config.enabled_rounds(c)), ("ronda_atrasada", config.enabled_rounds(c) and any(c["ronda_prazos"].values()))) if of_it]
    return {"caixas": [{"id": x["id"], "nome": x["nome"], "tipo": x["tipo"], "sino": bool(x.get("sino")), "fora": bool(x.get("fora")), "outra": bool(x.get("outra"))} for x in v["caixas"]], "voz": bool(v["voz"]), "pode": can}


# O Despertador de amanhã; as regras em alarm_clock.py
WAKE_FILE = os.path.join(settings.DATA_DIR, "despertador.json")  # o dia do último aviso e quem já recebeu


def tomorrow_calendar(current):
    """Os compromissos de amanhã do CronologIA; None sem ele, ou sem a resposta."""
    a = next((x for x in context.APPS.item_list() if x["app"] == "cronologia"), None)
    day = (current.date() + timedelta(days=1)).isoformat()
    v = now._read_json(context.APPS.use(a, "agenda", {"de": day, "ate": day, "limite": 500}, None, "CorrerIA", timeout=10)) if a else None
    return v["eventos"] if isinstance(v, dict) and isinstance(v.get("eventos"), list) else None


def notify_alarm_clock(current=None):
    """Na véspera, no Horário (e por mais 2 horas, se o Home Assistant ou o CronologIA não respondem): um aviso por pessoa de Quem recebe."""
    c, current = config.load_config(), current or datetime.now().astimezone()
    today, passed = current.date().isoformat(), current.hour * 60 + current.minute - int(c["desp_hora"][:2]) * 60 - int(c["desp_hora"][3:])
    if not settings.TOKEN or not c["desp_on"] or not c["desp_para"] or not 0 <= passed < alarm_clock.DIALOG:
        return None
    d = store.read_json(WAKE_FILE)
    if d.get("dia") == today:
        return None
    t = notices.attempt(d.get("tentando"), current)
    if not t:
        return None
    were, missing, n = t.setdefault("foram", []), False, 0
    try:
        folks = [p for p in notices.people_with_phone(True) if p["id"] in c["desp_para"] and p["celulares"]]
        events = tomorrow_calendar(current) if folks else []
        cels = alarm_clock.phones([x for x in home_assistant.ha_get("/states") or [] if isinstance(x, dict)], current) if events else {}
        missing = events is None
        for p in folks if events else []:
            x = cels.get(p["id"])
            f = alarm_clock.sentence(x, alarm_clock.first(events, x["nome"], (current.date() + timedelta(days=1)).isoformat()), c["desp_folga"], current) if x and p["id"] not in were else ""
            if f and notices.send_notice(p["celulares"], alarm_clock.TITLE, f, alarm_clock.TAG, group=alarm_clock.TAG, channel=alarm_clock.CHANNEL):
                were.append(p["id"])
                n += 1
            elif f:
                missing = True
    except Exception as e:  # noqa: BLE001 - o que não respondeu: tenta de novo em 10 minutos
        settings.log("Despertador de amanhã:", repr(e))
        missing = True
    store.write_file(WAKE_FILE, json.dumps({**({} if missing else {"dia": today}), "tentando": t}))
    return n


# As regras em arrival_rules.py
def _rests_today(name, day):
    """Feriado, férias da casa ou dia sem aula na agenda? None: o CronologIA não respondeu. Sem ele, nada descansa."""
    a = next((x for x in context.APPS.item_list() if x["app"] == "cronologia"), None)
    if not a:
        return False
    le = lambda f, args: context.APPS.use(a, f, args, None, "CorrerIA", timeout=10)  # noqa: E731
    try:
        hol = (now._read_json(le("resumo", {})) or {}).get("ferias") or {}
        if str(hol.get("de") or "9") <= day <= str(hol.get("ate") or ""):
            return True
        if arrival_rules.rest_break((now._read_json(le("agenda", {"de": day, "ate": day, "limite": 500})) or {}).get("eventos") or [], name):
            return True
    except Exception as e:  # noqa: BLE001
        settings.log("Chegou em casa: o CronologIA não respondeu:", type(e).__name__)
        return None
    try:  # sem os Feriados ligados lá, a ferramenta recusa: não há feriado para descansar
        return day in str(le("feriados", {"de": day, "ate": day}))
    except apps.ToolError:
        return False
    except Exception as e:  # noqa: BLE001
        settings.log("Chegou em casa: o CronologIA não disse os feriados:", type(e).__name__)
        return None


def screen_left():
    """Para a tela: o que está ligado ou aberto agora (e conta ou não) e quem está sem localização."""
    c, est = config.load_config(), states.board_states()[0]
    if not est:
        raise ValueError("O Home Assistant não respondeu. Espere um pouco e tente de novo.")
    account = [*c["saiu_conta"], *(["aberturas"] if "chuva" in c["saiu_conta"] else [])]
    current = [{"id": x["id"], "nome": x["nome"], "tipo": x["tipo"]} for x in last_one_out.things(est, account)]
    names = {s.get("entity_id"): board_settings._name_of(s) for s in est}
    current += [{"id": x, "nome": names.get(x, x), "tipo": ""} for x in c["saiu_fora"] if x not in [a["id"] for a in current]]  # para dar para pôr de volta
    q = EXIT.who() if settings.TOKEN else {"em": ["Ana"], "fora": ["Beto"], "mudas": [], "sem": []}
    return {"agora": current, **({"sem": q["sem"], "mudas": q["mudas"], "ninguem": not (q["em"] or q["fora"] or q["mudas"])} if q else {})}


def testar_saiu(user_id):
    """O Testar no meu celular: o que o aviso diria se todos saíssem agora. Sem o botão, que não teria o que fazer."""
    me, c = notices._my_phone(user_id), config.load_config()
    text = last_one_out.teste(last_one_out.things(EXIT.states(), c["saiu_conta"], c["saiu_fora"]))
    if not notices.send_notice(me["celulares"], last_one_out.TITLE, text, last_one_out.TAG + "-teste", group=last_one_out.TAG, channel=last_one_out.CHANNEL):
        raise ValueError("O Home Assistant não aceitou o aviso.")
    return {"ok": True, "celulares": len(me["celulares"])}


def wake_alarm_screen():
    """Para a tela: quem tem um celular que não conta o despertador (o iPhone, ou o sensor desligado no Android)."""
    est = states.board_states()[0]
    if not est:
        raise ValueError("O Home Assistant não respondeu. Espere um pouco e tente de novo.")
    return {"sem": [p for p, x in alarm_clock.phones(est, datetime.now().astimezone()).items() if not x["sabe"]]}


def testar_despertador(user_id):
    """O Testar no meu celular: o que o aviso diria agora sobre amanhã."""
    me, current = notices._my_phone(user_id), datetime.now().astimezone()
    try:
        events = tomorrow_calendar(current)
    except Exception as e:  # noqa: BLE001 - o app fora do ar, a chave trocada
        settings.log("Despertador de amanhã:", repr(e))
        events = None
    if events is None:
        raise ValueError("O CronologIA não respondeu. Espere um pouco e tente de novo.")
    x = alarm_clock.phones([s for s in home_assistant.ha_get("/states") or [] if isinstance(s, dict)], current).get(me["id"]) or {"nome": me["nome"], "sabe": False, "certo": True, "alarme": None, "bateria": None}
    text = alarm_clock.teste(x, alarm_clock.first(events, x["nome"], (current.date() + timedelta(days=1)).isoformat()), config.load_config()["desp_folga"], current)
    if not notices.send_notice(me["celulares"], alarm_clock.TITLE, text, alarm_clock.TAG + "-teste", group=alarm_clock.TAG, channel=alarm_clock.CHANNEL):
        raise ValueError("O Home Assistant não aceitou o aviso.")
    return {"ok": True, "celulares": len(me["celulares"])}


def who_receives_urgent():
    """Com o aviso ligado (ou o do acesso estranho), {urgente: os nomes de quem administra e tem celular}, para a tela dizer aonde ele
    chega.
     Sem a resposta do Home Assistant, nada."""
    c = config.load_config()
    if not settings.TOKEN or not (c["urgente_aviso"] or c["acesso_aviso"]):
        return {}
    try:
        return {"urgente": [p["nome"] for p in who_manages(False)]}
    except Exception as e:  # noqa: BLE001
        settings.log("Não consegui ver quem administra:", e)
        return {}


def people_of_notice(user_id):
    """Para a tela: {pessoas: [{id, nome, celular, eu, cor?}]} ou {erro}. A `cor` é a da CronologIA (o `pessoas` do
    share/cronologia/integracao.json), achada pelo nome (people_colors.py, o mesmo nos outros apps); sem achar, sem `cor`."""
    try:
        colors = people_colors.read(os.path.join(settings.SHARE_DIR, "cronologia", "integracao.json"))
        return {**who_receives_urgent(), "pessoas": [dict({"id": p["id"], "nome": p["nome"], "celular": bool(p["celulares"]), "eu": bool(user_id) and p["usuario"] == user_id},
                                 **({} if p["usuario"] else {"sem_login": True}),  # Sem login, a pessoa não aprova
                                 **({"cor": c} if (c := people_colors.color_of(p["nome"], colors)) else {})) for p in notices.people_with_phone()]}
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
        settings.log("Não consegui ver os celulares das pessoas:", e)
        return {"erro": "Não consegui ver as pessoas da casa."}
