"""CorrerIA na tela: em Conectados, o que cada IA leu nos últimos 7 dias, por app, e a chave do aviso de acesso estranho. Pessoas, IAs e números
inventados; CORRERIA_PRINTS=<pasta> guarda as fotos."""
import unittest
import unittest.mock as mock

from tests.test_screen_read_only_connections import Screen166
from tests.test_screen_last_backup import SCREEN_LIST, HomeUpToDate
from tests.test_screen_states import S

HAS_READ = [("gerencia", "GerencIA", "Contas a pagar", 6), ("gerencia", "GerencIA", "Saldo das contas", 3), ("gerencia", "GerencIA", "Lançamentos do mês", 1), ("cronologia", "CronologIA", "Agenda", 4),
       ("casa", "Home Assistant", "Estado da casa", 1)]


class FromScreen(Screen166):
    height, fits, photo = HomeUpToDate.height, HomeUpToDate.fits, HomeUpToDate.photo

    def setUp(self):
        super().setUp()
        S.save_config({"mcp": True, "acesso_aviso": False})
        S.ACCESSES.forget()
        S.AUT.forget_all()
        self.addCleanup(S.ACCESSES.forget)
        self.addCleanup(S.AUT.forget_all)
        self.addCleanup(S.save_config, {"acesso_aviso": False})
        self.folks = ["Ana"]
        says = lambda u: {"pessoas": [{"id": "person.ana", "nome": "Ana", "celular": True, "eu": True}], **({"urgente": self.folks} if S.load_config()["acesso_aviso"] else {})}  # noqa: E731
        p = mock.patch.object(S, "people_of_notice", says)
        p.start()
        self.addCleanup(p.stop)

    def two_of(self):
        S.AUT.forget_all()
        S.ACCESSES.forget()
        self.connect("Claude")
        self.connect("Gemini", view_only=True)
        self.ids = {c["nome"]: c["id"] for c in S.AUT.connections()}
        for app, name, title, n in HAS_READ:
            for _ in range(n):
                S.ACCESSES.has_read(self.ids["Claude"], {"id": f"{app}_{title}", "titulo": title, "app": {"app": app, "nome": name}})

    def in_tab(self, wid, alt, theme_name):
        self.open_(width=wid, height=alt)
        self.pg.emulate_media(color_scheme=theme_name)
        self.pg.evaluate("() => { const C = CORRERIA_TESTE; C.S.tela = 'opcoes'; C.S.aba = 'mcp'; C.render(); }")
        self.pg.wait_for_selector(".connection")


