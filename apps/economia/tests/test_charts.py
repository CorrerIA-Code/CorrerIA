"""Os Gráficos e o Relatório do EconomIA (graficos.py): o pago acima do menor preço, a economia de verdade, o gasto por mês e por loja (o registro
novo, /data/gastos.json), a Reposição real × planejada e o combustível do mês (/data/combustivel_mes.json, só com os Postos), com a frase de cada
um; a tela (/api/graficos), o PDF (/api/relatorio.pdf) e a ferramenta indicadores do CorrerIA. Lojas, itens e preços inventados."""
import html
import json
import os
import re
import sys
import threading
import urllib.error
import urllib.request
import zlib
from unittest import mock

from support import APP, Scenario, category
from pdf_reader import flat, problems, read

if APP not in sys.path:
    sys.path.insert(0, APP)
from services import chart_drawing, charts_economia as G  # noqa: E402

TODAY = "2026-12-14"


def read_pdf(data):
    """Os textos de um PDF feito pelo pdf.py, página por página."""
    pages = []
    for m in re.finditer(rb"/Length (\d+) /Filter /FlateDecode >>\nstream\n", data):
        ops = zlib.decompress(data[m.end():m.end() + int(m.group(1))])
        pages.append([re.sub(rb"\\(.)", rb"\1", t).decode("cp1252") for t in re.findall(rb"\(((?:\\.|[^\\)])*)\) Tj", ops)])
    return pages


def paid_items():
    return {"cafe": [["2026-10-03", 18.9, "Mercado Sol"], ["2026-11-05", 21.5, "Mercado Lua"], ["2026-12-10", 19.0, "Mercado Sol"]],
            "arroz": [["2026-12-01", 30.0, "Mercado Lua"], ["2026-11-02", 6.0, "Mercado Lua"], ["ontem", 5, ""], "x"]}


def price_values():
    return {"cafe": {"nome": "Café Serra Azul", "dias": {"2026-10-01": [18.9, "Mercado Sol", 20.5], "2026-11-04": [19.5, "Mercado Sol", 21.0],
                                                     "2026-12-09": [18.5, "Mercado Estrela", 19.9]}},
            "arroz": {"nome": "Arroz Doce Lar", "dias": {"2026-11-30": [27.0, "Mercado Sol"], "2026-10-20": [6.0, "Mercado Sol"]}},
            "feijao": "quebrado"}


def expenses():
    return {"dias": {"2026-10-03": [{"loja": "Mercado Sol", "total": 210.5, "fonte": "nota"}, {"loja": "Mercado Sol", "total": 18.9, "fonte": "item"}],
                     "2026-11-05": [{"loja": "Mercado Lua", "total": 180, "fonte": "item"}],
                     "2026-12-10": [{"loja": "Mercado Sol", "total": 95.2, "fonte": "nota"}],
                     "2026-09-10": [{"loja": "Solaris", "total": 50, "fonte": "item"}], "2026-08-10": [{"loja": "Mercado Estrela", "total": 150, "fonte": "item"}],
                     "2026-07-01": [{"loja": "", "total": 20, "fonte": "item"}, "x", {"loja": "A", "total": "nada"}],
                     "2025-01-01": [{"loja": "Velho", "total": 9}], "nao-e-data": []}}


def comb():
    return {"cidade": "Exemplópolis", "meses": {"2026-09": {"gasolina": [6.05, 10], "etanol": [4.10, 8]},
                                                "2026-12": {"gasolina": [6.29, 12], "etanol": [4.30, 9]}}}


REP = [{"nome": "Café", "cada": 30, "unidade": "dia"}, {"nome": "Sabão", "cada": 1, "unidade": "mes"},
       {"nome": "Detergente", "cada": 2, "unidade": "semana"}, {"nome": "Vela", "cada": 30, "unidade": "dia"}]
SHOPPING = {"cafe": ["2026-10-01", "2026-10-20", "2026-11-08"], "sabao em po": ["2026-08-01", "2026-09-30", "2026-11-29"],
           "detergente": ["2026-11-01", "2026-11-15", "2026-11-28"], "vela": ["2026-11-01"]}


def everything(**kw):
    a = dict(paid_items=paid_items(), day_prices=price_values(), expenses=expenses(), rep_items=REP, purchases=SHOPPING, today=TODAY, comb=comb(),
             item_list=[{"produto": "Café Serra Azul", "loja": "Mercado Sol", "preco": 18.5}, {"produto": "Vela Flor"}], restock_time=2, to_restock=3)
    a.update(kw)
    return G.data(**a)


