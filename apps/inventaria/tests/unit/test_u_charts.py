"""As contas do graficos.py (o que acaba e quando, as garantias vencendo, os amados × odiados e a depreciação dos bens), cada uma com a frase do
sinal; o PDF com os mesmos; a ferramenta indicadores do CorrerIA (só o que está ligado, o mensal do log, o graficos compacto); o log de cada mês.
As garantias de 30 dias, o consumo do mês contra a média e o mensal dos 12 meses tirado das datas dos itens (o log só para o que não tem data). Os
valiosos sem foto ou nota; Só sem foto, e sem o Amados × odiados. Casa e nomes inventados."""
import json
import os
import re
import tempfile
import unittest
import zlib
from datetime import date
import unittest.mock as mock

from _boot import UnitBase, server as S

from ai import tools_inventaria as F
from services import charts_inventaria as G
from reports import report_inventaria as report
from assistant import definitions_inventaria as definitions  # noqa: E402
from assistant import values_inventaria as values  # noqa: E402

TODAY = date(2026, 12, 9)  # uma quarta-feira: a semana vai até o domingo, 13/12


def cons(name, end="", **kw):
    return {"id": "c-" + name.lower().replace(" ", "-"), "name": name, "fim": end, **kw}


def end_of(it):
    return it.get("fim", "")


def days(it):
    return (date.fromisoformat(it["warranty"]) - TODAY).days if it.get("warranty") else None


class RunsOut(unittest.TestCase):
    def test_os_grupos_e_a_frase_ruim(self):
        a = G.runs_out([cons("Pilhas", "2026-12-01"), cons("Sabonete", "2026-12-12"), cons("Detergente", "2026-12-20"),
                     cons("Filtro", "2027-03-01"), cons("Vela")], TODAY, end_of)
        self.assertEqual([(g["id"], g["n"]) for g in a["grupos"]],
                         [("acabou", 1), ("esta_semana", 1), ("semana_que_vem", 1), ("este_mes", 0), ("mes_que_vem", 0), ("depois", 1)])
        self.assertEqual((a["frase"], a["sinal"]), ("1 consumível já acabou: hora de comprar de novo.", "ruim"))
        self.assertEqual((a["em14"], a["total"], a["sem"]), (["Sabonete", "Detergente"], 4, 1))

    def test_esta_semana_e_o_bom(self):
        a = G.runs_out([cons("Sabonete", "2026-12-12"), cons("Pasta", "2026-12-13")], TODAY, end_of)
        self.assertEqual((a["frase"], a["sinal"]), ("2 consumíveis acabam esta semana.", "ruim"))
        a = G.runs_out([cons("Filtro", "2027-03-01"), cons("Detergente", "2026-12-20")], TODAY, end_of)
        self.assertEqual((a["frase"], a["sinal"]), ("Nada acaba esta semana: o próximo, Detergente, dura até 20/12.", "bom"))
        self.assertIsNone(G.runs_out([cons("Vela")], TODAY, end_of), "sem nenhum com duração, sem gráfico")
        self.assertEqual(G.runs_out([cons("Pilhas", "2026-12-01"), cons("Sal", "2026-11-01")], TODAY, end_of)["frase"],
                         "2 consumíveis já acabaram: hora de comprar de novo.")


