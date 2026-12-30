"""A lista de apps no site do CorrerIA (site-apps.js e new-tab.js, iguais em todos os apps; este arquivo é igual nos apps em Python): só aparece
com a página do site em volta (window.correriaSite). A barra lateral mostra os apps que a pessoa abre, o nome do app no alto da tela abre a lista e
o botão do meio abre a tela em /correria/<app>/…. A página em volta de verdade está no CorrerIA (site/app/www/shell.js)."""
import glob
import os
import re
import unittest

try:
    from playwright.sync_api import sync_playwright
except ImportError:  # pragma: no cover
    sync_playwright = None

APPLICATION = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCREEN = os.path.dirname(next(a for p in ("app/www", "app/web", "page") for a in glob.glob(os.path.join(APPLICATION, p, "site-apps.js"))))
HOME = "http://casa.exemplo"
APPS = [("correria", "CorrerIA"), ("cronologia", "CronologIA"), ("resolvia", "ResolvIA"), ("memoria", "MemorIA"), ("gerencia", "GerencIA"),
        ("inventario", "InventarIA"), ("economia", "EconomIA"), ("odisseia", "OdisseIA")]
RETURN = """<!doctype html><body style="margin:0"><iframe src="/api/hassio_ingress/abcdefgh/" style="border:0;width:100vw;height:100vh"></iframe><script>window.foi = [];
const apps = %s.map(([id, nome]) => ({ id, nome, endereco: id === 'correria' ? '/correria' : '/correria/' + id, icone: '<svg viewBox="0 0 24 24"></svg>' }));
if (%s) window.correriaSite = { apps, atual: 'economia', pessoa: 'Ana', conta: '/correria/-/conta', abrir: id => foi.push(id), escolher: () => foi.push('a lista') };</script>"""
APP = """<!doctype html><style>body { margin: 0; --accent: #ffb547; --line: #ddd; } #sidebar { position: fixed; inset: 0 auto 0 0; width: 243px; background: #fafafa; overflow-y: auto; display: flex; flex-direction: column; }
.curto #sidebar { width: 44px; } .curto #sidebar > :not(nav) { display: none; } .side-foot { margin: auto 0 0; padding: 18px 10px 0; } p { margin: 0 0 0 260px; }</style>
<aside id="sidebar"><button class="side-brand go-start">EconomIA</button><nav><button data-caminho="/mais">Mais</button></nav><div id="longa"></div><apps-do-site></apps-do-site><p class="side-foot" style="margin-left:0">EconomIA 1.0</p></aside>
<p class="eyebrow"><button class="brand brand-mark">Econom<span>IA</span></button></p><script src="new-tab.js"></script><script src="site-apps.js"></script>
<script>window.app = 0; document.addEventListener('click', e => { if (e.target.closest('.brand, .side-brand')) app++; }); abaNova.ligar(document); appsDoSite.ligar(document);</script>"""


def read(name):
    with open(os.path.join(SCREEN, name), encoding="utf-8") as f:
        return f.read()


class NoApp(unittest.TestCase):
    def test_a_tela_usa_a_lista(self):
        names = ("painel.html",) if os.path.exists(os.path.join(SCREEN, "painel.html")) else ("app.js", "index.html")  # no EconomIA, a página já traz o script
        screen = "".join(read(n) for n in names)
        self.assertRegex(screen, r'<script[^>]*src="site-apps\.js')
        self.assertEqual(len(re.findall(r"<apps-do-site></apps-do-site>\s*<(?:p|div) class=\"side-foot\"", screen)), 1, "no pé da barra lateral")
        self.assertIn("window.appsDoSite.ligar(document)", screen)
        self.assertRegex(screen, r'class="eyebrow"[^>]*><(?:button|a)[^>]*class="brand[ "-]', "o nome do app no alto, que abre a lista")


