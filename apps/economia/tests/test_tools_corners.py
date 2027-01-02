"""As ferramentas que a IA usa no EconomIA, nos cantos: o que ela lê de preço, de loja, de cupom e de desconto, e o que muda quando pede. Lojas e preços
inventados, hoje 20/06/2026."""
import importlib
import json
import unittest
from unittest import mock

from support import CEP, clean, server

TODAY = "2026-06-20"


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, folder, cls.log = server()
        cls.addClassCleanup(clean, folder)
        cls.P, cls.L = importlib.import_module("assistant.price_tools"), importlib.import_module("assistant.store_tools")

    def setUp(self):
        self.swap(self.P.dates, "today_br", lambda: TODAY)

    def swap(self, thing, name, new):
        p = mock.patch.object(thing, name, new)
        p.start()
        self.addCleanup(p.stop)

    def stores(self, *followed, inactive=(), **more):
        """As lojas da última busca: {id: nome}; as de fora de `followed` estão inativas."""
        row = lambda name: {"nome": name, "tipo": "Mercado", "cat": "mercados", "dist": 1, "loja": True, "regional": False, **more}  # noqa: E731
        info = {"merc-" + n.lower().replace(" ", "-"): row(n) for n in [*followed, *inactive]}
        out = {"merc-" + n.lower().replace(" ", "-") for n in inactive}
        self.swap(self.L.export, "followed_networks", lambda cfg, of: (info, lambda r: r in info and r not in out))

    def refuses(self, error, tool, **a):
        with self.assertRaisesRegex(ValueError, error):
            tool(a, a.pop("cfg", {}), {})


class Offers(Base):
    def setUp(self):
        super().setUp()
        self.stores("Mercado Sol", "Mercado Lua")
        rows = [("Café Sol 500 g", 10, 12, "merc-mercado-sol"), ("Arroz Mar 5 kg", 20, 20, "merc-mercado-lua"), ("Mar", 5, None, "merc-mercado-lua")]
        self.of = {"categorias": [{"id": "mercados", "ofertas": [{"produto": n, "preco_oferta": p, "preco_normal": was, "rede": r} for n, p, was, r in rows]}]}

    def read(self, **a):
        return self.P._tool_offers(a, {}, self.of)

    def test_of_one_store(self):
        text = self.read(loja="sol")
        self.assertIn("(1 de 1,", text)
        self.assertIn("Café Sol", text)

    def test_everything_of_a_brand(self):
        """A oferta que só diz a marca também é dela."""
        vocabulary = importlib.import_module("matching.vocabulary")
        self.swap(vocabulary, "vocab", lambda: {"marcas": {"mar"}, "nomes": [], "formas": {}})
        self.assertIn("(2 de 2,", self.read(busca="Mar"))

    def test_nothing_and_why(self):
        for a, said in (({"loja": "davi"}, "Nenhuma oferta com esse filtro nas lojas acompanhadas."), ({"categoria": "petshops"}, "Nenhuma oferta com esse filtro nas lojas acompanhadas.")):
            self.assertEqual(self.read(**a), said)
        self.of = {}
        self.assertEqual(self.read(), "Nenhuma oferta nas lojas acompanhadas.")

    def test_the_board_of_offers(self):
        rows = [{"produto": "Café", "loja": "Sol", "preco": 10, "preco_normal": n, "valido_ate": None} for n in (10,)] + [{"produto": "Arroz", "loja": "Sol", "preco": 10, "preco_normal": 12, "valido_ate": TODAY}]
        self.swap(self.P.offers, "list_offers", lambda cfg, of: (rows, None))
        self.assertEqual(json.loads(self.P._tool_promotions({}, {}, {})), {"itens": [{"produto": "Café", "loja": "Sol", "preco": 10}, {"produto": "Arroz", "loja": "Sol", "preco": 10, "preco_normal": 12, "ate": TODAY}]})


class Brands(Base):
    def lines(self, count, most, row="1234", first=1):
        self.swap(self.P, "MAX_BRANDS_TEXT", most)
        self.swap(self.P, "_brand_row", lambda i, l: row)
        self.swap(self.P.brands, "item_brands", lambda prod, cfg: {"estado": "", "linhas": list(range(count))})
        self.swap(self.P.brands, "fresh_brands", lambda prod: True)
        return self.P._tool_brands({"produto": "Café", "a_partir_de": first}, {}, {}).split("\n")[1:]

    def test_as_many_as_fit(self):
        """Cada linha de 4 letras ocupa 5: em 20 cabem quatro."""
        self.assertEqual(self.lines(4, 20), ["1234"] * 4)
        self.assertEqual(self.lines(6, 20), ["1234"] * 4 + ["E mais 2: para ver, chame de novo com a_partir_de 5."])
        self.assertEqual(self.lines(6, 20, first=4), ["1234"] * 3)
        self.assertEqual(self.lines(2, 3), ["1234", "E mais 1: para ver, chame de novo com a_partir_de 2."], "a primeira vai sempre")


