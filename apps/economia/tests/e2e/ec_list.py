# EconomIA 0.18.0–0.19.0: Minha lista com os preços da busca de verdade (lojas falsas): ícones, mais barato, outras lojas, Similares (ligar, escolher
# um similar, Roteiro, desligar; Num grupo recolhido, Buscar similares no pé do cartão e os achados guardados para a próxima vez), Escolher esse e
# Desfazer, "ou" no item, adicionar, "Quis dizer…?" ao adicionar e no item sem preço, Comprei hoje, remover → Histórico → voltar, Limpar lista.
import asyncio
import copy
import json
import os

from playwright.async_api import async_playwright

from base_e2e import CEP, SHOTS, App, add, check, ean13, waits, close_dialog, new_entry, page, prod, summary, shot
from support import VOCAB_NAMES

POULTRY, BOV = "Açougue/Aves", "Açougue/Bovinos"


def prepares(stores):
    g = [prod("Coxinha da Asa de Frango Resfriada Kg", 21.90, POULTRY, "kg", 1, ean13("789000000001")),
         prod("Asa de Frango Congelada Kg", 15.90, POULTRY, "kg", 1), prod("Asinha de Frango Temperada Kg", 18.50, POULTRY, "kg", 1),
         prod("Sobrecoxa de Frango Resfriada Kg", 12.48, POULTRY, "kg", 1), prod("Frango Inteiro Congelado Kg", 10.99, POULTRY, "kg", 1),
         prod("Filé de Peito de Frango Kg", 26.90, POULTRY, "kg", 1),
         prod("Carne Moída Bovina de Primeira Kg", 39.90, BOV, "kg", 1), prod("Acém Moído Bovino Kg", 32.90, BOV, "kg", 1),
         prod("Almôndega de Carne Moída Bovina Congelada 500g", 15.90, "Congelados/Pratos Prontos")]
    stores.catalog["giassi"] = g
    stores.catalog["angeloni"] = [dict(copy.deepcopy(p), categories=[], link=p["link"].replace("/p", "-ang/p"))
                                  for p in g if "Moída Bovina de Primeira" in p["productName"]]
    stores.catalog["angeloni"][0]["items"][0]["sellers"][0]["commertialOffer"]["Price"] = 42.90


def before(S):
    S.learn_names(VOCAB_NAMES)


async def item(pg, name):
    return pg.locator("#wish li.item", has_text=name).first


