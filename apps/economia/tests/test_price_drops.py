"""O que é uma baixa de preço, de quanto em quanto tempo ela vem, a frase e o Dá para esperar (com a última compra e a Reposição, ou o Dura até do
InventarIA), no estado da página e nas ferramentas. Preços inventados."""
import random
import statistics
import sys
import unittest
from datetime import date, timedelta
import unittest.mock as mock

from support import APP, category, strip
from test_api_routes import RouteList

if APP not in sys.path:
    sys.path.insert(0, APP)
from services import price_rhythm as B  # noqa: E402

TODAY = "2026-12-27"


def day(n, today=TODAY):
    """O dia de n dias atrás."""
    return (date.fromisoformat(today) - timedelta(days=n)).isoformat()


def series(beginnings, lasts=5, until=230, step=1, normal=20.0, low=14.9, today=TODAY):
    """O preço de cada busca: o normal e, a partir de cada começo (dias atrás), dura dias do baixo."""
    return {day(n, today): [low if any(c >= n > c - lasts for c in beginnings) else normal, "Mercado Sol"] for n in range(0, until + 1, step)}


class Account(unittest.TestCase):
    def test_de_quanto_em_quanto_tempo(self):
        b = B.account(series([161, 119, 77, 35]), TODAY)
        self.assertEqual(b, {"cada": 42, "ultima": day(35), "proxima": day(-7), "agora": False, "vezes": 4})
        self.assertEqual(B.sentence(b, TODAY), "Costuma baixar a cada 6\u00a0semanas. A última foi há 5.")
        per_week = B.account(series([161, 119, 77, 35], lasts=7, step=7), TODAY)
        self.assertEqual((per_week["cada"], per_week["vezes"]), (42, 4), "uma busca por semana acha as mesmas")
        self.assertIsNone(B.account(series([77, 35]), TODAY), "duas baixas: nada")
        self.assertIsNone(B.account({}, TODAY))
        self.assertIsNone(B.account(None, TODAY))
        self.assertIsNone(B.account(series([161, 119, 77, 35]), "ontem"))

    def test_a_baixa_de_hoje(self):
        b = B.account(series([129, 87, 45, 3]), TODAY)
        self.assertEqual((b["agora"], b["cada"], b["ultima"], b["vezes"]), (True, 42, day(3), 3), "a de hoje não voltou: não conta entre as três, mas o intervalo dela vale")
        self.assertEqual(B.sentence(b, TODAY), "Está na baixa. Costuma baixar a cada 6\u00a0semanas.")
        self.assertIsNone(B.account(series([87, 45, 3]), TODAY), "só duas voltaram")

    def test_dias_seguidos_sao_uma_so(self):
        ps = series([161, 119, 77, 35])
        for n in (159, 117):  # um dia sem a loja mais barata, no meio da promoção
            ps[day(n)][0] = 20.0
        self.assertEqual(B.account(ps, TODAY), B.account(series([161, 119, 77, 35]), TODAY))

    def test_o_que_nao_e_baixa(self):
        self.assertIsNone(B.account({day(n): [20 if n > 100 else 15] for n in range(300)}, TODAY), "ficou mais barato para sempre")
        self.assertIsNone(B.account({day(n): [round(20 * 1.002 ** -n, 2)] for n in range(390)}, TODAY), "só sobe, um pouco por dia")
        self.assertIsNone(B.account(series([161, 119, 77, 35], low=18.9), TODAY), "5% a menos não é baixa")
        self.assertIsNone(B.account({day(n): [18 if n % 5 else 12] for n in range(200)}, TODAY), "de 5 em 5 dias: o preço oscila")
        self.assertIsNone(B.account(series([210, 190, 90, 60]), TODAY), "20, 100 e 30 dias: sem ritmo")
        self.assertIsNone(B.account(series([200, 170, 140]), TODAY), "parou de baixar há mais de duas vezes o intervalo")
        self.assertIsNone(B.account({d: v for d, v in series([161, 119, 77, 35]).items() if d <= day(11)}, TODAY), "sem preço há 11 dias")
        self.assertEqual(B.account({d: v for d, v in series([161, 119, 77, 35]).items() if d <= day(10)}, TODAY)["cada"], 42)
        self.assertEqual(B.account(series([230, 161, 119, 77, 35]), TODAY)["vezes"], 4, "a do primeiro dia do histórico: não se viu cair")

    def test_o_normal_muda_no_ano(self):
        ps = series([245, 203, 161, 119, 77, 35], until=300)
        for d, v in ps.items():  # o ano todo subindo: 30% a mais no fim
            v[0] = round(v[0] * (1 - (date.fromisoformat(TODAY) - date.fromisoformat(d)).days * 0.001), 2)
        self.assertEqual((B.account(ps, TODAY)["cada"], B.account(ps, TODAY)["vezes"]), (42, 6))

    def test_o_normal_de_cada_dia_e_a_mediana_de_90_dias(self):
        """A mesma conta feita de outro jeito: em cada dia, a mediana de todos os preços de 90 dias antes a 90 depois."""
        draw = random.Random(7)
        ps = [(date.fromisoformat(day(n)), draw.choice((9.9, 12.5, 14, 20, 31))) for n in range(400, 0, -1) if draw.random() < 0.6]
        by_hand = [statistics.median(p for d, p in ps if abs((d - at).days) <= 90) for at, _ in ps]
        self.assertEqual(B._usual(ps), by_hand)

    def test_o_primeiro_e_o_ultimo_dia_da_baixa(self):
        self.assertTrue(B.account(series([126, 84, 42, 0]), TODAY)["agora"], "baixou hoje")
        self.assertTrue(B.account(series([130, 88, 46, 4]), TODAY)["agora"], "hoje é o 5º e último dia")
        b = B.account(series([173, 131, 89, 47, 5]), TODAY)
        self.assertEqual((b["agora"], b["ultima"]), (False, day(5)), "acabou ontem")

    def test_o_intervalo_torto_nao_e_ritmo(self):
        """Três em cada quatro intervalos têm de ser parecidos: com dois de 40 dias, um de 90 ou um de 15 já tira o ritmo."""
        self.assertIsNone(B.account(series([205, 165, 125, 35]), TODAY), "40, 40 e 90 dias")
        self.assertIsNone(B.account(series([130, 90, 50, 35]), TODAY), "40, 40 e 15 dias")
        self.assertEqual(B.account(series([205, 165, 125, 85, 35], until=229), TODAY)["cada"], 40, "40, 40, 40 e 50")

    def test_a_ultima_ha_mais_de_um_intervalo(self):
        b = B.account(series([176, 134, 92, 50]), TODAY)
        self.assertEqual((b["cada"], b["ultima"], b["proxima"]), (42, day(50), day(8)), "atrasada, mas ainda no ritmo: conta do começo da última")

    def test_uma_busca_de_vez_em_quando(self):
        """Duas buscas seguidas com o preço baixo, com 10 dias entre elas: é a mesma baixa."""
        b = B.account(series([210, 150, 90, 30], lasts=20, step=10, until=240), TODAY)
        self.assertEqual((b["cada"], b["vezes"], b["ultima"]), (60, 4, day(30)))

    def test_o_que_custa_centavos_e_a_baixa_de_8_por_cento(self):
        self.assertEqual(B.account(series([161, 119, 77, 35], normal=0.9, low=0.6), TODAY)["cada"], 42)
        self.assertEqual(B.account(series([161, 119, 77, 35], normal=25, low=23), TODAY)["cada"], 42, "de 25 para 23: 8%, o «Bom» do Esse preço está bom?")

    def test_o_que_esta_estragado_fica_fora(self):
        ps = series([161, 119, 77, 35])
        ps.update({"ontem": [5], "2026-02-30": [5], day(-3): [5, "amanhã"], day(3): ["caro"], day(4): 7, day(5): [], day(6): [True], day(7): [-1]})
        self.assertEqual(B.account(ps, TODAY)["cada"], 42)

    def test_as_frases(self):
        def f(each, ha):
            return B.sentence({"cada": each, "ultima": day(ha), "agora": False}, TODAY).replace("\u00a0", " ")
        self.assertEqual(f(42, 7), "Costuma baixar a cada 6 semanas. A última foi há 1 semana.")
        self.assertEqual(f(42, 6), "Costuma baixar a cada 6 semanas. A última foi há 6 dias.")
        self.assertEqual(f(42, 1), "Costuma baixar a cada 6 semanas. A última foi ontem.")
        self.assertEqual(f(42, 0), "Costuma baixar a cada 6 semanas. A última foi hoje.")
        self.assertEqual(f(10, 15), "Costuma baixar toda semana. A última foi há 2 semanas.")
        self.assertEqual(f(90, 60), "Costuma baixar a cada 3 meses. A última foi há 2.")
        self.assertEqual(f(90, 30), "Costuma baixar a cada 3 meses. A última foi há 1 mês.")
        self.assertEqual(f(90, 20), "Costuma baixar a cada 3 meses. A última foi há 3 semanas.")
        self.assertEqual(B.sentence(None, TODAY), "")

    def test_da_para_esperar(self):
        b = {"cada": 42, "ultima": day(35), "proxima": day(-7), "agora": False}
        self.assertTrue(B.can_be_awaited(b, day(-7), TODAY), "dura até o dia dela")
        self.assertFalse(B.can_be_awaited(b, day(-6), TODAY), "acaba um dia antes")
        self.assertFalse(B.can_be_awaited(b, None, TODAY))
        self.assertFalse(B.can_be_awaited(dict(b, agora=True), day(-60), TODAY), "hoje já está barato")
        self.assertFalse(B.can_be_awaited(dict(b, proxima=TODAY), day(-60), TODAY), "a hora dela já chegou")
        self.assertFalse(B.can_be_awaited(None, day(-60), TODAY))


