"""A página que só se monta num navegador, lida pelo Leitor de página do CorrerIA: a dos benefícios e das milhas, a de preços de uma assinatura, a das promoções
e a das ofertas de um banco. Só depois que a leitura simples abriu a página e não achou o que procurava."""
from ai import requests_gerencia as requests
from integrations import apps
import settings
from shared import rendered_page
from shared.rendered_page import Unread, needs_browser

__all__ = ["Unread", "is_on", "needs_browser", "read", "read_ready"]


def _file():
    return requests.CENTRAL_ARQ if apps.correria_ligada() else None


def is_on():
    return rendered_page.is_on(_file())


def read(url):
    """O HTML da página depois de pronta. Unread, com a frase para a pessoa, quando não dá."""
    return rendered_page.read(_file(), apps.CORRERIA.chave(), "gerencia", url, log=settings.log)["html"]


def read_ready(url, what, simple):
    """Para as leituras que andam sozinhas: (o HTML, {}) ou ("", {"navegador": True}), quando a página (simple é o que a leitura simples trouxe) precisa de um
    navegador e o leitor está desligado. what: quem pediu, para o registro."""
    if not is_on():
        return "", {"navegador": True} if needs_browser(simple) else {}
    try:
        return read(url), {}
    except Unread as e:
        settings.log(f"{what}: o Leitor de página não leu", url, e)
        return "", {}
