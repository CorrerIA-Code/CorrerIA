"""O botão Buscar de ponta a ponta (buscar), com lojas VTEX falsas, o mapa (Overpass) e a IA do HA falso: primeiro o
que não gasta IA, depois uma pergunta por categoria, o preço do site valendo mais, a categoria que falhou mantendo o
resultado anterior, cota (espera e tenta de novo), IA desligada, encarte do site, itens sem preço (busca focada) e a
busca de poucos itens (buscar_itens). O andamento (BUSCA) é conferido no instante em que a IA é chamada."""
import os
import re
import types
import unittest.mock
import urllib.error

from support import CEP, Scenario, category, clock, prod
from fake_ha import Err

POULTRY = "Açougue/Aves"
ITEM_LIST = [{"produto": "Coxinha da asa"}, {"produto": "Café Pilão 500 g"}, {"produto": "Dipirona 500 mg"}]


def groceries_page(body):
    return {"lojas": [{"rede": "Giassi Supermercados", "distancia_km": 1.1, "endereco": "Rua C, 3", "fontes": ["Site", "Encarte"]},
                      {"rede": "Mercado Mar", "distancia_km": 2.4, "horario": "Aberto até 22h", "fontes": ["Site", "Clube"]}],
            "cupons": [{"rede": "Mercado Mar", "codigo": "BIS10", "valor": 10, "beneficio": "R$ 10 de desconto", "oficial": True,
                        "fonte": "https://www.mercadomar.exemplo/cupons"},
                       {"rede": "Mercado Mar", "codigo": "SEMLINK", "beneficio": "sem fonte"}],
            "ofertas": [{"rede": "Mercado Mar", "produto": "Arroz Tio João 5 kg", "preco_normal": 29.9, "preco_oferta": 24.9, "tipo": "promo",
                         "tags": ["alimentos", "inventada"], "fonte": "https://www.mercadomar.exemplo/arroz"}],
            "lista": [{"item": 1, "produto": "Coxinha da asa", "base": {"quantidade": 1, "unidade": "kg"},
                       "precos": [{"rede": "Giassi", "preco": 25.0, "fonte": "https://www.giassi.com.br/coxinha"},
                                  {"rede": "Mercado Mar", "preco": 23.5, "preco_clube": 22.9, "fonte": "https://www.mercadomar.exemplo/coxinha"}]},
                      {"item": 2, "produto": "Café Pilão 500 g", "base": {"quantidade": 500, "unidade": "g"},
                       "precos": [{"rede": "Mercado Mar", "preco": 18.9}]},
                      {"item": 9, "produto": "Coisa que não está na lista", "precos": [{"rede": "Mercado Mar", "preco": 1}]}]}


