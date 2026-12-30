#!/usr/bin/env python3
"""A lista dos links de fora que uma pessoa abre: os das telas e os do manual, tirada do código e dos textos de agora. O deliver.py a leva para o robô, que abre cada um uma vez por mês.

  python3 tools/tables/collect_links.py    mostra a lista

Nenhum link se escreve aqui: o que entra ou sai de uma tela ou do manual entra ou sai da lista na próxima entrega. Os que saem de uma tabela (service-addresses) o robô lê na própria tabela."""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCREENS = [f"apps/{app}/{folder}" for app, folder in (*((app, "web") for app in ("correria", "gerencia", "inventaria", "economia", "odisseia")), *((app, "frontend/src") for app in ("cronologia", "memoria", "resolvia")))]
SCREENS += ["shared/web", "shared/lit"]
MANUAL = "docs/topics"
LINK = re.compile(r"""https://(?:[a-z0-9-]+\.)+[a-z]{2,}(?![\w.])(?:/[^\s"'`<>()\\|»«{}$…]*)?""", re.I)
MARKDOWN = re.compile(r"""\]\((https://[^\s()]+)\)|\bhref="(https://[^"\s]+)\"""")
# o que a tela carrega sozinha (letra, tocador), o endereço de exemplo e o que é nosso: ninguém abre pelo link
NOT_PAGES = re.compile(r"https://(?:fonts\.(?:googleapis|gstatic)\.com|sdk\.scdn\.co|raw\.githubusercontent\.com|www\.youtube\.com/iframe_api|[^/]*exempl[oe]\b|(?:www\.)?example\.com|site\.com\.br)")
SAMPLES = ("demo.js", "promotions.js")  # os dados de exemplo da demonstração
COMMENTS = re.compile(r"(?s)/\*.*?\*/|<!--.*?-->|(?m:(?<![:\"'`\w])//[^\n]*$)")


def _files(folder, ends):
    for base, folders, files in os.walk(os.path.join(ROOT, folder)):
        folders[:] = sorted(f for f in folders if f not in ("node_modules", "vendor", "shared"))
        yield from (os.path.join(base, f) for f in sorted(files) if f.endswith(ends))


def _read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def _in_screen(text):
    """Os endereços inteiros de uma tela. O que continua numa conta («https://wa.me/${fone}», «…?q=' + nome») não é uma página."""
    text = COMMENTS.sub("", text)
    for m in LINK.finditer(text):
        after = text[m.end():m.end() + 6]
        if not re.match(r"[$…{]|\\?['\"`]\s*\+", after) and "=&" not in m[0] and not m[0].endswith("="):
            yield m[0].replace("&amp;", "&").rstrip(".,;:")


def collect():
    """{endereço: [os arquivos onde ele está]}."""
    found = {}
    sources = [(path, _in_screen(_read(path))) for folder in SCREENS for path in _files(folder, (".js", ".html")) if os.path.basename(path) not in SAMPLES]
    sources += [(path, ((a or b).rstrip(".,;:") for a, b in MARKDOWN.findall(_read(path)))) for path in _files(MANUAL, (".md",))]
    for path, urls in sources:
        for url in urls:
            if not NOT_PAGES.match(url):
                places = found.setdefault(url.split("#")[0], [])
                name = os.path.relpath(path, ROOT).replace(os.sep, "/")
                if name not in places:
                    places.append(name)
    return dict(sorted(found.items()))


def dump():
    return json.dumps(collect(), ensure_ascii=False, indent=1) + "\n"


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print(dump(), end="")
