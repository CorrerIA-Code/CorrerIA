"""A Casa, as escolhas curtas em botões, os ícones e o respiro dos cartões. Tudo inventado.

- Onde: 18 px entre um campo e outro, o CEP na letra dos campos e a chave no fim da linha; os números de Quem mora com o ícone;
- Interesses, Restrições e Nunca mostrar: cada opção com o seu desenho (eram o mesmo coração e o mesmo sinal em todas);
- o Tipo de loja e o «dias, semanas ou meses» da reposição em botões, na tela (eram caixas que abrem);
- Reposição: cada grupo com o ícone dele; na barra lateral do computador, sem o ‹ Mais;
- Configurações: o respiro de baixo de cada cartão igual ao de cima (a mensagem vazia e a última opção punham de 14 a 18 px).
"""
import asyncio

from playwright.async_api import async_playwright

from base_e2e import CEP, App, open_more, check, waits, page, summary

CFG = {"cep": CEP, "raio_km": 5, "categorias": ["mercados", "farmacias", "petshops", "online"], "perfil": {"adultos": 2, "gatos": 1},
       "lista": [{"produto": "Café Sol 500 g", "setor": "mercados"}, {"produto": "Ração Rex", "setor": "petshops"}],
       "reposicao": [{"id": "r1", "nome": "Café Sol 500 g", "cada": 30, "unidade": "dia", "desde": "2026-12-01"},
                     {"id": "r2", "nome": "Ração Rex", "cada": 2, "unidade": "mes", "desde": "2026-12-01"},
                     {"id": "r3", "nome": "Filtro de Exemplo", "cada": 6, "unidade": "mes", "desde": "2026-12-01"}]}
WHERE = """() => { const R = (e) => e.getBoundingClientRect(), bs = [...document.querySelectorAll('#where-form > *')].filter((e) => e.offsetHeight).map(R);
  const p = R(document.querySelector('#where-form').closest('.panel')), l = (id) => { const c = getComputedStyle(document.getElementById(id)); return [c.fontFamily, c.fontSize]; };
  return {vaos: bs.slice(1).map((b, i) => Math.round(b.top - bs[i].bottom)), cep: l('cep'), raio: l('raio-n'), chave: Math.round(p.right - R(document.getElementById('on-delivery')).right),
    gente: [...document.querySelectorAll('.people label')].map((x) => [!!x.querySelector('.t-ic').getClientRects().length, x.scrollWidth <= x.clientWidth]),
    fora: document.documentElement.scrollWidth - innerWidth}; }"""
DRAWINGS = "(s) => [...document.querySelectorAll(s + ' .pick')].map((b) => b.querySelector('svg').innerHTML)"
# o respiro de cada cartão aberto da tela: do alto até a primeira coisa visível e da última até o fim
BREATHING_ROOM = """() => [...document.querySelectorAll('.panel')].filter((p) => p.offsetHeight > 60).map((p) => { const pr = p.getBoundingClientRect(); let a = 1e9, z = 0;
  const w = document.createTreeWalker(p, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT);
  while (w.nextNode()) { const n = w.currentNode, e = n.nodeType === 3 ? n.parentElement : n; if (!e.checkVisibility({contentVisibilityAuto: true, visibilityProperty: true})) continue; let rs = [];
    if (n.nodeType === 3) { if (!n.textContent.trim()) continue; const g = document.createRange(); g.selectNodeContents(n); rs = [...g.getClientRects()]; }
    else { const c = getComputedStyle(n); if (!/^(INPUT|SELECT|TEXTAREA|BUTTON|IMG|svg)$/.test(n.tagName) && c.borderBottomWidth === '0px' && c.backgroundColor === 'rgba(0, 0, 0, 0)') continue; rs = [...n.getClientRects()]; }
    rs.forEach((r) => { if (r.width >= 3 && r.height) { a = Math.min(a, r.top); z = Math.max(z, r.bottom); } }); }
  return [(p.querySelector('h2') || p).textContent.trim().slice(0, 30), Math.round(a - pr.top), Math.round(pr.bottom - z)]; })"""
BUTTONS = """(s) => [...document.querySelectorAll(s + ' > button')].map((b) => { const r = b.getBoundingClientRect(); return [b.textContent.trim(), Math.round(r.width), Math.round(r.height), !!b.querySelector('svg'), b.getAttribute('aria-pressed') === 'true', parseFloat(getComputedStyle(b).fontSize)]; })"""


async def open_all(pg):
    await pg.evaluate("() => { const b = [...document.querySelectorAll('button')].filter((x) => x.offsetHeight && x.textContent.trim() === 'Abrir tudo')[0]; if (b) b.click(); }")
    await pg.wait_for_timeout(250)


