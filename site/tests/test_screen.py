"""O site por inteiro, na tela: o primeiro acesso, a senha, os apps em /correria/<app>, a lista de apps no celular e no computador, o Voltar, a aba
nova, o convite de outra pessoa, o app que ela não abre e sair. Os apps e o Home Assistant são de mentira (_house.mjs). Com SITE_FOTOS, as capturas
vão para a pasta."""
import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import tempfile
import time
import unittest

from playwright.sync_api import expect, sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
NAMES = ["CorrerIA", "CronologIA", "ResolvIA", "MemorIA", "GerencIA", "InventarIA", "EconomIA", "OdisseIA"]
PASSWORD = "uma frase da casa"


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Home(unittest.TestCase):
    """O site com os apps de mentira, sem ninguém cadastrado."""
    channel = None

    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.mkdtemp(prefix="site-")
        cls.addClassCleanup(shutil.rmtree, cls.folder, True)
        port = free_port()
        cls.base = f"http://127.0.0.1:{port}"
        cls.log = os.path.join(cls.folder, "registro.txt")
        with open(cls.log, "w", encoding="utf-8") as exit_:
            cls.no = subprocess.Popen(["node", os.path.join(HERE, "_house.mjs"), cls.folder, str(port)], stdout=exit_, stderr=subprocess.STDOUT)
        cls.addClassCleanup(cls.no.wait, 10)
        cls.addClassCleanup(cls.no.kill)
        for _ in range(100):
            if "PRONTO" in cls.read():
                break
            time.sleep(0.1)
        cls.invitation = re.search(r"http://\S+/convite/\S+", cls.read()).group(0)
        cls.ha = re.search(r"^HA (\S+)", cls.read(), re.M).group(1)
        cls.pw = sync_playwright().start()
        cls.addClassCleanup(cls.pw.stop)
        cls.nav = cls.pw.chromium.launch(channel=cls.channel)
        cls.addClassCleanup(cls.nav.close)

    @classmethod
    def read(cls):
        with open(cls.log, encoding="utf-8") as f:
            return f.read()

    def rows(self, which):
        return [json.loads(t.split(" ", 1)[1]) for t in self.read().splitlines() if t.startswith(which + " ")]

    def device(self, width=390, theme_name="light", state=None):
        cx = self.nav.new_context(viewport={"width": width, "height": 844 if width < 1000 else 800}, color_scheme=theme_name, storage_state=state, has_touch=width < 1000)
        self.addCleanup(cx.close)
        pg = cx.new_page()
        pg.set_default_timeout(10000)
        pg.on("pageerror", lambda e: self.errors.append(str(e)))
        return cx, pg

    def photo(self, pg, name):
        if os.environ.get("SITE_FOTOS"):
            pg.wait_for_timeout(300)
            pg.screenshot(path=os.path.join(os.environ["SITE_FOTOS"], f"site-{name}.png"))

    def app(self, pg, name):
        """Espera o app na tela e devolve o quadro dele."""
        q = pg.frame_locator("iframe")
        q.locator("h1", has_text=name).wait_for()
        pg.wait_for_function("n => document.title === n", arg=name)
        return q

    def names(self, where):
        """Os nomes dos apps, sem o que está escrito no desenho da marca (o R$ do GerencIA)."""
        return where.evaluate_all("els => els.map(e => [...e.childNodes].filter(n => !(n.matches && n.matches('svg, :has(svg)'))).map(n => n.textContent).join('').trim())")

    def fits(self, pg):
        self.assertEqual(pg.evaluate("document.documentElement.scrollWidth - innerWidth"), 0, "sem rolar para o lado")

    def password(self, pg):
        pg.fill("#senha", PASSWORD)
        pg.fill("#repete", PASSWORD)
        pg.click('button[type="submit"]')
        pg.wait_for_url(self.base + "/correria")


