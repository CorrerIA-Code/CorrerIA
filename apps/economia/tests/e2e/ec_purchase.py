# EconomIA: o Comprar agora de cada parada do Roteiro: a lista daquela loja numa tela só, com a linha inteira de toque, a marcada que desce para o
# fim, o total no carrinho preso no pé e o Terminar (o Comprei hoje dos marcados, com o Desfazer e o Quanto pagou?). O que está marcado fica se a
# tela fechar ou a conexão cair; a tela não apaga (o Wake Lock, ou o vídeo mudo onde ele não existe). Casa inventada; 390 px claro, 1280 px escuro e
# 320 px claro.
import asyncio
import datetime
import zoneinfo

from playwright.async_api import async_playwright

from base_e2e import CEP, SHOTS, App, did_notify, category, check, waits, close_dialog, listens_notices, page, summary, shot

TODAY = datetime.datetime.now(zoneinfo.ZoneInfo("America/Sao_Paulo")).date().isoformat()
COFFEE, MILK, RICE, OLIVE_OIL, DETERG, BANANA, CHEESE, YOGURT, VITA, BREAD, SALT = (
    "Café Serra Azul 500 g", "Leite integral Vale Verde 1 L", "Arroz Doce Lar 5 kg", "Azeite extra virgem Doce Lar 500 ml", "Detergente neutro 500 ml", "Banana prata",
    "Queijo minas frescal", "Iogurte natural 170 g", "Vitamina D 60 cápsulas", "Pão francês", "Sal grosso")


def offers(solaris=True):
    """solaris=False: outra busca, com o Mercado Lume mais barato em tudo (o Solaris sai das paradas)."""
    m = lambda s, u: {"merc-solaris": s if solaris else round(u + 9, 2), "merc-lume": u}  # noqa: E731
    return {"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "categorias": [
        category("mercados", [("merc-solaris", "Mercado Solaris", 0.8), ("merc-lume", "Mercado Lume", 1.4)]),
        category("farmacias", [("farm-lar", "Farmácia Lar", 0.5)]), category("online", [("onli-amazon", "Amazon", None)])],
        "lista": [{"produto": COFFEE, "precos": m(18.9, 21.5)}, {"produto": MILK, "precos": m(4.5, 4.9)}, {"produto": RICE, "precos": m(24.9, 27.9)}, {"produto": OLIVE_OIL, "precos": m(32.4, 39)},
                  {"produto": DETERG, "precos": m(2.2, 2.4)}, {"produto": BANANA, "precos": m(6.9, 7.5)}, {"produto": CHEESE, "precos": {"merc-lume": 21.9}}, {"produto": YOGURT, "precos": {"merc-lume": 2.9}},
                  {"produto": VITA, "precos": {"farm-lar": 39.9}}]}


def config(**kw):
    items = [(COFFEE, 1), (MILK, 6), (RICE, 1), (OLIVE_OIL, 1), (DETERG, 2), (BANANA, 1), (YOGURT, 4), (CHEESE, 1), (VITA, 1), (BREAD, 1), (SALT, 1)]
    return dict({"cep": CEP, "raio_km": 5, "categorias": ["mercados", "farmacias", "online"], "roteiro": {"paradas": 3},
                 "lista": [dict({"produto": n}, **({"qtd": q} if q > 1 else {})) for n, q in items]}, **kw)


# o Wake Lock de mentira: conta os pedidos e o que foi solto. NO_LOCK: o navegador que não tem (o app aberto em http)
LOCK = """window.TRAVAS = []; Object.defineProperty(navigator, 'wakeLock', {configurable: true, value: {request: (t) => { const x = {tipo: t, released: false, release(){ x.released = true; return Promise.resolve(); }}; TRAVAS.push(x); return Promise.resolve(x); }}});"""
NO_LOCK = "Object.defineProperty(navigator, 'wakeLock', {configurable: true, value: undefined});"

