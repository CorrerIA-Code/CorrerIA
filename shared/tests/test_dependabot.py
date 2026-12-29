"""O robô que avisa das versões novas (.github/dependabot.yml) enxerga todas as imagens e pastas: a que ele não vê fica velha sem ninguém saber."""
import fnmatch
import os
import re
import subprocess
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def read(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as f:
        return f.read()


class DependabotTest(unittest.TestCase):
    def setUp(self):
        self.files = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True).stdout.split("\n")
        blocks = read(".github/dependabot.yml").split("package-ecosystem: ")[1:]
        self.requests, self.blocks = len(blocks), {}  # um programa pode ter dois assuntos: as pastas dele se juntam
        for b in blocks:
            self.blocks.setdefault(re.match(r"\S+", b)[0], []).extend(re.findall(r'"(/[^"]*)"', re.search(r"director(?:y|ies):.*", b)[0]))

    def seen(self, ecosystem, path):
        folder = "/" + os.path.dirname(path)
        return any(fnmatch.fnmatchcase(folder, d) and folder.count("/") == d.count("/") for d in self.blocks[ecosystem])

    def test_every_image_is_seen_and_names_its_base(self):
        images = [f for f in self.files if re.match(r"Dockerfile(\.\w+)?$", os.path.basename(f))]
        self.assertGreater(len(images), 9)
        for f in images:
            self.assertTrue(self.seen("docker", f), f"{f}: a pasta não está no dependabot.yml")
            bases = re.findall(r"^FROM (\S+)", read(f), re.M)
            self.assertTrue(bases and not any("$" in b for b in bases), f"{f}: com uma variável no FROM, o robô não lê a versão")

    def test_the_other_files_with_versions_are_seen(self):
        for ecosystem, path in (("docker-compose", "site/compose.yml"), ("npm", "package-lock.json"), ("gradle", "android/build.gradle.kts"), ("pip", "extras/mcp-brasil/requirements.txt"),
                                ("github-actions", ".github/actions/setup/action.yml")):
            self.assertIn(path, self.files)
            self.assertTrue(self.seen(ecosystem, path), path)
        self.assertIn("/", self.blocks["github-actions"], "as ações de .github/workflows")

    def test_one_request_a_month_for_each_subject(self):
        text = read(".github/dependabot.yml")
        self.assertEqual((text.count("interval: monthly"), text.count("groups:")), (self.requests, self.requests))


if __name__ == "__main__":
    unittest.main()
