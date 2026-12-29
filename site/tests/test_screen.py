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

AQUI = os.path.dirname(os.path.abspath(__file__))
NOMES = ["CorrerIA", "CronologIA", "ResolvIA", "MemorIA", "GerencIA", "InventarIA", "EconomIA", "OdisseIA"]
SENHA = "uma frase da casa"


def porta_livre():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Casa(unittest.TestCase):
    """O site com os apps de mentira, sem ninguém cadastrado."""
    canal = None

    @classmethod
    def setUpClass(cls):
        cls.pasta = tempfile.mkdtemp(prefix="site-")
        cls.addClassCleanup(shutil.rmtree, cls.pasta, True)
        porta = porta_livre()
        cls.base = f"http://127.0.0.1:{porta}"
        cls.registro = os.path.join(cls.pasta, "registro.txt")
        with open(cls.registro, "w", encoding="utf-8") as saida:
            cls.no = subprocess.Popen(["node", os.path.join(AQUI, "_house.mjs"), cls.pasta, str(porta)], stdout=saida, stderr=subprocess.STDOUT)
        cls.addClassCleanup(cls.no.wait, 10)
        cls.addClassCleanup(cls.no.kill)
        for _ in range(100):
            if "PRONTO" in cls.ler():
                break
            time.sleep(0.1)
        cls.convite = re.search(r"http://\S+/convite/\S+", cls.ler()).group(0)
        cls.ha = re.search(r"^HA (\S+)", cls.ler(), re.M).group(1)
        cls.pw = sync_playwright().start()
        cls.addClassCleanup(cls.pw.stop)
        cls.nav = cls.pw.chromium.launch(channel=cls.canal)
        cls.addClassCleanup(cls.nav.close)

    @classmethod
    def ler(cls):
        with open(cls.registro, encoding="utf-8") as f:
            return f.read()

    def linhas(self, qual):
        return [json.loads(t.split(" ", 1)[1]) for t in self.ler().splitlines() if t.startswith(qual + " ")]

    def aparelho(self, largura=390, tema="light", estado=None):
        cx = self.nav.new_context(viewport={"width": largura, "height": 844 if largura < 1000 else 800}, color_scheme=tema, storage_state=estado, has_touch=largura < 1000)
        self.addCleanup(cx.close)
        pg = cx.new_page()
        pg.set_default_timeout(10000)
        pg.on("pageerror", lambda e: self.erros.append(str(e)))
        return cx, pg

    def foto(self, pg, nome):
        if os.environ.get("SITE_FOTOS"):
            pg.wait_for_timeout(300)
            pg.screenshot(path=os.path.join(os.environ["SITE_FOTOS"], f"site-{nome}.png"))

    def app(self, pg, nome):
        """Espera o app na tela e devolve o quadro dele."""
        q = pg.frame_locator("iframe")
        q.locator("h1", has_text=nome).wait_for()
        pg.wait_for_function("n => document.title === n", arg=nome)
        return q

    def nomes(self, onde):
        """Os nomes dos apps, sem o que está escrito no desenho da marca (o R$ do GerencIA)."""
        return onde.evaluate_all("els => els.map(e => [...e.childNodes].filter(n => !(n.matches && n.matches('svg, :has(svg)'))).map(n => n.textContent).join('').trim())")

    def cabe(self, pg):
        self.assertEqual(pg.evaluate("document.documentElement.scrollWidth - innerWidth"), 0, "sem rolar para o lado")

    def senha(self, pg):
        pg.fill("#senha", SENHA)
        pg.fill("#repete", SENHA)
        pg.click('button[type="submit"]')
        pg.wait_for_url(self.base + "/correria")