class Accounts(Scenario):
    def test_meses_e_numeros(self):
        self.assertEqual(G.months_until("2026-01-15", 3), ["2025-11", "2025-12", "2026-01"])
        self.assertEqual((G.month_label("2026-03"), G.month_name("2026-03")), ("mar", "março"))
        self.assertEqual((G.brl(1234.5), G.brl(-3, 0), G.compact(2500), G.compact(3000), G.compact(-12)), ("R$\u00a01.234,50", "−R$\u00a03", "2,5 mil", "3 mil", "−12"))
        self.assertEqual((G.short(3.5), G.short(180), G.short(1500), G.short(-0.5)), ("3,50", "180", "1,5 mil", "−0,50"))
        self.assertEqual((G.num("x"), G.num(float("nan")), G.num("2")), (None, None, 2.0))
        self.assertEqual(G.step(0), 1)
        self.assertEqual(G._merge_all(["A"]), "A")
        self.assertEqual(chart_drawing.calc_rgb("#zzzzzz"), (0, 0, 0))

    def test_gasto_por_mes_e_por_loja(self):
        g = G.expense(expenses(), TODAY)
        ms = {x["mes"]: x for x in g["meses"]}
        self.assertEqual(ms["2026-10"]["total"], 210.5, "a nota do dia vale pelo todo: o item da mesma loja não soma de novo")
        self.assertEqual(g["lojas"], ["Mercado Sol", "Mercado Lua", "Mercado Estrela"], "as 3 que mais gastaram")
        self.assertEqual((ms["2026-09"]["outras"], ms["2026-07"]["outras"]), (50, 20), "o resto e a compra sem loja, em Outras")
        self.assertNotIn("2025-01", ms, "só os 12 meses")
        self.assertEqual((g["dias"], g["atual"], g["media"], g["pct"], g["sinal"]), (6, 95.2, 136.83, 32, "ruim"))
        self.assertEqual(G.expense_text(g), "Em novembro, R$\u00a0180: 32% acima da média dos meses antes. Neste mês, R$\u00a095 até agora")
        less = expenses()
        less["dias"]["2026-11-05"][0]["total"] = 100
        g = G.expense(less, TODAY)
        self.assertEqual((g["pct"], g["sinal"]), (-27, "bom"))
        is_equal = {"dias": {"2026-10-05": [{"loja": "A", "total": 100}], "2026-11-05": [{"loja": "A", "total": 100}]}}
        g = G.expense(is_equal, TODAY)
        self.assertEqual((g["pct"], g["sinal"], G.expense_text(g)), (0, "neutro", "Em novembro, R$\u00a0100: na média dos meses antes"))
        g = G.expense({"dias": {"2026-12-01": [{"loja": "A", "total": 40}]}}, TODAY)
        self.assertEqual((g["sinal"], G.expense_text(g)), ("neutro", "Neste mês, R$\u00a040 até agora"))
        self.assertEqual(G.expense_text(G.expense({}, TODAY)), "Nenhum gasto anotado neste mês")
        twice = {"dias": {"2026-11-05": [{"loja": "Atacadão", "total": 100}], "2026-11-12": [{"loja": "atacadao", "total": 60}], "2026-12-01": [{"loja": "ATACADÃO", "total": 40}]}}
        g = G.expense(twice, TODAY)
        self.assertEqual((g["lojas"], g["meses"][-2]["lojas"], g["meses"][-1]["lojas"]), (["Atacadão"], {"Atacadão": 160}, {"Atacadão": 40}), "a mesma loja escrita de outro jeito")

    def test_o_ultimo_preco_ate_a_compra(self):
        """O último dia com preço até a compra, e no máximo 7 dias antes, sem passar pelos 400 dias a cada preço pago."""
        days = {"2026-10-01": [10, "Loja Sol"], "2026-10-08": [11, "Loja Sol"], "2026-10-20": [12, "Loja Sol"], "nada": [1, "x"]}
        paid_items = {"cafe": [[d, 10.0, "Loja Lua"] for d in ("2026-09-30", "2026-10-01", "2026-10-07", "2026-10-08", "2026-10-15", "2026-10-16", "2026-10-20", "2026-10-28")]}
        r = {c["data"]: c["menor"] for c in G.comparisons(paid_items, {"cafe": {"nome": "Café", "dias": days}})}
        self.assertEqual(r, {"2026-10-01": 10, "2026-10-07": 10, "2026-10-08": 11, "2026-10-15": 11, "2026-10-20": 12})

    def test_o_pago_contra_o_preco_das_lojas(self):
        cs = G.comparisons(paid_items(), price_values())
        self.assertEqual([(c["data"], c["menor"], c["media"]) for c in cs],
                         [("2026-10-03", 18.9, 20.5), ("2026-11-05", 19.5, 21.0), ("2026-12-01", 27.0, None), ("2026-12-10", 18.5, 19.9)],
                         "o arroz de 02/11: o preço das lojas é de 13 dias antes")
        without = G.comparisons({"cafe": [["2026-12-20", 18.0, ""]]}, {"cafe": {"dias": {"2026-12-01": [18.5, "A"]}}})
        self.assertEqual(without, [], "o preço das lojas de mais de 7 dias antes não vale")
        other = G.comparisons({"cafe": [["2026-12-02", 37.0, ""]]}, {"cafe": {"dias": {"2026-12-01": [18.5, "A"]}}})
        self.assertEqual(other, [], "o dobro: outro tamanho, ou duas unidades")
        self.assertEqual(G.comparisons({"cafe": "x"}, {"cafe": {"dias": {"2026-12-01": [18.5]}}}), [])
        self.assertEqual(G.comparisons({"cafe": [["2026-12-02", 18.0]]}, {"cafe": {"dias": {"2026-12-01": [18.5, "A", 18.0]}}})[0]["media"], None,
                         "a média abaixo do menor não vale")

    def test_pago_acima_do_menor(self):
        p = G.paid_above(G.comparisons(paid_items(), price_values()), TODAY)
        self.assertEqual((p["n"], p["no_menor"], p["acima"], p["pct"], p["sinal"]), (4, 1, 5.5, 25, "ruim"))
        self.assertEqual(G.paid_text(p), "Nos últimos 3 meses, 1 de 4 compras saíram no menor preço achado; nas outras, você pagou R$\u00a05,50 a mais (mais em Arroz Doce Lar e Café Serra Azul)")
        bom = [{"data": "2026-12-0%d" % k, "mes": "2026-12", "item": "Café", "pago": 10.0, "menor": 10.0, "media": None, "n": 1} for k in range(1, 4)]
        p = G.paid_above(bom + [dict(bom[0], pago=10.5)], TODAY)
        self.assertEqual((p["sinal"], G.paid_text(p)), ("bom", "Nos últimos 3 meses, 3 de 4 compras saíram no menor preço achado; nas outras, você pagou R$\u00a00,50 a mais"))
        p = G.paid_above(bom[:1], TODAY)
        self.assertEqual((p["sinal"], G.paid_text(p)), ("neutro", "Nos últimos 3 meses, 1 de 1 compra saiu no menor preço achado"))
        p = G.paid_above(bom[:2] + [dict(bom[0], pago=12.0), dict(bom[0], pago=12.0, item="Arroz")], TODAY)
        self.assertEqual(p["sinal"], "neutro", "metade no menor")
        self.assertEqual(G.paid_text(G.paid_above([], TODAY)), "Nenhuma compra com o preço pago nos últimos 3 meses")

    def test_economia_de_verdade(self):
        e = G.economia(G.comparisons(paid_items(), price_values()), TODAY)
        self.assertEqual((e["n"], e["n90"], e["v90"], e["total"], e["sinal"]), (3, 3, 2.0, 2.0, "bom"))
        self.assertEqual(G.economy_text(e), "Nos últimos 3 meses, você economizou R$\u00a02,00 comprando abaixo da média das lojas")
        stale = [{"data": "2026-01-10", "mes": "2026-01", "item": "Café", "pago": 9.0, "menor": 9.0, "media": 12.0, "n": 1}]
        e = G.economia(G.comparisons(paid_items(), price_values()) + stale, TODAY)
        self.assertEqual(G.economy_text(e), "Nos últimos 3 meses, você economizou R$\u00a02,00 comprando abaixo da média das lojas; em 12 meses, R$\u00a05,00")
        expensive = [{"data": "2026-12-0%d" % k, "mes": "2026-12", "item": "Café", "pago": 12.0, "menor": 10.0, "media": 11.0, "n": 1} for k in (1, 2)]
        e = G.economia(expensive, TODAY)
        self.assertEqual((e["sinal"], G.economy_text(e)), ("ruim", "Nos últimos 3 meses, você pagou R$\u00a02,00 acima da média das lojas: compare antes de comprar"))
        self.assertEqual(G.economy_text(G.economia([], TODAY)), "Nenhuma compra com o preço pago e a média das lojas nos últimos 3 meses")
        self.assertEqual(G.economia([dict(expensive[0], pago=11.0), dict(expensive[1], pago=11.0)], TODAY)["sinal"], "neutro")

    def test_reposicao_real_e_planejada(self):
        r = G.restock(REP, SHOPPING)
        self.assertEqual([(x["nome"], x["real"], x["plano"], x["estado"]) for x in r["itens"]],
                         [("Café", 19, 30, "antes"), ("Sabão", 60, 30, "depois"), ("Detergente", 14, 14, "ok")],
                         "«Sabão» é o único que contém o nome; a Vela tem uma compra só")
        self.assertEqual((r["sinal"], G.restock_text(r)), ("ruim", "Café acaba antes do previsto: diminua o intervalo na Reposição. Sabão dura mais que o previsto: aumente o intervalo na Reposição"))
        r = G.restock(REP[1:], SHOPPING)
        self.assertEqual((r["sinal"], G.restock_text(r)), ("neutro", "Sabão dura mais que o previsto: aumente o intervalo na Reposição"))
        r = G.restock(REP[2:], SHOPPING)
        self.assertEqual((r["sinal"], G.restock_text(r)), ("bom", "As compras batem com a Reposição"))
        r = G.restock(REP, {})
        self.assertEqual((r["sinal"], G.restock_text(r)), ("neutro", ""))
        self.assertEqual(G.restock([{"nome": "Sab"}], {"sabao": ["2026-01-01", "2026-02-01"], "sabonete": ["2026-01-01", "2026-02-01"]})["n"], 0,
                         "dois parecidos: nenhum")
        five = [{"nome": f"Item {k}", "cada": 30, "unidade": "dia"} for k in range(5)]
        # as compras vêm com o nome pela regra da lista (sem vírgula nem hífen): o item com «1,5 L» ou «Coca-Cola» ficava fora do gráfico
        r = G.restock([{"nome": "Água de coco 1,5 L", "cada": 30, "unidade": "dia"}, {"nome": "Pão-de-ló", "cada": 30, "unidade": "dia"}, {"nome": "Sal", "cada": 30, "unidade": "dia"}],
                      {"agua de coco 1 5 l": ["2026-10-01", "2026-10-31"], "pao de lo": ["2026-10-01", "2026-10-31"], "salame": ["2026-11-01", "2026-11-05"]})
        self.assertEqual([x["nome"] for x in r["itens"]], ["Água de coco 1,5 L", "Pão-de-ló"], "e o sal não conta as compras do salame")
        r = G.restock(five, {f"item {k}": ["2026-11-01", "2026-11-05"] for k in range(5)})
        self.assertEqual(G.restock_text(r), "Item 0, Item 1, Item 2 e mais 2 acabam antes do previsto: diminua o intervalo na Reposição")

    def test_a_reposicao_mostra_todos_os_que_nao_batem(self):
        """Vinte que acabam antes: os vinte no desenho, com o nome inteiro, e em mais de uma folha no PDF."""
        names = [f"Filtro de papel nº 103 da marca Aurora, tamanho {k}" for k in range(25)]
        d = G.data({}, {}, {}, [{"nome": n, "cada": 30, "unidade": "dia"} for n in names], {n.lower().replace("º", "o").replace(",", ""): ["2026-11-01", "2026-11-05"] for n in names}, TODAY)
        r = d["reposicao"]
        self.assertEqual((len(r["itens"]), r["n"]), (25, 25))
        b = next(b for b in G.blocks(d) if b["id"] == "reposicao")
        drawn = " ".join(f[3] for f in b["desenho"]["formas"] if f[0] == "txt" and f[6] == "esquerda")
        for n in names:
            self.assertIn(n, drawn)
        self.assertNotIn("…", drawn)
        from services import restock_chart
        parts = restock_chart.sheets(b, 500)
        self.assertEqual([p["titulo"] for p in parts], ["Reposição: real × planejada (1 de 2)", "Reposição: real × planejada (2 de 2)"])
        self.assertEqual([bool(p["texto"]) for p in parts], [True, False])

    def test_combustivel_do_mes(self):
        c = G.fuel_chart.by_month(comb(), TODAY)
        self.assertEqual((c["n"], c["pct"], c["ref"], c["sinal"], c["etanol_pct"]), (2, 4.0, "2026-09", "ruim", 68.4))
        self.assertEqual(G.fuel_chart.phrase(c), "A gasolina está R$\u00a06,29, 4% mais cara que em setembro. O etanol custa 68,4% da gasolina: abasteça com etanol")
        s = comb()
        s["meses"]["2026-12"] = {"gasolina": [6.0, 3], "etanol": [4.6, 2]}
        c = G.fuel_chart.by_month(s, TODAY)
        self.assertEqual((c["sinal"], G.fuel_chart.phrase(c)), ("neutro", "A gasolina está R$\u00a06,00, quase o mesmo de setembro. O etanol custa 76,7% da gasolina: abasteça com gasolina"))
        s["meses"]["2026-12"] = {"gasolina": [5.5, 3]}
        c = G.fuel_chart.by_month(s, TODAY)
        self.assertEqual((c["sinal"], G.fuel_chart.phrase(c)), ("bom", "A gasolina está R$\u00a05,50, 9,1% mais barata que em setembro"))
        c = G.fuel_chart.by_month({"meses": {"2026-12": {"gasolina": [6.1, 3]}}}, TODAY)
        self.assertEqual((c["pct"], G.fuel_chart.phrase(c)), (None, "A gasolina está R$\u00a06,10"))
        self.assertEqual(G.fuel_chart.phrase(G.fuel_chart.by_month({}, TODAY)), "")

    def test_ethanol_follows_the_car_of_the_house(self):
        s = comb()
        s["meses"]["2026-12"] = {"gasolina": [6.0, 3], "etanol": [4.32, 2]}
        self.assertEqual([G.fuel_chart.by_month(s, TODAY, x)["abasteca"] for x in (70, 71, 72, 75)], ["gasolina", "gasolina", "etanol", "etanol"])
        self.assertTrue(G.fuel_chart.phrase(G.fuel_chart.by_month(s, TODAY, 75)).endswith("O etanol custa 72% da gasolina: abasteça com etanol"))
        d = G.data({}, {}, [], [], {}, TODAY, comb=s, ethanol_limit=75)
        self.assertEqual(d["combustivel"]["abasteca"], "etanol")
        self.assertIn("abasteça com etanol", next(b for b in d["blocos"] if b["id"] == "combustivel")["texto"], "o gráfico e o Relatório")


