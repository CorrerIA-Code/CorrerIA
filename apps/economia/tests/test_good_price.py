"""«Esse preço está bom?». Pela IA de pesquisar na internet (a tarefa de IA do Home Assistant ou o Claude e o Gemini do CorrerIA que pesquisa), com o
Usar IA ligado; o histórico daqui primeiro e depois a faixa da web (guardada 7 dias), o veredito (bom, normal, caro) com a linha e as fontes, o
Uso da IA, os erros, a ferramenta e as rotas. Só vão o produto e o tamanho: nada do CEP, da casa ou da cidade. Tudo com o Home Assistant e o
CorrerIA falsos."""
import json
import os
import threading
import urllib.request

from support import CEP, Scenario
from fake_ha import Err
from test_central_ai import USAGE, FakeCorreria, central

TODAY = "2026-11-02"
SOURCES = [{"titulo": "Loja Um", "url": "https://loja-um.example/cafe"}, {"titulo": "Loja Dois", "url": "https://loja-dois.example/c"},
          {"titulo": "Loja Um de novo", "url": "https://loja-um.example/cafe"}, {"url": "x"}]
RANGE = {"min": 20, "max": 30, "tipico": 25, "resumo": "Entre R$ 20 e R$ 30.", "fontes": SOURCES}


class Base(Scenario):
    def setUp(self):
        super().setUp()
        self.S.today_br = lambda: TODAY
        self.ha.task_ai("ai_task.da_casa", "IA da casa")
        self.answers(RANGE)
        self.config()

    def answers(self, resp):
        self.ha.ai_rules.clear()
        self.ha.ai_answers("se o preço está bom", resp)

    def requests(self):
        return [c for c in self.ha.ai_calls if c.get("task_name") == "EconomIA: Conferir se o preço está bom"]

    def pb(self, product="Café Vale 500 g", price=21.9, size=None):
        return self.S.good_price(self.S.load_config(), product, price, size)


