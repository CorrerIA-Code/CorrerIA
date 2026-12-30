# EconomIA: os preços dos postos da cidade pela pesquisa semanal da ANP. A tela Mais › Combustíveis, um cartão por combustível (a média e os postos
# mais baratos), o Procurar e o Abrir tudo no alto, o cartão Pesquisa da ANP com o Atualizar e, em Configurações › Opções › Combustíveis, os que
# aparecem. Cidade, postos e preços inventados; nada é baixado (em dia).
import asyncio
from datetime import date, timedelta

from playwright.async_api import async_playwright

from base_e2e import CEP, App, open_more, check, waits, page, summary, shot

DAY = date.today() - timedelta(days=5)  # recente: o preço velho leva um aviso
ROWS = [{"posto": "Posto Da Ana Ltda", "bairro": "Centro", "rua": "Rua Das Flores 10", "bandeira": "Branca", "produto": "gasolina", "data": DAY.isoformat(), "preco": 5.99},
          {"posto": "Posto Do Beto Comércio De Combustíveis Ltda", "bairro": "Estação", "rua": "Rua Do Sol 20", "bandeira": "Branca", "produto": "gasolina", "data": DAY.isoformat(), "preco": 6.19},
          {"posto": "Posto Da Ana Ltda", "bairro": "Centro", "rua": "Rua Das Flores 10", "bandeira": "Branca", "produto": "etanol", "data": DAY.isoformat(), "preco": 4.19}]


# Os postos seguem a distância do Onde (5 km aqui); o mapa dos postos já guardado para ela
GAS_STATIONS = [{"nome": "Posto da Ana", "operador": "", "rua": "Rua das Flores", "numero": "10", "cidade": "Exemplópolis", "km": 1.2},
          {"nome": "Posto do Beto", "operador": "", "rua": "Rua do Sol", "numero": "20", "cidade": "Exemplópolis", "km": 3.4}]


HOME = {"cep": CEP.replace("-", ""), "cidade": "Exemplópolis", "uf": "EX"}  # A cidade guardada só vale para o CEP salvo


def before(S):
    S.write_json(S.FLYERS, {"_cep": HOME})
    S.write_json(S.FUEL, {"cidade": "Exemplópolis", "uf": "EX", "buscado_em": S.now(), "linhas": ROWS})
    S.write_json(S.MAP_GAS_STATIONS, {"em": S.now(), "raio_km": 5, "postos": GAS_STATIONS, "cidades": []})


def empty(S):
    S.write_json(S.FLYERS, {"_cep": HOME})


CARDS = "[...document.querySelectorAll('#fuel-body > section h2')].map((h) => h.textContent.trim())"


