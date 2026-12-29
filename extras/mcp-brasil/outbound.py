"""A porta de saída do MCP Brasil: o mcp-brasil só fala com os serviços públicos desta lista, por https, e nenhuma resposta passa do tamanho.

O código dele pede tudo por httpx.AsyncClient. O install troca essa classe antes de ele carregar: um endereço novo numa versão nova, ou um
redirecionamento para outro lugar, para aqui e não sai da casa."""
import httpx

HOSTS = frozenset({
    "encontracep.com.br", "brasilapi.com.br",
    "apidadosabertos.saude.gov.br", "info.dengue.mat.br",
    "servicodados.ibge.gov.br",
    "api.bcb.gov.br", "olinda.bcb.gov.br",
    "tabuamare.api.br",
    "pesquisa.in.gov.br",
    "agenciabrasil.ebc.com.br", "www.camara.leg.br", "www12.senado.leg.br",
    "dataserver-coids.inpe.br",
})
MAX_BYTES = 10 * 1024 * 1024  # as queimadas de um dia têm 1,4 MB; as de um mês, mais de 90


class Refused(Exception):
    """O pedido ia para um endereço fora da lista."""


class TooBig(Exception):
    """A resposta passou do MAX_BYTES."""


async def check_address(request):
    """Roda em cada pedido e em cada redirecionamento dele."""
    if request.url.scheme != "https" or request.url.host not in HOSTS or request.url.port not in (None, 443):
        raise Refused(request.url.host)


class Client(httpx.AsyncClient):
    """O httpx.AsyncClient com a lista de endereços e o tamanho máximo, contado depois de abrir o que vem comprimido."""

    def __init__(self, **options):
        super().__init__(**{**options, "trust_env": False, "event_hooks": {"request": [check_address]}})

    async def send(self, request, *, stream=False, **options):
        response = await super().send(request, stream=True, **options)
        try:
            body, size = [], 0
            async for piece in response.aiter_bytes():
                size += len(piece)
                if size > MAX_BYTES:
                    raise TooBig(request.url.host)
                body.append(piece)
        finally:
            await response.aclose()
        # a página de bloqueio de um site traz o endereço de internet da casa, e o mcp-brasil copia o começo dela no erro
        page = response.status_code >= 400 and "json" not in response.headers.get("content-type", "")
        headers = [(k, v) for k, v in response.headers.multi_items() if k.lower() not in ("content-encoding", "content-length", "transfer-encoding")]
        return httpx.Response(response.status_code, headers=headers, content=b"" if page else b"".join(body), request=response.request, history=response.history)


def install():
    httpx.AsyncClient = Client
