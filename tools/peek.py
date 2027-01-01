#!/usr/bin/env python3
"""Procura e lê só o pedaço que interessa, sempre com tamanho certo: o que serve no lugar do grep solto e de abrir um arquivo inteiro. Vale em qualquer IA.

  python3 tools/peek.py apps/economia frete             onde está: os arquivos, quantas vezes e as primeiras linhas
  python3 tools/peek.py apps/economia/web/screens/route.js frete     as funções daquele arquivo em que a palavra aparece, inteiras
  python3 tools/peek.py apps/economia/web/screens/route.js 120-180   estas linhas
  python3 tools/peek.py apps/economia/web/screens/route.js           o índice do arquivo: cada função e a linha dela

Com --tests, a procura olha também os testes. A palavra é uma expressão regular, sem diferença de maiúscula. Fica de fora o que é gerado ou copiado.
O que não coube é dito no fim, com o que fazer para ver."""
import os
import re
import sys

import code_map

ROOT = code_map.ROOT
FILES, HITS, WIDTH, LINES = 12, 3, 170, 160  # arquivos e linhas por arquivo numa procura; letras por linha; linhas de código por resposta
LONG, AROUND = 70, 14  # uma função maior que isto sai só em volta do que se procura
WIDE = ("", ".", "apps", "shared", "site", "android", "tools", "docs")  # largo demais para uma palavra só


def cut(text):
    text = text.rstrip()
    return text if len(text) <= WIDTH else f"{text[:WIDTH]} …"


def blocks(lines, ext):
    """[(primeira, última, nome)] de cada função, classe ou constante do alto do arquivo, contando de 1. O que vem antes da primeira é o começo do arquivo."""
    starts = [(1, "o começo do arquivo")]
    for n, line in enumerate(lines, 1):
        m = (code_map.PY_DEF if ext == ".py" else code_map.JS_DEF).match(line) if ext in (".py", ".js", ".mjs") else None
        if m:
            name = next(g for g in m.groups() if g)
            first = n
            while first - 1 > starts[-1][0] and re.match(r"\s*(?://|#|/\*|\*|@)", lines[first - 2]):  # o comentário e o decorador de cima são dela
                first -= 1
            starts.append((first, name))
    return [(a, (starts[i + 1][0] - 1 if i + 1 < len(starts) else len(lines)), name) for i, (a, name) in enumerate(starts) if name != starts[0][1] or len(starts) == 1 or starts[1][0] > 1]


def search(folder, word, tests):
    """As linhas com a palavra, primeiro de onde ela mais aparece. Nunca mais de FILES arquivos."""
    found = []
    for f in code_map.files(folder):
        if not tests and re.search(r"(?:^|/)tests?/", f):
            continue
        hits = [(n, line) for n, line in enumerate(code_map.read(f).split("\n"), 1) if word.search(line)]
        if hits:
            found.append((f, hits))
    found.sort(key=lambda x: -len(x[1]))
    for f, hits in found[:FILES]:
        print(f"{f} ({len(hits)})")
        for n, line in hits[:HITS]:
            print(f"  {n}: {cut(line.strip())}")
    if not found:
        print(f"Nada em {folder}." + ("" if tests else " Nos testes: --tests."))
    elif len(found) > FILES:
        print(f"Mais {len(found) - FILES} arquivos: escolha uma pasta de dentro ou uma palavra mais certa.")
    return 0 if found else 1


def near(a, b, name, hits):
    """Uma função comprida vira os trechos em volta de cada achado; os que se tocam viram um só."""
    if b - a < LONG:
        return [(a, b, name)]
    out = [(a, min(a + 2, b), name)]
    for n in hits:
        first, last = max(a, n - AROUND), min(b, n + AROUND)
        if first <= out[-1][1] + 1:
            out[-1] = (out[-1][0], max(out[-1][1], last), name)
        else:
            out.append((first, last, name))
    return out


def show(file, lines, parts):
    """Os pedaços pedidos, até LINES linhas. O que não coube sai com o comando que mostra."""
    left = LINES
    for a, b, name in parts:
        if left <= 0:
            print(f"… {name}: {a}-{b}")
            continue
        last = min(b, a + left - 1)
        print(f"== {name} ({a}-{b})")
        print("\n".join(f"{n}: {cut(lines[n - 1])}" for n in range(a, last + 1)))
        if last < b:
            print(f"… segue até {b}: python3 tools/peek.py {file} {last + 1}-{b}")
        left -= last - a + 1


def main(args):
    tests, args = "--tests" in args, [a for a in args if a != "--tests"]
    if not args:
        print(__doc__)
        return 1
    place, what = args[0].replace(os.sep, "/").strip("/"), " ".join(args[1:])
    path = os.path.join(ROOT, place)
    if os.path.isfile(path):
        lines = code_map.read(place).rstrip("\n").split("\n")
        every = blocks(lines, os.path.splitext(place)[1])
        if not what:
            print("\n".join(f"{a}-{b} {name}" for a, b, name in every[:LINES]))
            return 0
        if m := re.fullmatch(r"(\d+)-(\d+)", what):
            a, b = max(1, int(m[1])), min(len(lines), int(m[2]))
            show(place, lines, [(a, b, "linhas")] if a <= b else [])
            return 0
        word = re.compile(what, re.I)
        hits = [n for n, line in enumerate(lines, 1) if word.search(line)]
        parts = [x for a, b, name in every if (inside := [n for n in hits if a <= n <= b]) for x in near(a, b, name, inside)]
        show(place, lines, parts)
        if not parts:
            print(f"«{what}» não está em {place}.")
        return 0 if parts else 1
    if not os.path.isdir(path):
        print(f"{place} não existe.")
        return 1
    if not what:
        print(f"Uma pasta pede uma palavra. O que há em cada arquivo: python3 tools/code_map.py {place.split('/')[-1]}")
        return 1
    if place in WIDE:
        print("Largo demais: diga o módulo (apps/<módulo>) ou a pasta (shared/web). Não sabe qual? python3 tools/code_map.py mostra todos.")
        return 1
    return search(place, re.compile(what, re.I), tests)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
