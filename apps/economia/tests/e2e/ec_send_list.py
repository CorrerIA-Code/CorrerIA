# EconomIA: o Mandar a lista: um texto simples, por loja, com o preço e o total (sem preço, a lista corrida). No celular, o compartilhar do aparelho;
# sem ele, e no computador, copia e diz «Lista copiada» (também com o app aberto em http, onde o navegador não tem o clipboard). O compartilhar e o
# copiar são de mentira. Casa inventada.
import asyncio
import datetime
import zoneinfo

from playwright.async_api import async_playwright

from base_e2e import CEP, App, did_notify, category, check, waits, listens_notices, page, summary, shot

TODAY = datetime.datetime.now(zoneinfo.ZoneInfo("America/Sao_Paulo")).date().isoformat()
COFFEE, MILK, CHEESE, VITA, CAPS, BREAD = "Café Serra Azul 500 g", "Leite integral Vale Verde 1 L", "Queijo minas frescal", "Vitamina D 60 cápsulas", "Cápsulas de café 10 un", "Pão francês"
OFFERS = {"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "categorias": [
    category("mercados", [("merc-solaris", "Mercado Solaris", 0.8), ("merc-lume", "Mercado Lume", 1.4)]), category("farmacias", [("farm-lar", "Farmácia Lar", 0.5)]),
    category("online", [("onli-amazon", "Amazon", None)])],
    "lista": [{"produto": COFFEE, "precos": {"merc-solaris": 18.9, "merc-lume": 25.5}}, {"produto": MILK, "precos": {"merc-solaris": 4.5, "merc-lume": 5.9}}, {"produto": CHEESE, "precos": {"merc-lume": 21.9}},
              {"produto": VITA, "precos": {"farm-lar": {"preco": 39.9, "clube": 35.9}}}, {"produto": CAPS, "precos": {"onli-amazon": {"preco": 14.9, "frete": 0, "prazo_dias": 2}}}]}
ITEM_LIST = [{"produto": COFFEE, "compras": ["2026-01-05"]}, {"produto": MILK, "qtd": 6}, {"produto": CHEESE}, {"produto": VITA}, {"produto": CAPS}, {"produto": BREAD, "qtd": 2}]
EVERYTHING = f"""Lista de compras

Farmácia Lar: R$ 35,90
- {VITA}: R$ 35,90 (clube)

Mercado Solaris: R$ 45,90
- {COFFEE}: R$ 18,90
- 6 × {MILK}: R$ 27,00

Mercado Lume: R$ 21,90
- {CHEESE}: R$ 21,90

Amazon (online): R$ 14,90
- {CAPS}: R$ 14,90

Sem preço
- 2 × {BREAD}

Total: R$ 118,60"""

# SHARE: 'foi', 'fechou' (a pessoa fechou sem escolher), 'erro' ou null (o aparelho não tem); MANDADO: [[como, texto, título]]
FAKES = """window.MANDADO = []; window.SHARE = 'foi'; window.COPIA = true;
Object.defineProperty(navigator, 'share', {configurable: true, get: () => window.SHARE && ((d) => { if (SHARE === 'foi'){ MANDADO.push(['share', d.text, d.title]); return Promise.resolve(); } return Promise.reject(new DOMException('x', SHARE === 'fechou' ? 'AbortError' : 'NotAllowedError')); })});
Object.defineProperty(navigator, 'clipboard', {configurable: true, get: () => window.HTTP ? undefined : {writeText: (t) => { if (!COPIA) return Promise.reject(new Error('x')); MANDADO.push(['copia', t]); return Promise.resolve(); }}});
document.execCommand = (c) => { const a = document.activeElement; if (!window.NAMAO) return false; MANDADO.push([c, a.value.slice(a.selectionStart, a.selectionEnd)]); return true; };"""


def config(**kw):
    return dict({"cep": CEP, "raio_km": 5, "categorias": ["mercados", "farmacias", "online"], "clubes": ["farm-lar"], "roteiro": {"paradas": 3, "escopo": "acabando"}, "lista": ITEM_LIST}, **kw)


