#!/usr/bin/env python3
"""As instruções para as IAs moram em .agents/, o lugar que as ferramentas têm em comum. O Claude Code só procura na .claude/: aqui nascem os atalhos dela.

  python3 tools/link_agents.py          o tools/build.py já chama

Um atalho não é uma cópia: mexer num é mexer no outro. Eles não vão para o git, porque no Windows ele os traria como um arquivo de texto."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LINKED = ("skills", "rules", "agents")


def link(source, place):
    """place vira um atalho para source. Devolve o que houve de errado, ou vazio."""
    if os.path.lexists(place):
        if os.path.exists(place) and os.path.samefile(source, place):
            return ""
        if os.path.isdir(place) and not os.path.islink(place):
            if os.listdir(place):
                return f"{place} tem arquivos: leve o que é novo para {source}, apague a pasta e rode de novo"
            os.rmdir(place)
        else:
            os.unlink(place)
    os.makedirs(os.path.dirname(place), exist_ok=True)
    if os.name == "nt":  # a junção não pede administrador, e o atalho comum pede
        import _winapi
        _winapi.CreateJunction(source, place)
    else:
        os.symlink(os.path.relpath(source, os.path.dirname(place)), place, target_is_directory=True)
    return ""


def main(root=ROOT):
    wrong = [w for name in LINKED if os.path.isdir(os.path.join(root, ".agents", name)) and (w := link(os.path.join(root, ".agents", name), os.path.join(root, ".claude", name)))]
    for line in wrong:
        print("tools/link_agents.py: " + line, file=sys.stderr)
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
