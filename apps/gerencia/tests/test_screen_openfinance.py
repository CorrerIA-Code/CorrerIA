"""Na tela: o extrato que chega sozinho, no Agora e na conferência, e o cartão Bancos pelo Open Finance. Bancos, pessoas, chaves e valores
inventados."""
import os
import unittest

from tests import test_screen_email as E

FOTOS = os.environ.get("GE_FOTOS", "")
ID, LUA = "11111111-1111-4111-8111-111111111111", "aaaaaaaa-0000-4000-8000-000000000001"


def linha(nome, valor, i, **k):
    return dict(E.lanc(nome, valor, ""), banco="Banco Lua", situacao="feito", pessoa="Ana", cartao=False, id_banco=f"dddddddd-0000-4000-8000-{i:012d}", **k)


def extrato(*linhas, assunto="Conta Lua final 3210"):
    return E.email(9, "conferir", "Banco Lua", assunto=assunto, origem="banco", endereco="", arquivo="", resultado={"lancamentos": list(linhas), "investimentos": []})


class OpenFinance(E.TelaEmail):
    def tearDown(self):
        self.pg.set_viewport_size({"width": 390, "height": 844})
        super().tearDown()

    def foto(self, nome, sel=None):
        if FOTOS:
            (self.pg.locator(sel) if sel else self.pg).screenshot(path=f"{FOTOS}/ge-of-{nome}.png")

    def com(self, itens=(), ui=None, of=None, **aj):
        self.js("(T.api._of = a, T.S.ofRasc = null, true)", of)
        self.abrir_com(itens, ui=ui, **dict({"email": False, "ia": False, "openfinance": True}, **aj))

    def test_no_agora_e_a_conferencia(self):
        self.com([extrato(linha("Padaria Lume", 25.9, 1), linha("Farmácia Aurora", 40, 2))])
        self.assertEqual(self.avisos(), [["Extrato Banco Lua", "Conta Lua final 3210 · 2 lançamentos", "R$ 66"]])
        self.foto("agora")
        self.js("(T.api.__acoes = [], T.api.__feito = T.api.emailAcao, T.api.emailAcao = function (...x) { T.api.__acoes.push(x); return T.api.__feito.apply(this, x); }, true)")
        self.addCleanup(lambda: self.js("(T.api.emailAcao = T.api.__feito, true)"))
        self.clicar('[data-a="email-abrir"]')
        self.assertEqual((self.folha(), self.textos("#folhas .folha-pe .btn")), ("Conferir lançamentos", ["Ignorar", "Adicionar 2 · −R$ 66"]))
        self.assertNotIn("Situação", self.texto("#folhas"), "no extrato, o que veio já aconteceu")
        self.foto("conferir")
        antes = len(self.dados()["lancamentos"])
        self.clicar('#folhas [data-a="ia-salvar"]')
        self.pg.wait_for_function("() => window.GERENCIA_TESTE.api.__acoes.length")
        self.assertEqual(self.js("T.api.__acoes"), [["feito", "e00000000009", 2]], "com quantas a pessoa viu")
        novos = self.dados()["lancamentos"][antes:]
        self.assertEqual([(x["descricao"], x["valor"], x["id_banco"][-1]) for x in novos], [("Padaria Lume", 25.9, "1"), ("Farmácia Aurora", 40, "2")])
        self.assertIn("do extrato", self.js("document.querySelector('.toast, #toast').textContent"))
        self.assertEqual(self.avisos(), [])
        self.com([extrato(linha("Padaria Lume", 25.9, 1))], openfinance=False)
        self.assertEqual(self.avisos(), [], "desligado, nada aparece")

    def test_o_que_esta_a_pagar_leva_a_baixa(self):
        self.com([])
        self.js("(T.S.d.lancamentos.push({id: 'l-net', tipo: 'despesa', descricao: 'Internet Aurora', valor: 111.11, categoria: 'c-outros-gastos', conta: '', cartao: false, data: a, pago: false, obs: ''}), T.limparMemo && T.limparMemo(), true)",
                self.js("T.iso ? T.iso(T.hoje()) : '2026-11-02'"))
        self.js("(T.S.emails.itens = [a], T.api._emails = [a], T.render(), true)", dict(extrato(dict(linha("PAG BOLETO NET", 111.11, 7), data="2026-11-02"))))
        n = len(self.dados()["lancamentos"])
        self.clicar('[data-a="email-abrir"]')
        self.assertIn("Internet Aurora", self.texto("#folhas"))
        self.clicar('#folhas [data-a="ia-salvar"]')
        self.pg.wait_for_function("() => window.GERENCIA_TESTE.S.d.lancamentos.find(l => l.id === 'l-net').pago")
        self.assertEqual(len(self.dados()["lancamentos"]), n, "não entra de novo")

    def test_o_banco_que_parou(self):
        of = {"tem": True, "fim": "••••lume", "atualizado_em": "", "erro": "", "trocar": False, "bancos": [
            {"item": LUA, "nome": "Banco Lua", "situacao": "entrar", "contas": [{"id": "c1", "nome": "Conta Lua", "final": "3210", "cartao": False, "on": True}]}]}
        self.com([dict(E.email(8, "erro", "Banco Lua", assunto="", origem="banco", endereco="", arquivo=""), id="banco-" + LUA, erro="Entre de novo no Meu Pluggy")], of=of)
        self.assertEqual(self.avisos()[0][:2], ["Banco Lua parou", "Entre de novo no Meu Pluggy"])
        self.clicar('[data-a="email-abrir"]')
        self.assertIn("Parou. Entre de novo no Meu Pluggy.", self.texto("#openfinance .of-banco"))
        self.foto("parou", "#openfinance")
        self.com([], ui=E.INTEG, of=dict(of, trocar=True, erro="O Client Secret venceu. Crie outro no Meu Pluggy e cole aqui."))
        self.pg.fill("#of-segredo", "pluggy_sk_outro")
        self.clicar('#openfinance [data-a="of-trocar"]')
        self.pg.wait_for_function("() => !document.querySelector('#of-segredo')")
        self.assertIn("Chave ••••utro", self.texto("#openfinance .status"))

    def test_until_when_each_bank_is_authorized(self):
        self.com([dict(E.email(8, "erro", "Banco Lua", assunto="", origem="banco", endereco="", arquivo=""), id="banco-" + LUA, vence=True, erro="A autorização vence em 12/03/2027. Entre de novo no Meu Pluggy.")],
                 of={"tem": True, "fim": "••••lume", "atualizado_em": "", "erro": "", "trocar": False, "bancos": [{"item": LUA, "nome": "Banco Lua", "situacao": "ok", "ate": "2027-03-12", "contas": []}]})
        self.assertEqual(self.avisos()[0][:2], ["Banco Lua vai parar", "A autorização vence em 12/03/2027. Entre de novo no Meu Pluggy."])
        self.clicar('[data-a="email-abrir"]')
        self.assertIn("Autorizado até 12/03/2027", self.texto("#openfinance .of-banco"))

    def test_o_cartao_das_integracoes(self):
        self.com([], ui=E.INTEG, openfinance=False)
        self.assertEqual((self.texto("#openfinance h2"), self.js("document.querySelectorAll('#openfinance .linha-sw').length")), ("Bancos pelo Open Finance", 1))
        self.clicar('#openfinance [data-k="openfinance"]')
        self.pg.wait_for_selector("#of-id")
        self.assertTrue(self.dados()["ajustes"]["openfinance"])
        self.assertEqual(self.js("document.querySelectorAll('#openfinance .passos li').length"), 3)
        for w in (390, 320, 1280):
            self.pg.set_viewport_size({"width": w, "height": 844})
            self.pg.wait_for_function("w => document.documentElement.scrollWidth <= w", arg=w)
            self.foto(f"passos-{w}", "#openfinance")
        self.pg.fill("#of-id", "nada")
        self.clicar('#openfinance [data-a="of-salvar"]')
        self.pg.wait_for_function("() => /Client ID/.test(document.querySelector('.toast, #toast').textContent)")
        self.assertEqual(self.js("document.querySelector('#of-id').value"), "nada", "o que foi colado fica")
        self.pg.fill("#of-id", ID), self.pg.fill("#of-segredo", "pluggy_sk_de_mentira_lume"), self.pg.fill("#of-item", LUA)
        self.clicar('#openfinance [data-a="of-salvar"]')
        self.pg.wait_for_selector("#openfinance .of-banco")
        self.assertIn("Chave ••••lume · atualizado", self.texto("#openfinance .status"))
        self.assertEqual(self.js("[...document.querySelectorAll('#openfinance .sub-op b')].map(b => b.textContent)"), ["Conta corrente final 4321", "Cartão Lua final 1234"])
        self.assertEqual(self.js("document.querySelector('#of-item').value"), "")
        for w in (390, 320, 1280):
            self.pg.set_viewport_size({"width": w, "height": 844})
            self.pg.wait_for_function("w => document.documentElement.scrollWidth <= w", arg=w)
            self.foto(f"ligado-{w}", "#openfinance")
        self.clicar(f'#openfinance [data-k="{LUA}2"]')
        self.pg.wait_for_function(f"() => document.querySelector('#openfinance [data-k=\"{LUA}2\"]').getAttribute('aria-checked') === 'false'")
        self.clicar('#openfinance [data-a="of-item"]')
        self.pg.wait_for_function("() => /itemId/.test(document.querySelector('.toast, #toast').textContent)")
        self.pg.fill("#of-item", LUA.replace("0001", "0002"))
        self.clicar('#openfinance [data-a="of-item"]')
        self.pg.wait_for_function("() => document.querySelectorAll('#openfinance .of-banco').length === 2")
        self.clicar('#openfinance [data-a="of-atualizar"]')
        self.pg.wait_for_function("() => !window.GERENCIA_TESTE.S.ofBusca")
        self.clicar(f'#openfinance [data-a="of-tirar"][data-v="{LUA}"]')
        self.assertEqual(self.folha(), "Tirar Banco Lua?")
        self.clicar("#folhas .btn.perigo")
        self.pg.wait_for_function("() => document.querySelectorAll('#openfinance .of-banco').length === 1")
        self.clicar('#openfinance [data-a="of-apagar"]')
        self.clicar("#folhas .btn.perigo")
        self.pg.wait_for_selector("#of-id")


