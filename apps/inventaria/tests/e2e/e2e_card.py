"""A garantia que o cartão dá a mais.

A chave em Integrações › GerencIA (desligada de início, com o motivo quando falta algo); o Comprei no cartão no Editar; na ficha, até quando vai com
a do cartão, o bilhete para emitir (com o Já emiti e o Desmarcar) e o bilhete, a nota e a fatura juntos nos Anexos; no Agora, os Bilhetes para
emitir. Só com o bilhete a Garantia até passa a ser a do cartão. Tudo inventado."""
import json
import os
from datetime import date, timedelta

from e2e_lib import CONTRAST, OVERFLOW, SIZES, TMP, FakeHA, main

SIZES.setdefault("cel390", (390, 844, True))
TODAY = date.today()
br = lambda d: d.strftime("%d/%m/%Y")  # noqa: E731
days = lambda n: TODAY + timedelta(days=n)  # noqa: E731
PDF = b"%PDF-1.4\n% arquivo inventado\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"
CUTOFFS = "es => es.filter(e => e.offsetWidth && e.scrollWidth > e.clientWidth + 1).map(e => e.textContent.trim())"


def year_plus(d, n=1):
    try:
        return d.replace(year=d.year + n)
    except ValueError:
        return d.replace(year=d.year + n, day=28)


