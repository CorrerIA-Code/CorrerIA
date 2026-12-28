"""OdisseIA 0.97.0, no navegador: a chave Continuações nas Opções, o cartão do Agora com o Quero, e a chave da saga na janela da coleção. O TMDB e o
IGDB são de mentira e a casa é inventada (Ana e Beto). Com ODISSEIA_FOTOS, as capturas vão para a pasta."""
import os
import unittest

from tests import apoio, test_sagas as D, test_tela as T, test_tela_ingresso as I, test_tela_mais as M
from tests.apoio import S


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class Sagas(unittest.TestCase):
    setUpClass = classmethod(T.TestTela.setUpClass.__func__)
    tearDownClass = classmethod(T.TestTela.tearDownClass.__func__)
    casa = I.Ingresso.casa
    setUp = I.Ingresso.setUp
    abrir = M.Mais.abrir
    padrao = T.TestTela.padrao

    def foto(self, pg, nome):
        if os.environ.get("ODISSEIA_FOTOS"):
            pg.wait_for_timeout(350)
            pg.screenshot(path=os.path.join(os.environ["ODISSEIA_FOTOS"], f"sagas-{nome}.png"))

    def lista(self, **ajustes):
        self.casa(I.filme(1, "A Grande Viagem", tmdb=101, situacao="visto", colecao=D.VIAGEM, data="2019-05-10"), I.filme(2, "Rio Lua", tmdb=900),
                  I.jogo(1, "Torre do Relógio", "2021-06-15", igdb=701, situacao="visto", colecao=D.TORRE), I.serie(1, "Mar Alto", "2026-11-27", tmdb=202),
                  **dict({"quem": False, "sagas": False, "sagas_fora": [], "sai_aviso": False}, **ajustes))

    def nomes(self, pg):
        return pg.evaluate("() => [...document.querySelectorAll('#sagas .t-l1 b')].map(x => x.textContent)")

    def test_da_chave_ao_quero(self):
        for largura, tema in ((390, "light"), (320, "dark"), (1280, "light"), (1280, "dark")):
            with self.subTest(largura=largura, tema=tema):
                self.lista()
                S._gravar_json(S.SAGAS_ARQ, {})
                pg = self.abrir(largura, tema)
                self.assertEqual(pg.locator("#sagas").count(), 0, "desligada, nada aparece")
                pg.click("[data-v=mais] >> visible=true")
                pg.click("#app [data-a=ir-config]")
                pg.click("[data-a=aba][data-v=opcoes]")
                sw = "#sai [data-k=sagas]"
                pg.wait_for_selector(sw)
                pg.click(sw)
                pg.wait_for_selector(sw + ".on")
                pg.evaluate("s => document.querySelector(s).scrollIntoView({block: 'center'})", sw)  # a tela se redesenha quando a opção grava
                self.padrao(pg, "a chave das Continuações")
                self.foto(pg, f"opcoes-{largura}-{tema}")
                pg.click("[data-v=agora] >> visible=true")
                pg.wait_for_selector("#sagas")
                self.assertEqual(self.nomes(pg), ["Torre do Relógio 3", "A Grande Viagem 3"], "a que sai antes, primeiro")
                self.assertEqual(pg.inner_text("#sagas .dest >> nth=0"), "sai em 01/03/2027")
                pg.locator("#sagas").scroll_into_view_if_needed()
                self.padrao(pg, "as Continuações no Agora")
                self.foto(pg, f"agora-{largura}-{tema}")
                # o Quero põe na lista, com o Desfazer
                pg.click("#sagas [data-a=saga-quero] >> nth=1")
                pg.wait_for_function("() => document.querySelectorAll('#sagas .linha-tit').length === 1")
                self.assertEqual([t["situacao"] for t in S.ler()["titulos"] if t.get("tmdb") == 106], ["quero"])
                pg.click("#toast .toast-a")
                pg.wait_for_function("() => document.querySelectorAll('#sagas .linha-tit').length === 2")
                self.assertEqual([t for t in S.ler()["titulos"] if t.get("tmdb") == 106], [])
                # a janela da coleção: parar de acompanhar
                pg.click("#sagas [data-a=saga-abrir] >> nth=1")
                pg.wait_for_selector(".folha [data-a=saga-parar]")
                pg.locator(".folha [data-a=saga-parar]").scroll_into_view_if_needed()
                self.padrao(pg, "a janela da coleção com a chave")
                self.foto(pg, f"janela-{largura}-{tema}")
                pg.click(".folha [data-a=saga-parar]")
                pg.wait_for_selector(".folha [data-a=saga-voltar]:not(.on)")
                self.assertEqual([x["id"] for x in S.ler()["ajustes"]["sagas_fora"]], [301])
                pg.go_back()
                pg.wait_for_function("() => !document.querySelector('.folha')")
                self.assertEqual(self.nomes(pg), ["Torre do Relógio 3"])
                # e volta pelas Opções
                pg.click("[data-v=mais] >> visible=true")
                pg.click("#app [data-a=ir-config]")
                pg.click("[data-a=aba][data-v=opcoes]")
                pg.wait_for_selector("#sai [data-a=saga-voltar]")
                pg.locator("#sai [data-a=saga-voltar]").scroll_into_view_if_needed()
                self.padrao(pg, "as sagas sem acompanhar")
                self.foto(pg, f"voltar-{largura}-{tema}")
                pg.click("#sai [data-a=saga-voltar]")
                pg.wait_for_function("() => !document.querySelector('#sai [data-a=saga-voltar]')")
                self.assertEqual(S.ler()["ajustes"]["sagas_fora"], [])
                pg.close()

    def test_sem_guardar_o_que_foi_concluido_nao_ha_o_que_acompanhar(self):
        self.lista(sagas=True, historico=False)
        pg = self.abrir(390, "light")
        pg.click("[data-v=mais] >> visible=true")
        pg.click("#app [data-a=ir-config]")
        pg.click("[data-a=aba][data-v=opcoes]")
        pg.wait_for_selector("#sai")
        self.assertEqual(pg.locator("#sai [data-k=sagas]").count(), 0)
        S.mudar_ajustes({"historico": True})
        pg.close()


if __name__ == "__main__":
    unittest.main()
