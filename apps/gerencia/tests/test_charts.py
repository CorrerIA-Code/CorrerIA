"""Os gráficos que levam a uma ação: Renda comprometida, O que mais subiu, Quanto sobrou, Horas × previsão e Cartões, com os sinais; a ferramenta
indicadores do CorrerIA (e os números de cada gráfico, com graficos: true); os sinais no agora e no resumo; o log do uso do limite; o Relatório ›
Gráficos (a página, a parte da tela e o PDF). Uma casa inventada (Ana e Beto, Banco Sol e Banco Lua), hoje 13/12/2026."""
import copy
import json
import re
import unittest
import unittest.mock
from datetime import date

from tests import house_charts
from tests.base import import_server, read_pdf, pdf_places
from tests.pdf_reader import flat, problems, read
S = import_server()
from services import calc  # noqa: E402
from ai import tools_gerencia as tools  # noqa: E402
from services import chart_output, charts_gerencia as G  # noqa: E402
from shared import pdf  # noqa: E402
from assistant import analysis  # noqa: E402
from assistant import definitions_gerencia as definitions  # noqa: E402

TODAY = date(2026, 12, 13)


def data():
    d = S.empty()
    d.update(copy.deepcopy(house_charts.all_lists()))
    d["ajustes"].update(house_charts.SETTINGS)
    return d


l = house_charts.l


class TestData(unittest.TestCase):
    def setUp(self):
        self.d = data()
        self.g = G.data(self.d, TODAY)

    def test_renda_comprometida(self):
        r = self.g["renda"]
        self.assertEqual([(x["mes"], x["pct"]) for x in r["meses"]],
                         [("2026-07", 30.0), ("2026-08", 30.8), ("2026-09", 45.8), ("2026-10", 45.8), ("2026-11", 54.1), ("2026-12", 54.1)],
                         "dos meses antes do app nada; o aporte não é fixo comprometido")
        ten = r["meses"][-1]
        self.assertEqual((ten["fixos"], ten["parcelas"], ten["assinaturas"], ten["renda"]), (2700.0, 500.0, 45.0, 6000.0))
        self.assertEqual((r["sinal"], r["motivo"]), ("neutro", ""))
        self.assertEqual(G.income_text(r), "R$ 3.245 de R$ 6.000 em fixos, parcelas e assinaturas")

    def test_renda_que_passou_ou_subiu(self):
        self.d["recorrencias"][3]["valor"] = 2000  # a escola mais cara: passou de 70%
        self.d["lancamentos"] = [x for x in self.d["lancamentos"] if x.get("recorrencia") != "r-esc"]
        r = G.data(self.d, TODAY)["renda"]
        self.assertEqual((r["sinal"], r["motivo"]), ("ruim", "passou"))
        self.assertIn("passou de 70% da renda", G.income_text(r))
        d = data()
        d["lancamentos"] = [x for x in d["lancamentos"] if x.get("grupo") != "grp-geladeira"]
        for i, ym in enumerate(["2026-09", "2026-10", "2026-11", "2026-12"]):  # um fixo a mais a cada mês
            d["recorrencias"].append({"id": f"r-x{i}", "tipo": "despesa", "descricao": f"Curso {i}", "valor": 100, "categoria": "c-educacao",
                                      "conta": "k-sol", "dia": 20, "freq": "mensal", "inicio": ym})
        r = G.data(d, TODAY)["renda"]
        self.assertEqual((r["sinal"], r["motivo"]), ("ruim", "subiu"), [x["pct"] for x in r["meses"]])
        self.assertIn("subiu 3 meses seguidos", G.income_text(r))
        self.assertEqual(G.income_text({"meses": [], "motivo": ""}), "")

    def test_quanto_sobrou(self):
        s = self.g["sobra"]
        self.assertEqual([x["mes"] for x in s["meses"]], ["2026-07", "2026-08", "2026-09", "2026-10", "2026-11"], "só os fechados")
        nov = s["meses"][-1]
        self.assertEqual((nov["sobrou"], nov["pct"], nov["aportes"]), (1545.0, 25.8, 300.0), "o aporte conta como sobra")
        self.assertEqual((s["seguidos"], s["sinal"]), (5, "bom"))
        self.assertEqual(G.leftover_text(s), "Em novembro, sobrou R$ 1.545 (25,8% da renda); 5 meses seguidos sobrando")
        self.d["lancamentos"].append(l("x", "despesa", "Conserto", 2000, "2026-11-20", "c-moradia"))
        s = G.data(self.d, TODAY)["sobra"]
        self.assertEqual((s["sinal"], s["seguidos"], s["meses"][-1]["sobrou"]), ("ruim", 0, -455.0))
        self.assertEqual(G.leftover_text(s), "Novembro fechou no vermelho: faltaram R$ 455")
        self.assertEqual(G.leftover_text({"meses": []}), "")

    def test_o_que_mais_subiu(self):
        s = self.g["subiu"]
        self.assertEqual((s["mes"], s["dia"], s["subindo"], s["sinal"]), ("2026-12", 13, 1, "ruim"))
        market = next(x for x in s["itens"] if x["cat"] == "c-mercado")
        self.assertEqual((market["atual"], market["anterior"], market["media"]), (900.0, 720.0, 686.67))
        self.assertEqual([x["nome"] for x in s["itens"]][:3], ["Compras", "Educação", "Mercado"], "pelo nome, sem acento")
        self.assertEqual(G.rose_text(s), "Mercado +R$ 180")
        self.assertTrue(G.rose({"atual": 25, "anterior": 0}))
        self.assertFalse(G.rose({"atual": 1050, "anterior": 1000}), "R$ 50, mas só 5%")
        self.assertFalse(G.rose({"atual": 15, "anterior": 0}), "menos de R$ 20")

    def test_as_linhas_que_a_casa_escolheu(self):
        self.assertEqual(G.lines({}), {"renda": 70, "cartao": 70, "sobra": [10, 20], "subiu": [20, 10]}, "as de sempre")
        d = {"ajustes": {"renda_max": 85, "cartao_max": 50, "sobra_de": 40, "sobra_ate": 15, "subiu_reais": 200, "subiu_pct": 30}}
        self.assertEqual(G.lines(d), {"renda": 85, "cartao": 50, "sobra": [15, 40], "subiu": [200, 30]}, "a meta de trás para a frente se acerta")
        x = {"atual": 1250, "anterior": 1000}
        self.assertEqual((G.rose(x), G.rose(x, least=G.lines(d)["subiu"])), (True, False), "R$ 250 e 25%")
        cards = {"cartoes": [{"nome": "Azul", "pct": 60, "usado": 600, "limite": 1000}], "linha": 50}
        self.assertEqual(G.card_text(cards), "Azul: R$ 600 de R$ 1.000, passou de 50%")
        # a mesma conta da ferramenta comparar_meses (pelo nome da categoria)
        self.assertEqual(analysis._month_spending(self.d, "2026-12", 13)["Mercado"], 900.0)

    def test_horas(self):
        h = self.g["horas"]
        self.assertEqual([x["mes"] for x in h["meses"]], ["2026-10", "2026-11", "2026-12"], "do primeiro mês com horas")
        self.assertEqual((h["previsao"], h["dif_h"], h["dif_valor"], h["sinal"], h["para"]), (146.67, -13.33, -533.2, "ruim", "2027-01"))
        self.assertEqual(G.hours_text(h), "Previsão de 146,7 h, 13,3 h abaixo da estimativa: o salário de janeiro vem R$ 533 menor")
        self.assertEqual(G.hours_text(dict(h, dif_h=5.0, dif_valor=200.0)), "Previsão de 146,7 h, 5 h acima da estimativa: o salário de janeiro vem R$ 200 maior")
        self.assertEqual(G.hours_text(dict(h, dif_h=0.0)), "Previsão de 146,7 h; você estimou 160 h")
        self.assertEqual(G.hours_text(None), "")
        self.d["ajustes"]["hora_on"] = False
        self.assertIsNone(G.data(self.d, TODAY)["horas"], "sem o Salário por hora, sem o gráfico")

    def test_cartoes(self):
        c = self.g["cartoes"]
        x = c["cartoes"][0]
        self.assertEqual((x["nome"], x["usado"], x["limite"], x["pct"], c["pior"], c["sinal"]), ("Banco Lua · Beto", 2300.0, 3000.0, 76.7, 76.7, "ruim"))
        self.assertEqual([(f["mes"], f["total"]) for f in x["faturas"]],
                         [("2026-08", 245.0), ("2026-09", 265.0), ("2026-10", 285.0), ("2026-11", 805.0), ("2026-12", 825.0), ("2027-01", 845.0)],
                         "pelo vencimento: a fatura de janeiro, a que ainda está aberta")
        self.assertEqual(G.card_text(c), "Banco Lua · Beto: R$ 2.300 de R$ 3.000, passou de 70%")
        self.assertEqual(G.card_usage(self.d, "k-lua"), 2300.0, "a mesma conta do sensor da fatura")
        # sem limite e sem fatura, o cartão não aparece; sem limite, com fatura, aparece sem o %
        self.d["bancos"][1]["contas"][0]["limite"] = 0
        c = G.data(self.d, TODAY)["cartoes"]
        self.assertEqual((c["cartoes"][0]["pct"], c["pior"], c["sinal"], G.card_text(c)), (None, None, "neutro", ""))
        self.d["bancos"][1]["contas"].append({"id": "k-novo", "pessoa": "Carla", "cartao": True, "fechamento": 1, "vencimento": 8})
        self.assertEqual(len(G.data(self.d, TODAY)["cartoes"]["cartoes"]), 1)

    def test_sem_nada(self):
        d = S.empty()
        g = G.data(d, TODAY)
        self.assertEqual((g["renda"]["meses"], g["sobra"]["meses"], g["subiu"]["itens"], g["horas"], g["cartoes"]["cartoes"]), ([], [], [], None, []))
        self.assertEqual(G.signals(d, TODAY), [])
        self.assertEqual(G.signals_text([]), "")


