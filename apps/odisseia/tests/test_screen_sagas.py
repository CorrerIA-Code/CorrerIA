"""OdisseIA 0.97.0, no navegador: a chave Continuações nas Opções, o cartão do Agora com o Quero, e a chave da saga na janela da coleção. O TMDB e o
IGDB são de mentira e a casa é inventada (Ana e Beto). Com ODISSEIA_FOTOS, as capturas vão para a pasta."""
import os
import unittest

from tests import test_sagas as D, test_screen as T, test_screen_ticket as I, test_screen_more as M
from tests.support import S


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class Sagas(unittest.TestCase):
    setUpClass = classmethod(T.TestScreen.setUpClass.__func__)
    tearDownClass = classmethod(T.TestScreen.tearDownClass.__func__)
    home = I.Ticket.home
    setUp = I.Ticket.setUp
    open_ = M.More.open_
    default_value = T.TestScreen.default_value

    def photo(self, pg, name):
        if os.environ.get("ODISSEIA_FOTOS"):
            pg.wait_for_timeout(350)
            pg.screenshot(path=os.path.join(os.environ["ODISSEIA_FOTOS"], f"sagas-{name}.png"))

    def item_list(self, **settings):
        self.home(I.movie(1, "A Grande Viagem", tmdb=101, situacao="visto", colecao=D.TRIP, data="2019-05-10"), I.movie(2, "Rio Lua", tmdb=900),
                  I.game(1, "Torre do Relógio", "2021-06-15", igdb=701, situacao="visto", colecao=D.TOWER), I.series(1, "Mar Alto", "2026-11-27", tmdb=202),
                  **dict({"quem": False, "sagas": False, "sagas_fora": [], "sai_aviso": False}, **settings))

    def names(self, pg):
        return pg.evaluate("() => [...document.querySelectorAll('#sagas .t-l1 b')].map(x => x.textContent)")

    def test_da_chave_ao_quero(self):
        for width, theme_name in ((390, "light"), (320, "dark"), (1280, "light"), (1280, "dark")):
            with self.subTest(largura=width, tema=theme_name):
                self.item_list()
                S._write_json(S.SAGAS_FILE, {})
                pg = self.open_(width, theme_name)
                self.assertEqual(pg.locator("#sagas").count(), 0, "desligada, nada aparece")
                pg.click("[data-v=mais] >> visible=true")
                pg.click("#app [data-a=ir-config]")
                pg.click("[data-a=aba][data-v=opcoes]")
                sw = "#sai [data-k=sagas]"
                pg.wait_for_selector(sw)
                pg.click(sw)
                pg.wait_for_selector(sw + ".on")
                pg.evaluate("s => document.querySelector(s).scrollIntoView({block: 'center'})", sw)  # a tela se redesenha quando a opção grava
                self.default_value(pg, "a chave das Continuações")
                self.photo(pg, f"opcoes-{width}-{theme_name}")
                pg.click("[data-v=agora] >> visible=true")
                pg.wait_for_selector("#sagas")
                self.assertEqual(self.names(pg), ["Torre do Relógio 3", "A Grande Viagem 3"], "a que sai antes, primeiro")
                self.assertEqual(pg.inner_text("#sagas .dest >> nth=0"), "sai em 01/03/2027")
                pg.locator("#sagas").scroll_into_view_if_needed()
                self.default_value(pg, "as Continuações no Agora")
                self.photo(pg, f"agora-{width}-{theme_name}")
                # o Quero põe na lista, com o Desfazer
                pg.click("#sagas [data-a=saga-quero] >> nth=1")
                pg.wait_for_function("() => document.querySelectorAll('#sagas .line-heading').length === 1")
                self.assertEqual([t["situacao"] for t in S.read()["titulos"] if t.get("tmdb") == 106], ["quero"])
                pg.click("#toast .toast-a")
                pg.wait_for_function("() => document.querySelectorAll('#sagas .line-heading').length === 2")
                self.assertEqual([t for t in S.read()["titulos"] if t.get("tmdb") == 106], [])
                # a janela da coleção: parar de acompanhar
                pg.click("#sagas [data-a=saga-abrir] >> nth=1")
                pg.wait_for_selector(".page-sheet [data-a=saga-parar]")
                pg.locator(".page-sheet [data-a=saga-parar]").scroll_into_view_if_needed()
                self.default_value(pg, "a janela da coleção com a chave")
                self.photo(pg, f"janela-{width}-{theme_name}")
                pg.click(".page-sheet [data-a=saga-parar]")
                pg.wait_for_selector(".page-sheet [data-a=saga-voltar]:not(.on)")
                self.assertEqual([x["id"] for x in S.read()["ajustes"]["sagas_fora"]], [301])
                pg.go_back()
                pg.wait_for_function("() => !document.querySelector('.page-sheet')")
                self.assertEqual(self.names(pg), ["Torre do Relógio 3"])
                # e volta pelas Opções
                pg.click("[data-v=mais] >> visible=true")
                pg.click("#app [data-a=ir-config]")
                pg.click("[data-a=aba][data-v=opcoes]")
                pg.wait_for_selector("#sai [data-a=saga-voltar]")
                pg.locator("#sai [data-a=saga-voltar]").scroll_into_view_if_needed()
                self.default_value(pg, "as sagas sem acompanhar")
                self.photo(pg, f"voltar-{width}-{theme_name}")
                pg.click("#sai [data-a=saga-voltar]")
                pg.wait_for_function("() => !document.querySelector('#sai [data-a=saga-voltar]')")
                self.assertEqual(S.read()["ajustes"]["sagas_fora"], [])
                pg.close()

    def test_sem_guardar_o_que_foi_concluido_nao_ha_o_que_acompanhar(self):
        self.item_list(sagas=True, historico=False)
        pg = self.open_(390, "light")
        pg.click("[data-v=mais] >> visible=true")
        pg.click("#app [data-a=ir-config]")
        pg.click("[data-a=aba][data-v=opcoes]")
        pg.wait_for_selector("#sai")
        self.assertEqual(pg.locator("#sai [data-k=sagas]").count(), 0)
        S.change_settings({"historico": True})
        pg.close()


if __name__ == "__main__":
    unittest.main()
