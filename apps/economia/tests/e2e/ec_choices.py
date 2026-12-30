# Escolhas em botões: o Onde comprar e a Lista do Novo item; no Mover itens, o Para e o Todos do mesmo tamanho; e, na Preparação do
# Roteiro no computador, a Lista numa linha só dela, embaixo. Os botões: 50 px, do mesmo tamanho,
# numa grade até a borda do campo, o escolhido cheio na cor do app, sem o ✓. O que sobra sozinho na última fileira ocupa a linha. Inventado.
import asyncio

from playwright.async_api import async_playwright

from base_e2e import CEP, SHOTS, App, check, waits, close_dialog, new_entry, page, summary

ALL_LISTS = [{"id": "semana", "nome": "Compra semanal"}, {"id": "mes", "nome": "Compra mensal"}, {"id": "festa", "nome": "Festa"}]
CFG = {"cep": CEP, "raio_km": 5, "categorias": ["mercados", "farmacias"], "opcoes": {"listas": True}, "listas": ALL_LISTS,
       "lista": [{"produto": "Café Sol 500 g", "listas": ["semana"]}, {"produto": "Sabão Coral", "listas": ["semana"]},
                 {"produto": "Ração Rex", "listas": ["mes"]}]}
# a grade de escolhas em `sel`: as alturas e as larguras dos botões (sem o que está sozinho na última fileira), a folga de cada
# fileira até a borda do campo, as fileiras, se o escolhido está cheio na cor do app e se tem o ✓ antes do nome
MEASURE_JS = """(sel) => { const g = document.querySelector(sel), bs = [...g.querySelectorAll(':scope > button')], R = (e) => e.getBoundingClientRect();
  const d = document.createElement('div'); d.style.background = 'var(--accent)'; document.body.appendChild(d); const ac = getComputedStyle(d).backgroundColor; d.remove();
  const p = bs.find((b) => b.getAttribute('aria-pressed') === 'true'), antes = p ? getComputedStyle(p.querySelector('span') || p, '::before').content : 'none';
  const campo = R(g.parentElement), fil = [...new Set(bs.map((b) => Math.round(R(b).top)))], na = (t) => bs.filter((b) => Math.round(R(b).top) === t), so = fil.length > 1 && na(fil[fil.length - 1]).length === 1 ? bs[bs.length - 1] : null;
  return {alturas: [...new Set(bs.map((b) => Math.round(R(b).height)))], larguras: [...new Set(bs.filter((b) => b !== so).map((b) => Math.round(R(b).width)))],
    borda: Math.max(...fil.map((t) => Math.round(campo.right - Math.max(...na(t).map((b) => R(b).right))))), fileiras: fil.length, n: bs.length,
    cheio: !!p && getComputedStyle(p).backgroundColor === ac, sem_check: antes === 'none' || antes === 'normal', escolhido: p ? p.textContent.trim() : null,
    letra: (() => { const q = bs.find((b) => b !== p), c = q && getComputedStyle(q), m = document.createElement('div'); m.style.color = 'var(--ink-2)'; document.body.appendChild(m);
      const mu = getComputedStyle(m).color; m.remove(); return q ? [c.fontSize, c.fontWeight, p ? getComputedStyle(p).fontWeight : '600', ['1px', '1.5px'].includes(c.borderTopWidth), c.color === mu] : null; })()}; }"""


def good(m, n, tag, name, lanes=None):
    check(m["alturas"] == [50] and len(m["larguras"]) == 1 and abs(m["borda"]) <= 1 and m["n"] == n and (lanes is None or m["fileiras"] == lanes),
          f"{tag} {name}: {n} botões de 50 px, do mesmo tamanho, até a borda do campo ({m})")
    check(m["cheio"] and m["sem_check"], f"{tag} {name}: o escolhido cheio na cor do app, sem o ✓ ({m})")
    # 500 14px na cor secundária, 600 o escolhido, borda de 1.5 px (1 px numa tela de densidade 1, que o Chromium arredonda)
    check(m["letra"] in (None, ["14px", "500", "600", True, True]), f"{tag} {name}: a letra e a borda do botão de escolha ({m['letra']})")


