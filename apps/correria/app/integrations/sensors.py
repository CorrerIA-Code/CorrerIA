"""Os sensores que o app publica no Home Assistant."""
import http.client
import json
import os
import ssl
import threading
import time
import urllib.request
from datetime import datetime, timezone

from helpers.cut import cut_lines
from services import indicators
from services import rounds
from ai import house_voice
from integrations import whatsapp
from ai import mcp_server, providers, screen_chat
import context
from data import backup, store, tables
from integrations import home_assistant, whatsapp_account
from services import access_log, arrivals, config, from_phone, home_alerts, notices, public_door
import settings
from board import lines
from board import catalog
from board import feeds
from shared import sensor_lists

SUMMARY_LETTERS = 3_500  # o Home Assistant guarda até 16 KB de atributos no histórico

# Os sensores no Home Assistant (Configurações › Integrações › Sensores; vem desligado): quantos dias faltam para o certificado de /ssl
# vencer (se o Duck DNS não renova, o WhatsApp e o conector param), se o WhatsApp está conectado e os da casa, que o CorrerIA junta dos
# apps. Publicados quando mudam e a cada 15 minutos; desligado, saem do Home Assistant.
ALL_SENSORS = ("sensor.correria_certificado", "binary_sensor.correria_whatsapp", "sensor.correria_hoje_nos_apps",
            "sensor.correria_saude_da_casa", "sensor.correria_rondas_atrasadas", "sensor.correria_resumo_do_dia")
CHECK_SENSORS = 5 * 60  # A cada 5 minutos, se o Home Assistant reiniciou (o sensor sumiu), manda tudo de novo
CHECK_EVERY = 30 * 60
_sensors = {"sig": None, "em": 0.0, "erro": False}
_sensors_lock = threading.Lock()


def certificate_validity(full_path):
    """Quando vence o certificado (o primeiro do arquivo: o do endereço) e para quem é, ou (None, "")."""
    try:
        d = ssl._ssl._test_decode_cert(full_path)  # noqa: SLF001  (só biblioteca padrão: o ssl lê o PEM sem abrir conexão)
        names = [v for k, v in d.get("subjectAltName") or () if k == "DNS"]
        return datetime.fromtimestamp(ssl.cert_time_to_seconds(d["notAfter"]), timezone.utc), (names[0] if names else "")
    except (OSError, ssl.SSLError, KeyError, ValueError):
        return None, ""


def valid_sensors(c):
    """O do WhatsApp só com o
    WhatsApp e a IA, que é quem responde, ligados; o do certificado com o WhatsApp ou o conector MCP (os dois usam a porta pública, com o certificado)."""
    wa = config.wa_enabled(c)
    # Os da casa com algum app ligado ao CorrerIA; o das rondas com as Rondas; o do resumo com o Resumo do dia
    has_app = bool(context.APPS.item_list())
    return [x for x, is_valid in (("sensor.correria_certificado", wa or c["mcp"]), ("binary_sensor.correria_whatsapp", wa and c["ia_on"]),
                              ("sensor.correria_hoje_nos_apps", has_app), ("sensor.correria_saude_da_casa", has_app),
                              ("sensor.correria_rondas_atrasadas", has_app and config.enabled_rounds()),
                              ("sensor.correria_resumo_do_dia", bool(c["resumo"] and c["ia_on"]))) if is_valid]


def _from_all(rows, n):
    """Até n linhas, na ordem delas, uma de cada app por vez: um app com o dia cheio não deixa os outros de fora."""
    occasion = {}
    for l in rows:
        occasion.setdefault(l["app"], []).append(l)
    they_stay = sorted((i, j) for j, ls in enumerate(occasion.values()) for i in range(len(ls)))[:n]
    return [l for j, ls in enumerate(occasion.values()) for i, l in enumerate(ls) if (i, j) in they_stay]


