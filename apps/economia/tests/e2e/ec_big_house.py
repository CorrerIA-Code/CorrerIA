# EconomIA: a casa grande. 2.000 produtos já comprados, 163 itens na lista, 25 listas prontas e 300 lojas de cada tipo perto: tudo aparece, a busca
# acha e a tela continua abrindo. Os tempos saem na linha «medida».
import asyncio
import time
from datetime import date, timedelta

from playwright.async_api import async_playwright

from base_e2e import CEP, App, category, check, open_more, page, summary, waits, was_saved
from inside import on_the_inside

BOUGHT, ITEMS, LISTS, STORES = 2000, 163, 25, 300
OLD = "Presente do ano passado"


def config():
    today = date.today()
    days = [(today - timedelta(days=30 * k)).isoformat() for k in range(6)]
    return {"cep": CEP, "raio_km": 5, "categorias": ["mercados", "farmacias", "petshops"], "lista": [{"produto": f"Item {i} da lista", "listas": [f"l{i % LISTS}"]} for i in range(ITEMS)],
            "historico": [{"produto": f"Produto {i}", "compras": days, "saiu": days[0]} for i in range(BOUGHT - 1)] + [{"produto": OLD, "compras": [days[-1]], "saiu": days[-1]}],
            "listas": [{"id": f"l{i}", "nome": f"Lista {i}", **({"padrao": True} if not i else {})} for i in range(LISTS)], "opcoes": {"listas": True}}


def before(S):
    cats = [category(c, [(f"{c[:4]}-{n.lower()}-{i}", f"{n} Lume{i}", round(0.1 + i * 0.016, 1)) for i in range(STORES)])
            for c, n in (("mercados", "Mercado"), ("farmacias", "Drogaria"), ("petshops", "Pet"))]
    S.write_json(S.OFFERS, {"versao": 2, "gerado_em": S.dates.now(), "categorias": cats,
                            "lista": [{"produto": f"Item {i} da lista", "precos": {f"merc-mercado-{(i * 7 + k) % STORES}": 10 + k for k in range(3)}} for i in range(ITEMS)]})


async def took(name, what):
    t = time.time()
    r = await what
    print(f"medida {name}: {time.time() - t:.2f} s", flush=True)
    return r


async def main():
    with App(config(), fetch=False, before=before) as app:
        async with async_playwright() as p:
            b, pg = await page(p, 390, 844, without_csp=True)
            errors = []
            pg.on("pageerror", lambda e: errors.append(str(e)))

            async def opens():
                await pg.goto(app.url)
                await waits(pg, "() => document.querySelectorAll('#wish li.item').length > 0", 30000)
            await took("abrir", opens())
            await on_the_inside(pg, app.url)
            await waits(pg, "() => document.querySelectorAll('#wish li.item').length > 0", 30000)
            await pg.click('.tabbar [data-view="lista"]')

            # as listas prontas: a 25ª aparece, e a Nova lista continua ali
            bar = await pg.evaluate("() => [document.querySelectorAll('#lists-bar [data-la]').length, !!document.querySelector('[data-lnova]')]")
            check(bar[0] >= LISTS and bar[1] is True, f"as {LISTS} listas e a Nova lista ({bar})")

            # os Comprados: todos, e o Procurar acha o mais antigo
            await took("histórico", pg.evaluate("() => { document.getElementById('histBtn').click(); return document.body.offsetHeight; }"))
            n = await pg.locator("#hist-list .hist-row").count()
            check(n == BOUGHT, f"o histórico inteiro na tela ({n})")

            async def search():
                await pg.evaluate("q => { const i = document.getElementById('new-item'); i.value = q; i.dispatchEvent(new Event('input', {bubbles: true})); }", "presente")
                await waits(pg, "() => document.querySelectorAll('#hist-list .hist-row').length === 1")
            await took("procurar no histórico", search())
            check(OLD in await pg.locator("#hist-list").inner_text(), "o que foi comprado uma vez só, no ano passado, ainda está lá")

            # mais um que sai da lista: ninguém sai do histórico, e a gravação passa (a configuração inteira vai junto)
            size = await pg.evaluate("() => { const T = ECO_T; T.goesToHistory(T.state.lista.splice(0, 1)); T.save('x'); return [T.state.historico.length, JSON.stringify(T.state).length]; }")
            check(size[0] == BOUGHT + 1, f"o histórico cresce ({size[0]})")
            ok = await took(f"gravar {size[1] // 1024} KB", was_saved(app, lambda c: len(c["historico"]) == BOUGHT + 1, 20))
            check(ok, "e fica guardado no servidor")

            # as Lojas: todas as do tipo, e o Procurar acha a mais longe
            async def stores():
                await open_more(pg, "lojas")
                await waits(pg, "() => document.querySelectorAll('#stores-cats li.row').length > 0", 20000)
            await took("abrir as Lojas", stores())
            n = await pg.locator("#stores-cats li.row").count()
            check(n == STORES, f"as {STORES} lojas do tipo aberto ({n})")

            async def far():
                await pg.fill("#store-search", f"Lume{STORES - 1}")
                await waits(pg, "() => document.querySelectorAll('#stores-cats li.row').length === 3")
            await took("procurar a loja", far())
            check(not errors, f"nenhum erro na tela ({errors})")
            await b.close()
    summary()


asyncio.run(main())
