"""Os Gráficos leem quando abrem e quando se toca de novo no ícone deles; com a tela aberta, nada se atualiza sozinho."""
import unittest

from tests.test_screen_states import Base

ICON = '#sidebar [data-a="lado-ir"][data-v="agora"]'


class ChartsReread(Base):
    def requests_of(self, name):
        return [u for u in self.asked if f"/api/{name}" in u]

    def screen(self, before=lambda pg: None):
        """Os Gráficos abertos no computador, com a IA ligada; asked: o que a tela pediu ao servidor."""
        self.asked = []
        self.open_(width=1280, height=860, before=lambda pg: (before(pg), pg.on("request", lambda r: self.asked.append(r.url))))
        self.pg.click(ICON)
        self.pg.wait_for_selector(".now-in")
        self.pg.wait_for_load_state("networkidle")

    def test_com_a_tela_aberta_nada_se_atualiza_sozinho(self):
        self.screen(lambda pg: pg.clock.install())
        self.asked.clear()
        self.pg.clock.run_for(11 * 60 * 1000)
        self.assertEqual((self.requests_of("agora"), self.requests_of("casa/graficos")), ([], []))

    def test_o_icone_de_novo_e_a_volta_leem_o_de_agora(self):
        self.screen()
        self.asked.clear()
        with self.pg.expect_response("**/api/agora?novo=1"):
            self.pg.click(ICON)
        self.pg.click('#sidebar .side-nav [data-v=""]')
        self.pg.wait_for_selector("#ch-txt")
        with self.pg.expect_response("**/api/agora?novo=1"):
            self.pg.click(ICON)
        self.assertGreater(self.pg.locator(".now-grid").count(), 0, "os números de antes continuam à vista enquanto lê")
        self.pg.wait_for_load_state("networkidle")
        self.assertEqual(len(self.requests_of("agora")), 2)


if __name__ == "__main__":
    unittest.main()
