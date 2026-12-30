"""Na tela: os Cofrinhos do Caixa › Fluxo, o que entra, o que sai e o que a criança quer comprar; e a conta da tela contra a do piggy_bank.py. Pessoas
e valores inventados; o relógio parado em 02/11/2026."""
import copy
import os
import unittest

from tests.test_piggy_bank import C, DAVI, home, safe_box
from tests.screen_base import BANKS, Screen, base

PHOTOS = os.environ.get("GE_FOTOS", "")
CARD_ITEM = "#cx-cofrinhos"


class PiggyBanks(Screen):
    def tearDown(self):
        self.pg.set_viewport_size({"width": 390, "height": 844})
        super().tearDown()

    def photo(self, name, sel=None):
        if PHOTOS:
            self.pg.wait_for_timeout(350)
            (self.pg.locator(sel) if sel else self.pg).screenshot(path=f"{PHOTOS}/ge-co-{name}.png")

    def flux(self, *cs):
        self.open_(base(bancos=BANKS, cofrinhos=copy.deepcopy(list(cs)), lancamentos=[{"id": "l-1", "tipo": "despesa", "descricao": "Feira", "valor": 30, "data": "2026-10-20", "pago": True,
                                                                                       "categoria": "", "conta": "k-ana", "cartao": False}]), ui={"cxModo": "fluxo"})
        self.go_to("caixa")

    def card(self):
        return self.pg.inner_text(CARD_ITEM).replace("\u00a0", " ")

    def levels_of(self, n):
        self.pg.wait_for_function("n => (window.GERENCIA_TESTE.TOP_SHEET ? 1 + window.GERENCIA_TESTE.STACK.length : 0) === n", arg=n)

    def test_sem_cofrinho_nao_aparece(self):
        self.flux()
        self.assertEqual(self.account(CARD_ITEM), 0)

    def test_sem_nada_no_caixa(self):
        self.open_(base(cofrinhos=[copy.deepcopy(DAVI)]), ui={"cxModo": "fluxo"})
        self.go_to("caixa")
        self.assertIn("R$ 33,20", self.card())

    def test_o_cartao_e_a_janela(self):
        self.flux(DAVI, safe_box("Carla", ("2026-10-12", "Mesada", 200), wants=("Livro", 90)), safe_box("Beto"))
        t = self.card()
        for x in ("Davi", "Faltam R$ 146,80 para Patins", "R$ 33,20", "Já dá para Livro", "Beto", "R$ 0,00"):
            self.assertIn(x, t)
        for w in (320, 390, 1280):
            self.pg.set_viewport_size({"width": w, "height": 844})
            self.pg.wait_for_function("w => document.documentElement.scrollWidth <= w", arg=w)
            self.photo(f"cartao-{w}", CARD_ITEM)
        self.pg.set_viewport_size({"width": 390, "height": 844})
        self.click(CARD_ITEM + ' [data-a="cofre"]')
        t = self.sheet_text().replace("\u00a0", " ")
        for x in ("Cofrinho de Davi", "R$ 33,20", "Faltam R$ 146,80 para Patins", "Figurinhas", "20 de outubro", "− R$ 12,30"):
            self.assertIn(x, t)
        for w in (320, 390, 1280):
            self.pg.set_viewport_size({"width": w, "height": 844})
            self.photo(f"janela-{w}")

    def test_gastou_e_por_dinheiro(self):
        self.flux(DAVI)
        self.click(CARD_ITEM + ' [data-a="cofre"]')
        self.click('#sheets [data-a="cofre-novo"][data-v="menos"]')
        self.levels_of(2)
        self.click('#sheets [data-a="cofre-mov-ok"]')
        self.assertIn("Diga o valor.", self.sheet_text())
        self.type_in("#savings-value", "1320")
        self.type_in("#savings-name", "Sorvete")
        self.click('#sheets [data-a="dc"][data-v="2026-11-01"]')
        self.photo("gastou")
        self.click('#sheets [data-a="cofre-mov-ok"]')
        self.levels_of(1)
        self.assertIn("R$ 20,00", self.sheet_text().replace("\u00a0", " "))
        m = self.data()["cofrinhos"][0]["mov"][-1]
        self.assertEqual((m["data"], m["nome"], m["valor"]), ("2026-11-01", "Sorvete", -13.2))
        self.click('#sheets [data-a="cofre-novo"][data-v="mais"]')
        self.levels_of(2)
        self.type_in("#savings-value", "5000")
        self.click('#sheets [data-a="cofre-mov-ok"]')
        self.levels_of(1)
        self.assertEqual(self.data()["cofrinhos"][0]["mov"][-1]["nome"], "Entrou")
        self.assertIn("R$ 70,00", self.card())
        # corrigir e apagar o que já está lá
        self.click('#sheets [data-a="cofre-mov"]')
        self.levels_of(2)
        self.fill_in("#savings-value", "6000")
        self.click('#sheets [data-a="cofre-mov-ok"]')
        self.levels_of(1)
        self.assertIn("R$ 80,00", self.card())
        self.click('#sheets [data-a="cofre-mov"]')
        self.levels_of(2)
        self.click('#sheets [data-a="cofre-mov-apagar"]')
        self.levels_of(1)
        self.assertIn("R$ 20,00", self.card())

    def test_o_que_quer_comprar(self):
        self.flux(safe_box("Davi", ("2026-10-12", "Mesada", 20)))
        self.click(CARD_ITEM + ' [data-a="cofre"]')
        self.click('#sheets [data-a="cofre-quer"]')
        self.levels_of(2)
        self.click('#sheets [data-a="cofre-quer-ok"]')
        t = self.sheet_text()
        self.assertIn("Diga o que é.", t)
        self.assertIn("Diga quanto custa.", t)
        self.type_in("#savings-name", "Patins")
        self.type_in("#savings-value", "18000")
        self.photo("quer")
        self.click('#sheets [data-a="cofre-quer-ok"]')
        self.levels_of(1)
        self.assertEqual(self.data()["cofrinhos"][0]["quer"], {"nome": "Patins", "valor": 180})
        self.assertIn("Faltam R$ 160,00 para Patins", self.card())
        self.click('#sheets [data-a="cofre-quer"]')
        self.levels_of(2)
        self.click('#sheets [data-a="cofre-quer-tirar"]')
        self.levels_of(1)
        self.assertNotIn("quer", self.data()["cofrinhos"][0])

    def test_apagar(self):
        self.flux(DAVI)
        self.click(CARD_ITEM + ' [data-a="cofre"]')
        self.click('#sheets [data-a="cofre-apagar"]')
        self.assertIn("com tudo o que entrou e saiu", self.sheet_text())
        self.click('#sheets [data-a="confirmar"]')
        self.pg.wait_for_function("() => !document.querySelector('#cx-cofrinhos')")
        self.assertEqual(self.data()["cofrinhos"], [])

    def test_a_conta_da_tela_e_a_do_servidor(self):
        cs = [DAVI, safe_box("Carla", ("2026-10-12", "a", 0.1), ("2026-10-12", "b", 0.2), wants=("Livro", 90)), safe_box("Beto", ("2026-10-12", "c", -5.55))]
        self.flux(*cs)
        self.assertEqual(self.js("T.S.d.cofrinhos.map(c => [T.vaultBalance(c), T.missingVault(c)])"), [[r["saldo"], r.get("falta", 0)] for r in C.summary(home(*cs))])


if __name__ == "__main__":
    unittest.main()
