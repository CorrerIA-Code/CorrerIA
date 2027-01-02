#!/usr/bin/env python3
"""Monta o DOCS.md de cada app (a página Documentação do Home Assistant e a fonte do «Como faço para…?») a partir de docs/topics.

    python tools/build_docs.py [app …]     monta os DOCS.md
    python tools/build_docs.py --check     só confere; sai com 1 se algum está fora de dia

docs/topics/index.json diz, para cada app, os assuntos na ordem (common/… é de mais de um app) e o valor de cada {{palavra}}. O {{id}} é o
identificador do módulo (modules.py), nas pastas de share/ e de media/.
Num assunto, um título de seis # diz em quais manuais entra o que vem depois dele, até o próximo: `###### Só: GerencIA, EconomIA`,
`###### Menos: CorrerIA` ou `###### Em todos`. Ele fica à vista de quem lê o assunto no GitHub e não vai para o manual, como a nota do começo (`> `).

docs/icons.json diz o ícone de cada seção, pelo nome no shared/icons/icon-set.js: ele sai na cor do módulo, em apps/<app>/docs/icons/. A parte dos módulos do docs/README.md também sai daqui, e o
ícone no título dos outros documentos (doc_icons.py)."""
import html
import json
import re
import sys
from pathlib import Path

import doc_icons
import join_web
import modules

ROOT = Path(__file__).resolve().parents[1]
TOPICS = ROOT / "docs" / "topics"
README = ROOT / "docs" / "README.md"
RAW = "https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main"
PAGE = "https://github.com/CorrerIA-Code/CorrerIA/blob/main"
DEMO = "https://correria-code.github.io/CorrerIA/#/correria"
COLORS = {"correria": "#d98a00", "cronologia": "#0e9aa7", "resolvia": "#d9443a", "memoria": "#8b5cf6", "gerencia": "#2f7de1", "inventaria": "#b38600", "economia": "#1f9d6b",
          "odisseia": "#8b5cf6"}
GRAY = "#768390"  # a dos assuntos de todos: aparece no claro e no escuro
# as palavras do comentário são as que ninguém pergunta: o manual.py lê esta linha como um trecho a mais
HEAD = "<!-- Compilado por tools/build_docs.py; origem: docs/topics -->\n\n"
MARK = re.compile(r"###### (?:(Só|Menos): (.+)|Em todos)$")
COLUMNS = 3  # do índice
WIDTH = 900  # de toda tabela, em pontos: o GitHub encolhe a que não diz a largura das colunas
NOTE = "> Este arquivo monta o manual de vários módulos."
WORD = re.compile(r"\{\{([a-z_][a-z0-9_]*)\}\}")  # as contas do Home Assistant, «{{ states(...) }}», têm espaço e ficam como estão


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
            title = re.sub(r"<[^>]*>(?:&nbsp;)?", "", m[2]).strip()
            anchor = re.sub(r"[^\w\- ]", "", title.lower()).replace(" ", "-")
            again = seen[anchor] = seen.get(anchor, -1) + 1
            if len(m[1]) == 2:
                out.append((title.replace("*", ""), f"{anchor}-{again}" if again else anchor))
    return out


def icons():
    """{título da seção: o nome do ícone} e {nome: o desenho}."""
    sections = json.loads((ROOT / "docs" / "icons.json").read_text(encoding="utf-8"))["icons"]
    return {t: n for n, here in sections.items() for t in here}, join_web.icons()


def icon(title, folder, size=18):
    """O ícone de uma seção, numa imagem. folder: onde estão os da cor dela."""
    names = icons()[0]
    if title not in names:
        raise Wrong(f"docs/icons.json: falta o ícone da seção «{title}»")
    return f'<img src="{RAW}/{folder}/{names[title]}.svg" width="{size}" height="{size}" align="absmiddle" alt="">'


