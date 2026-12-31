"""O Avaliar: a IA com a busca na web procura as avaliações do produto exato; só fica o que tem link; a média pelas avaliações de cada fonte; 3 prós,
3 contras e 3 alertas; o veredito contra o item de agora; «Não achei avaliações desse produto»; guardada 30 dias (o Avaliar de novo pergunta outra
vez); conta no Uso da IA; a ferramenta economia_avaliar_produto do CorrerIA. A IA é de mentira e os produtos, inventados."""
import json
from datetime import datetime, timedelta, timezone

from support import Scenario
from fake_ha import Err
from test_api_flows import Server

MILK, MOUNTAINS = "Leite Vaca Feliz 1 L", "Leite Serra Azul 1 L"
L = "https://avaliacoes.exemplo.test/"
RESP = {"fontes": [{"site": "Mercado Livre", "nota": 4.8, "de": 5, "avaliacoes": "1.000 avaliações", "link": L + "ml"},
                   {"site": "Loja Exemplo", "nota": "8,0", "de": 10, "avaliacoes": 250, "link": L + "loja"},
                   {"site": "Sem link", "nota": 5, "avaliacoes": 9999},
                   {"site": "Sem nota nem número", "link": L + "nada"}],
        "pros": [{"texto": "Cremoso", "link": L + "p1"}, {"texto": "Sem link"}, {"texto": "Rende", "link": L + "p2"},
                 {"texto": "Barato", "link": L + "p3"}, {"texto": "Quarto", "link": L + "p4"}],
        "contras": [{"texto": "Tampa vaza", "link": L + "c1"}, "texto solto"],
        "alertas": [{"texto": "Várias reclamações da tampa", "link": "ftp://errado"}, {"texto": "Embalagem amassa", "link": L + "a1"}],
        "veredito": {"comparado": "melhor", "texto": "Vale a pena."}}


class CleaningList(Scenario):
    def test_so_fica_o_que_tem_link(self):
        S = self.S
        d = S.clean_rating(RESP, MILK)
        self.assertEqual([(f["site"], f["nota"], f["avaliacoes"]) for f in d["fontes"]], [("Mercado Livre", 4.8, 1000), ("Loja Exemplo", 4.0, 250)])
        self.assertEqual(d["media"], round((4.8 * 1000 + 4.0 * 250) / 1250, 1))
        self.assertEqual(d["total"], 1250)
        self.assertEqual([p["texto"] for p in d["pros"]], ["Cremoso", "Rende", "Barato"], "sem link sai; no máximo 3")
        self.assertEqual([p["texto"] for p in d["contras"]], ["Tampa vaza"])
        self.assertEqual([p["texto"] for p in d["alertas"]], ["Embalagem amassa"], "um link que não é da web sai")
        self.assertEqual(d["veredito"], {"comparado": "", "texto": "Vale a pena.", "link": L + "ml"}, "sem o item de agora, sem comparação; o link da primeira fonte")
        self.assertFalse(d["nada"])
        c = S.clean_rating(RESP, MOUNTAINS, MILK)
        self.assertEqual((c["veredito"]["comparado"], c["atual"]), ("melhor", MILK))
        n = S.clean_rating({"fontes": [{"site": "X", "nota": 4}], "pros": [{"texto": "sem link"}], "veredito": {"texto": "bom", "link": L}}, MILK)
        self.assertEqual((n["nada"], n["veredito"], n["media"]), (True, None, None))
        self.assertTrue(S.clean_rating({"nada": True}, MILK)["nada"])
        self.assertIsNone(S._qty_ratings(True))
        self.assertIsNone(S._qty_ratings(-3))
        self.assertIsNone(S._qty_ratings("nenhuma"))
        self.assertEqual(S.usage_kind("EconomIA: Avaliar um produto pelas avaliações"), "avaliar")


LONG = "Ração seca Bom Bicho para gatos adultos castrados, sabor salmão com arroz integral, vegetais selecionados e fibras naturais, pacote econômico com fecho que abre e fecha, de 10,1 kg"


