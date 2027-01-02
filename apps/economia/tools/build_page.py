#!/usr/bin/env python3
"""Monta app/www/index.html (a página do add-on) a partir de page/painel.html (a fonte).

A fonte sai do tools/join_web.py, com as partes de apps/economia/web. É a mesma página da demonstração: carrega as fontes do Google Fonts e roda sozinha com os dados de exemplo.
No add-on, as fontes vão embutidas (fonts/*.woff, funciona sem internet) e o cabeçalho ganha o viewport do app.

    python3 tools/build_page.py            monta
    python3 tools/build_page.py --conferir  só confere se o index.html está igual ao que sairia (usado nos testes)
"""
import os
import sys
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = os.path.join(ROOT, "page", "painel.html")
# os arquivos iguais aos dos outros apps, ao lado da fonte; no add-on, vão embutidos: as caixas de seleção no visual do
# app (select-sheet.js), os campos de texto que guardam o tamanho (text-areas.js, 1.19.0) e o fundo e os cartões do tema do
# Home Assistant (ha-theme.js, 1.42.0); o gs1.js lê o código novo das embalagens
EQUALS = ("select-sheet.js", "ha-theme.js", "text-areas.js", "accessibility.js", "keyboard-keys.js", "own-keyboard.js", "fold-all.js", "new-tab.js", "site-apps.js", "open-path.js", "no-clipping.js", "steady-title.js", "gs1.js")  # keyboard-keys.js: o Tab e as setas no computador
DESTINATION = os.path.join(ROOT, "app", "www", "index.html")

HEADER = """<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<style>:root{padding-top:env(safe-area-inset-top,0px);padding-bottom:env(safe-area-inset-bottom,0px)}img{max-width:100%}</style>"""

GOOGLE_FONTS = ('<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Barlow:wght@400;500;600'
                '&family=Barlow+Condensed:wght@500;600;700&display=swap">')
PRECONNECT = ('<link rel="preconnect" href="https://fonts.googleapis.com">\n', '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n')
FACES = (("Barlow", "barlow", 400), ("Barlow", "barlow", 500), ("Barlow", "barlow", 600),
         ("Barlow Condensed", "barlow-condensed", 500), ("Barlow Condensed", "barlow-condensed", 600), ("Barlow Condensed", "barlow-condensed", 700))


CONFIG = os.path.join(ROOT, "config.yaml")


def version():
    """A versão fica num lugar só, o config.yaml; a página do add-on recebe no lugar do __VERSAO__."""
    import re
    return re.search(r'^version:\s*"?([\d.]+)', Path(CONFIG).read_text(encoding="utf-8"), re.M).group(1)


def build(source_txt):
    if source_txt.count(GOOGLE_FONTS) != 1:
        raise SystemExit("A fonte precisa ter exatamente um <link> do Google Fonts (Barlow e Barlow Condensed).")
    faces = ['@font-face{font-family:"%s";font-style:normal;font-weight:%d;font-display:swap;src:url(fonts/%s-%d.woff) format("woff")}'
             % (fam, weight, file, weight) for fam, file, weight in FACES]
    s = source_txt.replace(GOOGLE_FONTS, "<style>\n" + "\n".join(faces) + "\n</style>")
    for p in PRECONNECT:
        s = s.replace(p, "")
    if "fonts.googleapis" in s or "gstatic" in s:
        raise SystemExit("Sobrou link do Google Fonts na página.")
    for name in EQUALS:
        tag = '<script src="%s"></script>' % name
        js = Path(os.path.join(ROOT, "page", name)).read_text(encoding="utf-8")
        if s.count(tag) != 1 or "</script" in js:
            raise SystemExit("A fonte precisa carregar o %s uma vez, antes do script da página." % name)
        s = s.replace(tag, "<script>\n" + js.rstrip("\n") + "\n</script>")
    if s.count('"__VERSAO__"') != 1:  # as aspas são as do esbuild
        raise SystemExit('A fonte precisa ter a versão uma vez, como "__VERSAO__".')
    s = s.replace('"__VERSAO__"', '"' + version() + '"')
    return HEADER + "\n" + s.rstrip("\n") + "\n\n</html>\n"


def main():
    new_item = build(Path(SOURCE).read_text(encoding="utf-8"))
    if "--conferir" in sys.argv:
        current = Path(DESTINATION).read_text(encoding="utf-8") if os.path.exists(DESTINATION) else ""
        if current != new_item:
            raise SystemExit("app/www/index.html está diferente da fonte: rode python3 tools/build_page.py")
        print("index.html em dia com a fonte")
        return
    with open(DESTINATION, "w", encoding="utf-8", newline="\n") as f:
        f.write(new_item)
    print("index.html montado")


if __name__ == "__main__":
    main()
