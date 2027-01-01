"""As cotas e o gasto da IA, com as contas feitas à mão: o limite de cada módulo no dia e no minuto (a virada da meia-noite, cada módulo com o seu), o
custo de um pedido pequeno e de um grande, e o que o cartão Uso da IA soma como hoje, a semana e o mês. Tudo inventado."""
import os
import unittest
import unittest.mock as mock
from datetime import date, datetime, timedelta

from tests.base import import_server, temp_folder

S = import_server()
from ai import central as C  # noqa: E402
from ai import official_prices  # noqa: E402
from ai import provider_apis as P  # noqa: E402

CFG = {"central_limites": {"buscar": 10, "embeddings": 100}}


class Case(unittest.TestCase):
    def setUp(self):
        self.folder = temp_folder(self)


class TestLimits(Case):
    def central(self, moment):
        self.clock = moment
        return C.Central(os.path.join(self.folder, "central.json"), self.folder, log=lambda *a: None, now=lambda: self.clock.timestamp())

    def ask(self, c, app="economia", service="buscar", n=1):
        """None: passou; senão, quantos segundos esperar."""
        try:
            c._reserve_slot(app, service, n, C.limits(CFG["central_limites"]))
        except C.Refusal as r:
            self.assertEqual(r.status, 429)
            return r.body["espera"]
        return None

    def today(self, c):
        return {(u["app"], u["servico"]): u["hoje"] for u in c.used()}

    def test_dez_por_dia_e_o_dia_vira_a_meia_noite(self):
        c = self.central(datetime(2026, 12, 29, 23, 59, 30))
        self.assertEqual([self.ask(c) for _ in range(11)], [None] * 10 + [30], "a décima primeira espera os 30 segundos que faltam")
        self.assertEqual(self.ask(c, "gerencia"), None, "cada módulo tem a conta dele")
        self.assertEqual(self.today(c), {("economia", "buscar"): 10, ("gerencia", "buscar"): 1}, "a recusada não conta")
        again = C.Central(c.file, self.folder, log=lambda *a: None, now=lambda: self.clock.timestamp())
        self.assertEqual(self.ask(again), 30, "reiniciar não devolve os pedidos")
        self.clock += timedelta(seconds=30)
        self.assertEqual((self.today(c), self.ask(c)), ({("economia", "buscar"): 0, ("gerencia", "buscar"): 0}, None))
        self.assertEqual(self.today(c)[("economia", "buscar")], 1)

    def test_o_proprio_correria_tambem_para_no_limite(self):
        c = self.central(datetime(2026, 12, 29, 12, 0, 0))
        for _ in range(10):
            c.count_here("buscar", CFG)
        with self.assertRaises(C.Refusal) as x:
            c.count_here("buscar", CFG)
        self.assertEqual(x.exception.body["espera"], 12 * 3600)
        self.assertIsNone(self.ask(c, service="gerar"), "os outros serviços continuam")

    def test_os_textos_do_minuto_saem_um_lote_por_vez(self):
        c = self.central(datetime(2026, 12, 29, 12, 0, 0))
        self.assertIsNone(self.ask(c, service="embeddings", n=70))
        self.clock += timedelta(seconds=20)
        self.assertEqual([self.ask(c, service="embeddings", n=30), self.ask(c, service="embeddings", n=1)], [None, 40], "até 100, e o primeiro lote sai em 40 segundos")
        self.assertIsNone(self.ask(c, "inventaria", "embeddings", 100))
        self.clock += timedelta(seconds=39)
        self.assertEqual(self.ask(c, service="embeddings", n=1), 1)
        self.clock += timedelta(seconds=1)
        self.assertEqual([self.ask(c, service="embeddings", n=70), self.ask(c, service="embeddings", n=1)], [None, 20])
        self.assertEqual(self.today(c)[("economia", "embeddings")], 170, "o dia soma os textos, e não os pedidos")

    def test_um_limite_que_nao_existe_volta_ao_de_inicio(self):
        self.assertEqual(C.limits({"buscar": 11, "gerar": 1000, "pagina": "30"}), {"gerar": 1000, "buscar": 30, "transcrever": 100, "embeddings": 600, "pagina": 30})
        self.assertEqual(C.limits("muito"), C.DEFAULT_LIMITS)


class TestCost(Case):
    """Um modelo de US$ 3 a entrada, 15 a saída, 0,30 o cache lido e 3,75 o gravado, o milhão; acima de 200 mil tokens de entrada, o dobro (a saída, 22,50)."""
    PRICE = ((3.0, 15.0, 0.3, 3.75), (200_000, (6.0, 22.5, 0.6, 7.5)))

    def cost(self, **usage):
        with mock.patch.object(P, "_price", return_value=self.PRICE), mock.patch.object(official_prices, "extra_price", return_value=10.0):
            return P.cost("claude-inventado-1", usage)

    def test_o_pedido_pequeno_o_grande_e_a_busca(self):
        # 0,45 da entrada, 0,015 da saída, 0,015 do cache e 0,02 de duas buscas a US$ 10 o milhar
        self.assertEqual(self.cost(entrada=150_000, saida=1_000, cache_lida=50_000, buscas=2), 0.5)
        # um token a mais, e o pedido inteiro sai pelo preço do grande
        self.assertEqual(self.cost(entrada=150_001, saida=1_000, cache_lida=50_000, buscas=2), 0.972506)
        self.assertEqual(self.cost(cache_gravada=200_002), 1.500015, "o cache gravado também conta para o tamanho")
        self.assertEqual((self.cost(), self.cost(saida=300_000)), (0.0, 4.5), "a saída não faz o pedido ser grande")

    def test_hoje_a_semana_e_o_mes(self):
        c = C.Costs(os.path.join(self.folder, "custo.json"))
        days = {date(2026, 11, 26): 1.0, date(2026, 11, 27): 2.0, date(2026, 11, 30): 4.0, date(2026, 12, 1): 8.0, date(2026, 12, 3): 16.0}
        for day, usd in days.items():
            c.record("conversa:claude", "claude-inventado-1", {"usd": usd, "entrada": 10, "buscas": 1}, now=datetime(day.year, day.month, day.day, 23, 59))
        c.record("resumo", "gemini-inventado-1", {"usd": 32.0, "sem_preco": ["gemini-inventado-1"]}, now=datetime(2026, 12, 3, 0, 0))
        r = c.summary(date(2026, 12, 3))
        self.assertEqual((r["hoje"], r["semana"], r["mes"]), (48.0, 2 + 4 + 8 + 48.0, 8 + 48.0), "a semana são sete dias com hoje, e pega novembro; o mês, não")
        self.assertEqual([(t["tipo"], t["chamadas"], t["entrada"], t["buscas"], t["usd"]) for t in r["tipos"]], [("resumo", 1, 0, 0, 32.0), ("conversa:claude", 2, 20, 2, 24.0)])
        self.assertEqual(r["sem_preco"], ["gemini-inventado-1"])
        self.assertEqual(c.summary(date(2027, 1, 1))["mes"], 0)

    def test_os_dias_que_a_casa_guarda(self):
        c = C.Costs(os.path.join(self.folder, "custo.json"))
        with mock.patch.object(C.kept_copies, "usage_days", return_value=3):
            for day in range(1, 6):
                c.record("resumo", "claude-inventado-1", {"usd": 1.0}, now=datetime(2026, 12, day, 8))
        self.assertEqual(c.summary(date(2026, 12, 5))["mes"], 3.0, "ficam os três mais novos")


if __name__ == "__main__":
    unittest.main()
