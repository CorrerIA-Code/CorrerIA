"""A abertura do app: a logo dele, animada, no meio da tela até ela ficar pronta (o shared/opening). O mesmo roteiro nos 8.

A página é a montada, direto da pasta; quem responde no lugar do servidor é este arquivo, que segura ou derruba os pedidos. Confere, no celular
escuro e no computador claro:

  antes de tudo   sem o CSS e o app.js, a logo já está lá: no meio, com 96 px, mexendo, no fundo do tema, com o «Abrindo…» de quem ouve a tela
  esperando       com tudo carregado e o servidor sem responder, ela continua; com o reduced-motion, parada e inteira
  sem o servidor  ela sai, e fica a frase do app
  de novo         o toque no Tentar de novo tira a frase e traz a logo (os três em Lit tentam sozinhos, sem botão)
  aberto          na página que abre (a prévia), a logo sai

errors = check_opening(folder, error=".boot .lead", retry='[data-a="de-novo"]')"""
import mimetypes
import os

from playwright.sync_api import sync_playwright

# o que está na tela: None sem a logo, ou o que o EXPECTED descreve
LOGO = """() => { const box = document.getElementById('opening'); if (!box || !box.getClientRects().length) return null;
  const svg = box.querySelector('svg'), r = svg.getBoundingClientRect(), near = (a, b) => Math.abs(a - b) <= 1, style = getComputedStyle(svg);
  return { centered: near(r.left + r.width / 2, innerWidth / 2) && near(r.top + r.height / 2, innerHeight / 2), size: r.width,
    moving: box.getAnimations({ subtree: true }).some((a) => a.effect.getTiming().iterations === Infinity), label: box.textContent.trim(), role: box.getAttribute('role'),
    background: getComputedStyle(box).backgroundColor, visible: style.visibility === 'visible' && style.opacity === '1' }; }"""
EXPECTED = {"centered": True, "size": 96, "moving": True, "label": "Abrindo…", "role": "status", "visible": True}
BACKGROUND = {"light": "rgb(250, 250, 250)", "dark": "rgb(17, 17, 17)"}
HOME = "http://casa.test/"


class FakeServer:
    """`mode` diz o que ele faz com o que a página pede (page_only: só a página chega; hold: a API não responde; down: sem rede)."""

    def __init__(self, page, folder, mode):
        self.folder, self.mode, self.held = folder, mode, []
        page.route("**/*", self.answer)
        page.route_web_socket("**/*", lambda ws: ws.close() if self.mode == "down" else None)

    def answer(self, route):
        name = route.request.url.removeprefix(HOME).split("?")[0] or "index.html"
        path = os.path.join(self.folder, *name.split("/"))
        if name.startswith("api/"):
            return route.abort() if self.mode == "down" else self.held.append(route)
        if self.mode == "page_only" and name != "index.html":
            return self.held.append(route)
        if not os.path.isfile(path):
            return route.fulfill(status=404)
        with open(path, "rb") as f:
            body = f.read()
        return route.fulfill(body=body.replace(b"%%V%%", b"1") if name == "index.html" else body, content_type=mimetypes.guess_type(name)[0] or "application/octet-stream")

    def release(self):
        for route in self.held:
            route.abort()
        self.held = []


def check_opening(folder, error, retry=None, preview=None, ready=None):
    """O que está errado (vazio: tudo certo). folder: a da página montada; error e retry: os seletores da frase e do botão; preview e ready: uma
    página que abre sozinha e o que aparece nela."""
    errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for theme, width, height in (("dark", 390, 844), ("light", 1280, 900)):
            def expect(where, got, wanted, width=width):
                if got != wanted:
                    errors.append(f"{width} px, {where}: {got}")

            def new_page(theme=theme, width=width, height=height):
                page = browser.new_page(viewport={"width": width, "height": height}, color_scheme=theme)
                page.on("pageerror", lambda e: errors.append(f"{width} px, erro na página: {e}"))
                return page

            expected = {**EXPECTED, "background": BACKGROUND[theme]}
            page = new_page()
            server = FakeServer(page, folder, "page_only")
            page.goto(HOME, wait_until="commit")
            page.wait_for_selector("#opening svg")
            page.wait_for_timeout(500)
            expect("sem o CSS e o app.js", page.evaluate(LOGO), expected)
            server.release()
            page.close()

            page = new_page()
            server = FakeServer(page, folder, "hold")
            page.goto(HOME, wait_until="domcontentloaded")
            page.wait_for_timeout(600)
            expect("esperando", page.evaluate(LOGO), expected)
            page.emulate_media(reduced_motion="reduce")
            page.wait_for_timeout(100)
            expect("com o reduced-motion", page.evaluate(LOGO), {**expected, "moving": False})
            page.emulate_media(reduced_motion="no-preference")

            server.mode = "down"
            server.release()
            page.reload(wait_until="domcontentloaded")
            page.wait_for_function("() => { const box = document.querySelector('#opening'); return box && box.hidden; }")
            page.locator(error).first.wait_for()
            expect("sem o servidor, a frase", bool(page.locator(error).first.inner_text().strip()), True)
            if retry:
                server.mode = "hold"
                page.locator(retry).first.click()
                page.wait_for_function("() => { const svg = document.querySelector('#opening svg'); return svg && svg.getClientRects().length && getComputedStyle(svg).opacity === '1'; }")
                expect("no Tentar de novo", page.evaluate(LOGO), expected)
                expect("no Tentar de novo, a frase", page.locator(error).locator("visible=true").count(), 0)
            server.release()
            page.close()

            if preview:
                page = new_page()
                page.goto(preview, wait_until="commit")
                page.locator(ready).first.wait_for(timeout=15000)
                expect("aberto", page.evaluate(LOGO), None)
                page.close()
        browser.close()
    return errors