class Site(Casa):
    def administrar(self, pg):
        """No celular: a lista de apps leva à tela; cadastrar quem não está no Home Assistant, mudar, apagar; a ligação."""
        pg.goto(self.base + "/correria")
        self.app(pg, "CorrerIA").locator(".eyebrow .brand").click()
        pg.click(".folha a:has-text('Administrar o site')")
        pg.wait_for_selector("text=Ligado em")
        self.cabe(pg)
        self.foto(pg, "admin-390")
        pg.click("[data-nova]")
        pg.fill("#nome", "Davi")
        pg.click("#admin")
        self.assertEqual(pg.get_attribute("#admin", "aria-checked"), "true")
        pg.click("#admin")
        self.assertFalse(pg.is_visible("[data-nova]"), "cadastrando, sobra só o Salvar")
        self.foto(pg, "adicionar-390")
        pg.set_viewport_size({"width": 320, "height": 844})
        self.cabe(pg)
        pg.set_viewport_size({"width": 390, "height": 844})
        pg.click('.convite button[type="submit"]')
        pg.wait_for_selector(".convite input[readonly]")
        self.assertIn("/convite/", pg.input_value(".convite input"), "quem acabou de entrar na lista já ganha o convite")
        davi = pg.locator("[data-login]", has_text="Davi")
        self.assertEqual(davi.locator("small").inner_text(), "Convite enviado · Só do site")
        self.foto(pg, "convite-390")
        davi.locator("[data-editar]").click()
        pg.fill("#nome", "Davi Lucas")
        pg.click("#admin")
        self.foto(pg, "editar-390")
        pg.click('.convite button[type="submit"]')
        pg.wait_for_selector("small:has-text('Administra · Só do site')")
        self.assertEqual(pg.locator(".convite").count(), 0)
        pg.locator("[data-login]", has_text="Davi Lucas").locator("[data-editar]").click()
        pg.click("[data-apagar]")
        pg.click("[data-sim]")
        pg.wait_for_selector("text=Davi Lucas", state="detached")
        pg.click("[data-mudar]")
        self.assertEqual(pg.input_value("#endereco"), self.ha)
        self.assertEqual(pg.input_value("#token"), "", "o token guardado não aparece")
        pg.fill("#token", "token-de-quem-nao-administra")
        pg.click('#casa button[type="submit"]')
        pg.wait_for_selector("#casa [role=alert]:not(:empty)")
        self.assertIn("não administra", pg.inner_text("#casa [role=alert]"))
        self.assertEqual(pg.evaluate("[...document.querySelectorAll('#casa .dois .btn')].map((b) => b.getClientRects().length && b.offsetHeight)"), [50, 50], "nenhum botão quebra em duas linhas")
        self.foto(pg, "mudar-390")
        self.cabe(pg)
        pg.set_viewport_size({"width": 320, "height": 844})
        pg.emulate_media(color_scheme="dark")
        self.cabe(pg)
        self.foto(pg, "mudar-320")
        pg.evaluate("scrollTo(0, 0)")
        self.foto(pg, "admin-320")
        pg.emulate_media(color_scheme="light")
        pg.set_viewport_size({"width": 390, "height": 844})
        pg.fill("#token", "token-da-casa-inventada")
        pg.click('#casa button[type="submit"]')
        pg.wait_for_selector("text=Ligado em")

    def test_a_casa(self):
        self.erros = []
        # o primeiro acesso: quem administra liga o site ao Home Assistant, escolhe quem é e cria a senha
        cx, pg = self.aparelho()
        pg.goto(self.base + "/correria/economia")
        pg.wait_for_url("**/entrar?**")
        self.assertIn("docker compose logs site", pg.inner_text("#tela"))
        self.foto(pg, "entrar-390")
        pg.goto(self.convite)
        self.assertEqual(pg.inner_text("h1"), "O primeiro acesso")
        pg.click(".esc:has-text('Home Assistant')")
        self.cabe(pg)
        pg.fill("#endereco", self.ha)
        pg.fill("#token", "um token errado")
        pg.click('button[type="submit"]')
        pg.wait_for_selector(".erro[role=alert]:not(:empty)")
        self.assertIn("não aceitou o token", pg.inner_text(".erro"))
        self.foto(pg, "ligar-390")
        pg.fill("#token", "token-da-casa-inventada")
        pg.click('button[type="submit"]')
        pg.wait_for_selector("#login")
        pg.select_option("#login", "u-ana")
        self.assertEqual(pg.input_value("#nome"), "Ana")
        self.foto(pg, "primeiro-390")
        self.cabe(pg)
        self.senha(pg)
        self.app(pg, "CorrerIA")

        # no celular, o nome do app abre a lista; o Voltar fecha; tocar num app abre em /correria/<app>
        q = self.app(pg, "CorrerIA")
        q.locator(".eyebrow .brand").click()
        self.assertEqual(self.nomes(pg.locator(".folha [data-app]")), NOMES)
        self.assertEqual(self.nomes(pg.locator(".folha [aria-current]")), ["CorrerIA"])
        self.foto(pg, "lista-390")
        self.cabe(pg)
        pg.go_back()
        pg.wait_for_selector(".folha", state="detached")
        self.assertEqual(pg.url, self.base + "/correria")
        q.locator(".eyebrow .brand").click()
        pg.click('.folha [data-app="economia"]')
        self.app(pg, "EconomIA")
        self.assertEqual(pg.url, self.base + "/correria/economia")
        pg.go_back()
        self.app(pg, "CorrerIA")

        # no computador, a barra lateral; o botão do meio abre a tela em outra aba
        ana = cx.storage_state()
        c2, pc = self.aparelho(1280, estado=ana)
        pc.goto(self.base + "/correria/gerencia")
        q = self.app(pc, "GerencIA")
        self.assertEqual(self.nomes(q.locator("apps-do-site .app")), NOMES)
        self.assertEqual(self.nomes(q.locator("apps-do-site [aria-current]")), ["GerencIA"])
        with c2.expect_page() as nova:
            q.locator('[data-caminho="/mais"]').click(button="middle")
        self.assertEqual(nova.value.url, self.base + "/correria/gerencia/mais")
        self.app(nova.value, "GerencIA")
        nova.value.close()
        q.locator('apps-do-site [data-app="odisseia"]').click()
        self.app(pc, "OdisseIA")
        self.assertEqual(pc.url, self.base + "/correria/odisseia")

        # o convite de outra pessoa
        pc.goto(self.base + "/correria/-/conta")
        self.foto(pc, "conta-1280")
        pc.click("a:has-text('Administrar')")
        pc.wait_for_url("**/correria/admin")
        pc.wait_for_selector(f"text=Ligado em {self.ha}")
        pc.click('[data-login="u-beto"] [data-convidar]')
        convite = pc.input_value(".convite input")
        self.foto(pc, "admin-1280")
        self.administrar(pg)

        # o Beto não abre o GerencIA: o app não aparece na lista, e o endereço também não abre
        os.makedirs(os.path.join(self.pasta, "share", "gerencia"), exist_ok=True)
        with open(os.path.join(self.pasta, "share", "gerencia", "acesso.json"), "w", encoding="utf-8") as f:
            json.dump({"todos": False, "quem": [hashlib.sha256(b"u-ana").hexdigest()[:16]]}, f)
        _, bt = self.aparelho(320, "dark")
        bt.goto(convite)
        self.senha(bt)
        q = self.app(bt, "CorrerIA")
        self.assertEqual(q.locator("#eu").inner_text(), "u-beto", "o app sabe quem é")
        q.locator(".eyebrow .brand").click()
        self.assertEqual(self.nomes(bt.locator(".folha [data-app]")), [n for n in NOMES if n != "GerencIA"])
        self.foto(bt, "lista-320")
        self.cabe(bt)
        bt.goto(self.base + "/correria/gerencia")
        bt.wait_for_selector("text=Este módulo não está liberado para você")
        self.foto(bt, "fechado-320")
        self.cabe(bt)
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
        bt.wait_for_selector(".erro:not(:empty)")
        self.foto(bt, "erro-320")
        bt.fill("#senha", SENHA)
        bt.click('button[type="submit"]')
        self.app(bt, "CorrerIA")
        self.assertEqual(self.erros, [])

    def test_a_casa_demo(self):
        self.erros = []
        _cx, pg = self.aparelho()
        pg.goto(self.base + "/correria/resolvia")
        pg.wait_for_url("**/entrar?**")
        self.assertIn("nome demo e a senha 1234", pg.inner_text("#tela"))
        pg.evaluate("localStorage.setItem('da-casa', '1')")
        pg.fill("#nome", "demo")
        pg.fill("#senha", "1234")
        pg.click('button[type="submit"]')
        self.app(pg, "ResolvIA")
        self.assertIsNone(pg.evaluate("localStorage.getItem('da-casa')"), "o que a casa guardou neste navegador não aparece no demo")
        pg.evaluate("localStorage.setItem('do-demo', '1')")
        pg.goto(self.base + "/correria/-/conta")
        self.assertEqual(pg.inner_text("h1"), "Casa demo")
        self.cabe(pg)
        self.foto(pg, "demo-390")
        pg.click("[data-sair]")
        pg.wait_for_url("**/entrar")
        self.assertIsNone(pg.evaluate("localStorage.getItem('do-demo')"))
        self.assertEqual(self.erros, [])


