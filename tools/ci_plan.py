#!/usr/bin/env python3
"""O que o GitHub testa e publica: só os apps que mudaram.

  python3 tools/ci_plan.py                    os apps que mudaram desde o main
  python3 tools/ci_plan.py --tests [app …]    as máquinas dos testes, em JSON, para as ações (GITHUB_OUTPUT)
  python3 tools/ci_plan.py --images           os apps com uma versão que o registro ainda não tem
"""
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request

import sync_shared

ROOT = sync_shared.ROOT
PYTHON = "python ../../tools/coverage.py {} --part $PART/$PARTS --xml coverage.xml"
NODE = "npm run test:coverage && python ../../tools/coverage.py {} --lcov coverage.info --xml coverage.xml"
# parts: em quantas máquinas; run: o comando, na pasta do app; screen: mede a tela enquanto a desenha
UNIT = {
    "resolvia": {"run": NODE.format("resolvia"), "language": "JavaScript"},
    "cronologia": {"run": NODE.format("cronologia"), "language": "JavaScript"},
    "memoria": {"run": NODE.format("memoria"), "language": "JavaScript"},
    "gerencia": {"run": PYTHON.format("gerencia"), "parts": 3, "browser": True, "apt": "qpdf poppler-utils", "screen": True},
    "inventaria": {"run": "python ../../tools/coverage.py inventaria --suite $((PART - 1)) --xml coverage.xml", "parts": 2},  # tests/unit e tests/integration
    "economia": {"run": PYTHON.format("economia"), "browser": True},
    "odisseia": {"run": PYTHON.format("odisseia"), "parts": 2, "browser": True, "pip": "pyyaml", "screen": True},
    "correria": {"run": PYTHON.format("correria"), "parts": 5, "browser": True, "screen": True},
}
MINIMUM = {"economia": 97}  # os outros, 95: a cobertura do servidor, somando as partes
VISUAL = {"resolvia": 4, "cronologia": 4, "memoria": 3, "gerencia": 3, "inventaria": 3, "economia": 3}  # quantas máquinas
# o que roda também no Firefox e no WebKit (o motor do Safari): a régua, que abre toda tela com o leitor de tela e o Tab, e o pé, que abre as janelas
BROWSERS = {"resolvia": ("visual", "rv_regua"), "cronologia": ("visual", "cr_regua cr_pe"), "memoria": ("visual", "regua_check pe_check"),
            "gerencia": ("unit", "test_tela_regua.py"), "odisseia": ("unit", "test_regua.py"), "correria": ("unit", "test_regua.py"),
            "inventaria": ("visual", "e2e_regua"), "economia": ("visual", "ec_regua")}
BROWSER_NAMES = {"firefox": "Firefox", "webkit": "WebKit"}
NAMES = {"resolvia": "ResolvIA", "cronologia": "CronologIA", "memoria": "MemorIA", "gerencia": "GerencIA", "inventaria": "InventarIA",
         "economia": "EconomIA", "odisseia": "OdisseIA", "correria": "CorrerIA"}
# mudou um destes, mudou o jeito de testar: todos os apps
EVERYONE = ("tools/sync_shared.py", "tools/coverage.py", "tools/build.py", "tools/join_web.py", "tools/build_web.mjs", "tools/ci_plan.py", "package.json", "package-lock.json", ".github/actions/", ".github/workflows/tests.yml")
SILENT = re.compile(r"^apps/([^/]+/(AGENTS|CLAUDE)\.md|\.gitignore)$|^apps/[^/]+/\.claude/")  # não muda o app nem os testes


def git(*args):
    return subprocess.run(["git", "-C", ROOT, *args], capture_output=True, text=True, encoding="utf-8", check=True).stdout


def changed_files(base="origin/main"):
    since = git("merge-base", base, "HEAD").strip()
    return sorted({f for f in (git("diff", "--name-only", since) + git("ls-files", "--others", "--exclude-standard")).splitlines() if f})


def changed_apps(files):
    if any(f.startswith(EVERYONE) for f in files):
        return list(NAMES)
    apps = {f.split("/")[1] for f in files if f.startswith("apps/") and not SILENT.match(f)}
    shared = {f for f in files if f.startswith("shared/")}
    if shared:
        apps |= {a for src, _, a in sync_shared.targets(sync_shared.load()) if src in shared or "shared/manifest.json" in shared}
    return [a for a in NAMES if a in apps]


def tests(apps):
    unit = [{"app": a, "name": NAMES[a] + (f", part {p}" if UNIT[a].get("parts", 1) > 1 else ""), "part": p, "parts": UNIT[a].get("parts", 1),
             **{"browser": False, "apt": "", "pip": "", "screen": False, "language": "Python", **{k: v for k, v in UNIT[a].items() if k != "parts"}}}
            for a in apps for p in range(1, UNIT[a].get("parts", 1) + 1)]
    visual = [{"app": a, "name": f"{NAMES[a]}, part {p}", "part": p, "parts": VISUAL[a]} for a in apps for p in range(1, VISUAL.get(a, 0) + 1)]
    browsers = [{"app": a, "name": f"{NAMES[a]} on {BROWSER_NAMES[b]}", "browser": b, "kind": BROWSERS[a][0], "files": BROWSERS[a][1]} for a in apps for b in BROWSER_NAMES]
    return {"unit": unit, "visual": visual, "browsers": browsers, "coverage": [{"app": a, "name": NAMES[a], "min": MINIMUM.get(a, 95)} for a in apps if UNIT[a].get("screen") or a in ("inventaria", "economia")]}


def version(app):
    with open(os.path.join(ROOT, "apps", app, "config.yaml"), encoding="utf-8") as f:
        text = f.read()
    return re.search(r'^version:\s*"?([\d.]+)', text, re.M).group(1), re.search(r"^image:\s*(\S+)", text, re.M).group(1)


def in_registry(image, tag):
    """A mesma pergunta que o Home Assistant faz, sem senha."""
    name = image.removeprefix("ghcr.io/")
    try:
        with urllib.request.urlopen(f"https://ghcr.io/token?scope=repository:{name}:pull", timeout=20) as r:
            token = json.load(r)["token"]
        urllib.request.urlopen(urllib.request.Request(f"https://ghcr.io/v2/{name}/manifests/{tag}", headers={
            "Authorization": "Bearer " + token, "Accept": "application/vnd.oci.image.index.v1+json, application/vnd.docker.distribution.manifest.list.v2+json"}), timeout=20).close()
        return True
    except urllib.error.HTTPError as e:
        if e.code in (401, 403, 404):
            return False
        raise


def images():
    out = []
    for app in NAMES:
        v, image = version(app)
        if not in_registry(image, v):
            out.append({"app": app, "name": NAMES[app], "version": v, "image": image})
    return out


def emit(values):
    lines = [f"{k}={json.dumps(v, ensure_ascii=False)}" for k, v in values.items()]
    print("\n".join(lines))
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")


def main(args):
    if args[:1] == ["--images"]:
        apps = images()
        emit({"apps": apps, "builds": [{**a, "arch": arch, "machine": m} for a in apps for arch, m in (("amd64", "ubuntu-latest"), ("aarch64", "ubuntu-24.04-arm"))]})
    elif args[:1] == ["--tests"]:
        wanted = [a for a in args[1:] if a]
        emit(tests(list(NAMES) if wanted == ["all"] else wanted or changed_apps(changed_files())))
    else:
        print("\n".join(changed_apps(changed_files())))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