class Warranties(unittest.TestCase):
    ITEMS = [{"id": "tv", "name": "TV da sala", "warranty": "2027-01-08", "anexos": [{"file": "a" * 24 + ".pdf", "nome": "Nota da TV.pdf"}]},
             {"id": "geladeira", "name": "Geladeira", "warranty": "2026-12-09"},
             {"id": "notebook", "name": "Notebook", "warranty": "2027-06-01"},
             {"id": "ventilador", "name": "Ventilador", "warranty": "2026-12-01"},
             {"id": "sofa", "name": "Sofá"}]

    def test_as_dos_proximos_90_dias(self):
        g = G.warranties(self.ITEMS, TODAY, days, lambda it: (it.get("anexos") or [None])[0])
        self.assertEqual([(x["nome"], x["dias"]) for x in g["linhas"]], [("Geladeira", 0), ("TV da sala", 30)])
        self.assertEqual(g["linhas"][1]["anexo"]["nome"], "Nota da TV.pdf")
        self.assertNotIn("anexo", g["linhas"][0])
        self.assertEqual((g["frase"], g["sinal"], g["total"], g["com_anexo"]),
                         ("2 garantias acabam nos próximos 90 dias; a primeira, Geladeira, hoje.", "ruim", 4, 1))

    def test_uma_nenhuma_e_sem_garantia(self):
        g = G.warranties(self.ITEMS[:1], TODAY, days)
        self.assertEqual(g["frase"], "1 garantia acaba nos próximos 90 dias: TV da sala, em 08/01.")
        self.assertNotIn("anexo", g["linhas"][0], "sem o anexo_de (os Anexos desligados)")
        g = G.warranties(self.ITEMS[2:4], TODAY, days)
        self.assertEqual((g["linhas"], g["frase"], g["sinal"]), ([], "Nenhuma garantia acaba nos próximos 90 dias.", "bom"))
        self.assertIsNone(G.warranties(self.ITEMS[4:], TODAY, days))

    def test_o_mensal_pelas_datas(self):
        """No fim de cada um dos 11 meses de antes, quantas acabavam em 30 e em 90 dias."""
        g = G.warranties(self.ITEMS, TODAY, days)
        self.assertEqual(list(g["mensal"]), [f"2026-{m:02d}" for m in range(1, 12)])
        # 30/11: a Geladeira (09/12) e o Ventilador (01/12) em 30 dias; a TV (08/01) em 90
        self.assertEqual(g["mensal"]["2026-11"], {"garantias_30_dias": 2, "garantias_90_dias": 3})
        # 31/08: nenhuma (o Ventilador, o mais perto, a 92 dias); 30/09: o Ventilador e a Geladeira em 90 dias
        self.assertEqual(g["mensal"]["2026-08"], {"garantias_30_dias": 0, "garantias_90_dias": 0})
        self.assertEqual(g["mensal"]["2026-09"], {"garantias_30_dias": 0, "garantias_90_dias": 2})
        self.assertEqual(G.months_before(date(2026, 3, 31), 2), [("2026-01", date(2026, 1, 31)), ("2026-02", date(2026, 2, 28))])


class Valuables(unittest.TestCase):
    """Os de R$ 1 mil ou mais sem foto ou sem anexo. Só a foto conta; o anexo não muda nada."""
    NOTE = [{"file": "b" * 24 + ".pdf", "nome": "Nota.pdf"}]
    ITEMS = [{"id": "tv", "name": "TV da sala", "value": 3500, "photos": ["tv.jpg"]},
             {"id": "note", "name": "Notebook da Ana", "value": 4200, "anexos": NOTE},
             {"id": "bici", "name": "Bicicleta do Beto", "value": 1500},
             {"id": "gel", "name": "Geladeira", "value": 2800, "photos": ["gel.jpg"], "anexos": NOTE},
             {"id": "mesa", "name": "Mesa", "value": 1000, "photos": ["mesa.jpg"], "anexos": NOTE},
             {"id": "abajur", "name": "Abajur", "value": 300}]

    def v(self, its):
        return G.valuables(its, lambda it: it["value"], lambda it: "Sala")

    def test_o_mais_caro_primeiro_so_os_sem_foto(self):
        v = self.v(self.ITEMS)
        self.assertEqual(v["linhas"], [{"id": "note", "nome": "Notebook da Ana", "v": 4200, "sala": "Sala"},
                                       {"id": "bici", "nome": "Bicicleta do Beto", "v": 1500, "sala": "Sala"}],
                         "a TV com foto e sem anexo fica de fora; o Notebook com anexo e sem foto, dentro")
        self.assertEqual((v["total"], v["soma"], v["sinal"]), (5, 5700, "ruim"), "a de R$ 1 mil conta; o abajur, não")
        self.assertEqual(v["frase"], "2 itens de R$ 1 mil ou mais estão sem foto, R$ 5.700 ao todo; o mais caro, Notebook da Ana.")

    def test_um_todos_em_dia_e_nenhum_valioso(self):
        self.assertEqual(self.v(self.ITEMS[1:2])["frase"], "Notebook da Ana, de R$ 4.200, está sem foto.")
        ok = self.v(self.ITEMS[3:4])
        self.assertEqual((ok["linhas"], ok["frase"], ok["sinal"]), ([], "O item de R$ 1 mil ou mais tem foto.", "bom"))
        self.assertEqual(self.v(self.ITEMS[3:5])["frase"], "Os 2 itens de R$ 1 mil ou mais têm foto.")
        self.assertEqual(self.v(self.ITEMS[:1])["frase"], "O item de R$ 1 mil ou mais tem foto.", "com foto e sem nota: em dia")
        self.assertIsNone(self.v(self.ITEMS[5:]), "nenhum de R$ 1 mil ou mais: sem o gráfico")
        self.assertIsNone(self.v([]))


