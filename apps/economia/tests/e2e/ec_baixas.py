# EconomIA 1.164.0: a ideia aprovada EC-P04 (Espere: costuma baixar), na ficha do item e no selo da lista Resumida, com o Dá para esperar que
# muda na hora com o Comprei hoje; e a EC-P02 (A inflação da sua casa), em Mais › Gráficos, no Relatório e na Ordem dos cartões. O
# servidor é o do app; o histórico de preços é inventado, contado do dia de hoje.
import asyncio
from datetime import date, timedelta

from playwright.async_api import async_playwright

from base_e2e import CEP, SHOTS, App, abrir_mais, categoria, check, espera, pagina, resumo

CAFE, CARNE, ARROZ, LEITE, SABAO = "Café Serra Azul 500 g", "Carne moída 1 kg", "Arroz Doce Lar 5 kg", "Leite Boa Vista 1 L", "Sabão em pó Flor do Campo 1,6 kg"
FORA = "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"


def limpo(t):
    return " ".join((t or "").replace("\xa0", " ").split())


def antes(S):
    hoje = date.fromisoformat(S.hoje_br())
    S.gravar_json(S.OFERTAS, {"versao": 2, "gerado_em": S.agora(), "categorias": [categoria("mercados", [("merc-sol", "Mercado Sol", 1.0), ("merc-lua", "Mercado Lua", 2.0)])],
                              "lista": [{"produto": n, "precos": {"merc-sol": v, "merc-lua": v + 2}} for n, v in ((CAFE, 21.9), (CARNE, 39.9), (ARROZ, 27.9), (LEITE, 5.49), (SABAO, 15.9))]})

    def historico(nome, preco, sobe, baixas):  # baixas: os começos, em dias atrás; cada uma dura 5 dias
        dias = {}
        for n in range(0, 380, 2):
            v = preco / (1 + sobe * n / 365)
            dias[(hoje - timedelta(days=n)).isoformat()] = [round(v * (0.75 if any(c >= n > c - 5 for c in baixas) else 1), 2), "Mercado Sol"]
        return {"nome": nome, "dias": dias}
    S.gravar_json(S.PRECOS_DIA, {S.norm(h["nome"]): h for h in (
        historico(CAFE, 21.9, 0.2, [203, 161, 119, 77, 35]), historico(CARNE, 39.9, 0.12, [125, 55]), historico(ARROZ, 27.9, 0, []),
        historico(LEITE, 5.49, 0.02, [30]), historico(SABAO, 21.2, 0, [130, 88, 46, 4]))})