def item(name, months, *days):
    """O histórico de um item: {mês: preço}, no dia 5 (e nos outros dias, o mesmo)."""
    return {"nome": name, "dias": {f"{m}-{d:02d}": [v, "Mercado Sol"] for m, v in months.items() for d in (5, *days)}}


def one_year(coffee=1.0, meat=1.0, rice=1.0, milk=1.0):
    """Quatro itens de R$ 20 a R$ 40, do dezembro passado ao deste ano; o número: quanto cada um vale no fim, de uma vez, em junho."""
    ms = G.months_until(TODAY, 13)
    price = lambda v, x: {m: round(v * (x if m >= "2026-06" else 1), 2) for m in ms}  # noqa: E731
    return {"cafe": item("Café", price(20, coffee)), "carne": item("Carne", price(40, meat)), "arroz": item("Arroz", price(25, rice)), "leite": item("Leite", price(5, milk))}


class Basket(Scenario):
    """O preço da mesma cesta, mês a mês."""

    def test_um_ano(self):
        c = G.basket_br(one_year(coffee=1.2, meat=1.1), [], {}, TODAY)
        self.assertEqual(([m["mes"] for m in c["meses"]][::12], len(c["meses"])), (["2025-12", "2026-12"], 13), "o ano inteiro: do mesmo mês do ano passado ao de hoje")
        self.assertEqual((c["de"], c["ate"], c["n_meses"], c["itens"]), ("2025-12", "2026-12", 12, 4))
        self.assertEqual([m["pct"] for m in c["meses"]], [0.0] * 6 + [6.9] * 7, "sem saber quanto a casa compra, os quatro pesam igual: (4 ÷ 24 + 4 ÷ 44) ÷ (20 ÷ 24 + 40 ÷ 44 + 1 + 1)")
        self.assertEqual((c["pct"], c["sinal"]), (7, "ruim"))
        self.assertEqual(G.basket_text(c), "A lista de sempre subiu 7% em um ano. O que mais puxou: Café e Carne")

    def test_pesa_o_que_a_casa_compra(self):
        ps = one_year(coffee=1.2, rice=0.9)
        week = [f"2026-{m:02d}-{d:02d}" for m in range(1, 13) for d in (1, 8)] + ["2027-01-01", "amanhã"]
        much = G.basket_br(ps, [{"nome": "Arroz", "cada": 2, "unidade": "mes"}, {"nome": "Carne", "cada": 2, "unidade": "mes"}, {"nome": "Leite", "cada": 1, "unidade": "mes"}], {"cafe": week}, TODAY)
        little = G.basket_br(ps, [{"nome": "Arroz", "cada": 1, "unidade": "semana"}, {"nome": "Café", "cada": 6, "unidade": "mes"}], {}, TODAY)
        self.assertEqual((much["pct"], much["puxou"], little["pct"], little["puxou"]), (9, ["Café"], -5, ["Arroz"]))
        self.assertEqual((G.basket_text(much), G.basket_text(little)), ("A lista de sempre subiu 9% em um ano. O que mais puxou: Café", "A lista de sempre baixou 5% em um ano. O que mais baixou: Arroz"))
        self.assertEqual((much["sinal"], little["sinal"]), ("ruim", "bom"))
        self.assertAlmostEqual(G._month_totals(["2026-12-01", "2026-12-02"], TODAY), 1.0, 6, "dois dias seguidos: uma por mês, não trinta")
        self.assertAlmostEqual(G._month_totals([f"2026-{m:02d}-10" for m in range(6, 13)], TODAY), 1.0, 1)
        self.assertIsNone(G._month_totals(["2026-12-01", "2025-01-01"], TODAY), "a de mais de um ano não conta")

    def test_so_quem_tem_preco_nos_dois_meses(self):
        ps = one_year(coffee=1.2, meat=1.1)
        del ps["cafe"]["dias"]["2026-06-05"]  # sem preço no mês em que subiu: nenhum dos dois meses o compara
        c = G.basket_br(ps, [], {}, TODAY)
        self.assertEqual((c["pct"], c["puxou"], c["itens"]), (3, ["Carne"], 4))
        ps = one_year(coffee=2.0, meat=1.1)  # o dobro de um mês para o outro: o item mudou de tamanho
        self.assertEqual(G.basket_br(ps, [], {}, TODAY)["puxou"], ["Carne"])
        ps = one_year(coffee=1.2, meat=1.1)
        for k in ps:  # um mês sem busca nenhuma: compara com o último que tem preço, e o ponto dele fica vazio
            del ps[k]["dias"]["2026-06-05"]
        c = G.basket_br(ps, [], {}, TODAY)
        self.assertEqual((c["pct"], [m["pct"] for m in c["meses"]][5:8]), (7, [0.0, None, 7.2]))

    def test_o_preco_do_mes_e_o_do_meio(self):
        ps = {k: item(k, {"2026-11": 10, "2026-12": 10}, 6, 7) for k in ("a", "b", "c")}
        ps["a"]["dias"]["2026-12-06"] = [6, "Mercado Lua"]  # a promoção de um dia não é a inflação do mês
        ps["a"]["dias"]["2026-12-31"] = [90, "o dia que não chegou"]
        ps["a"]["dias"].update({"x": [1], "2026-12-08": "torto", "2026-12-09": [], "2026-12-10": [0]})
        c = G.basket_br(ps, None, None, TODAY)
        self.assertEqual((c["pct"], c["sinal"], G.basket_text(c)), (0, "neutro", "A lista de sempre custa o mesmo que há um mês"))

    def test_menos_de_um_ano_e_pouco_dado(self):
        ps = {k: item(k, {"2026-08": 10, "2026-10": 10.4, "2026-12": 10.6}) for k in ("a", "b", "c")}
        c = G.basket_br(ps, [], {}, TODAY)
        self.assertEqual(G.basket_text(c), "A lista de sempre subiu 6% em 4\u00a0meses. O que mais puxou: a e b")
        self.assertEqual([m["pct"] for m in c["meses"]], [None] * 8 + [0.0, None, 4.0, None, 6.0])
        ps["c"]["dias"].pop("2026-08-05")
        c = G.basket_br(ps, [], {}, TODAY)
        self.assertEqual((c["de"], c["pct"]), ("2026-10", 2), "agosto tem dois itens: a conta começa em outubro")
        ps.pop("c")
        self.assertIsNone(G.basket_br(ps, [], {}, TODAY), "dois itens: a conta não é a da casa")
        self.assertIsNone(G.basket_br({k: item(k, {"2026-12": 10}) for k in "abcd"}, [], {}, TODAY), "um mês só")
        self.assertIsNone(G.basket_br({"a": "torto", "b": {"dias": 3}}, [], {}, TODAY))
        self.assertIsNone(G.basket_br(None, None, None, TODAY))

    def test_no_cartao_no_pdf_e_no_correria(self):
        d = everything(day_prices=one_year(coffee=1.2, meat=1.1))
        self.assertEqual([b["id"] for b in d["blocos"]], list(G.CARD_GRAPHS))
        b = d["blocos"][3]
        self.assertEqual((b["titulo"], b["sinal"], b["vazio"], b["legenda"]), ("A inflação da sua casa", "ruim", "", [("traco", "Desde dezembro de 2025")]))
        self.assertEqual([f[3] for f in b["desenho"]["formas"] if f[0] == "txt" and f[6] == "direita"], ["0%", "2,5%", "5%", "7,5%"], "quanto mudou, em %")
        self.assertEqual(len([f for f in b["desenho"]["formas"] if f[0] == "cir"]), 13)
        svg = G.to_screen(d, 320)["blocos"][3]["svg"]
        self.assertTrue(svg.startswith('<svg class="chart-figure"') and "<a" not in svg and "onclick" not in svg)
        text = [t for p in read_pdf(G.generate_pdf(d)) for t in p]
        self.assertIn("A inflação da sua casa", text)
        r = G.indicators(d, True)
        self.assertEqual([i for i in r["itens"] if i["id"] == "inflacao_casa_pct"],
                         [{"id": "inflacao_casa_pct", "titulo": "A inflação da sua casa (em um ano)", "valor": 7, "unidade": "%", "sinal": "ruim", "detalhe": b["texto"]}])
        self.assertEqual([x["serie"][-1] for x in r["graficos"] if x["id"] == "inflacao"], [{"mes": "2026-12", "desde_o_comeco_pct": 6.9}])
        self.assertFalse([m for m in r["mensal"] if "inflacao_casa_pct" in m], "o número é do período, não do mês")
        without = G.indicators(everything(), True)
        self.assertFalse([x for x in without["itens"] + without["graficos"] if x["id"].startswith("inflacao")], "dois itens com preço: sem o cartão e sem o indicador")
        self.assertNotIn("inflacao", [b["id"] for b in everything()["blocos"]])


