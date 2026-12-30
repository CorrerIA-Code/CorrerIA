"""Os gastos que abatem no Imposto de renda (income_tax.py), o cartão do Relatório › Financeiro, na página e no PDF, e as ferramentas do CorrerIA.
Gente, lugares e números inventados."""
import copy
import json
import unittest
import unittest.mock as mock
from datetime import date

from tests.base import import_server, read_pdf
S = import_server()
from ai import tools_gerencia as F  # noqa: E402
from services import income_tax as I  # noqa: E402
from assistant import definitions_gerencia as definitions  # noqa: E402
from data import tables  # noqa: E402

LIMIT = 3561.50  # o de todos os anos da tabela que vem com o módulo
TODAY = date(2026, 11, 10)
CPF, CNPJ, NEW = "52998224725", "11222333000181", "12ABC34501DE35"


def l(id, desc, value, data, cat, go_to=None, paid=True, **more):
    return dict({"id": id, "tipo": "despesa", "descricao": desc, "valor": value, "data": data, "categoria": cat, "conta": "", "pago": paid},
                **({"ir": go_to} if go_to is not None else {}), **more)


def expense(who, doc="", **more):
    return dict({"quem": who, "doc": doc}, **more)


def home(*entry_list, recurrings=(), year=None):
    d = S.empty()
    d["lancamentos"] = list(entry_list)
    d["recorrencias"] = list(recurrings)
    return d


SCHOOL = {"id": "r-esc", "tipo": "despesa", "descricao": "Escola Aurora", "valor": 500, "categoria": "c-educacao", "conta": "", "dia": 5,
          "inicio": "2026-01", "fim": None, "ir": expense("Davi", CNPJ)}


def month(m, value=500, **more):
    return l(f"e{m}", "Escola Aurora", value, f"2026-{m:02d}-05", "c-educacao", recorrencia="r-esc", competencia=f"2026-{m:02d}", **more)


class TestAccount(unittest.TestCase):
    def test_a_categoria_que_abate(self):
        for cat, wants in (({"id": "c-saude", "nome": "Bem-estar"}, "saude"), ({"id": "c-educacao", "nome": "x"}, "educacao"),
                          ({"id": "c-1", "nome": "Médicos"}, "saude"), ({"id": "c-2", "nome": "Creche do Davi"}, "educacao"),
                          ({"id": "c-3", "nome": "Medicamentos"}, ""), ({"id": "c-4", "nome": "Mercado"}, ""),
                          ({"id": "c-5", "nome": "Educação", "tipo": "receita"}, ""), (None, "")):
            self.assertEqual(I.kind(cat), wants, cat)

    def test_o_cpf_e_o_cnpj(self):
        for text, wants in (("529.982.247-25", CPF), ("52998224724", ""), ("111.111.111-11", ""), ("11.222.333/0001-81", CNPJ),
                            ("11222333000182", ""), ("12.abc.345/01de-35", NEW), ("12ABC34501DE36", ""), ("123", ""), (None, "")):
            self.assertEqual(I.read_doc(text), wants, text)
        self.assertEqual([I.written_doc(x) for x in (CPF, NEW, "")], ["529.982.247-25", "12.ABC.345/01DE-35", ""])

    def test_por_pessoa(self):
        d = home(l("a", "Dentista Lume", 300, "2026-03-10", "c-saude", expense("Ana", CPF)),
                 l("b", "Dentista Lume", 200, "2026-04-10", "c-saude", expense("ana", CPF)),
                 l("c", "Consulta", 400, "2026-05-10", "c-saude", expense("Beto", volta=150)),
                 l("n1", "Consulta", 90, "2026-05-11", "c-saude"),  # não marcado
                 l("n2", "Consulta", 90, "2026-12-11", "c-saude", expense("Beto")),  # de um dia que não chegou
                 l("n3", "Consulta", 90, "2026-05-11", "c-saude", expense("Beto"), paid=False),
                 l("n4", "Consulta", 90, "2026-05-11", "c-saude", expense("Beto"), pulado=True),
                 l("n5", "Consulta", 90, "2026-05-11", "c-saude", expense("Beto", volta=90)),  # voltou tudo
                 l("n6", "Mercado", 90, "2026-05-11", "c-mercado", expense("Beto")),  # mudou de categoria
                 l("n7", "Consulta", 90, "sem data", "c-saude", expense("Beto")),
                 *[month(m) for m in range(1, 9)], month(9, go_to=False), month(10, value=80, go_to=expense("", "")), recurrings=[SCHOOL])
        d["lancamentos"][-2]["ir"] = None  # este mês do fixo não abate
        r = I.summary(d, TODAY)
        self.assertEqual((r["ano"], r["anos"]), (2026, [2026]))
        self.assertEqual([(p["nome"], p["saude"]["total"], p["educacao"]["total"], p["educacao"]["abate"], p["educacao"]["falta"], p["abate"]) for p in r["pessoas"]],
                         [("Ana", 500, 0, 0, LIMIT, 500), ("Beto", 250, 0, 0, LIMIT, 250), ("Davi", 0, 4000, LIMIT, 0, LIMIT),
                          ("Falta dizer de quem", 0, 80, 80, 3481.5, 80)])
        self.assertEqual(r["pessoas"][0]["saude"]["itens"], [{"nome": "Dentista Lume", "doc": CPF, "valor": 500}], "o mesmo CPF, uma linha")
        self.assertEqual((r["sem_doc"], r["abate"]), (["Consulta", "Escola Aurora"], round(830 + LIMIT, 2)))
        self.assertEqual(I.rows(r)[:2] + I.rows(r)[-1:], [("pessoa", "Ana", "", "R$ 500,00"), ("item", "Dentista Lume", "Saúde · 529.982.247-25", "R$ 500,00"),
                                                              ("nota", "Educação: faltam R$ 3.481,50 para o limite.", "", "")])
        self.assertIn(("nota", "Educação: abate até R$ 3.561,50, o limite por pessoa.", "", ""), I.rows(r))
        self.assertIn(("item", "Consulta", "Saúde · falta o CPF ou CNPJ", "R$ 250,00"), I.rows(r))

    def test_o_ano(self):
        d = home(l("a", "Dentista", 300, "2025-03-10", "c-saude", expense("Ana")), l("b", "Dentista", 100, "2026-01-10", "c-saude", expense("Ana")))
        self.assertEqual([I.summary(d, h)["ano"] for h in (date(2026, 2, 1), date(2026, 5, 31), date(2026, 6, 1), date(2027, 1, 2))], [2025, 2025, 2026, 2026])
        self.assertEqual([I.summary(d, TODAY, a)["ano"] for a in (2025, 2019, None)], [2025, 2026, 2026])
        self.assertEqual(I.summary(home(d["lancamentos"][0]), TODAY)["ano"], 2025, "só há um ano")
        self.assertIsNone(I.summary(home(), TODAY))


