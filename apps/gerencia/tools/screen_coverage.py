#!/usr/bin/env python3
"""Cobertura da tela do GerencIA (app/www/app.js): linhas, caminhos e funções, pelos testes que desenham a
tela no Chromium (tests/test_screen*.py; com a medida ligada, o tests/screen_base.py abre a página por um servidor local
numa porta livre, e não pelo arquivo). A medida é a do tests/screen_coverage.py (o V8 pelo CDP, igual em todos os apps
em Python da família).

    python3 tools/screen_coverage.py                   roda os testes da tela e mostra a tabela
    python3 tools/screen_coverage.py --linhas          e as linhas e os caminhos que nenhum teste percorre
    python3 tools/screen_coverage.py --funcoes         e as funções que nenhum teste chama
    python3 tools/screen_coverage.py --juntar PASTA    só junta o que os testes já mediram: COBERTURA_TELA=PASTA com o
                                                      python3 -m unittest (como no GitHub) e/ou com o tests/e2e/run.sh
                                                      (os visuais: o _checks.py liga a medida em cada script)
    python3 tools/screen_coverage.py --minimo 95       falha (código 1) se linhas, caminhos ou funções ficarem abaixo de 95%
    python3 tools/screen_coverage.py --resumo ARQ      também escreve a tabela em Markdown no ARQ (no GitHub: $GITHUB_STEP_SUMMARY)
"""
import argparse
import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TARGETS = [("app.js", r"/app\.js$", os.path.join(ROOT, "app", "www", "app.js"))]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--linhas", action="store_true")
    ap.add_argument("--funcoes", action="store_true")
    ap.add_argument("--minimo", type=float, default=0)
    ap.add_argument("--padrao", default="test_screen*.py")
    ap.add_argument("--juntar", default="")
    ap.add_argument("--resumo", default="")
    a = ap.parse_args()

    sys.path.insert(0, ROOT)
    failed = False
    folder = a.do_merge
    if not folder:
        folder = tempfile.mkdtemp(prefix="cobertura-tela-")
        os.environ["COBERTURA_TELA"] = folder
        from tests import screen_coverage
        screen_coverage.enable(folder)
        suite = unittest.defaultTestLoader.discover(os.path.join(ROOT, "tests"), pattern=a.default_value, top_level_dir=ROOT)
        r = unittest.TextTestRunner(stream=sys.stderr, verbosity=1).run(suite)
        failed = bool(r.failures or r.errors)
        print(f"{r.testsRun} testes, {len(r.failures) + len(r.errors)} com falha")
    from tests import screen_coverage
    smaller = screen_coverage.print_page(screen_coverage.do_merge(folder, TARGETS), a.rows, a.functions, a.summary)
    if not a.do_merge:
        shutil.rmtree(folder, ignore_errors=True)
    if failed:
        sys.exit(1)
    if smaller < a.minimum:
        print(f"Cobertura da tela {smaller:.1f}% abaixo do mínimo de {a.minimum:g}%.")
        sys.exit(1)


if __name__ == "__main__":
    main()
