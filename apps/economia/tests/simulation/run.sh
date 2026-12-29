#!/usr/bin/env bash
# A simulação da busca de itens (os ~300 itens comuns do items.json):
#   tests/simulation/run.sh                     os cenários sem internet, com o resumo por categoria (o tests/run.sh também os roda)
#   tests/simulation/run.sh --atualizar         refaz known_failures.json com o código de agora (depois de um conserto)
#   tests/simulation/run.sh --ao-vivo --cep 01001-000 [--itens N] [--setor S] [--saida PASTA]
#                                              a rodada nas lojas de verdade, à mão (nunca no CI); o relatório fica na --saida
set -u
cd "$(dirname "$0")/../.."
export TZ="${TZ:-America/Sao_Paulo}" PYTHONIOENCODING=utf-8 PYTHONUTF8=1
case "${1:-}" in
  --ao-vivo) shift; exec python3 tests/simulation/live_run.py "$@" ;;
  --atualizar) exec python3 tests/simulation/test_scenarios.py --atualizar ;;
  *) exec python3 tests/simulation/test_scenarios.py --resumo ;;
esac
