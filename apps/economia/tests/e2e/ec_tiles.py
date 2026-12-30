# Os quadrinhos do Novo item: o Colar mensagem, o Histórico e o Código de barras abrem e fecham no mesmo toque, marcados enquanto abertos, e abrir um
# fecha os outros; o Voltar do celular fecha só a caixa aberta. E o alto sem o Ler com IA, a caixa sem o Fechar, e a janela abre sempre com tudo fechado (de novo, depois de fechar com
# uma aberta, e pelo ?novo=item&janela=1 do CorrerIA). Casa inventada.
import asyncio
import datetime
import zoneinfo

from playwright.async_api import async_playwright

from base_e2e import CEP, SHOTS, App, check, waits, close_dialog, new_entry, page, summary

TODAY = datetime.datetime.now(zoneinfo.ZoneInfo("America/Sao_Paulo")).date()
DAY = lambda n: (TODAY + datetime.timedelta(days=n)).isoformat()  # noqa: E731
CFG = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "usar_ia": True, "ia": {"entidade": "ai_task.exemplo"},
       "lista": [{"produto": "Café Sol 500 g"}], "historico": [{"produto": "Ração Rex", "compras": [DAY(-30)], "saiu": DAY(-3)}]}
STATE = """() => { const v = (id) => !document.getElementById(id).hidden, a = (id) => document.getElementById(id).getAttribute('aria-expanded');
  return {texto: v('photo-box'), hist: v('histBox'), cod: v('barcode-box'), a: [a('text-btn'), a('histBtn'), a('barcode-btn')],
          janela: !document.getElementById('window').hidden}; }"""
CLOSED = {"texto": False, "hist": False, "cod": False, "a": ["false", "false", "false"], "janela": True}


async def main():
    with App(CFG, fetch=False) as app:
        async with async_playwright() as p:
            b, pg = await page(p, 390)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1200)
            check(await pg.locator('[data-acao="ler"]').count() == 0 and await pg.locator("#fotoFechar").count() == 0, "sem o Ler com IA e sem o Fechar da caixa")
            await new_entry(pg)
            check(await pg.evaluate(STATE) == CLOSED, f"a janela abre com tudo fechado ({await pg.evaluate(STATE)})")
            # cada quadrinho abre e fecha no mesmo toque, marcado enquanto aberto
            for tile, k, i in (("#text-btn", "texto", 0), ("#histBtn", "hist", 1), ("#barcode-btn", "cod", 2)):
                await pg.click(tile)
                e = await pg.evaluate(STATE)
                check(e[k] and e["a"][i] == "true" and sum(e[x] for x in ("texto", "hist", "cod")) == 1, f"{tile}: o primeiro toque abre e marca ({e})")
                await pg.click(tile)
                check(await pg.evaluate(STATE) == CLOSED, f"{tile}: o segundo toque fecha ({await pg.evaluate(STATE)})")
            # abrir um fecha os outros
            await pg.click("#text-btn")
            await pg.click("#histBtn")
            e = await pg.evaluate(STATE)
            check(e["hist"] and not e["texto"] and e["a"] == ["false", "true", "false"], f"o Histórico fecha o Colar mensagem ({e})")
            await pg.click("#barcode-btn")
            e = await pg.evaluate(STATE)
            check(e["cod"] and not e["hist"] and e["a"] == ["false", "false", "true"], f"o Código de barras fecha o Histórico ({e})")
            await pg.click("#text-btn")
            e = await pg.evaluate(STATE)
            check(e["texto"] and not e["cod"] and e["a"] == ["true", "false", "false"], f"o Colar mensagem fecha o Código de barras ({e})")
            await pg.screenshot(path=SHOTS + "/ecq-colar.png")
            # o Voltar fecha só a caixa aberta; o seguinte, a janela
            await pg.go_back()
            await waits(pg, "() => document.getElementById('photo-box').hidden")
            await pg.wait_for_timeout(300)
            check(await pg.evaluate(STATE) == CLOSED and await pg.evaluate("() => !!(history.state && history.state.janela)"),
                  f"o Voltar fecha o Colar mensagem e a janela fica ({await pg.evaluate(STATE)})")
            await pg.click("#histBtn")
            await pg.go_back()
            await waits(pg, "() => document.getElementById('histBox').hidden")
            await pg.wait_for_timeout(300)
            check(await pg.evaluate(STATE) == CLOSED, "o Voltar fecha o Histórico e a janela fica")
            await pg.go_back()
            await waits(pg, "() => document.getElementById('window').hidden")
            check(await pg.evaluate("() => !(history.state && history.state.janela)"), "o Voltar seguinte fecha a janela")
            # fechada com uma caixa aberta, a janela abre de novo com tudo fechado
            await new_entry(pg)
            await pg.click("#text-btn")
            await pg.fill("#fotoTxt", "leite e pão")
            await close_dialog(pg)
            await new_entry(pg)
            check(await pg.evaluate(STATE) == CLOSED and await pg.input_value("#fotoTxt") == "", f"de novo, tudo fechado ({await pg.evaluate(STATE)})")
            await close_dialog(pg)
            errors = list(pg.errors)
            await b.close()
            # pelo CorrerIA: a página é a janela Novo item
            b, pg = await page(p, 390)
            await pg.goto(app.url + "?novo=item&janela=1")
            await waits(pg, "() => { const i = document.querySelector('#window-body #new-item'); return !!(i && i.getClientRects().length); }")
            await pg.wait_for_timeout(400)
            check(await pg.evaluate(STATE) == CLOSED, f"?novo=item&janela=1: tudo fechado ({await pg.evaluate(STATE)})")
            await pg.click("#text-btn")
            await pg.click("#text-btn")
            check(await pg.evaluate(STATE) == CLOSED, "?novo=item&janela=1: o quadrinho fecha")
            errors += list(pg.errors)
            check(not errors, f"sem erro na página ({errors[:2]})")
            await b.close()
    summary()


asyncio.run(main())
