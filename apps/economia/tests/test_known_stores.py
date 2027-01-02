"""A loja é uma só, mesmo com o nome escrito de outro jeito, e a casa só pergunta o preço às que ela ainda quer. Casa inventada."""
import unittest
from unittest import mock

from support import Scenario, category

SEARCHED = {"mercados": [("merc-supermercado-mar", "Supermercado Mar", 1.0)]}


def house(**kinds):
    return {"versao": 2, "categorias": [category(c, rows) for c, rows in kinds.items()], "lista": []}


class TheSameStore(Scenario):
    def normal(self, *names, cat="mercados", **cfg):
        """O que uma resposta com um preço de cada loja vira: [(id, nome)]."""
        cfg = self.config(**{"lista": [{"produto": "Café Lume 500 g"}], **cfg})
        raw = {"lojas": [{"rede": n, "endereco": "Rua das Flores, 10", "distancia_km": 1} for n in names], "lista": [{"item": 1, "precos": [{"rede": n, "preco": 10 + i} for i, n in enumerate(names)]}]}
        found, partial = self.S.normalize(cat, raw, cfg)
        self.assertEqual(set(partial["Café Lume 500 g"]["precos"]), {r["id"] for r in found["redes"]})
        return [(r["id"], r["nome"]) for r in found["redes"]]

    def test_the_name_written_another_way_is_the_same_store(self):
        self.offers(house(**SEARCHED))
        for name in ("Mar Supermercados", "Supermercado Mar - Centro", "MERCADO MAR", "Supermercado Mar"):
            self.assertEqual([r[0] for r in self.normal(name)], ["merc-supermercado-mar"], name)

    def test_what_the_house_set_stays_with_it_without_any_search(self):
        """Depois de a casa mudar não há busca nenhuma guardada: quem diz qual é a loja é o que a casa configurou."""
        for cfg in ({"lojas": {"ignorar": ["merc-supermercado-mar"]}}, {"descontos": {"merc-supermercado-mar": {"pct": 5}}}, {"clubes": ["merc-supermercado-mar"]},
                    {"cupons_meus": [{"id": "meu-1", "rede": "merc-supermercado-mar", "beneficio": "10%"}]}):
            self.assertEqual(self.normal("Mar Supermercados", **cfg), [("merc-supermercado-mar", "Mar Supermercados")], cfg)

    def test_the_one_turned_off_stays_off_after_the_answer(self):
        self.offers(house(**SEARCHED))
        cfg = self.config(lista=[{"produto": "Café Lume 500 g"}], lojas={"ignorar": ["merc-supermercado-mar"]}, descontos={"merc-supermercado-mar": {"pct": 5}})
        raw = {"lista": [{"item": 1, "precos": [{"rede": "Mar Supermercados", "preco": 10}]}], "lojas": [{"rede": "Mar Supermercados", "distancia_km": 1}]}
        self.S.blend_result([self.S.normalize("mercados", raw, cfg)], cfg)
        info, tracks = self.S.followed_networks(cfg, self.S.read_json(self.S.OFFERS))
        self.assertEqual((list(info), tracks("merc-supermercado-mar")), (["merc-supermercado-mar"], False))

    def test_two_stores_are_still_two(self):
        self.offers(house(mercados=[("merc-mercado-sol", "Mercado Sol", 1.0), ("merc-mar", "Mar", 1.0)]))
        self.assertEqual([r[0] for r in self.normal("Mercado Sol", "Mercado Sol Atacado", "Mar Azul")], ["merc-mercado-sol", "merc-mercado-sol-atacado", "merc-mar-azul"])
        self.assertEqual([r[0] for r in self.normal("iFood · Mercado Sol", "Amazon", "Mercado Livre", cat="mercados")][1:], ["merc-amazon", "merc-mercado-livre"])

    def test_the_name_of_the_city_is_not_another_store(self):
        self.S._store_cep("01001000", {"cep": "01001-000", "cidade": "Exemplópolis", "uf": "SP"})
        self.offers(house(**SEARCHED))
        self.assertEqual([r[0] for r in self.normal("Supermercado Mar Exemplópolis", "Supermercado Mar Azul")], ["merc-supermercado-mar", "merc-supermercado-mar-azul"])

    def test_the_equal_name_comes_first(self):
        self.offers(house(mercados=[("merc-mar", "Mar", 1.0), ("merc-supermercado-mar", "Supermercado Mar", 1.0)]))
        self.assertEqual([r[0] for r in self.normal("Supermercado Mar", lojas={"ignorar": ["merc-mar"]})], ["merc-supermercado-mar"])

    def test_the_map_and_the_region_bring_the_known_one(self):
        cfg = self.config(lojas={"ignorar": ["merc-supermercado-mar", "onli-sol-supermercados"]})
        cats = []
        self.S.apply_map(cats, {"mercados": [{"nome": "Mar Supermercados", "distancia_km": 1.0, "fonte": "Google"}]}, cfg)
        self.assertEqual([r["id"] for r in cats[0]["redes"]], ["merc-supermercado-mar"])
        with mock.patch.object(self.S.region, "stored_region", lambda cfg: [{"nome": "Supermercado Sol", "distancia_km": 9.0}]):
            self.S.apply_region(cats, cfg)
        self.assertEqual([r["id"] for r in cats[1]["redes"]], ["onli-sol-supermercados"])

    def test_the_direct_store_needs_the_whole_word(self):
        self.S.VTEX_FOUND.update(mar={"nome": "Mar", "site": "https://mar.exemplo", "categoria": "mercados"})
        self.assertEqual([self.S.direct_name(n) for n in ("Mar Supermercados", "Marina Supermercados")], ["Mar", "Marina Supermercados"])

    def test_the_site_by_hand_is_of_the_equal_name(self):
        cfg = {"lojas": {"adicionar": [{"nome": "Mercado Sol Atacado", "site": "https://atacado.exemplo"}, {"nome": "Mercado Sol, Rua A", "site": "https://sol.exemplo"}]}}
        self.assertEqual([self.S.site_by_hand(cfg, n) for n in ("Mercado Sol", "Mercado Sol Atacado", "Mercado Lua")], ["https://sol.exemplo", "https://atacado.exemplo", None])

    def test_a_coupon_of_a_store_no_search_brought(self):
        cfg = {"cupons_meus": [{"id": "meu-1", "rede": "merc-supermercado-mar", "beneficio": "10%"}]}
        self.assertEqual(self.S._live_offers(cfg, {})[1][0]["_loja"], "Supermercado Mar")