class TestSignals(unittest.TestCase):
    def test_os_vermelhos_da_renda_da_sobra_e_do_cartao(self):
        d = data()
        d["lancamentos"].append(l("x", "despesa", "Conserto", 4000, "2026-11-20", "c-moradia"))
        d["recorrencias"][3]["valor"] = 2000
        d["lancamentos"] = [x for x in d["lancamentos"] if x.get("recorrencia") != "r-esc"]
        s = G.signals(d, TODAY)
        self.assertEqual([x["id"] for x in s], ["renda", "sobra", "cartao"])
        self.assertEqual(s[1]["titulo"], "Novembro fechou no vermelho")
        t = G.signals_text(s)
        self.assertTrue(t.startswith("Sinais dos gráficos (precisam de atenção):\n- Renda comprometida em "))
        self.assertIn("- Cartão Banco Lua · Beto com 76,7% do limite: R$ 2.300 de R$ 3.000 usados", t)

    def test_no_agora_e_no_resumo(self):
        d = data()
        rows = json.loads(analysis.now_text(d, TODAY, (), G.signals(d, TODAY)))["linhas"]
        cart = next(x for x in rows if x["texto"].startswith("Cartão "))
        self.assertEqual((cart["tom"], cart["tipo"], cart["detalhe"]), ("atrasado", "aviso", "R$ 2.300 de R$ 3.000 usados"))
        before = S.load()
        self.addCleanup(lambda: S.save(before, version=False))
        S.save(d, version=False)
        self.assertIn("Sinais dos gráficos", S.chat_extras(S.load()))
        self.assertEqual(S.chart_signals(S.empty()), [], "sem lançamentos, nenhum")
        with unittest.mock.patch.object(G, "signals", side_effect=RuntimeError("x")):
            self.assertEqual(S.chart_signals(d), [], "um erro aqui não derruba o agora")
            self.assertNotIn("Sinais dos gráficos", S.chat_extras(d))


