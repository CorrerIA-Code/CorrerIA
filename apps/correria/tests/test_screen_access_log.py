"""CorrerIA na tela: em Conectados, o que cada IA leu nos últimos 7 dias, por app, e a chave do aviso de acesso estranho. Pessoas, IAs e números
inventados; CORRERIA_PRINTS=<pasta> guarda as fotos."""
import unittest
import unittest.mock as mock

from tests.test_screen_read_only_connections import Tela166
from tests.test_screen_last_backup import TELAS, CasaEmDia
from tests.test_screen_states import S

LEU = [("gerencia", "GerencIA", "Contas a pagar", 6), ("gerencia", "GerencIA", "Saldo das contas", 3), ("gerencia", "GerencIA", "Lançamentos do mês", 1), ("cronologia", "CronologIA", "Agenda", 4),
       ("casa", "Home Assistant", "Estado da casa", 1)]


class DaTela(Tela166):
    altura, cabe, foto = CasaEmDia.altura, CasaEmDia.cabe, CasaEmDia.foto

    def setUp(self):
        super().setUp()
        S.salvar_config({"mcp": True, "acesso_aviso": False})
        S.ACESSOS.esquecer()
        S.AUT.esquecer_tudo()
        self.addCleanup(S.ACESSOS.esquecer)
        self.addCleanup(S.AUT.esquecer_tudo)
        self.addCleanup(S.salvar_config, {"acesso_aviso": False})
        self.gente = ["Ana"]
        diz = lambda u: {"pessoas": [{"id": "person.ana", "nome": "Ana", "celular": True, "eu": True}], **({"urgente": self.gente} if S.ler_config()["acesso_aviso"] else {})}  # noqa: E731
        p = mock.patch.object(S, "pessoas_do_aviso", diz)
        p.start()
        self.addCleanup(p.stop)

    def duas(self):
        S.AUT.esquecer_tudo()
        S.ACESSOS.esquecer()
        self.conectar("Claude")
        self.conectar("Gemini", so_ver=True)
        self.ids = {c["nome"]: c["id"] for c in S.AUT.conexoes()}
        for app, nome, titulo, n in LEU:
            for _ in range(n):
                S.ACESSOS.leu(self.ids["Claude"], {"id": f"{app}_{titulo}", "titulo": titulo, "app": {"app": app, "nome": nome}})

    def na_aba(self, larg, alt, tema):
        self.abrir(largura=larg, altura=alt)
        self.pg.emulate_media(color_scheme=tema)
        self.pg.evaluate("() => { const C = CORRERIA_TESTE; C.S.tela = 'opcoes'; C.S.aba = 'mcp'; C.render(); }")
        self.pg.wait_for_selector(".conexao")


