"""O ícone no título de todo documento que uma pessoa lê, no jeito do manual: o README, os guias, os assuntos do manual e o repositório das tabelas. Quem roda é o build_docs.py, e o
deliver.py no repositório das tabelas. O ícone de cada título está no docs/icons.json; um título novo sem ícone não é publicado. Ficam de fora o que só a IA lê e o que o GitHub ou
outro programa usa como está (AGENTS.md, skills, regras, DESIGN.md, CHANGELOG, modelos de issue, páginas de teste)."""
import json
import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = "https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main"
HOUSE = "apps/correria/docs/icons"  # a cor do CorrerIA, nos documentos que não são de um módulo só
OF_ALL = "docs/icons"  # a cinza, nos assuntos que valem para todos
SKIP = re.compile(r"(?:^|/)(?:AGENTS|CLAUDE|CHANGELOG|DOCS|DESIGN)\.md$|^\.agents/|^\.github/|^\.claude/|/docs/rules/|^shared/tests/|node_modules/")
# o que sai do repositório: a loja do Home Assistant mostra o README do módulo, e o robô mora no das tabelas
AWAY = re.compile(r"^apps/[^/]+/README\.md$|^tools/tables/robot/README\.md$")
TITLE = re.compile(r"(#{1,2}) (.+)$")
ICON = re.compile(r"^(#{1,6} )<img [^>]*>&nbsp;", re.M)
MODULE = r"(?:CorrerIA|CronologIA|ResolvIA|MemorIA|GerencIA|InventarIA|EconomIA|OdisseIA)"
SIZES = {"#": 28, "##": 24}


class Missing(Exception):
    """Um título sem ícone no docs/icons.json."""


def plain(text):
    """O documento sem os ícones dos títulos."""
    return ICON.sub(r"\1", text)


def names():
    """{título: o nome do ícone}: os do manual e os dos outros documentos."""
    kept = json.loads((ROOT / "docs" / "icons.json").read_text(encoding="utf-8"))
    return {title: icon for part in ("icons", "documents") for icon, titles in kept[part].items() for title in titles}


def of_house():
    """Os ícones que os documentos do CorrerIA e do repositório das tabelas podem usar."""
    return set(json.loads((ROOT / "docs" / "icons.json").read_text(encoding="utf-8"))["documents"])


def short(title):
    """O título sem o nome do módulo: «Testes do GerencIA» e «Testes do EconomIA» têm o mesmo ícone."""
    title = re.sub(r"[*`]", "", title).strip()
    return re.sub(rf"^{MODULE}: | d[oa] {MODULE}$| \(\d[\d.]*\)$|^\d+\. ", "", title)


def folder_of(path):
    """A pasta dos ícones de um documento: a cor do módulo dele."""
    m = re.match(r"(?:apps|docs/topics)/([^/]+)/", path)
    return HOUSE if not m else OF_ALL if m[1] == "common" else f"apps/{m[1]}/docs/icons"


def with_icons(text, path, known, away=False):
    """(o documento com um ícone em cada título, os ícones que ele usa)."""
    folder, out, used, code = folder_of(path), [], set(), False
    where = f"{RAW}/{folder}" if away or AWAY.search(path) else os.path.relpath(folder, os.path.dirname(path) or ".").replace(os.sep, "/")
    for number, line in enumerate(plain(text).split("\n"), 1):
        code ^= line.lstrip().startswith("```")
        m = None if code else TITLE.match(line)
        if m:
            icon = known.get(short(m[2])) or known.get(m[2].replace("*", "").strip())
            if not icon:
                raise Missing(f"{path}:{number}: o título «{short(m[2])}» não tem ícone. Ponha em «documents», no docs/icons.json")
            used.add(icon)
            line = f'{m[1]} <img src="{where}/{icon}.svg" width="{SIZES[m[1]]}" height="{SIZES[m[1]]}" align="absmiddle" alt="">&nbsp;{m[2]}'  # com espaço comum, o endereço da seção mudaria
        out.append(line)
    return "\n".join(out), used


def documents():
    """Os caminhos dos documentos para pessoas."""
    found = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-co", "--exclude-standard", "-z", "*.md"], capture_output=True, check=True).stdout.decode("utf-8")
    return [p for p in found.split("\0") if p and not SKIP.search(p) and (ROOT / p).is_file()]