class Tastes(unittest.TestCase):
    CATS = {"c-limpeza": "Limpeza", "c-higiene": "Higiene e cuidados", "c-outros": "Outros"}

    def test_odiado_em_uso_e_por_categoria(self):
        cs = [cons("Sabão Sol", cat="c-limpeza", gosto={"v": "amei"}), cons("Detergente Lua", cat="c-limpeza", gosto={"v": "odiei", "by": "EconomIA"}),
              cons("Creme Mar", cat="c-higiene", gosto={"v": "amei", "por": "não resseca"}), cons("Velho", cat="c-limpeza", gosto={"v": "odiei"}, archived=True),
              cons("Sem marca", cat="nada"), cons("Pilha", cat="sumiu", gosto={"v": "amei"})]
        s = G.tastes(cs, [{"tipo": "marca", "nome": "Marca Azul", "by": "EconomIA"}], [{"tipo": "produto", "nome": "Esponja Cinza"}], self.CATS)
        self.assertEqual(s["linhas"], [{"nome": "Limpeza", "a": 1, "o": 2}, {"nome": "Higiene e cuidados", "a": 1, "o": 0},
                                       {"nome": "Outros", "a": 1, "o": 0}, {"nome": "Marcas", "a": 1, "o": 0}, {"nome": "Produtos", "a": 0, "o": 1}])
        self.assertEqual((s["amados"], s["odiados"], s["economia"], s["em_uso"]), (4, 3, 2, ["Detergente Lua"]))
        self.assertEqual((s["frase"], s["sinal"]), ("Detergente Lua é odiado e ainda está em uso: troque no Substituir.", "ruim"))

    def test_varios_em_uso_nenhum_e_nada(self):
        od = [cons("A", gosto={"v": "odiei"}), cons("B", gosto={"v": "odiei"})]
        self.assertEqual(G.tastes(od, [], [], self.CATS)["frase"], "2 odiados ainda estão em uso: troque no Substituir.")
        s = G.tastes([cons("A", gosto={"v": "amei"})], [], [], self.CATS)
        self.assertEqual((s["frase"], s["sinal"]), ("Nada do que vocês odeiam está em uso: 1 amado e 0 odiados.", "bom"))
        self.assertIsNone(G.tastes([cons("A"), cons("B", gosto={"v": "talvez"})], [], [], self.CATS))


class Depreciation(unittest.TestCase):
    def test_perde_ganha_e_fica(self):
        assets = [{"id": "carro", "name": "Carro", "cat": "veiculos", "value": 50000, "valueAt": "2026-06-09"},
                {"id": "zero", "name": "Sem valor", "cat": "veiculos", "value": 0}]
        d = G.depreciation(assets, lambda it: 10, TODAY, S.today_value)
        self.assertEqual(len(d["serie"]), 24)
        self.assertEqual((d["serie"][0]["mes"], d["serie"][11]["mes"], d["serie"][23]["mes"]), ("2026-01", "2026-12", "2027-12"))
        self.assertEqual([x["v"] for x in d["serie"][:5]], [0, 0, 0, 0, 0], "antes do dia do valor, o bem não conta")
        self.assertEqual(d["serie"][5]["v"], 50000, "no dia do valor, o valor")
        self.assertFalse(d["serie"][11].get("previsao"))
        self.assertTrue(all(x.get("previsao") for x in d["serie"][12:]))
        now, year = round(S.today_value(50000, "2026-06-09", 10, TODAY), 2), round(S.today_value(50000, "2026-06-09", 10, date(2027, 12, 9)), 2)
        self.assertEqual((d["hoje"], d["ano"], d["n"]), (now, year, 1))
        self.assertEqual(d["frase"], f"Os bens perdem {report.brl(now - year, False)} (10%) nos próximos 12 meses: de "
                                     f"{report.brl(now, False)} para {report.brl(year, False)}.")
        self.assertEqual(d["sinal"], "ruim")
        d = G.depreciation([dict(assets[0], cat="imoveis")], lambda it: -3, TODAY, S.today_value)
        self.assertEqual(d["sinal"], "bom")
        self.assertTrue(d["frase"].startswith("Os bens ganham R$ "))
        d = G.depreciation(assets[:1], lambda it: 0, TODAY, S.today_value)
        self.assertEqual((d["frase"], d["sinal"]), ("Os bens não perdem valor nos próximos 12 meses.", "neutro"))
        # O mensal pelas datas: do mês do valor em diante, o valor no fim do mês e quanto perdia em 12 meses
        d = G.depreciation(assets, lambda it: 10, TODAY, S.today_value)
        self.assertEqual(list(d["mensal"]), [f"2026-{m:02d}" for m in range(6, 12)], "antes do dia do valor, o mês fica de fora")
        end = date(2026, 8, 31)
        v, v12 = S.today_value(50000, "2026-06-09", 10, end), S.today_value(50000, "2026-06-09", 10, date(2027, 8, 31))
        self.assertEqual(d["mensal"]["2026-08"], {"bens_valor_hoje": round(v), "bens_12_meses": round(v12 - v)})
        self.assertIsNone(G.depreciation(assets[1:], lambda it: 10, TODAY, S.today_value))

    def test_mes_mais(self):
        self.assertEqual(G.month_plus(date(2026, 1, 31), 1), date(2026, 2, 28))
        self.assertEqual(G.month_plus(date(2026, 12, 9), -11), date(2026, 1, 9))
        self.assertEqual(G.month_plus(date(2026, 12, 31), 2), date(2027, 2, 28))


