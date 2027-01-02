"""A busca direta no site das lojas, nos cantos: quem vende, o peso da bandeja, o site que não respondeu e de quanto em quanto tempo se testa. Lojas
inventadas."""
import importlib
import unittest
from datetime import datetime, timezone
from unittest import mock

from support import CEP, clean, server


def item(price=10, left=5, was=None, **more):
    return {"ean": "", "sellers": [{"sellerId": "1", "commertialOffer": {"Price": price, "AvailableQuantity": left, **({"ListPrice": was} if was else {})}}], **more}


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.D = importlib.import_module("stores.direct")

    def setUp(self):
        self.D.VTEX_FOUND.clear()
        self.D.VTEX_FOUND.update({"sol": {"nome": "Sol", "site": "https://www.sol.example", "categoria": "mercados"}})
        self.D._read["memo"] = True
        self.D._regions.clear()
        self.D._sellers.clear()
        self.log.clear()

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)


class Direct(Base):
    def search(self, *products):
        self.swap(self.D.web, "http_json", lambda url: {"products": [{"productName": n, **p} for n, p in products]})
        return self.D.search_vtex("sol", "x", None)

    def test_the_weight_of_the_tray(self):
        """A loja dá o preço do quilo: a bandeja de 2 kg é duas vezes ele, e quando é 1 vale o tamanho que o nome diz."""
        two, loose, named, plain = self.search(("Sobrecoxa", {"items": [item(15, was=20, measurementUnit="kg", unitMultiplier=2)]}), ("Banana", {"items": [item(6, measurementUnit="kg", unitMultiplier=1)]}),
                                               ("Picanha 500 g", {"items": [item(40, measurementUnit="kg", unitMultiplier=1)]}), ("Vassoura", {"items": [item(12)]}))
        self.assertEqual([(x["preco"], x["de"], x["tam"]) for x in (two, loose, named, plain)], [(30, 40, (2, "kg")), (6, None, (1, "kg")), (40, None, (.5, "kg")), (12, None, None)])

    def test_what_is_kept_of_the_product(self):
        img = "https://www.sol.example/cafe.jpg"
        cafe, low, same = self.search(("Café Torrado", {"brand": "Lua", "items": [item(10, was=12, images=[{"imageUrl": img}])]}), ("Chá Mate 250 g", {"brand": "Lua", "items": [item(10, was=9)]}), ("Arroz", {"items": [item(10, was=10)]}), ("Café + Filtro", {"items": [item()]}),
                                ("", {"items": [item()]}), ("Kit Café", {"items": [item()]}))
        self.assertEqual((cafe["busca_em"], cafe["foto"], cafe["de"], cafe["curto"]), ("Café Torrado Lua", img, 12, "Café Torrado"))
        self.assertEqual((low["de"], low["curto"], same["de"]), (None, "Lua 250 g", None), "o «de» menor que o preço, ou igual, não é desconto")

    def who(self, key, name, left=1):
        return self.D.store_offer(key, {"sellers": [{"sellerId": "x9y", "sellerName": name, "commertialOffer": {"Price": 10, "AvailableQuantity": left}}]})

    def test_who_sells_it(self):
        """O nome de três letras diz que é a própria loja; o de duas está dentro de qualquer outro. A última unidade ainda vende."""
        self.assertEqual(self.who("sol", "Mercado do Sol")[1], "")
        self.assertEqual(self.who("lu", "Lurdes Doces")[1], "Lurdes Doces")
        self.assertEqual(self.who("sol", "Sol")[0]["Price"], 10)
        self.assertEqual(self.who("sol", "Sol", left=0), (None, ""))

    def test_the_short_name_with_who_sells(self):
        """Sessenta letras ao todo: o nome do produto é que encolhe."""
        seller = [{"sellerId": "x9y", "sellerName": "Doces do Beto", "commertialOffer": {"Price": 10, "AvailableQuantity": 1}}]
        long, = self.search(("Bombom " + "b" * 70, {"items": [{"sellers": seller}]}))
        self.assertEqual(long["curto"], "Bombom " + "b" * 26 + ", vendido por Doces do Beto")
        self.assertEqual(len(long["curto"]), 60)

    def test_the_region_for_six_hours(self):
        asked, now = [], [1000.0]
        self.swap(self.D.web, "http_json", lambda url: asked.append(url) or [{"id": "r1", "sellers": [{"id": "s1", "name": "Sol Centro"}]}])
        self.swap(self.D.time, "time", lambda: now[0])
        for hours, times in ((0, 1), (5.9, 1), (6, 2)):
            now[0] = 1000.0 + hours * 3600
            self.assertEqual(self.D.direct_region("sol", CEP), ("r1", "Sol Centro"))
            self.assertEqual(len(asked), times)
        self.assertEqual(asked[0], "https://www.sol.example/api/checkout/pub/regions?country=BRA&postalCode=" + CEP.replace("-", ""))

    def test_why_it_did_not_open(self):
        for error, said in ((OSError("timed out"), "demorou demais para responder"), (OSError("read timeout"), "demorou demais para responder"), (OSError("SSL: wrong version"), "teve erro de conexão segura"),
                            (OSError("certificate has expired"), "teve erro de conexão segura"), (OSError("outro"), "não respondeu")):
            with mock.patch.object(self.D.web, "page_txt", mock.Mock(side_effect=error)):
                self.assertEqual(self.D.testa_site("https://www.sol.example", CEP)["erro"], said, error)


