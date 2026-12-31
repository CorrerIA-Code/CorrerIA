#!/usr/bin/env python3
"""Toda chave, senha ou login que sai para um serviço de fora passa pela lista dos domínios (shared/keys/key-domains.json) antes de sair.

  python3 tools/key_exits.py          reprova o pedido com chave que não passa pela lista, e o nome da lista que ninguém usa
  python3 tools/key_exits.py --list   cada arquivo que leva uma chave, e por onde ela passa

Lê o código do servidor dos módulos, do comum e do site: em Python, função por função; em JavaScript, pedido por pedido. O que fica na casa (o Home Assistant e o
Supervisor) se reconhece pelo endereço; as outras exceções estão em EXEMPT, com o motivo. Só biblioteca padrão do Python."""
import ast
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIST = "shared/keys/key-domains.json"
CODE = re.compile(r"(?:apps/[^/]+/(?:app|rootfs/app)|extras/[^/]+|shared/(?:python|node)|site/app)/(?!.*(?:www|vendor|tests?|tools|tables)/).+\.(?:py|js|mjs)$")
BASE = {"shared/python/key_domains.py", "shared/node/key-domains.js", "site/app/lib/key-domains.js"}
# o que leva uma chave num pedido: o nome do cabeçalho, do campo ou do pedaço do endereço
SECRET = re.compile(r"""(?i)["'`\s{,]authorization["'`]?\s*[:\]]|["'`](?:x-[\w-]*(?:key|token)[\w-]*|[\w-]+-api-key|(?:proxy-)?authorization|cookie|npsso)["'`]|\bcookie:\s
    |["'`?&\s{,(](?:client_secret|refresh_token|access_token|api_?key|app_?key|appid)["'`]?\s*[=:,)]|["'`(]key["'`]\s*[:,]|\bkey:\s*key\b|[?&]key=|/bot\$?\{|\.login\(""", re.X)
SEND_PY = re.compile(r"\burlopen\b|(?<!\bos)(?<!\bwave)\.open\(|(?<!self\.)\b(?:open_|_open)\(|(?<!self\.)\bopener\(|\bHTTPS?Connection\(|\bIMAP4(?:_SSL)?\(|\bSMTP(?:_SSL)?\(")
SEND_JS = re.compile(r"(?<![\w.$])fetch\b(?!\s*:)|\bhttps?\.(?:request|get)\(")
SAFE_PY, SAFE_JS = re.compile(r"\bkey_domains\.(?:to|open_with_key|is_allowed)\b"), re.compile(r"\bfetchWithKey\(|(?<![\w.])to\(\s*[\w\"']")
NEVER = re.compile(r"(?!)")
# o Home Assistant e o Supervisor; o X-App, que vai em todo pedido de um módulo a outro; e o navegador virtual, que roda no próprio CorrerIA
HOUSE = re.compile(r"""\bHA_API\b|\bHA_REST\b|\bSUPERVISOR\b|//supervisor/|\bself\.(?:sup|supervisor|rest|neko)\b|\bthis\.(?:rest|restUrl|ha)\b|["'][Xx]-[Aa]pp["']""")
READ = re.compile(r"\.get\(\s*[\"'](?:Authorization|Cookie)[\"']")  # lê o cabeçalho de quem chegou: não manda nada
COMMENT = re.compile(r"/\*[\s\S]*?\*/|^[ \t]*//.*$|(?<=[\s;,{}()])//\s.*$|^import .*$", re.M)
BEFORE, AFTER = 700, 500  # letras em volta de um fetch, onde moram os cabeçalhos dele
EXEMPT = {
    "apps/correria/app/ai/oauth.py": "quem dá a chave é o CorrerIA; daqui só sai a leitura da ficha de quem pede para entrar, sem nenhuma",
    "apps/correria/app/integrations/mcp_client.py": "o endereço do MCP e a chave dele são os que a pessoa escreveu",
    "apps/correria/app/integrations/photo_album.py": "a chave é um pedaço do link do álbum que a pessoa colou, e só volta ao Google Fotos",
    "apps/gerencia/app/integrations/mailbox.py": "o servidor de e-mail é o que a pessoa escolheu ou escreveu",
    "site/app/lib/gate.js": "a porta do site: leva o pedido da pessoa aos módulos da casa",
    "site/app/lib/notices.js": "o endereço vem do navegador da pessoa, e a assinatura só vale nele",
}


