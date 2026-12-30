"""Rotas: a IA, o Falar, a Conversa, a internet e as chaves."""
from shared import ai_memory, google_limits
import os
import re

from ai import conversation, photo_items, requests_inventaria as requests, speech, usage, web_photos
from data import files
from integrations import image_search, web_pages
from services import enabled
import settings
import contextlib


def r_ai_status(h, query):
    h.send_json(requests.ai_status())


def r_memory_get(h, query):
    h.send_json(requests.memory_state())


def r_memory_post(h, query):
    """{acao: nova, texto} guarda uma frase; {acao: apagar, id} tira. Devolve a lista de agora."""
    body = h.read_body()
    body = body if isinstance(body, dict) else {}
    try:
        if body.get("acao") == "apagar":
            ai_memory.forget(body.get("id"), requests.MEMORY_FILE)
        else:
            ai_memory.remember(body.get("texto"), "InventarIA", h.user() or "", requests.MEMORY_FILE)
    except ai_memory.MemoryFailure as e:
        raise settings.ApiError(400, str(e)) from None
    h.send_json(requests.memory_state())


def r_voice_status(h, query):
    if query.get("fresh"):
        speech._voice_cache["at"] = 0.0
    h.send_json(speech.voice_status())


def r_voice(h, query):
    pcm = h.read_raw(speech.VOICE_MAX + 1024)
    requests.need_ai_on()  # com Usar IA desligada, o Falar some junto
    h.send_json(speech.voice_text(pcm))


def r_ai_text(h, query):
    body = h.read_body()
    h.send_json(photo_items.ai_from_message(body) if body.get("mode") == "single" else speech.ai_from_speech(body))


def r_ai_usage(h, query):
    h.send_json(usage.usage_summary())


def r_ai_identify(h, query):
    h.send_json(photo_items.ai_identify(h.read_body()))


def r_ai_read_consumable(h, query):
    h.send_json(photo_items.ai_read_consumable(h.read_body() or {}))


def r_integrations_get(h, query):
    h.send_json({"vision": image_search.vision_status(), "serpapi": image_search.serpapi_status(), "si5": image_search.si5_status()})


def r_integrations_put(h, query):
    datum = h.read_body() or {}
    if not isinstance(datum, dict):
        raise settings.ApiError(400, "Dados inválidos.")
    if enabled.touches_key(datum):  # Antes de gravar qualquer parte; o pedido misto é recusado inteiro
        h.admins_only("/api/integracoes")
    sec = image_search.read_secrets()
    if "vision" in datum:
        new_item = datum.get("vision")
        if not new_item:
            sec.pop("vision", None)
        else:
            current = sec.get("vision") if isinstance(sec.get("vision"), dict) else {}
            key = re.sub(r"\s", "", str(new_item.get("key") or ""))[:160] or str(current.get("key") or "")
            if not key:
                raise settings.ApiError(400, "Falta a chave do Google Cloud Vision.")
            limit = new_item["limite"] if "limite" in new_item else current.get("limite")  # As fotos por mês que a pessoa pôs; None: o limite da tabela
            if limit is not None and not google_limits.own_limit(limit):
                raise settings.ApiError(400, google_limits.TOO_FAR)
            sec["vision"] = {"key": key, **({"limite": limit} if limit else {})}
    if "serpapi" in datum:
        new_item = datum.get("serpapi")
        if not new_item:
            sec.pop("serpapi", None)
            with settings.APIS_LOCK:
                everything = files.read_json_ok(settings.APIS_CACHE_FILE, {}) or {}
                if "serpapi_conta" in everything:
                    everything.pop("serpapi_conta", None)
                    files.write_json_atomic(settings.APIS_CACHE_FILE, everything)
        else:
            current = sec.get("serpapi") if isinstance(sec.get("serpapi"), dict) else {}
            key = re.sub(r"\s", "", str(new_item.get("key") or ""))[:160] or str(current.get("key") or "")
            if not key:
                raise settings.ApiError(400, "Falta a chave do SerpApi.")
            sec["serpapi"] = {
                "key": key,
                "fotos": bool(new_item["fotos"]) if "fotos" in new_item else current.get("fotos", True),
                "mercado": bool(new_item["mercado"]) if "mercado" in new_item else current.get("mercado", True),
            }
    if "si5" in datum:
        new_item = datum.get("si5")
        if not new_item:
            sec.pop("si5", None)
        else:
            key = re.sub(r"\s", "", str(new_item.get("key") or ""))[:240]
            if not key:
                raise settings.ApiError(400, "Falta a chave da SI5 Global.")
            sec["si5"] = {"key": key}
    image_search.write_secrets(sec)
    h.send_json({"ok": True, "vision": image_search.vision_status(), "serpapi": image_search.serpapi_status(), "si5": image_search.si5_status()})


def r_integrations_test(h, query):
    datum = h.read_body() or {}
    serv = str(datum.get("servico") or "")
    if serv == "vision":
        h.send_json(image_search.testar_vision())
    elif serv == "serpapi":
        h.send_json(image_search.testar_serpapi())
    elif serv == "si5":
        h.send_json(image_search.testar_si5())
    else:
        raise settings.ApiError(400, "Serviço inválido.")


def r_ai_identify_item(h, query):
    h.send_json(photo_items.ai_identify_item(h.read_body() or {}))


def r_web_start(h, query):
    h.send_json(web_photos.web_job_start(h.read_body()), 202)


def r_web_status(h, jid, query):
    job = web_photos.web_job(jid)
    h.send_json({"stage": job["stage"], "msg": job["msg"], "results": job["results"], "product": job.get("product")})


def r_web_image(h, jid, n, query):
    job = web_photos.web_job(jid)
    r = next((x for x in job["results"] if x["n"] == int(n)), None)
    if not r:
        raise settings.ApiError(404, "Foto não encontrada.")
    ext, ctype = web_pages.WEB_KINDS[r["kind"]]
    h.send_file(os.path.join(settings.TMP_DIR, f"web-{jid}-{r['n']}.{ext}"), ctype, cache="no-store")


def r_web_cancel(h, jid, query):
    job = web_pages.WEB_JOBS.get(jid)
    if job:
        job["cancelled"] = True
        if job["stage"] != "busy":
            for p in web_pages._web_job_files(jid):
                with contextlib.suppress(OSError):
                    os.unlink(p)
            web_pages.WEB_JOBS.pop(jid, None)
    h.send_json({"ok": True})


def r_chat(h, query):
    h.send_json(conversation.ai_chat(h.read_body(), h.user()))
