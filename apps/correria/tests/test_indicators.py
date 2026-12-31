"""CorrerIA: o indicators.py (os números de todos os apps de uma vez, guardados 10 minutos, o que fica de fora e por quê), os cinco gráficos da
casa, o JSON da Conversa (até 20 KB), a ferramenta correria_indicadores_da_casa, a rota da tela e o quadro Saúde da casa. Apps de mentira; tudo
inventado (Ana, Beto, Carla, Davi; Banco Sol)."""
import json
import os
import unittest
from datetime import date
import unittest.mock as mock

from tests.base import temp_folder, free_port
from tests.test_rounds import RoundApp, Base as RBase, S, tool_def
from integrations import apps as A
from ai import ai_correria as ia
from services import indicators as I
from tests.base import BOARD as Q

IND_F = dict(tool_def("indicadores"), entrada={"type": "object", "properties": {"graficos": {"type": "boolean"}}, "additionalProperties": False})


def gerencia():
    return {"app": "gerencia", "em": "2026-12-14",
            "itens": [{"id": "renda_comprometida_pct", "titulo": "Renda comprometida", "valor": 74, "unidade": "%", "sinal": "ruim",
                       "detalhe": "74% da renda vai para fixos, parcelas e assinaturas"},
                      {"id": "saldo_previsto_mes", "titulo": "Fim do mês", "valor": -350, "unidade": "R$", "sinal": "ruim",
                       "detalhe": "vai faltar R$ 350 em dezembro"},
                      {"id": "cartao_uso_pct", "titulo": "Uso do limite do cartão", "valor": 45, "unidade": "%", "sinal": "bom",
                       "detalhe": "Banco Sol: 45% do limite"}],
            "mensal": [{"mes": "2026-09", "renda_comprometida_pct": 60, "poupanca_pct": 15, "mercado": 900, "farmacia": 120, "combustivel": 300},
                       {"mes": "2026-10", "renda_comprometida_pct": 62, "poupanca_pct": 12, "mercado": 950, "farmacia": 100, "combustivel": 320},
                       {"mes": "2026-11", "renda_comprometida_pct": 70, "poupanca_pct": 5, "mercado": 1000, "farmacia": 110, "combustivel": 310},
                       {"mes": "2026-12", "parcial": True, "renda_comprometida_pct": 74, "mercado": 1300, "farmacia": 40, "combustivel": 150}],
            "categorias": {"mercado": ["Mercado"]},
            "saldo_previsto": {"atrasado": 0, "dias": [{"dia": "2026-12-14", "saldo": 800}, {"dia": "2026-12-20", "saldo": -120}]},
            "graficos": [{"id": "renda_comprometida", "titulo": "Renda comprometida", "pergunta": "Quanto da renda vai embora", "sinal": "ruim",
                          "serie": [{"mes": "2026-11", "pct": 70}, {"mes": "2026-12", "pct": 74}]}]}


def cronologia():
    return {"app": "cronologia", "em": "2026-12-14",
            "itens": [{"id": "feito_esperado", "titulo": "Feito × esperado", "valor": 80, "unidade": "%", "sinal": "neutro", "detalhe": "40 de 50"},
                      {"id": "rotinas_atrasadas", "titulo": "Rotinas atrasadas", "valor": 2, "unidade": "itens", "sinal": "ruim", "detalhe": "Regar, Lixo"},
                      {"id": "contas_14_dias", "titulo": "Contas nos próximos 14 dias", "valor": 3, "unidade": "itens", "sinal": "neutro",
                       "detalhe": "Luz, Água, Internet"}],
            "mensal": [{"mes": "2026-10", "feito_esperado": 90, "doses_esquecidas": 1},
                       {"mes": "2026-11", "feito_esperado": 80, "doses_esquecidas": 4},
                       {"mes": "2026-12", "parcial": True, "feito_esperado": 85, "doses_esquecidas": 0}],
            "pessoas": {"Ana": {"feitas_30_dias": 30, "pontos_30_dias": 120}, "Beto": {"feitas_30_dias": 6, "pontos_30_dias": 20}},
            "graficos": [{"id": "quem_faz", "titulo": "Quem faz", "pergunta": "Quem fez o quê", "sinal": "neutro",
                          "serie": [{"pessoa": "Ana", "feitas": 30}, {"pessoa": "Beto", "feitas": 6}]}]}


def odisseia():
    return {"app": "odisseia", "em": "2026-12-14",
            "itens": [{"id": "fila", "titulo": "Na fila", "valor": 12, "unidade": "itens", "sinal": "neutro", "detalhe": "8 filmes, 4 séries"},
                      {"id": "parados", "titulo": "Parados", "valor": 0, "unidade": "itens", "sinal": "bom", "detalhe": ""}],
            "mensal": [], "pessoas": {"Carla": {"fila": 4, "em_andamento": 2}, "Davi": {"fila": 3}}}


class TestClear(unittest.TestCase):
    def test_so_o_formato_do_contrato(self):
        app = {"app": "gerencia", "nome": "GerencIA"}
        self.assertIsNone(I.clear("texto", app))
        r = I.clear({"em": "2026-12-14", "itens": [{"id": "ok_1", "titulo": "Ok", "valor": True, "sinal": "pessimo"}, {"id": "com espaço"}, "x",
                                                     {"id": "sem_titulo", "valor": 2.5}],
                      "mensal": [{"mes": "2026-11", "a": 1, "b": "x", "c d": 2}, {"mes": "nov"}, "x"],
                      "pessoas": {"Ana": {"feitas_30_dias": 3, "nome": "x"}, "Beto": {"nome": "y"}, "Carla": 5},
                      "graficos": [{"id": "g", "serie": list(range(40)), "sinal": "bom"}, {"id": "sem_serie"}],
                      "saldo_previsto": {"dias": [{"dia": "2026-12-15", "saldo": 10}, {"dia": "x", "saldo": "?"}]}}, app)
        self.assertEqual(r["itens"], [{"id": "ok_1", "titulo": "Ok", "valor": None, "unidade": "", "sinal": "neutro", "detalhe": ""},
                                      {"id": "sem_titulo", "titulo": "Sem titulo", "valor": 2.5, "unidade": "", "sinal": "neutro", "detalhe": ""}])
        self.assertEqual(r["mensal"], [{"mes": "2026-11", "a": 1}])
        self.assertEqual(r["pessoas"], {"Ana": {"feitas_30_dias": 3}})
        self.assertEqual([len(g["serie"]) for g in r["graficos"]], [24], "no máximo 24 pontos")
        self.assertEqual(r["saldo_previsto"], [{"dia": "2026-12-15", "saldo": 10}])
        self.assertEqual((r["app"], r["nome"]), ("gerencia", "GerencIA"))

    def test_artigos(self):
        self.assertEqual(I.o_app({"app": "cronologia", "nome": "CronologIA"}, True), "O CronologIA")  # «o» para os oito
        self.assertEqual(I.no_app({"app": "cronologia", "nome": "CronologIA"}), "no CronologIA")
        self.assertEqual(I.no_app({"app": "gerencia", "nome": "GerencIA"}), "no GerencIA")
        self.assertEqual((I._fmt(-1234.4, "R$"), I._fmt(7.5, "%"), I._fmt(74.0, "%"), I._fmt(None), I._fmt(1234.56)),
                         ("−R$ 1.234", "7,5%", "74%", "—", "1.234,6"))
        self.assertEqual(I._month_name("2026-13"), "2026-13")