async def main():
    cfg = {"cep": CEP, "raio_km": 5, "categorias": ["mercados", "farmacias", "petshops", "online"], "lista": [
        {"produto": "Coxinha da asa", "similares": True, "compras": ["2026-10-05", "2026-10-19"]},
        {"produto": "Carne moída bovina de primeira", "compras": []},
        {"produto": "Coxinha da asa ou asinha", "compras": []},
        {"produto": "Detergemte Ypê", "compras": []}]}
    with App(cfg, prepare=prepares, before=before) as app:
        async with async_playwright() as p:
            b, pg = await page(p, open_items=True)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1500)
            await pg.click('.tabbar [data-view="lista"]')
            await pg.wait_for_timeout(500)
            check(await pg.locator("#wish li.item").count() == 4, "4 itens na lista")
            cox = await item(pg, "Coxinha da asa")
            check((await cox.locator(".i-ic").inner_text()).strip() == "🍗", "ícone do frango")
            check((await (await item(pg, "Carne moída")).locator(".i-ic").inner_text()).strip() == "🥩", "ícone da carne")
            best = (await cox.locator(".i-best").inner_text()).replace("\xa0", " ")
            check("R$ 21,90" in best and "Giassi" in best, f"mais barato da coxinha ({best[:60]})")
            # a almôndega (outra seção) não virou o preço da carne; Angeloni aparece como outra opção
            meat = await item(pg, "Carne moída")
            txt = (await meat.inner_text()).replace("\xa0", " ")
            check("R$ 39,90" in txt and "R$ 15,90" not in txt, "carne moída: preço da carne, não da almôndega")
            check("R$ 42,90" in txt, "Angeloni nas outras lojas")
            check("economia de" not in txt, "1.130.0: sem o «economia de …» ao lado do nome")
            # "ou": vale o mais em conta dos dois lados
            ou = (await (await item(pg, "ou asinha")).locator(".i-best").inner_text()).replace("\xa0", " ")
            check("R$ 18,50" in ou, f"coxinha ou asinha: a asinha ganha ({ou[:40]})")
            check(await pg.locator("#wishDica").count() == 0, "sem a dica em cima da lista")
            await shot(pg, "ecl-lista", full_page=True)

            # ----- Similares (tudo o que a busca achou na seção, num grupo recolhido como o Comparar tamanhos) -----
            yes = cox.locator("details.i-detail", has_text="Similares (")
            check(await yes.count() == 1 and await yes.get_attribute("open") is None and (await yes.locator("summary").inner_text()).strip() == "Similares (5)",
                  f"similares ligados: grupo recolhido ({await yes.locator('summary').inner_text()})")
            await yes.locator("summary").click()
            await pg.wait_for_timeout(200)
            names = [t.split("\n")[0] for t in await yes.locator(".yes-list li b").all_inner_texts()]
            check(names == ["Frango Inteiro Congelado Kg", "Sobrecoxa de Frango Resfriada Kg", "Asa de Frango Congelada Kg", "Asinha de Frango Temperada Kg",
                            "Filé de Peito de Frango Kg"], f"todos os da seção, por kg ({names})")
            check("4 saem mais em conta que o item." in await yes.inner_text() and await yes.locator(".yes-list li.account").count() == 4,
                  "os mais em conta marcados (o filé, mais caro, também aparece)")
            check(await cox.locator(".i-buttons .i-yes").get_attribute("aria-pressed") == "true" and await cox.locator(".sim-btn").count() == 0,
                  "nos botões do cartão, ao lado do Buscar de novo")
            await cox.screenshot(path=SHOTS + "/ecl-similares.png")
            await yes.locator(".yes-list li").nth(1).locator(".choice-btn").click()
            await pg.wait_for_timeout(1200)
            cox = await item(pg, "Coxinha da asa")
            box = (await cox.locator(".i-best").first.inner_text()).replace("\xa0", " ")
            check("Sua escolha · similar".upper() in box.upper() and "R$ 12,48" in box and "Sobrecoxa" in box, f"similar escolhido ({box[:80]})")
            e = next(i for i in app.saved_config()["lista"] if i["produto"] == "Coxinha da asa").get("escolha") or {}
            check(e.get("sim") is True and e.get("obs") == "Sobrecoxa de Frango Resfriada Kg" and e.get("rede") == "merc-giassi", f"escolha gravada ({e})")
            await pg.click('.tabbar [data-view="roteiro"]')
            await pg.wait_for_timeout(600)
            label_text = (await pg.locator(".stop").first.inner_text()).replace("\xa0", " ")
            check("Similar: Sobrecoxa de Frango Resfriada Kg" in label_text and "R$ 12,48" in label_text, "Roteiro usa o similar escolhido")
            await pg.locator(".stop").first.screenshot(path=SHOTS + "/ecl-roteiro.png")
            await pg.click('.tabbar [data-view="lista"]')
            await pg.wait_for_timeout(400)
            # Esconder similares desfaz a escolha do similar
            await (await item(pg, "Coxinha da asa")).locator(".i-yes").click()
            await pg.wait_for_timeout(1200)
            cox = await item(pg, "Coxinha da asa")
            check(await cox.locator("details.i-detail:not(.i-actions-detail)", has_text="Similares").count() == 0 and await cox.locator(".i-yes").get_attribute("aria-pressed") == "false",
                  "escondidos: o grupo some e volta o Buscar similares")
            it = next(i for i in app.saved_config()["lista"] if i["produto"] == "Coxinha da asa")
            check("similares" not in it and "escolha" not in it, f"config sem similares e sem a escolha do similar ({it})")
            # Buscar similares num item sem eles: grava e já busca o item; o grupo abre com o que veio
            await (await item(pg, "Carne moída")).locator(".i-yes").click()
            await pg.wait_for_function("() => [...document.querySelectorAll('#wish li.item')].some(li => /Carne moída/.test(li.textContent) && li.querySelector('details.i-detail[data-det^=\"sim|\"]'))", timeout=30000)
            await pg.wait_for_timeout(500)
            meat = await item(pg, "Carne moída")
            sc = meat.locator("details.i-detail", has_text="Similares (")
            check(await sc.get_attribute("open") is not None and "Acém Moído Bovino Kg" in await sc.inner_text() and "1 sai mais em conta que o item." in await sc.inner_text(),
                  "achou o acém, mais em conta, e o grupo abre")
            check(next(i for i in app.saved_config()["lista"] if i["produto"].startswith("Carne moída")).get("similares") is True, "ligado na config")
            with open(os.path.join(app.folder, "similares.json"), encoding="utf-8") as f:
                reg = json.load(f)
            check("carne moida bovina de primeira" in reg and reg["carne moida bovina de primeira"]["itens"][0]["nome"] == "Acém Moído Bovino Kg",
                  "os achados ficam guardados para a próxima vez")
            # escondidos e pedidos de novo: os guardados aparecem na hora, sem outra busca
            await meat.locator(".i-yes").click()
            await pg.wait_for_timeout(800)
            requests = len(app.stores.requests_of("intelligent-search"))
            await (await item(pg, "Carne moída")).locator(".i-yes").click()
            await pg.wait_for_timeout(800)
            meat = await item(pg, "Carne moída")
            check("Acém Moído Bovino Kg" in await meat.inner_text() and await meat.locator(".i-search-again").inner_text() == "Buscar de novo",
                  "de volta na hora, sem buscar")
            check(len(app.stores.requests_of("intelligent-search")) == requests, "nenhum pedido novo às lojas")
            await meat.screenshot(path=SHOTS + "/ecl-similares-carne.png")
            wid = await meat.evaluate("li => { const c = li.getBoundingClientRect(); return [...li.querySelectorAll('.yes-list li')].every(x => x.getBoundingClientRect().right <= c.right + 0.5); }")
            check(wid, "1.29.0: os similares dentro do cartão (a borda não passa)")
            # Pôr na lista (um item novo) e Trocar por este (o item vira o similar)
            sc = meat.locator(".yes-list li", has_text="Acém Moído Bovino Kg")
            # Com o Avaliar (a IA ligada), os três lado a lado
            check(await sc.locator(".yes-actions button").all_inner_texts() == ["Pôr na lista", "Trocar por este", "Avaliar"], "as ações embaixo do similar")
            await sc.locator("[data-simpor]").click()
            await pg.wait_for_timeout(600)
            check(any(i["produto"] == "Acém moído bovino" for i in app.saved_config()["lista"]) and await pg.locator("#wish li.item", has_text="Acém moído bovino").count() >= 1,
                  "Pôr na lista: o acém entrou como item novo, só o item (1.32.0: sem o Kg)")
            # Na lista, o mesmo botão diz Tirar da lista e tira, com o Desfazer
            simpor = (await item(pg, "Carne moída")).locator(".yes-list li", has_text="Acém Moído Bovino Kg").locator("[data-simpor]")
            check([await simpor.inner_text(), await simpor.get_attribute("aria-pressed")] == ["Tirar da lista", "true"], "1.95.0: na lista, o botão diz Tirar da lista")
            await simpor.click()
            await pg.wait_for_timeout(600)
            check(not any(i["produto"] == "Acém moído bovino" for i in app.saved_config()["lista"]), "1.95.0: o mesmo toque tira da lista")
            check("saiu da lista" in await pg.locator("#toast").inner_text() and await pg.locator("#toast #sel-undo").count() == 1, "1.95.0: com o Desfazer")
            simpor = (await item(pg, "Carne moída")).locator(".yes-list li", has_text="Acém Moído Bovino Kg").locator("[data-simpor]")
            check([await simpor.inner_text(), await simpor.get_attribute("aria-pressed")] == ["Pôr na lista", "false"], "1.95.0: fora da lista, de novo Pôr na lista")
            await pg.locator("#toast #sel-undo").click()
            await pg.wait_for_timeout(600)
            check(any(i["produto"] == "Acém moído bovino" for i in app.saved_config()["lista"]), "1.95.0: o Desfazer põe de volta")
            meat = await item(pg, "Carne moída")
            await meat.locator(".yes-list li", has_text="Acém Moído Bovino Kg").locator("[data-simtroca]").click()
            await pg.wait_for_timeout(500)
            check(any(i["produto"] == "Carne moída bovina de primeira" for i in app.saved_config()["lista"]), "já na lista: não troca")
            await pg.locator("#wish li.item", has_text="Acém moído bovino").filter(has_not_text="Carne moída").locator("button.rm").click()
            await pg.wait_for_timeout(600)
            # Trocar por este: a coxinha (similares guardados, na hora) vira o frango inteiro, com as compras; a coxinha vai para o histórico
            await (await item(pg, "Coxinha da asa")).locator(".i-yes").click()
            await pg.wait_for_timeout(800)
            cox = await item(pg, "Coxinha da asa")
            await cox.locator(".yes-list li", has_text="Frango Inteiro Congelado Kg").locator("[data-simtroca]").click()
            await pg.wait_for_timeout(800)
            c = app.saved_config()
            new_item = next((i for i in c["lista"] if i["produto"] == "Frango inteiro congelado"), {})
            check(not any(i["produto"] == "Coxinha da asa" for i in c["lista"]) and new_item.get("compras") == ["2026-10-05", "2026-10-19"]
                  and "similares" not in new_item and "escolha" not in new_item, f"trocado, com as compras de antes ({new_item})")
            check(any(h["produto"] == "Coxinha da asa" for h in c.get("historico") or []), "o nome de antes fica no histórico")

            # ----- Escolher esse (outra loja) e Desfazer -----
            meat = await item(pg, "Carne moída")
            await meat.locator(".i-others li", has_text="Angeloni").locator(".choice-btn").click()
            await pg.wait_for_timeout(1000)
            meat = await item(pg, "Carne moída")
            box = (await meat.locator(".i-best").first.inner_text()).replace("\xa0", " ")
            check("SUA ESCOLHA" in box.upper() and "Angeloni" in box and "R$ 42,90" in box, "escolheu o Angeloni, mais caro")
            check("O mais barato é R$ 39,90 no Giassi." in (await meat.inner_text()).replace("\xa0", " "), "avisa qual é o mais barato")
            await meat.locator("[data-desescolher]").click()
            await pg.wait_for_timeout(1000)
            meat = await item(pg, "Carne moída")
            check("MAIS BARATO" in (await meat.locator(".i-best").first.inner_text()).upper(), "Desfazer escolha volta ao mais barato")
            # Buscar de novo, os similares, o setor (com mais de um setor ligado) e o remover são botões do app, dois por linha na largura do cartão;
            # o item sem preço tem só o setor e o remover
            bts = await meat.locator(".i-buttons:not(.yes-actions) > *").evaluate_all("els => els.map((e) => (e.tagName === 'SELECT' ? e.selectedOptions[0].text : e.textContent).trim())")
            # O Avaliar (com a IA ligada) depois dos Similares; Com o setor fora da grade, dois pares
            check(bts == ["Buscar de novo", "Similares", "Avaliar", "Tirar da lista"], f"os botões do cartão ({bts})")
            where = await meat.locator(".i-where [data-setor] > button").all_inner_texts()  # O setor em botões, com o título, antes das ações
            check([o.strip() for o in where] == ["Automático", "Mercado", "Farmácia", "Pet shop"], f"o Onde comprar do item em botões ({where})")
            speakers = await meat.locator(".i-buttons:not(.yes-actions) > *").evaluate_all("els => els.map((e) => { const r = e.getBoundingClientRect(); return [Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height)]; })")
            check(speakers[0][1] == speakers[1][1] and speakers[2][1] == speakers[3][1] and len({c[2] for c in speakers}) == 1
                  and all(c[3] >= 50 for c in speakers),
                  f"dois por linha, do mesmo tamanho, com 50 px ({speakers})")
            without = await item(pg, "Detergemte Ypê")
            check(await without.locator(".i-buttons [data-rm]").count() == 1 and await without.locator(".i-search-again").count() == 0, "sem preço: o remover nos botões")
            # O item volta do histórico sem os preços de antes (nem os similares guardados): só depois de uma busca
            requests = len(app.stores.requests_of("intelligent-search"))
            await meat.locator(".i-buttons [data-rm]").click()
            await pg.wait_for_timeout(800)
            check(any(h["produto"].startswith("Carne moída") and h.get("similares") is True for h in app.saved_config()["historico"]), "no histórico, com os similares ligados")
            await new_entry(pg)  # O Histórico é um dos quadrinhos da janela Novo item
            await pg.click("#histBtn")
            await pg.wait_for_timeout(300)
            await pg.locator("#hist-list .hist-row", has_text="Carne moída").locator(".hist-add").click()
            await pg.wait_for_timeout(900)
            check(await pg.locator("#window-body #histBox").is_visible(), "o + do Histórico deixa a janela aberta (para trazer outro)")
            await close_dialog(pg)
            meat = await item(pg, "Carne moída")
            t = await meat.inner_text()
            check("SEM PREÇO" in t.upper() and "Acém Moído Bovino Kg" not in t and "R$" not in t
                  and len(app.stores.requests_of("intelligent-search")) == requests, f"voltou sem os preços de antes ({t[:120]})")
            check(next(i for i in app.saved_config()["lista"] if i["produto"].startswith("Carne moída")).get("similares") is True, "com os similares ligados, como saiu")

            # ----- Quis dizer… no item sem preço -----
            det = await item(pg, "Detergemte Ypê")
            txt = await det.inner_text()
            check("SEM PREÇO" in txt.upper() and "Quis dizer" in txt, "item sem preço com a sugestão")
            await det.locator(".fix-btn").click()
            await pg.wait_for_timeout(1000)
            names = [i["produto"] for i in app.saved_config()["lista"]]
            check("Detergente Ypê" in names and "Detergemte Ypê" not in names, f"trocado para Detergente Ypê ({names})")

            # ----- Adicionar, repetido e Quis dizer… ao adicionar -----
            # Na janela Novo item; o Adicionar fecha a janela e o aviso de baixo diz; o que não entra fica na janela
            await add(pg, "Arroz Tio João 5 kg")
            await waits(pg, "() => document.getElementById('window').hidden")
            await pg.wait_for_timeout(800)
            check("Arroz Tio João 5 kg" in [i["produto"] for i in app.saved_config()["lista"]] and "Adicionado à lista" in await pg.text_content("#toast"), "adicionado; a janela fecha")
            await add(pg, "arroz tio joão 5 KG")
            check("já está na lista" in await pg.text_content("#addMsg") and await pg.locator("#window-body #addMsg").is_visible(), "repetido (sem diferença de maiúsculas) não entra; a janela fica")
            await pg.fill("#new-item", "ab")
            await pg.click("#addOk")
            check("Escreva o nome do produto" in await pg.text_content("#addMsg"), "nome curto demais")
            await pg.fill("#new-item", "Álcool de lompeza")
            await pg.click("#addOk")
            await pg.wait_for_selector("#toast .fix-btn")
            check("Quis dizer" in await pg.text_content("#toast") and await pg.text_content("#toast .fix-btn") == "Álcool de limpeza", "Quis dizer ao adicionar, no aviso de baixo")
            await pg.locator("#toast").screenshot(path=SHOTS + "/ecl-quis-dizer.png")
            await pg.click("#toast .fix-btn")
            await pg.wait_for_timeout(900)
            names = [i["produto"] for i in app.saved_config()["lista"]]
            check("Álcool de limpeza" in names and "Álcool de lompeza" not in names, "troca o nome com um toque")
            await add(pg, "Café Pilão 500 g")
            await pg.wait_for_timeout(900)
            check(await pg.locator("#toast .fix-btn").count() == 0, "nome certo: sem sugestão")

            # ----- Comprei hoje, remover → Histórico → voltar -----
            rice = await item(pg, "Arroz Tio João")
            await rice.locator("[data-comprei]").click()
            await pg.wait_for_timeout(800)
            rice_cfg = next(i for i in app.saved_config()["lista"] if i["produto"] == "Arroz Tio João 5 kg")
            check(len(rice_cfg.get("compras") or []) == 1, "Comprei hoje grava a compra")
            check("Última compra em" in await (await item(pg, "Arroz Tio João")).inner_text(), "mostra a última compra")
            await (await item(pg, "Arroz Tio João")).locator("button.rm").click()
            await pg.wait_for_timeout(900)
            check(await pg.locator("#wish li.item", has_text="Arroz Tio João").count() == 0, "removido da lista")
            check(await pg.text_content("#histN") == "3", f"contador do histórico (o arroz, a coxinha trocada e o acém tirado) ({await pg.text_content('#histN')})")
            await new_entry(pg)
            await pg.click("#histBtn")
            await pg.wait_for_timeout(300)
            row = pg.locator("#hist-list .hist-row", has_text="Arroz Tio João")
            check(await row.count() == 1 and "Comprou 1 vez" in await row.inner_text(), "no histórico, com a compra")
            await pg.locator("#histBox").screenshot(path=SHOTS + "/ecl-historico.png")
            await row.locator(".hist-add").click()
            await pg.wait_for_timeout(900)
            rice_cfg = next((i for i in app.saved_config()["lista"] if i["produto"] == "Arroz Tio João 5 kg"), {})
            check(len(rice_cfg.get("compras") or []) == 1, "voltou para a lista com as compras de antes")
            check("voltou para a lista" in await pg.text_content("#addMsg"), "avisa que voltou")
            await close_dialog(pg)

            # ----- Limpar lista (com confirmação) -----
            n = await pg.locator("#wish li.item").count()
            await pg.click("#clear")
            check(await pg.locator("#clear-confirm").is_visible(), "Limpar pede confirmação")
            await pg.click("#clear-no")
            check(await pg.locator("#wish li.item").count() == n, "Cancelar não tira nada")
            await pg.click("#clear")
            await pg.click("#clear-yes")
            await pg.wait_for_timeout(600)
            # O Desfazer no aviso
            check(await pg.locator("#wish li.item").count() == 0 and "Lista limpa" in await pg.inner_text("#toast"), "Tirar tudo esvazia a lista, com o Desfazer")
            await pg.click("#toast #sel-undo")
            await pg.wait_for_timeout(800)
            check(await pg.locator("#wish li.item").count() == n and len(app.saved_config().get("lista") or []) == n, "o Desfazer traz a lista de volta")
            await pg.click("#clear")
            await pg.click("#clear-yes")
            await pg.wait_for_timeout(1000)
            check(await pg.locator("#wish li.item").count() == 0, "e o Tirar tudo de novo esvazia")
            c = app.saved_config()
            check(len(c.get("lista") or []) == 0 and len(c.get("historico") or []) >= n, "os itens foram para o histórico")
            check(await pg.locator("#sync").is_hidden(), "1.36.0: com a lista vazia, a última busca some")
            check(not pg.errors, f"sem erros na página {pg.errors}")
            await b.close()


asyncio.run(main())
summary()
