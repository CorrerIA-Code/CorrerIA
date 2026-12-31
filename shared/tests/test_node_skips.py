"""Um teste pulado é um teste que não rodou. Nos módulos em Python, o tools/coverage.py reprova; nos em Node e no site, é esta conferência: só se pula o
que é de outro módulo, num arquivo de teste que é de mais de um, ou por uma condição com o motivo escrito."""
import glob
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
NODE = ("memoria", "cronologia", "resolvia")
# as opções vêm logo depois do nome: it("nome", { skip: … }, …)
OPTION = re.compile(r"""\b(?:it|test|describe|suite)\s*\(\s*(?:"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|`(?:\\.|[^`\\])*`)\s*,\s*\{[^}\n]*?\b(?:skip|todo|only)\s*:\s*([^\n]*)""")
CALL = re.compile(r"\b(?:it|test|describe|suite|t|ctx)\.(?:skip|todo|only)\s*\(")
OF_ANOTHER = re.compile(r'APP_NAME\s*[!=]==\s*"(\w+)"')
WITH_REASON = re.compile(r"""[A-Za-z_][\w.]*(?:\s*[!=]==\s*[^&,}]+)?\s*&&\s*["'`][^"'`]{10,}""")  # {skip: perto_da_meia_noite && "o motivo"}


def left_out(text):
    """[(a linha, o porquê)] do que é pulado sem ser de outro módulo."""
    out = []
    for n, line in enumerate(text.split("\n"), 1):
        option = OPTION.search(line)
        rule = option and OF_ANOTHER.match(option[1])
        if CALL.search(line) or option and not rule and not WITH_REASON.match(option[1]):
            out.append((n, "pulado sem uma condição e o motivo"))
        elif rule and rule[1] not in NODE:
            out.append((n, f"não há módulo em Node chamado {rule[1]}"))
    return out


class NodeSkips(unittest.TestCase):
    def test_only_what_belongs_to_another_module(self):
        files = [f for pattern in ("apps/*/tests/**/*.test.mjs", "site/tests/**/*.test.mjs", "shared/testing/**/*.mjs") for f in glob.glob(os.path.join(ROOT, pattern), recursive=True)]
        self.assertGreater(len(files), 100)
        found = []
        for file in files:
            with open(file, encoding="utf-8") as f:
                found += [f"{os.path.relpath(file, ROOT)}:{n}: {why}" for n, why in left_out(f.read())]
        self.assertEqual(found, [])

    def test_what_counts(self):
        fine = 'it("x", { skip: APP_NAME === "memoria" && "o MemorIA tem o dele" }, () => {});\nawait house.skip(k2, "Ana");\ncall("a", { todo: true });\nit("y", () => ({ todo: 1 }));\nit("z", { skip: late && "perto da meia-noite as doses mudam de dia" }, () => {});'
        self.assertEqual(left_out(fine), [])
        for line in ('it.skip("x", () => {});', 'it("x", { skip: true }, () => {});', 'test("x", { skip: "depois" }, () => {});', 't.skip("sem rede");', 'describe.only("x", () => {});',
                     'it("x", { todo: true }, () => {});', 'it("x", { skip: APP_NAME === "correria" }, () => {});', 'it("x", { skip: process.platform === "linux" }, () => {});', 'it("x", { skip: true && "" }, () => {});'):
            self.assertEqual([n for n, _ in left_out(line)], [1], line)