class Drawings(Scenario):
    def test_os_blocos_na_ordem_com_a_frase(self):
        d = everything()
        self.assertEqual([b["id"] for b in d["blocos"]], ["pago_acima", "economia", "gasto", "reposicao", "combustivel"])
        self.assertTrue(all(b["texto"] and not b["vazio"] and b["desenho"] for b in d["blocos"]))
        # O Para repor com o nome e a conta do Agora, e cada número com o ícone do gráfico dele
        self.assertEqual([(n, ic, sub) for n, _, _, ic, sub in d["resumo"]], [("Gasto no mês", "seta", ""), ("Pago a mais", "cesta", "em 3 meses"), ("Economia", "porco", "em 3 meses"),
                                                                            ("Para repor", "repor", ""), ("Gasolina", "bomba", "")])
        self.assertEqual(d["resumo"][3][1], "3 itens")
        self.assertEqual(G.data({}, {}, {}, [], {}, TODAY, restock_time=4, to_restock=1)["resumo"][3][1], "1 item")
        without = everything(comb=None)
        self.assertNotIn("combustivel", [b["id"] for b in without["blocos"]], "Postos desligados: o gráfico some")
        self.assertNotIn("Gasolina", [x[0] for x in without["resumo"]])

    def test_sem_historico(self):
        d = G.data({}, {}, {}, [], {}, TODAY, comb={})
        self.assertEqual([b["vazio"] for b in d["blocos"]], [
            "O gráfico aparece com 2 compras com o preço pago.",
            "O gráfico aparece com 2 compras com o preço pago e o preço de mais de uma loja no dia.",
            "O gráfico aparece com 2 dias de compras com o preço pago.",
            "O gráfico aparece com 2 compras de um item da Reposição.",
            "O gráfico aparece com 2 meses de preços da ANP."], "1.152.0: só o que falta, sem o «Ainda juntando dados»")
        self.assertTrue(all(not b["texto"] for b in d["blocos"]))
        t = G.to_screen(d)
        self.assertEqual({b["svg"] for b in t["blocos"]}, {""}, "nada de gráfico vazio ou falso")
        self.assertEqual([x["valor"] for x in t["resumo"]], ["R$\u00a00", "—", "—", "0 itens"])

    def test_o_svg(self):
        d = everything(expenses={"dias": {"2026-11-01": [{"loja": "<b>Loja & Cia", "total": 10}], "2026-12-01": [{"loja": "<b>Loja & Cia", "total": 12}]}})
        t = G.to_screen(d)
        sv = {b["id"]: b["svg"] for b in t["blocos"]}
        self.assertTrue(all(s.startswith('<svg class="chart-figure" viewBox="0 0 360 ') for s in sv.values()))
        self.assertRegex(sv["combustivel"], r'<polyline [^>]*stroke="var\(--accent-text\)"', "a linha fina na cor da letra (a cheia some no branco)")
        self.assertIn('fill="var(--accent)"', sv["reposicao"], "a barra na cheia")
        self.assertIn('fill="var(--deal)"', sv["reposicao"], "o que acaba antes, em vermelho")
        g = [b for b in t["blocos"] if b["id"] == "gasto"][0]
        self.assertEqual(g["legenda"], [["l0", "<b>Loja & Cia"]] if isinstance(g["legenda"][0], list) else [("l0", "<b>Loja & Cia")])
        self.assertNotIn("<b>Loja", sv["gasto"])
        self.assertEqual(t["itens"][0], {"produto": "Café Serra Azul", "loja": "Mercado Sol", "preco": 18.5})
        self.assertLess(len(json.dumps(t)), 20000)
        f = G.bars(["a", "b"], [[(2, "bom")], [(-1, "ruim")]], top=["2", "−1"])["formas"]
        pos, neg = [x for x in f if x[0] == "ret"]
        self.assertAlmostEqual(neg[2], pos[2] + pos[4], 3, "o negativo desce do zero, onde o positivo começa")
        self.assertGreater([x for x in f if x[0] == "txt" and x[3] == "−1"][0][2], neg[2] + neg[4], "o número embaixo da barra que desce")

    def test_na_largura_do_cartao_com_a_letra_de_12(self):
        """A página pede na largura do cartão, e a letra é sempre de 12 px; o que não cabe lado a lado é pulado, menos o mês de agora."""
        d = everything()
        letters = lambda t: {x for b in t["blocos"] for x in re.findall(r'font-size="([\d.]+)"', b["svg"])}  # noqa: E731
        for wid, w in (("320", 320), ("889.6", 890), (None, 360), ("", 360), ("abc", 360), ("nan", 360), ("5", 200), ("99999", 2400)):
            t = G.to_screen(d, wid)
            self.assertTrue(all(b["svg"].startswith(f'<svg class="chart-figure" viewBox="0 0 {w} ') for b in t["blocos"]), wid)
            self.assertEqual(letters(t), {"12"}, wid)
            self.assertFalse(any("svg_cheia" in b for b in t["blocos"]), "sem o cheia, só um desenho")
        t = G.to_screen(d, "409", "874")
        self.assertTrue(all(' 0 409 ' in b["svg"] and ' 0 874 ' in b["svg_cheia"] for b in t["blocos"]), "o do que sobra sozinho, na largura toda")
        months, vs = list(G.SHORT_MONTHS), (1350, 1820, 990, 2140, 1760, 1240, 1980, 2310, 1450, 1120, 2650, 1430)

        def speakers(g, size):
            return [(x - m, x + m, y - size * 0.7, y, t) for x, y, t, m in ((f[1], f[2], f[3], G.pdf.width(f[3], size, True) / 2) for f in g["formas"] if f[0] == "txt" and f[6] == "centro")]
        for w, all_items in ((250, False), (320, False), (890, True)):
            g = G.bars(months, [[(v, "l0")] for v in vs], top=[G.short(v) for v in vs], emphasis=11, wid=w, letter=12)
            cs = speakers(g, 12)
            for i, a in enumerate(cs):
                for b in cs[i + 1:]:
                    self.assertFalse(a[0] < b[1] and b[0] < a[1] and a[2] < b[3] and b[2] < a[3], f"{w}: {a} e {b}")
            ts = [c[4] for c in cs]
            self.assertTrue("dez" in ts and "1,4 mil" in ts and "2,7 mil" in ts, f"{w}: o mês de agora e o maior ({ts})")
            self.assertEqual(all(m in ts for m in months), all_items, f"{w}: {ts}")
            axis = [f for f in g["formas"] if f[0] == "txt" and f[6] == "direita"]
            self.assertTrue(all(f[1] - G.pdf.width(f[3], 12) >= 0 for f in axis), f"{w}: a margem é a do número mais largo ({[f[3] for f in axis]})")
        # a barra que desce até o fim da escala: o número em cima do zero, e não em cima do mês
        g = G.bars(["nov", "dez"], [[(-10, "ruim")], [(3, "bom")]], top=["−10", "3,00"], wid=320, letter=12)
        zero = [f[2] for f in g["formas"] if f[0] == "ret"][0]
        self.assertAlmostEqual([f[2] for f in g["formas"] if f[0] == "txt" and f[3] == "−10" and f[6] == "centro"][0], zero - 4, 3)
        g = G.pairs([{"nome": "Filtro da geladeira da cozinha nova", "real": 180, "plano": 182, "estado": "ok"}, {"nome": "Café", "real": 19, "plano": 30, "estado": "antes"}], 250, 12)
        names, bar = [f for f in g["formas"] if f[0] == "txt" and f[6] == "esquerda"], [f for f in g["formas"] if f[0] == "ret"][0]
        self.assertEqual(" ".join(f[3] for f in names), "Filtro da geladeira da cozinha nova Café", "o nome comprido sai inteiro, em mais linhas")
        self.assertTrue(all(G.pdf.width(f[3], 12) < bar[1] for f in names), "e cada linha para antes da barra")
        self.assertGreater(bar[3], 40, "a barra ainda aparece no celular estreito")
        self.assertTrue(all(b["svg"] == "" and b["svg_cheia"] == "" for b in G.to_screen(G.data({}, {}, {}, [], {}, TODAY, comb={}), 320, 700)["blocos"]))

    def test_o_numero_ao_lado_e_o_da_linha(self):
        """Com o maior valor em 7, as linhas eram 0, 2,5, 5 e 7,5 e os números ao lado, 0, 2, 5 e 8."""
        self.assertEqual([G.on_axis(v) for v in (0, 2.5, 7.5, 250, 1000, 2500, -0.5, 1250)], ["0", "2,5", "7,5", "250", "1 mil", "2,5 mil", "−0,5", "1,25 mil"])

        def axis(g):
            fs = g["formas"]
            ys = [f[2] for f in fs if f[0] == "lin"]
            ts = [f[3] for f in fs if f[0] == "txt" and f[6] == "direita"]
            self.assertEqual(len(ys), len(ts))
            value = lambda t: float(t.replace(" mil", "").replace(".", "").replace(",", ".").replace("−", "-")) * (1000 if "mil" in t else 1)  # noqa: E731
            vs = [value(t) for t in ts]
            for y, v in zip(ys, vs):  # o lugar da linha, de volta ao valor
                self.assertAlmostEqual(vs[0] + (vs[-1] - vs[0]) * (ys[0] - y) / (ys[0] - ys[-1]), v, 6, f"{ts}")
            self.assertEqual(len(set(ts)), len(ts), f"nenhum número repetido ({ts})")
            return ts
        self.assertEqual(axis(G.bars(["a"], [[(7, "bom")]])), ["0", "2,5", "5", "7,5"])
        self.assertEqual(axis(G.bars(["a"], [[(1, "bom")]])), ["0", "0,5", "1"])
        for v in (0.4, 1.3, 2, 3.7, 6, 12, 74, 230, 700, 999, 1500, 7100, 23000, 130000):
            axis(G.bars(["a", "b"], [[(v, "bom")], [(-v / 3, "ruim")]]))
            axis(G.rows(["a", "b"], [([6.0, 6.0 + v / 100], "a")]))

    def test_os_numeros_para_quem_nao_ve(self):
        """O nome de cada gráfico, na tela e no PDF, leva o título e os números, um a um; um mês sem nada fica de fora."""
        d = everything()
        names = {b["id"]: html.unescape(re.search(r'role="img" aria-label="([^"]*)"', b["svg"])[1]) for b in G.to_screen(d)["blocos"] if b["svg"]}
        self.assertEqual(set(names), {"pago_acima", "economia", "gasto", "reposicao", "combustivel"})
        for b in d["blocos"]:
            self.assertRegex(names[b["id"]], f"^{re.escape(b['titulo'])}: .*\\d")
        self.assertRegex(names["gasto"], r"nov, R\$\xa0\d+ \(.*Mercado Sol R\$\xa0\d+")
        self.assertRegex(names["reposicao"], r"\d+ de \d+ dias")
        self.assertRegex(names["combustivel"], r"dez, Gasolina R\$\xa0\d,\d\d, Etanol R\$\xa0\d,\d\d")
        file = G.generate_pdf(d, items=True)
        self.assertEqual(problems(file), [])
        brands = flat(read(file).tree)
        self.assertEqual([t for role, t in brands if role == "Figure"], [names[b["id"]] for b in d["blocos"]], "as mesmas frases da tela")
        self.assertEqual([t for role, t in brands if role == "H2"], [b["titulo"] for b in d["blocos"]] + ["Itens"])
        self.assertEqual([t for role, t in brands if role == "TH"], ["ITEM", "MAIS BARATO", "PREÇO"])
        self.assertEqual(len([1 for role, _ in brands if role == "TR"]), 1 + len(d["lista"]))
        empty = G.to_screen(G.data({}, {}, {}, [], {}, TODAY))
        self.assertEqual({b["svg"] for b in empty["blocos"]}, {""})
        self.assertEqual(problems(G.generate_pdf(G.data({}, {}, {}, [], {}, TODAY), items=True)), [])

    def test_o_pdf(self):
        d = everything()
        b = G.generate_pdf(d, color="#B99BFF", ink="#6D3FD6", items=True, when="14/12/2026")
        self.assertTrue(b.startswith(b"%PDF-1.4") and b.rstrip().endswith(b"%%EOF"))
        pgs = read_pdf(b)
        text = [t for p in pgs for t in p]
        for t in ("Relatório", "2 itens na lista · 14/12/2026", "Pago acima do menor preço", "Economia de verdade", "Gasto por mês e por loja",
                  "Reposição: real × planejada", "Combustível", "Atenção", "Bom", "Itens", "Café Serra Azul", "sem preço", "Correr", " Code"):
            self.assertIn(t, text)
        self.assertGreater(len(pgs), 1)
        self.assertIn(f"página 1 de {len(pgs)}", pgs[0])
        # Da segunda folha em diante, de que relatório é
        self.assertEqual([p.count("Relatório · EconomIA") for p in pgs], [0] + [1] * (len(pgs) - 1))
        self.assertIn("R$ 6,29", text, "numa linha só, o espaço comum")
        self.assertTrue({"Pago a mais", "Economia", "em 3 meses", "Para repor"} <= set(pgs[0]), "o nome de cada número inteiro, sem as reticências")
        boards, was, rows, was_l = [], G.pdf.Document.board_icon, [], G.pdf.Document.row
        G.pdf.Document.board_icon = lambda doc, x, y, side, svg, color, background: (boards.append((svg, color)), was(doc, x, y, side, svg, color, background))
        G.pdf.Document.row = lambda doc, x1, y1, x2, y2, *a: (rows.append((x1, x2)), was_l(doc, x1, y1, x2, y2, *a))
        try:
            G.generate_pdf(d, color="#B99BFF", ink="#6D3FD6")
        finally:
            G.pdf.Document.board_icon, G.pdf.Document.row = was, was_l
        self.assertEqual([q[0] for q in boards[:5]], [G.ICON_SET[k] for k in ("seta", "cesta", "porco", "repor", "bomba")], "1.144.0: cada número com o ícone")
        self.assertEqual(boards[1][1], G.pdf.rgb_color(G.PDF_COLOR["ruim"]), "o ruim em vermelho")
        self.assertEqual({q[1] for q in boards[5:]} | {boards[0][1]}, {G.pdf.rgb_color("#6D3FD6")}, "o ícone na cor da letra")
        # a folha A4 tem 595 de largura e 36 de margem: o eixo dos gráficos chega perto da margem da direita (parava em 396)
        axes = [x2 for x1, x2 in rows if 36 < x1 < 90 and x2 - x1 > 200]
        self.assertTrue(len(axes) >= 12 and min(axes) > 540, f"os gráficos na largura da folha ({sorted(set(axes))})")
        without = [t for p in read_pdf(G.generate_pdf(d)) for t in p]
        self.assertNotIn("Itens", without, "sem o Mostrar itens: o cabeçalho, os números e os gráficos")
        empty = [t for p in read_pdf(G.generate_pdf(G.data({}, {}, {}, [], {}, TODAY), items=True)) for t in p]
        self.assertIn("0 itens na lista", empty)
        self.assertFalse([t for t in empty if "O gráfico aparece" in t], "o vazio não vai para o papel")
        self.assertFalse([t for t in empty if "juntando" in t])
        self.assertEqual(G.file_name(d), "economia-relatorio-2026-12-14.pdf")
        many = everything(item_list=[{"produto": f"Item {k}", "loja": "Mercado Sol", "preco": k + 1} for k in range(90)])
        self.assertGreater(len(read_pdf(G.generate_pdf(many, items=True))), len(pgs), "a lista longa continua na página seguinte")


