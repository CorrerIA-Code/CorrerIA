# A abertura do app (a revisão final): a lista do Exemplo nunca aparece no lugar da casa.
# - com o sinal ruim (os dados demoram 3 s), a logo e depois a lista da casa, sem o Exemplo; o + tocado antes de os
#   dados chegarem abre a janela assim que eles chegam;
# - sem conexão, «Sem conexão com o Home Assistant.» com o Tentar de novo, sem nada que grave, e a página carrega sozinha
#   quando a rede volta; dentro do Home Assistant, com um 404 ou um 502 (o app reiniciando), «O EconomIA não respondeu.», e
#   com um 401 (a sessão acabou), «Recarregue a página.»;
# - uma casa nova começa vazia: salvar o CEP não grava a lista do Exemplo, nem a manda para a lista do Home Assistant;
# - o InventarIA travado (aceita a conexão e não responde) não segura a abertura.
# Casa, itens e lojas inventados.
import asyncio
import json
import os
import socket
import time

from playwright.async_api import async_playwright

from fake_api import FakeApi
from support import strip
from base_e2e import CEP, App, FakeHA, check, waits, page, summary, shot

CFG = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "lista": [{"produto": "Arroz de Exemplo"}, {"produto": "Feijão de Exemplo"}]}
WITHOUT = "Sem conexão com o Home Assistant."
SIGHT = """() => { const v = (s) => { const e = document.querySelector(s); return !!(e && e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden'); };
  return {logo: v('#opening'), carga: v('#v-carga') ? document.getElementById('load-txt').textContent : '', tentar: v('#load-retry'), banner: v('#banner'), barra: v('.tabbar'), acoes: v('.top-acts'), lado: v('#sidebar button'),
    telas: ['v-lista', 'v-roteiro', 'v-ofertas', 'v-mais'].filter((i) => v('#' + i)), itens: document.querySelectorAll('#wish li[data-k]').length}; }"""


async def bad_signal(p):
    with App(CFG, fetch=False) as app:
        for width, height in ((390, 844), (1280, 900)):
            b, pg = await page(p, width, height)

            async def delay_time(route):
                await asyncio.sleep(3)
                await route.continue_()
            await pg.route("**/api/estado", delay_time)
            await pg.goto(app.url)
            await pg.wait_for_timeout(900)
            v = await pg.evaluate(SIGHT)
            check(v["logo"] and not v["carga"] and not v["banner"] and not v["telas"], f"[{width}] enquanto os dados não chegam: a logo ({v})")
            await pg.locator('#tabAdd:visible, [data-acao="adicionar"]:visible').first.click()  # o toque de quem tem pressa
            await waits(pg, "() => document.querySelectorAll('#wish li[data-k]').length === 2", 12000)
            v = await pg.evaluate(SIGHT)
            check(not v["carga"] and not v["logo"] and v["itens"] == 2, f"[{width}] 3 s depois, a lista da casa ({v})")
            await waits(pg, "() => { const i = document.querySelector('#window-body #new-item'); return !!(i && i.getClientRects().length); }")
            check(True, f"[{width}] o + tocado antes de os dados chegarem abre o Novo item")
            await pg.fill("#new-item", "Leite de teste")
            await pg.click("#addOk")
            await pg.wait_for_timeout(500)
            check("Leite de teste" in [i["produto"] for i in app.saved_config()["lista"]], f"[{width}] e o item vai para a casa")
            app.S.write_config(dict(app.saved_config(), lista=CFG["lista"]))
            check(not pg.errors, f"[{width}] sem erros na página {pg.errors}")
            await b.close()


async def without_network(p):
    with App(CFG, fetch=False) as app:
        b, pg = await page(p)
        fell = {"on": True}

        async def maybe(route):
            await (route.abort() if fell["on"] else route.continue_())
        await pg.route("**/api/**", maybe)
        await pg.goto(app.url)
        await waits(pg, "() => !document.getElementById('load-action').hidden")
        v = await pg.evaluate(SIGHT)
        check(v["carga"] == WITHOUT and v["tentar"] and not v["logo"], f"sem conexão ao abrir: o aviso e o Tentar de novo ({v})")
        check(not v["barra"] and not v["acoes"] and not v["telas"] and not v["banner"], f"e nada que grave, nem o Exemplo ({v})")
        await shot(pg, "abertura-sem-conexao")
        await pg.click("#load-retry")
        await waits(pg, "() => !document.getElementById('load-action').hidden")
        check((await pg.evaluate(SIGHT))["carga"] == WITHOUT, "o Tentar de novo sem rede: o aviso volta")
        fell["on"] = False
        t = time.time()
        await waits(pg, "() => document.querySelectorAll('#wish li[data-k]').length === 2", 9000)
        v = await pg.evaluate(SIGHT)
        check(v["barra"] and v["telas"] == ["v-lista"] and not v["carga"] and not v["logo"], f"a rede volta, e a lista carrega sozinha ({time.time() - t:.1f} s, {v})")
        check(not pg.errors, f"sem erros na página {pg.errors}")
        await b.close()


