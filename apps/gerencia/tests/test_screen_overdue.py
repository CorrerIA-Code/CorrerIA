"""As contas atrasadas na tela: aparecem até pagar ou apagar, por mais velhas que sejam, e várias se resolvem de uma vez.

O relógio está parado em 02/11/2026 (tests/screen_base.py). Dados sempre inventados."""
import unittest

from tests.screen_base import BANKS, base
from tests.test_screen_cash import Box, rec, recurring, tearDownModule, wake_alarm  # noqa: F401  # fecha o navegador no fim


class TestOld(Box):
    def notices(self):
        return self.texts('#app .op[data-a="cx-ir"]')

    def test_a_de_tres_anos_atras_aparece_ate_pagar(self):
        self.open_(base(bancos=BANKS, lancamentos=[wake_alarm("a", "IPTU", 900, "2023-02-10")]), ui={"descAberto": None})
        self.assertIn("Uma conta atrasada\nIPTU", self.notices()[0])
        self.click('#app .op[data-a="cx-ir"]')
        self.assertEqual(self.ids(), ["a"])
        self.assertEqual(self.account('[data-a="late-open"]'), 0, "uma só: o Paguei da linha resolve")
        self.js("T.persist(d => { d.lancamentos[0].pago = true; }, 'Pago')")
        self.wait()
        self.assertEqual(self.ids(), [])

    def test_sem_parede_de_avisos(self):
        """Quem nunca marcou nada: 34 meses de 8 contas são uma linha no Agora, e a lista mostra as mais novas, com o Ver mais."""
        self.open_(base(bancos=BANKS, recorrencias=[recurring(f"r{k}", f"Conta {k}", 100, 10 + k, "2024-01") for k in range(8)]), ui={"descAberto": None})
        self.assertEqual(self.notices(), ["8 contas atrasadas\nConta 0, Conta 1, Conta 2, Conta 3, Conta 4, Conta 5 e mais 2\nR$ 27.200"])
        self.click('#app .op[data-a="cx-ir"]')
        self.assertEqual(self.text('[data-a="late-more"]'), "Ver mais 242 atrasadas")
        late = lambda: [i for i in self.ids() if i < "v:r9" and i.rsplit(":", 1)[1] < "2026-11"]  # noqa: E731
        self.assertEqual(len(late()), 30)
        self.assertIn("v:r7:2026-10", late(), "as mais novas ficam")
        self.fill_in("#cash-q", "Conta 3")
        self.assertEqual(len(late()), 34, "o Procurar acha todas")
        self.fill_in("#cash-q", "")
        self.click('[data-a="late-more"]')
        self.assertEqual(len(late()), 272)


class TestResolveMany(Box):
    def setUp(self):
        self.box(ui={"cxFiltro": "pendentes"}, recorrencias=[recurring("r-alu", "Aluguel", 1000, 10, "2026-01"), recurring("r-gas", "Gás", 100, 20, "2026-08")],
                 lancamentos=[rec("s", "Acerto", 5000, "2026-10-31", True, ajuste=True), wake_alarm("i", "IPTU", 900, "2025-02-10"),
                              wake_alarm("c1", "Livro", 60, "2026-09-20", conta="k-ana", cartao=True), wake_alarm("c2", "Tênis", 40, "2026-09-25", conta="k-ana", cartao=True)])
        self.click('[data-a="late-open"]')

    def rows(self):
        return [t.replace("\n", " · ") for t in self.texts('.page-sheet [data-a="late-mark"]')]

    def mark(self, name):
        self.click(f'.page-sheet [data-a="late-mark"][data-v="{name}"]')

    def test_uma_linha_por_nome(self):
        self.assertEqual(self.sheet(), "Contas atrasadas")
        self.assertEqual(self.rows(), ["IPTU · desde 10/02/2025 · R$ 900,00", "Aluguel · 10 vezes · desde 10/01 · R$ 10.000,00", "Gás · 3 vezes · desde 20/08 · R$ 300,00",
                                       "Fatura Banco Azul · Ana · desde 12/10 · R$ 100,00"])
        self.assertTrue(self.js("document.querySelector('.page-sheet [data-a=\"late-paid\"]').disabled"), "nada marcado")

    def test_ja_paguei_varias_com_o_saldo_certo(self):
        for name in ("Aluguel", "Fatura Banco Azul · Ana"):
            self.mark(name)
        self.click('.page-sheet [data-k="late-keep"]')
        self.click('.page-sheet [data-a="late-paid"]')
        self.wait()
        d = self.data()
        self.assertEqual(sorted(l["competencia"] for l in d["lancamentos"] if l.get("recorrencia") == "r-alu" and l["pago"]), [f"2026-{m:02d}" for m in range(1, 11)])
        self.assertTrue(self.entry("c1")["pago"] and self.entry("c2")["pago"])
        self.assertEqual(self.js("T.cashBalance()"), 5000, "o saldo já estava certo")
        self.assertEqual(len(self.rows()), 2, "a janela fica para as que faltam")
        self.click('.page-sheet [data-k="late-keep"]')
        self.click('.page-sheet [data-a="late-all"]')
        self.click('.page-sheet [data-a="late-paid"]')
        self.wait()
        self.assertIsNone(self.js("T.TOP_SHEET || null"), "tudo resolvido: fecha")
        self.assertEqual(self.js("T.cashBalance()"), 3800, "sem a chave, o que se pagou sai do saldo")

    def test_apagar_as_que_nao_existem_mais(self):
        self.mark("Aluguel")
        self.mark("IPTU")
        self.click('.page-sheet [data-a="late-delete"]')
        self.click('[data-a="confirmar"]')
        self.wait()
        d = self.data()
        self.assertNotIn("i", [l["id"] for l in d["lancamentos"]])
        self.assertEqual(len([l for l in d["lancamentos"] if l.get("recorrencia") == "r-alu" and l.get("pulado")]), 10)
        self.assertEqual([r["id"] for r in d["recorrencias"]], ["r-alu", "r-gas"], "o fixo continua nos próximos meses")
        self.assertEqual(self.js("T.cashBalance()"), 5000)
        self.assertEqual([r.split(" · ")[0] for r in self.rows()], ["Gás", "Fatura Banco Azul"])


class TestBigHouse(Box):
    def test_vinte_anos_sem_marcar_nada(self):
        self.open_(base(bancos=BANKS, recorrencias=[recurring(f"r{k}", f"Conta {k}", 100, 1 + k % 28, "2007-01") for k in range(30)],
                        lancamentos=[wake_alarm(f"l{k}", f"Compra {k % 300}", 10, f"{2007 + k % 20}-{1 + k % 12:02d}-{1 + k % 28:02d}", k % 10 != 0) for k in range(20000)]), ui={"descAberto": None})
        took = self.js("(() => { T.S.d = Object.assign({}, T.S.d); T.S.ui.tab = 'caixa'; T.S.ui.cxFiltro = 'pendentes'; const t = performance.now(); T.render(); return performance.now() - t; })()")
        now = self.js("(() => { T.S.d = Object.assign({}, T.S.d); T.S.ui.tab = 'agora'; const t = performance.now(); T.render(); return performance.now() - t; })()")
        print(f"\ncasa de 20 anos: Caixa em {took:.0f} ms, Agora em {now:.0f} ms")
        self.assertLess(max(took, now), 6000, "folga para uma máquina lenta")


if __name__ == "__main__":
    unittest.main()