class History(Base):
    def key(self, said, *names, in_list=()):
        return self.P._history_key({self.P.text.norm(n): {"nome": n} for n in names}, said, {"lista": [{"produto": n} for n in in_list]})

    def test_which_item_it_is(self):
        self.assertEqual(self.key("Café", "Café", "Café Sol"), "cafe", "o igual vale antes dos que têm a palavra")
        with self.assertRaisesRegex(self.S.ToolError, "Pergunte qual"):  # o moído e o «Cafe» servem os dois: a IA pergunta
            self.key("Café Sol", "Café moído Sol", "Cafe")
        with self.assertRaisesRegex(self.S.ToolError, "pergunte se é ele"):  # as mesmas palavras em outra ordem podem ser outro produto
            self.key("Sol café", "Café Sol", "Arroz")
        self.assertEqual(self.key("arros", "Arroz", "Café"), "arroz")
        self.assertEqual(self.key("café", "Café Sol", "Café Lua", in_list=["Café Lua"]), "cafe lua")
        self.assertIsNone(self.key("de", "Café"))

    def read(self, days, product="Café", paid=()):
        days = [("2026-06-%02d" % (i + 1), v) for i, v in enumerate(days)]
        self.S.write_json(self.P.price_history.DAY_PRICES, {"cafe": {"nome": "Café", "dias": {d: [v, "Sol"] for d, v in days}}})
        self.swap(self.P.spending, "paid_for", lambda name: list(paid))
        return self.P._tool_price_history({"produto": product}, {"lista": [{"produto": "Café"}]}, {})

    def test_how_many_days(self):
        few = "São poucos dias para dizer se é promoção de verdade."
        self.assertIn("1 dia com preço guardado", self.read([10]))
        self.assertIn(few, self.read([10] * 6))
        self.assertNotIn(few, self.read([10] * 7))
        text = self.read([10, 12], paid=[["2026-06-02", 9], ["2026-06-03", 8, "Lua"]])
        self.assertIn("2 dias com preço guardado", text)
        self.assertIn("Você pagou: R$ 9,00 em 02/06/2026; R$ 8,00 em 03/06/2026 (Lua).", text)

    def test_the_whole_list(self):
        """Dois dias já bastam; na média não é abaixo dela, e a ordem é a do quanto caiu."""
        self.assertTrue(self.read([12, 8], None).startswith("1 item da lista com histórico de preços; 1 abaixo da média na última busca, de 02/06/2026:\n- Café: R$ 8,00 (Sol), 20% abaixo da média"))
        self.assertIn("; 0 abaixo da média na última busca", self.read([10, 10], None))
        self.assertTrue(self.read([10], None).startswith("Nenhum item da lista tem 2 dias"))
        prices = {"cafe": [100, 80], "arroz": [2, 1]}  # o café caiu 11% da média (90), e o arroz, 33% (1,50)
        self.S.write_json(self.P.price_history.DAY_PRICES, {k: {"nome": k, "dias": {"2026-06-01": [a, ""], "2026-06-02": [b, ""]}} for k, (a, b) in prices.items()})
        rows = self.P._tool_price_history({}, {"lista": [{"produto": "Café"}, {"produto": "Arroz"}]}, {}).split("\n")
        self.assertEqual([r.split(":")[0] for r in rows[1:]], ["- arroz", "- cafe"])