class TheConnected(FromScreen):
    def test_o_que_cada_uma_leu(self):
        for wid, alt, theme_name in SCREEN_LIST:
            with self.subTest(largura=wid):
                self.two_of()
                self.in_tab(wid, alt, theme_name)
                of_it = lambda name: f'.connection:has(b:text-is("{name}")) .was-read'  # noqa: E731
                self.assertEqual([self.text(of_it(n) + " summary") for n in ("Claude", "Gemini")], ["Leu nos últimos 7 dias (15)", "Leu nos últimos 7 dias (0)"])
                self.assertFalse(self.pg.locator(of_it("Claude") + " ul").is_visible(), "recolhido")
                self.pg.click(of_it("Claude") + " summary")
                self.pg.click(of_it("Gemini") + " summary")
                self.assertEqual([" ".join(t.split()) for t in self.pg.locator(of_it("Claude") + " li").all_inner_texts()],
                                 ["GerencIA Contas a pagar (6 vezes) · Saldo das contas (3 vezes) · Lançamentos do mês", "CronologIA Agenda (4 vezes)", "Home Assistant Estado da casa"])
                self.assertEqual(self.text(of_it("Gemini") + " li"), "Nada lido.")
                self.assertRegex(self.text(of_it("Claude") + " .tip-text"), r"^Contado desde \d\d/\d\d\.$")
                self.pg.evaluate("window.CORRERIA_TESTE.carregar()")  # a tela se atualiza sozinha: o aberto continua aberto
                self.did_load("api/estado")
                self.assertTrue(self.pg.locator(of_it("Claude") + " ul").is_visible())
                # a lista fica embaixo dos botões da conexão, na largura dela e com a mesma margem
                cx = self.pg.evaluate("""() => { const c = document.querySelector('.connection'), r = s => { const x = c.querySelector(s).getBoundingClientRect(); return [Math.round(x.left), Math.round(x.right), Math.round(x.top), Math.round(x.bottom)]; };
                    return [r('.was-read'), r('.mcp-allowed'), r('[data-a="mcp-desconectar"]')]; }""")
                self.assertEqual(cx[0][:2], cx[1][:2], cx)
                self.assertGreaterEqual(cx[0][2], max(cx[1][3], cx[2][3]), cx)
                self.contrast(".was-read summary", ".was-read li b", ".was-read li .t", ".was-read .tip-text")
                self.fits()
                self.pg.locator(".connection").first.scroll_into_view_if_needed()
                self.photo(f"177-leu-{wid}")

    def test_o_aviso(self):
        for wid, alt, theme_name in SCREEN_LIST:
            with self.subTest(largura=wid):
                S.save_config({"acesso_aviso": False})
                self.folks = ["Ana"]
                self.two_of()
                self.in_tab(wid, alt, theme_name)
                sw = '[data-a="mcp-avisar"]'
                self.assertEqual((self.pg.get_attribute(sw, "aria-checked"), self.pg.locator("#acesso-para").count()), ("false", 0), "de início, desligado")
                self.pg.click(sw)
                self.notice("Aviso de acesso estranho ligado")
                self.assertIs(S.load_config()["acesso_aviso"], True)
                self.pg.wait_for_selector("#acesso-para")
                self.assertEqual(self.text("#acesso-para"), "Chega para Ana.")
                self.contrast("#acesso-para")
                self.fits()
                self.pg.locator(sw).scroll_into_view_if_needed()
                self.photo(f"177-aviso-{wid}")
                self.folks = []
                self.pg.click(sw)
                self.notice("Aviso de acesso estranho desligado")
                self.pg.click(sw)
                self.pg.wait_for_function("(document.querySelector('#acesso-para') || {}).textContent === 'Quem administra está sem celular: ligue o celular à pessoa no Home Assistant.'")

    def test_quem_nao_administra_ve_e_nao_liga(self):
        self.two_of()
        home = """<!doctype html><home-assistant></home-assistant><iframe id="app" src="/"></iframe>
            <script>document.querySelector('home-assistant').hass = { user: { id: 'u-beto', is_admin: false } };</script>"""
        self.open_(waits=None, before=lambda pg: pg.route("**/casa-falsa.html", lambda r: r.fulfill(body=home, content_type="text/html")))
        self.pg.goto(self.url + "casa-falsa.html")
        fr = self.pg.frame_locator("#app")
        fr.locator('.header-bts [data-a="mais"]').click()
        fr.locator('.more-list [data-a="opcoes"]').click()
        fr.locator('.tab-row [data-v="mcp"]').click()
        fr.locator(".connection").nth(1).wait_for()
        self.assertEqual((fr.locator(".was-read").count(), fr.locator('[data-a="mcp-avisar"]').count()), (2, 0))

    def test_o_toque_no_aviso_abre_a_aba(self):
        self.two_of()
        self.open_()
        self.pg.evaluate("""() => { const b = document.createElement('button'); b.dataset.a = 'ir-mcp'; b.hidden = true; document.body.appendChild(b); b.click(); b.remove(); }""")
        self.pg.wait_for_selector('.tab-row [data-v="mcp"].on')
        self.pg.wait_for_selector(".connection")


for _n in [n for n in dir(Screen166) if n.startswith("test_")]:  # só o preparo dela; os testes rodam lá
    setattr(FromScreen, _n, None)
del Screen166

if __name__ == "__main__":
    unittest.main()
