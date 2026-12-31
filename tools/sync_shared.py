#!/usr/bin/env python3
"""Leva os arquivos de shared/ para onde cada app os procura.

O que os apps têm em comum mora uma vez só em shared/. Antes dos testes e de montar a imagem, este programa põe a cópia no lugar
(shared/python/pdf.py → apps/gerencia/app/pdf.py). As cópias não vão para o git e não se editam: mude em shared/ e rode de novo. As do site (SITE) vão.

  python3 tools/sync_shared.py                 põe as cópias em dia
  python3 tools/sync_shared.py --check         só confere (o GitHub usa): nada falta no manifesto e nenhuma cópia está no git
  python3 tools/sync_shared.py --apps ARQ …    os apps que usam esses arquivos de shared/ (um por linha)
  python3 tools/sync_shared.py --force         troca também uma cópia que alguém editou

O shared/manifest.json diz quem usa cada arquivo. Só a biblioteca padrão do Python."""
import contextlib
import hashlib
import json
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATE = os.path.join(ROOT, ".sync-shared.json")  # o que foi entregue da última vez: é como se vê que uma cópia foi editada
IGNORE = os.path.join(ROOT, "apps", ".gitignore")
# o site se monta na máquina de cada casa, só com a pasta site/: estas cópias vão para o git, e o --check confere que são iguais
SITE = {"shared/node/live-tables.js": "site/app/lib/live-tables.js", "shared/node/api-versions.js": "site/app/lib/api-versions.js", "shared/tables/push-services.json": "site/app/tables/push-services.json",
        "shared/tables/api-versions.json": "site/app/tables/api-versions.json", "shared/tables/service-errors.json": "site/app/tables/service-errors.json",
        "shared/tables/windows-zones.json": "site/app/tables/windows-zones.json", "shared/tables/weather-codes.json": "site/app/tables/weather-codes.json", "shared/node/text-sizes.js": "site/app/lib/text-sizes.js",
        "shared/node/phone-codes.js": "site/app/lib/phone-codes.js", "shared/tables/phone-codes.json": "site/app/tables/phone-codes.json",
        "shared/tables/service-limits.json": "site/app/tables/service-limits.json",
        "shared/node/key-domains.js": "site/app/lib/key-domains.js", "shared/keys/key-domains.json": "site/app/lib/key-domains.json"}


def load():
    with open(os.path.join(ROOT, "shared", "manifest.json"), encoding="utf-8") as f:
        return json.load(f)


def targets(m):
    """[(origem, destino, app)] de todas as cópias."""
    out = []
    for kind, files in m["files"].items():
        for name, apps in files.items():
            for app in apps:
                out.append((f"shared/{kind}/{name}", f"apps/{app}/{m['folders'][kind][app]}/{name}", app))
    return out