class Indicators(Scenario):
    def test_o_formato_do_correria(self):
        d = everything()
        r = G.indicators(d)
        self.assertEqual((r["app"], r["em"]), ("economia", TODAY))
        self.assertEqual([i["id"] for i in r["itens"]], ["gasto_mes", "pago_acima", "economia", "repor_antes", "hora_de_repor", "gasolina"])
        self.assertTrue(all(i["sinal"] in ("bom", "ruim", "neutro") and i["detalhe"] for i in r["itens"]))
        self.assertEqual(r["mensal"][-1], {"mes": "2026-12", "gasto_mes": 95.2, "pago_acima": 3.5, "economia": 0.9, "gasolina": 6.29})
        self.assertNotIn("graficos", r)
        g = G.indicators(d, True)["graficos"]
        self.assertEqual([x["id"] for x in g], ["pago_acima", "economia", "gasto", "reposicao", "combustivel"])
        self.assertTrue(all(len(x["serie"]) <= 24 for x in g))
        self.assertLess(len(json.dumps(G.indicators(d, True), ensure_ascii=False)), 6000)
        without = G.indicators(everything(comb=None), True)
        self.assertNotIn("gasolina", [i["id"] for i in without["itens"]])
        self.assertNotIn("combustivel", [x["id"] for x in without["graficos"]])
        empty = G.indicators(G.data({}, {}, {}, [], {}, TODAY))
        self.assertEqual((empty["mensal"], empty["itens"][3]["sinal"]), ([], "neutro"))


