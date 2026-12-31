"""Na tela: o Dividir este gasto na despesa, o cartão Acerto do Caixa › Fluxo, o Acertado e o Cobrar pelo Pix; e a conta da tela contra a do
who_owes.py. Pessoas, contas e chaves inventadas; o relógio parado em 02/11/2026."""
import copy
import os
import unittest

from tests.test_who_owes import A, TODAY, home, recurring, expense, month
from tests.screen_base import BANKS, Screen, base

PHOTOS = os.environ.get("GE_FOTOS", "")
CARD_ITEM = "#cx-acerto"
SW = '#sheets [data-a="lf-racha"]'


class Adjustment(Screen):
    def tearDown(self):
        self.pg.set_viewport_size({"width": 390, "height": 844})
        super().tearDown()

    def photo(self, name, sel=None):
        if PHOTOS:
            self.pg.wait_for_timeout(350)
            (self.pg.locator(sel) if sel else self.pg).screenshot(path=f"{PHOTOS}/ge-ac-{name}.png")

    def flux(self, *entry_list, recurrings=(), split=True, **settings):
        self.open_(base(bancos=BANKS, lancamentos=copy.deepcopy(list(entry_list)), recorrencias=copy.deepcopy(list(recurrings)), ajustes={"dividir": split, **settings}), ui={"cxModo": "fluxo"})
        self.go_to("caixa")

    def card(self):
        return self.pg.inner_text(CARD_ITEM).replace("\u00a0", " ")

    def save(self, reach=None):
        n = self.data()["rev"]
        self.click('#sheets [data-a="lf-salvar"]' + (f'[data-v="{reach}"]' if reach else ":not([data-mais])"))
        self.pg.wait_for_function("n => window.GERENCIA_TESTE.S.d.rev > n && !window.GERENCIA_TESTE.TOP_SHEET", arg=n)

    def test_desligado_nao_aparece(self):
        self.flux(expense("jantar", 120), split=False)
        self.assertEqual(self.account(CARD_ITEM), 0)
        self.js("(T.openEntry('jantar'), true)")
        self.assertEqual(self.account(SW), 0)
        self.click('#sheets [data-a="lf-salvar"]')
        self.pg.wait_for_function("() => !window.GERENCIA_TESTE.TOP_SHEET")
        self.assertEqual(self.data()["lancamentos"][0]["racha"], {"com": "Beto", "quanto": "metade"}, "desligar não apaga o que já foi dividido")

    def test_ligar_nas_opcoes(self):
        self.flux(split=False)
        self.go_to_more("config", "opcoes")
        self.click('#op-caixa [data-a="ajuste"][data-k="dividir"]')
        self.pg.wait_for_function("() => window.GERENCIA_TESTE.S.d.ajustes.dividir === true")
        self.photo("opcoes", "#op-caixa")

    def test_o_cartao_e_o_acertado(self):
        many = [expense(f"compra {k}", 10, data=f"2026-10-0{k}") for k in range(1, 7)]
        self.flux(expense("jantar", 120), expense("luz", 200, "k-beto", "2026-10-25", with_="Ana"), expense("mercado", 300, data="2026-10-28"), *many)
        t = self.card()
        for x in ("Beto deve R$ 140,00 a Ana", "28 de outubro · Ana pagou R$ 300,00", "25 de outubro · Beto pagou R$ 200,00", "− R$ 100,00"):
            self.assertIn(x, t)
        self.assertEqual(self.texts(CARD_ITEM + " .year-btns .btn"), ["Cobrar pelo Pix", "Acertado"])
        self.assertEqual(self.account(CARD_ITEM + " .hit-pair > .bank-row"), 6)
        for w in (320, 390, 1280):
            self.pg.set_viewport_size({"width": w, "height": 844})
            self.pg.wait_for_function("w => document.documentElement.scrollWidth <= w", arg=w)
            self.photo(f"cartao-{w}", CARD_ITEM)
        self.click(CARD_ITEM + ' [data-a="acerto-ok"]')
        self.pg.wait_for_function("() => !document.querySelector('#cx-acerto')")
        self.assertTrue(all(x["racha"]["ok"] == "2026-11-02" for x in self.data()["lancamentos"]))
        self.click("#toast .toast-a")
        self.pg.wait_for_selector(CARD_ITEM)
        self.assertFalse(any("ok" in x["racha"] for x in self.data()["lancamentos"]))

    def test_dois_toques_em_acertado_o_desfazer_desfaz(self):
        """O segundo toque punha no aviso um Desfazer que não desfazia nada."""
        self.flux(expense("jantar", 120))
        self.js("((b) => (b.click(), b.click(), true))(document.querySelector(a))", CARD_ITEM + ' [data-a="acerto-ok"]')
        self.pg.wait_for_function("() => !document.querySelector('#cx-acerto')")
        self.wait()
        self.click("#toast .toast-a")
        self.wait()
        self.assertFalse(any("ok" in x["racha"] for x in self.data()["lancamentos"]))
        self.assertEqual(self.account(CARD_ITEM), 1)

    def test_quites_e_o_fixo_no_cartao(self):
        self.flux(expense("jantar", 100), expense("luz", 100, "k-beto", with_="Ana"))
        self.assertIn("estão quites", self.card())
        self.assertEqual(self.texts(CARD_ITEM + " .year-btns .btn"), ["Acertado"])
        self.flux(month("2026-09", cartao=True), recurrings=[recurring(cartao=True)])
        self.assertIn("Beto deve R$ 100,00 a Ana", self.card())
        self.click(CARD_ITEM + ' [data-a="acerto-ok"]')
        self.pg.wait_for_function("() => !document.querySelector('#cx-acerto')")
        self.assertEqual([(x["competencia"], x["racha"]) for x in self.data()["lancamentos"]],
                         [(m, {"com": "Beto", "quanto": "metade", "ok": "2026-11-02"}) for m in ("2026-09", "2026-10")])

    def test_dividir_uma_despesa(self):
        self.flux()
        self.js("(T.openEntry(null, {tipo: 'despesa', valor: 80, descricao: 'Jantar', conta: 'k-ana'}), true)")
        self.click(SW)
        self.assertEqual(self.texts('#sheets [data-a="lf-racha-pagou"]'), ["Ana", "Beto", "Outra pessoa"])
        self.assertEqual(self.texts('#sheets [data-a="lf-racha-com"]'), ["Beto", "Outra pessoa"])
        self.assertEqual(self.texts('#sheets [data-options] .seg .on'), ["Ana", "Beto", "Metade"], "de quem é a conta, a outra pessoa da casa e a metade já vêm")
        self.assertIn("R$ 40,00", self.sheet_text().replace("\u00a0", " "))
        for w in (320, 390, 1280):
            self.pg.set_viewport_size({"width": w, "height": 1400})
            self.photo(f"janela-{w}")
        self.pg.set_viewport_size({"width": 390, "height": 844})
        self.click('#sheets [data-a="lf-racha-quanto"][data-v="valor"]')
        self.click('#sheets [data-a="lf-salvar"]:not([data-mais])')
        self.assertIn("Diga o valor.", self.sheet_text())
        self.type_in("#lf-split-value", "9000")
        self.click('#sheets [data-a="lf-salvar"]:not([data-mais])')
        self.assertIn("É mais do que o valor do gasto.", self.sheet_text())
        self.fill_in("#lf-split-value", "3000")
        self.click('#sheets [data-a="lf-racha-pagou"][data-v="Beto"]')
        self.assertEqual(self.texts('#sheets [data-a="lf-racha-com"].on'), ["Ana"], "quem pagou não divide consigo")
        self.click('#sheets [data-a="lf-racha-com"][data-v=""]')
        self.click('#sheets [data-a="lf-salvar"]:not([data-mais])')
        self.assertIn("Diga com quem dividir.", self.sheet_text())
        self.type_in("#lf-racha-com", "Carla")
        self.save()
        self.assertEqual(self.data()["lancamentos"][0]["racha"], {"com": "Carla", "quanto": "valor", "valor": 30, "pagou": "Beto"})
        self.assertIn("Carla deve R$ 30,00 a Beto", self.card())
        self.click(CARD_ITEM + " .bank-row")
        self.assertEqual(self.texts('#sheets [data-options] .seg .on'), ["Beto", "Carla", "Outro valor"])
        self.click(SW)
        self.save()
        self.assertNotIn("racha", self.data()["lancamentos"][0])

    def test_sem_a_pessoa_da_conta_pergunta_quem_pagou(self):
        self.flux()
        self.js("(T.openEntry(null, {tipo: 'despesa', valor: 80, descricao: 'Jantar', conta: ''}), true)")
        self.click(SW)
        self.click('#sheets [data-a="lf-salvar"]:not([data-mais])')
        t = self.sheet_text()
        self.assertIn("Diga quem pagou.", t)
        self.assertIn("Diga com quem dividir.", t)

    def test_parcelas(self):
        self.flux()
        self.js("(T.openEntry(null, {tipo: 'despesa', valor: 1000, descricao: 'Sofá', conta: 'k-ana', cartao: true, repete: 'parcelado', vezes: 3}), true)")
        self.click(SW)
        self.click('#sheets [data-a="lf-racha-quanto"][data-v="valor"]')
        self.type_in("#lf-split-value", "40000")
        self.save()
        self.assertEqual([x["racha"]["valor"] for x in self.data()["lancamentos"]], [133.33, 133.33, 133.34])
        self.assertIn("Beto deve R$ 133,33 a Ana", self.card(), "cada parcela no seu dia")

    def test_o_fixo(self):
        self.flux(month("2026-10"), recurrings=[recurring(racha=None)])
        self.js("(T.openEntry('l-2026-10'), true)")
        self.click(SW)
        self.assertIn("Num fixo, vale deste mês em diante.", self.sheet_text())
        self.save("todos")
        d = self.data()
        self.assertEqual(d["recorrencias"][0]["racha"], {"com": "Beto", "quanto": "metade", "desde": "2026-10"})
        self.assertNotIn("racha", d["lancamentos"][0], "o mês segue o fixo")
        self.assertIn("Beto deve R$ 50,00 a Ana", self.card())
        self.js("(T.openEntry('l-2026-10'), true)")
        self.click(SW)
        self.save("este")
        self.assertIsNone(self.data()["lancamentos"][0]["racha"])
        self.assertEqual(self.account(CARD_ITEM), 0)

    def test_ja_acertado(self):
        self.flux(expense("jantar", 120, ok="2026-10-30"))
        self.js("(T.openEntry('jantar'), true)")
        self.assertIn("Dividido com Beto. Acertado em 30/10/2026.", self.sheet_text())
        self.save()
        self.assertEqual(self.data()["lancamentos"][0]["racha"]["ok"], "2026-10-30")
        self.js("(T.openEntry('jantar'), true)")
        self.click('#sheets [data-a="lf-racha-volta"]')
        self.save()
        self.assertIn("Beto deve R$ 60,00 a Ana", self.card())

    def test_cobrar_pelo_pix(self):
        self.flux(expense("jantar", 120))
        cel, error = A.charge("51999991234", "Ana", 60), ""
        try:
            A.charge("ana", "Ana", 60)
        except ValueError as e:
            error = str(e)
        self.js("""(window.__pix = T.api.pix, window.__pedidos = [], T.api.pix = async c => {
            window.__pedidos.push(c); if (c.chave === 'ana') throw new Error(a.erro); return a.cel; }, true)""", {"cel": cel, "erro": error})
        self.addCleanup(lambda: self.js("(T.api.pix = window.__pix, true)"))
        self.click(CARD_ITEM + ' [data-a="acerto-pix"]')
        self.click('#sheets [data-a="pix-gerar"]')
        self.assertIn("Escreva a chave Pix de quem recebe.", self.sheet_text())
        self.type_in("#pix-key", "ana")
        self.click('#sheets [data-a="pix-gerar"]')
        self.pg.wait_for_selector("#sheets .msg-error:has-text('não parece uma chave Pix')")
        self.fill_in("#pix-key", "51999991234")
        self.click('#sheets [data-a="pix-gerar"]')
        self.pg.wait_for_selector("#sheets .pix-qr")
        self.assertIn("Chave do tipo celular.", self.sheet_text())
        self.assertEqual(self.pg.input_value("#pix-key"), "(51) 99999-1234")
        self.assertEqual(self.js("window.__pedidos.at(-1)"), {"chave": "51999991234", "nome": "Ana", "valor": 60})
        self.pg.wait_for_function("() => (window.GERENCIA_TESTE.S.d.ajustes.pix || {}).Ana === '(51) 99999-1234'")
        for w in (320, 390, 1280):
            self.pg.set_viewport_size({"width": w, "height": 844})
            self.photo(f"pix-{w}")
        self.assertTrue(self.pg.get_attribute('#sheets [data-a="cod-copiar"]', "data-v").startswith("000201"))
        self.type_in("#pix-key", "ana@exemplo.com")
        self.pg.wait_for_function("() => !document.querySelector('.pix-qr')")
        self.js("(T.closeSheet(true), true)")
        self.pg.wait_for_timeout(400)
        self.click(CARD_ITEM + ' [data-a="acerto-pix"]')
        self.pg.wait_for_selector("#sheets .pix-qr")
        self.assertEqual(self.js("window.__pedidos.length"), 3, "com a chave guardada, o código já vem pronto")

    def test_a_conta_da_tela_e_a_do_servidor(self):
        cases = [home(expense("a", 10.01), expense("b", 99.99, with_="Carla", how_much="tudo"), expense("c", 33.35, "k-beto", with_="ana", how_much="valor", parte=12.34), expense("d", 7, "k-beto", with_="Carla", pagou="Davi")),
                 home(month("2026-08"), month("2026-09"), month("2026-10", racha=None), expense("a", 40, "k-beto", with_="Ana"), recurrings=[recurring(), recurring("r-tv", 45.9, "2026-07", cartao=True)]),
                 home(expense("a", 10, paid=False), expense("b", 10, pulado=True), expense("c", 10, ok="2026-10-01"), expense("d", 10, data="2026-11-03"), expense("e", 10, paid=False, cartao=True)),
                 home(expense("a", 50), expense("b", 50, "k-beto", with_="Ana"))]
        for k, d in enumerate(cases):
            self.flux(*d["lancamentos"], recurrings=d["recorrencias"])
            screen = self.js("T.adjustments().map(p => [p.deve, p.recebe, p.valor, p.itens.map(i => [i.id, i.data, i.nome, i.pagou, i.total, i.parte])])")
            d["bancos"] = copy.deepcopy(BANKS)
            self.assertEqual(screen, [[p["deve"], p["recebe"], p["valor"], [[i[c] for c in ("id", "data", "nome", "pagou", "total", "parte")] for i in p["itens"]]] for p in A.adjustments(d, TODAY)], k)


if __name__ == "__main__":
    unittest.main()
