#!/usr/bin/env python3
"""O que o GitHub testa e publica: só os apps que mudaram.

  python3 tools/ci_plan.py                    os apps que mudaram desde o main
  python3 tools/ci_plan.py --tests [app …]    as máquinas dos testes, em JSON, para as ações (GITHUB_OUTPUT)
  python3 tools/ci_plan.py --images           os apps e os extras com uma versão que o registro ainda não tem
  python3 tools/ci_plan.py --missing          o mesmo, só para conferir no fim: cada versão baixa sem senha
  python3 tools/ci_plan.py --follows <de>     as ações do site, da demonstração e do Android que a mudança desde este commit pede
"""
import fnmatch
import json
import os
import re
import subprocess
import sys
import time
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
    "inventaria": {"run": "python ../../tools/coverage.py inventaria --suite $((PART - 1)) --xml coverage.xml", "parts": 3, "browser": True},  # tests/unit, tests/integration e a tests, uma em cada (o SUITES do coverage.py)
    "economia": {"run": PYTHON.format("economia"), "browser": True},
    "odisseia": {"run": PYTHON.format("odisseia"), "parts": 2, "browser": True, "pip": "pyyaml", "screen": True},
    "correria": {"run": PYTHON.format("correria"), "parts": 5, "browser": True, "screen": True},
}
MINIMUM = {"economia": 97}  # os outros, 95: a cobertura do servidor, somando as partes
VISUAL = {"resolvia": 4, "cronologia": 4, "memoria": 3, "gerencia": 3, "inventaria": 3, "economia": 3}  # quantas máquinas
# o que roda também no Firefox e no WebKit (o motor do Safari): a régua, que abre toda tela com o leitor de tela e o Tab, e o pé, que abre as janelas
BROWSERS = {"resolvia": ("visual", "rv_screen_ruler"), "cronologia": ("visual", "cr_screen_ruler cr_window_footer"), "memoria": ("visual", "screen_ruler_check window_footer_check"),
            "gerencia": ("unit", "test_screen_screen_ruler.py"), "odisseia": ("unit", "test_screen_ruler.py"), "correria": ("unit", "test_screen_ruler.py"),
            "inventaria": ("visual", "e2e_screen_ruler"), "economia": ("visual", "ec_screen_ruler")}
# e, com o EVERY_SCREEN (o «browsers» do tests.yml), todos os visuais: também os arquivos do tests/ que abrem a tela, nos módulos em que ela se testa ali
SCREENS = {"gerencia": r"screen|site_apps|known_lists", "odisseia": r"screen|site_apps|already_seen|who_is_admin|tables|how_to_use|no_clipping", "correria": r"screen|site_apps"}
BROWSER_NAMES = {"firefox": "Firefox", "webkit": "WebKit"}
NAMES = {"resolvia": "ResolvIA", "cronologia": "CronologIA", "memoria": "MemorIA", "gerencia": "GerencIA", "inventaria": "InventarIA",
         "economia": "EconomIA", "odisseia": "OdisseIA", "correria": "CorrerIA"}
# os programas à parte (extras/<nome>): têm imagem e testes próprios, mas não são módulos, e nenhuma conta de módulos passa por aqui
EXTRAS = {"mcp-brasil": "MCP Brasil"}
# mudou um destes, mudou o jeito de testar: todos os apps
EVERYONE = ("tools/sync_shared.py", "tools/coverage.py", "tools/build.py", "tools/join_web.py", "tools/build_web.mjs", "tools/build_lit.mjs", "tools/link_agents.py", "tools/test.py", "tools/browser/", "tools/ci_plan.py", "package.json", "package-lock.json", ".github/actions/", ".github/workflows/tests.yml")
SILENT = re.compile(r"^apps/([^/]+/(AGENTS|CLAUDE)\.md|\.gitignore)$|^apps/[^/]+/\.claude/")  # não muda o app nem os testes


def git(*args):
    return subprocess.run(["git", "-C", ROOT, *args], capture_output=True, text=True, encoding="utf-8", check=True).stdout