class StillWanted(Scenario):
    """A desligada não é lida, buscada nem perguntada, por nenhum caminho."""
    def setUp(self):
        super().setUp()
        self.S.write_secrets({"serpapi": {"key": "chave-de-teste", "amazon": False, "ml": False}})
        self.offers(house(mercados=[("merc-mercado-sol", "Mercado Sol", 1.0, {"social": "https://www.instagram.com/mercadosol/"}), ("merc-mercado-lua", "Mercado Lua", 1.5)]))

    def cfg(self, off=("merc-mercado-sol",), **more):
        return self.config(**{"categorias": ["mercados", "online"], "online": {"marketplaces": [], "mercados_entrega": False}, "lista": [{"produto": "Café Lume 500 g"}],
                              "lojas": {"ignorar": list(off), "adicionar": [{"categoria": "mercados", "nome": "Mercado Sol", "site": "https://www.instagram.com/mercadosol/"}]}, **more})

    def test_the_instagram_and_the_flyers(self):
        cfg = self.cfg()
        self.assertEqual((self.S.instagram_stores(cfg, ["mercados"]), [l["nome"] for l in self.S.flyer_stores(cfg, ["mercados"])]), ([], ["Mercado Lua"]))
        self.assertEqual([l["handle"] for l in self.S.instagram_stores(self.cfg(off=()), ["mercados"])], ["mercadosol"])

    def test_google_shopping_asks_nothing_with_no_store_left(self):
        with mock.patch.object(self.S.serpapi, "serpapi_shopping_products", return_value=[]) as asks:
            self.S.search_serpapi_shopping(self.cfg(off=("merc-mercado-sol", "merc-mercado-lua")), ["mercados", "online"])
            self.assertEqual(asks.call_count, 0)
            self.S.search_serpapi_shopping(self.cfg(), ["mercados", "online"])
            self.assertEqual(asks.call_count, 1)

    def test_the_sites(self):
        S = self.S
        S.write_json(S.SITE_STORES, {"https://sol.exemplo": {"nome": "Mercado Sol", "busca": "/b?q={}", "paginas": True}, "https://lua.exemplo": {"nome": "Mercado Lua", "busca": "/b?q={}", "paginas": True}})
        S.write_json(S.PROBE_FILE, {"mercados": {n: {"como": "ofertas_site", "url": f"https://{n[8:]}.exemplo", "nome": n.title()} for n in ("mercado sol", "mercado lua")}})
        cfg, asked = self.cfg(), []
        with mock.patch.object(S.offers_page, "site_search", lambda o, *a: asked.append(o) or []), mock.patch.object(S.catalog, "download_catalog", lambda o, m: asked.append(o) or {}), \
                mock.patch.object(S.offers_page, "site_offers", lambda u, *a: asked.append(u) or ([], [])), mock.patch.object(S.time, "sleep", lambda s: None):
            S.search_sites(cfg)
            S.search_catalogs(cfg)
            S.search_offer_pages(cfg, ["mercados"], {})
        self.assertEqual(asked, ["https://lua.exemplo"] * 3)
        every = {n: {"nome": n, "site": f"https://{n}.exemplo"} for n in ("Mercado Sol", "Mercado Lua")}
        with mock.patch.object(S, "direct_region", lambda k, cep: ("r1", "")):
            self.assertEqual([x[1]["nome"] for x in S._zip_direct(cfg, ["mercados"], every)], ["Mercado Lua"])

    def test_the_ai_is_told_by_name_and_it_is_still_of_the_neighborhood(self):
        cfg = self.cfg()
        asked = self.S.instructions_for("mercados", cfg)
        self.assertIn("Lojas para ignorar: Mercado Sol.", asked)
        self.assertIn("Lojas indicadas pelo morador: nenhuma.", asked)
        self.assertEqual(self.S.store_category("Mercado Sol", self.S.nearby_stores_cat(cfg)), "mercados", "desligada, não volta como mercado que entrega")


if __name__ == "__main__":
    unittest.main()
