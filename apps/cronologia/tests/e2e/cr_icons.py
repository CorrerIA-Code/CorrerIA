# CronologIA: nas janelas de adicionar (Evento, Rotina, Remédio, Manutenção, Conta), na janela da conta, no Editar dela com os Anexos e nos Gráficos,
# todo botão com texto tem o ícone antes do nome, e nenhum nome corta: no celular (360 px) o no-clipping.js pode tirar o ícone de uma fileira, só quando
# o nome não cabe; no computador (1280 px), as escolhas ficam com o ícone.
import os as _os
CRONOLOGIA = _os.environ.get("E2E_CRONOLOGIA", "")
import asyncio, os, subprocess, time, shutil
from playwright.async_api import async_playwright
SP = _os.environ["E2E_TMP"]
REPO = CRONOLOGIA
n_ok, failed = 0, []
def check(c, label):
    global n_ok
    print(("PASS " if c else "FAIL ") + label, flush=True)
    if c: n_ok += 1
    else: failed.append(label)
data = f"{SP}/cri-data"; shutil.rmtree(data, ignore_errors=True)
os.makedirs(f"{data}/media"); os.makedirs(f"{data}/share"); os.makedirs(f"{SP}/shots", exist_ok=True)
with open(f"{data}/fake.log", "w") as exit_:
    procs = [subprocess.Popen(["node", f"{REPO}/dev/fake-ha.mjs"], env=dict(os.environ, TZ="America/Sao_Paulo", FAKE_MEDIA_DIR=f"{data}/media"), stdout=exit_, stderr=subprocess.STDOUT)]
time.sleep(0.6)
aenv = dict(os.environ, TZ="America/Sao_Paulo", CRONOLOGIA_DEV="1", HA_WS_URL="ws://127.0.0.1:8123/api/websocket", HA_REST_URL="http://127.0.0.1:8123/api", HA_TOKEN="dev", DATA_DIR=data, MEDIA_DIR=f"{data}/media", SHARE_DIR=f"{data}/share")
with open(f"{data}/app.log", "w") as exit_:
    procs.append(subprocess.Popen(["node", f"{REPO}/rootfs/app/server.js"], env=aenv, stdout=exit_, stderr=subprocess.STDOUT))
time.sleep(1.2)

# os botões com texto, à vista, dentro de onde: sem o ícone, cortados e quantos o no-clipping.js deixou sem o ícone. Ficam de
# fora as letras dos dias, as células do mês, o campo de hora e de data e os botões com avatar, bolinha de cor ou pizza.
BUTTONS = """(el, sel) => {
  const out = { total: 0, sem: [], cortado: [], tirados: [] };
  for (const onde of el.renderRoot.querySelectorAll(sel)) for (const b of onde.querySelectorAll('button')) {
    if (!b.getClientRects().length) continue;
    const t = (b.textContent || '').replace(/\\s+/g, ' ').trim();
    if (!t || b.matches('.wdp, .pickf, .wp-cell, .cal-day, .cal-month, .cal-title, .bring-row') || b.querySelector('.dot, .cat-dot, .avatar, .pie, .chk')) continue;
    out.total++;
    if (!b.querySelector(':scope > svg')) out.sem.push(t);
    else if (b.classList.contains('choice-no-ic')) out.tirados.push(t);
    const partes = [b, ...b.querySelectorAll('span')];
    if (partes.some((e) => e.clientWidth && e.scrollWidth > e.clientWidth + 1)) out.cortado.push(t);
  }
  return out;
}"""

