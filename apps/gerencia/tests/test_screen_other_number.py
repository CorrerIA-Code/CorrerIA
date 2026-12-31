"""A tela: o Outro em toda escolha de tempo: o Repetir das contas, a Pausa das horas, o Renova do benefício, o Período da oportunidade e as três
buscas sozinhas das Configurações. Marcado, o Outro abre o número e a unidade; o título fechado, a lista e os avisos dizem o escolhido; o que foi
guardado abre com ele marcado.

O relógio fica em 02/11/2026. Dados inventados (Ana, Beto, Banco Azul...)."""
import itertools
import unittest
from datetime import date, timedelta

from tests.screen_base import BANKS, base, sync_playwright
from tests.test_screen_colors_and_layout import CONTRAST, _Screens
from services import calc  # noqa: E402  (a pasta do app entra no caminho pelo tests.base)

SALT = {"id": "r-sal", "tipo": "receita", "descricao": "Salário da Ana", "valor": 8000, "dia": 5, "inicio": "2026-01", "categoria": "c-salario", "conta": "k-ana"}
THREE_ITEMS = {"id": "r-3", "tipo": "despesa", "descricao": "Condomínio", "valor": 300, "dia": 10, "inicio": "2026-08", "freq": "meses", "cada": 3, "conta": "k-verde"}
TWO_YEARS = {"id": "r-24", "tipo": "despesa", "descricao": "Revisão do carro", "valor": 1200, "dia": 15, "inicio": "2026-03", "freq": "meses", "cada": 24}
HOURS = {"hora_on": True, "hora_fixo": "r-sal", "hora_valor": 50, "hora_mes": 160}
VIP = {"id": "bn-vip", "nome": "Sala VIP", "origem": "conta:k-ana", "tipo": "contagem", "total": 6, "renova": "dias", "cada": 15, "desde": "2026-10-20", "usos": []}
META = {"id": "mt-1", "tipo": "gasto", "origem": "conta:k-ana", "valor": 9000, "periodo": "meses", "cada": 3, "ganha": "Sala VIP"}


def recurring_entry(ident, ym, data, paid):
    """Uma vez do Condomínio já lançada."""
    return {"id": ident, "tipo": "despesa", "descricao": "Condomínio", "valor": 300, "categoria": "", "conta": "k-verde", "cartao": False, "data": data, "pago": paid, "obs": "",
            "recorrencia": "r-3", "competencia": ym}


# o que não cabe no botão (a letra a menos de 3 px da borda), o que não tem 50 px e o respiro de cima do número
MEASUREMENTS = """(() => { const fora = [];
  for (const b of document.querySelectorAll('.seg:has(.on) > button')) { if (!b.getClientRects().length || !b.closest('.form-field, .sub-box')?.querySelector('.other-n')) continue;
    const r = document.createRange(); r.selectNodeContents(b); const t = r.getBoundingClientRect(), e = b.getBoundingClientRect();
    if (Math.min(t.left - e.left, e.right - t.right) < 3 || Math.abs(e.height - 50) > 1 || getComputedStyle(b).fontSize !== '14px') fora.push([b.textContent.trim(), Math.round(e.width), Math.round(e.height), getComputedStyle(b).fontSize]); }
  for (const o of document.querySelectorAll('.other-n')) { const s = o.previousElementSibling.getBoundingClientRect(), p = o.querySelector('.prefix').getBoundingClientRect(), c = o.parentElement.getBoundingClientRect();
    if (Math.round(p.top - s.bottom) !== 10 || Math.abs(p.height - 50) > 1 || p.right > c.right + 1) fora.push(['o número', Math.round(p.top - s.bottom), Math.round(p.height)]); }
  return [fora, document.querySelectorAll('.other-n').length, document.documentElement.scrollWidth <= innerWidth]; })()"""


