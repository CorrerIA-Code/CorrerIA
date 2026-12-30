"""Falar: a fala em texto pelas chaves do Gemini e do ChatGPT."""
from shared import speech_text
import time

from ai import central
from ai import provider_apis
from ai import providers
from services import config
import settings


def direct_speech(prov):
    """A fala em texto pela chave do Gemini daqui (o microfone da Conversa e os áudios do WhatsApp), no Uso da IA;
    ou pela do ChatGPT."""
    def text(audio, fmt_kind):
        beginning, usage, error = time.time(), {}, None
        try:
            speak = provider_apis.transcribe_chatgpt if prov == "chatgpt" else provider_apis.transcribe
            spoken, usage = speak(config.load_config()[f"{prov}_chave"], audio, fmt_kind)
            return spoken
        except provider_apis.ProviderError as e:
            usage, error = e.usage, e.technical
            settings.log(f"Falar pelo {central.AI_NAME[prov]}:", e.technical)
            raise speech_text.SpeechError(str(e), once_more=True) from None
        finally:
            providers.record_direct(f"fala:correria:{prov}", provider_apis.speech_model("chatgpt" if prov == "chatgpt" else "gemini"), usage, time.time() - beginning, error)
    return lambda: settings.WHO_ANSWERS[prov] if config.load_config()[f"{prov}_chave"] else "", text