class Site(Home):
    def manage(self, pg):
        """No celular: a lista de apps leva à tela; cadastrar quem não está no Home Assistant, mudar, apagar; a ligação."""
        pg.goto(self.base + "/correria")
        self.app(pg, "CorrerIA").locator(".eyebrow .brand").click()
        pg.click(".page-sheet a:has-text('Administrar o site')")
        pg.wait_for_selector("text=Ligado em")
        self.fits(pg)
        self.photo(pg, "admin-390")
        pg.click("[data-nova]")
        pg.fill("#nome", "Davi")
        pg.click("#admin")
        self.assertEqual(pg.get_attribute("#admin", "aria-checked"), "true")
        pg.click("#admin")
        self.assertFalse(pg.is_visible("[data-nova]"), "cadastrando, sobra só o Salvar")
        self.photo(pg, "adicionar-390")
        pg.set_viewport_size({"width": 320, "height": 844})
        self.fits(pg)
        pg.set_viewport_size({"width": 390, "height": 844})
        pg.click('.invite button[type="submit"]')
        pg.wait_for_selector(".invite input[readonly]")
        self.assertIn("/convite/", pg.input_value(".invite input"), "quem acabou de entrar na lista já ganha o convite")
        davi = pg.locator("[data-login]", has_text="Davi")
        self.assertEqual(davi.locator("small").inner_text(), "Convite enviado · Só do site")
        self.photo(pg, "convite-390")
        davi.locator("[data-editar]").click()
        pg.fill("#nome", "Davi Lucas")
        pg.click("#admin")
        self.photo(pg, "editar-390")
        pg.click('.invite button[type="submit"]')
        pg.wait_for_selector("small:has-text('Administra · Só do site')")
        self.assertEqual(pg.locator(".invite").count(), 0)
        pg.locator("[data-login]", has_text="Davi Lucas").locator("[data-editar]").click()
        pg.click("[data-delete]")
        pg.click("[data-sim]")
        pg.wait_for_selector("text=Davi Lucas", state="detached")
        pg.click("[data-mudar]")
        self.assertEqual(pg.input_value("#endereco"), self.ha)
        self.assertEqual(pg.input_value("#token"), "", "o token guardado não aparece")
        pg.fill("#token", "token-de-quem-nao-administra")
        pg.click('#casa button[type="submit"]')
        pg.wait_for_selector("#casa [role=alert]:not(:empty)")
        self.assertIn("não administra", pg.inner_text("#casa [role=alert]"))
        self.assertEqual(pg.evaluate("[...document.querySelectorAll('#casa .two-cols .btn')].map((b) => b.getClientRects().length && b.offsetHeight)"), [50, 50], "nenhum botão quebra em duas linhas")
        self.photo(pg, "mudar-390")
        self.fits(pg)
        pg.set_viewport_size({"width": 320, "height": 844})
        pg.emulate_media(color_scheme="dark")
        self.fits(pg)
        self.photo(pg, "mudar-320")
        pg.evaluate("scrollTo(0, 0)")
        self.photo(pg, "admin-320")
        pg.emulate_media(color_scheme="light")
        pg.set_viewport_size({"width": 390, "height": 844})
        pg.fill("#token", "token-da-casa-inventada")
        pg.click('#casa button[type="submit"]')
        pg.wait_for_selector("text=Ligado em")

    def test_a_casa(self):
        self.errors = []
        # o primeiro acesso: quem administra liga o site ao Home Assistant, escolhe quem é e cria a senha
        cx, pg = self.device()
        pg.goto(self.base + "/correria/economia")
        pg.wait_for_url("**/entrar?**")
        self.assertIn("docker compose logs site", pg.inner_text("#screen"))
        self.photo(pg, "entrar-390")
        pg.goto(self.invitation)
        self.assertEqual(pg.inner_text("h1"), "O primeiro acesso")
        pg.click(".choice:has-text('Home Assistant')")
        self.fits(pg)
        pg.fill("#endereco", self.ha)
        pg.fill("#token", "um token errado")
        pg.click('button[type="submit"]')
        pg.wait_for_selector(".error[role=alert]:not(:empty)")
        self.assertIn("não aceitou o token", pg.inner_text(".error"))
        self.photo(pg, "ligar-390")
        pg.fill("#token", "token-da-casa-inventada")
        pg.click('button[type="submit"]')
        pg.wait_for_selector("#login")
        pg.select_option("#login", "u-ana")
        self.assertEqual(pg.input_value("#nome"), "Ana")
        self.photo(pg, "primeiro-390")
        self.fits(pg)
        self.password(pg)
        self.app(pg, "CorrerIA")

        # no celular, o nome do app abre a lista; o Voltar fecha; tocar num app abre em /correria/<app>
        q = self.app(pg, "CorrerIA")
        q.locator(".eyebrow .brand").click()
        self.assertEqual(self.names(pg.locator(".page-sheet [data-app]")), NAMES)
        self.assertEqual(self.names(pg.locator(".page-sheet [aria-current]")), ["CorrerIA"])
        self.photo(pg, "lista-390")
        self.fits(pg)
        pg.go_back()
        pg.wait_for_selector(".page-sheet", state="detached")
        self.assertEqual(pg.url, self.base + "/correria")
        q.locator(".eyebrow .brand").click()
        pg.click('.page-sheet [data-app="economia"]')
        self.app(pg, "EconomIA")
        self.assertEqual(pg.url, self.base + "/correria/economia")
        pg.go_back()
        self.app(pg, "CorrerIA")

        # no computador, a barra lateral; o botão do meio abre a tela em outra aba
        ana = cx.storage_state()
        c2, pc = self.device(1280, state=ana)
        pc.goto(self.base + "/correria/gerencia")
        q = self.app(pc, "GerencIA")
        self.assertEqual(self.names(q.locator("apps-do-site .app")), NAMES)
        self.assertEqual(self.names(q.locator("apps-do-site [aria-current]")), ["GerencIA"])
        with c2.expect_page() as new_one:
            q.locator('[data-caminho="/mais"]').click(button="middle")
        self.assertEqual(new_one.value.url, self.base + "/correria/gerencia/mais")
        self.app(new_one.value, "GerencIA")
        new_one.value.close()
        q.locator('apps-do-site [data-app="odisseia"]').click()
        self.app(pc, "OdisseIA")
        self.assertEqual(pc.url, self.base + "/correria/odisseia")

        # o convite de outra pessoa
        pc.goto(self.base + "/correria/-/conta")
        self.photo(pc, "conta-1280")
        pc.click("a:has-text('Administrar')")
        pc.wait_for_url("**/correria/admin")
        pc.wait_for_selector(f"text=Ligado em {self.ha}")
        pc.click('[data-login="u-beto"] [data-convidar]')
        invitation = pc.input_value(".invite input")
        self.photo(pc, "admin-1280")
        self.manage(pg)

        # o Beto não abre o GerencIA: o app não aparece na lista, e o endereço também não abre
        os.makedirs(os.path.join(self.folder, "share", "gerencia"), exist_ok=True)
        with open(os.path.join(self.folder, "share", "gerencia", "acesso.json"), "w", encoding="utf-8") as f:
            json.dump({"todos": False, "quem": [hashlib.sha256(b"u-ana").hexdigest()[:16]]}, f)
        _, bt = self.device(320, "dark")
        bt.goto(invitation)
        self.password(bt)
        q = self.app(bt, "CorrerIA")
        self.assertEqual(q.locator("#eu").inner_text(), "u-beto", "o app sabe quem é")
        q.locator(".eyebrow .brand").click()
        self.assertEqual(self.names(bt.locator(".page-sheet [data-app]")), [n for n in NAMES if n != "GerencIA"])
        self.photo(bt, "lista-320")
        self.fits(bt)
        bt.goto(self.base + "/correria/gerencia")
        bt.wait_for_selector("text=Este módulo não está liberado para você")
        self.photo(bt, "fechado-320")
        self.fits(bt)
        self.assertEqual(bt.locator("iframe").count(), 0)
        bt.goto(self.base + "/correria/admin")
        self.assertEqual(bt.locator("[data-convidar]").count(), 0, "só quem administra convida")

        # sair: a tela pede a senha, e a senha abre de novo
        bt.goto(self.base + "/correria/-/conta")
        bt.click("[data-sair]")
        bt.wait_for_url("**/entrar")
        bt.fill("#nome", "Beto")
        bt.fill("#senha", "outra")
        bt.click('button[type="submit"]')
        bt.wait_for_selector(".error:not(:empty)")
        self.photo(bt, "erro-320")
        bt.fill("#senha", PASSWORD)
        bt.click('button[type="submit"]')
        self.app(bt, "CorrerIA")
        self.assertEqual(self.errors, [])

    def test_a_casa_demo(self):
        self.errors = []
        _cf, pg = self.device()
        pg.goto(self.base + "/correria/resolvia")
        pg.wait_for_url("**/entrar?**")
        self.assertIn("nome demo e a senha 1234", pg.inner_text("#screen"))
        pg.evaluate("localStorage.setItem('da-casa', '1')")
        pg.fill("#nome", "demo")
        pg.fill("#senha", "1234")
        pg.click('button[type="submit"]')
        self.app(pg, "ResolvIA")
        self.assertIsNone(pg.evaluate("localStorage.getItem('da-casa')"), "o que a casa guardou neste navegador não aparece no demo")
        pg.evaluate("localStorage.setItem('do-demo', '1')")
        pg.goto(self.base + "/correria/-/conta")
        self.assertEqual(pg.inner_text("h1"), "Casa demo")
        self.fits(pg)
        self.photo(pg, "demo-390")
        pg.click("[data-sair]")
        pg.wait_for_url("**/entrar")
        self.assertIsNone(pg.evaluate("localStorage.getItem('do-demo')"))
        self.assertEqual(self.errors, [])


