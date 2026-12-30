"""Pesquisas da IA › Pareceres: as abas pelo toque (Novidades, Recursos e Pareceres, o endereço junto), o Parar no meio da avaliação de vários (os já
avaliados ficam), a janela de um consumível ainda sem parecer (avalia na hora: Avaliando… e o parecer), o Buscar de novo e o Ver item. IA
simulada, consumíveis inventados, 390 px. Avaliando, o Todos e o Os que faltam ficam inativos; parado, voltam."""
from e2e_lib import OVERFLOW, main

ROWS = "() => [...document.querySelectorAll('#p-par-list .nrow')].map(b => [b.querySelector('b').textContent, (b.querySelector('.pill') || {}).textContent || ''])"


def txt(s):
    return " ".join((s or "").replace("\xa0", " ").split())


async def body(r, p):
    r.start(search=False)
    r.api("PUT", "api/settings", {"consumiveis": True, "news": True})
    area = r.api("POST", "api/rooms", {"kind": "consumiveis"})["room"]["id"]
    names = ["Creme da Ana", "Pilhas AA do Beto", "Sabão em pó Exemplo", "Esponja Exemplo", "Detergente Exemplo",
             "Filtro de café Exemplo", "Álcool em gel Exemplo", "Papel toalha Exemplo", "Fita adesiva Exemplo", "Cola branca Exemplo"]
    ids = {n: r.api("POST", "api/items", {"room": area, "name": n, "dur": 90})["item"]["id"] for n in names}
    b = await r.browser(p)
    _ctx, pg = await r.page(b, "cel", "light", user="Ana")

    # -- as abas pelo toque
    await r.open(pg, "#/pesquisas/pareceres", "#p-par-list")
    await pg.wait_for_selector("#p-par-list .nrow", timeout=8000)
    await pg.click('#view [data-act="pesq-tab"][data-tab="recursos"]')
    await pg.wait_for_selector("#p-rec", timeout=6000)
    r.eq(await pg.get_attribute("#pt-recursos", "aria-selected"), "true", "tocar em Recursos marca a aba")
    r.check(pg.url.endswith("#/pesquisas/recursos"), f"e o endereço muda junto, sem entrada nova ({pg.url.split('#')[-1]})")
    await pg.click('#view [data-act="pesq-tab"][data-tab="novidades"]')
    await pg.wait_for_function("() => document.querySelector('#pt-novidades')?.getAttribute('aria-selected') === 'true'")
    r.check(await pg.locator("#p-par-list").count() == 0, "em Novidades, a lista dos pareceres sai")
    await pg.click('#view [data-act="pesq-tab"][data-tab="pareceres"]')
    await pg.wait_for_selector("#p-par-list .nrow", timeout=8000)
    r.eq(len(await pg.evaluate(ROWS)), len(names), "de volta a Pareceres: os consumíveis")

    # -- Parar no meio: os já avaliados ficam
    await pg.click('[data-act="par-faltam"]')
    await pg.wait_for_selector('[data-act="par-cancel"]', timeout=6000)
    r.check(await pg.is_disabled('[data-act="par-faltam"]') and await pg.is_disabled('[data-act="par-todos"]'),
            "avaliando, o Todos e o Os que faltam ficam inativos")
    await pg.click('[data-act="par-cancel"]')
    await pg.locator(".toast", has_text="Avaliação parada. Os já avaliados ficaram salvos.").wait_for(timeout=5000)
    r.check(True, "o Parar diz que parou e que os já avaliados ficaram")
    await pg.wait_for_timeout(2500)
    done = sum(1 for v in r.api("GET", "api/parecer/todos")["itens"].values() if v)
    r.check(done < len(names), f"parou antes do fim ({done} de {len(names)} avaliados)")
    r.check(not await pg.is_disabled('[data-act="par-faltam"]') and not await pg.is_disabled('[data-act="par-todos"]'),
            "parado, o Todos e o Os que faltam voltam a funcionar")
    r.eq(await pg.locator('[data-act="par-cancel"]').count(), 0, "e o Parar sai")

    # -- a janela de um ainda sem parecer: avalia na hora
    rows = await pg.evaluate(ROWS)
    without = next(n for n, note in rows if not note)
    await pg.locator("#p-par-list .nrow", has_text=without).click()
    await pg.wait_for_selector("dialog.modal [data-slot=par]")
    r.eq(txt(await pg.text_content("dialog.modal .news-of")), without, "a janela diz de qual consumível")
    await pg.wait_for_selector("dialog.modal [data-slot=par] .pair", timeout=10000)
    r.check("Bem avaliado pelos compradores" in txt(await pg.text_content("dialog.modal [data-slot=par]")), "sem parecer guardado, a janela avalia e mostra o parecer")
    r.check(await pg.locator("dialog.modal [data-again]").is_visible() and await pg.locator("dialog.modal [data-delete]").is_visible(),
            "com o parecer, o Buscar de novo e o Apagar")
    await pg.click("dialog.modal [data-again]")
    await pg.wait_for_selector("dialog.modal [data-slot=par] .pair", timeout=10000)
    r.check(await pg.locator("dialog.modal [data-again]").is_visible(), "o Buscar de novo avalia e mostra de novo")
    r.check(await pg.evaluate(OVERFLOW), "a janela sem rolagem para o lado")
    await pg.click("dialog.modal [data-item]")
    await pg.wait_for_selector("dialog.sheet h1", timeout=6000)
    r.eq(txt(await pg.text_content("dialog.sheet h1")), without, "o Ver item abre a ficha do consumível")
    r.check(pg.url.endswith(f"#/i/{ids[without]}"), "no endereço dele")
    await b.close()


main("e2e_bulk_opinions", body)
