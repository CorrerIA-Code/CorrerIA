"""O código de barras e o remédio genérico nos cantos: o nome que se monta, quem responde primeiro, o teto de preço e o genérico que vale a pena. Produtos
inventados."""
import importlib
import io
import json
import subprocess
import unittest
from unittest import mock

from support import clean, ean13, server

EAN = ean13("789100010010")


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.B, cls.G = importlib.import_module("matching.barcodes"), importlib.import_module("services.generics")

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)


class Codes(Base):
    def test_kept_once(self):
        """O mesmo código da mesma loja não grava de novo; a seção sem a loja não diz nada."""
        kept, written = {}, []
        self.swap(self.B, "matched", lambda: kept)
        self.swap(self.B.data_files, "write_json", lambda file, d: written.append(1) or kept.update(d))
        for eans, store, sections, times in (([EAN], None, ["cafes"], 1), ([EAN], None, [], 1), ([EAN], "sol", ["cafes"], 2), ([EAN], "sol", ["cafes"], 2)):
            self.B.store_matched("Café", eans, store, sections)
            self.assertEqual(len(written), times, (eans, store, sections))
            self.assertEqual(kept["cafe"].get("secoes"), {"sol": ["cafes"]} if store else None)

    def test_the_whole_name(self):
        """A marca e o tamanho entram só quando o nome ainda não os diz."""
        for p, name in (({"product_name": "Café Sol 500 g", "brands": "Sol,Outra", "quantity": "500 g"}, "Café Sol 500 g"), ({"product_name_pt": "Café", "brands": "Sol", "quantity": "500 g"}, "Café Sol 500 g"),
                        ({"product_name": "Café"}, "Café"), ({"brands": "Sol"}, "Sol")):
            self.swap(self.B, "_open_facts_read", lambda ean, fields, p=p: p)
            self.assertEqual(self.B._open_facts(EAN)[0], name)

    def inventory(self, *answers):
        self.asked, left = [], list(answers)
        self.swap(self.B.inventory, "_integration_of", lambda app: {"chave": "x", "url": "http://a.example", "ip_url": "http://b.example"})
        self.swap(self.B.inventory, "_NO_PROXY", mock.Mock(open=lambda req, timeout: self.asked.append(1) or io.BytesIO(json.dumps(left.pop(0)).encode())))
        return self.B._ean_inventaria(EAN)

    def test_what_the_inventory_knows(self):
        good = {"ok": True, "nome": "Café Sol"}
        self.assertEqual(self.inventory(["torto"], good), {"nome": "Café Sol", "fonte": "InventarIA"})
        self.assertEqual((self.inventory({"ok": False}, good), len(self.asked)), (None, 1), "ele disse que não conhece: não pergunta pelo outro endereço")

    def test_who_answers_first(self):
        """A loja que a casa já usa antes das outras, e o item que já é desse código."""
        row = {"ean": EAN, "nome": "Café Sol", "preco": 10, "link": "x"}
        asked = []
        self.swap(self.B.stores_direct, "all_direct", lambda: {"lua": {"nome": "Lua"}, "sol": {"nome": "Sol", "da_casa": True}})
        self.swap(self.B.stores_direct, "search_vtex", lambda k, *a: asked.append(k) or [row])
        self.swap(self.B, "matched", lambda: {"cafe do beto": {"eans": [EAN]}, "cha": {"eans": ["1"]}, "pao": {}})
        got = self.B.product_by_ean(EAN, {"lista": ["estragado", {"produto": "Chá"}]})
        self.assertEqual((got["fonte"], asked, got["na_lista"]), ("Sol", ["sol"], ["cafe do beto"]))
        self.assertEqual(self.B.product_by_ean(EAN, {"lista": [{"produto": "Café da Ana", "ean": EAN}]})["na_lista"], ["Café da Ana"])
        self.swap(self.B, "matched", lambda: {"cha": {"eans": ["1"]}})
        self.assertEqual(self.B.product_by_ean(EAN, {})["na_lista"], [])


