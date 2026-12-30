# EconomIA 1.164.0: o Espere: costuma baixar (EC-P04), na ficha do item e no selo da lista Resumida, com o Dá para esperar que
# muda na hora com o Comprei hoje; e a EC-P02 (A inflação da sua casa), em Mais › Gráficos, no Relatório e na Ordem dos cartões. O
# servidor é o do app; o histórico de preços é inventado, contado do dia de hoje.
import asyncio
from datetime import date, timedelta

from playwright.async_api import async_playwright

from base_e2e import CEP, SHOTS, App, open_more, category, check, waits, page, summary

COFFEE, MEAT, RICE, MILK, SOAP = "Café Serra Azul 500 g", "Carne moída 1 kg", "Arroz Doce Lar 5 kg", "Leite Boa Vista 1 L", "Sabão em pó Flor do Campo 1,6 kg"
OUT_MARK = "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"


def cleaned(t):
    return " ".join((t or "").replace("\xa0", " ").split())


def before(S):
    today = date.fromisoformat(S.today_br())
    S.write_json(S.OFFERS, {"versao": 2, "gerado_em": S.now(), "categorias": [category("mercados", [("merc-sol", "Mercado Sol", 1.0), ("merc-lua", "Mercado Lua", 2.0)])],
                              "lista": [{"produto": n, "precos": {"merc-sol": v, "merc-lua": v + 2}} for n, v in ((COFFEE, 21.9), (MEAT, 39.9), (RICE, 27.9), (MILK, 5.49), (SOAP, 15.9))]})

    def history_log(name, price, goes_up, write_offs):  # baixas: os começos, em dias atrás; cada uma dura 5 dias
        days = {}
        for n in range(0, 380, 2):
            v = price / (1 + goes_up * n / 365)
            days[(today - timedelta(days=n)).isoformat()] = [round(v * (0.75 if any(c >= n > c - 5 for c in write_offs) else 1), 2), "Mercado Sol"]
        return {"nome": name, "dias": days}
    S.write_json(S.DAY_PRICES, {S.norm(h["nome"]): h for h in (
        history_log(COFFEE, 21.9, 0.2, [203, 161, 119, 77, 35]), history_log(MEAT, 39.9, 0.12, [125, 55]), history_log(RICE, 27.9, 0, []),
        history_log(MILK, 5.49, 0.02, [30]), history_log(SOAP, 21.2, 0, [130, 88, 46, 4]))})