class Search(Scenario):
    def setUp(self):
        super().setUp()
        self.stores.catalog["giassi"] = [prod("Coxinha da Asa de Frango Resfriada Kg", 21.90, POULTRY, "kg", 1),
                                         prod("Café Pilão Tradicional 500g", 19.90, "Mercearia/Café")]
        self.stores.route_list["/overpass"] = lambda p: {"elements": [
            {"type": "node", "lat": -23.5045, "lon": -46.65, "tags": {"name": "Farmácia Bem Estar", "amenity": "pharmacy",
                                                                      "addr:street": "Rua das Flores", "addr:housenumber": "100"}}]}
        self.moments = []

    def photo(self, resp):
        """Resposta da IA que guarda o andamento da busca e o que já tinha sido pedido às lojas na hora da chamada."""
        def f(body):
            self.moments.append({"task": body["task_name"], "busca": dict(self.S.SEARCH),
                                  "vtex": len(self.stores.requests_of("product_search")), "prompt": body["instructions"]})
            return resp(body) if callable(resp) else resp
        return f

    def test_busca_completa(self):
        S, ha = self.S, self.ha
        self.config(raio_km=5, categorias=["mercados", "farmacias"], lista=ITEM_LIST, email="davi@exemplo.com.br")
        self.offers({"categorias": [category("farmacias", [("farm-antiga", "Farmácia Antiga", 1.0)])], "lista": []})
        ha.ai_answers(("Pesquisar preços", "de supermercados, hipermercados"), self.photo(groceries_page))
        ha.ai_answers(("Pesquisar preços", "de farmácias e drogarias"), self.photo(Err(500, "Internal Server Error")))
        ha.ai_answers("os itens sem preço", self.photo({"lista": [{"item": 1, "produto": "Dipirona 500 mg", "precos": [
            {"rede": "Farmácia Vida", "categoria": "farmacias", "preco": 4.99, "fonte": "https://farmaciavida.com.br/dipirona"}]}]}))
        S.fetch()
        B = S.SEARCH
        self.assertIsNone(B["erro"])
        self.assertFalse(B["rodando"])
        self.assertIsNone(B["etapa"])
        self.assertTrue(B["terminou_em"])
        # a ordem: primeiro os sites (sem IA), depois uma pergunta por categoria, por último os itens sem preço
        self.assertEqual([m["task"] for m in self.moments], ["EconomIA: Pesquisar preços da lista na internet", "EconomIA: Pesquisar preços da lista na internet", "EconomIA: Pesquisar de novo os itens sem preço"])
        m0 = self.moments[0]
        self.assertGreater(m0["vtex"], 0, "a busca direta no site veio antes da IA")
        self.assertEqual((m0["busca"]["rodando"], m0["busca"]["etapa"], m0["busca"]["atual"], m0["busca"]["total"]), (True, "mercados", 1, 2))
        self.assertEqual((self.moments[1]["busca"]["etapa"], self.moments[1]["busca"]["atual"]), ("farmácias", 2))
        self.assertIn("já vieram direto do site delas: Angeloni, Giassi", m0["prompt"])
        self.assertIn("Farmácia Bem Estar (Rua das Flores, 100), 0,5 km", self.moments[1]["prompt"], "o mapa vai no pedido")
        self.assertIn("1) Dipirona 500 mg", self.moments[2]["prompt"], "só o item que ficou sem preço")
        self.assertNotIn("Coxinha", self.moments[2]["prompt"])
        self.assertEqual((B["avisos"], [(c["id"], c["motivo"]) for c in B["falhou"]], [c["id"] for c in B["em_dia"]]), ([], [("farmacias", "A IA não respondeu. Tente de novo.")], ["mercados"]))
        of = S.read_json(S.OFFERS)
        item_list = {i["produto"]: i for i in of["lista"]}
        cox = item_list["Coxinha da asa"]
        self.assertEqual(cox["precos"]["merc-giassi"], {"preco": 21.9, "obs": "Coxinha 1 kg", "nome": "Coxinha da Asa de Frango Resfriada Kg"}, "o preço do site vale mais que o da busca na web")
        self.assertEqual(cox["precos"]["merc-mercado-mar"], {"preco": 23.5, "clube": 22.9})
        self.assertEqual((cox["vistos"]["merc-giassi"]["via"], cox["vistos"]["merc-mercado-mar"]["via"]), ("site", "web"))
        self.assertEqual(S.total_value(item_list["Café Pilão 500 g"]["precos"]["merc-giassi"]), 19.9)
        self.assertEqual(item_list["Dipirona 500 mg"]["precos"], {"farm-farmacia-vida": 4.99})
        self.assertNotIn("Coisa que não está na lista", item_list)
        cats = {c["id"]: c for c in of["categorias"]}
        market = cats["mercados"]
        self.assertEqual([c["codigo"] for c in market["cupons"]], ["BIS10"], "cupom sem link fica de fora")
        self.assertEqual(market["ofertas"][0]["tags"], ["alimentos"])
        self.assertEqual({r["nome"] for r in market["redes"]} >= {"Giassi", "Mercado Mar", "Angeloni"}, True)
        self.assertTrue(any(c["rede"] == "merc-mercado-mar" for c in market["contas"]), "loja com Clube nas fontes")
        farm = {r["nome"] for r in cats["farmacias"]["redes"]}
        self.assertTrue({"Farmácia Antiga", "Farmácia Bem Estar", "Farmácia Vida"} <= farm, f"a anterior fica, o mapa e a focada entram ({farm})")
        well = next(l for l in cats["farmacias"]["lojas"] if l["rede"] == "farm-farmacia-bem-estar")
        self.assertEqual((well["fontes"], well["distancia_km"]), (["Mapa"], 0.5))
        rel = of["relatorio"]
        self.assertEqual(rel["categorias"]["farmacias"]["ok"], False)
        self.assertEqual(rel["categorias"]["mercados"]["ok"], True)
        self.assertEqual(rel["sem_preco"], [])
        self.assertEqual(rel["chamadas_ia"], 3)
        self.assertEqual(B["chamadas_ia"], 3)
        self.assertEqual(S.usage_summary()["hoje"]["chamadas"], 3)
        # o e-mail nunca sai do add-on
        self.assertNotIn("@exemplo.com.br", ha.all_that_arrived())
        self.assertFalse(any("@exemplo.com.br" in str(p) for p in self.stores.requests))

    def test_cota_espera_e_tenta_de_novo(self):
        S, ha = self.S, self.ha
        self.config(categorias=["mercados"], lista=ITEM_LIST[:1], opcoes={"itens_sem_preco": False})
        ha.ai_answers(("Pesquisar preços", "de supermercados, hipermercados"), Err(429, "Too Many Requests"), times=1)
        ha.ai_answers(("Pesquisar preços", "de supermercados, hipermercados"), self.photo(groceries_page))
        pauses = []
        S.time = clock(S.time, sleep=lambda s: pauses.append((s, S.SEARCH["etapa"])))
        S.QUOTA_WAIT = 60
        S.fetch()
        self.assertIsNone(S.SEARCH["erro"])
        self.assertIn((60, "mercados (a IA pediu uma pausa, tentando de novo em 1 minuto)"), pauses)
        self.assertEqual(len(ha.ai_calls), 2)
        u = S.usage_summary()["hoje"]
        self.assertEqual((u["chamadas"], u["cota"]), (2, 1))

    def test_cota_duas_vezes_para_a_busca(self):
        S, ha = self.S, self.ha
        self.config(categorias=["mercados", "farmacias"], lista=ITEM_LIST[:1])
        previous = {"categorias": [category("mercados", [("merc-x", "Mercado X", 1.0)])], "lista": [], "gerado_em": "2026-10-01T10:00:00"}
        self.offers(previous)
        ha.ai_answers(("Pesquisar preços", "de supermercados, hipermercados"), Err(429, "quota"))
        S.fetch()
        self.assertIsNone(S.SEARCH["erro"], "os sites das lojas tinham trazido preço: ele fica")
        self.assertEqual([(c["nome"], c["motivo"]) for c in S.SEARCH["falhou"]][:1], [("Mercados", "A IA chegou ao limite de uso por agora. Tente de novo mais tarde.")])
        self.assertEqual([c["task_name"] for c in ha.ai_calls], ["EconomIA: Pesquisar preços da lista na internet"] * 2, "farmácias nem chega a ser perguntada")
        self.assertIn("merc-x", [r["id"] for c in S.read_json(S.OFFERS)["categorias"] for r in c["redes"]], "o resultado anterior fica")
        self.assertFalse(S.SEARCH["rodando"])

    def test_ia_sem_busca_na_web_para_tudo(self):
        S, ha = self.S, self.ha
        self.config(categorias=["mercados", "farmacias"], lista=ITEM_LIST[:1])
        ha.ai_answers(("Pesquisar preços", "de supermercados, hipermercados"), {"erro": "sem_busca"})
        S.fetch()
        self.assertEqual(S.SEARCH["erro"], "A IA escolhida não usou a busca na web. " + S.both_how_search())
        # O teste rápido da busca na web confirma antes de parar (aqui ele também falha)
        self.assertEqual([c["task_name"] for c in ha.ai_calls], ["EconomIA: Pesquisar preços da lista na internet", "EconomIA: Testar a IA"])
        # O limite de buscas por resposta acabando no meio não é "sem busca": a IA responde com o que achou
        ins = ha.ai_calls[0]["instructions"]
        self.assertIn('Se nenhuma busca na web funcionar (a ferramenta não existe), responda apenas {"erro": "sem_busca"}.', ins)
        self.assertIn("Se o limite de buscas acabar no meio, responda com o que já achou.", ins)

    def test_ia_diz_que_nao_buscou_mas_a_busca_funciona(self):
        """A IA respondeu "sem_busca" numa categoria, mas o teste rápido achou um preço na web: a busca segue com as outras, e a dessa fica com o
        resultado anterior, com o aviso."""
        S, ha = self.S, self.ha
        self.config(categorias=["mercados", "farmacias"], lista=ITEM_LIST[:1])
        ha.ai_answers(("Pesquisar preços", "de supermercados, hipermercados"), {"erro": "sem_busca"})
        ha.ai_answers("Testar a IA", {"busca": True, "exemplo": "Mercado Sol, café por R$ 19,90", "fonte": "https://www.mercadosol.exemplo/cafe"})
        ha.ai_answers(("Pesquisar preços", "de farmácias e drogarias"), {"lojas": [{"rede": "Farmácia Bem Estar", "distancia_km": 0.6}], "cupons": [], "ofertas": [], "lista": []})
        S.fetch()
        self.assertIsNone(S.SEARCH["erro"])
        # Com a busca funcionando, pergunta de novo uma vez; sem resposta outra vez, fica o resultado anterior
        self.assertEqual([c["task_name"] for c in ha.ai_calls if c["task_name"] != "EconomIA: Pesquisar de novo os itens sem preço"],
                         ["EconomIA: Pesquisar preços da lista na internet", "EconomIA: Testar a IA", "EconomIA: Pesquisar preços da lista na internet", "EconomIA: Pesquisar preços da lista na internet"])
        self.assertIn("a IA não trouxe nada da busca na web desta vez", next(c["motivo"] for c in S.SEARCH["falhou"] if c["nome"] == "Mercados"))

    def test_ia_diz_que_nao_buscou_e_na_segunda_traz(self):
        """A segunda pergunta trouxe as ofertas: a categoria entra normalmente, sem aviso."""
        S, ha = self.S, self.ha
        self.config(categorias=["mercados"], lista=ITEM_LIST[:1])
        ha.ai_answers(("Pesquisar preços", "de supermercados, hipermercados"), {"erro": "sem_busca"}, times=1)
        ha.ai_answers("Testar a IA", {"busca": True, "exemplo": "Mercado Sol, café por R$ 19,90", "fonte": "https://www.mercadosol.exemplo/cafe"})
        ha.ai_answers(("Pesquisar preços", "de supermercados, hipermercados"), groceries_page)
        S.fetch()
        self.assertIsNone(S.SEARCH["erro"])
        self.assertFalse(S.SEARCH["avisos"])
        self.assertEqual([c["task_name"] for c in ha.ai_calls if c["task_name"] != "EconomIA: Pesquisar de novo os itens sem preço"],
                         ["EconomIA: Pesquisar preços da lista na internet", "EconomIA: Testar a IA", "EconomIA: Pesquisar preços da lista na internet"])
        self.assertIn("Mercado Mar", [r["nome"] for r in S.read_json(S.OFFERS)["categorias"][0]["redes"]])

    def test_sem_cep(self):
        S = self.S
        self.config(cep="", lista=ITEM_LIST)
        S.fetch()
        self.assertEqual(S.SEARCH["erro"], "Salve o CEP em Configurações › Casa antes de buscar.")
        self.assertEqual(self.ha.ai_calls, [])

    def test_ia_desligada_so_os_sites(self):
        S, ha = self.S, self.ha
        self.config(usar_ia=False, categorias=["mercados"], lista=ITEM_LIST)
        S.fetch()
        self.assertEqual(ha.ai_calls, [])
        self.assertEqual((S.SEARCH["erro"], S.SEARCH["avisos"], S.SEARCH["chamadas_ia"]), (None, [], 0))
        item_list = {i["produto"]: i for i in S.read_json(S.OFFERS)["lista"]}
        self.assertEqual({k: S.total_value(v) for k, v in item_list["Coxinha da asa"]["precos"].items()}, {"merc-giassi": 21.9})
        self.assertIn("Dipirona 500 mg", S.read_json(S.OFFERS)["relatorio"]["sem_preco"])
        # nenhum site responde: avisa
        self.stores.regions.clear()
        S._regions.clear()
        S.fetch()
        self.assertEqual(S.SEARCH["avisos"], ["Nenhum site trouxe preço agora; as lojas foram atualizadas pelo mapa."])

    def test_the_last_question_says_how_many_were_left_out(self):
        """A pergunta dos itens sem preço leva 8: os outros ficavam de fora, sem dizer."""
        S = self.S
        self.config(categorias=["mercados"], lista=[{"produto": f"Coisa Lume {i}"} for i in range(11)])
        with unittest.mock.patch.object(S, "focused_search", return_value=[]):
            S.fetch()
        self.assertIn("A IA procurou 8 dos itens sem preço, e 3 vão na próxima busca. Para procurar um deles já, toque em Buscar preço, no item.", S.SEARCH["avisos"])
        cfg = S.load_config()
        self.assertEqual(S.left_out_notice(cfg, ["x"] * 8, ["mercados"]), [])
        self.assertIn("e 1 vai na próxima busca", S.left_out_notice(cfg, ["x"] * 9, ["mercados"])[0])
        self.assertEqual(S.left_out_notice(cfg, ["x"] * 9, []), [], "sem loja para a IA procurar, ela nem é perguntada")

    def test_itens_sem_preco_desligado(self):
        S, ha = self.S, self.ha
        self.config(categorias=["mercados"], lista=ITEM_LIST, opcoes={"itens_sem_preco": False})
        ha.ai_answers(("Pesquisar preços", "de supermercados, hipermercados"), groceries_page)
        S.fetch()
        self.assertEqual([c["task_name"] for c in ha.ai_calls], ["EconomIA: Pesquisar preços da lista na internet"])
        self.assertEqual(S.read_json(S.OFFERS)["relatorio"]["sem_preco"], ["Dipirona 500 mg"])

    def test_tudo_falhou(self):
        S, ha = self.S, self.ha
        self.stores.regions.clear()  # as lojas VTEX não atendem o CEP: nenhum site responde
        self.config(categorias=["mercados"], lista=ITEM_LIST)
        ha.ai_answers(("Pesquisar preços", "de supermercados, hipermercados"), Err(500, "boom"))
        S.fetch()
        self.assertEqual(S.SEARCH["erro"], "Mercados: A IA recusou o pedido.", "sem repetir a resposta da IA, que às vezes vem em inglês")
        self.assertIsNone(S.read_json(S.OFFERS), "nada gravado")