class TestHomeCharts(unittest.TestCase):
    def apps(self):
        return [I.clear(gerencia(), {"app": "gerencia", "nome": "GerencIA"}), I.clear(cronologia(), {"app": "cronologia", "nome": "CronologIA"}),
                I.clear(odisseia(), {"app": "odisseia", "nome": "OdisseIA"})]

    def test_saude_da_casa(self):
        g = I.health(self.apps())
        self.assertEqual((g["nota"], g["sinal"]), (62, "neutro"), "3 ruins de 8")
        self.assertEqual(g["frase"], "3 números pedem atenção, 2 no GerencIA.")
        self.assertEqual([(x["nome"], x["ruins"], x["total"]) for x in g["apps"]], [("GerencIA", 2, 3), ("CronologIA", 1, 3), ("OdisseIA", 0, 2)])
        self.assertEqual([(x["titulo"], x["valor"]) for x in g["linhas"]], [("Renda comprometida", "74%"), ("Fim do mês", "−R$ 350"), ("Rotinas atrasadas", "2")])
        self.assertEqual(g["abrir"], "gerencia")
        bom = I.health([I.clear(odisseia(), {"app": "odisseia", "nome": "OdisseIA"})])
        self.assertEqual((bom["nota"], bom["sinal"], bom["frase"], bom["linhas"]), (100, "bom", "Nada pede atenção agora.", []))
        self.assertNotIn("abrir", bom)
        self.assertIsNone(I.health([]))
        one = I.health([{"app": "cronologia", "nome": "CronologIA", "itens": [{"id": "x", "titulo": "X", "valor": 1, "unidade": "", "sinal": "ruim", "detalhe": ""}]}])
        self.assertEqual((one["sinal"], one["frase"]), ("ruim", "1 número pede atenção, no CronologIA."))
        so = I.health([I.clear(gerencia(), {"app": "gerencia", "nome": "GerencIA"})])
        self.assertEqual(so["frase"], "2 números pedem atenção, todos no GerencIA.")

    def test_1_127_os_de_7_dias_e_a_fila_de_cada_um(self):
        """O O que acaba lê também os `*_7_dias` (os compromissos da CronologIA 1.195.0, os lembretes do MemorIA 1.107.0); a Carga por pessoa diz os
        títulos do pessoas do ResolvIA 2.162.0 (feitas_30_dias, abertas, atrasadas) e quem tem atrasadas."""
        c = cronologia()
        c["itens"].append({"id": "compromissos_7_dias", "titulo": "Compromissos em 7 dias", "valor": 4, "unidade": "itens", "sinal": "neutro", "detalhe": "Dentista"})
        m = {"app": "memoria", "em": "2026-12-14", "itens": [{"id": "lembretes_7_dias", "titulo": "Lembretes em 7 dias", "valor": 2, "unidade": "itens",
                                                               "sinal": "neutro", "detalhe": ""}, {"id": "x_17_dias", "titulo": "Outro", "valor": 9, "unidade": "", "sinal": "ruim"}],
             "mensal": []}
        g = I.runs_out([I.clear(c, {"app": "cronologia", "nome": "CronologIA"}), I.clear(m, {"app": "memoria", "nome": "MemorIA"})])
        self.assertEqual([x["titulo"] for x in g["linhas"]], ["Contas nos próximos 14 dias", "Compromissos em 7 dias", "Lembretes em 7 dias"])
        self.assertIsNotNone(I.runs_out([I.clear(m, {"app": "memoria", "nome": "MemorIA"})]), "só os de 7 dias já são fonte")
        self.assertIn("memoria", next(x for x in I.HOME if x[0] == "acaba_14_dias")[3])
        r = {"app": "resolvia", "em": "2026-12-14", "itens": [], "mensal": [],
             "pessoas": {"Ana": {"feitas_30_dias": 10, "abertas": 4, "atrasadas": 2}, "Beto": {"feitas_30_dias": 9, "abertas": 3, "atrasadas": 0},
                         "Carla": {"pendentes": 1, "atrasados": 1}}}
        g = I.workload([I.clear(r, {"app": "resolvia", "nome": "ResolvIA"})])
        ana = next(p for p in g["pessoas"] if p["nome"] == "Ana")
        self.assertEqual([(x["titulo"], x["valor"]) for x in ana["numeros"]], [("Feitas em 30 dias", 10), ("Abertas", 4), ("Atrasadas", 2)])
        self.assertEqual(ana["atrasadas"], 2)
        self.assertNotIn("atrasadas", next(p for p in g["pessoas"] if p["nome"] == "Beto"), "sem atrasadas, sem a marca")
        self.assertEqual(next(p for p in g["pessoas"] if p["nome"] == "Carla")["atrasadas"], 1, "o ResolvIA de antes (atrasados)")
        self.assertEqual(g["frase"], "O que foi feito em 30 dias está dividido: quem mais fez, Ana, ficou com 53%. Atrasadas: Ana (2), Carla (1).")
        self.assertEqual(g["sinal"], "neutro", "dividido, mas com atrasadas: nem bom nem ruim")
        r["pessoas"] = {"Ana": {"feitas_30_dias": 10, "atrasadas": 1}, "Beto": {"feitas_30_dias": 1}}
        self.assertEqual(I.workload([I.clear(r, {"app": "resolvia", "nome": "ResolvIA"})])["sinal"], "ruim", "a carga ruim continua ruim")

    def test_1_158_as_mesmas_palavras_uma_vez_so(self):
        """A Carga por pessoa diz o prazo uma vez, soma o mesmo número de dois apps e concorda com o 1; os apps que precisam de atualização (e os que
        não responderam) vão numa linha só, também para a IA, que ganha a nota da casa."""
        r = {"app": "resolvia", "em": "2026-12-14", "itens": [], "mensal": [], "pessoas": {
            "Ana": {"feitas_30_dias": 10, "abertas": 4, "atrasadas": 1}, "Beto": {"feitas_30_dias": 1}, "Eva": {"concluidas_semana": 3, "pendentes": 1}}}
        c = cronologia()
        c["pessoas"]["Beto"] = {"pontos_30_dias": 1234}
        g = I.workload([I.clear(c, {"app": "cronologia", "nome": "CronologIA"}), I.clear(r, {"app": "resolvia", "nome": "ResolvIA"})])
        self.assertEqual({p["nome"]: p["texto"] for p in g["pessoas"]}, {
            "Ana": "4 abertas e 1 atrasada. Em 30 dias: 40 feitas e 120 pontos.", "Beto": "Em 30 dias: 1.234 pontos e 1 feita.",
            "Eva": "1 pendente. Na semana: 3 concluídas."})
        missing = lambda app, name, **k: {"app": app, "nome": name, **k, "porque": f"O {name} diz por quê."}  # noqa: E731
        stale_list = [missing("economia", "EconomIA", velho=True), missing("memoria", "MemorIA", velho=True), missing("resolvia", "ResolvIA", velho=True)]
        muted_list = [missing("gerencia", "GerencIA", mudo=True), missing("odisseia", "OdisseIA", mudo=True)]
        self.assertEqual(I.whys(stale_list + muted_list + [missing("inventario", "InventarIA")]),
                         ["Atualize EconomIA, MemorIA e ResolvIA para ver os números deles.", "GerencIA e OdisseIA não responderam agora.", "O InventarIA diz por quê."])
        self.assertEqual(I.whys(stale_list[:1] + muted_list[:1]), ["O EconomIA diz por quê.", "O GerencIA diz por quê."], "um só: a frase dele")
        health = I.screen({"apps": self.apps(), "faltam": stale_list})[0]
        self.assertEqual(health["faltam"], ["Atualize EconomIA, MemorIA e ResolvIA para ver os números deles."])

    def test_1_127_o_gasto_e_a_receita_do_gerencia(self):
        """O GerencIA 1.168.0 manda no mensal o gasto_total e a receita_total: o gasto total entra no Orçamento × realizado; a receita que caiu
        piorou (mais é melhor), em reais; os títulos dos ids novos."""
        g = gerencia()
        for m, gt, rt in zip(g["mensal"], (3000, 3100, 3200, 4100), (5000, 5000, 4000, 1000)):
            m.update(gasto_total=gt, receita_total=rt)
        a = I.clear(g, {"app": "gerencia", "nome": "GerencIA"})
        o = {x["id"]: x for x in I.budget([a])["linhas"]}
        self.assertEqual((o["gasto_total"]["titulo"], o["gasto_total"]["texto_realizado"], o["gasto_total"]["texto_orcamento"], o["gasto_total"]["acima"]),
                         ("Gasto total", "R$ 4.100", "R$ 3.100", True))
        p = {x["id"]: x for x in I.got_worse([a])["linhas"]}
        self.assertEqual((p["receita_total"]["titulo"], p["receita_total"]["antes"], p["receita_total"]["agora"]), ("Receita total", "R$ 5.000", "R$ 4.000"))
        self.assertNotIn("gasto_total", p, "o gasto total fica no Orçamento × realizado")
        for m in g["mensal"]:
            m["receita_total"] = 6000 if m["mes"] == "2026-11" else 5000
        self.assertNotIn("receita_total", {x["id"] for x in I.got_worse([I.clear(g, {"app": "gerencia", "nome": "GerencIA"})])["linhas"]}, "a receita que subiu não piorou")
        self.assertEqual([I.title_of(i) for i in ("contas_14_dias", "assinaturas_mes", "gasto_total", "receita_total")],
                         ["Contas nos próximos 14 dias", "Assinaturas no mês", "Gasto total", "Receita total"])

    def test_1_127_as_garantias_e_o_consumo_do_inventaria(self):
        """O InventarIA 1.182.0 manda as garantias que acabam em 30 dias (no O que acaba, e a frase diz 30 dias) e o consumo_mes, uma contagem de
        consumíveis (nunca em reais); subir qualquer um é piorar."""
        inv = {"app": "inventario", "em": "2026-12-14",
               "itens": [{"id": "garantias_30_dias", "titulo": "Garantias que acabam em 30 dias", "valor": 1, "unidade": "garantias", "sinal": "ruim",
                          "detalhe": "Geladeira Exemplo"},
                         {"id": "garantias_90_dias", "titulo": "Garantias que acabam em 90 dias", "valor": 3, "unidade": "garantias", "sinal": "neutro"},
                         {"id": "consumo_mes", "titulo": "Consumíveis comprados este mês", "valor": 14, "unidade": "consumíveis", "sinal": "ruim"},
                         {"id": "feitas_30_dias", "titulo": "Feitas", "valor": 9, "unidade": "", "sinal": "bom"}],
               "mensal": [{"mes": "2026-10", "consumo_mes": 8, "garantias_30_dias": 0}, {"mes": "2026-11", "consumo_mes": 12, "garantias_30_dias": 2},
                          {"mes": "2026-12", "parcial": True, "consumo_mes": 14}]}
        a = I.clear(inv, {"app": "inventario", "nome": "InventarIA"})
        g = I.runs_out([a])
        self.assertEqual([(x["titulo"], x["valor"]) for x in g["linhas"]], [("Garantias que acabam em 30 dias", "1")],
                         "o de 90 dias e o feitas_30_dias (mais é melhor) ficam de fora")
        self.assertEqual(g["frase"], "1 coisa acontece nos próximos 30 dias.")
        a["itens"][0]["valor"] = 0
        self.assertEqual(I.runs_out([a])["frase"], "Nada nos próximos 30 dias.")
        c = I.clear(cronologia(), {"app": "cronologia", "nome": "CronologIA"})
        self.assertEqual(I.runs_out([c, a])["frase"], "1 coisa acontece nos próximos 14 dias.", "a garantia em zero: só os 14 dias")
        p = {x["id"]: x for x in I.got_worse([a])["linhas"]}
        self.assertEqual((p["consumo_mes"]["antes"], p["consumo_mes"]["agora"]), ("8", "12"), "uma contagem, sem R$")
        self.assertEqual(p["garantias_30_dias"]["titulo"], "Garantias que acabam em 30 dias")
        self.assertEqual((I.title_of("consumo_mes"), I.title_of("garantias_30_dias")), ("Consumíveis comprados no mês", "Garantias que acabam em 30 dias"))
        self.assertNotIn("consumo_mes", {i for i, _ in I.EXPENSES}, "não entra no Orçamento × realizado")

    def test_carga_por_pessoa(self):
        g = I.workload(self.apps())
        self.assertEqual(g["sinal"], "ruim")
        self.assertEqual(g["frase"], "Ana fez 83% do que foi feito em 30 dias: dá para dividir melhor.")
        self.assertEqual([p["nome"] for p in g["pessoas"]], ["Ana", "Beto", "Carla", "Davi"])
        self.assertEqual(g["pessoas"][2]["numeros"], [{"app": "odisseia", "nome": "OdisseIA", "id": "fila", "titulo": "Na fila", "valor": 4},
                                                      {"app": "odisseia", "nome": "OdisseIA", "id": "em_andamento", "titulo": "Em andamento", "valor": 2}])
        c = cronologia()
        c["pessoas"]["Beto"]["feitas_30_dias"] = 25
        g = I.workload([I.clear(c, {"app": "cronologia", "nome": "CronologIA"})])
        self.assertEqual((g["sinal"], g["frase"]), ("bom", "O que foi feito em 30 dias está dividido: quem mais fez, Ana, ficou com 55%."))
        g = I.workload([I.clear(odisseia(), {"app": "odisseia", "nome": "OdisseIA"})])
        self.assertEqual((g["sinal"], g["frase"]), ("neutro", "Quem faz o quê nos módulos."))
        self.assertIsNone(I.workload([I.clear(gerencia(), {"app": "gerencia", "nome": "GerencIA"})]))

    def test_o_que_piorou(self):
        g = I.got_worse(self.apps())
        self.assertEqual(g["frase"], "4 números pioraram em novembro contra o mês anterior.")
        self.assertEqual([(x["nome"], x["titulo"], x["antes"], x["agora"]) for x in g["linhas"]],
                         [("GerencIA", "Renda comprometida", "62%", "70%"), ("GerencIA", "Quanto sobrou", "12%", "5%"),
                          ("CronologIA", "Feito × esperado", "90%", "80%"), ("CronologIA", "Doses esquecidas", "1", "4")])
        self.assertEqual((g["sinal"], g["abrir"]), ("ruim", "gerencia"))
        c = cronologia()
        c["mensal"][1].update(feito_esperado=88, doses_esquecidas=1)  # menos de 5 pontos; nada mudou
        g = I.got_worse([I.clear(c, {"app": "cronologia", "nome": "CronologIA"})])
        self.assertEqual((g["sinal"], g["frase"], g["linhas"]), ("bom", "Nada piorou no último mês contra o anterior.", []))
        self.assertIsNone(I.got_worse([I.clear(odisseia(), {"app": "odisseia", "nome": "OdisseIA"})]), "sem 2 meses fechados")
        # Ver mais ou menos num mês não é pior, e a economia que cresceu (EconomIA) entrava como piora
        months = lambda *ms: [{"mes": f"2026-{10 + n}", **m} for n, m in enumerate(ms)]  # noqa: E731
        o = I.clear({"app": "odisseia", "em": "2026-12-14", "itens": [], "mensal": months({"entraram": 2, "concluidos": 9, "episodios": 4, "paginas": 10},
                                                                                          {"entraram": 9, "concluidos": 2, "episodios": 40, "paginas": 300}, {"parcial": True})},
                     {"app": "odisseia", "nome": "OdisseIA"})
        self.assertEqual(I.got_worse([o])["linhas"], [])
        e = lambda a, b: [x["titulo"] for x in I.got_worse([I.clear({"app": "economia", "em": "2026-12-14", "itens": [  # noqa: E731
            {"id": "economia", "titulo": "Economia de verdade (3 meses)", "valor": 90, "unidade": "R$"}], "mensal": months({"economia": a}, {"economia": b}, {"parcial": True})},
            {"app": "economia", "nome": "EconomIA"})])["linhas"]]
        self.assertEqual((e(40, 90), e(90, 40)), ([], ["Economia de verdade (3 meses)"]))
        # As edições que caíram na MemorIA não entram; sozinha, ela nem conta como fonte
        m = {"app": "memoria", "em": "2026-12-14", "itens": [{"id": "edicoes", "titulo": "Edições", "valor": 1, "unidade": ""}],
             "mensal": [{"mes": "2026-10", "edicoes": 7, "checks_feitos": 9}, {"mes": "2026-11", "edicoes": 1, "checks_feitos": 2},
                        {"mes": "2026-12", "parcial": True, "edicoes": 0}]}
        mem = I.clear(m, {"app": "memoria", "nome": "MemorIA"})
        self.assertIsNone(I.got_worse([mem]))
        self.assertEqual(I.got_worse(self.apps() + [mem])["linhas"], I.got_worse(self.apps())["linhas"])

    def test_orcamento_x_realizado(self):
        g = I.budget(self.apps())
        self.assertEqual([(x["titulo"], x["texto_realizado"], x["texto_orcamento"], x["acima"]) for x in g["linhas"]],
                         [("Mercado", "R$ 1.300", "R$ 950", True), ("Farmácia", "R$ 40", "R$ 110", False), ("Combustível", "R$ 150", "R$ 310", False)])
        self.assertEqual(g["frase"], "Mercado já passou da média dos 3 meses até hoje: R$ 1.300 de R$ 950.")
        self.assertEqual((g["sinal"], g["abrir"]), ("ruim", "gerencia"))
        d = gerencia()
        d["mensal"][-1].update(mercado=500, parcial=False)
        echo = {"app": "economia", "nome": "EconomIA", "itens": [], "mensal": [{"mes": "2026-12", "mercado": 480}]}
        g = I.budget([I.clear(d, {"app": "gerencia", "nome": "GerencIA"}), echo])
        self.assertEqual((g["sinal"], g["frase"]), ("bom", "Os gastos de dezembro estão dentro da média dos 3 meses."))
        self.assertEqual(g["linhas"][0]["outros"], [{"nome": "EconomIA", "valor": "R$ 480"}])
        d["mensal"] = [{"mes": "2026-12", "parcial": True, "mercado": 10}]
        self.assertIsNone(I.budget([I.clear(d, {"app": "gerencia", "nome": "GerencIA"})]), "sem mês fechado")
        self.assertIsNone(I.budget(self.apps()[1:]), "sem o GerencIA")

    def test_o_que_acaba_em_14_dias(self):
        g = I.runs_out(self.apps())
        self.assertEqual([(x["nome"], x["titulo"], x["valor"], x["detalhe"]) for x in g["linhas"]],
                         [("GerencIA", "Caixa negativo", "−R$ 120", "no dia 20/12"), ("CronologIA", "Contas nos próximos 14 dias", "3", "Luz, Água, Internet")])
        self.assertEqual((g["sinal"], g["frase"], g["abrir"]), ("ruim", "2 coisas acontecem nos próximos 14 dias.", "gerencia"))
        c = cronologia()
        c["itens"][2]["valor"] = 0
        g = I.runs_out([I.clear(c, {"app": "cronologia", "nome": "CronologIA"})])
        self.assertEqual((g["sinal"], g["frase"]), ("bom", "Nada nos próximos 14 dias."))
        c["itens"][2]["valor"] = 1
        g = I.runs_out([I.clear(c, {"app": "cronologia", "nome": "CronologIA"})])
        self.assertEqual((g["sinal"], g["frase"]), ("neutro", "1 coisa acontece nos próximos 14 dias."))
        self.assertIsNone(I.runs_out([I.clear(odisseia(), {"app": "odisseia", "nome": "OdisseIA"})]))

    def test_a_tela_diz_por_que_falta(self):
        t = {"apps": self.apps()[1:2], "faltam": [{"app": "inventario", "nome": "InventarIA", "porque": "Atualize o InventarIA para ver os números dele."}]}
        gs = I.screen(t, {"cronologia": ("/app/a1_cronologia", "CronologIA")})
        self.assertEqual([g["id"] for g in gs], ["saude_da_casa", "carga_por_pessoa", "o_que_piorou", "acaba_14_dias"], "sem o GerencIA, sem o orçamento")
        self.assertEqual(gs[0]["faltam"], ["Atualize o InventarIA para ver os números dele."])
        self.assertEqual(gs[0]["link"], {"href": "/app/a1_cronologia", "texto": "Abrir o CronologIA"})
        self.assertEqual(gs[3]["faltam"], ["Atualize o InventarIA para ver os números dele."])
        t = {"apps": [], "faltam": [{"app": "inventario", "nome": "InventarIA", "velho": True, "porque": "Atualize o InventarIA para ver os números dele."},
                                    {"app": "cronologia", "nome": "CronologIA", "porque": "O CronologIA não respondeu agora."}]}
        self.assertEqual(I.screen(t), [{"id": "graficos_da_casa", "titulo": "Gráficos da casa", "sinal": "neutro",
                                      "vazio": ["Atualize o InventarIA para ver os números dele."]}],
                         "nenhum app manda os números: um cartão só, com os que precisam de atualização")
        self.assertEqual(I.screen({"apps": [], "faltam": t["faltam"][1:]}), [], "só fora do ar: nenhum cartão (o Hoje nos apps já diz)")
        t = {"apps": [I.clear(gerencia(), {"app": "gerencia", "nome": "GerencIA"})],
             "faltam": [{"app": "inventario", "nome": "InventarIA", "porque": "Atualize o InventarIA para ver os números dele."}]}
        gs = I.screen(t)
        self.assertEqual([(g["id"], g.get("vazio")) for g in gs], [("saude_da_casa", None), ("o_que_piorou", None), ("orcamento_realizado", None),
                                                                   ("acaba_14_dias", None)])
        t["apps"][0]["mensal"] = t["apps"][0]["mensal"][-1:]
        t["apps"][0].pop("saldo_previsto")
        gs = I.screen(t)
        self.assertEqual([(g["id"], g.get("vazio")) for g in gs],
                         [("saude_da_casa", None), ("o_que_piorou", ["O gráfico aparece com 2 meses fechados de histórico.",
                                                                     "Atualize o InventarIA para ver os números dele."]),
                          ("orcamento_realizado", ["O gráfico aparece com um mês fechado de gastos de mercado, farmácia ou combustível no GerencIA."]),
                          ("acaba_14_dias", ["Os módulos não mandam o que acontece nos próximos dias.",
                                             "Atualize o InventarIA para ver os números dele."])])
        t = {"apps": [I.clear(odisseia(), {"app": "odisseia", "nome": "OdisseIA"})], "faltam": []}
        self.assertEqual([(g["id"], g.get("vazio")) for g in I.screen(t)],
                         [("saude_da_casa", None), ("carga_por_pessoa", None),
                          ("o_que_piorou", ["O gráfico aparece com 2 meses fechados de histórico."])])
        self.assertEqual(I.screen({"apps": [], "faltam": []}), [])


