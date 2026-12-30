"""Montar os preços de um item e juntar o que cada busca achou: tamanho de sempre, outros tamanhos, promoções,
similares, a resposta da IA normalizada, a junção das categorias e o ofertas.json gravado."""
import json
import os
import unittest

from support import HOUSE_STORES, clean, server


def cand(name, price, size=None, src=None, link=None, ean=""):
    return {"nome": name, "curto": name[:20], "preco": price, "de": src, "tam": size, "link": link or "https://loja/" + name.replace(" ", "-"), "ean": ean}


class Base(unittest.TestCase):
    def setUp(self):
        self.S, self.folder, self.log = server()
        self.S.write_json(self.S.SITE_STORES, HOUSE_STORES)  # as lojas da casa com preço direto
        self.cfg = {"cep": "01001000", "lista": [{"produto": "Leite integral"}, {"produto": "Café 500 g"}, {"produto": "Coxinha da asa"}]}

    def tearDown(self):
        clean(self.folder)


class BuildItem(Base):
    def test_tamanho_de_sempre_pelo_mais_comum(self):
        ent, ofs = self.S.build_item("Leite integral", {
            "Mercado Sol": [cand("Leite Tirol 1L", 4.89, (1, "L"), src=5.49), cand("Leite Tirol 1L cx 12", 54.0, (12, "L"))],
            "Mercado Lua": [cand("Leite Tirol 1L", 5.29, (1, "L"))]})
        self.assertEqual(ent["base"], {"quantidade": 1, "unidade": "L"})
        self.assertEqual({p["rede"]: p["preco"] for p in ent["precos"]}, {"Mercado Sol": 4.89, "Mercado Lua": 5.29})
        self.assertEqual([(t["rede"], t["quantidade"], t["preco"]) for t in ent["tamanhos"]], [("Mercado Sol", 12, 54.0)])
        self.assertEqual([(o["rede"], o["preco_normal"], o["preco_oferta"]) for o in ofs], [("Mercado Sol", 5.49, 4.89)])

    def test_tamanho_do_nome_do_item_manda(self):
        ent, _ = self.S.build_item("Café 500 g", {"Mercado Sol": [cand("Café Pilão 500g", 15.9, (0.5, "kg")), cand("Café Pilão 1kg", 29.9, (1, "kg")),
                                                              cand("Café Pilão 1kg b", 30.9, (1, "kg"))]})
        self.assertEqual(ent["base"], {"quantidade": 0.5, "unidade": "kg"})
        self.assertEqual(ent["precos"][0]["preco"], 15.9)

    def test_mais_barato_do_mesmo_tamanho_e_frete(self):
        ent, _ = self.S.build_item("Leite integral", {"Shopee": [cand("A 1L", 6, (1, "L")), cand("B 1L", 5, (1, "L"))]}, shipping="carrinho")
        self.assertEqual(ent["precos"][0]["preco"], 5)
        self.assertEqual(ent["precos"][0]["frete"], "carrinho")

    def test_similares_vao_na_entrada(self):
        ent, _ = self.S.build_item("Coxinha da asa", {"Mercado Sol": [cand("Coxinha kg", 21.9, (1, "kg"))]},
                                    similar={"Mercado Sol": [cand("Sobrecoxa kg", 12.48, (1, "kg")), cand("Sem tamanho", 3)]})
        self.assertEqual(ent["similares"], [{"rede": "Mercado Sol", "nome": "Sobrecoxa kg", "preco": 12.48, "quantidade": 1, "unidade": "kg",
                                             "fonte": "https://loja/Sobrecoxa-kg"}])

    def test_unicos_pelo_link(self):
        a, b = cand("A", 1, link="x"), cand("B", 2, link="x")
        self.assertEqual(self.S.uniques([a, b, cand("C", 3, link="y")]), [a, cand("C", 3, link="y")])


