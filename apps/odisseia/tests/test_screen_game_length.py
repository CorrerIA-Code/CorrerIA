"""OdisseIA 0.93.0, no navegador: o tempo do jogo na linha e na capa, o Ordenar por Duração com os jogos e Quanto tempo leva na ficha, com o que
falta. A casa é inventada."""
import os
import unittest

from tests import test_screen as T, test_screen_ticket as I, test_screen_more as M
from tests.support import S

PHOTOS = os.environ.get("OD_FOTOS")
TOWER = {"h": 720, "n": 1200, "c": 2400}


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class Weather(unittest.TestCase):
    setUpClass = classmethod(T.TestScreen.setUpClass.__func__)
    tearDownClass = classmethod(T.TestScreen.tearDownClass.__func__)
    setUp = I.Ticket.setUp
    home = I.Ticket.home
    open_ = M.More.open_
    default_value = T.TestScreen.default_value
    NAMES = "() => [...document.querySelectorAll('#resultado .t-g b, #resultado .poster-name')].map(x => x.textContent)"
    GOALS = "() => Object.fromEntries([...document.querySelectorAll('#resultado .line-heading, #resultado .poster')].map(l => [l.querySelector('.t-g b, .poster-name').textContent, l.querySelector('small').textContent.replaceAll('\\u00a0', ' ')]))"

    def item_list(self):
        self.home(I.game(1, "Torre do Relógio", igdb=701, ano=2021, tempo=TOWER, plataformas=["PC", "PlayStation 5"], criado="2026-11-01T10:00:00"),
                  I.game(2, "Ilha dos Ventos", igdb=705, ano=2025, tempo={"h": 40}, criado="2026-11-02T10:00:00"),
                  I.game(3, "Vale Cinza", igdb=706, tempo={}, criado="2026-11-03T10:00:00"), I.game(4, "Mar Alto", igdb=707, tempo={"c": 1500}, situacao="visto", visto_em="2026-11-04", criado="2026-11-04T10:00:00"),
                  I.movie(1, "Rio Lua", duracao=95, criado="2026-10-01T10:00:00"))

    def photo(self, pg, name):
        if PHOTOS:
            pg.screenshot(path=os.path.join(PHOTOS, f"tempo-{name}.png"))

    def media_list(self, pg, *how):
        pg.click("[data-v=buscar] >> visible=true")
        pg.wait_for_selector("#resultado :is(.heading, .poster)")

    def test_na_linha_e_no_ordenar(self):
        for width, theme_name in ((320, "light"), (390, "dark"), (1280, "light")):
            with self.subTest(largura=width):
                self.item_list()
                pg = self.open_(width, theme_name)
                self.media_list(pg)
                m = pg.evaluate(self.GOALS)
                self.assertIn("cerca de 12 h", m["Torre do Relógio"])
                self.assertIn("cerca de 40 min", m["Ilha dos Ventos"])
                self.assertNotIn("cerca", m["Vale Cinza"])
                pg.click("#fs-tipo-jogo")
                pg.click(".sort [data-v=duracao]")
                self.assertEqual(pg.evaluate(self.NAMES), ["Ilha dos Ventos", "Torre do Relógio", "Mar Alto", "Vale Cinza"], "o mais curto primeiro; o sem tempo, no fim")
                self.default_value(pg, "Mídias com o tempo dos jogos")
                self.photo(pg, f"lista-{width}")
                pg.close()

    def test_na_ficha(self):
        self.item_list()
        ids = {t["nome"]: t["id"] for t in S.read()["titulos"]}
        before = S.library_played
        S.library_played = lambda d: {ids["Torre do Relógio"]: 300, ids["Mar Alto"]: 2000}
        self.addCleanup(setattr, S, "library_played", before)
        field = "() => { const c = [...document.querySelectorAll('.page-sheet .form-field')].find(x => x.textContent.includes('Quanto tempo leva')); return c ? [...c.querySelectorAll('dl > div')].map(d => [...d.children].map(x => x.textContent)) : null; }"
        for width in (320, 1280):
            pg = self.open_(width)
            self.media_list(pg)
            for name, wants in (("Torre do Relógio", [["Só a história", "Cerca de 12 horas"], ["Com extras", "Cerca de 20 horas"], ["Com tudo", "Cerca de 40 horas"], ["Já jogado", "5 horas · faltam cerca de 7 horas"]]),
                               ("Ilha dos Ventos", [["Só a história", "Cerca de 40 min"]]), ("Mar Alto", [["Com tudo", "Cerca de 25 horas"], ["Já jogado", "33 horas"]]), ("Vale Cinza", None)):
                pg.click(f"#resultado .line-heading .heading:has-text('{name}')" if pg.locator("#resultado .line-heading").count() else f"#resultado .poster:has-text('{name}') .poster-board")
                pg.wait_for_selector(".page-sheet .top-heading")
                self.assertEqual(pg.evaluate(field), wants, name)
                self.default_value(pg, "a ficha com o tempo")
                if name == "Torre do Relógio":
                    pg.evaluate("() => [...document.querySelectorAll('.page-sheet .form-field')].find(x => x.textContent.includes('Quanto tempo leva')).scrollIntoView({ block: 'center' })")
                    self.photo(pg, f"ficha-{width}")
                pg.go_back()
                pg.wait_for_selector(".page-sheet", state="detached")
            pg.close()


if __name__ == "__main__":
    unittest.main()