# as linhas na ordem da tela: o nome, a quantidade, o preço à vista e se está marcada; o título dos sem preço entra como «—»
ROWS = """() => [...document.querySelectorAll('#purchase-list > *')].filter((x) => x.getClientRects().length).map((x) => x.id === 'purchase-sub' ? '— ' + x.textContent : [x.querySelector('b').textContent, (x.querySelector('small:not(.r-tip)') || {textContent: ''}).textContent,
  (x.querySelector('.purchase-v').getClientRects().length ? x.querySelector('.purchase-v').textContent : ''), (x.querySelector('.purchase-l') || x).getAttribute('aria-checked') === 'true' ? 'sim' : 'não'].join('|').replace(/\\u00a0/g, ' '))"""
PE = "() => document.getElementById('purchase-tot').textContent.replace(/\\u00a0/g, ' ')"


async def itinerary(pg, width):
    await pg.click('#sidebar [data-lado="roteiro"]' if width >= 1000 else '.tabbar [data-view="roteiro"]')
    await waits(pg, "() => !!document.querySelector('#route-result .stop, #route-result .empty')")


async def opens(pg, store="merc-solaris"):
    await pg.click(f'[data-comprar="{store}"]')
    await waits(pg, "() => !!document.getElementById('purchase-list') && document.getElementById('window-body').getAnimations({subtree: false}).length === 0")


async def brand(pg, *names):
    for n in names:
        await pg.locator("#purchase-list .purchase-l", has_text=n).click()


async def stopped(pg):
    """A linha marcada desce 450 ms depois do último toque e anda 220 ms."""
    await pg.wait_for_timeout(520)
    await waits(pg, "() => ![...document.querySelectorAll('#purchase-list .purchase-line')].some((x) => x.getAnimations().length)")


async def writes(cond, s=8):
    for _ in range(int(s * 10)):
        if cond():
            return True
        await asyncio.sleep(0.1)
    return False


