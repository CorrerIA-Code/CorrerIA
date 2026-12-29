"""Onde a conversa acontece (a tela, o WhatsApp ou o Telegram) e do que a IA fala ali, para o começo das instruções."""
from helpers import messengers

SCREEN = {"onde": "na tela do CorrerIA", "assunto": "Ajude com os módulos; também pode conversar sobre outros assuntos."}
ONLY_MODULES = "Por aqui você só ajuda com os módulos: para qualquer outro assunto, diga numa frase, com gentileza, que pelo {name} você ajuda só com os módulos do CorrerIA."


def describe(channel):
    """Os dois pedaços do BASE do ai_correria.py: {onde, assunto}."""
    name = messengers.NAMES.get(channel)
    return {"onde": f"pelo {name}", "assunto": ONLY_MODULES.format(name=name)} if name else SCREEN
