"""O Falar: a fala vira texto, e o texto vira itens."""
from shared import central_ia
import http.client
import json
import time
import urllib.request

from ai import photo_items, requests, usage
from data import clean, store
from integrations import apps as integrations_apps, home_assistant
import settings

# ---------------------------------------------------------------------------
# Falar (como no ResolvIA e no CronologIA): o áudio do microfone vai para a fala para texto do Home
# Assistant, a do assistente de voz preferido (Configurações > Assistentes de voz; com o Home Assistant
# Cloud já vem pronta), no idioma dele; sem assistente, a primeira entidade stt.*. Depois a IA separa
# os itens do que foi dito. O áudio chega do app como PCM cru, 16 kHz, 16 bits, mono (o mesmo do Assist).

VOICE_RATE = 16000
VOICE_MIN = int(VOICE_RATE * 2 * 0.4)  # menos de 0,4 s: não falou nada
VOICE_MAX = VOICE_RATE * 2 * 125  # pouco mais de 2 minutos
# O motivo em frases curtas, sem parêntese, dizendo o que a pessoa ganha (o mesmo nos 8 apps)
VOICE_HOWTO = ("Para falar em vez de digitar, o Home Assistant precisa de um assistente de voz com fala para texto. "
               "Crie um no Home Assistant, em Configurações › Assistentes de voz. Com o Home Assistant Cloud, ele já vem pronto.")
_voice_cache = {"at": 0.0, "value": None}
MOCK_SPEECH = "Sofá cinza de três lugares, uns dois mil reais. Televisão Samsung de 55 polegadas, três mil. E duas luminárias de chão."
MOCK_VOICE_RESULT = {"room": "", "items": [
    {"name": "Sofá cinza de três lugares", "details": "Sofá de tecido cinza, três lugares.", "cat": "moveis", "qty": "1", "value": 2000,
     "zone": "", "room": "sala", "existing": "", "confidence": "alta"},
    {"name": "Televisão Samsung 55 polegadas", "details": "Smart TV Samsung de 55 polegadas.", "cat": "eletronicos", "qty": "1", "value": 3000,
     "zone": "Eletrônicos", "room": "sala", "existing": "", "confidence": "alta"},
    {"name": "Luminária de chão", "details": "", "cat": "decoracao", "qty": "2", "value": 300, "zone": "", "room": "", "existing": "", "confidence": "media"},
]}


STT_LEGACY = {"cloud": "Home Assistant Cloud", "stt.home_assistant_cloud": "Home Assistant Cloud"}  # assistentes antigos guardam o provedor, não a entidade


def stt_entities() -> list[dict]:
    """As falas para texto do Home Assistant (entidades stt.*), para escolher em Mais › Configurações › Integrações › Falar."""
    out, states = [], home_assistant.ha_request("GET", "/states")
    for st in states if isinstance(states, list) else []:
        if not isinstance(st, dict):
            continue
        eid = str(st.get("entity_id", ""))
        if eid.startswith("stt."):
            out.append({"id": eid, "name": (st.get("attributes") or {}).get("friendly_name") or eid})
    return sorted(out, key=lambda e: e["name"].lower())


def stt_language(engine: str, fallback: str) -> str:
    """O português que essa fala para texto aceita (pt-BR de preferência), pelo que ela informa ao Home Assistant."""
    try:
        meta = home_assistant.ha_request("GET", f"/stt/{engine}")
        langs = [str(x) for x in (meta.get("languages") if isinstance(meta, dict) else None) or []]
    except settings.ApiError:
        return fallback
    for want in ("pt-BR", "pt_BR", "pt-br"):
        if want in langs:
            return want
    return next((x for x in langs if x.lower().startswith("pt")), fallback)


def voice_centrais() -> list:
    """O Gemini e o ChatGPT
    do CorrerIA na Fala para texto, os que dão para usar (nenhum com a opção CorrerIA desligada aqui; cada um, com a chave lá)."""
    return [{"engine": ia, "language": "pt-BR", "name": central_ia.IAS[ia], "assistant": ""} for ia in central_ia.FALAS
            if integrations_apps.correria_enabled() and central_ia.fala(settings.CENTRAL_ARQ, ia)]


def voice_engine():
    """A fala para texto a usar: o Gemini ou o ChatGPT do CorrerIA, se foi o escolhido e dá para usar; senão, a do Home Assistant."""
    sel = store.STORE.settings.get("voice_stt")
    return (next((x for x in voice_centrais() if x["engine"] == sel), None) if sel in central_ia.FALAS else None) or voice_engine_ha()


