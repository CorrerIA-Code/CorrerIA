"""Na tela: os Cofrinhos do Caixa › Fluxo, o que entra, o que sai e o que a criança quer comprar; e a conta da tela contra a do piggy_bank.py. Pessoas
e valores inventados; o relógio parado em 02/11/2026."""
import copy
import os
import unittest

from tests.test_piggy_bank import C, DAVI, casa, cofre
from tests.screen_base import BANCOS, Tela, base

FOTOS = os.environ.get("GE_FOTOS", "")
CARTAO = "#cx-cofrinhos"


class Cofrinhos(Tela):
    def tearDown(self):
        self.pg.set_viewport_size({"width": 390, "height": 844})
        super().tearDown()

    def foto(self, nome, sel=None):
        if FOTOS:
            self.pg.wait_for_timeout(350)
            (self.pg.locator(sel) if sel else self.pg).screenshot(path=f"{FOTOS}/ge-co-{nome}.png")

    def fluxo(self, *cs):
        self.abrir(base(bancos=BANCOS, cofrinhos=copy.deepcopy(list(cs)), lancamentos=[{"id": "l-1", "tipo": "despesa", "descricao": "Feira", "valor": 30, "data": "2026-10-20", "pago": True,
                                                                                       "categoria": "", "conta": "k-ana", "cartao": False}]), ui={"cxModo": "fluxo"})
        self.ir("caixa")

    def cartao(self):
        return self.pg.inner_text(CARTAO).replace("\u00a0", " ")

    def niveis_de(self, n):
        self.pg.wait_for_function("n => (window.GERENCIA_TESTE.FOLHA ? 1 + window.GERENCIA_TESTE.PILHA.length : 0) === n", arg=n)

    def test_sem_cofrinho_nao_aparece(self):
        self.fluxo()
        self.assertEqual(self.conta(CARTAO), 0)

    def test_sem_nada_no_caixa(self):
        self.abrir(base(cofrinhos=[copy.deepcopy(DAVI)]), ui={"cxModo": "fluxo"})
        self.ir("caixa")
        self.assertIn("R$ 33,20", self.cartao())

    def test_o_cartao_e_a_janela(self):
        self.fluxo(DAVI, cofre("Carla", ("2026-10-12", "Mesada", 200), quer=("Livro", 90)), cofre("Beto"))
        t = self.cartao()
        for x in ("Davi", "Faltam R$ 146,80 para Patins", "R$ 33,20", "Já dá para Livro", "Beto", "R$ 0,00"):
            self.assertIn(x, t)
        for w in (320, 390, 1280):
            self.pg.set_viewport_size({"width": w, "height": 844})
            self.pg.wait_for_function("w => document.documentElement.scrollWidth <= w", arg=w)
            self.foto(f"cartao-{w}", CARTAO)
        self.pg.set_viewport_size({"width": 390, "height": 844})
        self.clicar(CARTAO + ' [data-a="cofre"]')
        t = self.folha_texto().replace("\u00a0", " ")
        for x in ("Cofrinho de Davi", "R$ 33,20", "Faltam R$ 146,80 para Patins", "Figurinhas", "20 de outubro", "− R$ 12,30"):
            self.assertIn(x, t)
        for w in (320, 390, 1280):
            self.pg.set_viewport_size({"width": w, "height": 844})
            self.foto(f"janela-{w}")

    def test_gastou_e_por_dinheiro(self):
        self.fluxo(DAVI)
        self.clicar(CARTAO + ' [data-a="cofre"]')
        self.clicar('#folhas [data-a="cofre-novo"][data-v="menos"]')
        self.niveis_de(2)
        self.clicar('#folhas [data-a="cofre-mov-ok"]')
        self.assertIn("Diga o valor.", self.folha_texto())
        self.digitar("#cof-valor", "1320")
        self.digitar("#cof-nome", "Sorvete")
        self.clicar('#folhas [data-a="dc"][data-v="2026-11-01"]')
        self.foto("gastou")
        self.clicar('#folhas [data-a="cofre-mov-ok"]')
        self.niveis_de(1)
        self.assertIn("R$ 20,00", self.folha_texto().replace("\u00a0", " "))
        m = self.dados()["cofrinhos"][0]["mov"][-1]
        self.assertEqual((m["data"], m["nome"], m["valor"]), ("2026-11-01", "Sorvete", -13.2))
        self.clicar('#folhas [data-a="cofre-novo"][data-v="mais"]')
        self.niveis_de(2)
        self.digitar("#cof-valor", "5000")
        self.clicar('#folhas [data-a="cofre-mov-ok"]')
        self.niveis_de(1)
        self.assertEqual(self.dados()["cofrinhos"][0]["mov"][-1]["nome"], "Entrou")
        self.assertIn("R$ 70,00", self.cartao())
        # corrigir e apagar o que já está lá
        self.clicar('#folhas [data-a="cofre-mov"]')
        self.niveis_de(2)
        self.preencher("#cof-valor", "6000")
        self.clicar('#folhas [data-a="cofre-mov-ok"]')
        self.niveis_de(1)
        self.assertIn("R$ 80,00", self.cartao())
        self.clicar('#folhas [data-a="cofre-mov"]')
        self.niveis_de(2)
        self.clicar('#folhas [data-a="cofre-mov-apagar"]')
        self.niveis_de(1)
        self.assertIn("R$ 20,00", self.cartao())

    def test_o_que_quer_comprar(self):
        self.fluxo(cofre("Davi", ("2026-10-12", "Mesada", 20)))
        self.clicar(CARTAO + ' [data-a="cofre"]')
        self.clicar('#folhas [data-a="cofre-quer"]')
        self.niveis_de(2)
        self.clicar('#folhas [data-a="cofre-quer-ok"]')
        t = self.folha_texto()
        self.assertIn("Diga o que é.", t)
        self.assertIn("Diga quanto custa.", t)
        self.digitar("#cof-nome", "Patins")
        self.digitar("#cof-valor", "18000")
        self.foto("quer")
        self.clicar('#folhas [data-a="cofre-quer-ok"]')
        self.niveis_de(1)
        self.assertEqual(self.dados()["cofrinhos"][0]["quer"], {"nome": "Patins", "valor": 180})
        self.assertIn("Faltam R$ 160,00 para Patins", self.cartao())
        self.clicar('#folhas [data-a="cofre-quer"]')
        self.niveis_de(2)
        self.clicar('#folhas [data-a="cofre-quer-tirar"]')
        self.niveis_de(1)
        self.assertNotIn("quer", self.dados()["cofrinhos"][0])

    def test_apagar(self):
        self.fluxo(DAVI)
        self.clicar(CARTAO + ' [data-a="cofre"]')
        self.clicar('#folhas [data-a="cofre-apagar"]')
        self.assertIn("com tudo o que entrou e saiu", self.folha_texto())
        self.clicar('#folhas [data-a="confirmar"]')
        self.pg.wait_for_function("() => !document.querySelector('#cx-cofrinhos')")
        self.assertEqual(self.dados()["cofrinhos"], [])

    def test_a_conta_da_tela_e_a_do_servidor(self):
        cs = [DAVI, cofre("Carla", ("2026-10-12", "a", 0.1), ("2026-10-12", "b", 0.2), quer=("Livro", 90)), cofre("Beto", ("2026-10-12", "c", -5.55))]
        self.fluxo(*cs)
        self.assertEqual(self.js("T.S.d.cofrinhos.map(c => [T.saldoCofre(c), T.faltaCofre(c)])"), [[r["saldo"], r.get("falta", 0)] for r in C.resumo(casa(*cs))])


if __name__ == "__main__":
    unittest.main()
