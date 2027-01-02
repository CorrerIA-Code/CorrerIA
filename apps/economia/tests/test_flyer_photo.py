"""O encarte mandado por foto: o que já venceu, e a loja que a casa já conhece em outro tipo. Lojas inventadas."""
import importlib
import unittest

from support import OneServer, category

TODAY = "2026-06-20"


class Photo(OneServer):
    def setUp(self):
        self.R = importlib.import_module("ai.reading")
        self.swap(self.R.dates, today_br=lambda: TODAY)
        self.S.write_config({"lista": [{"produto": "Café"}]})
        self.S.write_json(self.S.OFFERS, {"categorias": [category("farmacias", [("farm-drogaria-sol", "Drogaria Sol", 1.0)]), category("mercados", [("merc-mercado-lua", "Mercado Lua", 1.0)])]})

    def read(self, store, until=None):
        self.swap(self.R.requests, call_ai_task=lambda *a, **k: {"validade": until, "ofertas": [{"produto": "Café Lume 500 g", "preco": 9.9}], "lista": [{"item": 1, "produto": "Café", "precos": [{"preco": 9.9}]}]})
        job = self.R.assistant_files._new_reading()
        self.R.read_flyer_photos(job, [(b"x", "image/png")], store)
        return self.S.READINGS[job]

    def test_one_that_expired(self):
        """A janela dizia «Li 1 oferta» e «1 item ganhou preço», e nada aparecia."""
        before = self.S.read_json(self.S.OFFERS)
        got = self.read({"nome": "Mercado Lua", "site": None, "categoria": "mercados"}, "2026-06-10")
        self.assertEqual((got["status"], got["erro"]), ("erro", "Esse encarte venceu em 10/06/2026: nenhum preço dele entrou."))
        self.assertEqual(self.S.read_json(self.S.OFFERS), before)
        for until in (TODAY, None):
            self.assertEqual(self.read({"nome": "Mercado Lua", "site": None, "categoria": "mercados"}, until)["status"], "pronto", until)

    def test_the_kind_of_the_store(self):
        """Com a aba Mercados aberta, a farmácia que a casa já tem virava também um mercado."""
        kind = self.R.kind_of_store
        self.assertEqual((kind("drogaria sol", "mercados"), kind("Mercado Lua", "farmacias"), kind("Empório Mar", "mercados")), ("farmacias", "mercados", "mercados"))
        twice = {"categorias": [category("farmacias", [("farm-drogaria-sol", "Drogaria Sol", 1.0)]), category("mercados", [("merc-drogaria-sol", "Drogaria Sol", None)])]}
        self.S.write_json(self.S.OFFERS, twice)
        self.assertEqual(kind("Drogaria Sol", "mercados"), "farmacias", "a repetida que o erro deixou não ganha da que tem lugar")
        twice["categorias"][1]["lojas"][0]["distancia_km"] = 2.0
        self.S.write_json(self.S.OFFERS, twice)
        self.assertEqual(kind("Drogaria Sol", "mercados"), "mercados", "com as duas no mapa, vale a aba")
        self.S.write_json(self.S.OFFERS, {})
        self.S.write_config({"lojas": {"adicionar": [{"nome": "Drogaria Mar, Centro", "categoria": "farmacias"}]}})
        self.assertEqual(kind("Drogaria Mar", "mercados"), "farmacias")


if __name__ == "__main__":
    unittest.main()
