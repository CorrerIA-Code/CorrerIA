"""O Falar: a fala vira texto."""
from shared import central_ai
import functools
import time
from shared import voice_input

from ai import meaning, requests_economia as requests, usage
from data import config
from integrations import correria_economia as correria, home_assistant
from services import options
import settings

# ---------- Falar: o áudio vai para a fala para texto do Home Assistant ----------
def hub_speech(ia):
    """O nome do Gemini ou
    do ChatGPT do CorrerIA na fala para texto, ou "" sem ele (a opção CorrerIA desligada aqui, ou o CorrerIA sem a chave)."""
    return central_ai.AIS[ia] if requests.correria_ready() and central_ai.speech(meaning.HUB_FILE, ia) else ""


def hub_text(ia, pcm):
    """O que foi dito, pelo Gemini ou pelo ChatGPT do CorrerIA, com os tokens e o custo no Uso da IA."""
    start, usage_info, result = time.time(), None, "ok"
    try:
        r = central_ai.transcribe(meaning.HUB_FILE if requests.correria_ready() else None, correria.correria_key(), "economia", pcm, ia, log=settings.log)
        usage_info = r["uso"]
        return r["texto"]
    except central_ai.Err as e:
        result = "cota" if e.code == "cota" else "erro"
        raise voice_input.ErroVoz(str(e)) from None
    finally:
        usage.records_usage(usage.task_ai("voz"), ia, 0, 0, 0, time.time() - start, result, usage_info)


VOICE_PT = voice_input.VoiceInput(settings.HA_API, settings.HA_WS, None, lambda *a: settings.log(" ".join(str(x) for x in a)), simulated=settings.SIMULATED_VOICE,
              simulated_text="Compra leite integral, dois pacotes de café de 500 gramas e detergente", hubs={ia: (functools.partial(hub_speech, ia), functools.partial(hub_text, ia)) for ia in central_ai.SPEECHES})


# o que fazer quando o Home Assistant não tem fala para texto (o voice_input.py, igual ao do GerencIA, tem o texto de antes; o app troca aqui, sem
# mexer no arquivo de todos)
VOICE_HOW = ("Para falar em vez de digitar, o Home Assistant precisa de um assistente de voz com fala para texto. Crie um no "
            "Home Assistant, em Configurações › Assistentes de voz. Com o Home Assistant Cloud, ele já vem pronto.")
VOICE_NO_ENGINE = "Para falar, o Home Assistant precisa de um assistente de voz"


def spoken_status():
    if not options.is_ai_enabled():
        return {"pronta": False, "motivo": "A IA está desligada em Mais › Configurações › Integrações."}
    VOICE_PT.token = home_assistant.ha_token()
    if not VOICE_PT.token and not settings.SIMULATED_VOICE:
        return {"pronta": False, "motivo": "Fora do Home Assistant não dá para falar."}
    choice = str((config.load_config().get("ia") or {}).get("voz") or "").strip() or None
    st = VOICE_PT.status(choice)
    if str(st.get("motivo") or "").startswith(VOICE_NO_ENGINE):
        st["motivo"] = VOICE_HOW
    st["opcoes"] = [{"id": o["id"], "nome": o["nome"], "preferido": o["preferido"]} for o in st["opcoes"]]
    st["opcoes"] = central_ai.with_notice(meaning.HUB_FILE, st["opcoes"])
    st["escolha"] = choice or ""
    return st


def spoken_text(pcm):
    if not options.is_ai_enabled():
        raise settings.SearchError(options.AI_DISABLED)
    VOICE_PT.token = home_assistant.ha_token()
    start = time.time()
    try:
        r = VOICE_PT.text(pcm, str((config.load_config().get("ia") or {}).get("voz") or "").strip() or None)
    except voice_input.ErroVoz as e:
        settings.log(f"Falar: {e}")
        raise settings.SearchError(VOICE_HOW if str(e).startswith(VOICE_NO_ENGINE) else str(e)) from e
    settings.log(f"Falar: {len(pcm) / 32000:.1f} s de áudio, texto em {time.time() - start:.1f} s ({r.get('nome') or 'fala para texto'})")
    return r
