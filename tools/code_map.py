#!/usr/bin/env python3
"""O mapa do código: cada arquivo, uma linha do que ele faz e onde estão as funções. Para a IA achar o lugar sem ler tudo.

  python3 tools/code_map.py                     as pastas, com o tamanho de cada app
  python3 tools/code_map.py gerencia            os arquivos do GerencIA, com o que cada um faz
  python3 tools/code_map.py gerencia fatura     só o que tem «fatura» no nome da função, do arquivo ou na frase, com a linha
  python3 tools/code_map.py shared              a parte comum e quem usa cada arquivo

Feito na hora, do próprio código: nunca fica velho. O que cada arquivo faz é a primeira frase do comentário do alto dele."""
import os
import re
import subprocess
import sys

import sync_shared

ROOT = sync_shared.ROOT
CODE = (".py", ".js", ".mjs", ".css", ".html", ".sh", ".kt")
PY_DEF = re.compile(r"^(?:async )?(?:def|class) (\w+)|^([A-Z][A-Z0-9_]{2,}) *=", re.M)
JS_DEF = re.compile(r"^(?:export )?(?:default )?(?:async )?(?:function\*?|class) +(\w+)|^(?:export )?(?:const|let) (\w+) *=|^  (?:static |async |get |set )*(#?\w+)\([^)\n]*\) *\{$", re.M)


def files(area):
    out = subprocess.run(["git", "-C", ROOT, "ls-files", "-co", "--exclude-standard", "--", area], capture_output=True, text=True, encoding="utf-8", check=True).stdout
    return [f for f in out.splitlines() if f.endswith(CODE) and ".min." not in f and "/fixtures/" not in f and os.path.exists(os.path.join(ROOT, f))]


def first_sentence(text, ext):
    """A primeira frase do comentário do alto."""
    if ext == ".py":
        m = re.match(r'(?:#![^\n]*\n)?(?:#[^\n]*\n)*\s*r?"""(.*?)"""', text, re.S)
        head = m.group(1) if m else ""
    else:
        m = re.match(r"(?:#![^\n]*\n)?\s*(?:/\*+(.*?)\*/|<!--(.*?)-->|((?:(?://|#)[^\n]*\n)+))", text, re.S)
        head = next((g for g in m.groups() if g), "") if m else ""
    head = re.sub(r"\s+", " ", re.sub(r"(?m)^\s*(?://+|#|\*)\s?", "", head)).strip()
    m = re.match(r"(.+?[.:;])(?:\s|$)", head)
    return (m.group(1) if m else head)[:180].rstrip(".:;")


def definitions(text, ext):
    rx = PY_DEF if ext == ".py" else JS_DEF if ext in (".js", ".mjs") else None
    if not rx:
        return []
    skip = {"if", "for", "while", "switch", "catch", "return", "function"}
    return [(n, text.count("\n", 0, m.start()) + 1) for m in rx.finditer(text) for n in [next(g for g in m.groups() if g)] if n not in skip]


def read(f):
    with open(os.path.join(ROOT, f), encoding="utf-8", errors="replace") as h:
        return h.read()


def users():
    out = {}
    for src, _, app in sync_shared.targets(sync_shared.load()):
        out.setdefault(src, []).append(app)
    return out


def main(args):
    if not args:
        for area in [*sorted(os.listdir(os.path.join(ROOT, "apps"))), "extras", "shared", "site", "android", "tools"]:
            path = area if os.path.isdir(os.path.join(ROOT, area)) else f"apps/{area}"
            if os.path.isdir(os.path.join(ROOT, path)):
                fs = files(path)
                code = [f for f in fs if "/tests/" not in f and "/testing/" not in f]
                print(f"{path}: {len(code)} arquivos, {sum(read(f).count(chr(10)) for f in code)} linhas (testes: {len(fs) - len(code)} arquivos)")
        return 0
    area, words = args[0], [w.lower() for w in args[1:]]
    path = area if os.path.isdir(os.path.join(ROOT, area)) else f"apps/{area}"
    if not os.path.isdir(os.path.join(ROOT, path)):
        sys.exit(f"tools/code_map.py: não achei {area}.")
    used, folder = users() if area == "shared" else {}, None
    every = files(path) + ([s for s, apps in users().items() if area in apps and s.endswith(CODE)] if area != "shared" else [])
    for f in every:
        text, ext = read(f), os.path.splitext(f)[1]
        what, defs = first_sentence(text, ext), definitions(text, ext)
        if words:
            hits = [f"{n}:{line}" for n, line in defs if any(w in n.lower() for w in words)]
            if not hits and not any(w in (f + " " + what).lower() for w in words):
                continue
        elif "/tests/" in f or "/testing/" in f:
            continue
        else:
            hits = []
        here = os.path.dirname(f)
        if here != folder:
            print(f"\n{here}/")
            folder = here
        lines = text.count("\n")
        print(f"  {os.path.basename(f)} ({lines}){': ' + what if what else ''}" + (f"  [{', '.join(used[f])}]" if f in used else "") + (f"\n      {', '.join(hits[:40])}" if hits else ""))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