class TestIndicators(unittest.TestCase):
    def test_os_itens_o_mensal_e_o_saldo_previsto(self):
        d = data()
        usage = {"meses": {"2026-11": {"k-lua": {"pct": 60.0}}, "2026-12": {"k-lua": {"pct": 76.7}, "x": "lixo"}}}
        r = G.indicators(d, TODAY, usage)
        self.assertEqual((r["app"], r["em"]), ("gerencia", "2026-12-13"))
        self.assertEqual([x["id"] for x in r["itens"]], ["renda_comprometida_pct", "saldo_previsto_mes", "poupanca_pct", "cartao_uso_pct", "categorias_subindo",
                                                         "contas_14_dias", "assinaturas_mes"])
        items = {x["id"]: x for x in r["itens"]}
        self.assertEqual((items["renda_comprometida_pct"]["valor"], items["renda_comprometida_pct"]["sinal"]), (54.1, "neutro"))
        self.assertEqual((items["poupanca_pct"]["valor"], items["poupanca_pct"]["sinal"]), (25.8, "bom"))
        self.assertEqual((items["cartao_uso_pct"]["valor"], items["cartao_uso_pct"]["sinal"]), (76.7, "ruim"))
        self.assertEqual((items["categorias_subindo"]["valor"], items["categorias_subindo"]["detalhe"]), (1, "Mercado +R$ 180"))
        self.assertEqual(items["saldo_previsto_mes"]["unidade"], "R$")
        # As contas dos próximos 14 dias (com as atrasadas) e as assinaturas do mês
        c = items["contas_14_dias"]
        self.assertEqual((c["valor"], c["unidade"], c["sinal"], c["detalhe"]), (3000.0, "R$", "ruim", "3 atrasadas (R$ 3.000)"),
                         "o aluguel, a escola e o aporte de dezembro, não pagos")
        a = items["assinaturas_mes"]
        self.assertEqual((a["valor"], a["sinal"], a["detalhe"]), (45.0, "neutro", "Streaming Mais R$ 45,00"), "pela data da cobrança, não da fatura")
        self.assertTrue(all(set(x) == {"id", "titulo", "valor", "unidade", "sinal", "detalhe"} for x in r["itens"]))
        m = r["mensal"]
        self.assertEqual(m[0]["mes"], "2026-07", "dos meses antes do app nada")
        ten = m[-1]
        self.assertEqual((ten["mes"], ten["parcial"], ten["mercado"], ten["farmacia"], ten["combustivel"], ten["cartao_uso_pct"]),
                         ("2026-12", True, 900.0, 130.0, 300.0, 76.7), "a farmácia e o posto pela descrição")
        self.assertEqual(m[-2]["cartao_uso_pct"], 60.0)
        self.assertEqual((ten["gasto_total"], ten["receita_total"]), (4630.0, 6000.0),
                         "até o dia 13: o mercado, a farmácia, o posto, o restaurante, a geladeira, o aluguel e a escola (sem o aporte); o salário")
        self.assertEqual((m[-2]["gasto_total"], m[-2]["receita_total"]), (4475.0, 6000.0), "novembro inteiro")
        self.assertNotIn("poupanca_pct", ten, "o mês de agora ainda não fechou")
        self.assertNotIn("categorias", r, "1.168.0: o CorrerIA não lia")
        sp = r["saldo_previsto"]
        self.assertEqual(len(sp["dias"]), 15)
        self.assertEqual(sp["dias"][0]["dia"], "2026-12-13")
        self.assertEqual((sp["atrasado"], sp["dias"][0]["saldo"]), (3000.0, 12085.0),
                         "1.168.0: o caixa (R$ 9.085), o salário de 5/12 que não entrou e as contas atrasadas (R$ 3.000) contam hoje")
        d["lancamentos"] += [l("y1", "despesa", "Dentista", 250, "2026-12-18", "c-saude", paid=False),
                             l("y2", "despesa", "Pago antes", 99, "2026-12-13", "c-saude"),
                             l("y3", "despesa", "Fora", 99, "2027-01-20", "c-saude", paid=False)]
        sp = G.expected_balance(d, TODAY)
        self.assertEqual([x["saldo"] for x in sp["dias"][4:7]], [12085.0 - 99, 12085.0 - 99 - 250, 12085.0 - 99 - 250],
                         "o pago de hoje já está no saldo; o dentista no dia 18")
        self.assertNotIn("graficos", r)

    def test_a_categoria_escolhe(self):
        d = data()
        d["categorias"][1]["indicador"] = "farmacia"   # Saúde conta como farmácia
        d["categorias"][2]["indicador"] = "nenhum"     # Transporte: nem pela descrição
        d["categorias"].append({"id": "c-x", "nome": "Gasolina", "tipo": "despesa", "cor": "#fff"})
        self.assertEqual([G.indicator_of(d, {"categoria": c}) for c in ("c-mercado", "c-saude", "c-x")], ["mercado", "farmacia", "combustivel"],
                         "a escolhida e pelo nome")
        self.assertIsNone(G.indicator_of(d, {"categoria": "c-transporte", "descricao": "Posto Estrada"}))
        self.assertEqual(G.indicator_of(d, {"categoria": "", "descricao": "Abastecimento"}), "combustivel")
        self.assertIsNone(G.indicator_of(d, {"categoria": "", "descricao": ""}))
        self.assertEqual(G.expenses_indices(d, "2026-11")["combustivel"], 0.0)

    def test_com_os_graficos_pequeno(self):
        d = data()
        r = G.indicators(d, TODAY, {"meses": {"2026-11": {"k-lua": {"pct": 60.0}}, "2026-12": {"k-lua": {"pct": 76.7}}}}, True)
        ids = [x["id"] for x in r["graficos"]]
        self.assertEqual(ids, ["renda_comprometida", "o_que_mais_subiu", "quanto_sobrou", "horas", "cartoes", "fluxo", "saldo_caixa", "patrimonio", "uso_limite"])
        for x in r["graficos"]:
            self.assertEqual(set(x), {"id", "titulo", "pergunta", "sinal", "serie"}, x["id"])
            self.assertLessEqual(len(x["serie"]), 24, x["id"])
        self.assertLess(len(json.dumps(r, ensure_ascii=False, separators=(",", ":")).encode()), 7000, "cabe na conversa")
        pat = next(x for x in r["graficos"] if x["id"] == "patrimonio")
        self.assertEqual(pat["serie"], [{"mes": "2026-10", "valor": 10000}, {"mes": "2026-11", "valor": 10500}])
        self.assertEqual(pat["sinal"], "bom", "1.168.0: subiu")
        self.assertTrue(pat["pergunta"].endswith("; subiu 5% em 1 mês"))
        sc = next(x for x in r["graficos"] if x["id"] == "saldo_caixa")
        self.assertEqual((sc["sinal"], sc["serie"][0], sc["serie"][-1]),
                         ("bom", {"mes": "2026-07", "saldo": 3370}, {"mes": "2026-12", "saldo": 12085, "previsto": True}))
        d["lancamentos"].append(l("big", "despesa", "Reforma", 15000, "2026-12-20", "c-moradia", paid=False))
        sc = next(x for x in G.indicators(d, TODAY, None, True)["graficos"] if x["id"] == "saldo_caixa")
        self.assertEqual((sc["sinal"], sc["serie"][-1]), ("ruim", {"mes": "2026-12", "saldo": -2915, "previsto": True, "negativo_em": "2026-12-20"}))
        without = G.indicators(S.empty(), TODAY, None, True)
        self.assertEqual(([x["id"] for x in without["itens"]], [x["id"] for x in without["graficos"]]), ([], ["renda_comprometida", "o_que_mais_subiu", "quanto_sobrou", "fluxo"]))

    def test_pela_ferramenta(self):
        self.assertIn("indicadores", [x["nome"] for x in definitions.item_list()])
        before = S.load()
        self.addCleanup(lambda: S.save(before, version=False))
        S.save(data(), version=False)
        S.CORRERIA_USAGE.pop("ultimo", None)
        r = json.loads(S.use_tool({"nome": "indicadores", "argumentos": {}, "cliente": "CorrerIA"})["texto"])
        self.assertEqual((r["app"], "graficos" in r), ("gerencia", False))
        self.assertNotIn("ultimo", S.CORRERIA_USAGE, "sem os gráficos, não conta como uso (as rondas pedem sempre)")
        r = json.loads(S.use_tool({"nome": "indicadores", "argumentos": {"graficos": True}, "cliente": "CorrerIA"})["texto"])
        self.assertIn("graficos", r)
        self.assertEqual(S.CORRERIA_USAGE["ultimo"]["nome"], "indicadores")
        with self.assertRaises(LookupError):
            tools.call_fn("indicadores", {}, S.load())  # só o servidor responde