class StoresDown(Scenario):
    """Com as lojas fora do ar, o Buscar ofertas apagava os preços de antes e dizia «Ofertas atualizadas». O preço de antes só sai quando a loja dele
    respondeu; e a que não responde não segura a busca."""
    ITEMS = [{"produto": "Café Pilão 500 g"}, {"produto": "Leite integral 1 L"}]

    def setUp(self):
        super().setUp()
        self.S.time = clock(self.S.time, sleep=lambda s: None)
        self.stores.catalog["giassi"] = [prod("Café Pilão Tradicional 500g", 19.90, "Mercearia/Café"), prod("Leite Integral Tirol 1L", 5.49, "Laticínios/Leite")]
        self.stores.catalog["angeloni"] = [prod("Café Pilão Tradicional 500g", 18.50, "Mercearia/Café")]
        self.before = {"Café Pilão 500 g": {"merc-giassi": 19.9, "merc-angeloni": 18.5}, "Leite integral 1 L": {"merc-giassi": 5.49}}

    def outside(self, *which_ones, how=500):
        """As lojas pedidas param de responder: com um erro ou, com como=None, fechando a conexão. Sem nenhuma, voltam todas."""
        for_real = type(self.stores)._get

        def get(h):
            if not any(f"/{q}/" in h.path for q in which_ones):
                return for_real(self.stores, h)
            if how:
                return h._out({"erro": 1}, how)
            h.close_connection = True
            return None
        self.stores._get = get

    def price_values(self):
        return {i["produto"]: {r: self.S.total_value(v) for r, v in i["precos"].items()} for i in self.S.read_json(self.S.OFFERS)["lista"]}

    def test_sem_ia_e_nenhuma_responde(self):
        S = self.S
        self.config(usar_ia=False, categorias=["mercados"], lista=self.ITEMS)
        S.fetch()
        self.assertEqual((S.SEARCH["erro"], S.SEARCH["avisos"], self.price_values()), (None, [], self.before))
        before = S.read_json(S.OFFERS)
        for how in (500, 403, None):
            with self.subTest(como=how):
                self.outside("giassi", "angeloni", how=how)
                S.fetch()
                self.assertEqual(S.SEARCH["erro"], "As lojas não responderam. Os preços de antes continuam.")
                self.assertEqual(S.read_json(S.OFFERS), before, "nada muda, nem a data da última busca")
        self.outside()
        S.fetch()
        self.assertEqual((S.SEARCH["erro"], S.SEARCH["avisos"], self.price_values()), (None, [], self.before), "e na próxima, com tudo de volta")

    def test_o_aviso_do_que_baixou_so_depois_da_busca_que_deu_certo(self):
        S, times = self.S, []
        S.notify_what_dropped = lambda: times.append((S.SEARCH["rodando"], len(S.read_json(S.OFFERS)["lista"])))
        self.config(usar_ia=False, categorias=["mercados"], lista=self.ITEMS)
        S.fetch()
        self.assertEqual(times, [(False, 2)], "com os preços gravados e a busca solta")
        self.outside("giassi", "angeloni")
        S.fetch()
        self.assertEqual((S.SEARCH["erro"], len(times)), ("As lojas não responderam. Os preços de antes continuam.", 1))
        self.outside()
        self.config(categorias=["mercados"], lista=self.ITEMS)
        self.ha.ai_answers(("Pesquisar preços", "de supermercados, hipermercados"), {"redes": [], "lista": []})

        def line_break():
            times.append("quebrou")
            raise RuntimeError("caiu")
        S.notify_what_dropped = line_break
        S.fetch()
        self.assertEqual((S.SEARCH["erro"], S.SEARCH["rodando"], times[1:]), (None, False, ["quebrou"]), "com a IA também, e o aviso que falha não estraga a busca")
        self.assertIn("Aviso do que baixou de preço: caiu", self.log)

    def test_nem_a_regiao_do_cep_responde(self):
        """A internet caiu: o CEP não chega nem a ser conferido na loja."""
        S = self.S
        self.config(usar_ia=False, categorias=["mercados"], lista=self.ITEMS)
        S.fetch()
        S._regions.clear()
        self.outside("giassi", "angeloni", how=None)
        S.fetch()
        self.assertEqual((S.SEARCH["erro"], self.price_values()), ("As lojas não responderam. Os preços de antes continuam.", self.before))

    def test_casa_nova_e_nenhuma_responde(self):
        S = self.S
        self.config(usar_ia=False, categorias=["mercados"], lista=self.ITEMS)
        self.outside("giassi", "angeloni")
        S.fetch()
        self.assertEqual((S.SEARCH["erro"], S.read_json(S.OFFERS)), ("As lojas não responderam. Tente de novo.", None), "sem preço de antes, não diz que continuam")

    def test_uma_nao_responde_e_a_outra_muda_o_preco(self):
        S = self.S
        self.config(usar_ia=False, categorias=["mercados"], lista=self.ITEMS)
        S.fetch()
        self.outside("giassi")
        self.stores.catalog["angeloni"] = [prod("Leite Integral Tirol 1L", 4.99, "Laticínios/Leite")]
        S.fetch()
        self.assertIsNone(S.SEARCH["erro"])
        self.assertEqual(S.SEARCH["avisos"], ["Giassi não respondeu. Os preços de antes continuam."])
        self.assertEqual(self.price_values(), {"Café Pilão 500 g": {"merc-giassi": 19.9}, "Leite integral 1 L": {"merc-giassi": 5.49, "merc-angeloni": 4.99}},
                         "o do Giassi fica; o café que o Angeloni não tem mais sai, porque ele respondeu")
        self.assertIn("merc-giassi", {r["id"] for r in S.read_json(S.OFFERS)["categorias"][0]["redes"]})

    def test_com_a_ia_falhando_junto(self):
        S, ha = self.S, self.ha
        self.config(usar_ia=False, categorias=["mercados"], lista=self.ITEMS)
        S.fetch()
        before = S.read_json(S.OFFERS)
        self.config(categorias=["mercados"], lista=self.ITEMS)
        self.outside("giassi", "angeloni")
        ha.ai_answers(("Pesquisar preços", "de supermercados, hipermercados"), Err(500, "boom"))
        S.fetch()
        self.assertEqual((S.SEARCH["erro"], S.SEARCH["avisos"]), ("As lojas e a IA não responderam. Os preços de antes continuam.", []))
        self.assertEqual(S.read_json(S.OFFERS), before)

    def test_com_a_ia_respondendo(self):
        """A lista inteira é feita de novo com a IA: o preço da loja que não respondeu entra nela."""
        S, ha = self.S, self.ha
        self.config(usar_ia=False, categorias=["mercados"], lista=self.ITEMS)
        S.fetch()
        self.config(categorias=["mercados"], lista=self.ITEMS, opcoes={"itens_sem_preco": False})
        self.outside("giassi")
        ha.ai_answers(("Pesquisar preços", "de supermercados, hipermercados"), {
            "lojas": [{"rede": "Mercado Mar", "distancia_km": 2.4}], "lista": [{"item": 2, "precos": [{"rede": "Mercado Mar", "preco": 5.1}]}]})
        S.fetch()
        self.assertEqual((S.SEARCH["erro"], S.SEARCH["avisos"]), (None, ["Giassi não respondeu. Os preços de antes continuam."]))
        self.assertEqual(self.price_values(), {"Café Pilão 500 g": {"merc-giassi": 19.9, "merc-angeloni": 18.5}, "Leite integral 1 L": {"merc-giassi": 5.49, "merc-mercado-mar": 5.1}})
        cat = S.read_json(S.OFFERS)["categorias"][0]
        self.assertEqual({r["id"] for r in cat["redes"]}, {"merc-giassi", "merc-angeloni", "merc-mercado-mar"}, "com o nome da loja")
        self.assertIn("merc-giassi", {l["rede"] for l in cat["lojas"]})
        self.assertNotIn("Giassi", re.search(r"já vieram direto do site delas:[^\n]*", ha.ai_calls[-1]["instructions"])[0], "a IA procura o da que não respondeu")

    def test_so_a_ia_falhou(self):
        """O preço que a IA tinha achado antes numa loja sem busca direta continua, junto com os de agora."""
        S, ha = self.S, self.ha
        self.config(categorias=["mercados"], lista=self.ITEMS, opcoes={"itens_sem_preco": False})
        ha.ai_answers(("Pesquisar preços", "de supermercados, hipermercados"), {
            "lojas": [{"rede": "Mercado Mar", "distancia_km": 2.4}], "lista": [{"item": 2, "precos": [{"rede": "Mercado Mar", "preco": 5.1}]}]}, times=1)
        S.fetch()
        ha.ai_answers(("Pesquisar preços", "de supermercados, hipermercados"), Err(500, "boom"))
        self.stores.catalog["giassi"] = [prod("Café Pilão Tradicional 500g", 17.90, "Mercearia/Café")]
        S.fetch()
        self.assertIsNone(S.SEARCH["erro"])
        self.assertEqual((S.SEARCH["avisos"], [(c["nome"], c["motivo"]) for c in S.SEARCH["falhou"]]), ([], [("Mercados", "A IA recusou o pedido.")]))
        self.assertEqual(self.price_values(), {"Café Pilão 500 g": {"merc-giassi": 17.9, "merc-angeloni": 18.5}, "Leite integral 1 L": {"merc-mercado-mar": 5.1}},
                         "o do Mercado Mar fica; o leite que o Giassi não tem mais sai")

    def test_buscar_um_item(self):
        S = self.S
        self.config(usar_ia=False, categorias=["mercados"], lista=self.ITEMS)
        S.fetch()
        self.outside("giassi")
        self.stores.catalog["angeloni"] = [prod("Café Pilão Tradicional 500g", 16.50, "Mercearia/Café")]
        S.search_items(["Café Pilão 500 g"])
        self.assertEqual(self.price_values()["Café Pilão 500 g"], {"merc-giassi": 19.9, "merc-angeloni": 16.5})

    def test_a_que_trava_fica_para_a_proxima(self):
        """A espera estourada é de 15 s: a busca não a repete em cada item da lista."""
        S = self.S
        self.config(usar_ia=False, categorias=["mercados"], lista=[{"produto": f"Café {i} 500 g"} for i in range(9)])
        self.stores.catalog["angeloni"] = []
        orig, times = S.search_vtex, []
        for error, how_many_of in ((TimeoutError("timed out"), 2), (urllib.error.URLError(TimeoutError("timed out")), 2), (OSError("caiu"), 3)):
            with self.subTest(erro=error):
                def vtex(k, *a):
                    if k != "giassi":
                        return orig(k, *a)
                    times.append(k)
                    raise error
                S.search_vtex, times[:] = vtex, []
                S.fetch()
                self.assertEqual((len(times), S.SEARCH["avisos"]), (how_many_of, ["Giassi não respondeu."]))
        # um erro no meio, com a loja respondendo o resto: ninguém larga a loja
        def hiccup(k, *a):
            times.append(k)
            if k == "giassi" and times.count(k) % 2:
                raise OSError("caiu")
            return orig(k, *a)
        S.search_vtex, times[:] = hiccup, []
        S.fetch()
        self.assertEqual((times.count("giassi") >= 9, S.SEARCH["avisos"]), (True, []))