def home_sensors(c, valid_items):
    """o Hoje nos apps (o que pede atenção hoje: atrasado ou de hoje), a Saúde da
     casa (a nota de 0 a 100), as rondas atrasadas e o Resumo do dia (a hora do último, com o texto). Só os que valem."""
    out = {}
    if "sensor.correria_hoje_nos_apps" in valid_items:
        names = {a["app"]: a["nome"] for a in context.APPS.item_list()}
        # As vacinas e os documentos de cada um ficam nas telas daqui: o sensor aparece para todo mundo que abre o Home Assistant
        read_set = catalog.now_with_visit(feeds.apps_board() or {}, catalog.FAMILY_KIND)
        rows = [dict(l, app=names.get(app, app)) for app, v in read_set.items() if not app.startswith(("casa:", "correria:"))
                  for l in (v or {}).get("linhas") or [] if l.get("tom") in ("atrasado", "hoje")]
        by_app = {}
        for l in rows:
            by_app[l["app"]] = by_app.get(l["app"], 0) + 1
        out["sensor.correria_hoje_nos_apps"] = {"state": len(rows), "attributes": {
            "friendly_name": "CorrerIA: hoje nos módulos", "unit_of_measurement": "itens", "state_class": "measurement", "icon": "mdi:calendar-alert",
            "atrasadas": sum(1 for l in rows if l["tom"] == "atrasado"), "por_app": by_app,
            "sem_resposta": sorted((read_set.get("correria:mudos") or {}).values()),  # o porquê de o número ter caído
            "itens": [{"app": l["app"], "texto": l["texto"], "detalhe": l.get("detalhe") or "", "tom": l["tom"]} for l in _from_all(rows, 20)]}}
    if "sensor.correria_saude_da_casa" in valid_items:
        t = feeds.home_board(wait=True) or {}
        s, muted_list = (indicators.health(t.get("apps") or []), indicators.muted_list(t)) if isinstance(t, dict) else (None, [])
        sentence = [s["frase"]] if s and (s["linhas"] or not muted_list) else []  # Com um app sem responder, «Nada pede atenção agora» não vale
        sentence += [f"{lines.did_not_answer(muted_list)}."] if muted_list else []
        out["sensor.correria_saude_da_casa"] = {"state": s["nota"] if s else "unknown", "attributes": {
            "friendly_name": "CorrerIA: saúde da casa", "unit_of_measurement": "%", "state_class": "measurement", "icon": "mdi:home-heart",
            "frase": " ".join(sentence) or None, "sem_resposta": muted_list, "piores": [{"app": x["nome"], "titulo": x["titulo"], "valor": x["valor"]} for x in (s or {}).get("linhas") or []],
            "por_app": {p["nome"]: p["ruins"] for p in (s or {}).get("apps") or []}}}
    if "sensor.correria_rondas_atrasadas" in valid_items:
        behind = settings.STATE.get("rondas_atrasadas") or []
        out["sensor.correria_rondas_atrasadas"] = {"state": len(behind), "attributes": sensor_lists.fit({
            "friendly_name": "CorrerIA: rondas atrasadas", "unit_of_measurement": "rondas", "state_class": "measurement", "icon": "mdi:compass-outline",
            "itens": [{"ronda": a.get("nome") or rounds.ROUNDS.get(a.get("ronda", "casa"), {}).get("nome") or "Ronda", "onde": a.get("onde") or "",
                       "dias": a.get("dias"), "prazo": a.get("prazo")} for a in behind]}, "itens", tables.service_sizes())}
    if "sensor.correria_resumo_do_dia" in valid_items:
        r = store.read_json(notices.SUMMARIES_FILE)
        out["sensor.correria_resumo_do_dia"] = {"state": r.get("em") or "unknown", "attributes": {
            "friendly_name": "CorrerIA: resumo do dia", "device_class": "timestamp", "icon": "mdi:text-box-outline",
            "texto": cut_lines(r.get("texto"), SUMMARY_LETTERS, "O resto está na Conversa.") or None}}
    return out


