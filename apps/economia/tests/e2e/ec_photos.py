# EconomIA: no Comprar agora, cada item com a foto pequena do que foi comprado por último (o consumível do InventarIA) e o toque que abre grande, com
# o nome e o preço pago; o item sem foto fica com o desenho dele, e os textos continuam alinhados. Num item novo, quem pede põe a foto (na janela
# Novo item ou nas Ações), e o mesmo botão tira. Desligado, nada aparece. Casa e fotos inventadas (geradas aqui); 390 px claro, 1280 px escuro e 320
# px claro.
import asyncio
import json
import os

from playwright.async_api import async_playwright

from base_e2e import CEP, App, open_more, category, check, waits, new_entry, page, summary, shot
from test_restocking import InventariaFalso

SHAMPOO, COFFEE, SALT = "Xampu da Ana", "Café Serra Azul 500 g", "Sal grosso"
OFFERS = {"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "categorias": [category("mercados", [("merc-solaris", "Mercado Solaris", 0.8)])],
           "lista": [{"produto": SHAMPOO, "precos": {"merc-solaris": 24.9}}, {"produto": COFFEE, "precos": {"merc-solaris": 18.9}}]}
CONFIG = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "roteiro": {"paradas": 3}, "lista": [{"produto": SHAMPOO}, {"produto": COFFEE, "qtd": 2}, {"produto": SALT}]}
OUT_MARK = "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"
ROWS = """() => [...document.querySelectorAll('#purchase-list .purchase-line')].map((l) => { const f = l.querySelector('.purchase-photo'), r = (x) => x.getBoundingClientRect(), t = document.createRange(); t.selectNodeContents(l.querySelector('.purchase-t b'));
  return {nome: l.querySelector('b').textContent, foto: f && f.tagName === 'BUTTON' && f.querySelector('img').naturalWidth > 0, vazia: !!(f && f.classList.contains('is-empty') && f.textContent.trim()),
    texto: Math.round(r(t).left - r(l).left), lado: f ? [Math.round(r(f).left - r(l).left), Math.round(r(f).width), Math.abs(r(f).top - r(l).top - (r(l).bottom - r(f).bottom)) <= 2] : null}; })"""
LB = "() => document.getElementById('photo-lb').hidden ? null : [document.getElementById('photo-lb-heading').textContent, document.getElementById('photo-lb-sub').textContent.replace(/\\u00a0/g, ' '), document.getElementById('photo-lb-img').naturalWidth > 0]"


async def generated_photo(p):
    """Um JPEG desenhado aqui, nunca uma foto de verdade."""
    b = await p.chromium.launch()
    pg = await b.new_page(viewport={"width": 240, "height": 240})
    await pg.set_content('<body style="margin:0"><div style="width:240px;height:240px;background:linear-gradient(135deg,#e8a33d,#3d7be8)"></div></body>')
    d = await pg.screenshot(type="jpeg", quality=80)
    await b.close()
    return d


async def itinerary(pg, width):
    await pg.click('#sidebar [data-lado="roteiro"]' if width >= 1000 else '.tabbar [data-view="roteiro"]')
    await waits(pg, "() => !!document.querySelector('#route-result .stop')")


async def opens(pg):
    await pg.click('[data-comprar="merc-solaris"]')
    await waits(pg, "() => !!document.getElementById('purchase-list') && document.getElementById('window-body').getAnimations({subtree: false}).length === 0")


async def stopped(pg):
    """A linha marcada desce 450 ms depois do último toque e anda 220 ms."""
    await pg.wait_for_timeout(520)
    await waits(pg, "() => ![...document.querySelectorAll('#purchase-list .purchase-line')].some((x) => x.getAnimations().length)")


def before(S, inv):
    S.write_json(S.OFFERS, OFFERS)
    S.note_paid("Xampu Lume da Ana 400 ml", "2026-11-20", 23.9, "Drogaria Sol")
    folder = os.path.join(S.SHARE_HOME, "inventario")
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "integracao.json"), "w", encoding="utf-8") as f:
        json.dump({"url": inv.url, "chave": inv.key}, f)


