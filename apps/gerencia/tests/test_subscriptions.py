"""subscription_tips.py: dicas de economia só com preços conferidos na página oficial (página e preços de exemplo)."""
import unittest

from tests.base import import_server
import_server()  # com a tabela das assinaturas
from services import subscription_tips as A  # noqa: E402

PAGE = """<html><head><title>Planos</title><style>.x{color:red}</style><script>var preco = "R$ 1,00";</script></head>
<body><!-- R$ 2,00 escondido --><h1>Escolha seu plano</h1>
<div class="card"><h2>Individual</h2><p>R$&nbsp;23,90 por mês</p><p>ou R$ 239,00 por ano</p></div>
<div class="card"><h2>Família</h2><p>R$ 40,90/mês</p></div>
<div><h2>Anual</h2><p>US$ 65.00 per year</p></div><svg><text>R$ 3,00</text></svg>
<p>Plano Duo: 1.299,00 reais por ano</p></body></html>"""


class TestIdentify(unittest.TestCase):
    def test_reconhece_pelo_nome(self):
        cases = {"Spotify": "spotify", "SPOTIFY PREMIUM família": "spotify", "Nabu Casa": "nabucasa", "nabucasa": "nabucasa",
                 "Home Assistant Cloud": "nabucasa", "Assinatura Claude Pro": "claude", "Anthropic": "claude",
                 "Microsoft 365 Family": "microsoft365", "Office365": "microsoft365", "Deezer Premium": "deezer"}
        for desc, cid in cases.items():
            with self.subTest(desc=desc):
                self.assertEqual(A.identify(desc)["id"], cid)
        for desc in ("", None, "Netflix", "claudete", "spotifyx"):
            self.assertIsNone(A.identify(desc), desc)

    def test_normal(self):
        self.assertEqual(A.normal("  Ação—Família  2026! "), "acao familia 2026")
        self.assertEqual(A.identify("Assinatura—Claude")["id"], "claude", "travessão não gruda as palavras")
        self.assertEqual(A.identify("Spotify·Família")["id"], "spotify")
        self.assertEqual(A.BY_ID["deezer"]["curto"], "Deezer")


class TestPage(unittest.TestCase):
    def test_html_texto_tira_o_que_nao_se_le(self):
        t = A.html_text(PAGE)
        self.assertIn("R$ 23,90 por mês", t)
        for outside in ("R$ 1,00", "R$ 2,00", "R$ 3,00", "color:red", "Planos"):
            self.assertNotIn(outside, t, outside)
        self.assertIn("Individual\nR$ 23,90 por mês\nou R$ 239,00 por ano", t, "uma linha por bloco")
        self.assertEqual(A.html_text(None), "")

    def test_trechos_so_onde_ha_preco(self):
        text = "a" * 1000 + " R$ 10,00 " + "b" * 1000 + " 20 USD " + "c" * 1000
        t = A.price_excerpts(text, margin=50)
        self.assertEqual(t.count("[...]"), 1)
        self.assertIn("R$ 10,00", t)
        self.assertIn("20 USD", t)
        self.assertLess(len(t), 300)
        near = A.price_excerpts("x R$ 1 y R$ 2 z", margin=50)
        self.assertNotIn("[...]", near, "faixas que se tocam viram uma")
        self.assertLessEqual(len(A.price_excerpts(("R$ 1 " + "x" * 400 + " ") * 100, limit=1000, margin=10)), 1100)
        self.assertEqual(A.price_excerpts("sem preço nenhum"), "")

    def test_a_tabela_comprida_de_precos_vai_ate_o_limite(self):
        """Um preço embaixo do outro é uma parte só: quando ela passava do limite, a página saía como sem preço nenhum."""
        text = "\n".join(f"Plano {i} por R$ {i},90 ao mês" for i in range(100, 200))
        t = A.price_excerpts(text, limit=1000, margin=50)
        self.assertTrue(t.startswith("Plano 100 por R$ 100,90"), t[:80])
        self.assertGreater(len(t), 900)
        self.assertLessEqual(len(t), 1000)
        self.assertLessEqual(set(t.split()), set(text.split()), "nenhum preço cortado no meio")
        two = A.price_excerpts("R$ 1,00" + "x " * 200 + text, limit=1000, margin=50)
        self.assertIn("[...]\n", two)
        self.assertIn("R$ 105,90", two, "a segunda parte também vai até onde cabe")

    def test_numeros(self):
        self.assertEqual(A.numbers("R$ 1.299,00 ou $1,299.00"), {1299.0})
        self.assertEqual(A.numbers("6.50 e 6,50 e 65"), {6.5, 65.0})
        self.assertEqual(A.numbers("1.234.567"), {1234567.0})
        self.assertEqual(A.numbers("1,234"), {1234.0})
        self.assertEqual(A.numbers(None), set())

    def test_confere(self):
        tc = A.to_compare(A.html_text(PAGE))
        self.assertTrue(A.checks("R$ 23,90 por mês", 23.9, tc))
        self.assertTrue(A.checks("r$  23,90 POR MÊS", 23.9, tc), "sem diferença de caixa e espaços")
        self.assertFalse(A.checks("R$ 23,90 por mês", 24.9, tc), "o número não está no trecho")
        self.assertFalse(A.checks("R$ 19,90 por mês", 19.9, tc), "o trecho não está na página")
        self.assertFalse(A.checks("R$", 1, tc), "trecho curto demais")
        self.assertFalse(A.checks("", 23.9, tc))
        self.assertFalse(A.checks("R$ 23,90 por mês", 0, tc))