@unittest.skipUnless(sync_playwright, "precisa do playwright")
class _Other(_Screens):
    def number(self, v):
        """Digita o número do Outro; a janela se desenha de novo logo depois e o cursor fica nele."""
        self.fill_in("#sheets .other-n input", str(v))
        self.pg.wait_for_timeout(520)
        self.assertTrue(self.js("!!document.activeElement.closest('.other-n')"), "o cursor continua no número")

    def measure_unit(self, name):
        self.click(f'#sheets [data-k="cadaUn"][data-v="{name}"]')

    def save(self):
        self.click("#sheets .dialog-footer .btn.pri")

    def other(self):
        """O Outro como está na janela: o número, a unidade marcada, o erro e a ajuda (None: não está marcado)."""
        return self.js("""(() => { const o = document.querySelector('#sheets .other-n'); if (!o) return null; const t = s => o.querySelector(s)?.textContent.trim() || '';
          return [o.querySelector('input').value, t('.seg .on'), t('.msg-error'), t('.help-text')]; })()""")

    def closed(self, name):
        """O que o título do campo diz fechado (e abre de novo)."""
        title = self.pg.locator("#sheets .form-field.fold-c > :is(.lbl, label)").filter(has_text=name).first
        title.click()
        self.wait()
        t = title.locator(".fl-val").inner_text()
        title.click()
        self.wait()
        return t

    def fits(self, how_many=1):
        """Em cada largura e nos dois temas: nada cortado, 50 px, 10 px até o número e a letra que dá para ler."""
        for w, theme_name in itertools.product((390, 320, 1000, 1280), ("claro", "escuro")):
            with self.subTest(largura=w, tema=theme_name):
                self.width(w)
                self.theme_name(theme_name)
                self.pg.wait_for_timeout(200)
                self.assertEqual(self.js(MEASUREMENTS), [[], how_many, True])
                self.assertEqual(self.pg.evaluate(CONTRAST, ".form-field:has(.other-n) *, .sub-box:has(.other-n) *"), [])


