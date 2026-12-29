"""O Limite por mês da categoria do mercado, do GerencIA 1.216.0: a categoria que vale, o que é pedido (só com a chave ligada), o que a página recebe
e a linha do Roteiro nas ferramentas. Dados inventados."""
import json
import os
import sys
import unittest

from support import APP, Cenario
from test_restocking import InventariaFalso as AppFalso  # a mesma casa de mentira: uma rota com chave, e a `resposta` que se troca

if APP not in sys.path:
    sys.path.insert(0, APP)
from services import spending_limit  # noqa: E402

MES = {"versao": "1.216.0", "ate": "2026-11-30", "limites": [{"nome": "Restaurante", "gasto": 100, "limite": 300}, {"nome": "Mercado", "gasto": 420.5, "limite": 800}]}


class Contas(unittest.TestCase):
    def test_limpa_o_que_veio_torto(self):
        ruins = ["x", {"nome": ""}, {"nome": "Feira", "gasto": -1, "limite": 5}, {"nome": "Feira", "gasto": 1, "limite": 0}, {"nome": "Feira", "gasto": True, "limite": 5}, {"nome": "Feira", "gasto": 1}]
        self.assertEqual(spending_limit.limpa({"limites": ruins + [{"nome": " Casa  da Ana ", "gasto": 1.239, "limite": 5}]}), [{"nome": "Casa da Ana", "gasto": 1.24, "limite": 5.0}])
        for nada in (None, [], {}, {"limites": "x"}):
            self.assertEqual(spending_limit.limpa(nada), [])

    def test_a_categoria_que_vale(self):
        cs = [{"nome": n, "gasto": 0, "limite": 1} for n in ("Alimentação", "Feira", "Casa", "Supermercado")]
        self.assertEqual(spending_limit.escolhe(cs)["nome"], "Supermercado")
        self.assertEqual(spending_limit.escolhe(cs[:3])["nome"], "Feira")
        self.assertEqual(spending_limit.escolhe(cs[:1])["nome"], "Alimentação")
        self.assertEqual(spending_limit.escolhe(cs, "casa")["nome"], "Casa", "a escolhida manda")
        self.assertEqual(spending_limit.escolhe(cs, "Carro")["nome"], "Supermercado", "a escolhida perdeu o limite")
        self.assertIsNone(spending_limit.escolhe(cs[2:3]))

    def test_a_frase(self):
        reais = lambda v: f"R$ {v:.2f}"  # noqa: E731
        t = lambda g: spending_limit.texto({"nome": "Mercado", "gasto": g, "limite": 800.0}, "2026-11-30", reais)  # noqa: E731
        self.assertEqual(t(420.5), "Limite por mês no GerencIA (Mercado): R$ 420.50 de R$ 800.00; sobram R$ 379.50 até 30/11.")
        self.assertTrue(t(850).endswith("já passou R$ 50.00, e o mês vai até 30/11."))
        self.assertTrue(t(800).endswith("acabou, e o mês vai até 30/11."))


class DoGerencia(Cenario):
    def setUp(self):
        super().setUp()
        self.S._LIMITES.update(t=0.0, d=None)
        self.ge = AppFalso("chave-ge")
        self.ge.resposta = (200, MES)

    def tearDown(self):
        self.ge.fecha()
        super().tearDown()

    def grava(self, **mais):
        os.makedirs(os.path.join(self.S.SHARE_CASA, "gerencia"), exist_ok=True)
        with open(os.path.join(self.S.SHARE_CASA, "gerencia", "integracao.json"), "w", encoding="utf-8") as f:
            json.dump({"url": self.ge.url, "chave": "chave-ge", "limites": "/api/integracao/limites", **mais}, f)

    def ve(self, **repor):
        self.S._LIMITES.update(t=0.0, d=None)
        return self.S.limite_mercado({"repor": repor})

    def test_desligado_nada_e_pedido(self):
        self.grava()
        self.assertEqual(self.ve(), {"tem": True, "ligado": False, "aviso": "", "categorias": []})
        self.assertEqual(self.ge.pedidos, [])

    def test_o_mercado_e_a_escolhida(self):
        self.assertEqual(self.ve(limite=True)["aviso"], "O GerencIA não está neste Home Assistant.")
        self.grava()
        self.assertEqual(self.ve(limite=True), {"tem": True, "ligado": True, "aviso": "", "categorias": ["Mercado", "Restaurante"], "ate": "2026-11-30", "nome": "Mercado", "gasto": 420.5, "limite": 800.0})
        self.assertEqual(self.ge.pedidos, [("/api/integracao/limites", "Bearer chave-ge", "EconomIA")])
        self.assertEqual(self.ve(limite=True, limite_cat="Restaurante")["nome"], "Restaurante")
        n = len(self.ge.pedidos)
        self.S.limite_mercado({"repor": {"limite": True}})
        self.assertEqual(len(self.ge.pedidos), n, "por um minuto, a mesma resposta")

    def test_o_que_falta_no_gerencia(self):
        self.grava(limites=None)
        self.assertEqual(self.ve(limite=True)["aviso"], "Atualize o GerencIA (1.216.0 ou mais novo).")
        self.grava()
        self.ge.resposta = (200, dict(MES, limites=[]))
        self.assertEqual(self.ve(limite=True)["aviso"], "Ponha o Limite por mês na categoria, no GerencIA: Mais › Caixa › Categorias.")
        self.ge.resposta = (200, dict(MES, limites=MES["limites"][:1]))
        r = self.ve(limite=True)
        self.assertEqual((r["aviso"], r["categorias"], "limite" in r), ("Escolha a categoria do mercado.", ["Restaurante"], False))
        for ruim in ((500, {}), (200, []), (200, dict(MES, ate="30/11"))):
            self.ge.resposta = ruim
            self.assertEqual(self.ve(limite=True)["aviso"], "Sem resposta do GerencIA.", ruim)
        self.grava(url="ftp://x", ip_url="")
        self.assertEqual(self.ve(limite=True)["aviso"], "Sem resposta do GerencIA.")

    def test_nas_ferramentas(self):
        self.grava()
        self.S.totais_por_loja = lambda cfg, of, so_falta=False: ([("m1", {"itens": 1, "total": 10.0})], 1, {"m1": {"nome": "Mercado Solaris", "dist": 1.0}})
        self.S.redes_acompanhadas = lambda cfg, of: ({}, lambda r: True)
        cfg = {"lista": ["Leite"], "repor": {"limite": True}}
        self.assertIn("Limite por mês no GerencIA (Mercado): R$ 420,50 de R$ 800,00; sobram R$ 379,50 até 30/11.", self.S._ferr_roteiro({}, cfg, {}).replace("\xa0", " "))
        self.S._LIMITES.update(t=0.0, d=None)
        self.assertNotIn("Limite por mês", self.S._ferr_roteiro({}, dict(cfg, repor={}), {}))


if __name__ == "__main__":
    unittest.main()
