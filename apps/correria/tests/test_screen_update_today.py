"""Na tela: o «Atualize hoje» do Casa em dia, a linha no alto dos Gráficos e a chave em Opções › Avisos. Casa inventada (Ana, Beto);
CORRERIA_PRINTS=<pasta> guarda as fotos."""
import unittest
import unittest.mock as mock

from tests.test_screen_last_backup import TELAS, CasaEmDia, S


class Urgente(CasaEmDia):
    ESTADOS = [{"entity_id": f"update.{i}", "state": "on", "attributes": {"title": t, "latest_version": v}} for i, (t, v) in enumerate((("App Exemplo", "2.4.0"), ("Home Assistant Core", "2026.12.2")))]
    LINHA = "#app > a.aviso-topo.grave"
    GENTE = {"pessoas": [{"id": "person.ana", "nome": "Ana", "celular": True, "eu": True}, {"id": "person.beto", "nome": "Beto", "celular": True, "eu": False}]}

    def test_atualize_hoje(self):
        p = mock.patch.object(S, "correcao_urgente", lambda *a: {"corrigido": "2026.12.2", "seguranca": True})
        p.start()
        self.addCleanup(p.stop)
        self.casa()
        for larg, alt, tema in TELAS:
            with self.subTest(largura=larg):
                self.graficos(larg, alt, tema)
                self.assertEqual(self.linha("Home Assistant"), ["alerta", "Atualize hoje · 2026.12.2"])
                self.assertEqual(self.pg.locator(".ag-grade .vis-est li b").all_inner_texts(), ["Home Assistant", "App Exemplo", "Automações desligadas"], "primeiro, e uma vez só")
                self.assertEqual(self.texto(self.LINHA), "Atualize o Home Assistant hoje: a 2026.12.2 corrige uma falha de segurança grave.")
                self.assertEqual((self.pg.get_attribute(self.LINHA, "href"), self.pg.get_attribute(self.LINHA, "target")), ("/config/updates", "_top"))
                self.assertEqual(self.pg.evaluate("() => document.querySelectorAll('.ag-grade .card :is(a, button):not(.rot)').length"), 0, "o quadro só mostra")
                self.assertGreaterEqual(self.altura(self.LINHA), 40)
                self.cabe()
                self.foto(f"173-hoje-{larg}")
        self.contraste(self.LINHA + " span", ".ag-grade .vis-est li.alerta small")

    def test_em_dia_nada_aparece(self):
        with mock.patch.object(S, "correcao_urgente", lambda *a: None):
            self.casa()
            self.graficos()
            self.assertEqual(self.pg.locator(".aviso-topo").count(), 0)
            self.assertIsNone(self.linha("Home Assistant"))
            self.assertEqual(self.linha("Home Assistant Core"), ["", "2026.12.2"])


class Chave(CasaEmDia):
    def test_a_chave(self):
        gente = {"urgente": ["Ana"]}
        for nome, v in (("pessoas_do_aviso", lambda u: {**Urgente.GENTE, **(gente if S.ler_config()["urgente_aviso"] else {})}), ("conferir_urgente", lambda: None)):
            p = mock.patch.object(S, nome, v)
            p.start()
            self.addCleanup(p.stop)
        for larg, alt, tema in TELAS:
            with self.subTest(largura=larg):
                S.salvar_config({"urgente_aviso": False})
                self.abrir(largura=larg, altura=alt)
                self.pg.emulate_media(color_scheme=tema)
                self.pg.evaluate("() => { const C = CORRERIA_TESTE; C.S.tela = 'opcoes'; C.S.aba = 'opcoes'; C.render(); }")
                self.assertEqual(self.pg.locator("#avisos .linha-sw b").all_inner_texts(), ["Correção urgente", "Saiu e esqueceu ligado", "Chegou em casa"], "sem app ligado e sem chave de IA, só as do Home Assistant")
                sw = '#avisos [data-a="aviso-urgente"]'
                self.assertEqual(self.pg.get_attribute(sw, "aria-checked"), "false", "de início, desligada")
                self.pg.click(sw)
                self.pg.wait_for_selector("#urgente-para")
                self.assertEqual(self.texto("#urgente-para"), "Chega para Ana.")
                self.assertEqual(self.pg.locator("#urgente-sem-ler").count(), 0, "em dia, nada")
                with mock.patch.object(S.ALERTAS_HA, "stale_since", lambda: "2026-12-20"):
                    self.pg.evaluate("() => { const C = CORRERIA_TESTE; C.S.e.avisos.urgente_sem_ler = '2026-12-20'; C.render(); }")
                    self.assertIn("Desde 20/12/2026 o CorrerIA não consegue ler a lista de falhas do Home Assistant.", self.texto("#urgente-sem-ler"))
                self.pg.evaluate("() => { const C = CORRERIA_TESTE; delete C.S.e.avisos.urgente_sem_ler; C.render(); }")
                self.assertTrue(S.ler_config()["urgente_aviso"])
                self.pg.evaluate("document.querySelector('#avisos').scrollIntoView()")  # não o do Playwright: a tela pode se redesenhar no meio
                self.cabe()
                self.foto(f"173-chave-{larg}")
        gente["urgente"] = []
        self.recarregar()
        self.pg.evaluate("() => { const C = CORRERIA_TESTE; C.S.tela = 'opcoes'; C.S.aba = 'opcoes'; C.render(); }")
        self.pg.wait_for_selector("#urgente-para")
        self.assertEqual(self.texto("#urgente-para"), "Quem administra está sem celular: ligue o celular à pessoa no Home Assistant.")
        self.pg.click(sw)
        self.pg.wait_for_selector("#urgente-para", state="detached")
        self.assertFalse(S.ler_config()["urgente_aviso"])
        self.assertEqual([x for x in self.pg.evaluate("__avisos") if x], ["Aviso de correção urgente desligado"])


del CasaEmDia

if __name__ == "__main__":
    unittest.main()
