"""A tabela das frases dos bancos (services/notice_table.py): o formato, o que ela recusa e o que a de hoje entende. Bancos, lojas e valores inventados;
os textos seguem o jeito dos avisos daqui."""
import copy
import json
import os
import re
import sys
import unittest
import unittest.mock as mock

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(RAIZ, "app"))
from services import notice_table as T, purchase_notices as C, unread_notices as U  # noqa: E402

with open(os.path.join(RAIZ, "app", "tables", "bank-notices.json"), encoding="utf-8") as f:
    BUNDLED = json.load(f)


def changed(**new):
    data = copy.deepcopy(BUNDLED["data"])
    data.update(new)
    return data


class Phrases(unittest.TestCase):
    def says(self, phrase, text):
        return bool(re.search(T.phrase_pattern(phrase), text))

    def test_words_stars_and_options(self):
        self.assertTrue(self.says("aprovad*", "foi aprovada"))
        self.assertFalse(self.says("compra", "compras"))
        self.assertFalse(self.says("aprovad*", "reaprovada"))
        self.assertTrue(self.says("*negad*", "denegada"))
        self.assertTrue(self.says("voce pagou|gastou", "voce gastou"))
        self.assertTrue(self.says("pre aprovad*", "limite pre-aprovado"), "o hífen vale como espaço")

    def test_the_marks(self):
        self.assertTrue(self.says("final {cartao}", "no cartao final 1234"))
        self.assertTrue(self.says("final {cartao}", "final ****1234"))
        self.assertTrue(self.says("ate {valor}", "de ate § hoje"))
        self.assertTrue(self.says("{inicio} fatura", "· fatura de janeiro"))
        self.assertFalse(self.says("{inicio} fatura", "sua fatura"))

    def test_a_loose_expression_is_refused(self):
        for phrase in ("(a+)+$", "compra.*", "[a-z]", "a{1,9}", "co\\w", "", "x" * 91, "ab*", "*", "a||b", "Compra", "cartão", 7, None, "{outro}"):
            with self.subTest(phrase=phrase), self.assertRaises(ValueError):
                T.phrase_pattern(phrase)


class Table(unittest.TestCase):
    def test_the_bundled_one_is_right(self):
        U.check_table(BUNDLED["data"])
        self.assertEqual((BUNDLED["name"], C.rules().banks[0]), ("bank-notices", ("nu.production", "Nubank")))

    def test_a_broken_one_is_refused(self):
        store = BUNDLED["data"]["loja"]
        for name, data in {
            "nada": None, "outra coisa": [], "sem uma lista": {k: v for k, v in BUNDLED["data"].items() if k != "nao_e"}, "lista vazia": changed(compra=[]),
            "lista grande": changed(saiu=["compra"] * 201), "expressão": changed(nao_e=["(a|b)*"]), "número": changed(feita=[1]), "sem loja": changed(loja=None),
            "sem jeito": changed(loja=dict(store, jeitos=[])), "muitos jeitos": changed(loja=dict(store, jeitos=store["jeitos"] * 4)), "jeito errado": changed(loja=dict(store, jeitos=["em"])),
            "banco com marcação": changed(bancos=[{"app": "com.lua", "banco": "<b>Lua</b>"}]), "aplicativo errado": changed(bancos=[{"app": "com.*", "banco": "Lua"}]),
            "banco solto": changed(bancos=["Lua"]), "vezes com estrela": changed(vezes=["parc*"]), "palavra errada": changed(palavras=["dois três"]), "palavra que não é texto": changed(palavras=[3]),
            "exemplo solto": changed(exemplos=["Compra"]), "grande demais": changed(sobra="x" * T.MAX_BYTES),
        }.items():
            with self.subTest(name), self.assertRaises(ValueError):
                U.check_table(data)

    def test_any_broken_table_is_only_refused(self):
        """Um pedaço trocado por outra coisa em qualquer lugar: vale ou é recusada com ValueError, que é o que a casa espera para ficar com a de antes."""
        def places(value, path=()):
            yield path
            for key, inner in value.items() if isinstance(value, dict) else enumerate(value[:2]) if isinstance(value, list) else ():
                yield from places(inner, (*path, key))
        for path in [p for p in places(BUNDLED["data"]) if p]:
            for wrong in (None, 7, "(", [], {}, [["em"]], [None], {"a": 1}):
                data = copy.deepcopy(BUNDLED["data"])
                spot = data
                for key in path[:-1]:
                    spot = spot[key]
                spot[path[-1]] = wrong
                with self.subTest(path=path, wrong=wrong), mock.patch.object(T.Rules, "slowest", lambda self: 0):
                    try:
                        U.check_table(data)
                    except ValueError:
                        pass

    def test_the_examples_must_be_right(self):
        """Um erro na hora de corrigir uma frase não chega à casa: a tabela que lê errado os exemplos dela não vale."""
        for name, data in {"compra a menos": changed(compra=["pagamento aprovado"]), "nada vale": changed(nao_e=["compra"]), "tudo aparece": changed(nao_saiu=["impossivel"]),
                           "nada aparece": changed(saiu=["impossivel"], saiu_com_dia=["impossivel"])}.items():
            with self.subTest(name), self.assertRaisesRegex(ValueError, "exemplo"):
                U.check_table(data)

    def test_a_slow_one_is_refused(self):
        self.assertLess(C.rules().slowest(), T.MAX_SECONDS / 5)
        with mock.patch.object(T, "MAX_SECONDS", -1), self.assertRaisesRegex(ValueError, "lenta"):
            U.check_table(BUNDLED["data"])

    def test_a_new_one_changes_the_reading(self):
        self.addCleanup(C.use_table, BUNDLED["data"])
        text = "Passou R$ 32,40 no seu cartão em PADARIA LUME"
        self.assertIsNone(C.ler("Banco Lua", text))
        C.use_table(changed(compra=[*BUNDLED["data"]["compra"], "passou"], feita=[*BUNDLED["data"]["feita"], "passou {valor}", "passou r"], bancos=[{"app": "bancolua", "banco": "Banco Lua"}]))
        self.assertEqual((C.ler("Banco Lua", text) or {}).get("loja"), "Padaria Lume")
        self.assertEqual(C.banco_do_aviso("com.bancolua.app", ""), "Banco Lua")

    def test_every_bank_of_the_table(self):
        for app, bank in C.rules().banks:
            with self.subTest(bank):
                self.assertEqual(C.banco_do_aviso(f"br{app}x" if app.startswith(".") else app, ""), bank)
                self.assertEqual(C.ler("Compra aprovada", "Compra de R$ 25,90 em PADARIA LUME no cartão final 1234")["loja"], "Padaria Lume")
                got = U.read("Cartão usado", "Passou R$ 25,90 no cartão final 1234: PADARIA LUME", app, bank)
                self.assertEqual((got["valor"], got["cartao"]), (25.9, True))


if __name__ == "__main__":
    unittest.main()
