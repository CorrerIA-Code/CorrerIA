"""OdisseIA 0.90.0, no navegador: Dados › Importar o que já vi: os passos de cada serviço, a pergunta da data, a procura com o Parar, a conferência
(Certos, Dúvidas e Não achei) e o Desfazer. O TMDB é de mentira e a casa é inventada (Ana e Beto)."""
import os
import threading
import unittest
import unittest.mock as mock

from tests import support, test_screen as T, test_screen_ticket as I, test_screen_more as M
from tests.support import S

from integrations import tmdb as TM

HISTORY = ('Title,Date\n"Mar de Estrelas: Temporada 1: À Deriva",21/11/2026\n"Mar de Estrelas: Temporada 1: A Partida",20/11/2026\nA Grande Viagem,25/12/2024\nThe Long Trip 2,24/12/2024\n'
             '"Casa no Morro: Temporada 1: Episódio 2",13/01/2024\n"Casa no Morro: Temporada 1: Episódio 1",12/01/2024\nFarol,11/01/2024\nTítulo que Ninguém Conhece,10/01/2024\n')
# A planilha que o already-seen.js baixa, com as colunas dele
SPREADSHEET = ('\ufeff"Título","Tipo","Temporada","Número do episódio","Episódio","Data"\r\n"Mar de Estrelas","Série","1","2","À Deriva","2026-11-21"\r\n'
            '"Mar de Estrelas","Série","1","1","A Partida","2026-11-20"\r\n"A Grande Viagem","Filme","","","","2024-12-25"\r\n')


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class Watched(unittest.TestCase):
    setUpClass = classmethod(T.TestScreen.setUpClass.__func__)
    tearDownClass = classmethod(T.TestScreen.tearDownClass.__func__)
    home = I.Ticket.home
    open_ = M.More.open_
    default_value = T.TestScreen.default_value

    def setUp(self):
        I.Ticket.setUp(self)
        S.store_key(support.KEY)
        S.SEARCH["p"] = None
        S.forget_import()
        self.addCleanup(S.SEARCH.update, p=None)
        self.addCleanup(S.forget_import)

    def data(self, width=390, theme_name="light"):
        pg = self.open_(width, theme_name)
        pg.evaluate("localStorage.setItem('odisseia-aba', 'dados')")
        pg.reload()
        pg.click("[data-v=mais] >> visible=true")
        pg.click("#app [data-a=ir-config]")
        pg.wait_for_selector("#exportar")
        return pg

    def file(self, pg, text, name="NetflixViewingHistory.csv"):
        with pg.expect_file_chooser() as f:
            pg.click(".page-sheet [data-a=ass-arquivo]")
        f.value.set_files({"name": name, "mimeType": "text/csv", "buffer": text.encode()})

    def names(self):
        return {t["nome"]: (t["situacao"], t.get("visto_em"), t.get("ep"), t["quem"]) for t in S.read()["titulos"]}

    def test_da_netflix_ate_o_desfazer(self):
        for width, theme_name in ((390, "light"), (320, "dark"), (1280, "light")):
            with self.subTest(largura=width):
                self.home(quem=True)
                pg = self.data(width, theme_name)
                self.assertEqual(pg.locator("#assistidos .choice").all_inner_texts(), ["Netflix", "Prime Video", "Disney+", "HBO Max", "Globoplay", "Apple TV", "Outro"])
                if width > 1000:
                    self.assertEqual(len({round(b["y"]) for b in (x.bounding_box() for x in pg.locator("#assistidos .choice").all())}), 2, "no computador, quatro e três")
                self.default_value(pg, "o cartão Importar o que já vi")
                pg.click("#assistidos [data-v=netflix]")
                self.assertEqual(pg.get_attribute(".page-sheet .instructions a", "href"), "https://www.netflix.com/settings/viewed")
                self.assertEqual(pg.locator(".page-sheet [data-a=ass-quem].on").all_inner_texts(), ["Ana"], "quem está usando já vem marcado")
                self.file(pg, HISTORY)
                pg.wait_for_selector(".page-sheet [data-a=ass-marcar]")
                self.assertEqual(pg.locator(".page-sheet [data-a=ass-aba]").all_inner_texts(), ["Certos 4", "Dúvidas 1", "Não achei 1"])
                row = pg.inner_text(".page-sheet .heading:has-text('Mar de Estrelas')").split("\n")
                self.assertEqual([x for x in row if x], ["Mar de Estrelas", "Série · 2023 · 21/11/2026", "Parou em T1 E2"])
                self.assertIn("Série inteira", pg.inner_text(".page-sheet .heading:has-text('Casa no Morro')"))
                self.assertEqual(pg.inner_text("[data-a=ass-gravar]"), "Importar 4 títulos")
                self.default_value(pg, "os Certos")
                pg.click(".page-sheet .heading:has-text('A Grande Viagem 2')")
                self.assertEqual(pg.inner_text("[data-a=ass-gravar]"), "Importar 3 títulos")
                pg.click("[data-a=ass-todos]")
                self.assertTrue(pg.is_disabled("[data-a=ass-gravar]"))
                pg.click("[data-a=ass-todos]")
                self.assertEqual(pg.inner_text("[data-a=ass-gravar]"), "Importar 4 títulos")
                pg.click(".page-sheet .heading:has-text('A Grande Viagem 2')")
                pg.click("[data-a=ass-aba][data-v=duvida]")
                pg.click("[data-a=ass-opcao]")
                self.assertEqual((pg.get_attribute("[data-a=ass-opcao]", "aria-pressed"), pg.inner_text("[data-a=ass-gravar]")), ("true", "Importar 4 títulos"))
                pg.click("[data-a=ass-opcao]")
                self.assertEqual(pg.inner_text("[data-a=ass-gravar]"), "Importar 3 títulos", "tocar de novo desmarca")
                pg.click("[data-a=ass-opcao]")
                self.default_value(pg, "as Dúvidas")
                pg.click("[data-a=ass-aba][data-v=nada]")
                pg.wait_for_selector(".page-sheet .mem-list li")
                self.assertIn("Título que Ninguém Conhece", pg.inner_text(".page-sheet .mem-list"))
                self.assertEqual(S.read()["titulos"], [], "nada entrou até aqui")
                pg.click("[data-a=ass-gravar]")
                pg.wait_for_selector(".page-sheet", state="detached")
                pg.wait_for_selector(".watched-last")
                self.assertIn("24/11/2026: 4 títulos entraram.", pg.inner_text(".watched-last"))
                n = self.names()
                self.assertEqual(n["Mar de Estrelas"], ("quero", None, 2, ["person.ana"]))
                self.assertEqual((n["Farol Distante"][:2], n["Casa no Morro"][:3]), (("visto", "2024-01-11"), ("visto", "2024-01-13", 2)))
                self.assertNotIn("A Grande Viagem 2", n)
                pg.click(".watched-last [data-a=conf]")
                self.assertIn("4 títulos saem da lista", pg.inner_text(".watched-last"))
                self.default_value(pg, "a pergunta do Desfazer")
                pg.click("[data-a=ass-desfazer]")
                pg.wait_for_selector(".watched-last", state="detached")
                self.assertEqual(self.names(), {})
                pg.close()

    def test_a_pergunta_da_data_e_o_erro(self):
        self.home(quem=False)
        pg = self.data()
        pg.click("#assistidos [data-v=netflix]")
        self.assertEqual(pg.locator(".page-sheet [data-a=ass-quem]").count(), 0, "sem o Marcar quem vê, não pergunta de quem é")
        self.file(pg, "<!doctype html><p>a página salva")
        pg.wait_for_selector(".page-sheet .status.error")
        self.assertIn("Não achei títulos neste arquivo", pg.inner_text(".page-sheet .status.error"))
        self.file(pg, "Title,Date\nA Grande Viagem,03/04/2024\n")
        pg.wait_for_selector("[data-a=ass-ordem]")
        self.assertEqual(pg.locator("[data-a=ass-ordem]").all_inner_texts(), ["3 de abril de 2024", "4 de março de 2024"])
        self.assertIn("03/04/2024", pg.inner_text(".page-sheet"))
        self.default_value(pg, "a pergunta da data")
        pg.click("[data-a=ass-ordem][data-v=dma]")
        pg.wait_for_selector("[data-a=ass-marcar]")
        self.assertIn("03/04/2024", pg.inner_text("[data-a=ass-marcar]"))
        pg.click(".dialog-footer [data-v=ass-cancelar]")
        pg.click(".dialog-footer [data-a=conf-nao]")
        pg.click(".dialog-footer [data-v=ass-cancelar]")
        pg.click(".dialog-footer [data-v=cancelar]")
        pg.wait_for_selector(".page-sheet .instructions")
        self.assertIsNone(S.SEARCH["p"])
        pg.close()

    def test_o_prime_e_a_lista_colada(self):
        d = self.home(I.movie(1, "A Grande Viagem", tmdb=101, situacao="visto"), I.movie(2, "Farol Distante", tmdb=103, situacao="visto", visto_em="2024-01-01"))
        del d
        pg = self.data()
        pg.click("#assistidos [data-v=prime]")
        self.assertEqual(pg.locator(".page-sheet a").evaluate_all("as => as.map(a => a.href)"), ["https://github.com/caret-collective/watch-history-exporter-for-amazon-prime-video", "https://www.primevideo.com/settings/watch-history"])
        self.default_value(pg, "os passos do Prime Video")
        self.assertEqual(pg.evaluate("document.activeElement.id"), "", "nada abre o teclado sozinho")
        pg.click("[data-a=ass-ler]")
        self.assertEqual(pg.get_attribute("#ass-texto", "aria-invalid"), "true")
        pg.fill("#ass-texto", "25 de dezembro de 2025\nMar de Estrelas - Temporada 1\nEpisódios assistidos\nEpisódio 3: O Sinal\nExcluir episódios do histórico de exibição\nA Grande Viagem\nFarol Distante\n")
        pg.click("[data-a=ass-ler]")
        pg.wait_for_selector("[data-a=ass-marcar]")
        self.assertEqual(pg.locator("[data-a=ass-aba]").count(), 0, "só os certos: sem as abas")
        self.assertIn("1 título já está na lista, sem nada a mudar.", pg.inner_text(".page-sheet"))
        self.assertIn("Na lista: ganha o dia", pg.inner_text(".page-sheet .heading:has-text('A Grande Viagem')"))
        self.assertIn("Parou em T1 E3", pg.inner_text(".page-sheet .heading:has-text('Mar de Estrelas')"))
        pg.click("[data-a=ass-gravar]")
        pg.wait_for_selector(".watched-last")
        self.assertIn("1 título entrou e 1 título da lista mudou.", pg.inner_text(".watched-last"))
        self.assertEqual(self.names()["A Grande Viagem"][1], "2025-12-25")
        pg.click("#assistidos [data-v=outro]")
        self.assertEqual(pg.input_value("#ass-texto"), "", "o texto de antes não fica")
        pg.close()

    def test_a_procura_segue_com_a_janela_fechada(self):
        self.home()
        release, n = threading.Event(), []

        def search_for(_s, name, kind=""):
            n.append(name)
            if len(n) > 70:
                release.wait(30)
            return [{"tmdb": len(n) + 1000, "tipo": "filme", "nome": name, "original": name, "ano": 2020, "capa": "", "votos": 5}]
        with mock.patch.object(TM.TMDB, "search_for", search_for):
            pg = self.data()
            pg.click("#assistidos [data-v=outro]")
            pg.fill("#ass-texto", "\n".join(f"Cidade {i}" for i in range(100)))
            pg.click("[data-a=ass-ler]")
            pg.wait_for_selector(".page-sheet [role=progressbar]")
            self.default_value(pg, "a procura")
            pg.click(".page-sheet [data-a=fechar] >> nth=-1")
            pg.wait_for_selector(".page-sheet", state="detached")
            self.assertRegex(pg.inner_text("#assistidos .status"), r"Procurando… \d+ de 100")
            pg.click("#assistidos [data-a=ass-abrir]")
            pg.click("[data-a=ass-ir][data-v=parar]")
            pg.wait_for_selector("[data-a=ass-ir][data-v=continuar]")
            self.assertRegex(pg.inner_text(".page-sheet .status"), r"Parei em \d+ de 100\.")
            release.set()
            pg.click("[data-a=ass-ir][data-v=continuar]")
            pg.wait_for_selector("[data-a=ass-gravar]:has-text('100 títulos')", timeout=20000)
            pg.wait_for_selector("[data-a=ass-mais]")
            self.assertEqual((pg.locator("[data-a=ass-marcar]").count(), pg.inner_text("[data-a=ass-mais]"), pg.inner_text("[data-a=ass-gravar]")), (60, "Ver mais (40)", "Importar 100 títulos"))
            pg.click("[data-a=ass-mais]")
            pg.wait_for_function("() => document.querySelectorAll('[data-a=ass-marcar]').length === 100")
            # sem o TMDB na hora de guardar: nada entra, e a tela diz
            with mock.patch.object(TM.TMDB, "details", side_effect=TM.TmdbError("Não consegui falar com o TMDB agora.")):
                pg.click("[data-a=ass-gravar]")
                pg.wait_for_selector(".page-sheet .status.error")
            self.assertEqual((pg.inner_text(".page-sheet .status.error"), self.names()), ("Não consegui falar com o TMDB agora.", {}))
            pg.close()

    def test_quando_o_cartao_aparece(self):
        self.home()
        S.store_key("")
        pg = self.data()
        self.assertIn("Falta a chave do TMDB.", pg.inner_text("#assistidos"))
        self.assertEqual(pg.locator("#assistidos .choice").count(), 0)
        pg.close()
        self.home(historico=False)
        pg = self.data()
        self.assertEqual(pg.locator("#assistidos").count(), 0, "sem guardar o que foi concluído, não há onde pôr")
        pg.close()
        self.home(tipos={"filme": False, "serie": False, "jogo": True, "livro": True})
        pg = self.data()
        self.assertEqual(pg.locator("#assistidos").count(), 0)
        pg.close()

    def test_copiar_o_programa_e_trazer_a_planilha(self):
        """O Disney+, a HBO Max, o Globoplay e a Apple TV, com o Copiar o programa."""
        with open(os.path.join(S.WWW, "already-seen.js"), encoding="utf-8") as f:
            program = f.read()
        for width, theme_name in ((390, "light"), (320, "dark"), (1280, "light")):
            with self.subTest(largura=width):
                self.home(quem=True)
                pg = self.data(width, theme_name)
                if os.environ.get("FOTOS"):
                    pg.locator("#assistidos").screenshot(path=os.path.join(os.environ["FOTOS"], f"cartao-{width}.png"))
                pg.context.grant_permissions(["clipboard-read", "clipboard-write"])
                for source, name, where in (("disney", "do Disney+", "www.disneyplus.com"), ("globoplay", "do Globoplay", "globoplay.globo.com"), ("apple", "da Apple TV", "tv.apple.com"),
                                          ("hbo", "da HBO Max", "play.hbomax.com")):
                    pg.click(f"#assistidos [data-v={source}]")
                    self.assertIn(f"Importar {name}", pg.inner_text(".page-sheet"))
                    self.assertEqual(pg.get_attribute(".page-sheet .instructions a", "href"), f"https://{where}/")
                    if source != "hbo":
                        pg.click(".page-sheet .close")
                self.default_value(pg, "os passos do programa")
                if os.environ.get("FOTOS"):
                    pg.wait_for_timeout(400)
                    pg.screenshot(path=os.path.join(os.environ["FOTOS"], f"passos-{width}.png"))
                # os dois na mesma medida: a janela pode estar subindo
                gap = pg.evaluate("() => document.querySelector('[data-a=ass-programa]').getBoundingClientRect().top - document.querySelector('.page-sheet .instructions-box').getBoundingClientRect().bottom")
                self.assertAlmostEqual(gap, 12, delta=1)
                pg.click("[data-a=ass-programa]")
                pg.wait_for_selector("text=Programa copiado. Cole no Console do site.")
                self.assertEqual(pg.evaluate("navigator.clipboard.readText()").replace("\r\n", "\n"), program)
                # no endereço sem https não há clipboard: vai pelo campo escondido
                pg.evaluate("() => { navigator.clipboard.writeText('nada'); Object.defineProperty(window, 'isSecureContext', { value: false }); }")
                pg.click("[data-a=ass-programa]")
                pg.wait_for_function("(n) => navigator.clipboard.readText().then((t) => t.replace(/\\r\\n/g, '\\n').length === n)", arg=len(program))
                self.assertEqual(pg.locator("body > textarea").count(), 0)
                self.file(pg, SPREADSHEET, "ja-vi-hbomax.csv")
                pg.wait_for_selector(".page-sheet [data-a=ass-marcar]")
                self.assertEqual(pg.inner_text("[data-a=ass-gravar]"), "Importar 2 títulos")
                pg.click("[data-a=ass-gravar]")
                pg.wait_for_selector("text=/HBO Max, .* entraram/")
                self.assertEqual({n: x[:3] for n, x in self.names().items() if n in ("Mar de Estrelas", "A Grande Viagem")}, {"Mar de Estrelas": ("quero", None, 2), "A Grande Viagem": ("visto", "2024-12-25", None)})
                S.forget_import()

    def test_sem_o_programa_avisa(self):
        self.home(quem=False)
        pg = self.data()
        pg.click("#assistidos [data-v=hbo]")
        pg.route("**/already-seen.js", lambda r: r.fulfill(status=503, body=""))
        pg.click("[data-a=ass-programa]")
        pg.wait_for_selector("text=Não consegui copiar o programa. Tente de novo.")


if __name__ == "__main__":
    unittest.main()
