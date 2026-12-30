"""CronologIA 1.223.0: no computador, o botão ao lado do nome recolhe a barra do lado para só os ícones das telas, a tela ganha a largura e o
aparelho lembra. No celular, nada muda. Na prévia, com a casa inventada dela."""
import os
import asyncio

from playwright.async_api import async_playwright

SHOTS = os.environ.get("E2E_TMP", "/tmp")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PREVIEW = "file://" + os.path.join(ROOT, "preview", "cronologia-preview.html")
SCREEN = ".page"
MEASURE_JS = """(lado) => { const c = lado.getBoundingClientRect(), b = lado.querySelector('.side-dobra'), t = b.getBoundingClientRect();
  const ve = (e) => !!e && e.getClientRects().length > 0 && e.getBoundingClientRect().width > 2;
  const links = [...lado.querySelectorAll('.side-link')].map((a) => { const m = a.getBoundingClientRect(), i = a.querySelector('svg').getBoundingClientRect(), s = a.querySelector('.side-badge'), q = s && s.getBoundingClientRect(), n = a.querySelector('span:not(.side-badge)');
    return { nome: n.textContent.trim(), ve: ve(n), dica: a.getAttribute('title') || '', reto: Math.abs(i.left + i.width / 2 - m.left - m.width / 2) <= 1, selo: !q || !q.width || (q.width >= 18 && q.right <= c.right) }; });
  return { larg: Math.round(c.width), nome: b.getAttribute('aria-label'), dica: b.title, tab: b.tabIndex, dentro: t.left >= c.left && t.right <= c.right, links,
    resto: [...lado.children].filter((e) => !e.matches('.side-alto, .side-nav') && ve(e)).length, rola: lado.scrollWidth > lado.clientWidth }; }"""
passed, failed = 0, []


def check(cond, label):
    global passed
    print(("PASS " if cond else "FAIL ") + label, flush=True)
    if cond:
        passed += 1
    else:
        failed.append(label)


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for tag in ("light", "dark"):
            ctx = await b.new_context(viewport={"width": 1280, "height": 860}, color_scheme=tag)
            pg = await ctx.new_page()
            pg.set_default_timeout(8000)
            errors = []
            pg.on("pageerror", lambda e: errors.append(str(e)))
            await pg.goto(PREVIEW)
            side = pg.locator("cronologia-app .side")
            await side.locator(".side-link").first.wait_for(); await pg.wait_for_timeout(500)
            a = await side.evaluate(MEASURE_JS)
            before = await pg.locator(SCREEN).first.evaluate("e => e.getBoundingClientRect().width")
            check((a["larg"], a["nome"], a["dica"], a["tab"], a["dentro"]) == (272, "Recolher o menu", "Recolher o menu", -1, True), f"{tag}: aberta, com o botão ao lado do nome, fora do Tab ({a['larg']}, {a['nome']}, {a['tab']})")
            check(all(x["ve"] and not x["dica"] for x in a["links"]) and a["resto"] > 0, f"{tag}: os nomes à vista e, embaixo, a lista ({a['resto']})")
            await side.locator(".side-dobra").click(); await pg.wait_for_timeout(300)
            f = await side.evaluate(MEASURE_JS)
            check((f["larg"], f["nome"], f["tab"], f["dentro"], f["resto"], f["rola"]) == (72, "Abrir o menu", -1, True, 0, False), f"{tag}: recolhida, só os ícones ({f['larg']}, {f['nome']}, resto {f['resto']}, rola {f['rola']})")
            check([x["nome"] for x in f["links"]] == [x["nome"] for x in a["links"]] and len(f["links"]) >= 5, f"{tag}: as mesmas telas ({[x['nome'] for x in f['links']]})")
            check(all((x["ve"], x["dica"], x["reto"], x["selo"]) == (False, x["nome"], True, True) for x in f["links"]), f"{tag}: cada ícone no meio, com o nome na dica ({[x for x in f['links'] if not x['reto'] or not x['selo'] or x['ve'] or x['dica'] != x['nome']]})")
            after = await pg.locator(SCREEN).first.evaluate("e => e.getBoundingClientRect().width")
            check(after - before == 200, f"{tag}: a tela ganha a largura ({before} → {after})")
            await pg.screenshot(path=f"{SHOTS}/lado-curto-{tag}.png")
            await pg.reload(); await side.locator(".side-link").first.wait_for(); await pg.wait_for_timeout(400)
            f = await side.evaluate(MEASURE_JS)
            check(f["larg"] == 72, f"{tag}: o aparelho lembra ({f['larg']})")
            await side.locator('.side-link[title="Mais"]').click(); await pg.wait_for_timeout(300)
            check(await side.locator('[aria-current="page"]').get_attribute("title") == "Mais", f"{tag}: o ícone leva à tela")
            await side.locator(".side-dobra").click(); await pg.wait_for_timeout(300)
            a = await side.evaluate(MEASURE_JS)
            check(a["larg"] == 272 and a["resto"] > 0, f"{tag}: aberta de novo ({a['larg']})")
            await pg.set_viewport_size({"width": 390, "height": 844}); await pg.wait_for_timeout(200)
            check(not await side.is_visible() and not errors, f"{tag}: no celular, sem a barra do lado ({errors})")
            await ctx.close()
        await b.close()


asyncio.run(main())
print(f"{passed} checks passed" if not failed else f"{len(failed)} FALHAS: {failed}")
raise SystemExit(1 if failed else 0)