class TestBalanceBillsAndNetWorth(unittest.TestCase):
    """O Saldo em caixa e a Evolução do patrimônio com o sinal e a frase; as contas dos próximos 14 dias e as assinaturas do mês nos indicadores do
    CorrerIA."""

    def test_o_caixa_do_mes(self):
        d = data()
        self.assertEqual(G.month_cash(d, TODAY), {"mes": "2026-12", "fim": 12085.0, "negativo_em": None, "sinal": "bom",
                                                   "texto": "O caixa fecha o mês positivo"})
        d["lancamentos"].append(l("big", "despesa", "Reforma da casa", 15000, "2026-12-20", "c-moradia", paid=False))
        self.assertEqual(G.month_cash(d, TODAY), {"mes": "2026-12", "fim": -2915.0, "negativo_em": "2026-12-20", "sinal": "ruim",
                                                   "texto": "O caixa fica negativo em 20/12"})
        d["lancamentos"].append(l("ant", "receita", "Reembolso", 3000, "2026-12-19", "c-salario"))  # já pago, com a data à frente
        self.assertEqual(G.month_cash(d, TODAY)["fim"], 85.0, "o pago com a data à frente entra no dia dele, uma vez só")
        self.assertEqual(G.month_cash(d, TODAY)["sinal"], "bom")
        d["lancamentos"].pop()
        d["ajustes"].update({"mes_fecha": "dia", "mes_dia": 15})  # o mês do caixa acaba em 15/12: a reforma fica para o outro
        self.assertEqual(G.month_cash(d, TODAY), {"mes": "2026-11", "fim": 12085.0, "negativo_em": None, "sinal": "bom",
                                                   "texto": "O caixa fecha o mês positivo"})

    def test_a_conta_aberta_ha_mais_de_dois_meses_entra_no_saldo_previsto(self):
        """O Agora dizia que ela estava atrasada, e o saldo previsto fazia de conta que não existia."""
        d = data()
        before = G.expected_balance(d, TODAY)["dias"]
        d["lancamentos"].append(l("velha", "despesa", "Reforma do muro", 2000, "2026-06-10", "c-moradia", paid=False))
        after = G.expected_balance(d, TODAY)["dias"]
        self.assertEqual({round(a["saldo"] - b["saldo"], 2) for a, b in zip(before, after)}, {2000.0}, "desde hoje, em todos os dias")
        self.assertEqual(G.month_cash(d, TODAY)["fim"], after[-1]["saldo"] if after[-1]["dia"] == "2026-12-31" else G.month_cash(data(), TODAY)["fim"] - 2000)

    def test_1_192_o_que_foi_pago_antes_de_vencer_ja_saiu(self):
        d = data()
        d["lancamentos"].append(l("bol", "despesa", "Boleto", 900, "2026-12-28", "c-moradia", pago_em="2026-12-13"))
        days = {x["dia"]: x["saldo"] for x in G.expected_balance(d, TODAY)["dias"]}
        without = {x["dia"]: x["saldo"] for x in G.expected_balance(data(), TODAY)["dias"]}
        self.assertEqual({round(without[k] - days[k], 2) for k in days}, {900.0}, "hoje e em todos os dias, uma vez só")
        self.assertEqual(calc.box(d, TODAY)["saldo"], calc.box(data(), TODAY)["saldo"] - 900)

    def test_1_192_o_estorno_no_cartao_e_um_gasto_a_menos(self):
        d = data()
        accounts, cfg = calc.accounts_map(d), calc.close_cfg(d)
        before, expenses = G._movs(d, ["2027-01"], cfg, accounts)["2027-01"], G.expenses_indices(d, "2026-12")
        d["lancamentos"].append(l("es", "receita", "Estorno", 50, "2026-12-10", "c-compras", conta="k-lua", cartao=True, paid=False))
        after = G._movs(d, ["2027-01"], cfg, accounts)["2027-01"]
        self.assertEqual((after["renda"], after["gastos"]), (before["renda"], before["gastos"] - 50), "na fatura de janeiro")
        g = G.expenses_indices(d, "2026-12")
        self.assertEqual((g["receita_total"], g["gasto_total"]), (expenses["receita_total"], expenses["gasto_total"] - 50), "pela data, em dezembro")
        so = dict(data(), lancamentos=[d["lancamentos"][-1]], recorrencias=[])
        self.assertEqual(G._movs(so, ["2027-01"], cfg, accounts)["2027-01"]["renda"], 50, "maior que as compras: o que sobra é entrada")

    def test_as_contas_de_14_dias(self):
        d = data()
        day3 = date(2026, 12, 3)
        self.assertEqual(G.bills_14_days(d, day3, G.expected_balance(d, day3)),
                         {"id": "contas_14_dias", "titulo": "Contas em 14 dias", "valor": 3000.0, "unidade": "R$", "sinal": "bom",
                          "detalhe": "Guardar 06/12 R$ 300, Aluguel 10/12 R$ 1.800, Escola 12/12 R$ 900"}, "nada atrasado e o caixa cobre")
        d["lancamentos"].append(l("gas", "despesa", "Gás de cozinha", 90, "2026-12-15", "c-moradia", paid=False))
        self.assertTrue(G.bills_14_days(d, day3, G.expected_balance(d, day3))["detalhe"].endswith("Escola 12/12 R$ 900 e mais 1"))
        d["lancamentos"].append(l("big", "despesa", "Reforma da casa", 15000, "2026-12-20", "c-moradia", paid=False))
        c = G.bills_14_days(d, TODAY, G.expected_balance(d, TODAY))
        self.assertEqual((c["valor"], c["sinal"], c["detalhe"]),
                         (18090.0, "ruim", "3 atrasadas (R$ 3.000); o caixa fica negativo em 20/12; Gás de cozinha 15/12 R$ 90, Reforma da casa 20/12 R$ 15.000"))
        without = G.bills_14_days(S.empty(), TODAY, G.expected_balance(S.empty(), TODAY))
        self.assertEqual((without["valor"], without["sinal"], without["detalhe"]), (0.0, "bom", "nenhuma conta vence nos próximos 14 dias"))

    def test_as_assinaturas_do_mes(self):
        d = data()
        for k in range(5):
            d["recorrencias"].append({"id": f"r-a{k}", "tipo": "despesa", "descricao": f"Serviço {k}", "valor": 10 + k, "categoria": "c-assinaturas",
                                      "conta": "k-sol", "dia": 3, "freq": "mensal", "inicio": "2026-12"})
        a = next(x for x in G.indicators(d, TODAY)["itens"] if x["id"] == "assinaturas_mes")
        self.assertEqual((a["valor"], a["detalhe"]), (105.0, "Streaming Mais R$ 45,00, Serviço 4 R$ 14,00, Serviço 3 R$ 13,00, Serviço 2 R$ 12,00 e mais 2"))
        d["recorrencias"] = [r for r in d["recorrencias"] if r.get("categoria") != "c-assinaturas"]
        d["lancamentos"] = [x for x in d["lancamentos"] if x.get("categoria") != "c-assinaturas"]
        self.assertNotIn("assinaturas_mes", [x["id"] for x in G.indicators(d, TODAY)["itens"]], "sem assinaturas, sem o item")

    def test_a_variacao_do_patrimonio(self):
        d = {"historico": [{"d": "2025-11-20", "meu": 9500}, {"d": "2025-12-13", "meu": 10000, "total": 12000, "terceiros": 2000},
                           {"d": "2026-06-01", "meu": 9800}, {"d": "2026-12-13", "meu": 9000, "total": 12600, "terceiros": 3600},
                           {"d": "lixo"}, "lixo"]}
        self.assertEqual(G.net_worth_change(d), {"pct": -10.0, "meses": 12, "sinal": "ruim", "texto": "Caiu 10% em 12 meses"})
        self.assertEqual(G.net_worth_change(d, "total")["texto"], "Subiu 5% em 12 meses")
        self.assertEqual(G.net_worth_change(d, "terceiros")["texto"], "Subiu 80% em 12 meses")
        is_equal = {"historico": [{"d": "2026-01-10", "total": 500}, {"d": "2026-12-13", "total": 500}]}
        self.assertEqual(G.net_worth_change(is_equal), {"pct": 0.0, "meses": 11, "sinal": "neutro", "texto": "Ficou igual em 11 meses"},
                         "sem o meu, o total; com menos de um ano, desde o primeiro")
        for h in ([], [{"d": "2026-12-01", "meu": 1}], [{"d": "2026-12-01", "meu": 1}, {"d": "2026-12-13", "meu": 2}],
                  [{"d": "2026-01-01", "meu": 0}, {"d": "2026-12-13", "meu": 2}]):
            self.assertIsNone(G.net_worth_change({"historico": h}), h)


