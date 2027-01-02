"""O Limite por mês da categoria do mercado, do GerencIA 1.216.0: a categoria que vale, o que é pedido (só com a chave ligada), o que a página recebe
e a linha do Roteiro nas ferramentas. Dados inventados."""
import json
import os
import sys
import unittest

from support import APP, Scenario
from test_restocking import InventariaFalso as FakeApp  # a mesma casa de mentira: uma rota com chave, e a `resposta` que se troca

if APP not in sys.path:
    sys.path.insert(0, APP)
from services import spending_limit  # noqa: E402

MONTH = {"versao": "1.216.0", "ate": "2026-11-30", "limites": [{"nome": "Restaurante", "gasto": 100, "limite": 300}, {"nome": "Mercado", "gasto": 420.5, "limite": 800}]}


class Accounts(unittest.TestCase):
    def test_limpa_o_que_veio_torto(self):
        bad = ["x", {"nome": ""}, {"nome": "Feira", "gasto": -1, "limite": 5}, {"nome": "Feira", "gasto": 1, "limite": 0}, {"nome": "Feira", "gasto": True, "limite": 5}, {"nome": "Feira", "gasto": 1}]
        self.assertEqual(spending_limit.clean({"limites": bad + [{"nome": " Casa  da Ana ", "gasto": 1.239, "limite": 5}]}), [{"nome": "Casa da Ana", "gasto": 1.24, "limite": 5.0}])
        for nothing_val in (None, [], {}, {"limites": "x"}):
            self.assertEqual(spending_limit.clean(nothing_val), [])

    def test_a_categoria_que_vale(self):
        cs = [{"nome": n, "gasto": 0, "limite": 1} for n in ("Alimentação", "Feira", "Casa", "Supermercado")]
        self.assertEqual(spending_limit.chooses(cs)["nome"], "Supermercado")
        self.assertEqual(spending_limit.chooses(cs[:3])["nome"], "Feira")
        self.assertEqual(spending_limit.chooses(cs[:1])["nome"], "Alimentação")
        self.assertEqual(spending_limit.chooses(cs, "casa")["nome"], "Casa", "a escolhida manda")
        self.assertEqual(spending_limit.chooses(cs, "Carro")["nome"], "Supermercado", "a escolhida perdeu o limite")
        self.assertIsNone(spending_limit.chooses(cs[2:3]))

    def test_a_frase(self):
        brl = lambda v: f"R$ {v:.2f}"  # noqa: E731
        t = lambda g: spending_limit.text({"nome": "Mercado", "gasto": g, "limite": 800.0}, "2026-11-30", brl)  # noqa: E731
        self.assertEqual(t(420.5), "Limite por mês no GerencIA (Mercado): R$ 420.50 de R$ 800.00; sobram R$ 379.50 até 30/11.")
        self.assertTrue(t(850).endswith("já passou R$ 50.00, e o mês vai até 30/11."))
        self.assertTrue(t(800).endswith("acabou, e o mês vai até 30/11."))


class FromGerencia(Scenario):
    def setUp(self):
        super().setUp()
        self.S._LIMITS.update(t=0.0, d=None)
        self.ge = FakeApp("chave-ge")
        self.ge.response = (200, MONTH)

    def tearDown(self):
        self.ge.closes()
        super().tearDown()

    def writes(self, **more):
        os.makedirs(os.path.join(self.S.SHARE_HOME, "gerencia"), exist_ok=True)
        with open(os.path.join(self.S.SHARE_HOME, "gerencia", "integracao.json"), "w", encoding="utf-8") as f:
            json.dump({"url": self.ge.url, "chave": "chave-ge", "limites": "/api/integracao/limites", **more}, f)

    def sees(self, **restock):
        self.S._LIMITS.update(t=0.0, d=None)
        return self.S.grocery_limit({"repor": restock})

    def test_desligado_nada_e_pedido(self):
        self.writes()
        self.assertEqual(self.sees(), {"tem": True, "ligado": False, "aviso": "", "categorias": []})
        self.assertEqual(self.ge.requests, [])

    def test_o_mercado_e_a_escolhida(self):
        self.assertEqual(self.sees(limite=True)["aviso"], "O GerencIA não está nesta casa.")
        self.writes()
        self.assertEqual(self.sees(limite=True), {"tem": True, "ligado": True, "aviso": "", "categorias": ["Mercado", "Restaurante"], "ate": "2026-11-30", "nome": "Mercado", "gasto": 420.5, "limite": 800.0})
        self.assertEqual(self.ge.requests, [("/api/integracao/limites", "Bearer chave-ge", "EconomIA")])
        self.assertEqual(self.sees(limite=True, limite_cat="Restaurante")["nome"], "Restaurante")
        n = len(self.ge.requests)
        self.S.grocery_limit({"repor": {"limite": True}})
        self.assertEqual(len(self.ge.requests), n, "por um minuto, a mesma resposta")

    def test_o_que_falta_no_gerencia(self):
        self.writes(limites=None)
        self.assertEqual(self.sees(limite=True)["aviso"], "Atualize o GerencIA (1.216.0 ou mais novo).")
        self.writes()
        self.ge.response = (200, dict(MONTH, limites=[]))
        self.assertEqual(self.sees(limite=True)["aviso"], "Ponha o Limite por mês na categoria, no GerencIA: Mais › Caixa › Categorias.")
        self.ge.response = (200, dict(MONTH, limites=MONTH["limites"][:1]))
        r = self.sees(limite=True)
        self.assertEqual((r["aviso"], r["categorias"], "limite" in r), ("Escolha a categoria do mercado.", ["Restaurante"], False))
        for bad in ((500, {}), (200, []), (200, dict(MONTH, ate="30/11"))):
            self.ge.response = bad
            self.assertEqual(self.sees(limite=True)["aviso"], "Sem resposta do GerencIA.", bad)
        self.writes(url="ftp://x", ip_url="")
        self.assertEqual(self.sees(limite=True)["aviso"], "Sem resposta do GerencIA.")

    def test_nas_ferramentas(self):
        self.writes()
        self.S.totals_by_store = lambda cfg, of, only_missing=False: ([("m1", {"itens": 1, "total": 10.0})], 1, {"lojas": ["m1"], "linhas": [{"item": {"produto": "Leite", "n": 1, "escolha": False}, "loja": {"rede": "m1", "online": False}, "valor": 10.0}], "fora": [], "sem_preco": [], "total": 10.0}, {"m1": {"nome": "Mercado Solaris", "dist": 1.0}})
        self.S.followed_networks = lambda cfg, of: ({}, lambda r: True)
        cfg = {"lista": ["Leite"], "repor": {"limite": True}}
        self.assertIn("Limite por mês no GerencIA (Mercado): R$ 420,50 de R$ 800,00; sobram R$ 379,50 até 30/11.", self.S._tool_itinerary({}, cfg, {}).replace("\xa0", " "))
        self.S._LIMITS.update(t=0.0, d=None)
        self.assertNotIn("Limite por mês", self.S._tool_itinerary({}, dict(cfg, repor={}), {}))


if __name__ == "__main__":
    unittest.main()
