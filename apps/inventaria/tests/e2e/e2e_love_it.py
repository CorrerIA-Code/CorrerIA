"""O coração na linha do consumível, o Amei e o Odiei na ficha com o porquê, os filtros Amados e Odiados, Mais › Amados e odiados (por categoria, com
os arquivados) e as marcas e os produtos odiados (o Odiar marca ou produto, o nome recusado vazio, o tirar com o Desfazer). Marcas e Produtos em
dois cartões, sem o botão no vazio, o Amar marca ou produto pelo Adicionar do alto e pelo + da barra, e a linha do consumível sem o estado e com a
lixeira. Os consumíveis inventados."""
import time

from e2e_lib import OVERFLOW, main


def txt(s):
    return " ".join((s or "").replace("\xa0", " ").split())


def wait(fn, msg):
    for _ in range(50):
        v = fn()
        if v:
            return v
        time.sleep(0.1)
    raise AssertionError(msg)


async def body(r, p):
    r.start(search=False)
    r.app.request("PUT", "api/settings", {"consumiveis": True})
    area = r.app.request("POST", "api/rooms", {"kind": "consumiveis"})[2]["room"]
    sab = r.app.request("POST", "api/items", {"room": area["id"], "name": "Sabonete Aurora", "cat": "c-higiene", "dur": 30})[2]["item"]
    pill_el = r.app.request("POST", "api/items", {"room": area["id"], "name": "Pilhas Rex"})[2]["item"]
    cre = r.app.request("POST", "api/items", {"room": area["id"], "name": "Creme Mimi", "cat": "c-higiene"})[2]["item"]
    by_id = lambda: {i["id"]: i for i in r.data()["items"]}  # noqa: E731

    b = await r.browser(p)
    ctx, pg = await r.page(b, "pc", "light")
    await r.open(pg, "#/consumiveis", ".irow")
    # o coração da linha: um toque ama, com o Desfazer
    color = pg.locator(f'[data-act="linha-amei"][data-id="{sab["id"]}"]')
    r.eq(await color.get_attribute("aria-pressed"), "false", "de início, sem o Amei")
    await color.click()
    await pg.wait_for_selector('.toast:has-text("Amado")')
    wait(lambda: (by_id()[sab["id"]].get("gosto") or {}).get("v") == "amei", "o coração grava o Amei")
    await pg.wait_for_selector(f'[data-act="linha-amei"][data-id="{sab["id"]}"][aria-pressed="true"]')

    # a ficha: o Odiei pergunta o porquê
    await r.open(pg, f"#/i/{pill_el['id']}", ".item-taste")
    r.eq(txt(await pg.inner_text(".item-taste .inews-h")), "Vocês gostaram?", "o bloco na ficha")
    await pg.click('.item-taste [data-act="item-gosto"][data-v="odiei"]')
    await pg.wait_for_selector("#gp-por")
    r.eq(txt(await pg.locator("dialog[open] .dlg-h h2").last.inner_text()), "Por que vocês odeiam?", "a janela do porquê")
    await pg.fill("#gp-por", "Acabam rápido")
    await r.shot(pg, "porque-odeiam")
    await pg.click("[data-gp] ~ .dlg-f [data-ok]")
    await pg.wait_for_selector('.toast:has-text("Odiado")')
    g = wait(lambda: by_id()[pill_el["id"]].get("gosto"), "o Odiei gravado")
    r.eq((g["v"], g.get("por")), ("odiei", "Acabam rápido"), "o Odiei com o porquê")
    await pg.wait_for_selector('.item-taste [data-act="item-gosto"][data-v="odiei"][aria-pressed="true"]')
    r.check("Acabam rápido" in txt(await pg.inner_text('[data-slot="gosto-l"]')), "a ficha mostra o porquê")

    # os filtros Amados e Odiados dos Consumíveis
    await r.open(pg, "#/consumiveis", ".irow")
    await pg.click('.seg.consumable-expires [data-v="odiei"]')
    await pg.wait_for_selector('.seg.consumable-expires [data-v="odiei"][aria-pressed="true"]')
    r.eq([txt(t) for t in await pg.locator("#view .mscreen.cons .irow .nm").all_inner_texts()], ["Pilhas Rex"], "o filtro Odiados")
    await pg.click('.seg.consumable-expires [data-v=""]')

    # Mais › Amados e odiados: o Creme arquivado e amado aparece, com a etiqueta
    r.app.request("POST", f"api/items/{cre['id']}/gosto", {"gosto": "amei", "porque": "Cheiro suave"})
    r.app.request("POST", f"api/items/{cre['id']}/archive", {"on": True})
    await r.open(pg, "#/mais", ".menu-list")
    r.check("Gostos" in txt(await pg.inner_text(".menu-list")), "a linha no Mais (1.191.0: Gostos)")
    await r.open(pg, "#/amados", ".mscreen.amados")
    r.eq(txt(await pg.inner_text(".page-title")), "Gostos", "o título")
    r.eq([txt(t) for t in await pg.locator('[data-act="amados-ver"]').all_inner_texts()], ["Amados (2)", "Odiados (1)"], "as abas com as contagens")
    # A barra das Configurações
    r.eq(await pg.locator('.mscreen.amados .tabs-wrap > .more-tabs[role="tablist"] > [role="tab"]').count(), 2, "a barra de abas das Configurações")
    r.eq(await pg.locator(".mscreen.amados .seg").count(), 0, "não as escolhas em botões")
    r.eq(await pg.get_attribute("#taste-tab-panel", "aria-labelledby"), "taste-tab-amei", "o painel da aba")
    r.eq(sorted(txt(t) for t in await pg.locator(".mscreen.amados .irow .nm").all_inner_texts()), ["Creme Mimi", "Sabonete Aurora"], "os amados, também o arquivado")
    r.check("Cheiro suave" in txt(await pg.inner_text(".mscreen.amados")), "com o porquê")
    r.eq(await pg.locator(".mscreen.amados .file-tag").count(), 1, "o arquivado com a etiqueta")
    # Sem o estado do consumível (o Sabonete dura 30 dias)
    r.eq(await pg.locator(".mscreen.amados .iv, .mscreen.amados .iv-btn, .mscreen.amados .z").count(), 0, "sem a coluna do estado nem a do vencimento")
    dashboard = txt(await pg.inner_text("#taste-tab-panel"))
    r.check(not any(t in dashboard for t in ("acabou em", "até ", "1 mês", "30 dias")), f"nenhum texto de estado ({dashboard})")
    r.eq(await pg.locator(".mscreen.amados .zone[data-zk*='marca'], .mscreen.amados .zone[data-zk*='produto']").count(), 0, "nos Amados, sem marca nem produto, sem os cartões")

    # O Adicionar do alto nos Amados abre o Amar marca ou produto
    top = pg.locator(".top-actions .btn.new-button")
    r.eq((txt(await top.inner_text()), await top.get_attribute("data-act"), await top.get_attribute("aria-label"), await top.get_attribute("title")),
         ("Adicionar", "amar-nova", "Adicionar: marca ou produto amado", "Amar marca ou produto"), "nos Amados, o Adicionar do alto é o Amar")
    await top.click()
    await pg.wait_for_selector("#hated-name")
    r.eq(txt(await pg.locator("dialog[open] .dlg-h h2").last.inner_text()), "Amar marca ou produto", "a janela do Amar")
    r.eq(await pg.locator("dialog[open] .dlg-h h2 use[href='#i-heart']").count(), 1, "com o coração")
    # O Gosto antes do Tipo, de início Amei; o Odiei troca o título, a dica e o exemplo, e volta
    r.eq(await pg.evaluate("[...document.querySelectorAll('[data-od] .field[data-f]')].map(f => f.dataset.f)"), ["gosto", "tipo", "por"], "o Gosto antes do Tipo")
    r.eq(await pg.evaluate("[...document.querySelectorAll('[data-od-gosto]')].map(b => [b.textContent.trim(), b.getAttribute('aria-pressed')])"),
         [["Amei", "true"], ["Odiei", "false"]], "de início, Amei")
    await pg.click('[data-od-gosto="odiados"]')
    r.eq(txt(await pg.locator("dialog[open] .dlg-h h2").last.inner_text()), "Odiar marca ou produto", "o Odiei troca o título")
    r.eq(txt(await pg.inner_text("[data-od-help]")), "O EconomIA nunca sugere uma oferta com ela, e a IA também não.", "e a dica")
    r.eq(await pg.get_attribute("#od-por", "placeholder"), "Ex.: cheiro forte demais, acaba rápido", "e o exemplo do porquê")
    await pg.click('[data-od-gosto="amados"]')
    r.eq(txt(await pg.locator("dialog[open] .dlg-h h2").last.inner_text()), "Amar marca ou produto", "o Amei volta")
    await pg.click("[data-od] ~ .dlg-f [data-ok]")
    r.eq(txt(await pg.inner_text("[data-od] [data-err]")), "Escreva o nome da marca ou do produto.", "o nome é obrigatório")
    await pg.fill("#hated-name", "Aurora")
    await pg.fill("#od-por", "Rende muito")
    await r.shot(pg, "amar-janela")
    await pg.click("[data-od] ~ .dlg-f [data-ok]")
    await pg.wait_for_selector('.toast:has-text("Aurora: amado")')
    am = wait(lambda: r.data().get("amados"), "o amado gravado")
    r.eq([(o["tipo"], o["nome"], o.get("por"), bool(o.get("at"))) for o in am], [("marca", "Aurora", "Rende muito", True)], "gravado com o tipo, o porquê e o quando")
    await pg.wait_for_selector(".mscreen.amados .zone[data-zk='marcas-amadas'] .hated-li")
    r.eq(txt(await pg.inner_text(".zone[data-zk='marcas-amadas'] .zone-h")), "Marcas 1 amada", "o cartão Marcas, com a contagem")
    r.eq(txt(await pg.inner_text(".zone[data-zk='marcas-amadas'] .hated-li")), "Aurora Rende muito", "a linha sem o tipo")
    r.eq(await pg.locator(".zone[data-zk='produtos-amados']").count(), 0, "sem produto amado, sem o cartão Produtos")
    r.eq([txt(t) for t in await pg.locator('[data-act="amados-ver"]').all_inner_texts()], ["Amados (3)", "Odiados (1)"], "a aba Amados conta a marca")
    r.eq(await pg.locator(".od-nova").count(), 0, "sem o botão no fim da lista")

    # A lixeira na linha do consumível tira o Amei, com o Desfazer (o mesmo porquê)
    row_cre = pg.locator(f".taste-li:has([data-id='{cre['id']}'])")
    garbage = row_cre.locator("[data-act='gosto-tirar']")
    r.eq((await garbage.get_attribute("aria-label"), await garbage.get_attribute("title"), await garbage.get_attribute("tabindex")),
         ("Tirar Creme Mimi dos amados", "Tirar dos amados", "-1"), "a lixeira com o nome")
    await garbage.click()
    await pg.wait_for_selector('.toast:has-text("Creme Mimi saiu dos amados")')
    wait(lambda: not by_id()[cre["id"]].get("gosto"), "o Amei saiu do consumível")
    await pg.wait_for_function(f"() => !document.querySelector(\".taste-li [data-id='{cre['id']}']\")")
    r.eq([txt(t) for t in await pg.locator('[data-act="amados-ver"]').all_inner_texts()], ["Amados (2)", "Odiados (1)"], "a contagem muda")
    await pg.locator(".toast", has_text="saiu dos amados").locator("button", has_text="Desfazer").click()
    g = wait(lambda: by_id()[cre["id"]].get("gosto"), "o Desfazer volta o Amei")
    r.eq((g["v"], g.get("por")), ("amei", "Cheiro suave"), "com o mesmo porquê")
    await pg.wait_for_selector(f".taste-li [data-id='{cre['id']}']")
    # tocar na linha ainda abre a ficha
    await pg.click(f".taste-li:has([data-id='{sab['id']}']) .irow")
    await pg.wait_for_selector(".item-taste")
    r.check(pg.url.endswith(f"#/i/{sab['id']}"), "o toque no nome abre a ficha")
    await pg.go_back()
    await pg.wait_for_function("() => !document.querySelector('dialog[open]') && !!document.querySelector('.mscreen.amados')")

    # os Odiados: o consumível e os cartões Marcas e Produtos
    await pg.focus("#taste-tab-amei")
    await pg.keyboard.press("ArrowRight")
    await pg.wait_for_selector('[data-act="amados-ver"][data-v="odiei"][aria-selected="true"]')
    r.eq(await pg.evaluate("document.activeElement.id"), "taste-tab-odiei", "a seta para o lado troca a aba, e o foco vai junto")
    r.eq([txt(t) for t in await pg.locator(".mscreen.amados .irow .nm").all_inner_texts()], ["Pilhas Rex"], "o consumível odiado")
    r.eq(await pg.get_attribute(f"[data-act='gosto-tirar'][data-id='{pill_el['id']}']", "aria-label"), "Tirar Pilhas Rex dos odiados", "a lixeira dos odiados")
    # Sem marcas nem produtos odiados, os cartões Marcas e Produtos não aparecem vazios
    r.eq(await pg.locator(".mscreen.amados .zone[data-zk=marcas], .mscreen.amados .zone[data-zk=produtos]").count(), 0, "sem cartões Marcas/Produtos vazios")
    r.eq(await pg.locator(".od-nova, .zone .btn.new-button").count(), 0, "vazio, sem o botão (o Adicionar do alto já odeia)")
    top = pg.locator(".top-actions .btn.new-button")
    r.eq((txt(await top.inner_text()), await top.get_attribute("data-act"), await top.get_attribute("aria-label")),
         ("Adicionar", "odiar-nova", "Adicionar: marca ou produto odiado"), "nos Odiados, o Adicionar do alto é o Odiar")
    await top.click()
    await pg.wait_for_selector("#hated-name")
    r.eq(txt(await pg.locator("dialog[open] .dlg-h h2").last.inner_text()), "Odiar marca ou produto", "a janela do Odiar")
    await pg.click("[data-od] ~ .dlg-f [data-ok]")
    r.eq(txt(await pg.inner_text("[data-od] [data-err]")), "Escreva o nome da marca ou do produto.", "o nome é obrigatório")
    r.eq(await pg.get_attribute("#hated-name", "aria-invalid"), "true", "a borda vermelha")
    await pg.click('[data-od-tipo="produto"]')
    r.eq(await pg.get_attribute("#hated-name", "placeholder"), "Ex.: Sabão Rex 1 kg", "o exemplo muda com o tipo")
    await pg.fill("#hated-name", "Areia Mimi Fina")
    await pg.fill("#od-por", "Faz muito pó")
    await r.shot(pg, "odiar-janela")
    await pg.click("[data-od] ~ .dlg-f [data-ok]")
    await pg.wait_for_selector('.toast:has-text("Areia Mimi Fina: odiado")')
    od = wait(lambda: r.data().get("odiados"), "o odiado gravado")
    r.eq([(o["tipo"], o["nome"], o.get("por")) for o in od], [("produto", "Areia Mimi Fina", "Faz muito pó")], "gravado com o tipo e o porquê")
    await pg.wait_for_selector(".zone[data-zk='produtos'] .hated-li")
    r.eq(txt(await pg.inner_text(".zone[data-zk='produtos'] .hated-li")), "Areia Mimi Fina Faz muito pó", "a linha do odiado, sem o tipo")
    r.eq(txt(await pg.inner_text(".zone[data-zk='produtos'] .zs")), "1 odiado", "a contagem dos Produtos")
    r.eq(await pg.locator(".mscreen.amados .zone[data-zk=marcas]").count(), 0, "Marcas vazio não aparece")
    r.eq(await pg.locator(".od-nova").count(), 0, "com algum, também sem o botão")
    # tirar, com o Desfazer
    await pg.click('[data-act="odiado-tirar"]')
    await pg.wait_for_selector('.toast:has-text("Areia Mimi Fina saiu dos odiados")')
    wait(lambda: not r.data().get("odiados"), "tirado")
    await pg.locator(".toast", has_text="saiu dos odiados").locator("button", has_text="Desfazer").click()
    back = wait(lambda: r.data().get("odiados"), "o Desfazer volta")
    r.eq((back[0]["id"], back[0].get("por")), (od[0]["id"], "Faz muito pó"), "com o mesmo id e o porquê")
    await pg.wait_for_selector(".zone[data-zk='produtos'] .hated-li")
    await r.shot(pg, "amados-odiados-pc", full_page=True)
    await ctx.close()

    # O produto amado lá aparece nos Amados, no cartão Produtos, «pelo EconomIA», com o tirar e o Desfazer
    milk = "Leite Integral Vaca Feliz 1 L"
    r.app.request("POST", "api/amados", {"tipo": "produto", "nome": milk, "by": "EconomIA"})
    ctx, pg = await r.page(b, "cel", "dark")
    await r.open(pg, "#/amados", ".mscreen.amados")
    r.eq([txt(t) for t in await pg.locator('[data-act="amados-ver"]').all_inner_texts()], ["Amados (4)", "Odiados (2)"], "o amado do EconomIA conta")
    await pg.wait_for_selector('.hated-li [data-in-list="amados"]')
    r.eq([txt(await pg.inner_text(f".zone[data-zk='{k}'] .zone-h")) for k in ("marcas-amadas", "produtos-amados")], ["Marcas 1 amada", "Produtos 1 amado"], "os dois cartões nos Amados")
    r.eq(txt(await pg.inner_text(".zone[data-zk='produtos-amados'] .hated-li")), f"{milk} pelo EconomIA", "a linha do amado, pelo EconomIA")
    r.check(await pg.evaluate(OVERFLOW), "no celular, sem rolagem para o lado")
    # no celular, a lixeira não empurra o nome para fora
    speakers = await pg.evaluate("""[...document.querySelectorAll('.taste-li')].map(li => { const a = li.querySelector('.irow').getBoundingClientRect(), b = li.querySelector('.hated-remove').getBoundingClientRect(),
        n = li.querySelector('.nm').getBoundingClientRect(), l = li.getBoundingClientRect(); return [n.right <= b.left + 1, a.right <= b.left + 1, b.right <= l.right + 1, n.width > 80]; })""")
    r.check(len(speakers) == 2 and all(all(c) for c in speakers), f"a lixeira ao lado do nome, dentro da linha ({speakers})")
    # o + da barra abre a janela da aba
    r.eq((await pg.get_attribute(".tabbar .tab-add", "aria-label"), await pg.get_attribute(".tabbar .tab-add", "title")),
         ("Adicionar: marca ou produto amado", "Amar marca ou produto"), "o + da barra nos Amados")
    await pg.click(".tabbar .tab-add")
    await pg.wait_for_selector("#hated-name")
    r.eq(txt(await pg.locator("dialog[open] .dlg-h h2").last.inner_text()), "Amar marca ou produto", "no celular, o + dos Amados abre o Amar")
    await pg.click("dialog[open] [data-x]")
    await pg.wait_for_selector("#hated-name", state="detached")
    await pg.click("#taste-tab-odiei")
    await pg.wait_for_selector('[data-act="amados-ver"][data-v="odiei"][aria-selected="true"]')
    await pg.click(".tabbar .tab-add")
    await pg.wait_for_selector("#hated-name")
    r.eq(txt(await pg.locator("dialog[open] .dlg-h h2").last.inner_text()), "Odiar marca ou produto", "no celular, o + dos Odiados abre o Odiar")
    await pg.click("dialog[open] [data-x]")
    await pg.wait_for_selector("#hated-name", state="detached")
    await r.shot(pg, "odiados-cel", full_page=True)
    await pg.click("#taste-tab-amei")
    await pg.wait_for_selector('.hated-li [data-in-list="amados"]')
    await r.shot(pg, "amados-odiados-cel", full_page=True)
    await pg.click('.zone[data-zk="produtos-amados"] [data-act="odiado-tirar"]')
    await pg.wait_for_selector(f'.toast:has-text("{milk} saiu dos amados")')
    wait(lambda: all(o["nome"] != milk for o in r.data().get("amados") or []), "tirado dos amados")
    await pg.locator(".toast", has_text="saiu dos amados").locator("button", has_text="Desfazer").click()
    back = wait(lambda: [o for o in r.data().get("amados") or [] if o["nome"] == milk], "o Desfazer volta")
    r.eq((back[0]["nome"], back[0]["by"]), (milk, "EconomIA"), "volta igual, pelo EconomIA")
    await pg.wait_for_selector('.zone[data-zk="produtos-amados"] .hated-li')
    await ctx.close()


main("e2e_love_it", body)