class InServer(RouteList):
    """O estado da página e as ferramentas, com o dia de hoje do servidor."""

    def setUp(self):
        super().setUp()
        S = self.S
        self.today = S.today_br()
        self.d = lambda n: day(n, self.today)
        S._WRITE_OFFS.update(m=None, de={})
        self.writes([161, 119, 77, 35])

    def writes(self, beginnings, name="Café Pilão 500 g"):
        S = self.S
        S.write_json(S.DAY_PRICES, {S.norm(name): {"nome": name, "dias": series(beginnings, today=self.today)}, "leite integral": {"nome": "Leite integral", "dias": {self.today: [5, "A"]}}, "torto": 3})

    def coffee(self, purchases=(), rep=True, **kw):
        self.config(lista=[{"produto": "Leite integral"}, {"produto": "Café Pilão 500 g", "compras": list(purchases)}],
                    reposicao=[dict({"id": "r1", "nome": "Café Pilão 500 g", "cada": 30, "unidade": "dia", "desde": self.today}, **kw)] if rep else [])

    def test_no_estado(self):
        self.coffee()
        b = self.asks("GET", "/api/estado")[1]["baixas"]
        self.assertEqual(b, {"cafe pilao 500 g": {"txt": "Costuma baixar a cada 6\u00a0semanas. A última foi há 5.", "agora": False, "proxima": self.d(-7), "esperar": False}},
                         "o desde da Reposição é de hoje, mas nenhuma compra diz que há em casa (o Pôr na lista também recomeça de hoje)")
        self.coffee([self.d(60), self.d(20)])
        self.assertTrue(self.S.home_write_offs(self.S.load_config())["cafe pilao 500 g"]["esperar"], "comprado há 20 dias, dura 30: até 3 dias depois da próxima")
        self.coffee([self.d(24)])
        self.assertFalse(self.S.home_write_offs(self.S.load_config())["cafe pilao 500 g"]["esperar"], "acaba um dia antes da próxima")
        self.coffee([self.d(20)], rep=False)
        self.assertFalse(self.S.home_write_offs(self.S.load_config())["cafe pilao 500 g"]["esperar"], "sem a Reposição, não se sabe quanto dura")
        for before, can_wait in ((43, False), (44, True)):  # comprado de 23 em 23 dias, a próxima é daqui a 3; de 24 em 24, daqui a 4
            self.coffee([self.d(before), self.d(20)])
            self.assertIs(self.S.home_write_offs(self.S.load_config())["cafe pilao 500 g"]["esperar"], can_wait, "quem acaba em até 3 dias não espera")
        self.coffee([self.d(29), self.d(15)])
        self.assertFalse(self.S.home_write_offs(self.S.load_config())["cafe pilao 500 g"]["esperar"], "pelo ritmo das compras, acaba amanhã")

    def test_a_conta_e_guardada_ate_o_preco_mudar(self):
        S = self.S
        self.coffee()
        with mock.patch.object(S.price_rhythm, "account", side_effect=S.price_rhythm.account) as account:
            S.home_write_offs(S.load_config())
            S.home_write_offs(S.load_config())
            self.assertEqual(account.call_count, 2, "uma vez por item da lista")
            self.writes([150, 100, 50, 2])
            self.assertTrue(S.home_write_offs(S.load_config())["cafe pilao 500 g"]["agora"], "os preços mudaram: conta de novo")
        strip(S, S.DAY_PRICES)
        self.assertEqual(S.home_write_offs(S.load_config()), {})
        S.write_json(S.DAY_PRICES, {"torto": 1})
        self.assertEqual(S.home_write_offs(S.load_config()), {})
        self.assertEqual(S.home_write_offs({}), {})

    def test_com_o_que_ha_no_inventaria(self):
        S = self.S
        self.coffee([self.d(3)], origem="inventario", cada=10)
        read_data = {"itens": [{"nome": "Café Pilão 500 g", "dias": 30, "dura_ate": self.d(-8)}]}
        with mock.patch.object(S, "_inv_read", return_value=read_data):
            self.assertTrue(S.home_write_offs(S.load_config())["cafe pilao 500 g"]["esperar"], "o Dura até de lá passa da próxima")
            read_data["itens"][0]["dura_ate"] = self.d(-2)
            self.assertFalse(S.home_write_offs(S.load_config())["cafe pilao 500 g"]["esperar"])
            read_data["itens"][0]["dura_ate"] = None
            self.assertTrue(S.home_write_offs(S.load_config())["cafe pilao 500 g"]["esperar"], "sem o Dura até, a compra daqui: dura 10 dias")

    def test_nas_ferramentas(self):
        S = self.S
        S.write_json(S.OFFERS, {"versao": 2, "gerado_em": S.now(), "categorias": [category("mercados", [("merc-sol", "Mercado Sol", 1.0)])],
                                  "lista": [{"produto": "Café Pilão 500 g", "precos": {"merc-sol": 20.0}}]})
        self.writes([161, 119, 77, 35])
        self.coffee([self.d(20)])
        uses = lambda name, **a: S.use_tool(name, a, "Claude").replace("\u00a0", " ")  # noqa: E731
        sentence = "Café Pilão 500 g: costuma baixar a cada 6 semanas. A última foi há 5. Dá para esperar: o que há em casa dura até lá."
        self.assertIn(sentence, uses("preco", produto="café").split("\n"))
        self.assertIn(sentence, uses("historico_precos", produto="café pilão").split("\n"))
        self.assertIn("dá para esperar a próxima baixa", uses("lista"))
        with mock.patch.object(S, "good_price", return_value={"ok": True, "veredito": "caro", "texto": "Caro.", "fontes": [], "produto": "Café Pilão"}):
            self.assertEqual(uses("preco_bom", produto="Café Pilão", preco=30).split("\n"), ["Caro. Caro.", sentence])
        with mock.patch.object(S, "good_price", return_value={"ok": True, "veredito": "bom", "texto": "Bom.", "fontes": [], "produto": "Azeite"}):
            self.assertEqual(uses("preco_bom", produto="Azeite", preco=30), "Bom. Bom.", "fora da lista: só o preço")
        self.writes([129, 87, 45, 3])
        self.assertIn("Café Pilão 500 g: está na baixa. Costuma baixar a cada 6 semanas.", uses("preco", produto="café"))
        self.assertIn("o preço está na baixa", uses("lista"))
        self.coffee()
        self.writes([35])
        self.assertNotIn("baixa", uses("preco", produto="café") + uses("lista") + uses("historico_precos", produto="café pilão"))


if __name__ == "__main__":
    unittest.main()