class TestLimit(unittest.TestCase):
    def rules(self, *rows):
        self.addCleanup(I.use_table, tables.TABLES.data(tables.INCOME_TAX))
        I.use_table({"educacao": [{"ano": y, "limite": v, "fonte": ""} for y, v in rows]})

    def notes(self, year):
        d = home(l("a", "Escola Aurora", 4200, f"{year}-03-10", "c-educacao", expense("Davi")))
        r = I.summary(d, date(year, 12, 1), year)
        return I.notes_list(r)[1], r["abate"]

    def test_each_year_has_its_own(self):
        self.rules((2025, 3561.50), (2026, 4000), (2027, 5000))
        self.assertEqual(self.notes(2025), ("Limite da educação: R$ 3.561,50 por pessoa, a regra dos gastos de 2025.", 3561.50))
        self.assertEqual(self.notes(2026), ("Limite da educação: R$ 4.000,00 por pessoa, a regra dos gastos de 2026.", 4000))
        self.assertEqual(self.notes(2027)[1], 4200, "tudo cabe no limite")

    def test_the_year_without_a_rule_uses_the_newest_and_says_so(self):
        self.rules((2025, 3561.50), (2026, 4000))
        self.assertEqual(self.notes(2028), ("A Receita não publicou o limite da educação de 2028: a conta usa o de 2026, R$ 4.000,00 por pessoa.", 4000))
        self.assertEqual(self.notes(2020), ("Limite da educação: R$ 3.561,50 por pessoa, a regra dos gastos de 2025.", 3561.50))
        self.assertIn("a conta usa o de 2026", I.text(home(l("a", "Escola", 10, "2027-03-10", "c-educacao", expense("Davi"))), date(2027, 5, 1), 2027)["regra"])

    def test_the_table(self):
        good = tables.TABLES.data(tables.INCOME_TAX)
        self.assertEqual({row["limite"] for row in good["educacao"]}, {LIMIT})
        for change in (lambda d: d.clear(), lambda d: d.update(educacao=[]), lambda d: d.update(educacao=[2026]), lambda d: d["educacao"][0].update(ano="2016"), lambda d: d["educacao"][0].update(ano=True),
                       lambda d: d["educacao"][0].update(limite="3561.50"), lambda d: d["educacao"][0].update(limite=0), lambda d: d["educacao"][0].update(limite=1e9),
                       lambda d: d["educacao"][0].update(limite=float("nan")), lambda d: d["educacao"].reverse(), lambda d: d["educacao"].append(dict(d["educacao"][-1]))):
            bad = copy.deepcopy(good)
            change(bad)
            with self.subTest(str(bad)[:80]), self.assertRaises(ValueError):
                I.check_table(bad)

    def test_a_newer_one_is_used_at_once(self):
        self.addCleanup(I.use_table, tables.TABLES.data(tables.INCOME_TAX))
        with mock.patch.object(tables.TABLES, "data", lambda name: {"educacao": [{"ano": 2026, "limite": 5000, "fonte": ""}]}):
            tables.TABLES.changed(tables.INCOME_TAX)
        self.assertEqual(I.education_limit(2026), (5000, 2026))


