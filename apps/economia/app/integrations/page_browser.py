"""O preço que a loja só mostra num navegador, lido pelo Leitor de página do CorrerIA: a página do produto e a de ofertas. Só depois que a leitura simples abriu
a página e não achou preço nenhum. O robots.txt e a verificação de robô valem aqui também, e quem confere de novo é o CorrerIA."""
import re

from ai import meaning, requests_economia as requests
from helpers import text_economia as text
from integrations import correria_economia as correria
import settings
from shared import rendered_page
from shared.rendered_page import WHERE, Unread, needs_browser

PACE = rendered_page.Pace(10)  # a busca não pode ficar esperando
LATER = ("limit", "ocupado", "sem_leitor")  # hoje ou agora não dá: a resposta vazia não fica guardada
SOLD_OUT = re.compile(r"(?i)esgotado|indispon[ií]vel|avise-me quando chegar|out of stock")
PRICE = re.compile(r"R\$\s*\d")


def _file():
    return meaning.CENTRAL_ARQ if requests.correria_pronta() else None


def is_on():
    return rendered_page.is_on(_file())


def lacks_price(html):
    """A página abriu, não traz preço nenhum e não diz que o produto acabou: ele pode só aparecer num navegador."""
    seen = text.sem_tags(re.sub(r"(?is)<(script|style)\b[^>]*>.*?</\1\s*>", " ", html))
    return not PRICE.search(seen) and not SOLD_OUT.search(seen[:20000])


def read(url, simple):
    """(o HTML da página depois de pronta, o que guardar junto da resposta). simple: o que a leitura simples trouxe. Sem o HTML, a resposta vazia fica guardada
    como sempre: com {"navegador": True}, só até o leitor ser ligado; com None, não fica (o limite do dia, ocupado)."""
    if not lacks_price(simple):
        return "", {}
    if not is_on():
        return "", {"navegador": True} if needs_browser(simple) else {}
    if not PACE.take():
        return "", None
    try:
        return rendered_page.read(_file(), correria.correria_chave(), "economia", url, log=settings.log)["html"], {}
    except Unread as e:
        settings.log(f"Leitor de página: {url}: {e}")
        return "", None if e.reason in LATER else {}


def is_stale(saved):
    """A resposta vazia guardada antes de o leitor ser ligado não vale mais."""
    return bool(saved.get("navegador")) and is_on()


def advice():
    """O fim da frase de um site que monta os preços no navegador."""
    return "" if is_on() else f" No CorrerIA, ligue {WHERE}."
