#!/usr/bin/env python3
"""Deixa os apps prontos para rodar, testar ou virar imagem: as cópias de shared/ no lugar e as telas geradas.

  python3 tools/build.py                 os 8 apps
  python3 tools/build.py resolvia …      só esses

Cria também os atalhos da .claude/ para a .agents/ (link_agents.py). O que sai daqui não vai para o git (o .gitignore da raiz e o apps/.gitignore): a tela dos apps, a página do EconomIA e as
prévias. Os apps em Lit pedem o esbuild (npm ci na raiz)."""
import os
import subprocess
import sys

import join_web
import link_agents
import sync_shared

ROOT = sync_shared.ROOT
# os apps em Python com a tela em Lit: o web/main.js, com o Lit, vira este arquivo (tools/build_web.mjs)
LIT = {"economia": "page/app.js", "inventaria": "app/web/app.js", "gerencia": "app/www/app.js", "odisseia": "app/www/app.js", "correria": "app/www/app.js"}
STEPS = {
    "resolvia": [["node", "../../tools/build_lit.mjs", "resolvia"]],
    "cronologia": [["node", "../../tools/build_lit.mjs", "cronologia"]],
    "memoria": [["node", "../../tools/build_lit.mjs", "memoria"]],
    "economia": [[sys.executable, "tools/build_page.py"]],
    "gerencia": [[sys.executable, "tools/build_preview.py"]],
    "inventaria": [],
    "odisseia": [],
    "correria": [],
}


def main(apps):
    unknown = [a for a in apps if a not in STEPS]
    if unknown:
        sys.exit(f"tools/build.py: não conheço {', '.join(unknown)}. Os apps: {', '.join(STEPS)}.")
    if sync_shared.sync() or link_agents.main():
        return 1
    apps = apps or list(STEPS)
    if any(a in LIT or any(s[0] == "node" for s in STEPS[a]) for a in apps) and not os.path.isdir(os.path.join(ROOT, "node_modules", "esbuild")):
        subprocess.run("npm ci --no-audit --no-fund", cwd=ROOT, check=True, shell=True)
    env = {**os.environ, "PYTHONUTF8": "1"}
    for a in apps:  # a tela dos cinco, antes do que usa ela (a página do EconomIA e a prévia do GerencIA)
        if a in LIT and subprocess.run(["node", os.path.join(ROOT, "tools", "build_web.mjs"), a, LIT[a]], env=env, check=False).returncode:
            print("não montou:", a, file=sys.stderr)
            return 1
        join_web.build(a)
    running = [(a, subprocess.Popen(s, cwd=os.path.join(ROOT, "apps", a), env=env)) for a in apps for s in STEPS[a]]
    failed = [a for a, p in running if p.wait()]
    if failed:
        print("não montou:", ", ".join(failed), file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
