"""Opção desligada some de tudo, e religada volta como estava: a frase do Odiar sem a IA e, sem os itens da casa, as perguntas prontas da Conversa, as
Categorias e as Vendas, no celular e no computador. A casa inventada."""
import re

from e2e_lib import main

HATED = "O EconomIA nunca sugere uma oferta com ela, e a IA também não."
ABOUT_ITEMS = ("cômodo", "item", "itens", "eletrodomésticos", "casa toda", "mudança")


def txt(s):
    return " ".join((s or "").replace("\xa0", " ").split())


async def body(r, p):
    r.start(search=False)
    r.app.request("PUT", "api/settings", {"consumiveis": True, "bens": True})
    assets = r.api("POST", "api/rooms", {"kind": "bens"})["room"]["id"]
    asset = r.api("POST", "api/items", {"room": assets, "name": "Carro Exemplo", "cat": "veiculos", "value": 1000})["item"]["id"]
    b = await r.browser(p)
    for size in ("cel", "pc"):
        ctx, pg = await r.page(b, size)

        async def hated_line():
            await r.open(pg, "#/amados", "#view")
            await pg.click(".tabbar .tab-add" if size == "cel" else ".top-actions .btn.new-button")
            await pg.wait_for_selector("#hated-name")
            await pg.click('[data-od-gosto="odiados"]')
            return txt(await pg.inner_text("[data-od-help]"))

        async def questions():
            await r.open(pg, "#/", "#view")
            await pg.locator('[data-act="chat"]').first.click()
            await pg.wait_for_selector("dialog[open].chat .chat-ideas")
            shown = [txt(t) for t in await pg.locator("dialog[open].chat .chat-ideas button").all_inner_texts()]
            await pg.click("dialog[open].chat [data-ed-open]")
            return shown + [txt(t) for t in await pg.locator("dialog[open] [data-ed-put]").all_inner_texts()]

        async def report_line():
            await r.open(pg, "#/mais", ".menu-row")
            return txt(await pg.locator('.menu-row[href="#/relatorio"] .mb > span').text_content())

        async def goods_screens():
            """O que as Categorias, a Nova categoria e as Vendas dizem, com um bem à venda e sem nada à venda."""
            await r.open(pg, "#/categorias", "#p-cats")
            said = [re.sub(r" \d+$", "", txt(await pg.inner_text("#p-cats h2"))), {re.sub(r"\d+", "N", txt(t)) for t in await pg.locator("#p-cats .catrow .mb > span").all_inner_texts()}]
            await pg.click(".tabbar .tab-add" if size == "cel" else ".top-actions .btn.new-button")
            said.append([txt(t) for t in await pg.locator("dialog[open] .cn-kind button").all_inner_texts()])
            await pg.click("dialog[open] [data-x]")
            await r.open(pg, "#/vendas", ".mscreen")
            said.append(txt(await pg.inner_text(".mscreen .empty p")))
            r.app.request("POST", "api/items/bulk", {"items": [{"id": asset, "sale": {"price": 100}}]})
            await pg.reload()
            await pg.wait_for_selector(".vendas .ssum-n")
            said += [txt(await pg.inner_text(".vendas .ssum-n")), await pg.locator(".vendas input[type=search]").first.get_attribute("aria-label"), await pg.locator('[data-act="vendas-agrupar"]').count() > 0]
            r.app.request("POST", "api/items/bulk", {"items": [{"id": asset, "sale": False}]})
            return said

        async def report():
            """O que o Relatório diz no alto, os números dele e o que se mostra."""
            await r.open(pg, "#/relatorio", ".report .rmeta")
            return [re.sub(r" · \d\d/.*", "", txt(await pg.inner_text(".report .rmeta"))), [txt(t) for t in await pg.locator(".report .kpis.rtotal .kpi").all_inner_texts()],
                    [txt(t) for t in await pg.locator(".rep-filter .rep-sw-l").all_text_contents()]]

        r.eq(await hated_line(), HATED, f"{size}: com a IA")
        r.app.request("PUT", "api/settings", {"ai": False})
        r.eq(await hated_line(), "O EconomIA nunca sugere uma oferta com ela.", f"{size}: sem a IA, a frase não fala dela")
        r.app.request("PUT", "api/settings", {"ai": True})
        r.eq(await hated_line(), HATED, f"{size}: religada, volta")

        whole = await report()
        r.check(" em " in whole[0] and "Mostrar itens" in whole[2], f"{size}: o Relatório com os itens ({whole})")
        both = await goods_screens()
        r.eq((both[0], both[2], both[3], both[5], both[6]), ("Categorias de itens", ["Itens", "Consumíveis"], "Escolha um item da casa ou um bem.", "Procurar item", True), f"{size}: com os itens da casa ({both})")
        r.check("Nenhum item" in both[1] and both[4].startswith("1 item à venda"), f"{size}: contados como itens ({both})")
        everything = await questions()
        r.check(any("cômodo" in q for q in everything), f"{size}: com os itens da casa, as perguntas dos cômodos")
        r.app.request("PUT", "api/settings", {"itens": False})
        without = await questions()
        r.eq([q for q in without if any(w in q for w in ABOUT_ITEMS)], [], f"{size}: sem os itens da casa, nenhuma pergunta de cômodo nem de item")
        r.check(len(without) >= 6 and "Quanto valem os bens?" in without and "Quais consumíveis nós temos?" in without, f"{size}: as dos bens e dos consumíveis ficam ({without})")
        paper = await report()
        r.check(paper[0].startswith("1 bem") and not re.search(r"\b[Ii]te(?:m|ns)\b|[Cc]ômodo", " ".join([paper[0], *paper[1], *paper[2]])) and "Mostrar bens" in paper[2], f"{size}: o Relatório só com os bens e os consumíveis ({paper})")
        only = await goods_screens()
        r.eq((only[0], only[2], only[3], only[5], only[6]), ("Categorias dos bens", ["Bens", "Consumíveis"], "Escolha um bem.", "Procurar bem", False), f"{size}: sem os itens da casa, os bens ({only})")
        r.check(not any("ite" in t for t in only[1]) and only[4].startswith("1 bem à venda"), f"{size}: contados como bens ({only})")
        await r.open(pg, "#/mais", '.menu-row[href="#/categorias"]')
        r.eq(txt(await pg.locator('.menu-row[href="#/categorias"] .mb > span').text_content()), "Para agrupar os bens, cada uma com a sua cor.", f"{size}: a linha do Mais fala dos bens")
        r.app.request("PUT", "api/settings", {"bens": False})
        await r.open(pg, "#/mais", '.menu-row[href="#/categorias"]')
        r.eq((await pg.locator('.menu-row[href="#/vendas"]').count(), txt(await pg.locator('.menu-row[href="#/categorias"] .mb > span').text_content())), (0, "Para agrupar os consumíveis, cada uma com a sua cor."),
             f"{size}: só com os consumíveis, nada vai à venda")
        await r.open(pg, "#/categorias", "#p-cats-cons")
        r.eq(await pg.locator("#p-cats").count(), 0, f"{size}: e só as categorias deles")
        r.app.request("PUT", "api/settings", {"bens": True})
        if size == "cel":  # no computador, o Relatório fica na barra lateral, sem a frase
            r.eq(await report_line(), "Com fotos e gráficos. Baixa em PDF.", f"{size}: o Relatório do Mais não promete os cômodos")
        r.app.request("PUT", "api/settings", {"itens": True})
        if size == "cel":
            r.eq(await report_line(), "Por cômodo, com fotos e gráficos. Baixa em PDF.", f"{size}: religados, promete")
        r.eq(await questions(), everything, f"{size}: religados, voltam as de antes")
        r.eq(await goods_screens(), both, f"{size}: e as Categorias e as Vendas também")
        r.eq(await report(), whole, f"{size}: e o Relatório")
        await ctx.close()


main("e2e_options_off", body)
