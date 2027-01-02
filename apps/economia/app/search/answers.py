"""As três respostas de uma busca (achou, não há, ou não respondeu), e quem não respondeu na de agora."""
import re
import urllib.error

from helpers import text_economia as text
import settings

FOUND, NOTHING, NO_REPLY = "achou", "nada", "falhou"  # como fica gravado em «Procurado em»
SITE_SILENT = "o site não respondeu"
AI = "A IA"
FLYERS_WAIT = "Os folhetos ficam para a próxima busca."
PRICES_STAY = "Os preços de antes continuam."

# O que não é loja (o site de folhetos, o Instagram, a Shopee, a IA): {o que fica por saber: [quem não respondeu]}. As lojas: silent_stores.SILENT_STORES
SILENT_SOURCES = {}


class DidNotReply(settings.SearchError):
    """A busca parou porque alguém não respondeu: não é «não há». who: quem."""
    def __init__(self, msg, who):
        super().__init__(msg)
        self.who = who


def is_silence(reason):
    """O motivo é do site que não respondeu (caiu, demorou, deu erro dele ou pediu para esperar), e não o «não tem» ou a recusa dele."""
    return bool(re.search(rf"^{SITE_SILENT}|erro (5\d\d|429)\b", str(reason or "")))


def fell(e):
    """O pedido ficou sem resposta; o 404 e a recusa são uma resposta."""
    return not isinstance(e, urllib.error.HTTPError) or e.code >= 500 or e.code == 429


def note_unanswered(who, left_out):
    names = SILENT_SOURCES.setdefault(left_out, [])
    if who not in names:
        names.append(who)


def silent_names():
    return list(dict.fromkeys(name for names in SILENT_SOURCES.values() for name in names))


def did_not_reply(names):
    """«Kimbino e Shopee não responderam.»"""
    return f"{text.join_and(names)} {'não respondeu' if len(names) == 1 else 'não responderam'}."


def notices(stores=(), before=True):
    """Uma frase por coisa que ficou por saber, as lojas junto com o resto que dá preço. before: havia preços de antes."""
    every_one = {**({PRICES_STAY: []} if stores else {}), **SILENT_SOURCES}
    if stores:
        every_one[PRICES_STAY] = list(dict.fromkeys([*stores, *SILENT_SOURCES.get(PRICES_STAY, [])]))
    return [did_not_reply(names) + (f" {left_out}" if before or left_out != PRICES_STAY else "") for left_out, names in every_one.items()]