async def main():
    cfg = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "lista": []}
    async with async_playwright() as p:
        with App(cfg, fetch=False, before=before) as app:
            for w, dark_tone in ((390, False), (320, True), (1280, False)):
                pc = w >= 1000
                b, pg = await page(p, w, 900 if pc else 844, dark_tone=dark_tone, tap=not pc)
                await pg.goto(app.url)
                await pg.wait_for_timeout(1000)
                await open_more(pg, "combustivel", computer=pc)
                await pg.wait_for_selector("#fuel-body .fuel-card")
                check(await pg.text_content("#screenTitle") == "Combustíveis", f"{w}: a tela Combustíveis")
                check(await pg.evaluate(CARDS) == ["Gasolina", "Etanol", "Pesquisa da ANP"], f"{w}: um cartão por combustível e o da ANP")
                gas = (await pg.locator('.fuel-card[data-produto="gasolina"]').inner_text()).replace("\u00a0", " ")  # o R$ do Intl vem com o espaço fixo
                check(f"Média de R$ 6,09 em 2 postos, coleta de {DAY:%d/%m}." in gas and "R$ 5,99" in gas and "Posto Da Ana Ltda" in gas and "Centro · Rua Das Flores 10" in gas,
                      f"{w}: a gasolina com a média e os postos ({gas})")
                # O Mapa de cada posto, pelo nome e o endereço
                map_data = await pg.evaluate("""() => [...document.querySelectorAll('.fuel-card[data-produto="gasolina"] .fuel-p')].map((p) => { const a = p.querySelector('a.map-a');
                    return a && [decodeURIComponent(a.getAttribute('href').split('query=')[1]), a.target, a.getAttribute('aria-label'), a.textContent.trim()]; })""")
                check(map_data == [["Posto Da Ana Ltda, Rua Das Flores 10, Centro, Exemplópolis, EX", "_blank", "Abrir Posto Da Ana Ltda no mapa", "Mapa"],
                               ["Posto Do Beto Comércio De Combustíveis Ltda, Rua Do Sol 20, Estação, Exemplópolis, EX", "_blank", "Abrir Posto Do Beto Comércio De Combustíveis Ltda no mapa", "Mapa"]]
                      and (await pg.locator(".fuel-card a.map-a").first.get_attribute("href")).startswith("https://www.google.com/maps/search/?api=1&query="), f"{w}: o Mapa de cada posto ({map_data})")
                hint = (await pg.locator("#fuel-hint").inner_text()).strip()
                check(hint == "Postos a até 5 km de casa na pesquisa semanal da ANP. Nem todo posto entra toda semana.", f"{w}: de onde vem, pela distância do Onde ({hint})")
                check(await pg.locator('#fuel-hint a.site').get_attribute("href") == "https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/serie-historica-de-precos-de-combustiveis", f"{w}: a ANP é um link")
                bt = pg.locator("#fuel-search-button")
                check((await bt.inner_text()).strip() == "Atualizar" and await bt.locator("svg").count() == 1, f"{w}: o Atualizar com ícone")
                check(round((await bt.bounding_box())["height"]) == 50, f"{w}: o botão com 50 px")
                # o Procurar e o Abrir tudo no alto, na mesma linha
                row = await pg.evaluate("""() => ['fuel-search', 'fuel-fold-all'].map((id) => { const r = document.getElementById(id).getBoundingClientRect(); return [Math.round(r.top + r.height / 2), r.width > 0]; })""")
                check(row[1][1] and abs(row[0][0] - row[1][0]) <= 4, f"{w}: o Procurar e o Fechar tudo na mesma linha ({row})")
                if pc:
                    pos = await pg.evaluate("[...document.querySelectorAll('#fuel-body > section')].map((s) => { const r = s.getBoundingClientRect(); return [Math.round(r.top), Math.round(r.height)]; })")
                    check(pos[0][0] == pos[1][0] and pos[0][1] == pos[1][1] and pos[2][0] > pos[0][0], f"{w}: dois por linha, da mesma altura, e o da ANP embaixo ({pos})")
                check(not await pg.evaluate("document.documentElement.scrollWidth > innerWidth"), f"{w}: nada passa da largura")
                await shot(pg, f"combustivel-{w}")
                await pg.fill("#fuel-search", "estação")
                check(await pg.evaluate(CARDS) == ["Gasolina", "Pesquisa da ANP"] and "Posto Do Beto" in await pg.inner_text("#fuel-body") and "Posto Da Ana" not in await pg.inner_text("#fuel-body"),
                      f"{w}: o Procurar acha pelo bairro, sem acento")
                if pc:  # A seta para baixo do Procurar vai ao posto achado
                    await pg.keyboard.press("ArrowDown")
                    check("Posto Do Beto" in await pg.evaluate("(document.activeElement.closest('#fuel-body li') || {textContent: ''}).textContent"), f"{w}: a seta para baixo vai ao posto achado")
                await pg.fill("#fuel-search", "nada disso")
                check(await pg.locator("#fuel-nothing").is_visible(), f"{w}: nada casa: o aviso")
                await pg.fill("#fuel-search", "")
                await pg.click("#fuel-fold-all")
                check(await pg.locator("#fuel-body .fuel-card.folded").count() == 2, f"{w}: o Fechar tudo fecha os cartões")
                await pg.click("#fuel-fold-all")
                await bt.click()
                await pg.wait_for_timeout(600)
                check(await pg.locator("#fuel-body .fuel-card").count() == 2, f"{w}: em dia, o Atualizar não muda nada")
                check(not pg.errors, f"{w}: sem erros na página {pg.errors}")
                await b.close()
            # Configurações › Opções › Combustíveis: só a gasolina
            b, pg = await page(p, 390, 844)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1000)
            await open_more(pg, "opcoes")
            picks = await pg.evaluate("[...document.querySelectorAll('#option-fuel .pick')].map((x) => [x.dataset.v, x.getAttribute('aria-pressed')])")
            check(len(picks) == 6 and all(x[1] == "true" for x in picks), f"de início, todos ({picks})")
            for v in ("gasolina aditivada", "etanol", "diesel", "diesel s10", "gnv"):
                await pg.click(f'#option-fuel .pick[data-v="{v}"]')
            await waits(pg, "() => document.querySelectorAll('#option-fuel .pick[aria-pressed=\"true\"]').length === 1")
            await pg.click('#option-fuel .pick[data-v="gasolina"]')
            check(await pg.text_content("#toast") == "Deixe pelo menos um combustível.", "o último não sai")
            await pg.wait_for_timeout(500)
            check(app.saved_config().get("combustiveis") == ["gasolina"], f"guardado ({app.saved_config().get('combustiveis')})")
            # O Buscar o preço a cada, embaixo dos combustíveis (a distância é a do Onde)
            each = await pg.evaluate("[...document.querySelectorAll('#option-fuel-every .pick')].map((x) => [x.textContent.trim(), x.getAttribute('aria-pressed')])")
            check([x[0] for x in each] == ["Nunca", "7 dias", "15 dias", "30 dias", "Outro"] and each[0][1] == "true", f"o Buscar o preço a cada, de início Nunca ({each})")
            check(await pg.locator("#opCombRaio").count() == 0, "sem a Distância dos postos de antes")
            lbl = await pg.evaluate("(() => { const l = document.getElementById('lbl-fuel-every'), s = getComputedStyle(l); return [l.textContent.trim(), s.fontSize, s.fontWeight, l.querySelectorAll('svg').length]; })()")
            check(lbl == ["Buscar o preço a cada", "14px", "500", 1], f"o título do campo, com o ícone ({lbl})")
            await pg.click('#option-fuel-every .pick[data-v="15"]')
            await waits(pg, "() => document.querySelector('#option-fuel-every .pick[data-v=\"15\"]').getAttribute('aria-pressed') === 'true'")
            await pg.wait_for_timeout(500)
            check(app.saved_config().get("comb_cada") == 15, f"o prazo guardado ({app.saved_config().get('comb_cada')})")
            # Até quanto o etanol compensa no carro da casa: vazio, o 70%
            ethanol = pg.locator("#option-ethanol")
            check([await ethanol.input_value(), await ethanol.get_attribute("placeholder")] == ["", "70"], "sem o número da pessoa, o campo mostra o 70")
            for typed, saved in (("7a4", 74), ("20", 74), ("", None)):
                await ethanol.fill(typed)
                await ethanol.blur()
                await pg.wait_for_timeout(500)
                check(app.saved_config().get("etanol_ate") == saved, f"«{typed}» guarda {saved} ({app.saved_config().get('etanol_ate')})")
            await open_more(pg, "combustivel")
            await pg.wait_for_selector("#fuel-body .fuel-card")
            check(await pg.evaluate(CARDS) == ["Gasolina", "Pesquisa da ANP"], "na tela, só a gasolina")
            # A distância nova no Onde, sem o mapa dela: a cidade toda, com o aviso
            await open_more(pg, "casa")
            await pg.click('#raio .pick[data-v="2"]')
            await pg.wait_for_timeout(500)
            check(app.saved_config().get("raio_km") == 2, f"a distância nova guardada ({app.saved_config().get('raio_km')})")
            await open_more(pg, "combustivel")
            await pg.wait_for_selector("#fuel-body .fuel-card")
            try:
                await pg.wait_for_function("() => !document.getElementById('fuel-hint').textContent.includes('5 km')", timeout=5000)
            except Exception:  # noqa: BLE001  (o check diz o que ficou)
                pass
            hint = (await pg.locator("#fuel-hint").inner_text()).strip()
            check(hint.endswith("Toque em Atualizar para ver só os de até 2 km."), f"sem o mapa da distância nova, a cidade toda, com o aviso ({hint})")
            # Os Postos de combustível no Onde
            await open_more(pg, "casa")
            gas_stations = pg.locator('#catsCfg .pick[data-v="postos"]')
            kinds = app.saved_config().get("categorias")
            check(await gas_stations.get_attribute("aria-pressed") == "true" and (await gas_stations.inner_text()).strip() == "Postos de combustível", "os Postos no Onde, de início ligados")
            await gas_stations.click()
            await pg.wait_for_timeout(500)
            check(app.saved_config().get("postos") is False and app.saved_config().get("categorias") == kinds, f"desligados, sem mexer nos tipos ({app.saved_config().get('postos')}, {app.saved_config().get('categorias')} e {kinds})")
            check(await pg.evaluate("document.getElementById('menu-fuel').parentNode.hidden && document.getElementById('opCombSec').hidden"), "sem o Combustíveis no Mais e nas Opções")
            await gas_stations.click()
            await pg.wait_for_timeout(500)
            check(app.saved_config().get("postos") is True and not await pg.evaluate("document.getElementById('menu-fuel').parentNode.hidden"), "ligados de novo")
            check(not pg.errors, f"sem erros na página {pg.errors}")
            await b.close()
        with App(cfg, fetch=False, before=empty) as app:
            b, pg = await page(p, 390, 844)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1000)
            await open_more(pg, "combustivel")
            await pg.wait_for_selector("#fuel-search-button")
            check((await pg.locator("#fuel-search-button").inner_text()).strip() == "Ver preços dos postos", "sem nada guardado: Ver preços dos postos")
            check((await pg.locator("#fuel-hint").inner_text()).strip() == "Os preços dos postos da cidade, pela pesquisa semanal da ANP.", "o texto de antes de buscar")
            check(await pg.locator("#fuel-body .fuel-card").count() == 0 and await pg.locator("#fuel-line").is_hidden(), "nenhum cartão, sem o Procurar")
            await b.close()
    summary()


asyncio.run(main())
