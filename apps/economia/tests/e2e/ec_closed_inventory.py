# EconomIA 1.153.6: o Comprei hoje com o InventarIA fechado. O cartão da compra diz que ela vai depois, o consumível sai do Acabando no InventarIA e
# o Desfazer o devolve; quando ele abre, a compra chega. E o que se compra anotando por lá recomeça a Reposição daqui, e aparece ao voltar para o
# app. E o Comprei hoje e o Desfazer tocados sem conexão chegam quando ela volta, com o dia da compra e uma vez só. Casa inventada; o InventarIA é de
# mentira.
import asyncio
import datetime
import json
import os
import zoneinfo

from playwright.async_api import async_playwright

from base_e2e import CEP, App, check, page, summary, was_saved
from test_purchases import InventariaFalso


def day(n):
    return (datetime.datetime.now(zoneinfo.ZoneInfo("America/Sao_Paulo")).date() + datetime.timedelta(days=n)).isoformat()


def cons(filter_sel=-1, coffee=20):
    return [{"id": "c1", "nome": "Filtro de água", "categoria": "Casa", "duracao_dias": 180, "dura_ate": day(filter_sel)},
            {"id": "c2", "nome": "Café Solar", "categoria": "Cozinha", "duracao_dias": 30, "dura_ate": day(coffee), "tambem": ["Café Lua"]},
            {"id": "c3", "nome": "Shampoo Aurora", "categoria": "Banheiro", "duracao_dias": 60, "dura_ate": day(40)},
            {"id": "c4", "nome": "Shampoo Aurora Kids", "categoria": "Banheiro", "duracao_dias": 60, "dura_ate": day(40)},
            {"id": "c5", "nome": "Sabonete", "categoria": "Banheiro", "duracao_dias": 60, "dura_ate": day(40)}]


HOME = {"cep": CEP, "raio_km": 2, "categorias": ["mercados"], "lista": [{"produto": "Filtro de água"}, {"produto": "Café Solar 500 g"}, {"produto": "Shampoo Aurora Kids"}, {"produto": "Shampoo"},
                                                                       {"produto": "Sabonete Dove"}],
        "historico": [], "repor": {"inventario": True}, "reposicao": [{"id": "fff1", "nome": "Café Lua", "cada": 30, "unidade": "dia", "desde": day(-60), "origem": "inventario"},
                                                                     {"id": "fff2", "nome": "Shampoo Aurora", "cada": 60, "unidade": "dia", "desde": day(-20), "origem": "inventario"},
                                                                     {"id": "fff3", "nome": "Sabonete líquido", "cada": 60, "unidade": "dia", "desde": day(-20)}]}
AFTER = "O InventarIA não respondeu: a compra fica guardada e vai para lá depois."
CARDS = """() => ['repAgora', 'invAgora'].map((k) => document.getElementById(k).hidden ? [] : [...document.querySelectorAll('#' + { repAgora: 'restock-now', invAgora: 'inventory-now' }[k] + '-list .restock-turn')].map((l) => l.querySelector('b').textContent))"""


async def until(cond, s=8):
    for _ in range(int(s * 10)):
        if await cond():
            return True
        await asyncio.sleep(0.1)
    return False