@unittest.skipIf(sync_playwright is None, "sem o playwright")
class OnScreen(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pw = sync_playwright().start()
        cls.addClassCleanup(cls.pw.stop)
        cls.nav = cls.pw.chromium.launch()
        cls.addClassCleanup(cls.nav.close)

    def open_(self, site=True, width=1280):
        self.cx = self.nav.new_context(viewport={"width": width, "height": 800})
        self.addCleanup(self.cx.close)

        def answers(route):
            u = route.request.url[len(HOME):]
            js = re.match(r"/api/hassio_ingress/abcdefgh/([\w-]+\.js)$", u)
            if js:
                return route.fulfill(body=read(js[1]), content_type="text/javascript; charset=utf-8")
            body = APP if u == "/api/hassio_ingress/abcdefgh/" else RETURN % ([list(a) for a in APPS], "true" if site else "false") if u == "/correria/economia" else ""
            route.fulfill(body=body, content_type="text/html; charset=utf-8")
            return None
        self.cx.route(HOME + "/**", answers)
        self.pg = self.cx.new_page()
        self.pg.goto(HOME + "/correria/economia")
        q = self.pg.frames[1]
        q.wait_for_function("() => window.appsDoSite && window.app === 0")
        return q

    def test_no_site(self):
        q = self.open_()
        item_list = q.locator("apps-do-site")
        self.assertEqual(item_list.locator(".app").all_inner_texts(), [n for _, n in APPS])
        self.assertEqual(item_list.locator("[aria-current]").all_inner_texts(), ["EconomIA"])
        self.assertEqual(q.evaluate("() => [...document.querySelector('apps-do-site').shadowRoot.querySelectorAll('.app span')].filter(s => s.scrollWidth > s.clientWidth || s.offsetHeight > 24).map(s => s.textContent)"), [], "nenhum nome cortado")
        item_list.locator('[data-app="odisseia"]').click()
        self.assertEqual(self.pg.evaluate("foi"), ["odisseia"])
        self.assertEqual(item_list.locator(".account").get_attribute("href"), "/correria/-/conta")
        # com a barra comprida, a lista de apps continua à vista
        q.evaluate("document.querySelector('#longa').style.cssText = 'flex:none;height:2000px'")
        self.assertLessEqual(q.evaluate("document.querySelector('apps-do-site').getBoundingClientRect().bottom"), 800)
        # recolhida: um botão, que abre a lista
        q.evaluate("document.body.className = 'curto'")
        self.assertFalse(item_list.locator(".app").first.is_visible())
        item_list.locator(".only").click()
        self.assertEqual(self.pg.evaluate("foi"), ["odisseia", "a lista"])

    def test_o_nome_do_app_no_alto(self):
        q = self.open_(width=600)
        self.assertEqual(q.get_attribute(".eyebrow .brand", "aria-label"), "Módulos")
        q.click(".eyebrow .brand span")
        self.assertEqual((self.pg.evaluate("foi"), q.evaluate("app")), (["a lista"], 0), "sem ir ao começo")
        q.click(".side-brand")
        self.assertEqual((self.pg.evaluate("foi"), q.evaluate("app")), (["a lista"], 1), "o da barra lateral leva ao começo")

    def test_a_aba_nova(self):
        q = self.open_()
        with self.cx.expect_page() as new_one:
            q.click('[data-caminho="/mais"]', button="middle")
        self.assertEqual(new_one.value.url, HOME + "/correria/economia/mais")

    def test_o_que_a_casa_tem(self):
        """O site pode guardar tudo nele: sem o Home Assistant, ou só com os aparelhos de lá. A tela pergunta aqui o que mostrar."""
        def has(q, base, devices):
            self.pg.evaluate("([b, a]) => { if (window.correriaSite) Object.assign(correriaSite, { base: b, aparelhos: a }); }", [base, devices])
            return q.evaluate("() => { const c = appsDoSite.casa(); return [c.ha, c.aparelhos, c.passosIa.length, c.passosFala.length]; }")
        q = self.open_()
        self.assertEqual([has(q, *x) for x in ((None, None), ("ha", True), ("site", False), ("site", True))],
                         [[True, True, 3, 3], [True, True, 3, 3], [False, False, 3, 3], [False, True, 3, 3]])
        self.assertNotIn("Home Assistant", q.evaluate("() => JSON.stringify(appsDoSite.casa())"))
        source = "() => [true, false].map((correria) => appsDoSite.casa().aiSource(correria))"
        self.assertEqual(q.evaluate(source), ["Usa o Claude, o Gemini, o ChatGPT e o OpenRouter pelo CorrerIA.", "A IA vem do CorrerIA. Ligue o Usar com o CorrerIA, aqui em Integrações."])
        has(q, "ha", True)
        self.assertEqual(q.evaluate(source), ["Usa a IA do Home Assistant ou o Claude, o Gemini e o ChatGPT pelo CorrerIA.", "Usa a IA do Home Assistant."], "sem o Usar com o CorrerIA, só a do Home Assistant")
        has(q, "site", True)
        self.assertIn("A sua conta", q.evaluate("() => appsDoSite.casa().semCelular"))
        self.assertIn("navegador", q.evaluate("() => appsDoSite.casa().camera"))
        q = self.open_(site=False)
        self.assertEqual(has(q, "site", False), [True, True, 3, 3], "dentro do Home Assistant")
        self.assertEqual(q.evaluate("() => ['comoLigar', 'camera'].map((c) => appsDoSite.casa()[c].includes('Home Assistant'))"), [True, True])

    def test_no_home_assistant(self):
        q = self.open_(site=False)
        self.assertFalse(q.locator("apps-do-site").is_visible())
        q.click(".eyebrow .brand")
        self.assertEqual(q.evaluate("app"), 1, "o nome continua levando ao começo")


if __name__ == "__main__":
    unittest.main()
