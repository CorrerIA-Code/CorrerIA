"""Na tela: a cota dos fundos pela CVM. O cartão das Integrações e, no investimento do tipo Fundo, a procura, quantas cotas e o valor com o dia da
cota. Fundos e valores inventados (os da prévia)."""
import os
import unittest

from tests.screen_base import BANCOS, Tela, base

FOTOS = os.environ.get("GE_FOTOS", "")
INTEG = {"tab": "mais", "maisTela": "config", "maisAba": "integracoes"}
LUME = {"id": "i1", "nome": "Reserva Lume", "banco": "b1", "tipo": "fundo", "valor": 100, "data_valor": "2026-11-01", "indexador": "cdi_pct", "taxa": 100, "liquidez": "diaria",
        "titular": "meu", "cnpj": "00000000000190", "subclasse": "", "fundo": "LUME RENDA FIXA FIF RESP LIMITADA", "qtd": 10}


class Funds(Tela):
    def setUp(self):
        self.js("(T.api._fundos = false, T.S.fundos = undefined, true)")

    def open(self, on, *investments, ui=None):
        self.js("(T.api._fundos = a, T.S.fundos = undefined, true)", on)
        self.abrir(base(bancos=BANCOS, investimentos=list(investments)), ui=ui)
        self.esperar()

    def photo(self, name, sel=None):
        if FOTOS:
            (self.pg.locator(sel) if sel else self.pg).screenshot(path=f"{FOTOS}/ge-fundos-{name}.png")

    def test_the_card(self):
        self.open(False, LUME, ui=INTEG)
        self.pg.wait_for_selector("#fundos .sw")
        self.assertEqual(self.pg.get_attribute("#fundos .sw", "aria-checked"), "false", "desligado de início")
        self.assertNotIn("Atualizar agora", self.texto("#fundos"))
        self.clicar("#fundos .sw")
        self.pg.wait_for_selector("#fun-status")
        self.assertIn("1 fundo · cota de ", self.texto("#fun-status"))
        self.photo("card", "#fundos")
        self.js("(T.S.fundos = Object.assign({}, T.S.fundos, { sem_cota: ['Velho'], erro: 'A CVM não respondeu.' }), T.render(), true)")
        self.assertIn("Sem cota na CVM: Velho. Se o fundo tem subclasses, escolha a sua.", self.texto("#fun-status"))
        self.assertIn("A CVM não respondeu.", self.texto("#fun-status"))
        self.js("""(T.S.fundos = Object.assign({}, T.S.fundos, { paradas: [{ chave: '00000000000190', nome: 'Reserva Lume', em: '2026-11-12', dias: 8 }] }), T.render(), true)""")
        self.assertIn("Reserva Lume: há 8 dias úteis sem cota nova. A última é de 12/11/2026.", self.texto("#fun-status"))
        self.assertIn("gov.br", self.pg.get_attribute("#fun-status a", "href"))
        self.photo("stopped", "#fundos")
        self.clicar('[data-a="fun-atualizar"]')
        self.pg.wait_for_function("() => /Cota de /.test(document.getElementById('toast').textContent)")
        self.open(True, ui=INTEG)
        self.pg.wait_for_selector("#fun-status")
        self.assertIn("Nenhum fundo escolhido", self.texto("#fun-status"))
        self.assertTrue(self.pg.is_disabled('[data-a="fun-atualizar"]'))

    def test_choosing_the_fund(self):
        self.open(True, ui={"tab": "investimentos"})
        self.js("(T.abrirInvestimento(null, { tipo: 'fundo' }), true)")
        self.pg.wait_for_selector("#f-fundoq")
        self.pg.fill("#f-nome", "Reserva")
        self.pg.type("#f-fundoq", "lu")
        self.assertEqual(self.texto("#f-fundo-lista"), "")
        self.pg.type("#f-fundoq", "me")
        self.pg.wait_for_selector(".fundo-op")
        self.assertEqual(self.pg.locator(".fundo-op").count(), 2)
        self.assertIn("00.000.000/0001-90", self.texto(".fundo-op"))
        self.photo("search")
        self.clicar(".fundo-op")
        self.pg.wait_for_selector("#f-qtd")
        self.assertEqual(self.js("document.activeElement.id"), "f-qtd", "já dá para digitar")
        self.clicar('[data-a="f-salvar"]')
        self.assertIn("Coloque quantas cotas.", self.texto("#f-fundo"))
        self.assertNotIn("Coloque o valor.", self.texto("#folhas"), "o valor vem da cota")
        self.pg.fill("#f-qtd", "10,12345678")
        self.photo("chosen")
        self.clicar('[data-a="f-salvar"]')
        self.pg.wait_for_function("() => window.GERENCIA_TESTE.S.d.investimentos[0].cotacao")
        inv = self.dados()["investimentos"][0]
        self.assertEqual((inv["cnpj"], inv["qtd"], inv["valor"]), ("00000000000190", 10.12345678, 124.98))
        self.js("(T.render(), true)")
        self.assertIn("valor de ", self.texto(".inv-pe"), "o dia da cota")

    def test_changing_and_turning_off(self):
        self.open(True, dict(LUME, cotacao={"preco": 12.3456, "em": "2026-10-30"}), ui={"tab": "investimentos"})
        self.js("(T.abrirInvestimento('i1'), true)")
        self.pg.wait_for_selector("#f-qtd")
        self.assertIn("Cota de R$ 12,3456 em 30/10/2026. O valor acompanha a cota.", self.texto("#f-fundo"))
        self.js("(T.S.fundos = Object.assign({}, T.S.fundos, { paradas: [{ chave: '00000000000190', nome: 'Reserva Lume', em: '2026-10-30', dias: 11 }] }), T.fecharFolha(), T.abrirInvestimento('i1'), true)")
        self.assertIn("A CVM está há 11 dias úteis sem uma nova: veja o valor de hoje no app de onde você investe ou na consulta da CVM.", self.texto("#f-fundo"))
        self.pg.fill("#f-qtd", "20")
        self.clicar('[data-a="f-salvar"]')
        self.pg.wait_for_function("() => window.GERENCIA_TESTE.S.d.investimentos[0].valor === 246.91")
        self.assertEqual(self.dados()["investimentos"][0]["data_valor"], "2026-10-30")
        self.js("(T.abrirInvestimento('i1'), true)")
        self.clicar('[data-a="f-fundo-trocar"]')
        self.assertEqual(self.js("document.activeElement.id"), "f-fundoq")
        self.js("(T.api.__f = T.api.fundosMudar, T.api.fundosMudar = async () => { throw new Error('A CVM não respondeu.'); }, true)")
        self.addCleanup(lambda: self.js("(T.api.__f && (T.api.fundosMudar = T.api.__f), delete T.api.__f, true)"))
        self.pg.type("#f-fundoq", "brisa")
        self.pg.wait_for_selector("#f-fundo-lista .msg-erro")
        self.js("(T.api.fundosMudar = async () => ({ itens: [], mais: false }), true)")
        self.pg.type("#f-fundoq", "x")
        self.pg.wait_for_function("() => /Nenhum fundo assim/.test(document.querySelector('#f-fundo-lista').textContent)")
        self.js("(T.S.fundos = Object.assign({}, T.S.fundos, { ligado: false }), T.fecharFolha(), T.abrirInvestimento('i1'), true)")
        self.esperar()
        self.assertEqual(self.conta("#f-fundo"), 0, "desligado, some da janela")
        self.pg.fill("#f-valor", "30000")
        self.clicar('[data-a="f-salvar"]')
        self.pg.wait_for_function("() => window.GERENCIA_TESTE.S.d.investimentos[0].valor === 300")
        self.assertEqual(self.dados()["investimentos"][0]["cnpj"], LUME["cnpj"], "e o fundo escolhido fica guardado")


if __name__ == "__main__":
    unittest.main()
