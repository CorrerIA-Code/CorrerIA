# CronologIA 1.22.0: Mais › Rotinas: everything registered (routines, medicines, maintenance, bills), by section.
import os as _os
CRONOLOGIA = _os.environ.get("E2E_CRONOLOGIA", "")
RESOLVIA = _os.environ.get("E2E_RESOLVIA", "")
GERENCIA = _os.environ.get("E2E_GERENCIA", "")
INVENTARIA = _os.environ.get("E2E_INVENTARIA", "")
FIX = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "fixtures")
import asyncio, os, subprocess, time, shutil
from datetime import date, timedelta
from playwright.async_api import async_playwright
from more_lib import open_more
SP = _os.environ["E2E_TMP"]; REPO = CRONOLOGIA
n_ok, failed = 0, []
def check(c, label):
    global n_ok
    print(("PASS " if c else "FAIL ") + label, flush=True)
    if c: n_ok += 1
    else: failed.append(label)
data = f"{SP}/crc-data"; shutil.rmtree(data, ignore_errors=True); os.makedirs(f"{data}/media"); os.makedirs(f"{data}/share"); os.makedirs(f"{SP}/shots", exist_ok=True)
procs = [subprocess.Popen(["node", f"{REPO}/dev/fake-ha.mjs"], env=dict(os.environ, TZ="America/Sao_Paulo", FAKE_MEDIA_DIR=f"{data}/media"), stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)]
time.sleep(0.6)
env = dict(os.environ, TZ="America/Sao_Paulo", CRONOLOGIA_DEV="1", CRONOLOGIA_DEV_INTEGRATIONS="1", HA_WS_URL="ws://127.0.0.1:8123/api/websocket", HA_REST_URL="http://127.0.0.1:8123/api", HA_TOKEN="dev", DATA_DIR=data, MEDIA_DIR=f"{data}/media", SHARE_DIR=f"{data}/share")
with open(f"{data}/app.log", "w") as exit_:
    procs.append(subprocess.Popen(["node", f"{REPO}/rootfs/app/server.js"], env=env, stdout=exit_, stderr=subprocess.STDOUT)); time.sleep(1.3)
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        A = await b.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2, color_scheme="dark")
        A.set_default_timeout(8000)
        errs = []; A.on("pageerror", lambda e: errs.append(str(e)))
        await A.goto("http://127.0.0.1:8099/"); await A.wait_for_timeout(1500)
        a = A.locator("cronologia-app")
        # Recompensas off: Rotinas is a tab of the bar, in its place, and not in the menu of Mais
        await a.locator(".tab", has_text="Mais").click(); await A.wait_for_timeout(300)
        rows = [t.strip() for t in await a.locator(".menu-row b").all_inner_texts()]
        check("Rotinas" not in rows, f"the menu of Mais without Rotinas ({rows})")
        await open_more(a, "Rotinas"); await A.wait_for_timeout(600)
        route = await A.evaluate("() => document.querySelector('cronologia-app')._view()")
        check(route.get("name") == "routines", f"its own tab /rotinas ({route})")
        # After the sections by kind, the Esquecidas (and the Mais puladas, when some routine is skipped 80% of the times or more), cards of their
        # own (.left-card): the Lavar a louça of the fake HA, every day and never done
        SECS = ".cat-sec:not(.left-card)"
        heads = [h.split("\n")[0].strip().upper() for h in await a.locator(f"{SECS} .chores-head .overline").all_inner_texts()]
        check(heads == ["ROTINA DA CASA", "REMÉDIOS", "MANUTENÇÃO DA CASA", "CONTAS A PAGAR"], f"sections by kind ({heads})")
        left = [h.split("\n")[0].strip().upper() for h in await a.locator(".cat-sec.left-card .chores-head .overline").all_inner_texts()]
        check(left == ["ESQUECIDAS"], f"then the Esquecidas, at the end ({left})")
        n_cards = await a.locator(".cat-sec").count()
        check(await a.locator(f"{SECS} .chores-head .sec-ic").count() == 4 and await a.locator(".cat-sec .chores-head .sec-ic").count() == n_cards, "each section has its icon (the Esquecidas too)")
        label_text = [r.split("\n")[0] for r in await a.locator("#cat-rotina .cat-row .label").all_inner_texts()]
        check({"Regar as plantas", "Tirar o lixo", "Lavar a louça"} <= set(label_text), f"routines registered ({label_text})")
        check(len(label_text) == len(set(label_text)), "each routine once (not one line per day)")
        garbage = await a.locator("#cat-rotina .cat-row", has_text="Tirar o lixo").inner_text()
        check("toda semana" in garbage and "Aurora" in garbage and "19:00" in garbage, f"how often, who and the time ({garbage.splitlines()[-1]})")
        meds = [r for r in await a.locator("#cat-remedio .cat-row .label").all_inner_texts()]
        check({"Cálcio", "Suplemento de exemplo", "Xarope de exemplo"} <= set(meds) and len(meds) == len(set(meds)), f"medicines, one line each ({meds})")
        mj = await a.locator("#cat-remedio .cat-row", has_text="Xarope").inner_text()
        check("10 ml" in mj and "Aurora" in mj and "toda semana" in mj, f"dose, who and how often ({mj.splitlines()[-1]})")
        man = await a.locator("#cat-manutencao .cat-row", has_text="ar-condicionado").inner_text()
        check("a cada 3 meses" in man and "venceu" in man, f"maintenance: every, and late ({man.splitlines()[-1]})")
        check(await a.locator("#cat-manutencao .cat-row", has_text="ar-condicionado").locator(".hint .late").count() == 1, "the late part in red")
        bat = await a.locator("#cat-manutencao .cat-row", has_text="bateria").inner_text()
        # daqui a 200 dias (o fake-calendars.js); o ano só aparece quando não é o de hoje
        far = date.today() + timedelta(days=200)
        said = f"{far.day} de {'jan fev mar abr mai jun jul ago set out nov dez'.split()[far.month - 1]}"
        check("próxima" in bat and said in bat and (str(far.year) in bat) == (far.year != date.today().year), f"a far one says when ({bat.splitlines()[-1]}; {far})")
        light_power = await a.locator("#cat-conta .cat-row", has_text="Conta de luz").inner_text()
        check("R$" in light_power and "todo mês" in light_power and "vence" in light_power, f"bills: value, how often, due ({light_power.splitlines()[-1]})")
        # The count is in the line above the list (.result-head), not under the title
        status = await a.locator(".result-head .result-n").first.inner_text()
        check("cadastros" in status, f"the line above the list counts them ({status.strip()})")
        await A.screenshot(path=f"{SP}/shots/crc-top.png")
        # search
        box = a.locator(".cat-search input")
        await box.fill("filtro"); await A.wait_for_timeout(300)
        labels = await a.locator(".cat-row .label").all_inner_texts()
        check(labels == ["Trocar o filtro de água"] and await a.locator(".cat-sec").count() == 1, f"Buscar: only what matches, only its section ({labels})")
        await box.fill("aurora"); await A.wait_for_timeout(300)
        labels = await a.locator(".cat-row .label").all_inner_texts()
        check("Tirar o lixo" in labels and "Cálcio" in labels and "Regar as plantas" not in labels, "Buscar by person too")
        await box.fill("xyzw"); await A.wait_for_timeout(300)
        check("Nada com esse nome. Tente outra palavra." in await a.locator(".page").first.inner_text(), "nothing found: says so")
        check(await a.locator(".left-card").count() == 0, "and the Esquecidas hides too (the Procurar is for the whole screen)")
        await a.locator(".cat-search button[aria-label='Limpar a busca']").click(); await A.wait_for_timeout(300)
        check(await a.locator(SECS).count() == 4 and await a.locator("#cat-esquecidas").count() == 1, "Limpar: all sections back, and the Esquecidas")
        # a tap opens it
        await a.locator("#cat-rotina .cat-row", has_text="Regar as plantas").click(); await A.wait_for_timeout(600)
        sheet = a.locator(".sheet")
        check(await sheet.count() == 1 and "Regar as plantas" in await sheet.inner_text(), "a tap opens the routine")
        check(await sheet.locator("button", has_text="Editar").count() >= 1, "with Editar")
        await A.keyboard.press("Escape"); await A.wait_for_timeout(400)
        if await sheet.count(): await sheet.locator(".icon-btn[aria-label='Fechar']").first.click(); await A.wait_for_timeout(400)
        # No + Nova at the end of the cards; the + of this tab opens the Nova rotina, with the Tipo to change
        check(await a.locator(".cat-new").count() == 0, "no + Nova at the end of the cards")
        await a.locator("nav .tab.fab").click(); await A.wait_for_timeout(600)
        check(await sheet.count() == 1 and await sheet.locator(".model.on", has_text="Rotina").count() == 1, "the + opens the Nova rotina")
        # Novo remédio from here (the Tipo), 2x a day: one line with both times
        await sheet.locator(".model", has_text="Remédio").click(); await A.wait_for_timeout(600)
        check(await sheet.count() == 1 and "Remédio" in await sheet.inner_text(), "Novo remédio opens the form")
        await sheet.locator("textarea.ev-title-input").fill("Zinco")
        await sheet.locator("input[aria-label='Dose']").fill("1 comprimido")  # O Tenho em casa também fala em dose
        await sheet.locator(".pick", has_text="2x").click(); await A.wait_for_timeout(200)
        await sheet.locator(".btn.primary", has_text="Adicionar").click(); await A.wait_for_timeout(2500)
        await a.locator(".tab", has_text="Mais").click(); await A.wait_for_timeout(300)
        await open_more(a, "Rotinas"); await A.wait_for_timeout(800)
        vc = a.locator("#cat-remedio .cat-row", has_text="Zinco")
        txt = await vc.first.inner_text() if await vc.count() else ""
        n_rows = await a.locator(".cat-row").count()
        st = (await a.locator(".result-head .result-n").first.inner_text()).strip()
        check(st.startswith(f"{n_rows} cadastros"), f"the line above the list counts the lines ({st} / {n_rows})")
        check(await vc.count() == 1 and "08:00, 20:00" in txt, f"a medicine twice a day: one line with both times ({txt.splitlines()[-1] if txt else ''})")
        await a.locator("#cat-remedio").screenshot(path=f"{SP}/shots/crc-remedio.png")
        # reload keeps the tab
        await A.reload(); await A.wait_for_timeout(1800)
        check(await a.locator(SECS).count() == 4, "reload: still on Rotinas")
        # desktop
        await A.set_viewport_size({"width": 1280, "height": 860}); await A.wait_for_timeout(600)
        await A.screenshot(path=f"{SP}/shots/crc-desk.png")
        # No computador, os cadastros achados pelo teclado
        where = lambda: A.evaluate("""() => { let x = document.activeElement;
          while (x && x.shadowRoot && x.shadowRoot.activeElement) x = x.shadowRoot.activeElement;
          const l = x.closest('.cat-line');
          return [x.matches('.cat-search input') ? 'busca' : x.classList.contains('cat-edit') ? 'lápis' : x.classList.contains('cat-row') ? 'nome' : x.localName, l ? l.querySelector('.label').textContent.trim() : '']; }""")
        async def squeeze(*key_names):
            for t in key_names: await A.keyboard.press(t); await A.wait_for_timeout(60)
            return await where()
        await box.click(); await box.fill("aurora"); await A.wait_for_timeout(300)
        names = [t.strip() for t in await a.locator(f"{SECS} .cat-row .label").all_inner_texts()]
        passed = [await squeeze("ArrowDown") for _ in names]
        check(len(names) > 2 and passed == [["nome", n] for n in names], f"da busca, a seta para baixo passa por todos os cadastros, de um cartão para o outro ({names})")
        await A.screenshot(path=f"{SP}/shots/crc-setas.png")
        check(await squeeze("Home") == ["nome", names[0]] and await squeeze("ArrowRight") == ["lápis", names[0]] and await squeeze("ArrowDown") == ["nome", names[1]], "para o lado, o lápis da mesma linha; dele, a seta para baixo vai para o cadastro seguinte")
        check(await squeeze("ArrowUp", "ArrowUp") == ["busca", ""], "para cima no primeiro, a busca")
        after = await squeeze("Tab")
        check(after[1] == "" and after[0] != "busca", f"o Tab pula os cadastros ({after})")
        await box.focus(); await squeeze("ArrowDown", "Enter"); await A.wait_for_timeout(600)
        check(await sheet.count() == 1 and names[0] in await sheet.inner_text(), "o Enter abre o cadastro")
        await A.keyboard.press("Escape"); await A.wait_for_timeout(400)
        check(not errs, f"no page errors {errs[:2]}")
        await b.close()
try: asyncio.run(main())
finally:
    for pr in procs: pr.kill()
print(f"{n_ok} checks passed" + (f", FAILED: {failed}" if failed else ""))
