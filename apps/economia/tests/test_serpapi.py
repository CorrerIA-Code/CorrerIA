"""SerpApi (Amazon Brasil, Google Shopping Brasil e Mercado Livre): busca de preços pela API, cota mensal, cache e rotas."""
import http.client
import http.server
import json
import os
import re
import threading
import time
import unittest
import unittest.mock

from support import APP, Scenario, category
import facade
from test_api_flows import Server


class SerpApiTests(Scenario):
    def setUp(self):
        super().setUp()
        self.S.write_secrets({"serpapi": {"key": "chave-serpapi", "amazon": True, "shopping": True}})

    def test_estado_cep_e_frete(self):
        S = self.S
        self.assertEqual(S.serpapi_cep({"cep": "01001000"}), "01001-000")
        self.assertIsNone(S.serpapi_cep({"cep": "123"}))
        self.assertEqual(S._serpapi_shipping([], prime=True, has_prime=True), 0)
        self.assertEqual(S._serpapi_shipping(["Frete GRÁTIS"], prime=False, has_prime=False), 0)
        # O grátis com condição não é frete de R$ 79 nem grátis: só se vê no carrinho
        for t in (["Frete grátis em pedidos acima de R$ 79"], ["Entrega GRÁTIS: sáb., 27 de dez. em compras a partir de R$ 79"],
                  "Frete grátis na sua primeira compra", "FREE delivery Fri, Jan 2 on $35 of items shipped by Amazon"):
            self.assertEqual(S._serpapi_shipping(t), "carrinho", t)
        # e sem a palavra frete, o R$ também é o da compra mínima
        for t in ("Grátis em pedidos acima de R$ 79", "Grátis a partir de R$ 199", "Entrega gratuita em pedidos acima de R$ 79"):
            self.assertEqual(S._serpapi_shipping(t), "carrinho", t)
        self.assertEqual(S._serpapi_shipping("Entrega gratuita"), 0)
        # o frete dito ao lado da condição continua sendo o frete
        for t, v in (("Frete R$ 12,90 ou grátis acima de R$ 79", 12.9), ("Entrega por R$ 9,90. Devolução em até 30 dias", 9.9),
                     ("Frete R$ 12,90. Retire hoje na loja", 12.9), ("Em compras de R$ 100, frete de R$ 7,50", 7.5)):
            self.assertEqual(S._serpapi_shipping(t), v, t)
        self.assertEqual(S._serpapi_shipping("Frete R$ 12,90"), 12.9)
        self.assertEqual(S._serpapi_shipping("Entrega em 3 dias"), "carrinho")
        self.assertEqual(S._shopping_store("Amazon.com.br"), "Amazon")
        self.assertEqual(S._shopping_store("Magazine Luiza"), "Magalu")
        self.assertEqual(S._shopping_store("Droga Raia"), "Droga Raia")
        self.assertEqual(S._shopping_store(""), "")

    def test_conta_testar_e_erros(self):
        S, lj = self.S, self.stores
        lj.route_list["/serpapi/account"] = lambda p: {
            "searches_per_month": 250, "this_month_usage": 12, "total_searches_left": 238, "plan_renewal_date": "2027-01-16"
        }
        r = S.testar_serpapi()
        self.assertTrue(r["ok"])
        self.assertIn("12 de 250", r["msg"])
        self.assertEqual(r["cota"]["restam"], 238)
        self.assertEqual(S.serpapi_status()["cota"]["usadas"], 12)

        # o mês do plano virou sem ninguém testar a chave: a conta recomeça, e as buscas seguintes contam no mês novo
        with unittest.mock.patch.object(S, "today_br", lambda: "2026-12-31"):
            S.write_json(S.SERPAPI_CACHE, {"_conta": {"mes": 250, "usadas": 250, "restam": 0, "renova": "2027-01-31"}})
            self.assertEqual(S.serpapi_status()["cota"]["restam"], 0, "ainda no mês dele")
        for day, renews in (("2027-01-31", "2027-02-28"), ("2027-02-10", "2027-02-28"), ("2027-03-31", "2027-04-30"), ("2028-01-01", "2028-01-31")):
            with unittest.mock.patch.object(S, "today_br", lambda d=day: d):
                c = S.serpapi_status()["cota"]
                self.assertEqual((c["usadas"], c["restam"], c["renova"]), (0, 250, renews), day)
        with unittest.mock.patch.object(S, "today_br", lambda: "2027-02-10"):
            lj.route_list["/serpapi"] = lambda p: {"organic_results": []}
            S.serpapi_search({"engine": "amazon"}, cache_key="x")
            S.serpapi_search({"engine": "amazon"}, cache_key="y")
            c = S.serpapi_status()["cota"]
            self.assertEqual((c["usadas"], c["restam"]), (2, 248))

        # fallback plan_searches_left sem this_month_usage e sem saldo
        lj.route_list["/serpapi/account"] = lambda p: {"searches_per_month": 250, "plan_searches_left": 0}
        r = S.testar_serpapi()
        self.assertFalse(r["ok"])
        self.assertIn("acabaram", r["msg"])

        # sem o que resta: a conta sai do limite e das usadas, também a que uma versão anterior guardou sem ela
        lj.route_list["/serpapi/account"] = lambda p: {"searches_per_month": 250, "this_month_usage": 249}
        r = S.testar_serpapi()
        self.assertEqual((r["ok"], r["cota"]["restam"], S.serpapi_status()["cota"]["restam"]), (True, 1, 1))
        self.assertIn("(resta 1)", r["msg"])
        S.write_json(S.SERPAPI_CACHE, {"_conta": {"mes": 100, "usadas": 130, "restam": None}})
        self.assertEqual(S.serpapi_status()["cota"]["restam"], 0)
        # só o limite: sem as usadas e sem o que resta, a tela não recebe a conta (não diz «restam 0»)
        S.serpapi.forget_answers()
        lj.route_list["/serpapi/account"] = lambda p: {"searches_per_month": 250}
        self.assertTrue(S.testar_serpapi()["ok"])
        self.assertNotIn("cota", S.serpapi_status())

        # resposta sem mes
        lj.route_list["/serpapi/account"] = lambda p: {"account_status": "Active"}
        self.assertTrue(S.testar_serpapi()["ok"])

        # erros HTTP e JSON
        for code_id, excerpt in ((401, "recusou a chave"), (429, "limite"), (500, "não respondeu")):
            lj.route_list["/serpapi/account"] = lambda p, c=code_id: (c, {"error": "falha"})
            r = S.testar_serpapi()
            self.assertFalse(r["ok"])
            self.assertIn(excerpt, r["msg"])
        for msg_e, excerpt in (("Invalid API key", "recusou a chave"), ("Your account has run out of searches", "limite"), ("Engine indisponível", "recusou a consulta")):
            lj.route_list["/serpapi/account"] = lambda p, m=msg_e: {"error": m}
            r = S.testar_serpapi()
            self.assertFalse(r["ok"])
            self.assertIn(excerpt, r["msg"])

        # erro de conexão e sem chave
        old = S.SERPAPI_ACCOUNT
        S.SERPAPI_ACCOUNT = "http://127.0.0.1:1/fora"
        try:
            self.assertFalse(S.testar_serpapi()["ok"])
        finally:
            S.SERPAPI_ACCOUNT = old
        S.write_secrets({})
        self.assertFalse(S.testar_serpapi()["ok"])
        with self.assertRaises(S.SerpApiError):
            S.serpapi_search({"engine": "amazon"})

    def test_amazon_prime_cache_e_mkts_online(self):
        S, lj = self.S, self.stores
        lj.route_list["/serpapi/account"] = lambda p: {"searches_per_month": 250, "this_month_usage": 5, "total_searches_left": 245}
        S.testar_serpapi()
        calls = []

        def serp(p):
            calls.append(p.query)
            return {
                "organic_results": [
                    {"asin": "B012345678", "title": "Café Pilão Tradicional 500 g", "extracted_price": 17.90,
                     "extracted_old_price": 22.90, "rating": 4.7, "prime": True, "link_clean": "https://www.amazon.com.br/dp/B012345678/"},
                    {"asin": "B099999999", "title": "Café Pilão Tradicional 500 g", "extracted_price": 15.00,
                     "rating": 3.2, "prime": False},  # nota baixa: descartado
                    {"asin": "B088888888", "title": "Café Pilão Tradicional 1 kg", "extracted_price": 33.90,
                     "rating": 4.8, "prime": False, "delivery": ["Entrega em 4 dias"]},
                ]
            }

        lj.route_list["/serpapi"] = serp
        cfg = self.config(categorias=["online"], lista=[{"produto": "Café Pilão 500 g"}],
                          online={"marketplaces": ["mercadolivre", "amazon"], "assinaturas": ["prime"]})
        self.assertEqual(S.online_mkts(cfg), [], "a Amazon e o Mercado Livre saem da IA quando vêm pela API")

        res = S.search_serpapi_store("amazon", cfg)
        self.assertEqual(len(res), 1)
        cat, partial = res[0]
        self.assertEqual(calls[0]["amazon_domain"], ["amazon.com.br"])
        self.assertEqual(calls[0]["language"], ["pt_BR"])
        self.assertEqual(calls[0]["delivery_zip"], ["01001-000"])
        ent = partial["Café Pilão 500 g"]
        self.assertEqual(ent["precos"]["onli-amazon"]["preco"], 17.9)
        self.assertEqual(ent["precos"]["onli-amazon"]["frete"], 0, "Prime dá frete grátis")
        self.assertEqual(ent["links"]["onli-amazon"], "https://www.amazon.com.br/dp/B012345678/")
        self.assertEqual(ent["vistos"]["onli-amazon"]["via"], "api")
        self.assertEqual(len(ent["tamanhos"]), 1)
        self.assertTrue(ent["tamanhos"][0].get("carrinho"), "item sem Prime fica + frete")
        self.assertEqual(len(cat["ofertas"]), 1, "old_price vira oferta")
        # cota atualizada localmente
        self.assertEqual(S.serpapi_status()["cota"]["usadas"], 6)
        self.assertEqual(S.serpapi_status()["cota"]["restam"], 244)

        # segunda chamada usa o cache (não faz novo pedido HTTP)
        S.search_serpapi_store("amazon", cfg)
        self.assertEqual(len(calls), 1)

        # desmarcada em Online não consulta
        cfg_off = self.config(categorias=["online"], lista=[{"produto": "Café Pilão 500 g"}],
                              online={"marketplaces": ["mercadolivre"]})
        self.assertEqual(S.search_serpapi_store("amazon", cfg_off), [])

        # cache sem cache_key e corte do cache no limite
        S.serpapi_answers.MOST = 1
        S.serpapi_search({"engine": "amazon", "k": "leite"}, cache_key="k2")
        S.serpapi_search({"engine": "amazon", "k": "leite"})
        self.assertEqual((list(S.read_json(S.SERPAPI_CACHE, {})), len(os.listdir(S.serpapi_answers.ANSWERS))), (["_conta"], 1))

    def test_google_shopping_e_prioridade_em_busca_scripts(self):
        S, lj = self.S, self.stores
        self.offers({"categorias": [category("farmacias", [("farm-droga-raia", "Droga Raia", 0.9)])]})

        def serp(p):
            eng = (p.query.get("engine") or [""])[0]
            if eng == "google_shopping":
                return {
                    "shopping_results": [
                        {"title": "Protetor Solar Facial FPS 50 40 g", "extracted_price": 62.90, "extracted_old_price": 74.90,
                         "source": "Droga Raia", "rating": 4.8, "product_link": "https://www.drogaraia.com.br/protetor"},
                        {"title": "Protetor Solar Facial FPS 50 40 g", "extracted_price": 59.90,
                         "source": "Mercado Livre", "rating": 4.7, "delivery": "Frete grátis",
                         "product_link": "https://www.mercadolivre.com.br/protetor"},
                        {"title": "Protetor Solar Facial FPS 50 40 g", "extracted_price": 65.00,
                         "source": "Amazon.com.br", "rating": 4.9, "product_link": "https://www.amazon.com.br/dp/B000000001/"},
                        {"title": "Protetor Solar Facial FPS 50 40 g", "extracted_price": 50.00,
                         "source": "Magalu", "rating": 4.8},  # fora dos marketplaces ativos
                        {"title": "Protetor Solar Facial FPS 50 40 g", "extracted_price": 45.00,
                         "source": "Loja Desconhecida", "rating": 4.8},  # fora das lojas acompanhadas
                    ]
                }
            return {
                "organic_results": [
                    {"asin": "B000000002", "title": "Protetor Solar Facial FPS 50 40 g", "extracted_price": 54.90,
                     "rating": 4.9, "prime": True, "link_clean": "https://www.amazon.com.br/dp/B000000002/"},
                ]
            }

        lj.route_list["/serpapi"] = serp
        cfg = self.config(categorias=["farmacias", "online"], lista=[{"produto": "Protetor Solar Facial FPS 50 40 g"}],
                          online={"marketplaces": ["mercadolivre", "amazon"], "assinaturas": ["prime"]},
                          lojas={"adicionar": [{"nome": "Drogaria Exemplo", "categoria": "farmacias"}], "ignorar": ["ignora"]})
        res, rel, already = S.search_scripts(cfg, ["farmacias", "online"], read_flyers=False)
        self.assertEqual(rel.get("google_shopping"), 2)
        self.assertEqual(rel.get("amazon"), 1)
        self.assertIn("Amazon", already.get("online") or [])
        self.assertIn("Droga Raia", already.get("farmacias") or [])
        together = S.merge_categories([p for _, p in res])
        ent = together["Protetor Solar Facial FPS 50 40 g"]
        # Amazon direto prevalece sobre Google Shopping
        self.assertEqual(ent["precos"]["onli-amazon"]["preco"], 54.9)
        self.assertEqual(ent["precos"]["onli-mercado-livre"]["preco"], 59.9)
        self.assertEqual(ent["precos"]["onli-mercado-livre"]["frete"], 0)
        self.assertEqual(ent["precos"]["farm-droga-raia"]["preco"], 62.9)
        self.assertNotIn("onli-magalu", ent["precos"])

        # erros durante a busca interrompem o laço sem travar
        S.serpapi.forget_answers()
        lj.route_list["/serpapi"] = lambda p: {"error": "Your account has run out of searches"}
        self.assertEqual(S.search_serpapi_store("amazon", cfg), [])
        self.assertEqual(S.search_serpapi_shopping(cfg, ["online"]), [])
        lj.route_list["/serpapi"] = lambda p: {"error": "Erro pontual"}
        self.assertEqual(S.search_serpapi_store("amazon", cfg), [])
        self.assertEqual(S.search_serpapi_shopping(cfg, ["online"]), [])

    def test_a_chave_recusada_no_meio_de_uma_busca(self):
        """Conta como a recusada no Testar agora; o preço que veio na busca seguinte tira."""
        S, lj = self.S, self.stores
        S.write_secrets({"serpapi": {"key": "k"}})
        cfg = {"categorias": ["online"], "online": {"marketplaces": ["amazon"]}, "lista": [{"produto": COFFEE}]}
        lj.route_list["/serpapi"] = lambda p: {"error": "Invalid API key. Your API key should be here: https://exemplo"}
        self.assertEqual(S.search_serpapi_store("amazon", cfg), [])
        self.assertEqual(S.serpapi_status()["recusada"], "O SerpApi recusou a chave. Confira em serpapi.com.")
        lj.route_list["/serpapi"] = lambda p: {"error": "Your account has run out of searches."}
        S.search_serpapi_store("amazon", cfg)
        self.assertIn("recusada", S.serpapi_status(), "acabar o limite não diz nada da chave")
        lj.route_list["/serpapi"] = lambda p: {"organic_results": [{"asin": "B012345678", "title": "Café Pilão Tradicional 500g", "extracted_price": 21.0, "rating": 4.8}]}
        self.assertEqual(len(S.search_serpapi_store("amazon", cfg)), 1)
        self.assertNotIn("recusada", S.serpapi_status())

    def test_as_cotas_com_a_chave_do_serpapi(self):
        """O economia_cotas do CorrerIA quebrava com a chave do SerpApi guardada."""
        S, lj = self.S, self.stores
        S.write_secrets({"serpapi": {"key": "k"}})
        quotas = lambda: {x["nome"]: (x["usadas"], x["limite"], x["restam"]) for x in json.loads(S.use_tool("cotas", {}))["apis"]}
        lj.route_list["/serpapi/account"] = lambda p: (500, {"erro": 1})
        self.assertEqual(quotas(), {"SerpApi": (None, None, None)})
        lj.route_list["/serpapi/account"] = lambda p: {"searches_per_month": 250, "this_month_usage": 3, "total_searches_left": 247}
        self.assertEqual(quotas(), {"SerpApi": (3, 250, 247)})
        lj.route_list["/serpapi/account"] = lambda p: (500, {"erro": 1})
        self.assertEqual(quotas(), {"SerpApi": (3, 250, 247)}, "sem resposta agora, a última conta")

    def test_cotas_brave_e_google(self):
        S, lj = self.S, self.stores
        S.write_secrets({"brave": {"key": "b-k"}, "google": {"key": "g-k"}})
        lj.route_list["/brave"] = lambda p: (200, {"web": {"results": [{"url": "https://www.giassi.com.br", "title": "Giassi"}]}},
                                        "application/json", {"X-RateLimit-Limit": "1, 2000", "X-RateLimit-Remaining": "0, 1985"})
        lj.route_list["/google/nearby"] = lambda p: {"places": [{"id": "1", "displayName": {"text": "Farmácia Exemplo"},
                                                            "types": ["pharmacy"], "location": {"latitude": -23.504, "longitude": -46.65}}]}
        r_b = S.testar_brave()
        self.assertTrue(r_b["ok"])
        self.assertEqual(r_b["cota"], {"limite": 2000, "restam": 1985, "usadas": 15})
        r_g = S.testar_google()
        self.assertTrue(r_g["ok"])
        self.assertGreaterEqual(r_g["cota"]["usadas"], 1)
        self.assertEqual(S.read_quota("brave")["usadas"], 15)
        self.assertGreaterEqual(S.read_quota("google")["usadas"], 1)
        quotas = json.loads(S.use_tool("cotas", {}))
        self.assertEqual(quotas["app"], "EconomIA")
        self.assertEqual({x["nome"] for x in quotas["apis"]}, {"Brave Search", "Google (Procurar lojas)", "Google (Achar endereços)", "Google (Caminho de carro)", "Google (Distância até as lojas)"})
        self.assertNotIn("b-k", str(quotas))
        self.assertNotIn("g-k", str(quotas))
        # o plano de hoje não tem limite de buscas por mês (0): só conta as de aqui, e o limite do plano de antes sai
        lj.route_list["/brave"] = lambda p: (200, {"web": {"results": []}}, "application/json", {"X-RateLimit-Limit": "50, 0", "X-RateLimit-Policy": "50;w=1, 0;w=2592000", "X-RateLimit-Remaining": "49, 0"})
        self.assertEqual(S.testar_brave()["cota"], {"usadas": 16})
        brave = next(x for x in json.loads(S.use_tool("cotas", {}))["apis"] if x["nome"] == "Brave Search")
        self.assertEqual((brave["usadas"], brave["limite"], brave["restam"], brave["real"]), (16, None, None, False))
        lj.route_list["/brave"] = lambda p: (402, {"error": {"code": "CREDIT_EXHAUSTED"}})
        self.assertEqual(S.testar_brave(), {"ok": False, "msg": "O crédito do mês no Brave acabou. Confira em api-dashboard.search.brave.com."})

    def test_o_limite_do_brave_vem_do_cabecalho(self):
        def quota(limit, remaining, policy=None):
            return self.S.brave_month_quota({k: v for k, v in (("X-RateLimit-Limit", limit), ("X-RateLimit-Remaining", remaining), ("X-RateLimit-Policy", policy)) if v is not None})
        self.assertEqual(quota("1, 2000", "0, 1985", "1;w=1, 2000;w=2678400"), (2000, 1985))
        self.assertEqual(quota("1, 2000", "0, 0"), (2000, 0), "sem o prazo de cada um, o segundo é o do mês")
        self.assertEqual(quota("50, 1000, 100", "49, 990, 99", "50;w=1, 1000;w=2419200, 100;w=1"), (1000, 990), "o terceiro é o da organização, por segundo")
        for none in (("50, 0", "49, 0", "50;w=1, 0;w=2592000"), ("50", "49", "50;w=1"), ("50", "49"), (None, None), ("50, 1000", "49"), ("x", "y", "z")):
            self.assertEqual(quota(*none), (None, None), none)


