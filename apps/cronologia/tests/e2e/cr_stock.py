# CronologIA: quanto resta do remédio. O Tenho em casa nas Opções do cadastro, o Tomei que desconta, os Remédios acabando no Agora com o Pôr na lista
# (um EconomIA de mentira) e o Comprei mais. A casa é a inventada (Aurora, Davi e Mimi).
import os as _os
import asyncio, json, os, re, shutil, subprocess, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit
from playwright.async_api import async_playwright
SP = _os.environ["E2E_TMP"]
REPO = _os.environ.get("E2E_CRONOLOGIA", "")
n_ok, failed = 0, []
def check(c, label):
    global n_ok
    print(("PASS " if c else "FAIL ") + label, flush=True)
    if c: n_ok += 1
    else: failed.append(label)
data = f"{SP}/cre-data"; shutil.rmtree(data, ignore_errors=True)
os.makedirs(f"{data}/media"); os.makedirs(f"{data}/share/economia"); os.makedirs(f"{SP}/shots", exist_ok=True)

# ---- o EconomIA de mentira: a lista dele e os pedidos que chegaram
KEY = "k" * 40
item_list = set()
requests = []
class Economia(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _send(self, st, body):
        b = json.dumps(body).encode()
        self.send_response(st); self.send_header("content-type", "application/json"); self.send_header("content-length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def _everything(self, body):
        name = body["nome"] if body else parse_qs(urlsplit(self.path).query)["nome"][0]
        requests.append((self.command, self.headers.get("x-app"), self.headers.get("authorization"), body or name))
        text = None
        if body and body["acao"] == "lista": item_list.add(name); text = f"{name} na lista Semanal."
        if body and body["acao"] == "tirar_lista": item_list.discard(name); text = f"{name} saiu da lista."
        self._send(200, {"versao": "1.151.0", "nome": name, "na_lista": name in item_list, **({"texto": text} if text else {})})
    def do_GET(self): self._everything(None)
    def do_POST(self): self._everything(json.loads(self.rfile.read(int(self.headers["content-length"]))))
echo = ThreadingHTTPServer(("127.0.0.1", 0), Economia)
threading.Thread(target=echo.serve_forever, daemon=True).start()
def integration(src):
    with open(f"{data}/share/economia/integracao.json", "w", encoding="utf-8") as f:
        json.dump({"app": "economia", "url": f"http://127.0.0.1:{echo.server_port}", "ip_url": "", "chave": KEY, "compras": "/api/integracao/compras", "compras_de": src}, f)

def turns_on():
    with open(f"{data}/ha.log", "w") as exit_:
        ps = [subprocess.Popen(["node", f"{REPO}/dev/fake-ha.mjs"], env=dict(os.environ, TZ="America/Sao_Paulo", FAKE_MEDIA_DIR=f"{data}/media"), stdout=exit_, stderr=subprocess.STDOUT)]
    time.sleep(0.8)
    with open(f"{data}/app.log", "w") as exit_:
        ps.append(subprocess.Popen(["node", f"{REPO}/rootfs/app/server.js"], env=dict(os.environ, TZ="America/Sao_Paulo", CRONOLOGIA_DEV="1", HA_WS_URL="ws://127.0.0.1:8123/api/websocket", HA_REST_URL="http://127.0.0.1:8123/api", HA_TOKEN="dev", DATA_DIR=data, MEDIA_DIR=f"{data}/media", SHARE_DIR=f"{data}/share"), stdout=exit_, stderr=subprocess.STDOUT))
    time.sleep(1.2)
    return ps
NOT_WIDER = "() => { const d = document.querySelector('cronologia-app').shadowRoot.querySelector('main'); return document.documentElement.scrollWidth <= innerWidth && d.scrollWidth <= d.clientWidth + 1; }"
CLIPPED = "el => [...el.querySelectorAll('.bill-tx b, .bill-tx small, .acaba-bts button')].filter(x => x.scrollWidth > x.clientWidth + 1).map(x => x.textContent.trim())"
procs = []

async def main():
    global procs
    async with async_playwright() as p:
        b = await p.chromium.launch()
        errs = []
        async def open_(width, theme_name="dark"):
            ctx = await b.new_context(viewport={"width": width, "height": 844 if width < 1000 else 900}, has_touch=width < 1000, timezone_id="America/Sao_Paulo", locale="pt-BR", color_scheme=theme_name)
            ctx.set_default_timeout(8000)
            pg = await ctx.new_page()
            pg.on("pageerror", lambda e: errs.append(str(e)))
            await pg.goto("http://127.0.0.1:8099/")
            a = pg.locator("cronologia-app")
            await a.locator("main .page").first.wait_for()
            await pg.wait_for_timeout(700)
            return pg, a
        integration(["InventarIA"])  # o EconomIA sem a chave Remédios e limpeza do CronologIA
        procs = turns_on()
        pg, a = await open_(390)
        sheet = a.locator(".sheet")
        # todos os avisos desde aqui (um aviso não espera o outro sair)
        await a.evaluate("el => { window._avisos = []; new MutationObserver(() => { const t = el.shadowRoot.querySelector('.toast'); const x = t && t.innerText.trim(); if (x && x !== window._avisos.at(-1)) window._avisos.push(x); }).observe(el.shadowRoot, { subtree: true, childList: true, characterData: true }); }")
        async def notice(part):
            await pg.wait_for_function("p => window._avisos.some(x => x.includes(p))", arg=part)
            return True
        number = lambda: a.evaluate("el => { const t = [...el.shadowRoot.querySelectorAll('nav .tab')].find(x => x.innerText.includes('Agora')); const n = t && t.innerText.match(/\\d+/); return n ? Number(n[0]) : 0; }")
        dose = a.locator("#remedios-hoje .dose", has_text="Ômega 3").first
        await dose.wait_for()
        before = await number()
        check(await a.locator(".acaba").count() == 0, "sem o Tenho em casa, nada de acabando")

        # o Editar: só o número muda, e não pergunta «só este dia?»
        async def edit(name):
            row = a.locator(".acaba", has_text=name)  # o de uma dose que não é de hoje abre pelos Remédios acabando
            if await row.count(): await row.locator(".bill-main").click()
            else: await a.locator("#remedios-hoje .dose", has_text=name).first.locator(".dose-main").click()
            await sheet.get_by_role("button", name="Editar").click()
            field = sheet.locator('[data-f="opcoes"]')
            await field.wait_for()
            if not await field.locator(".opt-rows").is_visible(): await field.locator(".flabel").click()
            await field.locator(".opt-rows").scroll_into_view_if_needed()
            return field
        field = await edit("Ômega 3")
        has = field.get_by_label("Tenho em casa")
        check(await has.input_value() == "" and await field.get_by_label("Quantos vão em cada dose").count() == 0, "Opções › Tenho em casa vem vazio, e a dose já diz quanto sai")
        await has.fill("3x")
        check(await has.input_value() == "3", "no campo só entra número")
        await pg.wait_for_timeout(350)
        await pg.screenshot(path=f"{SP}/shots/cre-opcoes.png")
        alt = await has.evaluate("el => [el.getBoundingClientRect().height, getComputedStyle(el).fontSize]")
        check(alt == [50, "16px"], f"o campo tem 50 px e letra de 16: {alt}")
        await sheet.locator(".sheet-actions .btn.primary").click()
        await sheet.wait_for(state="detached")
        check(await notice("Remédio salvo"), "Salvar só com o número não pergunta «só este dia?»")
        runs_out = a.locator(".acaba", has_text="Ômega 3")
        await runs_out.wait_for()
        text = " ".join((await runs_out.locator(".bill-tx").inner_text()).split())
        check(text == "Ômega 3 Acaba em 2 dias · 3 cápsulas · Davi", f"no Agora: {text}")
        check(await runs_out.locator(".na-lista").count() == 0 and await runs_out.locator(".comprei-mais").count() == 1, "sem o EconomIA aceitar pedidos daqui, só o Comprei mais")
        check(await number() == before + 1, f"conta no número vermelho do Agora ({before} → {await number()})")

        # o Tomei desconta e o Desfazer devolve
        await dose.locator(".dose-btn").click()
        await runs_out.locator("small", has_text="1 cápsula").wait_for()
        check("Acaba em 2 dias" in await runs_out.inner_text(), "a dose de hoje tomada tira 2: falta para a próxima, daqui a 2 dias")
        await a.locator(".toast button", has_text="Desfazer").first.click()
        await runs_out.locator("small", has_text="3 cápsulas").wait_for()
        check(True, "o Desfazer devolve as duas")

        # com o EconomIA aceitando: o Pôr na lista, que também tira
        integration(["InventarIA", "CronologIA"])
        await dose.locator(".dose-btn").click()
        button = runs_out.locator(".na-lista")
        await button.wait_for()
        check(await button.get_attribute("aria-pressed") == "false" and await button.get_attribute("aria-label") == "Pôr na lista de compras: Ômega 3", "o Pôr na lista aparece com o EconomIA")
        await a.locator("#remedios-hoje").evaluate("el => el.scrollIntoView({ block: 'end' })")
        await pg.wait_for_timeout(300)
        await pg.screenshot(path=f"{SP}/shots/cre-agora.png")
        full = await number()
        await button.click()
        await runs_out.locator('.na-lista[aria-pressed="true"]').wait_for()
        check(await notice("Ômega 3 na lista Semanal."), "o aviso é o do EconomIA, com o nome da lista")
        check(("POST", "CronologIA", f"Bearer {KEY}", {"nome": "Ômega 3", "acao": "lista"}) in requests, "vai só o nome do remédio")
        check(await number() == full - 1, "na lista de compras, sai do número vermelho")
        await pg.wait_for_timeout(300)
        await pg.screenshot(path=f"{SP}/shots/cre-na-lista.png")
        await button.click()
        await runs_out.locator('.na-lista[aria-pressed="false"]').wait_for()
        check("Ômega 3" not in item_list and await notice("Ômega 3 saiu da lista."), "o mesmo botão tira")
        await a.locator(".toast button", has_text="Desfazer").first.click()
        await runs_out.locator('.na-lista[aria-pressed="true"]').wait_for()
        check("Ômega 3" in item_list, "o Desfazer põe de volta")

        # a ficha e o Comprei mais
        await runs_out.locator(".bill-main").click()
        await sheet.locator(".ev-facts").wait_for()
        check("Em casa: 1 cápsula, acaba em 2 dias" in await sheet.inner_text(), "a ficha diz quanto há em casa")
        await pg.wait_for_timeout(350)
        await pg.screenshot(path=f"{SP}/shots/cre-ficha.png")
        await sheet.locator(".comprei-mais").click()
        n = sheet.get_by_label("Quantos você comprou")
        await n.wait_for()
        check(await pg.evaluate("() => { const r = document.querySelector('cronologia-app').shadowRoot; return !r.activeElement || r.activeElement.tagName !== 'INPUT'; }"), "o teclado não abre sozinho")
        await sheet.locator(".sheet-actions .btn.primary").click()
        check(await notice("Escreva quantos você comprou") and await n.get_attribute("aria-invalid") == "true", "vazio: diz o que falta e marca o campo")
        await n.fill("60")
        check("fica com 61 cápsulas" in " ".join((await sheet.locator(".next-line").inner_text()).split()), "a janela mostra com quantos fica")
        await pg.wait_for_timeout(350)
        await pg.screenshot(path=f"{SP}/shots/cre-comprei.png")
        await sheet.locator(".sheet-actions .btn.primary").click()
        check(await notice("Ômega 3: 61 cápsulas em casa"), "salva e diz com quantos ficou")
        await runs_out.wait_for(state="detached")
        check(True, "sai dos Remédios acabando")
        if await sheet.count(): await pg.keyboard.press("Escape")

        # a dose que não diz a quantidade pergunta quanto sai
        await a.locator("nav .tab.fab").click()
        await sheet.locator(".model", has_text="Remédio").click()
        await sheet.locator('textarea[data-obrigatorio="title"]').fill("Zinco")
        await sheet.get_by_label("Dose", exact=True).fill("20 mg")
        op = sheet.locator('[data-f="opcoes"]')
        if not await op.locator(".opt-rows").is_visible(): await op.locator(".flabel").click()
        await op.get_by_label("Tenho em casa").fill("4")
        leaves = op.get_by_label("Quantos vão em cada dose")
        await leaves.wait_for()
        check(await leaves.input_value() == "1", "dose «20 mg»: aparece o Quantos vão em cada dose, com 1")
        await leaves.fill("2")
        await op.locator(".opt-rows").scroll_into_view_if_needed()
        await pg.wait_for_timeout(300)
        await pg.screenshot(path=f"{SP}/shots/cre-sai.png")
        await sheet.locator(".sheet-actions .btn.primary").click()
        zinc = a.locator(".acaba", has_text="Zinco")
        await zinc.wait_for()
        t = " ".join((await zinc.locator(".bill-tx").inner_text()).split())
        # a primeira dose é hoje ou amanhã, conforme a hora em que o teste roda
        check(bool(re.fullmatch(r"Zinco Acaba em [23] dias · 4", t)), f"4 em casa, 2 por dose: {t}")
        await return_field(a, sheet, pg, edit)
        for width, theme_name in ((320, "dark"), (390, "light"), (1280, "light"), (1280, "dark")):
            pg2, c = await open_(width, theme_name)
            card = c.locator("#remedios-hoje")
            await card.locator(".acaba").first.wait_for()
            check(await pg2.evaluate(NOT_WIDER), f"{width} {theme_name}: nada passa da largura")
            cutoff = await card.evaluate(CLIPPED)
            check(not cutoff, f"{width} {theme_name}: nenhum texto cortado {cutoff}")
            await card.evaluate("el => el.scrollIntoView({ block: 'end' })")
            await pg2.wait_for_timeout(300)
            await pg2.screenshot(path=f"{SP}/shots/cre-agora-{width}-{theme_name}.png")
            await card.locator(".acaba .bill-main").first.click()
            await c.locator(".sheet .ev-acts").wait_for()
            await pg2.wait_for_timeout(350)
            await pg2.screenshot(path=f"{SP}/shots/cre-ficha-{width}-{theme_name}.png")
            await c.locator(".sheet .comprei-mais").click()
            await c.locator(".sheet").get_by_label("Quantos você comprou").wait_for()
            await pg2.wait_for_timeout(350)
            await pg2.screenshot(path=f"{SP}/shots/cre-comprei-{width}-{theme_name}.png")
            await pg2.context.close()
        check(not errs, f"sem erros na página {errs[:2]}")
        await b.close()

async def return_field(a, sheet, pg, edit):
    """Apagar o número para de contar."""
    field = await edit("Zinco")
    check(await field.get_by_label("Tenho em casa").input_value() == "4" and await field.get_by_label("Quantos vão em cada dose").input_value() == "2", "o Editar mostra o que foi gravado")
    await field.get_by_label("Tenho em casa").fill("0")
    await sheet.locator(".sheet-actions .btn.primary").click()
    z = a.locator(".acaba", has_text="Zinco")
    await z.locator("small", has_text="Acabou").wait_for()
    check(True, "zero em casa: «Acabou»")
    field = await edit("Zinco")
    await field.get_by_label("Tenho em casa").fill("")
    await sheet.locator(".sheet-actions .btn.primary").click()
    await z.wait_for(state="detached")
    check(True, "sem o número, para de contar e sai do Agora")
    # para as fotos: dois acabando
    for name, q in (("Cálcio", "5"), ("Vitamina C", "3")):
        field = await edit(name)
        await field.get_by_label("Tenho em casa").fill(q)
        await sheet.locator(".sheet-actions .btn.primary").click()
        await a.locator(".acaba", has_text=name).wait_for()

try:
    asyncio.run(main())
finally:
    for x in procs: x.terminate()
    echo.shutdown()
print(f"{n_ok} ok, {len(failed)} falharam", *failed, sep="\n")
raise SystemExit(1 if failed else 0)