class TestRepeat(_Other):
    def new_one(self, kind="despesa", value="30000", **home):
        home.setdefault("bancos", BANKS)
        self.open_(base(**home), ui={"tab": "mais", "maisTela": "caixa"})
        self.js("(T.openEntry(null, { tipo: a }), true)", kind)
        self.wait()
        self.fill_in("#lf-value", value)
        self.fill_in("#lf-desc", "Condomínio")
        self.click('#sheets [data-k="repete"][data-v="meses"]')

    def test_a_cada_tres_meses(self):
        self.new_one()
        self.assertEqual(self.texts('#sheets [data-k="repete"]'), ["Uma vez", "Todo mês", "Todo ano", "Parcelado", "Outro"])
        self.assertTrue(self.js("""document.querySelector('#sheets [data-k="repete"][data-v="meses"] svg').innerHTML.replace(/<!--.*?-->/g, '') === new DOMParser().parseFromString(T.ic('edit'), 'text/html').querySelector('svg').innerHTML"""), "o lápis")
        self.assertEqual(self.other(), ["3", "Meses", "", "Depois desta, em 2 de fevereiro de 2027."])
        self.assertEqual(self.closed("Repetir"), "· A cada 3 meses")
        self.number("6")
        self.assertEqual(self.other()[3], "Depois desta, em 2 de maio de 2027.")
        self.number("")
        self.assertEqual((self.other()[3], self.closed("Repetir")), ("", "· Nenhum"), "nunca só «Outro»")
        self.number("3")
        self.save()
        self.assertEqual(self.notice(), "Fixo cadastrado: aparece a cada 3 meses")
        r = self.data()["recorrencias"][0]
        self.assertEqual((r["freq"], r["cada"], r["inicio"], r["dia"], r["valor"]), ("meses", 3, "2026-11", 2, 300))

    def test_o_que_fica_guardado(self):
        for n, unit, stays, notice in (("2", "anos", ("meses", 24), "a cada 2 anos"), ("1", "anos", ("anual", None), "todo ano"), ("12", "meses", ("anual", None), "todo ano"),
                                   ("1", "meses", (None, None), "todo mês"), ("120", "meses", ("meses", 120), "a cada 10 anos")):
            with self.subTest(n=n, un=unit):
                self.new_one()
                self.measure_unit(unit)
                self.number(n)
                self.save()
                r = self.data()["recorrencias"][0]
                self.assertEqual((r.get("freq"), r.get("cada")), stays)
                self.assertEqual(self.notice(), "Fixo cadastrado: aparece " + notice)

    def test_fora_da_faixa(self):
        self.new_one()
        for n, unit, band in (("601", "meses", "De 1 a 600 meses."), ("0", "meses", "De 1 a 600 meses."), ("51", "anos", "De 1 a 50 anos."), ("", "anos", "De 1 a 50 anos.")):
            with self.subTest(n=n, un=unit):
                self.measure_unit(unit)
                self.number(n)
                self.assertEqual(self.other()[2], "", "só avisa ao salvar")
                self.save()
                self.assertEqual(self.other()[2], band)
                self.assertEqual(self.data()["recorrencias"], [])
        self.number("2")
        self.assertEqual(self.other()[2], "", "digitando de novo, o aviso sai")
        self.save()
        self.assertEqual(self.data()["recorrencias"][0]["cada"], 24)

    def test_so_algarismos(self):
        self.new_one()
        self.number("a18")
        self.assertEqual(self.other()[0], "18")

    def test_cabe_em_toda_largura(self):
        self.new_one()
        self.fits()

    def test_o_fim_de_semana_nao_encosta_nas_bordas(self):
        """A 320 px, os nomes do Se cair no fim de semana ou feriado iam em três linhas, da borda de cima à de baixo. A 360 e poucos também, com a
        letra daqui, e a 390 com a do GitHub: até 480 px, dois numa linha e o terceiro embaixo."""
        self.new_one()
        for w in (320, 361, 375, 390, 430, 480, 500, 1280):
            with self.subTest(largura=w):
                self.width(w)
                self.pg.wait_for_timeout(200)
                days_off = self.js("""[...document.querySelectorAll('#sheets [data-k="fds"]')].map(b => { const r = document.createRange(); r.selectNodeContents(b); const t = r.getBoundingClientRect(), e = b.getBoundingClientRect();
                    return [Math.round(e.height), Math.min(t.top - e.top, e.bottom - t.bottom) >= 6]; })""")
                self.assertEqual(days_off, [[50, True]] * 3)

    def test_nos_fixos_o_de_tempos_em_tempos(self):
        self.open_(base(bancos=BANKS, recorrencias=[THREE_ITEMS, TWO_YEARS, dict(THREE_ITEMS, id="r-a", descricao="IPVA", freq="anual"), dict(THREE_ITEMS, id="r-m", descricao="Aluguel", freq=None)]), ui={"tab": "mais", "maisTela": "caixa"})
        self.assertEqual(self.text("#fixos-outros h2"), "De tempos em tempos")
        rows = self.texts("#fixos-outros .bank-row")
        self.assertEqual(len(rows), 2)
        self.assertIn("A cada 3 meses, próxima em 10 de novembro", rows[0] + rows[1])
        self.assertIn("A cada 2 anos, próxima em 15 de março de 2028", rows[0] + rows[1])
        self.assertEqual((self.texts("#fixos .bank-row b"), self.texts("#fixos-ano .bank-row b")), (["Aluguel"], ["IPVA"]), "os de antes ficam onde estavam")
        self.assertIn("R$ 300", self.text("#fixos .more-head"), "o total por mês dos Gastos não junta o de três em três")

    def test_a_proxima_vez_editar_apagar_e_pagar(self):
        self.open_(base(bancos=BANKS, recorrencias=[THREE_ITEMS]), ui={"tab": "mais", "maisTela": "caixa"})
        self.click('#fixos-outros [data-id="r-3"]')
        self.assertIn("Gasto fixo, a cada 3 meses, dia 10. Valor de cada vez: R$ 300,00. Falta confirmar esta vez.", self.sheet_text())
        self.assertEqual(self.texts("#sheets .dialog-footer .btn")[-2:], ["Salvar só esta vez", "Salvar todas as vezes"])
        self.fill_in("#lf-value", "35000")
        self.click('#sheets .dialog-footer .btn:has-text("Salvar todas as vezes")')
        self.assertEqual(self.data()["recorrencias"][0], dict(THREE_ITEMS, valor=350, obs="", cartao=False, categoria="") | {k: v for k, v in self.data()["recorrencias"][0].items() if k not in THREE_ITEMS}, "a frequência fica")
        self.click('#fixos-outros [data-id="r-3"]')
        self.click("#sheets .dialog-footer [data-a='lf-excluir']")
        self.assertIn("Condomínio é um gasto fixo, a cada 3 meses.", self.sheet_text())
        # como nos outros fixos, o toque na linha abre a vez depois deste mês
        self.assertEqual(self.texts('#sheets .dialog-footer [data-a="escolha"]'), ["Só o de fevereiro de 2027", "Parar a partir de fevereiro de 2027", "Apagar o fixo"])
        self.click('#sheets [data-a="escolha"]')
        self.assertEqual([(x["competencia"], x["pulado"]) for x in self.data()["lancamentos"]], [("2027-02", True)])
        self.assertEqual(self.js("T.nextTime(T.S.d.recorrencias[0])"), "2026-11-10", "a de novembro continua")

    def change_the_month(self, data, ident="r-3", **fields):
        """Abre a próxima vez do fixo, leva a data para outro mês e toca em Salvar todas as vezes."""
        self.click(f'#fixos-outros [data-id="{ident}"], #fixos-ano [data-id="{ident}"]')
        self.fill_in("#lf-data", data)
        self.click('#sheets .dialog-footer .btn:has-text("Salvar tod")')
        return self.data()["recorrencias"][0]

    def test_a_data_em_outro_mes_leva_as_proximas_vezes(self):
        """Antes, só o dia mudava: o de fevereiro levado para 20 de março ficava em 20 de fevereiro."""
        self.open_(base(bancos=BANKS, recorrencias=[THREE_ITEMS]), ui={"tab": "mais", "maisTela": "caixa"})
        r = self.change_the_month("2027-03-20")
        self.assertEqual((r["inicio"], r["dia"]), ("2026-12", 20), "a de novembro, que falta, também anda um mês")
        self.assertEqual([ym for ym in ("2026-08", "2026-11", "2026-12", "2027-01", "2027-02", "2027-03", "2027-06") if calc.active_in(r, ym)], ["2026-12", "2027-03", "2027-06"])
        self.assertEqual(self.data()["lancamentos"][0] | {"id": ""}, {"id": "", "tipo": "despesa", "descricao": "Condomínio", "valor": 300, "categoria": "", "conta": "k-verde", "cartao": False,
                         "data": "2026-08-10", "pago": False, "obs": "", "recorrencia": "r-3", "competencia": "2026-08"}, "a de agosto, que passou sem pagar, fica no mês dela")
        self.assertEqual(self.js("T.nextTime(T.S.d.recorrencias[0])"), "2026-12-20")

    def test_o_que_ja_foi_pago_fica_no_mes_dele(self):
        ls = [recurring_entry("l-ago", "2026-08", "2026-08-10", True), recurring_entry("l-nov", "2026-11", "2026-11-10", True), recurring_entry("l-fev", "2027-02", "2027-02-10", False)]
        self.open_(base(bancos=BANKS, recorrencias=[dict(THREE_ITEMS, fim="2027-08")], lancamentos=ls), ui={"tab": "mais", "maisTela": "caixa"})
        r = self.change_the_month("2027-03-15")
        self.assertEqual((r["inicio"], r["dia"], r["fim"]), ("2027-03", 15, "2027-09"), "são as mesmas vezes, um mês depois")
        self.assertEqual([(x["id"], x["competencia"], x["data"]) for x in self.data()["lancamentos"]],
                         [("l-ago", "2026-08", "2026-08-10"), ("l-nov", "2026-11", "2026-11-10"), ("l-fev", "2027-03", "2027-03-15")])
        self.assertEqual(self.js("T.entriesBetween('2026-08', '2027-06').map(l => l.dc)"), ["2026-08-10", "2026-11-10", "2027-03-15", "2027-06-15"], "nada em dobro")

    def test_a_ja_paga_adiantada_guarda_a_vez_dela(self):
        self.open_(base(bancos=BANKS, recorrencias=[THREE_ITEMS], lancamentos=[recurring_entry("l-ago", "2026-08", "2026-08-10", True), recurring_entry("l-fev", "2027-02", "2026-11-01", True)]),
                   ui={"tab": "mais", "maisTela": "caixa"})
        self.js("(T.openEntry('v:r-3:2026-11'), true)")
        self.fill_in("#lf-data", "2026-12-10")
        self.click('#sheets .dialog-footer .btn:has-text("Salvar todas as vezes")')
        self.assertEqual(self.js("T.entriesBetween('2026-08', '2027-07').map(l => [l.dc, l.pago])"), [["2026-08-10", True], ["2026-11-01", True], ["2026-12-10", False], ["2027-06-10", False]])

    def test_o_de_todo_ano_muda_de_mes(self):
        self.open_(base(bancos=BANKS, recorrencias=[dict(THREE_ITEMS, descricao="IPVA", freq="anual", cada=None, inicio="2027-01")]), ui={"tab": "mais", "maisTela": "caixa"})
        r = self.change_the_month("2027-02-05")
        self.assertEqual((r["inicio"], r["dia"], self.js("T.nextTime(T.S.d.recorrencias[0])")), ("2027-02", 5, "2027-02-05"))
        # e para antes
        r = self.change_the_month("2026-12-28")
        self.assertEqual((r["inicio"], r["dia"]), ("2026-12", 28))
        self.assertEqual(self.data()["lancamentos"], [])

    def test_a_ultima_ja_paga_nao_traz_outra(self):
        """Um fixo que acabou, com tudo pago: mudar a data de uma paga muda só ela."""
        self.open_(base(bancos=BANKS, recorrencias=[dict(THREE_ITEMS, fim="2026-08")], lancamentos=[recurring_entry("l-ago", "2026-08", "2026-08-10", True)]))
        self.js("(T.openEntry('l-ago'), true)")
        self.fill_in("#lf-data", "2026-09-10")
        self.click('#sheets .dialog-footer .btn:has-text("Salvar todas as vezes")')
        r = self.data()["recorrencias"][0]
        self.assertEqual((r["inicio"], r["fim"]), ("2026-08", "2026-08"))
        self.assertEqual([(x["competencia"], x["data"]) for x in self.data()["lancamentos"]], [("2026-08", "2026-09-10")])

    def test_parar_a_partir_de(self):
        self.open_(base(bancos=BANKS, recorrencias=[THREE_ITEMS]), ui={"tab": "mais", "maisTela": "caixa"})
        self.click('#fixos-outros [data-id="r-3"]')
        self.click("#sheets .dialog-footer [data-a='lf-excluir']")
        self.click('#sheets [data-a="escolha"]', 1)
        r = self.data()["recorrencias"][0]
        self.assertEqual(r["fim"], "2027-01")
        self.assertEqual([calc.active_in(r, ym) for ym in ("2026-08", "2026-11", "2027-02")], [True, True, False])
        # sem outra vez depois deste mês, vai para os Encerrados, como os de todo mês
        self.assertEqual(self.account("#fixos-outros"), 0)
        self.click('#fixos [data-a="recolher"]')
        self.assertIn("A cada 3 meses, próxima em 10 de novembro · até jan/27", self.text('#fixos [data-rec="fixos-encerrados"] .bank-row'))

    def test_o_aporte_divide_pelos_meses(self):
        self.open_(base(bancos=BANKS, recorrencias=[dict(THREE_ITEMS, aporte=True, valor=900), dict(THREE_ITEMS, id="r-m", freq=None, aporte=True, valor=100)]))
        self.assertEqual(self.js("T.monthlyContribution()"), 400)
        self.open_(base(bancos=BANKS, recorrencias=[dict(THREE_ITEMS, aporte=True, valor=900)]))
        self.assertIn("<span>A cada 3 meses, dividido por 3, saindo de Banco Verde · Ana.</span>", self.js("T.contributionInfo(300)"))

    def test_os_descontos_da_leitura_repetem_como_o_recebimento(self):
        """Antes, só o recebimento de todo mês criava a despesa ligada a ele; no de todo ano, o conferido na leitura sumia."""
        for repeats, freq, each in (("mensal", None, None), ("anual", "anual", None), ("meses", "meses", 3), ("nao", "sem", None)):
            with self.subTest(repete=repeats):
                self.new_one("receita", "500000")
                self.js("(Object.assign(T.LF, { repete: a, ligadosNovos: [{ sel: true, descricao: 'Plano de saúde', valor: 250, categoria: '' }] }), T.renderSheet(), true)", repeats)
                self.save()
                d = self.data()
                if repeats == "nao":
                    self.assertEqual([(x["descricao"], x["valor"]) for x in d["lancamentos"]], [("Condomínio", 5000), ("Plano de saúde", 250)])
                    continue
                self.assertEqual([(r["descricao"], r.get("freq"), r.get("cada")) for r in d["recorrencias"]], [("Condomínio", freq, each), ("Plano de saúde", freq, each)])
                self.assertEqual(d["recorrencias"][1]["vinculo"], d["recorrencias"][0]["id"])


