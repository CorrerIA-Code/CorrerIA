"""O Relatar problema do Sobre: o que ele manda no endereço cai num campo de texto do formulário. O GitHub não preenche uma lista de escolha pelo endereço."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FORM = (ROOT / ".github/ISSUE_TEMPLATE/bug_report.yml").read_text(encoding="utf-8")


class ProblemForm(unittest.TestCase):
    def test_each_thing_in_the_address_has_a_text_field(self):
        for path in ("shared/web/parts/about.js", "shared/lit/about.js"):
            address = re.search(r"issues/new\?\$\{new URLSearchParams\(\{(.+?)\}\)\}", (ROOT / path).read_text(encoding="utf-8"))[1]
            sent = [part.split(":")[0].strip() for part in address.split(", ")]
            self.assertEqual(sorted(sent), ["device", "environment", "module", "template", "version"], path)
            for field in set(sent) - {"template"}:
                self.assertIn(f"  - type: input\n    id: {field}\n", FORM, path)

    def test_every_module_is_named_in_the_example(self):
        example = re.search(r"id: module\n[\s\S]*?placeholder: (.+)", FORM)[1]
        names = re.findall(r"\[['\"](\w+IA)['\"], ", (ROOT / "shared/web/parts/about.js").read_text(encoding="utf-8"))
        self.assertEqual(len(names), 8)
        self.assertEqual([n for n in names if n not in example], [])


if __name__ == "__main__":
    unittest.main()
