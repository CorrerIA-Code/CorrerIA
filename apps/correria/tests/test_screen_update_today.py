"""Na tela: o «Atualize hoje» do Casa em dia, a linha no alto dos Gráficos e a chave em Opções › Avisos. Casa inventada (Ana, Beto);
CORRERIA_PRINTS=<pasta> guarda as fotos."""
import unittest
import unittest.mock as mock

from tests.test_screen_last_backup import SCREEN_LIST, HomeUpToDate, S


class Urgent(HomeUpToDate):
    STATES = [{"entity_id": f"update.{i}", "state": "on", "attributes": {"title": t, "latest_version": v}} for i, (t, v) in enumerate((("App Exemplo", "2.4.0"), ("Home Assistant Core", "2026.12.2")))]
    ROW = "#app > a.notice-top.serious"
    FOLKS = {"pessoas": [{"id": "person.ana", "nome": "Ana", "celular": True, "eu": True}, {"id": "person.beto", "nome": "Beto", "celular": True, "eu": False}]}

    def test_atualize_hoje(self):
        p = mock.patch.object(S, "urgent_fix", lambda *a: {"corrigido": "2026.12.2", "seguranca": True})
        p.start()
        self.addCleanup(p.stop)
        self.home()
        for wid, alt, theme_name in SCREEN_LIST:
            with self.subTest(largura=wid):
                self.charts(wid, alt, theme_name)
                self.assertEqual(self.row("Home Assistant"), ["warning", "Atualize hoje · 2026.12.2"])
                self.assertEqual(self.pg.locator(".now-grid .vis-estimate li b").all_inner_texts(), ["Home Assistant", "App Exemplo", "Automações desligadas"], "primeiro, e uma vez só")
                self.assertEqual(self.text(self.ROW), "Atualize o Home Assistant hoje: a 2026.12.2 corrige uma falha de segurança grave.")
                self.assertEqual((self.pg.get_attribute(self.ROW, "href"), self.pg.get_attribute(self.ROW, "target")), ("/config/updates", "_top"))
                self.assertEqual(self.pg.evaluate("() => document.querySelectorAll('.now-grid .card :is(a, button):not(.rot)').length"), 0, "o quadro só mostra")
                self.assertGreaterEqual(self.height(self.ROW), 40)
                self.fits()
                self.photo(f"173-hoje-{wid}")
        self.contrast(self.ROW + " span", ".now-grid .vis-estimate li.warning small")

    def test_em_dia_nada_aparece(self):
        with mock.patch.object(S, "urgent_fix", lambda *a: None):
            self.home()
            self.charts()
            self.assertEqual(self.pg.locator(".notice-top").count(), 0)
            self.assertIsNone(self.row("Home Assistant"))
            self.assertEqual(self.row("Home Assistant Core"), ["", "2026.12.2"])


class Key(HomeUpToDate):
    def test_a_chave(self):
        folks = {"urgente": ["Ana"]}
        for name, v in (("people_of_notice", lambda u: {**Urgent.FOLKS, **(folks if S.load_config()["urgente_aviso"] else {})}), ("check_urgent", lambda: None)):
            p = mock.patch.object(S, name, v)
            p.start()
            self.addCleanup(p.stop)
        for wid, alt, theme_name in SCREEN_LIST:
            with self.subTest(largura=wid):
                S.save_config({"urgente_aviso": False})
                self.open_(width=wid, height=alt)
                self.pg.emulate_media(color_scheme=theme_name)
                self.pg.evaluate("() => { const C = CORRERIA_TESTE; C.S.tela = 'opcoes'; C.S.aba = 'opcoes'; C.render(); }")
                self.assertEqual(self.pg.locator("#avisos .line-sw b").all_inner_texts(), ["Correção urgente", "Saiu e esqueceu ligado", "Chegou em casa"], "sem app ligado e sem chave de IA, só as do Home Assistant")
                sw = '#avisos [data-a="aviso-urgente"]'
                self.assertEqual(self.pg.get_attribute(sw, "aria-checked"), "false", "de início, desligada")
                self.pg.click(sw)
                self.pg.wait_for_selector("#urgente-para")
                self.assertEqual(self.text("#urgente-para"), "Chega para Ana.")
                self.assertEqual(self.pg.locator("#urgent-no-read").count(), 0, "em dia, nada")
                with mock.patch.object(S.HA_ALERTS, "stale_since", lambda: "2026-12-20"):
                    self.pg.evaluate("() => { const C = CORRERIA_TESTE; C.S.e.avisos.urgente_sem_ler = '2026-12-20'; C.render(); }")
                    self.assertIn("Desde 20/12/2026 o CorrerIA não consegue ler a lista de falhas do Home Assistant.", self.text("#urgent-no-read"))
                self.pg.evaluate("() => { const C = CORRERIA_TESTE; delete C.S.e.avisos.urgente_sem_ler; C.render(); }")
                self.assertTrue(S.load_config()["urgente_aviso"])
                self.pg.evaluate("document.querySelector('#avisos').scrollIntoView()")  # não o do Playwright: a tela pode se redesenhar no meio
                self.fits()
                self.photo(f"173-chave-{wid}")
        folks["urgente"] = []
        self.reload()
        self.pg.evaluate("() => { const C = CORRERIA_TESTE; C.S.tela = 'opcoes'; C.S.aba = 'opcoes'; C.render(); }")
        self.pg.wait_for_selector("#urgente-para")
        self.assertEqual(self.text("#urgente-para"), "Quem administra está sem celular: ligue o celular à pessoa no Home Assistant.")
        self.pg.click(sw)
        self.pg.wait_for_selector("#urgente-para", state="detached")
        self.assertFalse(S.load_config()["urgente_aviso"])
        self.assertEqual([x for x in self.pg.evaluate("__avisos") if x], ["Aviso de correção urgente desligado"])


del HomeUpToDate

if __name__ == "__main__":
    unittest.main()