class TestPause(_Other):
    def hour_list(self, id=None, *posted_list):
        self.open_(base(bancos=BANKS, recorrencias=[SALT], ajustes=dict(HOURS), horas=[dict(h) for h in posted_list]))
        self.js("(T.openHours(a), true)", id)
        self.wait()

    def test_quarenta_e_cinco_minutos(self):
        self.hour_list()
        self.fill_in("#hf-ini", "0730")
        self.fill_in("#hf-end", "1730")
        self.assertEqual(self.pg.input_value("#hf-hours"), "9")
        self.click('.hf-pause [data-v="outro"]')
        self.assertEqual((self.other(), self.pg.input_value("#hf-hours")), (["45", "Minutos", "", ""], "9,25"))
        self.assertEqual(self.closed("Horário"), "· 07:30 às 17:30, 45 min de pausa", "com os dois pontos, digitados ou não")
        self.number("20")
        self.assertEqual(self.pg.input_value("#hf-hours"), "9,67")
        self.number("")
        self.assertEqual(self.pg.input_value("#hf-hours"), "9,67", "sem o número, as horas ficam")
        self.assertEqual(self.closed("Horário"), "· 07:30 às 17:30")
        self.save()
        self.assertEqual((self.other()[2], self.data()["horas"]), ("De 1 a 600 minutos.", []))
        self.measure_unit("horas")
        self.number("2")
        self.assertEqual((self.pg.input_value("#hf-hours"), self.closed("Horário")), ("8", "· 07:30 às 17:30, 2 h de pausa"))
        self.save()
        self.assertEqual([(h["horas"], h["pausa"]) for h in self.data()["horas"]], [(8, 120)])

    def test_as_horas_com_quartos_ficam_como_foram_lancadas(self):
        """Antes, as 9,25 viravam 9,3 no campo: era o 9,3 que ficava gravado, e sem o horário."""
        self.hour_list()
        self.fill_in("#hf-ini", "0730")
        self.fill_in("#hf-end", "1730")
        self.click('.hf-pause [data-v="outro"]')
        self.assertIn("Com estas 9,25 h, novembro fica com 9,3 h", self.sheet_text(), "o total, com uma casa")
        self.save()
        self.assertEqual(self.notice(), "9,25 h lançadas")
        h = self.data()["horas"][0]
        self.assertEqual((h["horas"], h["ini"], h["fim"], h["pausa"]), (9.25, "07:30", "17:30", 45))
        self.js("(T.openHours(a), true)", h["id"])
        self.assertEqual((self.pg.input_value("#hf-hours"), self.other()), ("9,25", ["45", "Minutos", "", ""]))
        self.save()
        self.assertEqual(self.data()["horas"], [h], "salvar sem mexer não muda nada")

    def test_a_guardada_abre_marcada(self):
        h = {"id": "h1", "data": "2026-10-30", "horas": 9, "ini": "07:30", "fim": "17:30"}
        for pause, opens in ((45, ["45", "Minutos", "", ""]), (120, ["2", "Horas", "", ""]), (150, ["150", "Minutos", "", ""]), (60, None), (0, None)):
            with self.subTest(pausa=pause):
                self.hour_list("h1", dict(h, pausa=pause))
                self.assertEqual(self.other(), opens)
                self.assertEqual(self.account(".hf-pause .on"), 1)
                self.js("(T.closeSheet(true), true)")

    def test_as_horas_a_mao_nao_pedem_a_pausa(self):
        self.hour_list()
        self.click('.hf-pause [data-v="outro"]')
        self.number("")
        self.fill_in("#hf-hours", "7")
        self.save()
        self.assertEqual([(h["horas"], "pausa" in h) for h in self.data()["horas"]], [(7, False)])

    def test_cabe_em_toda_largura(self):
        self.hour_list()
        self.click('.hf-pause [data-v="outro"]')
        self.fits()