COFFEE = "Café Pilão 500 g"


CODES = {"novo": "ITEM_CONDITION:2230284", "usado": "ITEM_CONDITION:2230581"}


def know_the_codes(S):
    """Os códigos de novo e de usado já perguntados neste mês (shared/tests/test_mercado_livre_condition.py prova a pergunta)."""
    S.write_json(S.ML_CONDITIONS.path, {**CODES, "em": time.time()})


def announcement(title, price_value, link="", **more):
    """Um anúncio do Mercado Livre como o SerpApi manda (o organic_results do engine=mercado_libre)."""
    return dict({"position": 1, "title": title, "link": link or "https://www.mercadolivre.com.br/cafe-pilao/p/MLB19000001#polycard_client=search-nordic&position=1",
                 "product_id": "MLB19000001", "price": {"raw": f"R$ {price_value:.2f}".replace(".", ","), "extracted": price_value, "currency": "R$"}}, **more)


class MercadoLivreViaSerpApi(Scenario):
    """O Mercado Livre pelo SerpApi, sem o cadastro de desenvolvedor."""

    def setUp(self):
        super().setUp()
        self.S.write_secrets({"serpapi": {"key": "chave-serpapi", "amazon": False, "shopping": False, "ml": True}})
        know_the_codes(self.S)
        self.requests = []
        self.ads = []

        def serp(p):
            self.requests.append(p.query)
            return {"organic_results": self.ads}
        self.stores.route_list["/serpapi"] = serp

    def cfg(self, mkts=("mercadolivre", "amazon"), **kw):
        return self.config(**dict({"categorias": ["online"], "lista": [{"produto": COFFEE}], "online": {"marketplaces": list(mkts)}}, **kw))

    def test_de_inicio_so_com_as_outras_duas(self):
        S = self.S
        for kept, turns_on in (({}, True), ({"amazon": True, "shopping": True}, True), ({"amazon": False, "shopping": True}, False),
                               ({"amazon": True, "shopping": False}, False), ({"amazon": False, "shopping": False, "ml": True}, True),
                               ({"amazon": True, "shopping": True, "ml": False}, False)):
            with self.subTest(kept):
                S.write_secrets({"serpapi": dict(kept, key="k")})
                self.assertEqual((S.serpapi_ml_option(), S.serpapi_status()["ml"], S.serpapi_ml_enabled(self.cfg())), (turns_on, turns_on, turns_on))
        self.assertFalse(S.serpapi_ml_enabled(self.cfg(mkts=["amazon"])), "desmarcado em Mais › Lojas › Online, não procura")
        S.write_secrets({})
        self.assertFalse(S.serpapi_ml_enabled(self.cfg()), "sem a chave")
        self.assertEqual(S.search_serpapi_store("mercadolivre", self.cfg()), [])
        self.assertEqual(S.online_mkts(self.cfg()), ["Mercado Livre", "Amazon"], "sem a chave, a IA procura os dois")

    def test_precos_links_frete_e_ofertas(self):
        S = self.S
        self.ads = [
            announcement("Café Pilão Tradicional 500g", 12.0, "https://click1.mercadolivre.com.br/mclics/clicks/external/MLB/count?a=abc"),  # propaganda
            announcement("Café Pilão Tradicional 500g", 13.0, rating=3.1),  # nota baixa
            announcement("Café Três Corações 500g", 11.0),  # outro café
            announcement("Café Pilão Tradicional 500g", 14.0, "https://loja.exemplo.com.br/cafe", product_id=""),  # não leva ao Mercado Livre
            announcement("Café Pilão Tradicional 500g", 0),  # sem preço
            announcement("Café Pilão Tradicional 500g", 19.9, rating=4.8, old_price={"raw": "R$ 24,90", "extracted": 24.9}, shipping="Amanhã | Grátis"),
            announcement("Café Pilão Tradicional 500g", 21.5),
            announcement("Café Pilão Tradicional 1kg", 36.9, "https://produto.mercadolivre.com.br/MLB-1234567890-cafe-pilao-_JM", shipping="Grátis na primeira compra"),
        ]
        cfg = self.cfg()
        self.assertEqual(S.online_mkts(cfg), ["Amazon"], "o Mercado Livre sai da IA")
        [(cat, partial)] = S.search_serpapi_store("mercadolivre", cfg)
        q = self.requests[0]
        self.assertEqual((q["engine"], q["q"], q["filters"]), (["mercado_libre"], [COFFEE], ["ITEM_CONDITION:2230284"]), "só produto novo")
        self.assertNotIn("amazon_domain", q)
        ent = partial[COFFEE]
        self.assertEqual((ent["precos"]["onli-mercado-livre"]["preco"], ent["precos"]["onli-mercado-livre"]["frete"]), (19.9, 0))
        self.assertEqual(ent["links"]["onli-mercado-livre"], "https://www.mercadolivre.com.br/cafe-pilao/p/MLB19000001", "sem o rastro do «#»")
        self.assertEqual(ent["vistos"]["onli-mercado-livre"]["via"], "api")
        [t] = ent["tamanhos"]
        self.assertEqual((t["quantidade"], t["preco"], t.get("carrinho")), (1.0, 36.9, True), "o grátis da primeira compra fica com «+ frete»")
        self.assertEqual([(o["preco_normal"], o["preco_oferta"]) for o in cat["ofertas"]], [(24.9, 19.9)])
        S.search_serpapi_store("mercadolivre", cfg)
        self.assertEqual(len(self.requests), 1, "a mesma consulta fica guardada por 12 horas")

    def test_o_link(self):
        S = self.S
        for link, pid, leaves in (("https://www.mercadolivre.com.br/x/p/MLB1?pdp_filters=item_id:MLB2#polycard", "", "https://www.mercadolivre.com.br/x/p/MLB1?pdp_filters=item_id:MLB2"),
                               ("https://mercadolivre.com.br/x/p/MLB1", "", "https://mercadolivre.com.br/x/p/MLB1"),
                               ("https://click1.mercadolivre.com.br/mclics/clicks/external/MLB/count?a=1", "MLB19000001", None),
                               ("https://www.mercadolivre.com.br/mclics/clicks/external/MLB/count?a=1", "MLB19000001", None),
                               ("https://falso-mercadolivre.com.br/x", "MLB19000001", "https://www.mercadolivre.com.br/p/MLB19000001"),
                               ("", "MLB19000001", "https://www.mercadolivre.com.br/p/MLB19000001"), ("https://[::1", "", None), (None, "../sair", None), ("https://exemplo.com/x", "", None)):
            self.assertEqual(S._link_ml({"link": link, "product_id": pid}), leaves, link)

    def test_preco_em_outro_formato(self):
        self.ads = [announcement("Café Pilão Tradicional 500g", 1, price=18.5), dict(announcement("Café Pilão Tradicional 500g", 1), price={"raw": "R$ 17,40"})]
        [(_, partial)] = self.S.search_serpapi_store("mercadolivre", self.cfg())
        self.assertEqual(partial[COFFEE]["precos"]["onli-mercado-livre"]["preco"], 17.4)

    def test_na_busca_vale_mais_que_o_google_shopping(self):
        S = self.S
        S.write_secrets({"serpapi": {"key": "k", "amazon": True, "shopping": True}})

        def serp(p):
            eng = p.query["engine"][0]
            if eng == "google_shopping":
                return {"shopping_results": [{"title": "Café Pilão Tradicional 500g", "extracted_price": 22.9, "source": "Mercado Livre", "rating": 4.8,
                                              "product_link": "https://www.mercadolivre.com.br/velho"}]}
            return {"organic_results": [announcement("Café Pilão Tradicional 500g", 20.9)] if eng == "mercado_libre" else []}
        self.stores.route_list["/serpapi"] = serp
        res, rel, already = S.search_scripts(self.cfg(), ["online"], read_flyers=False)
        self.assertEqual((rel["mercadolivre"], rel["google_shopping"], already["online"]), (1, 1, ["Mercado Livre"]))
        self.assertEqual(S.merge_categories([p for _, p in res])[COFFEE]["precos"]["onli-mercado-livre"]["preco"], 20.9)

    def test_without_the_codes_nothing_is_mixed(self):
        S = self.S
        os.remove(S.ML_CONDITIONS.path)
        self.ads = [announcement("Café Pilão Tradicional 500g", 19.9)]
        self.assertEqual(S.search_serpapi_store("mercadolivre", self.cfg()), [], "a resposta não diz o que é novo")
        self.assertEqual([p.get("filters") for p in self.requests], [None], "só a pergunta, e nenhuma busca misturada")
        self.assertIn(S.ML_NOT_SEPARATED, "\n".join(self.log))
        self.stores.route_list["/serpapi"] = lambda p: self.requests.append(p.query) or {"organic_results": self.ads, "filters": [{"id": "ITEM_CONDITION", "name": "Condição", "options": [
            {"name": "Novo", "value": "ITEM_CONDITION:777"}, {"name": "Usado", "value": "ITEM_CONDITION:888"}]}]}
        os.remove(S.ML_CONDITIONS.path)
        [(_, partial)] = S.search_serpapi_store("mercadolivre", self.cfg())
        self.assertEqual((partial[COFFEE]["precos"]["onli-mercado-livre"]["preco"], self.requests[-1]["filters"]), (19.9, ["ITEM_CONDITION:777"]), "o código é o da resposta")

    def test_um_erro_nao_para_a_busca_das_outras(self):
        S = self.S
        S.search_serpapi_store = lambda mkt, cfg, items=None: 1 / 0
        res, rel, already = S.search_scripts(self.cfg(), ["online"], read_flyers=False)
        self.assertEqual((res, rel.get("mercadolivre"), already.get("online")), ([], None, None))
        self.assertIn("serpapi Mercado Livre", "\n".join(self.log))


