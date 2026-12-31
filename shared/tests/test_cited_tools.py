"""Um programa citado numa instrução ou num comentário existe: quem seguia o README dos testes chamava o tools/cobertura.py e o tools/iguais.py, que já
tinham mudado de nome ou saído. O CHANGELOG conta o que houve em cada versão, e fica como foi escrito."""
import glob
import os
import re
import subprocess
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CITED = re.compile(r"(?<![\w/])(?:\.\./)*(?:(?:apps|extras)/[a-z<>*{}-]+/)?(tools/[\w./-]+\.(?:py|mjs|sh))")
TEXTS = (".md", ".py", ".js", ".mjs", ".sh", ".yml", ".css", ".html")
MADE_UP = {"tools/publicar.sh": "apps/correria/tests/test_helper.py"}  # {o nome inventado num teste: onde}


def exists(name, owner):
    places = [ROOT, os.path.join(ROOT, "site")] + ([os.path.join(ROOT, owner)] if owner else [])
    return any(os.path.exists(os.path.join(p, name)) for p in places) or bool(glob.glob(os.path.join(ROOT, "apps", "*", name)))


class CitedTools(unittest.TestCase):
    def test_every_program_cited_exists(self):
        files = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True).stdout.split("\n")
        gone, seen = [], 0
        for file in files:
            if not file.endswith(TEXTS) or file.endswith("CHANGELOG.md") or "/vendor/" in file or file == "shared/tests/test_cited_tools.py" or not os.path.exists(os.path.join(ROOT, file)):
                continue
            with open(os.path.join(ROOT, file), encoding="utf-8") as f:
                text = f.read()
            owner = re.match(r"(?:apps|extras)/[^/]+", file)
            for name in set(CITED.findall(text)):
                seen += 1
                if MADE_UP.get(name) != file and not exists(name, owner and owner[0]):
                    gone.append(f"{file}: {name}")
        self.assertGreater(seen, 200)
        self.assertEqual(gone, [])


if __name__ == "__main__":
    unittest.main()