class TestMonthSummary(unittest.TestCase):
    """O documento «Casa — Resumo de novembro de 2026» levava o JSON dos apps («feito_esperado: None», «id: rotinas_atrasadas», «sinal: ruim»), e o
    app sem o mês entrava com os números de hoje sem dizer que eram de hoje."""
    TODAY = date(2026, 12, 14)

    def text(self, r, month="2026-11"):
        return I.as_text(I.clear(r, {"app": r["app"], "nome": r["app"]}), month, self.TODAY)

    def test_em_frases_com_o_nome_e_a_unidade(self):
        self.assertEqual(self.text(gerencia()), "\n\n".join([
            "### Em novembro",
            "- Renda comprometida: 70%\n- Quanto sobrou: 5%\n- Mercado: R$ 1.000\n- Farmácia: R$ 110\n- Combustível: R$ 310",
            "### No dia 14/12/2026",
            ("- Renda comprometida: 74% (74% da renda vai para fixos, parcelas e assinaturas)\n- Fim do mês: −R$ 350 (vai faltar R$ 350 em dezembro)\n"
            "- Uso do limite do cartão: 45% (Banco Sol: 45% do limite)\n- Saldo em caixa previsto: R$ 800 em 14/12/2026; −R$ 120 em 20/12/2026"),
            "### Nos meses de antes",
            ("- Setembro de 2026 · Renda comprometida: 60% · Quanto sobrou: 15% · Mercado: R$ 900 · Farmácia: R$ 120 · Combustível: R$ 300\n"
            "- Outubro de 2026 · Renda comprometida: 62% · Quanto sobrou: 12% · Mercado: R$ 950 · Farmácia: R$ 100 · Combustível: R$ 320")]))
        self.assertIn("- Ana: Em 30 dias: 30 feitas e 120 pontos.\n- Beto: Em 30 dias: 6 feitas e 20 pontos.", self.text(cronologia()))

    def test_o_app_sem_o_mes_diz_o_dia(self):
        """O MemorIA, o OdisseIA e o ResolvIA acabaram de chegar: só o mês de agora, que não entra; os números são do dia."""
        r = {"app": "memoria", "itens": [{"id": "edicoes_semana", "titulo": "Folhas escritas ou mudadas em 7 dias", "valor": 13, "unidade": "folhas",
                                          "sinal": "bom", "detalhe": "nos 7 dias de antes, 0"}],
             "mensal": [{"mes": "2026-12", "parcial": True, "edicoes": 13}]}
        self.assertEqual(self.text(r), "### No dia 14/12/2026\n\n- Folhas escritas ou mudadas em 7 dias: 13 (nos 7 dias de antes, 0)")

    def test_o_numero_do_mes_nao_fala_dos_30_dias(self):
        """O título é o do número de agora: num mês que passou, sem os «(30 dias)», «este mês» e «na semana»; o que veio sem valor, fora."""
        r = {"app": "cronologia", "itens": [
                {"id": "feito_esperado", "titulo": "Rotinas e manutenções feitas (30 dias)", "valor": 0, "unidade": "%", "sinal": "ruim", "detalhe": "0 de 40"},
                {"id": "consumo_mes", "titulo": "Consumíveis comprados este mês", "valor": 3, "unidade": "consumíveis"},
                {"id": "criadas_semana", "titulo": "Criadas na semana", "valor": 6, "unidade": "itens"},
                {"id": "assinaturas_mes", "titulo": "Assinaturas do mês", "valor": 39.9, "unidade": "R$", "detalhe": "Streaming R$ 39,90"},
                {"id": "sem_numero", "titulo": "Nota da loja", "valor": None, "detalhe": "sem compras"}, {"id": "vazio", "titulo": "Vazio", "valor": None}],
             "mensal": [{"mes": "2026-10", "feito_esperado": None},
                        {"mes": "2026-11", "feito_esperado": 80, "consumo_mes": 2, "criadas_semana": 10.5, "gasto_total": 2623.23, "petshop": 80,
                         "concluidos": 4, "episodios": 9, "folhas_novas": 1}]}
        self.assertEqual(self.text(r), "\n\n".join([
            "### Em novembro",
            ("- Rotinas e manutenções feitas: 80%\n- Consumíveis comprados no mês: 2\n- Criadas por semana: 10,5\n- Gasto total: R$ 2.623,23\n"
            "- Pet shop: R$ 80\n- Concluídos: 4\n- Episódios vistos: 9\n- Folhas novas: 1"),
            "### No dia 14/12/2026",
            ("- Rotinas e manutenções feitas (30 dias): 0% (0 de 40)\n- Consumíveis comprados este mês: 3\n- Criadas na semana: 6\n"
            "- Assinaturas do mês: R$ 39,90 (Streaming R$ 39,90)\n- Nota da loja: sem compras")]))
        self.assertEqual(self.text({"app": "odisseia", "itens": [], "mensal": []}), "", "sem número nenhum: nada a dizer")
        # o Gemini Notebook tira a linha que fala de telefone: a conta do telefone vai na linha dela, e o total fica
        r = {"app": "gerencia", "itens": [{"id": "contas_14_dias", "titulo": "Contas em 14 dias", "valor": 330, "unidade": "R$", "detalhe": "Telefone 30/12 R$ 120, Água 31/12 R$ 210"}]}
        self.assertEqual(self.text(r), "### No dia 14/12/2026\n\n- Contas em 14 dias: R$ 330\n  - Telefone 30/12 R$ 120, Água 31/12 R$ 210")

    def test_a_virada_do_ano(self):
        r = {"app": "gerencia", "itens": [], "mensal": [{"mes": "2025-12", "mercado": 5}, {"mes": "2026-11", "mercado": 7}, {"mes": "2026-12", "mercado": 9},
                                                        {"mes": "2027-01", "parcial": True, "mercado": 1}]}
        self.assertEqual(I.as_text(I.clear(r, {"app": "gerencia", "nome": "GerencIA"}), "2026-12", date(2027, 1, 1)),
                         "### Em dezembro\n\n- Mercado: R$ 9\n\n### Nos meses de antes\n\n- Dezembro de 2025 · Mercado: R$ 5\n- Novembro de 2026 · Mercado: R$ 7")