class TestCategoryInCorrerIA(unittest.TestCase):
    def test_editar_categoria(self):
        d = data()
        t, changed = tools.call_fn("editar_categoria", {"categoria": "c-saude", "indicador": "farmacia"}, d)
        self.assertTrue(changed)
        self.assertIn("no CorrerIA: farmácia", t)
        self.assertEqual(d["categorias"][1]["indicador"], "farmacia")
        tools.call_fn("editar_categoria", {"categoria": "c-saude", "indicador": "automatico"}, d)
        self.assertNotIn("indicador", d["categorias"][1])
        with self.assertRaises(definitions.ToolError):
            tools.call_fn("editar_categoria", {"categoria": "c-saude", "indicador": "padaria"}, d)
        with self.assertRaises(definitions.ToolError):
            tools.call_fn("editar_categoria", {"categoria": "c-salario", "indicador": "mercado"}, d)


class TestLimitUsage(unittest.TestCase):
    def test_registrar(self):
        g = G.data(data(), TODAY)
        usage = {}
        self.assertTrue(G.record_usage(usage, g, TODAY))
        self.assertEqual(usage["meses"]["2026-12"]["k-lua"], {"pct": 76.7, "pico": 76.7, "usado": 2300.0, "limite": 3000.0})
        self.assertFalse(G.record_usage(usage, g, TODAY), "igual: não grava de novo")
        g["cartoes"]["cartoes"][0].update(pct=50.0, usado=1500.0)
        self.assertTrue(G.record_usage(usage, g, TODAY))
        self.assertEqual(usage["meses"]["2026-12"]["k-lua"]["pico"], 76.7, "o maior do mês fica")
        usage["meses"].update({f"20{20 + k // 12}-{k % 12 + 1:02d}": {"k-lua": {"pct": 1.0}} for k in range(40)})
        g["cartoes"]["cartoes"][0].update(pct=51.0)
        self.assertTrue(G.record_usage(usage, g, TODAY))
        self.assertEqual((len(usage["meses"]), min(usage["meses"])), (41, "2020-01"), "o histórico fica para sempre")
        self.assertEqual(G.screen_usage(usage, {"k-lua"})["2026-12"], {"k-lua": 51.0})
        self.assertEqual(G.screen_usage({"meses": {"2026-01": "x", "2026-02": {"k": {"pct": "x"}}}}), {})
        garbage = {"meses": []}
        self.assertFalse(G.record_usage(garbage, G.data(S.empty(), TODAY), TODAY))
        self.assertEqual(garbage, {"meses": {}})

    def test_no_banco(self):
        before = S.load()
        self.addCleanup(lambda: S.save(before, version=False))
        S.DATABASE.delete("cartoes_uso")
        self.assertEqual(S.read_usage(), {})
        self.assertTrue(S.record_card_usage(data(), TODAY))
        self.assertFalse(S.record_card_usage(data(), TODAY))
        self.assertEqual(S.read_usage()["meses"]["2026-12"]["k-lua"]["pct"], 76.7)
        with unittest.mock.patch.object(S.DATABASE, "read", side_effect=ValueError("x")):
            self.assertEqual(S.read_usage(), {})
        with unittest.mock.patch.object(G, "record_usage", side_effect=RuntimeError("x")):
            self.assertFalse(S.record_card_usage(data(), TODAY), "um erro aqui não derruba a rotina")


