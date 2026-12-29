#!/usr/bin/env python3
"""A pasta de um módulo (apps/<pasta>, o nome dele) e o identificador, que está gravado nas casas e combinado entre os módulos: o slug, as pastas em
share/ e em media/, o X-App, as ferramentas da IA e, no site próprio, a pasta em dados/. Só o InventarIA tem os dois diferentes: ele nasceu «inventario», e
trocar o identificador perderia os dados de quem usa. No site, quem liga um ao outro é o site/app/lib/addresses.js.

  python3 tools/modules.py        acusa o «inventario» que devia ser «inventaria»; o tools/check.py roda"""
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IDS = {"inventaria": "inventario"}

# o que fica como «inventario»; o resto é o nome do módulo
KEEP = re.compile("|".join((
    r"(?<=[\"'`])inventario(?:\b|_\{)",  # o identificador entre aspas, sozinho ou no começo: "inventario", "inventario/ia-temp", "inventario:item"
    r"(?:share\}?|media|local|dados|existe)[/\\]inventario\b",  # as pastas dos dados
    r"/[a-z0-9]+_inventario\b|a1b2c3d4_inventario\b|(?:\b[a-z0-9]+|\+)-inventario\b|//inventario\b|/app/inventario\b",  # o endereço no Home Assistant e o nome na rede
    r"\b(?:slug|X-App|origem|profile):? inventario\b|\*\*inventario\*\*",
    r"\binventario_[a-z]",  # as ferramentas da IA
    r"\.inventario\b|\binventario(?=:|=\{|=True)|\b(?:lancado|consumiveis_do)_inventario\b",  # os campos dos dados e das rotas
    r"\bGERENCIA_INVENTARIO\b",
    r"inventario\.(?:json|csv)\b|\binventario-",  # os arquivos de dados, as cópias e o que se baixa
    r"reposicao ou inventario|InventarIA \(inventario\)|\|inventario\b|(?:cronologia|repor), inventario\b|busca:inventario\b",  # numa lista de identificadores
)), re.I)
WORD = re.compile(r"\btest_\w*inventario\w*")  # nos testes do próprio módulo, a palavra comum: o inventário da casa
FOLDER = re.compile(r"(?:apps|topics|integrations|correria|\.\.|PARENT)/inventario\b(?!\.json)")  # nunca fica, mesmo entre aspas
STRICT = re.compile(r"^(?:tools/(?!modules\.py|manual_shots_(?:house|stages)\.js)|\.github/|shared/manifest\.json)")  # aqui só há pastas
BOTH = ("tools/modules.py", "tools/baselines/stored-names.json", "shared/tests/test_modules.py", "site/tests/addresses.test.mjs", "site/tests/gate.test.mjs", "site/demo/check.py")  # falam dos dois nomes


def module_id(folder):
    return IDS.get(folder, folder)


def folder_of(identifier):
    return next((folder for folder, i in IDS.items() if i == identifier), identifier)


def wrong(path, line):
    """A linha diz «inventario» onde o certo é «inventaria»?"""
    if path in BOTH:
        return False
    if FOLDER.search(line):
        return True
    if not STRICT.match(path):
        line = KEEP.sub("", WORD.sub("", line) if path.startswith("apps/inventaria/tests/") else line)
    return "inventario" in line.lower()


def main():
    def git(*args):
        return subprocess.run(["git", "-C", ROOT, *args], capture_output=True, text=True, encoding="utf-8", check=False).stdout.split("\n")

    bad = [f"{f}: o nome do arquivo" for f in git("ls-files", "-co", "--exclude-standard") if "inventario" in f and not f.endswith("/home/inventario.json")]
    for found in git("grep", "--untracked", "-nIi", "inventario"):
        path, _, rest = found.partition(":")
        n, _, line = rest.partition(":")
        if path and wrong(path, line):
            bad.append(f"{path}:{n}: o módulo é «inventaria»; «inventario» só no que está gravado nas casas (tools/modules.py)")
    print("\n".join(bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
