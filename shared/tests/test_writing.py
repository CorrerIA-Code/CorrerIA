"""A conferência da escrita (tools/writing.py): o que ela acha no que a pessoa lê, e o que ela deixa em paz."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools"))
import writing as W  # noqa: E402


class Writing(unittest.TestCase):
    def found(self, path, source):
        return [p.split("«")[1].split("»")[0] for p in W.problems(path, source)]

    def test_the_habits_of_a_machine(self):
        text = "Além disso, o app é poderoso.\nVale destacar que não só lê, mas também grava.\nTudo pronto — é só usar.\nItem salvo com sucesso.\nO usuário deve utilizar a tela.\n"
        self.assertEqual(self.found("docs/topics/correria/x.md", text),
                         ["Além disso", "poderoso", "não só lê, mas também", "Vale destacar", "—", "salvo com sucesso", "O usuário", "utilizar"])

    def test_plain_text_passes(self):
        self.assertEqual(self.found("docs/topics/correria/x.md", "O CorrerIA guarda uma cópia. Toque em **Salvar**.\nDas 7h–22h.\n"), [])

    def test_only_what_the_person_reads(self):
        code = '"""O usuário utiliza."""\n# Além disso, vale destacar\nraise ValueError("Não consegui ler o arquivo do usuário")\n'
        self.assertEqual(self.found("apps/correria/app/x.py", code), ["do usuário"])
        self.assertEqual(self.found("apps/correria/web/x.js", "// o usuário utiliza\nconst a = 'Escolha a lista que o usuário usa';\n"), ["o usuário"])

    def test_the_old_versions_stay_as_they_were(self):
        self.assertEqual(self.found("apps/correria/CHANGELOG.md", "# Mudanças\n\n## 2.0.0\n\n- Um item novo.\n\n## 1.0.0\n\n- Item salvo com sucesso.\n"), [])


if __name__ == "__main__":
    unittest.main()
