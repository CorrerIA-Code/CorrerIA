"""O Falar: a fala vira texto."""
from shared import central_ai
import functools
import os
import time
from shared import voice_input

from ai import requests_gerencia as requests, usage
from data import store
from integrations import apps
import settings

# ---------------------------------------------------------------- Falar (fala para texto do Home Assistant)

def hub_speech(ia):
    """O nome do Gemini ou
    do ChatGPT do CorrerIA na fala para texto, ou "" sem ele (a opção CorrerIA desligada aqui, ou o CorrerIA sem a chave)."""
    return central_ai.speech(requests.HUB_FILE if apps.correria_is_enabled() else None, ia)


def hub_text(ia, pcm):
    """O que foi dito, pelo Gemini ou pelo ChatGPT do CorrerIA, com os tokens e o custo no Uso da IA."""
    t0, usage_info, result, error = time.time(), None, "ok", ""
    try:
        r = central_ai.transcribe(requests.HUB_FILE if apps.correria_is_enabled() else None, apps.CORRERIA.key(), "gerencia", pcm, ia, log=settings.log)
        usage_info = r["uso"]
        return r["texto"]
    except central_ai.Err as e:
        result, error = "cota" if e.code == "cota" else "erro", str(e)
        raise voice_input.ErroVoz(error) from None
    finally:
        try:
            usage.record_usage("voz", ia, 0, 0, 0, time.time() - t0, result, error, usage=usage_info)
        except Exception as e:  # noqa: BLE001
            settings.log("Uso da IA:", e)


VOICE_PT = voice_input.VoiceInput(settings.HA_API, settings.HA_WS, settings.TOKEN, settings.log, simulated=settings.IA_MOCK and not os.environ.get("GERENCIA_HA_WS"),
              simulated_text="Gastei 45 reais no mercado hoje no cartão e recebi 150 do João pelo Pix", hubs={ia: (functools.partial(hub_speech, ia), functools.partial(hub_text, ia)) for ia in central_ai.SPEECHES})


def spoken_status():
    if not usage.is_ai_enabled():
        return {"pronta": False, "motivo": "A IA está desligada em Mais › Configurações › Integrações."}
    if not settings.TOKEN and not settings.IA_MOCK:
        return {"pronta": False, "motivo": "Fora do Home Assistant não dá para falar."}
    st = VOICE_PT.status(store.load()["ajustes"].get("voz_motor") or "")
    if str(st.get("motivo") or "").startswith(settings.VOICE_NO_ENGINE):
        st["motivo"] = settings.VOICE_HOW
    st["opcoes"] = central_ai.with_notice(requests.HUB_FILE, st["opcoes"])
    return st


def spoken_text(pcm):
    if not usage.is_ai_enabled():
        raise ValueError("A IA está desligada. Para usar, ligue em Mais › Configurações › Integrações.")
    t0 = time.time()
    try:
        r = VOICE_PT.text(pcm, store.load()["ajustes"].get("voz_motor") or "")
    except voice_input.ErroVoz as e:
        settings.log("Falar:", e)
        raise ValueError(settings.VOICE_HOW if str(e).startswith(settings.VOICE_NO_ENGINE) else str(e)) from None
    settings.log(f"Falar: {len(pcm) / 32000:.1f}s de áudio, texto em {time.time() - t0:.1f}s ({r.get('nome') or 'fala para texto'})")
    return r
