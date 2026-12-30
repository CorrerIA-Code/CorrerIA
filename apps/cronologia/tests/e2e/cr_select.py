# CronologIA 1.114.0: Mais › Rotinas › Selecionar, como nos outros apps da família. Selecionar (ou segurar o dedo numa
# linha) marca vários cadastros de um tipo só (os de outro tipo ficam apagados); Todos e Nenhum; o X e o Voltar do celular
# saem. Embaixo, Apagar e Alterar N: Quem faz, Pontos e Cômodos (cada um em Manter de início), deste em diante; depois, o
# aviso com Desfazer. Apagar pede a confirmação. A casa do HA simulado (dev/fake-ha.mjs), inventada.
import os as _os
CRONOLOGIA = _os.environ.get("E2E_CRONOLOGIA", "")
import asyncio, os, subprocess, time, shutil
from playwright.async_api import async_playwright
from more_lib import open_more
SP = _os.environ["E2E_TMP"]; REPO = CRONOLOGIA
n_ok, failed = 0, []
def check(c, label):
    global n_ok
    print(("PASS " if c else "FAIL ") + label, flush=True)
    if c: n_ok += 1
    else: failed.append(label)
data = f"{SP}/crsel-data"; shutil.rmtree(data, ignore_errors=True); os.makedirs(f"{data}/media"); os.makedirs(f"{data}/share"); os.makedirs(f"{SP}/shots", exist_ok=True)
procs = [subprocess.Popen(["node", f"{REPO}/dev/fake-ha.mjs"], env=dict(os.environ, TZ="America/Sao_Paulo", FAKE_MEDIA_DIR=f"{data}/media"), stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)]
time.sleep(0.6)
env = dict(os.environ, TZ="America/Sao_Paulo", CRONOLOGIA_DEV="1", CRONOLOGIA_DEV_INTEGRATIONS="1", HA_WS_URL="ws://127.0.0.1:8123/api/websocket", HA_REST_URL="http://127.0.0.1:8123/api", HA_TOKEN="dev", DATA_DIR=data, MEDIA_DIR=f"{data}/media", SHARE_DIR=f"{data}/share")
with open(f"{data}/app.log", "w") as exit_:
    procs.append(subprocess.Popen(["node", f"{REPO}/rootfs/app/server.js"], env=env, stdout=exit_, stderr=subprocess.STDOUT)); time.sleep(1.3)

