"""Na tela: a chave Abate no imposto da despesa de Saúde ou de Educação (o lançamento, o fixo e as parcelas) e o ano do Imposto de renda nos Filtros
do Relatório. Gente, lugares e números inventados; o relógio parado em 02/11/2026."""
import os
import unittest

from tests.screen_base import Screen, base, BANKS
from tests.test_screen_cash import wake_alarm, recurring

PHOTOS = os.environ.get("GE_FOTOS", "")
CPF, CNPJ = "52998224725", "11222333000181"
SCHOOL = recurring("r-esc", "Escola Aurora", 500, 5, "2026-08", categoria="c-educacao")


class Tax(Screen):
    def tearDown(self):
        self.pg.set_viewport_size({"width": 390, "height": 844})
        super().tearDown()

    def photo(self, name, sel=None):
        if PHOTOS:
            self.pg.wait_for_timeout(350)
            (self.pg.locator(sel) if sel else self.pg).screenshot(path=f"{PHOTOS}/ge-ir-{name}.png")

    def home(self, *entry_list, recurrings=()):
        self.open_(base(bancos=BANKS, lancamentos=list(entry_list), recorrencias=list(recurrings)))

    def outlay(self, lid):
        self.js("(T.openEntry(a), true)", lid)
        self.pg.wait_for_selector("#sheets .page-sheet")

    def has(self):
        return self.account('#sheets [data-a="lf-ir"]')

    def turns_on(self):
        self.click('#sheets [data-options] .lbl') if not self.pg.locator('#sheets [data-a="lf-ir"]').is_visible() else None
        self.click('#sheets [data-a="lf-ir"]')

    def save(self, how_much=""):  # num fixo: "este" mês ou "todos"
        self.click('#sheets .dialog-footer [data-a="lf-salvar"]' + (f'[data-v="{how_much}"]' if how_much else ":not([data-mais])"))
        self.pg.wait_for_function("() => !window.GERENCIA_TESTE.TOP_SHEET")

    def entry(self, lid):
        return next(x for x in self.data()["lancamentos"] if x["id"] == lid)

    def test_so_na_saude_e_na_educacao(self):
        self.home(wake_alarm("a", "Dentista Lume", 300, "2026-11-01", True, categoria="c-saude"), wake_alarm("b", "Mercado", 50, "2026-11-01", True, categoria="c-mercado"))
        self.outlay("b")
        self.assertEqual(self.has(), 0)
        self.js("(T.closeSheet(), true)")
        self.outlay("a")
        self.assertEqual(self.has(), 1)
        self.photo("fechado")
        self.turns_on()
        self.assertIn("Remédio e vacina de farmácia não abatem.", self.sheet_text())
        self.assertEqual(self.texts('#sheets [data-options] [data-a="lf-ir-quem"]'), ["Ana", "Beto", "Outra pessoa"])
        self.click('#sheets [data-a="lf-ir-quem"][data-v="Ana"]')
        self.type_in("#lf-go-doc", "529.982.247-24")
        self.click('#sheets [data-a="lf-salvar"]')
        self.assertIn("Esse número não confere.", self.sheet_text())
        self.type_in("#lf-go-doc", CPF)
        self.assertEqual(self.js("document.querySelector('#lf-go-doc').value"), "529.982.247-25")
        self.pg.wait_for_function("() => !document.querySelector('#sheets .msg-error')")
        self.type_in("#lf-go-back", "12000")
        self.pg.evaluate("document.querySelector('#lf-go-back').scrollIntoView({block: 'center'})")
        for w in (390, 320, 1280):
            self.pg.set_viewport_size({"width": w, "height": 844})
            self.assertTrue(self.js("[...document.querySelectorAll('#sheets .sub-box, #sheets .sub-box *')].every(e => e.scrollWidth <= e.clientWidth + 1 || getComputedStyle(e).display === 'inline')"), w)
            self.photo(f"aberto-{w}")
        self.pg.set_viewport_size({"width": 390, "height": 844})
        self.save()
        self.assertEqual(self.entry("a")["ir"], {"quem": "Ana", "doc": CPF, "volta": 120})
        # reabrir mostra; desligar tira; o CPF do último com o mesmo nome volta sozinho num lançamento novo
        self.outlay("a")
        self.assertEqual(self.js("[T.LF.irOn, T.LF.irQuem, T.LF.irDoc, T.LF.irVolta]"), [True, "Ana", "529.982.247-25", 120])
        self.js("(T.LF.id = null, T.LF.irOn = false, T.LF.irQuem = '', T.LF.irDoc = '', T.LF.irVolta = 0, T.enableIncomeTax(T.LF), true)")
        self.assertEqual(self.js("[T.LF.irQuem, T.LF.irDoc]"), ["Ana", "529.982.247-25"])
        self.js("(T.closeSheet(), true)")
        self.outlay("a")
        self.turns_on()
        self.save()
        self.assertNotIn("ir", self.entry("a"))

    def test_outra_pessoa(self):
        self.home(wake_alarm("a", "Natação", 300, "2026-11-01", True, categoria="c-educacao"), wake_alarm("b", "Creche", 9, "2026-11-01", True, categoria="c-educacao"))
        self.outlay("a")
        self.turns_on()
        self.assertEqual(self.account("#lf-go-back"), 0, "o que o plano devolveu, só na saúde")
        self.assertIn("Idiomas, material, uniforme e transporte não abatem.", self.sheet_text())
        self.click('#sheets [data-a="lf-ir-quem"][data-v=""]')
        self.type_in("#lf-ir-quem", "Davi")
        self.save()
        self.assertEqual(self.entry("a")["ir"], {"quem": "Davi", "doc": ""})
        self.outlay("b")
        self.turns_on()
        self.assertIn("Davi", self.texts('#sheets [data-a="lf-ir-quem"]'), "quem já teve um gasto vira botão")

    def test_no_fixo_e_num_mes_dele(self):
        self.home(wake_alarm("e8", "Escola Aurora", 500, "2026-08-05", True, categoria="c-educacao", recorrencia="r-esc", competencia="2026-08"), recurrings=[SCHOOL])
        self.outlay("e8")
        self.turns_on()
        self.click('#sheets [data-a="lf-ir-quem"][data-v="Beto"]')
        self.type_in("#lf-go-doc", CNPJ)
        self.save("todos")
        d = self.data()
        self.assertEqual((d["recorrencias"][0]["ir"], "ir" in d["lancamentos"][0]), ({"quem": "Beto", "doc": CNPJ}, False), "fica no fixo e vale para todos os meses")
        self.outlay("e8")
        self.assertTrue(self.js("T.LF.irOn"))
        self.turns_on()
        self.save("este")
        self.assertIsNone(self.entry("e8")["ir"], "só esse mês não abate")
        self.assertEqual(self.js("[T.irOf(T.S.d.lancamentos[0]), T.irOf({recorrencia: 'r-esc'}).quem]"), [None, "Beto"])

    def test_nas_parcelas_e_num_fixo_novo(self):
        self.home()
        new_item = ("(T.openEntry(null), Object.assign(T.LF, {tipo: 'despesa', categoria: 'c-saude', descricao: 'Aparelho', valor: 300, pago: true, pagoMexido: true, irOn: true,"
                " irQuem: 'Ana', irDoc: '529.982.247-25', irVolta: 20}, a), T.renderSheet(), true)")
        self.js(new_item, {"repete": "parcelado", "vezes": 3})
        self.save()
        self.assertEqual([x["ir"] for x in self.data()["lancamentos"]], [{"quem": "Ana", "doc": CPF, "volta": 20}, {"quem": "Ana", "doc": CPF}, {"quem": "Ana", "doc": CPF}])
        self.js(new_item, {"repete": "mensal", "descricao": "Plano Solaris"})
        self.save()
        d = self.data()
        self.assertEqual((d["recorrencias"][-1]["ir"], d["lancamentos"][-1]["ir"]), ({"quem": "Ana", "doc": CPF}, {"quem": "Ana", "doc": CPF, "volta": 20}))

    def test_o_documento_igual_ao_do_servidor(self):
        from tests.base import import_server
        import_server()
        from services import income_tax as I
        cases = ["529.982.247-25", "52998224724", "111.111.111-11", "11.222.333/0001-81", "11222333000182", "12.abc.345/01de-35", "12ABC34501DE36", "", "123"]
        self.home()
        self.assertEqual(self.js("a.map(T.readDoc)", cases), [I.read_doc(x) for x in cases])
        self.assertEqual(self.js("a.map(x => T.writtenDoc(T.readDoc(x)))", cases), [I.written_doc(I.read_doc(x)) for x in cases])
        names = ["Médicos", "Medicamentos", "Creche do Davi", "Escola", "Mercado", "Saúde", "Psicólogo"]
        self.assertEqual(self.js("(T.S.d.categorias.push(...a.map((nome, i) => ({id: 'x' + i, nome, tipo: 'despesa'}))), a.map((n, i) => T.kindIR('x' + i)))", names),
                         [I.kind({"id": "x", "nome": n}) for n in names])

    def test_o_ano_nos_filtros_do_relatorio(self):
        self.open_(base(bancos=BANKS), ui={"tab": "mais", "relAba": "graficos"})
        self.click('#app .menu-row[data-v="relatorio"]')
        self.assertEqual(self.account('#app [data-a="relgr-ano"]'), 0)
        self.js("(T.REL_GR.escolhas = {pdf: 'graficos.pdf', cartoes: [], ano_ir: 2025, anos_ir: [2026, 2025]}, T.render(), true)")
        self.assertEqual(self.texts('#app [data-a="relgr-ano"]'), ["Gastos de 2026", "Gastos de 2025"])
        self.assertEqual(self.js("document.querySelector('#app [data-a=relgr-ano].on').dataset.v"), "2025")
        self.photo("filtros")
        self.click('#app [data-a="relgr-ano"][data-v="2026"]')
        self.assertEqual(self.js("T.relGrQuery(false)"), "ano=2026")
        self.assertEqual(self.js("document.querySelector('#app .report-tools a').getAttribute('href')"), "relatorio-graficos.pdf?ano=2026")


del Screen

if __name__ == "__main__":
    unittest.main()