async def body(r, p):
    ger = os.path.join(TMP, "gerencia-cartao.json")

    def publishes(card_list=None):
        with open(ger, "w", encoding="utf-8") as f:
            json.dump({"app": "GerencIA", "depreciacao": {"eletronicos": 20}, **({} if card_list is None else {"cartoes_garantia": card_list})}, f)
        os.utime(ger, (TODAY.toordinal() * 1000 + len(card_list or []) + (0 if card_list is None else 10),) * 2)  # outra hora: o app lê de novo
    publishes()
    r.start(search=False, mock_ai=False, ha=FakeHA(), env={"INV_GERENCIA": ger, "INV_HOJE": TODAY.isoformat()})
    r.api("PUT", "/api/settings", {"garantia": True, "anexos": True})
    living_room = r.data()["rooms"][0]["id"]
    purchase = days(-300)
    fab = year_plus(purchase)
    it = r.api("POST", "/api/items", {"name": "Cafeteira Aurora Pro 15 bar", "room": living_room, "cat": "utilidades", "value": 1450, "qty": "1", "warranty": fab.isoformat()})["item"]
    b = await r.browser(p)

    # -- a chave: um GerencIA de antes não diz nada; sem o benefício lá, o que falta; com ele, a chave
    ctx, pg = await r.page(b, "cel390", "dark")
    row = pg.locator("#p-gerencia li", has=pg.locator("#card-h"))
    await r.open(pg, "#/mais/integracoes", "#p-gerencia")
    r.eq(await row.count(), 0, "um GerencIA que não publica os cartões: a linha não aparece")
    publishes([])
    await r.open(pg, "#/mais/integracoes", "#p-gerencia")
    r.eq(((await row.locator(".reason").inner_text()).split(":")[0], await row.locator("input").count()), ("Cadastre no GerencIA o benefício Garantia estendida do cartão, em Mais › Benefícios.", 0), "sem nenhum: o que fazer, sem a chave")
    await row.scroll_into_view_if_needed()
    await r.shot(pg, "chave-sem-cartao")
    publishes([{"id": "k-azul", "nome": "Banco Azul · Ana", "nivel": "Black", "meses": 12}, {"id": "k-verde", "nome": "Banco Verde · Beto", "nivel": "", "meses": 24}])
    await r.open(pg, f"#/i/{it['id']}", ".ihead")
    r.eq(await pg.locator('[data-slot="item-cartao"]').count(), 0, "desligada, nada na ficha")
    await pg.locator("dialog.sheet [data-act=item-edit].primary").click()
    await pg.locator("#f-warranty-f").wait_for(timeout=8000)
    r.eq(await pg.locator("#f-car-f").count(), 0, "nem no Editar")
    await r.open(pg, "#/mais/integracoes", "#p-gerencia")
    r.check(not await row.locator("input").is_checked(), "a chave vem desligada")
    await row.locator(".switch").click()
    await pg.locator("#toasts .toast", has_text="Opção ligada").wait_for(timeout=8000)
    await row.scroll_into_view_if_needed()
    r.check(await pg.evaluate(OVERFLOW), "as Integrações cabem")
    await r.shot(pg, "chave-cel390-dark")
    r.check(r.data()["settings"]["garantia_cartao"] is True, "gravada")

    # -- o Editar: o cartão, o dia da compra (com o Outro dia) e quanto aumenta
    await r.open(pg, f"#/i/{it['id']}", ".ihead")
    r.eq(await pg.locator('[data-slot="item-cartao"]').count(), 0, "sem o cartão da compra, nada na ficha")
    await pg.locator("dialog.sheet [data-act=item-edit].primary").click()
    field = pg.locator("#f-car-f")
    await field.wait_for(timeout=8000)
    r.eq(await field.locator(":scope > .lbl").get_attribute("data-val"), "Nenhum", "fechado, diz Nenhum")
    await field.locator(":scope > .lbl").click()
    r.check(await field.locator("[data-car-dia]").is_hidden(), "sem cartão, sem o dia")
    r.eq(await field.locator("select option").all_inner_texts(), ["Nenhum", "Banco Azul · Ana · Black", "Banco Verde · Beto"], "os cartões do GerencIA")
    await field.locator("select").evaluate("e => { e.value = 'k-verde'; e.dispatchEvent(new Event('input', { bubbles: true })); }")
    r.check("até 2 anos a mais" in await field.locator("[data-car-dica]").inner_text(), "o limite daquele cartão")
    await field.locator("select").evaluate("e => { e.value = 'k-azul'; e.dispatchEvent(new Event('input', { bubbles: true })); }")
    r.eq(await field.locator("[data-car-dica]").inner_text(), "O cartão dobra a garantia do fabricante, até 1 ano a mais.", "e o do outro")
    r.eq([t.strip() for t in await field.locator(".chip").all_inner_texts()], ["Não sei", "Hoje", "Ontem", "Outro dia"], "o dia da compra")
    await field.locator(".chip", has_text="Ontem").click()
    r.check(br(days(-1))[:5] in await field.locator(":scope > .lbl").get_attribute("data-val"), "o título diz o cartão e o dia")
    await field.scroll_into_view_if_needed()
    r.check(await pg.evaluate(OVERFLOW), "o campo cabe")
    r.eq(await field.locator(".chip, .help").evaluate_all(CUTOFFS), [], "nada cortado no campo")
    await r.shot(pg, "editar-cel390-dark")
    await pg.locator('[data-ed="save"]').click()
    await pg.locator("#toasts .toast", has_text="Alterações salvas").wait_for(timeout=8000)
    r.eq({k: v for k, v in r.data()["items"][-1]["card"].items() if k != "ate"}, {"id": "k-azul", "nome": "Banco Azul · Ana · Black", "meses": 12, "em": days(-1).isoformat()}, "gravado no item")
    await ctx.close()
    r.api("PUT", f"/api/items/{it['id']}", {"card": {"id": "k-azul", "em": purchase.isoformat()}})
    _until, until_br = year_plus(fab), br(year_plus(fab))

    # -- a ficha e o Agora, sem o bilhete
    for size, theme_name in (("cel390", "dark"), ("cel390", "light"), ("estreito", "light"), ("pc", "light"), ("pc", "dark")):
        ctx, pg = await r.page(b, size, theme_name)
        await r.open(pg, "#/", "#home-bilhetes")
        c = pg.locator("#home-bilhetes")
        r.eq((" ".join((await c.locator("h2").inner_text()).split()), await c.locator(".irow .nm").all_inner_texts()), ("Bilhetes para emitir 1", ["Cafeteira Aurora Pro 15 bar"]), f"[{size} {theme_name}] o Agora pede o bilhete")
        r.eq(await pg.evaluate("() => (document.querySelector('#side .side-badge') || document.querySelector('#tabbar .badge')).textContent"), "1", "e ele conta no número vermelho")
        await c.evaluate("e => e.scrollIntoView({ block: 'center' })")
        await r.shot(pg, f"agora-{size}-{theme_name}")
        await c.locator(".irow").click()
        sec = pg.locator('[data-slot="item-cartao"]')
        await sec.wait_for(timeout=8000)
        r.eq(" ".join((await sec.locator('[data-slot="cartao-ate"]').inner_text()).split()), f"Garantia até {until_br}, com a do cartão", f"[{size} {theme_name}] até quando vai")
        r.check("Emita o bilhete antes que dê defeito" in await sec.locator('[data-slot="bilhete"]').inner_text(), "o lembrete")
        r.eq((await pg.locator('[data-slot="garantia"]').inner_text())[:10], br(fab), "sem o bilhete, a Garantia até é a do fabricante")
        r.eq([t.strip() for t in await sec.locator(".car-docs > *").all_inner_texts()], ["Bilhete", "Nota", "Fatura"], "onde guardar os três")
        r.eq(await sec.locator(".btn, .help, .sale-l").evaluate_all(CUTOFFS), [], "nada cortado")
        r.check(await pg.evaluate(OVERFLOW), "nada passa da largura")
        ct = await pg.evaluate(CONTRAST, [".item-car-row .sale-l b", ".item-car-row .sale-l", ".item-car-row > .help", ".car-bil span", ".car-docs .btn"])
        r.check(all(x and x >= 4.5 for x in ct), f"[{size} {theme_name}] se lê ({ct})")
        await sec.evaluate("e => e.scrollIntoView({ block: 'center' })")
        await r.shot(pg, f"ficha-{size}-{theme_name}")
        await ctx.close()

    # -- guardar o bilhete nos Anexos, marcar, desfazer e desmarcar
    ctx, pg = await r.page(b, "cel390", "light")
    await r.open(pg, f"#/i/{it['id']}", ".ihead")
    sec = pg.locator('[data-slot="item-cartao"]')
    async with pg.expect_file_chooser() as fc:
        await sec.locator('.car-docs [data-v="Bilhete"]').click()
    await (await fc.value).set_files({"name": "documento 77.PDF", "mimeType": "application/pdf", "buffer": PDF})
    await sec.locator('.car-docs a[download="Bilhete do cartão.pdf"]').wait_for(timeout=8000)
    r.eq([a["nome"] for a in r.data()["items"][-1]["anexos"]], ["Bilhete do cartão.pdf"], "guardado com o nome certo; o botão agora baixa")
    r.eq(await sec.locator(".car-docs button").count(), 2, "faltam a nota e a fatura")
    r.api("PUT", f"/api/items/{it['id']}", {"flag": "x"})
    await r.open(pg, f"#/i/{it['id']}", ".ihead")
    await sec.locator("[data-act=bilhete]").click()
    await pg.locator("#toasts .toast", has_text="Bilhete emitido").wait_for(timeout=8000)
    await sec.locator(".car-bil.ok").wait_for(timeout=8000)
    r.check(until_br in await pg.locator('[data-slot="garantia"]').inner_text() and "com a do cartão" in await pg.locator('[data-slot="garantia"]').inner_text(), "com o bilhete, a Garantia até é a do cartão")
    await sec.evaluate("e => e.scrollIntoView({ block: 'center' })")
    await r.shot(pg, "emitido-cel390-light")
    await pg.locator("#toasts .toast", has_text="Bilhete emitido").locator("button").click()
    await sec.locator(".car-bil:not(.ok)").wait_for(timeout=8000)
    r.check("bilhete" not in r.data()["items"][-1]["card"], "o Desfazer volta")
    await sec.locator("[data-act=bilhete]").click()
    await sec.locator(".car-bil.ok").wait_for(timeout=8000)
    await sec.locator("[data-act=bilhete]", has_text="Desmarcar o bilhete").click()
    await sec.locator(".car-bil:not(.ok)").wait_for(timeout=8000)
    await sec.locator("[data-act=bilhete]", has_text="Já emiti o bilhete").click()
    await sec.locator(".car-bil.ok").wait_for(timeout=8000)
    await r.open(pg, "#/", "#home-comodos")
    r.eq(await pg.locator("#home-bilhetes").count(), 0, "emitido, sai do Agora")
    await ctx.close()

    # -- a do fabricante acabou, com e sem o bilhete; e a do cartão acabou
    end = days(-20)
    r.api("PUT", f"/api/items/{it['id']}", {"warranty": end.isoformat(), "card": {"id": "k-azul", "em": year_plus(end, -1).isoformat(), "bilhete": False}})
    ctx, pg = await r.page(b, "estreito", "dark")
    await r.open(pg, f"#/i/{it['id']}", ".ihead")
    sec = pg.locator('[data-slot="item-cartao"]')
    r.eq(" ".join((await sec.locator('[data-slot="cartao-ate"]').inner_text()).split()), f"A garantia do fabricante acabou em {br(end)}. A do cartão vai até {br(year_plus(end))}, se o bilhete foi emitido antes.", "a do fabricante acabou: só se foi emitido antes")
    r.eq(await sec.locator(".car-bil").count(), 0, "sem mandar emitir: não dá mais")
    await sec.evaluate("e => e.scrollIntoView({ block: 'center' })")
    await r.shot(pg, "acabou-estreito-dark")
    await sec.locator("[data-act=bilhete]").click()
    await sec.locator(".car-bil.ok").wait_for(timeout=8000)
    r.check(br(year_plus(end)) in await pg.locator('[data-slot="garantia"]').inner_text(), "e a Garantia até volta a valer")
    r.api("PUT", f"/api/items/{it['id']}", {"warranty": days(-800).isoformat(), "card": {"id": "k-azul", "em": days(-1165).isoformat()}})
    await r.open(pg, f"#/i/{it['id']}", ".ihead")
    r.eq((await sec.count(), "acabou" in await pg.locator('[data-slot="garantia"]').inner_text()), (0, True), "as duas acabaram: só a linha da Garantia até")
    await ctx.close()


if __name__ == "__main__":
    main("e2e_card", body)
