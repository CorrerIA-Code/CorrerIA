"""Colar (Ctrl+V) nos cinco módulos em Python: as células de uma planilha entram como texto, e uma foto, como foto (shared/web/parts/pasted-files.js)."""
import json
import os
import subprocess
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
RUN = """
const { pastedFiles } = await import("data:text/javascript," + encodeURIComponent(require("fs").readFileSync(process.argv[1], "utf8")));
const field = { closest: s => s.includes("textarea") ? {} : null }, page = { closest: () => null };
const paste = (target, files, text) => pastedFiles({ target, clipboardData: { files: files.map(name => ({ name })), getData: () => text } }).map(f => f.name);
console.log(JSON.stringify({
  cells: paste(field, ["image.png"], "Conta\\t120\\nLuz\\t80"),
  photo: paste(field, ["image.png"], ""),
  names: paste(field, ["a.jpg", "b.pdf"], "C:\\\\Fotos\\\\a.jpg\\nb.pdf"),
  away: paste(page, ["image.png"], "Conta\\t120"),
  text: paste(field, [], "só texto"),
  nothing: pastedFiles({}).length }));
"""


class PastedFiles(unittest.TestCase):
    def test_the_cells_go_as_text_and_a_photo_as_a_photo(self):
        file = os.path.join(ROOT, "shared", "web", "parts", "pasted-files.js")
        r = subprocess.run(["node", "-e", f"(async () => {{{RUN}}})()", file], capture_output=True, text=True, encoding="utf-8", check=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout), {"cells": [], "photo": ["image.png"], "names": ["a.jpg", "b.pdf"], "away": ["image.png"], "text": [], "nothing": 0})

    def test_no_module_reads_the_clipboard_on_its_own(self):
        """Quem lesse direto voltaria a pegar a imagem das células."""
        found = subprocess.run(["git", "-C", ROOT, "grep", "-lE", r"clipboardData.*\.files", "--", "apps/*/web", "shared/web"], capture_output=True, text=True, encoding="utf-8", check=False).stdout.split()
        self.assertEqual([f for f in found if not f.endswith("parts/pasted-files.js")], [])


if __name__ == "__main__":
    unittest.main()