def changed_files(base="origin/main"):
    since = git("merge-base", base, "HEAD").strip()
    return sorted({f for f in (git("diff", "--name-only", "--no-renames", since) + git("ls-files", "--others", "--exclude-standard")).splitlines() if f})


def changed_apps(files):
    if any(f.startswith(EVERYONE) for f in files):
        return list(NAMES)
    apps = {f.split("/")[1] for f in files if f.startswith("apps/") and not SILENT.match(f)}
    shared = {f for f in files if f.startswith("shared/")}
    if shared:
        apps |= {a for src, _, a in sync_shared.targets(sync_shared.load()) if src in shared or "shared/manifest.json" in shared}
    return [a for a in NAMES if a in apps]


def changed_extras(files):
    return [x for x in EXTRAS if any(f.startswith((f"extras/{x}/", ".github/workflows/tests.yml", "tools/ci_plan.py")) for f in files)]


def follows(files, texts=None):
    """As ações do site, da demonstração e do Android que olham algum destes arquivos (o paths do push de cada uma); com uma versão nova, as três. Quando
    quem leva o main é a própria ação de publicar, o GitHub não dispara as outras: é ela que chama estas."""
    out = []
    for name in ("site.yml", "demo.yml", "android.yml"):
        if texts is None:
            with open(os.path.join(ROOT, ".github", "workflows", name), encoding="utf-8") as f:
                text = f.read()
        else:
            text = texts.get(name, "")
        push = re.search(r"(?m)^  push:\n((?:    .*\n)+)", text)
        paths = re.findall(r'"([^"]+)"', re.search(r"(?m)^    paths:.*$", push.group(1)).group(0)) if push else []
        if any(fnmatch.fnmatchcase(f, p.replace("**", "*")) for f in files for p in paths):
            out.append(name)
    if any(re.fullmatch(r"apps/\w+/config\.yaml", f) for f in files):  # uma versão nova: o site roda com ela, a demonstração a mostra, e o aplicativo leva a demonstração
        out = ["site.yml", "demo.yml", "android.yml"]
    if {"demo.yml", "android.yml"} <= set(out):  # o aplicativo leva a demonstração dentro: espera a nova
        out = [x for x in out if x not in ("demo.yml", "android.yml")] + ["demo.yml -f android=true"]
    return out


def folder(name):
    return f"extras/{name}" if name in EXTRAS else f"apps/{name}"


def every_screen(apps, browsers):
    """Todos os visuais destes apps nestes navegadores, que são mais lentos do que o Chromium: o dobro de máquinas. Com o ONLY (o «only» do
    tests.yml), só os que ele diz, numa máquina: os do tests/e2e ou, com test_ na frente, os do tests/."""
    out, names = [], re.findall(r"[\w-]+", os.environ.get("ONLY", ""))
    for a in apps:
        kinds = [("visual", 2 * VISUAL.get(a, 0) or 1, f"python tools/test.py {a} visual")] if a != "correria" else []  # o dele é um arquivo do tests/
        if a in SCREENS:
            kinds.append(("unit", 4, f"python tools/coverage.py {a} --part $E2E_PARTE/$E2E_PARTES --only '{SCREENS[a]}'"))
        if names:
            files = "|".join(n for n in names if n.startswith("test_"))
            kinds = [("unit", 1, f"python tools/coverage.py {a} --only '^({files})$'") if files else ("visual", 1, f"python tools/test.py {a} visual {' '.join(names)}")]
        out += [{"app": a, "name": f"{NAMES[a]} on {BROWSER_NAMES.get(b, 'Chromium')}, {kind} {p}", "browser": b, "kind": kind, "run": run, "part": p, "parts": n, "apt": UNIT[a].get("apt", ""), "pip": UNIT[a].get("pip", "")}
                for b in browsers for kind, n, run in kinds for p in range(1, n + 1)]
    return out