class TestIndicators(unittest.TestCase):
    def setUp(self):
        self.share = temp_folder(self)
        self.apps = A.Apps(self.share, print, cache=0)
        self.t = [1000.0]
        self.ind = I.Indicators(self.apps, lambda *a: None, now=lambda: self.t[0])

    def enable(self, app, name, item_list, responses, features=None):
        a = RoundApp(name, item_list, responses)
        self.addCleanup(a.close)
        a.publish(self.share, app, features=features)
        return a

    def test_todos_de_uma_vez_e_quem_falta(self):
        g = self.enable("gerencia", "GerencIA", [IND_F, tool_def("resumo")], {"indicadores": gerencia()})
        self.enable("cronologia", "CronologIA", [IND_F], {"indicadores": cronologia()})
        self.enable("inventario", "InventarIA", [tool_def("resumo")], {})
        self.enable("memoria", "MemorIA", [IND_F], {"indicadores": "isto não é JSON"})
        t = self.ind.all_items()
        self.assertEqual([a["app"] for a in t["apps"]], ["cronologia", "gerencia"])
        self.assertEqual(sorted(f["porque"] for f in t["faltam"]),
                         ["Atualize o InventarIA para ver os números dele.", "O MemorIA mandou os números num formato que não conheço."])
        self.assertEqual(g.done[-1]["argumentos"], {})
        self.assertEqual(g.done[-1]["cliente"], "CorrerIA")
        self.ind.all_items(charts=True)
        self.assertEqual(g.done[-1]["argumentos"], {"graficos": True}, "sem os gráficos guardados, pergunta de novo")
        n = len(g.done)
        self.ind.all_items()
        self.ind.all_items(charts=True)
        self.assertEqual(len(g.done), n, "guardado por 10 minutos (com os gráficos serve para sem)")
        self.t[0] += I.CACHE + 1
        self.ind.all_items()
        self.assertEqual(len(g.done), n + 1)
        self.ind.all_items(force=True)
        self.assertEqual(len(g.done), n + 2)

    def test_resolvia_memoria_e_economia_como_mandam(self):
        """O formato de verdade do ResolvIA 2.159.0 (lib/trends.js: as pessoas por nome, a unidade itens, o detalhe só quando há), do MemorIA
        1.104.0 (lib/graficos.js: dias, blocos, folhas; os meses sem o parcial) e do EconomIA 1.112.0 (graficos.py: R$ e R$/L). Os números são
        inventados."""
        rv = {"app": "resolvia", "em": "2026-12-14",
              "itens": [{"id": "pendentes", "titulo": "Pendentes", "valor": 12, "unidade": "itens", "sinal": "neutro"},
                        {"id": "atrasados", "titulo": "Atrasadas", "valor": 5, "unidade": "itens", "sinal": "ruim", "detalhe": "3 há 7 dias"},
                        {"id": "vencem_hoje", "titulo": "Vencem hoje", "valor": 1, "unidade": "itens", "sinal": "neutro"},
                        {"id": "paradas_30d", "titulo": "Paradas há mais de 30 dias", "valor": 2, "unidade": "itens", "sinal": "ruim", "detalhe": "desde 02/10"},
                        {"id": "criadas_semana", "titulo": "Criadas na semana", "valor": 4, "unidade": "itens", "sinal": "neutro", "detalhe": "6 na semana anterior"},
                        {"id": "concluidas_semana", "titulo": "Concluídas na semana", "valor": 3, "unidade": "itens", "sinal": "ruim", "detalhe": "5 na semana anterior"}],
              "mensal": [{"mes": "2026-11", "atrasados": 3, "pendentes": 10, "criadas_semana": 5, "concluidas_semana": 4},
                         {"mes": "2026-12", "atrasados": 5, "pendentes": 12, "criadas_semana": 4, "concluidas_semana": 3}],
              "pessoas": {"Ana": {"concluidas_semana": 2, "pendentes": 4, "atrasados": 1}, "Beto": {"concluidas_semana": 1, "pendentes": 3, "atrasados": 0}}}
        mem = {"app": "memoria", "em": "2026-12-14",
               "itens": [{"id": "blocos_parados_60d", "titulo": "Blocos parados", "valor": 2, "unidade": "blocos", "sinal": "ruim", "detalhe": "Receitas, Viagens"},
                         {"id": "dias_sem_escrever", "titulo": "Dias sem escrever", "valor": 16, "unidade": "dias", "sinal": "ruim", "detalhe": ""},
                         {"id": "checklists_abertos_30d", "titulo": "Itens abertos há 30 dias", "valor": 0, "unidade": "itens", "sinal": "bom", "detalhe": ""},
                         {"id": "abrem_sem_escrita", "titulo": "Abrem sem escrita", "valor": 1, "unidade": "blocos", "sinal": "ruim", "detalhe": ""},
                         {"id": "edicoes_semana", "titulo": "Edições na semana", "valor": 3, "unidade": "folhas", "sinal": "bom", "detalhe": ""}],
               "mensal": [{"mes": "2026-11", "edicoes": 9, "folhas_novas": 2, "checks_feitos": 4}, {"mes": "2026-12", "edicoes": 3, "folhas_novas": 1}],
               "pessoas": {"Carla": {"edicoes_semana": 3, "edicoes_4_semanas": 11}}}
        echo = {"app": "economia", "em": "2026-12-14",
               "itens": [{"id": "gasto_mes", "titulo": "Gasto no mês", "valor": 812.4, "unidade": "R$", "sinal": "neutro", "detalhe": "R$ 812 até hoje"},
                         {"id": "hora_de_repor", "titulo": "Hora de repor", "valor": 3, "unidade": "itens", "sinal": "neutro", "detalhe": ""},
                         {"id": "gasolina", "titulo": "Gasolina", "valor": 6.19, "unidade": "R$/L", "sinal": "ruim", "detalhe": "subiu 4% no mês"}],
               "mensal": [{"mes": "2026-11", "gasto": 950.0}, {"mes": "2026-12", "gasto": 812.4}]}
        for app, name, data in (("resolvia", "ResolvIA", rv), ("memoria", "MemorIA", mem), ("economia", "EconomIA", echo)):
            self.enable(app, name, [IND_F, tool_def("resumo")], {"indicadores": data})
        t = self.ind.all_items()
        self.assertEqual(([a["app"] for a in t["apps"]], t["faltam"]), (["economia", "memoria", "resolvia"], []), "os três dão os números")
        by = {a["app"]: a for a in t["apps"]}
        self.assertEqual(by["resolvia"]["pessoas"]["Ana"], {"concluidas_semana": 2, "pendentes": 4, "atrasados": 1})
        self.assertEqual([x["id"] for x in by["memoria"]["itens"]][:2], ["blocos_parados_60d", "dias_sem_escrever"])
        self.assertEqual(I._fmt(by["economia"]["itens"][2]["valor"], by["economia"]["itens"][2]["unidade"]), "R$ 6,19/L")
        screen = I.screen(t)
        self.assertNotIn("atualize", json.dumps(screen, ensure_ascii=False))
        health = next(g for g in screen if g["id"] == "saude_da_casa")
        self.assertEqual([(a["app"], a["ruins"], a["total"]) for a in health["apps"]], [("economia", 1, 3), ("memoria", 3, 5), ("resolvia", 3, 6)])
        self.assertEqual([(x["nome"], x["titulo"], x["valor"]) for x in health["linhas"]][:2],
                         [("MemorIA", "Blocos parados", "2"), ("MemorIA", "Dias sem escrever", "16")])

    def test_o_que_esta_desligado_fica_de_fora(self):
        self.enable("gerencia", "GerencIA", [dict(IND_F, so_com="graficos")], {"indicadores": gerencia()}, features={"graficos": False})
        self.enable("cronologia", "CronologIA", [IND_F], {"indicadores": cronologia()}, features={"ia": False})
        self.enable("odisseia", "OdisseIA", [IND_F], {"indicadores": odisseia()})
        t = self.ind.all_items()
        self.assertEqual([a["app"] for a in t["apps"]], ["cronologia", "odisseia"], "o recurso desligado no app: fora")
        self.assertEqual(t["faltam"], [])
        j = self.ind.for_ai()
        self.assertEqual([a["app"] for a in j["apps"]], ["odisseia"], "o Usar IA desligado no app: fora da Conversa, na tela fica")

    def test_o_app_que_nao_responde(self):
        self.enable("gerencia", "GerencIA", [IND_F], {"indicadores": gerencia()})
        self.enable("cronologia", "CronologIA", [IND_F], {})  # 404 na ferramenta
        file = os.path.join(self.share, "gerencia", "correria.json")  # fora do ar: a lista das ferramentas não vem
        with open(file, encoding="utf-8") as f:
            d = json.load(f)
        with open(file, "w", encoding="utf-8") as f:
            json.dump(dict(d, url=f"http://127.0.0.1:{free_port()}"), f)
        t = self.ind.all_items()
        self.assertEqual(sorted(f["porque"] for f in t["faltam"]), ["O CronologIA não respondeu agora.", "O GerencIA não respondeu agora."])

    def test_sem_ferramentas_so_a_ia_do_app(self):
        a = RoundApp("ResolvIA", [], {})
        self.addCleanup(a.close)
        a.publish(self.share, "resolvia")
        with open(os.path.join(self.share, "resolvia", "correria.json"), encoding="utf-8") as f:
            d = json.load(f)
        d.pop("ferramentas")
        d["rota"] = "/api/ia"
        with open(os.path.join(self.share, "resolvia", "correria.json"), "w", encoding="utf-8") as f:
            json.dump(d, f)
        self.assertEqual(self.ind.all_items()["faltam"], [{"app": "resolvia", "nome": "ResolvIA", "velho": True, "porque": "Atualize o ResolvIA para ver os números dele."}])

    def test_para_ia_cabe_em_20_kb(self):
        big = gerencia()
        big["graficos"] = [{"id": f"g{i}", "titulo": f"Gráfico {i}", "pergunta": "Uma pergunta comprida " * 8, "sinal": "neutro",
                               "serie": [{"mes": f"2026-{m:02d}", "valor": 1000 + m, "outro": 2000 + m, "mais": 3000 + m} for m in range(1, 13)] * 2}
                              for i in range(12)]
        big["mensal"] = [dict({"mes": f"2026-{m:02d}"}, **{f"n{k}": k * m for k in range(15)}) for m in range(1, 13)]
        for app, name in (("gerencia", "GerencIA"), ("cronologia", "CronologIA"), ("odisseia", "OdisseIA"), ("inventario", "InventarIA"),
                          ("economia", "EconomIA"), ("resolvia", "ResolvIA"), ("memoria", "MemorIA")):
            self.enable(app, name, [IND_F], {"indicadores": dict(big, app=app)})
        j = self.ind.for_ai()
        txt = json.dumps(j, ensure_ascii=False, separators=(",", ":"))
        self.assertLessEqual(len(txt.encode()), I.MAX_IA)
        self.assertEqual(len(j["apps"]), 7)
        self.assertTrue(all(a["itens"] for a in j["apps"]), "os números de agora ficam sempre")
        self.assertIn("sinal: ruim, bom ou neutro", j["como_ler"])
        self.assertEqual(j["casa"][0]["id"], "saude_da_casa")
        # o corte é só no que vai para a IA: os números guardados, dos Gráficos e dos quadros, ficam inteiros
        kept = self.ind.all_items(charts=True)["apps"][0]
        self.assertEqual((len(kept["graficos"]), len(kept["graficos"][0]["serie"]), len(kept["mensal"])), (12, 24, 12))
        # o pior caso: nem sem os gráficos cabe; sem os meses, cabe
        j = I.compact({"apps": [{"itens": [], "mensal": [{"mes": "x", "n": "y" * 50}] * 12, "graficos": [{"serie": ["z" * 300] * 3}]}] * 30}, 4000)
        self.assertNotIn("mensal", j["apps"][0])
        self.assertNotIn("graficos", j["apps"][0])