class SiteFlyer(Scenario):
    IMG = b"\xff\xd8\xff\xe0" + b"\x00" * 60000  # JPEG grande (logos e ícones são pequenos e ficam de fora)

    def setUp(self):
        super().setUp()
        lj = self.stores
        lj.pages["/mercadobairro/robots.txt"] = (200, "User-agent: *\nDisallow: /api/\n", "text/plain")
        lj.pages["/mercadobairro/ofertas"] = (200, '<html><body><h1>Ofertas da semana</h1><img src="logo.png">'
                                                     '<img src="/mercadobairro/encarte-1.jpg"><img data-src="encarte-2.jpg"></body></html>', "text/html")
        lj.pages["/mercadobairro/encarte-1.jpg"] = (200, self.IMG, "image/jpeg")
        lj.pages["/mercadobairro/encarte-2.jpg"] = (200, b"\xff\xd8pequeno", "image/jpeg")
        lj.pages["/mercadobairro/logo.png"] = (200, b"\x89PNG" + b"\0" * 50000, "image/png")
        lj.pages["/mar/robots.txt"] = (200, "User-agent: *\nDisallow: /api/\n", "text/plain")
        lj.pages["/mar/encarte.pdf"] = (200, b"%PDF-1.4 encarte", "application/pdf")
        self.ha.task_ai("ai_task.claude", "Claude")

    def test_encarte_do_site_cadastrado_e_o_automatico(self):
        S, ha = self.S, self.ha
        base = self.stores.base
        self.config(categorias=["mercados"], lista=ITEM_LIST[:2], ia={"fotos": "ai_task.claude"}, opcoes={"itens_sem_preco": False},
                    lojas={"adicionar": [{"categoria": "mercados", "nome": "Mercado do Bairro, Centro", "site": base + "/mercadobairro/ofertas"}]})
        resp = groceries_page(None)
        resp["lojas"].append({"rede": "Mercado Mar Encarte", "distancia_km": 1.0, "site": base + "/mar/encarte.pdf"})
        ha.ai_answers(("Pesquisar preços", "de supermercados, hipermercados"), resp)
        attachments = {}

        def circular(body):
            # O task_name é um só para todo encarte («EconomIA: Ler os encartes das lojas»); a loja vem nas instruções
            attachments[re.search(r'da loja "([^"]+)"', body["instructions"]).group(1)] = body.get("attachments")
            return {"validade": "2099-12-31", "ofertas": [{"produto": "Café Pilão 500 g", "preco": 15.98, "tamanho": {"quantidade": 500, "unidade": "g"}}],
                    "lista": [{"item": 2, "base": {"quantidade": 500, "unidade": "g"}, "precos": [{"preco": 15.98}]}]}
        ha.ai_answers("Ler os encartes", circular)
        S.fetch()
        self.assertIsNone(S.SEARCH["erro"])
        self.assertEqual(sorted(attachments), ["Mercado Mar Encarte", "Mercado do Bairro"])
        kinds = [a["media_content_type"] for a in attachments["Mercado do Bairro"]]
        self.assertEqual(kinds, ["image/jpeg"], "só a imagem grande (o logo e a miniatura ficam de fora)")
        self.assertEqual([a["media_content_type"] for a in attachments["Mercado Mar Encarte"]], ["application/pdf"])
        self.assertTrue(attachments["Mercado do Bairro"][0]["media_content_id"].startswith("media-source://media_source/local/economia/encarte-"))
        self.assertEqual(os.listdir(os.path.join(S.MEDIA, "economia")), [], "as imagens são apagadas depois")
        of = S.read_json(S.OFFERS)
        market = next(c for c in of["categorias"] if c["id"] == "mercados")
        names = {r["id"]: r["nome"] for r in market["redes"]}
        self.assertIn("Mercado do Bairro", names.values())
        ofs = [o for o in market["ofertas"] if o.get("encarte")]
        self.assertTrue(all(o["valido_ate"] == "2099-12-31" and o["tipo"] == "encarte" for o in ofs))
        auto = next(l for l in market["lojas"] if names[l["rede"]] == "Mercado Mar Encarte")
        self.assertTrue(auto.get("encarte_auto"))
        self.assertIn("Encarte", auto["fontes"])
        coffee = next(i for i in of["lista"] if i["produto"] == "Café Pilão 500 g")
        self.assertEqual(coffee["precos"]["merc-mercado-do-bairro"], 15.98)

    def test_encarte_vencido_e_automatico_desligado(self):
        S, ha = self.S, self.ha
        base = self.stores.base
        self.config(categorias=["mercados"], lista=ITEM_LIST[:1], opcoes={"itens_sem_preco": False, "encartes_auto": False},
                    lojas={"adicionar": [{"categoria": "mercados", "nome": "Mercado do Bairro", "site": base + "/mercadobairro/ofertas"}]})
        resp = groceries_page(None)
        resp["lojas"].append({"rede": "Mercado Mar Encarte", "distancia_km": 1.0, "site": base + "/mar/encarte.pdf"})
        ha.ai_answers(("Pesquisar preços", "de supermercados, hipermercados"), resp)
        ha.ai_answers("Ler os encartes", {"validade": "2020-01-31", "ofertas": [{"produto": "Café", "preco": 9}]})
        S.fetch()
        self.assertEqual(S.SEARCH["avisos"], ["Encarte de Mercado do Bairro: "
                                             "o encarte do site é antigo: venceu em 31/01/2020"])
        self.assertEqual([c["task_name"] for c in ha.ai_calls], ["EconomIA: Pesquisar preços da lista na internet", "EconomIA: Ler os encartes das lojas"],
                         "automático desligado: o Mercado Mar Encarte não é lido")


