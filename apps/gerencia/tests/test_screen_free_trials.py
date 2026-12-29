"""Na tela: o Teste grátis na despesa, a linha do Agora e a janela com o Cancelei e o Vou ficar. Nomes, valores e endereços inventados; o relógio
parado em 02/11/2026."""
import copy
import os
import unittest

from tests import test_free_trials as G
from tests.screen_base import BANCOS, Tela, base

FOTOS = os.environ.get("GE_FOTOS", "")
SW = '#folhas [data-a="lf-gratis"]'


class Gratis(Tela):
    def tearDown(self):
        self.pg.set_viewport_size({"width": 390, "height": 844})
        super().tearDown()

    def foto(self, nome, sel=None):
        if FOTOS:
            self.pg.wait_for_timeout(350)
            (self.pg.locator(sel) if sel else self.pg).screenshot(path=f"{FOTOS}/ge-gr-{nome}.png")

    def com(self, *fixos, lancs=()):
        self.abrir(base(bancos=BANCOS, recorrencias=copy.deepcopy(list(fixos)), lancamentos=[
            {"id": "l1", "tipo": "despesa", "descricao": "Feira", "valor": 10, "data": "2026-11-01", "categoria": "c-mercado", "pago": True}, *lancs]))

    def linhas(self):
        return [t.replace("\u00a0", " ").split("\n") for t in self.textos('[data-a="gratis"]')]

    def fechou(self):
        self.pg.wait_for_function("() => !window.GERENCIA_TESTE.FOLHA")

    def test_no_agora(self):
        self.com(G.teste(), G.teste("Aurora Som", "2026-11-03", 10, link=""), G.teste("Longe", "2026-11-20"))
        self.assertEqual(self.linhas(), [["O teste grátis acaba amanhã", "Aurora Som", "R$ 10,00"], ["O teste grátis acaba em 3 dias", "Lume Vídeo", "R$ 29,90"]])
        self.assertNotIn("Vence nos próximos", self.texto("#app"), "cada assinatura numa linha só")
        self.js("(document.querySelector('[data-a=\"gratis\"]').scrollIntoView({block: 'center'}), true)")
        self.foto("agora")
        self.clicar('[data-a="gratis"][data-id="r-lume-vídeo"]')
        t = self.texto("#folhas").replace("\u00a0", " ")
        self.assertIn("Lume Vídeo acaba em 3 dias, em 5 de novembro.", t)
        self.assertIn("Depois, custa R$ 29,90 todo mês.", t)
        self.assertEqual(self.js("document.querySelector('#folhas a.btn').href"), "https://lume.exemplo/cancelar")
        self.foto("janela")
        self.clicar('#folhas [data-a="gratis-fico"]')
        self.pg.wait_for_function("() => !window.GERENCIA_TESTE.S.d.recorrencias[0].gratis")
        self.assertEqual([x[1] for x in self.linhas()], ["Aurora Som"])
        self.clicar('[data-a="gratis"]')
        self.assertEqual(self.conta("#folhas a.btn"), 0, "sem o link")
        self.clicar('#folhas [data-a="gratis-cancelei"]')
        self.pg.wait_for_function("() => window.GERENCIA_TESTE.S.d.recorrencias.length === 2")
        self.assertEqual(self.linhas(), [])

    def test_cancelar_depois_de_cobrado(self):
        r = G.teste(dia="2026-10-30")
        self.com(r, lancs=[{"id": "p1", "tipo": "despesa", "descricao": "Lume Vídeo", "valor": 29.9, "data": "2026-10-30", "categoria": "", "pago": True, "recorrencia": r["id"], "competencia": "2026-10"}])
        self.assertEqual(self.linhas()[0][0], "O teste grátis acabou")
        self.clicar('[data-a="gratis"]')
        self.assertIn("Agora custa", self.texto("#folhas"))
        self.clicar('#folhas [data-a="gratis-cancelei"]')
        self.pg.wait_for_function("() => window.GERENCIA_TESTE.S.d.recorrencias[0].fim")
        d = self.dados()
        self.assertEqual((d["recorrencias"][0]["fim"], len(d["lancamentos"])), ("2026-10", 2), "o que foi pago fica")

    def test_na_despesa_nova(self):
        self.com()
        self.js("(T.abrirLancamento(null, {tipo: 'despesa'}), true)")
        self.pg.fill("#lf-desc", "Lume Vídeo")
        self.pg.fill("#lf-valor", "2990")
        self.assertEqual(self.conta(SW), 1)
        self.clicar(SW)
        self.assertEqual(self.js("T.LF ? [T.LF.repete, T.LF.pago] : null") or ["mensal", False], ["mensal", False])
        self.assertIn("O teste acaba em", self.texto("#folhas"))
        self.foto("form", "#folhas [data-opcoes]")
        self.pg.fill("#lf-gratis-link", "nada")
        self.clicar('#folhas [data-a="lf-salvar"]:not([data-mais])')
        self.assertIn("Use o endereço da página", self.texto("#folhas [data-opcoes]"))
        self.pg.fill("#lf-gratis-link", "lume.exemplo/sair")
        for w in (320, 1280):
            self.pg.set_viewport_size({"width": w, "height": 844})
            self.pg.wait_for_function("w => document.documentElement.scrollWidth <= w", arg=w)
            self.foto(f"form-{w}", "#folhas [data-opcoes]")
        self.clicar('#folhas [data-a="lf-salvar"]:not([data-mais])')
        self.fechou()
        r = self.dados()["recorrencias"][0]
        self.assertEqual((r["gratis"], r["inicio"], r["dia"]), ({"link": "https://lume.exemplo/sair"}, "2026-11", 2))
        self.assertEqual(self.linhas()[0][0], "O teste grátis acaba hoje")
        # no fixo: a chave ligada; desligar é ficar com ele
        self.js("(T.abrirLancamento('v:' + a + ':2026-11'), true)", r["id"])
        self.assertEqual(self.js("document.querySelector(a).getAttribute('aria-checked')", SW), "true")
        self.clicar(SW)
        self.clicar('#folhas [data-a="lf-salvar"][data-v="todos"]')
        self.fechou()
        self.assertNotIn("gratis", self.dados()["recorrencias"][0])

    def test_uma_vez_desliga(self):
        self.com()
        self.js("(T.abrirLancamento(null, {tipo: 'despesa'}), true)")
        self.clicar(SW)
        self.clicar('#folhas [data-a="lf-set"][data-k="repete"][data-v="nao"]')
        self.assertEqual(self.js("document.querySelector(a).getAttribute('aria-checked')", SW), "false")
        self.clicar('#folhas [data-a="lf-tipo"][data-v="receita"]')
        self.assertEqual(self.conta(SW), 0, "só na despesa")


if __name__ == "__main__":
    unittest.main()