class Testing(Base):
    """O teste do site de cada loja, uma vez por semana."""

    def refresh(self, memo, stores, most=6, **result):
        self.tested, self.memo = [], memo
        self.swap(self.D.house_stores, "keep_used", lambda: memo)
        self.swap(self.D, "site_candidates", lambda cfg: {f"https://{n.lower()}.example": (n, cat) for n, cat in stores})
        self.swap(self.D, "test_again", lambda m, o, cep, name, cat: self.tested.append(name) or m.update({o: {"nome": name, "categoria": cat, "vtex": False, "permite": True, **result}}))
        self.D.refreshes_direct({}, most)
        return self.D.VTEX_FOUND

    def test_more_on_the_first_time(self):
        stores = [(f"Loja{i:02}", "mercados") for i in range(20)]
        self.refresh({}, stores)
        self.assertEqual(len(self.tested), 15)
        self.refresh({"https://outra.example": {"nome": "Outra"}}, stores)
        self.assertEqual(len(self.tested), 6)
        self.refresh({}, stores, most=0)
        self.assertEqual(self.tested, [])

    def test_a_week_to_the_second(self):
        """O teste de sete dias redondos ainda vale; o de um segundo antes disso, não."""
        class Clock(datetime):
            @classmethod
            def now(cls, tz=None):
                return datetime(2026, 6, 20, 12, 0, 0, tzinfo=timezone.utc)
        self.swap(self.D, "datetime", Clock)
        self.refresh({f"https://{n}.example": {"nome": n, "vtex": False, "permite": True, "em": at} for n, at in (("sol", "2026-06-13T12:00:00+00:00"), ("lua", "2026-06-13T11:59:59+00:00"))}, [("Sol", "mercados"), ("Lua", "mercados")])
        self.assertEqual(self.tested, ["Lua"])

    def test_the_name_the_house_knows(self):
        """A loja que a casa já usava fica com o nome de antes; as outras, com o de agora."""
        ok = {"em": "2099-01-01T00:00:00+00:00", "vtex": True, "permite": True}
        found = self.refresh({"https://sol.example": {**ok, "nome": "Sol Antigo", "categoria": "farmacias", "da_casa": True}, "https://lua.example": {**ok, "nome": "Lua Antiga"}}, [("Sol", "mercados"), ("Lua", "petshops")])
        self.assertEqual({k: (v["nome"], v["categoria"]) for k, v in found.items()}, {"sol-antigo": ("Sol Antigo", "farmacias"), "lua": ("Lua", "petshops")})
        self.assertEqual(self.tested, [])

    def test_what_the_log_says(self):
        for result, said in (({"sem_resposta": True, "detalhe": "OSError: caiu", "erro": "não respondeu"}, "sem resposta (OSError: caiu), tento de novo amanhã"), ({"sem_resposta": True, "erro": "não respondeu"}, "sem resposta (não respondeu), tento de novo amanhã"),
                             ({"vtex": True}, "busca direta ligada"), ({"permite": False, "paginas": True}, "não deixa programas usarem a busca do site, mas deixa abrir as páginas de produto"), ({"permite": False}, "não deixa programas usarem a busca do site"), ({}, "sem busca direta")):
            self.refresh({}, [("Sol", "mercados")], **result)
            self.assertEqual(self.log[-1], "site de Sol: " + said)

    def test_only_the_pages(self):
        """A loja com a busca fechada e as páginas abertas aparece no estado das lojas; a com a busca, uma vez só."""
        self.swap(self.D, "refreshes_direct", lambda cfg, n: {"a": {"nome": "Lua", "paginas": True, "vtex": True, "permite": False}, "b": {"nome": "Mar", "paginas": True, "vtex": True, "permite": True}})
        self.swap(self.D, "direct_region", lambda k, cep: ("r1", "Sol Centro"))
        self.assertEqual(self.D.direct_stores_status({}), [{"id": "sol", "nome": "Sol", "atende": True, "loja": "Sol Centro"}, {"id": "lua", "nome": "Lua", "atende": None, "paginas": True}])


if __name__ == "__main__":
    unittest.main()
