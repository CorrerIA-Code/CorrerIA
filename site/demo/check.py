"""Confere a demonstração montada, num Chromium: cada app abre, anda pelas telas do menu sem erro, nada pede a internet e a lista de apps funciona.

    python check.py <a pasta montada> [--app <um>] [--fotos <pasta>]        sai com 1 se algo falhar"""
import functools
import http.server
import os
import re
import sys
import threading

from playwright.sync_api import Error, sync_playwright

APPS = ["correria", "cronologia", "resolvia", "memoria", "gerencia", "inventaria", "economia", "odisseia"]
# o que não pode aparecer numa página aberta a todos: um e-mail de verdade, um telefone ou um endereço da rede de alguém
MADE_UP = re.compile(r"@(?:exemplo|example)\.(?:com|org)|9{5}[- ]?\d{4}|192\.168\.(?:0|1)\.\d+")
PERSONAL = re.compile(r"[\w.+-]{2,}@[A-Za-z0-9-]+\.(?:com|net|org|br)\b|\(?\b[1-9]\d\)? 9\d{4}-?\d{4}\b|\b192\.168\.\d+\.\d+\b|\b100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.\d+\.\d+\b")


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


MENU = ".side-nav button:visible, nav:not(.apps) button:visible, nav:not(.apps) a:visible"  # o menu do app, nunca a lista dos outros apps
ROWS = ".more-row:visible, button:visible:has(small), a:visible:has(small)"  # as linhas do Mais
# um «undefined» à vista, também dentro das telas em Lit (o shadowRoot)
LOOSE = """(corpo) => { const v = (n) => (n.nodeType === 3 ? /undefined/.test(n.textContent) && !/^(SCRIPT|STYLE)$/.test(n.parentElement?.tagName) && !!n.parentElement?.checkVisibility()
  : [...(n.shadowRoot?.childNodes || []), ...n.childNodes].some(v)); return v(corpo); }"""


class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, *a):
        """A página saiu no meio de um arquivo: não é uma falha dela."""


def personal(folder):
    findings = []
    for d, _s, file_list in os.walk(folder):
        for a in file_list:
            if a.endswith((".html", ".js", ".json", ".css")):
                with open(os.path.join(d, a), encoding="utf-8", errors="replace") as f:
                    findings += [f"{os.path.relpath(os.path.join(d, a), folder)}: {x}" for x in set(PERSONAL.findall(f.read())) if not MADE_UP.search(x)]
    return sorted(findings)


def full_screen(browser, base, photos):
    """A Tela cheia do CorrerIA com o CronologIA daqui e o cartão do Spotify, com a música inventada: nenhum pedido sai da página."""
    page = browser.new_page(viewport={"width": 1280, "height": 844}, locale="pt-BR")
    outside = []
    page.on("request", lambda r: outside.append(r.url) if not r.url.startswith((base, "data:", "blob:")) else None)
    page.goto(base + "#/correria")
    app = page.frame_locator("iframe")
    app.locator("[data-a=cheia]:visible").first.click(timeout=9000)
    app.frame_locator("#wall-panel").locator("[title=Spotify]").click(timeout=9000)
    app.locator("spotify-card", has_text="Café na Janela").wait_for(timeout=5000)
    app.locator("spotify-card [aria-label='Próxima']").click()
    app.locator("spotify-card .spotify-name", has_text="Domingo de Chuva").wait_for(timeout=5000)
    if photos:
        page.screenshot(path=os.path.join(photos, "spotify-1280.png"))
    page.close()
    if outside:
        raise SystemExit(f"O Spotify da demonstração pediu a internet: {outside[:3]}")


