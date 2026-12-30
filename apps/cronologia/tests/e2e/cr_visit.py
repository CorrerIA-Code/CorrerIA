# CronologIA: a Visita em casa na Tela cheia (?painel=1&conversa=1). O CorrerIA diz conversa.visita (sem ela, sem o botão; true, há visita); o toque
# manda {painel: "visita"}. Com visita, saem do painel, e do Procurar dele, os remédios e as contas; os compromissos, as rotinas e o relógio ficam.
# Tudo inventado.
import sys, os, asyncio
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stack_lib import Stack, URL, SP, check, summary
from playwright.async_api import async_playwright

st = Stack("crvisita", data={"app": {"score": {"enabled": True, "participants": ["Davi", "Aurora"], "period": "semana"}}})
# um remédio atrasado, uma conta que vence hoje e uma rotina, sem depender da hora em que o teste roda
HOME = """() => { const el = document.querySelector('cronologia-app'), h = el._home, hoje = new Date(); hoje.setHours(0, 0, 0, 0);
  const pad = (n) => String(n).padStart(2, '0'), ymd = `${hoje.getFullYear()}-${pad(hoje.getMonth() + 1)}-${pad(hoje.getDate())}`;
  const cal = h.calendars ? h.calendars[0].entity_id : 'calendar.casa';
  const med = { key: cal + '|rx|1', cal, uid: 'rx', kind: 'remedio', summary: 'Remédio X', dose: '1 comprimido', who: 'Davi', start: hoje.toISOString(), time: '00:01', allDay: false, taken: null, state: 'atrasado' };
  const conta = { id: 'c1', descricao: 'Conta de luz', valor: 120, vencimento: ymd, pago: false, categoria: 'Casa' };
  el._home = { ...h, meds: [med], catalog: [...(h.catalog || []), { ...med, next: ymd, late: true }],
    gerencia: { ...(h.gerencia || {}), ligado: true, erro: null, avisos: [], contas: [conta] } }; el.requestUpdate(); }"""
SEND = "(c) => postMessage({ conversa: { aberta: false, pedir: true, adicionar: true, youtube: true, spotify: true, ...c } }, location.origin)"
TEXT = "() => document.querySelector('cronologia-app').renderRoot.querySelector('.wall-panel .full-cols').innerText"


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        errs = []
        for w, h, theme_name in ((1700, 900, "light"), (1560, 900, "dark"), (1440, 900, "light"), (1280, 800, "dark"), (1100, 800, "light")):
            ctx = await b.new_context(viewport={"width": w, "height": h}, color_scheme=theme_name, timezone_id="America/Sao_Paulo", locale="pt-BR")
            ctx.set_default_timeout(8000)
            A = await ctx.new_page()
            A.on("pageerror", lambda e: errs.append(str(e)))
            await A.add_init_script("window.__msgs = []; addEventListener('message', (e) => { if (e.data && e.data.painel) window.__msgs.push(e.data.painel); });")
            await A.goto(URL + "?painel=1&conversa=1"); await A.wait_for_timeout(1800)
            a = A.locator("cronologia-app")
            await A.evaluate("() => { const el = document.querySelector('cronologia-app'); el._pushHome = el._loadHome = () => {}; }")
            await A.evaluate(HOME); await A.evaluate(SEND, {}); await A.wait_for_timeout(400)
            bt = a.locator(".brand-head .visit-btn")
            check(await bt.count() == 0, f"{w}: sem a opção no CorrerIA, sem o botão")
            await A.evaluate(SEND, {"visita": False}); await A.wait_for_timeout(400)
            check(await bt.count() == 1 and await bt.get_attribute("aria-pressed") == "false", f"{w}: o botão Visita")
            t = await A.evaluate(TEXT)
            check("Remédio X" in t and "Conta de luz" in t, f"{w}: sem visita, o remédio e a conta no painel")
            # o alto: os botões cabem na linha, sem passar da tela nem um por cima do outro
            speakers = await a.locator(".brand-head .full-btn").evaluate_all("(els) => els.map((e) => { const r = e.getBoundingClientRect(); return [r.left, r.right, r.top, r.bottom]; })")
            ok = all(x[1] <= y[0] + 0.5 or x[3] <= y[2] + 0.5 for x, y in zip(speakers, speakers[1:])) and speakers[-1][1] <= w + 0.5
            check(ok and max(x[3] for x in speakers) < 140, f"{w}: os botões do alto cabem ({[round(x[1] - x[0]) for x in speakers]})")
            check(await A.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"{w}: nada passa da largura")
            await A.screenshot(path=f"{SP}/shots/crvisita-{w}-antes.png")
            field = a.locator(".wall-search input").first
            await field.fill("remédio x"); await A.wait_for_timeout(500)
            check("Remédio X" in " ".join(await a.locator(".wall-finding").all_inner_texts()), f"{w}: sem visita, o Procurar acha o remédio")
            await field.fill("")
            await bt.click(); await A.wait_for_timeout(150)
            check((await A.evaluate("window.__msgs.filter((m) => m === 'visita').length")) == 1, f"{w}: o toque avisa o CorrerIA")
            await A.evaluate(SEND, {"visita": True}); await A.wait_for_timeout(500)
            t = await A.evaluate(TEXT)
            check("Remédio X" not in t and "Conta de luz" not in t and "R$" not in t, f"{w}: com visita, sem o remédio, a conta nem valor")
            check(await bt.get_attribute("aria-pressed") == "true" and "on" in (await bt.get_attribute("class")).split(), f"{w}: o botão marcado")
            await A.screenshot(path=f"{SP}/shots/crvisita-{w}-com.png")
            for q, some in (("remédio x", "Remédio X"), ("conta de", "Conta de luz")):
                await field.fill(q); await A.wait_for_timeout(500)
                findings = " ".join(await a.locator(".wall-finding").all_inner_texts())
                check(some not in findings, f"{w}: o Procurar não acha «{some}» ({findings[:60]})")
            await field.fill("")
            await A.evaluate(SEND, {"visita": False}); await A.wait_for_timeout(500)
            t = await A.evaluate(TEXT)
            check("Remédio X" in t and "Conta de luz" in t, f"{w}: a visita foi embora, tudo volta")
            await ctx.close()
        check(not errs, f"sem erro na página ({errs[:2]})")
        await b.close()

asyncio.run(main())
st.stop()
summary()
