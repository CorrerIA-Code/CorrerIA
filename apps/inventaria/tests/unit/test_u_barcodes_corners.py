"""O código de barras no limite: os 150 dias da base local, os 2000 códigos, a espera curta da SI5, a marca e a foto do produto e o NCM. Produtos
inventados; nada de internet."""
import importlib
import io
import os
import tempfile
import unittest
import urllib.error
from unittest import mock

importlib.import_module("_boot")
from integrations import barcodes
from shared import safe_files

CODE, OTHER = "7891000100103", "7891000053508"
NOW = 1_793_800_000
DAYS = 150 * 24 * 3600
COFFEE = {"nome": "Café Lua 500 g", "marca": "Lua"}


class Base(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = os.path.join(folder.name, "ean.json")
        p = mock.patch.object(barcodes.time, "time", lambda: float(NOW))
        p.start()
        self.addCleanup(p.stop)

    def saved(self, **reg):
        barcodes._write_cache(self.file, {CODE: reg})


class Cache(Base):
    def test_a_hundred_and_fifty_days(self):
        """O achado vale 150 dias; no dia 150 justo, pergunta de novo, nos três caminhos."""
        asked = []
        ask = lambda code, **k: asked.append(code) or {"nome": "Novo"}  # noqa: E731
        with mock.patch.object(barcodes, "query_ean", lambda code, *a, **k: ask(code)):
            for age, name in ((DAYS - 1, COFFEE["nome"]), (DAYS, "Novo")):
                self.saved(em=NOW - age, info=COFFEE)
                self.assertEqual(barcodes.fetch_ean_cached(CODE, self.file)["nome"], name)
                self.saved(em=NOW - age, info=COFFEE)
                item = {"ean": CODE}
                barcodes.enrich_by_ean([item], self.file)
                self.assertEqual(item["nome"], name)
                self.saved(em=NOW - age, info=COFFEE)
                self.assertEqual(barcodes.apply_ean_cache([{"ean": CODE}], self.file), int(age < DAYS))
        self.assertEqual(asked, [CODE, CODE])

    def test_the_one_not_found_is_not_asked_again(self):
        """O que ninguém conhecia ontem à noite não é perguntado de novo hoje; com a SI5 ligada depois, é."""
        asked = []
        with mock.patch.object(barcodes, "query_ean", lambda code, *a, **k: asked.append(code)):
            self.saved(em=NOW - 3600, info=None)
            barcodes.enrich_by_ean([{"ean": CODE}], self.file)
            self.assertEqual(asked, [])
            barcodes.enrich_by_ean([{"ean": CODE}], self.file, si5_fn=lambda c: None)
        self.assertEqual(asked, [CODE])

    def test_two_thousand_codes(self):
        """A base local guarda os 2000 mais novos; o mais velho sai."""
        for n in (2000, 2001):
            barcodes._write_cache(self.file, {str(k): {"em": NOW + k, "info": None} for k in range(n)})
            kept = safe_files.read_dict(self.file)
            self.assertEqual((len(kept), "0" in kept), (2000, n == 2000))


class Product(unittest.TestCase):
    def query(self, **prod):
        with mock.patch.object(barcodes.FACTS, "read", lambda *a, **k: {"product_name": "Café Lua", **prod}):
            return barcodes.query_ean(CODE)

    def test_what_the_open_bases_say(self):
        """A primeira marca, o tamanho e a foto da frente; sem ela, a outra foto."""
        front, other = "https://images.openfoodfacts.org/f.jpg", "https://images.openfoodfacts.org/o.jpg"
        out = self.query(brands="Lua, Sol", quantity=" 500  g ", image_front_url=front, image_url=other)
        self.assertEqual((out["marca"], out["quantidade"], out["imagem_url"]), ("Lua", "500 g", front))
        out = self.query(image_url=other)
        self.assertEqual((out["marca"], out["quantidade"], out["imagem_url"]), ("", "", other))

    def test_the_ncm(self):
        """O NCM do produto entra, mas não passa por cima do que já está lá."""
        empty, filled = {}, {"ncm": "09012100"}
        for it in (empty, filled):
            barcodes._photo_and_ncm(it, {"ncm": "3401.11.90"})
        self.assertEqual((empty["ncm"], filled["ncm"]), ("34011190", "09012100"))
        nothing = {}
        barcodes._photo_and_ncm(nothing, {})
        self.assertEqual(nothing, {})

    def test_a_short_wait_is_not_the_end_of_the_day(self):
        """A SI5 que pede para esperar até 10 minutos só está com pressa; mais que isso, acabou a cota do dia."""
        over = []
        for wait in ("600", "601", ""):
            error = urllib.error.HTTPError("https://si5.exemplo", 429, "muitos", {"Retry-After": wait}, io.BytesIO())
            with self.assertRaises(barcodes.SI5Error):
                barcodes.query_si5(CODE, "chave", open_=mock.Mock(side_effect=error), base_url="https://si5.exemplo", quota=lambda *a, w=wait: over.append((w, a[1:])))
        self.assertEqual(over, [("601", (0, True)), ("", (0, True))])


if __name__ == "__main__":
    unittest.main()
