# CronologIA: Integrações › OdisseIA. O que sai no OdisseIA (o episódio, o filme e o jogo) aparece no Agora e no Calendário, só para ler; desligado
# de início. A casa é inventada (Ana e Beto).
import os as _os
import asyncio, datetime, json, os, shutil, subprocess, time
from pathlib import Path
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
data = f"{SP}/cre-data"; shutil.rmtree(data, ignore_errors=True)
os.makedirs(f"{data}/media"); os.makedirs(f"{data}/share/odisseia"); os.makedirs(f"{SP}/shots", exist_ok=True)
today = datetime.date.today()
day = lambda n: (today + datetime.timedelta(days=n)).isoformat()
Path(f"{data}/share/odisseia/integracao.json").write_text(json.dumps({"app": "odisseia", "nome": "OdisseIA", "versao": "0.86.0", "gravado_em": "2026-11-24T10:00:00-03:00", "painel": "/app/a1b2c3d4_odisseia/", "saem": [
    {"id": "t0000a001", "tipo": "serie", "titulo": "Mar Alto", "episodio": "T1 E6", "dia": day(0), "quem": ["Ana", "Beto"]},
    {"id": "t0000b001", "tipo": "filme", "titulo": "Rio Lua", "episodio": "", "dia": day(1), "quem": []},
    {"id": "t0000c001", "tipo": "jogo", "titulo": "Ilha Azul", "episodio": "", "dia": day(2), "quem": ["Beto"]}]}))
with open(f"{data}/fake.log", "w") as exit_:
    procs = [subprocess.Popen(["node", f"{REPO}/dev/fake-ha.mjs"], env=dict(os.environ, TZ="America/Sao_Paulo", FAKE_MEDIA_DIR=f"{data}/media"), stdout=exit_, stderr=subprocess.STDOUT)]
time.sleep(0.8)
with open(f"{data}/app.log", "w") as exit_:
    procs.append(subprocess.Popen(["node", f"{REPO}/rootfs/app/server.js"], env=dict(os.environ, TZ="America/Sao_Paulo", CRONOLOGIA_DEV="1", HA_WS_URL="ws://127.0.0.1:8123/api/websocket", HA_REST_URL="http://127.0.0.1:8123/api", HA_TOKEN="dev", DATA_DIR=data, MEDIA_DIR=f"{data}/media", SHARE_DIR=f"{data}/share"), stdout=exit_, stderr=subprocess.STDOUT))
