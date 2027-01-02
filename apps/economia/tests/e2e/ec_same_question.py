# EconomIA: «Já há Leite integral 1 L. É o mesmo?» embaixo do nome no Novo item, na lista lida da foto e em cima da lista, com É o mesmo e São dois. A IA é de
# mentira; casa inventada.
import asyncio

from playwright.async_api import async_playwright

from base_e2e import CEP, App, FakeHA, check, new_entry, page, shot, summary, waits

ITEMS = [{"produto": "Leite integral 1 L"}, {"produto": "Vitamina D"}, {"produto": "Pão francês", "compras": ["2026-10-01"]}, {"produto": "Pão", "parecido_com": "Pão francês", "origem": "ha"}]
READ = {"itens": [{"produto": "Leite", "quantidade": "2"}, {"produto": "Vitamina C"}]}
OUT_MARK = "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"


def cleaned(t):
    return " ".join((t or "").split())


async def main():
    ha = FakeHA()
    ha.task_ai("ai_task.claude", "Claude")
    ha.ai_answers("foto ou mensagem", READ)
    with App({"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "lista": ITEMS}, fetch=False, ha=ha) as app:
        names = lambda: [i["produto"] for i in app.api("GET", "/api/estado")["config"]["lista"]]  # noqa: E731
        async with async_playwright() as p:
            for w in (390, 320, 1280):
                app.api("PUT", "/api/config", {**app.api("GET", "/api/estado")["config"], "lista": ITEMS, "historico": []})
                b, pg = await page(p, w, 900 if w > 1000 else 844, tap=w < 1000, dark_tone=w == 320)
                await pg.goto(app.url + "#lista")
                ask = pg.locator("#list-same .same-ask")
                await ask.first.wait_for()
                check(cleaned(await ask.locator("p").inner_text()) == "Pão entrou na lista. Já há Pão francês. É o mesmo?", f"{w} px: o que chegou do Home Assistant pergunta em cima da lista")
                check(await pg.evaluate(OUT_MARK) <= 0, f"{w} px: nada passa da largura da tela")
                await shot(pg, f"same-list-{w}")
                await ask.get_by_role("button", name="É o mesmo").click()
                await waits(pg, "() => document.getElementById('list-same').hidden")
                await pg.wait_for_timeout(700)
                check(names() == ["Leite integral 1 L", "Vitamina D", "Pão francês"], f"{w} px: É o mesmo deixa um só: {names()}")
                # o Novo item
                await new_entry(pg)
                await pg.fill("#new-item", "Vitamina C")
                await pg.wait_for_timeout(500)
                check(await pg.locator("#new-same").is_hidden(), f"{w} px: a Vitamina C não é a D: nenhuma pergunta")
                await pg.fill("#new-item", "Leite")
                await pg.locator("#new-same .same-ask").wait_for()
                check(cleaned(await pg.locator("#new-same p").inner_text()) == "Já há Leite integral 1 L. É o mesmo?", f"{w} px: a pergunta embaixo do nome")
                await pg.click("#addOk")
                await pg.wait_for_timeout(400)
                check(await pg.locator("#new-same").is_visible() and len(names()) == 3, f"{w} px: sem resposta, nada entra")
                await shot(pg, f"same-new-{w}")
                await pg.locator("#new-same").get_by_role("button", name="São dois").click()
                await pg.wait_for_timeout(900)
                check(names()[-1] == "Leite" and await pg.locator("#list-same").is_hidden(), f"{w} px: São dois põe o outro, e a lista não pergunta de novo: {names()}")
                await new_entry(pg)
                await pg.fill("#new-item", "Pães")
                await pg.locator("#new-same").get_by_role("button", name="É o mesmo").click()
                await pg.wait_for_timeout(700)
                check(len(names()) == 4 and await pg.locator("#addArea").is_hidden(), f"{w} px: É o mesmo fecha a janela e não põe outro")
                # a foto ou a mensagem
                app.api("PUT", "/api/config", {**app.api("GET", "/api/estado")["config"], "lista": ITEMS[:2]})
                await pg.reload()
                await new_entry(pg)
                await pg.click("#text-btn")
                await pg.fill("#fotoTxt", "leite e vitamina c")
                await pg.click("#photo-read")
                await pg.locator("#photo-items .same-ask").first.wait_for(timeout=20000)
                check(await pg.locator("#photo-items .same-ask").count() == 1, f"{w} px: só o leite pergunta")
                await pg.click("#photo-add")
                check("Responda É o mesmo ou São dois" in await pg.locator("#photo-msg").inner_text() and len(names()) == 2, f"{w} px: antes da resposta, a leitura não entra")
                check(await pg.evaluate(OUT_MARK) <= 0, f"{w} px: a pergunta da leitura cabe")
                await shot(pg, f"same-photo-{w}")
                await pg.locator("#photo-items .same-ask").get_by_role("button", name="É o mesmo").click()
                check(await pg.locator("#photo-items .chip").count() == 1, f"{w} px: É o mesmo vira Já na lista")
                await pg.click("#photo-add")
                await pg.wait_for_timeout(900)
                check(names() == ["Leite integral 1 L", "Vitamina D", "Vitamina C"], f"{w} px: entrou só o que faltava: {names()}")
                await b.close()
    summary()


asyncio.run(main())