class SoOSite(Casa):
    """A base no próprio site: ninguém precisa do Home Assistant."""

    def linha(self, pg, nome):
        return pg.locator("#acervo li", has_text=nome)

    def test_sem_home_assistant(self):
        self.erros = []
        cx, pg = self.aparelho()
        pg.goto(self.convite)
        self.assertEqual(pg.locator(".esc[aria-pressed=true]").inner_text(), "Neste site")
        self.assertEqual(pg.evaluate("[...document.querySelectorAll('.esc')].map((b) => b.offsetHeight)"), [50, 50])
        self.cabe(pg)
        self.foto(pg, "comecar-390")
        pg.click(".esc:has-text('Home Assistant')")
        pg.wait_for_selector("#token")
        pg.click(".esc:has-text('Neste site')")
        pg.fill("#nome", "Ana")
        pg.fill("#senha", SENHA)
        pg.fill("#repete", SENHA + "?")
        pg.click('button[type="submit"]')
        pg.wait_for_selector(".erro[role=alert]:not(:empty)")
        pg.fill("#repete", SENHA)
        pg.click('button[type="submit"]')
        pg.wait_for_url(self.base + "/correria/admin")
        pg.wait_for_selector("#casa [data-mudar]")
        self.assertIn("Quem está aqui aparece também no CronologIA.", pg.inner_text("#gente"))
        self.foto(pg, "so-o-site-390")
        self.cabe(pg)

        # uma lista e uma agenda
        for nome, tipo in (("Compras", None), ("Família", "Agenda")):
            pg.click("#acervo [data-nova]")
            pg.fill("#titulo", nome)
            if tipo:
                pg.click(f"#acervo .esc:has-text('{tipo}')")
            self.foto(pg, f"nova-{nome.lower()}-390")
            self.assertEqual(pg.evaluate("[...document.querySelectorAll('#acervo .convite .btn, #acervo .esc')].map((b) => b.offsetHeight)"), [50] * 4, "nenhum botão quebra em duas linhas")
            self.cabe(pg)
            self.assertAlmostEqual(pg.evaluate("(() => { const c = document.querySelector('#acervo').getBoundingClientRect(), d = document.querySelector('#acervo .convite').getBoundingClientRect(); return c.bottom - d.bottom; })()"), 21, delta=2, msg="o respiro de baixo é igual ao de cima")
            pg.click('#acervo button[type="submit"]')
            self.linha(pg, nome).wait_for()
        self.assertEqual([x.replace("\n", " ") for x in pg.locator("#acervo .nome").all_inner_texts()], ["Compras Lista · 0 itens abertos", "Família Agenda · 0 compromissos"])
        self.linha(pg, "Compras").locator("[data-editar]").click()
        pg.fill("#titulo", "Mercado")
        pg.click('#acervo button[type="submit"]')
        self.linha(pg, "Mercado").wait_for()
        self.linha(pg, "Família").locator("[data-editar]").click()
        pg.click("#acervo [data-apagar]")
        self.foto(pg, "apagar-agenda-390")
        pg.click("#acervo [data-sim]")
        self.linha(pg, "Família").wait_for(state="detached")

        # onde fica a casa e de onde vem a previsão do tempo
        lugar = lambda nome: pg.locator("#lugares li", has_text=nome)  # noqa: E731
        self.assertIn("Primeiro, diga onde fica a casa", lugar("Previsão do tempo").inner_text())
        lugar("Casa").first.locator("[data-editar]").click()
        pg.fill("#cidade", "Campinas")
        pg.click('#lugares button[type="submit"]')
        pg.wait_for_selector("#lugares .erro:has-text('Escolha o lugar na lista')")
        self.assertEqual(pg.locator("[data-achados] .esc").all_inner_texts(), ["Campinas, São Paulo", "Campinas, Espanha"])
        self.cabe(pg)
        self.foto(pg, "lugar-390")
        self.assertEqual(pg.evaluate("[...document.querySelectorAll('#lugares .convite .btn, #lugares .esc')].map((b) => b.offsetHeight)"), [50] * 6)
        pg.click('#lugares button[type="submit"]')
        pg.wait_for_selector("#lugares li:has-text('Campinas, São Paulo')")
        pg.wait_for_selector("#lugares li:has-text('23,4 °C agora')")
        lugar("Previsão do tempo").locator("[data-editar]").click()
        self.assertEqual(pg.locator("#lugares .esc[aria-pressed=true]").inner_text(), "Open-Meteo")
        pg.click("#lugares .esc:has-text('OpenWeather')")
        pg.fill("#chave", "f" * 32)
        self.cabe(pg)
        self.foto(pg, "tempo-390")
        pg.click('#lugares button[type="submit"]')
        pg.wait_for_selector("#lugares .erro:has-text('não aceitou a chave')")
        pg.fill("#chave", "chave-inventada-de-teste-um")
        pg.click('#lugares button[type="submit"]')
        pg.wait_for_selector("#lugares li:has-text('25,3 °C agora')")
        self.assertEqual(lugar("Previsão do tempo").locator("a").inner_text(), "OpenWeather")
        cx.grant_permissions(["geolocation"], origin=self.base)
        cx.set_geolocation({"latitude": -23.55, "longitude": -46.63})
        lugar("Casa").first.locator("[data-editar]").click()
        pg.click("[data-aqui]")
        expect(pg.locator("#cidade")).to_have_value("-23.5500, -46.6300")
        pg.click("#lugares [data-nao]")
        self.assertEqual(pg.locator("#lugares .convite").count(), 0)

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
        self.cabe(pg)
        self.foto(pg, "trazer-390")
        for i in range(3):
            pg.locator("#acervo [role=checkbox]").nth(i).click()
        pg.click('#acervo button[type="submit"]')
        pg.wait_for_selector("#acervo .erro:has-text('Escolha ao menos uma')")
        for i in range(3):
            pg.locator("#acervo [role=checkbox]").nth(i).click()
        pg.click('#acervo button[type="submit"]')
        pg.wait_for_selector(".toast:has-text('Não deu para trazer: Quebrada')")
        self.assertEqual([x.replace("\n", " ") for x in pg.locator("#acervo .nome").all_inner_texts()], ["Mercado Lista · 0 itens abertos", "Escola do Davi Agenda · 1 compromisso", "Farmácia Lista · 1 item aberto"])
        pg.click("[data-trazer]")
        pg.wait_for_selector("#acervo [role=checkbox]")
        self.assertEqual(pg.locator("#acervo [role=checkbox] b").all_inner_texts(), ["Quebrada"])
        pg.click("#acervo [data-nao]")
        pg.set_viewport_size({"width": 320, "height": 844})
        pg.emulate_media(color_scheme="dark")
        self.cabe(pg)
        self.foto(pg, "aparelhos-320")
        self.assertEqual(pg.evaluate("[...document.querySelectorAll('#casa .btn')].map((b) => b.offsetHeight)"), [50, 50])
        pg.set_viewport_size({"width": 1280, "height": 800})
        pg.emulate_media(color_scheme="light")
        self.foto(pg, "so-o-site-1280")
        pg.click("[data-desligar]")
        pg.click("#casa [data-nao]")
        pg.click("[data-desligar]")
        pg.click("#casa [data-sim]")
        pg.wait_for_selector("text=Ligar ao Home Assistant")
        pg.goto(self.base + "/correria")
        self.app(pg, "CorrerIA")
        self.assertEqual(self.erros, [])