class ExpenseByKind(Scenario):
    """O gasto de cada mês por tipo de loja, para o Orçamento × realizado do CorrerIA (o `mensal` do indicadores)."""

    def test_o_gasto_de_cada_tipo(self):
        kind = {"Mercado Sol": "mercado", "Mercado Lua": "mercado", "Solaris": "farmacia", "Mercado Estrela": "outro"}.get
        ms = {x["mes"]: x for x in G.expense(expenses(), TODAY, kind)["meses"]}
        self.assertEqual(ms["2026-10"]["tipos"], {"mercado": 210.5}, "a nota vale pelo todo, como no total")
        self.assertEqual((ms["2026-09"]["tipos"], ms["2026-11"]["tipos"]), ({"farmacia": 50}, {"mercado": 180}))
        self.assertEqual((ms["2026-08"]["tipos"], ms["2026-07"]["tipos"]), ({}, {}), "a loja de outro tipo e a sem loja: só no total")
        self.assertEqual(G.expense(expenses(), TODAY)["meses"][-3]["tipos"], {}, "sem a função, nenhum tipo")
        r = G.indicators(everything(store_kind=kind))
        m = {x["mes"]: x for x in r["mensal"]}
        self.assertEqual(m["2026-12"], {"mes": "2026-12", "gasto_mes": 95.2, "mercado": 95.2, "pago_acima": 3.5, "economia": 0.9, "gasolina": 6.29})
        self.assertEqual(m["2026-09"]["farmacia"], 50)
        self.assertNotIn("mercado", m["2026-09"], "o tipo sem gasto no mês fica de fora, como os outros ids")
        self.assertNotIn("mercado", G.indicators(everything())["mensal"][-1])
        self.assertEqual([i["id"] for i in r["itens"]], ["gasto_mes", "pago_acima", "economia", "repor_antes", "hora_de_repor", "gasolina"],
                         "os itens não mudam: o mercado e a farmácia só no mensal")


