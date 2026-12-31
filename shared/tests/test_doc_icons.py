"""O ícone no título dos documentos (tools/doc_icons.py)."""
import os
import posixpath
import re
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import doc_icons as D  # noqa: E402
import join_web  # noqa: E402

KNOWN = {"Testes": "clipboard-check", "Instalar": "download", "Casa": "house"}


class DocIcons(unittest.TestCase):
    def test_one_icon_in_each_title_and_never_two(self):
        text = "# Testes do GerencIA\n\n## 2. Instalar\n\n```\n# Outra coisa\n```\n\n### Mais fundo\n"
        once, used = D.with_icons(text, "apps/gerencia/tests/README.md", KNOWN)
        self.assertEqual(used, {"clipboard-check", "download"})
        self.assertIn('# <img src="../docs/icons/clipboard-check.svg" width="28" height="28" align="absmiddle" alt="">&nbsp;Testes do GerencIA', once)
        self.assertIn("&nbsp;2. Instalar", once)
        self.assertIn("\n# Outra coisa\n", once, "o que está num bloco de código fica como está")
        self.assertEqual(D.with_icons(once, "apps/gerencia/tests/README.md", KNOWN)[0], once)
        self.assertEqual(D.plain(once), text)

    def test_a_title_without_an_icon_stops(self):
        with self.assertRaisesRegex(D.Missing, r"README\.md:3: o título «Novidade»"):
            D.with_icons("# Casa\n\n## Novidade", "README.md", KNOWN)

    def test_where_the_icon_comes_from(self):
        for path, src in (("README.md", "apps/correria/docs/icons"), ("docs/topics/common/ia.md", "../../icons"), ("docs/topics/economia/lista.md", "../../../apps/economia/docs/icons"),
                          ("apps/economia/README.md", f"{D.RAW}/apps/economia/docs/icons"), ("tools/tables/robot/README.md", f"{D.RAW}/{D.HOUSE}")):
            self.assertIn(f'src="{src}/house.svg"', D.with_icons("# Casa", path, KNOWN)[0], path)
        self.assertIn(f'src="{D.RAW}/', D.with_icons("# Casa", "tables/README.md", KNOWN, away=True)[0])

    def test_every_document_has_its_icons_and_they_exist(self):
        """O README da raiz, os guias, os assuntos e os README dos módulos: nenhum título sem ícone, e nenhuma imagem que não existe."""
        paths, known, drawings = D.documents(), D.names(), join_web.icons()
        self.assertTrue({"README.md", "CONTRIBUTING.md", "docs/README.md", "tools/tables/robot/README.md", "apps/correria/README.md"} <= set(paths))
        self.assertFalse([p for p in paths if p.endswith(("AGENTS.md", "CHANGELOG.md", "DOCS.md"))])
        self.assertEqual(set(known.values()) - set(drawings), set())
        for path in paths:
            text = (D.ROOT / path).read_text(encoding="utf-8")
            self.assertEqual(D.with_icons(text, path, known)[0], text, f"{path}: rode python tools/build_docs.py")
            for src in re.findall(r'^#{1,2} <img src="([^"]+)"', text, re.M):
                here = D.ROOT / src.removeprefix(f"{D.RAW}/") if src.startswith(D.RAW) else (D.ROOT / path).parent / src
                self.assertTrue(here.is_file(), f"{path}: {src}")

    def test_no_document_shows_an_image_that_does_not_exist(self):
        """Nos .md do repositório, com o DOCS.md e o CHANGELOG: toda imagem nossa está no lugar."""
        kept = {p for p in subprocess.run(["git", "-C", ROOT, "ls-files", "-co", "--exclude-standard", "-z"], capture_output=True, check=True).stdout.decode("utf-8").split("\0") if p}
        missing = []
        for path in sorted(p for p in kept if p.endswith(".md") and not p.startswith("shared/tests/") and "/fixtures/" not in p):
            text = re.sub(r"(?s)```.*?```", "", (D.ROOT / path).read_text(encoding="utf-8"))
            for src in re.findall(r'<img[^>]+src="([^"]+)"', text) + re.findall(r"!\[[^\]]*\]\(([^)\s]+)", text):
                here = src.removeprefix(f"{D.RAW}/") if src.startswith(D.RAW) else posixpath.normpath(posixpath.join(posixpath.dirname(path), src))
                if "{{" not in src and (src.startswith(D.RAW) or not src.startswith("http")) and here not in kept:
                    missing.append(f"{path}: {src}")
        self.assertEqual(missing, [])


if __name__ == "__main__":
    unittest.main()