def files():
    names = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True).stdout.split("\n")
    out = {}
    for name in names:
        if CODE.match(name) and name not in BASE and os.path.isfile(os.path.join(ROOT, name)):
            with open(os.path.join(ROOT, name), encoding="utf-8") as f:
                out[name] = f.read()
    return out


def _python_parts(source):
    """[(o nome, o código sem comentário nem descrição)] de cada função, e, com o nome vazio, o arquivo sem as funções que falam com a casa: a chave pode entrar no
    pedido numa função e sair por outra."""
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef)) and ast.get_docstring(node, clean=False) is not None:
            node.body = node.body[1:] or [ast.Pass()]
    functions = [(n, ast.unparse(n)) for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]
    at_home = {id(n) for n, text in functions if HOUSE.search(text)}
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef)):
            node.body = [n for n in node.body if id(n) not in at_home] or [ast.Pass()]
    return [(n.name, text) for n, text in functions] + [("", ast.unparse(tree).replace("self.open", "open"))]


def _script_parts(source):
    text = COMMENT.sub("", source)
    return [(f"fetch na letra {m.start()}", text[max(0, m.start() - BEFORE):m.end() + AFTER]) for m in SEND_JS.finditer(text)] + [("", text)]


def is_guarded(path, source):
    """O arquivo passa alguma chave pela lista?"""
    return SAFE_PY.search(source) is not None if path.endswith(".py") else "key-domains.js" in source and SAFE_JS.search(source) is not None


def exits(path, source):
    """Os pedaços do arquivo que mandam uma chave para fora sem passar pela lista."""
    python = path.endswith(".py")
    if not SECRET.search(source) or not (SEND_PY.search(source.replace("self.open", "open")) if python else SEND_JS.search(source)):
        return []
    send, safe, bad = SEND_PY if python else SEND_JS, SAFE_PY if python else SAFE_JS if is_guarded(path, source) else NEVER, []
    for name, text in _python_parts(source) if python else _script_parts(source):
        if SECRET.search(READ.sub("", text)) and send.search(text) and not safe.search(text) and not HOUSE.search(text):
            bad.append(name)
    return bad


def problems(sources, known, exempt=None):
    exempt = EXEMPT if exempt is None else exempt
    bad = []
    for path, source in sorted(sources.items()):
        found = exits(path, source)
        if path in exempt:
            continue
        if found:
            where = ", ".join(x for x in found if x)
            bad.append(f"{path}{f' ({where})' if where else ''}: uma chave sai sem passar pela lista dos domínios (key_domains.open_with_key, fetchWithKey ou to)")
    bad += [f"tools/key_exits.py: {path} está no EXEMPT e não leva mais nenhuma chave" for path in sorted(exempt) if path not in sources or not exits(path, sources[path])]
    guarded = "\n".join(s for p, s in sources.items() if is_guarded(p, s))
    bad += [f"{LIST}: ninguém usa a chave de {name}" for name in known["keys"] if not re.search(rf"[\"']{name}[\"']", guarded)]
    everything = "\n".join(sources.values())
    return bad + [f"{LIST}: ninguém usa o endereço {name}" for name in known["addresses"] if not re.search(rf"[\"']{name}[\"']", everything)]


def main(args):
    sources = files()
    with open(os.path.join(ROOT, LIST), encoding="utf-8") as f:
        known = json.load(f)
    if "--list" in args:
        for path, source in sorted(sources.items()):
            if path in EXEMPT:
                print(f"{path}: fora da lista ({EXEMPT[path]})")
            elif is_guarded(path, source):
                print(f"{path}: pela lista")
    bad = problems(sources, known)
    print("\n".join(bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
