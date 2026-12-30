# EconomIA: Opções › Lista de compras › Limite do mercado, com a categoria do GerencIA; no Roteiro, embaixo do total, quanto sobra do limite e se a
# compra cabe; quando passa, o Deixar para depois, a começar pelo que ainda dura mais, com a conta na hora, o Tirar da lista e o Desfazer. O GerencIA
# é de mentira; casa inventada.
import asyncio
import json
from datetime import datetime, timedelta, timezone

from playwright.async_api import async_playwright

from base_e2e import CEP, SHOTS, App, open_more, category, check, waits, page, summary, was_saved

TODAY = (datetime.now(timezone.utc) - timedelta(hours=3)).date()
D = lambda n: (TODAY + timedelta(days=n)).isoformat()  # noqa: E731
OFFERS = {"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "categorias": [
    category("mercados", [("merc-solaris", "Mercado Solaris", 0.8)]), category("farmacias", [("farm-aurora", "Farmácia Aurora", 1.2)])],
    "lista": [{"produto": "Café Lume 500 g", "precos": {"merc-solaris": 60}}, {"produto": "Arroz 5 kg", "precos": {"merc-solaris": 30}},
              {"produto": "Queijo", "precos": {"merc-solaris": 45}}, {"produto": "Vitamina C", "precos": {"farm-aurora": 25}}]}
ITEM_LIST = [{"produto": "Café Lume 500 g", "compras": [D(-32), D(-2)]}, {"produto": "Arroz 5 kg", "compras": [D(-40), D(-20)]}, {"produto": "Queijo"}, {"produto": "Vitamina C"}, {"produto": "Abacaxi"}]
OUT_MARK = "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"


def cleaned(t):
    return " ".join((t or "").replace("\xa0", " ").split())


