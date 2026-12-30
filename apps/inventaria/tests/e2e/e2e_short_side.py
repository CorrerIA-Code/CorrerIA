"""InventarIA 1.218.0: no computador, o botão ao lado do nome recolhe a barra do lado para só os ícones das telas, a tela ganha a largura e o
aparelho lembra. No celular, nada muda."""
from e2e_lib import main

SCREEN = ".main"
MEASURE_JS = """(lado) => { const c = lado.getBoundingClientRect(), b = lado.querySelector('.side-dobra'), t = b.getBoundingClientRect();
  const ve = (e) => !!e && e.getClientRects().length > 0 && e.getBoundingClientRect().width > 2;
  const links = [...lado.querySelectorAll('.nav a')].map((a) => { const m = a.getBoundingClientRect(), i = a.querySelector('svg').getBoundingClientRect(), s = a.querySelector('.side-badge'), q = s && s.getBoundingClientRect(), n = a.querySelector('span:not(.side-badge)');
    return { nome: n.textContent.trim(), ve: ve(n), dica: a.getAttribute('title') || '', reto: Math.abs(i.left + i.width / 2 - m.left - m.width / 2) <= 1, selo: !q || !q.width || (q.width >= 18 && q.right <= c.right) }; });
  return { larg: Math.round(c.width), nome: b.getAttribute('aria-label'), dica: b.title, tab: b.tabIndex, dentro: t.left >= c.left && t.right <= c.right, links,
    resto: [...lado.children].filter((e) => !e.matches('.side-alto, .nav') && ve(e)).length, rola: lado.scrollWidth > lado.clientWidth }; }"""


async def body(r, p):
    r.start(search=False)
    b = await r.browser(p)
    for scheme in ("dark", "light"):
        ctx, pg = await r.page(b, "pc", scheme, accent="azul")
        tag, side = scheme, pg.locator("#side")
        await r.open(pg)
        a = await side.evaluate(MEASURE_JS)
        before = await pg.locator(SCREEN).first.evaluate("e => e.getBoundingClientRect().width")
        r.check((a["larg"], a["nome"], a["dica"], a["tab"], a["dentro"]) == (272, "Recolher o menu", "Recolher o menu", -1, True), f"{tag}: aberta, com o botão ao lado do nome, fora do Tab ({a['larg']}, {a['nome']}, {a['tab']})")
        r.check(all(x["ve"] and not x["dica"] for x in a["links"]) and a["resto"] > 0, f"{tag}: os nomes à vista e, embaixo, a lista ({a['resto']})")
        await side.locator(".side-dobra").click(); await pg.wait_for_timeout(300)
        f = await side.evaluate(MEASURE_JS)
        r.check((f["larg"], f["nome"], f["tab"], f["dentro"], f["resto"], f["rola"]) == (72, "Abrir o menu", -1, True, 0, False), f"{tag}: recolhida, só os ícones ({f['larg']}, {f['nome']}, resto {f['resto']}, rola {f['rola']})")
        r.check([x["nome"] for x in f["links"]] == [x["nome"] for x in a["links"]] and len(f["links"]) >= 5, f"{tag}: as mesmas telas ({[x['nome'] for x in f['links']]})")
        r.check(all((x["ve"], x["dica"], x["reto"], x["selo"]) == (False, x["nome"], True, True) for x in f["links"]), f"{tag}: cada ícone no meio, com o nome na dica ({[x for x in f['links'] if not x['reto'] or not x['selo'] or x['ve'] or x['dica'] != x['nome']]})")
        after = await pg.locator(SCREEN).first.evaluate("e => e.getBoundingClientRect().width")
        r.check(after - before == 200, f"{tag}: a tela ganha a largura ({before} → {after})")
        await r.shot(pg, f"curto-{scheme}")
        await pg.reload(); await pg.wait_for_timeout(700)
        f = await side.evaluate(MEASURE_JS)
        r.check(f["larg"] == 72, f"{tag}: o aparelho lembra ({f['larg']})")
        await side.locator('.nav a[title="Mais"]').click(); await pg.wait_for_timeout(300)
        r.check(await side.locator('[aria-current="page"]').get_attribute("title") == "Mais", f"{tag}: o ícone leva à tela")
        await side.locator(".side-dobra").click(); await pg.wait_for_timeout(200)
        a = await side.evaluate(MEASURE_JS)
        r.check(a["larg"] == 272 and a["resto"] > 0, f"{tag}: aberta de novo, com os cômodos ({a['larg']})")
        await ctx.close()
    ctx, pg = await r.page(b, "cel")
    await r.open(pg)
    r.check(not await pg.locator("#side").is_visible(), "no celular, sem a barra do lado")
    await b.close()


main("e2e_short_side", body)
