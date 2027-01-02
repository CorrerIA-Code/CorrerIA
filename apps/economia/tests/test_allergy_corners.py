"""A alergia de cada pessoa contra o que o item da lista é, nos cantos: o que só parece comida, o «sem glúten» que a base desmente e a tabela com um erro.
Pessoas inventadas (Davi, Aurora)."""
import unittest

from support import clean, server


class Allergy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, _ = server()
        cls.addClassCleanup(clean, folder)
        from services import allergy_rules
        cls.R = allergy_rules

    def table(self, *extra, **change):
        """A tabela do módulo com mais linhas; `change` muda a última."""
        rows = [dict(x) for x in self.R.bundled("allergens")["alergias"]]
        new = [{"id": "x" + chr(97 + i // 10) + chr(97 + i % 10), "frase": "fruta", "etiquetas": [], "tem": "fruta", "costuma": "fruta", "sem": "fruta"} for i in range(*extra)] if extra else []
        rows += new
        rows[-1].update(change)
        return {"alergias": rows}

    def test_the_table(self):
        had = len(self.table()["alergias"])
        self.R.check_table(self.table(40 - had))
        with self.assertRaisesRegex(ValueError, "^alergias: a lista"):
            self.R.check_table(self.table(41 - had))
        for phrase, ok in (("ab", True), ("a" * 30, True), ("a", False), ("a" * 31, False), (5, False)):
            if ok:
                self.R.check_table(self.table(1, frase=phrase))
            else:
                with self.assertRaisesRegex(ValueError, "^alergias: 'xaa'"):
                    self.R.check_table(self.table(1, frase=phrase))
        with self.assertRaisesRegex(ValueError, "^alergias: 'X1'"):
            self.R.check_table(self.table(1, id="X1"))

    def test_what_is_not_food(self):
        self.assertEqual(self.R.of_name("Sabonete de leite"), (set(), set()))
        self.assertIn("leite", self.R.of_name("Leite integral")[0])
        self.assertEqual(self.R.of_name(""), (set(), set()))

    def test_who_can_not_have_milk(self):
        """Quem não pode leite já não pode a lactose: diz uma vez só. Um alimento que a tabela não conhece não derruba o aviso."""
        self.assertEqual(self.R.of_person("Leite integral", None, ["leite", "lactose", "kriptonita"]), {"tem": [self.R.FOODS["leite"][0]]})

    def test_free_of_it_or_not(self):
        """A base diz que tem glúten: o «sem glúten» do nome não vale. A lactose é outra coisa: o leite sem lactose continua sendo leite."""
        gluten, milk = sorted(self.R.FOODS["gluten"][1])[0], sorted(self.R.FOODS["lactose"][1])[0]
        said = [self.R.FOODS["gluten"][0]]
        self.assertEqual(self.R.of_person("Biscoito sem glúten", {"tem": [gluten]}, ["gluten"]), {"tem": said})
        self.assertEqual(self.R.of_person("Biscoito sem glúten", {"tracos": [gluten]}, ["gluten"]), {"tracos": said})
        for kind in ("tem", "tracos"):
            self.assertEqual(self.R.of_person("Creme sem lactose", {kind: [milk]}, ["lactose"]), {})
            self.assertEqual(self.R.of_person("Bolacha", {kind: [milk]}, ["lactose"]), {kind: [self.R.FOODS["lactose"][0]]})

    def test_the_people(self):
        people = [{"nome": "Davi", "evita": ["leite", "x"], "outras": ["mel", "ab", 5]}, {"nome": "Aurora", "evita": "leite"}, "estragado"]
        self.assertEqual(self.R.people_list(people), [{"nome": "Davi", "evita": ["leite"], "outras": ["mel"]}])
        self.assertEqual(self.R.notifies("Mel Sol", None, [{"nome": "Davi", "nao_pode": ["leite"], "evita": [], "outras": ["mel"]}])["txt"], "Tem mel: Davi não pode.")


if __name__ == "__main__":
    unittest.main()
