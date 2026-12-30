"""As fotos do site do CorrerIA (sem o Home Assistant) para o manual: o primeiro acesso, entrar, a lista de módulos, administrar e a conta de cada um. Quem
liga o site é o manual_shots_site.mjs, com a demonstração no lugar dos módulos; o endereço que aparece é o de exemplo. Chamado pelo manual_shots.py."""
import re
import shutil
import socket
import subprocess
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE, PASSWORD = "http://casa.exemplo.com", "uma frase da casa"
# o canal que só existe dentro do aplicativo do Android (site/app/www/android-app.js): responde que há um relógio por perto
PHONE = "window.correriaCanal = { postMessage(text) { const { n } = JSON.parse(text); setTimeout(() => this.onmessage({ data: JSON.stringify({ n, fala: true }) }), 20); } };"
ANDROID = "Mozilla/5.0 (Linux; Android 16) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Mobile Safari/537.36"


@contextmanager
def running(demo):
    """O site aberto numa pasta nova: (a porta, o caminho do primeiro convite, o endereço do Home Assistant de mentira)."""
    folder = Path(tempfile.mkdtemp(prefix="manual-site-"))
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    log = folder / "site.log"
    with log.open("w", encoding="utf-8") as out:
        node = subprocess.Popen(["node", ROOT / "tools" / "manual_shots_site.mjs", folder, str(port), demo], stdout=out, stderr=subprocess.STDOUT)
    try:
        for _ in range(150):
            text = log.read_text(encoding="utf-8")
            if "READY" in text or node.poll() is not None:
                break
            time.sleep(0.1)
        yield port, re.search(r"/correria/-/convite/\S+", text).group(0), re.search(r"^HA (\S+)", text, re.M).group(1)
    finally:
        node.kill()
        node.wait(10)
        shutil.rmtree(folder, ignore_errors=True)


class Visitor:
    """Um aparelho no site."""

    def __init__(self, browser, look, **more):
        self.context = browser.new_context(device_scale_factor=look["scale"], color_scheme="dark", locale="pt-BR", timezone_id="America/Sao_Paulo", reduced_motion="reduce", **{"viewport": look["phone"], **more})
        self.context.set_default_timeout(8000)
        self.page = self.context.new_page()

    def go(self, path):
        self.page.goto(SITE + path)
        self.page.wait_for_timeout(500)

    def photo(self, card=""):
        """A tela inteira ou só um cartão, com o fundo da tela em volta."""
        self.page.mouse.move(0, 0)
        self.page.evaluate("""(site) => { document.querySelectorAll('.toast, .example').forEach((n) => n.remove());
          document.querySelectorAll('input[readonly]').forEach((n) => { n.value = n.value.replace(site, site.replace('http:', 'https:')); }); }""", SITE)
        self.page.wait_for_timeout(350)
        if not card:
            return self.page.screenshot()
        size = self.page.viewport_size
        self.page.set_viewport_size({"width": size["width"], "height": 1500})
        box = self.page.locator(card).first.bounding_box()
        png = self.page.screenshot(clip={"x": 0, "y": max(0, box["y"] - 12), "width": size["width"], "height": box["height"] + 24})
        self.page.set_viewport_size(size)
        return png


def first_access(ana, invite):
    ana.go(invite)
    yield "site-primeiro-acesso", ana.photo()
    page = ana.page
    page.fill("#nome", "Ana")
    page.fill("#senha", PASSWORD)
    page.fill("#repete", PASSWORD)
    page.click('button[type="submit"]')
    page.wait_for_url("**/correria/admin")
    page.wait_for_selector("#casa [data-mudar]")


