# EconomIA 1.15.0: as listas prontas (Compra semanal, Compra mensal…), ligadas em Mais › Configurações › Opções › Listas (desligadas de começo). Uma
# barra no alto da Minha lista: cada lista (com quantos itens) e + Nova. A tela toda (os itens, o cupom de economia) segue a lista aberta, que fica
# guardada no aparelho; em cada item, o nome de cada lista põe ou tira o item dela; o item novo entra na lista aberta; numa lista, "tirar desta
# lista" não apaga o item. Renomear e Apagar lista. No Roteiro, quais listas entram. Sem "Todas": Nenhuma mostra só os itens que não estão em lista
# nenhuma; Mover itens passa os itens escolhidos de uma lista para outra (ou para Nenhuma); no Roteiro, cada lista e Nenhuma, ao menos uma. Lojas,
# itens e preços inventados. A lista pronta é fixa: Comprei hoje marca o item (Comprados (n), no fim e recolhido, com Desmarcar) e o cupom e o
# Roteiro olham só para o que falta; Começar de novo desmarca tudo, sem tirar item nenhum. Cada lista pode ter um ícone (Editar). Todo item fica numa
# lista: Nenhuma só aparece enquanto tem item (para passar para uma lista com Mover itens), não é destino do Mover, e sem lista aberta nada entra
# (Crie uma lista / Abra uma lista); tirar da única lista leva ao histórico; os itens não têm mais os botões das listas.
import asyncio

from playwright.async_api import async_playwright

from base_e2e import CEP, App, open_more, add, category, check, waits, close_dialog, new_entry, page, summary, shot

OFFERS = {"versao": 2, "gerado_em": "2026-11-01T10:00:00-03:00",
           "categorias": [category("mercados", [("merc-mercado-sol", "Mercado Sol", 1.0), ("merc-atacado-norte", "Atacado Norte", 2.0)])],
           "lista": [{"produto": "Café torrado em grãos", "precos": {"merc-mercado-sol": 81.9, "merc-atacado-norte": 95.8}},
                     {"produto": "Arroz 5 kg", "precos": {"merc-mercado-sol": 24.9, "merc-atacado-norte": 22.9}},
                     {"produto": "Pão de forma", "precos": {"merc-mercado-sol": 9.9, "merc-atacado-norte": 8.5}}]}


def cleaned(s):
    return " ".join(s.replace("\xa0", " ").split())


def without_id(app):
    return app.saved_config()["listas"][0]["id"]


async def names(pg):
    return [cleaned(x) for x in await pg.locator("#wish li.item .i-prod").all_inner_texts()]


async def bar(pg):
    # o emoji da lista (no lugar do ícone), o nome e a contagem; a padrão, o padrao confere à parte
    return [cleaned(x) for x in await pg.evaluate("""() => [...document.querySelectorAll('#lists-bar .pick')].map((b) => {
      const c = b.cloneNode(true); c.querySelectorAll('.pick-emoji').forEach((t) => t.append(' ')); return c.innerText; })""")]


async def default_value(pg):
    return [cleaned(x) for x in await pg.evaluate("() => [...document.querySelectorAll('#lists-bar .pick')].filter((b) => b.title === 'Lista padrão').map((b) => b.querySelector('span:not(.pick-emoji)').innerText)")]


async def opens(pg, name):
    await pg.locator("#lists-bar .pick", has_text=name).click()
    await pg.wait_for_timeout(300)


def src(app, lid):
    return [i["produto"] for i in app.saved_config()["lista"] if lid in (i.get("listas") or [])]


async def new_one(pg, name):
    await pg.click('#lists-bar [data-lnova]')
    await pg.fill("#list-name", name)
    await pg.click('#list-form button.btn[type="submit"]')
    await pg.wait_for_timeout(400)


