#!/usr/bin/env python3
"""Leva as tabelas e o robô daqui para o repositório que as casas leem (CorrerIA-Code/.github), numa cópia dele já baixada, e diz o que falta. Não faz commit nem envia.

  python3 tools/tables/deliver.py <pasta do .github>            só compara
  python3 tools/tables/deliver.py <pasta do .github> --copy     copia o que mudou

Antes, na pasta dele: git pull --rebase. O robô grava ali todo dia: uma tabela que ele deixou mais nova que a daqui não é copiada, e é a daqui que tem de receber a dele."""
import filecmp
import json
import os
import re
import shutil
import sys

import collect_links

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import doc_icons  # noqa: E402
TABLES, ROBOT = os.path.join(ROOT, "shared", "tables"), os.path.join(ROOT, "tools", "tables", "robot")
OWN = {"watch.json", "pending.json", "links.json", "page-links.json", "seen.json"}  # do robô, só lá


def day(path):
    with open(path, encoding="utf-8") as f:
        return str(json.load(f).get("updated") or "")


def pairs(target):
    """(de, para) de tudo o que mora nos dois."""
    yield from ((os.path.join(TABLES, n), os.path.join(target, "tables", n)) for n in sorted(os.listdir(TABLES)) if n.endswith(".json"))
    yield from ((os.path.join(ROBOT, n), os.path.join(target, "robot", n)) for n in sorted(os.listdir(ROBOT)) if n.endswith((".py", ".md")))
    yield os.path.join(ROBOT, "tables.yml"), os.path.join(target, ".github", "workflows", "tables.yml")


def main(args):
    if not args or not os.path.isdir(os.path.join(args[0], "tables")):
        print(__doc__)
        return 1
    target, copy, waiting = args[0], "--copy" in args, False
    for source, place in pairs(target):
        name = os.path.relpath(place, target).replace(os.sep, "/")
        if os.path.exists(place) and filecmp.cmp(source, place, shallow=False):
            continue
        if source.endswith(".json") and os.path.exists(place) and day(place) > day(source):
            print(f"{name}: a de lá é mais nova ({day(place)}). Traga para shared/tables antes.")
            waiting = True
            continue
        print(f"{name}: {'mudou' if os.path.exists(place) else 'novo'}{', copiado' if copy else ''}")
        if copy:
            shutil.copyfile(source, place)
    place, fresh = os.path.join(target, "robot", "page-links.json"), collect_links.dump()  # os links das telas e do manual, tirados do código e dos textos de agora
    old = ""
    if os.path.exists(place):
        with open(place, encoding="utf-8", newline="") as f:
            old = f.read()
    if old != fresh:
        print(f"robot/page-links.json: {'mudou' if old else 'novo'}{', copiado' if copy else ''}")
        if copy:
            with open(place, "w", encoding="utf-8", newline="\n") as f:
                f.write(fresh)
    with open(os.path.join(target, "tables", "README.md"), encoding="utf-8") as f:
        listed = set(re.findall(r"^\| `([\w-]+\.json)`", f.read(), re.M))
    for name in (n for n in ("README.md", "tables/README.md") if os.path.exists(os.path.join(target, n))):  # os que só existem lá: um ícone em cada título
        with open(os.path.join(target, name), encoding="utf-8", newline="") as f:
            page = f.read()
        dressed, _ = doc_icons.with_icons(page, name, doc_icons.names(), away=True)
        if dressed != page:
            print(f"{name}: título sem ícone{', posto' if copy else ''}")
            if copy:
                with open(os.path.join(target, name), "w", encoding="utf-8", newline="\n") as f:
                    f.write(dressed)
    here = {n for n in os.listdir(TABLES) if n.endswith(".json")}
    for name in sorted(here - listed):
        print(f"tables/README.md: falta a linha de {name} (o que tem e qual módulo usa)")
    for name in sorted((listed | {n for n in os.listdir(os.path.join(target, 'tables')) if n.endswith('.json')}) - here - OWN):
        print(f"{name}: está lá e não aqui. Nenhum módulo usa mais? Uma casa com a versão antiga ainda usa: não apague.")
    return 1 if waiting else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