class TestPlans(unittest.TestCase):
    TEXT = A.html_text(PAGE)

    def test_fica_so_com_o_que_a_pagina_confirma(self):
        parsed = {"planos": [
            {"plano": "Individual", "moeda": "BRL", "mensal": 23.9, "trecho_mensal": "R$ 23,90 por mês", "anual_total": 239, "trecho_anual": "R$ 239,00 por ano"},
            {"plano": "Família", "moeda": "brl", "mensal": "40,90", "trecho_mensal": "R$ 40,90/mês", "anual_total": 400, "trecho_anual": "R$ 400 por ano"},
            {"plano": "Inventado", "moeda": "BRL", "mensal": 9.9, "trecho_mensal": "R$ 9,90 por mês"},
            {"plano": "Sem moeda", "mensal": 5, "trecho_mensal": "5 por mês"},
            "lixo",
        ]}
        plans, refused_items = A.clear_plans(parsed, self.TEXT)
        self.assertEqual([p["plano"] for p in plans], ["Individual", "Família"])
        ind, fam = plans
        self.assertEqual((ind["mensal"], ind["anual"], ind["anual_por_mes"], ind["anual_recusado"]), (23.9, 239.0, False, False))
        self.assertEqual((fam["mensal"], fam["anual"], fam["anual_recusado"], fam["trecho_anual"]), (40.9, 0.0, True, ""))
        self.assertEqual(refused_items, 3, "o anual da Família, o inventado e o sem moeda")

    def test_anual_por_mes_e_moeda_pelo_trecho(self):
        text = "Pro: $20 per month\nAnnual: $17 per month billed yearly"
        plans, _ = A.clear_plans([{"plano": "Pro", "mensal": 20, "trecho_mensal": "$20 per month", "anual_por_mes": 17, "trecho_anual": "$17 per month billed yearly"}], text)
        self.assertEqual((plans[0]["moeda"], plans[0]["anual"], plans[0]["anual_por_mes"]), ("USD", 204.0, True))

    def test_junta_cartao_mensal_e_cartao_anual(self):
        text = "Mensal: US$ 6.50 por mês\nAnual: US$ 65.00 por ano"
        parsed = [{"plano": "Mensal", "moeda": "USD", "mensal": 6.5, "trecho_mensal": "US$ 6.50 por mês"},
                  {"plano": "Anual", "moeda": "USD", "mensal": 0, "anual_total": 65, "trecho_anual": "US$ 65.00 por ano"}]
        plans, refused_items = A.clear_plans(parsed, text)
        self.assertEqual(len(plans), 1)
        self.assertEqual((plans[0]["plano"], plans[0]["mensal"], plans[0]["anual"]), ("Mensal", 6.5, 65.0))
        self.assertEqual(refused_items, 0)

    def test_no_maximo_16_e_nomes_curtos(self):
        parsed = {"planos": [{"plano": "x" * 100, "moeda": "BRL", "mensal": 23.9, "trecho_mensal": "R$ 23,90 por mês"}] * 20}
        plans, _ = A.clear_plans(parsed, self.TEXT)
        self.assertEqual(len(plans), 16)
        self.assertEqual(len(plans[0]["plano"]), 60)
        self.assertEqual(A.clear_plans(None, "")[0], [])

    def test_prompt(self):
        p = A.prompt(A.BY_ID["spotify"], "R$ 23,90")
        self.assertIn("Spotify Premium (https://www.spotify.com/br-pt/premium/)", p)
        self.assertIn("<<<\nR$ 23,90\n>>>", p)
        self.assertIn('{"planos":[{"plano":"","moeda":"BRL"', p)