class TestDrawing(unittest.TestCase):
    def test_svg_e_pdf_de_cada_forma(self):
        d = data()
        g = G.data(d, TODAY)
        bl = G.blocks(d, g, TODAY, {"meses": {"2026-11": {"k-lua": {"pct": 72.0}}, "2026-12": {"k-lua": {"pct": 76.7}}}})
        self.assertEqual([b["id"] for b in bl], ["renda", "subiu", "subiu3", "sobra", "horas", "cartoes"], "1.174.0: com o subiu3")
        self.assertTrue(bl[5]["aneis"][0]["historico"]["formas"])
        from shared import pdf
        doc = pdf.Document("x", horizontal=True)
        for b in bl:
            for des in [b["desenho"]] + [y for a in b.get("aneis", []) for y in (a["anel"], a["faturas"], a["historico"])]:
                if des:
                    s = chart_output.svg(des, b["titulo"])
                    self.assertTrue(s.startswith('<svg class="chart-figure" viewBox="0 0 '), b["id"])
                    chart_output.no_pdf(doc, des, 10, 10, "#55AAFF", "Desenho", 0.8)
        self.assertTrue(doc.bytes().startswith(b"%PDF"))
        full = G.ring(100, "a")
        self.assertNotIn("stroke-dasharray", chart_output.svg(full))
        self.assertEqual(len(G.ring(0, "a")["formas"]), 2, "vazio, só o fundo e o %")
        self.assertIn("<polyline", chart_output.svg(G.row(["a", "b", "c", "d"], [1, None, 3, 4])), "um buraco no meio da linha")
        self.assertEqual((G.step(0), G.step(7), G.step(23), G.step(0.3)), (1, 10, 25, 0.5))
        self.assertEqual((G.compact(845), G.compact(1000), G.compact(-1500)), ("845", "1 mil", "−1,5 mil"))
        self.assertEqual(G.month_name("2026-12"), "dezembro de 2026")
        self.assertEqual(chart_output.calc_rgb("x"), (0, 0, 0))

    def test_muitas_categorias_e_vazio(self):
        d = data()
        for k in range(12):
            d["categorias"].append({"id": f"c-{k}", "nome": f"Categoria {k} com um nome bem comprido", "tipo": "despesa", "cor": "#123456"})
            d["lancamentos"].append(l(f"z{k}", "despesa", "Coisa", 30 + k, "2026-12-03", f"c-{k}"))
        b = G.blocks(d, G.data(d, TODAY), TODAY)[1]
        self.assertEqual(len(b["tabela"]), G.RANKING)
        self.assertIn("Categoria 11 com um nome…", chart_output.svg(b["desenho"]), "1.192.0: cortado pela largura, com as reticências")
        self.assertNotIn("bem comprido", re.sub(r'aria-label="[^"]*"', "", chart_output.svg(b["desenho"])))
        self.assertIn("Categoria 11 com um nome bem comprido, +R$ 41", chart_output.svg(b["desenho"]).replace("\xa0", " "), "o leitor de tela lê o nome inteiro e o número")
        wide = G.blocks(d, G.data(d, TODAY), TODAY, W=900, letter=G.FONT)[1]
        self.assertIn("Categoria 11 com um nome bem comprido", chart_output.svg(wide["desenho"]), "na tela larga, inteiro")
        v = G.blocks(S.empty(), G.data(S.empty(), TODAY), TODAY)
        self.assertEqual([x["id"] for x in v], ["renda", "subiu", "subiu3", "sobra"])
        self.assertTrue(all(x["vazio"] for x in v))


class TestReport(unittest.TestCase):
    def setUp(self):
        before = S.load()
        self.addCleanup(lambda: S.save(before, version=False))

    def test_pagina_parte_e_pdf(self):
        S.save(data(), version=False)
        usage = {"meses": {"2026-11": {"k-lua": {"pct": 72.0}}, "2026-12": {"k-lua": {"pct": 76.7}}}}
        h = S.generate_charts_report(S.load(), "escuro", usage=usage).decode()
        self.assertIn('data-theme="dark"', h)
        self.assertNotIn("Relatório de gráficos", h, "1.173.2: o título é só Relatório")
        for t in ("<h1>Relatório</h1>", "<title>Relatório · GerencIA</title>", "Renda comprometida", "O que mais subiu", "Quanto sobrou", "Horas × previsão", "Cartões",
                  "Fluxo de caixa mensal", "Saldo em caixa", "Evolução do patrimônio", 'class="sin ruim"', "Baixar PDF"):
            self.assertIn(t, h)
        pos = [h.index(f"</span>{t}</span>") for t in ("Fluxo de caixa mensal", "Saldo em caixa", "Evolução do patrimônio")]
        self.assertEqual(pos, sorted(pos), "na ordem da tela")
        evo = S.report_charts_data(S.load())["fim"][-1]
        self.assertEqual(evo["id"], "evolucao")
        self.assertIn(f'<p class="gtx">{evo["texto"]}</p>', h, "1.168.0: a Evolução com a frase (o ponto de hoje, sem investimentos)")
        self.assertNotIn("Divisão do patrimônio", h)
        p = S.generate_charts_report(S.load(), "claro", part=True).decode()
        self.assertTrue(p.startswith("<style>:host"))
        self.assertIn('data-escolhas="{&quot;pdf&quot;: &quot;graficos-', p)
        self.assertNotIn("O uso do limite mês a mês aparece depois de 2 meses.", p, "1.192.0: sem a frase repetida em cada cartão")
        self.assertIn('<div class="report" ', S.generate_charts_report(S.load(), None, part=True).decode())
        b = S.generate_charts_report_pdf(S.load(), usage)
        self.assertEqual(problems(b), [], "marcado para o leitor de tela")
        figuras = [alt for role, alt in flat(read(b).tree) if role == "Figure"]
        self.assertTrue(figuras and all(re.search(r"\d", alt) for alt in figuras), f"cada gráfico com os números: {figuras}")
        tx = [t for pg in read_pdf(b) for t in pg]
        self.assertNotIn("Relatório de gráficos", tx)
        for t in ("Relatório", "Renda comprometida", "O que mais subiu no mês", "Quanto sobrou", "Cartões", "Fluxo de caixa mensal",
                  "Saldo em caixa", "Evolução do patrimônio", evo["texto"], "Atenção"):
            self.assertIn(t, tx)
        r = S.report_charts_data(S.load())
        self.assertEqual([n for n, _ in r["resumo"]], ["Saldo em caixa", f"Saiu em {G.LONG_MONTHS[date.today().month - 1]}", "Renda comprometida", "Quanto sobrou", "Uso do limite"][:len(r["resumo"])])

    def test_apontamento_de_horas_com_a_opcao(self):
        # Só com horas=1
        d = data()
        d["ajustes"]["hora_on"] = True
        hj = date.today()
        d["horas"] = [{"id": "ha", "data": hj.isoformat(), "horas": 9, "ini": "07:30", "fim": "17:30", "pausa": 60, "obs": "Projeto Azul"}]
        S.save(d, version=False)
        without = S.generate_charts_report(S.load(), "claro", part=True).decode()
        self.assertNotIn("Horas de ", without, "desligada de início")
        with_ = S.generate_charts_report(S.load(), "claro", part=True, with_hours=True).decode()
        self.assertIn("</span>Horas de ", with_)
        self.assertIn("<td>07:30 às 17:30 (1 h de pausa)</td><td class=n>9 h</td><td>Projeto Azul</td>", with_)
        tx = [t for pg in read_pdf(S.generate_charts_report_pdf(S.load(), None, with_hours=True)) for t in pg]
        self.assertTrue(any(t.startswith("Horas de ") for t in tx) and "9 h" in tx and any(t.startswith("Total: 9 h") for t in tx), tx[-12:])
        self.assertFalse(any(t.startswith("Horas de ") for t in read_pdf(S.generate_charts_report_pdf(S.load()))[-1]))

    def test_sem_nada_e_muitos_cartoes(self):
        S.save(S.empty(), version=False)
        self.assertIn("Os gráficos aparecem com o primeiro lançamento", S.generate_charts_report(S.load()).decode())
        self.assertIn("Os gráficos aparecem com o primeiro lançamento no Caixa.", [t for pg in read_pdf(S.generate_charts_report_pdf(S.load())) for t in pg])
        self.assertEqual(S.report_charts_data(S.load())["blocos"], [], "sem nada, só o aviso")
        self.assertEqual(S.report_charts_data(S.load())["fim"], [], "nem o Saldo em caixa nem a Evolução")
        d = data()
        for k in range(5):  # muitos cartões: o PDF vira a página
            d["bancos"].append({"id": f"b{k}", "nome": f"Banco {k}", "contas": [{"id": f"k{k}", "pessoa": "Carla", "cartao": True, "fechamento": 3,
                                                                                 "vencimento": 10, "limite": 1000}]})
            d["lancamentos"].append(l(f"cc{k}", "despesa", "Loja", 100, "2026-12-01", "c-compras", paid=False, conta=f"k{k}", cartao=True))
        d["historico"] = [{"d": f"2026-{m:02d}-28", "meu": 1000 * m} for m in range(1, 12)]
        S.save(d, version=False)
        self.assertGreater(len(read_pdf(S.generate_charts_report_pdf(S.load()))), 1)


