# EconomIA 1.12.0: Minha lista › o nome do item sugere enquanto a pessoa digita, a partir de 2 letras, logo abaixo da linha
# com os botões: primeiro o que já esteve na lista (o histórico), depois os nomes genéricos dos produtos vistos nas lojas,
# sem marca e sem tamanho ("arroz" → Arroz branco, Arroz integral…). Tocar numa preenche o campo; Adicionar fecha a lista;
# o que já está na lista não aparece. Marcas e produtos inventados.
import asyncio

from playwright.async_api import async_playwright

from base_e2e import CEP, App, check, waits, new_entry, page, summary, shot

BRANDS = ["Pratinho", "Brilhux", "Tio Zeca"]
NAMES = ([f"Arroz Branco {m} Tipo 1 5kg" for m in BRANDS] + [f"Arroz Integral {m} 1kg" for m in BRANDS[:2]]
         + ["Arroz Parboilizado Pratinho 5kg", "Arroz Parboilizado Brilhux 1kg", "Arroz Tio Zeca Tipo 1 5kg", "Arroz Tio Zeca Agulhinha 2kg"]
         + ["Sabão em Pó Brilhux 1,6kg", "Sabão em Pó Pratinho 800g"])


def vocab(S):
    S.learn_names(NAMES, BRANDS)
    S.write_vocab()


async def options(pg):
    return await pg.locator(".sug-box .sug-op").all_inner_texts()


async def types(pg, text):
    await pg.fill("#new-item", "")
    await pg.locator("#new-item").press_sequentially(text, delay=30)


async def main():
    cfg = {"cep": CEP, "categorias": ["mercados"], "lista": [{"produto": "Arroz integral", "compras": []}],
           "historico": [{"produto": "Arroz cateto", "compras": ["2026-10-01", "2026-10-20"], "saiu": "2026-10-25"},
                         {"produto": "Feijão preto", "compras": ["2026-10-02"], "saiu": "2026-10-25"}]}
    with App(cfg, fetch=False, before=vocab) as app:
        async with async_playwright() as p:
            for width in (390, 320):
                b, pg = await page(p, width, 844 if width == 390 else 700)
                await pg.goto(app.url)
                await pg.wait_for_timeout(1200)
                await pg.click('.tabbar [data-view="lista"]')
                await pg.wait_for_timeout(300)
                await new_entry(pg)  # A janela Novo item
                await pg.click("#new-item")
                check(await pg.locator(".sug-box").count() == 0, f"[{width}] sem nada digitado, nenhuma sugestão")
                await types(pg, "a")
                await pg.wait_for_timeout(400)
                check(await pg.locator(".sug-box").count() == 0, f"[{width}] com uma letra, nenhuma")
                await types(pg, "arroz")
                await waits(pg, "() => document.querySelectorAll('.sug-box .sug-op').length >= 3")
                ops = await options(pg)
                check(ops[:3] == ["Arroz cateto", "Arroz branco", "Arroz parboilizado"] and "Arroz integral" not in ops and "Arroz agulhinha" in ops,
                      f"[{width}] o do histórico primeiro, depois os das lojas, sem marca, e os da lista pronta (1.33.0); o Arroz integral já está na lista ({ops})")
                box = await pg.evaluate("""() => { const f = document.getElementById('new-item').getBoundingClientRect(), s = document.querySelector('.sug-box');
                  return { abaixo: s.getBoundingClientRect().top >= f.bottom - 6, depois: s.previousElementSibling.id, largura: Math.round(s.getBoundingClientRect().width),
                           cabe: document.documentElement.scrollWidth <= innerWidth }; }""")
                check(box["abaixo"] and box["depois"] == "new-item" and box["cabe"], f"[{width}] a lista logo abaixo do campo, sem passar da tela ({box})")
                await pg.wait_for_timeout(600)  # a rolagem até a lista
                vis = await pg.evaluate("() => { const s = document.querySelector('.sug-box').getBoundingClientRect(), t = document.getElementById('window-body').getBoundingClientRect(); return [Math.round(s.bottom), Math.round(t.bottom)]; }")
                check(vis[0] <= vis[1], f"[{width}] a lista aparece inteira, dentro da janela (o corpo dela rola) ({vis})")
                await shot(pg, f"sugestoes-{width}")
                # tocar numa preenche o campo e fecha
                await pg.locator(".sug-op", has_text="Arroz parboilizado").click()
                await pg.wait_for_timeout(500)
                check(await pg.input_value("#new-item") == "Arroz parboilizado" and await pg.locator(".sug-box").count() == 0,
                      f"[{width}] tocar preenche o campo e fecha a lista")
                # a palavra que está sendo digitada completa, com o acento das lojas
                await types(pg, "sab")
                await waits(pg, "() => document.querySelectorAll('.sug-box .sug-op').length >= 2")
                check((await options(pg))[:2] == ["Sabão", "Sabão em pó"], f"[{width}] sab → Sabão, Sabão em pó, depois a lista pronta ({await options(pg)})")
                await pg.locator(".sug-op", has_text="Sabão em pó").click()
                item = f"Sabão em pó {1 if width == 390 else 2} kg"  # o tamanho a pessoa escreve depois
                await pg.locator("#new-item").press_sequentially(item[len("Sabão em pó"):], delay=30)
                await pg.wait_for_timeout(500)
                await pg.click("#addOk")
                await pg.wait_for_timeout(500)
                if await pg.locator("#new-same").is_visible():  # o de 1 kg já está na lista
                    await pg.locator("#new-same [data-same='two']").click()
                    await pg.wait_for_timeout(500)
                check(await pg.locator(".sug-box").count() == 0, f"[{width}] Adicionar fecha a lista")
                await new_entry(pg)
                item_list = [i["produto"] for i in app.saved_config()["lista"]]
                check(item in item_list, f"[{width}] e o item entra ({item_list})")
                # o que entrou na lista sai das sugestões; o que saiu da lista (o histórico) aparece
                await types(pg, "sabão em")
                await waits(pg, "() => document.querySelectorAll('.sug-box .sug-op').length >= 1")
                check(item not in await options(pg), f"[{width}] o que já está na lista não é sugerido ({await options(pg)})")
                await b.close()
    summary()


asyncio.run(main())