def digest(path):
    try:
        with open(path, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except FileNotFoundError:
        return ""


def ignored(ts):
    return "# Feito por tools/sync_shared.py: as cópias de shared/. Não edite.\n" + "".join(sorted(f"/{d[5:]}\n" for _, d, _ in ts))


def write_ignore(ts):
    text = ignored(ts)
    with contextlib.suppress(FileNotFoundError):
        with open(IGNORE, encoding="utf-8") as f:
            if f.read() == text:
                return False
    with open(IGNORE, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    return True


def sync(force=False):
    ts = targets(load())
    try:
        with open(STATE, encoding="utf-8") as f:
            state = json.load(f)
    except (FileNotFoundError, ValueError):
        state = {}
    edited, new = [], {}
    for src, dst, _ in ts:
        want, have = digest(os.path.join(ROOT, src)), digest(os.path.join(ROOT, dst))
        if have and have != want and state.get(dst) != have and not force:
            edited.append((src, dst))
            continue
        if have != want:
            os.makedirs(os.path.dirname(os.path.join(ROOT, dst)), exist_ok=True)
            shutil.copyfile(os.path.join(ROOT, src), os.path.join(ROOT, dst))
        new[dst] = want
    for dst in set(state) - {d for _, d, _ in ts}:  # um app que deixou de usar o arquivo
        if digest(os.path.join(ROOT, dst)) == state[dst]:
            os.remove(os.path.join(ROOT, dst))
    for src, dst in SITE.items():
        if digest(os.path.join(ROOT, src)) != digest(os.path.join(ROOT, dst)):
            os.makedirs(os.path.dirname(os.path.join(ROOT, dst)), exist_ok=True)
            shutil.copyfile(os.path.join(ROOT, src), os.path.join(ROOT, dst))
    write_ignore(ts)
    with open(STATE, "w", encoding="utf-8", newline="\n") as f:
        json.dump({**{d: state[d] for _, d in edited if d in state}, **new}, f, indent=0, sort_keys=True)
    for src, dst in edited:
        print(f"{dst} foi editado, e é uma cópia. Leve a mudança para {src} e rode com --force.", file=sys.stderr)
    return 1 if edited else 0


def git(*args):
    return subprocess.run(["git", "-C", ROOT, *args], capture_output=True, text=True, encoding="utf-8", check=True).stdout


def stale():
    """O que está no git com a cópia velha. O GitHub roda o build.py antes do --check, e ele põe em dia os arquivos da pasta: só o git ainda diz o que iria para as casas."""
    saved = {path: line.split()[1] for line, path in (x.split("\t", 1) for x in git("ls-files", "-s", "-z", "--", *SITE, *SITE.values(), "shared/manifest.json", "apps/.gitignore").split("\0") if x)}
    bad = [f"{dst}: a que está no git não é igual a {src}; rode tools/sync_shared.py e guarde" for src, dst in SITE.items() if src in saved and saved.get(dst) != saved[src]]
    if "shared/manifest.json" in saved and (git("show", ":apps/.gitignore") if "apps/.gitignore" in saved else "") != ignored(targets(json.loads(git("show", ":shared/manifest.json")))):
        bad.append("apps/.gitignore: o que está no git está velho; rode tools/sync_shared.py e guarde")
    return bad


def check():
    m, bad = load(), []
    ts = targets(m)
    for src in sorted({s for s, _, _ in ts}):
        if not os.path.exists(os.path.join(ROOT, src)):
            bad.append(f"{src}: está no manifesto e não existe")
    known = {s for s, _, _ in ts} | {"shared/manifest.json"} | set(SITE)
    bad += [f"{dst}: não é igual a {src}; rode tools/sync_shared.py e guarde" for src, dst in SITE.items() if digest(os.path.join(ROOT, src)) != digest(os.path.join(ROOT, dst))]
    for folder, _, names in os.walk(os.path.join(ROOT, "shared")):
        for n in names:
            p = os.path.relpath(os.path.join(folder, n), ROOT).replace(os.sep, "/")
            if p not in known and "__pycache__" not in p and n != "README.md" and not p.startswith("shared/tests/"):  # os testes do comum rodam daqui
                bad.append(f"{p}: ninguém usa (falta no shared/manifest.json)")
    tracked = set(git("ls-files", "-z").split("\0"))
    bad += [f"{d}: é uma cópia de {s} e está no git (git rm --cached)" for s, d, _ in ts if d in tracked]
    if write_ignore(ts):
        bad.append("apps/.gitignore: estava velho; rode tools/sync_shared.py e guarde")
    bad = bad or stale()
    print("\n".join(bad) or f"shared/: {len(known) - 1} arquivos, {len(ts)} cópias, tudo certo.")
    return 1 if bad else 0


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--check" in args:
        sys.exit(check())
    if "--apps" in args:
        wanted = set(args[args.index("--apps") + 1:])
        every = "shared/manifest.json" in wanted
        print("\n".join(sorted({a for s, _, a in targets(load()) if every or s in wanted})))
        sys.exit(0)
    sys.exit(sync("--force" in args))