async def main():
    with App({"cep": CEP, "raio_km": 5, "categorias": ["mercados", "farmacias"], "roteiro": {"paradas": 2}, "lista": ITEM_LIST}, fetch=False, before=lambda S: S.write_json(S.OFFERS, OFFERS)) as app:
        until = D(9)
        expense = {"v": 700}

        async def limit(r):
            cfg = app.saved_config().get("repor") or {}
            cs = [{"nome": "Mercado", "gasto": expense["v"], "limite": 800}, {"nome": "Restaurante", "gasto": 10, "limite": 900}]
            x = next((c for c in cs if c["nome"] == cfg.get("limite_cat")), cs[0])
            await r.fulfill(status=200, content_type="application/json", body=json.dumps({"tem": True, "ligado": True, "aviso": "", "ate": until, "categorias": [c["nome"] for c in cs], **x}))
        async with async_playwright() as p:
            for w in (390, 320, 1280):
                app.api("PUT", "/api/config", {**app.api("GET", "/api/estado")["config"], "lista": ITEM_LIST, "historico": [], "repor": {}})
                expense["v"] = 700
                b, pg = await page(p, w, 900 if w > 1000 else 844, tap=w < 1000, dark_tone=w == 320)
                await pg.route("**/api/limite", limit)
                await pg.goto(app.url)
                await pg.wait_for_timeout(1200)
                tab = '.tabbar [data-view="roteiro"]' if w < 1000 else '#sidebar [data-lado="roteiro"]'
                await pg.click(tab)
                check(await pg.locator("#route-limit").count() == 0, f"{w} px: desligado, o Roteiro não fala do limite")
                # ---- a chave, em Opções › Lista de compras
                await open_more(pg, "opcoes", w > 1000)
                sec = pg.locator("#opListaSec")
                await sec.scroll_into_view_if_needed()
                check(not await pg.is_checked("#option-limit") and cleaned(await pg.text_content("#option-limit-st")) == "O Roteiro diz se a compra cabe no Limite por mês do GerencIA."
                      and not await pg.locator("#option-limit-g").is_visible(), f"{w} px: o Limite do mercado vem desligado, sem a categoria")
                await pg.click("#option-limit")
                await waits(pg, "() => !document.getElementById('option-limit-g').hidden")
                ops = [(cleaned(await x.text_content()), await x.get_attribute("aria-pressed")) for x in await pg.locator("#option-limit-cat .pick").all()]
                check(ops == [("Mercado", "true"), ("Restaurante", "false")] and cleaned(await pg.text_content("#option-limit-st")) == "Mercado: R$ 700,00 de R$ 800,00 neste mês.",
                      f"{w} px: ligado, a categoria do mercado já vem marcada ({ops})")
                await sec.screenshot(path=f"{SHOTS}/ec-limite-opcoes-{w}.png")
                await pg.click("#option-limit-cat >> text=Restaurante")
                await waits(pg, "() => document.getElementById('option-limit-st').textContent.startsWith('Restaurante')")
                check(app.saved_config()["repor"]["limite_cat"] == "Restaurante", f"{w} px: a categoria escolhida fica guardada")
                # ---- cabe
                await pg.click(tab)
                await waits(pg, "() => document.getElementById('route-limit')")
                end = f"{until[8:]}/{until[5:7]}"
                check(cleaned(await pg.text_content("#route-limit")) == f"Restaurante: sobram R$ 890,00 do limite até {end}. No mercado, esta lista dá R$ 135,00 e cabe. 1 item sem preço fica fora da conta.",
                      f"{w} px: cabe, sem a farmácia na conta ({cleaned(await pg.text_content('#route-limit'))})")
                await pg.locator("#roteiro").screenshot(path=f"{SHOTS}/ec-limite-cabe-{w}.png")
                # ---- passa
                await open_more(pg, "opcoes", w > 1000)
                await pg.click("#option-limit-cat >> text=Mercado")
                await waits(pg, "() => document.getElementById('option-limit-st').textContent.startsWith('Mercado')")
                await pg.click(tab)
                await waits(pg, "() => document.getElementById('route-later')")
                t = cleaned(await pg.text_content("#route-limit"))
                check(t == f"Passa R$ 35,00 do limite do mêsMercado: sobram R$ 100,00 até {end}. No mercado, esta lista dá R$ 135,00. 1 item sem preço fica fora da conta.Deixar para depois", f"{w} px: passa ({t})")
                await pg.locator("#roteiro").screenshot(path=f"{SHOTS}/ec-limite-passa-{w}.png")
                check(await pg.evaluate(OUT_MARK) <= 0, f"{w} px: nada passa da largura")
                await pg.click("#route-later")
                await pg.wait_for_selector("#purchase-list .purchase-l")
                its = [cleaned(await x.inner_text()) for x in await pg.locator("#purchase-list .purchase-l").all()]
                check(its == ["Café Lume 500 g Dura mais 28 dias R$ 60,00", "Queijo R$ 45,00", "Arroz 5 kg Já acabou R$ 30,00"], f"{w} px: o que ainda dura mais vem primeiro ({its})")
                check(cleaned(await pg.inner_text("#purchase-tot")) == "R$ 135,00 Passa R$ 35,00" and await pg.is_disabled("#dep-end"), f"{w} px: nada marcado")
                await pg.click("#purchase-list .purchase-l >> nth=0")
                check(cleaned(await pg.inner_text("#purchase-tot")) == "R$ 75,00 Cabe no limite", f"{w} px: a conta muda na hora ({cleaned(await pg.inner_text('#purchase-tot'))})")
                await pg.wait_for_timeout(200)
                await pg.screenshot(path=f"{SHOTS}/ec-limite-depois-{w}.png")
                await pg.click("#purchase-list .purchase-l >> nth=0")
                check(await pg.is_disabled("#dep-end"), f"{w} px: o toque de novo desmarca")
                await pg.click("#purchase-list .purchase-l >> nth=0")
                await pg.click("#dep-end")
                await waits(pg, "() => document.getElementById('window').hidden && document.querySelector('#route-limit.route-fits')")
                check(cleaned(await pg.text_content("#toast .toast-m")) == "1 item saiu da lista" and await was_saved(app, lambda c: len(c["lista"]) == 4), f"{w} px: o café saiu, e agora cabe")
                await pg.click("#sel-undo")
                await waits(pg, "() => document.getElementById('route-later')")
                await pg.wait_for_timeout(700)
                back = [i["produto"] for i in app.saved_config()["lista"]]
                check(sorted(back) == sorted(i["produto"] for i in ITEM_LIST), f"{w} px: o Desfazer volta ({back})")
                # ---- o limite já passou
                for v, title, sentence in ((850, "O limite do mês já passou", "Mercado: R$ 50,00 acima"), (800, "O limite do mês já acabou", "Mercado: nada sobra")):
                    expense["v"] = v
                    await pg.reload()
                    await waits(pg, f"() => (document.getElementById('route-limit') || document.body).textContent.includes({json.dumps(title)})")
                    t = cleaned(await pg.text_content("#route-limit"))
                    check(t.startswith(title) and sentence + f" até {end}. No mercado, esta lista dá R$ 135,00." in t, f"{w} px: {title} ({t})")
                check(not pg.errors, f"{w} px: sem erro de JavaScript ({pg.errors})")
                await b.close()
    summary()


asyncio.run(main())
