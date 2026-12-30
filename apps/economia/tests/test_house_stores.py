"""As lojas com preço direto: nenhuma vem escrita no módulo. A primeira busca testa as do mapa, e a casa que usava as duas redes de fábrica não perde nada. Lojas inventadas."""
import pathlib
import re
import unittest

from support import APP, CEP, Cenario, HOUSE_STORES, categoria, prod, servidor

SITE = "https://www.solaris.exemplo"


class HouseStores(Cenario):
    """Sem as duas lojas que o support põe na casa dos outros testes."""

    def setUp(self):
        super().setUp()
        keep = self.S.house_stores.keep_used
        self.S.house_stores.keep_used = lambda: {o: m for o, m in keep().items() if o not in HOUSE_STORES}
        self.S.VTEX_ACHADAS.clear()

    def last_search(self, via="site", link=SITE + "/leite/p", cat="mercados"):
        self.ofertas({"categorias": [categoria(cat, [("merc-solaris", "Solaris", None)])],
                      "lista": [{"produto": "Leite", "precos": {"merc-solaris": {"preco": 4.9}}, "links": {"merc-solaris": link}, "vistos": {"merc-solaris": {"em": "2026-12-28", "via": via}}}]})

    def test_a_new_house_starts_with_none(self):
        S = self.S
        cfg = self.config()
        self.assertEqual((S.todas_diretas(), S.busca_direta(dict(cfg, lista=[{"produto": "Leite"}]))), ({}, []))
        self.assertEqual(self.lojas.pedidos_de("/regions"), [], "não pergunta a loja nenhuma")

    def test_the_first_search_uses_the_ones_on_the_map(self):
        S, b = self.S, self.lojas.base
        self.lojas.vtex.add("solaris")
        self.lojas.regioes["solaris"] = "solaris01"
        self.lojas.catalogo["solaris"] = [prod("Leite Integral Tirol 1L", 4.99, "Laticínios/Leites")]
        S.gravar_json(S.LOJAS_MAPA, {"lojas": {"mercados": [{"nome": "SOLARIS", "site": b + "/solaris/", "distancia_km": 1.0}, {"nome": "Venda da Ana", "distancia_km": 0.4}, "x"], "outros": []}})
        cfg = self.config(lista=[{"produto": "Leite integral"}])
        self.assertEqual(S.candidatos_site(cfg), {b + "/solaris": ("Solaris", "mercados")})
        S.atualiza_diretas(cfg)
        [(cat, parcial)] = S.busca_direta(cfg)
        self.assertEqual((cat["id"], [r["nome"] for r in cat["redes"]]), ("mercados", ["Solaris"]), "perto da casa, já na primeira busca")

    def test_the_store_in_use_goes_on(self):
        S = self.S
        self.last_search()
        S._read["memo"] = False
        self.assertEqual(S.todas_diretas(), {"solaris": {"nome": "Solaris", "site": SITE, "categoria": "mercados", "da_casa": True}}, "a mesma chave de antes: o que se aprendeu da loja continua")
        kept = S.ler_json(S.LOJAS_SITE)
        self.assertLess(kept[SITE]["em"], S.agora(), "a próxima busca testa o site de novo")
        S.candidatos_site = lambda cfg: {SITE: ("Solaris", "mercados")}
        S.testa_site = lambda o, cep: {"vtex": False, "permite": False, "sem_resposta": True, "erro": "não respondeu", "em": S.agora()}
        S.atualiza_diretas(self.config())
        self.assertIn("solaris", S.VTEX_ACHADAS, "um dia fora do ar não tira a loja")
        S.gravar_json(S.LOJAS_SITE, {SITE: dict(kept[SITE])})
        S.candidatos_site = lambda cfg: {SITE: ("Solaris Supermercados", "mercados")}
        S.testa_site = lambda o, cep: {"vtex": True, "permite": True, "em": S.agora()}
        S.atualiza_diretas(self.config())
        self.assertEqual(list(S.VTEX_ACHADAS), ["solaris"], "o nome do mapa não troca o de antes, que é o do histórico")
        S.gravar_json(S.LOJAS_SITE, {SITE: dict(kept[SITE])})
        S.testa_site = lambda o, cep: {"vtex": True, "permite": False, "em": S.agora()}
        S.atualiza_diretas(self.config())
        self.assertNotIn("solaris", S.VTEX_ACHADAS, "o site disse que não deixa: sai")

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
        S.gravar_json(S.LOJAS_SITE, {SITE: {"nome": "Solaris", "vtex": False, "permite": False, "paginas": True, "em": "2099-01-01T00:00:00+00:00"}})
        self.last_search()
        self.assertFalse(S.house_stores.keep_used()[SITE]["vtex"], "o que o teste do site já disse vale mais")


class NoChainInTheCode(unittest.TestCase):
    def test_no_name_of_a_chain(self):
        """As redes conhecidas moram na tabela das lojas (tables/stores.json)."""
        S, _, _ = servidor()
        names = "|".join(re.escape(k) for k in S.CHAINS if k not in ("atacadao", "fort", "sesi"))
        for path in pathlib.Path(APP).rglob("*.py"):
            if "shared" not in path.parts:
                found = re.findall(rf"(?<![a-z])(?:{names})(?![a-z])", re.sub(r"\"\"\".*?\"\"\"|#[^\n]*", "", S.norm(path.read_text(encoding="utf-8")), flags=re.S))
                self.assertEqual(found, [], path.name)

    def test_the_table_of_the_chains(self):
        S, _, _ = servidor()
        data = S.TABLES.data("stores")
        S.store_list.check_table(data)
        for bad in ({"nome": "Rede", "site": "http://rede.exemplo.com"}, {"nome": "", "site": "https://rede.exemplo.com"}, {"site": "https://rede.exemplo.com"}, {"nome": "Rede", "site": "https://rede.exemplo.com", "com_filial": 1},
                    {"nome": "Rede", "site": "https://rede.exemplo.com", "apelidos": "rede"}, {"nome": "Rede", "site": "https://rede.exemplo.com", "apelidos": ["Réde"]}, {"nome": "Drogasil", "site": "https://outra.exemplo.com"}, "x"):
            with self.subTest(bad), self.assertRaises(ValueError):
                S.store_list.check_table({**data, "redes": [*data["redes"], bad]})
        old = {k: v for k, v in data.items() if k != "redes"}
        S.store_list.check_table(old)
        S.store_list.use_table(old)
        self.assertEqual(S.site_da_rede("Droga Raia Centro"), "https://www.drogaraia.com.br", "uma tabela de antes usa as que vieram com o módulo")
        S.store_list.use_table({**data, "redes": [{"nome": "Mercado Solaris", "site": SITE}]})
        self.assertEqual((S.site_da_rede("Supermercado Solaris"), S.site_da_rede("Droga Raia")), (SITE, None))


if __name__ == "__main__":
    unittest.main()