class TestRate(unittest.TestCase):
    BRL = {"plano": "Individual", "moeda": "BRL", "mensal": 23.9, "anual": 239.0, "anual_por_mes": False, "trecho_mensal": "a", "trecho_anual": "b", "anual_recusado": False}
    USD = {"plano": "Monthly", "moeda": "USD", "mensal": 6.5, "anual": 65.0, "anual_por_mes": False, "trecho_mensal": "c", "trecho_anual": "d", "anual_recusado": False}

    def test_casar(self):
        self.assertEqual(A.match(23.9, [self.BRL], None), (self.BRL, None))
        self.assertEqual(A.match(30, [self.BRL], None), (None, "plano_nao_bate"))
        self.assertEqual(A.match(6.5 * 5.0 * 1.08, [self.USD], 5.0), (self.USD, None), "dólar com IOF e spread")
        for ratio, found in ((0.98, True), (1.25, True), (0.96, False), (1.27, False)):  # a folga de sempre, com o IOF de hoje separado do câmbio
            self.assertEqual(A.match(6.5 * 5.0 * ratio, [self.USD], 5.0, "2026-12-01")[0] is not None, found, ratio)
        self.assertEqual(A.match(40, [self.USD], None), (None, "plano_nao_bate"), "sem dólar não dá para comparar")
        other = dict(self.BRL, plano="Outro", anual=200.0)
        self.assertEqual(A.match(23.9, [self.BRL, other], None), (None, "ambiguo"))
        same = dict(self.BRL, plano="Igual")
        self.assertEqual(A.match(23.9, [self.BRL, same], None)[1], None, "mesmo preço e mesmo anual: tanto faz")
        self.assertEqual(A.match(10, [dict(self.BRL, mensal=0), dict(self.BRL, moeda="EUR")], 5), (None, "plano_nao_bate"))

    def test_economia(self):
        r = A.rate(23.9, {"status": "ok", "planos": [self.BRL]}, None)
        self.assertEqual((r["status"], r["pct"], r["economia_ano"], r["preco_anual"], r["estimado"]), ("ok", 16.7, 47.8, 239.0, False))
        u = A.rate(35.1, {"status": "ok", "planos": [self.USD]}, 5.0)
        self.assertEqual((u["status"], u["estimado"], u["preco_anual"]), ("ok", True, round(12 * 35.1 * (65 / 78), 2)))

    def test_status(self):
        self.assertEqual(A.rate(10, None, 5), {"status": "pendente"})
        self.assertEqual(A.rate(10, {"status": "sem_acesso"}, 5), {"status": "sem_acesso"})
        self.assertEqual(A.rate(10, {"planos": []}, 5), {"status": "erro"})
        self.assertEqual(A.rate(35, {"status": "ok", "planos": [self.USD]}, None), {"status": "sem_dolar"})
        self.assertEqual(A.rate(23.9, {"status": "ok", "planos": [dict(self.BRL, anual=0.0)]}, None)["status"], "sem_anual")
        self.assertEqual(A.rate(23.9, {"status": "ok", "planos": [dict(self.BRL, anual=0.0, anual_recusado=True)]}, None)["status"], "nao_confere")
        r = A.rate(23.9, {"status": "ok", "planos": [dict(self.BRL, anual=280.0)]}, None)
        self.assertEqual((r["status"], r["pct"]), ("sem_vantagem", 2.4))
        self.assertEqual(A.rate(2.0, {"status": "ok", "planos": [dict(self.BRL, mensal=2.0, anual=20.0)]}, None)["status"], "sem_vantagem", "menos de R$ 10 por ano")

    def test_todo_status_tem_texto(self):
        for s in ("pendente", "ok", "sem_dolar", "plano_nao_bate", "ambiguo", "sem_anual", "sem_vantagem", "nao_confere", "erro"):
            self.assertTrue(A.TEXTS[s].endswith((".", "…")), s)


if __name__ == "__main__":
    unittest.main()
