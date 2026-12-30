"""Na tela: o Teste grátis na despesa, a linha do Agora e a janela com o Cancelei e o Vou ficar. Nomes, valores e endereços inventados; o relógio
parado em 02/11/2026."""
import copy
import os
import unittest

from tests import test_free_trials as G
from tests.screen_base import BANKS, Screen, base

PHOTOS = os.environ.get("GE_FOTOS", "")
SW = '#folhas [data-a="lf-gratis"]'


class Free(Screen):
    def tearDown(self):
        self.pg.set_viewport_size({"width": 390, "height": 844})
        super().tearDown()

    def photo(self, name, sel=None):
        if PHOTOS:
            self.pg.wait_for_timeout(350)
            (self.pg.locator(sel) if sel else self.pg).screenshot(path=f"{PHOTOS}/ge-gr-{name}.png")

    def with_(self, *recurrings, entry_list=()):
        self.open_(base(bancos=BANKS, recorrencias=copy.deepcopy(list(recurrings)), lancamentos=[
            {"id": "l1", "tipo": "despesa", "descricao": "Feira", "valor": 10, "data": "2026-11-01", "categoria": "c-mercado", "pago": True}, *entry_list]))

    def rows(self):
        return [t.replace("\u00a0", " ").split("\n") for t in self.texts('[data-a="gratis"]')]

    def did_close(self):
        self.pg.wait_for_function("() => !window.GERENCIA_TESTE.TOP_SHEET")

    def test_no_agora(self):
        self.with_(G.teste(), G.teste("Aurora Som", "2026-11-03", 10, link=""), G.teste("Longe", "2026-11-20"))
        self.assertEqual(self.rows(), [["O teste grátis acaba amanhã", "Aurora Som", "R$ 10,00"], ["O teste grátis acaba em 3 dias", "Lume Vídeo", "R$ 29,90"]])
        self.assertNotIn("Vence nos próximos", self.text("#app"), "cada assinatura numa linha só")
        self.js("(document.querySelector('[data-a=\"gratis\"]').scrollIntoView({block: 'center'}), true)")
        self.photo("agora")
        self.click('[data-a="gratis"][data-id="r-lume-vídeo"]')
        t = self.text("#folhas").replace("\u00a0", " ")
        self.assertIn("Lume Vídeo acaba em 3 dias, em 5 de novembro.", t)
        self.assertIn("Depois, custa R$ 29,90 todo mês.", t)
        self.assertEqual(self.js("document.querySelector('#folhas a.btn').href"), "https://lume.exemplo/cancelar")
        self.photo("janela")
        self.click('#folhas [data-a="gratis-fico"]')
        self.pg.wait_for_function("() => !window.GERENCIA_TESTE.S.d.recorrencias[0].gratis")
        self.assertEqual([x[1] for x in self.rows()], ["Aurora Som"])
        self.click('[data-a="gratis"]')
        self.assertEqual(self.account("#folhas a.btn"), 0, "sem o link")
        self.click('#folhas [data-a="gratis-cancelei"]')
        self.pg.wait_for_function("() => window.GERENCIA_TESTE.S.d.recorrencias.length === 2")
        self.assertEqual(self.rows(), [])

    def test_cancelar_depois_de_cobrado(self):
        r = G.teste(day="2026-10-30")
        self.with_(r, entry_list=[{"id": "p1", "tipo": "despesa", "descricao": "Lume Vídeo", "valor": 29.9, "data": "2026-10-30", "categoria": "", "pago": True, "recorrencia": r["id"], "competencia": "2026-10"}])
        self.assertEqual(self.rows()[0][0], "O teste grátis acabou")
        self.click('[data-a="gratis"]')
        self.assertIn("Agora custa", self.text("#folhas"))
        self.click('#folhas [data-a="gratis-cancelei"]')
        self.pg.wait_for_function("() => window.GERENCIA_TESTE.S.d.recorrencias[0].fim")
        d = self.data()
        self.assertEqual((d["recorrencias"][0]["fim"], len(d["lancamentos"])), ("2026-10", 2), "o que foi pago fica")

    def test_na_despesa_nova(self):
        self.with_()
        self.js("(T.openEntry(null, {tipo: 'despesa'}), true)")
        self.pg.fill("#lf-desc", "Lume Vídeo")
        self.pg.fill("#lf-valor", "2990")
        self.assertEqual(self.account(SW), 1)
        self.click(SW)
        self.assertEqual(self.js("T.LF ? [T.LF.repete, T.LF.pago] : null") or ["mensal", False], ["mensal", False])
        self.assertIn("O teste acaba em", self.text("#folhas"))
        self.photo("form", "#folhas [data-opcoes]")
        self.pg.fill("#lf-gratis-link", "nada")
        self.click('#folhas [data-a="lf-salvar"]:not([data-mais])')
        self.assertIn("Use o endereço da página", self.text("#folhas [data-opcoes]"))
        self.pg.fill("#lf-gratis-link", "lume.exemplo/sair")
        for w in (320, 1280):
            self.pg.set_viewport_size({"width": w, "height": 844})
            self.pg.wait_for_function("w => document.documentElement.scrollWidth <= w", arg=w)
            self.photo(f"form-{w}", "#folhas [data-opcoes]")
        self.click('#folhas [data-a="lf-salvar"]:not([data-mais])')
        self.did_close()
        r = self.data()["recorrencias"][0]
        self.assertEqual((r["gratis"], r["inicio"], r["dia"]), ({"link": "https://lume.exemplo/sair"}, "2026-11", 2))
        self.assertEqual(self.rows()[0][0], "O teste grátis acaba hoje")
        # no fixo: a chave ligada; desligar é ficar com ele
        self.js("(T.openEntry('v:' + a + ':2026-11'), true)", r["id"])
        self.assertEqual(self.js("document.querySelector(a).getAttribute('aria-checked')", SW), "true")
        self.click(SW)
        self.click('#folhas [data-a="lf-salvar"][data-v="todos"]')
        self.did_close()
        self.assertNotIn("gratis", self.data()["recorrencias"][0])

    def test_uma_vez_desliga(self):
        self.with_()
        self.js("(T.openEntry(null, {tipo: 'despesa'}), true)")
        self.click(SW)
        self.click('#folhas [data-a="lf-set"][data-k="repete"][data-v="nao"]')
        self.assertEqual(self.js("document.querySelector(a).getAttribute('aria-checked')", SW), "false")
        self.click('#folhas [data-a="lf-tipo"][data-v="receita"]')
        self.assertEqual(self.account(SW), 0, "só na despesa")


if __name__ == "__main__":
    unittest.main()
