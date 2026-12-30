#!/usr/bin/env python3
"""Cobertura da tela do InventarIA (app/web/*.js): linhas, caminhos e funções, pelos testes que desenham a
tela no Chromium (os visuais, tests/e2e/e2e_*.py, pelo tests/e2e/run.sh). A medida é a do tests/screen_coverage.py (o V8
pelo CDP, igual em todos os apps em Python da família): com COBERTURA_TELA=<pasta> no ambiente, o tests/e2e/e2e_lib.py
importa o tests/screen_coverage.py, que liga a medida em cada página (aqui, pela API assíncrona do Playwright).

    python3 tools/screen_coverage.py                   roda os testes visuais e mostra a tabela
    python3 tools/screen_coverage.py e2e_items e2e_more    só esses
    python3 tools/screen_coverage.py --linhas          e as linhas e os caminhos que nenhum teste percorre
    python3 tools/screen_coverage.py --funcoes         e as funções que nenhum teste chama
    python3 tools/screen_coverage.py --juntar PASTA    só junta o que os testes já mediram (COBERTURA_TELA=PASTA tests/e2e/run.sh)
    python3 tools/screen_coverage.py --minimo 95       falha (código 1) se linhas, caminhos ou funções ficarem abaixo de 95%
    python3 tools/screen_coverage.py --resumo ARQ      também escreve a tabela em Markdown no ARQ (no GitHub: $GITHUB_STEP_SUMMARY)

O E2E_JOBS, o E2E_PARTE e o E2E_PARTES do ambiente valem como no tests/e2e/run.sh.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(ROOT, "app", "web")
TARGETS = [(f"{n}.js", rf"/{n}\.js$", os.path.join(WEB, f"{n}.js"))
         for n in ("app", "select-sheet", "ha-theme", "text-areas", "keyboard-keys", "new-tab", "fold-all")]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("nomes", nargs="*", help="só esses testes visuais (e2e_items, e2e_mais...)")
    ap.add_argument("--linhas", action="store_true")
    ap.add_argument("--funcoes", action="store_true")
    ap.add_argument("--minimo", type=float, default=0)
    ap.add_argument("--juntar", default="")
    ap.add_argument("--resumo", default="")
    a = ap.parse_args()

    sys.path.insert(0, ROOT)
    failed = False
    folder = a.do_merge
    if not folder:
        folder = tempfile.mkdtemp(prefix="cobertura-tela-")
        env = dict(os.environ, COBERTURA_TELA=folder, E2E_TMP=os.path.join(folder, "e2e"))
        failed = subprocess.call(["bash", os.path.join(ROOT, "tests", "e2e", "run.sh"), *a.names], env=env) != 0
        print()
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
