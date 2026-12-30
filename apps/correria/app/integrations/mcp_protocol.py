"""O que os dois lados do MCP dividem, o servidor (ai/mcp.py) e o cliente (mcp_client.py): as versões, os nomes do _meta e os cabeçalhos.

São duas eras. Até a 2025-11-25, a conversa abre com o initialize e pode ter sessão. Da 2026-07-28 em diante não há abertura nem sessão: cada pedido
diz no _meta e nos cabeçalhos a versão, quem pede e o que ele sabe fazer. O CorrerIA fala as duas no mesmo endereço."""
import base64
import binascii
import re

# A mais nova primeiro. Uma versão nova pede código novo: o robô das tabelas avisa (tools/tables/robot/mcp_versions.py)
MODERN = ("2026-07-28",)
LEGACY = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")

_KEY = "io.modelcontextprotocol/"
VERSION, CLIENT, CAPABILITIES = _KEY + "protocolVersion", _KEY + "clientInfo", _KEY + "clientCapabilities"
SERVER, SUBSCRIPTION = _KEY + "serverInfo", _KEY + "subscriptionId"
VERSION_HEADER, METHOD_HEADER, NAME_HEADER = "MCP-Protocol-Version", "Mcp-Method", "Mcp-Name"
# O que vai no Mcp-Name, por método
NAMED_BY = {"tools/call": "name", "resources/read": "uri", "prompts/get": "name"}
HEADER_MISMATCH, UNSUPPORTED_VERSION = -32020, -32022

_PLAIN = re.compile(r"[\x21-\x7e](?:[\x20-\x7e\t]*[\x21-\x7e])?")
_OPEN, _CLOSE = "=?base64?", "?="
_TOKEN = re.compile(r"[!#$%&'*+.^_`|~0-9A-Za-z-]{1,100}")
_MARK = "x-mcp-header"
_DATA = {"default", "const", "enum", "examples"}  # valores do JSON Schema, e não outro esquema


def is_modern(version):
    """A data é de uma versão sem sessão, mesmo de uma que o CorrerIA não fala?"""
    return bool(re.fullmatch(r"\d{4}-\d\d-\d\d", str(version or ""))) and str(version) > LEGACY[0]


def encode_header(text):
    """O valor num cabeçalho: como é, ou em Base64 quando tem acento, quebra de linha ou espaço na ponta."""
    if _PLAIN.fullmatch(text) and not (text.startswith(_OPEN) and text.endswith(_CLOSE)):
        return text
    return _OPEN + base64.b64encode(text.encode()).decode() + _CLOSE


def decode_header(value):
    """O contrário do encode_header; None sem o cabeçalho ou com um Base64 estragado."""
    if value is None or not (value.startswith(_OPEN) and value.endswith(_CLOSE) and len(value) >= len(_OPEN) + len(_CLOSE)):
        return value
    try:
        return base64.b64decode(value[len(_OPEN):-len(_CLOSE)], validate=True).decode()
    except (binascii.Error, ValueError):
        return None


def header_fields(schema):
    """{nome: caminho} dos campos da ferramenta que o MCP quer também num cabeçalho (x-mcp-header). ValueError quando a marca não vale: a
    especificação manda deixar a ferramenta de fora."""
    found, stack = {}, [(schema, (), True)]
    while stack:
        part, path, straight = stack.pop()
        if isinstance(part, list):
            stack += [(x, path, False) for x in part]
        if not isinstance(part, dict):
            continue
        if _MARK in part:
            name = part[_MARK]
            if not path or not straight:
                raise ValueError("a marca do cabeçalho está fora do lugar")
            if not isinstance(name, str) or not _TOKEN.fullmatch(name) or part.get("type") not in ("string", "integer", "boolean"):
                raise ValueError("a marca do cabeçalho não vale")
            if name.lower() in {n.lower() for n in found}:
                raise ValueError("dois campos vão para o mesmo cabeçalho")
            found[name] = path
        for key, inside in part.items():
            if key == "properties" and isinstance(inside, dict):
                stack += [(sub, (*path, field), straight) for field, sub in inside.items()]
            elif key not in _DATA and key != _MARK:
                stack.append((inside, path, False))
    return found


def field_headers(fields, args):
    """Os cabeçalhos Mcp-Param-… de uma chamada; o campo que não veio fica sem o dele."""
    out = {}
    for name, path in fields.items():
        value = args
        for step in path:
            value = value.get(step) if isinstance(value, dict) else None
        if isinstance(value, bool):
            value = "true" if value else "false"
        elif isinstance(value, float) and value.is_integer():
            value = str(int(value))
        elif isinstance(value, int):
            value = str(value)
        if isinstance(value, str):
            out[f"Mcp-Param-{name}"] = encode_header(value)
    return out
