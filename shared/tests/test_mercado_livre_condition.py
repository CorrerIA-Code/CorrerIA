"""Novo ou usado no Mercado Livre: o código de cada um vem da resposta, e sem ele nada se mistura. As respostas são inventadas, no formato da documentação do SerpApi."""
import os
import tempfile
import unittest

from shared import mercado_livre_condition as M

DAY = 86400


def answer(new="ITEM_CONDITION:1", used="ITEM_CONDITION:2", **more):
    return {"filters": [{"id": "BRAND", "name": "Marca", "options": [{"name": "Exemplo", "value": "BRAND:9"}]},
                        {"id": "ITEM_CONDITION", "name": "Condição", "options": [{"name": "Novo", "value": new, "count": 3}, {"name": "Usado", "value": used}, {"name": "Recondicionado", "value": "ITEM_CONDITION:3"}]}], **more}


class ReadCodesTest(unittest.TestCase):
    def test_by_the_name_of_the_option(self):
        self.assertEqual(M.read_codes(answer()), {"novo": "ITEM_CONDITION:1", "usado": "ITEM_CONDITION:2"})
        self.assertEqual(M.read_codes({"filters": [{"id": "OUTRO_NOME", "options": [{"name": " NOVO ", "value": "ESTADO:7"}, {"name": "usado", "value": "ESTADO:8"}]}]}), {"novo": "ESTADO:7", "usado": "ESTADO:8"})

    def test_what_does_not_separate(self):
        for bad in (None, [], {}, {"filters": None}, {"filters": [1, {}, {"options": "x"}, {"options": [1]}]}, answer(new=""), answer(new="ITEM_CONDITION:2"), answer(new="ITEM_CONDITION:1,BRAND:9"), answer(used="2"),
                    {"filters": [{"options": [{"name": "Novo", "value": "ITEM_CONDITION:1"}]}]}):
            with self.subTest(bad):
                self.assertEqual(M.read_codes(bad), {})


class ConditionsTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path, self.now, self.asked, self.reply = os.path.join(folder.name, "condicao.json"), 1_800_000_000, [], answer()
        self.it = self.new()

    def new(self):
        return M.Conditions(self.path, self.search, lambda: self.now)

    def search(self, params):
        self.asked.append(params.get("filters"))
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply

    def test_one_question_a_month(self):
        self.reply = answer(organic_results=[{"title": "x"}])
        self.assertEqual(self.it.ask(M.NEW, "café")["organic_results"], [{"title": "x"}])
        self.it.ask(M.USED, "furadeira")
        self.assertEqual(self.asked, [None, "ITEM_CONDITION:1", "ITEM_CONDITION:2"])
        self.it = self.new()
        self.now += 29 * DAY
        self.it.ask(M.NEW, "café")
        self.assertEqual(self.asked[3:], ["ITEM_CONDITION:1"], "guardados no arquivo")
        self.now += 2 * DAY
        self.it.ask(M.NEW, "café")
        self.assertEqual(self.asked[4:], [None, "ITEM_CONDITION:1"])

    def test_a_code_that_changed_is_used_at_once(self):
        self.it.ask(M.NEW, "café")
        self.asked.clear()
        self.reply = answer("ITEM_CONDITION:70", "ITEM_CONDITION:80")
        self.it.ask(M.NEW, "café")
        self.it.ask(M.USED, "café")
        self.assertEqual(self.asked, ["ITEM_CONDITION:1", "ITEM_CONDITION:70", "ITEM_CONDITION:80"], "a busca com o código velho não conta")

    def test_without_the_codes_it_never_mixes(self):
        self.reply = {"organic_results": [{"title": "novo e usado juntos"}]}
        for _ in range(3):
            with self.assertRaises(M.NotSeparated):
                self.it.ask(M.NEW, "café")
        self.assertEqual(self.asked, [None], "uma pergunta por dia, e nenhuma busca sem o filtro")
        self.now += DAY
        self.reply = answer()
        self.it.ask(M.NEW, "café")
        self.assertEqual(self.asked[1:], [None, "ITEM_CONDITION:1"])

    def test_no_answer_keeps_the_ones_of_last_month(self):
        self.it.ask(M.NEW, "café")
        self.now += 31 * DAY
        self.reply = OSError("sem rede")
        self.assertEqual(self.it.codes()["novo"], "ITEM_CONDITION:1")
        os.remove(self.path)
        with self.assertRaises(OSError):
            self.it.codes()

    def test_a_broken_file(self):
        for text in ("não é json", "[1]", '{"novo": 3, "usado": "x", "em": "ontem"}'):
            with open(self.path, "w", encoding="utf-8") as f:
                f.write(text)
            self.assertEqual(self.it.codes(), {"novo": "ITEM_CONDITION:1", "usado": "ITEM_CONDITION:2"})


if __name__ == "__main__":
    unittest.main()
