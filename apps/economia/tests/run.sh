#!/usr/bin/env bash
# Os testes unitários e de integração (só Python): tests/run.sh
# Com a cobertura de linhas do servidor (app): tests/run.sh --cobertura   (python3 ../../tools/coverage.py economia)
set -u
cd "$(dirname "$0")/.."
export TZ="${TZ:-America/Sao_Paulo}"
if [ "${1:-}" = "--cobertura" ]; then exec python3 ../../tools/coverage.py economia; fi
exec python3 -m unittest discover -s tests -p "test_*.py"