class TestRenews(_Other):
    ASSETS = {"tab": "mais", "maisTela": "beneficios"}

    def test_a_cada_quinze_dias(self):
        self.open_(base(bancos=BANKS), ui=self.ASSETS)
        self.js("(T.openBenefit(null), true)")
        self.fill_in("#fben-nome", "Sala VIP")
        self.fill_in("#fben-total", "6")
        self.assertEqual(self.texts('#sheets [data-k="renova"]'), ["Todo mês", "Todo ano", "Não renova", "Outro"])
        self.click('#sheets [data-k="renova"][data-v="outro"]')
        self.assertEqual((self.other(), self.closed("Renova")), (["6", "Meses", "", ""], "· A cada 6 meses"))
        self.measure_unit("dias")
        self.number("5000")
        self.assertEqual(self.closed("Renova"), "· Nenhum")
        self.save()
        self.assertEqual((self.other()[2], self.data()["beneficios"]), ("De 1 a 3650 dias.", []))
        self.number("15")
        self.save()
        b = self.data()["beneficios"][0]
        self.assertEqual((b["renova"], b["cada"], sorted(b)), ("dias", 15, ["cada", "desde", "id", "nome", "origem", "renova", "tipo", "total", "usos"]))
        self.assertIn("6 a cada 15 dias · renova em 17/11/2026", self.text(".benefit-row"))

    def test_a_guardada_abre_marcada_e_troca(self):
        self.open_(base(bancos=BANKS, beneficios=[VIP]), ui=self.ASSETS)
        self.assertIn("6 a cada 15 dias · Crédito · renova em 04/11/2026".replace(" · Crédito", ""), self.text(".benefit-row"))
        self.click('[data-a="ben-editar"][data-id="bn-vip"]')
        self.assertEqual(self.other(), ["15", "Dias", "", ""])
        self.measure_unit("meses")
        self.number("12")
        self.save()
        b = self.data()["beneficios"][0]
        self.assertEqual((b["renova"], "cada" in b), ("ano", False), "12 meses são o todo ano")
        self.click('[data-a="ben-editar"][data-id="bn-vip"]')
        self.assertIsNone(self.other())
        self.click('#sheets [data-k="renova"][data-v="nunca"]')
        self.save()
        self.assertEqual(self.data()["beneficios"][0]["renova"], "nunca")

    def test_o_proximo_comeca_igual(self):
        self.open_(base(bancos=BANKS), ui=self.ASSETS)
        self.js("(T.openBenefit(null), true)")
        self.fill_in("#fben-nome", "Lavagem")
        self.fill_in("#fben-total", "2")
        self.click('#sheets [data-k="renova"][data-v="outro"]')
        self.number("4")
        self.click('#sheets .dialog-footer .btn:has-text("Adicionar e abrir outro")')
        self.assertEqual((self.other(), self.pg.input_value("#fben-nome")), (["4", "Meses", "", ""], ""))

    def test_cabe_em_toda_largura(self):
        self.open_(base(bancos=BANKS, beneficios=[VIP]), ui=self.ASSETS)
        self.js("(T.openBenefit('bn-vip'), true)")
        self.fits()


