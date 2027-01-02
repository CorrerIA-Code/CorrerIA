"""A planilha que sai e volta, a Reposição e as lojas que a casa acompanha, nos cantos. Casa inventada (Ana, Beto)."""
import importlib
import io
import json
import re
import unittest
import zipfile
from unittest import mock

from support import category, clean, server


class Export(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.X, cls.K = importlib.import_module("data.export"), importlib.import_module("services.restock")

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)

    def cells(self, data):
        """{«A1»: (o tipo, o estilo, o que está escrito)} da primeira aba."""
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            xml = z.read("xl/worksheets/sheet1.xml").decode()
        found = re.findall(r'<c r="([A-Z]+\d+)"([^>]*)>(.*?)</c>', xml)
        return {ref: ("texto" if "inlineStr" in attrs else "número", "".join(re.findall(r's="(\d)"', attrs)), re.sub(r"<[^>]+>", "", body)) for ref, attrs, body in found}

    def test_out_and_back(self):
        """O que o Exportar escreve, o Importar lê: o nome de três letras, a quantidade e as datas."""
        self.S.write_config({"lista": [{"produto": "Sal"}, {"produto": "Café & chá", "qtd": 2, "compras": ["2026-06-01", "2026-06-10"]}]})
        back = self.X.read_sheet_file(self.X.export_data("xlsx")[0])
        self.assertEqual(back, {"lista": [{"produto": "Sal", "compras": []}, {"produto": "Café & chá", "compras": ["2026-06-01", "2026-06-10"], "qtd": 2}]})

    def test_the_cells(self):
        """O cabeçalho em negrito, o dinheiro como número e a coluna vazia de fora; depois da Z vem a AA."""
        row = ["Café", 10.5, None, "", "5"] + ["x"] * 22
        got = self.cells(self.X.xlsx([["Produto", "Preço"], row], [10] * 27, {1}))
        self.assertEqual((got["A1"], got["A2"], got["B2"], got["E2"]), (("texto", "1", "Produto"), ("texto", "", "Café"), ("número", "2", "10.5"), ("texto", "", "5")))
        self.assertEqual([ref for ref in got if ref.endswith("2")][-2:], ["Z2", "AA2"])
        self.assertFalse({"C2", "D2"} & set(got))

    def sheet(self, strings, *cells):
        """Uma planilha gravada pelo Excel: o texto fica numa lista à parte, e a célula diz o número dele."""
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w") as z:
            z.writestr("xl/sharedStrings.xml", "".join(f"<si><t>{s}</t></si>" for s in strings))
            z.writestr("xl/worksheets/sheet1.xml", "".join(f'<row r="{i}">{c}</row>' for i, c in enumerate(cells, 1)))
        return out.getvalue()

    def test_saved_again_by_excel(self):
        cell = '<c r="A{}" t="s">{}</c>'.format
        data = self.sheet(["Produto", "Café"], cell(1, "<v>0</v>"), cell(2, "<v>1</v>"), cell(3, ""), cell(4, "<v>2</v>"))
        self.assertEqual(self.X.read_sheet_file(data), {"lista": [{"produto": "Café", "compras": []}]})

    def test_the_lists_only_when_there_are_some(self):
        for on in (True, False):
            self.S.write_config({"lista": [{"produto": "Café", "setor": "mercados", **({"listas": ["s"]} if on else {})}], "listas": [{"id": "s", "nome": "Semanal", "padrao": True}] if on else []})
            got = json.loads(self.X.export_data("json")[0])
            self.assertEqual(("listas" in got, "listas" in got["lista"][0], got["lista"][0]["setor"]), (on, on, "mercados"))

    def followed(self, cfg, *stores):
        _, is_tracking = self.X.followed_networks({"categorias": ["online"], "raio_km": 2, **cfg}, {"categorias": [category("online", stores)]})
        return [rid for rid, *_ in stores if is_tracking(rid)]

    def test_a_grocery_that_delivers(self):
        """O mercado da região vale até a distância de entrega; o que não entrega no CEP sai, menos o que a pessoa confirmou."""
        near, far, refuses = ("onli-a", "Mercado A", 10, {"regional": True}), ("onli-b", "Mercado B", 31, {"regional": True}), ("onli-c", "Mercado C", 5, {"regional": True, "entrega": {"atende": False}})
        self.swap(self.X.region, "delivery_km", lambda cfg: 30)
        asked = []
        self.swap(self.X.region, "delivery_confirmed", lambda cfg, name: asked.append(name) or self.yes)
        for self.yes, kept in ((False, ["onli-a"]), (True, ["onli-a", "onli-c"])):
            self.assertEqual(self.followed({}, near, far, refuses), kept)
        self.assertEqual(asked, ["Mercado C"] * 2)
        self.swap(self.X.region, "delivery_km", lambda cfg: None)
        self.assertEqual(self.followed({}, ("onli-a", "Mercado A", 2, {"regional": True}), near), [])
        self.assertEqual(self.followed({"online": {"mercados_entrega": False}}, ("onli-a", "Mercado A", 1, {"regional": True}), ("onli-l", "Loja Web", 1)), ["onli-l"])

    def test_only_what_they_hate(self):
        """O aviso do odiado só quando não sobrou nenhum preço."""
        of = {"categorias": [category("mercados", [("merc-sol", "Sol", 1)])], "lista": [{"produto": "Café", "so_odiado": "Rex", "precos": {"merc-sol": 10}}, {"produto": "Chá", "so_odiado": "Rex", "precos": {}}, {"produto": "Pão", "precos": {}}]}
        items, _ = self.X.list_data({"categorias": ["mercados"], "lista": [{"produto": n} for n in ("Café", "Chá", "Pão")]}, of)
        self.assertEqual([i.get("so_odiado") for i in items], [None, "Rex", None])

    def test_every_how_long(self):
        rows = [{"nome": "Café", "cada": n, "unidade": "dia", "desde": "2026-06-01"} for n in (365, 366, 0, "torto")]
        self.assertEqual([r["cada"] for r in self.K.restock_items({"reposicao": rows})], [365, 30, 30, 30])

    def test_read_again_after_a_minute(self):
        now, asked = [1000.0], []
        self.swap(self.K, "_STORED_CONS", {"itens": None, "t": 0.0, "aviso": ""})
        self.swap(self.K.time, "monotonic", lambda: now[0])
        self.swap(self.K.inventory, "consumiveis_inventaria", lambda: asked.append(1) or {"itens": [], "aviso": ""})
        for later, times in ((0, 1), (59, 1), (62, 2)):
            now[0] = 1000.0 + later
            self.K._stored_consumables()
            self.assertEqual(len(asked), times)


if __name__ == "__main__":
    unittest.main()
