"""O imposto dos investimentos na tela: a mesma conta do servidor, o Aplicado em e a outra alíquota na ficha, o Fundo imobiliário e o cartão Tabelas de
Configurações › Dados. Valores, bancos e pessoas inventados."""
import json
import os
import unittest
from datetime import date

from tests.base import INDICES, ROOT
from tests.screen_base import BANKS, WIDTH, RULER, Screen, base
from services import cash_or_installments
from services import calc
from data import tables
from services import investment_tax as tax

SAVE = '[data-a="f-salvar"]:not([data-mais])'
AFTER = date(2027, 1, 4)
with open(os.path.join(ROOT, "app", "tables", "investment-tax.json"), encoding="utf-8") as f:
    BUNDLED = json.load(f)


def inv(**more):
    return {"id": "i1", "nome": "LCI Sol", "banco": "b-azul", "tipo": "lci", "valor": 10000, "data_valor": "2026-11-02", "indexador": "pre", "taxa": 12, "liquidez": "vencimento",
            "criado_em": "2026-11-02T10:00:00", **more}


class TestSameAsServer(Screen):
    KINDS = (*calc.KINDS, "rdb", "lca", "conta", None)
    DAYS = (0, 180, 181, 360, 361, 720, 721, 5000)
    CASES = ({}, {"aplicado_em": "2026-12-31"}, {"aplicado_em": "2027-01-01"}, {"criado_em": "2026-10-01T10:00:00", "data_valor": "2027-02-01"}, {"data_valor": "2027-02-01"},
             {"aplicado_em": "lixo"}, {"aliquota": 12.5}, {"aliquota": 0}, {"aliquota": "8"}, {"aliquota": 70})

    def test_every_kind_day_and_date(self):
        rows = [{"tipo": k, **c} for k in self.KINDS for c in self.CASES] + [{"produto": k} for k in ("lci", "lca", "cdb", "tesouro")]
        for today in (date(2026, 11, 2), AFTER):
            here = self.js("a[0].map(x => { const b = T.taxBands(x, a[1]); return [b, a[2].map(d => T.taxRate(b, d)), T.appliedOn(x, a[1]), T.isSpecial(x)]; })", [rows, today.isoformat(), self.DAYS])
            for row, got in zip(rows, here, strict=True):
                bands = tax.tax_bands(row, today)
                self.assertEqual(got, [bands, [tax.tax_rate(bands, d) for d in self.DAYS], tax.applied_on(row, today), tax.is_special(row)], (row, today))

    def test_the_accounts_that_use_it_in_2027(self):
        self.pg.clock.set_fixed_time("2027-01-04T10:00:00-03:00")
        self.addCleanup(lambda: self.pg.clock.set_fixed_time("2026-11-02T10:00:00-03:00"))
        invs = [inv(id="a", data_valor="2026-12-20", liquidez="diaria"), inv(id="b", data_valor="2027-01-02", criado_em="2027-01-02T10:00:00", taxa=12.3, liquidez="diaria"),
                inv(id="c", tipo="cdb", taxa=13, data_valor="2027-01-02", liquidez="diaria", aliquota=10)]
        for some in (invs, invs[1:], invs[2:], invs[:1], []):
            d = base(investimentos=some)
            self.use(d)
            here, there = self.js("T.reserveIncome()"), calc.income_reserve(d, AFTER)
            self.assertAlmostEqual(here["r"], there["r"], places=9)
            self.assertEqual(here["tax"], there["tax"])
            self.assertAlmostEqual(self.js("T.actualEconomia(50, 500).real"), calc.actual_economia(50, 500, there)["real"], places=6)
            self.assertAlmostEqual(self.js("T.comparesPurchase(1000, 12, 90).dif"), cash_or_installments.compare({**d, "categorias": []}, 1000, 12, 90, AFTER)["dif"], places=2)
        self.use(base(investimentos=invs))
        for x in (*invs, {"produto": "lca", "indexador": "cdi_pct", "taxa": 95, "vencimento": "2028-05-01"}, {"produto": "cdb", "indexador": "cdi_pct", "taxa": 110}):
            self.assertEqual(self.js("T.equivalent(a)", x), calc.equivalent(x, INDICES, AFTER), x)
            self.assertEqual(self.js("T.compareMine(a)", x), calc.compare_mine(x, invs, INDICES, AFTER), x)

    def test_the_server_table_rules_here_too(self):
        new = json.loads(json.dumps(BUNDLED["data"]))
        new["fixa"]["fii"] = [{"desde": "2005-01-01", "aliquota": 17}]
        self.addCleanup(self.js, "T.useTaxTable(null)")
        self.assertEqual(self.js("(T.useTaxTable(a), T.taxBands({ tipo: 'fii' }))", new), [[None, 17]])
        self.assertEqual(self.js("(T.useTaxTable(null), T.taxBands({ tipo: 'fii' }))"), [[None, 20]])


