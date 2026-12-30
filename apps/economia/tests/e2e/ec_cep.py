# Em Configurações › Casa, a rua, o bairro e a cidade embaixo do CEP (o que não existe avisa; pela metade ou sem resposta, nada); em Mais › Lojas, o
# CEP da loja posta à mão preenche o endereço (sem apagar o que a pessoa escreveu), que vai com ela e aparece na linha. A BrasilAPI falsa do
# support.py, com CEPs e endereços inventados.
import asyncio

from playwright.async_api import async_playwright

from base_e2e import CEP, SHOTS, App, open_more, check, waits, page, summary

WIDTH = "() => document.documentElement.scrollWidth > innerWidth"
ROW = "() => ['novaLojaCep', 'novaLojaEnd'].map((id) => { const q = document.getElementById(id).getBoundingClientRect(); return [Math.round(q.top), Math.round(q.width)]; })"


async def main():
    cfg = {"cep": CEP, "raio_km": 2, "categorias": ["mercados"], "lista": [{"produto": "Café Sol 500 g"}]}
    with App(cfg, fetch=False) as app:
        async with async_playwright() as p:
            for width in (390, 320):
                tag = f"[{width}]"
                b, pg = await page(p, width)
                await pg.goto(app.url)
                await pg.wait_for_timeout(1200)
                await open_more(pg, "casa")
                await waits(pg, "() => !document.getElementById('cepEnd').hidden")
                check(await pg.text_content("#cepEnd") == "Rua das Flores, Jardim Exemplo, Exemplópolis - SP", f"{tag} embaixo do CEP, a rua, o bairro e a cidade")
                check(not await pg.evaluate(WIDTH), f"{tag} nada passa da largura")
                if width == 390:
                    await pg.locator("#mp-casa section").first.screenshot(path=SHOTS + "/ecc-cep-casa.png")
                    await pg.fill("#cep", "01002000")
                    await waits(pg, "() => /Ipês/.test(document.getElementById('cepEnd').textContent)")
                    check(app.saved_config()["cep"] == "01002-000", "outro CEP: o endereço muda e o CEP é salvo")
                    await pg.fill("#cep", "09999000")
                    await waits(pg, "() => /Não achei esse CEP/.test(document.getElementById('cepEnd').textContent)")
                    check("err" in await pg.get_attribute("#cepEnd", "class"), "o CEP que não existe: o aviso")
                    await pg.fill("#cep", "0100")
                    await pg.wait_for_timeout(300)
                    check(await pg.locator("#cepEnd").is_hidden(), "pela metade, nada")
                    await pg.fill("#cep", "05999999")
                    await pg.wait_for_timeout(800)
                    check(await pg.locator("#cepEnd").is_hidden() and await pg.input_value("#cep") == "05999-999", "sem resposta da BrasilAPI, nada aparece e o CEP fica à mão")
                    await pg.fill("#cep", CEP)
                    await waits(pg, "() => /Flores/.test(document.getElementById('cepEnd').textContent)")
                # ----- a loja posta à mão (pela janela Nova loja, no Adicionar / + / F2) -----
                await open_more(pg, "lojas")
                check(await pg.locator("#lojasSec #addLoja").count() == 0, f"{tag} sem o formulário Adicionar dentro do cartão")
                if width >= 1000:
                    await pg.keyboard.press("F2")
                else:
                    await pg.click("#tabAdd")
                await waits(pg, "() => !document.getElementById('janela').hidden && !!document.getElementById('novaLojaCep').getClientRects().length")
                check((await pg.text_content("#jnTitTxt")) == "Nova loja", f"{tag} abre a janela Nova loja")
                r = await pg.evaluate(ROW)
                check(r[0][0] == r[1][0] and r[0][1] >= 110 and r[1][1] > r[0][1], f"{tag} o CEP e o endereço numa linha, o CEP estreito ({r})")
                check(not await pg.evaluate(WIDTH), f"{tag} o formulário cabe na largura")
                if width == 390:
                    await pg.fill("#novaLoja", "Mercado da Ana")
                    await pg.click('#novaLojaCatEsc [data-v="mercados"]')  # O Tipo de loja em botões
                    await pg.fill("#novaLojaCep", "01002000")
                    await waits(pg, "() => document.getElementById('novaLojaEnd').value !== ''")
                    check(await pg.input_value("#novaLojaCep") == "01002-000" and await pg.input_value("#novaLojaEnd") == "Avenida dos Ipês, Vila Nova, Exemplópolis - SP",
                          "o CEP preenche o endereço")
                    await pg.fill("#novaLojaEnd", "Avenida dos Ipês, 120, Vila Nova, Exemplópolis - SP")
                    await pg.fill("#novaLojaCep", "01001000")
                    await pg.wait_for_timeout(600)
                    check(await pg.input_value("#novaLojaEnd") == "Avenida dos Ipês, 120, Vila Nova, Exemplópolis - SP", "outro CEP não apaga o que a pessoa escreveu")
                    await pg.fill("#novaLojaCep", "01002000")
                    await pg.locator("#addLoja").screenshot(path=SHOTS + "/ecc-cep-loja.png")
                    await pg.click("#lojaOutro")
                    await pg.wait_for_timeout(700)
                    new_one = {"categoria": "mercados", "nome": "Mercado da Ana", "cep": "01002-000", "endereco": "Avenida dos Ipês, 120, Vila Nova, Exemplópolis - SP"}
                    check(new_one in app.saved_config()["lojas"]["adicionar"], f"a loja vai com o CEP e o endereço ({app.saved_config()['lojas']['adicionar']})")
                    check(not await pg.is_hidden("#janela") and [await pg.input_value(s) for s in ("#novaLoja", "#novaLojaCep", "#novaLojaEnd")] == ["", "", ""], "Adicionar e abrir outro: janela aberta e formulário limpo")
                    # o novo CEP enche o campo vazio; o que não existe avisa
                    await pg.fill("#novaLojaCep", "09999-000")
                    await waits(pg, "() => /Não achei esse CEP/.test(document.getElementById('lojaMsg').textContent)")
                    check(await pg.input_value("#novaLojaEnd") == "", "o que não existe não preenche nada")
                    await pg.fill("#novaLojaCep", "01001000")
                    await waits(pg, "() => /Flores/.test(document.getElementById('novaLojaEnd').value)")
                    check(await pg.text_content("#lojaMsg") == "", "achado o CEP, o aviso sai")
                    await pg.click("#jnX")
                    await pg.click("#sairDescartar")
                    await waits(pg, "() => document.getElementById('janela').hidden")
                    # sem localização no mapa, a loja adicionada fica na aba Online (quando ela aparece)
                    if await pg.locator('#lojasAbas [data-loja-aba="online"]').count():
                        await pg.click('#lojasAbas [data-loja-aba="online"]')
                    check("Avenida dos Ipês, 120" in await pg.text_content("#lojasCats"), "o endereço na linha da loja")
                    if await pg.locator('#lojasAbas [data-loja-aba="mercados"]').count():
                        await pg.click('#lojasAbas [data-loja-aba="mercados"]')
                else:
                    await pg.click("#jnX")
                    await waits(pg, "() => document.getElementById('janela').hidden")
                check(not pg.errors, f"{tag} sem erros na página {pg.errors}")
                await b.close()
    summary()


asyncio.run(main())
