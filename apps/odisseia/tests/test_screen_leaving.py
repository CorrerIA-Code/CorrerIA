"""OdisseIA 0.96.0, no navegador: a chave do Movie of the Night em Integrações, a chave do aviso nas Opções, o «sai em 5 dias» na capa, na linha e na
ficha, e O que ver hoje, que começa pelo que sai. O serviço é de mentira e a casa é inventada (Ana e Beto). Com ODISSEIA_FOTOS, as capturas vão
para a pasta."""
import os
import unittest
import unittest.mock as mock

from tests import test_leaving as D, test_screen as T, test_screen_ticket as I, test_screen_more as M
from tests.support import S
from tests.test_screen_streaming_services import where

KEY = D.KEY


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class LeavingTitles(unittest.TestCase):
    setUpClass = classmethod(T.TestScreen.setUpClass.__func__)
    tearDownClass = classmethod(T.TestScreen.tearDownClass.__func__)
    home = I.Ticket.home
    open_ = M.More.open_
    default_value = T.TestScreen.default_value

    def setUp(self):
        I.Ticket.setUp(self)
        self.api = D.Fake()
        self.addCleanup(self.api.end)
        p = mock.patch.object(S, "MOTN_API", self.api.url)
        p.start()
        self.addCleanup(p.stop)
        self.without_anything()
        self.addCleanup(self.without_anything)

    @staticmethod
    def without_anything():
        S.save_outputs({"chave": ""})
        if os.path.exists(S.RELEASES_DATES_FILE):
            os.remove(S.RELEASES_DATES_FILE)

    def item_list(self, **settings):
        self.home(I.movie(1, "Rio Lua", tmdb=101, onde=where("Netflix")), I.movie(2, "Vale Cinza", tmdb=102, onde=where("HBO Max")), I.series(1, "Mar Alto e a Cidade das Luzes Apagadas", tmdb=202, onde=where("HBO Max")),
                  I.game(1, "Ilha Azul"), **dict({"servicos": {"Netflix": True, "HBO Max": True}, "quem": True, "ser_saida": False, "ser_aviso": False, "ser_para": []}, **settings))
        self.api.pages = [([D.change(1, "netflix", "2026-11-29"), D.change(2, "hbo", "2026-12-20")], {"1": {"tmdbId": "movie/101"}, "2": {"tmdbId": "tv/202"}})]

    def tab(self, pg, name):
        pg.click("[data-v=mais] >> visible=true")
        pg.click("#app [data-a=ir-config]")
        pg.click(f"[data-a=aba][data-v={name}]")

    def photo(self, pg, name):
        if os.environ.get("ODISSEIA_FOTOS"):
            pg.wait_for_timeout(350)
            pg.screenshot(path=os.path.join(os.environ["ODISSEIA_FOTOS"], f"saidas-{name}.png"))

    def le(self):
        S.safe_files.write(S.SECRETS_PATH, S.json.dumps(dict(S.secrets(), movie_of_the_night=KEY)), 0o600)
        S.exits_refresh()

    def test_a_chave_em_integracoes_e_o_aviso_nas_opcoes(self):
        for width, theme_name in ((320, "dark"), (390, "light"), (1280, "light")):
            with self.subTest(largura=width):
                self.without_anything()
                self.item_list()
                pg = self.open_(width, theme_name)
                self.tab(pg, "opcoes")
                pg.wait_for_selector("#streamings")
                self.assertEqual(pg.locator("#streamings .sw").count(), 1, "sem a chave, o Avisar antes de sair não aparece")
                pg.click("[data-a=aba][data-v=integracoes]")
                pg.wait_for_selector("#saidas")
                pg.eval_on_selector("#saidas", "e => e.scrollIntoView({ block: 'center' })")
                self.photo(pg, f"chave-{width}")
                pg.click("[data-a=saidas-salvar]")
                pg.wait_for_selector("#toast:has-text('Cole a chave')")
                pg.fill("#f-outflows", "curta")
                pg.click("[data-a=saidas-salvar]")
                pg.wait_for_selector("#toast:has-text('não parece do Movie of the Night')")
                pg.fill("#f-outflows", KEY)
                pg.click("[data-a=saidas-salvar]")
                pg.wait_for_selector("#saidas .status")
                pg.wait_for_selector("#saidas .status:has-text('2 títulos da lista vão sair')")
                self.assertIn("Chave ••••0001", pg.inner_text("#saidas .status"))
                self.assertNotIn(KEY, pg.content())
                self.default_value(pg, "a chave do Movie of the Night")
                pg.eval_on_selector("#saidas", "e => e.scrollIntoView({ block: 'center' })")
                self.photo(pg, f"pronta-{width}")
                pg.click("[data-a=saidas-trocar]")
                pg.wait_for_selector("#f-outflows")
                self.default_value(pg, "trocar a chave")
                pg.click("[data-a=saidas-cancelar]")
                pg.wait_for_selector("[data-a=saidas-trocar]")
                pg.click("[data-a=aba][data-v=opcoes]")
                pg.wait_for_selector("#streamings [data-k=ser_saida]")
                pg.click("#streamings [data-k=ser_saida]")
                pg.wait_for_selector("#streamings #ser-hora")
                self.assertTrue(S.read()["ajustes"]["ser_saida"])
                pg.locator("#streamings [data-k=ser_saida]").scroll_into_view_if_needed()
                self.default_value(pg, "o Avisar antes de sair")
                self.photo(pg, f"opcoes-{width}")
                pg.click("[data-a=aba][data-v=integracoes]")
                pg.click("[data-a=saidas-apagar]")
                pg.wait_for_selector("#f-outflows")
                self.assertEqual((S.outputs_state()["chave"], pg.locator(".t-out").count()), (False, 0))
                pg.close()

    def test_na_lista_na_ficha_e_no_que_ver_hoje(self):
        for width, theme_name in ((320, "dark"), (390, "light"), (1280, "light")):
            with self.subTest(largura=width):
                self.item_list(quem=False)
                self.le()
                pg = self.open_(width, theme_name)
                pg.click("[data-v=buscar] >> visible=true")
                pg.wait_for_selector("#resultado :is(.heading, .poster)")
                says = pg.evaluate("() => [...document.querySelectorAll('#resultado :is(.heading, .poster)')].map(x => [x.querySelector('.t-g b, .poster-name').textContent.trim(), (x.querySelector('.t-out') || { innerText: '' }).innerText.trim()])")
                self.assertEqual(dict(says), {"Rio Lua": "Netflix: sai em 5 dias", "Vale Cinza": "", "Mar Alto e a Cidade das Luzes Apagadas": "HBO Max: sai em 26 dias", "Ilha Azul": ""})
                self.default_value(pg, "a lista com o que sai")
                self.photo(pg, f"capas-{width}")
                pg.click("#resultado :is(.heading, .poster):has-text('Rio Lua')")
                pg.wait_for_selector(".page-sheet .t-out")
                self.assertEqual(pg.inner_text(".page-sheet .t-out").strip(), "Netflix: sai em 5 dias, 29/11/2026")
                self.default_value(pg, "a ficha com o que sai")
                self.photo(pg, f"ficha-{width}")
                pg.go_back()
                pg.click("[data-v=agora] >> visible=true")
                self.photo(pg, f"agora-{width}")
                pg.click("#quero [data-a=sorteio]")
                pg.wait_for_selector(".page-sheet .lucky-name")
                self.assertEqual((pg.inner_text(".page-sheet .lucky-name"), pg.inner_text(".page-sheet .t-out").strip()), ("Rio Lua", "Netflix: sai em 5 dias"), "o que sai nesta semana vem antes")
                self.default_value(pg, "o que ver hoje com o que sai")
                self.photo(pg, f"sorteio-{width}")
                pg.click("[data-a=sorte-outro]")
                self.assertNotEqual(pg.inner_text(".page-sheet .lucky-name"), "Rio Lua")
                pg.close()


if __name__ == "__main__":
    unittest.main()