async def screen(p, inv, width, dark_tone):
    tag, pc = f"[{width}]", width >= 1000
    with App(CONFIG, fetch=False, before=lambda S: before(S, inv)) as app:
        item = lambda name: next(i for i in app.saved_config()["lista"] if i["produto"] == name)  # noqa: E731
        b, pg = await page(p, width=width, height=800, dark_tone=dark_tone, tap=not pc, open_items=True)
        await pg.goto(app.url)
        await waits(pg, "() => document.querySelectorAll('#wish .item').length === 3")
        check(await pg.locator("#wish .i-photo-btn, [data-por-foto]:visible").count() == 0, f"{tag} desligado, nada de foto na lista")
        await itinerary(pg, width)
        await opens(pg)
        ls = await pg.evaluate(ROWS)
        check([x["lado"] for x in ls] == [None] * 3 and len({x["texto"] for x in ls}) == 1, f"{tag} desligado, o Comprar agora como antes ({ls})")
        await pg.keyboard.press("Escape")
        await waits(pg, "() => document.getElementById('window').hidden")
        # a chave
        await open_more(pg, "opcoes", pc)
        await pg.click("#option-photos", force=True)
        await waits(pg, "() => /1 consumível com foto/.test(document.getElementById('option-photos-st').textContent)")
        await pg.locator("#opListaSec").scroll_into_view_if_needed()
        await pg.wait_for_timeout(400)
        await shot(pg, f"ec-fotos-opcoes-{width}")
        check(app.saved_config()["repor"]["fotos"] is True and await pg.evaluate(OUT_MARK) <= 0, f"{tag} a chave ficou gravada")
        # o Comprar agora
        await itinerary(pg, width)
        await opens(pg)
        await waits(pg, "() => { const i = document.querySelector('#purchase-list .purchase-photo img'); return i && i.complete; }")
        ls = await pg.evaluate(ROWS)
        check([(x["nome"], x["foto"], x["vazia"]) for x in ls] == [(SHAMPOO, True, False), (COFFEE, False, True), (SALT, False, True)], f"{tag} a foto do xampu, e o desenho nos outros ({ls})")
        check(len({x["texto"] for x in ls}) == 1 and all(x["lado"] == [40, 48, True] for x in ls), f"{tag} tudo alinhado ({ls})")
        await shot(pg, f"ec-fotos-compra-{width}")
        await pg.click("#purchase-list button.purchase-photo")
        await waits(pg, "() => !document.getElementById('photo-lb').hidden && document.getElementById('photo-lb-img').complete")
        check(await pg.evaluate(LB) == ["Xampu Lume da Ana 400 ml", "Última compra: R$ 23,90 · Drogaria Sol · 20/11/2026", True], f"{tag} grande, com o nome, o preço e a loja ({await pg.evaluate(LB)})")
        check(await pg.locator('#purchase-list [aria-checked="true"]').count() == 0, f"{tag} o toque na foto não marca o item")
        await pg.wait_for_timeout(300)
        await shot(pg, f"ec-fotos-grande-{width}")
        await pg.click("#photo-lb-x")
        await waits(pg, "() => document.getElementById('photo-lb').hidden && !document.getElementById('window').hidden")
        await pg.locator("#purchase-list .purchase-l", has_text=SHAMPOO).click()
        await stopped(pg)
        ls = await pg.evaluate(ROWS)
        check([x["nome"] for x in ls] == [COFFEE, SALT, SHAMPOO] and ls[2]["foto"], f"{tag} a marcada desce com a foto dela ({[x['nome'] for x in ls]})")
        await pg.locator("#purchase-list .purchase-l", has_text=SHAMPOO).click()
        await stopped(pg)
        await pg.keyboard.press("Escape")
        await waits(pg, "() => document.getElementById('window').hidden")
        # nas Ações do item: põe e tira
        await pg.click('#sidebar [data-lado="lista"]' if pc else '.tabbar [data-view="lista"]')
        card = pg.locator("#wish .item", has_text=SALT)
        if await card.locator('[data-abrir]').count():
            await card.locator('[data-abrir]').click()
        async with pg.expect_file_chooser() as esc:
            await card.locator("[data-por-foto]").click()
        jpg = await generated_photo(p)
        await (await esc.value).set_files({"name": "sal.jpg", "mimeType": "image/jpeg", "buffer": jpg})
        await waits(pg, "() => /Foto em Sal grosso/.test(document.getElementById('toast').textContent)")
        await waits(pg, "() => [...document.querySelectorAll('#wish .i-photo')].some((i) => /foto-item/.test(i.src) && i.complete && i.naturalWidth > 0)")
        await pg.wait_for_timeout(500)
        fid = item(SALT).get("foto")
        check(bool(fid) and await pg.evaluate(OUT_MARK) <= 0, f"{tag} a foto da pessoa fica no item ({fid})")
        await card.scroll_into_view_if_needed()
        await shot(pg, f"ec-fotos-item-{width}")
        await card.locator("[data-tira-foto]").click()
        await waits(pg, "() => /Foto tirada de Sal grosso/.test(document.getElementById('toast').textContent)")
        await pg.wait_for_timeout(500)
        check("foto" not in item(SALT), f"{tag} o mesmo botão tira")
        await pg.click("#toast #sel-undo")
        await pg.wait_for_timeout(700)
        check(item(SALT).get("foto") == fid, f"{tag} e o Desfazer devolve")
        # no Novo item
        await new_entry(pg)
        await pg.fill("#new-item", "Biscoito do Davi")
        async with pg.expect_file_chooser() as esc:
            await pg.click("#new-photo-bt")
        await (await esc.value).set_files({"name": "b.jpg", "mimeType": "image/jpeg", "buffer": jpg})
        await waits(pg, "() => { const i = document.querySelector('#new-photo-view img'); return i && i.complete && i.naturalWidth > 0; }")
        await pg.locator("#add-photo").scroll_into_view_if_needed()
        await pg.wait_for_timeout(300)
        await shot(pg, f"ec-fotos-novo-{width}")
        await pg.click("#addOk")
        await waits(pg, "() => document.getElementById('window').hidden && document.querySelectorAll('#wish .item').length === 4")
        await pg.wait_for_timeout(500)
        check(bool(item("Biscoito do Davi").get("foto")), f"{tag} o item novo entra com a foto")
        await new_entry(pg)
        check(await pg.evaluate("() => document.getElementById('new-photo-view').hidden") and "Nenhuma" in await pg.text_content("#add-photo .window-heading"), f"{tag} a janela seguinte começa sem foto")
        await pg.keyboard.press("Escape")
        check(not pg.errors, f"{tag} sem erros na página {pg.errors}")
        await b.close()


async def main():
    inv = InventariaFalso()
    async with async_playwright() as p:
        inv.photos["x1"] = await generated_photo(p)
        inv.response = (200, {"ligado": True, "consumiveis": [{"id": "x1", "nome": "Xampu Lume da Ana 400 ml", "foto": True, "duracao_dias": 30, "dura_ate": "2026-12-20"},
                                                             {"id": "x2", "nome": "Sabão Coral", "duracao_dias": 30}]})
        for width, dark_tone in ((390, False), (1280, True), (320, False)):
            await screen(p, inv, width, dark_tone)
    inv.closes()


asyncio.run(main())
summary()
