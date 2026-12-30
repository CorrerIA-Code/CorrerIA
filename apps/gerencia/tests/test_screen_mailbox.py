"""Na tela: a conta de e-mail das faturas sem o Home Assistant (o cartão Faturas por e-mail no site do CorrerIA). E-mails e senhas inventados."""
import os
import unittest

from tests import test_screen_email as E
from tests.base import import_server

import_server()
from services import mail_servers  # noqa: E402

PHOTOS = os.environ.get("GE_FOTOS", "")
FIELDS = "[...document.querySelectorAll('#email [data-mail]')].filter(x => x.offsetParent).map(x => x.id)"


class Inbox(E.EmailScreen):
    def setUp(self):
        super().setUp()
        self.js("(window.__casa0 = window.__casa0 || window.appsDoSite, window.appsDoSite = {...window.__casa0, site: () => true, casa: () => ({...window.__casa0.casa(), ha: false, aparelhos: false})}, true)")
        self.addCleanup(lambda: self.js("(window.appsDoSite = window.__casa0, T.api._mailboxes = [], T.S.mailRasc = null, T.S.mailNova = false, T.render(), true)"))
        self.js("(T.api._mailboxes = [], T.S.mailRasc = null, T.S.mailNova = false, T.OPEN_ITEMS.delete('mail-servidor'), true)")

    def photo(self, name):
        if PHOTOS:
            self.pg.locator("#email").screenshot(path=f"{PHOTOS}/ge-caixa-{name}.png")

    def test_ligar_outra_e_tirar(self):
        self.open_with([], ui=E.INTEG)
        self.assertIn("Como configurar", self.text("#email"))
        self.assertNotIn("Home Assistant", self.text("#email"))
        self.assertEqual(self.js(FIELDS), ["mail-email", "mail-senha"])
        self.assertEqual(self.js("document.querySelector('#mail-senha').type"), "password")
        self.assertNotIn("Procurar faturas agora", self.text("#email"), "sem conta, não há onde procurar")
        gap = "(a, b) => { const r = s => document.querySelector(s).getBoundingClientRect(); return Math.round(r(b).top - r(a).bottom); }"
        self.assertEqual(self.pg.evaluate(gap.replace("(a, b)", "([a, b])"), ["#email .instructions-box", "#email .form-field"]), 18)
        self.photo("comeco")
        self.click('#email [data-a="mail-salvar"]')
        self.assertIn("Escreva o e-mail inteiro", self.js("document.querySelector('.toast, #toast').textContent"))
        self.pg.fill("#mail-email", "ana@bancoazul.com.br")
        self.assertEqual(self.js(FIELDS), ["mail-email", "mail-senha", "mail-servidor"], "o provedor que o app não conhece pede o servidor")
        self.pg.fill("#mail-email", "ana@gmail.com")
        self.assertEqual(self.js(FIELDS), ["mail-email", "mail-senha"])
        self.pg.fill("#mail-senha", "abcd efgh ijkl mnop")
        self.js("(T.render(), true)")
        self.assertEqual(self.js("document.querySelector('#mail-senha').value"), "abcd efgh ijkl mnop", "o que foi colado não some quando a tela se refaz")
        self.replace_api("emailAccount", "async function (c) { this.__foi = c; return window.__api0.emailAccount.call(this, c); }")
        self.click('#email [data-a="mail-salvar"]')
        self.pg.wait_for_selector('#email [data-a="mail-tirar"]')
        self.assertEqual(self.js("T.api.__foi"), {"email": "ana@gmail.com", "senha": "abcd efgh ijkl mnop", "servidor": ""})
        self.assertEqual(self.js(FIELDS), [])
        self.assertEqual(self.js("T.S.mailRasc"), None, "a senha sai da memória")
        self.assertIn("Procurar faturas agora", self.text("#email"))
        self.assertEqual(self.pg.evaluate("() => { const L = document.querySelectorAll('#email .btn.is-wide'); return Math.round(L[1].getBoundingClientRect().top - L[0].getBoundingClientRect().bottom); }"), 8)
        self.photo("ligada")
        self.click('#email [data-a="mail-nova"]')
        self.assertEqual(self.js(FIELDS), ["mail-email", "mail-senha"])
        self.click('#email [data-a="mail-tirar"]')
        self.click('#sheets .btn.risk, .page-sheet .btn.risk')
        self.pg.wait_for_function("() => !document.querySelector('#email [data-a=\"mail-tirar\"]')")

    def test_a_senha_que_deixou_de_valer(self):
        self.js("(T.api._mailboxes = [{id: 'caixa-1', nome: 'ana@exemplo.com', ok: false, recusada: true, erro: 'O e-mail ou a senha não foi aceito. A senha é a de app, não a da conta.'}], true)")
        self.open_with([], ui=E.INTEG)
        self.assertIn("não foi aceito", self.text("#email .of-stopped"))
        self.assertEqual((self.js(FIELDS), self.js("document.querySelector('#mail-email').value")), (["mail-email", "mail-senha"], "ana@exemplo.com"), "só falta a senha nova")
        self.photo("recusada")

    def test_cada_provedor_diz_qual_senha(self):
        self.open_with([], ui=E.INTEG)
        self.pg.fill("#mail-email", "ana@gmail.com")
        self.assertIn("O Gmail só aceita a senha de app.", self.text("#email"))
        self.assertEqual(self.js("document.querySelector('#email .form-field .help-text a').href"), "https://myaccount.google.com/apppasswords")
        self.assertIn("Servidor: imap.gmail.com", self.text("#email"))
        self.assertEqual(self.js("document.activeElement.id"), "mail-email", "quem escreve continua no campo")
        self.pg.fill("#mail-email", "ana@terra.com.br")
        self.assertIn("Senha do e-mail", self.text("#email"))
        self.pg.fill("#mail-email", "ana@uol.com.br")
        self.assertIn("Antes, ligue o IMAP nas configurações do site do UOL.", self.text("#email"))
        self.photo("provedor")

    def test_o_provedor_que_nao_aceita_senha_avisa_antes(self):
        self.open_with([], ui=E.INTEG)
        self.pg.fill("#mail-email", "ana@hotmail.com")
        self.assertEqual(self.js(FIELDS), ["mail-email"])
        self.assertEqual(self.text("#mail-refused"), mail_servers.no_password_text("ana@hotmail.com"), "a mesma frase do servidor")
        self.assertFalse(self.js("!!document.querySelector('#email [data-a=\"mail-salvar\"]')"))
        self.photo("sem-senha")
        self.click('#email [data-v="mail-servidor"]')
        self.pg.fill("#mail-servidor", "imap.exemplo.com")
        self.assertEqual(self.js(FIELDS), ["mail-email", "mail-senha", "mail-servidor"], "com outro servidor, o da pessoa vale mais")

    def test_o_servidor_que_a_pessoa_escreve(self):
        self.open_with([], ui=E.INTEG)
        self.replace_api("emailAccount", "async function (c) { this.__foi = c; return window.__api0.emailAccount.call(this, c); }")
        self.pg.fill("#mail-email", "ana@gmail.com")
        self.pg.fill("#mail-senha", "abcd efgh ijkl mnop")
        self.click('#email [data-v="mail-servidor"]')
        self.assertEqual(self.js("document.querySelector('#mail-servidor').placeholder"), "imap.gmail.com")
        for typed, sent in (("", "imap.gmail.com"), ("imap.exemplo.com", "imap.exemplo.com")):
            self.pg.fill("#mail-servidor", typed)
            self.assertEqual(self.js("T.chosenServer('ana@gmail.com')"), sent)
        self.click('#email [data-a="mail-salvar"]')
        self.pg.wait_for_selector('#email [data-a="mail-tirar"]')
        self.assertEqual(self.js("T.api.__foi.servidor"), "imap.exemplo.com")

    def test_um_provedor_novo_na_tabela(self):
        self.addCleanup(lambda: self.js("(T.useOutsideRules(null), true)"))
        self.open_with([], ui=E.INTEG)
        self.js("(T.useOutsideRules({ mail_servers: { provedores: [{ nome: 'Lua', dominios: ['lua.exemplo.com.br'], servidor: 'imap.lua.exemplo.com.br', senha: 'nao' }] } }), true)")
        self.pg.fill("#mail-email", "ana@lua.exemplo.com.br")
        self.assertEqual(self.text("#mail-refused"), "O Lua não deixa o GerencIA entrar com senha. Encaminhe as faturas para um e-mail de outro provedor e ligue esse e-mail aqui.")


if __name__ == "__main__":
    unittest.main()
