# EconomIA 1.37.0, o padrão da família: o ícone antes do título de cada opção e campo de Mais e em cada botão; sem linha
# entre as opções; o que depende de uma chave num quadro embaixo dela (a IA embaixo de Usar IA, os sensores embaixo de
# Criar sensores); a seta nas abas que não cabem; toda seção fecha e abre pelo cabeçalho e o aparelho lembra. No celular,
# o nome do item novo fica na linha toda (com o ícone, o Adicionar deixava a caixa com 24 px em 320 px).
import asyncio

from playwright.async_api import async_playwright

from base_e2e import CEP, SHOTS, App, open_more, check, close_dialog, new_entry, page, summary


async def main():
    with App({"cep": CEP, "categorias": ["mercados"], "lista": []}, fetch=False) as app:
        async with async_playwright() as p:
            for width in (390, 320):
                b, pg = await page(p, width=width)
                await pg.goto(app.url)
                await pg.wait_for_timeout(1200)
                tag = f"{width}px"
                # Minha lista: o nome do item na linha toda no celular, os botões (Adicionar com o ícone) embaixo
                await pg.click('.tabbar [data-view="lista"]')
                await pg.wait_for_timeout(300)
                await new_entry(pg)  # A janela Novo item
                cx = await pg.evaluate("() => { const i = document.getElementById('new-item'), a = document.getElementById('addOk'), o = document.getElementById('add-other'), c = document.getElementById('window-body'), s = getComputedStyle(c); return [Math.round(i.getBoundingClientRect().width), Math.round(c.clientWidth - parseFloat(s.paddingLeft) - parseFloat(s.paddingRight)), a.getBoundingClientRect().top > i.getBoundingClientRect().bottom - 1, Math.round(a.getBoundingClientRect().height), Math.round(a.getBoundingClientRect().width) === Math.round(o.getBoundingClientRect().width)] }")
                check(cx[0] == cx[1] and cx[2] and cx[3] == 50 and cx[4], f"{tag}: Novo item, o nome na linha toda e os dois botões embaixo, do mesmo tamanho ({cx})")
                await close_dialog(pg)
                await open_more(pg, "integracoes")
                await pg.wait_for_timeout(500)
                without = await pg.evaluate("() => [...document.querySelectorAll('#mp-integracoes .set-t, #mp-integracoes .sh-row > label')].filter(e => e.offsetParent && !e.querySelector('.t-ic')).map(e => e.textContent.trim())")
                check(not without, f"{tag}: cada título de opção e de campo com o ícone {without[:4]}")
                buttons = await pg.evaluate("() => [...document.querySelectorAll('#mp-integracoes button')].filter(b => b.offsetParent && b.textContent.trim().length > 1 && !b.querySelector('svg')).map(b => b.textContent.trim())")
                check(not buttons, f"{tag}: cada botão com o ícone {buttons[:4]}")
                rows = await pg.evaluate("() => [...document.querySelectorAll('.panel.settings .set-row')].filter(r => r.offsetParent && parseFloat(getComputedStyle(r).borderTopWidth) > 0).length")
                check(rows == 0, f"{tag}: sem linha entre as opções ({rows})")
                check(await pg.locator("#ai-detail.sub-op > .sub-box #ai-search").count() == 1, f"{tag}: a IA num quadro embaixo de Usar IA")
                # Criar sensores: a lista num quadro embaixo da chave
                if not await pg.locator("#sensors").is_checked():
                    await pg.click("label[for=sensors]")
                    await pg.wait_for_timeout(500)
                codes = await pg.locator("#sensors-list .sensor-row code").all_inner_texts()
                check(await pg.locator("#sensors-list").is_visible() and codes == ["sensor.economia_ia_hoje", "sensor.economia_melhor_loja", "binary_sensor.economia_oferta", "sensor.economia_hora_de_repor", "sensor.economia_gasolina"], f"{tag}: Criar sensores e a lista embaixo ({codes})")
                await pg.click("label[for=sensors]")
                await pg.wait_for_timeout(500)
                check(not await pg.locator("#sensors-list").is_visible(), f"{tag}: desligado, sem a lista")
                cls = await pg.evaluate("() => document.getElementById('more-tabs').parentElement.className")
                fits = await pg.evaluate("() => { const t = document.getElementById('more-tabs'); return t.scrollWidth <= t.clientWidth + 2 }")
                check("tab-row-wrap" in cls and (("has-right" in cls) == (not fits)), f"{tag}: a seta só quando as abas não cabem ({cls}, cabe {fits})")
                # contrair e expandir, guardado no aparelho
                h = pg.locator("#h-ia > .fold-btn")
                check(await h.get_attribute("aria-expanded") == "true", f"{tag}: IA do Home Assistant fecha e abre, aberta de início")
                await h.click()
                await pg.wait_for_timeout(200)
                check(await h.get_attribute("aria-expanded") == "false" and not await pg.locator("#use-ai").is_visible(), f"{tag}: um toque fecha")
                await pg.reload()
                await pg.wait_for_timeout(1200)
                await open_more(pg, "integracoes")
                await pg.wait_for_timeout(400)
                check(await pg.locator("#h-ia > .fold-btn").get_attribute("aria-expanded") == "false", f"{tag}: continua fechada ao abrir de novo")
                await pg.locator("#h-ia").click()
                await pg.wait_for_timeout(200)
                check(await pg.locator("#use-ai").is_visible() or await pg.locator("label[for=use-ai]").is_visible(), f"{tag}: abre de novo")
                if width == 390:
                    await pg.screenshot(path=SHOTS + "/ecf-integracoes.png")
                check(not pg.errors, f"{tag}: sem erros na página {pg.errors[:2]}")
                await b.close()
    return summary()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