class TestPeriod(_Other):
    ASSETS = {"tab": "mais", "maisTela": "beneficios"}

    def test_o_gasto_a_cada_tres_meses(self):
        self.open_(base(bancos=BANKS, recorrencias=[SALT]), ui=self.ASSETS)
        self.js("(T.openGoal(null), true)")
        self.fill_in("#fmeta-gain", "Sala VIP")
        self.assertEqual(self.account('#sheets [data-k="periodo"]'), 0, "o investido não tem período")
        self.click('#sheets [data-k="tipo"][data-v="gasto"]')
        self.click('#sheets [data-a="fmeta-origem"][data-v="conta:k-ana"]')
        self.fill_in("#fmeta-value", "9000")
        self.assertEqual(self.texts('#sheets [data-k="periodo"]'), ["Por mês", "Por ano", "Outro"])
        self.click('#sheets [data-k="periodo"][data-v="meses"]')
        self.assertEqual((self.other(), self.closed("Gasto pedido")), (["3", "Meses", "", ""], "· R$ 9000, A cada 3 meses"))
        self.number("700")
        self.save()
        self.assertEqual((self.other()[2], self.data()["metas"]), ("De 1 a 600 meses.", []))
        self.number("3")
        self.save()
        m = self.data()["metas"][0]
        self.assertEqual((m["periodo"], m["cada"], m["valor"]), ("meses", 3, 9000))
        self.assertIn("R$ 3.000 por mês", self.text("#metas"), "a lista mostra por mês")

    def test_a_guardada_abre_marcada(self):
        self.open_(base(bancos=BANKS, metas=[dict(META, cada=24)]), ui=self.ASSETS)
        self.js("(T.openGoal('mt-1'), true)")
        self.assertEqual(self.other(), ["2", "Anos", "", ""])
        self.number("1")
        self.save()
        m = self.data()["metas"][0]
        self.assertEqual((m["periodo"], "cada" in m), ("ano", False))

    def test_cabe_em_toda_largura(self):
        self.open_(base(bancos=BANKS, metas=[META]), ui=self.ASSETS)
        self.js("(T.openGoal('mt-1'), true)")
        self.fits()


