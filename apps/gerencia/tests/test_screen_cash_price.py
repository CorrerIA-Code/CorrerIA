"""Na tela: a janela À vista ou parcelado?, do cartão do Mais e da Nova despesa; e a conta da tela contra a do cash_or_installments.py. Valores inventados; o
relógio parado em 02/11/2026."""
import copy
import os
import unittest

from tests import test_cash_price as G
from tests.screen_base import BANKS, Screen, base

PHOTOS = os.environ.get("GE_FOTOS", "")
RESP = "#purchase-answer"


class CashPayment(Screen):
    def tearDown(self):
        self.pg.set_viewport_size({"width": 390, "height": 844})
        super().tearDown()

    def photo(self, name):
        if PHOTOS:
            self.pg.wait_for_timeout(350)
            self.pg.screenshot(path=f"{PHOTOS}/ge-av-{name}.png")

    def home(self, enters=0, leaves=0, invs=()):
        d = G.home(enters, leaves, invs)
        self.open_(base(bancos=BANKS, lancamentos=d["lancamentos"], investimentos=copy.deepcopy(list(invs)), indices=d["indices"], ajustes={"corrigir": True}))

    def dialog(self):
        self.js("(T.goTo('mais', null, 'invest'), true)")
        self.click('#avista [data-a="avista"]')

    def fills(self, at_sight, times, installment):
        for k, v in (("avista", at_sight), ("vezes", times), ("parcela", installment)):
            self.pg.locator(f"#purchase-{k}").fill(v)

    def response(self):
        return self.pg.inner_text(RESP).replace("\u00a0", " ")

    def test_a_resposta_ao_digitar(self):
        self.home(5000, 3500)
        self.dialog()
        self.assertEqual(self.response(), "", "sem os três valores não há resposta")
        self.fills("185000", "10x", "20000")
        self.assertEqual([self.pg.input_value(f"#purchase-{k}") for k in ("avista", "vezes", "parcela")], ["1.850,00", "10", "200,00"])
        t = self.response()
        for x in ("À vista. Parcelar custa R$ ", " a mais, mesmo com o dinheiro rendendo.", "À vista, faltam R$ 350 para fechar novembro.", "o total é R$ 2.000,00", "é o do CDI"):
            self.assertIn(x, t)
        for w in (390, 320, 1280):
            self.pg.set_viewport_size({"width": w, "height": 844})
            self.pg.wait_for_function("w => document.documentElement.scrollWidth <= w", arg=w)
            self.photo(str(w))
        self.fills("200000", "10", "20000")
        t = self.response()
        self.assertIn("Parcelado. Sobram R$ ", t)
        self.assertNotIn("faltam", t, "o aperto do mês só interessa para quem vai pagar à vista")
        self.fills("191100", "10", "20000")
        self.assertIn("Dá quase na mesma.", self.response())
        self.fills("191100", "1", "20000")
        self.assertEqual(self.response(), "")

    def test_da_nova_despesa(self):
        self.home()
        self.js("(T.openEntry(), true)")
        self.assertEqual(self.account('#sheets [data-a="lf-avista"]'), 0, "só no Parcelado")
        self.pg.locator("#lf-value").fill("200000")
        self.click('#sheets [data-a="lf-set"][data-v="parcelado"]')
        self.pg.locator('#sheets [data-lf="vezes"]').fill("10")
        self.photo("despesa")
        self.click('#sheets [data-a="lf-avista"]')
        self.assertEqual([self.pg.input_value(f"#purchase-{k}") for k in ("avista", "vezes", "parcela")], ["", "10", "200,00"])
        self.pg.locator("#purchase-avista").fill("185000")
        self.assertIn("À vista.", self.response())
        self.js("(T.closeSheet(false, true), true)")
        self.pg.wait_for_function("() => document.querySelectorAll('#sheets > .page-sheet').length === 1")
        self.assertEqual((self.pg.input_value("#lf-value"), self.pg.input_value('#sheets [data-lf="vezes"]')), ("2.000,00", "10"), "a despesa continua como estava")

    def test_a_mesma_conta_do_servidor(self):
        inv = {"id": "i1", "nome": "Caixinha", "tipo": "caixinha", "valor": 9000, "data_valor": "2026-11-02", "indexador": "cdi_pct", "taxa": 90, "liquidez": "diaria", "titular": "meu", "banco": ""}
        for home in ((0, 0), (5000, 3500), (3000, 3500, [inv])):
            self.home(*home)
            d = G.S.normalize(self.data())
            for v in ((1850, 10, 200), (2000, 10, 200), (1911, 10, 200), (900, 3, 310.5), (12000, 48, 299.9)):
                r = G.A.compare(d, *v, G.TODAY)
                screen = self.js("(r => [r.melhor, r.dif, r.total, r.falta])(T.comparesPurchase(...a))", list(v))
                self.assertEqual(screen, [r["melhor"], r["dif"], r["total"], r["falta"]], (home[:2], v))


if __name__ == "__main__":
    unittest.main()
