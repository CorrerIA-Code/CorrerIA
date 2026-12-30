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
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(ROOT, "app", "web")
TARGETS = [(f"{n}.js", rf"/{n}\.js$", os.path.join(WEB, f"{n}.js"))
         for n in ("app", "select-sheet", "ha-theme", "text-areas", "keyboard-keys", "new-tab", "fold-all")]
sys.path.insert(0, ROOT)
from tests import screen_coverage  # noqa: E402

if __name__ == "__main__":
    screen_coverage.report(TARGETS, screen_coverage.run_visuals(ROOT))