def voice_engine_ha():
    """{engine, language, name, assistant} da fala para texto a usar, ou None. Fica guardado por um minuto; sem a resposta do
    Home Assistant (fora: ele está reiniciando), por 30 segundos.
    Sem escolha (o padrão), é a do assistente de voz preferido do Home Assistant; com escolha, a entidade stt escolhida."""
    now = time.time()
    if now - _voice_cache["at"] < 60:
        return _voice_cache["value"]
    sel = store.STORE.settings.get("voice_stt") or ""
    pipe, engines, mudo = None, [], False
    if settings.AI_MOCK:
        pipe = {"engine": "stt.simulado", "language": "pt-BR", "assistant": "Assistente simulado"}
        engines = [{"id": "stt.outra", "name": "Outra fala (teste)"}, {"id": "stt.simulado", "name": "Fala simulada (teste)"}]
    elif settings.SUPERVISOR_TOKEN:
        try:
            r = home_assistant.ha_ws({"type": "assist_pipeline/pipeline/list"}) or {}
            pipes = r.get("pipelines") or []
            p = (next((x for x in pipes if x.get("id") == r.get("preferred_pipeline") and x.get("stt_engine")), None)
                 or next((x for x in pipes if x.get("stt_engine")), None))
            if p:
                pipe = {"engine": p["stt_engine"], "language": p.get("stt_language") or p.get("language") or "pt-BR", "assistant": p.get("name") or ""}
        except (settings.ApiError, OSError, ValueError) as e:
            mudo = not getattr(e, "recusou", False)
            settings.log.info("assistentes de voz: %s", getattr(e, "msg", e))
        try:
            engines = stt_entities()
        except settings.ApiError as e:
            mudo = True  # um 502 do Supervisor não é um Home Assistant sem fala para texto
            settings.log.info("fala para texto: %s", e.msg)
    names = {e["id"]: e["name"] for e in engines}
    missing = bool(sel and engines and sel not in names)
    value = None
    if sel and not missing and (engines or pipe):
        lang = pipe["language"] if pipe and pipe["engine"] == sel else stt_language(sel, (pipe or {}).get("language") or "pt-BR")
        value = {"engine": sel, "language": lang, "name": names.get(sel, sel), "assistant": ""}
    elif pipe:
        value = {"engine": pipe["engine"], "language": pipe["language"], "assistant": pipe["assistant"],
                 "name": names.get(pipe["engine"]) or STT_LEGACY.get(pipe["engine"]) or pipe["engine"]}
    elif engines:
        value = {"engine": engines[0]["id"], "language": stt_language(engines[0]["id"], "pt-BR"), "name": engines[0]["name"], "assistant": ""}
    fora = mudo and not value
    _voice_cache.update(at=now - 30 if fora else now, value=value, engines=engines, missing=missing, fora=fora)
    return value


def voice_status() -> dict:
    voice_engine_ha()  # os motores do Home Assistant, para a lista, também com um do CorrerIA escolhido
    e, centrais, sel = voice_engine(), voice_centrais(), store.STORE.settings.get("voice_stt") or ""
    extra = {"engines": (_voice_cache.get("engines") or []) + [{"id": x["engine"], "name": x["name"]} for x in centrais], "selected": sel,
             "missing": not any(x["engine"] == sel for x in centrais) if sel in central_ia.FALAS else bool(_voice_cache.get("missing"))}
    if not e and _voice_cache.get("fora"):  # a tela não mostra o Como configurar, que não ajuda
        return {"ready": False, "fora": True, "reason": settings.HA_MUDO, **extra}
    if not e:
        return {"ready": False, "reason": VOICE_HOWTO, **extra}
    return {"ready": True, "engine": e["engine"], "language": e["language"], "name": e["name"], "assistant": e.get("assistant") or "", **extra}


def voice_central_text(pcm: bytes, ia: str) -> str:
    """O que foi dito, pelo Gemini ou pelo ChatGPT do CorrerIA, com os tokens e o custo no Uso da IA."""
    with usage.AiCall("voz", ia, "") as call:
        try:
            r = central_ia.transcrever(settings.CENTRAL_ARQ if integrations_apps.correria_enabled() else None, integrations_apps.CORRERIA.chave(), "inventario", pcm, ia, log=settings.log.info)
        except central_ia.Erro as e:
            if e.codigo == "cota":
                call.result = "cota"
            raise settings.ApiError(requests.STATUS_CENTRAL.get(e.codigo, 502), str(e)) from None
        call.uso = r["uso"]
    if not r["texto"]:
        raise settings.ApiError(422, "Não entendi. Tente de novo, mais perto do microfone.")
    return r["texto"]


