"""Preço médio de mercado de venda de usados no Brasil, pela IA: na ficha de qualquer item da casa ou bem (com Usar este valor e Desfazer) e em
Pesquisas da IA › Preços de mercado (para as categorias fixas: Eletrônicos, Utilidades e Veículos), com busca em lote, escolher quais, apagar e
limpar."""
import os
import time
import unittest
import unittest.mock as mock

from _boot import UnitBase, server as S

from _boot import helpers


def _wait(jid, limit=4.0):
    t0 = time.time()
    while time.time() - t0 < limit:
        j = S.WEB_JOBS.get(jid)
        if not j or j.get("stage") != "busy":
            return j
        time.sleep(0.02)
    return S.WEB_JOBS.get(jid)


class MarketUnit(UnitBase):
    def setUp(self):
        super().setUp()
        self.tv = self.item("sal-007")
        self.store.settings["consumiveis"] = True
        self.cons_room = self.store.create_room({"kind": "consumiveis"})["id"]
        self.cons = self.store.create_items([{"room": self.cons_room, "name": "Sabonete Exemplo", "dur": 30}], "Ana")[0]

    def test_merc_num_e_clean(self):
        self.assertEqual(S._market_num(450), 450.0)
        self.assertEqual(S._market_num("R$ 1.250,50"), 1250.5)
        self.assertEqual(S._market_num("1,250.50"), 1250.5)
        self.assertEqual(S._market_num("1.200.000"), 1200000.0)
        self.assertEqual(S._market_num("1,200"), 1200.0)
        self.assertEqual([S._market_num(t) for t in ("R$ 1.250", "12.900", "1250.5", "0.900")], [1250.0, 12900.0, 1250.5, 0.9], "sem os centavos, o ponto é o do milhar")
        self.assertIsNone(S._market_num(True))
        self.assertIsNone(S._market_num(0))
        self.assertIsNone(S._market_num("abc"))
        self.assertIsNone(S._market_num("12,34,56"))
        c = S.market_clean({"produto": " TV  55 ", "preco_min": "600", "preco_max": "400", "resumo": "  Bom estado. ",
                          "fontes": [{"url": "https://www.olx.com.br/a", "titulo": "OLX"}, {"url": "javascript:alert(1)"}, "https://www.olx.com.br/a"]})
        self.assertEqual((c["preco_min"], c["preco_max"], c["preco_medio"]), (400.0, 600.0, 500.0))
        self.assertEqual(c["produto"], "TV 55")
        self.assertEqual(c["resumo"], "Bom estado.")
        self.assertEqual(len(c["fontes"]), 1)
        self.assertEqual(S.market_clean("nada")["preco_medio"], None)

    def test_prompt_fala_em_usado_no_brasil(self):
        p = S.market_prompt(self.tv)
        self.assertIn(self.tv["name"], p)
        self.assertIn("USADO no Brasil", p)
        self.assertIn('"preco_medio"', p)

    def test_ai_find_merc_erros_e_sucesso(self):
        with mock.patch.object(S, "AI_MOCK", True):
            r = S.ai_find_market(self.tv, "ai_task.simulado")
        self.assertEqual(r["preco_medio"], S.MOCK_MARKET["preco_medio"])
        with mock.patch.object(S, "ai_call_text", return_value="texto sem json"):
            self.assertApiError(502, S.ai_find_market, self.tv, "ai_task.x", msg_part="Não deu para ler a resposta da IA")
        with mock.patch.object(S, "ai_call_text", return_value='{"erro": "sem_busca"}'):
            self.assertApiError(502, S.ai_find_market, self.tv, "ai_task.x", msg_part="busca na web")
        with mock.patch.object(S, "ai_call_text", return_value='{"resumo": "Nada"}'):
            self.assertApiError(502, S.ai_find_market, self.tv, "ai_task.x", msg_part="não achou o preço de usado")
        with mock.patch.object(S, "ai_call_text", return_value={"preco_medio": 980, "preco_min": 850, "preco_max": 1100, "resumo": "Média OLX"}):
            r2 = S.ai_find_market(self.tv, "ai_task.x")
        self.assertEqual((r2["preco_medio"], r2["preco_min"], r2["preco_max"]), (980.0, 850.0, 1100.0))

    def test_salvar_invalidar_apagar_e_consumivel(self):
        self.assertApiError(404, S.market_item, "nao-existe")
        self.assertApiError(400, S.market_item, self.cons["id"], msg_part="consumíveis")
        self.store.settings["ai"] = False
        self.assertApiError(409, S.market_item, self.tv["id"])
        self.store.settings["ai"] = True
        was_saved = S.market_save(self.tv["id"], {"produto": self.tv["name"], "preco_medio": 1200.0, "preco_min": 1000.0, "preco_max": 1400.0, "resumo": "Ok", "fontes": []})
        self.assertEqual(S.market_of(self.tv["id"])["preco_medio"], 1200.0)
        self.assertIn("at", was_saved)
        # mudar nome invalida
        self.store.update_item(self.tv["id"], {"name": self.tv["name"] + " Novo"}, "Ana")
        self.assertEqual(S.market_of(self.tv["id"]), {})
        S.market_save(self.tv["id"], {"produto": "X", "preco_medio": 1300.0, "preco_min": None, "preco_max": None, "resumo": "", "fontes": []})
        S.market_dismiss(self.tv["id"])
        self.assertEqual(S.market_of(self.tv["id"]), {})

    def test_job_item_unico(self):
        self.assertApiError(503, S.market_job_start, {"item": self.tv["id"]})
        self.assertApiError(503, S.research_market, self.tv["id"])
        with mock.patch.object(S, "AI_MOCK", True):
            jid = S.market_job_start({"item": self.tv["id"]})["id"]
            st = _wait(jid)
        self.assertEqual(st["stage"], "done")
        self.assertEqual(st["mercado"]["preco_medio"], S.MOCK_MARKET["preco_medio"])
        self.assertEqual(S.market_of(self.tv["id"])["preco_medio"], S.MOCK_MARKET["preco_medio"])
        # erro ApiError e erro genérico no job
        with mock.patch.object(S, "SUPERVISOR_TOKEN", "tok"), mock.patch.object(S, "research_market", side_effect=S.ApiError(502, "Falha IA")):
            jid2 = S.market_job_start({"item": self.tv["id"]})["id"]
            st2 = _wait(jid2)
        self.assertEqual((st2["stage"], st2["msg"]), ("error", "Falha IA"))
        with mock.patch.object(S, "SUPERVISOR_TOKEN", "tok"), mock.patch.object(S, "research_market", side_effect=RuntimeError("boom")):
            jid3 = S.market_job_start({"item": self.tv["id"]})["id"]
            st3 = _wait(jid3)
        self.assertEqual(st3["stage"], "error")

    def test_overview_lote_e_limpar(self):
        # adiciona um veículo em Bens e uma utilidade para conferir todas as 3 categorias fixas
        assets_id = self.store.create_room({"kind": "bens"})["id"]
        car = self.store.create_items([{"room": assets_id, "name": "Carro Exemplo 2020", "cat": "veiculos", "value": 50000}], "Ana")[0]
        ov = S.market_overview()
        self.assertIn(self.tv["id"], ov["itens"])
        self.assertIn(car["id"], ov["itens"])
        self.assertNotIn(self.cons["id"], ov["itens"])
        self.assertApiError(503, S.market_batch_start, {})
        with mock.patch.object(S, "AI_MOCK", True):
            self.assertApiError(400, S.market_batch_start, {"itens": "nao-lista"})
            self.assertApiError(400, S.market_batch_start, {"itens": [self.cons["id"]]})
            # pesquisar os escolhidos
            jid = S.market_batch_start({"itens": [self.tv["id"], car["id"]]})["id"]
            # se já tem andando, devolve o mesmo
            self.assertEqual(S.market_batch_start({"itens": [self.tv["id"]]})["id"], jid)
            st = _wait(jid)
        self.assertEqual(st["stage"], "done")
        self.assertEqual(st["summary"]["pesquisados"], 2)
        self.assertEqual(S.market_of(car["id"])["preco_medio"], S.MOCK_MARKET["preco_medio"])
        # limpar apaga tudo e cancela job andando
        S.WEB_JOBS["a" * 16] = {"kind": "merc-lote", "stage": "busy", "msg": "…", "at": time.time()}
        S.market_clear()
        self.assertEqual(S.market_of(self.tv["id"]), {})
        self.assertNotIn("a" * 16, S.WEB_JOBS)

    def test_lote_faltam_erros_e_cota(self):
        # cria um segundo item igual em outro cômodo para testar cópia de grupo
        other_room = next(r["id"] for r in self.store.data["rooms"] if not r.get("kind") and r["id"] != self.tv["room"])
        is_equal = self.store.create_items([{"room": other_room, "name": self.tv["name"], "cat": "eletronicos", "details": self.tv.get("details") or ""}], "Ana")[0]
        S.market_save(self.tv["id"], {"produto": self.tv["name"], "preco_medio": 900.0, "preco_min": 800.0, "preco_max": 1000.0, "resumo": "Ok", "fontes": []})
        # erro por item segue; cota para o lote
        with mock.patch.object(S, "SUPERVISOR_TOKEN", "tok"), mock.patch.object(S, "ai_find_market", side_effect=S.ApiError(502, "Não achou")):
            jid = S.market_batch_start({})["id"]
            st = _wait(jid)
        # o item igual recebeu a cópia do grupo sem chamar IA
        self.assertEqual(S.market_of(is_equal["id"])["preco_medio"], 900.0)
        self.assertEqual(st["stage"], "done")
        self.assertGreaterEqual(st["summary"]["erros"], 1)
        # erro de cota interrompe o lote
        with mock.patch.object(S, "SUPERVISOR_TOKEN", "tok"), mock.patch.object(S, "ai_find_market", side_effect=S.ApiError(429, "A cota da IA acabou.")):
            jid2 = S.market_batch_start({"itens": [self.tv["id"]]})["id"]
            st2 = _wait(jid2)
        self.assertEqual(st2["stage"], "error")
        self.assertIn("cota", st2["msg"])
        # todos já têm preço no lote faltam
        S.market_save(self.tv["id"], {"produto": "X", "preco_medio": 900.0, "preco_min": None, "preco_max": None, "resumo": "", "fontes": []})
        for it in S.visible_data(consumables=False)[1]:
            if it.get("cat") in S.MARKET_CATS:
                S.market_save(it["id"], {"produto": it["name"], "preco_medio": 100.0, "preco_min": None, "preco_max": None, "resumo": "", "fontes": []})
        with mock.patch.object(S, "AI_MOCK", True):
            self.assertApiError(400, S.market_batch_start, {}, msg_part="já têm preço")
        # erro inesperado no lote
        with mock.patch.object(S, "SUPERVISOR_TOKEN", "tok"), mock.patch.object(S, "ai_find_market", side_effect=RuntimeError("boom")):
            jid3 = S.market_batch_start({"itens": [self.tv["id"]]})["id"]
            st3 = _wait(jid3)
        self.assertEqual(st3["stage"], "error")

    def test_rotas_http(self):
        out = []

        class FakeH:
            def __init__(self, body=None):
                self._b = body or {}

            def read_body(self):
                return self._b

            def send_json(self, data, status=200):
                out.append((status, data))

        with mock.patch.object(S, "AI_MOCK", True):
            S.r_grocery_get(FakeH(), {"item": [self.tv["id"]]})
            self.assertEqual(out[-1], (200, {}))
            S.r_grocery_start(FakeH({"item": self.tv["id"]}), {})
            self.assertEqual(out[-1][0], 202)
            jid = out[-1][1]["id"]
            _wait(jid)
            S.r_grocery_status(FakeH(), jid, {})
            self.assertEqual(out[-1][1]["stage"], "done")
            S.r_grocery_all(FakeH(), {})
            self.assertIn(self.tv["id"], out[-1][1]["itens"])
            S.r_grocery_batch(FakeH({"itens": [self.tv["id"]]}), {})
            self.assertEqual(out[-1][0], 202)
            _wait(out[-1][1]["id"])
            S.r_grocery_del(FakeH(), {"item": [self.tv["id"]]})
            self.assertEqual(S.market_of(self.tv["id"]), {})
            S.r_grocery_del(FakeH(), {"todos": ["1"]})
            self.assertEqual(out[-1], (200, {}))

    def test_tela_e_previa(self):
        base = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        read = lambda *p: open(os.path.join(base, *p), encoding="utf-8")
        js = helpers.screen_source()
        with read("app", "web", "style.css") as f:
            css = f.read()
        with read("preview", "preview.js") as f:
            prev = f.read()
        self.assertIn('["mercado", "Preços de mercado", "wallet"]', js)
        self.assertIn('data-slot="item-merc"', js)
        self.assertIn('data-act="merc-usar"', js)
        self.assertIn('mercado: "Preço de mercado do item"', js)  # O nome claro no Uso da IA
        self.assertIn(".market-val", css)
        self.assertIn('api/mercado/todos', prev)


if __name__ == "__main__":
    unittest.main()