class InStores(Scenario):
    """Em Mais › Lojas › Online, a Amazon e o Mercado Livre com os preços pelo SerpApi."""

    def setUp(self):
        super().setUp()
        self.S.write_secrets({"serpapi": {"key": "k"}})
        know_the_codes(self.S)
        self.requests, self.response = [], {"organic_results": [announcement("Café Pilão Tradicional 500g", 0), announcement("Filtro de Papel 30 unidades", 5.5), announcement("Café Pilão Tradicional 500g", 19.9)]}

        def serp(p):
            self.requests.append(p.query["engine"][0])
            return self.response
        self.stores.route_list["/serpapi"] = serp
        for m in ("amazon", "mercadolivre"):  # o site de cada uma não deixa
            self.S.MKT_SITES[m] = self.stores.base + "/" + m
            self.stores.pages[f"/{m}/robots.txt"] = (200, "User-agent: *\nDisallow: /\n", "text/plain")

    def cfg(self, **kw):
        return self.config(**dict({"categorias": ["online"], "lista": [{"produto": COFFEE}], "online": {"marketplaces": ["mercadolivre", "amazon"]}, "usar_ia": False}, **kw))

    def test_testar_agora(self):
        S = self.S
        st = S.testa_marketplace(self.cfg(), "mercadolivre", "Mercado Livre", {})
        self.assertEqual((st["como"], st["exemplo"], st["passos"]), ("api", "Café Pilão Tradicional 500g por R$ 19,90", ['✓ SerpApi: "café", Café Pilão Tradicional 500g por R$ 19,90.']))
        self.response = {"organic_results": [{"title": "Café Pilão Tradicional 500g", "extracted_price": 21.5, "asin": "B000000001"}]}
        st = S.testa_marketplace(self.cfg(), "amazon", "Amazon", {})
        self.assertEqual((st["como"], st["exemplo"]), ("api", "Café Pilão Tradicional 500g por R$ 21,50"))
        self.assertEqual(self.requests, ["mercado_libre", "amazon"])
        S.testa_marketplace(self.cfg(), "amazon", "Amazon", {})
        self.assertEqual(len(self.requests), 2, "testar de novo não gasta outra busca do plano")

    def test_testar_agora_sem_preco(self):
        S = self.S
        self.response = {"organic_results": []}
        st = S.testa_marketplace(self.cfg(), "mercadolivre", "Mercado Livre", {})
        self.assertEqual((st["como"], st["passos"][0]), ("nenhum", "✗ O SerpApi não trouxe produtos no teste."))
        self.assertIn("pede para programas não consultarem", st["passos"][1])
        self.response = (401, {"error": "Invalid API key"})
        st = S.testa_marketplace(self.cfg(), "amazon", "Amazon", {})
        self.assertEqual((st["como"], st["passos"][0]), ("nenhum", "✗ SerpApi: O SerpApi recusou a chave. Confira em serpapi.com."))
        # com a chave, mas a Amazon desligada no cartão: não gasta e não manda ligar o que já está ligado
        S.write_secrets({"serpapi": {"key": "k", "amazon": False}})
        self.requests.clear()
        st = S.testa_marketplace(self.cfg(), "amazon", "Amazon", {})
        self.assertEqual((self.requests, [p for p in st["passos"] if "SerpApi" in p]), ([], []))
        S.write_secrets({})
        for m, src in (("amazon", "da Amazon"), ("mercadolivre", "do Mercado Livre")):
            self.assertEqual(S.testa_marketplace(self.cfg(), m, S.MARKETPLACES[m], {})["passos"][0],
                             f"O SerpApi traz os preços {src} sem IA: ligue em Mais › Configurações › Integrações › Mais fontes de preço.")

    def test_quem_tem_o_preco_pela_api(self):
        """Pela chave e pela opção guardadas, também antes da primeira busca: a tela Lojas mandava ligar a IA numa loja com a chave ligada."""
        S = self.S
        self.assertEqual(S.via_api(), ["amazon", "mercadolivre"])
        for kept, api in (({"serpapi": {"key": "k", "amazon": False, "shopping": True}}, []), ({"serpapi": {"key": "k", "amazon": False, "ml": True}}, ["mercadolivre"]),
                              ({"serpapi": {"amazon": True, "ml": True}}, []), ({}, []),
                              ({"shopee": {"app_id": "1", "secret": "s"}, "aliexpress": {"app_key": "2", "secret": "t"}}, ["shopee", "aliexpress"])):
            with self.subTest(kept):
                S.write_secrets(kept)
                self.assertEqual(S.via_api(), api)

    def test_sem_a_ia_o_relatorio_diz_de_onde_veio(self):
        """Com a IA desligada, só as lojas da Shopee, do AliExpress e dos sites ficavam no relatório, e as Lojas diziam que a Amazon não tinha de onde
        tirar o preço. O que uma busca de tudo não trouxe sai do relatório."""
        S = self.S
        cfg = self.cfg()
        self.offers({"relatorio": {"shopee": 4, "folhetos": [], "sem_preco": []}})
        S.blend_result([], cfg, {"mercadolivre": 1})
        self.assertEqual({k: v for k, v in S.read_json(S.OFFERS)["relatorio"].items() if k in ("shopee", "mercadolivre")}, {"shopee": 4, "mercadolivre": 1}, "a de um item só acrescenta")
        S.blend_result([], cfg, {"amazon": 2, "google_shopping": 3}, full=True)
        rel = S.read_json(S.OFFERS)["relatorio"]
        self.assertEqual((rel.get("amazon"), rel.get("google_shopping"), rel.get("shopee"), rel.get("mercadolivre")), (2, 3, None, None))