class Focused(Scenario):
    def test_categoria_de_cada_preco(self):
        S = self.S
        cats = ["farmacias", "mercados", "petshops", "online"]
        cases = [({"rede": "X", "categoria": "petshops"}, "petshops"), ({"rede": "Amazon"}, "online"), ({"rede": "Loja Y", "frete": 0}, "online"),
                 ({"rede": "Drogaria Z"}, "farmacias"), ({"rede": "Pet Lua"}, "petshops"), ({"rede": "Mercado W"}, "mercados")]
        for p, c in cases:
            self.assertEqual(S.price_category(p, cats), c, p)
        # Sem Online, um preço online fica fora: antes virava uma "farmácia Amazon"
        for p in ({"rede": "Amazon"}, {"rede": "Loja Y", "frete": 0}, {"rede": "X", "categoria": "online"}):
            self.assertIsNone(S.price_category(p, ["farmacias", "mercados"]), p)
        self.assertEqual(S.price_category({"rede": "Drogaria Z"}, ["mercados"]), "mercados", "sem farmácias: a física que tiver")
        self.assertIsNone(S.price_category({"rede": "Amazon"}, ["online"][:0]))

    def test_pedido_e_resposta(self):
        S, ha = self.S, self.ha
        cfg = self.config(categorias=["mercados", "online"], online={"marketplaces": ["amazon"], "assinaturas": ["melimais"]})
        t = S.focused_instructions(cfg, ["Pó lava louça", "Leite"], ["mercados", "online"])
        for excerpt in ("1) Pó lava louça; 2) Leite", f"para o CEP {CEP}", "supermercados, hipermercados e atacarejos num raio de 2 km do CEP",
                       "e online em Amazon com entrega no CEP", "mercados que entregam no CEP", "Assinaturas do morador: Meli+",
                       '"categoria" é "mercados", "online"'):
            self.assertIn(excerpt, t)
        ha.ai_answers("os itens sem preço", {"lista": [
            {"item": 1, "produto": "Pó lava louça", "base": {"quantidade": 1, "unidade": "kg"}, "precos": [
                {"rede": "Mercado Mar", "categoria": "mercados", "preco": 39.9, "obs": "Finish 1 kg", "fonte": "https://mercadomar.exemplo/finish"},
                {"rede": "Amazon", "preco": 35.0, "frete": 0, "prazo_dias": 2, "fonte": "https://amazon.com.br/finish"},
                {"rede": "Mercado Livre", "preco": 33.0, "frete": "carrinho"}]},
            {"item": 2, "produto": "Leite", "precos": [{"rede": "Amazon", "preco": 5.0}]}]})
        out = dict((c["id"], (c, p)) for c, p in S.focused_search(cfg, ["Pó lava louça", "Leite"], ["mercados", "online"]))
        self.assertEqual(out["mercados"][1]["Pó lava louça"]["precos"], {"merc-mercado-mar": {"preco": 39.9, "obs": "Finish 1 kg"}})
        on = out["online"][1]["Pó lava louça"]["precos"]
        self.assertEqual(on["onli-amazon"], {"preco": 35.0, "frete": 0.0, "prazo_dias": 2})
        self.assertEqual(on["onli-mercado-livre"], {"preco": 33.0, "frete": None, "carrinho": True})
        self.assertNotIn("Leite", out["online"][1], "online sem frete é descartado")

    def test_erros(self):
        S, ha = self.S, self.ha
        cfg = self.config()
        self.assertEqual(S.focused_search(cfg, [], ["mercados"]), [])
        ha.ai_answers("os itens sem preço", {"erro": "sem_busca"}, times=1)
        with self.assertRaisesRegex(S.SearchError, "não usou a busca na web"):
            S.focused_search(cfg, ["Leite"], ["mercados"])
        ha.ai_answers("os itens sem preço", Err(429, "quota"), times=1)
        ha.ai_answers("os itens sem preço", {"lista": []}, times=1)
        self.assertEqual(S.focused_search(cfg, ["Leite"], ["mercados"]), [], "cota: espera e tenta de novo uma vez")
        self.assertEqual(len(ha.ai_calls), 3)
        ha.ai_answers("os itens sem preço", ["lista"], times=1)
        with self.assertRaises(S.SearchError):
            S.focused_search(cfg, ["Leite"], ["mercados"])
        ha.ai_answers("os itens sem preço", {"lista": []})
        S.focused_search(cfg, [f"Item {i}" for i in range(12)], ["mercados"])
        self.assertIn("8) Item 7", ha.ai_calls[-1]["instructions"])
        self.assertNotIn("9) Item 8", ha.ai_calls[-1]["instructions"], "até 8 itens por pergunta")


