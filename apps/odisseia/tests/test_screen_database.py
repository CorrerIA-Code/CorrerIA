"""OdisseIA 0.105.0: o banco na aba Dados, no navegador de verdade: o Baixar banco de dados (de quem administra; o test_who_is_admin.py confere que os outros não veem) e o aviso de quando os dados não
passaram para o banco. A casa é inventada e o hoje é 24/11/2026."""
import os
import unittest
import unittest.mock as mock

from tests import test_screen as T, test_screen_ticket as I, test_screen_more as M
from tests.support import S


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class TheDatabase(unittest.TestCase):
    setUpClass = classmethod(T.TestScreen.setUpClass.__func__)
    tearDownClass = classmethod(T.TestScreen.tearDownClass.__func__)
    setUp = I.Ticket.setUp
    home = I.Ticket.home
    open_ = M.More.open_
    default_value = T.TestScreen.default_value

    def data(self, width, theme_name="dark"):
        pg = self.open_(width, theme_name)
        pg.click(f"{'#nav' if width < 1000 else '#sidebar'} [data-v=mais]")
        pg.click("[data-a=ir-config]")
        pg.click("[data-a=aba][data-v=dados]")
        pg.wait_for_selector("#exportar .export-line >> nth=1")
        return pg

    def photo(self, pg, name):
        if os.environ.get("ODISSEIA_FOTOS"):
            pg.screenshot(path=os.path.join(os.environ["ODISSEIA_FOTOS"], name + ".png"))

    def test_baixar_o_banco(self):
        self.home(I.movie(1, "Rio Lua"))
        for width, theme_name in ((390, "dark"), (320, "light"), (1280, "light")):
            with self.subTest(largura=width):
                pg = self.data(width, theme_name)
                self.assertEqual(pg.inner_text("#exportar .export-line >> nth=2 >> b"), "Banco de dados (SQLite)")
                self.assertEqual(pg.locator("#sem-banco").count(), 0)
                with pg.expect_download() as dl:
                    pg.click("#exportar a:has-text('Baixar banco de dados')")
                self.assertEqual(dl.value.suggested_filename, "odisseia-2026-11-24.db")
                with open(dl.value.path(), "rb") as f:
                    self.assertEqual(f.read(15), b"SQLite format 3")
                speakers = pg.evaluate("() => [...document.querySelectorAll('#exportar .export-line .btn')].map(b => { const r = b.getBoundingClientRect(); return [Math.round(r.left), Math.round(r.width), Math.round(r.height)]; })")
                self.assertEqual(len({tuple(c) for c in speakers}), 1, f"os três botões iguais e alinhados: {speakers}")
                self.default_value(pg, "Dados")
                self.photo(pg, f"dados-{width}-{theme_name}")
                pg.close()

    def test_os_dados_que_nao_passaram(self):
        self.home(I.movie(1, "Rio Lua"))
        for width in (390, 1280):
            with mock.patch.object(S.DATABASE, "failed", "sem espaço"):
                pg = self.data(width)
                self.assertIn("Nada se perdeu", pg.inner_text("#sem-banco"))
                self.default_value(pg, "Dados sem o banco")
                self.photo(pg, f"sem-banco-{width}")
                pg.close()


if __name__ == "__main__":
    unittest.main()