def tests(apps, extras=()):
    if browsers := os.environ.get("EVERY_SCREEN", "").split():
        return {"extras": [], "unit": [], "visual": [], "browsers": every_screen(apps, browsers), "coverage": []}
    # com o relógio mais de um mês à frente (DAYS), o certificado do GitHub aparece vencido, e ele perde a máquina que demora (clock.sh): o dobro delas
    twice = 2 if int(os.environ.get("DAYS") or 0) > 30 else 1
    units = {a: UNIT[a].get("parts", 1) * (twice if "$PART/" in UNIT[a]["run"] else 1) for a in apps}  # o InventarIA tem uma pasta de testes em cada parte
    unit = [{"app": a, "name": NAMES[a] + (f", part {p}" if units[a] > 1 else ""), "part": p, "parts": units[a],
             **{"browser": False, "apt": "", "pip": "", "screen": False, "language": "Python", **{k: v for k, v in UNIT[a].items() if k != "parts"}}}
            for a in apps for p in range(1, units[a] + 1)]
    visual = [{"app": a, "name": f"{NAMES[a]}, part {p}", "part": p, "parts": n} for a in apps for n in [VISUAL.get(a, 0) * twice] for p in range(1, n + 1)]
    browsers = [{"app": a, "name": f"{NAMES[a]} on {BROWSER_NAMES[b]}", "browser": b, "kind": BROWSERS[a][0], "run": f"python tools/test.py {a} {BROWSERS[a][0]} {BROWSERS[a][1]}", "part": 1, "parts": 1, "apt": "", "pip": ""} for a in apps for b in BROWSER_NAMES if not os.environ.get("TIME")]  # com a hora escolhida, só o Chromium
    return {"extras": [{"name": EXTRAS[x], "folder": folder(x)} for x in extras], "unit": unit, "visual": visual, "browsers": browsers, "coverage": [{"app": a, "name": NAMES[a], "min": MINIMUM.get(a, 95)} for a in apps if UNIT[a].get("screen") or a in ("inventaria", "economia")]}


def version(app):
    with open(os.path.join(ROOT, folder(app), "config.yaml"), encoding="utf-8") as f:
        text = f.read()
    return re.search(r'^version:\s*"?([\d.]+)', text, re.M).group(1), re.search(r"^image:\s*(\S+)", text, re.M).group(1)


def in_registry(image, tag, pauses=(5, 15, 30)):
    """A mesma pergunta que o Home Assistant faz, sem senha. O registro às vezes não responde: pergunta de novo antes de desistir."""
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
        if not pauses or e.code < 500 and e.code != 429:
            raise
    except (urllib.error.URLError, TimeoutError):
        if not pauses:
            raise
    time.sleep(pauses[0])
    return in_registry(image, tag, pauses[1:])


def images(latest=False):
    """latest: conta também o extra sem o :latest, que o site baixa. O pacote novo nasce fechado, e a primeira montagem para antes de pôr essa marca."""
    out = []
    for app, name in {**NAMES, **EXTRAS}.items():
        v, image = version(app)
        if not in_registry(image, v) or latest and app in EXTRAS and not in_registry(image, "latest"):
            out.append({"app": app, "name": name, "version": v, "image": image, "folder": folder(app)})
    return out


def emit(values):
    lines = [f"{k}={json.dumps(v, ensure_ascii=False)}" for k, v in values.items()]
    print("\n".join(lines))
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")


def main(args):
    if args[:1] == ["--missing"]:
        emit({"apps": images()})
    elif args[:1] == ["--images"]:
        apps = images(latest=True)
        emit({"apps": apps, "builds": [{**a, "arch": arch, "machine": m} for a in apps for arch, m in (("amd64", "ubuntu-latest"), ("aarch64", "ubuntu-24.04-arm"))]})
    elif args[:1] == ["--follows"]:  # de onde o main estava
        print("\n".join(follows(git("diff", "--name-only", "--no-renames", args[1], "HEAD").splitlines())))
    elif args[:1] == ["--tests"]:
        wanted = [a for a in args[1:] if a]
        files = [] if wanted else changed_files()
        apps = list(NAMES) if wanted == ["all"] else [a for a in wanted if a not in EXTRAS] if wanted else changed_apps(files)
        emit(tests(apps, list(EXTRAS) if wanted == ["all"] else [x for x in wanted if x in EXTRAS] or changed_extras(files)))
    else:
        print("\n".join(changed_apps(changed_files())))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
