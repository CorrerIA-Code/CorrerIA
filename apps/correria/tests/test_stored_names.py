"""A conferência dos nomes gravados (tools/stored_names.py): um nome de arquivo, de tabela ou do navegador que some do código é barrado."""
import importlib.util
import os
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..")
spec = importlib.util.spec_from_file_location("stored_names", os.path.join(ROOT, "tools", "stored_names.py"))
N = importlib.util.module_from_spec(spec)
spec.loader.exec_module(N)


class StoredNames(unittest.TestCase):
    def test_a_name_that_leaves_and_one_that_arrives(self):
        bad, new = N.compare({"gerencia": ["caixa_email.json"]}, {"gerencia": {"mailbox.json"}})
        self.assertEqual((len(bad), len(new)), (1, 1))
        self.assertIn("«caixa_email.json» sumiu do código", bad[0])
        self.assertEqual(N.compare({"gerencia": ["caixa_email.json"]}, {"gerencia": {"caixa_email.json"}}), ([], []))

    def test_python_counts_the_code_and_never_a_comment_or_a_docstring(self):
        code = '"""fica em a.json."""\n# fica em b.json\nARQ = "c.json"\nDOCS = {"x": {"mapas": {"dias": "dias_do_x"}}}\n'
        self.assertEqual(N.names_in("x.py", code), {"c.json", "dias_do_x"})

    def test_javascript_counts_the_code_and_never_a_comment(self):
        code = "// a.json\nimport x from './b.json';\nconst f = path.join(d, 'c.json'); // d.json\nexport const T = { listas: { blocks: \"blocos\" } };\nlocalStorage.getItem('tema');\n"
        self.assertEqual(N.names_in("x.js", code), {"c.json", "blocos", "tema"})

    def test_the_four_names_that_were_changed_are_there(self):
        names = N.now()
        self.assertLessEqual({"emails_gov.json", "alertas_ha.json", "memoria_ia.json"}, names["correria"])
        self.assertIn("caixa_email.json", names["gerencia"])
        for module in ("economia", "inventaria", "odisseia"):
            self.assertIn("memoria_ia.json", names[module])


if __name__ == "__main__":
    unittest.main()
