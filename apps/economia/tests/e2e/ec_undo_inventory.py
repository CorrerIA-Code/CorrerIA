# EconomIA 1.153.0: o Desfazer do Comprei hoje chega ao InventarIA. Lá, o consumível volta ao Dura até de antes, sempre depois do aviso
# da compra, que pode demorar; e o Desfazer de outra mudança não mexe lá. Casa inventada; o InventarIA é de mentira.
import asyncio
import datetime
import json
import zoneinfo

from playwright.async_api import async_playwright

from base_e2e import CEP, App, check, page, summary, was_saved


def day(n):
    return (datetime.datetime.now(zoneinfo.ZoneInfo("America/Sao_Paulo")).date() + datetime.timedelta(days=n)).isoformat()


HOME = {"cep": CEP, "raio_km": 2, "categorias": ["mercados"], "lista": [{"produto": "Filtro de água"}, {"produto": "Café Solar 500 g"}], "historico": [], "repor": {"inventario": True},
        "reposicao": [{"id": "fff1", "nome": "Filtro de água", "cada": 40, "unidade": "dia", "desde": day(-60)}]}
SOURCES = {"cronologia": {}, "inventario": {"tem": True, "itens": [{"nome": "Filtro de água", "dias": 180, "dura_ate": day(-1)}, {"nome": "Café Solar", "dias": 30}]}}


async def until(cond, s=8):
    for _ in range(int(s * 10)):
        if cond():
            return
        await asyncio.sleep(0.1)


async def main():
    with App(HOME, fetch=False) as app:
        async with async_playwright() as p:
            for w in (390, 1280):
                app.api("PUT", "/api/config", {**app.api("GET", "/api/estado")["config"], **HOME})
                b, pg = await page(p, w, 900 if w > 1000 else 844, tap=w < 1000, open_items=True)
                sent_items, ks = [], []

                def notes_down(route, r):  # Com o dia da compra (em) e o nome do aviso (k), um para cada
                    body = json.loads(r.request.post_data)
                    ks.append(body.pop("k"))
                    sent_items.append((route, body))

                async def bought(r):
                    await asyncio.sleep(0.8)  # o InventarIA demora: o Desfazer espera a vez dele
                    notes_down("comprado", r)
                    await r.fulfill(status=200, content_type="application/json", body=json.dumps({"ok": True, "dura_ate": day(180)}))

                async def undone(r):
                    notes_down("desfeito", r)
                    await r.fulfill(status=200, content_type="application/json", body=json.dumps({"ok": True, "dura_ate": day(-1)}))
                await pg.route("**/api/reposicao/comprado", bought)
                await pg.route("**/api/reposicao/desfeito", undone)
                await pg.route("**/api/reposicao/fontes", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(SOURCES)))
                await pg.goto(app.url)
                await pg.wait_for_selector("[data-comprei]")
                await pg.wait_for_timeout(500)

                async def purchase(name):
                    await pg.evaluate("n => [...document.querySelectorAll('[data-comprei]')].find(b => b.closest('li, .i-card, .item').textContent.includes(n)).click()", name)
                    await pg.wait_for_selector("#selDesfazer", state="visible")

                await purchase("Filtro de água")
                await pg.click("#selDesfazer")
                await until(lambda: len(sent_items) == 2)
                check(sent_items == [("comprado", {"nome": "Filtro de água", "em": day(0)}), ("desfeito", {"nome": "Filtro de água", "dura_ate": day(-1), "em": day(0)})],
                      f"{w}: a compra e, depois dela, o Dura até de antes ({sent_items})")
                await was_saved(app, lambda c: c["reposicao"][0]["desde"] == day(-60))
                check(app.saved_config()["reposicao"][0]["desde"] == day(-60), f"{w}: a Reposição daqui também volta")

                # sem um Dura até de antes, vai vazio (lá, a validade volta); e o Desfazer dela não repete o da outra
                sent_items.clear()
                await purchase("Café Solar 500 g")
                await pg.click("#selDesfazer")
                await until(lambda: len(sent_items) == 2)
                await pg.wait_for_timeout(700)
                check(sent_items == [("comprado", {"nome": "Café Solar", "em": day(0)}), ("desfeito", {"nome": "Café Solar", "dura_ate": "", "em": day(0)})], f"{w}: sem o Dura até, vai vazio ({sent_items})")
                check(len(set(ks)) == 4 and all(8 <= len(k) <= 40 for k in ks), f"{w}: um nome para cada aviso ({ks})")
                check(not pg.errors, f"{w}: sem erros na página ({pg.errors})")
                await b.close()


asyncio.run(main())
summary()
