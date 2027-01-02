#!/usr/bin/env python3
"""O que precisa mudar junto. Compara o ramo com o que já está publicado e reprova a mudança que esqueceu a versão, o teste, o manual ou a imagem.

    python3 tools/together.py [de onde compara]        sem dizer, o main do GitHub

- código de um app (ou de shared/, em cada app que usa o arquivo): a versão do config.yaml sobe
- a imagem de um app (Dockerfile, apparmor.txt) ou a ficha dele (config.yaml): a versão também sobe; sem ela, a casa continua com a de antes
- código de um app ou de shared/: algum teste dele muda junto
- um extra (extras/<nome>): o que vai na imagem pede a versão nova, e o código, um teste dele
- tela de um app: o assunto do manual (docs/topics) e a imagem dela (apps/<app>/docs) mudam junto
- mudança grande (mais de 500 linhas de código): a Conferência final inteira, com o que cada uma achou (a tabela está na skill release)

Quando não é o caso, o texto de um dos commits diz por quê, numa linha: «Sem teste: …», «Sem manual: …», «Sem imagem: …» ou «Sem versão: …».
O motivo fica à vista de quem revisa; sem motivo escrito, não passa.
O resultado de cada conferência também vai no texto de um commit, uma linha para cada: «Conferência security: …»."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REASON = re.compile(r"^Sem (teste|manual|imagem|versão): *(\S.{9,})$", re.M)
FINAL = re.compile(r"^Conferência ([a-z-]+): *(\S.{19,})$", re.M)
CHECKS = ("design-critique", "ui-standards", "compare-screens", "text-review", "ai-standards", "data", "security", "self-hosted", "fixed-values", "testing",
          "code-review", "docs")
BIG = 500  # linhas de código, somando as que entraram e as que saíram
COUNTED = re.compile(r"^(?:apps|shared|site|android|extras)/(?!(?:.*/)?(?:tests|testing|vendor)/).+\.(?:py|js|mjs|css|html|kt|sh)$")
CODE = re.compile(r"^apps/([a-z]+)/(?:app|web|rootfs|frontend/src)/.+\.(?:py|js|mjs|css|html)$")
SCREEN = re.compile(r"^apps/([a-z]+)/(?:web|frontend/src)/(?:screens|components)/.+\.js$")
CARD = re.compile(r"^apps/([a-z]+)/(?:Dockerfile[^/]*|apparmor\.txt|config\.yaml)$")
EXTRA = re.compile(r"^extras/([a-z-]+)/(?!tests/|tools/|[^/]+\.(?:md|png|in)$).+$")  # o que vai na imagem
SHARED = re.compile(r"^shared/(?!tests/|testing/).+\.(?:py|js|mjs|css)$")


def git(*args):
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, encoding="utf-8", check=False).stdout


def users(manifest, path):
    """Os apps que recebem uma cópia deste arquivo de shared/."""
    where = path.removeprefix("shared/")
    return next((apps for kind, names in manifest["files"].items() for name, apps in names.items() if f"{kind}/{name}" == where), [])


def version(text):
    found = re.search(r'^version:\s*"?([^"\s]+)', text, re.M)
    return found[1] if found else ""


def code_lines(numstat):
    """Quantas linhas de código a mudança tem, sem contar os testes, o manual e o que é de terceiros."""
    rows = [line.split("\t") for line in numstat.splitlines() if line.count("\t") == 2]
    return sum(int(new) + int(old) for new, old, path in rows if new.isdigit() and COUNTED.match(path))


def unchecked(lines, done):
    """lines: o tamanho da mudança; done: as conferências com o resultado escrito. Devolve a frase das que faltam."""
    left = [name for name in CHECKS if name not in done]
    if lines <= BIG or not left:
        return []
    return [f"Conferência final: a mudança tem {lines} linhas de código e falta o resultado de {', '.join(left)}. "
            "Rode cada uma e escreva no texto de um commit «Conferência <nome>: o que olhou e o que achou» (a skill release)"]


def missing(files, reasons, bumped, manifest):
    """files: os que mudaram; reasons: {o que falta: o motivo}; bumped: os apps com a versão nova. Devolve as frases do que falta."""
    code = {m[1] for f in files if (m := CODE.match(f))}
    screens = {m[1] for f in files if (m := SCREEN.match(f))}
    shared = [f for f in files if SHARED.match(f)]
    reach = code | {app for f in shared for app in users(manifest, f)}
    common = any(f.startswith("docs/topics/common/") for f in files)
    extras = {m[1] for f in files if (m := EXTRA.match(f))}
    cards = {m[1] for f in files if (m := CARD.match(f))} - reach
    bad = []
    if "versão" not in reasons:
        bad += [f"{app}: o código mudou e a versão do config.yaml não subiu" for app in sorted(reach | extras) if app not in bumped]
        bad += [f"{app}: a imagem ou a ficha mudou, e a versão do config.yaml não subiu (sem ela, não chega às casas)" for app in sorted(cards) if app not in bumped]
    if "teste" not in reasons:
        bad += [f"{app}: o código mudou sem nenhum teste junto" for app in sorted(code) if not any(f.startswith(f"apps/{app}/tests/") for f in files)]
        bad += [f"{x}: o código mudou sem nenhum teste junto" for x in sorted(extras) if any(re.match(rf"extras/{x}/\w+\.py$", f) for f in files)
                and not any(f.startswith(f"extras/{x}/tests/") for f in files)]
        if shared and not any("/tests/" in f or f.startswith("shared/testing/") for f in files):
            bad.append("shared/: o código mudou sem nenhum teste junto")
    if "manual" not in reasons and not common:
        bad += [f"{app}: a tela mudou e o manual não (docs/topics/{app})" for app in sorted(screens) if not any(f.startswith(f"docs/topics/{app}/") for f in files)]
    if "imagem" not in reasons:
        bad += [f"{app}: a tela mudou e nenhuma imagem do manual foi refeita (tools/manual_shots.py)" for app in sorted(screens)
                if not any(re.match(rf"apps/{app}/docs/[^/]+\.(webp|png)$", f) for f in files)]
    return bad


def main(args):
    base = args[0] if args else (git("for-each-ref", "--format=%(refname)", "refs/remotes/*/main").split() or [""])[0]
    start = git("merge-base", base, "HEAD").strip() if base else ""
    if not start:  # uma cópia sem o main: no GitHub, a trava não pode passar sem ter comparado
        print("não achei o main para comparar (no GitHub, o checkout pede fetch-depth: 0)" if os.environ.get("GITHUB_ACTIONS") else "")
        return 1 if os.environ.get("GITHUB_ACTIONS") else 0
    files = git("diff", "--name-only", start, "HEAD").split("\n")
    texts = git("log", "--format=%B", f"{start}..HEAD")
    reasons = {m[1]: m[2] for m in REASON.finditer(texts)}
    cards = {p.parent.name: p.relative_to(ROOT).as_posix() for area in ("apps", "extras") for p in ROOT.glob(f"{area}/*/config.yaml")}
    bumped = {name for name, card in cards.items() if version(git("show", f"HEAD:{card}")) != version(git("show", f"{start}:{card}"))}
    bad = missing(files, reasons, bumped, json.loads((ROOT / "shared" / "manifest.json").read_text(encoding="utf-8")))
    bad += unchecked(code_lines(git("diff", "--numstat", start, "HEAD")), {m[1] for m in FINAL.finditer(texts)})
    print("\n".join(bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