class Consumption(unittest.TestCase):
    def test_comprados_no_mes(self):
        """Os consumíveis comprados este mês (novos ou repostos: o dia de onde o Dura até conta; sem ele, o cadastro)."""
        cs = [cons("Sabão Sol", durAt="2026-12-02T10:00:00-03:00", createdAt="2026-01-05T10:00:00-03:00"), cons("Café", createdAt="2026-12-08T09:00:00-03:00"),
              cons("Pilhas", durAt="2026-11-30T22:00:00-03:00"), cons("Vela"), cons("Amanhã", durAt="2026-12-10T08:00:00-03:00")]
        c = G.consumption(cs, TODAY)
        self.assertEqual(c, {"n": 2, "nomes": ["Café", "Sabão Sol"]}, "o mais recente primeiro; o de amanhã e o do mês passado, não")
        self.assertEqual(G.bought_at(cs[0]), date(2026, 12, 2))
        self.assertIsNone(G.bought_at(cs[3]))
        self.assertEqual(G.consumption([cons("Vela")], TODAY), {"n": 0, "nomes": []})
        self.assertIsNone(G.consumption([], TODAY), "sem consumível, sem o número")


def full_ctx():
    a = G.runs_out([cons("Pilhas", "2026-12-01"), cons("Sabonete", "2026-12-12"), cons("Detergente", "2026-12-20"), cons("Filtro", "2027-03-01")], TODAY, end_of)
    g = G.warranties(Warranties.ITEMS, TODAY, days, lambda it: (it.get("anexos") or [None])[0])
    s = G.tastes([cons("Sabão Sol", cat="c-limpeza", gosto={"v": "amei"}), cons("Detergente Lua", cat="c-limpeza", gosto={"v": "odiei"})],
                 [], [{"tipo": "marca", "nome": "Marca Azul"}], Tastes.CATS)
    d = G.depreciation([{"id": "carro", "cat": "veiculos", "value": 50000, "valueAt": "2025-01-09"}], lambda it: 10, TODAY, S.today_value)
    c = G.consumption([cons("Sabão Sol", durAt="2026-12-02"), cons("Café", durAt="2026-12-08"), cons("Sal", durAt="2026-10-01")], TODAY)
    v = G.valuables(Valuables.ITEMS, lambda it: it["value"], lambda it: "Sala")
    return {"acaba": a, "garantias": g, "valiosos": v, "gostos": s, "deprec": d, "consumo": c}


