"""No navegador: a chave da OMDb em Integrações e as notas na ficha do filme, com o que aparece sem resposta e sem a chave. A OMDb é de mentira; com
ODISSEIA_FOTOS, as capturas vão para a pasta."""
import os
import unittest
import unittest.mock as mock

from tests import support, test_ratings as D, test_screen as T, test_screen_ticket as I, test_screen_more as M
from tests.support import S

from services import ratings  # noqa: E402


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class Ratings(unittest.TestCase):
    setUpClass = classmethod(T.TestScreen.setUpClass.__func__)
    tearDownClass = classmethod(T.TestScreen.tearDownClass.__func__)
    home = I.Ticket.home
    open_ = M.More.open_

    def setUp(self):
        I.Ticket.setUp(self)
        self.api = D.FakeOmdb()
        self.addCleanup(self.api.close)
        for target, name, value in ((S, "OMDB_API", self.api.url), (support.TMDB, "imdb", {"101": "tt0000101"})):
            p = mock.patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)
        ratings.save_key({"chave": ""})
        self.home(I.movie(1, "Rio Lua", tmdb=101, original="Moon River"))

    def photo(self, pg, name):
        if os.environ.get("ODISSEIA_FOTOS"):
            pg.wait_for_timeout(350)
            pg.screenshot(path=os.path.join(os.environ["ODISSEIA_FOTOS"], f"ratings-{name}.png"))

    def sheet(self, pg):
        pg.click("#app >> text=Rio Lua >> visible=true")
        pg.wait_for_selector(".page-sheet >> visible=true")

    def test_key_and_ratings(self):
        for width, theme in ((320, "dark"), (390, "light"), (1280, "dark")):
            with self.subTest(width=width):
                ratings.save_key({"chave": ""})
                pg = self.open_(width, theme)
                pg.click("[data-v=mais] >> visible=true")
                pg.click("#app [data-a=ir-config]")
                pg.click("[data-a=aba][data-v=integracoes]")
                pg.wait_for_selector("#omdb .instructions")
                self.assertEqual(pg.eval_on_selector("#omdb .instructions a", "a => [a.href, a.target]"), ["https://www.omdbapi.com/apikey.aspx", "_blank"])
                pg.click("[data-a=omdb-save]")
                pg.wait_for_selector("#toast:has-text('Cole a chave da OMDb')")
                self.api.reply = (401, {"Response": "False", "Error": "Invalid API key!"})
                pg.fill("#f-omdb", D.KEY)
                pg.click("[data-a=omdb-save]")
                pg.wait_for_selector("#toast:has-text('não aceitou a chave')")
                self.api.reply = (200, D.answer())
                pg.click("[data-a=omdb-save]")
                pg.wait_for_selector("#omdb .status:has-text('Chave ••••c3d4 · funcionando')")
                self.assertRegex(pg.inner_text("#omdb .api-quota"), r"1 de 1\.000 consultas")
                self.assertEqual(pg.get_attribute("#f-omdb-limit", "placeholder"), "1000")
                pg.fill("#f-omdb-limit", "5.000")
                pg.press("#f-omdb-limit", "Tab")
                pg.wait_for_selector("#omdb .api-quota-v:has-text('de 5.000 consultas')")
                pg.fill("#f-omdb-limit", "")
                pg.press("#f-omdb-limit", "Tab")
                pg.wait_for_selector("#omdb .api-quota-v:has-text('de 1.000 consultas')")
                pg.eval_on_selector("#omdb", "e => e.scrollIntoView({ block: 'center' })")
                self.photo(pg, f"card-{width}")
                self.assertEqual(pg.evaluate("document.documentElement.scrollWidth - innerWidth"), 0)
                pg.goto(self.base + "/")
                self.sheet(pg)
                field = pg.locator(".form-field:has(.lbl:has-text('Notas do público e da crítica')), .form-field:has(:text('Notas do público e da crítica'))").first
                field.locator("dd").first.wait_for(state="attached")
                self.assertEqual([x.strip() for x in field.locator("dd").all_text_contents()], ["8,1 de 10 · 12.345 votos", "87%", "74 de 100"])
                self.assertEqual(field.locator("dt a").first.get_attribute("href"), "https://www.imdb.com/title/tt0000101/")
                field.scroll_into_view_if_needed()
                self.photo(pg, f"sheet-{width}")

    def test_without_key_or_answer(self):
        pg = self.open_()
        self.sheet(pg)
        self.assertEqual(pg.locator("text=Notas do público e da crítica").count(), 0, "sem a chave, some")
        ratings.save_key({"chave": D.KEY})
        self.api.reply = (503, "x")
        pg = self.open_()
        self.sheet(pg)
        pg.wait_for_selector("text=A OMDb não respondeu. Tente de novo daqui a pouco.", state="attached")


if __name__ == "__main__":
    unittest.main()