class Medicine(Base):
    def setUp(self):
        self.swap(self.G.restock, "restock_enabled", lambda cfg, src: True)

    def test_after_a_failure(self):
        """Seis horas sem insistir."""
        now = 100_000.0
        self.swap(self.G.time, "time", lambda: now)
        self.swap(self.G, "cmed_fetch", lambda: None)
        for hours, began in ((.5, False), (5.9, False), (6.1, True)):
            self.swap(self.G, "CMED", {**self.G.CMED, "rodando": False, "falhou": now - hours * 3600})
            self.assertEqual(bool(self.G.cmed_start({})), began)

    def test_why_the_table_was_not_read(self):
        self.swap(self.G.web, "_data_opener", mock.Mock(open=lambda req, timeout: io.BytesIO(b"planilha")))
        for said, log in (("aviso\nValueError: sem a coluna\n", "ValueError: sem a coluna"), ("", "sem resposta")):
            self.swap(self.G.subprocess, "run", lambda *a, said=said, **k: subprocess.CompletedProcess(a, 1, "", said))
            with self.assertRaisesRegex(self.S.SearchError, "^Não consegui ler a tabela"):
                self.G._cmed_download("https://anvisa.example/x.xlsx", "20260601")
            self.assertEqual(self.log[-1], "a tabela da Anvisa: " + log)

    def test_the_generic_that_is_worth_it(self):
        """Mais barato que o item, de verdade; o achado sem preço, sem nome ou sem loja não conta."""
        base, x = mock.Mock(is_generic=lambda name, target: "generico" in name), {"busca": "dipirona", "alvo": 1}
        row = lambda price, name="dipirona generico", store="Sol": {"preco": price, "nome": name, "loja": store}  # noqa: E731
        for ceiling, rows, price in ((10, [row(9.5), row(None), row(5, None), row(4, store=None)], 9.5), (10, [row(10)], None), (10, [row(11)], None), (0, [row(11)], 11), (10, [row(8, "dipirona marca"), row(9)], 9)):
            got = self.G._cheapest_generic(base, x, "Dipirona", ceiling, rows, [], {}, lambda store, price: price)
            self.assertEqual(got and got["preco"], price, (ceiling, rows))

    def above(self, price):
        """O preço máximo da Anvisa é R$ 20."""
        x = {"generico": False, "genericos": 0, "maximo": 20.0, "nome_diz": True, "receita": "", "quantos": "", "lab": "Sol", "busca": "dipirona", "alvo": 1}
        self.swap(self.G, "_cmed_base", lambda: mock.Mock(version="20260601", tax_rates=[], query=lambda *a: x))
        self.swap(self.G, "home_state_code", lambda cfg: "")
        self.swap(self.G, "_medicine_prices", lambda cfg, of: {"dipirona": {"farm-sol": (price, "Sol")}})
        return self.G.generics([("Dipirona", "", "")], {}, {})["itens"]["Dipirona"]["acima_nomes"]

    def test_above_the_maximum(self):
        self.assertEqual([self.above(p) for p in (19.5, 20.0, 20.5)], [[], [], ["Sol"]])

    def test_only_the_same_medicine(self):
        """O código de barras do item da lista vai na pergunta, e o de uma ração não pergunta nada."""
        asked = []
        self.S.write_config({"lista": [{"produto": "Vermífugo", "setor": "petshops"}, {"produto": "Dipirona", "ean": EAN}]})
        base = mock.Mock(query=lambda name, ean: asked.append((name, ean)) or {"alvo": 1}, is_generic=lambda name, target: "generico" in name)
        self.swap(self.G, "_cmed_base", lambda: base)
        rows = {"linhas": [{"nome": "dipirona generico"}, {"nome": "dipirona marca"}]}
        self.assertEqual(self.G.generics_only(rows, "dipirona")["linhas"], rows["linhas"][:1])
        self.assertEqual(self.G.generics_only(rows, "Vermífugo")["linhas"], [])
        self.assertEqual(asked, [("dipirona", EAN)])


if __name__ == "__main__":
    unittest.main()