def columns(links):
    """Os links em três colunas iguais, numa linha só; a que sobra fica vazia, para toda tabela ter a mesma largura."""
    rows = -(-len(links) // COLUMNS)
    return "".join(f'<td width="{WIDTH // COLUMNS}" valign="top">{"<br>".join(links[i * rows:(i + 1) * rows])}</td>' for i in range(COLUMNS))


def with_index(text, app=""):
    """O índice antes do primeiro assunto: uma tabela numa linha só, que o «Como faço para…?» pula (manual.py, manual.js). Com o app, cada
    seção ganha o ícone dela, no índice e no título."""
    folder = f"apps/{app}/docs/icons"
    links = [(f"{icon(title, folder, 16)}&nbsp; " if app else "") + f'<a href="#{anchor}">{html.escape(title)}</a>' for title, anchor in titles(text)]
    if not links:
        return text
    table = f'<table><tr><th colspan="{COLUMNS}">Nesta página</th></tr><tr>{columns(links)}</tr></table>'
    if app:
        text = with_icons(text, folder)
    return re.sub(r"^## ", lambda _: f"{table}\n\n## ", text, count=1, flags=re.M)


def with_icons(text, folder):
    out, code = [], False
    for line in text.split("\n"):
        code ^= line.lstrip().startswith("```")
        m = None if code else re.match(r"## (.+)", line)
        out.append(f"## {icon(m[1].strip().replace('*', ''), folder, 24)}&nbsp;{m[1]}" if m else line)  # com espaço comum, o endereço da seção mudaria
    return "\n".join(out)


def modules_bar(apps, current):
    """Os logos dos módulos, que levam de um manual ao outro."""
    logo = lambda a, c: f'<img src="{RAW}/apps/{a}/icon.png" width="{44 if a == current else 32}" alt="{c["words"]["nome"]}" title="{c["words"]["nome"]}">'
    return '<p align="center">' + "&nbsp;&nbsp;".join(logo(a, c) if a == current else f'<a href="{PAGE}/apps/{a}/DOCS.md">{logo(a, c)}</a>' for a, c in apps.items()) + "</p>"


def write_titles(check):
    """(os documentos em que faltava um ícone, {pasta: os ícones que eles usam})."""
    old, used, known = [], {doc_icons.HOUSE: doc_icons.of_house()}, doc_icons.names()
    for name in doc_icons.documents():
        path = ROOT / name
        text = path.read_text(encoding="utf-8")
        fresh, icons_here = doc_icons.with_icons(text, name, known)
        used.setdefault(doc_icons.folder_of(name), set()).update(icons_here)
        if fresh != text:
            old.append(name)
            if not check:
                path.write_text(fresh, encoding="utf-8", newline="\n")
    return old, used


def write_icons(apps, check, more=None):
    """Os ícones de cada módulo, na cor dele, e os cinza dos assuntos de todos. more: os dos outros documentos. Devolve o que estava fora de dia."""
    names, drawings = icons()
    old, sets = [], {"docs/icons": (GRAY, {topic_icon(t) for c in apps.values() for t in c["topics"] if t.startswith("common/")})}
    for app in apps:
        own = {topic_icon(t) for t in apps[app]["topics"] if t.startswith(f"{app}/")}
        sets[f"apps/{app}/docs/icons"] = (COLORS[app], own | {names[t] for t, _ in titles(build(app, apps))})
    for folder, (color, used) in sets.items():
        for name in sorted(used | (more or {}).get(folder, set())):
            path = ROOT / folder / f"{name}.svg"
            svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" '
                   f'stroke-linejoin="round">{drawings[name].replace("currentColor", color)}</svg>\n')
            if not path.is_file() or path.read_text(encoding="utf-8") != svg:
                old.append(f"{folder}/{name}.svg")
                if not check:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text(svg, encoding="utf-8", newline="\n")
    return old


def build(app, apps):
    conf, parts = apps[app], []
    words = {"id": modules.module_id(app), **conf["words"]}
    for topic in conf["topics"]:
        path = TOPICS / f"{topic}.md"
        if not path.is_file():
            raise Wrong(f"index.json: {app} pede {topic}, que não existe")
        text = cut(doc_icons.plain(path.read_text(encoding="utf-8")), app, {a: c["words"]["nome"] for a, c in apps.items()}, f"{topic}.md")

        def word(m, topic=topic):
            if m[1] not in words:
                raise Wrong(f"{topic}.md: falta a palavra {m[1]} do {app} no index.json")
            return words[m[1]]

        parts.append(WORD.sub(word, text).strip())
    text = with_index(re.sub(r"\n{3,}", "\n\n", "\n\n".join(p for p in parts if p)), app)
    return HEAD + text.replace("<table><tr><th", f"{modules_bar(apps, app)}\n\n<table><tr><th", 1) + "\n"