def administration(ana, house):
    """As pessoas, as listas, o lugar da casa e os aparelhos, na ordem em que o manual explica."""
    page = ana.page
    page.click("#gente [data-nova]")
    page.fill("#nome", "Beto")
    page.click('.invite button[type="submit"]')
    page.wait_for_selector(".invite input[readonly]")
    yield "site-pessoas", ana.photo("#gente")
    invite = page.input_value(".invite input").replace("https:", "http:").replace(SITE, "")
    for name, kind in (("Mercado", ""), ("Farmácia", ""), ("Família", "Agenda")):
        page.click("#acervo [data-nova]")
        page.fill("#titulo", name)
        if kind:
            page.click(f"#acervo .choice:has-text('{kind}')")
        page.click('#acervo button[type="submit"]')
        page.locator("#acervo li", has_text=name).wait_for()
    yield "site-listas", ana.photo("#acervo")
    page.locator("#lugares li", has_text="Casa").first.locator("[data-editar]").click()
    page.fill("#cidade", "Cidade Exemplo")
    page.click("#lugares button:has-text('Procurar')")
    page.wait_for_selector("[data-findings] .choice")
    yield "site-lugar", ana.photo("#lugares")
    page.click('[data-findings] .choice >> nth=0')
    page.click('#lugares button[type="submit"]')
    page.wait_for_selector("#lugares li:has-text('°C agora')")
    yield "site-tempo", ana.photo("#lugares")
    page.click("[data-mudar]")
    page.fill("#endereco", house)
    page.fill("#token", "token-da-casa-inventada")
    page.click('#casa button[type="submit"]')
    page.wait_for_selector("text=Ligado em")
    page.evaluate("(house) => { const n = document.querySelector('#casa'); n.innerHTML = n.innerHTML.replaceAll(house, 'http://192.168.1.10:8123'); }", house)
    yield "site-aparelhos", ana.photo("#casa")
    return invite


def shots(browser, invite, house, look):
    """Cada (nome, PNG), numa volta só pelo site: uma tela depende do que se fez na de antes."""
    ana = Visitor(browser, look)
    yield from first_access(ana, invite)
    beto_invite = yield from administration(ana, house)
    ana.go("/correria")
    ana.page.wait_for_timeout(2500)
    ana.page.frame_locator("iframe").locator(".eyebrow .brand").first.click()
    ana.page.wait_for_selector(".page-sheet")
    yield "site-modulos", ana.photo()
    wide = Visitor(browser, look, viewport=look["computer"], storage_state=ana.context.storage_state())
    wide.go("/correria")
    wide.page.wait_for_timeout(2500)
    yield "site-computador", wide.photo()
    wide.context.close()
    beto = Visitor(browser, look, user_agent=ANDROID)
    beto.context.add_init_script(PHONE)
    beto.go(beto_invite)
    beto.page.fill("#senha", PASSWORD)
    beto.page.fill("#repete", PASSWORD)
    beto.page.click('button[type="submit"]')
    beto.page.wait_for_url("**/correria")
    beto.go("/correria/-/conta")
    beto.page.wait_for_selector("#relogio")
    yield "site-conta", beto.photo()
    yield "site-celular", beto.photo("#celular")
    yield "site-relogio", beto.photo("#relogio")
    beto.page.click("[data-sair]")
    beto.page.wait_for_url("**/entrar")
    beto.page.fill("#nome", "Beto")
    yield "site-entrar", beto.photo()


NAMES = ("site-primeiro-acesso", "site-pessoas", "site-listas", "site-lugar", "site-tempo", "site-aparelhos", "site-modulos", "site-computador", "site-conta", "site-celular", "site-relogio", "site-entrar")


def shoot(playwright, demo, wanted, look, save):
    """Fotografa e guarda, com save(nome, png), as que estão em wanted (nenhuma: todas). O endereço de exemplo leva ao site aberto aqui, e nenhum outro abre."""
    with running(demo) as (port, invite, house):
        browser = playwright.chromium.launch(args=[f"--host-resolver-rules=MAP casa.exemplo.com 127.0.0.1:{port}, MAP * ~NOTFOUND", f"--unsafely-treat-insecure-origin-as-secure={SITE}"])
        for name, png in shots(browser, invite, house, look):
            if not wanted or name in wanted:
                save(name, png)
        browser.close()