class LimitEndsMidway(Scenario):
    """O limite do SerpApi acaba no meio da busca: os itens que faltavam ficam com o preço de antes. A busca com a IA faz a lista de novo e tirava os
    deles, como se a loja tivesse dito que não tem."""
    ITEMS = [{"produto": COFFEE}, {"produto": "Leite Tirol 1 L"}]

    def serp(self, p):
        eng = p.query["engine"][0]
        self.times[eng] = self.times.get(eng, 0) + 1
        if self.ran_out.get(eng) and self.times[eng] >= self.ran_out[eng]:
            return {"error": "Your account has run out of searches."}
        name, price = ("Café Pilão Tradicional 500g", 20.0) if "Caf" in (p.query.get("q") or p.query.get("k"))[0] else ("Leite Tirol Integral 1L", 6.0)
        if eng == "google_shopping":
            return {"shopping_results": [{"title": name, "extracted_price": price + 2, "source": "Magalu", "rating": 4.8, "product_link": "https://www.magazineluiza.com.br/x"}]}
        if eng == "amazon":
            return {"organic_results": [{"asin": "B012345678", "title": name, "extracted_price": price + 1, "rating": 4.8, "link_clean": "https://www.amazon.com.br/dp/B012345678/"}]}
        return {"organic_results": [announcement(name, price)]}

    def setUp(self):
        super().setUp()
        self.times, self.ran_out = {}, {}
        know_the_codes(self.S)
        self.stores.route_list["/serpapi"] = self.serp
        self.S.write_secrets({"serpapi": {"key": "k"}})
        self.ha.ai_answers("Pesquisar preços", {"lojas": [], "ofertas": [], "lista": []})
        self.config(categorias=["online"], lista=self.ITEMS, opcoes={"itens_sem_preco": False},
                    online={"marketplaces": ["mercadolivre", "amazon", "magalu"], "mercados_entrega": False})

    def price_values(self):
        return {i["produto"]: {r[5:]: self.S.total_value(v) for r, v in i["precos"].items()} for i in self.S.read_json(self.S.OFFERS)["lista"]}

    def test_os_que_faltavam_ficam_como_antes(self):
        S = self.S
        S.fetch()
        everything = {COFFEE: {"magalu": 22.0, "amazon": 21.0, "mercado-livre": 20.0}, "Leite Tirol 1 L": {"magalu": 8.0, "amazon": 7.0, "mercado-livre": 6.0}}
        self.assertEqual((S.SEARCH["erro"], self.price_values()), (None, everything))
        for ran_out in ({"google_shopping": 1, "amazon": 1, "mercado_libre": 1}, {"google_shopping": 2, "amazon": 2, "mercado_libre": 2}):
            with self.subTest(ran_out):
                S.serpapi.forget_answers()
                self.times, self.ran_out = {}, ran_out
                S.fetch()
                self.assertEqual((S.SEARCH["erro"], self.price_values()), (None, everything))
                self.assertEqual(set(self.times.values()), set(ran_out.values()), "e para de perguntar")
        self.assertTrue(S._is_muted("Leite Tirol 1 L", "Mercado Livre"))
        self.assertFalse(S._is_muted(COFFEE, "Mercado Livre"), "o café foi respondido")

    def test_a_resposta_cortada_no_meio(self):
        """A conexão cai com metade da resposta: conta como a loja que não respondeu, e a busca segue. Antes, o erro parava o
        Mercado Livre, jogava fora o preço que já tinha vindo e tirava o de antes dos outros."""
        from shared import key_domains
        S = self.S
        S.fetch()
        before, opens = self.price_values(), key_domains.open_with_key

        class Truncated:
            __enter__ = lambda self: self
            __exit__ = lambda self, *a: False

            def read(self, n=None):
                raise http.client.IncompleteRead(b'{"organic_results"')
        key_domains.open_with_key = lambda service, req, **k: Truncated() if "engine=mercado_libre" in req.full_url and "Leite" in req.full_url else opens(service, req, **k)
        self.addCleanup(setattr, key_domains, "open_with_key", opens)
        S.serpapi.forget_answers()
        S.fetch()
        self.assertEqual((S.SEARCH["erro"], self.price_values()), (None, before))
        self.assertTrue(S._is_muted("Leite Tirol 1 L", "Mercado Livre"))
        self.assertFalse(S._is_muted(COFFEE, "Mercado Livre"), "o café foi respondido")
        with self.assertRaisesRegex(OSError, "resposta cortada"):
            S._read_it(Truncated(), 10)

    def test_a_metade_tambem_e_conexao_que_caiu(self):
        """Com um limite, o read devolve o que veio e não reclama: a página pela metade valia como a loja que respondeu, e a metade de cima de uma
        foto ficava guardada. Contra um servidor de mentira em 127.0.0.1."""
        S = self.S

        class Cuts(http.server.BaseHTTPRequestHandler):
            log_message = lambda self, *a: None

            def do_GET(self):
                self.send_response(500 if self.path == "/recusa" else 200)
                self.send_header("Content-Length", "10" if self.path == "/inteira" else "5000")
                self.end_headers()
                self.wfile.write(b"0123456789")
            do_POST = do_GET
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Cuts)
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{srv.server_address[1]}"
        with S.urllib.request.urlopen(url + "/metade", timeout=5) as r, self.assertRaisesRegex(OSError, "resposta cortada: faltaram 4990 bytes"):
            S._read_it(r, 6000)
        for route, limit, came in (("/inteira", 6000, b"0123456789"), ("/inteira", None, b"0123456789"), ("/metade", 4, b"0123")):  # a grande demais é outra história
            with S.urllib.request.urlopen(url + route, timeout=5) as r:
                self.assertEqual(S._read_it(r, limit), came)

    def test_toda_leitura_da_rede_passa_pelo_le(self):
        # menos o embeddings.py: uma resposta dele cortada no meio não abre como JSON, e o que se fala com o CorrerIA já trata isso como a conexão que caiu
        with open(os.path.join(APP, "ai", "embeddings.py"), encoding="utf-8") as f:
            source = facade.source(APP).replace(f.read(), "")
        body = re.search(r"^def _read_it\(.*?(?=^def )", source, re.M | re.S).group(0)
        direct = [x for x in re.findall(r"(?<![\w.])(?:r|e|resp|res)\.read\([^\n]*", source.replace(body, ""))]
        self.assertEqual(direct, [], "a resposta cortada no meio só conta como a conexão que caiu pelo _le")

    def test_duas_consultas_ao_mesmo_tempo(self):
        """A nota de uma loja pedida no meio de uma busca: o que a busca guardou enquanto isso continua guardado e na conta do mês."""
        S = self.S
        S.write_json(S.SERPAPI_CACHE, {"_conta": {"mes": 250, "usadas": 10, "restam": 240}})

        def serp(p):
            if p.query["engine"][0] == "reclameaqui":
                S.serpapi_search({"engine": "amazon", "k": "Café"}, "amz|cafe")
            return {"organic_results": []}
        self.stores.route_list["/serpapi"] = serp
        S.serpapi_search({"engine": "reclameaqui", "q": "Loja Lume"}, "ra|loja lume")
        d = S.read_json(S.SERPAPI_CACHE)
        self.assertEqual((set(d), d["_conta"]["usadas"], d["_conta"]["restam"]), ({"_conta"}, 12, 238))
        self.assertEqual([S.serpapi_answers.read(k) for k in ("amz|cafe", "ra|loja lume")], [{"organic_results": []}] * 2)

    def test_a_loja_que_respondeu_que_nao_tem_sai(self):
        S = self.S
        S.fetch()
        S.serpapi.forget_answers()
        self.times, self.ran_out = {}, {"google_shopping": 1}
        from_before = self.serp
        self.stores.route_list["/serpapi"] = lambda p: {"organic_results": []} if p.query["engine"][0] == "amazon" else from_before(p)
        S.fetch()
        self.assertEqual(self.price_values(), {COFFEE: {"magalu": 22.0, "mercado-livre": 20.0}, "Leite Tirol 1 L": {"magalu": 8.0, "mercado-livre": 6.0}},
                         "a Amazon respondeu sem o produto: sai; o da Magalu, que vinha do Google Shopping, fica")

    def test_consulta_recusada_so_pula_o_item(self):
        S = self.S
        from_before = self.serp
        self.stores.route_list["/serpapi"] = lambda p: {"error": "Engine indisponível"} if "Caf" in (p.query.get("q") or p.query.get("k"))[0] else from_before(p)
        S.reset_query()
        res, _, _ = S.search_scripts(S.load_config(), ["online"], read_flyers=False)
        self.assertEqual(set(S.merge_categories([p for _, p in res])), {"Leite Tirol 1 L"})
        self.assertTrue(S._is_muted(COFFEE, "Mercado Livre"))
        self.assertFalse(S._is_muted("Leite Tirol 1 L", "Mercado Livre"))


