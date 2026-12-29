"""Os sensores que o app publica no Home Assistant."""
import http.client
import json
import os
import ssl
import threading
import time
import urllib.request
from datetime import datetime, timezone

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
from board import feeds

# Os sensores no Home Assistant (Configurações › Integrações › Sensores; vem desligado): quantos dias faltam para o certificado de /ssl
# vencer (se o Duck DNS não renova, o WhatsApp e o conector param), se o WhatsApp está conectado e os da casa, que o CorrerIA junta dos
# apps. Publicados quando mudam e a cada 15 minutos; desligado, saem do Home Assistant.
SENSORES = ("sensor.correria_certificado", "binary_sensor.correria_whatsapp", "sensor.correria_hoje_nos_apps",
            "sensor.correria_saude_da_casa", "sensor.correria_rondas_atrasadas", "sensor.correria_resumo_do_dia")
CONFERIR_SENSORES = 5 * 60  # A cada 5 minutos, se o Home Assistant reiniciou (o sensor sumiu), manda tudo de novo
CONFERIR_A_CADA = 30 * 60
_sensores = {"sig": None, "em": 0.0, "erro": False}
_sensores_trava = threading.Lock()


def validade_certificado(caminho):
    """Quando vence o certificado (o primeiro do arquivo: o do endereço) e para quem é, ou (None, "")."""
    try:
        d = ssl._ssl._test_decode_cert(caminho)  # noqa: SLF001  (só biblioteca padrão: o ssl lê o PEM sem abrir conexão)
        nomes = [v for k, v in d.get("subjectAltName") or () if k == "DNS"]
        return datetime.fromtimestamp(ssl.cert_time_to_seconds(d["notAfter"]), timezone.utc), (nomes[0] if nomes else "")
    except (OSError, ssl.SSLError, KeyError, ValueError):
        return None, ""


def sensores_validos(c):
    """O do WhatsApp só com o
    WhatsApp ligado; o do certificado com o WhatsApp ou o conector MCP (os dois usam a porta pública, com o certificado)."""
    wa = config.wa_ligado(c)
    # Os da casa com algum app ligado ao CorrerIA; o das rondas com as Rondas; o do resumo com o Resumo do dia
    tem_app = bool(context.APPS.lista())
    return [x for x, vale in (("sensor.correria_certificado", wa or c["mcp"]), ("binary_sensor.correria_whatsapp", wa),
                              ("sensor.correria_hoje_nos_apps", tem_app), ("sensor.correria_saude_da_casa", tem_app),
                              ("sensor.correria_rondas_atrasadas", tem_app and config.rondas_ligadas()),
                              ("sensor.correria_resumo_do_dia", bool(c["resumo"] and c["ia_on"]))) if vale]


def _de_todos(linhas, n):
    """Até n linhas, na ordem delas, uma de cada app por vez: um app com o dia cheio não deixa os outros de fora."""
    vez = {}
    for l in linhas:
        vez.setdefault(l["app"], []).append(l)
    ficam = sorted((i, j) for j, ls in enumerate(vez.values()) for i in range(len(ls)))[:n]
    return [l for j, ls in enumerate(vez.values()) for i, l in enumerate(ls) if (i, j) in ficam]


