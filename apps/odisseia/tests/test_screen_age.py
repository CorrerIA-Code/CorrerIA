"""OdisseIA 0.89.0, no navegador: a etiqueta da idade indicada nas capas e na ficha, o Até do Filtros das Mídias e o de O que ver hoje. A casa é
inventada (Ana e Beto)."""
import unittest

from tests import test_screen as T, test_screen_ticket as I, test_screen_more as M


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class Age(unittest.TestCase):
    setUpClass = classmethod(T.TestScreen.setUpClass.__func__)
    tearDownClass = classmethod(T.TestScreen.tearDownClass.__func__)
    setUp = I.Ticket.setUp
    home = I.Ticket.home
    open_ = M.More.open_
    default_value = T.TestScreen.default_value

    def item_list(self, **settings):
        self.home(I.movie(1, "Rio Lua", idade="L", duracao=95), I.movie(2, "Vale Cinza", idade="12"), I.movie(3, "Farol Azul", idade="18"), I.movie(4, "Rua Sem Nome", idade=""), I.movie(5, "De antes"),
                  I.series(1, "Mar Alto", idade="14"), I.game(1, "Ilha Azul"), **settings)

    BADGES = "() => Object.fromEntries([...document.querySelectorAll('#resultado .line-heading, #resultado .poster')].map(l => [l.querySelector('.t-g b, .poster-name').textContent, (l.querySelector('.age') || {}).textContent || '']))"
    NAMES = "() => [...document.querySelectorAll('#resultado .t-g b, #resultado .poster-name')].map(x => x.textContent).sort()"

    def media_list(self, pg):
        pg.click("[data-v=buscar] >> visible=true")
        pg.wait_for_selector("#resultado :is(.heading, .poster)")

    def test_a_etiqueta_nas_capas(self):
        for width, theme_name in ((320, "light"), (390, "dark"), (1280, "light")):
            with self.subTest(largura=width):
                self.item_list()
                pg = self.open_(width, theme_name)
                self.media_list(pg)
                self.assertEqual(pg.evaluate(self.BADGES), {"Rio Lua": "L", "Vale Cinza": "12", "Farol Azul": "18", "Rua Sem Nome": "", "De antes": "", "Mar Alto": "14", "Ilha Azul": ""})
                self.assertEqual(pg.get_attribute("#resultado .age >> nth=0", "aria-label")[:14], "Idade indicada")
                # as capas com e sem a etiqueta, do mesmo tamanho e na mesma linha
                self.assertEqual(len(pg.evaluate("() => [...new Set([...document.querySelectorAll('#resultado .front-cover, #resultado .poster-board')].map(x => { const r = x.getBoundingClientRect(); return `${Math.round(r.width)}x${Math.round(r.height)}`; }))]")), 1)
                if width < 1000:
                    self.assertEqual(len(pg.evaluate("() => [...new Set([...document.querySelectorAll('#resultado .front-cover')].map(x => Math.round(x.getBoundingClientRect().left)))]")), 1)
                self.default_value(pg, "as Mídias com a idade")
                pg.close()

    def test_a_ficha(self):
        self.item_list()
        pg = self.open_()
        for name, badge, without in (("Farol Azul", "18", False), ("Rua Sem Nome", "", True), ("De antes", "", False), ("Ilha Azul", "", False)):
            self.media_list(pg)
            pg.click(f"#resultado .heading:has-text('{name}')")
            pg.wait_for_selector(".page-sheet .top-heading")
            self.assertEqual((pg.locator(".page-sheet .info .age").all_inner_texts(), pg.locator(".page-sheet .cover-i").count()), ([badge] if badge else [], 0), name)
            self.assertEqual("Sem idade indicada no Brasil" in pg.inner_text(".page-sheet .info"), without, name)
            self.default_value(pg, "a ficha com a idade")
            pg.go_back()
            pg.wait_for_selector(".page-sheet", state="detached")

    def test_o_ate_do_filtros(self):
        self.item_list()
        for width in (320, 1280):
            pg = self.open_(width)
            self.media_list(pg)
            self.assertEqual(pg.locator("[data-k=ate]").all_inner_texts(), ["Todas", "Livre", "Até 6", "Até 10", "Até 12", "Até 14", "Até 16", "Até 18"])
            for until, names in (("L", ["Rio Lua"]), ("12", ["Rio Lua", "Vale Cinza"]), ("16", ["Mar Alto", "Rio Lua", "Vale Cinza"]), ("18", ["Farol Azul", "Mar Alto", "Rio Lua", "Vale Cinza"])):
                pg.click(f"[data-k=ate][data-v='{until}']")
                pg.wait_for_function("n => document.querySelectorAll('#resultado .t-g b, #resultado .poster-name').length === n", arg=len(names))
                self.assertEqual(pg.evaluate(self.NAMES), names, "sem a idade, e o jogo, ficam de fora")
            self.default_value(pg, "o Filtros com o Até")
            pg.click("[data-k=ate][data-v='12']")
            pg.click("[data-a=filtros]")
            self.assertIn("Até 12 anos", pg.inner_text(".filters-h"))
            pg.click("[data-a=filtros]")
            pg.click("[data-k=tipo][data-v=jogo]")
            pg.wait_for_selector("#resultado :is(.heading, .poster):has-text('Ilha Azul')")
            self.assertEqual(pg.locator("[data-k=ate]").count(), 0, "só com os jogos, o Até sai e não vale")
            pg.close()
        self.home(I.movie(1, "Rio Lua", idade="8"), I.movie(2, "Farol Azul", idade="18"))
        pg = self.open_()
        self.media_list(pg)
        self.assertEqual(pg.locator("[data-k=ate]").all_inner_texts()[2:5], ["Até 6", "Até 8", "Até 10"], "uma faixa nova que veio no título, na ordem da idade")
        self.assertNotEqual(pg.eval_on_selector("#resultado .age[data-age='8']", "e => getComputedStyle(e).backgroundColor"), "rgba(0, 0, 0, 0)")
        pg.close()
        self.home(I.movie(1, "Rio Lua"), I.game(1, "Ilha Azul"))
        pg = self.open_()
        self.media_list(pg)
        self.assertEqual(pg.locator("[data-k=ate]").count(), 0, "sem nenhuma idade lida, sem o Até")

    def test_o_sortear(self):
        self.item_list(quem=False)
        pg = self.open_()
        self.media_list(pg)
        pg.click("[data-k=ate][data-v='12']")
        pg.click("[data-v=agora] >> visible=true")
        pg.click("#quero [data-a=sorteio]")
        pg.wait_for_selector(".page-sheet .lucky-name")
        self.assertEqual(pg.get_attribute("[data-a=sorte-ate][data-v='12']", "aria-pressed"), "true", "começa pelo Até do Filtros")
        seen_items = set()
        for _ in range(6):
            seen_items.add(pg.inner_text(".page-sheet .lucky-name"))
            self.assertIn(pg.inner_text(".page-sheet .info .age"), ("L", "12"))
            pg.click("[data-a=sorte-outro]")
        self.assertEqual(seen_items, {"Rio Lua", "Vale Cinza"})
        pg.click("[data-a=sorte-ate][data-v='L']")
        pg.wait_for_selector(".page-sheet .lucky-name:has-text('Rio Lua')")
        self.assertEqual(pg.locator("[data-a=sorte-outro]").count(), 0)
        self.default_value(pg, "O que ver hoje com a idade")
        self.home(I.movie(2, "Vale Cinza", idade="12"), I.movie(3, "Farol Azul", idade="18"), quem=False)
        pg = self.open_()
        pg.click("#quero [data-a=sorteio]")
        pg.click("[data-a=sorte-ate][data-v='L']")
        self.assertEqual(pg.inner_text(".page-sheet .empty-text"), "Nada no Quero ver com essas escolhas. Mude o tempo ou a idade.")


if __name__ == "__main__":
    unittest.main()