# os campos de cada janela que ganharam o ícone, nas capturas
FIELDS = {"Rotina": ["Repete", "Até quando"], "Remédio": ["Horários", "Repete", "Por quanto tempo"], "Manutenção": ["A cada", "Mostrar na tela inicial"], "Conta": ["Repete"]}

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for width in (360, 1280):
            ctx = await b.new_context(viewport={"width": width, "height": 820}, timezone_id="America/Sao_Paulo", locale="pt-BR", device_scale_factor=2, color_scheme="light")
            ctx.set_default_timeout(8000)
            A = await ctx.new_page(); errs = []
            A.on("pageerror", lambda e: errs.append(str(e)))
            await A.goto("http://127.0.0.1:8099/"); await A.wait_for_timeout(1800)
            a = A.locator("cronologia-app")

            async def checks(name, sel=".sheet"):
                await A.wait_for_timeout(500)  # o no-clipping.js confere depois de desenhar
                r = await a.evaluate(BUTTONS, sel)
                check(r["total"] > 0 and not r["sem"], f"{width} px › {name}: {r['total']} botões com texto, todos com o ícone {r['sem']}")
                check(not r["cortado"], f"{width} px › {name}: nenhum nome cortado {r['cortado']}")
                if width >= 1000: check(not r["tirados"], f"{width} px › {name}: o no-clipping.js não tirou nenhum ícone {r['tirados']}")
                elif r["tirados"]: print(f"     {name}: o no-clipping.js tirou o ícone de {r['tirados']}")
                return r

            async def add(kind=None):
                new_one = a.locator(".top-acts .btn.new-button", has_text="Adicionar")
                await (new_one if await new_one.count() and await new_one.is_visible() else a.locator(".tab.fab")).click(); await A.wait_for_timeout(400)
                if kind: await a.locator(".sheet .model", has_text=kind).click(); await A.wait_for_timeout(400)

            async def close():
                await a.locator(".sheet .icon-btn[aria-label='Fechar']").first.click(); await A.wait_for_timeout(400)
                if await a.locator(".leave-backdrop .leave-discard").count():  # «Salvar as mudanças?»
                    await a.locator(".leave-backdrop .leave-discard").click(); await A.wait_for_timeout(400)

            await add()
            rep = a.locator(".sheet .seg.rep-seg button")
            check([t.strip() for t in await rep.all_inner_texts()] == ["Não", "Todo dia", "Toda semana", "Todo mês", "Todo ano", "Outro"], f"{width} px › Compromisso: o Repete com os nomes da rotina, e o Outro")
            check(await a.locator(".sheet .seg.rep-seg button > svg").count() == 6, f"{width} px › Compromisso: o Repete com os seis ícones")
            await checks("Compromisso")
            await a.locator(".sheet .field", has=A.locator(".seg.rep-seg")).first.screenshot(path=f"{SP}/shots/cri-{width}-evento.png")
            await close()
            for kind, more in (("Rotina", "Até uma data"), ("Remédio", "Por alguns dias"), ("Manutenção", None), ("Conta", None)):
                await add(kind)
                if more: await a.locator(".sheet .pick", has_text=more).click(); await A.wait_for_timeout(300)
                await checks(kind)
                for k, field in enumerate(FIELDS[kind]):
                    f = a.locator(".sheet .field", has=A.locator(".flabel", has_text=field)).first
                    if await f.count(): await f.screenshot(path=f"{SP}/shots/cri-{width}-{kind.lower()}-{k}.png")
                await close()
            # a conta da Agora: a janela e, no Editar, os Anexos (o que é o arquivo; Os Anexos só no Editar)
            account = a.locator(".bill", has_text="Conta de luz").locator(".bill-main")
            if await account.count():
                await account.first.click(); await A.wait_for_timeout(600)
                await checks("Conta de luz")
                await a.locator(".sheet .sheet-actions button", has_text="Editar").first.click(); await A.wait_for_timeout(600)
                # Sem o seletor do que é; o Escolher arquivo e o Tirar foto com o ícone
                check(await a.locator(".sheet .attachment-labels").count() == 0 and await a.locator(".sheet .attachment-add .attachment-pick > svg").count() == 2, f"{width} px › Anexos: Escolher arquivo e Tirar foto com o ícone")
                await checks("Conta de luz (Anexos)")
                await close()
            # os Gráficos: o período (os mesmos do Relatório, e o Outro)
            await a.evaluate("(el) => el._go('/graficos')"); await A.wait_for_timeout(1500)
            if await a.locator("#cg-filtros .grouping.is-closed").count(): await a.locator("#cg-filters-l").click(); await A.wait_for_timeout(400)
            sec = a.locator("#cg-filtros .per-field .pick")
            check(await a.locator("#cg-filtros .per-field .pick > svg").count() == await sec.count() == 8, f"{width} px › Gráficos: os oito períodos com o ícone")
            if await sec.count():
                await checks("Gráficos (Filtros)", ".g-filters")
                await a.locator(".g-filters").first.screenshot(path=f"{SP}/shots/cri-{width}-graficos.png")
            check(not errs, f"{width} px: nenhum erro na página {errs}")
            await ctx.close()
        await b.close()
try:
    asyncio.run(main())
finally:
    for pr in procs: pr.kill()
print(f"{n_ok} checks passed" if not failed else f"{len(failed)} FAILED, {n_ok} passed")
