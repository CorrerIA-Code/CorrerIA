"""Os atalhos da .claude/ para a .agents/ (tools/link_agents.py): um só texto, e nada do que a pessoa escreveu se perde."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools"))
import link_agents as L  # noqa: E402


class LinkAgents(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = self.folder.name
        os.makedirs(os.path.join(self.root, ".agents", "skills", "x"))
        self.source, self.place = (os.path.join(self.root, a, "skills") for a in (".agents", ".claude"))

    def write(self, folder, text):
        with open(os.path.join(folder, "x", "SKILL.md"), "w", encoding="utf-8") as f:
            f.write(text)

    def test_one_text_in_both(self):
        self.assertEqual(L.main(self.root), 0)
        self.write(self.place, "novo")
        with open(os.path.join(self.source, "x", "SKILL.md"), encoding="utf-8") as f:
            self.assertEqual(f.read(), "novo")
        self.assertEqual(L.main(self.root), 0, "a segunda vez não muda nada")

    def test_a_folder_with_files_stays(self):
        os.makedirs(os.path.join(self.place, "x"))
        self.write(self.place, "de alguém")
        self.assertEqual(L.main(self.root), 1)
        self.assertTrue(os.path.exists(os.path.join(self.place, "x", "SKILL.md")))


if __name__ == "__main__":
    unittest.main()
