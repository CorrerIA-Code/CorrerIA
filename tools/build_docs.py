#!/usr/bin/env python3
"""Monta o DOCS.md de cada app (a página Documentação do Home Assistant e a fonte do «Como faço para…?») a partir de docs/topics.

    python tools/build_docs.py [app …]     monta os DOCS.md
    python tools/build_docs.py --check     só confere; sai com 1 se algum está fora de dia

docs/topics/index.json diz, para cada app, os assuntos na ordem (common/… é de mais de um app) e o valor de cada {{palavra}}.
Num assunto, um título de seis # diz em quais manuais entra o que vem depois dele, até o próximo: `###### Só: GerencIA, EconomIA`,
`###### Menos: CorrerIA` ou `###### Em todos`. Ele fica à vista de quem lê o assunto no GitHub e não vai para o manual, como a nota do começo (`> `)."""
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOPICS = ROOT / "docs" / "topics"
# as palavras do comentário são as que ninguém pergunta: o manual.py lê esta linha como um trecho a mais
HEAD = "<!-- Compilado por tools/build_docs.py; origem: docs/topics -->\n\n"
MARK = re.compile(r"###### (?:(Só|Menos): (.+)|Em todos)$")
COLUMNS = 3  # do índice
NOTE = "> Este arquivo monta o manual de vários módulos."
WORD = re.compile(r"\{\{([a-z_]+)\}\}")  # as contas do Home Assistant, «{{ states(...) }}», têm espaço e ficam como estão


class Wrong(Exception):
    """Um erro num assunto ou no index.json."""


def index():
    return json.loads((TOPICS / "index.json").read_text(encoding="utf-8"))["apps"]


def cut(text, app, names, where):
    """O assunto só com o que é deste app. names: {app: o nome dele}."""
    out, keep, lines = [], True, text.split("\n")
    for n, line in enumerate(lines, 1):
        m = MARK.match(line)
        if m:
            who = {x.strip() for x in (m[2] or "").split(",")} - {""}
            if who - set(names.values()):
                raise Wrong(f"{where}:{n}: módulo que não existe: {line}")
            keep = not m[1] or (names[app] in who) == (m[1] == "Só")
        elif line.startswith(("######", "<!--")):
            raise Wrong(f"{where}:{n}: marca que não conheço: {line}")
        elif (keep and not (n == 1 and line.startswith(NOTE))) or (not line and MARK.match(next((x for x in lines[n:] if x), ""))):  # o vão antes de uma marca é de todos
            out.append(line)
    return "\n".join(out)


def titles(text):
    """[(título, o endereço dele no GitHub)] dos assuntos (##), na ordem, fora dos trechos de código."""
    out, seen, code = [], {}, False
    for line in text.split("\n"):
        code ^= line.lstrip().startswith("```")
        m = None if code else re.match(r"(#{1,6}) (.+)", line)
        if m:
            anchor = re.sub(r"[^\w\- ]", "", m[2].strip().lower()).replace(" ", "-")
            again = seen[anchor] = seen.get(anchor, -1) + 1
            if len(m[1]) == 2:
                out.append((m[2].strip().replace("*", ""), f"{anchor}-{again}" if again else anchor))
    return out


def with_index(text):
    """O índice antes do primeiro assunto: uma tabela numa linha só, que o «Como faço para…?» pula (manual.py, manual.js)."""
    links = [f'<a href="#{anchor}">{html.escape(title)}</a>' for title, anchor in titles(text)]
    rows = -(-len(links) // COLUMNS)
    cells = "".join(f'<td valign="top">{"<br>".join(links[i:i + rows])}</td>' for i in range(0, len(links), rows)) if links else ""
    table = f'<table><tr><th colspan="{COLUMNS}">Nesta página</th></tr><tr>{cells}</tr></table>'
    return re.sub(r"^## ", lambda _: f"{table}\n\n## ", text, count=1, flags=re.M) if links else text


def build(app, apps):
    conf, parts = apps[app], []
    for topic in conf["topics"]:
        path = TOPICS / f"{topic}.md"
        if not path.is_file():
            raise Wrong(f"index.json: {app} pede {topic}, que não existe")
        text = cut(path.read_text(encoding="utf-8"), app, {a: c["words"]["nome"] for a, c in apps.items()}, f"{topic}.md")

        def word(m, topic=topic):
            if m[1] not in conf["words"]:
                raise Wrong(f"{topic}.md: falta a palavra {m[1]} do {app} no index.json")
            return conf["words"][m[1]]

        parts.append(WORD.sub(word, text).strip())
    return HEAD + with_index(re.sub(r"\n{3,}", "\n\n", "\n\n".join(p for p in parts if p))) + "\n"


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
