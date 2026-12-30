"""As lojas da internet e as assinaturas com frete grátis, que vêm de tabela (stores/store_list.py): o que confere a tabela, a loja nova que entra sem atualizar o módulo e a
que saiu. Loja nova inventada."""
import copy
import unittest

from fake_tables import bundled
from support import Scenario

MOON = {"id": "lojadalua", "nome": "Loja da Lua", "site": "https://www.lojadalua.com.br", "busca": "https://www.lojadalua.com.br/busca?q={q}"}


class StoreList(Scenario):
    def setUp(self):
        super().setUp()
        self.data = bundled("stores")["data"]
        self.addCleanup(self.S.store_list.use_table, bundled("stores")["data"])

    def test_a_new_store_and_one_that_left(self):
        S = self.S
        self.assertIsNone(S.mkt_id("Loja da Lua"))
        self.data["lojas"] = [s for s in self.data["lojas"] if s["id"] != "rappi"] + [MOON]
        self.data["clubes"] = [{"id": "clubedalua", "nome": "Clube da Lua", "loja": "lojadalua"}]
        S.store_list.use_table(self.data)
        self.assertEqual((S.mkt_id("Loja da Lua Oficial"), S.mkt_id("Rappi"), S.MKT_SITES["lojadalua"], S.SUBSCRIPTIONS), ("lojadalua", None, MOON["site"], {"clubedalua": "Clube da Lua"}))
        self.assertTrue(S.is_marketplace("Loja da Lua"))
        self.assertTrue(S.store_rating.e_de_outro("lojadalua.com.br"), "o link dela não é o site de uma loja do bairro")
        self.assertEqual(S.online_mkts({"online": {"marketplaces": ["lojadalua", "rappi"]}}), ["Loja da Lua", "rappi"])

    def test_a_wrong_table_does_not_enter(self):
        check = self.S.store_list.check_table
        check(self.data)
        amazon = next(i for i, s in enumerate(self.data["lojas"]) if s["id"] == "amazon")
        for change in (lambda d: d.pop("clubes"), lambda d: d["lojas"].append(dict(MOON, id="amazon")), lambda d: d["lojas"].pop(amazon), lambda d: d["lojas"].append(dict(MOON, site="http://www.lojadalua.com.br")),
                       lambda d: d["lojas"].append(dict(MOON, busca="https://www.lojadalua.com.br/")), lambda d: d["lojas"].append(dict(MOON, busca="javascript:alert('{q}')")), lambda d: d["lojas"].append(dict(MOON, busca="https://{q}/")),
                       lambda d: d["lojas"].append(dict(MOON, busca=None)), lambda d: d["lojas"].append(dict(MOON, id="Loja da Lua")), lambda d: d["lojas"].append(dict(MOON, nome="")), lambda d: d["lojas"].append(dict(MOON, apelidos=["Lua!"])),
                       lambda d: d["lojas"].append(dict(MOON, no_meio=1)), lambda d: d["lojas"].append("Loja da Lua"), lambda d: d["clubes"].append({"id": "x1", "nome": "Clube X", "loja": "lojadalua"}), lambda d: d["clubes"].append(dict(d["clubes"][0]))):
            data = copy.deepcopy(self.data)
            change(data)
            with self.subTest(data=str(data)[-170:]), self.assertRaises(ValueError):
                check(data)
        for data in (None, [], {}):
            with self.assertRaises(ValueError):
                check(data)

    def test_what_is_not_a_store_comes_from_the_table(self):
        S = self.S
        self.assertIsNone(S.store_list.SOCIAL_NETWORKS.get("rede.exemplo"))
        self.data["de_fora"] += [{"site": "rede.exemplo", "tipo": "rede", "nome": "a Rede Exemplo"}, {"site": "guia.exemplo", "tipo": "guia"}]
        self.data["atacados"].append("lualotes")
        self.data["postos"].append("lunagas")
        self.data["laboratorios"]["lua generico"] = "lunafarma"
        S.store_list.use_table(self.data)
        self.assertEqual(S.social_network("https://www.rede.exemplo/loja"), "a Rede Exemplo")
        self.assertIn("guia.exemplo", S.store_list.GUIDES)
        self.assertIn("lualotes", S.store_list.WHOLESALERS)
        self.assertIn("lunagas", S.store_list.STATION_BRANDS)
        self.assertEqual(S.cmed.LAB_NAMES["lua generico"], "lunafarma")

    def test_the_table_of_before_and_a_bad_one(self):
        S = self.S
        old = {k: v for k, v in self.data.items() if k not in ("de_fora", "atacados", "postos", "laboratorios")}
        S.store_list.check_table(old)
        S.store_list.use_table(old)
        self.assertTrue(S.store_list.SOCIAL_NETWORKS and S.store_list.WHOLESALERS and S.store_list.STATION_BRANDS, "a tabela de antes não apaga o que já se sabia")
        for change in (lambda d: d["de_fora"].append({"site": "https://x.com", "tipo": "rede", "nome": "o X"}), lambda d: d["de_fora"].append({"site": "x.exemplo", "tipo": "outro"}), lambda d: d["de_fora"].append({"site": "x.exemplo", "tipo": "rede"}),
                       lambda d: d["de_fora"].append({"site": "x.exemplo", "tipo": "guia", "nome": "o X"}), lambda d: d["atacados"].append("Dois Nomes"), lambda d: d.update(postos="shell"), lambda d: d["laboratorios"].update(x=3)):
            data = copy.deepcopy(self.data)
            change(data)
            with self.subTest(data=str(data)[-120:]), self.assertRaises(ValueError):
                S.store_list.check_table(data)


if __name__ == "__main__":
    unittest.main()
