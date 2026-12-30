# EconomIA: no item da Minha lista, o bloco Histórico de preços (fechado, o de hoje contra a média; aberto, o gráfico do menor preço de cada dia, com
# o menor, o maior e a média); só no item com dois dias ou mais de preço guardado.
import asyncio
from datetime import date, timedelta

from playwright.async_api import async_playwright

from base_e2e import CEP, App, category, check, page, summary, shot

OFFERS = {"versao": 2, "gerado_em": "2026-11-01T10:00:00-03:00",
           "categorias": [category("mercados", [("merc-mercado-sol", "Mercado Sol", 1.0), ("merc-atacado-norte", "Atacado Norte", 2.0)])],
           "lista": [{"produto": "Arroz 5 kg", "precos": {"merc-mercado-sol": 24.9, "merc-atacado-norte": 22.9}},
                     {"produto": "Feijão preto 1 kg", "precos": {"merc-atacado-norte": 8.9}}]}


def before(S):
    S.write_json(S.OFFERS, OFFERS)  # anota o preço de hoje (Atacado Norte, 22,90)
    h = S.read_json(S.DAY_PRICES, {})
    today = date.fromisoformat(S.today_br())
    h[S.norm("Arroz 5 kg")]["dias"].update({(today - timedelta(days=n)).isoformat(): [v, store] for n, v, store in
                                           ((30, 27.9, "Mercado Sol"), (21, 26.9, "Mercado Sol"), (14, 29.9, "Atacado Norte"), (7, 25.9, "Mercado Sol"), (3, 26.5, "Atacado Norte"), (1, 24.9, "Mercado Sol"))})
    S.write_json(S.DAY_PRICES, h)


async def main():
    cfg = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "lista": [{"produto": "Arroz 5 kg"}, {"produto": "Feijão preto 1 kg"}]}
    with App(cfg, fetch=False, before=before) as app:
        async with async_playwright() as p:
            for w, dark_tone in ((390, True), (320, False)):
                b, pg = await page(p, w, 844, dark_tone=dark_tone)
                await pg.goto(app.url)
                await pg.wait_for_timeout(1200)
                await pg.click('.tabbar [data-view="lista"]')
                await pg.wait_for_timeout(300)
                check(await pg.locator("#wish .i-hist").count() == 1, f"{w}: só o item com dois dias ou mais tem o histórico")
                rice = pg.locator('#wish li.item[data-k="arroz 5 kg"] .i-hist')
                tit = (await rice.locator("summary").inner_text()).strip()
                check(tit == "Histórico de preços · 13% abaixo da média", f"{w}: fechado, o de hoje contra a média ({tit})")
                check(not await rice.locator(".hist-chart").is_visible(), f"{w}: começa fechado")
                await rice.locator("summary").click()
                await pg.wait_for_timeout(250)
                check(await rice.locator(".hist-chart .hist-line").count() == 1 and await rice.locator(".hist-chart").is_visible(), f"{w}: aberto, o gráfico")
                pts = (await rice.locator(".hist-line").get_attribute("points")).split()
                check(len(pts) == 7, f"{w}: um ponto por dia com preço ({len(pts)})")
                txt = " ".join((await rice.locator(".i-size").inner_text()).replace("\xa0", " ").split())
                check("Hoje R$ 22,90 (Atacado Norte) · média R$ 26,41 em 7 dias" in txt, f"{w}: o de hoje e a média ({txt})")
                check("Menor R$ 22,90" in txt and "maior R$ 29,90" in txt, f"{w}: o menor e o maior")
                check("poucos dias" not in txt, f"{w}: com 7 dias, sem o aviso de poucos dias")
                dx = await pg.evaluate("(() => { const s = document.querySelectorAll('.i-hist .hist-dates span'); return Math.round(s[1].getBoundingClientRect().left - s[0].getBoundingClientRect().right); })()")
                check(dx > 100, f"{w}: a primeira data na esquerda e a última na direita ({dx})")
                fits = await pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
                check(fits, f"{w}: nada passa da largura")
                await shot(pg, f"historico-{w}")
                # continua aberto depois de a lista ser pintada de novo
                await pg.click('.tabbar [data-view="ofertas"]')
                await pg.click('.tabbar [data-view="lista"]')
                await pg.wait_for_timeout(300)
                check(await rice.locator(".hist-chart").is_visible(), f"{w}: aberto, continua aberto ao voltar")
                await b.close()
    summary()


asyncio.run(main())
