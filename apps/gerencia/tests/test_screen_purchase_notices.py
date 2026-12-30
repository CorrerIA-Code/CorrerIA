"""Na tela: as compras do cartão pelo aviso do banco no Agora, a conferência e o cartão das Integrações. Celulares, lojas e valores inventados."""
import os
import unittest

from tests.screen_base import Screen
from tests.test_screen_email import INTEG, EmailScreen as _TelaEmail, email, entry

PHOTOS = os.environ.get("GE_FOTOS", "")
CELS = [{"ent": "sensor.a", "nome": "Celular da Ana", "agora": "Compra de R$ 25,90 APROVADA em PADARIA LUME", "pessoa": "Ana", "sugestao": True},
        {"ent": "sensor.b", "nome": "Celular do Beto", "agora": "", "pessoa": "", "sugestao": True}, {"ent": "sensor.c", "nome": "Impressora", "agora": "Pronta", "pessoa": "", "sugestao": False}]


UNREAD = [{"id": "a1", "app": "com.bancolua.app", "banco": "Banco Lua", "pessoa": "Ana", "quando": "2026-11-02T09:20:00", "loja": "Padaria Lume", "valor": 32.4, "total": 32.4, "vezes": 0, "cartao": True,
           "texto": "Cartão usado · Passou R$ 32,40 no cartão final ••••: PADARIA LUME"},
          {"id": "a2", "app": "com.bancosol.app", "banco": "Banco Sol", "pessoa": "", "quando": "2026-11-01T18:05:00", "loja": "", "valor": 40, "total": 120, "vezes": 3, "cartao": False,
           "texto": "Movimentação · Saída de R$ 120,00 em 3x na conta ••••"}]


def purchases(*rows):
    return email(9, "conferir", "Compras do cartão", subject="", origem="celular", endereco="", arquivo="",
                 resultado={"lancamentos": list(rows) or [dict(entry("Padaria Lume", 25.9, ""), banco="Banco Lua", situacao="feito", pessoa="Ana"),
                                                            dict(entry("Farmácia Aurora", 40, ""), banco="Banco Lua", situacao="feito", pessoa="Ana")], "investimentos": []})