async def in_home_assistant(p):
    """O endereço do Ingress: qualquer resposta que não seja a do app diz o que houve, nunca o Exemplo."""
    for code, sentence in ((404, "O EconomIA não respondeu."), (502, "O EconomIA não respondeu."), (401, "A sessão do Home Assistant expirou. Recarregue a página.")):
        api = FakeApi("vazio")
        base = "http://addon.test/api/hassio_ingress/abc/"
        times = {"n": 0}

        async def serve(route):
            cam = route.request.url[len(base):].split("?")[0]
            if cam == "api/estado":
                times["n"] += 1
                if times["n"] == 1:
                    await route.fulfill(status=code, body="404: Not Found", content_type="text/plain")
                    return
            if not cam:
                with open(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "app", "www", "index.html"), "rb") as f:
                    await route.fulfill(body=f.read(), content_type="text/html")
                return
            await route.fulfill(body=json.dumps(api.state if cam == "api/estado" else {}), content_type="application/json")
        b, pg = await page(p)
        await pg.context.route(base + "**", serve)
        await pg.goto(base)
        await waits(pg, "() => !document.getElementById('load-action').hidden")
        v = await pg.evaluate(SIGHT)
        check(v["carga"] == sentence and v["tentar"] and not v["banner"] and not v["barra"], f"no Home Assistant, um {code}: «{sentence}» ({v})")
        await waits(pg, "() => document.querySelectorAll('#wish li[data-k]').length > 0", 9000)
        check(await pg.locator("#v-carga").is_hidden(), f"{code}: e carrega sozinha")
        await b.close()


async def new_home(p):
    ha = FakeHA()
    ha.item_list("todo.shopping_list", "Lista de compras")
    ha.item("todo.shopping_list", "Pilha")
    with App({}, fetch=False, before=lambda S: strip(S, S.CONFIG), ha=ha) as app:
        b, pg = await page(p)
        await pg.goto(app.url)
        await waits(pg, "() => document.documentElement.classList.contains('no-data') === false")
        await pg.wait_for_timeout(600)
        v = await pg.evaluate(SIGHT)
        check(v["telas"] == ["v-lista"] and v["itens"] == 0 and v["banner"], f"casa nova: a lista vazia, e o Exemplo só para ver ({v})")
        t = " ".join((await pg.inner_text("#banner")).split())
        check("inventados" in t and "Buscar ofertas" in t and "são reais" not in t and "18/10" not in t, f"o aviso ({t})")
        t = " ".join((await pg.inner_text("#comecar")).split())
        check(t == "Vamos começar Salve o CEP: é com ele que o EconomIA acha as lojas perto de casa. Salvar o CEP Adicionar item Importar lista", f"o passo certo, o CEP, e as opções ({t})")
        check(not await pg.locator("#banner-action").is_visible(), "com o Vamos começar à vista, o aviso do Exemplo não repete o Salvar o CEP")
        await shot(pg, "abertura-casa-nova")
        await pg.click('.tabbar [data-view="ofertas"]')
        t = await pg.inner_text("#v-ofertas")
        check("Vencido" not in t, "as ofertas do Exemplo contam de hoje: nada vencido")
        await pg.click('#banner [data-ir="mais"]')
        await waits(pg, "() => !document.getElementById('mp-casa').hidden")
        check(True, "o Salvar o CEP do aviso abre Configurações › Casa")
        await pg.fill("#cep", "01001-000")  # os 8 números: salva sozinho
        await pg.wait_for_timeout(900)
        c = app.saved_config()
        check(c.get("cep") and c.get("lista") == [] and c.get("clubes") == [] and c.get("cupons_meus") == [], f"o CEP salvo, e mais nada ({c.get('cep')}, {c.get('lista')})")
        check(c["perfil"]["pets"] == {"cachorro": 0, "gato": 0, "outros": 0} and not c["sync"]["ativo"] and c["reposicao"] == [], f"sem o pet e a sincronização do Exemplo ({c['perfil']['pets']}, {c['sync']})")
        app.api("POST", "api/sincronizar-lista")
        check([i["summary"] for i in ha.all_items["todo.shopping_list"]] == ["Pilha"], f"a lista do Home Assistant fica como estava ({ha.all_items['todo.shopping_list']})")
        await pg.click('.tabbar [data-view="lista"]')
        t = " ".join((await pg.inner_text("#comecar")).split())
        check(t == "Vamos começar Adicione o que vocês compram sempre, como café ou sabão. Adicionar item Preencher o perfil Importar lista", f"com o CEP, o passo é o primeiro item ({t})")
        check(await pg.locator("#banner-action").is_hidden(), "e o aviso não pede o CEP de novo")
        await pg.click('#comecar [data-ir="item"]')
        await waits(pg, "() => { const i = document.querySelector('#window-body #new-item'); return !!(i && i.getClientRects().length); }")
        await pg.fill("#new-item", "Café Sol 500 g")
        await pg.click("#addOk")
        await pg.wait_for_timeout(500)
        check([i["produto"] for i in app.saved_config()["lista"]] == ["Café Sol 500 g"], "o primeiro item da casa é o que ela pôs")
        check(await pg.locator("#comecar").is_hidden(), "e o Vamos começar sai")
        check(not pg.errors, f"sem erros na página {pg.errors}")
        await b.close()


async def inventaria_travado(p):
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    s.listen(50)  # aceita a conexão e nunca responde
    url = f"http://127.0.0.1:{s.getsockname()[1]}"

    def before(S):
        folder = os.path.join(S.SHARE_HOME, "inventario")
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "integracao.json"), "w", encoding="utf-8") as f:
            json.dump({"url": url, "chave": "chave-de-teste"}, f)
    with App(dict(CFG, repor={"cronologia": False, "inventario": True}), fetch=False, before=before) as app:
        b, pg = await page(p)
        t = time.time()
        await pg.goto(app.url)
        await waits(pg, "() => document.querySelectorAll('#wish li[data-k]').length === 2", 12000)
        t = time.time() - t
        check(t < 4 and await pg.locator("#banner").is_visible(), f"com o InventarIA travado, a lista da casa abre logo ({t:.1f} s)")
        await b.close()
    s.close()


async def main():
    async with async_playwright() as p:
        await bad_signal(p)
        await without_network(p)
        await in_home_assistant(p)
        await new_home(p)
        await inventaria_travado(p)
    summary()


if __name__ == "__main__":
    asyncio.run(main())
