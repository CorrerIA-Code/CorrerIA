"""Falar: a fala em texto pelas chaves do Gemini e do ChatGPT."""
from shared import speech_text
import time

from ai import central
from ai import provider_apis
from ai import providers
from services import config
import settings


def fala_direta(prov):
    """A fala em texto pela chave do Gemini daqui (o microfone da Conversa e os áudios do WhatsApp), no Uso da IA;
    ou pela do ChatGPT."""
    def texto(audio, formato):
        comeco, uso, erro = time.time(), {}, None
        try:
            falar = provider_apis.transcrever_chatgpt if prov == "chatgpt" else provider_apis.transcrever
            dito, uso = falar(config.ler_config()[f"{prov}_chave"], audio, formato)
            return dito
        except provider_apis.ErroProvedor as e:
            uso, erro = e.uso, e.tecnico
            settings.log(f"Falar pelo {central.NOME_IA[prov]}:", e.tecnico)
            raise speech_text.ErroFala(str(e), de_novo=True) from None
        finally:
            providers.registrar_direta(f"fala:correria:{prov}", provider_apis.FALA_CHATGPT if prov == "chatgpt" else provider_apis.FALA_MODELO, uso, time.time() - comeco, erro)
    return lambda: settings.QUEM_RESPONDE[prov] if config.ler_config()[f"{prov}_chave"] else "", texto