class SemAdministrar(E.TelaEmail):
    """Quem não administra vê o que está ligado, sem os campos e os botões de mexer nas chaves e nas contas da casa."""
    DICA = "Só quem administra muda as chaves e as contas da casa."
    BANCO = {"item": LUA, "nome": "Banco Lua", "situacao": "sumiu", "contas": [{"id": "c1", "nome": "Conta Lua", "final": "3210", "cartao": False, "on": True}]}
    CONTA = {"id": "caixa-1", "nome": "casa@exemplo.com", "ok": True, "recusada": False, "erro": ""}

    def setUp(self):
        super().setUp()
        self.js("(window.__casa0 = window.__casa0 || window.appsDoSite, window.appsDoSite = {...window.__casa0, site: () => true, casa: () => ({...window.__casa0.casa(), ha: false, aparelhos: false})}, true)")
        self.addCleanup(lambda: self.js("(window.parent = window, window.appsDoSite = window.__casa0, T.api._caixas = [], T.api._of = null, T.api._brapi = '', T.S.cotacoes = undefined, T.render(), true)"))
        self.addCleanup(self.pg.set_viewport_size, {"width": 390, "height": 844})

    def como(self, adm, of, caixas, brapi):
        self.js("(window.parent = { document: { querySelector: s => s === 'home-assistant' ? { hass: { themes: { darkMode: true }, user: { id: 'u-1', is_admin: a } } } : null } }, true)", adm)
        self.js("(T.api._of = a[0], T.api._caixas = a[1], T.api._brapi = a[2], T.S.cotacoes = undefined, T.S.ofRasc = T.S.mailRasc = null, T.S.mailNova = false, true)", [of, caixas, brapi])
        self.abrir_com([], ui=E.INTEG, openfinance=True)
        self.pg.wait_for_function("() => T.S.cotacoes".replace("T.", "window.GERENCIA_TESTE."))
        self.js("(T.render(), true)")

    def acoes(self, sel):
        return self.js("[...document.querySelectorAll(a + ' [data-a]')].map(x => x.dataset.a).filter(x => /^(of|mail|cot|email-proc)/.test(x))", sel)

    def test_com_tudo_ligado(self):
        of = {"tem": True, "fim": "••••1234", "atualizado_em": "", "erro": "", "trocar": True, "bancos": [self.BANCO]}
        for largura in (320, 390, 1280):
            with self.subTest(largura=largura):
                self.pg.set_viewport_size({"width": largura, "height": 844})
                self.como(False, of, [self.CONTA], "chave-inventada-9876")
                for card, estado, ficam in (("#openfinance", "Chave ••••1234", ["of-conta", "of-atualizar"]), ("#email", "casa@exemplo.com", ["email-procurar"]), ("#cotacoes", "Chave ••••9876", ["cot-atualizar"])):
                    self.assertIn(estado, self.texto(card), card)
                    self.assertEqual(self.acoes(card), ficam, card)
                    self.assertEqual([x for x in self.textos(card + " .nota") if x == self.DICA], [self.DICA], card)
                    self.assertEqual(self.js("document.querySelectorAll(a + ' [data-of], ' + a + ' [data-mail], ' + a + ' [type=password]').length", card), 0, card)
                    if FOTOS:
                        self.pg.locator(card).screenshot(path=f"{FOTOS}/ge-so-adm-{card[1:]}-{largura}.png")
                self.assertNotIn("cole o código novo aqui", self.texto("#openfinance"))
                self.assertTrue(self.js("document.documentElement.scrollWidth <= innerWidth"))
                bt, cartao = (self.js("(() => { const r = document.querySelector(a).getBoundingClientRect(); return [r.left, r.width]; })()", s) for s in ('#cotacoes [data-a="cot-atualizar"]', "#cotacoes"))
                self.assertAlmostEqual(bt[1], 280 if largura == 1280 else cartao[1] - 2 * (bt[0] - cartao[0]), delta=1.5, msg="sozinho, como os outros botões do cartão")
        self.como(True, of, [self.CONTA], "chave-inventada-9876")
        self.assertEqual(self.acoes("#openfinance"), ["of-trocar", "of-tirar", "of-conta", "of-item", "of-atualizar", "of-apagar"])
        self.assertEqual((self.acoes("#email"), self.acoes("#cotacoes")), (["mail-tirar", "mail-nova", "email-procurar"], ["cot-atualizar", "cot-apagar"]))
        self.assertNotIn(self.DICA, self.texto("#app"))

    def test_sem_nada_ligado(self):
        self.como(False, None, [], "")
        for card, estado in (("#openfinance", "Nenhum banco ligado."), ("#email", "Nenhuma conta de e-mail ligada."), ("#cotacoes", "Nenhuma chave guardada.")):
            self.assertEqual((self.textos(card + " .status"), self.acoes(card)), ([estado], []), card)
            self.assertIn(self.DICA, self.textos(card + " .nota"), card)
            self.assertNotIn("Como configurar", self.texto(card))
            if FOTOS:
                self.pg.locator(card).screenshot(path=f"{FOTOS}/ge-so-adm-vazio-{card[1:]}.png")

    def test_a_recusa_do_servidor_aparece_inteira(self):
        """Sem saber quem é (o site do CorrerIA), os campos aparecem; o servidor recusa, e a tela diz a frase dele."""
        self.como(None, None, [], "")
        self.trocar_api("cotacoesMudar", "async () => { throw Object.assign(new Error('%s'), { codigo: 'so_adm' }); }" % self.DICA)
        self.pg.fill("#brapi-token", "chave-do-beto-1234")
        self.clicar('#cotacoes [data-a="cot-salvar"]')
        self.pg.wait_for_function("t => (document.querySelector('.toast, #toast') || {}).textContent === t", arg=self.DICA)


if __name__ == "__main__":
    unittest.main()