class SerpApiRoutes(Server):
    def test_a_chave_do_mercado_livre(self):
        S = self.S
        st, d = self.asks("PUT", "/api/integracoes", {"serpapi": {"key": "minha-chave"}})
        self.assertEqual((st, d["serpapi"]["amazon"], d["serpapi"]["shopping"], d["serpapi"]["ml"]), (200, True, True, True))
        # desligar a Amazon não desliga o Mercado Livre junto
        st, d = self.asks("PUT", "/api/integracoes", {"serpapi": {"amazon": False}})
        self.assertEqual((d["serpapi"]["amazon"], d["serpapi"]["ml"]), (False, True))
        st, d = self.asks("PUT", "/api/integracoes", {"serpapi": {"ml": False}})
        self.assertEqual((d["serpapi"]["shopping"], d["serpapi"]["ml"]), (True, False))
        self.assertEqual(S.serpapi_conf(), {"key": "minha-chave", "amazon": False, "shopping": True, "ml": False})
        # quem já usava com uma das duas desligada: o Mercado Livre começa desligado, e fica assim ao mudar a outra
        S.write_secrets({"serpapi": {"key": "k", "amazon": False, "shopping": True}})
        self.assertFalse(self.asks("GET", "/api/integracoes")[1]["serpapi"]["ml"])
        st, d = self.asks("PUT", "/api/integracoes", {"serpapi": {"amazon": True}})
        self.assertEqual((d["serpapi"]["amazon"], d["serpapi"]["ml"]), (True, False))

    def test_a_chave_recusada_continua_com_erro(self):
        """O «Com erro» das Integrações vale também ao reabrir o app e ao mexer nas opções, até a chave passar ou mudar."""
        S, lj = self.S, self.stores
        refusal, sentence = {"error": "Invalid API key. Your API key should be here: https://exemplo"}, "O SerpApi recusou a chave. Confira em serpapi.com."
        account = {"searches_per_month": 250, "this_month_usage": 3, "total_searches_left": 247}
        testa, le = lambda: self.asks("POST", "/api/integracoes/testar", {"servico": "serpapi"})[1], lambda: self.asks("GET", "/api/integracoes")[1]["serpapi"].get("recusada")
        self.asks("PUT", "/api/integracoes", {"serpapi": {"key": "chave-errada"}})
        self.assertIsNone(le())
        lj.route_list["/serpapi/account"] = lambda p: refusal
        self.assertEqual((testa()["recusada"], le()), (sentence, sentence))
        self.assertNotIn("chave-errada", str(S.read_json(S.REFUSED_LIST)))
        self.assertEqual(self.asks("PUT", "/api/integracoes", {"serpapi": {"ml": False}})[1]["serpapi"]["recusada"], sentence, "mexer na opção não é outra chave")
        lj.route_list["/serpapi/account"] = lambda p: (500, {"erro": 1})
        self.assertNotIn("recusou a chave", testa()["msg"])
        self.assertEqual(le(), sentence, "sem resposta não quer dizer que passou")
        self.asks("PUT", "/api/integracoes", {"serpapi": {"key": "outra-chave"}})
        self.assertIsNone(le(), "outra chave: ninguém recusou")
        lj.route_list["/serpapi/account"] = lambda p: refusal
        self.assertEqual(testa()["recusada"], sentence)
        lj.route_list["/serpapi/account"] = lambda p: dict(account, total_searches_left=0)
        self.assertNotIn("recusada", testa(), "a chave vale, só acabaram as buscas")
        lj.route_list["/serpapi/account"] = lambda p: refusal
        testa()
        lj.route_list["/serpapi/account"] = lambda p: account
        self.assertNotIn("recusada", testa())
        self.assertIsNone(le())

    def test_rotas_http_integracoes(self):
        S, lj = self.S, self.stores
        lj.route_list["/serpapi/account"] = lambda p: {"searches_per_month": 250, "this_month_usage": 3, "total_searches_left": 247}
        S.write_secrets({})
        # PUT sem chave -> 400
        st, d = self.asks("PUT", "/api/integracoes", {"serpapi": {"amazon": True}})
        self.assertEqual(st, 400)
        # PUT salva chave
        st, d = self.asks("PUT", "/api/integracoes", {"serpapi": {"key": "minha-chave", "amazon": True, "shopping": False}})
        self.assertEqual(st, 200)
        self.assertTrue(d["serpapi"]["tem_chave"])
        self.assertFalse(d["serpapi"]["shopping"])
        # PUT muda só opção, mantendo a chave
        st, d = self.asks("PUT", "/api/integracoes", {"serpapi": {"shopping": True}})
        self.assertEqual(st, 200)
        self.assertTrue(d["serpapi"]["shopping"])
        self.assertEqual(S.serpapi_key(), "minha-chave")
        # POST testar
        st, d = self.asks("POST", "/api/integracoes/testar", {"servico": "serpapi"})
        self.assertEqual(st, 200)
        self.assertTrue(d["ok"])
        self.assertEqual(d["cota"]["restam"], 247)
        # GET /api/integracoes devolve tem_chave e cota, nunca a chave
        st, d = self.asks("GET", "/api/integracoes")
        self.assertEqual(st, 200)
        self.assertTrue(d["serpapi"]["tem_chave"])
        self.assertEqual(d["serpapi"]["cota"]["usadas"], 3)
        self.assertNotIn("minha-chave", str(d))
        # PUT null apaga chave e cache
        st, d = self.asks("PUT", "/api/integracoes", {"serpapi": None})
        self.assertEqual(st, 200)
        self.assertFalse(d["serpapi"]["tem_chave"])
        self.assertIsNone(S.serpapi_key())


if __name__ == "__main__":
    unittest.main()
