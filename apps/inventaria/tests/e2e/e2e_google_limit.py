"""O limite de fotos do Google Cloud Vision: a barra do mês, o número que a pessoa põe no lugar do da tabela, o aviso quando para, e o cartão Tabelas em
Configurações › Dados. O Google é de mentira."""
import http.server
import threading

from e2e_lib import SIZES, helpers, main

SIZES.update(c390=(390, 844, True))


class Vision(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'{"responses": [{}]}')

    def log_message(self, *a):
        pass


async def body(r, p):
    b = await r.browser(p)
    google = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Vision)
    threading.Thread(target=google.serve_forever, daemon=True).start()
    app = helpers.AppServer(dev=True, env={"INV_VISION_API": f"http://127.0.0.1:{google.server_address[1]}/"})
    r.base = app.base
    try:
        app.ok("PUT", "api/integracoes", {"vision": {"key": "chave-de-mentira"}})
        for size, theme_name in (("c390", "light"), ("estreito", "dark"), ("pc", "light")):
            ctx, pg = await r.page(b, size, theme_name)
            await pg.goto(app.base + "#/config/integracoes")
            await pg.wait_for_selector("#vis-limit")
            r.eq([" ".join((await pg.text_content("#p-vision .api-quota-top")).split()), await pg.get_attribute("#vis-limit", "placeholder")],
                 ["Usado neste mês0 de 900 fotosrestam 900", "900"], f"[{size}] o limite da tabela")
            box = await pg.locator("#vis-limit").bounding_box()
            r.eq([round(box["height"]), max(0, await pg.evaluate("document.documentElement.scrollWidth - innerWidth"))], [50, 0], f"[{size}] o campo de 50 px, e nada passa da largura")
            await pg.locator("#p-vision").screenshot(path=r.shot_path(f"limite-{size}"))
            await ctx.close()
        ctx, pg = await r.page(b, "c390", "dark")
        await pg.goto(app.base + "#/config/integracoes")
        await pg.fill("#vis-limit", "2000")
        await pg.press("#vis-limit", "Tab")
        await pg.wait_for_function("() => document.querySelector('#p-vision .api-quota-v').textContent.includes('2.000')")
        r.eq(app.ok("GET", "api/integracoes")["vision"]["cota"]["proprio"], 2000, "o número da pessoa, guardado")
        app.ok("POST", "api/integracoes/testar", {"servico": "vision"})
        app.ok("PUT", "api/integracoes", {"vision": {"limite": 1}})
        await pg.reload()
        await pg.wait_for_selector('#p-vision .api-st.bad:has-text("Voltam no dia 1º")')
        await pg.fill("#vis-limit", "")
        await pg.press("#vis-limit", "Tab")
        await pg.wait_for_function("() => document.querySelector('#p-vision .api-quota-v').textContent.includes('de 900')")
        await pg.goto(app.base + "#/config/dados")
        await pg.wait_for_selector("#p-tables .opts li")
        r.check("Limites do Google" in await pg.text_content("#p-tables") and "Conferida em" in await pg.text_content("#p-tables"), "o cartão Tabelas")
        await pg.click('#p-tables [data-act="tables-refresh"]')
        await pg.wait_for_selector("text=Continua valendo a tabela que está aqui")
        await r.shot(pg, "tabelas")
        await ctx.close()
    finally:
        app.stop()
        google.shutdown()
    await b.close()


main("google_limit", body)