async def main():
    inv = InventariaFalso(cons())
    with App(HOME, fetch=False) as app:
        root = os.path.dirname(os.path.join(app.folder, "share"))
        os.makedirs(os.path.join(root, "inventario"), exist_ok=True)
        with open(os.path.join(root, "inventario", "integracao.json"), "w", encoding="utf-8") as f:
            json.dump({"url": f"http://127.0.0.1:{inv.http.server_address[1]}", "chave": "chave-do-inventaria"}, f)
        async with async_playwright() as p:
            for w in (390, 1280):
                inv.is_muted, inv.consumables = False, cons()
                inv.requests.clear()
                app.api("PUT", "/api/config", {**app.api("GET", "/api/estado")["config"], **HOME})
                b, pg = await page(p, w, 900 if w > 1000 else 844, tap=w < 1000, open_items=True)
                await pg.clock.install()
                await pg.goto(app.url)
                await pg.wait_for_selector("#invAgora", state="visible")

                async def card_list(*which_ones):
                    async def equal():
                        return await pg.evaluate(CARDS) == [list(x) for x in which_ones]
                    ok = await until(equal)
                    return ok, await pg.evaluate(CARDS)

                ok, saw = await card_list([], ["Filtro de água"])
                check(ok, f"{w}: o Café Lua, comprado há 10 dias no InventarIA com o nome novo, não está para repor ({saw})")

                async def purchase(name="Filtro de água"):
                    await pg.evaluate("n => [...document.querySelectorAll('[data-comprei]')].filter(b => b.closest('li, .i-card, .item').textContent.includes(n)).at(-1).click()", name)
                    await pg.wait_for_selector("#sel-undo", state="visible")

                inv.is_muted = True
                await purchase()
                await pg.wait_for_function("t => document.getElementById('restock-bought-txt').textContent.includes(t)", arg=AFTER)
                text = await pg.inner_text("#restock-bought-txt")
                check(text == "Você comprou Filtro de água. Volta no Agora até 7 dias antes desse tempo. " + AFTER, f"{w}: o cartão da compra diz que ela vai depois ({text})")
                ok, saw = await card_list([], [])
                check(ok, f"{w}: o comprado sai do Acabando no InventarIA ({saw})")
                check(await pg.evaluate("() => document.documentElement.scrollWidth <= innerWidth"), f"{w}: nada passa da largura")
                await pg.click("#sel-undo")
                ok, saw = await card_list([], ["Filtro de água"])
                check(ok, f"{w}: o Desfazer devolve ({saw})")
                await purchase()
                ok, saw = await card_list([], [])
                check(ok and not inv.requests, f"{w}: comprado de novo, com ele fechado ({saw}, {inv.requests})")
                await was_saved(app, lambda c: c["lista"][0]["compras"] == [day(0)])

                inv.is_muted, inv.consumables = False, cons(filter_sel=180, coffee=2)
                app.api("GET", "/api/reposicao/fontes")
                check([(x["caminho"].rsplit("/", 1)[1], x["corpo"]) for x in inv.requests] == [("comprado", {"nome": "Filtro de água"})],
                      f"{w}: ele abre, e a compra chega uma vez só ({inv.requests})")
                await pg.clock.fast_forward(61000)
                await pg.evaluate("() => document.dispatchEvent(new Event('visibilitychange'))")
                ok, saw = await card_list(["Café Lua"], [])
                check(ok, f"{w}: ao voltar para o app, o que mudou lá, uma vez só ({saw})")

                # Comprado o Shampoo Aurora Kids, a Reposição do Shampoo Aurora segue de onde estava; o Shampoo, sem dizer qual, é ele. E o Sabonete
                # Dove, que lá é o Sabonete, não recomeça o Sabonete líquido
                for name, account in (("Shampoo Aurora Kids", day(-20)), ("Shampoo", day(0)), ("Sabonete Dove", day(0))):
                    await purchase(name)
                    await pg.wait_for_function("n => document.getElementById('restock-bought-txt').textContent.startsWith('Você comprou ' + n + '.')", arg=name)
                    c = await was_saved(app, lambda c, n=name: next(i for i in c["lista"] if i["produto"] == n)["compras"] == [day(0)])
                    since = {r["nome"]: r["desde"] for r in app.saved_config()["reposicao"]}
                    check(since == {"Café Lua": day(-60), "Shampoo Aurora": account, "Sabonete líquido": day(-20)}, f"{w}: a compra do {name} ({since}, {c})")

                async def arrived():
                    return [x["corpo"] for x in inv.requests][1:] == [{"nome": "Shampoo Aurora Kids"}, {"nome": "Shampoo Aurora"}, {"nome": "Sabonete"}]
                check(await until(arrived), f"{w}: e cada uma chega ao consumível certo de lá ({inv.requests})")
                await b.close()
                check(not pg.errors, f"{w}: sem erros na página ({pg.errors})")

                # Sem conexão, às 23h58 de ontem: o Comprei hoje de dois e o Desfazer do segundo; a página fechada, e aberta hoje
                inv.consumables = cons()
                inv.requests.clear()
                app.api("PUT", "/api/config", {**app.api("GET", "/api/estado")["config"], **HOME})
                b, pg = await page(p, w, 900 if w > 1000 else 844, tap=w < 1000, open_items=True)
                await pg.clock.install(time=datetime.datetime.fromisoformat(day(-1) + "T23:58:00-03:00"))
                await pg.goto(app.url)
                await pg.wait_for_selector("#invAgora", state="visible")
                await pg.context.set_offline(True)
                await purchase("Sabonete Dove")
                await pg.click("#sel-undo")
                await purchase()
                await pg.clock.fast_forward(180000)
                await pg.locator("#restock-bought-op .pick", has_text="15 dias").click()  # a Duração, respondida já hoje, é da compra de ontem
                await pg.wait_for_timeout(500)
                check(not inv.requests, f"{w}: sem conexão, nada chega ({inv.requests})")
                old_errors, ctx = pg.errors, pg.context
                await pg.close()
                await ctx.set_offline(False)
                pg = await ctx.new_page()
                lost = []

                async def loses(r):  # a primeira resposta se perde no caminho: o servidor já atendeu
                    if lost:
                        return await r.continue_()
                    lost.append((await r.fetch()).status)
                    await r.abort()
                    return None
                await pg.route("**/api/reposicao/comprado", loses)
                await pg.goto(app.url)
                wants = [("comprado", {"nome": "Sabonete", "em": day(-1)}), ("desfazer", {"nome": "Sabonete", "dura_ate": day(40), "em": day(-1)}),
                        ("comprado", {"nome": "Filtro de água", "em": day(-1)}), ("comprado", {"nome": "Filtro de água", "dias": 15, "em": day(-1)})]

                async def all_items():
                    return len(inv.requests) >= len(wants)
                await until(all_items, 15)
                await pg.wait_for_timeout(1000)
                saw = [(x["caminho"].rsplit("/", 1)[1], x["corpo"]) for x in inv.requests]
                check(saw == wants and lost == [200], f"{w}: aberto com conexão, tudo chega, na ordem, com o dia da compra e uma vez só ({saw}, {lost})")
                check(await pg.evaluate("() => JSON.parse(localStorage.getItem('ofertas-bairro:inventario-por-avisar'))") == [], f"{w}: nada fica por mandar")
                cfg = await was_saved(app, lambda c: c["lista"][0]["compras"] == [day(-1)])
                check(app.saved_config()["lista"][0]["compras"] == [day(-1)], f"{w}: aqui, a compra também é de ontem ({cfg})")

                # e com a página aberta, quando a conexão volta
                await ctx.set_offline(True)
                await purchase("Sabonete Dove")
                await ctx.set_offline(False)
                wants.append(("comprado", {"nome": "Sabonete"}))
                check(await until(all_items), f"{w}: a conexão volta, e a compra vai sozinha ({inv.requests[4:]})")
                old_errors = [e for e in old_errors if "ERR_INTERNET_DISCONNECTED" not in e]
                check(not old_errors, f"{w}: sem erros na página ({old_errors})")
                await b.close()
    inv.closes()


asyncio.run(main())
summary()
