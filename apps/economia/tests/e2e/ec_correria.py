# EconomIA 1.7.0: Mais › Configurações › Integrações › CorrerIA. Começa desligado; ligar grava o arquivo que o CorrerIA lê
# (share/economia/correria.json); o CorrerIA (Claude) põe um item pela ferramenta e a página avisa "pela
# CorrerIA" e mostra o item; o último uso aparece no quadro; recarregar não desliga; desligar apaga o arquivo e fecha a rota.
# Não depende da IA: com Usar IA desligado, o quadro continua.
import asyncio
import json
import os
import urllib.error
import urllib.request

from playwright.async_api import async_playwright

from base_e2e import CEP, SHOTS, App, open_more, check, waits, page, summary


def tool(app, name, arguments=None, key=None):
    if key is None:
        with open(os.path.join(app.folder, "share", "correria.json"), encoding="utf-8") as f:
            key = json.load(f)["chave"]
    body = json.dumps({"nome": name, "argumentos": arguments or {}, "pessoa": {"id": "p1", "nome": "Ana"}, "cliente": "Claude"}).encode()
    req = urllib.request.Request(app.url + "api/integracao/ferramentas", data=body, method="POST",
                                 headers={"Content-Type": "application/json", "Authorization": "Bearer " + key, "X-App": "CorrerIA"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


async def main():
    cfg = {"cep": CEP, "categorias": ["mercados"], "usar_ia": False, "lista": [{"produto": "Café Pilão 500 g", "compras": []}]}
    with App(cfg, fetch=False) as app:
        file = os.path.join(app.folder, "share", "correria.json")
        async with async_playwright() as p:
            b, pg = await page(p)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1200)
            await open_more(pg, "integracoes")
            card = pg.locator('section[aria-labelledby="h-correria"]')
            check(await card.is_visible(), "o quadro do CorrerIA aparece, mesmo com a IA desligada")
            check(await pg.text_content("#correriaTxt") == "Veja e mude a lista de compras pela Conversa do CorrerIA, pelo WhatsApp ou por outra IA." and not await pg.is_checked("#correria")
                  and await pg.locator("#correria-usage").is_hidden(), "começa desligado (embaixo da chave, o que faz)")
            check(not os.path.exists(file), "desligado: sem arquivo")
            await pg.click("#correria")
            await waits(pg, "() => document.getElementById('correria').checked")
            await pg.wait_for_timeout(500)
            check(app.saved_config().get("correria") is True, "ligado e salvo")
            # Ligado e sem uso, o que fazer
            check(await pg.text_content("#correria-usage") == "Nenhum pedido. Faça um pedido na Conversa do CorrerIA." and await pg.locator("#correria-usage").is_visible(), "sem uso: o que fazer")
            check(os.path.exists(file), "ligar grava o arquivo que o CorrerIA lê")
            await card.screenshot(path=SHOTS + "/eccor-ligado.png")
            # o CorrerIA põe um item: a página avisa e mostra
            st, d = tool(app, "por_na_lista", {"produto": "Pão de forma"})
            check(st == 200 and d["texto"].startswith("Pus Pão de forma na lista"), f"a ferramenta grava ({st} {d})")
            check(tool(app, "lista", key="errada")[0] == 401, "chave errada: 401")
            await pg.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
            await waits(pg, "() => /pelo CorrerIA/.test(document.getElementById('toast').textContent)")
            check(await pg.text_content("#toast") == "Sua lista foi atualizada pelo CorrerIA", "o aviso diz quem mudou")
            t = await pg.text_content("#correria-usage")
            check(t.startswith("Último uso: Claude, hoje ") and await pg.text_content("#correriaTxt") == "Veja e mude a lista de compras pela Conversa do CorrerIA, pelo WhatsApp ou por outra IA.", f"o último uso no quadro ({t})")
            await pg.click('.tabbar [data-view="lista"]')
            check("Pão de forma" in await pg.text_content("#v-lista"), "o item aparece na Minha lista")
            # a página grava depois: o item fica e o CorrerIA continua ligado
            await pg.reload()
            await pg.wait_for_timeout(1200)
            await open_more(pg, "integracoes")
            check(await pg.is_checked("#correria"), "recarregar não desliga")
            await pg.click("#correria")
            await waits(pg, "() => document.getElementById('correria-usage').hidden && !document.getElementById('correria').checked")
            await pg.wait_for_timeout(500)
            was_saved = app.saved_config()
            check(was_saved.get("correria") is False and "Pão de forma" in [i["produto"] for i in was_saved["lista"]], "desligado e o item continua")
            check(not os.path.exists(file), "desligar apaga o arquivo")
            check(tool(app, "lista", key="qualquer")[0] == 401, "desligado: a rota fecha")
            check(not pg.errors, f"sem erros na página {pg.errors}")
            await b.close()


asyncio.run(main())
summary()
