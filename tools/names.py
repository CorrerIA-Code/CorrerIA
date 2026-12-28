#!/usr/bin/env python3
"""Confere se cada função pedida a um módulo do próprio app existe: `store.ler_tudo()` com o store sem ler_tudo só falharia na hora do uso.

  python3 tools/names.py [app …]        o tools/check.py roda em todos

Olha os apps em Python: o que cada arquivo importa (from data import store) e os nomes que pede (store.ler). Só a biblioteca padrão."""
import ast
import glob
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APPS = ("correria", "economia", "gerencia", "inventario", "odisseia")


def tree(path):
    with open(path, encoding="utf-8") as f:
        return ast.parse(f.read())


class Modules:
    """O que cada módulo de uma pasta tem: funções, classes, variáveis e o que ele mesmo importa. None: não é daqui ou responde a qualquer nome."""

    def __init__(self, base):
        self.base, self.known = base, {}

    def path(self, name):
        p = os.path.join(self.base, *name.split("."))
        return next((x for x in (p + ".py", os.path.join(p, "__init__.py")) if os.path.isfile(x)), None)

    def names(self, name):
        if name not in self.known:
            self.known[name] = self._read(name)
        return self.known[name]

    def _read(self, name):
        path = self.path(name)
        if not path:
            return None
        a, out = tree(path), set()
        for x in ast.walk(a):
            if isinstance(x, (ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef)):
                out.add(x.name)
            elif isinstance(x, ast.Name) and isinstance(x.ctx, ast.Store):
                out.add(x.id)
            elif isinstance(x, (ast.Import, ast.ImportFrom)):
                if any(y.name == "*" for y in x.names):
                    return None
                out |= {(y.asname or y.name).split(".")[0] for y in x.names}
        return None if any(isinstance(x, ast.FunctionDef) and x.name == "__getattr__" for x in a.body) else out


def missing(app):
    """[(arquivo, linha, módulo, nome)] do app."""
    base = os.path.join(ROOT, "apps", app, "app")
    mods, out = Modules(base), []
    for path in sorted(glob.glob(os.path.join(base, "**", "*.py"), recursive=True)):
        a, alias = tree(path), {}
        rel = os.path.relpath(path, ROOT).replace(os.sep, "/")
        for x in ast.walk(a):
            if isinstance(x, ast.ImportFrom) and x.module and not x.level:
                for y in x.names:
                    full = f"{x.module}.{y.name}"
                    if mods.path(full):
                        alias[y.asname or y.name] = full
                    elif y.name != "*" and mods.names(x.module) is not None and y.name not in mods.names(x.module):
                        out.append((rel, x.lineno, x.module, y.name))
            elif isinstance(x, ast.Import):
                alias.update({y.asname or y.name: y.name for y in x.names if "." not in y.name and mods.path(y.name)})
        # um nome igual ao do módulo, usado como variável em alguma função, deixa a dúvida: fica de fora
        local = {n.id for n in ast.walk(a) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
        local |= {g.arg for f in ast.walk(a) if isinstance(f, (ast.FunctionDef, ast.Lambda)) for g in f.args.args}
        for x in ast.walk(a):
            if isinstance(x, ast.Attribute) and isinstance(x.value, ast.Name) and x.value.id in alias and x.value.id not in local:
                has = mods.names(alias[x.value.id])
                if has is not None and x.attr not in has and not x.attr.startswith("__"):
                    out.append((rel, x.lineno, alias[x.value.id], x.attr))
    return out


def main(args):
    found = [f for app in args or APPS for f in missing(app)]
    for path, line, module, name in found:
        print(f"{path}:{line}: o módulo {module} não tem «{name}»")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
