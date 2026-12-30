"""Sobe a versão do GerencIA nos três lugares de uma vez (config.yaml, app/settings.py e web/core/constants.js), para não ficar nenhum para trás.

  python3 tools/bump_version.py            mostra a versão de cada lugar
  python3 tools/bump_version.py 1.50.0     grava 1.50.0 nos três
  python3 tools/bump_version.py patch      1.49.0 → 1.49.1 (correção)
  python3 tools/bump_version.py minor      1.49.3 → 1.50.0 (novidade)

A versão fica escrita nos três porque cada um é lido sozinho: o config.yaml pelo Home Assistant, o settings.py dentro da
imagem (que só leva a pasta app/) e o constants.js direto do arquivo nos testes da tela e na prévia. O tests/test_version.py
confere que os três e o topo do CHANGELOG.md estão iguais."""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ALL_PLACES = (
    ("config.yaml", r'^(version: ")([^"]+)(")'),
    (os.path.join("app", "settings.py"), r'^(VERSION = ")([^"]+)(")'),
    (os.path.join("web", "core", "constants.js"), r"^((?:export )?const VERSION = ')([^']+)(';)"),
)
VERSION_RE = re.compile(r"^\d+\.\d+\.\d+$")


def read(root=ROOT):
    """{arquivo: versão} de cada lugar (None se não achou)."""
    out = {}
    for rel, default_value in ALL_PLACES:
        with open(os.path.join(root, rel), encoding="utf-8") as f:
            m = re.search(default_value, f.read(), re.M)
        out[rel] = m.group(2) if m else None
    return out


def following(current, kind):
    a, b, c = (int(x) for x in current.split("."))
    return f"{a}.{b}.{c + 1}" if kind == "patch" else f"{a}.{b + 1}.0"


def write(new_one, root=ROOT):
    if not VERSION_RE.match(new_one):
        raise ValueError(f"versão inválida: {new_one} (use 1.2.3)")
    for rel, default_value in ALL_PLACES:
        full_path = os.path.join(root, rel)
        with open(full_path, encoding="utf-8") as f:
            text = f.read()
        text, n = re.subn(default_value, lambda m: m.group(1) + new_one + m.group(3), text, count=1, flags=re.M)
        if n != 1:
            raise ValueError(f"não achei a versão em {rel}")
        with open(full_path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)


def main(args):
    current = read()
    if not args:
        for rel, v in current.items():
            print(f"{v or '?':10} {rel}")
        return 0 if len(set(current.values())) == 1 else 1
    vs = set(current.values())
    if len(vs) != 1 and args[0] in ("patch", "minor"):
        print("As versões não estão iguais; diga a nova versão inteira (ex.: 1.50.0).")
        return 1
    new_one = following(vs.pop(), args[0]) if args[0] in ("patch", "minor") else args[0]
    write(new_one)
    print(f"{new_one} em {', '.join(rel for rel, _ in ALL_PLACES)}. Falta a seção dela no topo do CHANGELOG.md.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
