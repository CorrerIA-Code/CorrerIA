# EconomIA: as lojas da internet vêm de tabela (shared/tables/stores.json). O link de cada loja de hoje é o de sempre; uma loja nova na tabela aparece em Mais › Lojas ›
# Online depois do Atualizar agora, com o site, a busca do produto e a assinatura dela, sem reabrir. Loja nova inventada; o servidor das tabelas é de mentira.
import asyncio
from datetime import date, timedelta

from playwright.async_api import async_playwright

from base_e2e import CEP, App, open_more, category, check, waits, page, summary
from fake_tables import FakeTables, bundled, every_name
from inside import on_the_inside

STORES = {"onl-ml": "Mercado Livre", "onl-sp": "Loja da Ana na Shopee", "onl-ali": "AliExpress", "onl-mg": "Magazine Luiza", "onl-am": "Amazon", "onl-lj": "Americanas", "onl-cb": "Casas Bahia", "onl-ca": "Carrefour",
          "onl-sc": "Sam's Club", "onl-sm": "Sams Club", "onl-if": "iFood · Mercado Azul", "onl-cx": "Loja Carrefour do Bairro", "onl-lua": "Loja da Lua"}
WORDS, WORDS_PLUS = "Caf%C3%A9%20%26%20Leite%20%24%26", "cafe-leite"
LINKS = {"onl-ml": f"https://lista.mercadolivre.com.br/{WORDS_PLUS}", "onl-sp": f"https://shopee.com.br/search?keyword={WORDS}", "onl-ali": f"https://pt.aliexpress.com/wholesale?SearchText={WORDS}",
         "onl-mg": f"https://www.magazineluiza.com.br/busca/{WORDS}/", "onl-am": f"https://www.amazon.com.br/s?k={WORDS}", "onl-lj": f"https://www.americanas.com.br/busca/{WORDS_PLUS}", "onl-cb": f"https://www.casasbahia.com.br/{WORDS_PLUS}/b",
         "onl-ca": f"https://mercado.carrefour.com.br/s?q={WORDS}", "onl-sc": f"https://www.samsclub.com.br/s?q={WORDS}", "onl-sm": f"https://www.samsclub.com.br/s?q={WORDS}", "onl-if": f"https://www.google.com/search?q=Mercado%20Azul%20{WORDS}",
         "onl-cx": f"https://www.google.com/search?q=Loja%20Carrefour%20do%20Bairro%20{WORDS}", "onl-lua": f"https://www.google.com/search?q=Loja%20da%20Lua%20{WORDS}"}
OFFERS = {"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "categorias": [category("online", [(rid, name, None) for rid, name in STORES.items() if rid != "onl-lua"])], "lista": [{"produto": "Café & Leite $&", "precos": {"onl-ml": 20}}]}
CFG = {"cep": CEP, "categorias": ["online"], "online": {"marketplaces": ["mercadolivre", "lojadalua"]}, "lista": [{"produto": "Café & Leite $&"}]}
MOON = {"id": "lojadalua", "nome": "Loja da Lua", "site": "https://www.lojadalua.com.br", "busca": "https://www.lojadalua.com.br/busca?q={q}"}
ASK = "(ids) => Object.fromEntries(ids.map((id) => [id, ECO_T.purchaseLink(id, 'Café & Leite $& · 1 L', '').url]))"
ROW = """() => { const r = [...document.querySelectorAll('#stores-cats li.row')].find((l) => l.textContent.includes('Loja da Lua')); return r && {text: r.textContent, site: (r.querySelector('a[href^="https://www.lojadalua"]') || {}).href}; }"""


async def main():
    with FakeTables() as site, App(CFG, fetch=False, env={"TABELAS_URL": site.url}, before=lambda S: S.write_json(S.OFFERS, OFFERS)) as app:
        async with async_playwright() as p:
            b, pg = await page(p, 390, 844, tap=True, without_csp=True)
            await on_the_inside(pg, app.url)
            got = await pg.evaluate(ASK, [x for x in LINKS if x != "onl-lua"])
            for rid, url in got.items():
                check(url == LINKS[rid], f"a busca em {STORES[rid]} ({url})")
            check((await pg.evaluate("() => ['Amazon', 'iFood · X', 'Mercado Livre', 'Rappi'].map((n) => ECO_T.subscriptionHtml(n) !== '')")) == [True, True, True, False], "a assinatura com frete grátis de cada loja")
            await open_more(pg, "lojas")
            check(await pg.evaluate(ROW) is None, "a loja que a tabela não tem não aparece")
            for name in every_name():
                site.tables[name] = bundled(name)
            new = site.tables["stores"]
            new["updated"] = (date.today() + timedelta(days=1)).isoformat()  # mais nova que a do módulo, seja qual for o dia
            new["data"]["lojas"].append(MOON)
            new["data"]["clubes"].append({"id": "clubedalua", "nome": "Clube da Lua", "loja": "lojadalua"})
            await open_more(pg, "dados")
            await pg.click("#tablesRefresh")
            await waits(pg, "() => document.getElementById('toast').textContent.includes('Lojas da internet')")
            await waits(pg, "() => ECO_T.subscriptionHtml('Loja da Lua') !== ''")
            await open_more(pg, "lojas")
            row = await pg.evaluate(ROW)
            check(row and row["site"] == MOON["site"] + "/", f"a loja nova aparece com o site dela ({row})")
            check(await pg.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth") <= 0, "nada passa da largura")
            check(not pg.errors, f"sem erro na página ({pg.errors})")
            await b.close()
    summary()


asyncio.run(main())