class TestProjection(Screen):
    def last(self, *invs, contribution=0):
        self.use(base(investimentos=list(invs)))
        return self.js(f"T.projectAhead(T.S.d.investimentos, 1, {contribution}, true).pts.at(-1).valor")

    def test_at_the_end_of_a_month_no_month_is_missing(self):
        """No dia 31, a projeção dizia mar/27 duas vezes e nenhum fev/27: o mês sem esse dia fica com o último dele."""
        self.addCleanup(lambda: self.pg.clock.set_fixed_time("2026-11-02T10:00:00-03:00"))
        self.pg.clock.set_fixed_time("2027-01-31T10:00:00-03:00")
        self.use(base(investimentos=[inv()]))
        self.assertEqual(self.js("T.projectAhead(T.S.d.investimentos, 1, 0, true).pts.map(p => T.iso(new Date(p.t)).slice(5))"),
                         ["01-31", "02-28", "03-31", "04-30", "05-31", "06-30", "07-31", "08-31", "09-30", "10-31", "11-30", "12-31", "01-31"])

    def test_each_one_pays_its_own(self):
        self.assertAlmostEqual(self.last(inv()), 11200, places=4)
        self.assertAlmostEqual(self.last(inv(aplicado_em="2027-01-01")), 10000 + 1200 * 0.95, places=4)
        self.assertAlmostEqual(self.last(inv(tipo="fii")), 10000 + 1200 * 0.8, places=4)
        self.assertAlmostEqual(self.last(inv(tipo="acoes")), 10000 + 1200 * 0.85, places=4)
        self.assertAlmostEqual(self.last(inv(tipo="acoes", aliquota=20)), 10000 + 1200 * 0.8, places=4)
        self.assertAlmostEqual(self.last(inv(tipo="previdencia")), 11200, places=4)

    def test_a_future_deposit_follows_the_rule_of_its_day(self):
        free, bundled = self.last(inv(), contribution=500), BUNDLED["data"]["regressiva"]
        self.addCleanup(self.js, "T.useTaxTable(null)")
        self.js("(T.useTaxTable({ ...a, regressiva: [...a.regressiva, { desde: '2027-04-01', faixas: [[null, 0]] }] }), true)", {**BUNDLED["data"], "regressiva": bundled})
        self.assertGreater(self.last(inv(), contribution=500), free, "metade do ano adiante, a regra nova já vale")