class TestReport(unittest.TestCase):
    def setUp(self):
        self.today = date.today()
        a = self.today.year - 1
        self.d = home(l("a", "Dentista <Lume>", 300, f"{a}-03-10", "c-saude", expense("Ana", CPF)), l("b", "Escola Aurora", 700, f"{a}-04-10", "c-educacao", expense("Davi")),
                      l("c", "Consulta", 250, f"{self.today.year}-01-01", "c-saude", expense("Beto")))
        self.a = a

    def test_na_pagina_e_no_pdf(self):
        h = S.generate_charts_report(self.d, part=True, tax_year=self.a).decode().replace("\u00a0", " ")
        self.assertIn(f"Imposto de renda {self.a + 1}</span>", h)
        self.assertIn("<td>Dentista &lt;Lume&gt;<small>Saúde · 529.982.247-25</small></td><td class=n>R$ 300,00</td>", h)
        self.assertIn(f'href="{tables.address("health_expenses")}" target="_blank" rel="noopener"', h)
        with mock.patch.object(tables, "address", return_value=""):
            h2 = S.generate_charts_report(self.d, part=True, tax_year=self.a).decode()
        self.assertNotIn("Ver as regras na Receita", h2, "a página saiu do ar: a frase diz onde procurar")
        self.assertIn("As regras estão no site da Receita, em Despesas dedutíveis.", h2)
        self.assertIn(I.notes_list(I.summary(self.d, self.today, self.a))[1], h)
        self.assertNotIn("Beto", h)
        esc = json.loads(h.split('data-escolhas="')[1].split('"')[0].replace("&quot;", '"'))
        self.assertEqual((esc["ano_ir"], esc["anos_ir"], "imposto" in esc["cartoes"]), (self.a, [self.a + 1, self.a], True))
        tx = [t for pg in read_pdf(S.generate_charts_report_pdf(self.d, tax_year=self.a)) for t in pg]
        tx = [t.replace("\u00a0", " ") for t in tx]
        for t in (f"Imposto de renda {self.a + 1}", "Dentista <Lume>", "Saúde · 529.982.247-25", "R$ 700,00", "Educação: faltam R$ 2.861,50 para o limite."):
            self.assertIn(t, tx)
        self.assertNotIn("Beto", tx)

    def test_sem_nada_marcado_o_cartao_nao_existe(self):
        d = home(l("a", "Dentista", 300, f"{self.a}-03-10", "c-saude"))
        h = S.generate_charts_report(d, part=True).decode()
        self.assertNotIn("Imposto de renda", h)
        self.assertIn("&quot;anos_ir&quot;: []", h)
        self.assertFalse(any("Imposto de renda" in t for pg in read_pdf(S.generate_charts_report_pdf(d)) for t in pg))
        d = dict(self.d, ajustes=dict(self.d["ajustes"], relatorio_ocultos=["imposto"]))
        self.assertNotIn("Imposto de renda", S.generate_charts_report(d).decode())

    def test_muita_gente_vai_em_mais_de_uma_parte(self):
        d = home(*[l(f"x{i}", f"Consulta {chr(65 + i % 26)}{chr(65 + i // 26)}", 10 + i, f"{self.a}-03-10", "c-saude", expense(f"Pessoa {i % 7}")) for i in range(60)])
        pgs = read_pdf(S.generate_charts_report_pdf(d, tax_year=self.a))
        tx = [t for pg in pgs for t in pg]
        self.assertTrue(any(t.endswith("(continuação)") for t in tx))
        self.assertEqual(sum(t.startswith("Consulta ") for t in tx), 60, "nenhuma linha se perde")
        self.assertEqual(sum(t.startswith("Quem escolhe o desconto simplificado") for t in tx), 1)

    def test_o_ano_do_pedido(self):
        self.assertEqual([S._tax_year({"ano": [x]}) for x in ("2025", "abc", "")] + [S._tax_year({})], [2025, None, None, None])


