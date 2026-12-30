"""Tela: o campo de data da família (o modelo é o Prazo do ResolvIA), num Chromium de verdade, sem servidor (a prévia).
Nada da janela de data do celular: atalhos em botões (Hoje, Amanhã, Sábado, Próx. semana; Hoje e Ontem numa data que
não passa de hoje; Hoje, Ontem e Amanhã num lançamento) e Outra data, que abre o mês ali embaixo, com ‹ e › e os meses
do ano no nome do mês. Vale no lançamento, no investimento (Valor em e Vencimento), no Aplicar mais, no benefício e na
revisão da leitura por IA. O relógio fica em 02/11/2026 (uma segunda). Dados inventados (Ana, Banco Azul)."""
import unittest

from tests.screen_base import Screen, base, BANKS

INV = {"id": "i-cdb", "nome": "CDB Azul", "banco": "b-azul", "tipo": "cdb", "valor": 10000, "data_valor": "2026-08-03", "indexador": "cdi_pct",
       "taxa": 100, "titular": "eu", "liquidez": "diaria", "vencimento": "2028-03-15"}


class DatesScreen(Screen):
    def field(self, id_):
        return f'#sheets [data-dc="{id_}"]'

    def shortcuts(self, id_):
        return self.js(f"[...document.querySelectorAll('{self.field(id_)} .date-choice-ch .chip')].map(b => [b.textContent.trim(), b.dataset.v || '', b.classList.contains('on')])")

    def value(self, id_):
        return self.pg.input_value(f"#{id_}")

    def month_heading(self, id_):
        return self.text(f"{self.field(id_)} .cal-heading")

    def new_expense(self):
        self.go_to("caixa")
        self.click('#nav [data-a="novo"]')
        self.assertEqual(self.sheet(), "Nova despesa")


