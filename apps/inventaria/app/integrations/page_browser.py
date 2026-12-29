"""A página do produto que só se monta num navegador, lida pelo Leitor de página do CorrerIA, para as fotos da internet. Só depois que a leitura simples abriu a
página e não achou foto nenhuma. As fotos passam pelas mesmas conferências das outras."""
import threading

from integrations import apps, web_pages
import settings
from shared import rendered_page
from shared.rendered_page import WHERE, Unread, needs_browser

PACE = rendered_page.Pace(12)
_turn = threading.Lock()  # o CorrerIA lê uma por vez, e a busca abre várias juntas


class NeedsBrowser(web_pages.WebError):
    """A página só se monta num navegador, e o leitor está desligado. A frase diz onde ligar."""


def _file():
    return settings.CENTRAL_ARQ if apps.correria_enabled() else None


def try_read(url: str, simple: str) -> str:
    """O HTML da página depois de pronta; "" quando não dá, e o registro diz por quê. simple: o que a leitura simples trouxe. NeedsBrowser com o leitor
    desligado."""
    if not needs_browser(simple):
        return ""
    if not rendered_page.is_on(_file()):
        raise NeedsBrowser(f"Uma página só aparece num navegador. No CorrerIA, ligue {WHERE}.")
    if not PACE.take():
        return ""
    with _turn:
        try:
            return rendered_page.read(_file(), apps.CORRERIA.chave(), "inventario", url, log=settings.log.info)["html"]
        except Unread as e:
            settings.log.info("busca de fotos: o Leitor de página não leu %s: %s", url.split("?")[0], e)
            return ""
