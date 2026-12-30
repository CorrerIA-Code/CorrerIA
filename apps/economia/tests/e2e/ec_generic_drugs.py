# EconomIA: Opções › Lista de compras › O mesmo remédio, mais barato baixa a tabela da Anvisa (de mentira, fake_cmed.py); no remédio da lista,
# quantos genéricos há, o mais barato que as farmácias mostraram e o preço máximo por lei, com o preço acima dele em vermelho; o Procurar genéricos
# abre as opções do genérico, e escolher uma troca o item. Laboratórios, lojas e preços inventados; o servidor é o do app.
import asyncio
import os
import re
from datetime import date

from playwright.async_api import async_playwright

from base_e2e import CEP, SHOTS, App, open_more, category, check, waits, page, summary, was_saved
from fake_cmed import Anvisa, code_id
from fake_tables import bundled

COZA, LOSA, DIPI, RICE = "Cozalume 50 mg 30 comprimidos", "Losartana 50 mg", "Dipirona gotas 500 mg/ml 20 ml", "Arroz 5 kg"
GENERIC = "Losartana Potássica 50 mg Genérico Lume 30 comprimidos"
ITEM_LIST = [{"produto": COZA}, {"produto": LOSA, "ean": code_id(10)}, {"produto": DIPI}, {"produto": RICE}]
OUT_MARK = "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"
DAY = "/".join(reversed(bundled("medicine-icms")["updated"].split("-")))
RECIPE = "Com receita, a troca é com o farmacêutico ou o médico."


def cleaned(t):
    return " ".join((t or "").replace("\xa0", " ").split())


def before(S):
    S._store_cep(S.cep_digits(CEP), {"cep": CEP, "rua": "", "bairro": "", "cidade": "Exemplópolis", "uf": "ES"})
    S.write_json(S.OFFERS, {"versao": 2, "gerado_em": S.now(), "categorias": [category("farmacias", [("farm-sol", "Drogaria Sol", 1.0), ("farm-lua", "Farmácia Lua", 2.0)])],
                              "lista": [{"produto": COZA, "precos": {"farm-sol": 72.5, "farm-lua": 81.9}}, {"produto": LOSA, "precos": {"farm-sol": 36.9}}]})
    S.store_brands("Losartana 50 mg 30 comprimidos", {"item": "Losartana 50 mg 30 comprimidos", "em": S.now(), "parecido": False, "lojas": ["Farmácia Lua"], "fotos": {}, "linhas": [
        {"chave": "gen1", "nome": GENERIC, "marca": "Lume", "preco": 12.4, "loja": "Farmácia Lua", "ean": "", "lojas": [{"loja": "Farmácia Lua", "preco": 12.4, "link": "", "cat": "farmacias", "site": "https://lua.exemplo"}]},
        {"chave": "coza", "nome": "Cozalume 50 mg 60 comprimidos", "marca": "Cozalume", "preco": 9.9, "loja": "Farmácia Lua", "ean": "", "lojas": [{"loja": "Farmácia Lua", "preco": 9.9, "link": "", "cat": "farmacias", "site": "https://lua.exemplo"}]}]})


