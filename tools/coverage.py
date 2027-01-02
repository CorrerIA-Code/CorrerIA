#!/usr/bin/env python3
"""Roda os testes de um app em Python e mede quais linhas eles percorrem, só com a biblioteca padrão (como os apps).

  python3 tools/coverage.py <app>                    os testes, o resumo por pasta e as linhas que ninguém percorre
  python3 tools/coverage.py <app> --part 2/5         só uma parte dos testes, para rodar várias ao mesmo tempo
  python3 tools/coverage.py <app> --only 'screen|site'    só os arquivos com isto no nome
  python3 tools/coverage.py inventaria --suite 1     só uma das pastas de teste (0: tests/unit; 1: tests/integration; 2: tests)
  python3 tools/coverage.py <app> --min 95           falha se a cobertura ficar abaixo
  python3 tools/coverage.py <app> --join pasta --min 95    soma o que as partes mediram (os .xml da pasta) e cobra o mínimo
  python3 tools/coverage.py <app> --xml saida.xml    grava no formato Cobertura, o que o GitHub lê
  python3 tools/coverage.py <app> --lcov cov.info --xml saida.xml    só converte a medida do Node

Conta o app/ inteiro, menos as cópias de shared/ (os testes delas estão em shared/tests). O servidor que um teste liga em outro processo entra na conta
quando o teste o liga por aqui: python3 tools/coverage.py --child server.py, com a pasta das medidas em COVERAGE_CHILD.
Falha também com teste pulado: um teste pulado é um teste que não rodou."""
import argparse
import glob
import json
import os
import re
import runpy
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from xml.sax.saxutils import quoteattr

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# a pasta dos testes e a que vai no caminho do Python; o InventarIA tem três, cada uma com os seus módulos (na tests/ mesma, os que são de todos os apps)
SUITES = {"correria": [("tests", ".")], "gerencia": [("tests", ".")], "economia": [("tests", "tests")], "odisseia": [("tests", ".")],
          "inventaria": [("tests/unit", "tests/unit"), ("tests/integration", "tests/integration"), ("tests", "tests")]}


def code_lines(path):
    """As linhas que executam algo, sem as docstrings."""
    with open(path, encoding="utf-8") as f:
        source = f.read()
    lines, stack = set(), [compile(source, path, "exec")]
    while stack:
        code = stack.pop()
        lines |= {n for _, _, n in code.co_lines() if n}
        if code.co_name != "<module>" and code.co_consts and isinstance(code.co_consts[0], str):
            lines.discard(code.co_firstlineno + 1)
        stack.extend(c for c in code.co_consts if hasattr(c, "co_lines"))
    text = source.splitlines()
    return {n for n in lines if n <= len(text) and text[n - 1].strip() and not text[n - 1].strip().startswith(("#", '"""'))}


class Meter:
    """Anota cada linha na primeira vez que ela roda, pelo sys.monitoring: depois disso ela não custa mais nada."""

    def __init__(self, base):
        self.base, self.seen, self.known = base + os.sep, {}, {}
        self.tool = sys.monitoring.COVERAGE_ID
        sys.monitoring.use_tool_id(self.tool, "coverage")
        sys.monitoring.register_callback(self.tool, sys.monitoring.events.LINE, self.line)
        sys.monitoring.set_events(self.tool, sys.monitoring.events.LINE)

    def line(self, code, number):
        name = code.co_filename
        if name not in self.known:
            path = os.path.normcase(os.path.abspath(name))
            self.known[name] = path if path.startswith(os.path.normcase(self.base)) else None
        if self.known[name]:
            self.seen.setdefault(self.known[name], set()).add(number)
        return sys.monitoring.DISABLE

    def stop(self):
        sys.monitoring.set_events(self.tool, 0)
        sys.monitoring.free_tool_id(self.tool)