class Shopping(_TelaEmail):
    def tearDown(self):
        self.pg.set_viewport_size({"width": 390, "height": 844})
        super().tearDown()

    def photo(self, name, sel=None):
        if PHOTOS:
            (self.pg.locator(sel) if sel else self.pg).screenshot(path=f"{PHOTOS}/ge-compras-{name}.png")

    def with_(self, items=(), ui=None, cels=CELS, **aj):
        self.js("(T.api._sensors = a, true)", cels)
        self.open_with(items, ui=ui, **dict({"email": False, "ia": False, "compras": True, "compras_sensores": {"sensor.a": ""}}, **aj))

    def com_avisos(self, notices=UNREAD, aprendidos=(), **more):
        self.js("(T.api._unread = a[0], T.api._learned = a[1], T.api.__respostas = [], T.api.__banco = T.api.__banco || T.api.bankNotice,"
                " T.api.bankNotice = function (c) { T.api.__respostas.push(c); return T.api.__banco.call(this, c); }, true)", [list(notices), list(aprendidos)])
        self.addCleanup(lambda: self.js("(T.api._unread = [], T.api._learned = [], T.api.bankNotice = T.api.__banco, true)"))
        self.with_([], **more)
        self.js("(T.S.d.bancos.push({id: 'bl', nome: 'Banco Lua', cor: '#3366cc', contas: [{id: 'l1', pessoa: 'Beto', cartao: true}, {id: 'l2', pessoa: 'Ana', cartao: true}]}), T.limparMemo && T.limparMemo(), true)")

    def responses(self):
        return self.js("T.api.__respostas")

    def row(self):
        return self.js("(b => b && [b.querySelector('.op-t b').textContent, b.querySelector('.op-t span').textContent])(document.querySelector('[data-a=\"bank-notices\"]'))")

    def fits(self, name, sel):
        for w in (390, 320, 1280):
            self.pg.set_viewport_size({"width": w, "height": 844})
            self.assertTrue(self.js("document.documentElement.scrollWidth <= innerWidth"), w)
            self.assertEqual(self.js("[...document.querySelectorAll(a + ' .btn, ' + a + ' b, ' + a + ' span')].filter(e => e.scrollWidth > e.clientWidth + 1 && getComputedStyle(e).display !== 'inline').map(e => e.textContent)", sel), [], w)
            self.photo(f"{name}-{w}", sel)
        self.pg.set_viewport_size({"width": 390, "height": 844})

    def test_o_aviso_que_nao_entendeu_vira_lancamento(self):
        self.com_avisos()
        self.assertEqual(self.row(), ["2 avisos do banco que não entendi", "Diga se é compra"])
        self.assertEqual(self.js("T.numberNow()"), 2, "o número em vermelho conta os dois")
        self.photo("avisos-agora")
        self.click('[data-a="bank-notices"]')
        self.assertEqual((self.sheet(), self.texts("#sheets .dialog-footer .btn")), ("Avisos do banco", ["Dispensar todos"]))
        self.assertEqual(self.js("[...document.querySelectorAll('#sheets .refund')].map(r => [r.querySelector('b').textContent, ...[...r.querySelectorAll('.op-t span')].map(s => s.textContent), r.querySelector('.op-n').textContent])"),
                         [["Banco Lua", "hoje 09:20 · Ana", UNREAD[0]["texto"], "R$ 32,40"], ["Banco Sol", "ontem 18:05", UNREAD[1]["texto"], "R$ 120,00"]])
        self.assertEqual(self.texts("#sheets .refund:first-child .btn"), ["Não é", "É uma compra"])
        self.fits("avisos-lista", "#sheets .page-sheet")
        self.click('#sheets [data-a="bank-notice-yes"][data-id="a1"]')
        self.assertEqual((self.sheet(), self.js("(f => [f.descricao, f.valor, f.data, f.conta, f.cartao])(T.LF)")), ("Nova despesa", ["Padaria Lume", 32.4, "2026-11-02", "l2", True]), "a conta de quem é o celular")
        self.go_back()
        self.assertEqual((self.sheet(), self.responses()), ("Avisos do banco", []), "desistiu: o aviso continua esperando")
        self.click('#sheets [data-a="bank-notice-yes"][data-id="a1"]')
        self.click('#sheets [data-a="lf-salvar"]:not([data-mais])')
        self.pg.wait_for_function("() => window.GERENCIA_TESTE.api._unread.length === 1")
        self.wait()
        self.assertEqual(self.responses(), [{"id": "a1", "resposta": "compra", "loja": "Padaria Lume", "cartao": True}])
        l = self.data()["lancamentos"][-1]
        self.assertEqual((l["descricao"], l["valor"], l["conta"], l["cartao"], l["pago"]), ("Padaria Lume", 32.4, "l2", True, False))
        self.assertNotIn("bankNotice", l)
        self.assertEqual((self.sheet(), self.js("document.querySelectorAll('#sheets .refund').length")), ("Avisos do banco", 1), "volta para o que falta")

    def test_a_compra_parcelada_e_o_adicionar_e_lancar_outro(self):
        self.com_avisos(UNREAD[1:])
        self.assertEqual(self.row()[0], "1 aviso do banco que não entendi")
        self.click('[data-a="bank-notices"]')
        self.click('#sheets [data-a="bank-notice-yes"]')
        self.assertEqual(self.js("(f => [f.valor, f.repete, f.vezes, f.conta])(T.LF)"), [120, "parcelado", 3, ""], "um banco que não está aqui: sem conta")
        self.fill_in("#lf-desc", "Curso")
        self.click('#sheets [data-a="lf-salvar"][data-mais]')
        self.pg.wait_for_function("() => window.GERENCIA_TESTE.api.__respostas.length === 1")
        self.wait()
        self.assertEqual((self.sheet(), self.js("T.LF.bankNotice"), self.responses()[0]["loja"]), ("Nova despesa", "", "Curso"), "o próximo já não responde pelo aviso")
        self.assertEqual([x["valor"] for x in self.data()["lancamentos"][-3:]], [40, 40, 40])
        self.go_back()
        self.assertIn("Nenhum aviso espera", self.text("#sheets"))

    def test_nao_e_e_dispensar(self):
        self.com_avisos()
        self.click('[data-a="bank-notices"]')
        self.click('#sheets [data-a="bank-notice-no"][data-id="a2"]')
        self.pg.wait_for_function("() => document.querySelectorAll('#sheets .refund').length === 1")
        self.assertEqual(self.responses(), [{"id": "a2", "resposta": "nao"}])
        self.click('#sheets [data-a="bank-notices-dismiss"]')
        self.pg.wait_for_function("() => !document.querySelector('[data-a=\"bank-notices\"]')")
        self.assertEqual((self.responses()[1], self.js("!!T.TOP_SHEET")), ({"dispensar": "todos"}, False), "sem nenhum, a janela fecha")

    def test_com_os_valores_escondidos_a_frase_tambem_esconde(self):
        self.com_avisos()
        self.js("(T.S.oculto = true, T.render(), true)")
        self.addCleanup(lambda: self.js("(T.S.oculto = false, true)"))
        self.click('[data-a="bank-notices"]')
        self.assertNotRegex(self.text("#sheets"), r"32,40|120,00")

    def test_sem_a_chave_nada_aparece(self):
        self.com_avisos(compras=False)
        self.assertIsNone(self.row())
        self.assertEqual(self.js("T.numberNow()"), 0)

    def test_o_que_aprendeu_no_cartao(self):
        self.com_avisos([], [{"id": "f1", "banco": "Banco Lua", "forma": "cartao usado passou R$ no cartao final …", "compra": True}, {"id": "f2", "banco": "", "forma": "saida de R$ na conta …", "compra": False}], ui=INTEG)
        self.click('#compras [data-v="compras-aprendidas"]')
        self.assertEqual(self.js("[...document.querySelectorAll('#compras .emails .email-l span')].map(l => [...l.children].map(x => x.textContent.trim()))"),
                         [["Banco Lua", "É compra: vai para Conferir lançamentos", "cartao usado passou R$ no cartao final …"], ["Aviso do celular", "Não é compra: não aparece", "saida de R$ na conta …"]])
        self.fits("aprendidos", "#compras")
        self.click('#compras [data-a="bank-notice-forget"][data-id="f1"]')
        self.pg.wait_for_function("() => document.querySelectorAll('#compras .emails .email-l').length === 1")
        self.assertEqual(self.responses(), [{"esquecer": "f1"}])

    def test_no_agora_e_a_conferencia(self):
        self.with_([purchases(), email(1, "conferir")])
        self.assertEqual(self.notices(), [["Compras do cartão", "Para conferir · 2 lançamentos", "R$ 66"]], "sem a IA; a fatura do e-mail não")
        self.photo("agora")
        self.js("(T.api.__acoes = [], T.api.__feito = T.api.emailAction, T.api.emailAction = function (...x) { T.api.__acoes.push(x); return T.api.__feito.apply(this, x); }, true)")
        self.addCleanup(lambda: self.js("(T.api.emailAction = T.api.__feito, true)"))
        self.click('[data-a="email-abrir"]')
        self.assertEqual((self.sheet(), self.texts("#sheets .dialog-footer .btn")), ("Conferir lançamentos", ["Ignorar", "Adicionar 2 · −R$ 66"]))
        self.photo("conferir")
        before = len(self.data()["lancamentos"])
        self.click('#sheets [data-a="ia-salvar"]')
        self.pg.wait_for_function("() => window.GERENCIA_TESTE.api.__acoes.length")
        self.assertEqual(self.js("T.api.__acoes"), [["feito", "e00000000009", 2]], "com quantas a pessoa viu")
        new_ones = self.data()["lancamentos"][before:]
        self.assertEqual([(x["descricao"], x["valor"]) for x in new_ones], [("Padaria Lume", 25.9), ("Farmácia Aurora", 40)])
        self.assertEqual(self.states()[0], "feito")
        self.assertIn("do cartão", self.js("document.querySelector('.toast, #toast').textContent"))

    def test_ignorar(self):
        self.with_([purchases()])
        self.click('[data-a="email-abrir"]')
        self.click('#sheets [data-a="email-ignorar"]')
        self.wait()
        self.assertEqual((self.states(), self.notices()), (["ignorado"], []))
        self.with_([purchases()], compras=False)
        self.assertEqual(self.notices(), [], "desligado, nada aparece")

    def test_a_conta_de_quem_e_o_celular(self):
        self.with_([])
        r = self.js("(T.S.d.bancos.push({id: 'bz', nome: 'Banco Zeta', cor: '#3366cc', contas: [{id: 'z1', pessoa: 'Beto', cartao: true}, {id: 'z2', pessoa: 'Ana', cartao: true}]}), T.limparMemo && T.limparMemo(),"
                    " [['Ana Maria', true], ['', true], ['Davi', true]].map(([p, c]) => T.accountOfBank({id: 'bz'}, c, p).id))")
        self.assertEqual(r, ["z2", "z1", "z1"])

    def test_o_cartao_das_integracoes(self):
        self.with_([], ui=INTEG, compras=False, compras_sensores={})
        self.assertEqual((self.text("#compras h2"), self.js("document.querySelectorAll('#compras .line-sw').length")), ("Compras do cartão", 1))
        self.click('#compras [data-k="compras"]')
        self.wait()
        self.assertTrue(self.data()["ajustes"]["compras"])
        self.assertEqual(self.js("[...document.querySelectorAll('#compras .sub-op .line-sw b')].map(b => b.textContent)"), ["Celular da Ana", "Celular do Beto"])
        self.assertFalse(self.js("!!document.querySelector('#compras .instructions')"), "os passos ficam fechados")
        self.assertIn("Sugestão · Ana · Compra de R$ 25,90 APROVADA em PADARIA LUME", self.text("#compras").replace("\xa0", " "))
        self.click('#compras [data-k="sensor.b"]')
        self.pg.wait_for_function("() => document.querySelector('#compras [data-k=\"sensor.b\"]').getAttribute('aria-checked') === 'true'")
        self.assertEqual(self.data()["ajustes"]["compras_sensores"], {"sensor.b": ""}, "só o que a pessoa ligou")
        self.pg.select_option('[data-notice-owner="sensor.b"]', "Beto")
        self.wait()
        self.assertEqual(self.data()["ajustes"]["compras_sensores"], {"sensor.b": "Beto"}, "o celular não diz de quem é: a pessoa diz")
        self.pg.select_option("#purchase-other", "sensor.c")
        self.pg.wait_for_function("() => document.querySelector('#compras [data-k=\"sensor.c\"]')")
        self.assertEqual(self.data()["ajustes"]["compras_sensores"], {"sensor.b": "Beto", "sensor.c": ""})
        self.click('#compras [data-k="sensor.c"]')
        self.wait()
        self.assertEqual(self.data()["ajustes"]["compras_sensores"], {"sensor.b": "Beto"})
        self.js("(T.S.emails.compras.sensores = [{ent: 'sensor.z', nome: 'sensor.z', agora: '', pessoa: '', dono: '', on: true, sumiu: true}], T.render(), true)")
        self.assertIn("O sensor não existe mais. Desligue e escolha outro.", self.text("#compras"))
        self.click('#compras [data-a="recolher"]')
        self.assertEqual(self.js("document.querySelectorAll('#compras .instructions li').length"), 4)
        for w in (390, 320, 1280):
            self.pg.set_viewport_size({"width": w, "height": 844})
            self.assertTrue(self.js("document.documentElement.scrollWidth <= innerWidth"), w)
            self.photo(f"cartao-{w}", "#compras")
        self.with_([], ui=INTEG, cels=[])
        self.assertIn("Como configurar", self.text("#compras"))
        self.assertIn("app do Home Assistant", self.text("#compras"))
        self.photo("passos", "#compras")

    def test_no_site_quem_conta_e_o_aplicativo_dele(self):
        self.js("(window.parent = { correriaSite: { base: 'site', apps: [], pessoa: 'Ana', conta: '#' } }, true)")
        self.addCleanup(lambda: self.js("(window.parent = window, true)"))
        self.with_([], ui=INTEG, cels=[])
        self.assertEqual(self.js("[...document.querySelectorAll('#compras .instructions li b')].map(b => b.textContent)"),
                         ["A sua conta › Este celular › Escolher o que os módulos usam", "Compras do cartão", "Escolher os bancos"])
        self.assertNotIn("Home Assistant", self.text("#compras"))
        for w in (390, 320):
            self.pg.set_viewport_size({"width": w, "height": 844})
            self.assertTrue(self.js("document.documentElement.scrollWidth <= innerWidth"), w)
        self.js("(T.S.emails.compras = { sensores: null }, T.render(), true)")
        self.assertIn("Não consegui ver os sensores da casa.", self.text("#compras"))


del Screen, _TelaEmail

if __name__ == "__main__":
    unittest.main()