class Pdf(unittest.TestCase):
    def test_o_pdf_com_os_graficos_novos(self):
        new_ones = G.to_pdf(full_ctx())
        self.assertEqual([g["titulo"] for g in new_ones], ["O que acaba e quando", "Garantias vencendo", "Valiosos sem foto", "Valor dos bens daqui a um ano"],
                         "1.190.0: sem o Amados × odiados")
        self.assertEqual(new_ones[2]["linhas"][0], {"nome": "Notebook da Ana", "sub": "Sala", "v": 4200, "pv": ""})
        self.assertEqual(new_ones[0]["linhas"][0], {"nome": "Já acabou", "sub": "Pilhas", "v": 1})
        self.assertEqual({k: new_ones[1]["linhas"][1][k] for k in ("nome", "sub", "txt", "pv")}, {"nome": "TV da sala", "sub": "com anexo", "txt": "08/01", "pv": "30 dias"})
        self.assertEqual(new_ones[1]["linhas"][0]["pv"], "hoje")
        rooms = [{"id": "sala", "name": "Sala", "code": "SAL", "order": 0}]
        items = [{"id": "s1", "room": "sala", "seq": 1, "name": "Sofá", "cat": "moveis", "value": 1000, "qty": "1"}]
        d = report.data(rooms, items, {"moveis": "Móveis"}, new_ones=new_ones,
                            consumables=[{"id": "c1", "room": "cons", "seq": 1, "name": "Sabonete", "cat": "c-higiene", "dur": 30}],
                            cons_room={"id": "cons", "name": "Consumíveis", "code": "CON", "kind": "consumiveis"}, cons_cats={"c-higiene": "Higiene"})
        self.assertEqual([g["titulo"] for g in d["graficos"]][:4], [g["titulo"] for g in new_ones], "no começo")
        self.assertNotIn("Consumíveis", [g["titulo"] for g in d["graficos"]], "o Consumíveis por categoria saiu (só contava)")
        for g in new_ones:
            self.assertGreater(report.height(g), 34 + 12, g["titulo"])
            self.assertEqual(report.parts(g, 300), [g], "um gráfico novo não se divide")
        raw = report.generate_pdf(d)
        txt = b"\n".join(zlib.decompress(m.group(1)) for m in re.finditer(rb"stream\n(.*?)\nendstream", raw, re.S))
        for t in (b"O que acaba e quando", b"Garantias vencendo", b"Valor dos bens daqui a um ano", b"hora de comprar de novo", b"com anexo", b"hoje",
                  b"previs", b"Valiosos sem foto"):
            self.assertIn(t, txt, t)
        for t in (b"amado", b"odiado", b"sem nota", b"ou nota"):
            self.assertNotIn(t, txt, t)
        self.assertIn(b"0.702 0.149 0.118 rg", txt, "a frase ruim em vermelho")
        self.assertEqual(report.icon_of("Garantias vencendo", report.IC_CHART), report.ICON_SET["receipt"])
        self.assertEqual(report.icon_of("Valiosos sem foto", report.IC_CHART), report.ICON_SET["image"], "o da tela")

    def test_partes_e_frase(self):
        self.assertEqual(report.sentence_rows({"titulo": "x"}), [])
        long = {"frase": "palavra " * 200, "sinal": "ruim"}
        self.assertEqual(len(report.sentence_rows(long)), 3, "até 3 linhas")