class SearchItems(Scenario):
    def setUp(self):
        super().setUp()
        cox = prod("Coxinha da Asa de Frango Resfriada Kg", 21.90, POULTRY, "kg", 1)
        self.stores.catalog["giassi"] = [cox, prod("Café Pilão Tradicional 500g", 19.90, "Mercearia/Café")]
        self.stores.catalog["angeloni"] = [dict(cox, link="/coxinha-ang/p")]

    def test_ia_so_para_o_que_tem_menos_de_dois_precos(self):
        S, ha = self.S, self.ha
        self.config(categorias=["mercados"], lista=ITEM_LIST)
        self.offers({"categorias": [], "lista": [{"produto": "Dipirona 500 mg", "precos": {"farm-x": 5.0}}]})
        ha.ai_answers("os itens sem preço", {"lista": [{"item": 1, "produto": "Café Pilão 500 g", "precos": [
            {"rede": "Mercado Mar", "categoria": "mercados", "preco": 18.5}]}]})
        S.search_items(["Coxinha da asa", "Café Pilão 500 g"])
        self.assertIsNone(S.SEARCH["erro"])
        self.assertEqual(len(ha.ai_calls), 1)
        self.assertIn("1) Café Pilão 500 g", ha.ai_calls[0]["instructions"])
        self.assertNotIn("Coxinha", ha.ai_calls[0]["instructions"], "a coxinha já tem 2 preços pelos sites")
        item_list = {i["produto"]: i for i in S.read_json(S.OFFERS)["lista"]}
        self.assertEqual({k: S.total_value(v) for k, v in item_list["Coxinha da asa"]["precos"].items()}, {"merc-giassi": 21.9, "merc-angeloni": 21.9})
        self.assertEqual({k: S.total_value(v) for k, v in item_list["Café Pilão 500 g"]["precos"].items()}, {"merc-mercado-mar": 18.5, "merc-giassi": 19.9})
        self.assertEqual(item_list["Dipirona 500 mg"]["precos"], {"farm-x": 5.0}, "o resto do resultado anterior fica")
        self.assertEqual((S.SEARCH["chamadas_ia"], S.SEARCH["rodando"], S.SEARCH["avisos"]), (1, False, []))

    def test_o_online_sempre_pela_ia(self):
        """Os sites das lojas físicas já trazem 2 preços da coxinha, mas o online só a IA procura: com a aba Online, a IA é chamada só para o online
        desse item."""
        S, ha = self.S, self.ha
        self.config(categorias=["mercados", "online"], lista=ITEM_LIST)
        ha.ai_answers("os itens sem preço", {"lista": [{"item": 1, "produto": "Coxinha da asa", "precos": [
            {"rede": "Mercado Livre", "categoria": "online", "preco": 24.9, "frete": 0, "prazo_dias": 2, "fonte": "https://www.mercadolivre.com.br/coxinha/p/MLB123456789"}]}]})
        S.search_items(["Coxinha da asa"])
        self.assertIsNone(S.SEARCH["erro"])
        self.assertEqual(len(ha.ai_calls), 1)
        ins = ha.ai_calls[0]["instructions"]
        self.assertIn("1) Coxinha da asa", ins)
        self.assertIn("Onde procurar: nenhuma loja física; e online em", ins, "só o online: as lojas físicas já têm preço")
        self.assertIn('"categoria" é "online"', ins)
        item_list = {i["produto"]: i for i in S.read_json(S.OFFERS)["lista"]}
        self.assertEqual({k: S.total_value(v) for k, v in item_list["Coxinha da asa"]["precos"].items()},
                         {"merc-giassi": 21.9, "merc-angeloni": 21.9, "onli-mercado-livre": 24.9})
        # sem a aba Online: a IA não é chamada (os sites bastam)
        self.config(categorias=["mercados"], lista=ITEM_LIST)
        S.search_items(["Coxinha da asa"])
        self.assertEqual(len(ha.ai_calls), 1)
        # a IA falha: o aviso diz que o item ficou só com os sites
        self.config(categorias=["mercados", "online"], lista=ITEM_LIST)
        ha.ai_answers("os itens sem preço", Err(500, "boom"))
        ha.ai_rules.insert(0, ha.ai_rules.pop())
        S.search_items(["Coxinha da asa"])
        self.assertTrue(S.SEARCH["avisos"][0].startswith("Coxinha da asa ficou só com os preços dos sites das lojas: "), S.SEARCH["avisos"])

    def test_sem_categoria_valida(self):
        S = self.S
        self.config(categorias=["nada"], lista=[{"produto": "Pilha AA"}])
        S.search_items(["Pilha AA"])
        self.assertEqual(S.SEARCH["erro"], "Ligue mercados, farmácias, pet shops ou lojas online em Mais › Lojas.")

    def test_a_ia_falha_e_os_sites_respondem(self):
        S, ha = self.S, self.ha
        self.config(categorias=["mercados"], lista=[{"produto": "Abacaxi pérola"}, {"produto": "Café Pilão 500 g"}])
        ha.ai_answers("os itens sem preço", Err(500, "boom"))
        S.search_items(["Abacaxi pérola"])
        self.assertIsNone(S.SEARCH["erro"], "os sites responderam: não é erro da busca")
        self.assertEqual(S.SEARCH["avisos"], ["Não achei preço para Abacaxi pérola nos sites das lojas, e a IA recusou o pedido. Resposta dela: «boom»."], "o aviso diz que a IA falhou")
        S.search_items(["Café Pilão 500 g"])  # só o Giassi tem: 1 preço, e a IA falha
        self.assertEqual(S.SEARCH["avisos"], ["Café Pilão 500 g ficou só com os preços dos sites das lojas: a IA recusou o pedido. Resposta dela: «boom»."])
        item_list = {i["produto"]: i for i in S.read_json(S.OFFERS)["lista"]}
        self.assertEqual({k: S.total_value(v) for k, v in item_list["Café Pilão 500 g"]["precos"].items()}, {"merc-giassi": 19.9}, "o preço do site fica")
        ha.ai_answers("os itens sem preço", Err(429, "quota"), times=2)
        ha.ai_rules.insert(0, ha.ai_rules.pop())
        S.search_items(["Café Pilão 500 g"])
        self.assertEqual(S.SEARCH["avisos"], ["Café Pilão 500 g ficou só com os preços dos sites das lojas: a IA chegou ao limite de uso por agora. "
                                             "Tente de novo mais tarde."])

    def test_nada_achado_e_erros(self):
        S, ha = self.S, self.ha
        self.config(categorias=["mercados"], lista=[{"produto": "Abacaxi pérola"}])
        ha.ai_answers("os itens sem preço", {"lista": []}, times=1)
        S.search_items(["Abacaxi pérola"])
        self.assertEqual(S.SEARCH["avisos"], ['Não achei preço para Abacaxi pérola. Tente com marca e tamanho, por exemplo "Detergente Ypê 500 ml".'])
        ha.ai_answers("os itens sem preço", Err(500, "boom"))
        S.search_items(["Coxinha da asa"])  # os sites acham: o erro da IA não conta
        self.assertIsNone(S.SEARCH["erro"])
        self.stores.regions.clear()  # nenhum site responde (e a região guardada por 6 horas sai)
        S._regions.clear()
        S.search_items(["Abacaxi pérola"])
        self.assertIn(S.SEARCH["erro"], ("A IA recusou o pedido. Resposta dela: «boom».", S.NOT_EVEN_AI_REPLIED + "a IA recusou o pedido. Resposta dela: «boom»."), "a IA falhou e nenhum site respondeu: erro")
        self.config(usar_ia=False, categorias=["mercados"], lista=[{"produto": "Abacaxi pérola"}])
        n = len(ha.ai_calls)
        S.search_items(["Abacaxi pérola"])
        self.assertEqual(len(ha.ai_calls), n, "IA desligada: só os sites")
        self.config(cep="", lista=[])
        S.search_items(["x"])
        self.assertEqual(S.SEARCH["erro"], "Salve o CEP em Configurações › Casa antes de buscar.")


