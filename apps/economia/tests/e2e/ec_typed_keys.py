# EconomIA: o App ID e a chave escritos em Configurações › Integrações e ainda não salvos ficam quando a pessoa vai a outra aba e volta, e quando ela
# apaga a chave de outro serviço; apagar um serviço limpa os campos dele. Chaves inventadas.
import asyncio

from playwright.async_api import async_playwright

from base_e2e import CEP, App, check, open_more, open_sources, page, summary, waits

CFG = {"cep": CEP, "categorias": ["mercados", "online"], "lista": [{"produto": "Café Solar 500 g"}]}
FIELDS = "() => ['sh-app', 'sh-password', 'b-key'].map((id) => document.getElementById(id).value)"


async def main():
    async with async_playwright() as p:
        with App(CFG, fetch=False, before=lambda S: S.write_secrets({"brave": {"key": "chave-brave"}})) as app:
            b, pg = await page(p)
            await pg.goto(app.url)
            await open_more(pg, "integracoes")
            await waits(pg, "() => document.querySelector('#sources .grouping-val').textContent !== ''")
            await open_sources(pg, "shopee", "brave")
            await pg.fill("#sh-app", "12345")
            await pg.fill("#sh-password", "senha-inventada")
            await pg.wait_for_timeout(3200)  # dentro de 3 s, a tela não lê de novo
            await pg.click("#tab-dados")
            async with pg.expect_response("**/api/integracoes"):
                await pg.click("#tab-integracoes")
            await pg.wait_for_timeout(300)
            r = await pg.evaluate(FIELDS)
            check(r[:2] == ["12345", "senha-inventada"] and r[2], f"ir a outra aba e voltar não tira o que foi escrito ({r[:2]})")
            await pg.fill("#b-key", "outra-chave")
            await pg.click("#b-delete")
            await waits(pg, "() => document.getElementById('b-delete').hidden")
            await pg.wait_for_timeout(300)
            r = await pg.evaluate(FIELDS)
            check(r == ["12345", "senha-inventada", ""], f"apagar a chave do Brave limpa só o campo dele ({r})")
            check(not pg.errors, f"sem erros na página {pg.errors}")
            await b.close()
    summary()


asyncio.run(main())
