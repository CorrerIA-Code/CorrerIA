# CronologIA: Integrações › Sono. O cartão vem desligado; com os sensores escolhidos, a noite de cada
# pessoa aparece no Agora, e cada uma escolhe o aparelho ou Não mostrar. A casa é a inventada (Davi e Aurora), com as noites inventadas do
# dev/fake-ha.mjs (FAKE_SONO=1).
import os as _os
import asyncio, json, os, shutil, subprocess, time, urllib.request
from playwright.async_api import async_playwright
from more_lib import open_more
from database_lib import if_any
SP = _os.environ["E2E_TMP"]
REPO = _os.environ.get("E2E_CRONOLOGIA", "")
n_ok, failed = 0, []
def check(c, label):
    global n_ok
    print(("PASS " if c else "FAIL ") + label, flush=True)
    if c: n_ok += 1
    else: failed.append(label)
data = f"{SP}/crs-data"; os.makedirs(f"{SP}/shots", exist_ok=True)
def new_house():
    shutil.rmtree(data, ignore_errors=True)
    os.makedirs(f"{data}/media"); os.makedirs(f"{data}/share")
def turns_on(sleep):
    with open(f"{data}/fake.log", "w") as exit_:
        ps = [subprocess.Popen(["node", f"{REPO}/dev/fake-ha.mjs"], env=dict(os.environ, TZ="America/Sao_Paulo", FAKE_MEDIA_DIR=f"{data}/media", **({"FAKE_SONO": "1"} if sleep else {})), stdout=exit_, stderr=subprocess.STDOUT)]
    time.sleep(0.8)
    with open(f"{data}/app.log", "w") as exit_:
        ps.append(subprocess.Popen(["node", f"{REPO}/rootfs/app/server.js"], env=dict(os.environ, TZ="America/Sao_Paulo", CRONOLOGIA_DEV="1", HA_WS_URL="ws://127.0.0.1:8123/api/websocket", HA_REST_URL="http://127.0.0.1:8123/api", HA_TOKEN="dev", DATA_DIR=data, MEDIA_DIR=f"{data}/media", SHARE_DIR=f"{data}/share"), stdout=exit_, stderr=subprocess.STDOUT))
    for _ in range(150):
        with open(f"{data}/app.log", encoding="utf-8") as f:
            if "calendários encontrados" in f.read(): break
        time.sleep(0.1)
    return ps
def disables(ps):
    for x in ps: x.terminate()
    for x in ps: x.wait()
def sensor(entity_id, state):
    urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8123/dev/sono", json.dumps({"entity_id": entity_id, "state": state}).encode(), {"content-type": "application/json"})).read()
NOT_WIDER = "() => { const d = document.querySelector('cronologia-app').shadowRoot.querySelector('main'); return document.documentElement.scrollWidth <= innerWidth && d.scrollWidth <= d.clientWidth + 1; }"
procs = []