async def main():
    cfg = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"],
           "lista": [{"produto": "Café torrado em grãos"}, {"produto": "Arroz 5 kg"}, {"produto": "Pão de forma"}]}
    with App(cfg, fetch=False, before=lambda S: S.write_json(S.OFFERS, OFFERS)) as app:
        async with async_playwright() as p:
            b, pg = await page(p, open_items=True)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1200)
            await pg.click('.tabbar [data-view="lista"]')
            await pg.wait_for_timeout(300)
            check(await pg.locator("#listasWrap").is_hidden() and await pg.locator("#wish .i-listas").count() == 0, "desligadas de começo: nada de listas")
            # ligar em Mais › Configurações › Opções
            await open_more(pg, "opcoes")
            await pg.wait_for_timeout(300)
            check(not await pg.is_checked("#option-lists"), "a opção começa desligada")
            await pg.locator('label[for="option-lists"]').click()
            await pg.wait_for_timeout(400)
            check(app.saved_config().get("opcoes", {}).get("listas") is True, "ligada e guardada")
            await pg.click('.tabbar [data-view="lista"]')
            await pg.wait_for_timeout(300)
            # Ligar cria a lista Compras, que é a padrão
            check(await bar(pg) == ["Nenhuma 3", "Compras 0", "Nova lista"] and await default_value(pg) == ["Compras"],
                  f"a barra: Nenhuma (os de antes, sem Todas), a Compras padrão e Nova lista ({await bar(pg)}, {await default_value(pg)})")
            # Os botões numa grade, do mesmo tamanho, 50 px; o Nova lista é um deles, com o +. De contorno, com a borda e a cor de uma lista não
            # marcada. O que sobra sozinho na última linha ocupa a linha toda
            gr = await pg.evaluate("""() => { const bs = [...document.querySelectorAll('#lists-bar .pick')].map((b) => b.getBoundingClientRect()), n = document.querySelector('#lists-bar .list-new');
                // 1.136.0: a cor de uma lista não marcada é a secundária (a skill padroes-tela, Botão de escolha), e a borda de 1.5 px sai 1 px numa tela de densidade 1
                const cn = getComputedStyle(n), co = getComputedStyle([...document.querySelectorAll('#lists-bar .pick:not(.list-new)')].find((b) => b.getAttribute('aria-pressed') !== 'true'));
                const u = bs[bs.length - 1], so = bs.filter((r) => Math.abs(r.top - u.top) < 2).length === 1, linha = Math.max(...bs.map((r) => r.right)) - Math.min(...bs.map((r) => r.left));
                return [new Set((so ? bs.slice(0, -1) : bs).map((r) => Math.round(r.width))).size, bs.every((r) => Math.round(r.height) === 50), !!n.querySelector('svg'), cn.backgroundColor, cn.borderTopStyle === 'solid' && ['1px', '1.5px'].includes(cn.borderTopWidth) && cn.borderTopColor === co.borderTopColor, cn.color === co.color || cn.color, !so || Math.abs(u.width - linha) < 1]; }""")
            check(gr[:4] == [1, True, True, "rgba(0, 0, 0, 0)"] and gr[4] and gr[5] is True and gr[6], f"a grade: do mesmo tamanho (o que sobra sozinho, na linha toda), 50 px, o Nova lista com o + e de contorno ({gr})")
            # O cartão Listas, que fecha pelo título; no celular, antes do cupom
            order = await pg.evaluate("() => [...document.querySelector('#v-lista .hero').children].filter(e => !e.hidden).map(e => e.id || e.className)")
            check(order[:2] == ["listasWrap", "receipt-wrap"] and await pg.inner_text("#h-listas") == "Listas"
                  and "panel" in await pg.get_attribute("#listasWrap", "class"), f"o cartão Listas antes do cupom ({order})")
            check(await pg.locator("#lists-extra [data-lmover]").count() == 1, "em Nenhuma, o Mover itens passa para a Compras")
            # O Adicionar é a janela Novo item (o + de baixo); Em Nenhuma, ela abre na lista padrão
            check(await pg.locator("#addArea").is_hidden() and await pg.locator(".panel #addArea, .panel #new-item").count() == 0, "o cartão Itens da lista sem o Adicionar")
            await pg.click("#tabAdd")
            await pg.wait_for_timeout(300)
            check(await pg.locator("#window").is_visible() and await pg.input_value("#new-list") == "compras", "em Nenhuma, o Novo item abre na lista padrão")
            await close_dialog(pg)
            await shot(pg, "listas-sem-lista")
            # a Compras vira a Compra semanal pelo Editar; aberta, vazia
            await opens(pg, "Compras")
            await pg.click('#lists-extra [data-lren]')
            await pg.fill("#list-name", "Compra semanal")
            await pg.click('#list-form button.btn[type="submit"]')
            await pg.wait_for_timeout(400)
            check(await bar(pg) == ["Nenhuma 3", "Compra semanal 0", "Nova lista"] and await default_value(pg) == ["Compra semanal"], f"renomeada e aberta, ainda a padrão ({await bar(pg)})")
            check(await pg.get_attribute('#lists-bar [data-la]:not([data-la=""])', "aria-pressed") == "true", "a lista nova fica aberta")
            check((await pg.inner_text("#wish")).strip() == "Nada em Compra semanal. Adicione o que falta comprar.", f"vazia, sem o «aqui» ({await pg.inner_text('#wish')})")
            await new_entry(pg)
            check(await pg.input_value("#new-list") == without_id(app) and await pg.locator("#add-list").is_hidden(), "a janela abre na lista aberta (uma só: sem o campo Lista)")
            check(await pg.locator("#clear").is_hidden(), "numa lista pronta, sem Limpar lista")
            # o item novo entra na lista aberta; um que está em Nenhuma também entra (e sai de Nenhuma)
            await add(pg, "Leite integral")
            await pg.wait_for_timeout(300)
            check("Adicionado a Compra semanal" in await pg.text_content("#toast"), "o aviso diz a lista")
            await add(pg, "Pão de forma")
            await pg.wait_for_timeout(400)
            check(sorted(await names(pg)) == ["Leite integral", "Pão de forma"], f"a semanal com o novo e o de Nenhuma ({await names(pg)})")
            without = app.saved_config()["listas"][0]
            check(without["nome"] == "Compra semanal" and src(app, without["id"]) == ["Pão de forma", "Leite integral"], "guardado em cada item")
            check(await bar(pg) == ["Nenhuma 2", "Compra semanal 2", "Nova lista"], f"o pão saiu de Nenhuma ({await bar(pg)})")
            # o cupom de economia segue a lista aberta: só o pão (8,50 contra 9,90)
            echo = cleaned(await pg.inner_text("#hero-value"))
            check(echo == "R$ 1,40", f"o cupom só com a semanal ({echo})")
            await shot(pg, "listas-semanal")
            # Nenhuma: só os que não estão em lista nenhuma; nada entra nela, e o Mover passa para uma lista
            await opens(pg, "Nenhuma")
            check(await names(pg) == ["Café torrado em grãos", "Arroz 5 kg"] and cleaned(await pg.inner_text("#hero-value")) != "R$ 1,40", f"Nenhuma: os 2 sem lista ({await names(pg)})")
            await new_entry(pg)  # Em Nenhuma, nada entra: a janela abre na primeira lista
            check(await pg.input_value("#new-list") == without_id(app), "em Nenhuma, o Novo item abre numa lista")
            await close_dialog(pg)
            check(await pg.locator("#wish .i-listas, #wish .lst-b").count() == 0, "os itens sem os botões das listas")
            await pg.click("#lists-extra [data-lmover]")
            await pg.wait_for_timeout(200)
            await pg.locator("#window-body .move-list-items label", has_text="Café torrado").click()
            await pg.locator("#window-body .move-list-targets button", has_text="Compra semanal").click()
            await pg.click("#window-body [data-lmok]")
            await pg.wait_for_timeout(400)
            check(await bar(pg) == ["Nenhuma 1", "Compra semanal 3", "Nova lista"] and await names(pg) == ["Arroz 5 kg"], f"o café foi para a semanal ({await bar(pg)})")
            # numa lista, "tirar desta lista": sem outra lista, o item sai da lista e fica no histórico (nada vai para Nenhuma)
            await opens(pg, "Compra semanal")
            milk = pg.locator("#wish li.item", has_text="Leite integral")
            check((await milk.locator('[data-rm]').inner_text()).strip() == "Tirar desta lista", "o remover vira tirar desta lista")
            await milk.locator('[data-rm]').click()
            await pg.wait_for_timeout(300)
            c = app.saved_config()
            check("Leite integral" not in await names(pg) and await bar(pg) == ["Nenhuma 1", "Compra semanal 2", "Nova lista"]
                  and not any(i["produto"] == "Leite integral" for i in c["lista"]) and any(h["produto"] == "Leite integral" for h in c["historico"]),
                  f"saiu da lista e ficou no histórico ({await bar(pg)})")
            await add(pg, "Leite integral")
            await pg.wait_for_timeout(300)
            check(await bar(pg) == ["Nenhuma 1", "Compra semanal 3", "Nova lista"], "de volta do histórico, na semanal")
            # a lista aberta fica guardada no aparelho
            await pg.reload()
            await pg.wait_for_timeout(1200)
            await pg.click('.tabbar [data-view="lista"]')
            await pg.wait_for_timeout(300)
            check(sorted(await names(pg)) == ["Café torrado em grãos", "Leite integral", "Pão de forma"], "depois de abrir de novo, continua na semanal")
            # o Roteiro escolhe a lista (uma só, como Paradas e O que comprar; Sem Todas): cada uma e Nenhuma
            await pg.click('.tabbar [data-view="roteiro"]')
            await pg.wait_for_timeout(300)
            rl = [cleaned(x) for x in await pg.locator("#route-lists button").all_inner_texts()]
            check(rl == ["Compra semanal", "Nenhuma"], f"no Roteiro: as listas e Nenhuma, sem Todas ({rl})")
            check(await pg.locator('#route-lists [aria-pressed="true"]').all_inner_texts() == ["Compra semanal"], "de começo, a lista aberta na Minha lista")
            hs = await pg.evaluate("[...document.querySelectorAll('#route-lists button, #route-scope button')].map(b => b.offsetHeight)")
            check(len(set(hs)) == 1, f"do tamanho das outras escolhas ({hs})")
            await pg.click('#route-stops [data-v="1"]')
            await pg.wait_for_timeout(300)
            so = cleaned(await pg.locator("#route-result .route-total .via").inner_text())
            check(so == "R$ 91,80", f"só a semanal: o café e o pão no Mercado Sol ({so})")
            await pg.click('#route-lists [data-rl="_nenhuma"]')
            await pg.wait_for_timeout(400)
            check(app.saved_config()["roteiro"]["listas"] == ["_nenhuma"], "Nenhuma: os itens sem lista, guardado no roteiro")
            check(await pg.locator('#route-lists [aria-pressed="true"]').all_inner_texts() == ["Nenhuma"], "uma escolha só")
            none_found = cleaned(await pg.locator("#route-result .route-total .via").inner_text())
            check(none_found != so, f"Nenhuma: outro total ({none_found})")
            await pg.click(f'#route-lists [data-rl="{without["id"]}"]')
            await pg.wait_for_timeout(300)
            check(app.saved_config()["roteiro"]["listas"] == [without["id"]], "de volta à semanal")
            await shot(pg, "listas-roteiro")
            # Mover itens: da semanal para a mensal, só os marcados
            await pg.click('.tabbar [data-view="lista"]')
            await pg.wait_for_timeout(300)
            await new_one(pg, "Compra mensal")
            men = app.saved_config()["listas"][1]
            await opens(pg, "Compra semanal")
            await pg.click("#lists-extra [data-lmover]")
            await pg.wait_for_timeout(300)
            targets = [cleaned(x) for x in await pg.locator("#window-body .move-list-targets button").all_inner_texts()]
            check(targets == ["Compra mensal"], f"Mover para: as outras listas, sem Nenhuma ({targets})")
            check(await pg.locator("#window-body [data-lmok]").is_disabled(), "sem item marcado, o Mover espera")
            await pg.locator("#window-body .move-list-items label", has_text="Pão de forma").click()
            await pg.locator("#window-body .move-list-targets button", has_text="Compra mensal").click()
            await pg.wait_for_timeout(200)
            check(await pg.inner_text("#window-body [data-lmok]") == "Mover 1 item", "o botão diz quantos")
            # O Mover itens numa janela da família: o título com o ícone, o Mover para e os Itens que fecham pelo título, e só o Mover verde na
            # largura (sem o Cancelar)
            med = await pg.evaluate("""() => [document.getElementById('window-heading-txt').textContent, document.querySelectorAll('#window-ic svg').length,
                [...document.querySelectorAll('#window-body .window-field.foldable > .window-heading')].map((t) => [...t.childNodes].find((x) => x.nodeType === 3).data.trim()),
                [...document.querySelectorAll('#window-body .move-list-end > *')].map(e => { const r = e.getBoundingClientRect(); return [e.textContent.trim(), Math.round(r.height)]; }),
                document.querySelectorAll('#window-body [data-lx]').length]""")
            check(med == ["Mover itens", 1, ["Mover para", "Itens"], [["Mover 1 item", 50]], 0], f"a janela Mover itens, com os campos e só o Mover ({med})")
            await shot(pg, "listas-mover")
            await pg.click("#window-body [data-lmok]")
            await pg.wait_for_timeout(400)
            check(src(app, without["id"]) == ["Café torrado em grãos", "Leite integral"] and src(app, men["id"]) == ["Pão de forma"], "o pão foi para a mensal e saiu da semanal")
            check(await bar(pg) == ["Nenhuma 1", "Compra semanal 2", "Compra mensal 1", "Nova lista"] and sorted(await names(pg)) == ["Café torrado em grãos", "Leite integral"],
                  f"a barra conta ({await bar(pg)})")
            # Em 320 px, o Definir como padrão quebrava em três linhas e a fileira dele ficava mais alta: no máximo duas, com a letra de sempre em
            # todos
            await opens(pg, "Compra mensal")
            for wid in (320, 360, 390):
                await pg.set_viewport_size({"width": wid, "height": 844})
                await waits(pg, f"() => innerWidth === {wid}")
                ac = await pg.evaluate("""() => { semCorte.conferir(document); return [...document.querySelectorAll('#lists-extra .lists-actions > *')].map((b) => {
                    const r = document.createRange(), ys = new Set(), q = b.getBoundingClientRect(); r.selectNodeContents(b.lastChild);
                    [...r.getClientRects()].forEach((x) => ys.add(Math.round(x.top)));
                    return [b.textContent.trim(), ys.size, Math.round(q.height), getComputedStyle(b).fontSize, b.querySelectorAll('svg').length, b.scrollWidth <= b.clientWidth]; }); }""")
                check([x[0] for x in ac] == ["Mandar a lista", "Mover itens", "Definir como padrão", "Editar", "Apagar lista"]
                      and max(x[1] for x in ac) <= 2 and all(x[2:] == [50, "15px", 1, True] for x in ac), f"{wid} px: as ações da lista em até duas linhas, do mesmo tamanho ({ac})")
                if wid == 320:
                    await shot(pg, "listas-acoes-320")
            # de Nenhuma, Marcar todos para a semanal: vazia, Nenhuma some e a semanal fica aberta
            await opens(pg, "Nenhuma")
            # O Voltar do celular no Mover itens faz o Cancelar, sem sair do app; o Mover pelo botão tira a entrada do histórico
            before = await pg.evaluate("history.length")
            await pg.click("#lists-extra [data-lmover]")
            await waits(pg, "() => !!document.querySelector('#window-body .list-move') && !!(history.state && history.state.janela)")
            await pg.go_back()
            await waits(pg, "() => document.getElementById('window').hidden")
            check(await pg.locator("#lists-bar").is_visible() and not await pg.evaluate("!!(history.state && history.state.janela)"),
                  "o Voltar fecha o Mover itens e fica no app")
            await pg.click("#lists-extra [data-lmover]")
            await pg.click("#window-body [data-lmtodos]")
            await pg.locator("#window-body .move-list-targets button", has_text="Compra semanal").click()
            await pg.wait_for_timeout(200)
            check(await pg.inner_text("#window-body [data-lmok]") == "Mover 1 item", "Marcar todos")
            await pg.click("#window-body [data-lmok]")
            await pg.wait_for_timeout(400)
            check(not await pg.evaluate("!!(history.state && history.state.janela)") and await pg.evaluate("history.length") >= before and await pg.locator("#window").is_hidden(),
                  "o Mover pelo botão fecha a janela e tira a entrada")
            check(sorted(src(app, without["id"])) == ["Arroz 5 kg", "Café torrado em grãos", "Leite integral"] and await bar(pg) == ["Compra semanal 3", "Compra mensal 1", "Nova lista"],
                  f"Nenhuma ficou vazia e some ({await bar(pg)})")
            check(await pg.get_attribute('#lists-bar [aria-pressed="true"]', "data-la") == without["id"], "abre a primeira lista")
            await pg.click('.tabbar [data-view="roteiro"]')
            await pg.wait_for_timeout(300)
            rl = [cleaned(x) for x in await pg.locator("#route-lists button").all_inner_texts()]
            check(rl == ["Compra semanal", "Compra mensal"], f"no Roteiro, sem Nenhuma vazia ({rl})")
            await pg.click('.tabbar [data-view="lista"]')
            await pg.wait_for_timeout(300)
            # Comprar na lista fixa: o item vai para Comprados (no fim, recolhido) e a análise olha só para o resto
            await opens(pg, "Compra semanal")
            check(await pg.locator("#lists-extra [data-lrecomecar]").count() == 0 and await pg.locator("#wish-bought details").count() == 0,
                  "nada comprado: sem Comprados nem Começar de novo")
            check(cleaned(await pg.inner_text("#hero-value")) == "R$ 15,90", f"o cupom com o arroz e o café ({await pg.inner_text('#hero-value')})")
            await pg.locator("#wish li.item", has_text="Café torrado").locator("[data-comprei]").click()
            await pg.wait_for_timeout(400)
            nocase = next(x for x in app.saved_config()["listas"] if x["id"] == without["id"])
            check(len(nocase.get("comprados") or []) == 1 and sorted(await names(pg)) == ["Arroz 5 kg", "Leite integral"], f"o café saiu do que falta ({await names(pg)})")
            check(await pg.inner_text("#wish-bought summary") == "Comprados (1)" and not await pg.locator("#wish-bought details").evaluate("d => d.open"),
                  "no fim, recolhido: Comprados (1)")
            check(any(i["produto"] == "Café torrado em grãos" and i.get("compras") for i in app.saved_config()["lista"]), "a data da compra fica no histórico")
            check(sorted(src(app, without["id"])) == ["Arroz 5 kg", "Café torrado em grãos", "Leite integral"], "nenhum item sai da lista")
            check(cleaned(await pg.inner_text("#hero-value")) == "R$ 2,00", f"o cupom sem o que já foi comprado ({await pg.inner_text('#hero-value')})")
            await pg.click('.tabbar [data-view="roteiro"]')
            await pg.wait_for_timeout(300)
            rt = await pg.inner_text("#route-result")
            check("Arroz 5 kg" in rt and "Café torrado" not in rt, "o Roteiro sem o que já foi comprado")
            await pg.click('.tabbar [data-view="lista"]')
            await pg.wait_for_timeout(300)
            # Desmarcar volta para o que falta
            await pg.click("#wish-bought summary")
            await pg.locator("#wish-bought [data-descomprar]").click()
            await pg.wait_for_timeout(400)
            check(len(await names(pg)) == 3 and await pg.locator("#wish-bought details").count() == 0, "Desmarcar: de volta ao que falta")
            # tudo comprado; Começar de novo desmarca tudo
            for name in ("Café torrado", "Arroz 5 kg", "Leite integral"):
                await pg.locator("#wish li.item", has_text=name).locator("[data-comprei]").click()
                await pg.wait_for_timeout(300)
            check("Tudo comprado" in await pg.inner_text("#wish") and await pg.inner_text("#wish-bought summary") == "Comprados (3)", "tudo comprado")
            check(await pg.inner_text("#heroSub") == "Farmácias, mercados e pet shops perto de casa", f"1.153.0: nada a comprar, o cupom não manda buscar ({await pg.inner_text('#heroSub')})")
            check(await bar(pg) == ["Compra semanal 3", "Compra mensal 1", "Nova lista"], f"a lista continua com os 3 ({await bar(pg)})")
            await shot(pg, "listas-comprados")
            await pg.click("#lists-extra [data-lrecomecar]")
            await pg.wait_for_timeout(400)
            nocase = next(x for x in app.saved_config()["listas"] if x["id"] == without["id"])
            check(not nocase.get("comprados") and len(await names(pg)) == 3 and await pg.locator("#lists-extra [data-lrecomecar]").count() == 0,
                  "Começar de novo: tudo para comprar de novo")
            # Editar (o nome e o ícone) e apagar
            await opens(pg, "Compra semanal")
            check(await pg.inner_text('#lists-extra [data-lren]') == "Editar", "Editar")
            # só o ícone também é uma mudança: fechar pergunta; tocado de novo, volta ao que era e não pergunta
            for opener in ("#lists-extra [data-lren]", "#lists-bar [data-lnova]"):
                await pg.click(opener)
                await pg.click('#list-form [data-lic="🥦"]')
                await pg.click("#window-x")
                check(await pg.locator("#leave-window").is_visible(), f"só o ícone mudou: fechar pergunta «Salvar as mudanças?» ({opener})")
                await pg.click("#leave-discard-button")
                await pg.wait_for_timeout(300)
                await pg.click(opener)
                await pg.click('#list-form [data-lic="🥦"]')
                await pg.click('#list-form [data-lic="🥦"]')
                await pg.click("#window-x")
                await pg.wait_for_timeout(300)
                check(await pg.locator("#leave-window").is_hidden() and await pg.locator("#window").is_hidden(), f"o ícone de antes: fecha sem perguntar ({opener})")
            await pg.click('#lists-extra [data-lren]')
            await pg.fill("#list-name", "Semanal")
            ics = await pg.evaluate("[...document.querySelectorAll('#list-form .list-icons .pick')].map(e => { const r = e.getBoundingClientRect(); return [Math.round(r.top), Math.round(r.width), Math.round(r.height)]; })")
            check(len(ics) == 12 and len({t for t, _, _ in ics}) == 2 and len({(w, h) for _, w, h in ics}) == 1 and ics[0][2] == 50,
                  f"12 ícones, seis por linha, do mesmo tamanho ({ics})")
            await pg.click('#list-form [data-lic="🥦"]')
            await pg.click('#list-form [data-lic="🛒"]')
            check(await pg.input_value("#list-name") == "Semanal" and await pg.locator('#list-form [data-lic][aria-pressed="true"]').all_inner_texts() == ["🛒"],
                  "um ícone só, e o nome digitado fica")
            await pg.click('#list-form [data-lic="🛒"]')
            check(await pg.locator('#list-form [data-lic][aria-pressed="true"]').count() == 0, "tocar de novo tira o ícone")
            await pg.click('#list-form [data-lic="🛒"]')
            med = await pg.evaluate("[...document.querySelectorAll('#list-form .row-form > *')].map(e => { const r = e.getBoundingClientRect(); return [e.textContent.trim(), Math.round(r.height)]; })")
            check(med == [["Salvar", 50]] and await pg.inner_text("#window-heading-txt") == "Editar lista", f"a janela Editar lista, só o Salvar na largura, sem o Cancelar ({med})")
            await shot(pg, "listas-editar")
            await pg.click('#list-form button.btn[type="submit"]')
            await pg.wait_for_timeout(300)
            check(await bar(pg) == ["🛒 Semanal 3", "Compra mensal 1", "Nova lista"], f"com o nome e o ícone novos ({await bar(pg)})")
            check(app.saved_config()["listas"][0].get("icone") == "🛒", "o ícone fica guardado na lista")
            # O emoji no lugar do ícone e a etiqueta Padrão fora do botão, que quebrava o nome em três linhas; as ações da lista são botões com o
            # ícone (eram palavras sublinhadas de 20 px), o Apagar lista por último, em vermelho; o Limpar lista, no fim dos itens, também
            m = await pg.evaluate("""() => { const R = (e) => e.getBoundingClientRect(), bs = [...document.querySelectorAll('#lists-bar .pick')], em = bs.find((b) => b.querySelector('.pick-emoji'));
              const ac = [...document.querySelectorAll('#lists-extra .lists-actions > *')], verm = (b) => getComputedStyle(b).color === getComputedStyle(document.querySelector('#clear-confirm .btn.risk')).color;
              return {altos: [...new Set(bs.map((b) => Math.round(R(b).height)))], icones: em.querySelectorAll('svg').length, etiqueta: bs.some((b) => /Padrão/.test(b.innerText)),
                acoes: ac.map((b) => b.textContent.trim()), botoes: ac.every((b) => b.tagName === 'BUTTON' && Math.round(R(b).height) === 50 && !!b.querySelector('svg')), verm: ac.map(verm)}; }""")
            check(m["altos"] == [50] and m["icones"] == 0 and not m["etiqueta"], f"as listas do mesmo tamanho, um ícone por botão, sem a etiqueta ({m})")
            check(m["botoes"] and m["acoes"] == ["Mandar a lista", "Mover itens", "Editar", "Apagar lista"] and m["verm"] == [False, False, False, True], f"as ações em botões, o Apagar lista por último, em vermelho ({m})")
            await pg.click('#lists-extra [data-ldel]')
            check("Os itens não são apagados" in await pg.inner_text("#window-body") and await pg.inner_text("#window-heading-txt") == "Apagar lista", "Apagar pergunta antes, numa janela")
            await pg.click('#window-body [data-lapagar]')
            await pg.wait_for_timeout(400)
            c = app.saved_config()
            # Apagada a padrão, a Compra mensal passa a ser a padrão e fica aberta
            check(await bar(pg) == ["Nenhuma 3", "Compra mensal 1", "Nova lista"] and await default_value(pg) == ["Compra mensal"] and [x["nome"] for x in c["listas"]] == ["Compra mensal"]
                  and c["listas"][0].get("padrao") is True and c["roteiro"]["listas"] == [] and "agora é a padrão" in await pg.text_content("#toast"),
                  f"apagada: a Compra mensal vira a padrão ({await bar(pg)}, {await default_value(pg)})")
            await opens(pg, "Nenhuma")
            check(len(await names(pg)) == 3, f"os itens dela vão para Nenhuma, para passar a outra lista ({await names(pg)})")
            await opens(pg, "Compra mensal")
            check(await pg.locator("#lists-extra [data-ldel]").count() == 0 and await pg.locator("#lists-extra [data-lren]").count() == 1, "a última lista não tem o Apagar lista")
            check(await pg.evaluate("document.documentElement.scrollWidth <= innerWidth"), "nada passa da largura")
            await b.close()
            b, pg = await page(p, 320, 700, dark_tone=False)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1200)
            await pg.click('.tabbar [data-view="lista"]')
            await pg.click('#lists-bar [data-lnova]')
            await pg.fill("#list-name", "Compra mensal do mercado")
            await pg.click('#list-form [data-lic="🧴"]')
            check(await pg.evaluate("document.documentElement.scrollWidth <= innerWidth"), "320 px: os ícones cabem")
            await shot(pg, "listas-nova-320")
            await pg.click('#list-form button.btn[type="submit"]')
            await pg.wait_for_timeout(400)
            check("🧴 Compra mensal do mercado 0" in await bar(pg), f"criada com o ícone ({await bar(pg)})")
            await opens(pg, "Nenhuma")
            await pg.click("#lists-extra [data-lmover]")
            await pg.wait_for_timeout(300)
            check(await pg.evaluate("document.documentElement.scrollWidth <= innerWidth"), "320 px: a barra rola de lado, nada passa da largura")
            await shot(pg, "listas-320")
            await pg.go_back()
            await waits(pg, "() => document.getElementById('window').hidden")
            # desligar esconde tudo, sem apagar
            await open_more(pg, "opcoes")
            await pg.locator('label[for="option-lists"]').click()
            await pg.wait_for_timeout(300)
            await pg.click('.tabbar [data-view="lista"]')
            await pg.wait_for_timeout(300)
            check(await pg.locator("#listasWrap").is_hidden() and len(await names(pg)) == 4 and len(app.saved_config()["listas"]) == 2,
                  "desligadas: a lista toda, e as listas continuam guardadas")
            await b.close()
    summary()


asyncio.run(main())