class TestTools(unittest.TestCase):
    def asks(self, d, name, **a):
        return F.call_fn(name, a, d, TODAY)[0]

    def test_marcar_e_tirar(self):
        d = home(l("a", "Dentista", 300, "2026-03-10", "c-saude", expense("Ana", CPF)), l("m", "Mercado", 50, "2026-03-10", "c-mercado"), month(2), recurrings=[dict(SCHOOL)])
        by = {x["id"]: x for x in d["lancamentos"]}
        self.asks(d, "editar_lancamento", id="a", gasto_de="Beto")
        self.assertEqual(by["a"]["ir"], {"quem": "Beto", "doc": CPF}, "o CPF que ele tinha fica")
        self.asks(d, "editar_lancamento", id="a", abate_no_imposto=False)
        self.assertNotIn("ir", by["a"])
        with self.assertRaisesRegex(definitions.ToolError, "categoria Saúde ou Educação"):
            self.asks(d, "editar_lancamento", id="m", descricao="Feira", abate_no_imposto=True)
        self.assertEqual(by["m"]["descricao"], "Mercado", "o que não vale não muda nada")
        self.asks(d, "editar_lancamento", id="e2", abate_no_imposto=False)
        self.assertIsNone(by["e2"]["ir"], "num mês do fixo, não abater é só daquele mês")
        self.asks(d, "editar_lancamento", id="v:r-esc:2026-03", abate_no_imposto=True, gasto_de="Carla")
        self.assertEqual(d["lancamentos"][-1]["ir"], expense("Carla", CNPJ))
        self.asks(d, "lancar", tipo="despesa", descricao="Exame", valor=90, categoria="c-saude", abate_no_imposto=True, gasto_de="Ana")
        self.assertEqual(d["lancamentos"][-1]["ir"], expense("Ana"))
        self.asks(d, "lancar", tipo="despesa", descricao="Óculos", valor=90, categoria="c-saude", parcelas=3, abate_no_imposto=True)
        self.assertEqual([x["ir"] for x in d["lancamentos"][-3:]], [expense("")] * 3)

    def test_no_fixo(self):
        d = home(month(2), recurrings=[dict(SCHOOL)])
        self.assertIn("abate no imposto", self.asks(d, "editar_fixo", id="r-esc", gasto_de="Carla"))
        self.assertEqual(d["recorrencias"][0]["ir"], expense("Carla", CNPJ))
        self.assertEqual(I.summary(d, TODAY)["pessoas"][0]["nome"], "Carla", "vale para os meses já lançados")
        self.asks(d, "editar_fixo", id="r-esc", abate_no_imposto=False)
        self.assertIsNone(I.summary(d, TODAY))
        self.asks(d, "novo_fixo", tipo="despesa", descricao="Plano Solaris", valor=400, data="2026-12-10", categoria="c-saude", abate_no_imposto=True, gasto_de="Ana")
        self.assertEqual(d["recorrencias"][-1]["ir"], expense("Ana"))

    def test_a_leitura_sem_nenhum_numero(self):
        d = home(l("a", "Dentista", 300, "2026-03-10", "c-saude", expense("Ana", CPF)), l("b", "Creche", 80, "2026-03-10", "c-educacao", expense("Davi")))
        t = self.asks(d, "imposto_de_renda")
        r = json.loads(t)
        self.assertEqual((r["ano_dos_gastos"], r["declaracao_de"], r["abate_ao_todo"], r["falta_o_cpf_ou_cnpj_de"]), (2026, 2027, 380, ["Creche"]))
        self.assertEqual(r["pessoas"][1], {"nome": "Davi", "saude": 0, "educacao": 80, "educacao_que_abate": 80, "falta_para_o_limite_da_educacao": 3481.5, "quem_recebeu": ["Creche"]})
        self.assertNotIn(CPF, t)
        self.assertNotIn("529.982", t)
        for name, a in (("lancamentos", {"mes": "2026-03"}), ("resumo", {})):  # nem nas outras
            self.assertNotIn(CPF, self.asks(d, name, **a))
        self.assertIn("Nenhum gasto de 2024", self.asks(d, "imposto_de_renda", ano=2024))
        self.assertIn("fim da despesa de Saúde ou de Educação", self.asks(home(), "imposto_de_renda"))


if __name__ == "__main__":
    unittest.main()
