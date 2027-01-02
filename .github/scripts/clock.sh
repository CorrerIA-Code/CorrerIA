#!/usr/bin/env bash
# O relógio da máquina de testes do GitHub, noutro dia ou noutra hora:
#   clock.sh 31                       tantos dias à frente   (e de volta: clock.sh -31)
#   clock.sh "" 23:50 Asia/Tokyo      a próxima vez que forem 23:50 nesse fuso (sem ele, o de São Paulo); com os dias na frente, tantos dias depois
#   clock.sh again [segundos]         outra vez a hora escolhida, tantos segundos depois: antes de cada arquivo de teste (tools/clock)
#   clock.sh back                     a hora de verdade
# Muda o relógio do sistema, e não o de um programa: o libfaketime não alcança a data dos arquivos (o statx), deixa o Chromium 3 vezes mais lento
# e trava o Firefox. Assim o Python, o Node, os três navegadores, o SQLite e os arquivos veem o mesmo dia.
# Mais de um mês à frente, o certificado do GitHub aparece vencido: volte antes de mandar um arquivo. No meio dos testes, ele às vezes perde a máquina, e a
# parte acaba «cancelled», sem resultado: gh run rerun <rodada> --failed. Quanto mais longa a parte, mais fácil: o tools/ci_plan.py usa o dobro das máquinas.
set -euo pipefail
kept="${CLOCK_KEPT:-/tmp}"; real="$kept/clock-real" chosen="$kept/clock-chosen"  # a hora de verdade e há quanto tempo a máquina estava ligada; a hora escolhida
up() { cut -d. -f1 /proc/uptime; }
case "$1" in
  back) read -r epoch since < "$real"; exec sudo date -s "@$((epoch + $(up) - since))" ;;
  again) exec sudo date -s "@$(($(cat "$chosen") + ${2:-0}))" ;;
esac
[ -f "$real" ] || echo "$(date +%s) $(up)" > "$real"
sudo systemctl stop chrony  # o que acerta a hora sozinho
to=$(date +%s)
if [ -n "${2:-}" ]; then
  export TZ="${3:-America/Sao_Paulo}"
  to=$(date -d "$2" +%s)
  if [ "$to" -le "$(date +%s)" ]; then to=$(date -d "tomorrow $2" +%s); fi
  if [ -n "${GITHUB_ENV:-}" ]; then echo "TZ=$TZ" >> "$GITHUB_ENV"; fi  # os testes, no mesmo fuso
fi
to=$((to + ${1:-0} * 86400))
echo "$to" > "$chosen"
sudo date -s "@$to"