class Normalize(Base):
    def raw(self, **extra):
        b = {"_via": "site", "lojas": [{"rede": "Giassi Supermercados", "endereco": "Rua X", "distancia_km": 1.2, "fontes": ["Site"]}], "cupons": [], "ofertas": [],
             "lista": [{"produto": "Leite integral", "base": {"quantidade": 1, "unidade": "L"},
                        "precos": [{"rede": "Giassi", "preco": 4.89, "fonte": "giassi.com.br/leite"}],
                        "tamanhos": [{"rede": "Giassi", "quantidade": 12, "unidade": "L", "preco": 54, "embalagem": "Caixa 12"},
                                     {"rede": "Giassi", "quantidade": 1000, "unidade": "ml", "preco": 4.79}],
                        "similares": [{"rede": "Giassi", "nome": "Leite Semidesnatado", "preco": 4.5, "quantidade": 1, "unidade": "L"},
                                      {"rede": "Giassi", "nome": "", "preco": 1, "quantidade": 1, "unidade": "L"}]},
                       {"produto": "Item que não está na lista", "precos": [{"rede": "Giassi", "preco": 1}]}]}
        b.update(extra)
        return b

    def test_lista_em_ids_de_loja(self):
        cat, partial = self.S.normalize("mercados", self.raw(), self.cfg)
        ent = partial["Leite integral"]
        self.assertIn("merc-giassi", ent["precos"])
        self.assertEqual(ent["links"]["merc-giassi"], "https://giassi.com.br/leite")
        self.assertEqual([(t["quantidade"], t["preco"]) for t in ent["tamanhos"]], [(12, 54)], "1000 ml é o tamanho de sempre: vira preço, não tamanho")
        self.assertEqual(ent["similares"], [{"rede": "merc-giassi", "nome": "Leite Semidesnatado", "preco": 4.5, "quantidade": 1, "unidade": "L"}])
        self.assertNotIn("Item que não está na lista", partial)
        self.assertEqual(cat["id"], "mercados")
        self.assertEqual([r["nome"] for r in cat["redes"]], ["Giassi"], "nome da loja com busca direta escrito do jeito dela")

    def test_ia_fora_do_formato(self):
        S = self.S
        with self.assertRaises(S.SearchError):
            S.normalize("mercados", "texto solto", self.cfg)