class TestConfigs(_Other):
    LIGHT = "(T.api._en = { ligado: true, fixo: '', sensor: '', preco: 0.98, extra: 10, onde: '', tarifa: null, ultimo: null, erro: '' }, T.S.energia = undefined, T.S.energiaPedido = null, true)"
    SCREEN_LIST = (("en_cada", "#energia .energy-every", "integracoes", 7), ("ben_dias", "#op-ben .benefit-days", "opcoes", 7), ("dicas_freq", "#op-dicas .sub-box", "opcoes", "semana"))

    def view(self, tab, sel, **aj):
        self.open_(base(bancos=BANKS, ajustes=dict({"ben_auto": True}, **aj)))
        self.js(self.LIGHT)
        self.at(tab="mais", maisTela="config", maisAba=tab)
        self.pg.wait_for_selector(sel)

    def type_days(self, key, v):
        i = self.pg.locator(f'[data-outro-dias="{key}"]')
        i.fill(v)
        i.press("Tab")
        self.wait()

    def test_o_outro_comeca_em_dez_dias_e_o_numero_grava(self):
        for key, sel, tab, seven in self.SCREEN_LIST:
            with self.subTest(chave=key):
                self.view(tab, sel)
                self.assertEqual(self.texts(f"{sel} .seg > button")[-1], "Outro")
                self.assertEqual(self.account(f"{sel} .other-n"), 0)
                self.click(f"{sel} .seg > button:last-child")
                self.assertEqual((self.data()["ajustes"][key], self.pg.input_value(f"{sel} .other-n input"), self.texts(f"{sel} .seg > .on")), (10, "10", ["Outro"]))
                self.click(f"{sel} .seg > button:last-child")
                self.type_days(key, "45")
                self.assertEqual((self.data()["ajustes"][key], self.notice()), (45, "A cada 45 dias"))
                self.click(f"{sel} .seg > button:last-child")
                self.assertEqual(self.data()["ajustes"][key], 45, "tocar de novo no Outro não volta para 10")
                for bad in ("0", "3651", "", "x"):
                    self.type_days(key, bad)
                    self.assertEqual((self.data()["ajustes"][key], self.notice(), self.pg.input_value(f"{sel} .other-n input")), (45, "Use de 1 a 3650 dias.", "45"), bad)
                self.type_days(key, "1")
                self.assertEqual((self.data()["ajustes"][key], self.notice(), self.text(f"{sel} .other-n .prefix")[-3:]), (1, "Todo dia", "dia"))
                self.type_days(key, "7")
                self.assertEqual((self.data()["ajustes"][key], self.account(f"{sel} .other-n")), (seven, 0), "7 dias é uma das prontas: ela fica marcada")

    def test_o_guardado_abre_marcado(self):
        for key, sel, tab, _ in self.SCREEN_LIST:
            with self.subTest(chave=key):
                self.view(tab, sel, **{key: 45})
                self.assertEqual((self.texts(f"{sel} .seg > .on"), self.pg.input_value(f"{sel} .other-n input")), (["Outro"], "45"))
        self.assertIn("A cada 45 dias, a IA procura", self.js("T.S.d.ajustes.ben_dias = 45, T.benefitOptions()"))
        self.view("integracoes", "#energia .energy-every", en_cada=0)
        self.assertEqual(self.texts("#energia .energy-every .on"), ["Nunca"])

    def test_cabe_em_toda_largura(self):
        for tab, sel, how_many in (("integracoes", "#energia .energy-every", 1), ("opcoes", "#op-ben .benefit-days", 2)):
            with self.subTest(aba=tab):
                self.view(tab, sel, en_cada=45, ben_dias=45, dicas_freq=45)
                self.fits(how_many)


