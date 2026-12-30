"""Na tela: o tipo desligado em O que controlar some das perguntas prontas, do Falar, do Colar mensagem, dos passos de importar, dos cartões do TMDB e da OMDb,
das Tabelas e do limite do Google Books, no celular e no computador; a IA, a Steam e o CorrerIA desligados somem dos textos. Ligado de novo, volta. Tudo inventado."""
import json
import unittest

from tests import test_screen as T, test_screen_books as TB
from tests.support import S

KINDS = {"filme": True, "serie": True, "jogo": True, "livro": True}
FAKE_MIC = """navigator.mediaDevices.getUserMedia = async () => {
  const ac = new AudioContext(), o = ac.createOscillator(), d = ac.createMediaStreamDestination();
  o.connect(d); o.start(); return d.stream; };"""


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class OptionsOff(unittest.TestCase):
    setUpClass = classmethod(T.TestScreen.setUpClass.__func__)
    tearDownClass = classmethod(T.TestScreen.tearDownClass.__func__)
    setUp = T.TestScreen.setUp
    open_ = TB.Books.open_

    def kinds(self, *off, **options):
        d = S.read()
        d["ajustes"]["tipos"] = {k: k not in off for k in KINDS}
        d["ajustes"].update(options)
        S.save_titles(d)

    def each_width(self, check):
        for width in (390, 1280):
            with self.subTest(width=width):
                check(width)

    def questions(self, width):
        pg = self.open_(width)
        pg.click("#app .chat-top")
        shown = pg.locator(".page-sheet .conv-ideas button").all_inner_texts()
        pg.click(".page-sheet [data-a=perg-editar]")
        pg.wait_for_selector(".page-sheet .question-ed")
        more = pg.locator(".page-sheet .question-template").all_inner_texts()
        pg.close()
        return [t.strip() for t in shown], [t.strip() for t in more]

    def test_as_perguntas_prontas(self):
        def check(width):
            self.kinds()
            everything = self.questions(width)
            self.assertEqual((len(everything[0]), "Me sugere um filme da nossa lista" in everything[0]), (6, True))
            for off, words in (("filme", ("filme", "cinemas")), ("serie", ("série", "episódio")), ("jogo", ("jogo",)), ("livro", ("livro", "lendo", "páginas"))):
                self.kinds(off)
                shown, more = self.questions(width)
                self.assertEqual([q for q in shown + more if any(w in q.lower() for w in words)], [], off)
                self.assertEqual(len(shown), 6, "outra toma o lugar da que saiu")
            self.kinds("filme", "serie")
            self.assertEqual([q for q in sum(self.questions(width), []) if any(w in q for w in ("ver", "viu", "vi?", "assistir", "streaming", "vendo"))], [], "só jogos e livros")
            self.kinds()
            self.assertEqual(self.questions(width), everything, "ligados de novo, voltam")
        self.each_width(check)

    def test_a_pergunta_das_pessoas_e_a_de_importar(self):
        each, imports = "O que cada pessoa está vendo?", "Como faço para importar o que já vi?"
        for options, there in (({"quem": True, "historico": True}, [True, True]), ({"quem": False, "historico": False}, [False, False])):
            self.kinds(**options)
            all_of_them = sum(self.questions(390), [])
            self.assertEqual([each in all_of_them, imports in all_of_them], there, options)

    def test_o_falar_e_o_colar_mensagem(self):
        def check(width):
            for off, name, kinds in (((), "Diga o nome do filme, da série, do jogo ou do livro e toque em Pronto.", "filmes, séries, jogos ou livros"),
                                     (("filme", "livro"), "Diga o nome da série ou do jogo e toque em Pronto.", "séries ou jogos"), (("filme", "serie", "jogo"), "Diga o nome do livro e toque em Pronto.", "livros")):
                self.kinds(*off)
                pg = self.open_(width, before=lambda p: p.add_init_script(FAKE_MIC))
                pg.click("#app .mic-top")
                pg.wait_for_selector(".page-sheet .speech-state >> text=Ouvindo")
                self.assertEqual(pg.inner_text(".page-sheet .speech-tip"), name)
                pg.click(".page-sheet [data-a=fechar]")
                pg.wait_for_selector(".page-sheet", state="detached")
                pg.click("#app .add-top >> visible=true" if width > 1000 else "#nav .add")
                pg.click(".page-sheet [data-a=add-colar]")
                pg.wait_for_selector("#add-colar-txt")
                self.assertIn(f"Cole uma mensagem com {kinds}. A IA acha os títulos.", pg.inner_text(".page-sheet"))
                pg.close()
        self.each_width(check)

    def settings_tab(self, width, tab, waits):
        pg = self.open_(width)
        pg.evaluate("t => localStorage.setItem('odisseia-aba', t)", tab)
        pg.reload()
        pg.click("[data-v=mais] >> visible=true")
        pg.click("#app [data-a=ir-config]")
        pg.wait_for_selector(waits)
        return pg

    def test_os_passos_de_importar_e_o_tmdb(self):
        def check(width):
            for off, both, title in (((), ("as séries e os filmes", "os filmes e as séries"), ("Filmes e séries (TMDB)", "Notas dos filmes e das séries (OMDb)")), (("filme",), ("as séries",) * 2, ("Séries (TMDB)", "Notas das séries (OMDb)")),
                                     (("serie",), ("os filmes",) * 2, ("Filmes (TMDB)", "Notas dos filmes (OMDb)"))):
                self.kinds(*off)
                pg = self.settings_tab(width, "dados", "#assistidos")
                pg.click("#assistidos [data-v=disney]")
                self.assertIn(f"Abra {both[0]} que já viu.", pg.inner_text(".page-sheet"))
                pg.close()
                pg = self.settings_tab(width, "integracoes", "#tmdb")
                self.assertIn(f"o OdisseIA acha {both[1]}, as capas e onde assistir.", pg.inner_text("#tmdb"))
                self.assertEqual((pg.inner_text("#tmdb h2"), pg.inner_text("#omdb h2")), title)
                pg.close()
        self.each_width(check)

    def test_sem_os_filmes_e_sem_as_series(self):
        """As duas desligadas juntas: nada do TMDB, da OMDb nem dos streamings nas Integrações."""
        self.kinds("filme", "serie")
        pg = self.settings_tab(390, "integracoes", "#igdb")
        self.assertEqual(pg.locator("#tmdb, #omdb").count(), 0)
        self.assertNotRegex(pg.inner_text("#app"), r"TMDB|OMDb|[Ff]ilme|[Ss]érie")
        pg.close()

    def test_o_comeco_so_fala_dos_tipos_ligados(self):
        for off, sentence in (((), "o OdisseIA achar os filmes, as séries e os jogos."), (("filme",), "o OdisseIA achar as séries e os jogos."), (("serie", "jogo"), "o OdisseIA achar os filmes.")):
            self.kinds(*off)
            pg = self.open_(390, before=self.no_accounts)
            pg.wait_for_selector("#comeco")
            self.assertIn(sentence, pg.inner_text("#comeco"), off)
            pg.close()

    @staticmethod
    def no_accounts(pg):
        def answer(route):
            r = route.fetch()
            state = r.json()
            state.update(titulos=[], tmdb={"chave": False, "erro": "", "fim": ""}, igdb={"chave": False, "erro": "", "fim": ""})
            route.fulfill(response=r, body=json.dumps(state))
        pg.route("**/api/estado*", answer)

    def test_as_tabelas_e_a_memoria_em_dados(self):
        names = {"livro": {"Entrada na Amazon, para o Kindle", "Limites do Google"}, "jogo": {"Entrada nas lojas de jogos", "Lojas dos jogos grátis"}, "tv": {"Limite da OMDb", "Classificação indicativa", "Streamings do Brasil"}}
        everything = set().union(*names.values())
        for off, gone in (((), set()), (("jogo",), names["jogo"]), (("livro",), names["livro"]), (("filme",), set()), (("filme", "serie"), names["tv"])):
            self.kinds(*off, ia=off != ("jogo",))
            pg = self.settings_tab(390, "dados", "#tabelas .export-line")
            self.assertEqual(set(pg.locator("#tabelas .export-line b").all_inner_texts()), everything - gone, off)
            self.assertEqual("Memória da IA" in pg.inner_text("#onde"), off != ("jogo",), "a frase da Memória da IA segue a IA")
            pg.close()

    def test_o_menor_preco_sem_a_steam(self):
        for on, sentence in ((True, "dos jogos em Quero jogar e na lista de desejos da Steam."), (False, "dos jogos em Quero jogar."), (True, "dos jogos em Quero jogar e na lista de desejos da Steam.")):
            self.kinds(loja_steam=on)
            pg = self.settings_tab(390, "integracoes", "[data-k=precos]")
            self.assertIn(f"O menor preço de agora e o de todos os tempos {sentence}", pg.inner_text("#app"))
            pg.close()

    def test_o_cartao_ia_so_cita_o_correria_com_ele(self):
        for on, sentence in ((True, "Usa a IA do Home Assistant ou o Claude, o Gemini e o ChatGPT pelo CorrerIA."), (False, "Usa a IA do Home Assistant.")):
            for ai in (True, False):
                self.kinds(correria=on, ia=ai)
                pg = self.settings_tab(390, "integracoes", "#ia")
                self.assertEqual(pg.inner_text("#ia .lead >> nth=0"), sentence, (on, ai))
                pg.close()

    def test_o_limite_do_google_books_sai_dos_graficos_sem_os_livros(self):
        def with_quota(pg):
            def answer(route):
                r = route.fetch()
                state = r.json()
                state["gb"] = {"chave": True, "fim": "1234", "erro": "", "cota": {"usadas": 10, "limite": 1000, "restam": 990}}
                route.fulfill(response=r, body=json.dumps(state))
            pg.route("**/api/estado*", answer)
        S.add({"tipo": "filme", "tmdb": 103}, "person.ana")
        for off, cards in (((), 1), (("livro",), 0)):
            self.kinds(*off)
            pg = self.open_(before=with_quota)
            pg.click("[data-v=mais] >> visible=true")
            pg.click("#app [data-a=ir-graficos]")
            pg.wait_for_function("() => !document.querySelector('#app .skeleton')")
            pg.wait_for_timeout(300)
            self.assertEqual(pg.locator("#g-cotas").count(), cards, off)
            pg.close()


if __name__ == "__main__":
    unittest.main()
