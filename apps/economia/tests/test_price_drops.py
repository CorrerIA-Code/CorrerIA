"""O que é uma baixa de preço, de quanto em quanto tempo ela vem, a frase e o Dá para esperar (com a última compra e a Reposição, ou o Dura até do
InventarIA), no estado da página e nas ferramentas. Preços inventados."""
import sys
import unittest
from datetime import date, timedelta
import unittest.mock as mock

from support import APP, categoria, tira
from test_api_routes import Rotas

if APP not in sys.path:
    sys.path.insert(0, APP)
from services import price_rhythm as B  # noqa: E402

HOJE = "2026-12-27"


def dia(n, hoje=HOJE):
    """O dia de n dias atrás."""
    return (date.fromisoformat(hoje) - timedelta(days=n)).isoformat()


def serie(comecos, dura=5, ate=230, passo=1, normal=20.0, baixo=14.9, hoje=HOJE):
    """O preço de cada busca: o normal e, a partir de cada começo (dias atrás), dura dias do baixo."""
    return {dia(n, hoje): [baixo if any(c >= n > c - dura for c in comecos) else normal, "Mercado Sol"] for n in range(0, ate + 1, passo)}


class Conta(unittest.TestCase):
    def test_de_quanto_em_quanto_tempo(self):
        b = B.conta(serie([161, 119, 77, 35]), HOJE)
        self.assertEqual(b, {"cada": 42, "ultima": dia(35), "proxima": dia(-7), "agora": False, "vezes": 4})
        self.assertEqual(B.frase(b, HOJE), "Costuma baixar a cada 6\u00a0semanas. A última foi há 5.")
        por_semana = B.conta(serie([161, 119, 77, 35], dura=7, passo=7), HOJE)
        self.assertEqual((por_semana["cada"], por_semana["vezes"]), (42, 4), "uma busca por semana acha as mesmas")
        self.assertIsNone(B.conta(serie([77, 35]), HOJE), "duas baixas: nada")
        self.assertIsNone(B.conta({}, HOJE))
        self.assertIsNone(B.conta(None, HOJE))
        self.assertIsNone(B.conta(serie([161, 119, 77, 35]), "ontem"))

    def test_a_baixa_de_hoje(self):
        b = B.conta(serie([129, 87, 45, 3]), HOJE)
        self.assertEqual((b["agora"], b["cada"], b["ultima"], b["vezes"]), (True, 42, dia(3), 3), "a de hoje não voltou: não conta entre as três, mas o intervalo dela vale")
        self.assertEqual(B.frase(b, HOJE), "Está na baixa. Costuma baixar a cada 6\u00a0semanas.")
        self.assertIsNone(B.conta(serie([87, 45, 3]), HOJE), "só duas voltaram")

    def test_dias_seguidos_sao_uma_so(self):
        ps = serie([161, 119, 77, 35])
        for n in (159, 117):  # um dia sem a loja mais barata, no meio da promoção
            ps[dia(n)][0] = 20.0
        self.assertEqual(B.conta(ps, HOJE), B.conta(serie([161, 119, 77, 35]), HOJE))

    def test_o_que_nao_e_baixa(self):
        self.assertIsNone(B.conta({dia(n): [20 if n > 100 else 15] for n in range(300)}, HOJE), "ficou mais barato para sempre")
        self.assertIsNone(B.conta({dia(n): [round(20 * 1.002 ** -n, 2)] for n in range(390)}, HOJE), "só sobe, um pouco por dia")
        self.assertIsNone(B.conta(serie([161, 119, 77, 35], baixo=18.9), HOJE), "5% a menos não é baixa")
        self.assertIsNone(B.conta({dia(n): [18 if n % 5 else 12] for n in range(200)}, HOJE), "de 5 em 5 dias: o preço oscila")
        self.assertIsNone(B.conta(serie([210, 190, 90, 60]), HOJE), "20, 100 e 30 dias: sem ritmo")
        self.assertIsNone(B.conta(serie([200, 170, 140]), HOJE), "parou de baixar há mais de duas vezes o intervalo")
        self.assertIsNone(B.conta({d: v for d, v in serie([161, 119, 77, 35]).items() if d <= dia(11)}, HOJE), "sem preço há 11 dias")
        self.assertEqual(B.conta({d: v for d, v in serie([161, 119, 77, 35]).items() if d <= dia(10)}, HOJE)["cada"], 42)
        self.assertEqual(B.conta(serie([230, 161, 119, 77, 35]), HOJE)["vezes"], 4, "a do primeiro dia do histórico: não se viu cair")

    def test_o_normal_muda_no_ano(self):
        ps = serie([245, 203, 161, 119, 77, 35], ate=300)
        for d, v in ps.items():  # o ano todo subindo: 30% a mais no fim
            v[0] = round(v[0] * (1 - (date.fromisoformat(HOJE) - date.fromisoformat(d)).days * 0.001), 2)
        self.assertEqual((B.conta(ps, HOJE)["cada"], B.conta(ps, HOJE)["vezes"]), (42, 6))

    def test_o_que_esta_estragado_fica_fora(self):
        ps = serie([161, 119, 77, 35])
        ps.update({"ontem": [5], "2026-02-30": [5], dia(-3): [5, "amanhã"], dia(3): ["caro"], dia(4): 7, dia(5): [], dia(6): [True], dia(7): [-1]})
        self.assertEqual(B.conta(ps, HOJE)["cada"], 42)

    def test_as_frases(self):
        def f(cada, ha):
            return B.frase({"cada": cada, "ultima": dia(ha), "agora": False}, HOJE).replace("\u00a0", " ")
        self.assertEqual(f(42, 7), "Costuma baixar a cada 6 semanas. A última foi há 1 semana.")
        self.assertEqual(f(42, 6), "Costuma baixar a cada 6 semanas. A última foi há 6 dias.")
        self.assertEqual(f(42, 1), "Costuma baixar a cada 6 semanas. A última foi ontem.")
        self.assertEqual(f(42, 0), "Costuma baixar a cada 6 semanas. A última foi hoje.")
        self.assertEqual(f(10, 15), "Costuma baixar toda semana. A última foi há 2 semanas.")
        self.assertEqual(f(90, 60), "Costuma baixar a cada 3 meses. A última foi há 2.")
        self.assertEqual(f(90, 30), "Costuma baixar a cada 3 meses. A última foi há 1 mês.")
        self.assertEqual(f(90, 20), "Costuma baixar a cada 3 meses. A última foi há 3 semanas.")
        self.assertEqual(B.frase(None, HOJE), "")

    def test_da_para_esperar(self):
        b = {"cada": 42, "ultima": dia(35), "proxima": dia(-7), "agora": False}
        self.assertTrue(B.da_para_esperar(b, dia(-7), HOJE), "dura até o dia dela")
        self.assertFalse(B.da_para_esperar(b, dia(-6), HOJE), "acaba um dia antes")
        self.assertFalse(B.da_para_esperar(b, None, HOJE))
        self.assertFalse(B.da_para_esperar(dict(b, agora=True), dia(-60), HOJE), "hoje já está barato")
        self.assertFalse(B.da_para_esperar(dict(b, proxima=HOJE), dia(-60), HOJE), "a hora dela já chegou")
        self.assertFalse(B.da_para_esperar(None, dia(-60), HOJE))