def check(folder, apps, photos=""):
    srv = Server(("127.0.0.1", 0), functools.partial(QuietHandler, directory=folder))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base, shortages, screen_list = f"http://127.0.0.1:{srv.server_address[1]}/", [f"dado pessoal? {x}" for x in personal(folder)], []
    with sync_playwright() as pw:
        nav = pw.chromium.launch()
        for width in (390, 1280):
            pg = nav.new_page(viewport={"width": width, "height": 844}, locale="pt-BR", timezone_id="America/Sao_Paulo")
            now = {"onde": ""}
            says = lambda x: shortages.append(f"{now['onde']}: {x}")  # noqa: E731
            pg.on("pageerror", lambda e: says(f"erro na página: {str(e)[:200]}"))
            pg.on("request", lambda r: None if r.url.startswith((base, "data:", "blob:")) else says(f"pediu {r.url[:120]}"))
            for app in apps:
                now["onde"] = f"{app} em {width}"
                pg.goto(base + ("#/correria" if app == "correria" else f"#/correria/{app}"))
                q = pg.frame_locator("iframe")
                try:
                    q.locator(MENU).first.wait_for(timeout=9000)
                except Error:
                    if app != "correria" or width > 1000:  # a Conversa do CorrerIA não tem a barra de baixo no celular
                        says("não abriu")
                        continue
                    q.locator(".ch-msg").first.wait_for(timeout=5000)
                pg.wait_for_timeout(500)
                if photos:
                    pg.screenshot(path=os.path.join(photos, f"{app}-{width}.png"))
                menu = q.locator(MENU)

                def play(target, where):
                    name = ((target.inner_text(timeout=1500) or target.get_attribute("aria-label") or "?").strip().split("\n") or ["?"])[0]
                    now["onde"] = f"{where}, {name}"
                    target.click(timeout=2500)
                    pg.wait_for_timeout(260)
                    if q.locator("body").evaluate(LOOSE):
                        says("«undefined» na tela")
                    screen_list.append(now["onde"])
                    return name
                for i in range(min(menu.count(), 9)):
                    try:
                        name = play(menu.nth(i), f"{app} em {width}")
                        rows = q.locator(ROWS)
                        for k in range(rows.count() if name == "Mais" else 0):  # cada tela do Mais, uma por uma
                            play(rows.nth(k), f"{app} em {width}, Mais")
                            play(menu.nth(i), f"{app} em {width}")
                    except Error as e:
                        if "Timeout" not in str(e):
                            says(str(e)[:160])
                    pg.keyboard.press("Escape")
            pg.close()
        if "correria" in apps:
            full_screen(nav, base, photos)
        # a lista de apps: abre outro app, e o Voltar volta
        pg = nav.new_page(viewport={"width": 1280, "height": 844}, locale="pt-BR")
        pg.goto(base)
        q = pg.frame_locator("iframe")
        q.locator('[data-app="gerencia"]:visible').first.click(timeout=9000)
        pg.wait_for_url("**/#/correria/gerencia", timeout=5000)
        pg.wait_for_function("document.title === 'GerencIA'")
        pg.go_back()
        pg.wait_for_function("document.title === 'CorrerIA'")
        pg.goto(base + "#/correria/inventario/agora")  # um link de antes
        pg.wait_for_url("**/#/correria/inventaria/agora", timeout=5000)
        pg.wait_for_function("document.title === 'InventarIA'")
        pg.goto(base + "sobre.html")
        pg.click("text=Abrir a demonstração")
        pg.wait_for_function("document.title === 'CorrerIA'")
        nav.close()
    srv.shutdown()
    if len(screen_list) < 8 * len(apps):
        shortages.append(f"só {len(screen_list)} telas abertas: o menu mudou?")
    print(f"{len(screen_list)} telas abertas")
    return shortages


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    op = {k: sys.argv[sys.argv.index(k) + 1] for k in ("--app", "--fotos") if k in sys.argv}
    bad = check(os.path.abspath(sys.argv[1]), [op["--app"]] if "--app" in op else APPS, op.get("--fotos", ""))
    print("\n".join(bad) or "a demonstração abre inteira")
    sys.exit(1 if bad else 0)