async def main():
    async with async_playwright() as p:
        for width, dark_tone in ((390, False), (1280, True), (320, False)):
            tag = f"{width} px"
            with App(config(), fetch=False, before=lambda S: S.write_json(S.OFFERS, offers())) as app:
                bought = lambda: sorted(i["produto"] for i in app.saved_config()["lista"] if TODAY in (i.get("compras") or []))  # noqa: E731, B023
                b, pg = await page(p, width=width, height=700 if width < 1000 else 900, dark_tone=dark_tone, tap=width < 1000)
                await pg.add_init_script(LOCK)
                await pg.goto(app.url)
                await pg.wait_for_selector("[data-comprei]", state="attached")
                await itinerary(pg, width)
                g = await pg.evaluate("""() => { semCorte.conferir(document); return [...document.querySelectorAll('#route-result .stop')].map((x) => [x.querySelector('.stop-h b').textContent, [...x.querySelectorAll('.cart-row button')].map((y) => y.textContent.trim()),
                  [...x.querySelectorAll('.cart-row button')].map((y) => Math.round(y.getBoundingClientRect().height))]); }""")
                check([(x[0], x[1]) for x in g] == [("Farmácia Lar", ["Comprar agora"]), ("Mercado Solaris", ["Comprar agora"]), ("Mercado Lume", ["Comprar agora"])] and all(h == 50 for x in g for h in x[2]), f"{tag}: o Comprar agora em cada parada ({g})")

                await opens(pg)
                rows = await pg.evaluate(ROWS)
                check(rows == [f"{COFFEE}||R$ 18,90|não", f"{MILK}|6 × R$ 4,50|R$ 27,00|não", f"{RICE}||R$ 24,90|não", f"{OLIVE_OIL}||R$ 32,40|não", f"{DETERG}|2 × R$ 2,20|R$ 4,40|não", f"{BANANA}||R$ 6,90|não",
                                 "— Sem preço nesta loja", f"{BREAD}|||não", f"{SALT}|||não"], f"{tag}: os itens da loja, e os sem preço embaixo ({rows})")
                check(await pg.evaluate(PE) == "R$ 0,00no carrinho · faltam 8" and await pg.is_disabled("#purchase-end"), f"{tag}: nada marcado, sem o Terminar ({await pg.evaluate(PE)})")
                g = await pg.evaluate("""() => { const j = document.querySelector('#window .window'), r = j.getBoundingClientRect(), ls = [...document.querySelectorAll('#purchase-list .purchase-l')], pe = document.querySelector('.purchase-footer').getBoundingClientRect(), c = document.getElementById('window-body'), m = ls[0].querySelector('.sel-brand').getBoundingClientRect(), l0 = ls[0].getBoundingClientRect();
                  return {tela: [Math.round(r.width), Math.round(r.height), innerWidth, innerHeight], linha: Math.min(...ls.map((x) => Math.round(x.getBoundingClientRect().height))), larga: Math.round(l0.width), corpo: Math.round(c.clientWidth - parseFloat(getComputedStyle(c).paddingLeft) - parseFloat(getComputedStyle(c).paddingRight)),
                    marca: [Math.round(m.width), Math.round(m.left - l0.left)], pe: Math.round(r.bottom - pe.bottom), fim: Math.round(document.getElementById('purchase-end').getBoundingClientRect().height), passa: c.scrollWidth <= c.clientWidth, papel: ls[0].getAttribute('role'), foco: document.activeElement.tagName}; }""")
                check(g["linha"] >= 64 and g["larga"] == g["corpo"] and g["marca"] == [26, 0] and g["papel"] == "checkbox", f"{tag}: a linha alta e inteira de toque, com o círculo na ponta ({g})")
                check((g["tela"][:2] == g["tela"][2:]) if width < 1000 else (g["tela"][0] < 760 and g["tela"][1] < 900), f"{tag}: no celular, a tela toda; no computador, uma janela ({g['tela']})")
                check(0 <= g["pe"] <= 26 and g["fim"] == 50 and g["passa"], f"{tag}: o pé preso embaixo, nada passa da largura ({g})")
                check(await pg.evaluate("() => TRAVAS.map((t) => [t.tipo, t.released])") == [["screen", False]] and await pg.locator("video.screen-awake").count() == 0, f"{tag}: a tela não apaga")

                # a linha marcada só desce depois do último toque: a de baixo não recebe o toque de quem errou
                await brand(pg, RICE, COFFEE)
                before = [x.split("|")[0] for x in await pg.evaluate(ROWS)]
                check(before[:3] == [COFFEE, MILK, RICE] and await pg.evaluate(PE) == "R$ 43,80no carrinho · faltam 6", f"{tag}: a conta muda na hora, e a linha espera ({await pg.evaluate(PE)}, {before})")
                await brand(pg, MILK)
                await stopped(pg)
                rows = await pg.evaluate(ROWS)
                check(rows == [f"{OLIVE_OIL}||R$ 32,40|não", f"{DETERG}|2 × R$ 2,20|R$ 4,40|não", f"{BANANA}||R$ 6,90|não", "— Sem preço nesta loja", f"{BREAD}|||não", f"{SALT}|||não",
                                 f"{RICE}||R$ 24,90|sim", f"{COFFEE}||R$ 18,90|sim", f"{MILK}|6 × R$ 4,50|R$ 27,00|sim"], f"{tag}: os marcados no fim, na ordem dos toques ({rows})")
                await brand(pg, BREAD, COFFEE)
                await stopped(pg)
                rows = await pg.evaluate(ROWS)
                check(rows[0] == f"{COFFEE}||R$ 18,90|não" and rows[-1] == f"{BREAD}||sem preço|sim" and await pg.evaluate(PE) == "R$ 51,90no carrinho · faltam 5", f"{tag}: desmarcado, volta para o lugar; o sem preço diz ({rows})")
                await shot(pg, f"compra-{width}")

                # fechada, não pergunta nada: fica marcada, também depois de abrir o app de novo
                await pg.click("#window-x")
                await waits(pg, "() => document.getElementById('window').hidden")
                check(await pg.evaluate("() => TRAVAS.every((t) => t.released)"), f"{tag}: fechada, a tela volta a apagar")
                check((await pg.locator('[data-comprar="merc-solaris"]').inner_text()).strip() == "Continuar a compra", f"{tag}: o botão diz Continuar a compra")
                await pg.reload()
                await pg.wait_for_selector("[data-comprei]", state="attached")
                await itinerary(pg, width)
                await opens(pg)
                rows = await pg.evaluate(ROWS)
                check([x.split("|")[0] for x in rows if x.endswith("|sim")] == [RICE, MILK, BREAD] and await pg.evaluate(PE) == "R$ 51,90no carrinho · faltam 5", f"{tag}: aberto de novo, como estava ({rows})")

                # pelas setas e pelo espaço (as linhas são um grupo); a linha com o foco leva o foco com ela
                await pg.focus("#purchase-list .purchase-l")
                await pg.keyboard.press("ArrowDown")
                focus = "() => document.activeElement.querySelector && document.activeElement.querySelector('b') && document.activeElement.querySelector('b').textContent"
                check(await pg.evaluate(focus) == OLIVE_OIL, f"{tag}: a seta anda ({await pg.evaluate(focus)})")
                await pg.keyboard.press("Space")
                await stopped(pg)
                check(await pg.evaluate(focus) == OLIVE_OIL and (await pg.evaluate(ROWS))[-1].startswith(OLIVE_OIL), f"{tag}: o espaço marca, e o foco vai com a linha")
                await pg.keyboard.press("Space")
                await stopped(pg)

                # o Terminar: o Comprei hoje dos marcados, com o total para o Quanto pagou?; o resto continua na lista
                await listens_notices(pg)
                await pg.click("#purchase-end")
                await waits(pg, "() => document.getElementById('window').hidden && !!document.getElementById('toast-more')")
                check(await did_notify(pg, "3 itens comprados hoje") == "3 itens comprados hoje" and await writes(lambda: bought() == sorted([RICE, MILK, BREAD])), f"{tag}: os três comprados hoje ({bought()})")
                txt = await pg.inner_text('#route-result .stop:has([data-comprar="merc-solaris"])')
                check(RICE not in txt and COFFEE in txt and "Comprar agora" in txt, f"{tag}: o comprado sai da parada, o resto fica")
                await pg.click("#toast-more")
                await waits(pg, "() => !!document.getElementById('paid-form')")
                g = await pg.evaluate("() => [document.querySelector('#paid-form > .hint').textContent, [...document.querySelectorAll('#window-body .window-heading')].map((x) => x.textContent.trim()), document.getElementById('paid-price').value, document.querySelector('#paid-stores [aria-pressed=\"true\"]').textContent.trim(), [...document.querySelectorAll('#paid-stores button')].map((x) => x.textContent.trim())]")
                check(g == ["3 itens comprados hoje", ["Total", "Loja"], "51,90", "Mercado Solaris", ["Mercado Solaris", "Mercado Lume", "Outra"]], f"{tag}: o Quanto pagou? da compra, com a loja dela ({g})")
                await listens_notices(pg)
                await pg.click("#paid-save")
                await waits(pg, "() => document.getElementById('window').hidden")
                sentence = "3 itens comprados hoje: R$ 51,90 em Mercado Solaris"
                check(await did_notify(pg, sentence) == sentence, f"{tag}: diz o que guardou")
                paid_items, expenses = app._saved("pagos.json"), app._saved("gastos.json")["dias"][TODAY]
                check([(x["total"], x["loja"], x["fonte"]) for x in expenses] == [(51.9, "Mercado Solaris", "compra")] and sorted(v[0][1] for v in paid_items.values()) == [4.5, 24.9], f"{tag}: o total uma vez, e o preço de cada um que a lista diz ({expenses}, {paid_items})")
                await pg.click("#sel-undo")
                check(await writes(lambda: not bought() and not app._saved("pagos.json") and not app._saved("gastos.json")["dias"].get(TODAY)), f"{tag}: o Desfazer desfaz os dois ({bought()})")  # noqa: B023
                check((await pg.locator('[data-comprar="merc-solaris"]').inner_text()).strip() == "Continuar a compra", f"{tag}: e a compra volta como estava")
                await opens(pg)
                check([x.split("|")[0] for x in await pg.evaluate(ROWS) if x.endswith("|sim")] == [RICE, MILK, BREAD], f"{tag}: com os três marcados")

                # um item só: o aviso e o Quanto pagou? são dele, com o preço desta loja
                await brand(pg, RICE, BREAD)
                await pg.click("#purchase-end")
                await waits(pg, "() => document.getElementById('window').hidden && !!document.getElementById('toast-more')")
                await pg.click("#toast-more")
                await waits(pg, "() => !!document.getElementById('paid-form')")
                g = await pg.evaluate("() => [document.querySelector('#paid-form > .hint').textContent, document.querySelector('#window-body .window-heading').textContent.trim(), document.getElementById('paid-price').value, document.getElementById('paid-times').textContent.replace(/\\u00a0/g, ' ')]")
                check(g == [MILK, "Preço de cada um", "4,50", "6 unidades: R$ 27,00"], f"{tag}: de um item só, o preço de cada um ({g})")
                await close_dialog(pg)
                await pg.click("#sel-undo")
                await writes(lambda: not bought())
                check(not pg.errors, f"{tag}: sem erros na página {pg.errors}")

                if width == 390:
                    # sem conexão: marcar e terminar vão quando ela volta
                    await pg.context.set_offline(True)
                    await opens(pg)
                    await brand(pg, BANANA)
                    await pg.click("#purchase-end")
                    await waits(pg, "() => document.getElementById('window').hidden")
                    await pg.wait_for_timeout(400)
                    await pg.context.set_offline(False)
                    check(await writes(lambda: bought() == sorted([BANANA, MILK]), 25), f"{tag}: sem conexão, a compra vai quando ela volta ({bought()})")

                    # a loja que saiu das paradas (outra busca) continua à mão no alto do Roteiro; o que saiu da lista, não
                    await itinerary(pg, width)
                    await opens(pg)
                    await brand(pg, COFFEE, OLIVE_OIL)
                    await pg.click("#window-x")
                    app.S.write_json(app.S.OFFERS, offers(False))
                    await pg.reload()
                    await pg.wait_for_selector("[data-comprei]", state="attached")
                    await itinerary(pg, width)
                    g = await pg.evaluate("() => [...document.querySelectorAll('#route-result .stop')].map((x) => [x.querySelector('b').textContent, x.querySelector('.sub').textContent, x.querySelector('[data-comprar]').textContent.trim()])")
                    check(g[0] == ["Mercado Solaris", "2 itens marcados", "Continuar a compra"] and "Mercado Solaris" not in [x[0] for x in g[1:]], f"{tag}: a compra começada numa loja que saiu das paradas ({g})")
                    await pg.locator("#roteiro").screenshot(path=f"{SHOTS}/compra-solta-{width}.png")
                    await opens(pg)
                    rows = await pg.evaluate(ROWS)
                    check([x for x in rows if x.endswith("|sim")] == [f"{COFFEE}||R$ 18,90|sim", f"{OLIVE_OIL}||R$ 32,40|sim"] and BANANA not in str(rows), f"{tag}: com os preços de quando começou, sem o já comprado ({rows})")
                    await pg.click("#window-x")
                    await pg.evaluate("() => { const k = 'ofertas-bairro:ui', u = JSON.parse(localStorage.getItem(k)); Object.values(u.compras).forEach((c) => { c.em -= 13 * 3600000; }); localStorage.setItem(k, JSON.stringify(u)); }")
                    await pg.reload()
                    await pg.wait_for_selector("[data-comprei]", state="attached")
                    await itinerary(pg, width)
                    check("Continuar a compra" not in await pg.inner_text("#route-result"), f"{tag}: a de ontem não volta")
                    check(not pg.errors, f"{tag}: sem erros na página {pg.errors}")
                await b.close()

        # as listas ligadas: cada lista tem a sua compra, e o Terminar marca na lista. Sem o Wake Lock, o vídeo mudo
        cfg = config(opcoes={"listas": True}, listas=[{"id": "semanal", "nome": "Semanal", "padrao": True}, {"id": "mensal", "nome": "Mensal"}])
        for i in cfg["lista"]:
            i["listas"] = ["mensal"] if i["produto"] in (RICE, OLIVE_OIL) else ["semanal"]
        with App(cfg, fetch=False, before=lambda S: S.write_json(S.OFFERS, offers())) as app:
            b, pg = await page(p, width=390, height=844, dark_tone=False)
            await pg.add_init_script(NO_LOCK)
            await pg.goto(app.url)
            await pg.wait_for_selector("[data-comprei]", state="attached")
            await itinerary(pg, 390)
            await opens(pg)
            check([x.split("|")[0] for x in await pg.evaluate(ROWS)] == [COFFEE, MILK, DETERG, BANANA, "— Sem preço nesta loja", BREAD, SALT], "listas: só os da Semanal")
            v = await pg.evaluate("() => { const v = document.querySelector('video.screen-awake'); return v && [v.muted, v.srcObject.getVideoTracks().length, v.getAttribute('aria-hidden')]; }")
            check(v == [True, 1, "true"], f"listas: sem o Wake Lock, o vídeo mudo ({v})")
            await brand(pg, COFFEE)
            await pg.click("#window-x")
            check(await pg.locator("video.screen-awake").count() == 0, "listas: fechada, o vídeo sai")
            await pg.click('#route-lists [data-rl="mensal"]')
            check("Continuar a compra" not in await pg.inner_text("#route-result"), "listas: a compra da Semanal não aparece na Mensal")
            await opens(pg)
            await brand(pg, RICE)
            await pg.click("#purchase-end")
            await waits(pg, "() => document.getElementById('window').hidden")
            nl = app.S.norm
            check(await writes(lambda: {x["id"]: x.get("comprados") or [] for x in app.saved_config()["listas"]} == {"semanal": [], "mensal": [nl(RICE)]}), f"listas: o comprado fica na Mensal ({app.saved_config()['listas']})")
            await pg.click('#route-lists [data-rl="semanal"]')
            await opens(pg)
            check([x.split("|")[0] for x in await pg.evaluate(ROWS) if x.endswith("|sim")] == [COFFEE], "listas: e a da Semanal continua")
            # tudo o que faltava desta loja some da lista enquanto a compra está guardada: a compra acaba
            for n in (MILK, DETERG, BANANA, BREAD, SALT):
                await brand(pg, n)
            check((await pg.evaluate(PE)).endswith("no carrinho · não falta nada"), f"listas: tudo marcado ({await pg.evaluate(PE)})")
            await pg.click("#window-x")
            current = app.saved_config()
            for x in current["listas"]:
                if x["id"] == "semanal":
                    x["comprados"] = [nl(i["produto"]) for i in current["lista"] if "semanal" in i["listas"]]
            app.api("PUT", "/api/config", current)
            await pg.reload()
            await pg.wait_for_selector("#wish", state="attached")
            await itinerary(pg, 390)
            check("Tudo comprado." in await pg.inner_text("#route-result") and await pg.locator('[data-comprar="merc-solaris"]').count() == 1, "listas: tudo comprado noutro aparelho: a compra ainda aparece")
            await listens_notices(pg)
            await pg.click('[data-comprar="merc-solaris"]')
            sentence = "Os itens desta compra não estão mais na lista."
            check(await did_notify(pg, sentence) == sentence and await pg.locator('[data-comprar="merc-solaris"]').count() == 0 and await pg.locator("#window").is_hidden(), "listas: aberta, diz que não há mais itens e sai")
            check(not pg.errors, f"listas: sem erros na página {pg.errors}")
            await b.close()


asyncio.run(main())
summary()