class Indicators(unittest.TestCase):
    def test_itens_mensal_e_graficos(self):
        ctx = full_ctx()
        log = {"meses": {f"2026-{m:02d}": {"acabam_14_dias": m, "garantias_90_dias": 99, "zz_desligado": 1, "ok": True} for m in range(1, 12)}
               | {"2025-01": {"acabam_14_dias": 9}, "2024-12": {"x": 1}, "2026-05": "estragado"}}
        out = G.indicators(ctx, TODAY, log)
        self.assertEqual((out["app"], out["em"]), ("inventario", "2026-12-09"))
        ids = {x["id"]: x for x in out["itens"]}
        self.assertEqual(list(ids), ["consumiveis_acabaram", "acabam_14_dias", "consumo_mes", "garantias_30_dias", "garantias_90_dias",
                                     "valiosos_sem_foto", "odiados_em_uso", "amados", "odiados", "bens_valor_hoje", "bens_12_meses"],
                         "1.190.0: os números dos amados e odiados ficam (só o gráfico saiu)")
        self.assertEqual({k: ids["valiosos_sem_foto"][k] for k in ("titulo", "valor", "unidade", "sinal", "detalhe")},
                         {"titulo": "Itens de R$ 1 mil ou mais sem foto", "valor": 2, "unidade": "itens", "sinal": "ruim",
                          "detalhe": "Notebook da Ana, Bicicleta do Beto"})
        all_ok = G.items({"valiosos": G.valuables(Valuables.ITEMS[3:5], lambda it: it["value"])})[0]
        self.assertEqual((all_ok["titulo"], all_ok["valor"], all_ok["sinal"], all_ok["detalhe"]),
                         ("Itens de R$ 1 mil ou mais sem foto", 0, "bom", "os 2 têm foto"))
        self.assertEqual((ids["acabam_14_dias"]["valor"], ids["acabam_14_dias"]["detalhe"], ids["acabam_14_dias"]["sinal"]), (2, "Sabonete, Detergente", "ruim"))
        self.assertEqual(ids["garantias_90_dias"]["detalhe"], "Geladeira em 09/12; TV da sala em 08/01")
        # As de 30 dias
        self.assertEqual({k: ids["garantias_30_dias"][k] for k in ("valor", "unidade", "sinal", "detalhe")},
                         {"valor": 2, "unidade": "garantias", "sinal": "ruim", "detalhe": "Geladeira em 09/12; TV da sala em 08/01"})
        self.assertEqual((ids["odiados_em_uso"]["valor"], ids["bens_12_meses"]["sinal"]), (1, "ruim"))
        self.assertTrue(all(x["sinal"] in ("bom", "ruim", "neutro") for x in out["itens"]))
        # o mensal: os 12 meses, o de hoje por último (parcial, os números de agora)
        self.assertEqual([m["mes"] for m in out["mensal"]], [f"2026-{m:02d}" for m in range(1, 13)], "os 12 meses (o 2025-01 ficou de fora)")
        nov, ten = out["mensal"][-2], out["mensal"][-1]
        self.assertEqual((ten.get("parcial"), ten["acabam_14_dias"], ten["garantias_30_dias"]), (True, 2, 2))
        self.assertNotIn("parcial", nov)
        self.assertEqual(nov["acabam_14_dias"], 11, "o que não tem data, do log")
        self.assertEqual((nov["garantias_30_dias"], nov["garantias_90_dias"]), (2, 3), "as garantias pelas datas, não pelo log (99)")
        self.assertIn("bens_valor_hoje", nov, "o valor dos bens pelas datas")
        self.assertNotIn("zz_desligado", nov, "o que não está ligado agora fica de fora")
        self.assertNotIn("ok", nov, "só números")
        self.assertEqual(set(out["mensal"][4]) - {"mes"}, {"garantias_30_dias", "garantias_90_dias", "bens_valor_hoje", "bens_12_meses"}, "um registro estragado: só as datas")
        # o consumo do mês: sem nenhum mês de antes no log, sem a média (neutro)
        self.assertEqual((ids["consumo_mes"]["valor"], ids["consumo_mes"]["sinal"]), (2, "neutro"))
        self.assertEqual(ids["consumo_mes"]["detalhe"], "Café, Sabão Sol; ainda sem a média dos meses de antes")
        self.assertNotIn("graficos", out)
        out = G.indicators(ctx, TODAY, None, True)
        self.assertEqual([g["id"] for g in out["graficos"]], ["o_que_acaba", "garantias_vencendo", "valiosos_sem_foto", "depreciacao"])
        self.assertEqual(out["graficos"][2]["serie"][0], {"rotulo": "Notebook da Ana", "v": 4200})
        self.assertTrue(all(len(g["serie"]) <= 24 and g["frase"] and g["pergunta"] for g in out["graficos"]))
        self.assertLess(len(json.dumps(out, ensure_ascii=False, separators=(",", ":")).encode()), 6000, "pequeno")
        self.assertEqual(len(out["mensal"]), 12, "sem o log, o mensal sai das datas")
        empty = G.indicators({"acaba": None, "garantias": None, "gostos": None, "deprec": None}, TODAY)
        self.assertEqual((empty["itens"], empty["mensal"]), ([], []))

    def test_o_consumo_contra_a_media(self):
        """O consumo_mes contra a média dos 3 meses fechados de antes (o log): acima de 10% a mais, ruim."""
        ctx = {"consumo": G.consumption([cons("A", durAt="2026-12-01"), cons("B", durAt="2026-12-02"), cons("C", durAt="2026-12-03")], TODAY)}
        log = {"meses": {"2026-07": {"consumo_mes": 40}, "2026-09": {"consumo_mes": 2}, "2026-10": {"consumo_mes": 1}, "2026-11": {"consumo_mes": 2}}}
        x = G.indicators(ctx, TODAY, log)["itens"][0]
        self.assertEqual((x["id"], x["valor"], x["sinal"]), ("consumo_mes", 3, "ruim"))
        self.assertEqual(x["detalhe"], "C, B, A; média de 1,7 por mês (3 meses de antes)")
        log["meses"]["2026-11"]["consumo_mes"] = 6
        x = G.indicators(ctx, TODAY, log)["itens"][0]
        self.assertEqual((x["sinal"], x["detalhe"]), ("bom", "C, B, A; média de 3 por mês (3 meses de antes)"))
        x = G.indicators(ctx, TODAY, {"meses": {"2026-11": {"consumo_mes": 1}}})["itens"][0]
        self.assertEqual((x["sinal"], x["detalhe"]), ("ruim", "C, B, A; média de 1 por mês (1 mês de antes)"))

    def test_nomes_curtos(self):
        a = G.runs_out([cons(f"Item {k}", "2026-12-01") for k in range(5)], TODAY, end_of)
        self.assertEqual(G.items({"acaba": a})[0]["detalhe"], "Item 0, Item 1, Item 2 e mais 2")

    def test_o_log(self):
        log = {}
        self.assertTrue(G.record(log, full_ctx(), TODAY))
        self.assertEqual(log["meses"]["2026-12"]["acabam_14_dias"], 2)
        self.assertEqual(log["meses"]["2026-12"]["consumo_mes"], 2)
        self.assertFalse(set(log["meses"]["2026-12"]) & G.DATED_METRICS, "1.182.0: o que tem data não vai para o log")
        self.assertFalse(G.record(log, full_ctx(), TODAY), "os mesmos números: nada muda")
        log = {"meses": {f"{2020 + k // 12}-{k % 12 + 1:02d}": {"x": 1} for k in range(40)}}
        self.assertTrue(G.record(log, full_ctx(), date(2023, 4, 1)))
        self.assertEqual((len(log["meses"]), min(log["meses"])), (40, "2020-01"), "o histórico fica para sempre")
        self.assertFalse(G.record({"meses": []}, {}, TODAY), "sem números, nada")