class TestOnServer(RBase):
    def setUp(self):
        super().setUp()
        self.addCleanup(S.IND._stored.clear)
        S.IND._stored.clear()
        S._board_home.update(t=0.0, v=None, indo=False)

    def home_with_numbers(self):
        self.g = self.enable("gerencia", "GerencIA", [IND_F, tool_def("resumo")], {"indicadores": gerencia()})
        self.c = self.enable("cronologia", "CronologIA", [IND_F], {"indicadores": cronologia()})
        self.enable("inventario", "InventarIA", [tool_def("resumo")], {"resumo": "3 itens."})

    def test_a_ferramenta_da_conversa(self):
        self.home_with_numbers()
        f = next(f for f in S.TOOL_DEF.every_one() if f["id"] == "correria_indicadores_da_casa")
        for word in ("análise", "como estamos", "o que piorou", "resumo do mês"):
            self.assertIn(word, f["descricao"])
        self.assertEqual((f["grava"], f["max_resultado"]), (False, I.MAX_IA))
        txt, error = S.TOOL_DEF.use(f, {}, {"id": "u-ana", "nome": "Ana"}, "CorrerIA")
        self.assertFalse(error)
        j = json.loads(txt)
        self.assertEqual([a["app"] for a in j["apps"]], ["cronologia", "gerencia"])
        self.assertEqual(j["sem_os_numeros"], ["Atualize o InventarIA para ver os números dele."])
        self.assertEqual(self.g.done[-1]["argumentos"], {"graficos": True})
        self.assertLessEqual(len(txt.encode()), I.MAX_IA)
        self.assertEqual(ia.clipped(txt, f["max_resultado"]), txt, "a Conversa recebe tudo (até 20 KB)")
        self.assertTrue(ia.clipped("x" * 9000).endswith("chame de novo com um filtro ou um limite menor)"), "as outras, cortadas em 8000")
        # nenhum app com ferramentas: a ferramenta some (como as outras do CorrerIA)
        for a in ("gerencia", "cronologia", "inventario"):
            os.remove(os.path.join(S.SHARE_DIR, a, "correria.json"))
        S.APPS.item_list(force=True)
        self.assertNotIn("correria_indicadores_da_casa", [f["id"] for f in S.TOOL_DEF.every_one()])

    def test_os_graficos_da_casa_na_tela(self):
        self.home_with_numbers()
        with open(os.path.join(S.SHARE_DIR, "gerencia", "correria.json"), encoding="utf-8") as f:
            d = json.load(f)
        d["painel"] = "/app/a1b2_gerencia"
        with open(os.path.join(S.SHARE_DIR, "gerencia", "correria.json"), "w", encoding="utf-8") as f:
            json.dump(d, f)
        st, r = self.j("/api/casa/graficos")
        self.assertEqual(st, 200)
        self.assertEqual([g["id"] for g in r["graficos"]], ["saude_da_casa", "carga_por_pessoa", "o_que_piorou", "orcamento_realizado", "acaba_14_dias"])
        self.assertEqual(r["graficos"][0]["link"], {"href": "/app/a1b2_gerencia", "texto": "Abrir o GerencIA"})
        self.assertEqual(r["graficos"][0]["faltam"], ["Atualize o InventarIA para ver os números dele."])
        self.assertEqual(self.g.done[-1]["argumentos"], {}, "a tela não pede os gráficos dos apps")
        n = len(self.g.done)
        self.j("/api/casa/graficos")
        self.assertEqual(len(self.g.done), n, "guardado")
        self.j("/api/casa/graficos?novo=1")
        self.assertEqual(len(self.g.done), n + 1, "o Atualizar pergunta de novo")

    def test_com_um_app_fechado_nada_diz_que_esta_tudo_bem(self):
        """Com apps fechados, a Saúde da casa dizia «100 de 100» e «Nada pede atenção agora», e ficava assim por 10 minutos, com eles de volta. O
        desligado (sem o correria.json) e o que só precisa de atualização não contam."""
        nothing_val = lambda n: {"nome": n, "valor": "", "nada": True}  # noqa: E731
        self.enable("economia", "EconomIA", [IND_F], {"indicadores": {"app": "economia", "itens": [{"id": "a", "titulo": "Itens na lista", "valor": 3, "sinal": "bom"}], "mensal": []}})
        self.enable("inventario", "InventarIA", [tool_def("resumo")], {"resumo": "3 itens."})
        t = S.home_board(wait=True)
        self.assertEqual([f["app"] for f in t["faltam"]], ["inventario"], "este só precisa de atualização")
        view = lambda t: {"saude": Q._home_health(S.health_board())[1:], "piorou": Q._got_worse(t), "acaba": Q._runs_out(t), "orcamento": Q._budget(t)}  # noqa: E731
        self.assertEqual(view(t), {"saude": [nothing_val("Nada pede atenção agora")], "piorou": [nothing_val("Nada piorou no último mês")],
                                  "acaba": [nothing_val("Nada acaba nos próximos 14 dias")], "orcamento": [nothing_val("Sem os gastos dos meses no GerencIA")]})
        self.assertIn("Nada pede atenção agora.", [g.get("frase") for g in I.screen(t)])

        for app, name in (("gerencia", "GerencIA"), ("memoria", "MemorIA"), ("odisseia", "OdisseIA")):
            self.enable(app, name, [IND_F], {})
            file = os.path.join(S.SHARE_DIR, app, "correria.json")
            with open(file, encoding="utf-8") as f:
                d = json.load(f)
            d["url"] = f"http://127.0.0.1:{free_port()}"  # fechado
            with open(file, "w", encoding="utf-8") as f:
                json.dump(d, f)
        S.IND._stored.clear()
        S._board_home.update(t=0.0, v=None, indo=False)
        t = S.home_board(wait=True)
        all_items = nothing_val("GerencIA, MemorIA e OdisseIA não responderam agora")
        self.assertEqual(view(t), {"saude": [all_items], "piorou": [nothing_val("GerencIA e OdisseIA não responderam agora")],
                                  "acaba": [nothing_val("GerencIA e MemorIA não responderam agora")], "orcamento": [nothing_val("O GerencIA não respondeu agora")]},
                         "cada quadro diz só os que contam nele")
        self.assertEqual(Q._home_health({"mudos": ["GerencIA"]}), [nothing_val("O GerencIA não respondeu agora")], "nenhum respondeu: sem nota")
        health = next(g for g in I.screen(t) if g["id"] == "saude_da_casa")
        self.assertNotIn("frase", health)
        self.assertIn("GerencIA, MemorIA e OdisseIA não responderam agora.", health["faltam"])
        self.assertNotIn("Nada pede atenção agora", S.IND.for_ai())

    def test_a_leitura_sem_um_app_vale_um_minuto(self):
        is_muted, whole = {"apps": [], "faltam": [{"app": "gerencia", "nome": "GerencIA", "porque": "x", "mudo": True}]}, {"apps": [], "faltam": []}
        stale = {"apps": [], "faltam": [{"app": "gerencia", "nome": "GerencIA", "porque": "x", "velho": True}]}
        for v, age, question in ((is_muted, 50, False), (is_muted, 61, True), (whole, 61, False), (stale, 61, False), (whole, I.CACHE + 1, True)):
            with self.subTest(v=v, idade=age), mock.patch.object(S.IND, "all_items", return_value=whole) as all_items:
                S._board_home.update(t=S.time.time() - age, v=v, indo=False)
                S.home_board(wait=True)
                self.assertEqual(all_items.call_count, int(question))

    def test_o_quadro_saude_da_casa(self):
        self.assertIn(("saude", "Saúde da casa"), [(m[0], m[1]) for m in Q.BOARD_MODELS])
        self.assertEqual((Q.VIS["saude"], Q.IC_PAGE["saude"]), ("lista", "aviso"))
        rows = Q._home_health(I.health([I.clear(gerencia(), {"app": "gerencia", "nome": "GerencIA"})]))
        self.assertEqual(rows[0], {"nome": "Nota da casa", "valor": "33 de 100", "destaque": True})
        self.assertEqual(rows[1], {"nome": "Renda comprometida · GerencIA", "valor": "74%", "tom": "atrasado", "cartao": {"ic": "aviso"}})
        self.assertEqual(Q._home_health({"nota": 100, "linhas": []}), [{"nome": "Nota da casa", "valor": "100 de 100", "destaque": True},
                                                                 {"nome": "Nada pede atenção agora", "valor": "", "nada": True}])
        self.assertEqual(Q._home_health(None), [])
        self.home_with_numbers()
        self.assertIsNone(S.health_board(wait=False), "a primeira vez busca num fio; o quadro não espera os apps")
        v = S.health_board(wait=True)
        self.assertEqual(v["nota"], 50)
        self.assertEqual(S.health_board(), v, "guardado")
        q = S.load_config()["quadro"]
        q["listas"].append({"nome": "Saúde da casa", "pronta": "saude", "ligada": True, "sensores": []})
        self.assertEqual(self.j("/api/config", {"quadro": q})[0], 200)
        _st, r = self.j("/api/agora?novo=1")
        p = next(p for p in r["paginas"] if p["id"] == "saude")
        self.assertEqual((p["titulo"], p["linhas"][0]["valor"], p["linhas"][1]["nome"]), ("Saúde da casa", "50 de 100", "Renda comprometida · GerencIA"))
        self.assertIn({"tipo": "saude", "nome": "Saúde da casa", "sub": "A nota da casa (0 a 100) e os números que pedem atenção em todos os módulos.",
                       "app": "", "disponivel": True, "porque": ""}, S.board_models())


if __name__ == "__main__":
    unittest.main()