class SoOSite(Home):
    """A base no próprio site: ninguém precisa do Home Assistant."""

    def row(self, pg, name):
        return pg.locator("#acervo li", has_text=name)

    def test_sem_home_assistant(self):
        self.errors = []
        cx, pg = self.device()
        pg.goto(self.invitation)
        self.assertEqual(pg.locator(".choice[aria-pressed=true]").inner_text(), "Neste site")
        self.assertEqual(pg.evaluate("[...document.querySelectorAll('.choice')].map((b) => b.offsetHeight)"), [50, 50])
        self.fits(pg)
        self.photo(pg, "comecar-390")
        pg.click(".choice:has-text('Home Assistant')")
        pg.wait_for_selector("#token")
        pg.click(".choice:has-text('Neste site')")
        pg.fill("#nome", "Ana")
        pg.fill("#senha", PASSWORD)
        pg.fill("#repete", PASSWORD + "?")
        pg.click('button[type="submit"]')
        pg.wait_for_selector(".error[role=alert]:not(:empty)")
        pg.fill("#repete", PASSWORD)
        pg.click('button[type="submit"]')
        pg.wait_for_url(self.base + "/correria/admin")
        pg.wait_for_selector("#casa [data-mudar]")
        self.assertIn("Quem está aqui aparece também no CronologIA.", pg.inner_text("#gente"))
        self.photo(pg, "so-o-site-390")
        self.fits(pg)

        # uma lista e uma agenda
        for name, kind in (("Compras", None), ("Família", "Agenda")):
            pg.click("#acervo [data-nova]")
            pg.fill("#titulo", name)
            if kind:
                pg.click(f"#acervo .choice:has-text('{kind}')")
            self.photo(pg, f"nova-{name.lower()}-390")
            self.assertEqual(pg.evaluate("[...document.querySelectorAll('#acervo .invite .btn, #acervo .choice')].map((b) => b.offsetHeight)"), [50] * 4, "nenhum botão quebra em duas linhas")
            self.fits(pg)
            self.assertAlmostEqual(pg.evaluate("(() => { const c = document.querySelector('#acervo').getBoundingClientRect(), d = document.querySelector('#acervo .invite').getBoundingClientRect(); return c.bottom - d.bottom; })()"), 21, delta=2, msg="o respiro de baixo é igual ao de cima")
            pg.click('#acervo button[type="submit"]')
            self.row(pg, name).wait_for()
        self.assertEqual([x.replace("\n", " ") for x in pg.locator("#acervo .name").all_inner_texts()], ["Compras Lista · 0 pendentes", "Família Agenda · 0 compromissos"])
        self.row(pg, "Compras").locator("[data-editar]").click()
        pg.fill("#titulo", "Mercado")
        pg.click('#acervo button[type="submit"]')
        self.row(pg, "Mercado").wait_for()
        self.row(pg, "Família").locator("[data-editar]").click()
        pg.click("#acervo [data-delete]")
        self.photo(pg, "apagar-agenda-390")
        pg.click("#acervo [data-sim]")
        self.row(pg, "Família").wait_for(state="detached")

        # onde fica a casa e de onde vem a previsão do tempo
        place = lambda name: pg.locator("#lugares li", has_text=name)  # noqa: E731
        self.assertIn("Primeiro, diga onde fica a casa", place("Previsão do tempo").inner_text())
        place("Casa").first.locator("[data-editar]").click()
        pg.fill("#cidade", "Campinas")
        pg.click('#lugares button[type="submit"]')
        pg.wait_for_selector("#lugares .error:has-text('Escolha o lugar na lista')")
        self.assertEqual(pg.locator("[data-findings] .choice").all_inner_texts(), ["Campinas, São Paulo", "Campinas, Espanha"])
        self.assertEqual(pg.eval_on_selector("#pais", "(s) => s.selectedOptions[0].textContent"), "Brasil", "o país vem da cidade")
        pg.locator("[data-findings] .choice").nth(1).click()
        self.assertEqual(pg.input_value("#pais"), "ES")
        pg.locator("[data-findings] .choice").nth(0).click()
        self.assertEqual(pg.input_value("#pais"), "BR")
        self.fits(pg)
        self.photo(pg, "lugar-390")
        self.assertEqual(pg.evaluate("[...document.querySelectorAll('#lugares .invite .btn, #lugares .choice')].map((b) => b.offsetHeight)"), [50] * 6)
        pg.click('#lugares button[type="submit"]')
        pg.wait_for_selector("#lugares li:has-text('Campinas, São Paulo')")
        pg.wait_for_selector("#lugares li:has-text('23,4 °C agora')")
        place("Previsão do tempo").locator("[data-editar]").click()
        self.assertEqual(pg.locator("#lugares .choice[aria-pressed=true]").inner_text(), "Open-Meteo")
        pg.click("#lugares .choice:has-text('OpenWeather')")
        pg.fill("#chave", "f" * 32)
        self.fits(pg)
        self.photo(pg, "tempo-390")
        pg.click('#lugares button[type="submit"]')
        pg.wait_for_selector("#lugares .error:has-text('não aceitou a chave')")
        pg.fill("#chave", "chave-inventada-de-teste-um")
        pg.click('#lugares button[type="submit"]')
        pg.wait_for_selector("#lugares li:has-text('25,3 °C agora')")
        self.assertEqual(place("Previsão do tempo").locator("a").inner_text(), "OpenWeather")
        cx.grant_permissions(["geolocation"], origin=self.base)
        cx.set_geolocation({"latitude": -23.55, "longitude": -46.63})
        place("Casa").first.locator("[data-editar]").click()
        pg.click("[data-aqui]")
        expect(pg.locator("#cidade")).to_have_value("-23.5500, -46.6300")
        pg.click("#lugares [data-nao]")
        self.assertEqual(pg.locator("#lugares .invite").count(), 0)

        # os aparelhos, pelo Home Assistant, sem mexer no resto
        pg.click("[data-mudar]")
        pg.fill("#endereco", self.ha)
        pg.fill("#token", "token-da-casa-inventada")
        pg.click('#casa button[type="submit"]')
        pg.wait_for_selector("text=Ligado em")
        self.assertEqual(pg.locator("#gente li").count(), 1, "as pessoas continuam as do site")
        # as listas e as agendas de lá, copiadas para o site
        pg.reload()
        pg.click("[data-trazer]")
        pg.wait_for_selector("#acervo [role=checkbox]")
        self.assertEqual(pg.locator("#acervo [role=checkbox] b").all_inner_texts(), ["Escola do Davi", "Quebrada", "Farmácia"])
        self.fits(pg)
        self.photo(pg, "trazer-390")
        for i in range(3):
            pg.locator("#acervo [role=checkbox]").nth(i).click()
        pg.click('#acervo button[type="submit"]')
        pg.wait_for_selector("#acervo .error:has-text('Escolha ao menos uma')")
        for i in range(3):
            pg.locator("#acervo [role=checkbox]").nth(i).click()
        pg.click('#acervo button[type="submit"]')
        pg.wait_for_selector(".toast:has-text('Não deu para trazer: Quebrada')")
        self.assertEqual([x.replace("\n", " ") for x in pg.locator("#acervo .name").all_inner_texts()], ["Mercado Lista · 0 pendentes", "Escola do Davi Agenda · 1 compromisso", "Farmácia Lista · 1 pendente"])
        pg.click("[data-trazer]")
        pg.wait_for_selector("#acervo [role=checkbox]")
        self.assertEqual(pg.locator("#acervo [role=checkbox] b").all_inner_texts(), ["Quebrada"])
        pg.click("#acervo [data-nao]")
        pg.set_viewport_size({"width": 320, "height": 844})
        pg.emulate_media(color_scheme="dark")
        self.fits(pg)
        self.photo(pg, "aparelhos-320")
        self.assertEqual(pg.evaluate("[...document.querySelectorAll('#casa .btn')].map((b) => b.offsetHeight)"), [50, 50])
        pg.set_viewport_size({"width": 1280, "height": 800})
        pg.emulate_media(color_scheme="light")
        self.photo(pg, "so-o-site-1280")
        pg.click("[data-desligar]")
        pg.click("#casa [data-nao]")
        pg.click("[data-desligar]")
        pg.click("#casa [data-sim]")
        pg.wait_for_selector("text=Ligar ao Home Assistant")
        pg.goto(self.base + "/correria")
        self.app(pg, "CorrerIA")
        self.assertEqual(self.errors, [])


