"""O servidor MCP: o mcp-brasil (MIT, https://github.com/Mcp-Brasil/mcp-brasil), só com as ferramentas do catalog.py e só para a rede de dentro.

O código dele é de terceiro e entra como veio. O que a casa decide fica em volta: o que se oferece (catalog.py), para onde se fala (outbound.py), quem
pergunta (InsideOnly) e o que volta (Answers). O servidor que vem com ele não é usado: traria ferramentas que perguntam a uma IA e que baixam bases
grandes, e carregaria as 70 partes."""
import asyncio
import importlib
import ipaddress
import logging
import os
import re
import time
import warnings

import card
import catalog
import outbound

os.environ.update(MCP_BRASIL_HTTP_TIMEOUT="15", MCP_BRASIL_HTTP_MAX_RETRIES="1", MCP_BRASIL_DOTENV="/nada", FASTMCP_CHECK_FOR_UPDATES="off")
outbound.install()  # antes de carregar qualquer parte do mcp-brasil

import uvicorn  # noqa: E402
from fastmcp import FastMCP  # noqa: E402
from fastmcp.exceptions import ToolError  # noqa: E402
from fastmcp.server.middleware import Middleware  # noqa: E402
from fastmcp.tools import ToolResult  # noqa: E402
from mcp.types import ToolAnnotations  # noqa: E402
from starlette.middleware import Middleware as HttpMiddleware  # noqa: E402
from starlette.responses import JSONResponse, PlainTextResponse  # noqa: E402

COUNT = sum(map(len, catalog.OFFERED.values()))
MAX_SECONDS = 40  # o CorrerIA espera 60
MAX_TEXT = 20000
MAX_REQUEST = 64 * 1024

SLOW = "O serviço demorou demais. Tente de novo daqui a pouco."
AWAY = "O serviço não respondeu agora. Isso não quer dizer que o dado não existe: diga à pessoa que não deu para consultar."
NOT_FOUND = "O serviço não achou o que foi pedido. Confira o número ou o nome."
TOO_BIG = "A resposta é grande demais. Peça um período menor ou menos coisas."
CUT = "\n\n(A resposta continua, mas não coube. Peça menos coisas de uma vez.)"
WEB_PAGE = re.compile(r"<(?:!doctype|html)\b.*", re.I | re.S)
RAW_ERROR = re.compile(r"(?:HTTP \d{3} (?:from|em)|Request to|Invalid JSON response from) https?://\S+(?: failed after \d+ attempts)?(?: \((?:last: )?HTTP \d+\))?:?")


def explain(error):
    """A frase para a IA. O erro do serviço traz o endereço inteiro, com o CEP ou o CNPJ, e às vezes o começo de uma página: não sai daqui."""
    chain = []
    while error and len(chain) < 6:
        chain.append(error)
        error = error.__cause__ or error.__context__
    if any(isinstance(e, outbound.TooBig) for e in chain):
        return TOO_BIG
    if any(isinstance(e, TimeoutError) for e in chain):
        return SLOW
    source = next((e for e in chain if type(e).__name__ == "HttpClientError"), None)
    if source:
        return NOT_FOUND if source.status_code in (400, 404) else AWAY
    wrong = next((e for e in chain if isinstance(e, ValueError)), None)  # também o ValidationError: a IA lê o que mandou errado e corrige
    return f"O pedido não vale: {str(wrong)[:400]}" if wrong else AWAY


def clean(text):
    """Algumas ferramentas põem o erro do serviço no meio da resposta: sai o endereço e a página, fica a frase."""
    return WEB_PAGE.sub("", RAW_ERROR.sub("o serviço não respondeu", text)).strip()


class Answers(Middleware):
    """Em volta de cada chamada: conserta o pedido, limita o tempo e o tamanho e troca o erro técnico por uma frase."""

    def __init__(self, log):
        self.log = log

    async def on_call_tool(self, context, call_next):
        message = context.message
        if message.name in catalog.FIXES:
            message = message.model_copy(update={"arguments": catalog.FIXES[message.name](dict(message.arguments or {}))})
            context = context.copy(message=message)
        start, problem = time.monotonic(), ""
        try:
            async with asyncio.timeout(MAX_SECONDS):
                result = await call_next(context)
        except Exception as error:  # noqa: BLE001
            problem = explain(error)
            raise ToolError(problem) from None
        finally:  # o que foi perguntado não vai para o registro
            self.log(f"{message.name}: {time.monotonic() - start:.1f} s{' · não deu' if problem else ''}")
        text = clean("\n".join(c.text for c in result.content if getattr(c, "text", None)))
        text = text[:MAX_TEXT] + CUT if len(text) > MAX_TEXT else text or "O serviço respondeu sem nada."
        part = next(p for p in catalog.OFFERED if message.name.startswith(f"{p}_"))
        return ToolResult(content=text if "\nFonte: " in text else f"{text}\n\nFonte: {catalog.SOURCES[part]}")


class InsideOnly:
    """Só quem está na rede dos módulos pergunta. A porta não é aberta para fora; isto vale para quem a abrir sem querer."""

    def __init__(self, app, network):
        self.app, self.network = app, ipaddress.ip_network(network)

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and not self.allows((scope.get("client") or ("",))[0]):
            return await PlainTextResponse("Só a rede dos módulos.", 403)(scope, receive, send)
        return await self.app(scope, receive, send)

    def allows(self, address):
        try:
            ip = ipaddress.ip_address(address)
        except ValueError:
            return False
        return (getattr(ip, "ipv4_mapped", None) or ip) in self.network


async def build(log):
    """O servidor, com uma cópia de cada ferramenta oferecida. O que o catalog.py não diz não existe aqui."""
    server = FastMCP(card.NAME, version=card.version(), middleware=[Answers(log)])
    for part, tools in catalog.OFFERED.items():
        source = importlib.import_module(f"mcp_brasil.data.{part}.server").mcp
        for name, (title, note) in tools.items():
            tool = await source.get_tool(name)
            server.add_tool(tool.model_copy(update={
                "name": f"{part}_{name}", "title": title, "description": f"{note} {tool.description or ''}".strip(), "output_schema": None,
                "annotations": ToolAnnotations(title=title, readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True)}))

    @server.custom_route("/health", methods=["GET"])
    async def health(request):
        return JSONResponse({"app": card.APP, "versao": card.version()})
    return server


def load(log, network):
    """O programa pronto para atender, só para quem está em network."""
    logging.basicConfig(level=logging.ERROR)
    warnings.simplefilter("ignore")
    for name in ("mcp_brasil", "fastmcp", "httpx", "mcp"):  # os avisos deles trazem o endereço inteiro, com o que foi perguntado
        logging.getLogger(name).setLevel(logging.CRITICAL)
    server = asyncio.run(build(log))
    # sem sessão: o MCP Brasil reinicia, e quem já estava ligado nem percebe
    return server.http_app(path="/mcp", stateless_http=True, json_response=True, max_request_body_size=MAX_REQUEST, middleware=[HttpMiddleware(InsideOnly, network=network)])


def serve(app, host, port):
    uvicorn.run(app, host=host, port=port, log_level="error", access_log=False, server_header=False, timeout_graceful_shutdown=3)
