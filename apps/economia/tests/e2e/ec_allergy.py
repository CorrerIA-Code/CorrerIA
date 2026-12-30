# EconomIA: Opções › Lista de compras › Alergias da família, com as alergias do CronologIA 1.247.0; na lista, a linha «Tem leite: Davi não pode.» no
# item (pelo nome ou pelo código de barras), o selo na Resumida, o aviso ao pôr um item e a lista colada. O CronologIA, a base e a IA são de mentira;
# casa inventada.
import asyncio
import datetime
import json
import os

from playwright.async_api import async_playwright

from base_e2e import CEP, SHOTS, App, FakeHA, open_more, check, waits, new_entry, page, summary

ITEM_LIST = [{"produto": "Doce Lume 200 g", "ean": "7891000100103"}, {"produto": "Leite integral 1 L"}, {"produto": "Tempero Lume", "ean": "7896004000008"}, {"produto": "Arroz 5 kg"}, {"produto": "Bolo de laranja"}]
OUT_MARK = "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"
MSG = {"itens": [{"produto": "Pão francês", "quantidade": "6"}, {"produto": "Banana"}]}
ALLERGIES = [{"nome": "Davi", "evita": ["leite", "gluten"], "outras": []}, {"nome": "Ana", "evita": ["lactose"], "outras": ["kiwi"]}]


def cleaned(t):
    return " ".join((t or "").replace("\xa0", " ").split())