class Notices(Home):
    """Os avisos no navegador. O Chromium dos testes não tem serviço de avisos: a assinatura é a do serviço de mentira (_house.mjs), e o que ele
    recebe é entregue aqui ao programa que mostra os avisos."""
    channel = "chromium"  # o Chromium inteiro: o leve, só para testes, não mostra avisos

    def waits(self, which, n):
        for _ in range(100):
            if len(self.rows(which)) >= n:
                return self.rows(which)[n - 1]
            time.sleep(0.05)
        self.fail(f"não chegou: {which} {n}\n{self.read()}")
        return None

    def on_screen(self, pg):
        return pg.evaluate("async () => (await (await navigator.serviceWorker.getRegistration('/correria/-/')).getNotifications()).map((n) => [n.title, n.body, n.tag, n.requireInteraction, n.actions.map((a) => a.title)])")

    def shown(self, pg, *titles):
        """Espera os avisos na tela serem estes (sem nenhum, a tela vazia): o navegador leva um instante para pôr, trocar e tirar."""
        for _ in range(100):
            if [n[0] for n in self.on_screen(pg)] == list(titles):
                return
            pg.wait_for_timeout(50)
        self.fail(f"não são estes os avisos: {titles}\n{self.on_screen(pg)}")

    def test_avisos(self):
        self.errors = []
        cx, pg = self.device()
        fake = json.dumps(self.rows("NAVEGADOR")[0])
        cx.add_init_script("""(() => { let chave = null; const s = () => chave && { options: { applicationServerKey: chave }, unsubscribe: async () => ((chave = null), sessionStorage.removeItem('x'), true), toJSON: () => (""" + fake + """) };
            PushManager.prototype.getSubscription = async () => s();
            PushManager.prototype.subscribe = async (o) => { const t = atob(o.applicationServerKey.replaceAll('-', '+').replaceAll('_', '/')); chave = Uint8Array.from(t, (c) => c.charCodeAt(0)).buffer; return s(); }; })()""")
        pg.goto(self.invitation)
        pg.fill("#nome", "Ana")
        pg.fill("#senha", PASSWORD)
        pg.fill("#repete", PASSWORD)
        pg.click('button[type="submit"]')
        pg.wait_for_url("**/correria/admin")
        # bloqueado no navegador: a tela diz o que fazer
        pg.goto(self.base + "/correria/-/conta")
        pg.click("#receber")
        pg.wait_for_selector("#avisos .error:has-text('Toque no cadeado')")
        self.assertEqual(pg.get_attribute("#receber", "aria-checked"), "false")
        self.fits(pg)
        self.photo(pg, "avisos-bloqueados-390")
        cx.grant_permissions(["notifications"], origin=self.base)
        pg.reload()
        pg.click("#receber")
        pg.wait_for_selector(".toast:has-text('Avisos ligados')")
        self.assertEqual(pg.get_attribute("#receber", "aria-checked"), "true")
        self.assertIn("Este aparelho · Recebe avisos", pg.inner_text(".lines"))
        self.assertEqual(pg.evaluate("[document.querySelector('[data-testar]').offsetHeight, document.querySelector('#receber').offsetHeight]"), [50, 30])
        self.fits(pg)
        self.photo(pg, "avisos-390")
        pg.click("[data-testar]")
        notice = self.waits("AVISO", 1)
        self.assertEqual([notice["texto"], notice["abre"]], ["Os avisos chegam neste aparelho.", "/correria/-/conta"])

        # o que chega aparece, com os botões, e o mesmo assunto toma o lugar do de antes
        cdp = cx.new_cdp_session(pg)
        log = []
        cdp.on("ServiceWorker.workerRegistrationUpdated", lambda e: log.extend(e["registrations"]))
        cdp.send("ServiceWorker.enable")
        for _ in range(50):
            if log:
                break
            pg.wait_for_timeout(50)
        arrives = lambda d: cdp.send("ServiceWorker.deliverPushMessage", {"origin": self.base, "registrationId": log[-1]["registrationId"], "data": json.dumps(d)})
        medicine = {"titulo": "CronologIA · Remédio", "texto": "Vitamina às 08:00", "tag": "r1", "abre": "/correria/cronologia/evento/1", "fica": True, "acoes": [{"acao": "TOMEI", "nome": "Tomei"}, {"acao": "ADIAR", "nome": "Adiar"}]}
        for text in ("de antes", "Vitamina às 08:00"):
            arrives({**medicine, "texto": text})
            wanted = [["CronologIA · Remédio", text, "r1", True, ["Tomei", "Adiar"]]]
            for _ in range(60):  # o navegador leva um instante para pôr o aviso
                if self.on_screen(pg) == wanted:
                    break
                pg.wait_for_timeout(50)
            self.assertEqual(self.on_screen(pg), wanted)
        plays = lambda button="": cx.service_workers[0].evaluate("async (b) => { const [n] = await registration.getNotifications(); dispatchEvent(new NotificationEvent('notificationclick', { notification: n, action: b })); }", button)
        plays("0")
        did_play = self.waits("TOCOU", 1)
        self.assertEqual([did_play[0], did_play[1]["action"], did_play[1]["tag"]], ["mobile_app_notification_action", "TOMEI", "r1"])
        self.assertEqual(self.on_screen(pg), [], "o aviso tocado sai da tela")
        arrives(medicine)
        self.shown(pg, medicine["titulo"])
        arrives({"tira": "r1"})
        self.shown(pg)

        # o toque no aviso abre o lugar na janela do site que já está aberta
        pg.goto(self.base + "/correria")
        self.app(pg, "CorrerIA")
        arrives(medicine)
        self.shown(pg, medicine["titulo"])
        plays()
        self.app(pg, "CronologIA")
        self.assertEqual(pg.url, self.base + "/correria/cronologia/evento/1")
        # o que pede o aparelho desbloqueado é confirmado dentro do site
        arrives({"titulo": "CorrerIA · Abrir o portão?", "texto": "O Claude pediu.", "tag": "p1", "abre": "/correria", "acoes": [{"acao": "CORRERIA_SIM_abc", "nome": "Sim", "confere": True}]})
        self.shown(pg, "CorrerIA · Abrir o portão?")
        plays("0")
        pg.wait_for_selector("button:has-text('Sim')")
        self.assertEqual(pg.inner_text("h1"), "CorrerIA · Abrir o portão?")
        self.assertEqual(pg.evaluate("location.hash"), "", "o segredo do botão não fica no endereço")
        self.assertEqual(len(self.rows("TOCOU")), 1, "nada vai antes de confirmar")
        self.fits(pg)
        self.photo(pg, "responder-390")
        pg.click("button:has-text('Sim')")
        self.assertEqual(self.waits("TOCOU", 2)[1]["action"], "CORRERIA_SIM_abc")
        pg.wait_for_url(self.base + "/correria")

        # quem sai do site não recebe mais; entrando de novo no mesmo navegador, volta a receber sem ligar outra vez
        pg.goto(self.base + "/correria/-/conta")
        pg.click("[data-sair]")
        pg.wait_for_url("**/entrar")
        pg.wait_for_selector("#nome")
        for _ in range(4):  # o que a ferramenta do navegador entrega bem na troca de página às vezes se perde (3 em 8 no GitHub): entrega de novo
            arrives(medicine)
            pg.wait_for_timeout(700)
            if self.on_screen(pg):
                break
        self.shown(pg, medicine["titulo"])
        plays("0")
        self.shown(pg, "A resposta não foi")
        self.assertEqual(self.on_screen(pg)[0][:2], ["A resposta não foi", "Entre de novo no site. Vitamina às 08:00"])
        pg.fill("#nome", "Ana")
        pg.fill("#senha", PASSWORD)
        pg.click('button[type="submit"]')
        self.app(pg, "CorrerIA")
        pg.wait_for_timeout(500)
        pg.goto(self.base + "/correria/-/conta")
        self.assertEqual(pg.get_attribute("#receber", "aria-checked"), "true")
        pg.click("#receber")
        pg.wait_for_selector(".toast:has-text('Avisos desligados')")
        self.assertEqual(pg.locator("[data-testar]").count(), 0)
        pg.click("#receber")
        pg.wait_for_selector(".toast:has-text('Avisos ligados')")
        # no computador e no escuro
        _cf2, pc = self.device(1280, "dark", cx.storage_state())
        pc.goto(self.base + "/correria/-/conta")
        self.assertIn("O navegador precisa estar aberto.", pc.inner_text("#avisos"))
        self.photo(pc, "avisos-1280")
        self.assertEqual(self.errors, [])