async def main():
    cfg = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "lista": [{"produto": n} for n in (COFFEE, MEAT, RICE, MILK, SOAP)]}
    with App(cfg, fetch=False, before=before) as app:
        today = date.fromisoformat(max(d for d, *_ in app.api("GET", "/api/estado")["precos_dia"]["cafe serra azul 500 g"]))
        rep = [{"id": "r1", "nome": COFFEE, "cada": 30, "unidade": "dia", "desde": today.isoformat()}]
        async with async_playwright() as p:
            for w, dark_tone in ((390, False), (320, True), (1280, False), (1280, True), (390, True)):
                label_text = f"{w}{'-escuro' if dark_tone else ''}"
                purchases = [(today - timedelta(days=n)).isoformat() for n in (50, 20)]
                app.api("PUT", "/api/config", {**app.api("GET", "/api/estado")["config"], "reposicao": rep, "lista": [dict(i, **({"compras": purchases} if i["produto"] == COFFEE else {})) for i in cfg["lista"]]})
                b, pg = await page(p, w, 900 if w > 1000 else 844, tap=w < 1000, dark_tone=dark_tone)
                await pg.goto(app.url)
                await waits(pg, "() => document.querySelectorAll('#wish .i-drop').length === 2")
                li = lambda name: pg.locator("#wish .item", has=pg.locator(".i-prod", has_text=name))  # noqa: B023, E731
                rows = {n: [cleaned(x) for x in await li(n).locator(".i-drop").all_text_contents()] for n in (COFFEE, MEAT, RICE, MILK, SOAP)}
                check(rows == {COFFEE: ["Costuma baixar a cada 6 semanas. A última foi há 5. Dá para esperar."], MEAT: [], RICE: [], MILK: [],
                                 SOAP: ["Está na baixa. Costuma baixar a cada 6 semanas."]}, f"{label_text}: só quem tem três baixas ou mais com ritmo ({rows})")
                measurement = await pg.evaluate("(() => { const s = getComputedStyle(document.querySelector('#wish .i-drop')); return [s.fontSize, s.fontWeight]; })()")
                check(measurement == ["13px", "400"], f"{label_text}: a linha com a medida das outras da ficha ({measurement})")
                await li(COFFEE).scroll_into_view_if_needed()
                await pg.screenshot(path=f"{SHOTS}/ec-baixas-lista-{label_text}.png", full_page=True)
                check(await pg.evaluate(OUT_MARK) <= 0, f"{label_text}: nada passa da largura")
                # ---- a Resumida: o selo, curto
                await pg.click('#vis-list [data-vis="resumida"]')
                await waits(pg, "() => document.querySelectorAll('#wish .item.mini').length === 5")
                badges = [cleaned(x) for x in await pg.locator("#wish .item.mini .chip.seal").all_text_contents()]
                check(sorted(badges) == ["Dá para esperar", "Na baixa"], f"{label_text}: na Resumida, só o selo ({badges})")
                await pg.screenshot(path=f"{SHOTS}/ec-baixas-resumida-{label_text}.png", full_page=True)
                check(await pg.evaluate(OUT_MARK) <= 0, f"{label_text}: a Resumida cabe na largura")
                await pg.click('#vis-list [data-vis="completa"]')
                await waits(pg, "() => document.querySelectorAll('#wish .i-drop').length === 2")
                # ---- os Gráficos: a inflação da casa
                await open_more(pg, "graficos", w > 1000)
                await waits(pg, "() => !!document.querySelector('#gr-body [data-g=\"inflacao\"] svg.chart-figure')")
                g = await pg.evaluate("""() => { const c = document.querySelector('#gr-body [data-g="inflacao"]'), s = c.querySelector('svg.chart-figure');
                  return {tit: c.querySelector('h2').textContent.trim(), frase: c.querySelector('.g-phrase').textContent, sinal: (c.querySelector('.g-sign') || {}).textContent || '', leg: c.querySelector('.g-leg').textContent,
                    pontos: s.querySelectorAll('circle').length, eixo: [...s.querySelectorAll('text[text-anchor=end]')].map((t) => t.textContent), toca: c.querySelectorAll('.g-drawing a, .g-drawing button, .g-drawing [onclick], .g-drawing [tabindex]').length,
                    letra: [...new Set([...s.querySelectorAll('text')].map((t) => Math.round(parseFloat(getComputedStyle(t).fontSize) * t.getScreenCTM().a)))], ic: c.querySelectorAll('.h-ic svg > *').length}; }""")
                check(g["tit"] == "A inflação da sua casa" and g["ic"] == 2 and g["letra"] == [12], f"{label_text}: o cartão ({g['tit']}, {g['letra']})")
                check(cleaned(g["frase"]).startswith("A lista de sempre subiu ") and "em um ano. O que mais puxou: " + COFFEE in cleaned(g["frase"]) and MEAT in g["frase"], f"{label_text}: a frase ({g['frase']})")
                check(g["pontos"] == 13 and all(x.endswith("%") for x in g["eixo"]) and g["toca"] == 0, f"{label_text}: um ponto por mês, em %, e nada se toca no desenho ({g['pontos']}, {g['eixo']})")
                await pg.locator('#gr-body [data-g="inflacao"]').scroll_into_view_if_needed()
                await pg.screenshot(path=f"{SHOTS}/ec-baixas-graficos-{label_text}.png", full_page=True)
                await pg.locator('#gr-body [data-g="inflacao"]').screenshot(path=f"{SHOTS}/ec-baixas-inflacao-{label_text}.png")
                check(await pg.evaluate(OUT_MARK) <= 0, f"{label_text}: os Gráficos cabem na largura")
                order = await pg.evaluate("() => [...document.querySelectorAll('#gr-body > .g-block')].map((x) => x.dataset.g).filter(Boolean)")
                check(order[:5] == ["pago_acima", "economia", "gasto", "inflacao", "reposicao"], f"{label_text}: depois do Gasto ({order})")
                if w == 390 and not dark_tone:
                    await pg.click("#grOrdem")
                    await waits(pg, "() => !!document.querySelector('#window-body [data-mostrar=\"inflacao\"]')")
                    check(True, f"{label_text}: na Ordem dos cartões, com a chave Mostrar")
                    await pg.keyboard.press("Escape")
                    await pg.wait_for_timeout(500)
                    await open_more(pg, "relatorio")
                    await waits(pg, "() => !!document.querySelector('#report-body [data-g=\"inflacao\"] svg.chart-figure')")
                    check(True, f"{label_text}: também no Relatório")
                check(not pg.errors, f"{label_text}: sem erro na página ({pg.errors})")
                await b.close()
            # ---- comprado hoje: dura até a próxima baixa; sem a compra, o Dá para esperar não aparece
            app.api("PUT", "/api/config", {**app.api("GET", "/api/estado")["config"], "reposicao": rep, "lista": cfg["lista"]})
            b, pg = await page(p, 390, 844)
            await pg.goto(app.url)
            await waits(pg, "() => document.querySelectorAll('#wish .i-drop').length === 2")
            row = pg.locator("#wish .item", has=pg.locator(".i-prod", has_text=COFFEE)).locator(".i-drop")
            check(cleaned(await row.text_content()) == "Costuma baixar a cada 6 semanas. A última foi há 5.", "sem saber quando comprou, só o ritmo (o Pôr na lista também recomeça a Reposição de hoje)")
            await pg.evaluate("(n) => [...document.querySelectorAll('#wish .item')].filter((x) => x.querySelector('.i-prod').textContent === n)[0].querySelector('[data-comprei]').click()", COFFEE)
            await waits(pg, "() => /Dá para esperar/.test(document.querySelector('#wish .i-drop').textContent)")
            check(True, "o Comprei hoje: o que há em casa dura até lá, e a linha diz na hora")
            check(not pg.errors, f"sem erro na página ({pg.errors})")
            await b.close()
    summary()


asyncio.run(main())