def sensores_da_casa(c, validos):
    """o Hoje nos apps (o que pede atenção hoje: atrasado ou de hoje), a Saúde da
     casa (a nota de 0 a 100), as rondas atrasadas e o Resumo do dia (a hora do último, com o texto). Só os que valem."""
    out = {}
    if "sensor.correria_hoje_nos_apps" in validos:
        nomes = {a["app"]: a["nome"] for a in context.APPS.lista()}
        lidos = feeds.quadro_apps() or {}
        linhas = [dict(l, app=nomes.get(app, app)) for app, v in lidos.items() if not app.startswith(("casa:", "correria:"))
                  for l in (v or {}).get("linhas") or [] if l.get("tom") in ("atrasado", "hoje")]
        por_app = {}
        for l in linhas:
            por_app[l["app"]] = por_app.get(l["app"], 0) + 1
        out["sensor.correria_hoje_nos_apps"] = {"state": len(linhas), "attributes": {
            "friendly_name": "CorrerIA: hoje nos módulos", "unit_of_measurement": "itens", "state_class": "measurement", "icon": "mdi:calendar-alert",
            "atrasadas": sum(1 for l in linhas if l["tom"] == "atrasado"), "por_app": por_app,
            "sem_resposta": sorted((lidos.get("correria:mudos") or {}).values()),  # o porquê de o número ter caído
            "itens": [{"app": l["app"], "texto": l["texto"], "detalhe": l.get("detalhe") or "", "tom": l["tom"]} for l in _de_todos(linhas, 20)]}}
    if "sensor.correria_saude_da_casa" in validos:
        t = feeds.quadro_casa(esperar=True) or {}
        s, mudos = (indicators.saude(t.get("apps") or []), indicators.mudos(t)) if isinstance(t, dict) else (None, [])
        frase = [s["frase"]] if s and (s["linhas"] or not mudos) else []  # Com um app sem responder, «Nada pede atenção agora» não vale
        frase += [f"{lines.nao_respondeu(mudos)}."] if mudos else []
        out["sensor.correria_saude_da_casa"] = {"state": s["nota"] if s else "unknown", "attributes": {
            "friendly_name": "CorrerIA: saúde da casa", "unit_of_measurement": "%", "state_class": "measurement", "icon": "mdi:home-heart",
            "frase": " ".join(frase) or None, "sem_resposta": mudos, "piores": [{"app": x["nome"], "titulo": x["titulo"], "valor": x["valor"]} for x in (s or {}).get("linhas") or []],
            "por_app": {p["nome"]: p["ruins"] for p in (s or {}).get("apps") or []}}}
    if "sensor.correria_rondas_atrasadas" in validos:
        atras = settings.ESTADO.get("rondas_atrasadas") or []
        out["sensor.correria_rondas_atrasadas"] = {"state": len(atras), "attributes": {
            "friendly_name": "CorrerIA: rondas atrasadas", "unit_of_measurement": "rondas", "state_class": "measurement", "icon": "mdi:compass-outline",
            "itens": [{"ronda": a.get("nome") or rounds.RONDAS.get(a.get("ronda", "casa"), {}).get("nome") or "Ronda", "onde": a.get("onde") or "",
                       "dias": a.get("dias"), "prazo": a.get("prazo")} for a in atras[:30]]}}
    if "sensor.correria_resumo_do_dia" in validos:
        r = store.ler_json(notices.RESUMOS_ARQ)
        out["sensor.correria_resumo_do_dia"] = {"state": r.get("em") or "unknown", "attributes": {
            "friendly_name": "CorrerIA: resumo do dia", "device_class": "timestamp", "icon": "mdi:text-box-outline",
            "texto": (r.get("texto") or "")[:2000] or None}}
    return out


