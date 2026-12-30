"""Opção desligada some de tudo, e religada volta como estava: as Dicas de economia, a IA, as Oportunidades e os bens, na tela do celular e na do
computador. Dados inventados."""
import unittest

from tests.screen_base import BANKS, base
from tests.test_screen_more import SPOTIFY, TIPS, MoreScreen


class TestOptionsOff(MoreScreen):
    def turn(self, **options):
        """Muda as opções como a tela muda e desenha de novo, na mesma tela."""
        self.js("(Object.assign(T.S.d.ajustes, a), T.render(), true)", options)
        self.wait()

    def resize(self, width):
        """390 é o celular; 1280, o computador."""
        self.addCleanup(lambda: self.pg.set_viewport_size({"width": 390, "height": 844}))
        self.pg.set_viewport_size({"width": width, "height": 844})

    def invest(self, **options):
        self.open_(base(bancos=BANKS, recorrencias=[SPOTIFY], ajustes={"corrigir": True, **options}), ui={"tab": "mais", "maisTela": "invest"})
        self.js("(T.S.dicas = a, T.render(), true)", TIPS)
        self.wait()

    def searching(self):
        return self.pg.get_attribute("#app .search input", "aria-label")

    def test_as_dicas_somem_dos_indices_sem_a_opcao_ou_sem_a_ia(self):
        for width in (390, 1280):
            self.resize(width)
            self.invest()
            self.assertIn("Spotify", self.text("#dicas"))
            for option in ("dicas", "ia"):
                self.turn(**{option: False})
                self.assertEqual(self.account("#dicas"), 0, option)
                self.assertNotIn("Dicas de economia", self.screen(), option)
                self.assertNotIn("Com a IA desligada", self.screen(), option)
                self.turn(**{option: True})
                self.assertIn("Spotify", self.text("#dicas"), option)

    def test_o_nome_e_a_busca_dos_indices_seguem_o_que_esta_ligado(self):
        cases = (({}, "Índices e oportunidades", "Procurar nos índices, oportunidades e dicas"), ({"dicas": False}, "Índices e oportunidades", "Procurar nos índices e oportunidades"),
                 ({"oportunidades": False}, "Índices", "Procurar nos índices e dicas"), ({"oportunidades": False, "ia": False}, "Índices", "Procurar nos índices"))
        for width in (390, 1280):
            self.resize(width)
            for options, title, label in cases:
                self.invest(**options)
                self.assertEqual((self.text("#app .header h1"), self.searching()), (title, label), (width, options))
                self.assertEqual(self.account("#app .header h1 svg, #app .header .more-ic svg") > 0, True, "o título tem o ícone dele")

    def test_a_linha_do_mais_segue_o_que_esta_ligado(self):
        self.open_(base(bancos=BANKS), ui={"tab": "mais"})
        full = "Índices e oportunidades O CDI e a Selic, onde investir e como economizar."
        for options, line in (({}, full), ({"dicas": False}, "Índices e oportunidades O CDI, a Selic e onde investir."), ({"oportunidades": False}, "Índices O CDI e a Selic."),
                              ({"dicas": True}, "Índices O CDI, a Selic e como economizar."), ({"ia": False}, "Índices O CDI e a Selic."), ({"ia": True, "oportunidades": True}, full)):
            self.turn(**options)
            self.assertEqual(self.row("#app .menu-row", "Índices"), line, options)

    def test_o_abrir_da_conversa_acha_a_tela_com_o_nome_do_manual(self):
        self.open_(base(bancos=BANKS, ajustes={"oportunidades": False}))
        self.assertIn(["invest", "Índices e oportunidades"], self.js("T.screenMap().telas"))

    def test_o_sensor_do_patrimonio_so_fala_dos_bens_com_eles(self):
        assets = {"ok": True, "n": 1, "itens": [], "categorias": [], "total": 0}
        self.open_(base(ajustes={"sensores": True}), ui={"tab": "mais", "maisTela": "config", "maisAba": "integracoes"}, assets=assets)
        rows = lambda: self.texts("#sensores .sensor-row span")  # noqa: E731
        self.assertIn("o patrimônio, com os bens", rows())
        self.turn(bens=False)
        self.assertIn("o patrimônio", rows())
        self.assertFalse([t for t in rows() if "bens" in t])
        self.turn(bens=True)
        self.assertIn("o patrimônio, com os bens", rows())

    def test_onde_ficam_os_dados_so_cita_o_que_esta_ligado(self):
        self.open_(base(), ui={"tab": "mais", "maisTela": "config", "maisAba": "dados"})
        for options, end in (({}, "Sem internet, só os índices, a IA e as dicas param."), ({"dicas": False}, "Sem internet, só os índices e a IA param."),
                             ({"dicas": True, "ia": False}, "Sem internet, só os índices param."), ({"ia": True}, "Sem internet, só os índices, a IA e as dicas param.")):
            self.turn(**options)
            self.assertTrue(self.row("#onde", "Sem internet").endswith(end), (options, self.row("#onde", "Sem internet")))

    def test_o_usar_ia_so_fala_das_dicas_com_elas(self):
        self.open_(base(), ui={"tab": "mais", "maisTela": "config", "maisAba": "integracoes"})
        self.assertIn("atualiza os saldos e os preços das dicas.", self.text("#ia"))
        self.turn(dicas=False)
        self.assertIn("conversa e atualiza os saldos.", self.text("#ia"))
        self.assertNotIn("dicas", self.text("#ia"))

    def test_o_cartao_ia_so_cita_o_correria_com_ele(self):
        self.open_(base(ajustes={"correria": True}), ui={"tab": "mais", "maisTela": "config", "maisAba": "integracoes"})
        self.assertIn("Usa a IA do Home Assistant ou o Claude, o Gemini e o ChatGPT pelo CorrerIA.", self.text("#ia"))
        self.turn(correria=False)
        self.assertIn("Usa a IA do Home Assistant.", self.text("#ia"))
        self.assertNotIn("CorrerIA", self.text("#ia"))

    def test_o_relatorio_sem_as_oportunidades(self):
        for width in (390, 1280):
            self.resize(width)
            self.open_(base(bancos=BANKS), ui={"tab": "mais", "maisTela": "relatorio", "relAba": "ob"})
            tabs = lambda: self.texts("#app .rel-abas [role=tab]")  # noqa: E731
            self.assertEqual((tabs()[-1], self.account('#app .report-tools [data-a="filtros-dobra"]')), ("Benefícios e oportunidades", 1))
            self.turn(oportunidades=False)
            self.assertEqual((tabs(), self.account('#app .report-tools [data-a="filtros-dobra"]')), (["Patrimônio", "Financeiro", "Benefícios"], 0), "sem o Mostrar, que era só para separar as duas")
            self.assertIn("mostrar=tudo", self.js("document.querySelector('#app .report-tools a').getAttribute('href')"))
            self.turn(oportunidades=True)
            self.assertEqual(tabs()[-1], "Benefícios e oportunidades")

    def test_a_linha_do_relatorio_no_mais(self):
        self.open_(base(bancos=BANKS), ui={"tab": "mais"})
        for on, line in ((True, "Relatório Patrimônio, benefícios e oportunidades, em PDF."), (False, "Relatório Patrimônio e benefícios, em PDF."), (True, "Relatório Patrimônio, benefícios e oportunidades, em PDF.")):
            self.turn(oportunidades=on)
            self.assertEqual(self.row("#app .menu-row", "Relatório"), line)

    def test_a_pagina_de_ofertas_do_banco_some_sem_as_oportunidades_e_fica_guardada(self):
        bank = {**BANKS[0], "ofertas": "https://bancoazul.exemplo/cdb"}
        self.open_(base(bancos=[bank], ajustes={"oportunidades": False}))
        self.js("(T.openBank('b-azul'), true)")
        self.wait()
        self.assertEqual(self.account("#b-offers"), 0)
        self.assertNotIn("Oportunidades", self.sheet_text())
        self.click('[data-a="b-salvar"]')
        self.assertEqual(self.data()["bancos"][0]["ofertas"], "https://bancoazul.exemplo/cdb", "salvar sem o campo não apaga o endereço")
        self.turn(oportunidades=True)
        self.js("(T.openBank('b-azul'), true)")
        self.wait()
        self.assertEqual(self.pg.input_value("#b-offers"), "https://bancoazul.exemplo/cdb")


if __name__ == "__main__":
    unittest.main()
