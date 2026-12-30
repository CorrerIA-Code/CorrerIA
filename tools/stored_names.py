#!/usr/bin/env python3
"""O nome do que já está gravado na casa das pessoas nunca some do código: um arquivo ou uma tabela com o nome trocado começa vazio, e o que
a pessoa tinha fica para trás.

  python3 tools/stored_names.py          confere com tools/baselines/stored-names.json; o tools/check.py roda
  python3 tools/stored_names.py --base   anota os nomes novos (nunca tira um; o que saiu de propósito se tira à mão)

Olha os arquivos de dados, as tabelas do banco e o que fica no navegador, só no código, nunca num comentário. Só a biblioteca padrão."""
import ast
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = os.path.join(ROOT, "tools", "baselines", "stored-names.json")
CODE = re.compile(r"(?:apps/([^/]+)/(?:app|rootfs/app|web|frontend/src|page)|(shared)/(?:python|node|web|lit|browser)|(site)/app)/.+\.(?:py|js|mjs)$")
GENERATED = re.compile(r"/www/|/vendor/|/tests?/|\.test\.")
FILE = re.compile(r"(?:^|/)([\w.-]+\.(?:json|jsonl|db|key|pem|enc))$")
MENTIONS = re.compile(r"\.(?:json|jsonl|db|key|pem|enc)[\"'`]|\b(?:mapas|listas)\b|Storage\.")  # sem nada disto, o arquivo nem é lido por dentro
TABLES = re.compile(r"[\"']?\b(?:mapas|listas)[\"']?\s*:\s*\{([^{}]*)\}")
PAIR = re.compile(r":\s*[\"']([\w-]+)[\"']")
STORAGE = re.compile(r"\b(?:local|session)Storage\.(?:get|set|remove)Item\(\s*[\"']([^\"']+)[\"']")
COMMENT = re.compile(r"/\*[\s\S]*?\*/|^[ \t]*//.*$|(?<=[\s;,{}()])//\s.*$|^(?:import|export) .* from .*$", re.M)


def python_texts(source):
    tree = ast.parse(source)
    docs = {id(n.value) for n in ast.walk(tree) if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant)}
    return [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs]


def names_in(path, source):
    """Os nomes gravados que este arquivo de código usa."""
    if not MENTIONS.search(source):
        return set()
    if path.endswith(".py"):
        texts, code = python_texts(source), re.sub(r"(?m)^\s*#.*$", "", source)
    else:
        code = re.sub(COMMENT, "", source)
        texts = [a or b or c for a, b, c in re.findall(r"\"([^\"\n]*)\"|'([^'\n]*)'|`([^`\n]*)`", code)]
    found = {m[1] for t in texts if (m := FILE.search(t))}
    return found | {t for block in TABLES.findall(code) for t in PAIR.findall(block)} | set(STORAGE.findall(code))


def now():
    files = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True).stdout.split("\n")
    out = {}
    for f in files:
        m = CODE.match(f)
        if m and not GENERATED.search(f) and os.path.isfile(os.path.join(ROOT, f)):
            with open(os.path.join(ROOT, f), encoding="utf-8") as h:
                out.setdefault(m[1] or m[2] or m[3], set()).update(names_in(f, h.read()))
    return out


def compare(known, found):
    bad = [f"{module}: «{name}» sumiu do código e está gravado na casa das pessoas. Volte o nome dele; se saiu de propósito, tire do tools/baselines/stored-names.json"
           for module, names in sorted(known.items()) for name in sorted(set(names) - found.get(module, set()))]
    new = [f"{module}: «{name}» é um nome novo de dado. Anote com: python3 tools/check.py --base"
           for module, names in sorted(found.items()) for name in sorted(names - set(known.get(module, [])))]
    return bad, new


def main(args):
    found = now()
    known = {}
    if os.path.exists(BASE):
        with open(BASE, encoding="utf-8") as f:
            known = json.load(f)
    if "--base" in args:
        known = {m: sorted(set(known.get(m, [])) | found.get(m, set())) for m in sorted(set(known) | set(found))}
        with open(BASE, "w", encoding="utf-8", newline="\n") as f:
            json.dump(known, f, ensure_ascii=False, indent=1)
            f.write("\n")
    bad, new = compare(known, found)
    print("\n".join(bad + new), end="\n" if bad or new else "")
    return 1 if bad or new else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
