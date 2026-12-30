# EconomIA: Opções › Lista de compras › Já tem em casa, com os itens do InventarIA 1.231.0; na lista, a linha «Tem 2, no Escritório.» com o Tirar da
# lista e o Desfazer; ao pôr um item que a casa já tem, o aviso; na lista da escola colada, o que já tem vem desmarcado e o de uso coletivo vem com o
# aviso. O InventarIA e a IA são de mentira; casa inventada.
import asyncio
import json
import os

from playwright.async_api import async_playwright

from base_e2e import CEP, SHOTS, App, FakeHA, open_more, check, waits, new_entry, page, summary
from test_at_home import InventariaInteiro

ITEM_LIST = [{"produto": "Fita crepe"}, {"produto": "Leite integral 1 L"}, {"produto": "Tesoura"}]
OUT_MARK = "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"
SCHOOL = {"escola": True, "itens": [{"produto": "Fita crepe Lume"}, {"produto": "Caderno 96 folhas", "quantidade": "4"}, {"produto": "Papel higiênico", "quantidade": "2 pacotes"}, {"produto": "Tesoura", "quantidade": "1"}, {"produto": "Cola branca"}]}


def cleaned(t):
    return " ".join((t or "").replace("\xa0", " ").split())


async def main():
    inv, ha = InventariaInteiro(), FakeHA()
    ha.task_ai("ai_task.claude", "Claude")
    ha.ai_answers("foto ou mensagem", SCHOOL)

    def before(S):
        folder = os.path.join(S.SHARE_HOME, "inventario")
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "integracao.json"), "w", encoding="utf-8") as f:
            json.dump({"url": inv.url, "chave": "chave-inv", "consumiveis": "/api/integracao/consumiveis"}, f)
    with App({"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "lista": ITEM_LIST}, fetch=False, before=before, ha=ha) as app:
        async with async_playwright() as p:
            for w in (390, 320, 1280):
                app.api("PUT", "/api/config", {**app.api("GET", "/api/estado")["config"], "lista": ITEM_LIST, "historico": [], "repor": {}})
                b, pg = await page(p, w, 900 if w > 1000 else 844, tap=w < 1000, dark_tone=w == 320)
                await pg.goto(app.url)
                await pg.wait_for_timeout(1200)
                n0 = len(inv.requests)
                check(await pg.locator(".i-house").count() == 0, f"{w} px: desligado, a lista não fala da casa")
                await open_more(pg, "opcoes", w > 1000)
                sec = pg.locator("#opListaSec")
                await sec.scroll_into_view_if_needed()
                check(not await pg.is_checked("#option-house") and cleaned(await pg.text_content("#option-house-st")) == "A lista mostra o que a casa já tem, pelo InventarIA.", f"{w} px: o Já tem em casa vem desligado")
                await pg.click("#option-house")
                await waits(pg, "() => /no InventarIA\\.$/.test(document.getElementById('option-house-st').textContent) && /^4/.test(document.getElementById('option-house-st').textContent)")
                check(app.saved_config()["repor"]["casa"] is True, f"{w} px: a chave fica guardada, e a frase diz quantos itens há ({n0} pedidos antes)")
                await sec.screenshot(path=f"{SHOTS}/ec-em-casa-opcoes-{w}.png")
                await pg.click('.tabbar [data-view="lista"]' if w < 1000 else '#sidebar [data-lado="lista"]')
                await waits(pg, "() => document.querySelectorAll('#wish .i-house').length === 2")
                rows = [cleaned(x) for x in await pg.locator("#wish .i-house").all_text_contents()]
                check(rows == ["Tem 2, no Escritório. Tirar da lista", "Tem 2, no Escritório e na Garagem (Tesoura Lume e Tesoura de jardim). Tirar da lista"], f"{w} px: quantos há e onde ({rows})")
                await pg.screenshot(path=f"{SHOTS}/ec-em-casa-lista-{w}.png", full_page=True)
                check(await pg.evaluate(OUT_MARK) <= 0, f"{w} px: nada passa da largura")
                # ---- tirar e desfazer
                await pg.locator("#wish .i-house button").first.click()
                await waits(pg, "() => document.querySelectorAll('#wish .item').length === 2")
                await pg.wait_for_timeout(700)
                await pg.click("#toast button:has-text('Desfazer')")
                await waits(pg, "() => document.querySelectorAll('#wish .item').length === 3 && document.querySelectorAll('#wish .i-house').length === 2")
                check(True, f"{w} px: o Tirar da lista tira, e o Desfazer traz de volta com a linha")
                # ---- a lista da escola
                await new_entry(pg)
                await pg.wait_for_timeout(400)
                await pg.click("#text-btn")
                await pg.fill("#fotoTxt", "Lista de material escolar do Davi: fita crepe, 4 cadernos, papel higiênico, tesoura e cola")
                await pg.click("#photo-read")
                await waits(pg, "() => document.querySelectorAll('#photo-items li').length === 5")
                items = [(cleaned(await li.locator("textarea").input_value()), await li.locator("input").is_checked(), [cleaned(x) for x in await li.locator(".photo-note").all_text_contents()])
                         for li in await pg.locator("#photo-items li").all()]
                check(items == [("Fita crepe Lume", False, ["Tem 2, no Escritório (Fita crepe).", "A escola não pode pedir."]), ("Caderno 96 folhas", True, []),
                                ("Papel higiênico", True, ["A escola não pode pedir."]), ("Tesoura", False, []), ("Cola branca", True, [])], f"{w} px: a lista da escola ({items})")
                check("(Lei 12.886/2013)" in await pg.text_content("#photo-msg"), f"{w} px: a lei, uma vez só")
                await pg.locator("#photo-items").scroll_into_view_if_needed()
                await pg.screenshot(path=f"{SHOTS}/ec-em-casa-escola-{w}.png")
                check(not pg.errors, f"{w} px: sem erro na página ({pg.errors})")
                await b.close()
            # ---- pôr um item que a casa já tem: o aviso na hora
            app.api("PUT", "/api/config", {**app.api("GET", "/api/estado")["config"], "lista": ITEM_LIST[1:2], "historico": [], "repor": {"casa": True}})
            b, pg = await page(p, 390, 844, tap=True)
            async with pg.expect_response("**/api/em-casa", timeout=30000):  # o que já estava na lista, antes do item novo
                await pg.goto(app.url)
            await pg.wait_for_timeout(500)
            await pg.evaluate("() => { document.getElementById('new-item').value = 'Fita crepe'; document.getElementById('addForm').requestSubmit(); }")
            await waits(pg, "() => /Fita crepe: tem 2, no Escritório\\./.test(document.getElementById('toast').textContent)")
            check(True, "ao pôr na lista, o aviso de que a casa já tem")
            await b.close()
    inv.closes()
    summary()


asyncio.run(main())