async def main():
    with App(CFG, fetch=False) as app:
        async with async_playwright() as p:
            for width in (390, 320, 1280):
                tag = f"[{width}]"
                b, pg = await page(p, width, 900, tap=width < 1000)
                await pg.goto(app.url)
                await pg.wait_for_timeout(1200)
                # ----- o Novo item: a Lista na que o Agora mostra; o Onde comprar e a Lista em botões -----
                await pg.click('#lists-bar [data-la="mes"]')
                await new_entry(pg)
                check(await pg.locator("#add-where select, #add-list select").count() == 0, f"{tag} sem as caixas de antes")
                m = await pg.evaluate(MEASURE_JS, "#new-aisle-choice")
                good(m, 3, tag, "Onde comprar", 1 if width >= 390 else None)
                check(m["escolhido"] == "Automático", f"{tag} o Onde comprar começa em Automático (1.144.0: o mesmo nome do Alterar)")
                m = await pg.evaluate(MEASURE_JS, "#new-list-choice")
                good(m, 3, tag, "Lista", 1 if width >= 390 else None)
                check(m["escolhido"] == "Compra mensal" and await pg.input_value("#new-list") == "mes", f"{tag} a Lista começa na que o Agora mostra ({m['escolhido']})")
                await pg.click('#new-aisle-choice [data-v="farmacias"]')
                await pg.click('#new-list-choice [data-v="festa"]')
                check(await pg.input_value("#new-aisle") == "farmacias" and await pg.input_value("#new-list") == "festa", f"{tag} o toque escolhe")
                # os campos ainda fecham, com o escolhido ao lado do título
                await pg.click("#add-where .window-heading")
                await pg.click("#add-list .window-heading")
                tits = [" ".join((await pg.inner_text(s)).split()) for s in ("#add-where .window-heading", "#add-list .window-heading")]
                check(tits == ["Onde comprar · Farmácia", "Lista · Festa"] and await pg.locator("#new-aisle-choice").is_hidden(), f"{tag} fechados, o escolhido ao lado ({tits})")
                await pg.click("#add-where .window-heading")
                await pg.click("#add-list .window-heading")
                await pg.screenshot(path=SHOTS + f"/ecesc-novo-{width}.png")
                await pg.fill("#new-item", "Fita Tuim")
                await pg.click("#addOk")
                await pg.wait_for_timeout(700)
                it = next((i for i in app.saved_config()["lista"] if i["produto"] == "Fita Tuim"), {})
                check(it.get("setor") == "farmacias" and it.get("listas") == ["festa"], f"{tag} o item entra com o escolhido ({it})")
                await close_dialog(pg)
                # ----- o Mover itens -----
                await pg.click('#lists-bar [data-la="semana"]')
                await pg.click("#lists-extra [data-lmover]")
                await waits(pg, "() => !!document.querySelector('#window-body .list-move')")
                await pg.locator("#window-body .move-list-targets button", has_text="Festa").click()
                await pg.click("#window-body [data-lmtodos]")
                await pg.wait_for_timeout(200)
                m = await pg.evaluate(MEASURE_JS, "#window-body .move-list-targets")
                good(m, 2, tag, "Mover para", 1)
                t = await pg.evaluate(MEASURE_JS, "#window-body .move-list-all")
                good(t, 1, tag, "Todos", 1)
                check(await pg.locator("#window-body .pick").count() == 0, f"{tag} sem os botões de antes (.pick)")
                speakers = await pg.evaluate("""() => [...document.querySelectorAll('#window-body .move-list-items input[type=checkbox]')].map((c) => [c.checked, getComputedStyle(c).accentColor !== 'auto'])""")
                check(speakers == [[True, True], [True, True]], f"{tag} as caixas dos itens, marcadas pelo Todos, na cor do app ({speakers})")
                await pg.screenshot(path=SHOTS + f"/ecesc-mover-{width}.png")
                await close_dialog(pg)
                # ----- a Preparação do Roteiro -----
                await pg.click('.tabbar [data-view="roteiro"]' if width < 1000 else '#sidebar [data-lado="roteiro"]')
                await pg.wait_for_timeout(500)
                g = await pg.evaluate("""() => { const R = (s) => document.querySelector(s).getBoundingClientRect(), c = R('#rotPrep .route-ctrl');
                  const a = R('#route-stops').top, o = R('#route-scope').top, l = R('#route-lists-g'), h = document.querySelector('#route-lists-g h3').getBoundingClientRect();
                  return {mesma: Math.round(a) === Math.round(o), lista_embaixo: l.top > Math.max(R('#route-stops').bottom, R('#route-scope').bottom),
                    largura_toda: Math.abs(l.width - c.width) <= 1, vao: Math.round(l.top - Math.max(R('#route-stops').bottom, R('#route-scope').bottom)),
                    tit: Math.round(R('#route-lists').top - h.bottom), visivel: !document.getElementById('route-lists-g').hidden}; }""")
                if width == 1280:
                    check(g["visivel"] and g["mesma"] and g["lista_embaixo"] and g["largura_toda"] and g["vao"] == 18 and g["tit"] == 7,
                          f"{tag} Preparação: Paradas e O que comprar na mesma linha; a Lista embaixo, na largura toda; 18 e 7 px ({g})")
                else:
                    check(g["visivel"] and not g["mesma"] and g["lista_embaixo"] and g["largura_toda"] and g["vao"] == 18 and g["tit"] == 7,
                          f"{tag} Preparação no celular: um campo por linha; 18 e 7 px ({g})")
                    # A Lista do Roteiro também em dois por linha (uma regra antiga deixava três, com a letra encolhida)
                    await pg.wait_for_timeout(200)
                    good(await pg.evaluate(MEASURE_JS, "#route-lists"), 3, tag, "Lista do Roteiro", 2)
                await pg.locator("#rotPrep").screenshot(path=SHOTS + f"/ecesc-prep-{width}.png")
                check(not pg.errors, f"{tag} sem erro na página ({pg.errors[:2]})")
                await b.close()
    summary()


asyncio.run(main())