def child(script, args):
    """O servidor de um teste, medido: roda o programa e, ao ser parado, grava as linhas por onde ele passou."""
    meter = Meter(os.path.dirname(os.path.abspath(script)))

    def stop(*_):
        with open(os.path.join(os.environ["COVERAGE_CHILD"], f"{os.getpid()}.json"), "w", encoding="utf-8") as f:
            json.dump({k: sorted(v) for k, v in list(meter.seen.items())}, f)
        os._exit(0)

    signal.signal(signal.SIGTERM, stop)
    if hasattr(signal, "SIGBREAK"):  # no Windows, o teste manda o Ctrl+Break
        signal.signal(signal.SIGBREAK, stop)
    sys.argv = [script, *args]
    sys.path.insert(0, os.path.dirname(os.path.abspath(script)))
    runpy.run_path(script, run_name="__main__")
    stop()


def cases(suite):
    for t in suite:
        yield from cases(t) if isinstance(t, unittest.TestSuite) else [t]


def load(app, suite, part, parts, only=""):
    """Os testes do app. Em partes, cada arquivo vai inteiro para uma delas: as classes dele dividem o servidor e o que ele guarda."""
    os.chdir(os.path.join(ROOT, "apps", app))
    folder, top = SUITES[app][suite]
    sys.path.insert(0, os.path.abspath(top))
    out = unittest.TestLoader().discover(folder, "test_*.py", top)
    if parts == 1 and not only:
        return out
    groups = {}
    for t in cases(out):
        key = type(t).__module__ if type(t).__name__ != "_FailedTest" else t.id()
        if re.search(only, key.rsplit(".", 1)[-1]):
            groups.setdefault(key, []).append(t)
    load_, mine = [0] * parts, []
    for key in sorted(groups, key=lambda k: (-len(groups[k]), k)):  # as maiores primeiro, sempre na parte mais vazia
        i = load_.index(min(load_))
        load_[i] += len(groups[key])
        if i == part - 1:
            mine.append(key)
    return unittest.TestSuite(t for key in sorted(mine) for t in groups[key])


def from_lcov(path, base):
    """{arquivo: ({linha: vezes})} da medida do Node (--test-reporter=lcov)."""
    files, name = {}, None
    with open(path, encoding="utf-8") as f:
        for text in f:
            if text.startswith("SF:"):
                name = os.path.relpath(os.path.join(base, text[3:].strip()), ROOT).replace(os.sep, "/")
                files.setdefault(name, {})
            elif text.startswith("DA:"):
                line, hits = text[3:].split(",")[:2]
                files[name][int(line)] = files[name].get(int(line), 0) + int(hits)
    return files


def from_xml(folder):
    """A soma das partes: uma linha está coberta quando qualquer uma delas passou por ela."""
    files = {}
    paths = glob.glob(os.path.join(folder, "**", "*.xml"), recursive=True)
    if not paths:
        raise SystemExit(f"Nenhuma medida em {folder}.")
    for path in paths:
        with open(path, encoding="utf-8") as f:
            for name, body in re.findall(r'<class name="[^"]*" filename="([^"]+)"[^>]*>(.*?)</class>', f.read(), re.S):
                got = files.setdefault(name, {})
                for line, hits in re.findall(r'<line number="(\d+)" hits="(\d+)"/>', body):
                    got[int(line)] = max(got.get(int(line), 0), int(hits))
    return files


def write_xml(path, files):
    total, hit = sum(map(len, files.values())), sum(bool(h) for f in files.values() for h in f.values())
    rate = f"{hit / max(1, total):.4f}"
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(f'<?xml version="1.0" ?>\n<coverage version="1" timestamp="{int(time.time())}" lines-valid="{total}" lines-covered="{hit}" line-rate="{rate}" '
                f'branch-rate="0" branches-valid="0" branches-covered="0" complexity="0">\n<sources><source>.</source></sources>\n<packages>\n'
                f'<package name="." line-rate="{rate}" branch-rate="0" complexity="0"><classes>\n')
        for name, lines in sorted(files.items()):
            part = f"{sum(map(bool, lines.values())) / max(1, len(lines)):.4f}"
            f.write(f'<class name={quoteattr(os.path.basename(name))} filename={quoteattr(name)} line-rate="{part}" branch-rate="0" complexity="0"><methods/><lines>')
            f.write("".join(f'<line number="{n}" hits="{h}"/>' for n, h in sorted(lines.items())) + "</lines></class>\n")
        f.write("</classes></package>\n</packages>\n</coverage>\n")


