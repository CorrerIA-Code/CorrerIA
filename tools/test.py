#!/usr/bin/env python3
"""Os testes de um app, por uma porta só.

  python3 tools/test.py gerencia                    os testes do servidor e da tela
  python3 tools/test.py gerencia unit test_caixa.py  só um arquivo (o que vem depois vai para o tests/run.sh do app)
  python3 tools/test.py gerencia visual caixa        os visuais (o tests/e2e/run.sh do app)
  python3 tools/test.py shared                      o que é comum aos apps em Python (shared/tests)
  python3 tools/test.py --changed                   os apps que mudaram desde o main
  BROWSER=firefox python3 tools/test.py resolvia visual rv_screen_ruler    os visuais noutro navegador (firefox ou webkit, o motor do Safari)

Põe as cópias de shared/ e as telas geradas em dia antes. Rode com «2>&1 | tail -n 60»."""
import os
import subprocess
import sys

import build
import ci_plan

ROOT = build.ROOT


def run(app, kind, args):
    script = {"unit": "tests/run.sh", "visual": "tests/e2e/run.sh"}[kind]
    env = {"PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8", "TZ": "America/Sao_Paulo", **os.environ}
    if env.get("BROWSER") in ("firefox", "webkit"):
        env["PYTHONPATH"] = os.pathsep.join(filter(None, [os.path.join(ROOT, "tools", "browser"), env.get("PYTHONPATH")]))
    return subprocess.run(["bash", script, *args], cwd=os.path.join(ROOT, "apps", app), env=env).returncode


def main(args):
    if args[:1] == ["shared"]:
        return subprocess.run([sys.executable, os.path.join(ROOT, "shared", "tests", "run.py"), *args[1:]], env={**os.environ, "PYTHONUTF8": "1"}, check=False).returncode
    if args[:1] == ["--changed"]:
        apps, kind, rest = ci_plan.changed_apps(ci_plan.changed_files()), "unit", []
    elif args and args[0] in build.STEPS:
        apps, rest = [args[0]], args[1:]
        kind = rest.pop(0) if rest and rest[0] in ("unit", "visual") else "unit"
    else:
        print(__doc__)
        return 2
    if build.main(apps):
        return 1
    failed = [a for a in apps if run(a, kind, rest)]
    print("passou:", ", ".join(a for a in apps if a not in failed) or "nada", "· falhou:", ", ".join(failed) or "nada")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