class Verdict(Base):
    def test_pela_web_e_guardada(self):
        S = self.S
        r = self.pb()
        self.assertEqual((r["ok"], r["veredito"], r["tamanho"]), (True, "bom", "500 g"))
        self.assertEqual(r["texto"], "R$ 21,90: abaixo do comum na web (de R$ 20,00 a R$ 30,00, em geral R$ 25,00).")
        self.assertEqual([f["titulo"] for f in r["fontes"]], ["Loja Um", "Loja Dois"], "sem repetir e só endereços")
        body = json.dumps(self.requests()[0], ensure_ascii=False)
        self.assertIn("«Café Vale 500 g», na embalagem de 500 g,", body)
        self.assertNotIn(CEP[:5], body, "nada do CEP")
        self.assertNotIn("cidade:", body.lower())
        self.assertEqual(S.usage_summary()["hoje"]["tipos"].get("preco_bom"), 1, "conta no Uso da IA")
        self.assertEqual((self.pb(price=25.5)["veredito"], self.pb(price=27)["veredito"]), ("normal", "caro"))
        self.assertEqual(len(self.requests()), 1, "a faixa guardada: um pedido só")
        if os.name != "nt":
            self.assertEqual(os.stat(S.GOOD_PRICE_FILE).st_mode & 0o777, 0o600)
        S.today_br = lambda: "2026-11-09"
        self.pb()
        self.assertEqual(len(self.requests()), 2, "7 dias depois: de novo")

    def test_o_historico_daqui_primeiro(self):
        S = self.S
        S.write_json(S.DAY_PRICES, {
            "café vale 500 g": {"nome": "Café Vale 500 g", "dias": {"2026-10-01": [30.0, "Mercado Aurora"], "2026-10-08": [31.0, "Mercado Aurora"],
                                                                     "2026-10-15": [29.0, "Mercado Brisa"], "2025-01-01": [5.0, "Mercado Aurora"]}},
            "café vale 1 kg": {"nome": "Café Vale 1 kg", "dias": {"2026-10-01": [50.0, "Mercado Aurora"]}}})
        r = self.pb(price=25)
        self.assertEqual(r["veredito"], "bom", "pela mediana daqui (30), não pela web (25)")
        self.assertEqual(r["hist"], {"media": 30.0, "dias": 3, "menor": 29.0}, "sem o de mais de 6 meses nem o de outro tamanho")
        self.assertEqual(r["texto"], "R$ 25,00: abaixo do que o EconomIA viu (R$ 30,00, a mediana de 3 dias); na web, de R$ 20,00 a R$ 30,00, em geral R$ 25,00.")
        h = S.read_json(S.DAY_PRICES, {})
        h["café vale 500 g"]["dias"]["2026-10-22"] = [60.0, "Mercado Brisa"]
        S.write_json(S.DAY_PRICES, h)
        self.assertEqual(self.pb(price=25)["hist"], {"media": 30.5, "dias": 4, "menor": 29.0}, "com 4 dias, o meio entre o 2º e o 3º (30 e 31): um dia caro não puxa")
        del h["café vale 500 g"]["dias"]["2026-10-22"]
        S.write_json(S.DAY_PRICES, h)
        self.answers(Err(500, "falhou"))
        S.today_br = lambda: "2026-11-20"
        r = self.pb(price=33)
        self.assertEqual((r["veredito"], r["fontes"], r["web"]), ("caro", [], None), "a web com erro: só o histórico")
        self.assertEqual(r["texto"], "R$ 33,00: acima do que o EconomIA viu (R$ 30,00, a mediana de 3 dias).")

    def test_so_o_historico_do_mesmo_tamanho(self):
        """O tamanho da oferta vem à parte do nome (e o item da lista pode não ter o dele): o pacote de 1 kg era comparado com o preço do de 250 g."""
        S = self.S
        days = lambda p: {f"2026-10-0{d}": [p, "Mercado Aurora"] for d in (1, 2, 3)}  # noqa: E731
        S.write_json(S.DAY_PRICES, {"cafe vale 250 g": {"nome": "Café Vale 250 g", "dias": days(12.0)}, "leite serra": {"nome": "Leite Serra", "dias": days(5.0)}})
        r = self.pb(product="Café Vale", price=26, size="1 kg")
        self.assertEqual((r["hist"], r["veredito"]), (None, "normal"), "pela web (25), não pelo de 250 g (12)")
        self.assertEqual(self.pb(product="Café Vale", price=12, size="250 g")["hist"]["media"], 12.0)
        self.offers({"categorias": [], "lista": [{"produto": "Leite Serra", "precos": {}, "base": {"quantidade": 1, "unidade": "L"}}]})
        self.assertIsNone(self.pb(product="Leite Serra", price=2.5, size="200 ml")["hist"], "o Leite Serra da lista é o de 1 L nas lojas")
        self.assertEqual(self.pb(product="Leite Serra", price=5, size="1 L")["hist"]["media"], 5.0)
        self.assertEqual(self.pb(product="Leite Serra", price=5)["hist"]["media"], 5.0, "sem saber o tamanho, como antes")

    def test_respostas_que_nao_servem(self):
        S = self.S
        self.answers({"resumo": "não achei"})
        self.assertEqual(self.pb(product="Feijão Serra 1 kg")["msg"], "A busca não achou o preço desse produto.")
        self.answers({"min": 30, "max": 20})
        self.assertEqual(self.pb(product="Óleo Sol 900 ml", price=25)["texto"], "R$ 25,00: perto do comum na web (de R$ 20,00 a R$ 30,00, em geral R$ 25,00).",
                         "o mínimo e o máximo trocados; sem o típico, o meio")
        self.answers({"tipico": 10, "fontes": "x"})
        r = self.pb(product="Sal Mar 1 kg", price=10)
        self.assertEqual((r["texto"], r["fontes"]), ("R$ 10,00: perto do comum na web (em geral R$ 10,00).", []))
        self.answers({"erro": "sem_busca"})
        self.assertTrue(self.pb(product="Mel Flor 300 g")["msg"].startswith("A IA escolhida não usou a busca na web."))
        self.answers("sem JSON")
        self.assertTrue(self.pb(product="Chá Erva 10 g")["msg"])
        self.assertEqual(self.pb(product="", price=1)["msg"], "Falta o produto ou o preço.")
        self.assertEqual(self.pb(price="x")["msg"], "Falta o produto ou o preço.")
        S._GOOD_PRICE.update(espera_ate=S.time.time() + 60, erro=None)
        n = len(self.requests())
        self.assertEqual(self.pb(product="Aveia Grão 1 kg")["msg"], "O EconomIA não viu esse produto antes, e a busca não respondeu. Tente de novo.")
        self.assertEqual(len(self.requests()), n, "esperando: nenhum pedido")

    def test_sem_o_usar_ia_nada_roda(self):
        """O Esse preço está bom? vai com o Usar IA (a escolha própria e o Gemini fixo saíram)."""
        S = self.S
        self.config(usar_ia=False)
        self.assertEqual(self.pb(), {"ok": False, "msg": S.GOOD_PRICE_DISABLED})
        self.assertEqual(self.requests(), [])
        self.assertNotIn("preco_bom", [f["nome"] for f in S.enabled_tools(S.load_config())])
        self.assertFalse(S.features(S.load_config())["preco_bom"])
        self.assertEqual(S.good_price_state(S.load_config())["modo"], "", "sem o botão")
        self.config(preco_bom="desligado")  # a escolha de antes não vale mais
        self.assertIn("preco_bom", [f["nome"] for f in S.enabled_tools(S.load_config())])
        self.assertEqual(S.good_price_state(S.load_config()), {"modo": "ia", "erro": None})

    def test_a_ferramenta(self):
        t = self.S.use_tool("preco_bom", {"produto": "Café Vale 500 g", "preco": 21.9}, "Claude")
        self.assertEqual(t, "Bom. R$ 21,90: abaixo do comum na web (de R$ 20,00 a R$ 30,00, em geral R$ 25,00).\n"
                            "Fontes: Loja Um (https://loja-um.example/cafe); Loja Dois (https://loja-dois.example/c).")
        self.config(usar_ia=False)
        self.assertEqual(self.S._tool_good_price({"produto": "Café", "preco": 1}, self.S.load_config(), {}), self.S.GOOD_PRICE_DISABLED)