class TestEntry(DatesScreen):
    def test_atalhos_sem_a_janela_do_celular(self):
        self.open_(base(bancos=BANKS))
        self.new_expense()
        self.assertEqual(self.pg.locator('#sheets input[type="date"]').count(), 0, "nenhum campo de data do celular")
        self.assertEqual(self.text("#lf-data-l"), "Data")
        self.assertEqual(self.shortcuts("lf-data"), [["Hoje", "2026-11-02", True], ["Ontem", "2026-11-01", False], ["Amanhã", "2026-11-03", False],
                                                   ["Outra data", "", False]], "começa em hoje")
        self.click(f'{self.field("lf-data")} [data-v="2026-11-01"]')
        self.assertEqual(self.value("lf-data"), "2026-11-01", "Ontem")
        self.assertEqual([x[0] for x in self.shortcuts("lf-data") if x[2]], ["Ontem"], "o botão escolhido fica marcado")
        self.assertEqual(self.js("T.LF.data"), "2026-11-01", "o lançamento recebe a data")

    def test_outra_data_abre_o_mes_e_escolhe_o_dia(self):
        self.open_(base(bancos=BANKS))
        self.new_expense()
        self.assertEqual(self.pg.locator(f'{self.field("lf-data")} .cal').count(), 0, "o mês fica fechado")
        self.click(f'{self.field("lf-data")} [data-a="dc-cal"]')
        self.assertEqual(self.month_heading("lf-data"), "Novembro de 2026", "abre no mês da data")
        self.assertEqual(self.text(f'{self.field("lf-data")} .cal-d.hoje'), "2", "hoje marcado")
        self.assertEqual(self.pg.get_attribute(f'{self.field("lf-data")} [data-a="dc-cal"]', "aria-expanded"), "true")
        self.assertEqual(self.texts(f'{self.field("lf-data")} .cal-s'), ["D", "S", "T", "Q", "Q", "S", "S"], "domingo primeiro")
        self.click(f'{self.field("lf-data")} [data-a="dc-mes"][data-v="1"]')
        self.assertEqual(self.month_heading("lf-data"), "Dezembro de 2026")
        self.click(f'{self.field("lf-data")} .cal-d[data-v="2026-12-24"]')
        self.assertEqual(self.value("lf-data"), "2026-12-24")
        self.assertEqual(self.pg.locator(f'{self.field("lf-data")} .cal').count(), 0, "escolher fecha o mês")
        self.assertEqual(self.shortcuts("lf-data")[-1], ["24 dez", "", True], "o Outra data mostra o dia escolhido")
        self.pg.wait_for_function("document.querySelector('#sheets [data-a=\"lf-pago\"].on').textContent === 'A pagar'")

    def test_o_mes_aberto_continua_quando_a_janela_se_redesenha(self):
        self.open_(base(bancos=BANKS))
        self.new_expense()
        self.click(f'{self.field("lf-data")} [data-a="dc-cal"]')
        self.click(f'{self.field("lf-data")} [data-a="dc-mes"][data-v="-1"]')
        self.js("(T.renderSheet(), true)")
        self.assertEqual(self.month_heading("lf-data"), "Outubro de 2026", "o mesmo mês, depois de redesenhar")
        self.click(f'{self.field("lf-data")} [data-a="dc-cal"]')
        self.assertEqual(self.pg.locator(f'{self.field("lf-data")} .cal').count(), 0, "Outra data de novo fecha")

    def test_meses_do_ano_no_nome_do_mes(self):
        self.open_(base(bancos=BANKS))
        self.new_expense()
        self.click(f'{self.field("lf-data")} [data-a="dc-cal"]')
        self.click(f'{self.field("lf-data")} .cal-heading')
        self.assertEqual(self.month_heading("lf-data"), "2026", "o ano, com os meses")
        self.assertEqual(self.texts(f'{self.field("lf-data")} .cal-m'), ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"])
        self.click(f'{self.field("lf-data")} [data-a="dc-mes"][data-v="12"]')
        self.assertEqual(self.month_heading("lf-data"), "2027", "› vai para o ano seguinte")
        self.click(f'{self.field("lf-data")} .cal-m[data-v="2027-05"]')
        self.assertEqual(self.month_heading("lf-data"), "Maio de 2027", "o mês escolhido, com os dias")
        self.click(f'{self.field("lf-data")} .cal-d[data-v="2027-05-10"]')
        self.assertEqual(self.value("lf-data"), "2027-05-10")
        self.assertEqual(self.shortcuts("lf-data")[-1][0], "10 mai 2027", "de outro ano, com o ano")

    def test_salva_a_data_escolhida(self):
        self.open_(base(bancos=BANKS))
        self.new_expense()
        self.type_in("#lf-value", "4590")
        self.fill_in("#lf-desc", "Mercado")
        self.click(f'{self.field("lf-data")} [data-v="2026-11-01"]')
        self.click('#sheets [data-a="lf-salvar"]')
        l = [x for x in self.js("T.S.d.lancamentos") if x["descricao"] == "Mercado"]
        self.assertEqual((len(l), l[0]["data"] if l else None), (1, "2026-11-01"))


class TestInvestment(DatesScreen):
    def edit(self):
        self.open_(base(bancos=BANKS, investimentos=[INV]))
        self.js("(T.openInvestment('i-cdb'), true)")
        self.wait()

    def test_valor_em_so_ate_hoje(self):
        self.edit()
        self.assertEqual(self.shortcuts("f-data"), [["Hoje", "2026-11-02", False], ["Ontem", "2026-11-01", False], ["3 ago", "", True]],
                         "Hoje e Ontem; a data de antes no Outra data")
        self.click(f'{self.field("f-data")} [data-a="dc-cal"]')
        self.assertEqual(self.month_heading("f-data"), "Agosto de 2026", "abre no mês da data")
        self.click(f'{self.field("f-data")} [data-a="dc-mes"][data-v="1"]')
        self.click(f'{self.field("f-data")} [data-a="dc-mes"][data-v="1"]')
        self.click(f'{self.field("f-data")} [data-a="dc-mes"][data-v="1"]')
        self.assertEqual(self.month_heading("f-data"), "Novembro de 2026")
        self.assertTrue(self.pg.is_disabled(f'{self.field("f-data")} [data-a="dc-mes"][data-v="1"]'), "nada depois deste mês")
        self.assertTrue(self.pg.is_disabled(f'{self.field("f-data")} .cal-d[data-v="2026-11-03"]'), "nem depois de hoje")
        self.assertFalse(self.pg.is_disabled(f'{self.field("f-data")} .cal-d[data-v="2026-11-02"]'))

    def test_vencimento_longe_pelos_meses_e_sem_data(self):
        self.edit()
        self.assertEqual(self.text("#f-venc-l"), "Vencimento", "1.188.0: sem o (opcional)")
        at = self.shortcuts("f-venc")
        self.assertEqual((at[-2], at[-1]), (["15 mar 2028", "", True], ["Sem data", "", False]), "o vencimento de antes e o Sem data")
        self.click(f'{self.field("f-venc")} [data-a="dc-cal"]')
        self.click(f'{self.field("f-venc")} .cal-heading')
        self.click(f'{self.field("f-venc")} [data-a="dc-mes"][data-v="12"]')
        self.click(f'{self.field("f-venc")} .cal-m[data-v="2029-01"]')
        self.click(f'{self.field("f-venc")} .cal-d[data-v="2029-01-15"]')
        self.assertEqual((self.value("f-venc"), self.js("T.F.vencimento")), ("2029-01-15", "2029-01-15"))
        self.click(f'{self.field("f-venc")} .chip:has-text("Sem data")')
        self.assertEqual((self.value("f-venc"), self.js("T.F.vencimento")), ("", ""), "Sem data tira o vencimento")
        self.assertEqual([x[0] for x in self.shortcuts("f-venc")], ["6 meses", "1 ano", "2 anos", "Outra data"], "sem o Sem data quando não há data; 1.192.0: os atalhos de um vencimento")

    def test_valor_novo_traz_a_data_de_hoje_no_campo(self):
        self.edit()
        self.type_in("#f-value", "1234567")
        self.assertEqual(self.value("f-data"), "2026-11-02")
        self.assertEqual([x[0] for x in self.shortcuts("f-data") if x[2]], ["Hoje"], "o Hoje fica marcado")


class TestOthers(DatesScreen):
    def test_beneficio_desde_e_vale_ate(self):
        self.open_(base(bancos=BANKS, beneficios=[]), ui={"tab": "mais", "maisTela": "beneficios"})
        self.js("(T.openBenefit(null), true)")
        self.wait()
        self.assertEqual([x[0] for x in self.shortcuts("fben-desde")], ["Hoje", "Ontem", "Amanhã", "Outra data"])
        self.assertEqual([x[:2] for x in self.shortcuts("fben-validade")], [["6 meses", "2027-05-02"], ["1 ano", "2027-11-02"], ["2 anos", "2028-11-02"], ["Outra data", ""]], "1.192.0: a validade é daqui a meses ou anos")
        self.click(f'{self.field("fben-validade")} [data-v="2027-11-02"]')
        self.assertEqual(self.js("T.FBEN.validade"), "2027-11-02")

    def test_atalhos_de_sabado_e_proxima_semana_conforme_o_dia(self):
        self.assertEqual(self.js("T.dateShortcuts('futuro', new Date(2026, 10, 6)).map(x => x[0] + ' ' + x[1])"),
                         ["Hoje 2026-11-06", "Amanhã 2026-11-07", "Próx. semana 2026-11-09"], "na sexta, o sábado é amanhã")
        self.assertEqual(self.js("T.dateShortcuts('futuro', new Date(2026, 10, 8)).map(x => x[0] + ' ' + x[1])"),
                         ["Hoje 2026-11-08", "Amanhã 2026-11-09", "Sábado 2026-11-14"], "no domingo, a próxima semana é amanhã")
        self.assertEqual(self.js("T.dateShortcuts('futuro', new Date(2026, 10, 7)).map(x => x[0])"), ["Hoje", "Amanhã", "Sábado", "Próx. semana"],
                         "no sábado, o próximo sábado")

    def test_aplicar_mais_ate_hoje(self):
        self.open_(base(bancos=BANKS, investimentos=[INV]))
        self.js("(T.openInvestment('i-cdb'), true)")
        self.wait()
        self.click('.page-sheet [data-a="inv-aplicar"]')
        self.assertEqual(self.shortcuts("ap-data"), [["Hoje", "2026-11-02", True], ["Ontem", "2026-11-01", False], ["Outra data", "", False]])
        self.click(f'{self.field("ap-data")} [data-v="2026-11-01"]')
        self.assertEqual(self.js("T.AP.data"), "2026-11-01")

    def test_mes_no_escuro_e_no_claro_sem_passar_da_tela(self):
        for theme_name in ("escuro", "claro"):
            self.open_(base(bancos=BANKS, ajustes={"tema": theme_name}))
            self.new_expense()
            self.click(f'{self.field("lf-data")} [data-a="dc-cal"]')
            wid = self.js(f"[document.querySelector('{self.field('lf-data')} .cal').getBoundingClientRect().right, innerWidth]")
            self.assertLessEqual(wid[0], wid[1], f"{theme_name}: o mês cabe na tela")
            days = self.js(f"[...document.querySelectorAll('{self.field('lf-data')} .cal-d')].map(b => Math.round(b.getBoundingClientRect().height))")
            self.assertEqual(len(set(days)), 1, f"{theme_name}: os dias do mesmo tamanho ({set(days)})")


if __name__ == "__main__":
    unittest.main()