class Server(Scenario):
    def test_o_tipo_da_loja(self):
        S = self.S
        self.config(categorias=["mercados", "farmacias", "petshops", "online"], raio_km=5)
        self.offers({"categorias": [category("mercados", [("m-lume", "Lume", 1.0)]), category("farmacias", [("f-aurora", "Aurora", 1.2)]),
                                     category("petshops", [("p-bicho", "Bicho Feliz", 2.0)]),
                                     category("online", [("o-regiao", "Empório da Carla", None, {"regional": True}),
                                                          ("o-ml", "Mercado Livre", None)])]})
        kind = S.store_kind(S.load_config())
        cases = {"Lume": "mercado", "Supermercado Lume Ltda": "mercado", "AURORA": "farmacia", "Bicho Feliz": "petshop",
                 "Empório da Carla": "mercado", "Mercado Livre": None, "Drogaria Beto": "farmacia", "Pet do Davi": "petshop",
                 "Atacadão Coral": "mercado", "Mercado": "mercado", "Posto Sol": None, "": None, None: None}
        self.assertEqual({k: kind(k) for k in cases}, cases)
        self.assertEqual(S.store_kind({}, {})("Farmácia Ana"), "farmacia", "sem lojas conhecidas, pelas palavras do nome")

    def test_o_gasto_por_tipo_no_indicadores(self):
        S = self.S
        today = S.today_br()
        self.config(lista=[{"produto": "Café Serra Azul"}], correria=True)
        self.offers({"categorias": [category("mercados", [("m-lume", "Lume", 1.0)]), category("farmacias", [("f-aurora", "Aurora", 1.2)])]})
        for store, v in (("Lume", 120.4), ("Aurora", 35.5), ("Pet do Davi", 80), ("Posto Sol", 200)):
            S.expense_record(today, store, v, "nota")
        r = json.loads(S.use_tool("indicadores", {}, "CorrerIA"))
        self.assertEqual({k: v for k, v in r["mensal"][-1].items() if k in ("gasto_mes", "mercado", "farmacia", "petshop")},
                         {"gasto_mes": 435.9, "mercado": 120.4, "farmacia": 35.5, "petshop": 80})

    def test_o_registro_de_gastos(self):
        S = self.S
        today = S.today_br()
        S.expense_record(today, " Mercado  Sol ", 120.456, "nota")
        S.expense_record(today, "Mercado Sol", 120.46, "nota")  # a mesma nota lida de novo
        S.expense_record(today, "Mercado Sol", 9.9, "item", "Café Serra Azul")
        S.expense_record(today, "Mercado Sol", 8.9, "item", "Café Serra Azul")  # o mesmo item no mesmo dia: o último preço
        S.expense_record("2020-01-01", "Velho", 10, "item", "Arroz")  # de anos atrás: continua
        S.expense_record("ontem", "A", 10, "item")
        S.expense_record(today, "A", 0, "item")
        g = S.read_json(S.EXPENSES)
        self.assertEqual(g, {"versao": 1, "dias": {"2020-01-01": [{"loja": "Velho", "total": 10.0, "fonte": "item", "produto": "Arroz"}],
                                                  today: [{"loja": "Mercado Sol", "total": 120.46, "fonte": "nota"},
                                                          {"loja": "Mercado Sol", "total": 8.9, "fonte": "item", "produto": "Café Serra Azul"}]}})
        if os.name != "nt":
            self.assertEqual(os.stat(S.DATABASE.file).st_mode & 0o777, 0o600, "só para quem mora")
        self.config(opcoes={"historico_dias": 0})
        S.expense_record("2020-01-01", "Velho", 10, "item", "Arroz")
        S.comb_month_record("São Paulo", "SP", [{"produto": "etanol", "data": f"{2015 + n // 12}-{n % 12 + 1:02d}-10", "preco": 4} for n in range(60)])
        self.assertEqual((sorted(S.read_json(S.EXPENSES)["dias"]), len(S.read_json(S.COMB_MONTH)["meses"])), (["2020-01-01", today], 60), "com o Sempre, nada sai")
        with mock.patch.object(S.DATABASE, "write", side_effect=OSError("sem espaço")):  # o erro vai para o registro, e o pedido segue
            S.expense_record(today, "A", 5, "item")
        self.assertTrue(any(m.startswith("gastos: ") for m in self.log))

    def test_sem_o_registro_comeca_dos_precos_pagos(self):
        S = self.S
        today = S.today_br()
        S.write_json(S.PAID_ALL, {"cafe": [[today, 9.9, "Mercado Sol"], ["2020-01-01", 5, "Velho"], "x"], "arroz": "x"})
        self.assertEqual(S.expenses_read(), {"versao": 1, "dias": {today: [{"loja": "Mercado Sol", "total": 9.9, "fonte": "item", "produto": "cafe"}],
                                                                      "2020-01-01": [{"loja": "Velho", "total": 5.0, "fonte": "item", "produto": "cafe"}]}})
        S.write_json(S.PAID_ALL, {"torto": 1})
        self.assertEqual(S.expenses_read(), {"versao": 1, "dias": {}})

    def test_a_nota_e_o_comprei_entram_no_gasto(self):
        S = self.S
        today = S.today_br()
        self.config(lista=[{"produto": "Café Serra Azul"}], correria=True)
        S.use_tool("comprei", {"produto": "Café Serra Azul", "preco_pago": 12.5, "loja": "Mercado Lua"}, "CorrerIA")
        self.assertEqual(S.read_json(S.EXPENSES)["dias"][today], [{"loja": "Mercado Lua", "total": 12.5, "fonte": "item", "produto": "Café Serra Azul"}])
        self.ha.ai_answers("nota ou o cupom fiscal", {"loja": "Mercado Lua", "data": today, "total": 48.3, "itens": [{"produto": "Café Serra Azul", "preco": 12.5}]})
        t = S.read_correria_invoice([(b"\xff\xd8\xff", "image/jpeg")])
        self.assertIn("O total entrou no gasto do EconomIA (Mais › Gráficos); os itens, não.", t)
        self.assertIn({"loja": "Mercado Lua", "total": 48.3, "fonte": "nota"}, S.read_json(S.EXPENSES)["dias"][today])
        d = G.expense(S.expenses_read(), today)
        self.assertEqual(d["meses"][-1]["total"], 48.3, "a nota vale pelo todo do dia na loja")

    def test_o_combustivel_do_mes(self):
        S = self.S
        rows = [{"produto": "gasolina", "data": "2026-11-28", "preco": 6.0}, {"produto": "gasolina", "data": "2026-12-02", "preco": 6.2},
                  {"produto": "gasolina", "data": "2026-12-03", "preco": 6.4}, {"produto": "etanol", "data": "2026-12-03", "preco": 4.3},
                  {"produto": "diesel", "data": "2026-12-03", "preco": 5.9}, {"produto": "gasolina", "data": "x", "preco": 1}]
        S.comb_month_record("Exemplópolis", "ES", rows)
        s = S.read_json(S.COMB_MONTH)
        self.assertEqual(s, {"versao": 1, "cidade": "Exemplópolis", "uf": "ES",
                             "meses": {"2026-11": {"gasolina": [6.0, 1]}, "2026-12": {"gasolina": [6.3, 2], "etanol": [4.3, 1]}}})
        S.comb_month_record("Exemplópolis", "ES", [{"produto": "gasolina", "data": "2026-12-20", "preco": 7.0}])
        self.assertEqual(S.read_json(S.COMB_MONTH)["meses"]["2026-12"]["gasolina"], [6.3, 2], "fica a leitura com mais postos")
        S.comb_month_record("Exemplópolis", "ES", [{"produto": "gasolina", "data": "2026-11-20", "preco": 6.1}])
        self.assertEqual(S.read_json(S.COMB_MONTH)["meses"]["2026-11"]["gasolina"], [6.1, 1], "a mesma quantidade: a mais nova")
        S.comb_month_record("Outra", "ES", [{"produto": "etanol", "data": "2026-12-01", "preco": 4.0}])
        self.assertEqual(S.read_json(S.COMB_MONTH)["meses"], {"2026-12": {"etanol": [4.0, 1]}}, "outra cidade começa de novo")
        near = {"produto": "gasolina", "data": "2026-10-05", "preco": 9.0, "cidade": "Vizinha"}
        S.comb_month_record("Outra", "ES", [{"produto": "gasolina", "data": "2026-10-05", "preco": 6.0}, near, near])
        self.assertEqual(S.read_json(S.COMB_MONTH)["meses"]["2026-10"], {"gasolina": [6.0, 1]}, "a média é da cidade da casa, sem os postos da vizinha que entram pela distância")
        S.comb_month_record("Outra", "ES", [dict(near, data="2026-09-05")])
        self.assertEqual(S.read_json(S.COMB_MONTH)["meses"]["2026-09"], {"gasolina": [9.0, 1]}, "a cidade sem nenhum posto na pesquisa: os de perto")
        S.comb_month_record("Outra", "ES", [])
        S.comb_month_record("Outra", "ES", None)
        many = [{"produto": "gasolina", "data": f"{2020 + k // 12}-{k % 12 + 1:02d}-01", "preco": 5} for k in range(40)]
        S.comb_month_record("Outra", "ES", many)
        self.assertEqual(len(S.read_json(S.COMB_MONTH)["meses"]), 43, "de início, todos os meses ficam")
        self.config(opcoes={"historico_dias": 400})
        S.comb_month_record("Outra", "ES", many)
        self.assertEqual(len(S.read_json(S.COMB_MONTH)["meses"]), 36, "com o prazo, pelo menos três anos")
        S.comb_month_record("Outra", "ES", [{"produto": "gasolina", "data": "2026-12-01", "preco": 5, "x": object()}, 3])
        self.assertTrue(any(m.startswith("combustível do mês: ") for m in self.log))

    def test_o_historico_guarda_a_media_das_lojas(self):
        S = self.S
        items = [{"produto": "Café Serra Azul", "mais_barato": {"preco": 10, "loja": "Mercado Sol"},
                  "precos": [{"preco": 10}, {"preco": 12}, {"preco": 30, "a_parte": "kit"}, "x"]},
                 {"produto": "Arroz Doce Lar", "mais_barato": {"preco": 7, "loja": "Mercado Sol"}, "precos": [{"preco": 7}]}]
        S._note_prices(items, "2026-12-14")
        h = S.read_json(S.DAY_PRICES)
        self.assertEqual(h["cafe serra azul"]["dias"]["2026-12-14"], [10.0, "Mercado Sol", 11.0], "sem o kit à parte")
        self.assertEqual(h["arroz doce lar"]["dias"]["2026-12-14"], [7.0, "Mercado Sol"], "uma loja só: sem média")
        self.assertEqual(S.screen_prices({"lista": [{"produto": "Café Serra Azul"}]}), {})

    def test_os_dados_dos_graficos(self):
        S = self.S
        today = S.today_br()
        self.config(lista=[{"produto": "Café Serra Azul", "compras": ["2026-10-01", "2026-10-20"]}, "Vela Flor"],
                    historico=[{"produto": "Café Serra Azul", "compras": ["2026-11-08", "x"]}, "x"],
                    reposicao=[{"id": "r1", "nome": "Café Serra Azul", "cada": 30, "unidade": "dia", "desde": "2026-01-01"},
                               {"id": "r2", "nome": "Sabão Brilhex", "cada": 30, "unidade": "dia", "desde": "2026-01-01"},
                               {"id": "r3", "nome": "Vela", "cada": 30, "unidade": "dia", "desde": G._less(today, 25)},
                               {"id": "r4", "nome": "Pilha", "cada": 30, "unidade": "dia", "desde": today}])
        S.write_json(S.COMB_MONTH, comb())
        d = S.charts_data(today=today)
        self.assertEqual(d["reposicao"]["itens"][0]["compras"], 3, "as compras da lista e do histórico")
        self.assertEqual(d["hora_de_repor"], 1, "o Sabão: o Café está na lista")
        self.assertEqual((d["para_repor"], d["resumo"][3][:2]), (3, ("Para repor", "3 itens")), "1.144.0: a conta do Agora: o vencido, na lista ou não, e o que vence em 7 dias")
        self.assertEqual([i["produto"] for i in d["lista"]], ["Café Serra Azul", "Vela Flor"])
        self.assertIn("combustivel", [b["id"] for b in d["blocos"]])
        self.config(lista=[], postos=False)
        self.assertNotIn("combustivel", [b["id"] for b in S.charts_data()["blocos"]], "Postos desligados")
        S.write_json(S.COMB_MONTH, {"torto": 1})
        S.write_json(S.PAID_ALL, {"torto": 1})
        S.write_json(S.DAY_PRICES, {"torto": 1})
        self.config(lista=[])
        self.assertEqual(S.charts_data()["combustivel"]["n"], 0)

    def test_a_ferramenta_indicadores(self):
        S = self.S
        self.config(lista=[{"produto": "Café Serra Azul"}], correria=True)
        self.assertIn("indicadores", [f["nome"] for f in S.CORRERIA_TOOLS])
        self.assertIn("indicadores", [f["nome"] for f in S.enabled_tools(S.load_config())])
        r = json.loads(S.use_tool("indicadores", {}, "CorrerIA"))
        self.assertEqual([i["id"] for i in r["itens"]], ["gasto_mes", "pago_acima", "economia", "repor_antes", "hora_de_repor"])
        self.assertNotIn("graficos", r)
        self.assertIn("graficos", json.loads(S.use_tool("indicadores", {"graficos": True}, "CorrerIA")))