class Merge(Base):
    def test_juntar_categorias_usa_a_base_com_mais_precos(self):
        S = self.S
        a = {"Leite integral": {"precos": {"merc-mercado-sol": 4.89, "merc-atacado-norte": 4.49}, "base": {"quantidade": 1, "unidade": "L"}, "tamanhos": [],
                                "links": {}, "vistos": {}, "similares": [{"rede": "merc-mercado-sol", "nome": "S", "preco": 4, "quantidade": 1, "unidade": "L"}]}}
        b = {"Leite integral": {"precos": {"onli-amazon": 50}, "base": {"quantidade": 12, "unidade": "L"}, "tamanhos": [], "links": {"onli-amazon": "u"}, "vistos": {}}}
        item_list = S.merge_categories([a, b])
        ent = item_list["Leite integral"]
        self.assertEqual(ent["base"]["quantidade"], 1)
        self.assertEqual(set(ent["precos"]), {"merc-mercado-sol", "merc-atacado-norte"})
        self.assertEqual([(t["rede"], t["quantidade"], t["preco"]) for t in ent["tamanhos"]], [("onli-amazon", 12, 50)], "a base de 12 L vira tamanho")
        self.assertEqual(len(ent["similares"]), 1)

    def test_setor_escolhido_fica_so_com_as_lojas_dele(self):
        # O álcool só de mercado: as farmácias (o de 30 ml) saem e a base vem dos mercados; o online fica
        S = self.S
        farm = {"Álcool 70": {"precos": {"farm-lua": 6.26, "farm-mar": 6.28}, "base": {"quantidade": 0.03, "unidade": "L"}, "tamanhos": [],
                              "links": {"farm-lua": "u"}, "vistos": {}, "similares": [{"rede": "farm-lua", "nome": "S", "preco": 9, "quantidade": 0.1, "unidade": "L"}]}}
        market = {"Álcool 70": {"precos": {"merc-mercado-sol": 42.98}, "base": {"quantidade": 5, "unidade": "L"}, "tamanhos": [{"rede": "merc-azul", "quantidade": 1, "preco": 9.9}],
                              "links": {}, "vistos": {}}}
        onli = {"Álcool 70": {"precos": {"onli-amazon": 39.9}, "base": {"quantidade": 5, "unidade": "L"}, "tamanhos": [], "links": {}, "vistos": {}}}
        cfg = {"lista": [{"produto": "Álcool 70", "setor": "mercados"}, {"produto": "Café", "setor": "padaria"}, "Leite"]}
        self.assertEqual(S.list_departments(cfg), {S.norm("Álcool 70"): "mercados"}, "só os setores que existem")
        without = S.merge_categories([farm, market])["Álcool 70"]
        self.assertEqual(without["base"]["quantidade"], 0.03, "sem setor, a base com mais preços (as farmácias)")
        ent = S.merge_categories([farm, market, onli], S.list_departments(cfg))["Álcool 70"]
        self.assertEqual(ent["base"]["quantidade"], 5)
        self.assertEqual(ent["precos"], {"merc-mercado-sol": 42.98, "onli-amazon": 39.9})
        self.assertEqual([(t["rede"], t["quantidade"]) for t in ent["tamanhos"]], [("merc-azul", 1)])
        self.assertEqual(ent.get("similares") or [], [], "os similares da farmácia saem")
        self.assertNotIn("farm-lua", ent["links"])
        pharmacy_only = S.merge_categories([farm], {S.norm("Álcool 70"): "petshops"})
        self.assertEqual(pharmacy_only, {}, "nada do setor: o item fica sem preço")
        self.assertEqual([S.network_cat(r) for r in ("merc-x", "farm-x", "pets-x", "onli-x", "x")], ["mercados", "farmacias", "petshops", "online", None])

    def test_item_que_entrou_na_lista_so_com_preco_novo(self):
        # O item novo ou de volta do Histórico (desde) fica só com o preço visto depois disso
        S = self.S
        of = {"lista": [{"produto": "Arroz 5 kg", "precos": {"merc-a": 20, "merc-b": 22, "merc-c": 25},
                         "vistos": {"merc-a": {"em": "2026-11-02T10:00:00-03:00"}, "merc-b": {"em": "2026-11-11T19:30:00-03:00"}}},
                        {"produto": "Café", "precos": {"merc-a": 15}, "vistos": {"merc-a": {"em": "2026-11-02T10:00:00-03:00"}}}]}
        cfg = {"lista": [{"produto": "Arroz 5 kg", "desde": "2026-11-11T21:00:00.000Z"}, {"produto": "Café", "desde": "não é data"}]}
        ps = S.prices_of_list(cfg, of)
        self.assertEqual(ps[S.norm("Arroz 5 kg")], {"merc-b": 22}, "só o visto depois (18:00 aqui); sem a hora, fica de fora")
        self.assertEqual(ps[S.norm("Café")], {"merc-a": 15}, "sem uma data que valha, tudo")
        self.assertIsNone(S._when("2026-11-11T10:00:00"), "sem fuso não vale")

    def test_item_ofertas_ordena_e_tira_repetidos(self):
        S = self.S
        ent = {"precos": {"a": 1}, "links": {"a": "u", "b": "v"}, "vistos": {"a": {"em": "x"}}, "base": {"quantidade": 1, "unidade": "kg"},
               "tamanhos": [{"rede": "a", "quantidade": 2, "preco": 10}, {"rede": "a", "quantidade": 2, "preco": 9}, {"rede": "b", "quantidade": 5, "preco": 20}],
               "similares": [{"rede": "a", "nome": "X", "preco": 30, "quantidade": 1}, {"rede": "a", "nome": "x", "preco": 20, "quantidade": 1},
                             {"rede": "b", "nome": "Y", "preco": 10, "quantidade": 2}, {"rede": "c", "nome": "Z", "preco": None, "quantidade": 1}]}
        out = S.item_offers("P", ent)
        self.assertEqual(out["links"], {"a": "u"}, "só os links das lojas com preço")
        self.assertEqual([(t["rede"], t["quantidade"], t["preco"]) for t in out["tamanhos"]], [("b", 5, 20), ("a", 2, 9)])
        self.assertEqual([(s["rede"], s["preco"]) for s in out["similares"]], [("b", 10), ("a", 20)], "um por loja e nome, o mais recente; sem preço sai")


