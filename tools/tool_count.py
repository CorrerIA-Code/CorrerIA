#!/usr/bin/env python3
"""Quantas ferramentas cada módulo oferece à IA, contra o teto do CorrerIA (o MAX_TOOLS do apps/correria/app/integrations/apps.py).

  python3 tools/tool_count.py          reprova o módulo que passou de 80% do teto: as que ficassem de fora sumiriam para a IA sem aviso
  python3 tools/tool_count.py --list   quantas há em cada um"""
import ast
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CEILING = "apps/correria/app/integrations/apps.py"
PYTHON = {"gerencia": ("assistant/definitions_gerencia.py", "TOOLS"), "inventaria": ("assistant/definitions_inventaria.py", "TOOLS"),
          "economia": ("assistant/definitions_economia.py", "CORRERIA_TOOLS"), "odisseia": ("ai/tools_odisseia.py", "TOOLS")}
NODE = ("resolvia", "cronologia", "memoria")
NODE_TOOL = re.compile(r'^\s+nome: "[a-z0-9_]+",\s*\n\s+titulo:', re.M)
NEAR = 0.8


def read(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as f:
        return f.read()


def count_python(source, name):
    """Os itens da lista `name`, e os que o arquivo põe nela depois."""
    total = 0
    for node in ast.walk(ast.parse(source)):
        targets = node.targets if isinstance(node, ast.Assign) else [node.target] if isinstance(node, ast.AugAssign) else []
        if any(isinstance(t, ast.Name) and t.id == name for t in targets):
            total += sum(len(x.elts) for x in ast.walk(node.value) if isinstance(x, ast.List) and x.elts and all(isinstance(e, (ast.Dict, ast.Call)) for e in x.elts))
    return total


def counts():
    out = {app: count_python(read(f"apps/{app}/app/{path}"), name) for app, (path, name) in PYTHON.items()}
    return {**out, **{app: sum(len(NODE_TOOL.findall(read(f"apps/{app}/rootfs/app/ai/{f}"))) for f in os.listdir(os.path.join(ROOT, f"apps/{app}/rootfs/app/ai")) if f.endswith(".js")) for app in NODE}}


def ceiling():
    return int(re.search(r"^MAX_TOOLS = (\d+)", read(CEILING), re.M).group(1))


def problems(found, most):
    bad = [f"não achei as ferramentas do {app}: o lugar delas mudou (tools/tool_count.py)" for app, n in found.items() if n < 10]
    return bad + [f"{app} tem {n} ferramentas, e o CorrerIA aceita {most}: suba o MAX_TOOLS do {CEILING}" for app, n in found.items() if n > most * NEAR]


def main(args):
    found, most = counts(), ceiling()
    if "--list" in args:
        print("\n".join(f"{app}: {n} de {most}" for app, n in found.items()))
    bad = problems(found, most)
    print("\n".join(bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
