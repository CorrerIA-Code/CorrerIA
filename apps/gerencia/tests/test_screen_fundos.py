"""Na tela: a cota dos fundos pela CVM. O cartão das Integrações e, no investimento do tipo Fundo, a procura, quantas cotas e o valor com o dia da
cota. Fundos e valores inventados (os da prévia)."""
import os
import unittest

from tests.screen_base import BANKS, Screen, base

PHOTOS = os.environ.get("GE_FOTOS", "")
INTEG = {"tab": "mais", "maisTela": "config", "maisAba": "integracoes"}
LUME = {"id": "i1", "nome": "Reserva Lume", "banco": "b1", "tipo": "fundo", "valor": 100, "data_valor": "2026-11-01", "indexador": "cdi_pct", "taxa": 100, "liquidez": "diaria",
        "titular": "meu", "cnpj": "00000000000190", "subclasse": "", "fundo": "LUME RENDA FIXA FIF RESP LIMITADA", "qtd": 10}


class Funds(Screen):
    def setUp(self):
        self.js("(T.api._fundos = false, T.S.fundos = undefined, true)")

    def open(self, on, *investments, ui=None):
        self.js("(T.api._fundos = a, T.S.fundos = undefined, true)", on)
        self.open_(base(bancos=BANKS, investimentos=list(investments)), ui=ui)
        self.wait()

    def photo(self, name, sel=None):
        if PHOTOS:
            (self.pg.locator(sel) if sel else self.pg).screenshot(path=f"{PHOTOS}/ge-fundos-{name}.png")

    def test_the_card(self):
        self.open(False, LUME, ui=INTEG)
        self.pg.wait_for_selector("#fundos .sw")
        self.assertEqual(self.pg.get_attribute("#fundos .sw", "aria-checked"), "false", "desligado de início")
        self.assertNotIn("Atualizar agora", self.text("#fundos"))
        self.click("#fundos .sw")
        self.pg.wait_for_selector("#fun-status")
        self.assertIn("1 fundo · cota de ", self.text("#fun-status"))
        self.photo("card", "#fundos")
        self.js("(T.S.fundos = Object.assign({}, T.S.fundos, { sem_cota: ['Velho'], erro: 'A CVM não respondeu.' }), T.render(), true)")
        self.assertIn("Sem cota na CVM: Velho. Se o fundo tem subclasses, escolha a sua.", self.text("#fun-status"))
        self.assertIn("A CVM não respondeu.", self.text("#fun-status"))
        self.js("""(T.S.fundos = Object.assign({}, T.S.fundos, { paradas: [{ chave: '00000000000190', nome: 'Reserva Lume', em: '2026-11-12', dias: 8 }] }), T.render(), true)""")
        self.assertIn("Reserva Lume: há 8 dias úteis sem cota nova. A última é de 12/11/2026.", self.text("#fun-status"))
        self.assertIn("gov.br", self.pg.get_attribute("#fun-status a", "href"))
        self.photo("stopped", "#fundos")
        self.click('[data-a="fun-atualizar"]')
        self.pg.wait_for_function("() => /Cota de /.test(document.getElementById('toast').textContent)")
        self.open(True, ui=INTEG)
        self.pg.wait_for_selector("#fun-status")
        self.assertIn("Nenhum fundo escolhido", self.text("#fun-status"))
        self.assertTrue(self.pg.is_disabled('[data-a="fun-atualizar"]'))

    def test_choosing_the_fund(self):
        self.open(True, ui={"tab": "investimentos"})
        self.js("(T.openInvestment(null, { tipo: 'fundo' }), true)")
        self.pg.wait_for_selector("#f-fundoq")
        self.pg.fill("#f-nome", "Reserva")
        self.pg.type("#f-fundoq", "lu")
        self.assertEqual(self.text("#f-backdrop-list"), "")
        self.pg.type("#f-fundoq", "me")
        self.pg.wait_for_selector(".backdrop-op")
        self.assertEqual(self.pg.locator(".backdrop-op").count(), 2)
        self.assertIn("00.000.000/0001-90", self.text(".backdrop-op"))
        self.photo("search")
        self.click(".backdrop-op")
        self.pg.wait_for_selector("#f-quantity")
        self.assertEqual(self.js("document.activeElement.id"), "f-quantity", "já dá para digitar")
        self.click('[data-a="f-salvar"]')
        self.assertIn("Coloque quantas cotas.", self.text("#f-backdrop"))
        self.assertNotIn("Coloque o valor.", self.text("#sheets"), "o valor vem da cota")
        self.pg.fill("#f-quantity", "10,12345678")
        self.photo("chosen")
        self.click('[data-a="f-salvar"]')
        self.pg.wait_for_function("() => window.GERENCIA_TESTE.S.d.investimentos[0].cotacao")
        inv = self.data()["investimentos"][0]
        self.assertEqual((inv["cnpj"], inv["qtd"], inv["valor"]), ("00000000000190", 10.12345678, 124.98))
        self.js("(T.render(), true)")
        self.assertIn("valor de ", self.text(".invest-footer"), "o dia da cota")

    def test_changing_and_turning_off(self):
        self.open(True, dict(LUME, cotacao={"preco": 12.3456, "em": "2026-10-30"}), ui={"tab": "investimentos"})
        self.js("(T.openInvestment('i1'), true)")
        self.pg.wait_for_selector("#f-quantity")
        self.assertIn("Cota de R$ 12,3456 em 30/10/2026. O valor acompanha a cota.", self.text("#f-backdrop"))
        self.js("(T.S.fundos = Object.assign({}, T.S.fundos, { paradas: [{ chave: '00000000000190', nome: 'Reserva Lume', em: '2026-10-30', dias: 11 }] }), T.closeSheet(), T.openInvestment('i1'), true)")
        self.assertIn("A CVM está há 11 dias úteis sem uma nova: veja o valor de hoje no app de onde você investe ou na consulta da CVM.", self.text("#f-backdrop"))
        self.pg.fill("#f-quantity", "2.000")
        self.click('[data-a="f-salvar"]')
        self.pg.wait_for_function("() => window.GERENCIA_TESTE.S.d.investimentos[0].valor === 24691.2")
        self.assertEqual(self.data()["investimentos"][0]["data_valor"], "2026-10-30")
        self.js("(T.openInvestment('i1'), true)")
        self.click('[data-a="f-fundo-trocar"]')
        self.assertEqual(self.js("document.activeElement.id"), "f-fundoq")
        self.js("(T.api.__f = T.api.fundosMudar, T.api.fundosMudar = async () => { throw new Error('A CVM não respondeu.'); }, true)")
        self.addCleanup(lambda: self.js("(T.api.__f && (T.api.fundosMudar = T.api.__f), delete T.api.__f, true)"))
        self.pg.type("#f-fundoq", "brisa")
        self.pg.wait_for_selector("#f-backdrop-list .msg-error")
        self.js("(T.api.fundosMudar = async () => ({ itens: [], mais: false }), true)")
        self.pg.type("#f-fundoq", "x")
        self.pg.wait_for_function("() => /Nenhum fundo assim/.test(document.querySelector('#f-backdrop-list').textContent)")
        self.js("(T.S.fundos = Object.assign({}, T.S.fundos, { ligado: false }), T.closeSheet(), T.openInvestment('i1'), true)")
        self.wait()
        self.assertEqual(self.account("#f-backdrop"), 0, "desligado, some da janela")
        self.pg.fill("#f-value", "30000")
        self.click('[data-a="f-salvar"]')
        self.pg.wait_for_function("() => window.GERENCIA_TESTE.S.d.investimentos[0].valor === 300")
        self.assertEqual(self.data()["investimentos"][0]["cnpj"], LUME["cnpj"], "e o fundo escolhido fica guardado")


if __name__ == "__main__":
    unittest.main()
