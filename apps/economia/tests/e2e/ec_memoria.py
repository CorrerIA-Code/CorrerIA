# EconomIA 1.52.0: Mais › Configurações › Integrações › Memória da IA. Uma memória só, da casa, compartilhada por todos os
# apps (fica em share/familia/memoria_ia.json, fora do app): o quadro vem antes do Falar e diz isso; o que outro app escreveu
# aparece; escrever uma frase põe na lista e no arquivo; apagar tira; com Usar IA desligado, o quadro some.
import asyncio
import json
import os

from playwright.async_api import async_playwright

from base_e2e import CEP, App, open_more, check, waits, page, summary, shot


async def main():
    cfg = {"cep": CEP, "categorias": ["mercados"], "usar_ia": True, "lista": [{"produto": "Café Pilão 500 g", "compras": []}]}
    with App(cfg, fetch=False) as app:
        file = os.path.join(app.folder, "familia", "memoria_ia.json")
        os.makedirs(os.path.dirname(file), exist_ok=True)
        with open(file, "w", encoding="utf-8") as f:   # o que outro app da casa já escreveu
            json.dump({"versao": 1, "lista": [{"id": "r1", "texto": "A feira é no sábado", "em": "2026-11-02T09:30:00-0300", "app": "ResolvIA"}]}, f)
        async with async_playwright() as p:
            b, pg = await page(p)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1200)
            await open_more(pg, "integracoes")
            card = pg.locator("#memoriaIa")
            await waits(pg, "() => document.querySelectorAll('#mem-list li').length === 1")
            check(await card.is_visible(), "o quadro Memória da IA aparece")
            check(" ".join((await card.locator("h2").text_content()).split()) == "Memória da IA", "com o título Memória da IA")
            check((await card.locator(".sec-meta").text_content()).strip() == "O que você escreve aqui a IA lembra em toda conversa, em todos os módulos.", "diz que é compartilhada")
            order = await pg.evaluate("[...document.querySelectorAll('section.panel.settings')].filter(s => s.offsetParent).map(s => s.getAttribute('aria-labelledby'))")
            check("h-memoria" in order and order.index("h-falar") == order.index("h-memoria") + 1, f"logo antes do Falar, depois do IA ({order})")
            row = await pg.locator("#mem-list li").first.text_content()
            check("A feira é no sábado" in row and "ResolvIA" in row, "o que outro app escreveu aparece, com o app")
            check(await card.locator("h2 svg").count() >= 1 and await card.locator("#mem-save svg").count() == 1, "o título e o botão com ícone")
            heights = await pg.evaluate("[document.getElementById('memTexto').getBoundingClientRect().height, document.getElementById('mem-save').getBoundingClientRect().height].map(Math.round)")
            check(heights == [50, 50], f"o campo e o botão com a altura da família ({heights})")
            check(await pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), "nada sai da tela")
            await card.scroll_into_view_if_needed()
            await shot(pg, "memoria-ia")
            await pg.fill("#memTexto", "A feira da casa é sempre no sábado de manhã, e o pão é o da padaria da esquina, nunca o do mercado")
            check(await pg.evaluate("(() => { const t = document.querySelector('#memTexto'); return t.scrollHeight <= t.clientHeight + 1 && t.offsetHeight > 60; })()"), "o campo cresce com o texto, sem rolagem dentro dele")
            await pg.fill("#memTexto", "O café é sempre o da marca azul")
            await pg.click("#mem-save")
            await waits(pg, "() => document.querySelectorAll('#mem-list li').length === 2")
            check(await pg.input_value("#memTexto") == "", "o campo fica vazio para a próxima")
            with open(file, encoding="utf-8") as f:
                item_list = json.load(f)["lista"]
            check([(x["texto"], x["app"]) for x in item_list] == [("A feira é no sábado", "ResolvIA"), ("O café é sempre o da marca azul", "EconomIA")], "e fica na pasta share, para todos os apps")
            await pg.click("#mem-save")
            await waits(pg, "() => /Escreva o que é para lembrar/.test(document.body.innerText)")
            await pg.locator("#mem-list .mem-del").nth(1).click()
            await waits(pg, "() => document.querySelectorAll('#mem-list li').length === 1")
            check(not pg.errors, f"sem erros na página {pg.errors}")
            # a lista que não veio: a frase da família e o Tentar de novo, que some quando ela chega
            await pg.route("**/api/memoria-ia", lambda r: r.abort())
            await pg.reload()
            await open_more(pg, "integracoes")
            await waits(pg, "() => !document.getElementById('mem-missing').hidden")
            check((await pg.locator("#mem-missing").text_content()).startswith("Sem conexão com o "), "sem a lista, o cartão diz por quê")
            again = card.locator("[data-tenta=memoria]")
            check(await again.is_visible() and (await again.text_content()).strip() == "Tentar de novo", "com o Tentar de novo")
            await again.scroll_into_view_if_needed()
            await shot(pg, "memoria-ia-sem-conexao")
            await pg.unroute("**/api/memoria-ia")
            await again.click()
            await waits(pg, "() => document.querySelectorAll('#mem-list li').length === 1")
            check(await pg.locator("#mem-missing").is_hidden() and await again.count() == 0, "a lista chega, e a frase e o botão somem")
            await b.close()


asyncio.run(main())
summary()