class Rate(Scenario):
    def ready(self, product, current=None):
        return self.waits(lambda: self.S.rating_state(product, current)["estado"] in ("pronto", "erro") and self.S.rating_state(product, current), msg="a avaliação não terminou")

    def test_o_nome_comprido(self):
        """A janela pergunta pelo nome inteiro (até 200 letras): guardada com 160, a avaliação nunca aparecia."""
        self.config()
        self.ha.ai_answers("Avaliar um produto", RESP)
        self.assertEqual(self.S.request_rating(LONG)[0], 202)
        self.assertEqual(self.ready(LONG)["estado"], "pronto")

    def test_guarda_30_dias_e_de_novo(self):
        S, ha = self.S, self.ha
        self.config()
        ha.ai_answers("Avaliar um produto", RESP)
        self.assertEqual(S.rating_state(MILK)["estado"], "novo")
        st, d = S.request_rating(MILK)
        self.assertEqual((st, d["estado"]), (202, "buscando"))
        d = self.ready(MILK)
        self.assertEqual((d["estado"], d["media"], len(d["pros"])), ("pronto", 4.6, 3))
        self.assertEqual(len(ha.ai_calls), 1)
        instr = ha.ai_calls[0]["instructions"]
        for excerpt in (MILK, "Reclame Aqui", "Mercado Livre", "Amazon", "link", "sem_busca", "Vale a pena"):
            self.assertIn(excerpt, instr)
        self.assertEqual(ha.ai_calls[0]["task_name"], "EconomIA: Avaliar um produto pelas avaliações")
        self.assertIn("avaliar", json.dumps(S.usage_summary(), ensure_ascii=False), "conta no Uso da IA")
        # guardada: sem chamar a IA de novo
        self.assertEqual(S.request_rating(MILK)[0], 200)
        self.assertEqual(len(ha.ai_calls), 1)
        # o Avaliar de novo pergunta outra vez
        self.assertEqual(S.request_rating(MILK, once_more=True)[0], 202)
        self.waits(lambda: len(ha.ai_calls) == 2 and S.rating_state(MILK)["estado"] == "pronto")
        # depois de 30 dias, vale perguntar de novo
        everything = S.read_json(S.RATINGS)
        everything[S.rating_key(MILK)]["em"] = (datetime.now(timezone.utc) - timedelta(days=31)).isoformat()
        S.write_json(S.RATINGS, everything)
        self.assertEqual(S.rating_state(MILK)["estado"], "novo")
        everything[S.rating_key(MILK)]["em"] = "não é data"
        S.write_json(S.RATINGS, everything)
        self.assertIsNone(S.stored_rating(MILK))

    def test_contra_o_item_de_agora(self):
        S, ha = self.S, self.ha
        self.config()
        ha.ai_answers("Avaliar um produto", RESP)
        self.assertEqual(S.request_rating(MOUNTAINS, MILK)[0], 202)
        d = self.ready(MOUNTAINS, MILK)
        self.assertEqual((d["veredito"]["comparado"], d["atual"]), ("melhor", MILK))
        self.assertIn("compare com o item de agora da lista, «" + MILK + "»", ha.ai_calls[0]["instructions"])
        self.assertEqual(S.rating_state(MOUNTAINS)["estado"], "novo", "sem o item de agora é outra avaliação")
        # o item igual ao produto: sem comparação
        _st, d = S.request_rating(MILK, " leite vaca  feliz 1 l ")
        self.assertNotIn("atual", d)
        self.ready(MILK)
        self.assertEqual(S.rating_key(MILK, MILK), S.rating_key(MILK))

    def test_nada_e_os_erros(self):
        S, ha = self.S, self.ha
        self.config()
        self.assertEqual(S.request_rating(" x "), (400, {"erro": "Mande o produto."}))
        ha.ai_answers("Avaliar um produto", {"nada": True}, times=1)
        S.request_rating(MILK)
        d = self.ready(MILK)
        self.assertTrue(d["nada"])
        self.assertEqual(S.REVIEW_NOT_FOUND, "Não achei avaliações desse produto.")
        # a IA sem a busca na web
        ha.ai_answers("Avaliar um produto", {"erro": "sem_busca"}, times=1)
        S.request_rating(MOUNTAINS)
        d = self.ready(MOUNTAINS)
        self.assertEqual(d["estado"], "erro")
        self.assertIn("A IA escolhida não usou a busca na web", d["msg"])
        # texto solto, sem o JSON
        ha.ai_answers("Avaliar um produto", "Achei que é bom.", times=1)
        S.request_rating(MOUNTAINS, once_more=True)
        self.waits(lambda: S.rating_state(MOUNTAINS).get("msg") == "A IA não respondeu do jeito esperado. Tente de novo.")
        # a IA falhou depois de uma guardada: fica a guardada, com o porquê
        ha.ai_answers("Avaliar um produto", Err(500, "falhou"), times=1)
        S.request_rating(MILK, once_more=True)
        d = self.waits(lambda: S.rating_state(MILK).get("erro") and S.rating_state(MILK))
        self.assertEqual(d["estado"], "pronto")
        # um erro qualquer no meio: a janela não fica girando
        orig = S.clean_rating
        S.clean_rating = lambda *a: 1 / 0
        try:
            ha.ai_answers("Avaliar um produto", RESP, times=1)
            S.request_rating("Sabão Brilhex 1 kg")
            d = self.ready("Sabão Brilhex 1 kg")
            self.assertEqual((d["estado"], d["msg"]), ("erro", "A avaliação falhou. Tente de novo."))
        finally:
            S.clean_rating = orig
        # a IA desligada: nem pede
        before = len(ha.ai_calls)
        self.config(usar_ia=False)
        self.assertEqual(S.request_rating("Detergente Brilhex 500 ml"), (400, {"erro": S.AI_DISABLED}))
        with self.assertRaises(S.SearchError):
            S.rate_now("Detergente Brilhex 500 ml")
        self.assertEqual(len(ha.ai_calls), before)

    def test_buscando_nao_pede_duas_vezes(self):
        S = self.S
        self.config()
        with S._RATE_LOCK:
            S.RATING_NOW[S.rating_key(MILK)] = {"estado": "buscando"}
        try:
            self.assertEqual(S.request_rating(MILK, once_more=True), (202, {"produto": MILK, "estado": "buscando"}))
            self.assertEqual(self.ha.ai_calls, [])
        finally:
            S.RATING_NOW.clear()