class TestReportWithSignals(unittest.TestCase):
    """O Saldo em caixa e a Evolução do patrimônio no Relatório › Gráficos, com o sinal e a frase da tela."""

    def setUp(self):
        before = S.load()
        self.addCleanup(lambda: S.save(before, version=False))

    def test_o_saldo_e_a_evolucao(self):
        r = S.report_charts_data(data(), today=TODAY)
        self.assertEqual([(b["id"], b["sinal"], b["texto"]) for b in r["fim"]],
                         [("saldo", "bom", "O caixa fecha o mês positivo"), ("evolucao", "bom", "Subiu 5% em 1 mês")])
        self.assertEqual(len(r["fim"][0]["desenho"]["formas"]) > 6, True)
        d = data()
        d["lancamentos"].append(l("big", "despesa", "Reforma da casa", 15000, "2026-12-20", "c-moradia", paid=False))
        r2 = S.report_charts_data(d, today=TODAY)
        self.assertEqual((r2["fim"][0]["sinal"], r2["fim"][0]["texto"]), ("ruim", "O caixa fica negativo em 20/12"))
        n = lambda x: sum(1 for b in x["blocos"] + x["fim"] if b["sinal"] == "ruim")  # noqa: E731
        self.assertEqual(n(r2), n(r) + 1)
        self.assertEqual(r2["contagem"], f"{n(r2)} sinais pedem atenção", "o caixa negativo conta")
        self.assertIn("ruim", [c for f in r2["fim"][0]["desenho"]["formas"] if f[0] == "cir" for c in [f[4]]], "o ponto negativo em vermelho")

    def test_na_pagina_e_no_pdf(self):
        today = date.today()
        d = data()
        d["lancamentos"].append(l("big", "despesa", "Reforma da casa", 10 ** 6, today.isoformat(), "c-moradia", paid=False))
        S.save(d, version=False)
        sentence = f"O caixa fica negativo em {today:%d/%m}"
        h = S.generate_charts_report(S.load(), "claro").decode()
        sec = h[h.index("</span>Saldo em caixa</span>"):]
        self.assertIn(sentence, sec[:sec.index("</section>")])
        self.assertIn('class="sin ruim">Atenção', sec[:sec.index("</section>")])
        tx = [t for pg in read_pdf(S.generate_charts_report_pdf(S.load())) for t in pg]
        self.assertIn(sentence, tx)