def sensor_states(now=None):
    now = now or datetime.now(timezone.utc)
    c = config.load_config()
    cc = public_door.certificate()
    due, domain = certificate_validity(cc[0]) if cc else (None, "")
    days = (due - now).days if due else None
    cert = {"state": days if due else "unknown", "attributes": {
        "friendly_name": "CorrerIA: certificado", "unit_of_measurement": "d", "device_class": "duration",
        "icon": "mdi:certificate-outline" if days is None or days > 14 else "mdi:certificate",
        "vence": due.astimezone().isoformat(timespec="minutes") if due else None, "dominio": domain or None,
        "arquivo": os.path.basename(cc[0]) if cc else None}}
    is_ready = bool(c["numero_id"] and c["token"] and c["segredo"])
    on = is_ready and config.wa_enabled(c) and bool(settings.STATE["conta"])
    error = "" if on else ("Falta configurar o WhatsApp." if not is_ready else settings.STATE.get("conta_erro") or "Ainda não conferido.")
    wpp = {"state": "on" if on else "off", "attributes": {
        "friendly_name": "CorrerIA: WhatsApp", "device_class": "connectivity", "icon": "mdi:whatsapp",
        "nome": (settings.STATE["conta"] or {}).get("nome") or None, "respondendo": on and c["ligado"], "erro": error or None,
        "conferido_em": settings.STATE["conta_em"], "ultima_mensagem": settings.STATE["ultimo_webhook"]}}
    valid_items = valid_sensors(c)
    return {**{k: v for k, v in (("sensor.correria_certificado", cert), ("binary_sensor.correria_whatsapp", wpp)) if k in valid_items},
            **home_sensors(c, valid_items)}


def publish_app_sensors(force=False):
    if not settings.TOKEN:
        return
    with _sensors_lock:
        c = config.load_config()
        if not c["sensores"]:
            return
        bodies = sensor_states()
        sig = json.dumps(bodies, sort_keys=True)
        if not force and sig == _sensors["sig"] and time.time() - _sensors["em"] < 900:
            return
        try:
            # O que deixou de valer (o WhatsApp ou o conector desligado) sai do Home Assistant. O «pub» precisa nascer aqui, fora do if: com
            # todos os sensores valendo, o if não roda, e o add de baixo daria KeyError
            pub = _sensors.setdefault("pub", set(ALL_SENSORS))
            for ent in ALL_SENSORS:
                if ent not in bodies and ent in pub:
                    _remove_sensor(ent)
                    pub.discard(ent)
            for ent, body in bodies.items():
                home_assistant.ha_post("/states/" + ent, body)
                pub.add(ent)
            _sensors.update(sig=sig, em=time.time(), erro=False)
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
            if not _sensors["erro"]:
                settings.log("Sensores:", e)
            _sensors.update(sig=None, erro=True)


def _remove_sensor(ent):
    req = urllib.request.Request(settings.HA_API + "/states/" + ent, method="DELETE", headers={"Authorization": f"Bearer {settings.TOKEN}"})
    try:
        urllib.request.urlopen(req, timeout=10).read()
    except (urllib.error.URLError, http.client.HTTPException, OSError):
        pass  # já não existia, ou o Home Assistant está fora: some no próximo reinício


def remove_app_sensors():
    if not settings.TOKEN:
        return
    with _sensors_lock:
        _sensors.update(sig=None, em=0.0, pub=set())
        for ent in ALL_SENSORS:
            _remove_sensor(ent)


def sensors_iteration(now=None):
    """Uma volta do laço (a cada minuto): confere a conta na Meta a cada 30 minutos e publica o que mudou; desligado, tira
    os sensores uma vez (os que ficaram de quando estava ligado)."""
    c = config.load_config()
    if not c["sensores"]:
        if _sensors["sig"] is not False:
            remove_app_sensors()
            _sensors["sig"] = False
        return
    if _sensors["sig"] is False:
        _sensors["sig"] = None
    now = now or time.time()
    if config.wa_enabled(c) and c["ia_on"] and c["numero_id"] and c["token"] and c["segredo"] and now - _sensors.get("conferido", 0.0) >= CHECK_EVERY:
        _sensors["conferido"] = now
        try:
            whatsapp_account.check_account()
        except (whatsapp.WhatsAppError, urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
            settings.STATE.update(conta=None, conta_erro=str(e) or "Sem resposta da Meta.", conta_em=settings.now_iso())
    # o Home Assistant que reiniciou esquece os sensores; a cada 5 minutos, um deles sumido (404) manda todos de novo na hora, sem esperar
    # os 15 minutos
    force = False
    pub = _sensors.get("pub") or set()
    if settings.TOKEN and pub and now - _sensors.get("visto", 0.0) >= CHECK_SENSORS:
        _sensors["visto"] = now
        try:
            home_assistant.ha_get("/states/" + sorted(pub)[0])
        except urllib.error.HTTPError as e:
            force = e.code == 404
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError):
            pass  # fora do ar: a volta seguinte vê
    publish_app_sensors(force)