class NoServidor(Rotas):
    """O estado da página e as ferramentas, com o dia de hoje do servidor."""

    def setUp(self):
        super().setUp()
        S = self.S
        self.hoje = S.hoje_br()
        self.d = lambda n: dia(n, self.hoje)
        S._BAIXAS.update(m=None, de={})
        self.grava([161, 119, 77, 35])

    def grava(self, comecos, nome="Café Pilão 500 g"):
        S = self.S
        S.gravar_json(S.PRECOS_DIA, {S.norm(nome): {"nome": nome, "dias": serie(comecos, hoje=self.hoje)}, "leite integral": {"nome": "Leite integral", "dias": {self.hoje: [5, "A"]}}, "torto": 3})

    def cafe(self, compras=(), rep=True, **kw):
        self.config(lista=[{"produto": "Leite integral"}, {"produto": "Café Pilão 500 g", "compras": list(compras)}],
                    reposicao=[dict({"id": "r1", "nome": "Café Pilão 500 g", "cada": 30, "unidade": "dia", "desde": self.hoje}, **kw)] if rep else [])

    def test_no_estado(self):
        self.cafe()
        b = self.pede("GET", "/api/estado")[1]["baixas"]
        self.assertEqual(b, {"cafe pilao 500 g": {"txt": "Costuma baixar a cada 6\u00a0semanas. A última foi há 5.", "agora": False, "proxima": self.d(-7), "esperar": False}},
                         "o desde da Reposição é de hoje, mas nenhuma compra diz que há em casa (o Pôr na lista também recomeça de hoje)")
        self.cafe([self.d(60), self.d(20)])
        self.assertTrue(self.S.baixas_da_casa(self.S.ler_config())["cafe pilao 500 g"]["esperar"], "comprado há 20 dias, dura 30: até 3 dias depois da próxima")
        self.cafe([self.d(24)])
        self.assertFalse(self.S.baixas_da_casa(self.S.ler_config())["cafe pilao 500 g"]["esperar"], "acaba um dia antes da próxima")
        self.cafe([self.d(20)], rep=False)
        self.assertFalse(self.S.baixas_da_casa(self.S.ler_config())["cafe pilao 500 g"]["esperar"], "sem a Reposição, não se sabe quanto dura")
        self.cafe([self.d(29), self.d(15)])
        self.assertFalse(self.S.baixas_da_casa(self.S.ler_config())["cafe pilao 500 g"]["esperar"], "pelo ritmo das compras, acaba amanhã")

    def test_a_conta_e_guardada_ate_o_preco_mudar(self):
        S = self.S
        self.cafe()
        with mock.patch.object(S.price_rhythm, "conta", side_effect=S.price_rhythm.conta) as conta:
            S.baixas_da_casa(S.ler_config())
            S.baixas_da_casa(S.ler_config())
            self.assertEqual(conta.call_count, 2, "uma vez por item da lista")
            self.grava([150, 100, 50, 2])
            self.assertTrue(S.baixas_da_casa(S.ler_config())["cafe pilao 500 g"]["agora"], "os preços mudaram: conta de novo")
        tira(S, S.PRECOS_DIA)
        self.assertEqual(S.baixas_da_casa(S.ler_config()), {})
        S.gravar_json(S.PRECOS_DIA, {"torto": 1})
        self.assertEqual(S.baixas_da_casa(S.ler_config()), {})
        self.assertEqual(S.baixas_da_casa({}), {})

    def test_com_o_que_ha_no_inventaria(self):
        S = self.S
        self.cafe([self.d(3)], origem="inventario", cada=10)
        lido = {"itens": [{"nome": "Café Pilão 500 g", "dias": 30, "dura_ate": self.d(-8)}]}
        with mock.patch.object(S, "_inv_lido", return_value=lido):
            self.assertTrue(S.baixas_da_casa(S.ler_config())["cafe pilao 500 g"]["esperar"], "o Dura até de lá passa da próxima")
            lido["itens"][0]["dura_ate"] = self.d(-2)
            self.assertFalse(S.baixas_da_casa(S.ler_config())["cafe pilao 500 g"]["esperar"])
            lido["itens"][0]["dura_ate"] = None
            self.assertTrue(S.baixas_da_casa(S.ler_config())["cafe pilao 500 g"]["esperar"], "sem o Dura até, a compra daqui: dura 10 dias")

    def test_nas_ferramentas(self):
        S = self.S
        S.gravar_json(S.OFERTAS, {"versao": 2, "gerado_em": S.agora(), "categorias": [categoria("mercados", [("merc-sol", "Mercado Sol", 1.0)])],
                                  "lista": [{"produto": "Café Pilão 500 g", "precos": {"merc-sol": 20.0}}]})
        self.grava([161, 119, 77, 35])
        self.cafe([self.d(20)])
        usa = lambda nome, **a: S.usar_ferramenta(nome, a, "Claude").replace("\u00a0", " ")  # noqa: E731
        frase = "Café Pilão 500 g: costuma baixar a cada 6 semanas. A última foi há 5. Dá para esperar: o que há em casa dura até lá."
        self.assertIn(frase, usa("preco", produto="café").split("\n"))
        self.assertIn(frase, usa("historico_precos", produto="café pilão").split("\n"))
        self.assertIn("dá para esperar a próxima baixa", usa("lista"))
        with mock.patch.object(S, "preco_bom", return_value={"ok": True, "veredito": "caro", "texto": "Caro.", "fontes": [], "produto": "Café Pilão"}):
            self.assertEqual(usa("preco_bom", produto="Café Pilão", preco=30).split("\n"), ["Caro. Caro.", frase])
        with mock.patch.object(S, "preco_bom", return_value={"ok": True, "veredito": "bom", "texto": "Bom.", "fontes": [], "produto": "Azeite"}):
            self.assertEqual(usa("preco_bom", produto="Azeite", preco=30), "Bom. Bom.", "fora da lista: só o preço")
        self.grava([129, 87, 45, 3])
        self.assertIn("Café Pilão 500 g: está na baixa. Costuma baixar a cada 6 semanas.", usa("preco", produto="café"))
        self.assertIn("o preço está na baixa", usa("lista"))
        self.cafe()
        self.grava([35])
        self.assertNotIn("baixa", usa("preco", produto="café") + usa("lista") + usa("historico_precos", produto="café pilão"))


if __name__ == "__main__":
    unittest.main()