class RouteList(Scenario):
    def setUp(self):
        super().setUp()
        S = self.S
        self.srv = S.ThreadingHTTPServer(("127.0.0.1", 0), S.Panel)
        self.srv.daemon_threads = True
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        self.config(lista=[{"produto": "Café Serra Azul"}], correria=True)

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        super().tearDown()

    def asks(self, method, full_path, body=None, hdr=None):
        data = json.dumps(body).encode() if body is not None else None
        h = dict({"Content-Type": "application/json"} if data is not None else {}, **(hdr or {}))
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{full_path}", data=data, method=method, headers=h)
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.status, r.headers, r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.headers, e.read()

    def test_a_tela_e_o_pdf(self):
        st, hdr, b = self.asks("GET", "/api/graficos")
        d = json.loads(b)
        self.assertEqual((st, [x["id"] for x in d["blocos"]]), (200, ["pago_acima", "economia", "gasto", "reposicao", "combustivel"]))
        self.assertEqual(d["itens"], [{"produto": "Café Serra Azul"}])
        st, hdr, b = self.asks("GET", "/api/relatorio.pdf?itens=1&cor=%23123456&tinta=%23654321")
        self.assertEqual((st, hdr["Content-Type"], hdr["Cache-Control"]), (200, "application/pdf", "no-store"))
        self.assertRegex(hdr["Content-Disposition"], r'^attachment; filename="economia-relatorio-\d{4}-\d{2}-\d{2}\.pdf"$')
        uncooked = "".join(zlib.decompress(b[m.end():m.end() + int(m.group(1))]).decode("latin-1") for m in re.finditer(rb"/Length (\d+) /Filter /FlateDecode >>\nstream\n", b))
        self.assertIn("0.071 0.204 0.337 rg", uncooked, "a cor do módulo")
        self.assertIn("0.396 0.263 0.129 rg", uncooked, "e a da letra")
        self.assertIn("Itens", [t for p in read_pdf(b) for t in p])
        st, hdr, b = self.asks("GET", "/api/relatorio.pdf?cor=vermelho")
        self.assertEqual(st, 200)
        self.assertNotIn("Itens", [t for p in read_pdf(b) for t in p])

    def test_o_uso_so_conta_com_os_graficos(self):
        S = self.S
        hdr = {"Authorization": "Bearer " + S.correria_key(), "X-App": "CorrerIA"}
        S.CORRERIA_USAGE["ultimo"] = None
        st, _, b = self.asks("POST", "/api/integracao/ferramentas", {"nome": "indicadores"}, hdr=hdr)
        self.assertEqual(st, 200)
        self.assertEqual(json.loads(json.loads(b)["texto"])["app"], "economia")
        self.assertIsNone(S.CORRERIA_USAGE["ultimo"], "a leitura dos números não conta como uso")
        st, _, b = self.asks("POST", "/api/integracao/ferramentas", {"nome": "indicadores", "argumentos": {"graficos": True}}, hdr=hdr)
        self.assertEqual((st, S.CORRERIA_USAGE["ultimo"]["nome"]), (200, "indicadores"))
