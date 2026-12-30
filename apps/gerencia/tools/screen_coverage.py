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
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TARGETS = [("app.js", r"/app\.js$", os.path.join(ROOT, "app", "www", "app.js"))]
sys.path.insert(0, ROOT)
from tests import screen_coverage  # noqa: E402

if __name__ == "__main__":
    screen_coverage.report(TARGETS, screen_coverage.run_unittest(ROOT))
