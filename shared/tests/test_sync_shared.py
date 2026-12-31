"""As cópias de shared/ que vão para o git (tools/sync_shared.py): as do site, que cada casa monta só com a pasta site/."""
import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
import unittest.mock as mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import sync_shared  # noqa: E402


class InGit(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        for name, value in {"ROOT": folder.name, "STATE": str(self.root / ".sync-shared.json"), "IGNORE": str(self.root / "apps" / ".gitignore"), "SITE": {"shared/node/a.js": "site/a.js"}}.items():
            patch = mock.patch.object(sync_shared, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        (self.root / "shared" / "node").mkdir(parents=True)
        (self.root / "apps").mkdir()
        (self.root / "shared" / "node" / "a.js").write_text("1\n", encoding="utf-8")
        self.manifest(["resolvia"])
        self.git("init", "-q")
        sync_shared.sync()
        self.git("add", "shared", "site", "apps/.gitignore")

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.root), *args], check=True, capture_output=True)

    def manifest(self, apps):
        (self.root / "shared" / "manifest.json").write_text(json.dumps({"folders": {"node": {a: "app" for a in apps}}, "files": {"node": {"a.js": apps}}}), encoding="utf-8")

    def said(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = sync_shared.check()
        return code, out.getvalue()

    def test_a_copia_velha_no_git_reprova_depois_do_build(self):
        self.assertEqual(self.said()[0], 0)
        (self.root / "shared" / "node" / "a.js").write_text("2\n", encoding="utf-8")
        self.git("add", "shared")
        sync_shared.sync()  # o GitHub monta o app antes de conferir
        code, text = self.said()
        self.assertEqual((code, "site/a.js" in text), (1, True), text)
        self.git("add", "site")
        self.assertEqual(self.said()[0], 0)

    def test_a_lista_do_que_o_git_deixa_de_fora_tambem(self):
        self.manifest(["resolvia", "memoria"])
        self.git("add", "shared")
        sync_shared.sync()
        code, text = self.said()
        self.assertEqual((code, "apps/.gitignore" in text), (1, True), text)
        self.git("add", "apps/.gitignore")
        self.assertEqual(self.said()[0], 0)

    def test_o_que_ainda_nao_foi_guardado_nao_reprova(self):
        (self.root / "shared" / "node" / "a.js").write_text("3\n", encoding="utf-8")
        sync_shared.sync()
        self.assertEqual(self.said()[0], 0, "sem o git add, o git tem a origem e a cópia de antes, iguais")


if __name__ == "__main__":
    unittest.main()
