# CronologIA: os cartões Mais puladas e Esquecidas no fim de Mais › Rotinas, com o Fazer hoje e o Mudar a repetição em cada linha, no celular (um
# embaixo do outro) e no computador (lado a lado, da mesma altura); o Abrir tudo também fecha os dois. Cada cartão na largura toda, um embaixo do
# outro; no computador, as rotinas dele em duas colunas, com a linha fina em pé entre elas (até embaixo, também com um número ímpar); no celular, uma
# coluna. E: nas Mais puladas, só a pulada em 80% ou mais das vezes, com a taxa na linha. E: com a Conversa aberta e fixada (?painel=1&conversa=1), a
# ficha de uma rotina abre no lugar livre à esquerda da Conversa, sem encostar nela, com o Quem fez de 50 px (o Todos também), o Pular e o Amanhã
# iguais, o Duplicar e o Editar iguais e a lixeira à esquerda. As rotinas são as da casa do HA simulado (inventadas); as pessoas, Ana e Beto.
import contextlib
import os, sys, asyncio, datetime
from zoneinfo import ZoneInfo
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stack_lib import Stack, URL, SP, check, summary
from more_lib import open_more
from playwright.async_api import async_playwright

st = Stack("cresq", data={"app": {"who_pick": True, "score": {"enabled": True, "participants": ["Ana", "Beto"], "period": "semana"}}})
TODAY = datetime.datetime.now(ZoneInfo("America/Sao_Paulo")).date()
# a cada 30 dias, desde 89 dias atrás, nunca feita: a próxima é amanhã (o Fazer hoje aparece)
st.create("calendar.casa", {"summary": "Limpar filtro", "dtstart": (TODAY - datetime.timedelta(days=89)).isoformat(), "dtend": (TODAY - datetime.timedelta(days=88)).isoformat(), "rrule": "FREQ=DAILY;INTERVAL=30", "description": "#rotina\nQuem faz: Ana\nPontos: 10"})

# a cada 2 dias, desde 12 dias atrás: pulada 2 vezes e feita 1 (67%), fica de fora das Mais puladas
st.create("calendar.casa", {"summary": "Regar a horta", "dtstart": (TODAY - datetime.timedelta(days=12)).isoformat(), "dtend": (TODAY - datetime.timedelta(days=11)).isoformat(), "rrule": "FREQ=DAILY;INTERVAL=2", "description": "#rotina\nQuem faz: Beto\nPontos: 5"})

# Pular as primeiras vezes de uma rotina dos últimos 12 dias e marcar Feito as seguintes: o aquário (a cada 3 dias,
# desde 9 dias atrás), as duas de antes de hoje, puladas (100%)
SKIP = """async ([nome, pular, fazer]) => { const el = document.querySelector('cronologia-app'); const hoje = new Date(); hoje.setHours(0, 0, 0, 0);
  const vezes = el._store.query(new Date(hoje.getTime() - 12 * 86400000), hoje).filter((e) => e.summary === nome).sort((x, y) => x.start - y.start);
  for (const e of vezes.slice(0, pular)) await el.api.skipCheck(e.key);
  for (const e of vezes.slice(pular, pular + fazer)) await el.api.setCheck(e.key, true, 'rotina', 'Beto');
  return vezes.length; }"""
CASH = "(el) => { const r = (q) => { const x = el.renderRoot.querySelector(q); if (!x) return null; const b = x.getBoundingClientRect(); return [b.left, b.top, b.width, b.height]; }; return [r('#cat-puladas'), r('#cat-esquecidas'), r('#cat-rotina')]; }"
# as linhas de um cartão: [esquerda, alto, largura, altura, a linha em pé (o box-shadow inset)]
ROWS = "(c) => [...c.querySelectorAll(':scope > .left-line')].map((l) => { const b = l.getBoundingClientRect(); return [b.left, b.top, b.width, b.height, getComputedStyle(l).boxShadow.includes('inset')]; })"


