"""OdisseIA 0.86.0, no navegador: o Cada um no seu da ficha e o Continuar vendo de quem está na tela. A casa é inventada (Ana e Beto) e o hoje é
24/11/2026."""
import unittest
import unittest.mock as mock

from tests import test_screen as T, test_screen_ticket as I, test_screen_more as M
from tests.support import S

ANA, BETO = "person.ana", "person.beto"
ROWS = "() => [...document.querySelectorAll('.page-sheet [data-a=cada-p]')].map(x => x.textContent.trim())"


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class Each(unittest.TestCase):
    setUpClass = classmethod(T.TestScreen.setUpClass.__func__)
    tearDownClass = classmethod(T.TestScreen.tearDownClass.__func__)
    setUp = I.Ticket.setUp
    home = I.Ticket.home
    open_ = M.More.open_
    default_value = T.TestScreen.default_value

    def info_card(self, pg):
        pg.click("[data-a=abrir]:has-text('Mar Alto')")
        pg.wait_for_selector(".page-sheet .ep-box")

    def each(self):
        return {p.split(".")[1]: e["ep"] for p, e in S.read()["titulos"][0]["cada"].items()}

    def test_a_ficha(self):
        for width in (320, 390, 1280):
            with self.subTest(largura=width):
                self.home(dict(I.series(1, "Mar Alto", "2026-12-01"), quem=[ANA, BETO], temp=1, ep=1), quem=True)
                pg = self.open_(width)
                self.info_card(pg)
                self.assertEqual((pg.evaluate(ROWS), pg.get_attribute(".page-sheet [data-a=cada-um]", "aria-checked")), ([], "false"), "desligado de início")
                self.default_value(pg, "a ficha sem o Cada um no seu")
                pg.click(".page-sheet [data-a=cada-um]")
                pg.wait_for_selector(".page-sheet [data-a=cada-p]")
                self.assertEqual(pg.evaluate(ROWS), ["Ana · T1 E1", "Beto · T1 E1"])
                self.assertIn("Ana", pg.inner_text(".page-sheet [data-a=cada-p].on"), "a de quem está na tela")
                pg.click(".page-sheet [data-a=proximo]:has-text('Vi o T1 E2')")
                pg.wait_for_selector(".page-sheet [data-a=cada-p]:has-text('Ana · T1 E2')")
                pg.click(".page-sheet [data-a=cada-p]:has-text('Beto')")
                pg.wait_for_selector(".page-sheet [data-a=cada-p].on:has-text('Beto')")
                self.assertEqual(pg.input_value("#f-ep"), "1")
                pg.wait_for_selector(".page-sheet [data-a=proximo]:has-text('Beto viu o T1 E2')")
                pg.select_option("#f-ep", "4")
                pg.wait_for_selector(".page-sheet [data-a=cada-p]:has-text('Beto · T1 E4')")
                pg.wait_for_selector("#toast:has-text('Mar Alto: Beto parou em T1 E4.')")
                self.assertEqual(self.each(), {"ana": 2, "beto": 4})
                self.assertIn("Em dia com o que já saiu.", pg.inner_text(".page-sheet .ep-info"))
                pg.select_option("#f-temp", "0")
                pg.wait_for_selector(".page-sheet [data-a=cada-p]:has-text('Beto · nenhum episódio')")
                self.assertEqual((self.each(), S.read()["titulos"][0]["ep"]), ({"ana": 2, "beto": 0}, 2))
                self.default_value(pg, "a ficha com o Cada um no seu")
                pg.click(".page-sheet [data-a=cada-um]")
                pg.wait_for_selector(".page-sheet [data-a=cada-p]", state="detached")
                self.assertNotIn("cada", S.read()["titulos"][0])
                pg.close()

    def test_o_continuar_vendo_de_quem_esta_na_tela(self):
        each = {ANA: {"temp": 1, "ep": 4}, BETO: {"temp": 1, "ep": 2}}
        series = dict(I.series(1, "Mar Alto", "2026-12-01"), quem=[ANA, BETO], temp=1, ep=4, cada=each)
        for me, meta, button in ((ANA, "parou em T1 E4", 0), (BETO, "parou em T1 E2 · faltam 2", 1), ("", "parou em T1 E4", 0)):
            with self.subTest(eu=me), mock.patch.object(S, "me", lambda u, me=me: me):
                self.home(series, quem=True)
                pg = self.open_(390)
                pg.wait_for_selector("#vendo .heading")
                self.assertIn(meta, pg.inner_text("#vendo .heading"))
                self.assertEqual(pg.locator("#vendo [data-a=proximo]").count(), button)
                if button:
                    pg.click("#vendo [data-a=proximo]")
                    pg.wait_for_selector("#vendo .heading:has-text('parou em T1 E3 · faltam 1')")
                    self.assertEqual(self.each(), {"ana": 4, "beto": 3})
                pg.close()
        self.home(dict(series, cada={ANA: each[ANA], BETO: {"temp": 0, "ep": 0}}), quem=True)
        with mock.patch.object(S, "me", lambda u: BETO):
            pg = self.open_(390)
            pg.wait_for_selector("[data-a=abrir]:has-text('Mar Alto')")
            self.assertEqual(pg.locator("#vendo").count(), 0, "quem não começou não está vendo")


if __name__ == "__main__":
    unittest.main()