class Asking(Base):
    def test_up_to_the_most_at_a_time(self):
        most = self.P.focused.MAX_FOCUSED
        names = [f"Item {chr(97 + i)}" for i in range(most + 1)]
        self.swap(self.P.config, "raw_config", lambda: {"cep": CEP, "lista": [{"produto": n} for n in names]})
        self.swap(self.P.queue, "request_search", lambda kind, items=None: {n: {"estado": "buscando"} for n in items})
        self.assertNotIn("Ficaram de fora", self.P.fetch_correria_now({"itens": names[:most]}))
        self.assertIn(f"Ficaram de fora 1, porque são até {most} por vez: {names[-1]}.", self.P.fetch_correria_now({"itens": names}))

    def test_which_years(self):
        for year, ok in ((2000, True), (2100, True), (1999, False), (2101, False)):
            if ok:
                self.assertTrue(json.loads(self.P._tool_indices({"ano": year}, {}, {})))
            else:
                self.refuses("ano: use 4 números", self.P._tool_indices, ano=year)

    def test_what_goes_in_the_cart(self):
        self.swap(self.P.cart, "store_cart", lambda store: True)
        self.swap(self.P.cart, "simulate_cart", lambda cfg, store, items: items)
        cfg = {"lista": [{"produto": "Café", "qtd": 2}]}
        self.assertEqual(json.loads(self.P._tool_cart({"loja": "Sol", "produtos": ["Café", " ", 5]}, cfg, {})), [{"produto": "Café", "quantidade": 2}])

    def test_a_name_of_two_letters(self):
        self.swap(self.P.options, "is_ai_enabled", lambda cfg: True)
        self.swap(self.P.reviews, "stored_rating", lambda prod, current: {"produto": prod})
        self.assertEqual(json.loads(self.P._tool_rate({"produto": "Pó"}, {}, {})), {"produto": "Pó"})
        self.refuses("Mande o produto", self.P._tool_rate, produto="P")
        company = {"nome": "OI", "site": None, "link": "https://x.example", "reputacao": "Ótimo", "nota": 8.5, "resolve": 90, "reclamacoes": 1}
        self.swap(self.L.store_rating, "reclame_aqui", lambda *a: {"empresa": company})
        self.swap(self.L.common, "_store_link", lambda *a: None)
        self.assertEqual(self.L._tool_complaints({"loja": "Oi"}, {}, {}), "OI no Reclame Aqui: Ótimo, nota 8,5 de 10, resolve 90% das reclamações, 1 reclamação. https://x.example")
        company["reclamacoes"] = 0
        self.assertNotIn("resolve", self.L._tool_complaints({"loja": "Oi"}, {}, {}))
        self.refuses("Mande o nome da loja", self.L._tool_complaints, loja="O")
        self.swap(self.L.site_age, "store_since", lambda name, link: {"desde": "2026-05-01", "site": "oi.example", "novo": True})
        self.assertIn("oi.example existe desde 01/05/2026: tem menos de 6 meses", self.L._tool_site({"loja": "Oi"}, {}, {}))
        self.refuses("Mande o nome da loja", self.L._tool_site, loja="O")

    def test_ethanol_or_gasoline(self):
        fuels = [{"produto": p, "nome": p, "media": m, "n": 1, "data": TODAY, "postos": []} for p, m in (("gasolina", 6.0), ("etanol", 4.2))]
        tools = importlib.import_module("assistant.fuel_tools")
        self.swap(tools.fuel, "fuel_state", lambda **k: {"cidade": "Exemplópolis", "produtos": fuels, "buscando": False, "erro": "", "velho": "", "raio_km": 0})
        self.assertIn("o etanol custa 70% da gasolina", tools._tool_fuel({}, {}, {}).lower())


class Following(Base):
    def test_the_others_stay_as_they_were(self):
        cfg = {"lojas": {"ignorar": ["a", "b"], "manter": ["c", "a"]}}
        self.L._apply_store(cfg, "a", True, keep=True)
        self.assertEqual(cfg["lojas"], {"ignorar": ["b"], "manter": ["c", "a"]})
        self.L._apply_store(cfg, "a", False)
        self.assertEqual(cfg["lojas"], {"ignorar": ["b", "a"], "manter": ["c"]})

    def test_no_online_store_only_matters_with_the_online_on(self):
        self.stores("Mercado Sol")
        nowhere = importlib.import_module("ai.search_prompts").NO_ONLINE_STORE
        for cats, yes in ((["mercados"], False), (["mercados", "online"], True), (None, True)):
            self.assertEqual(nowhere in self.L._tool_stores({}, {"categorias": cats, "online": {"marketplaces": []}}, {}), yes, cats)

    def test_two_with_the_name(self):
        self.stores("Mercado Sol", "Empório Sol")
        self.refuses(r"^Mais de uma loja com esse nome: Empório Sol, Mercado Sol\.$", self.L._tool_change_store, loja="sol", acompanhar=False)

    def test_the_trip(self):
        """O desconto só das lojas acompanhadas, e a melhor ordem a partir de duas."""
        self.stores("Mercado Sol", "Mercado Lua", inactive=["Mercado Mar"])
        info = self.L.export.followed_networks({}, {})[0]
        order = [(r, {"itens": 1, "total": 10}) for r in ("merc-mercado-sol", "merc-mercado-lua")]
        self.swap(self.L.offers, "totals_by_store", lambda cfg, of, only_missing: (order, 1, {"lojas": [], "linhas": [], "fora": [], "sem_preco": [], "total": 0}, info))
        self.swap(self.L.export, "list_data", lambda cfg, of: ([], None))
        self.swap(self.L.google_routes, "store_routes", lambda cfg, of: {r: {"km": 2, "min": 5} for r, _ in order})
        self.swap(self.L.google_routes, "tem_rotas", lambda: True)
        self.swap(self.L.google_routes, "itinerary_route", lambda cfg, of, top: {"ordem": top, "km": 4, "min": 12})
        cfg = {"lista": [{"produto": "Café"}], "descontos": {"merc-mercado-sol": {"pct": 5}, "merc-mercado-mar": {"pct": 10}}}
        text = self.L._tool_itinerary({}, cfg, {})
        self.assertIn("com o desconto fixo de Mercado Sol 5%)", text)
        self.assertIn("Para passar nas 2 de menor total, a melhor ordem: Mercado Sol › Mercado Lua, 4 km", text)
        order.pop()
        self.assertNotIn("a melhor ordem", self.L._tool_itinerary({}, cfg, {}))