class TestDrawing1192(unittest.TestCase):
    """A escala que não corta, a letra de 12, o passo de 2,5 e os Cartões que cabem na folha."""

    @staticmethod
    def box(t, x, size, al, neg):
        w = pdf.width(t, size, neg)
        x0 = x - {"esquerda": 0, "centro": w / 2, "direita": w}[al]
        return x0, x0 + w

    def test_o_numero_da_escala_e_o_da_linha(self):
        self.assertEqual([G.axis(v, 2.5) for v in (0, 2.5, 5, 7.5, 10)], ["0", "2,5", "5", "7,5", "10"], "de 2,5 em 2,5: antes, 0, 2, 5, 8 e 10")
        self.assertEqual([G.axis(v, 0.5) for v in (0, 0.5, 1)], ["0", "0,5", "1"])
        self.assertEqual([G.axis(v, 25) for v in (-25, 0, 25)], ["−25", "0", "25"])
        self.assertEqual([G.axis(v, 250) for v in (750, 1000, 1250)], ["750", "1 mil", "1,25 mil"])
        self.assertEqual([G.axis(v, 50000) for v in (0, 150000, 1000000, 1050000)], ["0", "150 mil", "1 mi", "1,05 mi"])
        self.assertEqual((G.axis_pct(2.5, 2.5), G.axis_h(40, 20), G.axis(2e9, 1e9)), ("2,5%", "40 h", "2 bi"))
        self.assertEqual([G.compact(v) for v in (711.9, 999.7, 0, -0.2, 1200000, 999960, 2.5e9, -3450)],
                         ["712", "1 mil", "0", "0", "1,2 mi", "1 mi", "2,5 bi", "−3,5 mil"])
        self.assertEqual((calc.fmt_num(44.5, 0), calc.fmt_num(1.005), calc.fmt_num(-0.125), calc.fmt_num(1234567, 0)), ("45", "1,01", "-0,13", "1.234.567"),
                         "a metade sobe, como na tela")

    def test_nada_sai_do_desenho_nem_encosta(self):
        months = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]
        names = [{"nome": n, "atual": a, "anterior": b} for n, a, b in (("Mercado", 1250.4, 300), ("Casa e construção de tudo um pouco", 15000, 100), ("Lazer", 30, 25), ("Luz", 10, 90000))]
        for W in (254, 324, 360, 604, 1200):  # 254: o celular de 320
            for m in (0.4, 7, 160, 845, 12345, 154000, 1.5e6, 2.4e8):
                des = {"barras": G.bars(months, [[(m * (k + 1) / 12, "a")] for k in range(12)], ref=(m * 0.7, G.compact(m * 0.7), "ruim"), top=[G.compact(m * (k + 1) / 12) for k in range(12)],
                                          emphasis=11, W=W, letter=G.FONT),
                       "faturas": G.bars(months[:4], [[(m, "a")]] * 4, H=120, top=[G.compact(m)] * 4, emphasis=2, dash_line=(3,), W=W, letter=G.FONT),
                       "linha": G.row(months, [m * (k - 5) / 6 for k in range(12)], axis=G.axis, W=W, letter=G.FONT),
                       "subiu": G.diverging(names, W=W, letter=G.FONT)}
                for name, g in des.items():
                    with self.subTest(W=W, m=m, desenho=name):
                        texts = [f for f in g["formas"] if f[0] == "txt"]
                        self.assertEqual({f[4] for f in texts}, {12}, "a letra é sempre 12")
                        rows = {}
                        for f in texts:
                            a, b = self.box(f[3], f[1], f[4], f[6], f[7])
                            self.assertGreaterEqual(a, -0.01, f"«{f[3]}» cortado à esquerda")
                            self.assertLessEqual(b, W + 8, f"«{f[3]}» cortado à direita")
                            rows.setdefault(round(f[2], 1), []).append((a, b, f[3]))
                        for y, ts in rows.items():
                            ts.sort()
                            for (_, b, t1), (a, _, t2) in zip(ts, ts[1:]):
                                self.assertLessEqual(b, a + 0.01, f"«{t1}» em cima de «{t2}»")
                        esc = sorted(f[2] for f in texts if f[6] == "direita") if name != "subiu" else []
                        self.assertTrue(all(b - a >= 11.9 for a, b in zip(esc, esc[1:])), "os números da escala não se encostam")

    def test_subiu_pouco_nao_e_vermelho(self):
        # o Mercado subiu R$ 300 (conta), a Luz R$ 5 (não conta) e o Lazer caiu
        items = [{"nome": "Mercado", "atual": 900, "anterior": 600}, {"nome": "Luz", "atual": 105, "anterior": 100}, {"nome": "Lazer", "atual": 10, "anterior": 80}]
        self.assertEqual([f[5] for f in G.diverging(items)["formas"] if f[0] == "ret"], ["ruim", "mut", "bom"])
        d = data()
        for k in range(5):
            d["categorias"].append({"id": f"c-{k}", "nome": f"Tema {k}", "tipo": "despesa", "cor": "#123456"})
            d["lancamentos"].append(l(f"z{k}", "despesa", "Coisa", 30 + k if k else 5, "2026-12-03", f"c-{k}"))
        b = G.blocks(d, G.data(d, TODAY), TODAY)[1]
        self.assertIn(("mut", "Subiu pouco"), b["legenda"])
        self.assertRegex(b["texto"], r"^\d categorias subiram\. As 3 maiores: ", "a conta é de todas; a lista, das três maiores")
        self.assertIn("Vermelho: subiu pelo menos R$ 20 e 10%.", b["nota"])

    def card_list(self, n, usage=True):
        d = data()
        d["bancos"] = [{"id": f"b{k}", "nome": f"Banco {k + 1}", "contas": [{"id": f"k{k}", "pessoa": "Carla", "cartao": True, "fechamento": 3, "vencimento": 10, "limite": 1000 + k}]}
                       for k in range(n)]
        d["lancamentos"] = [x for x in d["lancamentos"] if not x.get("cartao")]
        d["lancamentos"] += [l(f"cc{k}", "despesa", "Loja", 100 + k, "2026-12-01", "c-compras", paid=False, conta=f"k{k}", cartao=True) for k in range(n)]
        u = {"meses": {m: {f"k{k}": {"pct": p} for k in range(n)} for m, p in (("2026-11", 72.0), ("2026-12", 76.7))}} if usage else None
        return d, u

    def test_os_cartoes_cabem_na_folha(self):
        """Com 3 cartões, o terceiro saía para fora do papel (o nome, o limite e os dois gráficos)."""
        for n in (1, 2, 3, 6, 9):
            for usage in (True, False):
                d, u = self.card_list(n, usage)
                pgs = pdf_places(S.generate_charts_report_pdf(d, u))
                with self.subTest(n=n, uso=usage):
                    for k, pg in enumerate(pgs):
                        body = [t for t in pg if t[3] not in ("Correr", "IA", " Code", "DESENVOLVIMENTO DE SOFTWARES") and not t[3].startswith("página ")]
                        self.assertLessEqual(max(t[1] for t in body), 595.28 - 50, f"folha {k + 1}: nada em cima do pé nem fora do papel")
                        self.assertGreaterEqual(min(t[0] for t in body), 20)
                    all_items = [t[3] for pg in pgs for t in pg]
                    names = [t for t in all_items if re.fullmatch(r"Banco \d[^:]*", t)]
                    self.assertEqual(len(names), n, "cada cartão uma vez")
                    self.assertEqual(all_items.count("Cartões"), 1)
                    self.assertEqual(sum(1 for t in all_items if t.startswith("O limite usado: as compras")), 1, "a nota, uma vez")
                    self.assertEqual("Cartões (continuação)" in all_items, n > 1)

    def test_muitas_horas_cabem_na_folha(self):
        d = data()
        d["ajustes"]["hora_on"] = True
        hj = date.today()
        d["horas"] = [{"id": f"h{k}", "data": hj.replace(day=1 + k % 28).isoformat(), "horas": 1} for k in range(60)]
        pgs = pdf_places(S.generate_charts_report_pdf(d, None, with_hours=True))
        self.assertLessEqual(max(t[1] for pg in pgs for t in pg if t[2] == 9), 595.28 - 50)
        all_items = [t[3] for pg in pgs for t in pg]
        self.assertEqual(all_items.count("1 h"), 60, "nenhum dia perdido")
        self.assertNotIn("Observação", all_items, "ninguém preencheu: a coluna sai")
        self.assertNotIn("Horário", all_items)
        self.assertEqual(sum(1 for t in all_items if t.startswith("Total: 60 h")), 1)

    def test_a_largura_que_o_app_pede(self):
        d = data()
        for wid, w in (("254", 254), ("604", 604), ("20", 200), ("99999", 1600), ("x", 360), (None, 360)):
            h = S.generate_charts_report(d, "claro", part=True, wid=wid).decode()
            self.assertIn(f'viewBox="0 0 {w} 170"', h, wid)
            self.assertIn(f'max-width:{w}px', h)
            letters = {t for s in re.findall(r'<svg class="chart-figure".*?</svg>', h, re.S) for t in re.findall(r'<text [^>]*font-size="(\d+)"', s)}
            self.assertEqual(letters, {"12", "13"}, "a letra, 12 (a do anel, 13)")


if __name__ == "__main__":
    unittest.main()
