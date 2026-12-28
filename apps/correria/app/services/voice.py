"""Falar: a fala em texto pelas chaves do Gemini e do ChatGPT."""
from shared import fala
import time

from ai import central
from ai import provedores
from ai import providers
from services import config
import settings


def fala_direta(prov):
    """A fala em texto pela chave do Gemini daqui (o microfone da Conversa e os áudios do WhatsApp), no Uso da IA;
    ou pela do ChatGPT."""
    def texto(audio, formato):
        comeco, uso, erro = time.time(), {}, None
        try:
            falar = provedores.transcrever_chatgpt if prov == "chatgpt" else provedores.transcrever
            dito, uso = falar(config.ler_config()[f"{prov}_chave"], audio, formato)
            return dito
        except provedores.ErroProvedor as e:
            uso, erro = e.uso, e.tecnico
            settings.log(f"Falar pelo {central.NOME_IA[prov]}:", e.tecnico)
            raise fala.ErroFala(str(e), de_novo=True) from None
        finally:
            providers.registrar_direta(f"fala:correria:{prov}", provedores.FALA_CHATGPT if prov == "chatgpt" else provedores.FALA_MODELO, uso, time.time() - comeco, erro)
    return lambda: settings.QUEM_RESPONDE[prov] if config.ler_config()[f"{prov}_chave"] else "", texto