class OsConectados(DaTela):
    def test_o_que_cada_uma_leu(self):
        for larg, alt, tema in TELAS:
            with self.subTest(largura=larg):
                self.duas()
                self.na_aba(larg, alt, tema)
                da = lambda nome: f'.conexao:has(b:text-is("{nome}")) .leu'  # noqa: E731
                self.assertEqual([self.texto(da(n) + " summary") for n in ("Claude", "Gemini")], ["Leu nos últimos 7 dias (15)", "Leu nos últimos 7 dias (0)"])
                self.assertFalse(self.pg.locator(da("Claude") + " ul").is_visible(), "recolhido")
                self.pg.click(da("Claude") + " summary")
                self.pg.click(da("Gemini") + " summary")
                self.assertEqual([" ".join(t.split()) for t in self.pg.locator(da("Claude") + " li").all_inner_texts()],
                                 ["GerencIA Contas a pagar (6 vezes) · Saldo das contas (3 vezes) · Lançamentos do mês", "CronologIA Agenda (4 vezes)", "Home Assistant Estado da casa"])
                self.assertEqual(self.texto(da("Gemini") + " li"), "Nada lido.")
                self.assertRegex(self.texto(da("Claude") + " .dica"), r"^Contado desde \d\d/\d\d\.$")
                self.pg.evaluate("window.CORRERIA_TESTE.carregar()")  # a tela se atualiza sozinha: o aberto continua aberto
                self.carregou("api/estado")
                self.assertTrue(self.pg.locator(da("Claude") + " ul").is_visible())
                # a lista fica embaixo dos botões da conexão, na largura dela e com a mesma margem
                cx = self.pg.evaluate("""() => { const c = document.querySelector('.conexao'), r = s => { const x = c.querySelector(s).getBoundingClientRect(); return [Math.round(x.left), Math.round(x.right), Math.round(x.top), Math.round(x.bottom)]; };
                    return [r('.leu'), r('.mcp-pode'), r('[data-a="mcp-desconectar"]')]; }""")
                self.assertEqual(cx[0][:2], cx[1][:2], cx)
                self.assertGreaterEqual(cx[0][2], max(cx[1][3], cx[2][3]), cx)
                self.contraste(".leu summary", ".leu li b", ".leu li .t", ".leu .dica")
                self.cabe()
                self.pg.locator(".conexao").first.scroll_into_view_if_needed()
                self.foto(f"177-leu-{larg}")

    def test_o_aviso(self):
        for larg, alt, tema in TELAS:
            with self.subTest(largura=larg):
                S.salvar_config({"acesso_aviso": False})
                self.gente = ["Ana"]
                self.duas()
                self.na_aba(larg, alt, tema)
                sw = '[data-a="mcp-avisar"]'
                self.assertEqual((self.pg.get_attribute(sw, "aria-checked"), self.pg.locator("#acesso-para").count()), ("false", 0), "de início, desligado")
                self.pg.click(sw)
                self.aviso("Aviso de acesso estranho ligado")
                self.assertIs(S.ler_config()["acesso_aviso"], True)
                self.pg.wait_for_selector("#acesso-para")
                self.assertEqual(self.texto("#acesso-para"), "Chega para Ana.")
                self.contraste("#acesso-para")
                self.cabe()
                self.pg.locator(sw).scroll_into_view_if_needed()
                self.foto(f"177-aviso-{larg}")
                self.gente = []
                self.pg.click(sw)
                self.aviso("Aviso de acesso estranho desligado")
                self.pg.click(sw)
                self.pg.wait_for_function("(document.querySelector('#acesso-para') || {}).textContent === 'Quem administra está sem celular: ligue o celular à pessoa no Home Assistant.'")

    def test_quem_nao_administra_ve_e_nao_liga(self):
        self.duas()
        casa = """<!doctype html><home-assistant></home-assistant><iframe id="app" src="/"></iframe>
            <script>document.querySelector('home-assistant').hass = { user: { id: 'u-beto', is_admin: false } };</script>"""
        self.abrir(espera=None, antes=lambda pg: pg.route("**/casa-falsa.html", lambda r: r.fulfill(body=casa, content_type="text/html")))
        self.pg.goto(self.url + "casa-falsa.html")
        fr = self.pg.frame_locator("#app")
        fr.locator('.cab-bts [data-a="mais"]').click()
        fr.locator('.mais-menu [data-a="opcoes"]').click()
        fr.locator('.abas [data-v="mcp"]').click()
        fr.locator(".conexao").nth(1).wait_for()
        self.assertEqual((fr.locator(".leu").count(), fr.locator('[data-a="mcp-avisar"]').count()), (2, 0))

    def test_o_toque_no_aviso_abre_a_aba(self):
        self.duas()
        self.abrir()
        self.pg.evaluate("""() => { const b = document.createElement('button'); b.dataset.a = 'ir-mcp'; b.hidden = true; document.body.appendChild(b); b.click(); b.remove(); }""")
        self.pg.wait_for_selector('.abas [data-v="mcp"].on')
        self.pg.wait_for_selector(".conexao")


for _n in [n for n in dir(Tela166) if n.startswith("test_")]:  # só o preparo dela; os testes rodam lá
    setattr(DaTela, _n, None)
del Tela166

if __name__ == "__main__":
    unittest.main()