class TestForm(Screen):
    def edit(self, *invs, ui=None):
        self.open_(base(bancos=BANKS, investimentos=list(invs)), ui={"tab": "investimentos", **(ui or {})})
        self.click('#app .invest[data-id="i1"]')
        self.assertEqual(self.sheet(), "Editar investimento")

    def saved(self):
        return next(i for i in self.data()["investimentos"] if i["id"] == "i1")

    def open_tax(self):
        if self.account('.page-sheet [data-fold="inv-imposto"].shut'):
            self.click('.page-sheet [data-fold="inv-imposto"] > .lbl')

    def test_the_date_shows_only_where_it_decides(self):
        self.edit(inv(tipo="cdb"))
        self.assertEqual((self.account("#f-aplicado"), self.text("#adjust-tax")), (0, "· 22,5% a 15%"))
        for kind, label in (("fii", "· 20%"), ("acoes", "· 15%"), ("previdencia", "· Não desconta"), ("lci", "· Isento")):
            self.click(f'.page-sheet [data-a="f-tipo"][data-v="{kind}"]')
            self.assertEqual((self.text("#adjust-tax"), self.account("#f-aplicado")), (label, int(kind == "lci")), kind)
        for kind in ("dinheiro", "bens"):
            self.click(f'.page-sheet [data-a="f-tipo"][data-v="{kind}"]')
            self.assertEqual(self.account('.page-sheet [data-fold="inv-imposto"]'), 0, "sem imposto, sem o campo")

    def test_an_lci_applied_in_2027(self):
        self.pg.clock.set_fixed_time("2027-03-01T10:00:00-03:00")
        self.addCleanup(lambda: self.pg.clock.set_fixed_time("2026-11-02T10:00:00-03:00"))
        self.edit(inv(data_valor="2027-02-01"))
        self.assertEqual((self.pg.input_value("#f-aplicado"), self.text("#adjust-tax")), ("2026-11-02", "· Isento"), "o dia do cadastro, e não o do saldo")
        self.assertIn("Antes de 01/01/2027: isento. A partir de 01/01/2027: 5%.", self.sheet_text())
        self.fill_in("#f-aplicado", "2027-01-15")
        self.assertEqual(self.text("#adjust-tax"), "· 5%")
        self.click(SAVE)
        self.assertEqual(self.saved()["aplicado_em"], "2027-01-15")
        self.assertNotIn("aliquota", self.saved())

    def test_a_new_lci_follows_the_day_of_its_value(self):
        self.pg.clock.set_fixed_time("2027-03-01T10:00:00-03:00")
        self.addCleanup(lambda: self.pg.clock.set_fixed_time("2026-11-02T10:00:00-03:00"))
        self.open_(base(bancos=BANKS), ui={"tab": "investimentos"})
        self.click('#nav [data-a="novo"]')
        self.click('.page-sheet [data-a="f-tipo"][data-v="lci"]')
        self.assertEqual((self.pg.input_value("#f-aplicado"), self.text("#adjust-tax")), ("2027-03-01", "· 5%"))
        self.fill_in("#f-data", "2026-12-20")
        self.assertEqual((self.pg.input_value("#f-aplicado"), self.text("#adjust-tax")), ("2026-12-20", "· Isento"))

    def test_another_rate(self):
        self.edit(inv(tipo="fii"))
        self.assertEqual(self.account('.page-sheet [data-fold="inv-imposto"].shut'), 1, "fechado: só abre quem precisa")
        self.open_tax()
        self.assertEqual((self.pg.input_value("#f-tax-rate"), self.pg.get_attribute("#f-tax-rate", "placeholder")), ("", "20"))
        self.assertIn("Sem um número aqui, vale a alíquota da tabela: 20%.", self.sheet_text())
        self.fill_in("#f-tax-rate", "80")
        self.click(SAVE)
        self.assertEqual(self.texts(".page-sheet .msg-error"), ["De 0 a 50%."])
        self.fill_in("#f-tax-rate", "12,5")
        self.assertEqual(self.text("#adjust-tax"), "· 12,5%")
        self.click(SAVE)
        self.assertEqual(self.saved()["aliquota"], 12.5)
        self.click('#app .invest[data-id="i1"]')
        self.open_tax()
        self.assertEqual(self.pg.input_value("#f-tax-rate"), "12,5")
        self.fill_in("#f-tax-rate", "")
        self.assertEqual(self.text("#adjust-tax"), "· 20%")
        self.click(SAVE)
        self.assertNotIn("aliquota", self.saved())

    def test_the_field_has_the_measures_of_the_others(self):
        self.edit(inv(tipo="fii"))
        self.open_tax()
        self.assertEqual(self.pg.evaluate(RULER % ('[data-fold="inv-imposto"] .prefix', '[data-fold="inv-rend"] .prefix')), [])
        self.assertEqual(self.pg.evaluate(RULER % ('[data-fold="inv-imposto"] > .lbl', '[data-fold="inv-rend"] > .lbl')), [])
        for width in (390, 320):
            self.pg.set_viewport_size({"width": width, "height": 844})
            self.pg.wait_for_timeout(300)  # os botões se ajeitam depois que a largura muda
            self.assertEqual({**self.pg.evaluate(WIDTH), "cortados": []}, {"passa": False, "fora": [], "cortados": []}, width)  # o Fechar tudo da janela é só o ícone
        self.pg.set_viewport_size({"width": 390, "height": 844})

    def test_a_paper_ending_in_11_may_be_a_reit(self):
        self.edit(inv(tipo="acoes", ticker="CASA11", qtd=5, indexador="estimado", taxa=10, cotacao={"preco": 100, "em": "2026-11-02"}))
        self.assertIn("É um fundo imobiliário? O imposto é outro.", self.text("#adjust-paper"))
        self.fill_in("#f-ticker", "BOLA3")
        self.assertNotIn("fundo imobiliário", self.text("#adjust-paper"))
        self.fill_in("#f-ticker", "CASA11")
        self.click('#adjust-paper [data-a="f-tipo"]')
        self.assertEqual((self.text('.page-sheet [data-a="f-tipo"].on'), self.pg.input_value("#f-ticker")), ("Fundo imobiliário", "CASA11"))
        self.assertNotIn("É um fundo", self.text("#adjust-paper"))
        self.click(SAVE)
        got = self.saved()
        self.assertEqual((got["tipo"], got["ticker"], got["qtd"], got["cotacao"]["preco"]), ("fii", "CASA11", 5, 100))

    def test_who_already_had_it_changes_nothing(self):
        old = inv(tipo="acoes", ticker="CASA11", qtd=5, indexador="estimado", taxa=10)
        self.edit(old)
        self.click(SAVE)
        self.assertEqual((self.saved()["tipo"], self.saved().get("aplicado_em"), self.saved().get("aliquota")), ("acoes", None, None))

    def test_without_the_first_day_the_old_one_is_kept(self):
        old = inv(tipo="cdb", data_valor="2026-06-01")
        del old["criado_em"]
        self.edit(old)
        self.type_in("#f-value", "1200000")
        self.click(SAVE)
        self.assertEqual((self.saved()["data_valor"], self.saved()["aplicado_em"]), ("2026-11-02", "2026-06-01"))

    def test_a_deposit_under_another_rule_is_told(self):
        self.pg.clock.set_fixed_time("2027-01-04T10:00:00-03:00")
        self.addCleanup(lambda: self.pg.clock.set_fixed_time("2026-11-02T10:00:00-03:00"))
        self.edit(inv())
        self.click('.page-sheet [data-a="inv-aplicar"]')
        warning = "Nesta data, o imposto é outro: 5%."
        self.assertIn(warning, self.sheet_text())
        self.fill_in("#ap-data", "2026-12-30")
        self.assertNotIn(warning, self.sheet_text())

    def test_the_split_by_kind_gives_each_its_color(self):
        kinds = ("acoes", "ouro", "fii", "outro")
        self.open_(base(bancos=BANKS, investimentos=[inv(id=k, tipo=k) for k in kinds]), ui={"tab": "investimentos", "gAgrup": "tipo"})
        colors = self.js("Object.fromEntries(T.groups(T.S.d.investimentos, 'tipo').map(g => [g.k, [g.nome, g.cor]]))")
        self.assertEqual(colors, {"acoes": ["Ações", "var(--c7)"], "ouro": ["Ouro", "var(--c8)"], "fii": ["Fundo imobiliário", "var(--c9)"], "outro": ["Outro", "var(--c0)"]})


