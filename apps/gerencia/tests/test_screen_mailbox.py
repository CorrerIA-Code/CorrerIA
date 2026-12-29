"""Na tela: a conta de e-mail das faturas sem o Home Assistant (o cartão Faturas por e-mail no site do CorrerIA). E-mails e senhas inventados."""
import os
import unittest

from tests import test_screen_email as E

FOTOS = os.environ.get("GE_FOTOS", "")
CAMPOS = "[...document.querySelectorAll('#email [data-mail]')].filter(x => x.offsetParent).map(x => x.id)"


class CaixaDeEntrada(E.TelaEmail):
    def setUp(self):
        super().setUp()
        self.js("(window.__casa0 = window.__casa0 || window.appsDoSite, window.appsDoSite = {...window.__casa0, site: () => true, casa: () => ({...window.__casa0.casa(), ha: false, aparelhos: false})}, true)")
        self.addCleanup(lambda: self.js("(window.appsDoSite = window.__casa0, T.api._caixas = [], T.S.mailRasc = null, T.S.mailNova = false, T.render(), true)"))
        self.js("(T.api._caixas = [], T.S.mailRasc = null, T.S.mailNova = false, true)")

    def foto(self, nome):
        if FOTOS:
            self.pg.locator("#email").screenshot(path=f"{FOTOS}/ge-caixa-{nome}.png")

    def test_ligar_outra_e_tirar(self):
        self.abrir_com([], ui=E.INTEG)
        self.assertIn("Como configurar", self.texto("#email"))
        self.assertNotIn("Home Assistant", self.texto("#email"))
        self.assertEqual(self.js(CAMPOS), ["mail-email", "mail-senha"])
        self.assertEqual(self.js("document.querySelector('#mail-senha').type"), "password")
        self.assertNotIn("Procurar faturas agora", self.texto("#email"), "sem conta, não há onde procurar")
        vao = "(a, b) => { const r = s => document.querySelector(s).getBoundingClientRect(); return Math.round(r(b).top - r(a).bottom); }"
        self.assertEqual(self.pg.evaluate(vao.replace("(a, b)", "([a, b])"), ["#email .passos-box", "#email .campo"]), 18)
        self.foto("comeco")
        self.clicar('#email [data-a="mail-salvar"]')
        self.assertIn("Escreva o e-mail inteiro", self.js("document.querySelector('.toast, #toast').textContent"))
        self.pg.fill("#mail-email", "ana@bancoazul.com.br")
        self.assertEqual(self.js(CAMPOS), ["mail-email", "mail-senha", "mail-servidor"], "o provedor que o app não conhece pede o servidor")
        self.pg.fill("#mail-email", "ana@gmail.com")
        self.assertEqual(self.js(CAMPOS), ["mail-email", "mail-senha"])
        self.pg.fill("#mail-senha", "abcd efgh ijkl mnop")
        self.js("(T.render(), true)")
        self.assertEqual(self.js("document.querySelector('#mail-senha').value"), "abcd efgh ijkl mnop", "o que foi colado não some quando a tela se refaz")
        self.trocar_api("emailConta", "async function (c) { this.__foi = c; return window.__api0.emailConta.call(this, c); }")
        self.clicar('#email [data-a="mail-salvar"]')
        self.pg.wait_for_selector('#email [data-a="mail-tirar"]')
        self.assertEqual(self.js("T.api.__foi"), {"email": "ana@gmail.com", "senha": "abcd efgh ijkl mnop", "servidor": ""})
        self.assertEqual(self.js(CAMPOS), [])
        self.assertEqual(self.js("T.S.mailRasc"), None, "a senha sai da memória")
        self.assertIn("Procurar faturas agora", self.texto("#email"))
        self.assertEqual(self.pg.evaluate("() => { const L = document.querySelectorAll('#email .btn.larga'); return Math.round(L[1].getBoundingClientRect().top - L[0].getBoundingClientRect().bottom); }"), 8)
        self.foto("ligada")
        self.clicar('#email [data-a="mail-nova"]')
        self.assertEqual(self.js(CAMPOS), ["mail-email", "mail-senha"])
        self.clicar('#email [data-a="mail-tirar"]')
        self.clicar('#folhas .btn.perigo, .folha .btn.perigo')
        self.pg.wait_for_function("() => !document.querySelector('#email [data-a=\"mail-tirar\"]')")

    def test_a_senha_que_deixou_de_valer(self):
        self.js("(T.api._caixas = [{id: 'caixa-1', nome: 'ana@exemplo.com', ok: false, recusada: true, erro: 'O e-mail ou a senha não foi aceito. A senha é a de app, não a da conta.'}], true)")
        self.abrir_com([], ui=E.INTEG)
        self.assertIn("não foi aceito", self.texto("#email .of-parou"))
        self.assertEqual((self.js(CAMPOS), self.js("document.querySelector('#mail-email').value")), (["mail-email", "mail-senha"], "ana@exemplo.com"), "só falta a senha nova")
        self.foto("recusada")


if __name__ == "__main__":
    unittest.main()