async def main():
    with Anvisa() as anvisa, App({"cep": CEP, "raio_km": 5, "categorias": ["farmacias"], "lista": ITEM_LIST}, fetch=False, before=before, env={"OFERTAS_CMED": anvisa.page}) as app:
        anvisa.version = f"{date.today():%Y%m%d}_112947124"  # com mais de 60 dias, a frase diz também o dia da tabela
        offers = app.saved_offers()
        async with async_playwright() as p:
            for w, dark_tone in ((390, False), (320, True), (1280, False), (390, True), (1280, True)):
                label_text, side = f"{w}{'-escuro' if dark_tone else ''}", w > 1000
                app.S.write_json(app.S.OFFERS, offers)
                app.api("PUT", "/api/config", {**app.api("GET", "/api/estado")["config"], "lista": ITEM_LIST, "historico": [], "repor": {}})
                requests = len(anvisa.requests)
                b, pg = await page(p, w, 900 if side else 844, tap=not side, dark_tone=dark_tone)
                await pg.goto(app.url)
                await waits(pg, "() => document.querySelectorAll('#wish .item').length === 4")
                await pg.wait_for_timeout(600)
                check(await pg.locator(".i-gen, .i-max").count() == 0 and len(anvisa.requests) == requests, f"{label_text}: desligado, nada na lista e nada na internet")
                await open_more(pg, "opcoes", side)
                sec = pg.locator("#opListaSec")
                await sec.scroll_into_view_if_needed()
                check(not await pg.is_checked("#option-generic") and cleaned(await pg.text_content("#option-generic-st")) == "Os genéricos do remédio da lista e o preço máximo por lei, pela tabela da Anvisa.", f"{label_text}: vem desligado")
                check(await pg.evaluate("() => !!document.querySelector('label[for=option-generic]').closest('.set-row').querySelector('svg')"), f"{label_text}: a chave com o ícone, como as outras")
                await pg.click("#option-generic")
                await waits(pg, f"() => document.getElementById('option-generic-st').textContent.startsWith('Tabela da Anvisa de {date.today():%d/%m/%Y}, com o preço máximo de ES.')", 60000)
                check(await was_saved(app, lambda c: c["repor"].get("generico") is True), f"{label_text}: baixou a tabela e diz de quando ela é")
                # ---- o ICMS do estado: o da tabela, ou um dos que a planilha tem
                check(cleaned(await pg.text_content("#option-icms-st")) == f"Muda o preço máximo por lei. Na tabela de {DAY}, é 17%." and await pg.input_value("#option-icms") == "", f"{label_text}: o ICMS da tabela, com o dia dela")
                options = [cleaned(x) for x in await pg.locator("#option-icms option").all_text_contents()]
                check(options[0] == "O da tabela" and {"12%", "17%", "20,5%", "23%"} <= set(options), f"{label_text}: só os que a planilha tem ({options})")
                box = await pg.evaluate("() => { const s = document.getElementById('option-icms'), r = s.getBoundingClientRect(), c = s.closest('.sub-box').getBoundingClientRect(); return [Math.round(r.height), r.left >= c.left && r.right <= c.right]; }")
                check(box == [50, True], f"{label_text}: a caixa com 50 px, dentro do quadro ({box})")
                await sec.screenshot(path=f"{SHOTS}/ec-genericos-opcoes-{label_text}.png")
                await pg.select_option("#option-icms", "22")
                check(await was_saved(app, lambda c: c["repor"].get("icms") == "22"), f"{label_text}: o ICMS escolhido fica guardado")
                await waits(pg, "() => document.getElementById('wish').textContent.includes('83,20')")
                await pg.select_option("#option-icms", "")
                check(await was_saved(app, lambda c: "icms" not in c["repor"]), f"{label_text}: O da tabela tira o escolhido")
                await waits(pg, "() => document.getElementById('wish').textContent.includes('78,20')")
                await pg.click('#sidebar [data-lado="lista"]' if side else '.tabbar [data-view="lista"]')
                await waits(pg, "() => document.querySelectorAll('#wish .i-gen').length === 3")
                li = lambda name: pg.locator("#wish .item", has=pg.locator(".i-prod", has_text=name))  # noqa: B023, E731
                rows = {n: [cleaned(x) for x in await li(n).locator(".i-gen, .i-max").all_text_contents()] for n in (COZA, LOSA, DIPI, RICE)}
                check(rows == {
                    COZA: [f"Há 3 genéricos com a mesma substância e dose. O mais barato, R$ 12,40 (Farmácia Lua). Procurar genéricos{RECIPE}", "Preço máximo por lei: R$ 78,20. Acima dele: Farmácia Lua."],
                    LOSA: [f"Há 3 genéricos com a mesma substância e dose. O mais barato, R$ 12,40 (Farmácia Lua). Procurar genéricos{RECIPE}", "Preço máximo por lei: R$ 38,20 (30 comprimidos)."],
                    DIPI: ["Há 2 genéricos com a mesma substância e dose. Procurar genéricos"], RICE: []}, f"{label_text}: os genéricos e o máximo ({rows})")
                deal = await pg.evaluate("() => { const s = document.createElement('i'); s.style.color = 'var(--deal)'; document.body.appendChild(s); const c = getComputedStyle(s).color; s.remove(); return c; }")
                await li(COZA).locator(".i-more summary").click()
                colors = await li(COZA).evaluate("(e) => ({melhor: getComputedStyle(e.querySelector('.i-best .via')).color, outro: getComputedStyle(e.querySelector('.i-others b')).color, aviso: getComputedStyle(e.querySelector('.i-above')).color})")
                check(colors["outro"] == deal and colors["aviso"] == deal and colors["melhor"] != deal, f"{label_text}: em vermelho, só o preço acima do máximo ({colors}, {deal})")
                measurement = await pg.evaluate("() => ['.i-gen', '.i-max'].map((s) => getComputedStyle(document.querySelector('#wish ' + s)).fontSize)")
                check(measurement == ["13px", "13px"], f"{label_text}: a letra das outras linhas da ficha ({measurement})")
                await pg.screenshot(path=f"{SHOTS}/ec-genericos-lista-{label_text}.png", full_page=True)
                check(await pg.evaluate(OUT_MARK) <= 0, f"{label_text}: nada passa da largura")
                # ---- o Procurar genéricos: as opções do genérico, no lugar do remédio
                await li(COZA).locator("[data-generico]").click()
                await waits(pg, "() => document.querySelectorAll('#window-body .brand-l').length === 1")
                check(cleaned(await pg.text_content("#jnTit")) == "Escolher o genérico" and f"no lugar de «{COZA}». {RECIPE}" in cleaned(await pg.text_content("#window-body")), f"{label_text}: a janela diz quem sai e de quem é a decisão")
                check(GENERIC in cleaned(await pg.text_content("#window-body .brand-l")), f"{label_text}: só o genérico igual; a marca e a caixa de 60 ficam de fora")
                await pg.wait_for_timeout(300)
                await pg.screenshot(path=f"{SHOTS}/ec-genericos-janela-{label_text}.png")
                await pg.locator("#window-body .brand-choice", has_text=GENERIC).click()
                await waits(pg, "() => document.getElementById('window').hidden")
                check(await was_saved(app, lambda c: GENERIC in [i["produto"] for i in c["lista"]] and COZA not in [i["produto"] for i in c["lista"]]), f"{label_text}: o genérico entrou no lugar")
                await pg.locator("#toast button", has_text="Desfazer").click()
                check(await was_saved(app, lambda c: COZA in [i["produto"] for i in c["lista"]] and GENERIC not in [i["produto"] for i in c["lista"]]), f"{label_text}: o Desfazer traz o de antes")
                # ---- desligar tira tudo
                await open_more(pg, "opcoes", side)
                await pg.click("#option-generic")
                check(await was_saved(app, lambda c: not c["repor"].get("generico")) and await pg.locator(".i-gen, .i-max").count() == 0, f"{label_text}: desligar tira as linhas")
                check(not pg.errors, f"{label_text}: sem erro na página ({pg.errors})")
                await b.close()
            check(len([x for x in anvisa.requests if "xlsx" in x]) == 1, f"a planilha baixou uma vez só ({anvisa.requests})")
            # ---- a Resumida, com o mais barato acima do máximo; o site fora do ar; sem o CEP
            app.S.write_json(app.S.OFFERS, {**offers, "lista": [{"produto": COZA, "precos": {"farm-sol": 90.0}}]})
            app.api("PUT", "/api/config", {**app.api("GET", "/api/estado")["config"], "lista": ITEM_LIST, "repor": {"generico": True}})
            b, pg = await page(p, 390, 844, tap=True)
            await pg.goto(app.url)
            await waits(pg, "() => document.querySelectorAll('#wish .i-gen').length === 3")
            check(await pg.evaluate("() => !!document.querySelector('#wish .i-best .via.above')"), "o Mais barato acima do máximo fica vermelho")
            await pg.click('#vis-list [data-vis="resumida"]')
            await waits(pg, "() => document.querySelectorAll('#wish .item.mini').length === 4")
            check(await pg.locator("#wish .i-mini-v b.above").count() == 1, "na Resumida também")
            await pg.screenshot(path=f"{SHOTS}/ec-genericos-resumida-390.png", full_page=True)
            await b.close()
    with Anvisa() as outside:
        outside.code = 503
        with App({"cep": "", "categorias": ["farmacias"], "lista": ITEM_LIST, "repor": {"generico": True}}, fetch=False, env={"OFERTAS_CMED": outside.page}) as app:
            async with async_playwright() as p:
                b, pg = await page(p, 390, 844, tap=True)
                await pg.goto(app.url)
                await open_more(pg, "opcoes")
                await waits(pg, "() => document.getElementById('option-generic-st').textContent === 'Não consegui abrir a tabela de preços da Anvisa agora.'", 30000)
                check(await pg.evaluate("() => document.getElementById('option-generic-st').classList.contains('error')"), "o site da Anvisa fora do ar: a chave diz")
                outside.code = 200
                await pg.click("#option-generic")
                await was_saved(app, lambda c: not c["repor"].get("generico"))
                await pg.click("#option-generic")
                await waits(pg, "() => /^Salve o CEP em Configurações › Casa para ver o preço máximo do seu estado\\.$/.test(document.getElementById('option-generic-st').textContent)", 30000)
                check(True, "ligar de novo tenta na hora; sem o CEP, diz o que falta")
                await pg.click('.tabbar [data-view="lista"]')
                await waits(pg, "() => document.querySelectorAll('#wish .i-gen').length === 3")
                check(await pg.locator(".i-max").count() == 0, "sem o estado, nenhum preço máximo")
                await pg.locator("[data-generico]").first.click()
                await waits(pg, "() => /Salve o CEP/.test(document.getElementById('toast').textContent)")
                check(not pg.errors, f"sem erro na página ({pg.errors})")
                await b.close()
    # ---- a página sozinha, com o exemplo
    async with async_playwright() as p:
        b, pg = await page(p, 390, 844, tap=True)
        await pg.context.route(re.compile("^https?://"), lambda route: route.abort())
        await pg.goto("file://" + os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "page", "painel.html"))
        await pg.wait_for_timeout(2500)
        await open_more(pg, "opcoes")
        await pg.click("#option-generic")
        await waits(pg, "() => /^Tabela da Anvisa de /.test(document.getElementById('option-generic-st').textContent)")
        await pg.click('.tabbar [data-view="lista"]')
        await waits(pg, "() => document.querySelectorAll('#wish .i-gen').length > 0")
        await pg.locator("[data-generico]").first.click()
        await waits(pg, "() => !document.getElementById('toast').hidden")
        check(await pg.locator("#wish .i-max").count() > 0 and not pg.errors, f"no exemplo, o remédio da casa inventada mostra as duas linhas ({pg.errors})")
        await b.close()
    summary()


asyncio.run(main())
