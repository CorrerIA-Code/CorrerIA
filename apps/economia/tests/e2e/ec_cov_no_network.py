# A cobertura da tela: sem conexão com o Home Assistant, as integrações (Shopee, AliExpress, Brave, Mercado Livre, Instagram, Google) dizem «Sem
# conexão com o Home Assistant.» no Testar, no Salvar, no Conectar e no Apagar, sem erro na tela; guardar uma versão sem rede também não quebra.
# Chaves inventadas.
import asyncio

from playwright.async_api import async_playwright

from base_e2e import CEP, App, check, page, summary
from inside import on_the_inside

CFG = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "lista": [{"produto": "Arroz de Exemplo"}]}
WITHOUT = "Sem conexão com o Home Assistant."
# cada integração: o campo do status, a função do Testar, o botão Salvar com os campos que ele pede e o Apagar
INTEG = [
    ("shSt", "testaInteg('shopee')", "sh-save", {"sh-app": "123456", "sh-password": "segredo-exemplo"}, "sh-delete"),
    ("alSt", "testaInteg('ali')", "al-save", {"al-app": "654321", "al-password": "segredo-exemplo"}, "al-delete"),
    ("bSt", "testaBrave()", "b-save", {"b-key": "chave-exemplo"}, "b-delete"),
    ("mlSt", "testaInteg('ml')", "ml-save", {"mlApp": "1234", "ml-password": "segredo-exemplo", "mlUrl": "https://exemplo.com/volta"}, "ml-delete"),
    ("iSt", "testaInteg('insta')", "i-save", {"i-key": "chave-exemplo"}, "i-delete"),
    ("gSt", "testaGoogle()", "g-save", {"g-key": "chave-exemplo"}, "g-delete"),
]


async def main():
    with App(CFG, fetch=False) as app:
        async with async_playwright() as p:
            b, pg = await page(p, without_csp=True)
            errors = []
            pg.on("pageerror", lambda e: errors.append(str(e)))
            await on_the_inside(pg, app.url)
            await pg.route("**/api/integracoes**", lambda r: r.abort())
            await pg.route("**/api/versoes/guardar", lambda r: r.abort())
            for st, testa, save, fields, delete in INTEG:
                await pg.evaluate(f"ECO_T.{testa}")
                await pg.wait_for_function(f"document.getElementById('{st}').textContent.includes('Sem conexão') || document.getElementById('{st}').textContent.includes('Não consegui')", timeout=8000)
                t1 = await pg.text_content(f"#{st}")
                await pg.evaluate(f"document.getElementById('{st}').textContent = ''")
                await pg.evaluate("(c) => { for (const [id, v] of Object.entries(c)) document.getElementById(id).value = v; }", fields)
                await pg.evaluate(f"document.getElementById('{save}').click()")
                await pg.wait_for_function(f"document.getElementById('{st}').textContent.includes('Sem conexão')", timeout=8000)
                t2 = await pg.text_content(f"#{st}")
                check(("Sem conexão" in t1 or "Não consegui" in t1) and t2 == WITHOUT, f"{testa} e {save} sem rede ({t1} | {t2})")
                await pg.evaluate("document.getElementById('toast').hidden = true")
                await pg.evaluate(f"document.getElementById('{delete}').click()")
                await pg.wait_for_function("!document.getElementById('toast').hidden", timeout=8000)
                check(await pg.text_content("#toast") == WITHOUT + " Tente de novo.", f"{delete} sem rede: o aviso")
            # o Conectar do Mercado Livre
            await pg.evaluate("document.getElementById('ml-code').value = 'TG-exemplo'; document.getElementById('mlSt').textContent = ''; document.getElementById('ml-connect').click()")
            await pg.wait_for_function("document.getElementById('mlSt').textContent.includes('Sem conexão')", timeout=8000)
            check(True, "o Conectar do Mercado Livre sem rede: o aviso")
            # guardar uma versão sem rede não quebra
            ok = await pg.evaluate("ECO_T.storeVersion('teste').then(() => true)")
            check(ok, "guardar uma versão sem rede termina sem erro")
            await pg.wait_for_timeout(300)
            check(not errors, f"nenhum erro na tela ({errors})")
            await b.close()
    summary()


asyncio.run(main())
