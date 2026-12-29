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


def r_memoria_get(h, query):
    h.send_json(requests.memoria_estado())


def r_memoria_post(h, query):
    """{acao: nova, texto} guarda uma frase; {acao: apagar, id} tira. Devolve a lista de agora."""
    body = h.read_body()
    body = body if isinstance(body, dict) else {}
    try:
        if body.get("acao") == "apagar":
            ai_memory.esquecer(body.get("id"), requests.MEMORIA_ARQ)
        else:
            ai_memory.lembrar(body.get("texto"), "InventarIA", h.user() or "", requests.MEMORIA_ARQ)
    except ai_memory.ErroMemoria as e:
        raise settings.ApiError(400, str(e)) from None
    h.send_json(requests.memoria_estado())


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


def r_ai_ler_consumivel(h, query):
    h.send_json(photo_items.ai_ler_consumivel(h.read_body() or {}))


def r_integracoes_get(h, query):
    h.send_json({"vision": image_search.vision_estado(), "serpapi": image_search.serpapi_estado(), "si5": image_search.si5_estado()})


def r_integracoes_put(h, query):
    dado = h.read_body() or {}
    if not isinstance(dado, dict):
        raise settings.ApiError(400, "Dados inválidos.")
    if enabled.mexe_em_chave(dado):  # Antes de gravar qualquer parte; o pedido misto é recusado inteiro
        h.so_quem_administra("/api/integracoes")
    seg = image_search.segredos_ler()
    if "vision" in dado:
        novo = dado.get("vision")
        if not novo:
            seg.pop("vision", None)
        else:
            atual = seg.get("vision") if isinstance(seg.get("vision"), dict) else {}
            chave = re.sub(r"\s", "", str(novo.get("key") or ""))[:160] or str(atual.get("key") or "")
            if not chave:
                raise settings.ApiError(400, "Falta a chave do Google Cloud Vision.")
            limite = novo["limite"] if "limite" in novo else atual.get("limite")  # As fotos por mês que a pessoa pôs; None: o limite da tabela
            if limite is not None and not google_limits.own_limit(limite):
                raise settings.ApiError(400, google_limits.TOO_FAR)
            seg["vision"] = {"key": chave, **({"limite": limite} if limite else {})}
    if "serpapi" in dado:
        novo = dado.get("serpapi")
        if not novo:
            seg.pop("serpapi", None)
            with settings.APIS_LOCK:
                tudo = files.read_json_ok(settings.APIS_CACHE_FILE, {}) or {}
                if "serpapi_conta" in tudo:
                    tudo.pop("serpapi_conta", None)
                    files.write_json_atomic(settings.APIS_CACHE_FILE, tudo)
        else:
            atual = seg.get("serpapi") if isinstance(seg.get("serpapi"), dict) else {}
            chave = re.sub(r"\s", "", str(novo.get("key") or ""))[:160] or str(atual.get("key") or "")
            if not chave:
                raise settings.ApiError(400, "Falta a chave do SerpApi.")
            seg["serpapi"] = {
                "key": chave,
                "fotos": bool(novo["fotos"]) if "fotos" in novo else atual.get("fotos", True),
                "mercado": bool(novo["mercado"]) if "mercado" in novo else atual.get("mercado", True),
            }
    if "si5" in dado:
        novo = dado.get("si5")
        if not novo:
            seg.pop("si5", None)
        else:
            chave = re.sub(r"\s", "", str(novo.get("key") or ""))[:240]
            if not chave:
                raise settings.ApiError(400, "Falta a chave da SI5 Global.")
            seg["si5"] = {"key": chave}
    image_search.segredos_gravar(seg)
    h.send_json({"ok": True, "vision": image_search.vision_estado(), "serpapi": image_search.serpapi_estado(), "si5": image_search.si5_estado()})


def r_integracoes_testar(h, query):
    dado = h.read_body() or {}
    serv = str(dado.get("servico") or "")
    if serv == "vision":
        h.send_json(image_search.testar_vision())
    elif serv == "serpapi":
        h.send_json(image_search.testar_serpapi())
    elif serv == "si5":
        h.send_json(image_search.testar_si5())
    else:
        raise settings.ApiError(400, "Serviço inválido.")


def r_ai_identificar_item(h, query):
    h.send_json(photo_items.ai_identificar_item(h.read_body() or {}))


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
