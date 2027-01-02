"""Os arquivos da tela (web/): quantos dependem uns dos outros em roda, e quantas funções só trocam um valor que mora em outro arquivo. Os números são os de hoje e só descem: ao mexer num
arquivo, leve para o lugar comum (helpers/, core/) o valor ou a função que duas telas usam."""
import glob
import os
import re
import unittest

WEB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "web")
IN_A_CIRCLE, SETTERS = 15, 50
# a base: quem está aqui não depende de tela nenhuma
BASE = ("core/boot.js", "core/state.js", "core/server-data.js", "core/merge.js", "api/server.js", "api/ai-reading.js", "helpers/format.js", "helpers/find-item.js", "helpers/lists.js", "helpers/pace.js", "helpers/restock-days.js", "helpers/running-out.js", "helpers/aisles.js", "helpers/stores.js",
        "helpers/offers.js", "helpers/price-math.js", "helpers/shopping-account.js", "components/icons.js", "components/choices.js", "components/custom-field.js")


def page_files():
    out = {}
    for path in glob.glob(os.path.join(WEB, "**", "*.js"), recursive=True):
        name = os.path.relpath(path, WEB).replace(os.sep, "/")
        if name != "main.js" and not name.startswith(("vendor/", "shared/")):
            with open(path, encoding="utf-8") as f:
                out[name] = f.read()
    return out


def reached(start, needs):
    """Tudo o que `start` acaba trazendo, direto ou por outro."""
    seen, todo = set(), list(needs[start])
    while todo:
        f = todo.pop()
        if f not in seen:
            seen.add(f)
            todo += needs[f]
    return seen


class PageModules(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = page_files()
        needs = {f: [x for x in (os.path.normpath(os.path.join(os.path.dirname(f), p)).replace(os.sep, "/") for p in re.findall(r'^import [^\n]* from "([^"]+)";$', t, re.M)) if x in cls.files]
                 for f, t in cls.files.items()}
        cls.reach = {f: reached(f, needs) for f in cls.files}

    def test_the_files_in_a_circle_only_go_down(self):
        circle = sorted(f for f, r in self.reach.items() if f in r and not f.startswith("screens/"))  # uma tela redesenha a outra; o que é comum, não
        self.assertLessEqual(len(circle), IN_A_CIRCLE, circle)

    def test_the_base_depends_on_no_screen(self):
        for f in BASE:
            self.assertEqual(sorted(x for x in self.reach[f] if x.startswith("screens/") or x == f), [], f)

    def test_the_functions_that_only_swap_a_value_only_go_down(self):
        setters = [n for t in self.files.values() for n in re.findall(r"^export function (\w+)\((\w+)\) ?\{ ?(?:return \(\w+ = \2\)|\w+ = \2);? ?\}", t, re.M)]
        self.assertLessEqual(len(setters), SETTERS, [n for n, _ in setters])


if __name__ == "__main__":
    unittest.main()
