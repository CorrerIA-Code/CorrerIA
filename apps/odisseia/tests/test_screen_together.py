"""OdisseIA 0.94.0, no navegador: a Ana e o Beto, cada um no seu celular, com os mesmos títulos na mesma ordem, até o primeiro que os dois querem. A
casa é inventada e o hoje é 24/11/2026."""
import unittest
import unittest.mock as mock

from tests import test_screen as T, test_screen_ticket as I, test_screen_more as M
from tests.support import S

ANA, BETO, CARLA = "person.ana", "person.beto", "person.carla"
FOLKS = [{"id": ANA, "nome": "Ana Souza", "usuario": "u-ana", "em_casa": True}, {"id": BETO, "nome": "Beto", "usuario": "u-beto", "em_casa": True},
         {"id": CARLA, "nome": "Carla", "usuario": "u-carla", "em_casa": False}, {"id": "person.davi", "nome": "Davi", "usuario": "", "em_casa": True}]
CUT = """() => { const f = document.querySelector('.page-sheet') || document.querySelector('#juntos'); return [f.scrollWidth - f.clientWidth,
  [...f.querySelectorAll('button, .together-says *')].filter(b => b.offsetWidth && b.scrollWidth > b.clientWidth + 1).map(b => b.textContent.trim())]; }"""


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class TogetherSession(unittest.TestCase):
    setUpClass = classmethod(T.TestScreen.setUpClass.__func__)
    tearDownClass = classmethod(T.TestScreen.tearDownClass.__func__)
    setUp = I.Ticket.setUp
    home = I.Ticket.home
    base_open = M.More.open_
    saw = M.More.saw
    default_value = T.TestScreen.default_value

    def open_(self, who, width=390, theme_name="light"):
        return self.base_open(width, theme_name, lambda pg: pg.set_extra_http_headers({"X-Remote-User-Id": "u-" + who}))

    def item_list(self, folks=FOLKS, n=4, **more):
        S.TOGETHER.s = None
        self.addCleanup(setattr, S.TOGETHER, "s", None)
        p = mock.patch.object(S, "people_list", return_value=folks)
        p.start()
        self.addCleanup(p.stop)
        names = ["Rio Lua", "Vale Cinza", "O barco que ninguém viu chegar no inverno passado", "Farol"]
        self.home(*[I.movie(i + 1, names[i], duracao=100 + i, ano=2020 + i, generos=["Drama", "Aventura"], quem=[], onde={"assinatura": ["Lume Vídeo"]},
                            sinopse="Uma família inventada passa o verão numa ilha e descobre um farol que ninguém acende há vinte anos.") for i in range(n)], quem=True, **more)

    def name(self, pg):
        return pg.inner_text(".page-sheet .lucky-name")

    def fits(self, pg, where):
        for _ in range(20):  # num computador lento, os botões se ajeitam um pouco depois
            if pg.evaluate(CUT) == [0, []]:
                return
            pg.wait_for_timeout(100)
        self.assertEqual(pg.evaluate(CUT), [0, []], where)

    def test_ana_e_beto_ate_o_primeiro_que_os_dois_querem(self):
        for width, theme_name in ((390, "light"), (320, "dark"), (1280, "light")):
            with self.subTest(largura=width):
                self.item_list()
                ana = self.open_("ana", width, theme_name)
                self.assertEqual(ana.locator("#juntos").count(), 0)
                ana.click("#quero [data-a=sorteio]")
                ana.locator(".page-sheet [data-a=juntos]").scroll_into_view_if_needed()
                self.photo(ana, f"sorteio-{width}")
                ana.click(".page-sheet [data-a=juntos]")
                ana.wait_for_selector(".page-sheet [data-a=juntos-comecar]")
                self.assertEqual(ana.evaluate("() => [...document.querySelectorAll('.page-sheet .choice')].map(b => [b.innerText.trim(), b.classList.contains('on')])"), [["Beto", True], ["Carla", False]], "só quem tem login; de início, quem está em casa")
                self.assertEqual(ana.inner_text(".page-sheet .help-text"), "4 títulos do Quero ver, um por vez. Beto recebe um aviso no celular.")
                self.default_value(ana, "Escolher juntos, com quem")
                self.photo(ana, f"quem-{width}")
                with mock.patch.object(S, "together_call") as call_fn:
                    ana.click("[data-a=juntos-comecar]")
                    ana.wait_for_selector("[data-a=juntos-voto]")
                call_fn.assert_called_once_with(ANA, [BETO])
                self.assertEqual(ana.inner_text(".page-sheet .together-says").replace("\n", " "), "1 de 4 Beto: não começou")
                self.default_value(ana, "Escolher juntos, votando")
                self.fits(ana, "votando")
                self.photo(ana, f"voto-{width}")

                beto = self.open_("beto", width, theme_name)
                beto.wait_for_selector("#juntos")
                self.assertEqual(beto.inner_text("#juntos .lead"), "Ana chamou você para escolher o que ver.")
                self.assertEqual(beto.inner_text(".side-badge >> visible=true"), "1")
                self.fits(beto, "o cartão do Agora")
                self.photo(beto, f"agora-{width}")
                beto.click("#juntos [data-a=juntos]")
                order = [self.name(ana)]
                self.assertEqual(self.name(beto), order[0], "os mesmos, na mesma ordem")
                # Ana: não, sim, sim, não. Beto: sim, não, sim
                for v in ("nao", "sim", "sim", "nao"):
                    ana.click(f"[data-a=juntos-voto][data-v={v}]")
                    ana.wait_for_function("a => { const n = document.querySelector('.page-sheet .lucky-name'); return !n || n.innerText !== a; }", arg=order[-1])
                    if ana.locator(".page-sheet .lucky-name").count():
                        order.append(self.name(ana))
                self.assertEqual(ana.inner_text(".page-sheet .together-says"), "Falta quem não terminou")
                self.assertEqual(ana.inner_text(".page-sheet .together-others"), "Beto: não começou")
                self.photo(ana, f"espera-{width}")
                self.assertEqual(ana.locator(".side-badge >> visible=true").count(), 0, "nada espera a Ana")
                for i, v in enumerate(("sim", "nao", "sim")):
                    beto.wait_for_function("n => document.querySelector('.page-sheet .lucky-name').innerText === n", arg=order[i])
                    beto.click(f"[data-a=juntos-voto][data-v={v}]")
                for pg in (beto, ana):  # na Ana, sozinho, pela conferência de 2 em 2 segundos
                    pg.wait_for_selector(".page-sheet .together-says:has-text('Todos querem ver')")
                    self.assertEqual(self.name(pg), order[2])
                self.default_value(ana, "o resultado")
                self.fits(ana, "o resultado")
                self.photo(ana, f"achou-{width}")
                ana.click(".page-sheet [data-a=abrir-sorteado]")
                ana.wait_for_selector(".page-sheet [data-a=sit]")
                ana.keyboard.press("Escape")
                ana.wait_for_selector(".page-sheet .together-says")
                ana.keyboard.press("Escape")
                ana.wait_for_selector(".page-sheet .lucky-name")  # a do O que ver hoje, embaixo
                ana.keyboard.press("Escape")
                ana.wait_for_selector("#juntos .lead")
                self.assertEqual(ana.inner_text("#juntos .lead"), f"Todos querem ver {order[2]}.")
                self.assertEqual(ana.locator(".side-badge >> visible=true").count(), 0, "o resultado já foi visto aqui")
                ana.click("#juntos [data-a=juntos-sair]")
                ana.wait_for_selector("#juntos", state="detached")
                beto.click("[data-a=juntos-seguir]")
                beto.wait_for_selector("[data-a=juntos-voto]")
                self.assertEqual((self.name(beto), beto.inner_text(".page-sheet .together-says span")), (order[3], "3 de 3"))

    def photo(self, pg, name):
        import os
        if os.environ.get("ODISSEIA_FOTOS"):
            pg.wait_for_timeout(350)
            pg.screenshot(path=os.path.join(os.environ["ODISSEIA_FOTOS"], f"juntos-{name}.png"))

    def test_mudar_a_resposta_o_mais_votado_e_o_fim(self):
        self.item_list(n=2)
        S.TOGETHER.start(BETO, [ANA], ["t0000f001", "t0000f002"], [ANA, BETO], {"t0000f001", "t0000f002"})
        ana = self.open_("ana")
        ana.click("#juntos [data-a=juntos]")
        ana.click("[data-a=juntos-voto][data-v=nao]")
        ana.wait_for_selector(".page-sheet .lucky-name:has-text('Vale Cinza')")
        ana.click("[data-a=juntos-voltar]")
        ana.wait_for_selector(".page-sheet .lucky-name:has-text('Rio Lua')")
        self.assertEqual(ana.locator("[data-a=juntos-voltar]").count(), 0)
        ana.click("[data-a=juntos-voto][data-v=sim]")
        ana.wait_for_selector(".page-sheet .lucky-name:has-text('Vale Cinza')")
        ana.click("[data-a=juntos-voto][data-v=nao]")
        ana.click("[data-a=juntos-fechar]")
        ana.wait_for_selector(".page-sheet .together-says:has-text('O mais votado: 1 de 2 quer ver')")
        self.assertEqual(self.name(ana), "Rio Lua")
        ana.click("[data-a=juntos-seguir]")
        ana.wait_for_selector("[data-a=juntos-fechar]")
        S.TOGETHER.vote(BETO, "t0000f001", False, {"t0000f001", "t0000f002"})
        ana.wait_for_selector(".page-sheet .together-others:has-text('Beto: 1 de 2')")
        S.TOGETHER.leave(BETO, {"t0000f001", "t0000f002"})
        ana.wait_for_selector(".page-sheet .empty-text:has-text('A escolha terminou.')")
        ana.keyboard.press("Escape")
        ana.wait_for_selector("#juntos", state="detached")

    def test_ninguem_quis_e_o_cartao_no_meio(self):
        self.item_list(n=2)
        ids = ["t0000f001", "t0000f002"]
        S.TOGETHER.start(ANA, [BETO], ids, [ANA, BETO], set(ids))
        ana = self.open_("ana")
        self.assertEqual(ana.inner_text("#juntos .lead"), "A sua escolha está aberta.")
        S.TOGETHER.vote(ANA, ids[0], False, set(ids))
        ana.reload()
        self.assertEqual(ana.inner_text("#juntos .lead"), "Falta 1 título para você.")
        S.TOGETHER.vote(ANA, ids[1], False, set(ids))
        ana.reload()
        self.assertEqual(ana.inner_text("#juntos .lead"), "Você respondeu tudo. Falta quem não terminou.")
        for i in ids:
            S.TOGETHER.vote(BETO, i, False, set(ids))
        ana.reload()
        self.assertEqual(ana.inner_text("#juntos .lead"), "Ninguém quis ver nenhum deles.")
        ana.click("#juntos [data-a=juntos]")
        self.assertEqual(ana.inner_text(".page-sheet .together-says"), "Ninguém quis ver nenhum deles")
        self.assertEqual(ana.locator(".dialog-footer button").count(), 0)

    def test_quem_pode_e_o_que_serve(self):
        self.item_list(folks=[dict(FOLKS[0]), dict(FOLKS[1], usuario="")])
        pg = self.open_("ana")
        pg.click("#quero [data-a=sorteio]")
        pg.wait_for_selector(".page-sheet .lucky-name")
        self.assertEqual(pg.locator(".page-sheet [data-a=juntos]").count(), 0, "só a Ana tem login")
        self.item_list(folks=FOLKS[:3])
        d = S.read()
        for t in d["titulos"][:3]:
            t["quem"] = [ANA, BETO]
        S.save_titles(d)
        pg = self.open_("ana")
        pg.click("#quero [data-a=sorteio]")
        pg.click(".page-sheet [data-a=juntos]")
        pg.click("[data-a=juntos-quem]:has-text('Carla')")
        self.assertEqual(pg.inner_text(".page-sheet .empty-text"), "Poucos títulos servem a todos. Volte e mude o tempo, a idade ou quem vai ver.")
        self.assertTrue(pg.is_disabled("[data-a=juntos-comecar]"))
        pg.click("[data-a=juntos-quem]:has-text('Carla')")
        pg.click("[data-a=juntos-quem]:has-text('Beto')")
        self.assertEqual(pg.inner_text(".page-sheet .empty-text"), "Escolha com quem você vai escolher.")
        pg.click("[data-a=juntos-quem]:has-text('Beto')")
        S.TOGETHER.start(CARLA, [BETO], ["t0000f001", "t0000f002"], [CARLA, BETO], {"t0000f001", "t0000f002"})
        pg.click("[data-a=juntos-comecar]")
        self.saw(pg, "Outras pessoas estão escolhendo agora. Espere elas terminarem.")
        self.assertTrue(pg.is_visible("[data-a=juntos-comecar]"), "a janela fica")

    def test_o_toque_no_aviso(self):
        """O Home Assistant diz /juntos na mensagem de sempre: o app abre a escolha, ou diz que terminou."""
        self.item_list()
        ids = ["t0000f001", "t0000f002"]
        S.TOGETHER.start(BETO, [ANA], ids, [ANA, BETO], set(ids))
        pg = self.open_("ana")
        pg.route("**/capa-de-fora", lambda r: r.fulfill(content_type="text/html", body=f'<iframe src="{self.base}/" style="width:390px;height:760px"></iframe>'))
        pg.goto(self.base + "/capa-de-fora")
        fr = pg.frame_locator("iframe")
        fr.locator("#juntos").wait_for()
        send = lambda p: pg.evaluate("p => frames[0].postMessage({ type: 'home-assistant/properties', route: { path: p } }, '*')", p)
        send("/juntos")
        fr.locator(".page-sheet [data-a=juntos-voto]").first.wait_for()
        S.TOGETHER.s = None
        send("/mais")
        send("/juntos")
        fr.locator("#toast:has-text('A escolha terminou.')").wait_for()


if __name__ == "__main__":
    unittest.main()