def sensors_loop():
    back = 0
    while True:
        try:
            sensors_iteration()
        except Exception as e:  # noqa: BLE001
            settings.log("Sensores:", e)
        try:  # Uma vez por dia, no horário escolhido, o aviso no celular de quem recebe
            notices.notify_rounds()
        except Exception as e:  # noqa: BLE001
            settings.log("Aviso das rondas:", e)
        try:  # O Resumo do dia e o da semana, no horário deles
            notices.notify_summary()
        except Exception as e:  # noqa: BLE001
            settings.log("Resumo:", e)
        if back % 60 == 0:  # De hora em hora, os cômodos sem ronda há tempo demais
            try:
                notices.check_rounds()
            except Exception as e:  # noqa: BLE001
                settings.log("Rondas:", e)
        if back % 60 == 1:  # Um minuto depois de abrir e de hora em hora, o backup da semana
            try:
                backup.auto_backup()
                store.DATABASE.daily_backup()
            except Exception as e:  # noqa: BLE001
                settings.log("Criar backup sozinho:", e)
        if back % 60 == 0:  # Ao ligar e de hora em hora, a lista de modelos do Google e da Anthropic, sem segurar o resto
            threading.Thread(target=providers.check_models, args=(back == 0,), daemon=True).start()
        if back % 60 == 3:  # As tabelas que mudam por fora, uma vez por dia
            threading.Thread(target=tables.OTHERS.refresh, daemon=True).start()
        if back % 60 == 4 and config.load_config()["acesso_aviso"]:  # A lista de redes da Cloudflare, uma vez por semana
            threading.Thread(target=lambda: mcp_server._try(access_log.CLOUDFLARE.refresh), daemon=True).start()
        if back % 5 == 0:  # Um app que parou de responder; um app travado segura a resposta, e o resto não espera
            threading.Thread(target=home_alerts.watch_apps, daemon=True).start()
        if back % 60 == 2:  # Dois minutos depois de abrir e de hora em hora, a correção urgente do Home Assistant
            threading.Thread(target=home_alerts.check_urgent, daemon=True).start()
        mcp_server._try(home_alerts.notify_alarm_clock)
        if settings.TOKEN and config.load_config()["saiu_aviso"]:  # De minuto em minuto, quem está em casa
            threading.Thread(target=home_alerts.EXIT.back, daemon=True).start()
        if settings.TOKEN and (cc := config.load_config())["chegada_on"] and cc["chegadas"]:  # De minuto em minuto, só perto da hora de cada um
            threading.Thread(target=lambda: mcp_server._try(arrivals.ARRIVALS.back), daemon=True).start()
        mcp_server._try(home_alerts.BUTTONS.resume)  # Um botão de antes de o app reiniciar
        mcp_server._try(from_phone.listen_phone)
        mcp_server._try(lambda: mcp_server.ACCESSES.stash({house_voice.CON, *(x["id"] for x in mcp_server.AUT.connections())}))
        if back % 5 == 3:
            threading.Thread(target=lambda: mcp_server._try(home_alerts.speak_on_speakers), daemon=True).start()
        if back % 60 == 0:  # De hora em hora (e ao começar), as conversas velhas saem
            try:
                store.move_to_rows()  # os de uma versão anterior que voltou sozinha
                screen_chat.clear_stale_conversations()
            except Exception as e:  # noqa: BLE001
                settings.log("Conversas velhas:", e)
        back += 1
        time.sleep(60)
