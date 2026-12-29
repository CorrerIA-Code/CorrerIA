#!/usr/bin/env python3
"""As instruções para as IAs moram em .agents/, o lugar que as ferramentas têm em comum. O Claude Code só procura na .claude/: aqui nascem os atalhos dela.

  python3 tools/link_agents.py                          o tools/build.py já chama
  python3 tools/link_agents.py --model                  que modelo cada ajudante usa
  python3 tools/link_agents.py --model investigator haiku    troca, só neste computador: haiku, sonnet, opus, um nome inteiro, ou inherit (o da conversa)
  python3 tools/link_agents.py --model investigator     volta ao de todos

Um atalho não é uma cópia: mexer num é mexer no outro. Eles não vão para o git, porque no Windows ele os traria como um arquivo de texto. Só os ajudantes são montados, porque o modelo de cada um
vem do .agents/models.json, para todos, ou do .agents/models.local.json, deste computador."""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LINKED = ("skills", "rules")
MODEL = re.compile(r"inherit|haiku|sonnet|opus|fable|claude-[a-z0-9.-]{3,60}")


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


def models(root, name="models.json"):
    try:
        with open(os.path.join(root, ".agents", name), encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


def build_agents(root):
    """Os ajudantes, com o modelo escolhido no alto de cada um."""
    source, place = (os.path.join(root, folder, "agents") for folder in (".agents", ".claude"))
    if not os.path.isdir(source):
        return
    if os.path.lexists(place) and os.path.samefile(source, place):  # o atalho de antes
        (os.rmdir if os.name == "nt" else os.unlink)(place)
    os.makedirs(place, exist_ok=True)
    chosen = {**models(root), **models(root, "models.local.json")}
    for file in sorted(f for f in os.listdir(source) if f.endswith(".md")):
        with open(os.path.join(source, file), encoding="utf-8") as f:
            text = f.read()
        if model := chosen.get(file.removesuffix(".md")):
            text = re.sub(r"(?m)^(name: .*)$", lambda m: f"{m[1]}\nmodel: {model}", re.sub(r"(?m)^model: .*\n", "", text, count=1), count=1)
        with open(os.path.join(place, file), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)


def choose(args, root):
    """Mostra ou troca o modelo de um ajudante neste computador."""
    here = models(root, "models.local.json")
    if args:
        name, model = args[0], args[1] if len(args) > 1 else ""
        if not os.path.isfile(os.path.join(root, ".agents", "agents", f"{name}.md")) or (model and not MODEL.fullmatch(model)):
            print("tools/link_agents.py: não conheço esse ajudante ou esse modelo", file=sys.stderr)
            return 1
        here = {k: v for k, v in {**here, name: model}.items() if v}
        with open(os.path.join(root, ".agents", "models.local.json"), "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(here, indent=1) + "\n")
        build_agents(root)
    for name, model in {**models(root), **here}.items():
        print(f"{name}: {model}{' (só neste computador)' if name in here else ''}")
    return 0


def main(args=(), root=ROOT):
    if "--model" in args:
        return choose(list(args)[1:], root)
    wrong = [w for name in LINKED if os.path.isdir(os.path.join(root, ".agents", name)) and (w := link(os.path.join(root, ".agents", name), os.path.join(root, ".claude", name)))]
    build_agents(root)
    for line in wrong:
        print("tools/link_agents.py: " + line, file=sys.stderr)
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
