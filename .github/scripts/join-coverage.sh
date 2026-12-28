#!/usr/bin/env bash
# Junta o que cada máquina mediu de um app (a pasta parts, com measures-<app>-<tipo>-<parte>) e escreve no resumo da ação.
# A tela só é medida, sem reprovar; o servidor do CorrerIA, testado em partes, tem o mínimo de 95%.
set -euo pipefail
app=$1; parts="$PWD/parts"; cd "apps/$app"
mkdir -p screen/fontes
for p in "$parts"/measures-"$app"-*; do
  [ -d "$p/tela" ] || continue
  cp -n "$p"/tela/fontes/* screen/fontes/ 2>/dev/null || true
  for f in "$p"/tela/*.json; do if [ -f "$f" ]; then cp "$f" "screen/${p##*-"$app"-}-${f##*/}"; fi; done
done
if ls screen/*.json >/dev/null 2>&1; then python tools/cobertura_tela.py --juntar screen --resumo "$GITHUB_STEP_SUMMARY"; fi
if [ "$app" = correria ]; then
  python tools/cobertura.py --juntar "$parts" --partes 5 --minimo 95 --linhas --resumo "$GITHUB_STEP_SUMMARY"
fi