class Application(Home):
    """O site dentro do aplicativo do Android (a pasta apk), com o aplicativo de mentira: o que a tela pede a ele e o que ele diz a ela."""
    FAKE = """(() => {
        if (window !== top) return;
        const l = JSON.parse(sessionStorage.getItem('pedidos') || '[]');
        window.pedidos = l;
        window.arquivos = JSON.parse(sessionStorage.getItem('arquivos') || '[]');
        window.correriaCanal = {
            postMessage(t) {
                const d = JSON.parse(t), diz = (r) => setTimeout(() => this.onmessage({ data: JSON.stringify({ n: d.n, ...r }) }));
                l.push(d);
                sessionStorage.setItem('pedidos', JSON.stringify(l));
                if (d.fazer === 'ligar') {
                    if (sessionStorage.getItem('bloqueado')) return diz({ erro: 'O Android está bloqueando os avisos.' });
                    return fetch('/correria/-/api/avisos/ligar', { method: 'POST', body: JSON.stringify({ assinatura: ASSINATURA }) }).then(() => diz({}));
                }
                if (d.fazer === 'relogio' && sessionStorage.getItem('relogio')) {
                    if (!d.codigo) return diz({ fala: true });
                    if (sessionStorage.getItem('relogio') === 'longe') return diz({ erro: 'Nenhum relógio perto deste celular.' });
                    return fetch('/correria/-/api/relogio/entrar', { method: 'POST', body: JSON.stringify({ codigo: d.codigo, aparelho: 'Exemplo 45 mm' }) }).then(() => diz({}));
                }
                if (d.fazer === 'tem-ha') return diz({ tem: !!sessionStorage.getItem('temha') });
                if (d.fazer === 'compartilhado') { sessionStorage.removeItem('arquivos'); return diz({ arquivos: window.arquivos.splice(0) }); }
                diz({});
            },
        };
    })()"""

    def test_dentro_do_aplicativo(self):
        self.errors = []
        cx, pg = self.device()
        cx.add_init_script(self.FAKE.replace("ASSINATURA", json.dumps(self.rows("NAVEGADOR")[0])))
        pg.goto(self.invitation)
        pg.fill("#nome", "Ana")
        pg.fill("#senha", PASSWORD)
        pg.fill("#repete", PASSWORD)
        pg.click('button[type="submit"]')
        pg.wait_for_url("**/correria/admin")
        pg.goto(self.base + "/correria/-/conta")
        pg.wait_for_selector("#celular")
        self.assertEqual(pg.evaluate("[...document.querySelectorAll('#celular .btn')].map((b) => b.offsetHeight)"), [50, 50])
        self.fits(pg)
        self.photo(pg, "aplicativo-390")
        pg.set_viewport_size({"width": 320, "height": 844})
        self.fits(pg)
        self.photo(pg, "aplicativo-320")
        pg.set_viewport_size({"width": 390, "height": 844})
        requests = lambda: [p["fazer"] for p in pg.evaluate("window.pedidos")]
        pg.click("#celular [data-app=escolher]")
        pg.click("#celular [data-app=endereco]")
        self.assertEqual(requests()[-2:], ["escolher", "endereco"])
        # o relógio: o aplicativo de antes não fala com ele; o de agora leva o código, e o relógio vira um aparelho
        self.assertEqual(pg.locator("#relogio").count(), 0)
        pg.evaluate("sessionStorage.setItem('relogio', 'longe')")
        pg.reload()
        pg.click("#relogio [data-ligar]")
        pg.wait_for_selector("#relogio .error:has-text('Nenhum relógio perto')")
        self.assertEqual(pg.evaluate("document.querySelector('#relogio .btn').offsetHeight"), 50)
        self.fits(pg)
        self.photo(pg, "aplicativo-relogio-390")
        pg.evaluate("sessionStorage.setItem('relogio', 'perto')")
        pg.click("#relogio [data-ligar]")
        pg.wait_for_selector(".toast:has-text('Relógio ligado')")
        self.assertEqual(pg.locator("#relogio").count(), 1)
        row = pg.locator(".lines li:has-text('Relógio Exemplo 45 mm')")
        row.locator("[data-tirar]").click()
        pg.wait_for_selector(".toast:has-text('Aparelho desconectado')")
        self.assertEqual(row.count(), 0)
        pg.wait_for_selector("#relogio")
        # o Receber avisos é pedido ao aplicativo, que diz quando o Android não deixa
        pg.evaluate("sessionStorage.setItem('bloqueado', '1')")
        pg.click("#receber")
        pg.wait_for_selector("#avisos .error:has-text('O Android está bloqueando')")
        pg.evaluate("sessionStorage.removeItem('bloqueado')")
        pg.click("#receber")
        pg.wait_for_selector(".toast:has-text('Avisos ligados')")
        self.assertEqual(pg.get_attribute("#receber", "aria-checked"), "true")
        self.assertEqual(pg.locator("#avisos .tip-text").count(), 0)
        self.assertEqual(len([p for p in pg.evaluate("window.pedidos") if p["fazer"] == "ligar" and len(p["chave"]) == 87]), 2, "a chave do site vai junto")
        # com o aplicativo do Home Assistant no mesmo celular, a tela diz que o aviso chega nos dois
        pg.evaluate("sessionStorage.setItem('temha', '1')")
        def base_there(route):
            r = route.fetch()
            route.fulfill(response=r, body=r.text().replace('"base":"site"', '"base":"ha"'))
        pg.route("**/correria/-/conta", base_there)
        pg.reload()
        pg.wait_for_selector("#avisos .tip-text:has-text('Para não chegarem duas vezes')")
        pg.unroute("**/correria/-/conta")
        self.fits(pg)
        self.photo(pg, "aplicativo-em-dobro")
        pg.click("#receber")
        pg.wait_for_selector(".toast:has-text('Avisos desligados')")
        self.assertIn("desligar", requests()[-2:])

        # ao abrir, o aplicativo confere os avisos; o toque num aviso abre o lugar na janela que já está aberta
        pg.goto(self.base + "/correria")
        self.app(pg, "CorrerIA")
        pg.wait_for_function("() => window.pedidos.some((p) => p.fazer === 'conferir' && p.chave && p.pessoa && p.ha === false && p.baseHA === false)")
        says = lambda d: pg.evaluate("(d) => window.correriaCanal.onmessage({ data: JSON.stringify(d) })", d)
        says({"avisa": "nada"})
        says({"avisa": "abrir", "lugar": "/correria/cronologia/evento/1"})
        self.app(pg, "CronologIA")
        self.assertEqual(pg.url, self.base + "/correria/cronologia/evento/1")
        # a foto compartilhada chega à Conversa como um arquivo colado
        photo = [{"nome": "nota.jpg", "tipo": "image/jpeg", "dados": "/9j/4A=="}]
        pg.evaluate("(f) => { window.arquivos.push(...f); window.correriaCanal.onmessage({ data: JSON.stringify({ avisa: 'compartilhado' }) }); }", photo)
        self.app(pg, "CorrerIA")
        pg.evaluate("""() => { const d = document.querySelector('iframe').contentDocument;
            d.addEventListener('paste', (e) => { window.colado = [...e.clipboardData.files].map((f) => [f.name, f.type, f.size]); });
            d.body.insertAdjacentHTML('beforeend', '<textarea id="ch-txt"></textarea>'); }""")
        pg.wait_for_function("() => window.colado")
        self.assertEqual(pg.evaluate("window.colado"), [["nota.jpg", "image/jpeg", 4]])
        self.assertEqual(pg.url, self.base + "/correria")
        # com o CorrerIA já aberto, a foto chega na mesma Conversa, sem perder o que estava escrito
        text = "() => (document.querySelector('iframe').contentDocument.querySelector('#ch-txt') || {}).value"
        pg.evaluate("() => { document.querySelector('iframe').contentDocument.querySelector('#ch-txt').value = 'lembrar de comprar ração'; window.colado = null; }")
        pg.evaluate("(f) => { window.arquivos.push(...f); window.correriaCanal.onmessage({ data: JSON.stringify({ avisa: 'compartilhado' }) }); }", photo)
        pg.wait_for_timeout(700)
        self.assertEqual((pg.evaluate("window.colado"), pg.evaluate(text)), ([["nota.jpg", "image/jpeg", 4]], "lembrar de comprar ração"))
        # com a IA desligada não há Conversa: a pessoa fica sabendo
        pg.evaluate("(f) => { sessionStorage.setItem('arquivos', JSON.stringify(f)); }", photo)
        pg.reload()
        pg.wait_for_function("() => window.pedidos.some((p) => p.fazer === 'dizer' && p.texto.includes('Usar IA'))", timeout=15000)
        pg.goto(self.base + "/correria/-/conta")
        pg.click("[data-sair]")
        pg.wait_for_url("**/entrar")
        self.assertEqual(requests()[-1], "saiu")
        self.assertEqual(self.errors, [])


if __name__ == "__main__":
    unittest.main()