def topic_icon(topic):
    """O nome do ícone de um assunto: o da primeira seção dele."""
    m = re.search(r"^## (.+)$", doc_icons.plain((TOPICS / f"{topic}.md").read_text(encoding="utf-8")), re.M)
    title = "Primeiros passos" if topic.endswith("/start") else m[1].replace("*", "").strip() if m else ""
    return icons()[0].get(title, "file-text")


def readme(apps):
    """A parte do docs/README.md que sai dos assuntos: os 8 manuais, os assuntos de cada um e os de todos."""
    about = {a: re.search(r"<p align=\"center\">([^<]+)</p>", (ROOT / "apps" / a / "README.md").read_text(encoding="utf-8"))[1] for a in apps}
    card = lambda a, c: (f'<td width="{WIDTH // 4}" align="center" valign="top"><a href="../apps/{a}/DOCS.md"><img src="../apps/{a}/icon.png" width="64" alt=""><br><b>{c["words"]["nome"]}</b></a><br><sub>{about[a]}</sub></td>')
    cards, titles_of = [card(a, c) for a, c in apps.items()], json.loads((TOPICS / "index.json").read_text(encoding="utf-8"))["titles"]
    out = ["## Os manuais", "", "<table>", *(f"<tr>\n{chr(10).join(cards[i:i + 4])}\n</tr>" for i in range(0, len(cards), 4)), "</table>", "", "## Os assuntos de cada módulo", ""]
    link = lambda t, folder: f'<img src="{folder}/{topic_icon(t)}.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="topics/{t}.md">{html.escape(titles_of[t])}</a>'
    for a, c in apps.items():
        own = [t for t in c["topics"] if t.startswith(f"{a}/") and t in titles_of]
        out += [f'### <img src="../apps/{a}/icon.png" width="28" height="28" align="absmiddle" alt=""> {c["words"]["nome"]}', "",
                f'<table><tr>{columns([link(t, f"../apps/{a}/docs/icons") for t in own])}</tr></table>', ""]
    who = {}
    for t in dict.fromkeys(t for c in apps.values() for t in c["topics"] if t.startswith("common/")):
        inside = [a for a in apps if t in apps[a]["topics"]]
        if t in titles_of:
            missing = [apps[a]["words"]["nome"] for a in apps if a not in inside]
            label = "Em todos os módulos" if not missing else f"Em todos, menos no {missing[0]}" if len(missing) == 1 else "Só no " + ", ".join(apps[a]["words"]["nome"] for a in inside)
            who.setdefault(label, []).append(t)
    out += ["## Os assuntos que se repetem", "", "Cada um está escrito uma vez só e entra no manual dos módulos que o usam.", ""]
    for label, topics in sorted(who.items(), key=lambda w: -len(w[1])):
        out += [f"**{label}**", "", f'<table><tr>{columns([link(t, "icons") for t in topics])}</tr></table>', ""]
    return "\n".join(out)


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
        page = README.read_text(encoding="utf-8")
        fresh = re.sub(r"(<!-- modules -->\n).*?(<!-- /modules -->)", lambda m: f"{m[1]}\n{readme(apps)}\n{m[2]}", doc_icons.plain(page), flags=re.S)
        if fresh != doc_icons.plain(page):
            old.append("docs/README.md")
            if not check:
                README.write_text(fresh, encoding="utf-8", newline="\n")
        without, more = write_titles(check)
        old += without + write_icons(apps, check, more)
    except (Wrong, doc_icons.Missing) as e:
        print(e)
        return 1
    if check and old:
        print(f"Manual fora de dia: {', '.join(old)}. Rode python tools/build_docs.py")
        return 1
    print("Manuais em dia" if not old else f"Montado: {len(old)} arquivo(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