class TestParity(_Other):
    """As contas da tela são as do servidor (calc.py), mês a mês e dia a dia."""

    def test_os_fixos(self):
        recurrings = [{"id": "r", "valor": 300, "dia": 31, "inicio": ini, "fim": end, "freq": f, "cada": c} for ini, end, (f, c) in itertools.product(
            ("2026-08", "2026-12", "2025-02", "torto"), (None, "2027-05"), ((None, None), ("mensal", None), ("anual", None), ("meses", 2), ("meses", 5), ("meses", 24), ("meses", 120), ("meses", 0), ("meses", 121), ("meses", "3"), ("meses", 2.5)))]
        months = [calc._ym_plus("2026-01", k) for k in range(40)]
        screen = self.js("a.fixos.map(r => [a.meses.map(ym => T.activeIn(r, ym)), T.stillValid(r, '2026-11'), T.recurringMonths(r), Math.round(T.monthlyRec(r) * 1e6)])", {"fixos": recurrings, "meses": months})
        self.assertEqual(screen, [[[calc.active_in(r, ym) for ym in months], calc.still_valid(r, "2026-11"), calc.months_recurring(r), round(calc.recurrence_monthly(r) * 1e6)] for r in recurrings])
        ns = list(range(1, 121))
        self.assertEqual(self.js("a.map(n => [T.everyTxt(n), T.byDuration(T.everyTxt(n))])", ns), [[calc.every_months(n), calc.by_time(calc.every_months(n))] for n in ns])

    def test_os_beneficios(self):
        usages = [{"data": "2026-10-30", "qtd": 2}, {"data": "2026-11-01", "qtd": 1}]
        assets = [{"id": "b", "tipo": "contagem", "total": 6, "desde": since, "renova": r, "cada": c, "usos": usages} for since, (r, c) in itertools.product(
            ("2026-10-20", "2026-01-31", "2027-02-01", ""), (("mes", None), ("ano", None), ("nunca", None), ("dias", 1), ("dias", 13), ("dias", 45), ("dias", 365), ("meses", 2), ("meses", 18), ("meses", 120), ("dias", 0), ("dias", 366), ("meses", None), ("meses", "6")))]
        days = [(date(2026, 10, 25) + timedelta(days=k * 37)).isoformat() for k in range(14)]
        screen = self.js("a.bens.map(b => [T.renewalTxt(b), a.dias.map(d => T.benefitCycle(b, T.pData(d)))])", {"bens": assets, "dias": days})
        self.assertEqual(screen, [[calc.renewal_txt(b), [calc.benefit_cycle(b, date.fromisoformat(d)) for d in days]] for b in assets])

    def test_as_oportunidades(self):
        d = base(bancos=BANKS, recorrencias=[SALT])
        self.open_(d)
        goals = [dict(META, tipo=t, origem="fixo:r-sal" if t == "plano" else "conta:k-ana", periodo=p, cada=c) for t, (p, c) in itertools.product(("gasto", "plano", "investido"), (("mes", None), ("ano", None), ("meses", 3), ("meses", 24), ("meses", 0), ("meses", None)))]
        today = date(2026, 11, 2)
        self.assertEqual(self.js("a.map(m => T.goalProgress(m).pede)", goals), [calc.goal_progress(m, d, today)["pede"] for m in goals])


if __name__ == "__main__":
    unittest.main()