def ranges(numbers):
    out = []
    for n in sorted(numbers):
        if out and n == out[-1][1] + 1:
            out[-1][1] = n
        else:
            out.append([n, n])
    return ", ".join(str(a) if a == b else f"{a}-{b}" for a, b in out)


def report(files):
    folders = {}
    for name, lines in files.items():
        got = folders.setdefault(os.path.dirname(name), [0, 0])
        got[0] += sum(map(bool, lines.values()))
        got[1] += len(lines)
        lost = [n for n, h in lines.items() if not h]
        if lost:
            print(f"  {name}: {ranges(lost)}")
    for folder, (hit, total) in sorted(folders.items()):
        print(f"{100 * hit / max(1, total):6.1f}%  {hit:6}/{total:<6} {folder}")
    hit, total = (sum(x[i] for x in folders.values()) for i in (0, 1))
    print(f"{100 * hit / max(1, total):6.1f}%  {hit:6}/{total:<6} no total")
    return 100 * hit / max(1, total)


def measure(a, base, xml):
    """Roda os testes de uma parte com o medidor ligado e sai do programa com o resultado."""
    part, parts = map(int, re.fullmatch(r"(\d+)/(\d+)", a.part).groups())
    meter = Meter(os.path.join(base, "app"))
    os.environ["COVERAGE_CHILD"] = tempfile.mkdtemp(prefix="coverage-")
    result = unittest.TextTestRunner(verbosity=1).run(load(a.app, max(a.suite, 0), part, parts, a.only))
    meter.stop()
    for path in glob.glob(os.path.join(os.environ["COVERAGE_CHILD"], "*.json")):
        with open(path, encoding="utf-8") as f:
            for name, lines in json.load(f).items():
                meter.seen.setdefault(name, set()).update(lines)
    files = {}
    for path in sorted(glob.glob(os.path.join(base, "app", "**", "*.py"), recursive=True)):
        if os.sep + "shared" + os.sep not in path:
            seen = meter.seen.get(os.path.normcase(path), set())
            files[os.path.relpath(path, ROOT).replace(os.sep, "/")] = {n: int(n in seen) for n in code_lines(path)}
    got = report(files)
    if xml:
        write_xml(xml, files)
    for test, why in result.skipped:
        print(f"pulado: {test} ({why})")
    sys.stdout.flush()
    os._exit(0 if result.wasSuccessful() and not result.skipped and got >= a.min else 1)  # um servidor de teste esquecido não segura o fim


def main():
    if sys.argv[1:2] == ["--child"]:
        child(sys.argv[2], sys.argv[3:])
        return 0
    ap = argparse.ArgumentParser()
    ap.add_argument("app")
    ap.add_argument("--part", default="1/1")
    ap.add_argument("--only", default="")
    ap.add_argument("--suite", type=int, default=-1)
    ap.add_argument("--min", type=float, default=0)
    ap.add_argument("--xml", default="")
    ap.add_argument("--lcov", default="")
    ap.add_argument("--join", default="")
    a = ap.parse_args()
    xml, base = a.xml and os.path.abspath(a.xml), os.path.join(ROOT, "apps", a.app)
    if a.join:
        got = report(from_xml(a.join))
        print(f"o mínimo é {a.min}%")
        return 0 if got >= a.min else 1
    if a.lcov:
        write_xml(xml, from_lcov(a.lcov, base))
        return 0
    if a.suite < 0 and len(SUITES[a.app]) > 1:  # as pastas têm módulos com o mesmo nome: cada uma num processo
        # o que o sistema mata sai com um número negativo: um máximo o esconderia
        return int(any([subprocess.run([sys.executable, __file__, *sys.argv[1:], "--suite", str(i)], check=False).returncode for i in range(len(SUITES[a.app]))]))
    measure(a, base, xml)
    return 0


if __name__ == "__main__":
    sys.exit(main())
