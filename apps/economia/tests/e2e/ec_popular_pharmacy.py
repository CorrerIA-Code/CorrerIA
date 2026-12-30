# EconomIA: o item da lista oficial do programa ganha a etiqueta De graça, pelo código de barras ou pelo nome com a dose, no Agora (o cartão, a lista
# resumida e o Hora de repor), na Reposição e nas Ofertas; a janela diz o que levar, o mês da lista e abre a busca oficial das farmácias. O remédio
# sem a dose no nome e o que não é remédio ficam sem etiqueta, e o item que entra agora já vem com ela. 390 px escuro, 320 px claro e 1280 px claro.
# A casa e as lojas são inventadas.
import asyncio
import json
import os
from datetime import datetime

from playwright.async_api import async_playwright

from base_e2e import CEP, App, open_more, add, category, check, waits, close_dialog, page, summary, shot

TODAY = datetime.now().strftime("%Y-%m-%d")
OFFERS = {"versao": 2, "gerado_em": TODAY + "T08:00:00-03:00", "lista": [
    {"produto": "Losartana potássica 50 mg", "precos": {"farm-lume": {"preco": 12.9, "obs": ""}}, "melhor": "farm-lume"},
    {"produto": "Sinvastatina", "precos": {"farm-lume": {"preco": 9.9, "obs": ""}}, "melhor": "farm-lume"}],
    "categorias": [category("farmacias", [("farm-lume", "Farmácia Lume", 0.8)], offers=[
        {"id": "o-ate", "rede": "farm-lume", "produto": "Atenolol 25 mg 30 comprimidos", "preco_oferta": 8.5, "preco_normal": 14, "tipo": "promo", "tags": []},
        {"id": "o-sab", "rede": "farm-lume", "produto": "Sabonete Neblina 90 g", "preco_oferta": 2.5, "preco_normal": 4, "tipo": "promo", "tags": []}])]}
OUT_MARK = """() => { const W = innerWidth, ruins = [];
  for (const e of document.querySelectorAll('#deals *, #wish *, #repAgora *, #restock-items *, #window .window, #window-body *')) { const r = e.getBoundingClientRect();
    if (r.width && (r.right > W + 1 || r.left < -1)) ruins.push(e.className || e.tagName); }
  if (document.documentElement.scrollWidth > W) ruins.push('página ' + document.documentElement.scrollWidth);
  return ruins.slice(0, 4); }"""
with open(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "app", "tables", "service-addresses.json"), encoding="utf-8") as _file:
    OFFICIAL = json.load(_file)["data"]["popular_pharmacy_search"]
ROW = "De graça na Farmácia Popular. O que levar"
TAKE = "O que levar Documento com foto e CPF. Receita médica na validade, do SUS ou particular. Ver farmácias do programa"
TITLE = "De graça na Farmácia Popular "
TO = " Para hipertensão · lista de outubro de 2026 O programa tem este remédio nesta dose. Pergunte na farmácia quais marcas saem de graça. "


async def txt(loc):
    return " ".join((await loc.inner_text()).replace("\xa0", " ").split())


async def goes(pg, screen, width):
    await pg.click(f'.tabbar [data-view="{screen}"]' if width < 1000 else f'#sidebar [data-lado="{screen}"]')


