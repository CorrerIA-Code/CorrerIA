#!/usr/bin/env bash
# Testes visuais: cada script sobe o Home Assistant simulado (dev/fake-ha.mjs) e o app,
# abre as telas no Chromium (Playwright) e confere o que aparece, clica e grava.
# As capturas de tela ficam em $E2E_TMP/shots e as saídas em $E2E_TMP/logs.
#
#   tests/e2e/run.sh              todos
#   tests/e2e/run.sh cr_skip ...   só esses
#
# Precisa de node, python3 e playwright (pip install playwright; playwright install chromium).
# Os outros apps da família ficam ao lado deste repositório (ou nas variáveis E2E_*);
# um teste que precisa de um app que não está lá é pulado.
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
PARENT="$(dirname "$ROOT")"
export E2E_CRONOLOGIA="${E2E_CRONOLOGIA:-$PARENT/cronologia}"
export E2E_RESOLVIA="${E2E_RESOLVIA:-$PARENT/resolvia}"
export E2E_GERENCIA="${E2E_GERENCIA:-$PARENT/gerencia}"
export E2E_INVENTARIA="${E2E_INVENTARIA:-$PARENT/inventaria}"
export E2E_APPS="${E2E_APPS:-cronologia}"
# Sem E2E_TMP, uma pasta nova (mktemp -d) que sai no fim quando tudo passa; com falha, fica (as capturas e as saídas)
proprio=""; [ -n "${E2E_TMP:-}" ] || proprio=1
export E2E_TMP="${E2E_TMP:-$(mktemp -d)}"
export TZ="${TZ:-America/Sao_Paulo}"
export BRASILAPI_URL="${BRASILAPI_URL:-http://127.0.0.1:9/api}"  # os feriados: sem a BrasilAPI de verdade, a conta do shared/holidays.js
export TABELAS_URL="${TABELAS_URL:-http://127.0.0.1:9/tables}"  # e as tabelas, as que vêm com o módulo
export PYTHONIOENCODING="${PYTHONIOENCODING:-utf-8}"
export PYTHONUTF8="${PYTHONUTF8:-1}"  # and open() without encoding reads UTF-8, as on Linux  # the scripts print «→» and accents: on Windows the console would be cp1252
mkdir -p "$E2E_TMP/shots" "$E2E_TMP/logs"

# Cada teste roda numa sessão só dele: no fim, sai o que ele deixou ligado, e nada de quem roda ao lado (outra bateria, o servidor de alguém).
# Sem o setsid (Windows e Mac), ele roda direto
session=""
cleanup() { if [ -n "$session" ]; then pkill -s "$session" 2>/dev/null; session=""; sleep 0.3; fi; }
trap cleanup EXIT
run_one() {
  if ! command -v setsid > /dev/null; then timeout 400 python3 -u "$1" > "$2" 2>&1; return; fi
  setsid timeout 400 python3 -u "$1" > "$2" 2>&1 &
  session=$!; wait "$session"; local code=$?
  cleanup
  return $code
}
needs() { grep -v '_os.environ.get("E2E_' "$1" | grep -q "\b$2\b"; }

if [ $# -gt 0 ]; then names=("$@"); else names=($(cd "$HERE" && ls *.py | grep -v '_lib.py$' | sed 's/\.py$//' | sort)); fi
# E2E_PARTE=k e E2E_PARTES=n (a matrix do GitHub, uma máquina por parte): só um script a cada n, a partir do k-ésimo
if [ -n "${E2E_PARTES:-}" ]; then
  parte=(); for i in "${!names[@]}"; do [ $((i % E2E_PARTES + 1)) -eq "${E2E_PARTE:-1}" ] && parte+=("${names[$i]}"); done
  names=("${parte[@]}")
fi
pass=0; fail=0; skip=0; bad=()
for t in "${names[@]}"; do
  f="$HERE/$t.py"
  [ -f "$f" ] || { echo "?? $t (não existe)"; bad+=("$t"); fail=$((fail+1)); continue; }
  miss=""
  for dep in GERENCIA INVENTARIA RESOLVIA CRONOLOGIA; do
    var="E2E_$dep"
    if needs "$f" "$dep" && [ ! -d "${!var}" ]; then miss="$miss ${dep,,}"; fi
  done
  if [ -n "$miss" ]; then echo "-- $t (pulado: falta$miss)"; skip=$((skip+1)); continue; fi
  day=$(date +%F)
  run_one "$f" "$E2E_TMP/logs/$t.txt"
  code=$?
  # o servidor do teste não abriu a tempo (o GitHub às vezes fica lento): mais uma vez
  if [ $code -ne 0 ] && grep -q "ERR_CONNECTION_REFUSED" "$E2E_TMP/logs/$t.txt"; then
    echo "~~ $t: o servidor não abriu a tempo, de novo"
    run_one "$f" "$E2E_TMP/logs/$t.txt"
    code=$?
  fi
  # o dia virou no meio do teste, que guarda o «hoje» de quando começou: mais uma vez, já no dia novo (o DAY_TURNS, do tests.yml, quer ver a virada)
  if { [ "$(date +%F)" != "$day" ] && [ -z "${DAY_TURNS:-}" ]; } && { [ $code -ne 0 ] || grep -q "^FAIL\|Traceback" "$E2E_TMP/logs/$t.txt"; }; then
    echo "~~ $t: o dia virou no meio, de novo"
    run_one "$f" "$E2E_TMP/logs/$t.txt"
    code=$?
  fi
  last=$(tail -1 "$E2E_TMP/logs/$t.txt")
  if [ $code -ne 0 ] || grep -q "^FAIL\|Traceback" "$E2E_TMP/logs/$t.txt"; then
    echo "XX $t: $last"; grep -h "^FAIL\|Error" "$E2E_TMP/logs/$t.txt" | head -3 | sed 's/^/     /'
    bad+=("$t"); fail=$((fail+1))
  else
    echo "ok $t: $last"; pass=$((pass+1))
  fi
done
echo
if [ $fail -eq 0 ]; then
  echo "$pass ok, $fail com falha, $skip pulados"
  if [ -n "$proprio" ]; then rm -rf "$E2E_TMP"; else echo "capturas e saídas em $E2E_TMP"; fi
  exit 0
fi
echo "$pass ok, $fail com falha, $skip pulados · capturas e saídas em $E2E_TMP"
echo "Falharam: ${bad[*]}"; exit 1