async def main():
    with App(CFG, fetch=False) as app:
        async with async_playwright() as p:
            for width in (390, 320, 1000, 1280):
                t, pc = f"[{width}]", width >= 1000
                b, pg = await page(p, width, 900, tap=not pc, dark_tone=width != 1280)
                await pg.goto(app.url)
                await waits(pg, "() => document.querySelectorAll('#wish li[data-k]').length === 2")
                # ----- Configurações › Casa -----
                await open_more(pg, "casa", computer=pc)
                await pg.wait_for_timeout(300)
                await open_all(pg)
                m = await pg.evaluate(WHERE)
                check(m["vaos"] and set(m["vaos"]) == {18}, f"{t} Onde: 18 px entre um campo e outro ({m['vaos']})")
                check(m["cep"] == m["raio"], f"{t} o CEP na mesma letra do Outro da distância ({m['cep']} {m['raio']})")
                check(abs(m["chave"] - 19) <= 1 and m["fora"] <= 0, f"{t} a chave dos mercados que entregam no fim da linha ({m['chave']})")
                check(all(fits for _, fits in m["gente"]) and len(m["gente"]) == 6 and (width != 390 or all(ic for ic, _ in m["gente"])),
                      f"{t} os números de Quem mora com o ícone, sem passar da coluna ({m['gente']})")
                for group, n in (("#household-restriction", 4), ("#household-int", 6), ("#household-never", 6)):
                    d = await pg.evaluate(DRAWINGS, group)
                    check(len(d) == n and len(set(d)) == n, f"{t} {group}: cada opção com o seu desenho ({len(set(d))} de {len(d)})")
                if not pc:
                    bad = []
                    for tab in ("integracoes", "casa", "dados", "aparencia", "opcoes"):
                        await open_more(pg, tab, computer=pc)
                        await pg.wait_for_timeout(200)
                        await open_all(pg)
                        bad += [[tab] + x for x in await pg.evaluate(BREATHING_ROOM) if abs(x[2] - x[1]) > 5]
                    check(not bad, f"{t} Configurações: o respiro de baixo de cada cartão igual ao de cima ({bad})")
                # ----- a Nova loja -----
                await open_more(pg, "lojas", computer=pc)
                await pg.click('#stores-tabs [data-loja-aba="petshops"]')
                await pg.click('.top-acts [data-acao="adicionar"]' if pc else "#tabAdd")
                await waits(pg, "() => !!document.querySelector('#window-body #new-store-cat-choice button')")
                bs = await pg.evaluate(BUTTONS, "#new-store-cat-choice")
                check({x[0] for x in bs} == {"Farmácia", "Mercado", "Pet shop", "Online"} and all(x[2] == 50 and x[3] and x[5] == 14 for x in bs) and len({x[1] for x in bs}) == 1,
                      f"{t} Tipo de loja: quatro botões do mesmo tamanho, com o ícone ({bs})")
                check([x[0] for x in bs if x[4]] == ["Pet shop"], f"{t} a janela abre no tipo da aba aberta ({bs})")
                await pg.click('#new-store-cat-choice [data-v="mercados"]')
                check(await pg.input_value("#new-store-cat") == "mercados" and [x[0] for x in await pg.evaluate(BUTTONS, "#new-store-cat-choice") if x[4]] == ["Mercado"], f"{t} o toque escolhe")
                await pg.evaluate("document.getElementById('window-x').click()")
                await pg.wait_for_timeout(300)
                if await pg.locator("#leave-window").is_visible():
                    await pg.click("#leave-discard-button")
                await waits(pg, "() => document.getElementById('window').hidden")
                # ----- a Reposição -----
                await open_more(pg, "reposicao", computer=pc)
                g = await pg.evaluate("() => [document.querySelector('#screenIc svg, .h1-ic svg, #screenTitle svg') ? 1 : 0].concat([...document.querySelectorAll('.restock-grp h2')].map((h) => [h.querySelector('.h-ic').innerHTML, h.textContent.trim()]))")
                names, ics = [x[1] for x in g[1:]], [x[0] for x in g[1:]]
                check([n.rstrip("0123456789").strip() for n in names] == ["Mercado", "Pet shop", "Sem categoria"] and len(set(ics)) == 3, f"{t} Reposição: cada grupo com o ícone dele ({names}, {len(set(ics))})")
                back = await pg.locator("#more-back").is_visible()
                check(back != pc, f"{t} Reposição: sem o ‹ Mais no computador, onde ela está na barra lateral ({back})")
                if pc:
                    for screen, has in (("graficos", False), ("relatorio", False), ("lojas", True), ("opcoes", True)):
                        await open_more(pg, screen, computer=True)
                        check(await pg.locator("#more-back").is_visible() is has, f"{t} {screen}: {'com' if has else 'sem'} o ‹ Mais")
                    await open_more(pg, "reposicao", computer=True)
                await pg.click('.top-acts [data-acao="adicionar"]' if pc else "#tabAdd")
                await waits(pg, "() => !!document.querySelector('#window-body #restock-unit-choice button')")
                bs = await pg.evaluate(BUTTONS, "#restock-unit-choice")
                check([x[0] for x in bs] == ["Dias", "Semanas", "Meses"] and all(x[2] == 50 and x[3] and x[5] == 14 for x in bs) and [x[0] for x in bs if x[4]] == ["Dias"],
                      f"{t} A cada: dias, semanas ou meses em botões ({bs})")
                await pg.fill("#restock-name", f"Pilha {width}")
                await pg.fill("#restock-every", "3")
                await pg.click('#restock-unit-choice [data-v="mes"]')
                await pg.click("#restock-save")
                await waits(pg, "() => document.getElementById('window').hidden")
                await pg.wait_for_timeout(500)
                r = next((x for x in app.saved_config()["reposicao"] if x["nome"] == f"Pilha {width}"), {})
                check((r.get("cada"), r.get("unidade")) == (3, "mes"), f"{t} grava a cada 3 meses ({r})")
                check(not pg.errors, f"{t} sem erro na página ({pg.errors[:2]})")
                await b.close()
    summary()


asyncio.run(main())