async def main():
    cfg = {"cep": CEP, "raio_km": 5, "categorias": ["mercados", "farmacias"], "usar_ia": False, "lista": [
        {"produto": "Losartana potássica 50 mg"}, {"produto": "Caixinha azul da Ana", "ean": "7891721013201", "setor": "farmacia"},
        {"produto": "Sinvastatina"}, {"produto": "Café Solar 500 g"}],
        "reposicao": [{"id": "aaaa1", "nome": "Captopril 25 mg", "cada": 30, "unidade": "dia", "desde": "2026-01-01"},
                      {"id": "aaaa2", "nome": "Filtro de água", "cada": 6, "unidade": "mes", "desde": TODAY}]}
    async with async_playwright() as p:
        for width, dark_tone in ((390, True), (320, False), (1280, False)):
            with App(cfg, fetch=False, before=lambda S: S.write_json(S.OFFERS, OFFERS), service_list=True) as app:
                tag = f"{width} px {'escuro' if dark_tone else 'claro'}"
                b, pg = await page(p, width=width, height=900, dark_tone=dark_tone, tap=width < 1000)
                await pg.goto(app.url)
                item = lambda k: pg.locator(f'#wish .item[data-k="{k}"]')  # noqa: E731
                await item("losartana potassica 50 mg").wait_for()
                li = item("losartana potassica 50 mg").locator(".i-choice-note")
                check(await txt(li) == ROW, f"{tag}: o item com a etiqueta ({await txt(li)})")
                check(not await item("sinvastatina").get_by_text("De graça").count(), f"{tag}: sem a dose no nome, sem etiqueta")
                check(not await item("cafe solar 500 g").get_by_text("De graça").count(), f"{tag}: o café, sem etiqueta")
                check(await item("caixinha azul da ana").get_by_text("De graça").count() == 1, f"{tag}: pelo código de barras")
                occasion = pg.locator("#restock-now-list .restock-turn")
                check(await occasion.count() == 1 and ROW in await txt(occasion), f"{tag}: o Hora de repor ({await txt(occasion)})")
                check(await pg.evaluate(OUT_MARK) == [], f"{tag}: o Agora cabe na largura ({await pg.evaluate(OUT_MARK)})")
                await li.scroll_into_view_if_needed()
                await shot(pg, f"fp-agora-{width}")
                await li.locator("button").click()
                body = await txt(pg.locator("#window-body"))
                check(body == TITLE + "Losartana potássica 50 mg" + TO + TAKE, f"{tag}: a janela ({body})")
                check(await txt(pg.locator("#window-heading-txt")) == "Losartana potássica 50 mg" and await pg.locator("#window-ic svg").count() == 1, f"{tag}: o título é o item, com o ícone")
                check(await pg.locator("#window-body a.btn").get_attribute("href") == OFFICIAL, f"{tag}: o botão abre a busca oficial")
                check(await pg.locator("#window-body .window-heading svg").count() == 2 and await pg.evaluate(OUT_MARK) == [], f"{tag}: a janela cabe, com os ícones")
                await shot(pg, f"fp-janela-{width}")
                await close_dialog(pg)
                await item("caixinha azul da ana").locator("[data-gratis]").click()
                body = await txt(pg.locator("#window-body"))
                check(body == TITLE + "Cloridrato de metformina 500 mg, ação prolongada Para diabetes · lista de outubro de 2026 Este produto está na lista do programa. " + TAKE,
                      f"{tag}: pelo código, o nome da lista ({body})")
                await close_dialog(pg)
                # a lista resumida e o Selecionar: só a etiqueta, junto do nome
                await pg.click('#vis-list [data-vis="resumida"]')
                mini = pg.locator("#wish .item.mini", has_text="Losartana")
                check("Losartana potássica 50 mg De graça" in await txt(mini), f"{tag}: a linha da lista resumida ({await txt(mini)})")
                check(await pg.evaluate(OUT_MARK) == [], f"{tag}: a resumida cabe na largura")
                await shot(pg, f"fp-resumida-{width}")
                # o item que entra agora: a resposta do gravar já traz a etiqueta
                await add(pg, "Metformina 850 mg")
                await waits(pg, "() => /Metformina 850 mg\\s*De graça/.test(document.getElementById('wish').textContent)")
                check(True, f"{tag}: o item novo, sem abrir o app de novo")
                # a Reposição
                await open_more(pg, "reposicao", width >= 1000)
                row = pg.locator('#restock-items [data-rep="aaaa1"]')
                await row.wait_for()
                check((await txt(row)).startswith("Captopril 25 mg De graça"), f"{tag}: a linha da Reposição ({await txt(row)})")
                check("De graça" not in await txt(pg.locator('#restock-items [data-rep="aaaa2"]')), f"{tag}: o filtro, sem etiqueta")
                await shot(pg, f"fp-reposicao-{width}")
                await row.click()
                block = await txt(pg.locator("#window-body #restock-free"))
                check(block == TITLE + "Captopril 25 mg" + TO + TAKE, f"{tag}: a janela da Reposição ({block})")
                check(await pg.locator("#restock-free a").get_attribute("href") == OFFICIAL and await pg.evaluate(OUT_MARK) == [], f"{tag}: a janela da Reposição cabe")
                await pg.locator("#restock-free").scroll_into_view_if_needed()
                await shot(pg, f"fp-repor-{width}")
                await close_dialog(pg)
                await pg.locator('#restock-items [data-rep="aaaa2"]').click()
                check(await pg.locator("#restock-free").is_hidden(), f"{tag}: a janela do filtro, sem o bloco")
                await close_dialog(pg)
                # as Ofertas
                await goes(pg, "ofertas", width)
                of = pg.locator('#deals [data-oferta="o-ate"]')
                await of.wait_for()
                check(ROW in await txt(of), f"{tag}: a oferta com a etiqueta ({await txt(of)})")
                check(await pg.locator("#deals [data-gratis]").count() == 1, f"{tag}: o sabonete, sem etiqueta")
                check(await pg.evaluate(OUT_MARK) == [], f"{tag}: as Ofertas cabem na largura")
                await of.scroll_into_view_if_needed()
                await shot(pg, f"fp-ofertas-{width}")
                await of.locator("[data-gratis]").click()
                body = await txt(pg.locator("#window-body"))
                check(body.startswith(TITLE + "Atenolol 25 mg" + TO), f"{tag}: a janela da oferta ({body})")
                await close_dialog(pg)
                await b.close()


asyncio.run(main())
summary()
