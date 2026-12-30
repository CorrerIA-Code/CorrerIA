"""No navegador: os Jogos grátis em Opções › Novidades dos jogos (a chave, as lojas, sem a IA) e o cartão do Agora, com o link e o crédito. A GamerPower é
de mentira; com ODISSEIA_FOTOS, as capturas vão para a pasta."""
import os
import unittest
import unittest.mock as mock

from tests import test_free_games as D, test_screen as T, test_screen_ticket as I, test_screen_more as M
from tests.support import S

from services import free_games, stores  # noqa: E402


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class FreeGames(unittest.TestCase):
    setUpClass = classmethod(T.TestScreen.setUpClass.__func__)
    tearDownClass = classmethod(T.TestScreen.tearDownClass.__func__)
    home = I.Ticket.home
    open_ = M.More.open_

    def setUp(self):
        I.Ticket.setUp(self)
        self.api = D.FakeGamerPower()
        self.addCleanup(self.api.close)
        p = mock.patch.object(S, "GAMERPOWER_API", self.api.url)
        p.start()
        self.addCleanup(p.stop)
        self.api.reply = (200, [D.game(1, "Rio Lua (Steam) Giveaway", end="2099-11-30 23:59:00"), D.game(3, "Vento (GOG) Giveaway", "PC, GOG", "N/A")])
        stores._write_json(free_games.STATE_FILE, {})
        self.home(I.movie(1, "Rio Lua"))
        d = S.read()
        d["ajustes"].update(free_games=False, free_stores=[], ia=False)
        S.save_titles(d)

    def photo(self, pg, name, sel):
        if os.environ.get("ODISSEIA_FOTOS"):
            pg.wait_for_timeout(350)
            pg.locator(sel).first.screenshot(path=os.path.join(os.environ["ODISSEIA_FOTOS"], f"free-games-{name}.png"))

    def test_choose_the_stores_and_see_the_games(self):
        for width, theme in ((320, "dark"), (390, "light"), (1280, "dark")):
            with self.subTest(width=width):
                d = S.read()
                d["ajustes"].update(free_games=False, free_stores=[])
                S.save_titles(d)
                pg = self.open_(width, theme)
                self.assertEqual(pg.locator("#jogos-gratis").count(), 0, "desligado, some do Agora")
                pg.click("[data-v=mais] >> visible=true")
                pg.click("#app [data-a=ir-config]")
                pg.click("[data-a=aba][data-v=opcoes]")
                pg.wait_for_selector("#novidades [data-k=free_games]")
                self.assertEqual(pg.locator("#novidades [data-k=novidades]").count(), 0, "sem a IA, só os Jogos grátis")
                self.assertEqual(pg.locator("#free-stores").count(), 0)
                pg.click("[data-k=free_games]")
                pg.wait_for_selector("#free-stores .note-text:has-text('Marque pelo menos uma.')")
                pg.click("[data-a=free-store][data-v=gog]")
                pg.wait_for_selector("[data-a=free-store][data-v=gog][aria-pressed=true]")
                pg.click("[data-a=free-store][data-v=steam]")
                pg.wait_for_selector("[data-a=free-store][data-v=steam][aria-pressed=true]")
                self.assertEqual(S.read()["ajustes"]["free_stores"], ["steam", "gog"])
                self.photo(pg, f"options-{width}", "#novidades")
                self.assertEqual(pg.evaluate("document.documentElement.scrollWidth - innerWidth"), 0)
                pg.wait_for_function("() => window.fetch && true")
                free_games.refresh()
                pg.goto(self.base + "/")
                pg.wait_for_selector("#jogos-gratis")
                self.assertEqual([x.strip() for x in pg.locator("#jogos-gratis li small").all_text_contents()], ["Steam, até 30/11", "GOG"])
                self.assertEqual(pg.eval_on_selector("#jogos-gratis li a", "a => [a.href, a.target, a.rel]"), ["https://www.gamerpower.com/open/jogo-1", "_blank", "noopener noreferrer"])
                self.assertEqual(pg.get_attribute("#jogos-gratis .note-text a", "href"), "https://www.gamerpower.com", "o crédito que eles pedem")
                self.photo(pg, f"now-{width}", "#jogos-gratis")

    def test_a_store_that_came_from_the_source(self):
        self.api.reply = (200, [D.game(1, "Rio Lua Giveaway", "PC, Feira dos Jogos"), D.game(3, "Vento (GOG) Giveaway", "PC, GOG", "N/A")])
        d = S.read()
        d["ajustes"].update(free_games=True, free_stores=["gog"])
        S.save_titles(d)
        free_games.refresh()
        pg = self.open_(320, "light")
        pg.click("[data-v=mais] >> visible=true")
        pg.click("#app [data-a=ir-config]")
        pg.click("[data-a=aba][data-v=opcoes]")
        pg.click("[data-a=free-store][data-v='Feira dos Jogos']")
        pg.wait_for_selector("[data-a=free-store][data-v='Feira dos Jogos'][aria-pressed=true]")
        self.assertEqual(S.read()["ajustes"]["free_stores"], ["gog", "Feira dos Jogos"])
        self.assertEqual(pg.evaluate("document.documentElement.scrollWidth - innerWidth"), 0)


if __name__ == "__main__":
    unittest.main()
