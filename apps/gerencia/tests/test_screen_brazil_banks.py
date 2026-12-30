"""No Novo banco, o nome sugere da lista oficial (a caixa de sugestões da família) e guarda o código. Na prévia, a lista é a dos bancos comuns
(known-banks.js). Dados inventados (Ana, Beto, Banco Sol)."""
import unittest

from tests.screen_base import BANKS, Screen, base, sync_playwright


@unittest.skipUnless(sync_playwright, "precisa do playwright")
class TestNewBankWithCode(Screen):
    def open_database(self, name=None):
        self.open_(base(bancos=BANKS))
        self.js(f"(T.openBank(null, {name!r} || ''), true)" if name else "(T.openBank(null), true)")

    def suggestions(self):
        return self.texts('.page-sheet .sug-op')

    def test_escolher_pelo_codigo_guarda_o_codigo(self):
        self.open_database()
        self.assertEqual(self.js("document.querySelectorAll('#dl-b option').length > 30"), True, "a lista e os comuns sem código")
        self.fill_in("#b-name", "077")
        self.assertEqual(self.suggestions(), ["Inter · 077"])
        self.click('.page-sheet .sug-op')
        self.assertEqual(self.pg.input_value("#b-name"), "Inter")
        self.assertEqual(self.pg.locator('.page-sheet .bank-code').inner_text(), "Código 077")
        self.fill_in("#b-name", "Inter da Ana")
        self.assertEqual(self.js("[T.FB.codigo, T.FB.ispb]"), ["077", "00416968"], "um comum dentro do nome")
        self.fill_in("#b-name", "Banco Sol")
        self.assertIsNone(self.js("T.FB.codigo || null"))
        self.assertFalse(self.pg.locator('.page-sheet .bank-code').is_visible(), "sem código, a linha some")
        self.fill_in("#b-name", "itau")
        self.assertEqual(self.js("T.FB.codigo"), "341", "sem acento")
        self.fill_in('#sheets [data-fbc="pessoa"][data-i="0"]', "Beto")
        self.click('#sheets [data-a="b-salvar"]:not([data-mais])')
        b = next(x for x in self.data()["bancos"] if x["nome"] == "itau")
        self.assertEqual((b["codigo"], b["ispb"]), ("341", "60701190"))

    def test_o_nome_que_a_ia_viu_ja_vem_com_o_codigo(self):
        self.open_database("Caixa")
        self.assertEqual(self.js("T.FB.codigo"), "104")
        self.assertEqual(self.pg.locator('.page-sheet .bank-code').inner_text(), "Código 104")

    def test_a_lista_do_servidor_troca_a_dos_comuns(self):
        self.open_database()
        self.js("""(T.S.bancosBr = null, T.api.banksList = async () => ({ bancos: [
            { codigo: '707', ispb: '62232889', nome: 'Banco Daycoval S.A', oficial: 'BCO DAYCOVAL S.A', comum: false },
            { codigo: '001', ispb: '00000000', nome: 'Banco do Brasil', oficial: 'BCO DO BRASIL S.A.', comum: true }, { codigo: 'x' }] }),
            T.loadBrBanks(), true)""")
        self.pg.wait_for_function("document.querySelector('#dl-b option') && document.querySelector('#dl-b option').value === 'Banco do Brasil · 001'")
        self.fill_in("#b-name", "dayc")
        self.assertEqual(self.suggestions(), ["Banco Daycoval S.A · 707"])
        self.click('.page-sheet .sug-op')
        self.assertEqual(self.pg.locator('.page-sheet .bank-code').inner_text(), "Código 707 · BCO DAYCOVAL S.A")
        self.js("(T.S.bancosBr = null, T.api.banksList = async () => ({ bancos: [] }), T.loadBrBanks(), true)")
        self.js("(T.S.bancosBr = null, T.api.banksList = async () => { throw new Error('fora'); }, T.loadBrBanks(), true)")
        self.pg.wait_for_function("!window.GERENCIA_TESTE.S.bancosBrPedido")
        self.assertEqual(self.js("T.brBanks().length"), 30, "sem a lista do servidor, a dos comuns")


if __name__ == "__main__":
    unittest.main()