class Avisos(Casa):
    """Os avisos no navegador. O Chromium dos testes não tem serviço de avisos: a assinatura é a do serviço de mentira (_house.mjs), e o que ele
    recebe é entregue aqui ao programa que mostra os avisos."""
    canal = "chromium"  # o Chromium inteiro: o leve, só para testes, não mostra avisos

    def espera(self, qual, n):
        for _ in range(100):
            if len(self.linhas(qual)) >= n:
                return self.linhas(qual)[n - 1]
            time.sleep(0.05)
        self.fail(f"não chegou: {qual} {n}\n{self.ler()}")
        return None

    def na_tela(self, pg):
        return pg.evaluate("async () => (await (await navigator.serviceWorker.getRegistration('/correria/-/')).getNotifications()).map((n) => [n.title, n.body, n.tag, n.requireInteraction, n.actions.map((a) => a.title)])")

    def test_avisos(self):
        self.erros = []
        cx, pg = self.aparelho()
        falso = json.dumps(self.linhas("NAVEGADOR")[0])
        cx.add_init_script("""(() => { let chave = null; const s = () => chave && { options: { applicationServerKey: chave }, unsubscribe: async () => ((chave = null), sessionStorage.removeItem('x'), true), toJSON: () => (""" + falso + """) };
            PushManager.prototype.getSubscription = async () => s();
            PushManager.prototype.subscribe = async (o) => { const t = atob(o.applicationServerKey.replaceAll('-', '+').replaceAll('_', '/')); chave = Uint8Array.from(t, (c) => c.charCodeAt(0)).buffer; return s(); }; })()""")
        pg.goto(self.convite)
        pg.fill("#nome", "Ana")
        pg.fill("#senha", SENHA)
        pg.fill("#repete", SENHA)
        pg.click('button[type="submit"]')
        pg.wait_for_url("**/correria/admin")
        # bloqueado no navegador: a tela diz o que fazer
        pg.goto(self.base + "/correria/-/conta")
        pg.click("#receber")
        pg.wait_for_selector("#avisos .erro:has-text('Toque no cadeado')")
        self.assertEqual(pg.get_attribute("#receber", "aria-checked"), "false")
        self.cabe(pg)
        self.foto(pg, "avisos-bloqueados-390")
        cx.grant_permissions(["notifications"], origin=self.base)
        pg.reload()
        pg.click("#receber")
        pg.wait_for_selector(".toast:has-text('Avisos ligados')")
        self.assertEqual(pg.get_attribute("#receber", "aria-checked"), "true")
        self.assertIn("Este aparelho · Recebe avisos", pg.inner_text(".linhas"))
        self.assertEqual(pg.evaluate("[document.querySelector('[data-testar]').offsetHeight, document.querySelector('#receber').offsetHeight]"), [50, 30])
        self.cabe(pg)
        self.foto(pg, "avisos-390")
        pg.click("[data-testar]")
        aviso = self.espera("AVISO", 1)
        self.assertEqual([aviso["texto"], aviso["abre"]], ["Os avisos chegam neste aparelho.", "/correria/-/conta"])

        # o que chega aparece, com os botões, e o mesmo assunto toma o lugar do de antes
        cdp = cx.new_cdp_session(pg)
        registro = []
        cdp.on("ServiceWorker.workerRegistrationUpdated", lambda e: registro.extend(e["registrations"]))
        cdp.send("ServiceWorker.enable")
        for _ in range(50):
            if registro:
                break
            pg.wait_for_timeout(50)
        chega = lambda d: cdp.send("ServiceWorker.deliverPushMessage", {"origin": self.base, "registrationId": registro[-1]["registrationId"], "data": json.dumps(d)})
        remedio = {"titulo": "CronologIA · Remédio", "texto": "Vitamina às 08:00", "tag": "r1", "abre": "/correria/cronologia/evento/1", "fica": True, "acoes": [{"acao": "TOMEI", "nome": "Tomei"}, {"acao": "ADIAR", "nome": "Adiar"}]}
        for text in ("de antes", "Vitamina às 08:00"):
            chega({**remedio, "texto": text})
            wanted = [["CronologIA · Remédio", text, "r1", True, ["Tomei", "Adiar"]]]
            for _ in range(60):  # o navegador leva um instante para pôr o aviso
                if self.na_tela(pg) == wanted:
                    break
                pg.wait_for_timeout(50)
            self.assertEqual(self.na_tela(pg), wanted)
        toca = lambda botao="": cx.service_workers[0].evaluate("async (b) => { const [n] = await registration.getNotifications(); dispatchEvent(new NotificationEvent('notificationclick', { notification: n, action: b })); }", botao)
        toca("0")
        tocou = self.espera("TOCOU", 1)
        self.assertEqual([tocou[0], tocou[1]["action"], tocou[1]["tag"]], ["mobile_app_notification_action", "TOMEI", "r1"])
        self.assertEqual(self.na_tela(pg), [], "o aviso tocado sai da tela")
        chega(remedio)
        pg.wait_for_timeout(200)
        chega({"tira": "r1"})
        pg.wait_for_timeout(200)
        self.assertEqual(self.na_tela(pg), [])

        # o toque no aviso abre o lugar na janela do site que já está aberta
        pg.goto(self.base + "/correria")
        self.app(pg, "CorrerIA")
        chega(remedio)
        pg.wait_for_timeout(200)
        toca()
        self.app(pg, "CronologIA")
        self.assertEqual(pg.url, self.base + "/correria/cronologia/evento/1")
        # o que pede o aparelho desbloqueado é confirmado dentro do site
        chega({"titulo": "CorrerIA · Abrir o portão?", "texto": "O Claude pediu.", "tag": "p1", "abre": "/correria", "acoes": [{"acao": "CORRERIA_SIM_abc", "nome": "Sim", "confere": True}]})
        pg.wait_for_timeout(200)
        toca("0")
        pg.wait_for_selector("button:has-text('Sim')")
        self.assertEqual(pg.inner_text("h1"), "CorrerIA · Abrir o portão?")
        self.assertEqual(pg.evaluate("location.hash"), "", "o segredo do botão não fica no endereço")
        self.assertEqual(len(self.linhas("TOCOU")), 1, "nada vai antes de confirmar")
        self.cabe(pg)
        self.foto(pg, "responder-390")
        pg.click("button:has-text('Sim')")
        self.assertEqual(self.espera("TOCOU", 2)[1]["action"], "CORRERIA_SIM_abc")
        pg.wait_for_url(self.base + "/correria")

        # quem sai do site não recebe mais; entrando de novo no mesmo navegador, volta a receber sem ligar outra vez
        pg.goto(self.base + "/correria/-/conta")
        pg.click("[data-sair]")
        pg.wait_for_url("**/entrar")
        chega(remedio)
        pg.wait_for_timeout(200)
        toca("0")
        for _ in range(50):
            if (self.na_tela(pg) or [[""]])[0][0] == "A resposta não foi":
                break
            pg.wait_for_timeout(50)
        self.assertEqual(self.na_tela(pg)[0][:2], ["A resposta não foi", "Entre de novo no site. Vitamina às 08:00"])
        pg.fill("#nome", "Ana")
        pg.fill("#senha", SENHA)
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
        _cx2, pc = self.aparelho(1280, "dark", cx.storage_state())
        pc.goto(self.base + "/correria/-/conta")
        self.assertIn("O navegador precisa estar aberto.", pc.inner_text("#avisos"))
        self.foto(pc, "avisos-1280")
        self.assertEqual(self.erros, [])


