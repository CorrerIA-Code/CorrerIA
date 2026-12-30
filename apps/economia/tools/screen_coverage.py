#!/usr/bin/env python3
"""Cobertura da tela do EconomIA (os scripts de app/www/index.html, a página montada do painel.html): linhas,
caminhos e funções, pelos testes visuais que desenham a tela no Chromium (tests/e2e/ec_*.py, pelo tests/e2e/run.sh). A
medida é a do tests/screen_coverage.py (o V8 pelo CDP, igual em todos os apps em Python da família), ligada no
tests/e2e/base_e2e.py (os testes daqui usam a API assíncrona do Playwright).

Os scripts vêm todos dentro da página, no mesmo endereço: cada um é reconhecido pelo código (o do <head>, os arquivos
iguais aos dos outros apps que o tools/build_page.py embute e o da página, o painel.html).

    python3 tools/screen_coverage.py                   roda os testes visuais e mostra a tabela
    python3 tools/screen_coverage.py ec_list ec_more  só esses
    python3 tools/screen_coverage.py --linhas          e as linhas e os caminhos que nenhum teste percorre
    python3 tools/screen_coverage.py --funcoes         e as funções que nenhum teste chama
    python3 tools/screen_coverage.py --juntar PASTA    só junta o que os testes já mediram (COBERTURA_TELA=PASTA tests/e2e/run.sh)
    python3 tools/screen_coverage.py --minimo 95       falha (código 1) se linhas, caminhos ou funções ficarem abaixo de 95%
    python3 tools/screen_coverage.py --resumo ARQ      também escreve a tabela em Markdown no ARQ (no GitHub: $GITHUB_STEP_SUMMARY)

Os testes visuais usam portas fixas da família: nunca dois ao mesmo tempo (veja o tests/README.md).
"""
import argparse
import importlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE = os.path.join(ROOT, "app", "www", "index.html")
FONT_FOLDER = os.path.join(ROOT, "page")
sys.path.insert(0, os.path.join(ROOT, "tools"))
from build_page import EQUALS  # noqa: E402 (os arquivos que a página embute)

HEAD = "painel <head>"
PANEL_UI = "painel.html"
# (nome, padrão do endereço, arquivo): o endereço é o que o juntar() vê depois do _separate() (um por script); o arquivo
# é a página montada, que tem o código de todos (o juntar() fica só com o que está nela, se ela mudou no meio)
TARGETS = [(HEAD, r"^/cabeca$", PAGE)]
TARGETS += [(n, "^/" + re.escape(n) + "$", PAGE) for n in EQUALS]
TARGETS += [(PANEL_UI, r"^/painel$", PAGE)]


def _norm(s):
    return s.replace("\r\n", "\n").strip()


def page_scripts():
    """{código do script (normalizado): endereço} dos <script> da página montada."""
    with open(PAGE, encoding="utf-8", newline="") as f:
        html = f.read()
    with open(os.path.join(FONT_FOLDER, "painel.html"), encoding="utf-8") as f:
        source = f.read()
    # a ordem dos scripts na página montada: o do <head>, os arquivos iguais na ordem dos <script src> da fonte e o da
    # página (pela ordem, e não pelo código: um arquivo igual mudado e ainda não montado continua com o nome dele)
    order = ["/cabeca"] + ["/" + n for n in sorted(EQUALS, key=lambda n: source.find('<script src="%s">' % n))] + ["/painel"]
    bodies = [m.group(2) for m in re.finditer(r"<script\b([^>]*)>(.*?)</script[^>]*>", html, re.S | re.I) if "src=" not in m.group(1)
              and "application/json" not in m.group(1)]
    if len(bodies) != len(order):
        raise SystemExit("A página montada não tem os scripts esperados: rode python3 tools/build_page.py")
    return {_norm(c): u for c, u in zip(bodies, order)}


def _separate(folder):
    """Uma cópia da medida com cada script da página no endereço dele (os outros, como a página do Home Assistant de
    mentira do ec_ha_theme, ficam de fora)."""
    known_items = page_scripts()
    destination = tempfile.mkdtemp(prefix="cobertura-tela-sep-")
    os.makedirs(os.path.join(destination, "fontes"))
    which = {}
    for file in sorted(os.listdir(folder)):
        if not file.endswith(".json"):
            continue
        with open(os.path.join(folder, file), encoding="utf-8") as f:
            items = json.load(f)
        exit_ = []
        for s in items:
            h = s["fonte"]
            if h not in which:
                with open(os.path.join(folder, "fontes", h + ".js"), encoding="utf-8", newline="", errors="surrogatepass") as f:
                    which[h] = known_items.get(_norm(f.read()))
                if which[h]:
                    shutil.copy(os.path.join(folder, "fontes", h + ".js"), os.path.join(destination, "fontes", h + ".js"))
            if which[h]:
                exit_.append(dict(s, url="http://pagina" + which[h]))
        with open(os.path.join(destination, file), "w", encoding="utf-8") as f:
            json.dump(exit_, f)
    return destination


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("nomes", nargs="*", help="os scripts de tests/e2e (sem o .py); sem nenhum, todos")
    ap.add_argument("--linhas", action="store_true")
    ap.add_argument("--funcoes", action="store_true")
    ap.add_argument("--minimo", type=float, default=0)
    ap.add_argument("--juntar", default="")
    ap.add_argument("--resumo", default="")
    a = ap.parse_args()

    sys.path.insert(0, os.path.join(ROOT, "tests"))
    failed = False
    folder = a.do_merge
    if not folder:
        folder = tempfile.mkdtemp(prefix="cobertura-tela-")
        env = dict(os.environ, COBERTURA_TELA=folder)
        r = subprocess.run(["bash", os.path.join("tests", "e2e", "run.sh"), *a.names], cwd=ROOT, env=env)
        failed = r.returncode != 0
    screen_coverage = importlib.import_module("screen_coverage")  # o da pasta tests; sem COBERTURA_TELA aqui (só nos testes), o ligar() não faz nada
    sep = _separate(folder)
    smaller = screen_coverage.print_page(screen_coverage.do_merge(sep, TARGETS), a.rows, a.functions, a.summary)
    shutil.rmtree(sep, ignore_errors=True)
    if not a.do_merge:
        shutil.rmtree(folder, ignore_errors=True)
    if failed:
        print("Algum teste visual falhou (acima).")
        sys.exit(1)
    if smaller < a.minimum:
        print(f"Cobertura da tela {smaller:.1f}% abaixo do mínimo de {a.minimum:g}%.")
        sys.exit(1)


if __name__ == "__main__":
    main()