OUT_MARK = """(root) => { const W = innerWidth, ruins = [];
  for (const e of root.shadowRoot.querySelectorAll('.sel-bar *, .res-head *, .cat-row')) { const r = e.getBoundingClientRect();
    if (r.width && (r.right > W + 1 || r.left < -1)) ruins.push(e.className || e.tagName); }
  return ruins.slice(0, 4); }"""


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        A = await b.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2, color_scheme="dark")
        A.set_default_timeout(8000)
        errs = []; A.on("pageerror", lambda e: errs.append(str(e)))
        await A.goto("http://127.0.0.1:8099/"); await A.wait_for_timeout(1500)
        a = A.locator("cronologia-app")
        await a.locator(".tab", has_text="Mais").click(); await A.wait_for_timeout(300)
        await open_more(a, "Rotinas"); await A.wait_for_timeout(800)
        label_text = a.locator("#cat-rotina .cat-row")
        check(await a.locator(".sel-start").is_visible(), "o Selecionar acima das seções")
        await a.locator(".sel-start").click(); await A.wait_for_timeout(300)
        check(await a.locator(".sel-head").count() == 1 and "Toque no que quer selecionar" in await a.locator(".sel-head").inner_text(), "selecionando: nada marcado ainda")
        check(await A.evaluate("() => !!(history.state && history.state.rvSel)"), "a seleção é uma entrada do histórico")
        check(await a.locator(".cat-row .sel-mark").count() == await a.locator(".cat-row").count(), "a marca em cada linha")
        # A marca é o primeiro da linha
        check(await A.evaluate("""() => [...document.querySelector('cronologia-app').shadowRoot.querySelectorAll('.cat-row')]
            .every((r) => r.firstElementChild && r.firstElementChild.classList.contains('sel-mark')
              && r.querySelector('.sel-mark').getBoundingClientRect().left < r.querySelector('.tile').getBoundingClientRect().left)"""),
            "a marca na ponta esquerda, antes do ícone")
        check(await a.locator(".add-line", has_text="Nova rotina").count() == 0, "sem os Novo… enquanto seleciona")
        await label_text.filter(has_text="Regar as plantas").click(); await A.wait_for_timeout(200)
        check(await label_text.filter(has_text="Regar as plantas").get_attribute("aria-pressed") == "true", "o toque marca")
        rem = a.locator("#cat-remedio .cat-row").first
        check(await rem.is_disabled(), "um tipo só: os remédios ficam de fora")
        await a.locator(".sel-head .text-btn", has_text="Todos").click(); await A.wait_for_timeout(200)
        n_labels = await label_text.count()
        check(f"{n_labels} selecionados" in await a.locator(".sel-head").inner_text(), f"Todos marca as {n_labels} rotinas")
        await a.locator(".sel-head .text-btn", has_text="Nenhum").click(); await A.wait_for_timeout(200)
        check(await a.locator(".cat-row.sel-on").count() == 0 and not await rem.is_disabled(), "Nenhum desmarca e solta o tipo")
        # Alterar duas rotinas: Quem faz e Pontos
        await label_text.filter(has_text="Regar as plantas").click(); await label_text.filter(has_text="Lavar a louça").click(); await A.wait_for_timeout(200)
        alt = a.locator(".sel-bar .sel-alterar")
        check((await alt.inner_text()).strip() == "Alterar 2", "Alterar diz quantos")
        await A.screenshot(path=f"{SP}/shots/crsel-marcados.png")
        await alt.click(); await A.wait_for_timeout(500)
        sheet = a.locator(".sheet")
        check("Alterar 2 rotinas" in await sheet.locator(".sheet-head").inner_text(), "a janela: Alterar 2 rotinas")
        keeps = await sheet.locator(".pick.keep.on").count()
        check(keeps == await sheet.locator(".field").count(), f"cada campo começa em Manter ({keeps})")
        check(await sheet.locator(".btn.primary", has_text="Salvar").is_disabled(), "sem mudar nada, o Salvar fica inativo")
        await sheet.locator('[data-f="quem"] .pick.person', has_text="Aurora").click()
        if await sheet.locator('[data-f="pontos"]').count():
            await sheet.locator('[data-f="pontos"] .pick', has_text="+20").click()
        await A.screenshot(path=f"{SP}/shots/crsel-alterar.png")
        await sheet.locator(".btn.primary", has_text="Salvar").click(); await A.wait_for_timeout(2500)
        check(await sheet.count() == 0 and await a.locator(".sel-head").count() == 0, "salvo: a janela e a seleção fecham")
        check(await A.evaluate("() => !(history.state && (history.state.rvSel || history.state.rvSheet))"), "sem as entradas da seleção e da janela no histórico")
        toast = a.locator(".toast")
        check("2 cadastros alterados" in await toast.inner_text() and await toast.locator("button", has_text="Desfazer").count() == 1, "o aviso com o Desfazer")
        water_plants = await label_text.filter(has_text="Regar as plantas").inner_text()
        check("Aurora" in water_plants and "Davi" not in water_plants, f"a rotina com quem faz novo ({water_plants.splitlines()[-1]})")
        await toast.locator("button", has_text="Desfazer").click(); await A.wait_for_timeout(2500)
        water2 = await label_text.filter(has_text="Regar as plantas").inner_text()
        check("Davi" in water2 and "Aurora" not in water2, f"o Desfazer volta como era ({water2.splitlines()[-1]})")
        # segurar o dedo num remédio começa com ele marcado; o Voltar do celular sai
        await a.locator("#cat-remedio .cat-row").first.dispatch_event("contextmenu"); await A.wait_for_timeout(300)
        check("1 selecionado" in await a.locator(".sel-head").inner_text(), "segurar o dedo marca o remédio")
        check(await a.locator(".sel-bar .sel-alterar").count() == 1, "remédio: Alterar (quem toma)")
        await A.go_back(); await A.wait_for_timeout(500)
        check(await a.locator(".sel-head").count() == 0, "o Voltar do celular sai da seleção")
        # Mais as Mais puladas e as Esquecidas no fim (.esq-card), que somem enquanto seleciona
        check(await a.locator(".cat-sec:not(.esq-card)").count() == 4, "e fica em Rotinas")
        # uma conta: só Apagar
        await a.locator("#cat-conta .cat-row").first.dispatch_event("contextmenu"); await A.wait_for_timeout(300)
        check(await a.locator(".sel-bar .sel-alterar").count() == 0 and await a.locator(".sel-bar .sel-apagar").count() == 1, "conta: só Apagar")
        await a.locator(".sel-head .icon-btn").click(); await A.wait_for_timeout(500)
        check(await a.locator(".sel-head").count() == 0 and await A.evaluate("() => !(history.state && history.state.rvSel)"), "o X sai e tira a entrada")
        # Apagar, com a confirmação
        name = (await label_text.last.locator(".label").inner_text()).strip()
        before = await label_text.count()
        await a.locator(".sel-start").click(); await label_text.last.click(); await A.wait_for_timeout(200)
        await a.locator(".sel-bar .sel-apagar").click(); await A.wait_for_timeout(500)
        check(f"Apagar “{name[:20]}" in await sheet.inner_text(), f"pede a confirmação ({name})")
        await sheet.locator(".btn", has_text="Apagar").last.click(); await A.wait_for_timeout(2500)
        check(await label_text.count() == before - 1 and await label_text.filter(has_text=name).count() == 0, "apagada")
        check("1 cadastro apagado" in await a.locator(".toast").inner_text(), "o aviso")
        # O Desfazer do Apagar
        await a.locator(".toast button", has_text="Desfazer").click(); await A.wait_for_timeout(2500)
        check(await label_text.count() == before and await label_text.filter(has_text=name).count() == 1, "o Desfazer a traz de volta")
        # 320 px: a barra cabe
        await A.set_viewport_size({"width": 320, "height": 700}); await A.wait_for_timeout(300)
        await a.locator(".sel-start").click(); await label_text.first.click(); await A.wait_for_timeout(300)
        bad = await a.evaluate(OUT_MARK)
        check(not bad, f"320 px: nada para fora {bad}")
        await A.screenshot(path=f"{SP}/shots/crsel-320.png")
        # sair de Rotinas acaba com a seleção
        await a.locator(".tab", has_text="Agora").click(); await A.wait_for_timeout(500)
        check(await A.evaluate("() => !(history.state && history.state.rvSel)"), "outra tela: a entrada da seleção sai")
        check(not errs, f"sem erros na página {errs[:2]}")
        await b.close()
try: asyncio.run(main())
finally:
    for pr in procs: pr.kill()
print(f"{n_ok} checks passed" + (f", FAILED: {failed}" if failed else ""))