def estados_sensores(agora=None):
    agora = agora or datetime.now(timezone.utc)
    c = config.ler_config()
    cc = public_door.certificado()
    vence, dominio = validade_certificado(cc[0]) if cc else (None, "")
    dias = (vence - agora).days if vence else None
    cert = {"state": dias if vence else "unknown", "attributes": {
        "friendly_name": "CorrerIA: certificado", "unit_of_measurement": "d", "device_class": "duration",
        "icon": "mdi:certificate-outline" if dias is None or dias > 14 else "mdi:certificate",
        "vence": vence.astimezone().isoformat(timespec="minutes") if vence else None, "dominio": dominio or None,
        "arquivo": os.path.basename(cc[0]) if cc else None}}
    pronto = bool(c["numero_id"] and c["token"] and c["segredo"])
    on = pronto and config.wa_ligado(c) and bool(settings.ESTADO["conta"])
    erro = "" if on else ("Falta configurar o WhatsApp." if not pronto else settings.ESTADO.get("conta_erro") or "Ainda não conferido.")
    wpp = {"state": "on" if on else "off", "attributes": {
        "friendly_name": "CorrerIA: WhatsApp", "device_class": "connectivity", "icon": "mdi:whatsapp",
        "nome": (settings.ESTADO["conta"] or {}).get("nome") or None, "respondendo": on and c["ligado"], "erro": erro or None,
        "conferido_em": settings.ESTADO["conta_em"], "ultima_mensagem": settings.ESTADO["ultimo_webhook"]}}
    validos = sensores_validos(c)
    return {**{k: v for k, v in (("sensor.correria_certificado", cert), ("binary_sensor.correria_whatsapp", wpp)) if k in validos},
            **sensores_da_casa(c, validos)}


def publicar_sensores(forcar=False):
    if not settings.TOKEN:
        return
    with _sensores_trava:
        c = config.ler_config()
        if not c["sensores"]:
            return
        corpos = estados_sensores()
        sig = json.dumps(corpos, sort_keys=True)
        if not forcar and sig == _sensores["sig"] and time.time() - _sensores["em"] < 900:
            return
        try:
            # O que deixou de valer (o WhatsApp ou o conector desligado) sai do Home Assistant. O «pub» precisa nascer aqui, fora do if: com
            # todos os sensores valendo, o if não roda, e o add de baixo daria KeyError
            pub = _sensores.setdefault("pub", set(SENSORES))
            for ent in SENSORES:
                if ent not in corpos and ent in pub:
                    _tirar_sensor(ent)
                    pub.discard(ent)
            for ent, corpo in corpos.items():
                home_assistant.ha_post("/states/" + ent, corpo)
                pub.add(ent)
            _sensores.update(sig=sig, em=time.time(), erro=False)
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
            if not _sensores["erro"]:
                settings.log("Sensores:", e)
            _sensores.update(sig=None, erro=True)


def _tirar_sensor(ent):
    req = urllib.request.Request(settings.HA_API + "/states/" + ent, method="DELETE", headers={"Authorization": f"Bearer {settings.TOKEN}"})
    try:
        urllib.request.urlopen(req, timeout=10).read()
    except (urllib.error.URLError, http.client.HTTPException, OSError):
        pass  # já não existia, ou o Home Assistant está fora: some no próximo reinício


def remover_sensores():
    if not settings.TOKEN:
        return
    with _sensores_trava:
        _sensores.update(sig=None, em=0.0, pub=set())
        for ent in SENSORES:
            _tirar_sensor(ent)


def rodada_sensores(agora=None):
    """Uma volta do laço (a cada minuto): confere a conta na Meta a cada 30 minutos e publica o que mudou; desligado, tira
    os sensores uma vez (os que ficaram de quando estava ligado)."""
    c = config.ler_config()
    if not c["sensores"]:
        if _sensores["sig"] is not False:
            remover_sensores()
            _sensores["sig"] = False
        return
    if _sensores["sig"] is False:
        _sensores["sig"] = None
    agora = agora or time.time()
    if c["numero_id"] and c["token"] and c["segredo"] and agora - _sensores.get("conferido", 0.0) >= CONFERIR_A_CADA:
        _sensores["conferido"] = agora
        try:
            whatsapp_account.conferir_conta()
        except (whatsapp.ErroWhatsApp, urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
            settings.ESTADO.update(conta=None, conta_erro=str(e) or "Sem resposta da Meta.", conta_em=settings.agora_iso())
    # o Home Assistant que reiniciou esquece os sensores; a cada 5 minutos, um deles sumido (404) manda todos de novo na hora, sem esperar
    # os 15 minutos
    forcar = False
    pub = _sensores.get("pub") or set()
    if settings.TOKEN and pub and agora - _sensores.get("visto", 0.0) >= CONFERIR_SENSORES:
        _sensores["visto"] = agora
        try:
            home_assistant.ha_get("/states/" + sorted(pub)[0])
        except urllib.error.HTTPError as e:
            forcar = e.code == 404
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError):
            pass  # fora do ar: a volta seguinte vê
    publicar_sensores(forcar)