class InServer(UnitBase):
    """O charts_ctx segue as chaves daqui; a ferramenta indicadores só com algo ligado; o log no /data, 600."""

    def setUp(self):
        super().setUp()
        self.file = os.path.join(tempfile.mkdtemp(prefix="inv-ger-"), "integracao.json")
        p = mock.patch.object(S, "GERENCIA_FILE", self.file)
        p.start()
        self.addCleanup(p.stop)
        S._ger.update(mtime=None, taxas=None)
        st = S.STORE
        st.data["rooms"] += [{"id": "bens", "name": "Bens", "code": "BEM", "kind": "bens", "order": 90},
                             {"id": "cons", "name": "Consumíveis", "code": "CON", "kind": "consumiveis", "order": 91}]
        st.data["items"] += [
            {"id": "bem-1", "room": "bens", "seq": 1, "name": "Carro da Carla", "cat": "veiculos", "value": 40000, "valueAt": "2025-11-04"},
            {"id": "con-1", "room": "cons", "seq": 1, "name": "Pilhas", "cat": "c-limpeza", "dur": 7, "durAt": "2026-10-01", "gosto": {"v": "odiei"}},
            {"id": "con-2", "room": "cons", "seq": 2, "name": "Sabão Sol", "cat": "c-limpeza", "dur": 30, "durAt": "2026-11-01", "gosto": {"v": "amei"}}]
        st.data["items"][0]["warranty"] = "2026-12-01"
        st.settings.update(consumiveis=True, bens=True, garantia=True)

    def rates(self):
        with open(self.file, "w", encoding="utf-8") as f:
            json.dump({"depreciacao": {"veiculos": 10}}, f)
        S.STORE.settings["deprec"] = True

    def test_o_ctx_segue_as_chaves(self):
        c = S.charts_ctx()
        self.assertEqual(c["acaba"]["acabou"], 1)
        self.assertEqual(c["garantias"]["linhas"][0]["dias"], 27)
        self.assertEqual(c["gostos"]["em_uso"], ["Pilhas"])
        self.assertIsNone(c["deprec"], "sem o Valor de hoje")
        self.assertEqual([(x["id"], x["sala"]) for x in c["valiosos"]["linhas"]],
                         [("qua-005", "Quarto"), ("coz-007", "Cozinha"), ("qua-006", "Quarto")],
                         "só os itens da casa (o carro dos bens fica de fora), os sem foto")
        S.STORE.settings["anexos"] = True
        v = S.charts_ctx()["valiosos"]
        self.assertEqual((v["linhas"], v["total"]), (c["valiosos"]["linhas"], 11), "1.190.0: com os Anexos, a mesma lista (só a foto conta)")
        self.rates()
        self.assertEqual(S.charts_ctx()["deprec"]["n"], 1)
        self.assertEqual(c["consumo"], {"n": 1, "nomes": ["Sabão Sol"]}, "comprado no mês de hoje (novembro)")
        next(i for i in S.STORE.data["items"] if i["id"] == "con-1")["durAt"] = "2026-11-02T10:00:00-03:00"
        S.STORE.data["items"].append({"id": "con-3", "room": "cons", "seq": 3, "name": "Vela", "cat": "c-limpeza", "createdAt": "2026-11-01T10:00:00-03:00",
                                      "archived": True})
        self.assertEqual(S.charts_ctx()["consumo"], {"n": 2, "nomes": ["Pilhas", "Sabão Sol"]}, "reposto conta; o arquivado não")
        S.STORE.settings.update(consumiveis=False, garantia=False, bens=False, itens=False)
        self.assertEqual(S.charts_ctx(), {"acaba": None, "garantias": None, "valiosos": None, "gostos": None, "deprec": None, "consumo": None,
                                            "recalls": None})

    def test_a_ferramenta(self):
        self.assertIn("indicadores", {f["nome"] for f in definitions.item_list(only_enabled=True)})
        out = json.loads(F.call_fn("indicadores", {"graficos": True}, {"id": "person.ana", "nome": "Ana"}, "CorrerIA"))
        self.assertEqual(out["app"], "inventario")
        self.assertIn("graficos", out)
        d = next(f for f in definitions.item_list(only_enabled=True) if f["nome"] == "indicadores")["descricao"]
        self.assertIn("garantias", d)
        self.assertNotIn("valor dos bens", d, "sem o Valor de hoje, a frase sai")
        self.assertNotIn("graficos", json.loads(F.call_fn("indicadores", {"graficos": "sim"}, None, "CorrerIA")), "só com true")
        S.STORE.settings.update(consumiveis=False, garantia=False)
        self.assertIn("indicadores", {f["nome"] for f in definitions.item_list(only_enabled=True)}, "1.185.0: os itens da casa bastam (os valiosos)")
        d = next(f for f in definitions.item_list(only_enabled=True) if f["nome"] == "indicadores")["descricao"]
        self.assertIn("itens valiosos da casa sem foto", d)
        self.assertNotIn("nota", d, "1.190.0: sem a nota")
        S.STORE.settings["itens"] = False
        self.assertNotIn("indicadores", {f["nome"] for f in definitions.item_list(only_enabled=True)}, "nada ligado: sai da lista")
        with self.assertRaises(values.ToolError) as e:
            F.call_fn("indicadores", {}, None, "CorrerIA")
        self.assertIn("não há indicadores", str(e.exception))
        self.rates()
        self.assertIn("indicadores", {f["nome"] for f in definitions.item_list(only_enabled=True)}, "o Valor de hoje com os bens basta")

    def test_o_log_no_data(self):
        S.record_indicators()
        log = S.DATABASE.read("indicadores")
        self.assertEqual(log["meses"]["2026-11"]["consumiveis_acabaram"], 1)
        if os.name == "posix":
            self.assertEqual(os.stat(S.DATABASE.file).st_mode & 0o777, 0o600)
        monthly = json.loads(F.call_fn("indicadores", {}, None, "CorrerIA"))["mensal"]
        self.assertEqual((monthly[-1]["mes"], monthly[-1]["parcial"], monthly[-1]["consumiveis_acabaram"]), ("2026-11", True, 1))
        self.assertEqual([m["mes"] for m in monthly[:2]], ["2025-12", "2026-01"], "as garantias pelas datas: os 12 meses")
        with mock.patch.object(S.charts, "record", side_effect=RuntimeError("x")):
            S.record_indicators()  # o log nunca derruba nada
        S._indicators_at[0] = 0.0
        with mock.patch.object(S.threading, "Thread") as t:
            S.maybe_indicators()
            S.maybe_indicators()
        self.assertEqual(t.call_count, 1, "no máximo uma vez por hora")

    def test_o_pdf_do_servidor(self):
        self.rates()

        class H:
            def send_bytes(self, st, body, kind, hd):
                self.body = body
        h = H()
        S.r_report_pdf(h, {"fotos": ["0"]})
        txt = b"\n".join(zlib.decompress(m.group(1)) for m in re.finditer(rb"stream\n(.*?)\nendstream", h.body, re.S))
        for t in (b"O que acaba e quando", b"Garantias vencendo", b"Valor dos bens daqui a um ano"):
            self.assertIn(t, txt, t)


if __name__ == "__main__":
    unittest.main()
