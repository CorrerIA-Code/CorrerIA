# O TomTom sem nenhuma chave do Google: a linha dele em Integrações (os passos, a chave recusada, a que vale, as consultas do mês e a Hora de sair do
# CronologIA) e a melhor ordem do Roteiro, com o crédito. O serviço é de mentira, com a forma da documentação.
import asyncio
import json
import os
import sys

from playwright.async_api import async_playwright

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from base_e2e import CEP, SHOTS, App, abrir_fontes, abrir_mais, categoria, check, espera, pagina, resumo  # noqa: E402
from test_tomtom import CHAVE, TomTomFalso  # noqa: E402

OFERTAS = {"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "categorias": [
    categoria("mercados", [("aurora", "Mercado Aurora", 1.0, {"lat": -23.509, "lon": -46.65}), ("brisa", "Mercado Brisa", 1.5, {"lat": -23.5, "lon": -46.664})])],
    "lista": [{"produto": "Café Vale 500 g", "precos": {"aurora": 10.0, "brisa": 20.0}}, {"produto": "Arroz Campo 5 kg", "precos": {"aurora": 30.0, "brisa": 20.0}}]}
CFG = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "roteiro": {"paradas": 2}, "lista": [{"produto": "Café Vale 500 g"}, {"produto": "Arroz Campo 5 kg"}]}
falso = []


def t(s):
    return (s or "").replace("\xa0", " ")


def antes(S):
    S.gravar_json(S.OFERTAS, OFERTAS)


async def main():
    with App(CFG, buscar=False, preparar=lambda lojas: falso.append(TomTomFalso(lojas)), antes=antes, servicos=True) as app:
        async with async_playwright() as p:
            b, pg = await pagina(p)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1200)
            await abrir_mais(pg, "integracoes")
            await abrir_fontes(pg, "tomtom")
            linha = pg.locator('#fontes [data-fonte="tomtom"]')
            check(await linha.locator(".agrupar-val").inner_text() == "· Desligado" and await pg.locator("#tSair").is_hidden(), "desligado de início, sem a Hora de sair")
            check(await pg.evaluate("document.getElementById('tComo').open") and await linha.locator("ol.passos li").count() == 3, "sem a chave, os três passos abertos")
            await pg.click("#tSalvar")
            check(await pg.text_content("#tSt") == "Cole a chave do TomTom.", "sem a chave, diz o que falta")
            falso[0].estado = 403
            await pg.fill("#tKey", CHAVE)
            await pg.click("#tSalvar")
            await espera(pg, "() => /recusou a chave/.test(document.getElementById('tSt').textContent)")
            falso[0].estado = None
            await pg.click("#tTestar")
            await espera(pg, "() => /^Pronta/.test(document.getElementById('tSt').textContent)")
            check(t(await pg.text_content("#tLimits")).count("de 18.000") == 2, "as consultas do mês à vista, dos caminhos e dos endereços")
            await pg.click("#opSairT")
            await pg.wait_for_timeout(700)
            check(app.config_salva()["repor"]["sair"] is True, "a Hora de sair ligada só com o TomTom")
            check(CHAVE not in await pg.content(), "a chave não volta para a tela")
            for larg, tema in ((390, "light"), (320, "dark"), (1280, "dark")):
                await pg.set_viewport_size({"width": larg, "height": 900})
                await pg.emulate_media(color_scheme=tema)
                await pg.wait_for_timeout(300)
                check(await pg.evaluate("document.documentElement.scrollWidth - innerWidth") <= 0, f"{larg} px: nada passa da largura")
                await linha.screenshot(path=f"{SHOTS}/ec-tomtom-{larg}.png")
            await pg.set_viewport_size({"width": 390, "height": 844})
            await pg.reload()
            await pg.wait_for_timeout(1200)
            await pg.click('.tabbar [data-view="roteiro"]')
            await espera(pg, "() => /Ordem pelo TomTom/.test(document.getElementById('rotRes').textContent)", 10000)
            texto = t(await pg.text_content("#rotRes"))
            check("Ordem pelo TomTom, de carro: 12,3 km e 34 min, ida e volta. © TomTom" in texto, f"a ordem do TomTom com o crédito ({texto[:200]})")
            check(not pg.erros, f"sem erros na página {pg.erros}")
            check(CHAVE not in json.dumps(app.config_salva()), "a chave fica fora da configuração")
            await b.close()


asyncio.run(main())
resumo()
