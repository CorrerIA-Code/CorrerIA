"""Na tela: a janela À vista ou parcelado?, do cartão do Mais e da Nova despesa; e a conta da tela contra a do cash_or_installments.py. Valores inventados; o
relógio parado em 02/11/2026."""
import copy
import os
import unittest

from tests import test_cash_price as G
from tests.screen_base import BANCOS, Tela, base

FOTOS = os.environ.get("GE_FOTOS", "")
RESP = "#av-resposta"


class AVista(Tela):
    def tearDown(self):
        self.pg.set_viewport_size({"width": 390, "height": 844})
        super().tearDown()

    def foto(self, nome):
        if FOTOS:
            self.pg.wait_for_timeout(350)
            self.pg.screenshot(path=f"{FOTOS}/ge-av-{nome}.png")

    def casa(self, entra=0, sai=0, invs=()):
        d = G.casa(entra, sai, invs)
        self.abrir(base(bancos=BANCOS, lancamentos=d["lancamentos"], investimentos=copy.deepcopy(list(invs)), indices=d["indices"], ajustes={"corrigir": True}))

    def janela(self):
        self.js("(T.irPara('mais', null, 'invest'), true)")
        self.clicar('#avista [data-a="avista"]')

    def preenche(self, avista, vezes, parcela):
        for k, v in (("avista", avista), ("vezes", vezes), ("parcela", parcela)):
            self.pg.locator(f"#av-{k}").fill(v)

    def resposta(self):
        return self.pg.inner_text(RESP).replace("\u00a0", " ")

    def test_a_resposta_ao_digitar(self):
        self.casa(5000, 3500)
        self.janela()
        self.assertEqual(self.resposta(), "", "sem os três valores não há resposta")
        self.preenche("185000", "10x", "20000")
        self.assertEqual([self.pg.input_value(f"#av-{k}") for k in ("avista", "vezes", "parcela")], ["1.850,00", "10", "200,00"])
        t = self.resposta()
        for x in ("À vista. Parcelar custa R$ ", " a mais, mesmo com o dinheiro rendendo.", "À vista, faltam R$ 350 para fechar novembro.", "o total é R$ 2.000,00", "é o do CDI"):
            self.assertIn(x, t)
        for w in (390, 320, 1280):
            self.pg.set_viewport_size({"width": w, "height": 844})
            self.pg.wait_for_function("w => document.documentElement.scrollWidth <= w", arg=w)
            self.foto(str(w))
        self.preenche("200000", "10", "20000")
        t = self.resposta()
        self.assertIn("Parcelado. Sobram R$ ", t)
        self.assertNotIn("faltam", t, "o aperto do mês só interessa para quem vai pagar à vista")
        self.preenche("191100", "10", "20000")
        self.assertIn("Dá quase na mesma.", self.resposta())
        self.preenche("191100", "1", "20000")
        self.assertEqual(self.resposta(), "")

    def test_da_nova_despesa(self):
        self.casa()
        self.js("(T.abrirLancamento(), true)")
        self.assertEqual(self.conta('#folhas [data-a="lf-avista"]'), 0, "só no Parcelado")
        self.pg.locator("#lf-valor").fill("200000")
        self.clicar('#folhas [data-a="lf-set"][data-v="parcelado"]')
        self.pg.locator('#folhas [data-lf="vezes"]').fill("10")
        self.foto("despesa")
        self.clicar('#folhas [data-a="lf-avista"]')
        self.assertEqual([self.pg.input_value(f"#av-{k}") for k in ("avista", "vezes", "parcela")], ["", "10", "200,00"])
        self.pg.locator("#av-avista").fill("185000")
        self.assertIn("À vista.", self.resposta())
        self.js("(T.fecharFolha(false, true), true)")
        self.pg.wait_for_function("() => document.querySelectorAll('#folhas > .folha').length === 1")
        self.assertEqual((self.pg.input_value("#lf-valor"), self.pg.input_value('#folhas [data-lf="vezes"]')), ("2.000,00", "10"), "a despesa continua como estava")

    def test_a_mesma_conta_do_servidor(self):
        inv = {"id": "i1", "nome": "Caixinha", "tipo": "caixinha", "valor": 9000, "data_valor": "2026-11-02", "indexador": "cdi_pct", "taxa": 90, "liquidez": "diaria", "titular": "meu", "banco": ""}
        for casa in ((0, 0), (5000, 3500), (3000, 3500, [inv])):
            self.casa(*casa)
            d = G.S.normalizar(self.dados())
            for v in ((1850, 10, 200), (2000, 10, 200), (1911, 10, 200), (900, 3, 310.5), (12000, 48, 299.9)):
                r = G.A.comparar(d, *v, G.HOJE)
                tela = self.js("(r => [r.melhor, r.dif, r.total, r.falta])(T.comparaCompra(...a))", list(v))
                self.assertEqual(tela, [r["melhor"], r["dif"], r["total"], r["falta"]], (casa[:2], v))


if __name__ == "__main__":
    unittest.main()