class Blend(Base):
    def test_loja_consultada_de_novo_tira_o_preco_antigo(self):
        S = self.S
        S.write_json(S.OFFERS, {"categorias": [], "lista": [
            {"produto": "Leite integral", "precos": {"merc-mercado-sol": 9.99, "merc-atacado-norte": 4.49}, "base": {"quantidade": 1, "unidade": "L"},
             "tamanhos": [{"rede": "merc-mercado-sol", "quantidade": 12, "preco": 99}], "links": {"merc-mercado-sol": "velho"}, "vistos": {},
             "similares": [{"rede": "merc-mercado-sol", "nome": "Velho", "preco": 1, "quantidade": 1, "unidade": "L"}]}]})
        cat = {"id": "mercados", "nome": "Mercados", "singular": "Mercado", "redes": [], "lojas": [], "cupons": [], "ofertas": [],
               "_buscados": ["leite integral"], "_redes_buscadas": ["merc-mercado-sol"]}
        S.blend_result([(cat, {})], self.cfg)
        o = S.read_json(S.OFFERS)
        milk = next(i for i in o["lista"] if i["produto"] == "Leite integral")
        self.assertEqual(milk["precos"], {"merc-atacado-norte": 4.49})
        self.assertNotIn("similares", milk)
        self.assertNotIn("tamanhos", milk)
        self.assertNotIn("_buscados", o["categorias"][0])

    def test_relatorio_sem_preco_e_sugestoes(self):
        S = self.S
        S.blend_result([], dict(self.cfg, lista=[{"produto": "Leite integral"}]))
        o = S.read_json(S.OFFERS)
        self.assertEqual(o["relatorio"]["sem_preco"], ["Leite integral"])
        self.assertEqual(o["relatorio"]["sugestoes"], {})
        self.assertEqual(o["versao"], 2)

    def test_mantem_o_que_as_outras_buscas_acharam(self):
        S = self.S
        S.write_json(S.OFFERS, {"categorias": [{"id": "farmacias", "lojas": [{"rede": "farm-raia"}], "redes": [{"id": "farm-raia", "nome": "Raia"}]}],
                                  "lista": [{"produto": "Café 500 g", "precos": {"farm-raia": 20}, "base": {"quantidade": 0.5, "unidade": "kg"}}]})
        S.blend_result([], self.cfg)
        o = S.read_json(S.OFFERS)
        self.assertEqual(o["categorias"][0]["id"], "farmacias")
        self.assertEqual(next(i for i in o["lista"] if i["produto"] == "Café 500 g")["precos"], {"farm-raia": 20})


class BlendEdges(Base):
    """A mesma loja em outra categoria, a busca completa que tira o "esperando a próxima busca", o relatório que guarda
    só o que veio dos sites, e a data da busca que só muda na busca completa."""

    def test_a_mesma_loja_em_outra_categoria_tambem_sai(self):
        S = self.S
        S.write_json(S.OFFERS, {"categorias": [], "lista": [{"produto": "Leite integral", "precos": {"onli-atacado-norte": 4.0, "merc-mercado-sol": 5.0}},
                                                             {"produto": "Café 500 g", "precos": {"onli-atacado-norte": 15.0}}, "lixo", {"precos": {}}]})
        cat = {"id": "mercados", "nome": "Mercados", "singular": "Mercado", "redes": [], "lojas": [], "cupons": [], "ofertas": [],
               "_buscados": ["leite integral"], "_redes_buscadas": ["merc-atacado-norte"]}
        S.blend_result([(cat, {})], self.cfg)
        item_list = {i["produto"]: i for i in S.read_json(S.OFFERS)["lista"]}
        self.assertEqual(item_list["Leite integral"]["precos"], {"merc-mercado-sol": 5.0}, "o Atacado Norte que era mercado que entrega")
        self.assertEqual(item_list["Café 500 g"]["precos"], {"onli-atacado-norte": 15.0}, "item que não foi buscado agora fica")

    def test_busca_completa_e_relatorio(self):
        S = self.S
        S.write_json(S.OFFERS, {"gerado_em": "2026-01-01T00:00:00", "relatorio": {"falhas": ["antiga"], "diretas": ["Velha"]},
                                  "categorias": [{"id": "mercados", "redes": [{"id": "merc-a", "nome": "A"}], "lojas": [{"rede": "merc-a", "nova": True}]}]})
        S.blend_result([], self.cfg, extra={"diretas": ["Mercado Sol"], "shopee": 2, "instagram": ["x"]})
        o = S.read_json(S.OFFERS)
        self.assertEqual(o["gerado_em"], "2026-01-01T00:00:00", "só a busca completa muda a data da busca")
        self.assertTrue(o["categorias"][0]["lojas"][0]["nova"])
        self.assertEqual((o["relatorio"]["diretas"], o["relatorio"]["shopee"], o["relatorio"]["falhas"]), (["Mercado Sol"], 2, ["antiga"]))
        self.assertNotIn("instagram", o["relatorio"], "só diretas, shopee e folhetos entram por aqui")
        S.blend_result([], self.cfg, full=True)
        o = S.read_json(S.OFFERS)
        self.assertNotEqual(o["gerado_em"], "2026-01-01T00:00:00")
        self.assertNotIn("nova", o["categorias"][0]["lojas"][0], "busca feita: ninguém mais espera a próxima busca")


