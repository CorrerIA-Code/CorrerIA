"""O Lit das telas (shared/vendor/lit-all.min.js) é uma cópia num arquivo só. A versão dele está também no package.json, para o Dependabot avisar da nova: quando
ele propõe a troca, este teste falha até a cópia ser trocada junto."""
import json
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def read(*path):
    with open(os.path.join(ROOT, *path), encoding="utf-8") as f:
        return f.read()


class LitVersion(unittest.TestCase):
    def test_the_copy_is_the_version_of_package_json(self):
        packages, copy_of = json.loads(read("package-lock.json"))["packages"], read("shared", "vendor", "lit-all.min.js")
        self.assertEqual(packages["node_modules/lit"]["version"], json.loads(read("package.json"))["devDependencies"]["lit"])
        for package, mark in (("lit-html", "litHtmlVersions"), ("lit-element", "litElementVersions"), ("@lit/reactive-element", "reactiveElementVersions")):
            wants, has = packages[f"node_modules/{package}"]["version"], re.search(mark + r'\?\?=\[\]\)\.push\("([^"]+)"\)', copy_of)
            self.assertIsNotNone(has, f"não achei o {mark} no lit-all.min.js")
            self.assertEqual(has.group(1), wants, f"{package}: troque o shared/vendor/lit-all.min.js pelo arquivo all/lit-all.min.js do repositório lit/dist, na versão {wants}, e rode as telas dos oito módulos")


if __name__ == "__main__":
    unittest.main()
