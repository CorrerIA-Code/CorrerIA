"""O histórico de preços nos cantos: qual preço de hoje fica, desde quando há gráfico, e até quando dura o que há em casa. Lojas e preços inventados,
hoje 20/06/2026."""
import importlib
import unittest
from unittest import mock

from support import clean, server, strip

TODAY = "2026-06-20"


def at(store, price, **more):
    return dict(loja=store, preco=price, **more)


class PriceHistory(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.H = importlib.import_module("services.price_history")

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)

    def note(self, had, cheapest, prices):
        """O de hoje do café, depois de anotar o que a busca achou."""
        strip(self.S, self.H.DAY_PRICES)
        self.S.write_json(self.H.DAY_PRICES, {"cafe": {"nome": "Café", "dias": {TODAY: had}}})
        self.H._note_prices([{"produto": "Café", "mais_barato": cheapest, "precos": prices}], TODAY)
        return self.S.read_json(self.H.DAY_PRICES, {})["cafe"]["dias"][TODAY]

    def test_the_lowest_of_the_day_stays(self):
        sol, lua = at("Sol", 11), at("Lua", 10)
        for had, cheapest, prices, kept in (
                ([12, "Sol"], lua, [lua, sol], [10, "Lua", 10.5]),  # baixou: entra o novo, com a média das duas
                ([10, "Mar"], lua, [lua, sol], [10, "Mar"]),  # o mesmo preço: a loja que já estava
                ([9, "Sol"], lua, [lua, sol], [9, "Sol"]),  # a do menor preço subiu, e o de hoje continua
                ([9], lua, None, [9]),
                ([], lua, None, [10, "Lua"])):
            self.assertEqual(self.note(had, cheapest, prices), kept)

    def test_what_should_never_have_been_there(self):
        """O site que se soube novo, e o parecido quando há o produto certo, saem mesmo sendo os mais baratos."""
        lua, new, like = at("Lua", 10), at("Nova", 5, site_novo=True), at("Sol", 4, parecido=True)
        for had, cheapest, prices, kept in (
                ([5, "Nova"], lua, [lua, new], [10, "Lua", 7.5]),
                ([4, "Sol"], lua, [lua, like], [10, "Lua"]),
                ([3, "Sol"], like, [like], [3, "Sol"]),
                ([3, "Sol"], None, [at("Mar", 5, parecido=True)], [3, "Sol"])):
            self.assertEqual(self.note(had, cheapest, prices), kept)

    def test_only_what_was_seen_today(self):
        """O preço da loja que não respondeu hoje não conta, e sem passar as ofertas vale a última busca gravada."""
        self.S.write_json(self.S.OFFERS, {"marca": "gravada"})
        given, noted = [], []

        class Book:
            cfg = {"lista": [{"produto": "Café"}]}

            def ranked(self, *_, **__):
                return [at("Mar", 7, visto="2026-06-18"), at("Lua", 10)]
        self.swap(self.H.cheapest, "house_prices", lambda cfg, of: given.append(of.get("marca")) or Book())
        self.swap(self.H, "_note_prices", lambda items, today: noted.append((items, today)))
        self.H.note_prices({}, None, TODAY)
        self.assertEqual(given, ["gravada"])
        self.assertEqual(noted, [([{"produto": "Café", "mais_barato": at("Lua", 10), "precos": [at("Lua", 10)]}], TODAY)])

    def test_two_days_already_make_a_chart(self):
        strip(self.S, self.H.DAY_PRICES)
        self.S.write_json(self.H.DAY_PRICES, {"cafe": {"dias": {"2026-06-19": [11, "Sol"], TODAY: [10, "Lua"]}}, "sal": {"dias": {TODAY: [3, "Sol"]}}})
        self.assertEqual(self.H.screen_prices({"lista": ["Café", "Sal"]}), {"cafe": [["2026-06-19", 11, "Sol"], [TODAY, 10, "Lua"]]})

    def test_until_when_it_lasts(self):
        """Conta da última compra que já aconteceu, a de hoje também; a de um dia que não chegou, não."""
        self.swap(self.H.dates, "today_br", lambda: TODAY)
        self.swap(self.H.purchases, "_restock_from_name", lambda *a: {"nome": "Café", "cada": 10, "unidade": "dia"})
        for bought, until in ((["2026-06-01", "2026-06-05", "2026-07-15", "torto"], "2026-06-15"), (["2026-06-01", TODAY], "2026-06-30"), ([], None)):
            self.assertEqual(self.H._has_until({}, {"produto": "Café", "compras": bought}, []), until)

    def test_against_the_average(self):
        for price, words in ((20, "100% acima da média"), (5, "50% abaixo da média"), (10, "na média")):
            self.assertEqual(self.H._contra_media(price, 10), words)


if __name__ == "__main__":
    unittest.main()