class Tool(Scenario):
    def test_economia_avaliar_produto(self):
        S, ha = self.S, self.ha
        cfg = self.config()
        ha.ai_answers("Avaliar um produto", RESP)
        d = json.loads(S._tool_rate({"produto": MOUNTAINS, "comparar_com": MILK}, cfg, {}))
        self.assertEqual((d["produto"], d["atual"], d["veredito"]["comparado"], d["media"]), (MOUNTAINS, MILK, "melhor", 4.6))
        self.assertNotIn("nada", d)
        S._tool_rate({"produto": MOUNTAINS, "comparar_com": MILK}, cfg, {})
        self.assertEqual(len(ha.ai_calls), 1, "a guardada")
        S._tool_rate({"produto": MOUNTAINS, "comparar_com": MOUNTAINS, "de_novo": True}, cfg, {})
        self.assertEqual(len(ha.ai_calls), 2)
        ha.ai_answers("Avaliar um produto", {"nada": True}, times=1)
        ha.ai_rules.insert(0, ha.ai_rules.pop())
        self.assertEqual(S._tool_rate({"produto": MILK}, cfg, {}), "Não achei avaliações desse produto.")
        ha.ai_answers("Avaliar um produto", Err(500, "falhou"), times=1)
        ha.ai_rules.insert(0, ha.ai_rules.pop())
        with self.assertRaises(S.ToolError):
            S._tool_rate({"produto": "Café Serra Azul 500 g"}, cfg, {})
        with self.assertRaises(S.ToolError):
            S._tool_rate({"produto": "x"}, cfg, {})
        without = self.config(usar_ia=False)
        with self.assertRaises(S.ToolError):
            S._tool_rate({"produto": MILK}, without, {})
        self.assertNotIn("avaliar_produto", [f["nome"] for f in S.enabled_tools(without)])
        self.assertIn("avaliar_produto", [f["nome"] for f in S.enabled_tools(cfg)])


class RouteList(Server):
    def test_rotas(self):
        self.config()
        self.ha.ai_answers("Avaliar um produto", RESP)
        self.assertEqual(self.asks("GET", "/api/avaliar?produto=x"), (200, {"erro": "Mande o produto."}))
        self.assertEqual(self.asks("GET", "/api/avaliar?produto=" + MILK.replace(" ", "%20"))[1]["estado"], "novo")
        st, d = self.asks("POST", "/api/avaliar", {"produto": MILK, "atual": MOUNTAINS})
        self.assertEqual((st, d["estado"], d["atual"]), (202, "buscando", MOUNTAINS))
        self.waits("/api/avaliar?produto=" + MILK.replace(" ", "%20") + "&atual=" + MOUNTAINS.replace(" ", "%20"), lambda d: d["estado"] == "pronto")
        st, d = self.asks("POST", "/api/avaliar", {"produto": MILK, "atual": MOUNTAINS})
        self.assertEqual((st, d["estado"], d["media"]), (200, "pronto", 4.6))
        self.assertEqual(self.asks("POST", "/api/avaliar", {"produto": ""})[0], 400)
        self.assertEqual(self.asks("POST", "/api/avaliar", raw=b"{")[0], 400)