class Coupons(Base):
    def setUp(self):
        super().setUp()
        self.stores("Mercado Sol", "Mercado Lua", inactive=["Mercado Mar"])

    def test_the_ones_that_do_not_fit(self):
        most = self.L.MAX_COUPONS
        cfg = {"cupons_meus": [{"rede": "merc-mercado-sol", "beneficio": f"R$ {i} de desconto"} for i in range(most)]}
        self.assertNotIn("E mais", self.L._tool_coupons({}, cfg, {}))
        cfg["cupons_meus"].append({"rede": "merc-mercado-sol", "beneficio": "Frete grátis"})
        self.assertTrue(self.L._tool_coupons({}, cfg, {}).endswith("\nE mais 1, na tela Ofertas do EconomIA."))

    def test_what_is_kept(self):
        cfg = {}
        said, _ = self.L._tool_store_coupon({"loja": "sol", "beneficio": "R$ 10", "condicao": "acima de R$ 100", "produto": "Café", "valido_ate": "2026-06-30"}, cfg, {})
        self.assertEqual(said, "Cupom guardado: Mercado Sol, R$ 10, até 30/06/2026. Entra na conta quando a compra na loja passa de R$ 100,00.")
        kept, = cfg["cupons_meus"]
        self.assertEqual({k: v for k, v in kept.items() if k != "id"}, {"rede": "merc-mercado-sol", "beneficio": "R$ 10", "codigo": None, "condicao": "acima de R$ 100", "valido_ate": "2026-06-30", "produto": "Café", "criado": TODAY})
        self.refuses(r"^Loja não encontrada: Davi\. As lojas acompanhadas: Mercado Lua, Mercado Sol\.$", self.L._tool_store_coupon, loja="Davi", beneficio="x")

    def test_throwing_one_away(self):
        """Só ele sai: os outros, e o que estiver estragado, ficam como estavam."""
        sol, lua, gone = {"id": "1", "rede": "merc-mercado-sol", "beneficio": "R$ 10"}, {"id": "2", "rede": "merc-mercado-lua", "beneficio": "R$ 10"}, {"id": "3", "rede": "merc-saiu", "codigo": "VALE"}
        cfg = {"cupons_meus": [sol, "estragado", lua, gone]}
        with self.assertRaisesRegex(ValueError, r"^Mais de um cupom: R\$ 10; R\$ 10\. Diga"):
            self.L._tool_delete_coupon({"cupom": "R$ 10"}, cfg, {})
        said, redo = self.L._tool_delete_coupon({"cupom": "R$ 10", "loja": "sol"}, cfg, {})
        self.assertEqual((said, redo), ("Cupom apagado: R$ 10.", {"tipo": "refaz", "nome": "apagar_cupom", "args": {"cupom": "1"}, "produto": "R$ 10"}))
        self.assertEqual(cfg["cupons_meus"], ["estragado", lua, gone])
        self.L._tool_delete_coupon({"cupom": "vale", "loja": "merc-saiu"}, cfg, {})
        self.assertEqual(cfg["cupons_meus"], ["estragado", lua])
        cfg = {"cupons_meus": [dict(gone), dict(gone, id="4", beneficio="Frete grátis")]}
        with self.assertRaisesRegex(ValueError, "^Mais de um cupom: ; Frete grátis"):
            self.L._tool_delete_coupon({"cupom": "VALE"}, cfg, {})

    def test_the_fixed_discount(self):
        for pct, ok in ((.5, True), (50, True), (.4, False), (50.5, False)):
            cfg = {}
            if ok:
                self.assertIn("Mercado Sol", self.L._tool_discount({"_rede": "merc-mercado-sol", "_nome": "Mercado Sol", "pct": pct}, cfg, {})[0])
                self.assertEqual(cfg["descontos"], {"merc-mercado-sol": {"pct": pct}})
            else:
                self.refuses("^pct: o desconto em %, de 0,5 a 50", self.L._tool_discount, loja="Mercado Sol", pct=pct)


if __name__ == "__main__":
    unittest.main()
