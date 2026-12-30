# Os nomes que não são só letras de a a z (a revisão final), com o servidor de verdade:
# - um nome comprido com o emoji bem no corte (a letra 120) não trava mais o gravar: a página cortava o emoji ao meio, a
#   metade não tem UTF-8 e, dali em diante, tudo dava «Sem conexão com o Home Assistant»;
# - dois itens só com emoji, em japonês ou em russo são dois itens (o segundo era recusado como repetido);
# - uma lista pronta com o nome só de emoji continua depois de recarregar.
# Itens inventados.
import asyncio

from playwright.async_api import async_playwright

from base_e2e import CEP, App, add, check, waits, new_entry, page, summary

LONG = "Molho de tomate " + "a" * 103 + "🍅 do sítio"  # o emoji é a letra 120
CFG = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "lista": [{"produto": "Arroz de Exemplo"}],
       "historico": [{"produto": LONG, "compras": ["2026-01-10"], "saiu": "2026-01-12"}]}
ITEMS = "() => [...document.querySelectorAll('#wish li[data-k]')].map((li) => li.dataset.k)"


def names(app):
    return [i["produto"] for i in app.saved_config()["lista"]]


async def until(cond, msg, ms=6000):
    for _ in range(ms // 100):
        if cond():
            break
        await asyncio.sleep(0.1)
    check(cond(), msg)


async def main():
    async with async_playwright() as p:
        with App(CFG, fetch=False) as app:
            b, pg = await page(p)
            errors = []
            pg.on("pageerror", lambda e: errors.append(str(e)))
            await pg.goto(app.url)
            await waits(pg, "() => document.querySelectorAll('#wish li[data-k]').length === 1")
            await add(pg, "Leite de Exemplo")
            await until(lambda: "Leite de Exemplo" in names(app), f"com o nome comprido no histórico, o app grava ({names(app)})")
            h = app.saved_config()["historico"][0]["produto"]
            check(h == LONG[:120] and h.endswith("🍅"), f"e o emoji do corte fica inteiro ({h[-4:]})")
            check(await pg.locator("#porSalvar").is_hidden(), "sem «Sem conexão»")

            pairs = [("🍌🍌", "🍎🍎"), ("バナナ", "りんご"), ("Молоко", "Хлеб")]
            for a, c in pairs:
                await add(pg, a)
                await add(pg, c)
                await until(lambda: a in names(app) and c in names(app), f"{a} e {c} são dois itens ({names(app)[-2:]})")
            ks = await pg.evaluate(ITEMS)
            check(len(ks) == 8 and len(set(ks)) == 8 and all(ks), f"cada um com a sua linha ({ks})")
            await new_entry(pg)
            await pg.fill("#novoItem", "🍌🍌")
            await pg.click("#addForm button[type=submit]")
            await waits(pg, "() => /já está na lista/.test(document.getElementById('addMsg').textContent)")
            check(True, "o mesmo de novo continua recusado")
            check(not errors, f"sem erro na página ({errors[:2]})")
            await b.close()

        cfg = dict(CFG, opcoes={"listas": True}, listas=[{"id": "sem", "nome": "Semanal", "padrao": True}])
        with App(cfg, fetch=False) as app:
            b, pg = await page(p, without_csp=True)
            await pg.goto(app.url)
            await waits(pg, "() => document.querySelectorAll('#wish li[data-k]').length >= 1")
            from inside import on_the_inside
            await on_the_inside(pg, app.url)
            ids = await pg.evaluate("() => ['🎉🎉', '寿司', 'Churrasco 🔥 do mês', '--'].map((n) => ECO_T.listId(n))")
            check(all(__import__("re").fullmatch(r"[a-z0-9-]{1,40}", i) for i in ids) and ids[2].startswith("churrasco-do-mes-") and ids[0].startswith("lista-"),
                  f"o código da lista só com letras e números: ela não some ao recarregar ({ids})")
            await b.close()
    summary()


asyncio.run(main())