time.sleep(1.2)
NOT_WIDER = "() => { const d = document.querySelector('cronologia-app').shadowRoot.querySelector('main'); return document.documentElement.scrollWidth <= innerWidth && d.scrollWidth <= d.clientWidth + 1; }"

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        async def open_(width, theme_name="dark"):
            ctx = await b.new_context(viewport={"width": width, "height": 844}, timezone_id="America/Sao_Paulo", locale="pt-BR", color_scheme=theme_name)
            ctx.set_default_timeout(8000)
            pg = await ctx.new_page()
            pg.on("pageerror", lambda e: errs.append(str(e)))
            await pg.goto("http://127.0.0.1:8099/")
            a = pg.locator("cronologia-app")
            await a.locator("main .page").first.wait_for()
            await pg.wait_for_timeout(700)
            return pg, a
        errs = []
        pg, a = await open_(390)
        check("Mar Alto" not in await a.locator("main").inner_text(), "desligado de início: nada no Agora")
        # o número em vermelho do Agora (o que precisa de alguma ação) não muda com o que sai no OdisseIA
        number = lambda: a.evaluate("el => [...el.shadowRoot.querySelectorAll('nav .tab')].map(x => x.innerText.replace(/\\s+/g, ' ').trim())")
        before = await number()
        await open_more(a, "Integrações")
        card = a.locator("#odisseia")
        key = card.locator("input[type=checkbox]")
        check(await key.count() == 1 and not await key.is_checked() and await card.locator(".sub-box").count() == 0, "Integrações › OdisseIA: só a chave, desligada")
        await key.check()
        await card.locator(".ai-state.ok").wait_for()
        txt = await card.inner_text()
        check("Conectado ao OdisseIA 0.86.0" in txt and "3 títulos nos próximos 30 dias." in txt, "ligada: conectado, com quantos saem")
        for _ in range(40):  # o arquivo é gravado logo depois
            written = if_any(data).get("app", {}).get("odisseia_on")
            if written: break
            await pg.wait_for_timeout(100)
        check(written is True, "a chave fica gravada")
        await pg.screenshot(path=f"{SP}/shots/cre-config.png", full_page=True)
        await a.locator(".tab", has_text="Agora").click()
        await a.locator(".allday").wait_for()
        await pg.wait_for_timeout(500)
        if await a.locator(".ad-chip.more").count(): await a.locator(".ad-chip.more").click()
        chip = a.locator(".allday .ad-chip", has_text="Mar Alto")
        await chip.wait_for()
        check(await number() == before, f"o número do Agora não conta o que sai ({before})")
        check("Rio Lua" not in await a.locator("main").inner_text(), "no Agora, só o de hoje")
        await pg.screenshot(path=f"{SP}/shots/cre-agora.png", full_page=True)
        await chip.click()
        sheet = a.locator(".sheet")
        await sheet.locator(".ev-facts").wait_for()
        await pg.wait_for_timeout(350)
        txt = await sheet.inner_text()
        check(all(x in txt for x in ("Mar Alto", "Episódio T1 E6", "Hoje", "Ana, Beto")), "a ficha: o episódio, o dia e de quem é")
        check(await sheet.locator("a.btn[href='/app/a1b2c3d4_odisseia/'][target='_top']").count() == 1, "Abrir o OdisseIA")
        check(await sheet.locator("button", has_text="Feito").count() + await sheet.locator("button", has_text="Editar").count() + await sheet.locator("button", has_text="Apagar").count() == 0, "só para ler: nada de Feito, Editar ou Apagar")
        await pg.screenshot(path=f"{SP}/shots/cre-ficha.png")
        await pg.keyboard.press("Escape")
        for width in (320, 390, 1280):
            pg2, c = await open_(width, "light" if width == 1280 else "dark")
            await (c.locator(".tab", has_text="Calendário") if width < 1000 else c.locator(".side-link", has_text="Calendário")).first.click()
            await pg2.wait_for_timeout(500)
            tab = c.locator("[role=tab], .seg button", has_text="Lista").first
            await tab.click()
            row = c.locator(".ev-row", has_text="Rio Lua").first
            await row.wait_for()
            check("Estreia do filme" in await row.inner_text() and "OdisseIA" in await row.inner_text(), f"{width}: a linha do filme diz o que é e de onde vem")
            check("Lançamento do jogo" in await c.locator(".ev-row", has_text="Ilha Azul").first.inner_text(), f"{width}: a do jogo também")
            check(await c.locator(".ev-row", has_text="Mar Alto").first.locator(".ev-done").count() == 0, f"{width}: sem a marca de feito")
            check(await pg2.evaluate(NOT_WIDER), f"{width}: nada passa da largura")
            await row.scroll_into_view_if_needed()
            await pg2.screenshot(path=f"{SP}/shots/cre-lista-{width}.png")
            await pg2.context.close()
        await open_more(a, "Integrações")
        await key.uncheck()
        await a.locator(".tab", has_text="Agora").click()
        await pg.wait_for_timeout(600)
        check("Mar Alto" not in await a.locator("main").inner_text(), "desligada: some da agenda")
        check(not errs, f"sem erros na página {errs[:2]}")
        await b.close()

try:
    asyncio.run(main())
finally:
    for x in procs: x.terminate()
print(f"{n_ok} ok, {len(failed)} falharam", *failed, sep="\n")
raise SystemExit(1 if failed else 0)