def columns(tag, name, ls, two_of):
    """No computador, duas colunas na ordem (a da esquerda com a linha em pé, até embaixo); no celular, uma."""
    if not ls:
        return check(False, f"{tag}: {name} sem linhas")
    if not two_of:
        return check(all(abs(x[0] - ls[0][0]) < 1 and abs(x[2] - ls[0][2]) < 1 and not x[4] for x in ls) and all(b[1] >= a[1] + a[3] - 1 for a, b in zip(ls, ls[1:])), f"{tag}: {name}, uma coluna ({len(ls)} linhas)")
    left, dir_ = ls[0::2], ls[1::2]
    ok = all(abs(x[0] - ls[0][0]) < 1 and x[4] for x in left) and all(x[0] >= ls[0][0] + ls[0][2] - 1 and not x[4] for x in dir_)
    ok = ok and all(abs(a[1] - b[1]) < 1 and abs(a[2] - b[2]) < 2 for a, b in zip(left, dir_))  # cada linha, as duas lado a lado
    # a linha em pé sem falha, da primeira à última da esquerda (com um número ímpar, a última fica sozinha)
    ok = ok and all(abs(b[1] - (a[1] + a[3])) < 1 for a, b in zip(left, left[1:]))
    return check(ok, f"{tag}: {name}, duas colunas com a linha em pé até embaixo ({len(ls)} linhas{', a última sozinha' if len(ls) % 2 else ''})")