async def main():
    ha = FakeHA()
    ha.task_ai("ai_task.claude", "Claude")
    ha.ai_answers("foto ou mensagem", MSG)
    file = {}

    def before(S):
        folder = os.path.join(S.SHARE_HOME, "cronologia")
        os.makedirs(folder, exist_ok=True)
        file["cr"] = os.path.join(folder, "integracao.json")
        writes([])
        today = datetime.date.today().isoformat()
        with open(os.path.join(S.DATA, "alergenos.json"), "w", encoding="utf-8") as f:  # o que a base já disse
            json.dump({"7891000100103": {"em": today, "p": {"tem": ["en:milk"], "tracos": ["en:gluten"], "txt": "", "sem": [], "comida": True}}, "7896004000008": {"em": today, "p": {}}}, f)

    def writes(allergies):
        with open(file["cr"], "w", encoding="utf-8") as f:
            json.dump({"app": "CronologIA", "alergias": allergies}, f)
    with App({"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "lista": ITEM_LIST}, fetch=False, before=before, ha=ha) as app:
        async with async_playwright() as p:
            for w in (390, 320, 1280):
                writes([])
                app.api("PUT", "/api/config", {**app.api("GET", "/api/estado")["config"], "lista": ITEM_LIST, "historico": [], "repor": {}})
                b, pg = await page(p, w, 900 if w > 1000 else 844, tap=w < 1000, dark_tone=w == 320)
                await pg.goto(app.url)
                await pg.wait_for_timeout(1200)
                check(await pg.locator(".i-allergy").count() == 0, f"{w} px: desligado, a lista não fala de alergia")
                await open_more(pg, "opcoes", w > 1000)
                sec = pg.locator("#opListaSec")
                await sec.scroll_into_view_if_needed()
                check(not await pg.is_checked("#option-allergy") and cleaned(await pg.text_content("#option-allergy-st")) == "A lista avisa quando alguém não pode comer o produto.", f"{w} px: vem desligado")
                await pg.click("#option-allergy")
                await waits(pg, "() => /Marque as alergias no CronologIA: Mais › Família/.test(document.getElementById('option-allergy-st').textContent)")
                check(app.saved_config()["repor"]["alergia"] is True, f"{w} px: sem ninguém marcado, diz onde marcar")
                writes(ALLERGIES)
                await pg.reload()
                await pg.wait_for_timeout(1200)
                await open_more(pg, "opcoes", w > 1000)
                await waits(pg, "() => /^De Davi e Ana\\. Sem aviso não quer dizer que pode: leia o rótulo\\.$/.test(document.getElementById('option-allergy-st').textContent)")
                await sec.scroll_into_view_if_needed()
                await sec.screenshot(path=f"{SHOTS}/ec-alergia-opcoes-{w}.png")
                await pg.click('.tabbar [data-view="lista"]' if w < 1000 else '#sidebar [data-lado="lista"]')
                await waits(pg, "() => document.querySelectorAll('#wish .i-allergy').length === 4")
                rows = [cleaned(x) for x in await pg.locator("#wish .i-allergy").all_text_contents()]
                check(sorted(rows) == sorted(["Tem leite: Davi não pode. Tem lactose: Ana não pode. Pode ter traços de glúten: Davi não pode.", "Tem leite: Davi não pode. Tem lactose: Ana não pode.",
                                                "Leia o rótulo por causa de Davi e Ana.", "Costuma ter leite e glúten. Leia o rótulo por causa de Davi e Ana."]), f"{w} px: pelo código, pelo nome, sem saber e o que costuma ter ({rows})")
                await pg.screenshot(path=f"{SHOTS}/ec-alergia-lista-{w}.png", full_page=True)
                check(await pg.evaluate(OUT_MARK) <= 0, f"{w} px: nada passa da largura")
                # ---- a Resumida
                res = pg.locator("button:visible", has_text="Resumida").first
                if await res.count():
                    await res.click()
                    await pg.wait_for_timeout(400)
                    badges = [cleaned(x) for x in await pg.locator("#wish .chip.allergy").all_text_contents()]
                    check(sorted(badges) == ["Leia o rótulo", "Leia o rótulo", "Tem leite", "Tem leite"], f"{w} px: o selo na Resumida ({badges})")
                    await pg.screenshot(path=f"{SHOTS}/ec-alergia-resumida-{w}.png")
                    check(await pg.evaluate(OUT_MARK) <= 0, f"{w} px: a Resumida cabe na largura")
                # ---- a mensagem colada
                await new_entry(pg)
                await pg.wait_for_timeout(400)
                await pg.click("#text-btn")
                await pg.fill("#fotoTxt", "6 pães e banana")
                await pg.click("#photo-read")
                await waits(pg, "() => document.querySelectorAll('#photo-items li').length === 2")
                notes_list = [cleaned(x) for x in await pg.locator("#photo-items .photo-note").all_text_contents()]
                check(notes_list == ["Tem glúten: Davi não pode."], f"{w} px: a lista colada avisa antes de adicionar ({notes_list})")
                check(not pg.errors, f"{w} px: sem erro na página ({pg.errors})")
                await b.close()
            # ---- pôr um item: o aviso na hora
            app.api("PUT", "/api/config", {**app.api("GET", "/api/estado")["config"], "lista": ITEM_LIST[3:4], "historico": [], "repor": {"alergia": True}})
            b, pg = await page(p, 390, 844, tap=True)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1500)
            await pg.evaluate("() => { document.getElementById('new-item').value = 'Queijo prato'; document.getElementById('addForm').requestSubmit(); }")
            await waits(pg, "() => /Queijo prato: tem leite: Davi não pode\\./.test(document.getElementById('toast').textContent)")
            check(True, "ao pôr na lista, o aviso")
            # A gravação que demora mais que a resposta das alergias não cobre o aviso
            async def slowly(route):
                if route.request.method == "PUT":
                    await asyncio.sleep(1.2)
                await route.continue_()
            await pg.route("**/api/config", slowly)
            await pg.evaluate("() => { document.getElementById('new-item').value = 'Requeijão'; document.getElementById('addForm').requestSubmit(); }")
            await waits(pg, "() => /Requeijão: tem leite/.test(document.getElementById('toast').textContent)")
            await pg.wait_for_timeout(1500)
            check("Requeijão: tem leite: Davi não pode." in await pg.text_content("#toast"), "gravando devagar, o aviso da alergia é o que fica")
            await b.close()
    summary()


asyncio.run(main())