async def main():
    global procs
    async with async_playwright() as p:
        b = await p.chromium.launch()
        errs = []
        async def open_(width, theme_name="dark"):
            ctx = await b.new_context(viewport={"width": width, "height": 844 if width < 1000 else 900}, timezone_id="America/Sao_Paulo", locale="pt-BR", color_scheme=theme_name)
            ctx.set_default_timeout(8000)
            pg = await ctx.new_page()
            pg.on("pageerror", lambda e: errs.append(str(e)))
            await pg.goto("http://127.0.0.1:8099/")
            a = pg.locator("cronologia-app")
            await a.locator("main .page").first.wait_for()
            await pg.wait_for_timeout(700)
            return pg, a
        # sem a integração no Home Assistant: nada na tela
        new_house()
        procs = turns_on(False)
        pg, a = await open_(390)
        await a.locator(".now-order").click()
        await a.locator(".sheet .oc-row, .sheet [data-card]").first.wait_for()
        check("A noite" not in await a.locator(".sheet").inner_text(), "desligado, a Ordem dos cartões não tem A noite")
        await pg.keyboard.press("Escape")
        await open_more(a, "Integrações")
        await a.locator("#sono input[type=checkbox]").check()
        await a.locator("#sono .person-row", has_text="Davi").click()
        await a.locator(".sheet", has_text="Nenhum sensor da casa diz quanto alguém dormiu.").wait_for()
        check(await a.locator(".sheet ol.steps li").count() == 3, "sem sensor nenhum, a janela diz como ligar")
        await pg.context.close()
        disables(procs)

        new_house()  # a chave ligada ali em cima fica gravada quando o servidor fecha
        procs = turns_on(True)
        pg, a = await open_(390)
        number = lambda: a.evaluate("el => [...el.shadowRoot.querySelectorAll('nav .tab')].map(x => x.innerText.replace(/\\s+/g, ' ').trim())")
        before = await number()
        check(await a.locator("#noite").count() == 0, "com a integração, desligado de início: nada no Agora")
        await open_more(a, "Integrações")
        card = a.locator("#sono")
        key = card.locator("input[type=checkbox]")
        check(await key.count() == 1 and not await key.is_checked() and await card.locator(".sub-box").count() == 0, "Integrações › Sono: só a chave, desligada")
        await key.check()
        sheet = a.locator(".sheet")
        for name in ("Davi", "Aurora"):
            await card.locator(".person-row", has_text=name).click()
            await sheet.locator("button", has_text="Usar as sugestões").click()
            await sheet.locator("button", has_text="Usar as sugestões").wait_for(state="detached")
            await pg.screenshot(path=f"{SP}/shots/crs-sensores-{name}.png")
            await pg.keyboard.press("Escape")
            await sheet.wait_for(state="detached")
        row = " ".join((await card.locator(".person-row", has_text="Davi").inner_text()).split())
        check("Quanto dormiu, hora em que dormiu" in row, f"a linha diz o que foi escolhido: {row}")
        await pg.evaluate("() => document.querySelector('cronologia-app').shadowRoot.querySelector('#sono').scrollIntoView()")
        await pg.wait_for_timeout(300)
        await pg.screenshot(path=f"{SP}/shots/crs-config.png")
        await a.locator(".tab", has_text="Agora").click()
        night_time = a.locator("#noite")
        await night_time.wait_for()
        rows = [x.split("\n") for x in await night_time.locator(".bill").all_inner_texts()]
        rows = [[t.strip() for t in x if t.strip()] for x in rows]
        check(len(rows) == 2 and ["D", "Davi dormiu 7 h 20 min"] == rows[1][:2] and rows[1][2].startswith("Das ") and " às " in rows[1][2], f"uma linha por pessoa: {rows}")
        check(rows[0][:2] == ["A", "Aurora dormiu 8 h"], "sem o total do aparelho: o tempo entre as duas horas, sem o tempo acordado")
        check(await number() == before, f"o número do Agora não conta as noites ({before})")
        await night_time.scroll_into_view_if_needed()
        await pg.screenshot(path=f"{SP}/shots/crs-agora.png")
        await night_time.locator(".bill", has_text="Davi").click()
        await sheet.locator(".ev-facts").wait_for()
        await pg.wait_for_timeout(350)
        txt = " ".join((await sheet.inner_text()).split())
        check(all(x in txt for x in ("A noite de Davi", "Dormiu: 7 h 20 min", "Sono profundo: 1 h 10 min", "Sono leve: 4 h 20 min", "Sono REM: 1 h 50 min", "Sem dormir: 15 min", "Batimentos em repouso: 58 por minuto", "Variação dos batimentos: 42,5 ms", "Oxigênio no sangue: 96%")), f"a ficha: o que o aparelho mediu: {txt}")
        check("Respiração" not in txt, "o que está fora do ar não aparece")
        await pg.screenshot(path=f"{SP}/shots/crs-ficha.png")
        # um sensor que muda aparece na hora, também com a ficha aberta
        sensor("sensor.dev_sono_davi_respiratory_rate", "14.2")
        await sheet.locator(".fact", has_text="Respiração: 14,2 por minuto").wait_for()
        check(True, "a leitura que chega depois entra na ficha aberta")
        sensor("sensor.dev_sono_davi_sleep_end_time", "unknown")
        await sheet.locator(".sheet-note", has_text="Nada da noite de hoje.").wait_for()
        await pg.keyboard.press("Escape")
        await sheet.wait_for(state="detached")
        check(await night_time.locator(".bill").count() == 1, "sem a hora de acordar, a linha sai")
        # cada pessoa esconde a sua
        await open_more(a, "Integrações")
        async def chooses(field, sensor):
            await card.locator(".person-row", has_text="Aurora").click()
            await sheet.locator(f"[data-campo={field}] button").click()
            await sheet.locator(".pick", has_text=sensor).first.click()
            await sheet.locator(f"[data-campo={field}]").wait_for()
            await pg.keyboard.press("Escape")
            await sheet.wait_for(state="detached")
        await chooses("fim", "Nenhum")
        await a.locator(".tab", has_text="Agora").click()
        await pg.wait_for_timeout(500)
        check(await night_time.count() == 0, "e, sem nenhuma noite, o cartão sai do Agora")
        for _ in range(40):  # o arquivo é gravado logo depois
            app = if_any(data).get("app", {})
            if "fim" not in (app.get("sono_sensores") or {}).get("Aurora", {"fim": 1}): break
            await pg.wait_for_timeout(100)
        check(app.get("sono_on") is True and "inicio" in app["sono_sensores"]["Aurora"] and "fim" not in app["sono_sensores"]["Aurora"], f"as escolhas ficam gravadas: {app.get('sono_sensores')}")
        await open_more(a, "Integrações")
        await chooses("fim", "dev_sono_aurora_sleep_end_time")
        await a.locator(".tab", has_text="Agora").click()
        await a.locator(".now-order").click()
        order = a.locator(".sheet")
        await order.locator("text=A noite").first.wait_for()
        check(True, "a Ordem dos cartões tem A noite")
        await pg.keyboard.press("Escape")
        for width, theme_name in ((320, "dark"), (390, "light"), (1280, "light"), (1280, "dark")):
            pg2, c = await open_(width, theme_name)
            await c.locator("#noite").wait_for()
            check(await pg2.evaluate(NOT_WIDER), f"{width} {theme_name}: nada passa da largura")
            cutoff = await c.locator("#noite").evaluate("el => [...el.querySelectorAll('.bill-tx b, .bill-tx small')].filter(x => x.scrollWidth > x.clientWidth + 1).length")
            check(cutoff == 0, f"{width} {theme_name}: nenhum texto cortado")
            await c.locator("#noite").scroll_into_view_if_needed()
            await pg2.screenshot(path=f"{SP}/shots/crs-agora-{width}-{theme_name}.png")
            if width != 390:
                await open_more(c, "Integrações")
                await c.locator("#sono .person-row").first.wait_for()
                await c.locator("#sono").scroll_into_view_if_needed()
                await pg2.wait_for_timeout(400)
                check(await pg2.evaluate(NOT_WIDER), f"{width} {theme_name}: Integrações não passa da largura")
                await pg2.screenshot(path=f"{SP}/shots/crs-config-{width}-{theme_name}.png")
            await pg2.context.close()
        await open_more(a, "Integrações")
        await key.uncheck()
        await a.locator(".tab", has_text="Agora").click()
        for _ in range(40):  # o índice do dia vem do servidor
            if await night_time.count() == 0: break
            await pg.wait_for_timeout(100)
        check(await night_time.count() == 0, "desligada: some do Agora")
        check(not errs, f"sem erros na página {errs[:2]}")
        await b.close()

try:
    asyncio.run(main())
finally:
    for x in procs: x.terminate()
print(f"{n_ok} ok, {len(failed)} falharam", *failed, sep="\n")
raise SystemExit(1 if failed else 0)
