"""As lojas com preço direto: nenhuma vem escrita no módulo. A primeira busca testa as do mapa, e a casa que usava as duas redes de fábrica não perde nada. Lojas inventadas."""
import pathlib
import re
import unittest

from support import APP, CEP, Scenario, HOUSE_STORES, category, prod, server

SITE = "https://www.solaris.exemplo"


class HouseStores(Scenario):
    """Sem as duas lojas que o support põe na casa dos outros testes."""

    def setUp(self):
        super().setUp()
        keep = self.S.house_stores.keep_used
        self.S.house_stores.keep_used = lambda: {o: m for o, m in keep().items() if o not in HOUSE_STORES}
        self.S.VTEX_FOUND.clear()

    def last_search(self, via="site", link=SITE + "/leite/p", cat="mercados"):
        self.offers({"categorias": [category(cat, [("merc-solaris", "Solaris", None)])],
                      "lista": [{"produto": "Leite", "precos": {"merc-solaris": {"preco": 4.9}}, "links": {"merc-solaris": link}, "vistos": {"merc-solaris": {"em": "2026-12-28", "via": via}}}]})

    def test_a_new_house_starts_with_none(self):
        S = self.S
        cfg = self.config()
        self.assertEqual((S.all_direct(), S.direct_search(dict(cfg, lista=[{"produto": "Leite"}]))), ({}, []))
        self.assertEqual(self.stores.requests_of("/regions"), [], "não pergunta a loja nenhuma")

    def test_the_first_search_uses_the_ones_on_the_map(self):
        S, b = self.S, self.stores.base
        self.stores.vtex.add("solaris")
        self.stores.regions["solaris"] = "solaris01"
        self.stores.catalog["solaris"] = [prod("Leite Integral Tirol 1L", 4.99, "Laticínios/Leites")]
        S.write_json(S.MAP_STORES, {"lojas": {"mercados": [{"nome": "SOLARIS", "site": b + "/solaris/", "distancia_km": 1.0}, {"nome": "Venda da Ana", "distancia_km": 0.4}, "x"], "outros": []}})
        cfg = self.config(lista=[{"produto": "Leite integral"}])
        self.assertEqual(S.site_candidates(cfg), {b + "/solaris": ("Solaris", "mercados")})
        S.refreshes_direct(cfg)
        [(cat, partial)] = S.direct_search(cfg)
        self.assertEqual((cat["id"], [r["nome"] for r in cat["redes"]]), ("mercados", ["Solaris"]), "perto da casa, já na primeira busca")

    def test_the_store_in_use_goes_on(self):
        S = self.S
        self.last_search()
        S._read["memo"] = False
        self.assertEqual(S.all_direct(), {"solaris": {"nome": "Solaris", "site": SITE, "categoria": "mercados", "da_casa": True}}, "a mesma chave de antes: o que se aprendeu da loja continua")
        kept = S.read_json(S.SITE_STORES)
        self.assertLess(kept[SITE]["em"], S.now(), "a próxima busca testa o site de novo")
        S.site_candidates = lambda cfg: {SITE: ("Solaris", "mercados")}
        S.testa_site = lambda o, cep: {"vtex": False, "permite": False, "sem_resposta": True, "erro": "não respondeu", "em": S.now()}
        S.refreshes_direct(self.config())
        self.assertIn("solaris", S.VTEX_FOUND, "um dia fora do ar não tira a loja")
        S.write_json(S.SITE_STORES, {SITE: dict(kept[SITE])})
        S.site_candidates = lambda cfg: {SITE: ("Solaris Supermercados", "mercados")}
        S.testa_site = lambda o, cep: {"vtex": True, "permite": True, "em": S.now()}
        S.refreshes_direct(self.config())
        self.assertEqual(list(S.VTEX_FOUND), ["solaris"], "o nome do mapa não troca o de antes, que é o do histórico")
        S.write_json(S.SITE_STORES, {SITE: dict(kept[SITE])})
        S.testa_site = lambda o, cep: {"vtex": True, "permite": False, "em": S.now()}
        S.refreshes_direct(self.config())
        self.assertNotIn("solaris", S.VTEX_FOUND, "o site disse que não deixa: sai")

    def test_what_is_not_the_site_of_the_store_stays_out(self):
        S = self.S
        for change in ({"via": "web"}, {"via": "api"}, {"via": "encarte"}, {"link": "javascript:alert(1)"}, {"link": None}):
            with self.subTest(change):
                self.last_search(**change)
                self.assertEqual(S.house_stores.keep_used(), {})
        self.last_search(cat="online")
        self.assertNotIn("da_casa", S.house_stores.keep_used()[SITE], "uma loja online continua dependendo de entregar no CEP")

    def test_nothing_is_added_twice(self):
        S = self.S
        S.write_json(S.SITE_STORES, {SITE: {"nome": "Solaris", "vtex": False, "permite": False, "paginas": True, "em": "2099-01-01T00:00:00+00:00"}})
        self.last_search()
        self.assertFalse(S.house_stores.keep_used()[SITE]["vtex"], "o que o teste do site já disse vale mais")


class NoChainInTheCode(unittest.TestCase):
    def test_no_name_of_a_chain(self):
        """As redes conhecidas moram na tabela das lojas (tables/stores.json)."""
        S, _, _ = server()
        names = "|".join(re.escape(k) for k in S.CHAINS if k not in ("atacadao", "fort", "sesi"))
        for path in pathlib.Path(APP).rglob("*.py"):
            if "shared" not in path.parts:
                found = re.findall(rf"(?<![a-z])(?:{names})(?![a-z])", S.norm(re.sub(r"\"\"\".*?\"\"\"|#[^\n]*", "", path.read_text(encoding="utf-8"), flags=re.S)))
                self.assertEqual(found, [], path.name)

    def test_the_table_of_the_chains(self):
        S, _, _ = server()
        data = S.TABLES.data("stores")
        S.store_list.check_table(data)
        for bad in ({"nome": "Rede", "site": "http://rede.exemplo.com"}, {"nome": "", "site": "https://rede.exemplo.com"}, {"site": "https://rede.exemplo.com"}, {"nome": "Rede", "site": "https://rede.exemplo.com", "com_filial": 1}, {"nome": "Rede", "site": "https://rede.exemplo.com", "tipo": "padaria"},
                    {"nome": "Rede", "site": "https://rede.exemplo.com", "apelidos": "rede"}, {"nome": "Rede", "site": "https://rede.exemplo.com", "apelidos": ["Réde"]}, {"nome": "Drogasil", "site": "https://outra.exemplo.com"}, "x"):
            with self.subTest(bad), self.assertRaises(ValueError):
                S.store_list.check_table({**data, "redes": [*data["redes"], bad]})
        old = {k: v for k, v in data.items() if k != "redes"}
        S.store_list.check_table(old)
        S.store_list.use_table(old)
        self.assertEqual(S.network_site("Droga Raia Centro"), "https://www.drogaraia.com.br", "uma tabela de antes usa as que vieram com o módulo")
        self.assertEqual([S.store_list.chain_kind(n) for n in ("Raia Centro", "Panvel", "Cobasi", "Mercado do Zé")], ["farmacias", "farmacias", "petshops", None])
        S.store_list.use_table({**data, "redes": [{"nome": "Mercado Solaris", "site": SITE}]})
        self.assertEqual((S.network_site("Supermercado Solaris"), S.network_site("Droga Raia")), (SITE, None))


if __name__ == "__main__":
    unittest.main()
