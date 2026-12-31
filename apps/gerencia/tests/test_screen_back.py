"""A rolagem ao sair de uma tela de Mais: pela barra ou por um atalho, a tela nova começa no alto (ou no quadro do atalho); pelo Voltar, e pelo ‹ Mais,
no lugar em que a pessoa estava."""
import unittest

from tests.screen_base import BANKS, Screen, base

INVESTMENTS = [{"id": f"i{n}", "nome": f"CDB {n}", "tipo": "cdb", "banco": "b-azul", "valor": 1000 * n, "data_valor": "2026-11-02", "indexador": "cdi_pct", "taxa": 100,
                "liquidez": "diaria", "titular": "meu"} for n in range(1, 7)]
ENTRIES = [{"id": f"l{n}", "tipo": "despesa", "descricao": f"Compra {n}", "valor": 10 + n, "data": f"2026-11-{n:02d}", "pago": n < 3, "conta": "k-ana"} for n in range(1, 26)]


class InTheFirstVisit(Screen):
    """A página acabou de abrir: o navegador, sozinho, voltava 120 px acima. Fica numa classe à parte, com a página só dela."""
    HEIGHT = 600

    def test_by_going_back_it_returns_to_the_same_place(self):
        self.open_(base(bancos=BANKS, investimentos=INVESTMENTS, lancamentos=ENTRIES))
        self.pg.mouse.move(200, 300)
        self.pg.mouse.wheel(0, 300)
        self.pg.wait_for_function("scrollY === 300")
        self.js("(T.goTo('mais', null, 'beneficios'), true)")
        self.pg.wait_for_function("history.state && history.state.tela === 'beneficios' && scrollY === 0")
        self.pg.go_back()
        self.pg.wait_for_function("!(history.state && history.state.tela)")
        self.pg.wait_for_timeout(350)
        self.assertEqual(self.js("[Math.round(scrollY), history.scrollRestoration]"), [300, "auto"])


class LeavingAScreen(Screen):
    HEIGHT = 600

    def setUp(self):
        self.open_(base(bancos=BANKS, investimentos=INVESTMENTS, lancamentos=ENTRIES))

    def open_from(self, tab, y=300):
        """Numa aba rolada até y, abre os Benefícios."""
        self.js(f"(T.goTo('{tab}'), window.scrollTo(0, {y}), true)")
        self.assertEqual(self.js("scrollY"), y)
        self.js("(T.goTo('mais', null, 'beneficios'), true)")
        self.pg.wait_for_function("history.state && history.state.tela === 'beneficios' && scrollY === 0")
        return min(y, self.js("document.documentElement.scrollHeight - innerHeight"))

    def left(self):
        self.pg.wait_for_function("!(history.state && history.state.tela)")
        self.pg.wait_for_timeout(350)  # o navegador põe a rolagem de antes um pouco depois do Voltar
        return self.js("[Math.round(scrollY), history.scrollRestoration]")

    def test_by_the_bar_the_new_page_starts_at_the_top(self):
        for tab in ("inicio", "caixa"):
            with self.subTest(tab=tab):
                self.open_from("inicio")
                self.click(f'#nav [data-v="{tab}"]')
                self.assertEqual(self.left(), [0, "auto"])

    def test_by_a_shortcut_it_starts_at_the_card(self):
        self.open_from("inicio")
        self.js("(T.goTo('investimentos', 'inv-carteira'), true)")
        self.assertGreater(self.left()[0], 0)
        self.assertLess(abs(self.js("document.getElementById('inv-carteira').getBoundingClientRect().top")), 90)

    def test_by_going_back_it_returns_to_the_same_place(self):
        kept = self.open_from("inicio")
        self.assertGreater(kept, 50)
        self.pg.go_back()
        self.assertEqual(self.left(), [kept, "auto"])

    def test_by_the_link_to_the_menu_it_returns_to_the_same_place(self):
        kept = self.open_from("mais", 80)
        self.click('#app [data-a="mais-volta"]')
        self.assertEqual(self.left(), [kept, "auto"])


if __name__ == "__main__":
    unittest.main()
