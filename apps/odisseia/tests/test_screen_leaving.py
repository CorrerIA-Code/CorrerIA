"""OdisseIA 0.96.0, no navegador: a chave do Movie of the Night em Integrações, a chave do aviso nas Opções, o «sai em 5 dias» na capa, na linha e na
ficha, e O que ver hoje, que começa pelo que sai. O serviço é de mentira e a casa é inventada (Ana e Beto). Com ODISSEIA_FOTOS, as capturas vão
para a pasta."""
import os
import unittest
import unittest.mock as mock

from tests import test_leaving as D, test_screen as T, test_screen_ticket as I, test_screen_more as M
from tests.support import S
from tests.test_screen_streaming_services import onde

CHAVE = D.CHAVE


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class Saidas(unittest.TestCase):
    setUpClass = classmethod(T.TestTela.setUpClass.__func__)
    tearDownClass = classmethod(T.TestTela.tearDownClass.__func__)
    casa = I.Ingresso.casa
    abrir = M.Mais.abrir
    padrao = T.TestTela.padrao

    def setUp(self):
        I.Ingresso.setUp(self)
        self.api = D.Falso()
        self.addCleanup(self.api.fim)
        p = mock.patch.object(S, "MOTN_API", self.api.url)
        p.start()
        self.addCleanup(p.stop)
        self.sem_nada()
        self.addCleanup(self.sem_nada)

    @staticmethod
    def sem_nada():
        S.salvar_saidas({"chave": ""})
        if os.path.exists(S.SAIDAS_ARQ):
            os.remove(S.SAIDAS_ARQ)

    def lista(self, **ajustes):
        self.casa(I.filme(1, "Rio Lua", tmdb=101, onde=onde("Netflix")), I.filme(2, "Vale Cinza", tmdb=102, onde=onde("HBO Max")), I.serie(1, "Mar Alto e a Cidade das Luzes Apagadas", tmdb=202, onde=onde("HBO Max")),
                  I.jogo(1, "Ilha Azul"), **dict({"servicos": {"Netflix": True, "HBO Max": True}, "quem": True, "ser_saida": False, "ser_aviso": False, "ser_para": []}, **ajustes))
        self.api.paginas = [([D.muda(1, "netflix", "2026-11-29"), D.muda(2, "hbo", "2026-12-20")], {"1": {"tmdbId": "movie/101"}, "2": {"tmdbId": "tv/202"}})]

    def aba(self, pg, nome):
        pg.click("[data-v=mais] >> visible=true")
        pg.click("#app [data-a=ir-config]")
        pg.click(f"[data-a=aba][data-v={nome}]")

    def foto(self, pg, nome):
        if os.environ.get("ODISSEIA_FOTOS"):
            pg.wait_for_timeout(350)
            pg.screenshot(path=os.path.join(os.environ["ODISSEIA_FOTOS"], f"saidas-{nome}.png"))

    def le(self):
        S.safe_files.gravar(S.SEGREDOS_ARQ, S.json.dumps(dict(S.segredos(), movie_of_the_night=CHAVE)), 0o600)
        S.saidas_atualizar()

    def test_a_chave_em_integracoes_e_o_aviso_nas_opcoes(self):
        for largura, tema in ((320, "dark"), (390, "light"), (1280, "light")):
            with self.subTest(largura=largura):
                self.sem_nada()
                self.lista()
                pg = self.abrir(largura, tema)
                self.aba(pg, "opcoes")
                pg.wait_for_selector("#streamings")
                self.assertEqual(pg.locator("#streamings .sw").count(), 1, "sem a chave, o Avisar antes de sair não aparece")
                pg.click("[data-a=aba][data-v=integracoes]")
                pg.wait_for_selector("#saidas")
                pg.eval_on_selector("#saidas", "e => e.scrollIntoView({ block: 'center' })")
                self.foto(pg, f"chave-{largura}")
                pg.click("[data-a=saidas-salvar]")
                pg.wait_for_selector("#toast:has-text('Cole a chave')")
                pg.fill("#f-saidas", "curta")
                pg.click("[data-a=saidas-salvar]")
                pg.wait_for_selector("#toast:has-text('não parece do Movie of the Night')")
                pg.fill("#f-saidas", CHAVE)
                pg.click("[data-a=saidas-salvar]")
                pg.wait_for_selector("#saidas .status")
                pg.wait_for_selector("#saidas .status:has-text('2 títulos da lista vão sair')")
                self.assertIn("Chave ••••0001", pg.inner_text("#saidas .status"))
                self.assertNotIn(CHAVE, pg.content())
                self.padrao(pg, "a chave do Movie of the Night")
                pg.eval_on_selector("#saidas", "e => e.scrollIntoView({ block: 'center' })")
                self.foto(pg, f"pronta-{largura}")
                pg.click("[data-a=saidas-trocar]")
                pg.wait_for_selector("#f-saidas")
                self.padrao(pg, "trocar a chave")
                pg.click("[data-a=saidas-cancelar]")
                pg.wait_for_selector("[data-a=saidas-trocar]")
                pg.click("[data-a=aba][data-v=opcoes]")
                pg.wait_for_selector("#streamings [data-k=ser_saida]")
                pg.click("#streamings [data-k=ser_saida]")
                pg.wait_for_selector("#streamings #ser-hora")
                self.assertTrue(S.ler()["ajustes"]["ser_saida"])
                pg.locator("#streamings [data-k=ser_saida]").scroll_into_view_if_needed()
                self.padrao(pg, "o Avisar antes de sair")
                self.foto(pg, f"opcoes-{largura}")
                pg.click("[data-a=aba][data-v=integracoes]")
                pg.click("[data-a=saidas-apagar]")
                pg.wait_for_selector("#f-saidas")
                self.assertEqual((S.estado_saidas()["chave"], pg.locator(".t-sai").count()), (False, 0))
                pg.close()

    def test_na_lista_na_ficha_e_no_que_ver_hoje(self):
        for largura, tema in ((320, "dark"), (390, "light"), (1280, "light")):
            with self.subTest(largura=largura):
                self.lista(quem=False)
                self.le()
                pg = self.abrir(largura, tema)
                pg.click("[data-v=buscar] >> visible=true")
                pg.wait_for_selector("#resultado :is(.tit, .cz)")
                diz = pg.evaluate("() => [...document.querySelectorAll('#resultado :is(.tit, .cz)')].map(x => [x.querySelector('.t-g b, .cz-nome').textContent.trim(), (x.querySelector('.t-sai') || { innerText: '' }).innerText.trim()])")
                self.assertEqual(dict(diz), {"Rio Lua": "Netflix: sai em 5 dias", "Vale Cinza": "", "Mar Alto e a Cidade das Luzes Apagadas": "HBO Max: sai em 26 dias", "Ilha Azul": ""})
                self.padrao(pg, "a lista com o que sai")
                self.foto(pg, f"capas-{largura}")
                pg.click("#resultado :is(.tit, .cz):has-text('Rio Lua')")
                pg.wait_for_selector(".folha .t-sai")
                self.assertEqual(pg.inner_text(".folha .t-sai").strip(), "Netflix: sai em 5 dias, 29/11/2026")
                self.padrao(pg, "a ficha com o que sai")
                self.foto(pg, f"ficha-{largura}")
                pg.go_back()
                pg.click("[data-v=agora] >> visible=true")
                self.foto(pg, f"agora-{largura}")
                pg.click("#quero [data-a=sorteio]")
                pg.wait_for_selector(".folha .sorte-nome")
                self.assertEqual((pg.inner_text(".folha .sorte-nome"), pg.inner_text(".folha .t-sai").strip()), ("Rio Lua", "Netflix: sai em 5 dias"), "o que sai nesta semana vem antes")
                self.padrao(pg, "o que ver hoje com o que sai")
                self.foto(pg, f"sorteio-{largura}")
                pg.click("[data-a=sorte-outro]")
                self.assertNotEqual(pg.inner_text(".folha .sorte-nome"), "Rio Lua")
                pg.close()


if __name__ == "__main__":
    unittest.main()
