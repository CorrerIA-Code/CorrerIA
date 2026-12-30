#!/usr/bin/env bash
# O relógio da máquina de testes do GitHub, tantos dias à frente: clock.sh 31   (e de volta: clock.sh -31)
# Muda o relógio do sistema, e não o de um programa: o libfaketime não alcança a data dos arquivos (o statx), deixa o Chromium 3 vezes mais lento
# e trava o Firefox. Assim o Python, o Node, os três navegadores, o SQLite e os arquivos veem o mesmo dia.
# Mais de um mês à frente, o certificado do GitHub aparece vencido: volte antes de mandar um arquivo. No meio dos testes, ele às vezes perde a máquina, e a
# parte acaba «cancelled», sem resultado: gh run rerun <rodada> --failed. Quanto mais longa a parte, mais fácil: o tools/ci_plan.py usa o dobro das máquinas.
set -euo pipefail
sudo systemctl stop chrony  # o que acerta a hora sozinho
sudo date -s "@$(($(date +%s) + $1 * 86400))"