class TestTablesCard(Screen):
    def card(self, reply="{ changed: [], failed: 0, tables: T.S.tables }"):
        self.open_(base(bancos=BANKS, investimentos=[inv()]))
        self.js(f"(T.api.refreshTables = async () => ({reply}), true)")
        self.go_to_more("config", "dados")

    def test_what_it_shows(self):
        self.card()
        day = date.fromisoformat(BUNDLED["updated"])
        rows = self.texts("#tabelas .ot")
        self.assertEqual((rows[0], [r.split("\n")[0] for r in rows]), (f"Imposto dos investimentos\nConferida em {day:%d/%m/%Y}. Ver a fonte",
                                                                     list(tables.TITLES.values())))
        self.assertEqual(self.pg.get_attribute("#tabelas .ot a", "href"), BUNDLED["source"])
        for width in (390, 320):
            self.pg.set_viewport_size({"width": width, "height": 844})
            self.pg.wait_for_timeout(300)  # os botões se ajeitam depois que a largura muda
            self.assertEqual(self.pg.evaluate(WIDTH), {"passa": False, "fora": [], "cortados": []}, width)
        self.pg.set_viewport_size({"width": 390, "height": 844})

    def test_update_now(self):
        new = json.loads(json.dumps(BUNDLED["data"]))
        new["fixa"]["lci"] = [{"desde": "2005-01-01", "aliquota": 7}]
        holidays = {"fixos": [{"dia": "07-02", "nome": "Feriado novo", "desde": 2027}], "da_pascoa": []}
        self.addCleanup(self.js, "(T.useTaxTable(null), T.useHolidays(null), T.useOutsideRules(null), T.S.tables = T.TABLES_BUNDLED, true)")
        for reply, said in (("{ changed: [], failed: 0, tables: T.S.tables }", "As tabelas já estão em dia"),
                            ("{ changed: [], failed: 1, tables: T.S.tables }", "Não consegui buscar agora. Continua valendo a tabela que está aqui."),
                            (f"{{ changed: ['Imposto dos investimentos'], failed: 0, tables: [{{ nome: 'Imposto dos investimentos', conferida: '2027-06-01', fonte: 'https://exemplo.org' }}], investment_tax: {json.dumps(new)}, holiday_rules: {json.dumps(holidays)}, health_plan: {{ reembolso: 45 }}, suggested_names: {{ milhas: ['Milhas Novas'], niveis: ['Nível Novo'], clubes: [] }} }}",
                             "Tabela nova: Imposto dos investimentos")):
            with self.subTest(said):
                self.card(reply)
                self.click('#tabelas [data-a="tables-refresh"]')
                self.assertEqual(self.notice(), said)
        self.assertIn("Conferida em 01/06/2027.", self.text("#tabelas .ot"))
        self.assertEqual(self.js("T.taxBands({ tipo: 'lci' })"), [[None, 7]])
        self.assertEqual(self.js("[T.holiday('2026-07-02'), T.holiday('2027-07-02')]"), ["", "Feriado novo"])
        self.assertEqual(self.js("[T.refundDueDate({ a: 'plano' }), T.refundDueDate({ a: 'plano', prazo: 10 }), T.refundDueDate({ a: 'empresa' })]"), [45, 10, 30])
        self.assertEqual(self.js("[T.suggested('milhas'), T.suggested('niveis')]"), [["Milhas Novas"], ["Nível Novo"]])

    def test_without_the_network(self):
        self.card("await Promise.reject(new Error('Sem conexão.'))")
        self.click('#tabelas [data-a="tables-refresh"]')
        self.assertEqual((self.notice(), self.text("#tabelas button")), ("Sem conexão.", "Atualizar agora"))


if __name__ == "__main__":
    unittest.main()