def voice_text(pcm: bytes) -> dict:
    """PCM cru (16 kHz, 16 bits, mono) para texto, pela fala para texto do Home Assistant ou pelo Gemini e pelo ChatGPT do CorrerIA."""
    if len(pcm) < VOICE_MIN:
        raise settings.ApiError(422, "Não ouvi nada. Toque no microfone e fale.")
    if len(pcm) > VOICE_MAX:
        raise settings.ApiError(413, "Fale até 2 minutos de cada vez.")
    e = voice_engine()
    if not e:
        raise settings.ApiError(504, settings.HA_MUDO) if _voice_cache.get("fora") else settings.ApiError(409, VOICE_HOWTO)
    if e["engine"] in central_ia.FALAS:
        return {"text": voice_central_text(pcm, e["engine"]), "engine": e["engine"], "name": e["name"]}
    if settings.AI_MOCK:
        time.sleep(0.6)
        return {"text": MOCK_SPEECH, "engine": e["engine"], "name": e["name"]}
    u = urllib.parse.urlsplit(settings.HA_API)
    conn = (http.client.HTTPSConnection if u.scheme == "https" else http.client.HTTPConnection)(u.hostname, u.port, timeout=90)
    try:
        # http.client manda o nome do cabeçalho do jeito que está escrito: o proxy do Supervisor só repassa "X-Speech-Content" assim (urllib e fetch
        # mudam as letras e o Home Assistant responde "Missing X-Speech-Content header")
        conn.putrequest("POST", u.path.rstrip("/") + "/stt/" + urllib.parse.quote(e["engine"]))
        conn.putheader("Authorization", f"Bearer {settings.SUPERVISOR_TOKEN}")
        conn.putheader("Content-Type", "application/octet-stream")
        conn.putheader("X-Speech-Content", f"format=wav; codec=pcm; sample_rate={VOICE_RATE}; bit_rate=16; channel=1; language={e['language']}")
        conn.putheader("Content-Length", str(len(pcm)))
        conn.endheaders()
        conn.send(pcm)
        r = conn.getresponse()
        status, raw = r.status, r.read().decode("utf-8", "replace")
    except (OSError, http.client.HTTPException) as err:
        settings.log.info("fala para texto (%s): sem resposta (%s)", e["engine"], err)
        raise settings.erro_tecnico(504, settings.HA_MUDO, err) from None
    finally:
        conn.close()
    if not 200 <= status < 300:
        _voice_cache["at"] = 0.0
        detail = " ".join(raw.split())[:200]
        settings.log.info("fala para texto (%s): %s %s", e["engine"], status, detail)
        # As três frases da família (com a HA_MUDO); o que veio de lá, só no Registro
        raise settings.erro_tecnico(502, "A fala para texto não aceitou o áudio. Tente de novo." if status in (400, 415)
                           else "A fala para texto do Home Assistant falhou. Tente de novo.", f"{status}: {detail}")
    try:
        j = json.loads(raw)
    except ValueError:
        j = {}
    said = str(j.get("text") or "").strip()
    if j.get("result") != "success" or not said:
        raise settings.ApiError(422, "Não entendi. Tente de novo, mais perto do microfone.")
    return {"text": said, "engine": e["engine"], "name": e["name"]}


def ai_from_speech(body: dict) -> dict:
    """O que foi dito vira itens: a IA separa nome, detalhes, categoria, quantidade e valor (o dito vale mais que a estimativa)."""
    requests.need_ai_on()
    spoken = clean.text(body.get("text"), 4000, "texto", required=True)
    room = photo_items.ai_fixed_room(body)
    prompt = photo_items.ai_prompt("voice", room, "", spoken)
    entity = requests.chat_entity()
    with usage.AiCall("fala", "ai_task.simulado" if requests.simulado(entity) else entity, prompt) as call:
        if requests.simulado(entity):
            time.sleep(0.8)
            res = MOCK_VOICE_RESULT
        else:
            res = requests.ai_call_text("InventarIA: itens falados", prompt, entity, timeout=180)
            if res is None:
                call.result = "formato"
                raise settings.ApiError(502, "A IA não devolveu resposta. Tente de novo.")
        call.answer(res)
        try:
            parsed = requests.extract_json(res)
        except settings.ApiError:
            call.result = "formato"
            raise
    items = photo_items.clean_ai_items(parsed, room, per_item=True)
    return {"items": items, "room": photo_items.common_room(items)}