async def main():
    async with async_playwright() as p:
        for width, dark_tone in ((390, False), (1280, True), (320, False)):
            tag, pc = f"{width} px", width >= 1000
            with App(config(), fetch=False, before=lambda S: S.write_json(S.OFFERS, OFFERS)) as app:
                b, pg = await page(p, width=width, height=844 if not pc else 900, dark_tone=dark_tone, tap=not pc)
                await pg.add_init_script(FAKES)
                await pg.goto(app.url)
                await waits(pg, "() => document.getElementById('mandarLista').getClientRects().length > 0")
                g = await pg.evaluate("""() => { semCorte.conferir(document); const bs = [...document.querySelectorAll('#limparLinha button')].filter((x) => x.getClientRects().length), r = bs.map((x) => x.getBoundingClientRect()), l = document.getElementById('limparLinha').getBoundingClientRect();
                  return {rot: bs.map((x) => x.textContent.trim()), ic: bs.every((x) => x.querySelector('svg')), altos: r.map((x) => Math.round(x.height)), dentro: r.every((x) => x.left >= l.left - 1 && x.right <= l.right + 1), corta: bs.some((x) => x.scrollWidth > x.clientWidth + 1), passa: document.documentElement.scrollWidth > innerWidth}; }""")
                check(set(g["rot"]) == {"Mandar a lista", "Limpar lista"} and g["ic"] and set(g["altos"]) == {50} and g["dentro"] and not g["corta"] and not g["passa"], f"{tag}: o Mandar a lista ao lado do Limpar lista ({g})")
                await listens_notices(pg)
                await pg.click("#mandarLista")
                await waits(pg, "() => MANDADO.length === 1")
                m = (await pg.evaluate("() => MANDADO"))[0]
                check(m[0] == ("copia" if pc else "share") and m[1] == EVERYTHING, f"{tag}: por loja, com o preço e o total, a lista toda (o Roteiro está no Acabando) ({m})")
                if pc:
                    check(await did_notify(pg, "Lista copiada") == "Lista copiada", f"{tag}: no computador, copia e diz")
                    await shot(pg, f"manda-{width}")
                else:
                    await pg.wait_for_timeout(200)
                    check(m[2] == "Lista de compras" and "Lista copiada" not in await pg.evaluate("() => window._avisos"), f"{tag}: o compartilhar do aparelho, sem outro aviso ({m[2]})")
                if width == 390:
                    # fechou sem escolher: nada; o aparelho recusou ou não tem: copia; em http, pelo campo; sem jeito, diz
                    await pg.evaluate("() => { MANDADO = []; SHARE = 'fechou'; }")
                    await pg.click("#mandarLista")
                    await pg.wait_for_timeout(300)
                    check(await pg.evaluate("() => MANDADO.length") == 0 and "Lista copiada" not in await pg.evaluate("() => window._avisos"), f"{tag}: fechou sem escolher: nada")
                    for name, js, how, sentence in (("o aparelho recusou", "SHARE = 'erro'", "copia", "Lista copiada"), ("o aparelho não tem", "SHARE = null", "copia", "Lista copiada"),
                                                  ("em http", "HTTP = true; NAMAO = true", "copy", "Lista copiada"), ("o navegador não deixa", "HTTP = false; COPIA = false", "copy", "Lista copiada"),
                                                  ("sem jeito nenhum", "NAMAO = false", None, "Não consegui copiar. Tente de novo.")):
                        await pg.evaluate("() => { MANDADO = []; window." + js.replace("; ", "; window.") + "; }")
                        await listens_notices(pg)
                        await pg.click("#mandarLista")
                        spoken = await did_notify(pg, sentence)
                        m = await pg.evaluate("() => MANDADO.map((x) => x.slice(0, 2))")
                        check(spoken == sentence and m == ([[how, EVERYTHING]] if how else []) and await pg.locator(".copia-fora").count() == 0, f"{tag}: {name}: {sentence} ({[x[0] for x in m]})")
                    # comprado hoje, sai do texto; uma loja só, sem repetir a soma
                    await pg.evaluate("() => { MANDADO = []; COPIA = true; }")
                    cfg = app.saved_config()
                    for i in cfg["lista"]:
                        if i["produto"] in (CHEESE, VITA, CAPS, BREAD):
                            i["compras"] = [TODAY]
                    app.api("PUT", "/api/config", cfg)
                    await pg.reload()
                    await waits(pg, "() => document.getElementById('mandarLista').getClientRects().length > 0")
                    await pg.click("#mandarLista")
                    await waits(pg, "() => MANDADO.length === 1")
                    m = (await pg.evaluate("() => MANDADO"))[0][1]
                    check(m == f"Lista de compras\n\nMercado Solaris\n- {COFFEE}: R$ 18,90\n- 6 × {MILK}: R$ 27,00\n\nTotal: R$ 45,90", f"{tag}: uma loja só ({m!r})")
                    # nada para comprar: sem o botão
                    cfg = app.saved_config()
                    for i in cfg["lista"]:
                        i["compras"] = [TODAY]
                    app.api("PUT", "/api/config", cfg)
                    await pg.reload()
                    await waits(pg, "() => document.getElementById('limpar').getClientRects().length > 0")
                    check(await pg.locator("#mandarLista").is_hidden(), f"{tag}: tudo comprado hoje: sem o Mandar a lista")
                check(not pg.errors, f"{tag}: sem erros na página {pg.errors}")
                await b.close()

        # sem preço nenhum (antes da primeira busca): a lista corrida
        with App(config(), fetch=False) as app:
            b, pg = await page(p, width=390, dark_tone=False)
            await pg.add_init_script(FAKES)
            await pg.goto(app.url)
            await waits(pg, "() => document.getElementById('mandarLista').getClientRects().length > 0")
            await pg.click("#mandarLista")
            await waits(pg, "() => MANDADO.length === 1")
            m = (await pg.evaluate("() => MANDADO"))[0][1]
            check(m == "\n".join(["Lista de compras", "", f"- {COFFEE}", f"- 6 × {MILK}", f"- {CHEESE}", f"- {VITA}", f"- {CAPS}", f"- 2 × {BREAD}"]), f"sem preço: a lista corrida ({m!r})")
            await b.close()

        # O preço de outro dia diz o dia, e o frete que só se vê no carrinho aparece no item, na loja e no total
        new_list = [dict(x) for x in OFFERS["lista"]]
        new_list[0]["vistos"] = {"merc-solaris": {"em": "2026-10-30T12:00:00-03:00", "via": "site"}, "merc-lume": {"em": OFFERS["gerado_em"], "via": "site"}}
        new_list[4]["precos"] = {"onli-amazon": {"preco": 14.9, "frete": None}}
        with App(config(lista=[ITEM_LIST[0], ITEM_LIST[4]]), fetch=False, before=lambda S: S.write_json(S.OFFERS, dict(OFFERS, lista=new_list))) as app:
            b, pg = await page(p, width=390, dark_tone=False)
            await pg.add_init_script(FAKES)
            await pg.goto(app.url)
            await waits(pg, "() => document.getElementById('mandarLista').getClientRects().length > 0")
            await pg.click("#mandarLista")
            await waits(pg, "() => MANDADO.length === 1")
            m = (await pg.evaluate("() => MANDADO"))[0][1]
            check(m == f"Lista de compras\n\nMercado Solaris: R$ 18,90\n- {COFFEE}: R$ 18,90 (visto em 30/10)\n\nAmazon (online): R$ 14,90 + frete\n- {CAPS}: R$ 14,90 + frete\n\nTotal: R$ 33,80 + frete",
                  f"o dia do preço e o frete do carrinho ({m!r})")
            await b.close()

        # com as listas ligadas: nas ações do cartão Listas, com o nome da lista aberta; e, ao trocar de lista no computador, o Para comprar da barra
        # lateral acompanha
        cfg = config(opcoes={"listas": True}, listas=[{"id": "semanal", "nome": "Semanal", "padrao": True}, {"id": "mensal", "nome": "Mensal"}, {"id": "festa", "nome": "Festa"}],
                     lista=[dict(x, listas=["mensal"] if x["produto"] in (COFFEE, BREAD) else ["semanal"]) for x in ITEM_LIST])
        with App(cfg, fetch=False, before=lambda S: S.write_json(S.OFFERS, OFFERS)) as app:
            for width in (320, 1280):
                b, pg = await page(p, width=width, height=900, dark_tone=False, tap=width < 1000)
                await pg.add_init_script(FAKES)
                await pg.goto(app.url)
                await waits(pg, "() => !!document.querySelector('#listasExtra [data-lmandar]')")
                check(await pg.locator("#mandarLista").is_hidden() and (await pg.inner_text("#listasExtra .listas-acoes button >> nth=0")).strip() == "Mandar a lista", f"listas, {width} px: nas ações do cartão Listas, a primeira")
                side = "() => [document.querySelector('#lado .side-h small').textContent, [...document.querySelectorAll('#ladoItens .sl-nome')].map((x) => x.textContent)]"
                if width >= 1000:
                    check((await pg.evaluate(side))[0] == "4", f"listas: a barra lateral com os da Semanal ({await pg.evaluate(side)})")
                await pg.click('#listasBar [data-la="mensal"]')
                await pg.evaluate("() => semCorte.conferir(document)")
                g = await pg.evaluate("() => [...document.querySelectorAll('#listasExtra button')].map((x) => [x.textContent.trim(), Math.round(x.getBoundingClientRect().height), x.scrollWidth <= x.clientWidth + 1])")
                check(g[0] == ["Mandar a lista", 50, True] and all(x[1] >= 50 and x[2] for x in g), f"listas, {width} px: as ações inteiras ({g})")
                await pg.click("#listasExtra [data-lmandar]")
                await waits(pg, "() => MANDADO.length === 1")
                m = (await pg.evaluate("() => MANDADO"))[0][1]
                check(m == f"Lista de compras: Mensal\n\nMercado Solaris\n- {COFFEE}: R$ 18,90\n\nSem preço\n- 2 × {BREAD}\n\nTotal: R$ 18,90", f"listas, {width} px: só a lista aberta ({m!r})")
                if width >= 1000:
                    v = await pg.evaluate(side)
                    check(v[0] == "2" and sorted(v[1]) == sorted([COFFEE, BREAD]), f"listas: trocada a lista, o Para comprar da barra lateral acompanha ({v})")
                await pg.click('#listasBar [data-la="festa"]')
                check(await pg.locator("#listasExtra [data-lmandar]").count() == 0, f"listas, {width} px: a lista vazia, sem o botão")
                check(not pg.errors, f"listas, {width} px: sem erros na página {pg.errors}")
                await b.close()


asyncio.run(main())
summary()
