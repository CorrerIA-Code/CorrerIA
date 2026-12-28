#!/usr/bin/env python3
"""Monta o DOCS.md de cada app (a página Documentação do Home Assistant e a fonte do «Como faço para…?») a partir de docs/topics.

    python tools/build_docs.py [app …]     monta os DOCS.md
    python tools/build_docs.py --check     só confere; sai com 1 se algum está fora de dia

docs/topics/index.json diz, para cada app, os assuntos na ordem (common/… é de mais de um app) e o valor de cada {{palavra}}.
Num assunto, `<!-- only: gerencia, economia -->` … `<!-- end -->` só entra nesses apps, e `<!-- except: … -->`, em todos menos nesses."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOPICS = ROOT / "docs" / "topics"
# as palavras do comentário são as que ninguém pergunta: o manual.py lê esta linha como um trecho a mais
HEAD = "<!-- Compilado por tools/build_docs.py; origem: docs/topics -->\n\n"
BLOCK = re.compile(r"<!-- (only|except): ([a-z, ]+) -->$")
WORD = re.compile(r"\{\{([a-z_]+)\}\}")  # as contas do Home Assistant, «{{ states(...) }}», têm espaço e ficam como estão


class Wrong(Exception):
    """Um erro num assunto ou no index.json."""


def index():
    return json.loads((TOPICS / "index.json").read_text(encoding="utf-8"))["apps"]


def cut(text, app, names, where):
    """O assunto só com os blocos deste app."""
    out, inside, keep = [], False, True
    for n, line in enumerate(text.split("\n"), 1):
        m = BLOCK.match(line)
        if m:
            who = {x.strip() for x in m[2].split(",")}
            if inside or who - set(names):
                raise Wrong(f"{where}:{n}: bloco dentro de outro, ou app que não existe: {line}")
            inside, keep = True, (app in who) == (m[1] == "only")
        elif line == "<!-- end -->":
            if not inside:
                raise Wrong(f"{where}:{n}: end sem começo")
            inside, keep = False, True
        elif line.startswith("<!--"):
            raise Wrong(f"{where}:{n}: comentário que não conheço: {line}")
        elif keep:
            out.append(line)
    if inside:
        raise Wrong(f"{where}: falta um end")
    return "\n".join(out)


def build(app, apps):
    conf, parts = apps[app], []
    for topic in conf["topics"]:
        path = TOPICS / f"{topic}.md"
        if not path.is_file():
            raise Wrong(f"index.json: {app} pede {topic}, que não existe")
        text = cut(path.read_text(encoding="utf-8"), app, apps, f"{topic}.md")

        def word(m, topic=topic):
            if m[1] not in conf["words"]:
                raise Wrong(f"{topic}.md: falta a palavra {m[1]} do {app} no index.json")
            return conf["words"][m[1]]

        parts.append(WORD.sub(word, text).strip())
    return HEAD + re.sub(r"\n{3,}", "\n\n", "\n\n".join(p for p in parts if p)) + "\n"


def unused(apps):
    used = {t for c in apps.values() for t in c["topics"]}
    return sorted(t for t in (p.relative_to(TOPICS).with_suffix("").as_posix() for p in TOPICS.rglob("*.md")) if t not in used)


def main(args):
    check = "--check" in args
    try:
        apps = index()
        chosen = [a for a in args if a != "--check"] or list(apps)
        if set(chosen) - set(apps):
            raise Wrong(f"app que não existe: {', '.join(sorted(set(chosen) - set(apps)))}")
        if unused(apps):
            raise Wrong(f"assunto que nenhum app usa: {', '.join(unused(apps))}")
        old = []
        for app in chosen:
            if not apps[app]["topics"]:
                raise Wrong(f"o {app} está sem assuntos no index.json")
            path, text = ROOT / "apps" / app / "DOCS.md", build(app, apps)
            if not path.is_file() or path.read_text(encoding="utf-8") != text:
                old.append(app)
                if not check:
                    path.write_text(text, encoding="utf-8", newline="\n")
    except Wrong as e:
        print(e)
        return 1
    if check and old:
        print(f"DOCS.md fora de dia: {', '.join(old)}. Rode python tools/build_docs.py")
        return 1
    print("DOCS.md em dia" if not old else f"DOCS.md montado: {', '.join(old)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
