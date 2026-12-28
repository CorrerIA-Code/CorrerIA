#!/usr/bin/env python3
"""Deixa os apps prontos para rodar, testar ou virar imagem: as cópias de shared/ no lugar e as telas geradas.

  python3 tools/build.py                 os 8 apps
  python3 tools/build.py resolvia …      só esses

O que sai daqui não vai para o git (o .gitignore da raiz e o apps/.gitignore): a tela junta dos apps em Lit, a página do EconomIA e as
prévias. Os apps em Lit pedem o esbuild (npm ci na raiz)."""
import os
import subprocess
import sys

import join_web
import sync_shared

ROOT = sync_shared.ROOT
STEPS = {
    "resolvia": [["node", "frontend/build.mjs"]],
    "cronologia": [["node", "frontend/build.mjs"]],
    "memoria": [["node", "frontend/build.mjs"]],
    "economia": [[sys.executable, "tools/montar_pagina.py"]],
    "gerencia": [[sys.executable, "tools/montar_previa.py"]],
    "inventario": [],
    "odisseia": [],
    "correria": [],
}


def main(apps):
    unknown = [a for a in apps if a not in STEPS]
    if unknown:
        sys.exit(f"tools/build.py: não conheço {', '.join(unknown)}. Os apps: {', '.join(STEPS)}.")
    if sync_shared.sync():
        return 1
    apps = apps or list(STEPS)
    for a in apps:
        join_web.build(a)  # a tela dos cinco em JavaScript puro, antes do que usa ela (a página do EconomIA e a prévia do GerencIA)
    if any(s[0] == "node" for a in apps for s in STEPS[a]) and not os.path.isdir(os.path.join(ROOT, "node_modules", "esbuild")):
        subprocess.run("npm ci --no-audit --no-fund", cwd=ROOT, check=True, shell=True)
    env = {**os.environ, "PYTHONUTF8": "1"}
    running = [(a, subprocess.Popen(s, cwd=os.path.join(ROOT, "apps", a), env=env)) for a in apps for s in STEPS[a]]
    failed = [a for a, p in running if p.wait()]
    if failed:
        print("não montou:", ", ".join(failed), file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