def laco_sensores():
    volta = 0
    while True:
        try:
            rodada_sensores()
        except Exception as e:  # noqa: BLE001
            settings.log("Sensores:", e)
        try:  # Uma vez por dia, no horário escolhido, o aviso no celular de quem recebe
            notices.avisar_rondas()
        except Exception as e:  # noqa: BLE001
            settings.log("Aviso das rondas:", e)
        try:  # O Resumo do dia e o da semana, no horário deles
            notices.avisar_resumo()
        except Exception as e:  # noqa: BLE001
            settings.log("Resumo:", e)
        if volta % 60 == 0:  # De hora em hora, os cômodos sem ronda há tempo demais
            try:
                notices.conferir_rondas()
            except Exception as e:  # noqa: BLE001
                settings.log("Rondas:", e)
        if volta % 60 == 1:  # Um minuto depois de abrir e de hora em hora, o backup da semana
            try:
                backup.backup_sozinho()
                store.BANCO.copia_do_dia()
            except Exception as e:  # noqa: BLE001
                settings.log("Criar backup sozinho:", e)
        if volta % 60 == 0:  # Ao ligar e de hora em hora, a lista de modelos do Google e da Anthropic, sem segurar o resto
            threading.Thread(target=providers.conferir_modelos, args=(volta == 0,), daemon=True).start()
        if volta % 60 == 3:  # As tabelas que mudam por fora, uma vez por dia
            threading.Thread(target=tables.OTHERS.refresh, daemon=True).start()
        if volta % 60 == 4 and config.ler_config()["acesso_aviso"]:  # A lista de redes da Cloudflare, uma vez por semana
            threading.Thread(target=lambda: mcp_server._tentar(access_log.CLOUDFLARE.refresh), daemon=True).start()
        if volta % 5 == 0:  # Um app que parou de responder; um app travado segura a resposta, e o resto não espera
            threading.Thread(target=home_alerts.vigiar_apps, daemon=True).start()
        if volta % 60 == 2:  # Dois minutos depois de abrir e de hora em hora, a correção urgente do Home Assistant
            threading.Thread(target=home_alerts.conferir_urgente, daemon=True).start()
        mcp_server._tentar(home_alerts.avisar_despertador)
        if settings.TOKEN and config.ler_config()["saiu_aviso"]:  # De minuto em minuto, quem está em casa
            threading.Thread(target=home_alerts.SAIDA.volta, daemon=True).start()
        if settings.TOKEN and (cc := config.ler_config())["chegada_on"] and cc["chegadas"]:  # De minuto em minuto, só perto da hora de cada um
            threading.Thread(target=lambda: mcp_server._tentar(arrivals.CHEGADAS.volta), daemon=True).start()
        mcp_server._tentar(home_alerts.BOTOES.retomar)  # Um botão de antes de o app reiniciar
        mcp_server._tentar(from_phone.ouvir_celular)
        mcp_server._tentar(lambda: mcp_server.ACESSOS.guardar({house_voice.CON, *(x["id"] for x in mcp_server.AUT.conexoes())}))
        if volta % 5 == 3:
            threading.Thread(target=lambda: mcp_server._tentar(home_alerts.falar_nas_caixas), daemon=True).start()
        if volta % 60 == 0:  # De hora em hora (e ao começar), as conversas velhas saem
            try:
                screen_chat.limpar_conversas_velhas()
            except Exception as e:  # noqa: BLE001
                settings.log("Conversas velhas:", e)
        volta += 1
        time.sleep(60)