class ViaCorreria(Base):
    """Com o Claude ou o Gemini do CorrerIA na IA de pesquisar, o pedido vai à central com o pesquisar."""

    def setUp(self):
        super().setUp()
        self.cr = FakeCorreria(lambda c: (200, {"data": json.dumps(RANGE), "uso": USAGE}, {}))
        self.addCleanup(self.cr.close)
        self.file = central(self.S.HUB_FILE, self.cr.url, do_research=True)
        self.config(correria=True, ia={"busca": "correria.gemini"})

    def test_vai_a_central_com_o_pesquisar(self):
        S = self.S
        r = self.pb()
        self.assertEqual((r["veredito"], [f["titulo"] for f in r["fontes"]]), ("bom", ["Loja Um", "Loja Dois"]))
        _path, hdr, body = self.cr.requests[0]
        self.assertEqual((body["ia"], body.get("pesquisar"), body["task_name"]), ("correria.gemini", True, "EconomIA: Conferir se o preço está bom"))
        self.assertEqual(hdr["Authorization"], "Bearer " + S.correria_key())
        self.assertNotIn(CEP[:5], json.dumps(body))
        self.assertEqual(self.requests(), [], "o Home Assistant não é chamado")
        self.assertIn("correria.gemini", S.usage_summary()["hoje"]["ias"], "no Uso da IA, pelo CorrerIA")

    def test_o_limite_do_dia(self):
        S = self.S
        self.cr.answer = lambda c: (429, {"erro": "Limite.", "espera": 60}, {})
        r = self.pb()
        self.assertEqual((r["ok"], r["msg"]), (False, "O limite do dia no CorrerIA acabou. Tente de novo em 1 min."))
        self.assertGreater(S._GOOD_PRICE["espera_ate"], 0)
        self.assertEqual(S.usage_summary()["hoje"]["cota"], 1)
        n = len(self.cr.requests)
        self.pb(product="Arroz Campo 5 kg")
        self.assertEqual(len(self.cr.requests), n, "esperando: nenhum pedido")
        S._GOOD_PRICE["espera_ate"] = 0
        central(self.file, self.cr.url)
        self.assertIn("não está mais disponível", self.pb(product="Mel Flor 1 kg")["msg"], "o CorrerIA deixou de pesquisar: a escolhida saiu")
        self.assertEqual(len(self.cr.requests), n)


class RouteList(Base):
    def setUp(self):
        super().setUp()
        S = self.S
        self.srv = S.ThreadingHTTPServer(("127.0.0.1", 0), S.Panel)
        self.srv.daemon_threads = True
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        self.offers({"versao": 2, "categorias": [{"id": "mercados", "nome": "Mercados", "redes": [{"id": "aurora", "nome": "Mercado Aurora"}], "lojas": [],
                                                   "ofertas": [{"id": "of1", "rede": "aurora", "produto": "Café Vale · 500 g", "preco_oferta": 21.9}]}]})

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        super().tearDown()

    def asks(self, method, full_path, body=None):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{full_path}", data=json.dumps(body).encode() if body is not None else None,
                                     method=method, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read())

    def test_as_rotas(self):
        S = self.S
        self.assertEqual(self.asks("GET", "/api/integracoes")["preco_bom"], {"modo": "ia", "erro": None})
        j = self.asks("POST", "/api/preco-bom", {"id": "of1"})
        self.assertEqual((j["veredito"], j["tamanho"]), ("bom", "500 g"))
        self.assertIn("«Café Vale», na embalagem de 500 g,", json.dumps(self.requests()[0], ensure_ascii=False))
        self.assertEqual(self.asks("POST", "/api/preco-bom", {"id": "sumiu"}), {"ok": False, "msg": S.OFFER_GONE})
        self.assertEqual(self.asks("POST", "/api/preco-bom", {"produto": "Café Vale 500 g", "preco": 27})["veredito"], "caro")
        self.asks("PUT", "/api/integracoes", {"preco_bom": "desligado"})
        self.assertNotIn("preco_bom", S.load_config(), "1.125.0: a escolha própria saiu")
        self.config(usar_ia=False)
        self.assertEqual(self.asks("GET", "/api/integracoes")["preco_bom"]["modo"], "", "sem o botão")
        self.assertEqual(self.asks("POST", "/api/preco-bom", {"id": "of1"}), {"ok": False, "msg": S.GOOD_PRICE_DISABLED})