class SearchEdges(Scenario):
    """O que não pode derrubar a busca: o mapa que quebra, o folheto das lojas novas que falha (ou que traz preço),
    o encarte automático que falha ou vem vazio, a busca dos itens sem preço que falha, a resposta estranha da busca
    focada, o online só pela Shopee e o erro inesperado."""

    def setUp(self):
        super().setUp()
        self.config(raio_km=5, categorias=["mercados"], lista=ITEM_LIST[:2], opcoes={"itens_sem_preco": False})

    def test_mapa_que_quebra(self):
        S, ha = self.S, self.ha
        ha.ai_answers(("Pesquisar preços", "de supermercados, hipermercados"), groceries_page)
        S.map_stores = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("overpass fora"))
        S.fetch()
        self.assertIsNone(S.SEARCH["erro"])
        self.assertIn("mapa: overpass fora", self.log)
        self.assertEqual(S.read_json(S.OFFERS)["categorias"][0]["id"], "mercados")

    def test_folheto_das_lojas_novas(self):
        S, ha = self.S, self.ha
        ha.ai_answers(("Pesquisar preços", "de supermercados, hipermercados"), groceries_page)
        S.search_flyers = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("kimbino fora"))
        S.fetch()
        self.assertIsNone(S.SEARCH["erro"])
        self.assertEqual(self.log.count("folhetos: kimbino fora"), 2, "o dos sites e o das lojas que a busca achou")
        result = S.flyer_result

        def flyers(cfg, stores, only_stored=False):
            if not any(l["nome"] == "Mercado Mar" for l in stores):
                return [], {}
            r = result({"nome": "Mercado Mar", "categoria": "mercados"}, {"url": "https://f/1", "ate": "2099-01-01"},
                          {"ofertas": [{"produto": "Café Pilão Tradicional 500 g", "preco": 14.5}], "lista": []}, cfg)
            return [r], {"mar": {"loja": "Mercado Mar", "fonte": "Kimbino", "ofertas": 1}}
        S.search_flyers = flyers
        S.write_json(S.OFFERS, {})  # a Mercado Mar ainda não estava no resultado: só a busca na web a acha
        S.fetch()
        of = S.read_json(S.OFFERS)
        coffee = next(i for i in of["lista"] if i["produto"] == "Café Pilão 500 g")
        self.assertEqual(S.total_value(coffee["precos"]["merc-mercado-mar"]), 14.5, "o folheto da loja que a busca achou vale mais que a busca na web")
        self.assertEqual([x["loja"] for x in of["relatorio"]["folhetos"]], ["Mercado Mar"])

    def test_encarte_automatico_que_falha_ou_vem_vazio(self):
        S, ha = self.S, self.ha
        resp = groceries_page(None)
        resp["lojas"] += [{"rede": "Loja Erro", "distancia_km": 1.0, "site": "https://erro.com.br/ofertas"},
                          {"rede": "Loja Vazia", "distancia_km": 1.5, "site": "https://vazia.com.br/"}]
        ha.ai_answers(("Pesquisar preços", "de supermercados, hipermercados"), resp)

        def circular(store, cfg):
            if store["nome"] == "Loja Erro":
                raise S.SearchError("não achei o encarte no site")
            return category("mercados", [("merc-loja-vazia", "Loja Vazia", 1.5)]), {}
        S.read_flyer = circular
        S.fetch()
        self.assertIsNone(S.SEARCH["erro"])
        market = S.read_json(S.OFFERS)["categorias"][0]
        names = {r["id"]: r["nome"] for r in market["redes"]}
        without = sorted(names[l["rede"]] for l in market["lojas"] if l.get("site_sem_encarte"))
        self.assertEqual(without, ["Loja Erro", "Loja Vazia"], "não tenta de novo como se tivesse encarte")
        self.assertIn("encarte automático de Loja Erro: não achei o encarte no site", self.log)

    def test_itens_sem_preco_que_falham(self):
        S, ha = self.S, self.ha
        self.config(categorias=["mercados"], lista=ITEM_LIST)
        ha.ai_answers(("Pesquisar preços", "de supermercados, hipermercados"), groceries_page)
        ha.ai_answers("os itens sem preço", Err(500, "falhou"))
        S.fetch()
        self.assertIsNone(S.SEARCH["erro"])
        self.assertIn("Dipirona 500 mg", S.read_json(S.OFFERS)["relatorio"]["sem_preco"])
        self.assertTrue(any(m.startswith("busca dos itens sem preço: A IA recusou o pedido. Resposta dela: «falhou».") for m in self.log))

    def test_resposta_estranha_da_busca_focada(self):
        S, ha = self.S, self.ha
        ha.ai_answers("os itens sem preço", {"lista": ["x", {"item": 1, "precos": ["y", {"rede": "Mercado X", "preco": 5}, {"rede": "Amazon", "preco": 6, "frete": 0}]}]})
        out = S.focused_search(self.config(categorias=["online"]), ["Leite"], ["online"])
        self.assertEqual([c["id"] for c, _ in out], ["online"], "o preço de loja física fica de fora quando só tem online")
        self.assertEqual(list(out[0][1]["Leite"]["precos"]), ["onli-amazon"])

    def test_online_so_pela_shopee(self):
        S, ha = self.S, self.ha
        S.write_secrets({"shopee": {"app_id": "1", "secret": "s"}})
        self.stores.route_list["/shopee"] = lambda p: {"data": {"productOfferV2": {"nodes": [
            {"productName": "Café Pilão Tradicional 500g", "priceMin": "17.9", "ratingStar": "4.9", "productLink": "https://shopee.com.br/cafe"}]}}}
        self.config(categorias=["online"], lista=ITEM_LIST[1:2], opcoes={"itens_sem_preco": False},
                    online={"marketplaces": ["shopee"], "mercados_entrega": False})
        S.fetch()
        self.assertIsNone(S.SEARCH["erro"])
        self.assertEqual(ha.ai_calls, [], "só a Shopee, que já veio pela API")
        coffee = S.read_json(S.OFFERS)["lista"][0]
        self.assertEqual(list(coffee["precos"]), ["onli-shopee"])

    def test_online_so_pelo_aliexpress(self):
        """O AliExpress marcado e pela API: a IA não procura nele; o relatório conta os preços achados pela API."""
        S, ha = self.S, self.ha
        S.write_secrets({"aliexpress": {"app_key": "1", "secret": "s"}})
        self.stores.route_list["/aliexpress"] = lambda p: {"aliexpress_affiliate_product_query_response": {"resp_result": {"resp_code": 200, "result": {"products": {"product": [
            {"product_title": "Café Pilão Tradicional 500g", "target_sale_price": "21.90", "target_sale_price_currency": "BRL", "evaluate_rate": "95%",
             "product_detail_url": "https://pt.aliexpress.com/item/1005001.html"}]}}}}}
        self.config(categorias=["online"], lista=ITEM_LIST[1:2], opcoes={"itens_sem_preco": False},
                    online={"marketplaces": ["aliexpress"], "mercados_entrega": False})
        S.fetch()
        self.assertIsNone(S.SEARCH["erro"])
        self.assertEqual(ha.ai_calls, [], "só o AliExpress, que já veio pela API")
        of = S.read_json(S.OFFERS)
        self.assertEqual(list(of["lista"][0]["precos"]), ["onli-aliexpress"])
        self.assertEqual(of["relatorio"]["aliexpress"], 1)

    def test_encarte_por_foto_mandado_durante_a_busca_fica(self):
        """A revisão: o encarte por foto lido enquanto a busca roda (blend_result com a trava) ficava no ofertas.json até
        a busca gravar o resultado dela por cima, sem ele. Agora a busca junta o que chegou nesse meio tempo."""
        import base64
        S, ha = self.S, self.ha
        self.config(categorias=["mercados"], lista=ITEM_LIST[:2], opcoes={"itens_sem_preco": False})
        ha.ai_answers(("Ler os encartes", "Mercado Solaris"), {"validade": "2099-01-10", "ofertas": [{"produto": "Picanha kg", "preco": 59.9, "unidade": "kg"}],
                                                  "lista": [{"item": 2, "base": {"quantidade": 500, "unidade": "g"}, "precos": [{"preco": 15.98}]}]})
        photo = "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8\xff\xe0" + b"\0" * 64).decode()

        def groceries(body):
            job = S.flyer_starts({"imagens": [photo], "loja": "Mercado Solaris", "categoria": "mercados"})
            self.waits(lambda: S.READINGS[job]["status"] != "lendo", msg="o encarte não terminou")
            self.assertEqual(S.READINGS[job]["status"], "pronto")
            return groceries_page(body)
        ha.ai_answers(("Pesquisar preços", "de supermercados, hipermercados"), groceries)
        S.fetch()
        self.assertIsNone(S.SEARCH["erro"])
        of = S.read_json(S.OFFERS)
        market = next(c for c in of["categorias"] if c["id"] == "mercados")
        self.assertIn("Mercado Solaris", [r["nome"] for r in market["redes"]])
        self.assertIn("Picanha kg", [o["produto"] for o in market["ofertas"]])
        self.assertEqual(next(i for i in of["lista"] if i["produto"] == "Café Pilão 500 g")["precos"]["merc-mercado-solaris"], 15.98)
        self.assertIn("merc-mercado-mar", next(i for i in of["lista"] if i["produto"] == "Coxinha da asa")["precos"], "o da busca também fica")
        self.assertEqual(S._BLENDS_IN_SEARCH, [], "o que foi juntado não fica para a próxima busca")

    def test_erro_inesperado(self):
        S, ha = self.S, self.ha
        ha.ai_answers(("Pesquisar preços", "de supermercados, hipermercados"), groceries_page)
        S.merge_categories = lambda *a: (_ for _ in ()).throw(RuntimeError("juntar quebrou"))
        S.write_vocab = lambda: (_ for _ in ()).throw(OSError("disco cheio"))
        S.fetch()
        self.assertEqual((S.SEARCH["erro"], S.SEARCH["rodando"], S.SEARCH["etapa"]), ("A busca falhou. Tente de novo.", False, None))
        self.assertIn("A busca falhou. Tente de novo. (juntar quebrou)", self.log, "1.144.0: o texto do programa só no Registro")

    def test_erro_inesperado_na_busca_de_itens(self):
        S = self.S
        S.search_scripts = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("sites quebrou"))
        S.write_vocab = lambda: (_ for _ in ()).throw(OSError("disco cheio"))
        S.search_items(["Leite"])
        self.assertEqual((S.SEARCH["erro"], S.SEARCH["rodando"]), ("A busca falhou. Tente de novo.", False))
        self.assertIn("A busca falhou. Tente de novo. (sites quebrou)", self.log)

    def test_busca_na_web_falha_mas_o_encarte_cadastrado_vale(self):
        S, ha = self.S, self.ha
        self.stores.regions.clear()
        S._regions.clear()
        self.config(raio_km=5, categorias=["mercados"], lista=ITEM_LIST[1:2], opcoes={"itens_sem_preco": False},
                    lojas={"adicionar": [{"nome": "Mercado do Bairro, Centro", "categoria": "mercados", "site": "https://bairro.com.br/ofertas"}]})
        ha.ai_answers(("Pesquisar preços", "de supermercados, hipermercados"), Err(500, "falhou"))
        result = S.flyer_result
        S.read_flyer = lambda store, cfg: result(dict(store, site=None), {"url": store["site"], "ate": "2099-01-01"},
                                                    {"ofertas": [{"produto": "Café Pilão Tradicional 500 g", "preco": 15.9}], "lista": []}, cfg)
        S.fetch()
        self.assertIsNone(S.SEARCH["erro"], "o encarte salva a busca")
        self.assertEqual([c["nome"] for c in S.SEARCH["falhou"]], ["Mercados"])
        of = S.read_json(S.OFFERS)
        self.assertEqual([r["nome"] for r in of["categorias"][0]["redes"]], ["Mercado do Bairro"])
        self.assertEqual(S.total_value(of["lista"][0]["precos"]["merc-mercado-do-bairro"]), 15.9)