async def routine_list(A, a):
    await open_more(a, "Rotinas", 800)
    await a.locator("#cat-esquecidas").wait_for(timeout=8000)


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        errs = []
        for w, h in ((390, 844), (1280, 900)):
            tag = f"{w} px"
            ctx = await b.new_context(viewport={"width": w, "height": h}, device_scale_factor=2 if w < 1000 else 1, timezone_id="America/Sao_Paulo", locale="pt-BR")
            ctx.set_default_timeout(8000)
            A = await ctx.new_page()
            A.on("pageerror", lambda e: errs.append(str(e)))
            await A.goto(URL); await A.wait_for_timeout(1800)
            a = A.locator("cronologia-app")
            if w < 1000:
                n = await A.evaluate(SKIP, ["Limpar o aquário", 2, 0])
                check(n >= 3, f"o aquário na agenda ({n} vezes)")
                n = await A.evaluate(SKIP, ["Regar a horta", 2, 1])
                check(n >= 5, f"a horta na agenda ({n} vezes)")
                await A.wait_for_timeout(800)
            await routine_list(A, a)
            pul, left = a.locator("#cat-puladas"), a.locator("#cat-esquecidas")
            await wait_for_text(pul, "Limpar o aquário")
            tp, te = await pul.inner_text(), await left.inner_text()
            check("Mais puladas" in tp and "pulada 2 de 2 vezes (100%) em 90 dias · nunca feita" in tp, f"{tag}: Mais puladas, com a taxa e quando foi feita ({tp[:120]!r})")
            check("Regar a horta" not in tp, f"{tag}: a pulada em menos de 80% das vezes fica de fora (2 de 3)")
            check("Esquecidas" in te and "Lavar a louça" in te and "Todo dia" in te and "nunca feita" in te, f"{tag}: Esquecidas, com a frequência e o nunca feita ({te[:160]!r})")
            check("Limpar filtro" in te and "A cada 30 dias" in te, f"{tag}: a de 30 dias, nunca feita em 89 dias")
            # a pior primeiro (a louça, 20 dias de todo dia, antes do resto)
            names = [t.strip() for t in await left.locator(".left-row .label").all_inner_texts()]
            check(names and names[0] == "Lavar a louça", f"{tag}: a pior primeiro ({names})")
            late = await left.locator(".left-row .hint .late").first.evaluate("(x) => getComputedStyle(x).color")
            normal = await left.locator(".left-row .hint").first.evaluate("(x) => getComputedStyle(x).color")
            check(late != normal, f"{tag}: o atraso em vermelho ({late})")
            check(await left.locator(".left-ring .ring2").count() == len(names), f"{tag}: o anel quantos de quantos em cada uma")
            # os dois cartões: no fim, depois das seções
            speakers = await a.evaluate(CASH)
            end = await a.evaluate("(el) => { const s = [...el.renderRoot.querySelectorAll('.panel.cat-sec:not(.left-card)')].pop(); return s.getBoundingClientRect().bottom; }")
            check(speakers[0][1] >= end - 1, f"{tag}: no fim de Mais › Rotinas")
            # Um embaixo do outro, os dois na largura toda (a das seções de cima), também no computador
            check(speakers[1][1] > speakers[0][1] + speakers[0][3] - 1 and all(abs(c[0] - speakers[2][0]) < 1 and abs(c[2] - speakers[2][2]) < 1 for c in speakers[:2]), f"{tag}: um embaixo do outro, na largura toda ({speakers})")
            for name, card in (("Mais puladas", pul), ("Esquecidas", left)):
                columns(tag, name, await card.evaluate(ROWS), w >= 1000)
            if w < 1000:
                wid = await A.evaluate("() => document.documentElement.scrollWidth")
                check(wid <= w, f"{tag}: nada passa da largura ({wid})")
            # os botões de cada linha: do mesmo tamanho, na mesma altura
            pair = left.locator(".left-line", has_text="Limpar filtro").locator(".left-actions.two")
            bs = [await x.bounding_box() for x in await pair.locator(".btn").all()]
            check(len(bs) == 2 and abs(bs[0]["width"] - bs[1]["width"]) < 2 and abs(bs[0]["y"] - bs[1]["y"]) < 1 and all(abs(x["height"] - 50) < 1.5 for x in bs), f"{tag}: Fazer hoje e Mudar a repetição do mesmo tamanho, 50 px ({[round(x['width']) for x in bs]})")
            # a de hoje (a louça, todo dia), só o Mudar a repetição: a largura toda da linha
            so = left.locator(".left-line", has_text="Lavar a louça").locator(".left-actions")
            one, row_b = await so.locator(".btn").bounding_box(), await so.bounding_box()
            check(await so.locator(".btn").count() == 1 and abs(one["width"] - row_b["width"]) < 1, f"{tag}: um botão só, a largura toda ({round(one['width'])} de {round(row_b['width'])})")
            await A.screenshot(path=f"{SP}/shots/cresq-rotinas-{w}.png", full_page=True)
            await pul.screenshot(path=f"{SP}/shots/cresq-puladas-{w}.png")
            await left.screenshot(path=f"{SP}/shots/cresq-esquecidas-{w}.png")
            # o Abrir tudo e o Fechar tudo também cuidam dos dois
            dt = a.locator(".cat-search-box .fold-all-button")
            if "Fechar" not in (await dt.inner_text()): await dt.click(); await A.wait_for_timeout(200)
            await dt.click(); await A.wait_for_timeout(300)
            check("folded" in (await pul.get_attribute("class")).split() and "folded" in (await left.get_attribute("class")).split(), f"{tag}: o Fechar tudo fecha os dois")
            await dt.click(); await A.wait_for_timeout(300)
            check("folded" not in (await left.get_attribute("class")).split(), f"{tag}: o Abrir tudo abre")
            if w >= 1000:
                # Mudar a repetição: o Editar da rotina
                await left.locator(".left-freq").first.click(); await A.wait_for_timeout(600)
                f = await a.evaluate("(el) => el._form && [el._form.mode, el._form.title]")
                check(await a.locator(".sheet").count() == 1 and f == ["edit", "Lavar a louça"], f"{tag}: Mudar a repetição abre o Editar da rotina ({f})")
                await A.keyboard.press("Escape"); await A.wait_for_timeout(400)
                if await a.locator(".sheet").count(): await A.keyboard.press("Escape"); await A.wait_for_timeout(400)
                # Fazer hoje: a de amanhã vem para hoje (e a linha perde o botão)
                row = left.locator(".left-line", has_text="Limpar filtro")
                await row.locator(".left-today").click(); await A.wait_for_timeout(1200)
                today = [e for e in st.events("calendar.casa", TODAY.isoformat() + "T00:00:00-03:00", (TODAY + datetime.timedelta(days=1)).isoformat() + "T00:00:00-03:00", "Limpar filtro")]
                check(len(today) == 1, f"{tag}: Fazer hoje traz a de amanhã para hoje ({len(today)})")
                await wait_for(lambda: row.locator(".left-today").count(), 0)
                check(await row.locator(".left-today").count() == 0, f"{tag}: e o Fazer hoje some da linha")
            await ctx.close()

        # a ficha ao lado da Conversa fixada do CorrerIA
        ctx = await b.new_context(viewport={"width": 1920, "height": 1080}, timezone_id="America/Sao_Paulo", locale="pt-BR")
        ctx.set_default_timeout(8000)
        A = await ctx.new_page()
        A.on("pageerror", lambda e: errs.append(str(e)))
        await A.goto(URL + "?painel=1&conversa=1"); await A.wait_for_timeout(2000)
        a = A.locator("cronologia-app")
        await A.evaluate("postMessage({conversa: {aberta: true, fixa: true}}, location.origin)"); await A.wait_for_timeout(500)
        slot = await a.locator("#place-conversation").bounding_box()
        check(slot is not None and slot["width"] > 200, f"a Conversa aberta e fixada: o lugar dela ({slot})")
        OPEN = "(nome) => { const el = document.querySelector('cronologia-app'); const r = (el._ix().routines || []).find((x) => x.summary === nome && !x.done); if (r) el._openIndexItem(r); return !!r; }"
        opened = await A.evaluate(OPEN, "Tirar o lixo")
        await A.wait_for_timeout(600)
        sh = a.locator(".sheet")
        box = await sh.bounding_box() if await sh.count() else None
        check(opened and box is not None, "a ficha de uma rotina de hoje abre")
        if box:
            outside = box["x"] + box["width"] <= slot["x"] - 8 or box["x"] >= slot["x"] + slot["width"]
            check(outside and box["x"] >= 0, f"a ficha não fica embaixo da Conversa ({box['x']:.0f}+{box['width']:.0f} até {slot['x']:.0f})")
            middle = box["x"] + box["width"] / 2
            check(abs(middle - (slot["x"] - 16) / 2) < 12, f"no meio do lugar livre ({middle:.0f})")
            who = [await x.bounding_box() for x in await sh.locator(".who-grid.inline .who-btn").all()]
            check(len(who) == 3 and all(abs(x["height"] - 50) < 1.5 for x in who), f"Quem fez: Ana, Beto e Todos com 50 px ({[round(x['height']) for x in who]})")
            check(len(who) == 3 and abs(who[0]["width"] - who[1]["width"]) < 2 and abs(who[0]["y"] - who[1]["y"]) < 1 and who[2]["y"] > who[0]["y"], "as duas pessoas iguais na linha de cima, o Todos embaixo")
            later = [await x.bounding_box() for x in await sh.locator(".kind-later > .btn").all()]
            check(len(later) >= 2 and max(x["width"] for x in later) - min(x["width"] for x in later) < 2 and len({round(x["y"]) for x in later}) == 1, f"Pular e Amanhã iguais, numa linha ({[round(x['width']) for x in later]})")
            foot = [await x.bounding_box() for x in await sh.locator(".sheet-actions > .btn").all()]
            # A divisão entre Duplicar e Editar alinha com a dos dois botões de cima (Pular e Amanhã)
            check(len(foot) == 3 and len(later) >= 2 and foot[0]["x"] < foot[1]["x"] < foot[2]["x"] and abs(foot[0]["width"] - 50) < 1.5 and abs(foot[2]["x"] - later[1]["x"]) < 2,
                  f"a lixeira quadrada à esquerda, Duplicar e Editar divididos como Pular e Amanhã ({[round(x['x']) for x in foot]}, {[round(x['x']) for x in later]})")
            await A.screenshot(path=f"{SP}/shots/cresq-ficha-conversa.png")
        await A.keyboard.press("Escape"); await A.wait_for_timeout(400)
        # sem a Conversa: no meio da tela, como sempre
        await A.evaluate("postMessage({conversa: {aberta: false}}, location.origin)"); await A.wait_for_timeout(500)
        await A.evaluate(OPEN, "Tirar o lixo"); await A.wait_for_timeout(600)
        box2 = await a.locator(".sheet").bounding_box() if await a.locator(".sheet").count() else None
        free = await a.evaluate("(el) => el.hasAttribute('chat-lado')")
        check(box2 is not None and not free and box2["x"] + box2["width"] / 2 > 960, f"sem a Conversa, a ficha como sempre ({box2 and round(box2['x'])})")
        await ctx.close()
        check(not errs, f"sem erros na página {errs[:2]}")
        await b.close()
    st.stop()
    summary()


async def wait_for(fn, target, tries=24):
    for _ in range(tries):
        if await fn() == target: return
        await asyncio.sleep(0.25)


async def wait_for_text(loc, t, tries=32):
    for _ in range(tries):
        with contextlib.suppress(Exception):
            if t in await loc.inner_text(): return
        await asyncio.sleep(0.25)

asyncio.run(main())