class Aplicativo(Casa):
    """O site dentro do aplicativo do Android (a pasta apk), com o aplicativo de mentira: o que a tela pede a ele e o que ele diz a ela."""
    FALSO = """(() => {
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
        self.erros = []
        cx, pg = self.aparelho()
        cx.add_init_script(self.FALSO.replace("ASSINATURA", json.dumps(self.linhas("NAVEGADOR")[0])))
        pg.goto(self.convite)
        pg.fill("#nome", "Ana")
        pg.fill("#senha", SENHA)
        pg.fill("#repete", SENHA)
        pg.click('button[type="submit"]')
        pg.wait_for_url("**/correria/admin")
        pg.goto(self.base + "/correria/-/conta")
        pg.wait_for_selector("#celular")
        self.assertEqual(pg.evaluate("[...document.querySelectorAll('#celular .btn')].map((b) => b.offsetHeight)"), [50, 50])
        self.cabe(pg)
        self.foto(pg, "aplicativo-390")
        pg.set_viewport_size({"width": 320, "height": 844})
        self.cabe(pg)
        self.foto(pg, "aplicativo-320")
        pg.set_viewport_size({"width": 390, "height": 844})
        pedidos = lambda: [p["fazer"] for p in pg.evaluate("window.pedidos")]
        pg.click("#celular [data-app=escolher]")
        pg.click("#celular [data-app=endereco]")
        self.assertEqual(pedidos()[-2:], ["escolher", "endereco"])
        # o relógio: o aplicativo de antes não fala com ele; o de agora leva o código, e o relógio vira um aparelho
        self.assertEqual(pg.locator("#relogio").count(), 0)
        pg.evaluate("sessionStorage.setItem('relogio', 'longe')")
        pg.reload()
        pg.click("#relogio [data-ligar]")
        pg.wait_for_selector("#relogio .erro:has-text('Nenhum relógio perto')")
        self.assertEqual(pg.evaluate("document.querySelector('#relogio .btn').offsetHeight"), 50)
        self.cabe(pg)
        self.foto(pg, "aplicativo-relogio-390")
        pg.evaluate("sessionStorage.setItem('relogio', 'perto')")
        pg.click("#relogio [data-ligar]")
        pg.wait_for_selector(".toast:has-text('Relógio ligado')")
        self.assertEqual(pg.locator("#relogio").count(), 1)
        linha = pg.locator(".linhas li:has-text('Relógio Exemplo 45 mm')")
        linha.locator("[data-tirar]").click()
        pg.wait_for_selector(".toast:has-text('Aparelho desconectado')")
        self.assertEqual(linha.count(), 0)
        pg.wait_for_selector("#relogio")
        # o Receber avisos é pedido ao aplicativo, que diz quando o Android não deixa
        pg.evaluate("sessionStorage.setItem('bloqueado', '1')")
        pg.click("#receber")
        pg.wait_for_selector("#avisos .erro:has-text('O Android está bloqueando')")
        pg.evaluate("sessionStorage.removeItem('bloqueado')")
        pg.click("#receber")
        pg.wait_for_selector(".toast:has-text('Avisos ligados')")
        self.assertEqual(pg.get_attribute("#receber", "aria-checked"), "true")
        self.assertEqual(pg.locator("#avisos .dica").count(), 0)
        self.assertEqual(len([p for p in pg.evaluate("window.pedidos") if p["fazer"] == "ligar" and len(p["chave"]) == 87]), 2, "a chave do site vai junto")
        # com o aplicativo do Home Assistant no mesmo celular, a tela diz que o aviso chega nos dois
        pg.evaluate("sessionStorage.setItem('temha', '1')")
        def base_la(rota):
            r = rota.fetch()
            rota.fulfill(response=r, body=r.text().replace('"base":"site"', '"base":"ha"'))
        pg.route("**/correria/-/conta", base_la)
        pg.reload()
        pg.wait_for_selector("#avisos .dica:has-text('Para não chegarem duas vezes')")
        pg.unroute("**/correria/-/conta")
        self.cabe(pg)
        self.foto(pg, "aplicativo-em-dobro")
        pg.click("#receber")
        pg.wait_for_selector(".toast:has-text('Avisos desligados')")
        self.assertIn("desligar", pedidos()[-2:])

        # ao abrir, o aplicativo confere os avisos; o toque num aviso abre o lugar na janela que já está aberta
        pg.goto(self.base + "/correria")
        self.app(pg, "CorrerIA")
        pg.wait_for_function("() => window.pedidos.some((p) => p.fazer === 'conferir' && p.chave && p.pessoa && p.ha === false && p.baseHA === false)")
        diz = lambda d: pg.evaluate("(d) => window.correriaCanal.onmessage({ data: JSON.stringify(d) })", d)
        diz({"avisa": "nada"})
        diz({"avisa": "abrir", "lugar": "/correria/cronologia/evento/1"})
        self.app(pg, "CronologIA")
        self.assertEqual(pg.url, self.base + "/correria/cronologia/evento/1")
        # a foto compartilhada chega à Conversa como um arquivo colado
        foto = [{"nome": "nota.jpg", "tipo": "image/jpeg", "dados": "/9j/4A=="}]
        pg.evaluate("(f) => { window.arquivos.push(...f); window.correriaCanal.onmessage({ data: JSON.stringify({ avisa: 'compartilhado' }) }); }", foto)
        self.app(pg, "CorrerIA")
        pg.evaluate("""() => { const d = document.querySelector('iframe').contentDocument;
            d.addEventListener('paste', (e) => { window.colado = [...e.clipboardData.files].map((f) => [f.name, f.type, f.size]); });
            d.body.insertAdjacentHTML('beforeend', '<textarea id="ch-txt"></textarea>'); }""")
        pg.wait_for_function("() => window.colado")
        self.assertEqual(pg.evaluate("window.colado"), [["nota.jpg", "image/jpeg", 4]])
        self.assertEqual(pg.url, self.base + "/correria")
        # com a IA desligada não há Conversa: a pessoa fica sabendo
        pg.evaluate("(f) => { sessionStorage.setItem('arquivos', JSON.stringify(f)); }", foto)
        pg.reload()
        pg.wait_for_function("() => window.pedidos.some((p) => p.fazer === 'dizer' && p.texto.includes('Usar IA'))", timeout=15000)
        pg.goto(self.base + "/correria/-/conta")
        pg.click("[data-sair]")
        pg.wait_for_url("**/entrar")
        self.assertEqual(pedidos()[-1], "saiu")
        self.assertEqual(self.erros, [])


if __name__ == "__main__":
    unittest.main()