class Files(Base):
    def test_gravar_e_ler_json(self):
        S = self.S
        p = os.path.join(self.folder, "x.json")
        S.write_json(p, {"á": 1})
        with open(p, encoding="utf-8") as f:
            self.assertEqual(json.load(f), {"á": 1})
        self.assertEqual(S.read_json(os.path.join(self.folder, "nao-existe.json"), {"padrao": True}), {"padrao": True})
        with open(p, "w") as f:
            f.write("{quebrado")
        self.assertEqual(S.read_json(p, []), [])


class StoredSimilar(Base):
    """Os similares achados ficam guardados por item, para o item que volta à lista não pedir outra busca."""

    def test_guardar_e_mandar_para_a_pagina(self):
        S = self.S
        S.today_br = lambda: "2026-11-02"
        about = {"rede": "merc-mercado-sol", "nome": "Sobrecoxa kg", "preco": 12.48, "quantidade": 1, "unidade": "kg"}
        S.save_similar_items([{"produto": "Coxinha da asa", "precos": {}, "similares": [about] * 8}, {"produto": "Leite integral", "precos": {}}, None])
        reg = S.read_json(S.SIMILAR_FILE, {})
        self.assertEqual(list(reg), ["coxinha da asa"], "só quem achou similar")
        self.assertEqual((reg["coxinha da asa"]["em"], len(reg["coxinha da asa"]["itens"])), ("2026-11-02", 6), "a data da busca e até 6")
        self.assertEqual(S.saved_similar(self.cfg), {"Coxinha da asa": {"em": "2026-11-02", "itens": [about] * 6}})
        self.assertEqual(S.saved_similar({"lista": [{"produto": "Leite integral"}, "Café"]}), {}, "só os itens da lista que têm")
        self.assertEqual(list(S.saved_similar({"lista": [], "historico": [{"produto": "Coxinha da asa", "compras": []}]})), ["Coxinha da asa"],
                         "1.30.0: também os do histórico (o que volta à lista já vem com eles)")
        S.save_similar_items([{"produto": "Leite integral", "precos": {}}])
        self.assertEqual(list(S.read_json(S.SIMILAR_FILE, {})), ["coxinha da asa"], "nada achado: não apaga o que estava guardado")
        S.write_json(S.SIMILAR_FILE, {"coxinha da asa": {"em": "ontem", "itens": [about]}})
        self.assertEqual(S.saved_similar(self.cfg), {}, "data estranha: fica de fora")

    def test_ficam_os_mais_recentes(self):
        S = self.S
        S.MAX_SAVED_SIMILAR = 3
        yes = [{"rede": "merc-mercado-sol", "nome": "X", "preco": 1, "quantidade": 1, "unidade": "kg"}]
        for d, name in (("2026-10-01", "A"), ("2026-10-02", "B"), ("2026-10-03", "C"), ("2026-10-04", "D")):
            S.today_br = lambda d=d: d
            S.save_similar_items([{"produto": name, "precos": {}, "similares": yes}])
        self.assertEqual(sorted(S.read_json(S.SIMILAR_FILE, {})), ["b", "c", "d"])

    def test_a_busca_guarda(self):
        S = self.S
        S.today_br = lambda: "2026-11-02"
        yes = {"rede": "merc-mercado-sol", "nome": "Sobrecoxa kg", "preco": 12.48, "quantidade": 1, "unidade": "kg"}
        S.write_json(S.OFFERS, {"categorias": [], "lista": [{"produto": "Coxinha da asa", "precos": {"merc-mercado-sol": 21.9}, "similares": [yes]}]})
        S.blend_result([], self.cfg)
        self.assertEqual(S.read_json(S.SIMILAR_FILE, {})["coxinha da asa"], {"produto": "Coxinha da asa", "em": "2026-11-02", "itens": [yes]})
        S.today_br = lambda: "2026-11-09"
        S.blend_result([], self.cfg)
        self.assertEqual(S.read_json(S.SIMILAR_FILE, {})["coxinha da asa"]["em"], "2026-11-02", "os mesmos de antes: fica a data em que foram achados")

if __name__ == "__main__":
    unittest.main()