async def main():
    cfg = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "lista": [{"produto": n} for n in (CAFE, CARNE, ARROZ, LEITE, SABAO)]}
    with App(cfg, buscar=False, antes=antes) as app:
        hoje = date.fromisoformat(max(d for d, *_ in app.api("GET", "/api/estado")["precos_dia"]["cafe serra azul 500 g"]))
        rep = [{"id": "r1", "nome": CAFE, "cada": 30, "unidade": "dia", "desde": hoje.isoformat()}]
        async with async_playwright() as p:
            for w, escuro in ((390, False), (320, True), (1280, False), (1280, True), (390, True)):
                rot = f"{w}{'-escuro' if escuro else ''}"
                compras = [(hoje - timedelta(days=n)).isoformat() for n in (50, 20)]
                app.api("PUT", "/api/config", {**app.api("GET", "/api/estado")["config"], "reposicao": rep, "lista": [dict(i, **({"compras": compras} if i["produto"] == CAFE else {})) for i in cfg["lista"]]})
                b, pg = await pagina(p, w, 900 if w > 1000 else 844, toque=w < 1000, escuro=escuro)
                await pg.goto(app.url)
                await espera(pg, "() => document.querySelectorAll('#wish .i-baixa').length === 2")
                li = lambda nome: pg.locator("#wish .item", has=pg.locator(".i-prod", has_text=nome))  # noqa: B023, E731
                linhas = {n: [limpo(x) for x in await li(n).locator(".i-baixa").all_text_contents()] for n in (CAFE, CARNE, ARROZ, LEITE, SABAO)}
                check(linhas == {CAFE: ["Costuma baixar a cada 6 semanas. A última foi há 5. Dá para esperar."], CARNE: [], ARROZ: [], LEITE: [],
                                 SABAO: ["Está na baixa. Costuma baixar a cada 6 semanas."]}, f"{rot}: só quem tem três baixas ou mais com ritmo ({linhas})")
                medida = await pg.evaluate("(() => { const s = getComputedStyle(document.querySelector('#wish .i-baixa')); return [s.fontSize, s.fontWeight]; })()")
                check(medida == ["13px", "400"], f"{rot}: a linha com a medida das outras da ficha ({medida})")
                await li(CAFE).scroll_into_view_if_needed()
                await pg.screenshot(path=f"{SHOTS}/ec-baixas-lista-{rot}.png", full_page=True)
                check(await pg.evaluate(FORA) <= 0, f"{rot}: nada passa da largura")
                # ---- a Resumida: o selo, curto
                await pg.click('#visLista [data-vis="resumida"]')
                await espera(pg, "() => document.querySelectorAll('#wish .item.mini').length === 5")
                selos = [limpo(x) for x in await pg.locator("#wish .item.mini .chip.selo").all_text_contents()]
                check(sorted(selos) == ["Dá para esperar", "Na baixa"], f"{rot}: na Resumida, só o selo ({selos})")
                await pg.screenshot(path=f"{SHOTS}/ec-baixas-resumida-{rot}.png", full_page=True)
                check(await pg.evaluate(FORA) <= 0, f"{rot}: a Resumida cabe na largura")
                await pg.click('#visLista [data-vis="completa"]')
                await espera(pg, "() => document.querySelectorAll('#wish .i-baixa').length === 2")
                # ---- os Gráficos: a inflação da casa
                await abrir_mais(pg, "graficos", w > 1000)
                await espera(pg, "() => !!document.querySelector('#grCorpo [data-g=\"inflacao\"] svg.graf')")
                g = await pg.evaluate("""() => { const c = document.querySelector('#grCorpo [data-g="inflacao"]'), s = c.querySelector('svg.graf');
                  return {tit: c.querySelector('h2').textContent.trim(), frase: c.querySelector('.g-frase').textContent, sinal: (c.querySelector('.g-sinal') || {}).textContent || '', leg: c.querySelector('.g-leg').textContent,
                    pontos: s.querySelectorAll('circle').length, eixo: [...s.querySelectorAll('text[text-anchor=end]')].map((t) => t.textContent), toca: c.querySelectorAll('.g-desenho a, .g-desenho button, .g-desenho [onclick], .g-desenho [tabindex]').length,
                    letra: [...new Set([...s.querySelectorAll('text')].map((t) => Math.round(parseFloat(getComputedStyle(t).fontSize) * t.getScreenCTM().a)))], ic: c.querySelectorAll('.h-ic svg > *').length}; }""")
                check(g["tit"] == "A inflação da sua casa" and g["ic"] == 2 and g["letra"] == [12], f"{rot}: o cartão ({g['tit']}, {g['letra']})")
                check(limpo(g["frase"]).startswith("A lista de sempre subiu ") and "em um ano. O que mais puxou: " + CAFE in limpo(g["frase"]) and CARNE in g["frase"], f"{rot}: a frase ({g['frase']})")
                check(g["pontos"] == 13 and all(x.endswith("%") for x in g["eixo"]) and g["toca"] == 0, f"{rot}: um ponto por mês, em %, e nada se toca no desenho ({g['pontos']}, {g['eixo']})")
                await pg.locator('#grCorpo [data-g="inflacao"]').scroll_into_view_if_needed()
                await pg.screenshot(path=f"{SHOTS}/ec-baixas-graficos-{rot}.png", full_page=True)
                await pg.locator('#grCorpo [data-g="inflacao"]').screenshot(path=f"{SHOTS}/ec-baixas-inflacao-{rot}.png")
                check(await pg.evaluate(FORA) <= 0, f"{rot}: os Gráficos cabem na largura")
                ordem = await pg.evaluate("() => [...document.querySelectorAll('#grCorpo > .g-bloco')].map((x) => x.dataset.g).filter(Boolean)")
                check(ordem[:5] == ["pago_acima", "economia", "gasto", "inflacao", "reposicao"], f"{rot}: depois do Gasto ({ordem})")
                if w == 390 and not escuro:
                    await pg.click("#grOrdem")
                    await espera(pg, "() => !!document.querySelector('#jnCorpo [data-mostrar=\"inflacao\"]')")
                    check(True, f"{rot}: na Ordem dos cartões, com a chave Mostrar")
                    await pg.keyboard.press("Escape")
                    await pg.wait_for_timeout(500)
                    await abrir_mais(pg, "relatorio")
                    await espera(pg, "() => !!document.querySelector('#relCorpo [data-g=\"inflacao\"] svg.graf')")
                    check(True, f"{rot}: também no Relatório")
                check(not pg.erros, f"{rot}: sem erro na página ({pg.erros})")
                await b.close()
            # ---- comprado hoje: dura até a próxima baixa; sem a compra, o Dá para esperar não aparece
            app.api("PUT", "/api/config", {**app.api("GET", "/api/estado")["config"], "reposicao": rep, "lista": cfg["lista"]})
            b, pg = await pagina(p, 390, 844)
            await pg.goto(app.url)
            await espera(pg, "() => document.querySelectorAll('#wish .i-baixa').length === 2")
            linha = pg.locator("#wish .item", has=pg.locator(".i-prod", has_text=CAFE)).locator(".i-baixa")
            check(limpo(await linha.text_content()) == "Costuma baixar a cada 6 semanas. A última foi há 5.", "sem saber quando comprou, só o ritmo (o Pôr na lista também recomeça a Reposição de hoje)")
            await pg.evaluate("(n) => [...document.querySelectorAll('#wish .item')].filter((x) => x.querySelector('.i-prod').textContent === n)[0].querySelector('[data-comprei]').click()", CAFE)
            await espera(pg, "() => /Dá para esperar/.test(document.querySelector('#wish .i-baixa').textContent)")
            check(True, "o Comprei hoje: o que há em casa dura até lá, e a linha diz na hora")
            check(not pg.erros, f"sem erro na página ({pg.erros})")
            await b.close()
    resumo()


asyncio.run(main())
