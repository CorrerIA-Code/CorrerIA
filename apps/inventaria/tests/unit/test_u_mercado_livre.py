"""EC-R45: o Mercado Livre no preço de mercado, pelo SerpApi: os usados sempre, os novos quando falta anúncio, cada um com a sua etiqueta. As
respostas são inventadas, no formato da documentação (engine mercado_libre)."""
import json
import os
import time
import unittest
import unittest.mock as mock
from urllib.parse import parse_qs, urlsplit

from _boot import UnitBase, server as S
from test_u_external_apis import _FakeApi
from test_u_market import _wait


def announcement(title, price, pid="", link="", **more):
    return {"position": 1, "title": title, "link": link or f"https://produto.mercadolivre.com.br/{pid.replace('MLB', 'MLB-')}-anuncio",
            "product_id": pid or None, "price": {"raw": f"R$ {price}", "extracted": price, "currency": "R$"}, **more}


class MercadoLivreUnit(UnitBase):
    def setUp(self):
        super().setUp()
        self.store.settings["ai"] = False
        self.drill = self.store.create_items([{"room": self.item("sal-007")["room"], "name": "Furadeira", "brand": "Exemplo", "model": "FE 650", "cat": "eletronicos"}], "Ana")[0]
        self.api = _FakeApi().__enter__()
        self.addCleanup(self.api.__exit__)
        for target in ("SERPAPI_API", "SERPAPI_ACCOUNT"):
            p = mock.patch.object(S, target, self.api.base + "/" + target.lower())
            p.start()
            self.addCleanup(p.stop)
        S.write_secrets({"serpapi": {"key": "chave-serp", "fotos": True, "mercado": True}})
        S.write_json_atomic(S.ML_CONDITIONS.path, {"novo": "ITEM_CONDITION:2230284", "usado": "ITEM_CONDITION:2230581", "em": time.time()})
        S.write_json_atomic(S.APIS_CACHE_FILE, {"serpapi_conta": {"usadas": 10, "restam": 240, "mes": 250}})
        self.google, self.used_items, self.new_ones, self.amazon = [], [], [], []
        self.api.route_list["/serpapi_api"] = self.answers

    def answers(self, full_path, _body):
        q = {k: v[0] for k, v in parse_qs(urlsplit(full_path).query).items()}
        if q["engine"] == "google_shopping":
            r, field = self.google, "shopping_results"
        elif q["engine"] == "mercado_libre":
            r, field = (self.used_items if q.get("filters") == "ITEM_CONDITION:2230581" else self.new_ones), "organic_results"
        else:
            r, field = self.amazon, "organic_results"
        if isinstance(r, tuple):
            return r
        return {field: r} if r else {"error": "Mercado Libre hasn't returned any results for this query."}

    def searches(self):
        qs = [parse_qs(urlsplit(p).query) for _, p, _ in self.api.requests if p.startswith("/serpapi_api")]
        self.api.requests.clear()
        return [q["engine"][0] + (":" + {"2230581": "usados", "2230284": "novos"}[q["filters"][0].split(":")[1]] if "filters" in q else "") for q in qs]

    def test_usados_do_mercado_livre_com_a_etiqueta_e_o_novo_ao_lado(self):
        self.google = [{"title": "Furadeira Exemplo FE 650", "extracted_price": p, "source": store, "product_link": f"https://loja.com.br/{p}"} for p, store in ((399.0, "Loja Ana"), (459.0, "Loja Beto"))]
        self.used_items = [
            announcement("Furadeira Exemplo FE 650 usada", 210.0, "MLB3000000001"),
            announcement("Furadeira Exemplo FE 650 220V", 240.0, "MLB3000000002"),
            announcement("Furadeira Exemplo FE650", 250.0, "MLB3000000003"),
            announcement("Furadeira Exemplo FE 650 para retirada de peças", 60.0, "MLB3000000004"),      # quebrada: fora
            announcement("Furadeira Exemplo FE 650 com defeito", 90.0, "MLB3000000005"),
            announcement("Maleta para furadeira Exemplo FE 650 com suporte", 80.0, "MLB3000000006"),      # acessório: fora
            announcement("Furadeira Exemplo FE 650", 230.0, "", "https://click1.mercadolivre.com.br/mclics/clicks/external/MLB/count?a=x"),  # propaganda sem o anúncio
            announcement("Furadeira Exemplo FE 650 seminova", 260.0, "MLB30000007", "https://click1.mercadolivre.com.br/mclics/clicks/external/MLB/count?a=y"),
            {**announcement("Furadeira Exemplo FE 650", 90.0, "MLB3000000008"), "price": {"raw": "US$ 90", "extracted": 90.0, "currency": "US$"}},
            "lixo",
        ]
        m = S.research_market(self.drill["id"])
        self.assertEqual(self.searches(), ["google_shopping", "mercado_libre:usados"])  # duas buscas bastaram
        self.assertEqual((m["preco_min"], m["preco_medio"], m["preco_max"]), (210.0, 245.0, 260.0))
        self.assertEqual(m["resumo"], "Preço de usado em 4 anúncios do Mercado Livre, entre R$\u00a0210,00 e R$\u00a0260,00. Um novo sai entre R$\u00a0399,00 e R$\u00a0459,00.")
        self.assertEqual([(f["cond"], f["preco"], f["loja"], f["titulo"]) for f in m["fontes"]],
                         [("usado", 240.0, "Mercado Livre", "Furadeira Exemplo FE 650 220V"), ("usado", 250.0, "Mercado Livre", "Furadeira Exemplo FE650"),
                          ("usado", 260.0, "Mercado Livre", "Furadeira Exemplo FE 650 seminova"), ("novo", 399.0, "Loja Ana", "Furadeira Exemplo FE 650")])
        self.assertEqual(m["fontes"][2]["url"], "https://www.mercadolivre.com.br/p/MLB30000007")  # o link da propaganda vira o do produto
        self.assertEqual(S.serpapi_status()["cota"], {"usadas": 12, "restam": 238, "mes": 250})
        # guardado: abrir de novo não gasta busca
        self.assertEqual(S.market_of(self.drill["id"])["fontes"], m["fontes"])
        self.assertEqual(self.searches(), [])

    def test_sem_anuncio_no_google_procura_os_novos_e_a_amazon(self):
        # o SerpApi responde um erro quando não acha: antes, a busca parava ali, sem olhar as outras lojas
        self.new_ones = [announcement("Furadeira Exemplo FE 650", 400.0, "MLB40000001"), announcement("Furadeira Exemplo FE 650 Pro", 500.0, "MLB40000002")]
        m = S.serpapi_find_grocery(self.drill)
        self.assertEqual(self.searches(), ["google_shopping", "mercado_libre:usados", "mercado_libre:novos"])
        self.assertEqual((m["preco_min"], m["preco_medio"], m["preco_max"]), (280.0, 315.0, 350.0))
        self.assertEqual(m["resumo"], "Estimativa: 70% do preço de um novo, em 2 anúncios do Mercado Livre, entre R$\u00a0400,00 e R$\u00a0500,00.")
        self.assertEqual({f["cond"] for f in m["fontes"]}, {"novo"})
        self.assertEqual(S.serpapi_status()["cota"]["usadas"], 13)  # as que não acharam nada também contam no plano
        # só um usado e nenhum novo: as quatro buscas, e o preço é o dele
        self.new_ones, self.used_items = [], [announcement("Furadeira Exemplo FE 650", 200.0, "MLB3000000001")]
        m = S.serpapi_find_grocery(self.drill)
        self.assertEqual(self.searches(), ["google_shopping", "mercado_libre:usados", "mercado_libre:novos", "amazon"])
        self.assertEqual((m["preco_medio"], m["resumo"]), (200.0, "Preço de usado em 1 anúncio do Mercado Livre, por R$\u00a0200,00."))
        # um usado só e novos: a estimativa sai dos novos, e o usado aparece entre as fontes
        self.google = [{"title": "Furadeira Exemplo FE 650", "extracted_price": p, "source": "Loja Ana", "product_link": f"https://loja.com.br/{p}"} for p in (400.0, 410.0, 420.0, 430.0, 440.0)]
        m = S.serpapi_find_grocery(self.drill)
        self.assertEqual(m["preco_medio"], 294.0)
        self.assertEqual([f["cond"] for f in m["fontes"]], ["novo", "novo", "novo", "usado"])
        # nada em lugar nenhum
        self.google, self.used_items = [], []
        self.assertApiError(404, S.serpapi_find_grocery, self.drill, msg_part="marca e o modelo")

    def test_limite_no_meio_usa_o_que_ja_veio(self):
        self.google = [{"title": "Furadeira Exemplo FE 650", "extracted_price": 400.0, "source": "Loja Ana", "product_link": "https://loja.com.br/1"}]
        self.used_items = (429, {"error": "Your account has run out of searches."})
        m = S.serpapi_find_grocery(self.drill)
        self.assertEqual((self.searches(), m["preco_medio"]), (["google_shopping", "mercado_libre:usados"], 280.0))
        self.google = (429, {"error": "Your account has run out of searches."})
        self.assertApiError(429, S.serpapi_find_grocery, self.drill, msg_part="limite de buscas")

    def test_o_mesmo_anuncio_no_google_e_no_mercado_livre_conta_uma_vez(self):
        self.google = [{"title": "Furadeira Exemplo FE 650", "second_hand_condition": "usado", "extracted_price": 200.0, "source": "Mercado Livre", "product_link": "https://loja.com.br/1"}]
        self.used_items = [announcement("Furadeira Exemplo FE 650", 200.0, "MLB3000000001"), announcement("Furadeira Exemplo FE 650", 240.0, "MLB3000000002")]
        m = S.serpapi_find_grocery(self.drill)
        self.assertIn("2 anúncios do Google Shopping e do Mercado Livre", m["resumo"])

    def test_a_peca_solta_nao_faz_o_preco(self):
        """A placa, a tampa e o motor de um aparelho aparecem na busca dele; e o aparelho com carregador e bateria é o aparelho."""
        self.google = [{"title": "Furadeira Exemplo FE 650", "extracted_price": p, "source": "Loja Ana", "product_link": f"https://loja.com.br/{p}"} for p in (520.0, 560.0)]
        spare_parts = [announcement("Motor furadeira Exemplo FE 650", 95.0, "MLB3000000001"), announcement("Mandril para furadeira Exemplo FE 650", 60.0, "MLB3000000002"),
                 announcement("Caixa vazia Exemplo FE 650", 50.0, "MLB3000000003")]
        self.used_items = [*spare_parts, announcement("Furadeira Exemplo FE 650 com carregador e bateria", 300.0, "MLB3000000004"), announcement("Exemplo FE 650 + kit de brocas", 340.0, "MLB3000000005"),
                       announcement("Bateria furadeira Exemplo FE 650 com carregador", 310.0, "MLB3000000006")]  # o acessório vem antes do «com»: fora
        m = S.serpapi_find_grocery(self.drill)
        self.assertEqual((m["preco_min"], m["preco_medio"], m["preco_max"]), (300.0, 320.0, 340.0))
        # um aparelho só e as peças: o preço de um novo diz que o resto é peça, e a estimativa sai dele
        self.used_items = [*spare_parts, announcement("Furadeira Exemplo FE 650 sem carregador", 300.0, "MLB3000000004")]
        m = S.serpapi_find_grocery(self.drill)
        self.assertEqual((m["preco_medio"], [f["preco"] for f in m["fontes"] if f["cond"] == "usado"]), (378.0, [300.0]))
        self.assertTrue(m["resumo"].startswith("Estimativa: 70% do preço de um novo"), m["resumo"])
        # com um anúncio de novo só, também; e o usado bem barato que é o aparelho inteiro conta
        self.google = self.google[:1]
        self.used_items = [announcement("Flat furadeira Exemplo FE 650", 60.0, "MLB3000000001"), announcement("Sensor Exemplo FE 650", 45.0, "MLB3000000002")]
        self.assertEqual(S.serpapi_find_grocery(self.drill)["preco_medio"], 364.0)
        self.used_items = [announcement("Furadeira Exemplo FE 650", 110.0, "MLB3000000004"), announcement("Furadeira Exemplo FE 650 usada", 130.0, "MLB3000000005")]
        self.assertEqual(S.serpapi_find_grocery(self.drill)["preco_medio"], 120.0)
        # o que não se vende mais novo: a palavra e o preço, juntos, dizem que é peça
        self.google = []
        self.used_items = [*spare_parts, announcement("Furadeira Exemplo FE 650", 300.0, "MLB3000000004"), announcement("Furadeira Exemplo FE 650 usada", 320.0, "MLB3000000005")]
        self.assertEqual(S.serpapi_find_grocery(self.drill)["preco_medio"], 310.0)

    def test_a_palavra_de_peca_no_proprio_aparelho(self):
        """«Placa de vídeo», «notebook tela 15,6»: a palavra sozinha não tira ninguém da conta."""
        sign = self.store.create_items([{"room": self.drill["room"], "name": "RX Exemplo", "brand": "Exemplo", "model": "RX 3060", "cat": "eletronicos"}], "Ana")[0]
        self.used_items = [announcement("Placa de Vídeo Exemplo RX 3060", p, f"MLB30000000{p:.0f}") for p in (900.0, 1000.0, 1100.0)] + [announcement("Exemplo RX 3060 usada", 950.0, "MLB3000000099")]
        m = S.serpapi_find_grocery(sign)
        self.assertEqual((m["preco_min"], m["preco_medio"], m["preco_max"]), (900.0, 975.0, 1100.0))

    def test_o_meio_de_dois_anuncios(self):
        self.used_items = [announcement("Furadeira Exemplo FE 650", 200.0, "MLB3000000001"), announcement("Furadeira Exemplo FE 650", 300.0, "MLB3000000002")]
        self.assertEqual(S.serpapi_find_grocery(self.drill)["preco_medio"], 250.0, "a média dos dois, e não o mais caro")
        self.used_items[0]["price"]["extracted"] = 100.0  # longe um do outro: um só não decide o preço
        m = S.serpapi_find_grocery(self.drill)
        self.assertEqual((m["preco_min"], m["preco_medio"], m["preco_max"]), (100.0, 200.0, 300.0))
        self.used_items = [announcement("Furadeira Exemplo FE 650", p, f"MLB30000000{p:.0f}") for p in (100.0, 120.0, 300.0, 320.0)]
        self.assertEqual(S.serpapi_find_grocery(self.drill)["preco_medio"], 210.0)

    def test_o_item_que_e_um_acessorio(self):
        """Com a marca e o modelo, a busca não leva o nome: o «controle» do título não pode tirar todos os anúncios."""
        control = self.store.create_items([{"room": self.drill["room"], "name": "Controle Duplo", "brand": "Exemplo", "model": "Duplo 5", "cat": "eletronicos"}], "Ana")[0]
        self.used_items = [announcement("Controle Sem Fio Exemplo Duplo 5", 250.0, "MLB3000000001"), announcement("Controle Exemplo Duplo 5 com cabo", 270.0, "MLB3000000002"),
                       announcement("Capa para controle Exemplo Duplo 5", 30.0, "MLB3000000003")]
        m = S.serpapi_find_grocery(control)
        self.assertEqual((m["preco_medio"], self.searches()), (260.0, ["google_shopping", "mercado_libre:usados"]))
        # o nome que só cita o acessório não abre a porta para ele
        with_ = {**self.drill, "name": "Furadeira com controle"}
        self.used_items = [announcement("Furadeira Exemplo FE 650", 200.0, "MLB3000000001"), announcement("Furadeira Exemplo FE 650", 220.0, "MLB3000000002"), announcement("Controle Exemplo FE 650", 150.0, "MLB3000000003")]
        self.assertEqual(S.serpapi_find_grocery(with_)["preco_min"], 200.0)

    def test_without_the_codes_the_price_says_so(self):
        os.remove(S.ML_CONDITIONS.path)
        self.google = [{"title": "Furadeira Exemplo FE 650", "extracted_price": p, "source": "Loja Ana", "product_link": f"https://loja.com.br/{p}"} for p in (400.0, 420.0)]
        self.new_ones = [announcement("Furadeira Exemplo FE 650", 100.0, "MLB3000000001")]
        m = S.serpapi_find_grocery(self.drill)
        self.assertEqual(self.searches(), ["google_shopping", "mercado_libre"], "pergunta os códigos e, sem eles, não procura misturado")
        self.assertTrue(m["resumo"].endswith(S.ML_NOT_SEPARATED), m["resumo"])
        self.assertEqual(m["preco_medio"], 287.0, "70% do novo, só com o Google Shopping")
        self.google = []
        self.assertApiError(404, S.serpapi_find_grocery, self.drill, msg_part=S.ML_NOT_SEPARATED)

    def batch(self, how_many):
        its = self.store.create_items([{"room": self.drill["room"], "name": f"Lixadeira {k}", "brand": "Exemplo", "model": f"LX {k}0", "cat": "eletronicos"} for k in range(1, how_many + 1)], "Ana")
        self.searches()
        return _wait(S.market_batch_start({"itens": [i["id"] for i in its]})["id"]), its

    def test_o_serpapi_desligado_no_meio_do_lote(self):
        """Com a IA desligada, os itens que faltam não vão para ela."""
        self.used_items = [announcement("Lixadeira Exemplo LX 10", 200.0, "MLB3000000001"), announcement("Lixadeira Exemplo LX 10", 220.0, "MLB3000000002")]
        for_real = S.serpapi_find_grocery

        def disables(it):
            r = for_real(it)
            S.write_secrets({"serpapi": {"key": "chave-serp", "fotos": True, "mercado": False}})
            return r
        with mock.patch.object(S, "serpapi_find_grocery", disables), mock.patch.object(S, "ai_find_market", side_effect=AssertionError("a IA está desligada")):
            st, its = self.batch(3)
        self.assertEqual(st["stage"], "error")
        self.assertTrue(st["msg"].startswith("1 pesquisado antes de parar. A IA está desligada"), st["msg"])
        self.assertEqual([bool(S.market_of(i["id"])) for i in its], [True, False, False])

    def test_sem_resposta_do_serpapi(self):
        """Um sem resposta não para o lote; dois em seguida param, com o porquê. O SerpApi fora do ar e a IA que recusa, igual."""
        speech = []
        is_muted, outside = "O SerpApi não respondeu. Tente de novo.", "O SerpApi falhou. Tente de novo mais tarde."
        refused = "A IA recusou o pedido. Resposta dela: «Unsupported model»."

        def answers(it):
            speech.append(it["name"])
            if len(speech) in when:
                raise S.ApiError(502, error)
            return S.market_clean({"preco_medio": 100, "fontes": []})
        for how_many, when, waits, state, msg in ((3, {2}, 3, "done", ""), (5, {2, 3}, 3, "error", f"1 pesquisado antes de parar. {is_muted}"), (4, {1, 2, 3, 4}, 2, "error", is_muted),
                                                     (1, {1}, 1, "error", is_muted), (4, {2, 3, 4}, 3, "error", f"1 pesquisado antes de parar. {outside}"),
                                                     (4, {2, 3, 4}, 3, "error", f"1 pesquisado antes de parar. {refused}")):
            error = next((x for x in (outside, refused) if x in msg), is_muted)
            speech.clear()
            with mock.patch.object(S, "serpapi_find_grocery", answers):
                st, _ = self.batch(how_many)
            self.assertEqual((len(speech), st["stage"], st["msg"]), (waits, state, msg), (how_many, when))

    def test_o_lote_e_o_apagar_so_com_o_serpapi(self):
        self.used_items = [announcement("Furadeira Exemplo FE 650", 200.0, "MLB3000000001"), announcement("Furadeira Exemplo FE 650", 240.0, "MLB3000000002")]
        with mock.patch.object(S, "ai_find_market", side_effect=AssertionError("a IA não entra com o SerpApi ligado")):
            st = _wait(S.market_batch_start({"itens": [self.drill["id"]]})["id"])
        self.assertEqual((st["stage"], st["summary"]["pesquisados"]), ("done", 1))
        self.assertEqual(S.market_of(self.drill["id"])["preco_medio"], 220.0)
        # o limite do plano acaba: o lote para e diz
        self.google = (429, {"error": "Your account has run out of searches."})
        st = _wait(S.market_batch_start({"itens": [self.drill["id"]]})["id"])
        self.assertEqual(st["stage"], "error")
        self.assertIn("limite de buscas do SerpApi", st["msg"])
        # a chave recusada: para no primeiro, com o porquê (antes, perguntava de novo em cada item e só dizia que nenhum veio)
        another = self.store.create_items([{"room": self.drill["room"], "name": "Lixadeira", "brand": "Exemplo", "model": "LX 20", "cat": "eletronicos"}], "Ana")[0]
        self.google = (401, {"error": "Invalid API key."})
        self.searches()
        st = _wait(S.market_batch_start({"itens": [self.drill["id"], another["id"]]})["id"])
        self.assertEqual((st["stage"], st["msg"], len(self.searches())), ("error", "O SerpApi recusou a chave. Confira em serpapi.com.", 1))
        S.market_clear()  # com a IA desligada: antes, 409
        self.assertEqual(S.market_of(self.drill["id"]), {})
        S.write_secrets({"serpapi": {"key": "chave-serp", "fotos": True, "mercado": False}})
        self.assertApiError(409, S.market_clear)

    def test_o_andamento_com_a_ia_desligada(self):
        self.used_items = [announcement("Furadeira Exemplo FE 650", 200.0, "MLB3000000001"), announcement("Furadeira Exemplo FE 650", 240.0, "MLB3000000002")]
        one = S.market_job_start({"item": self.drill["id"]})["id"]
        _wait(one)
        self.assertEqual((S.web_job(one)["stage"], S.web_job(one)["mercado"]["preco_medio"]), ("done", 220.0))  # antes, 409: «A IA está desligada»
        several = S.market_batch_start({"itens": [self.drill["id"]]})["id"]
        _wait(several)
        self.assertEqual(S.web_job(several)["stage"], "done")
        S.write_secrets({})
        self.store.settings["ai"] = True
        with mock.patch.object(S, "AI_MOCK", True), mock.patch.object(S, "ai_find_market", return_value={"preco_medio": 100, "fontes": []}):
            ia = S.market_job_start({"item": self.drill["id"]})["id"]
            _wait(ia)
        self.store.settings["ai"] = False
        self.assertApiError(409, S.web_job, ia)  # a pesquisa da IA para com ela

    def test_a_ferramenta_diz_a_condicao(self):
        from ai import tools_inventaria as F
        self.used_items = [announcement("Furadeira Exemplo FE 650", 200.0, "MLB3000000001"), announcement("Furadeira Exemplo FE 650", 240.0, "MLB3000000002")]
        r = json.loads(F.call_fn("preco_mercado", {"id": self.drill["id"]}))
        self.assertEqual(r["anuncios"][0], {"condicao": "usado", "preco": 200, "loja": "Mercado Livre", "titulo": "Furadeira Exemplo FE 650"})
        self.assertEqual(len(r["fontes"]), 2)
        S.market_save(self.drill["id"], S.market_clean({"preco_medio": 100, "fontes": [{"url": "https://exemplo.com.br/a", "titulo": "Anúncios", "cond": "outra"}]}))
        r = json.loads(F.call_fn("preco_mercado", {"id": self.drill["id"]}))
        self.assertNotIn("anuncios", r)  # a pesquisa pela IA não diz a condição


if __name__ == "__main__":
    unittest.main()
