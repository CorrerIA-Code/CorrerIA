"""A garantia que vai vencer. No Agora, o cartão Garantias vencendo com as que acabam de hoje a 30 dias (a que acaba primeiro antes; o toque abre a
ficha), depois do que pede ação e fora do número vermelho; sem nenhuma, ou com a garantia desligada, nada aparece. Em Opções › Garantia, o Avisar
a garantia que vence, desligado de início, com o horário, o Quem recebe e o Testar de sempre. O toque no aviso com várias abre o Agora. 390, 320,
1000 e 1280 px, claro e escuro. Casa inventada."""
import os
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from e2e_lib import CONTRAST, OVERFLOW, SIZES, FakeHA, main, short_date

SIZES.update(c390=(390, 844, True), t1000=(1000, 800, False))
ANA = "person.ana"
CARD_ITEM = """() => { const t = (e) => e ? e.textContent.replace(/\\s+/g, ' ').trim() : null, c = document.querySelector('#home-garantias');
  return { cartoes: [...document.querySelectorAll('#view > section.sec')].map((s) => s.id.slice(5)), titulo: c && t(c.querySelector('h2')), icone: c && c.querySelector('h2 use').getAttribute('href'),
    linhas: c ? [...c.querySelectorAll('.irow')].map((l) => [t(l.querySelector('.nm')), t(l.querySelector('.iv .val')), t(l.querySelector('.iv .qty'))]) : [],
    numero: ['#side .side-badge', '#tabbar .badge'].map((s) => t(document.querySelector(s))) }; }"""
CUTOFFS = """() => { const c = document.querySelector('#home-garantias'), f = c.getBoundingClientRect();
  return [...c.querySelectorAll('h2, .irow, .nm, .iv, .val, .qty')].filter((e) => { const r = e.getBoundingClientRect(); return r.right > f.right + 1 || r.left < f.left - 1 || e.scrollWidth > e.clientWidth + 1 && getComputedStyle(e).overflow !== 'visible'; })
    .map((e) => e.className || e.tagName).concat([...c.querySelectorAll('.irow')].filter((l) => l.querySelector('.nm').getBoundingClientRect().width < 100).map((l) => 'nome estreito')); }"""


async def body(r, p):
    today = datetime.now(ZoneInfo(os.environ.get("TZ") or "America/Sao_Paulo")).date()  # o hoje da tela, para as duas contas baterem
    ha = FakeHA()
    r.start(search=False, mock_ai=False, ha=ha, env={"INV_HOJE": today.isoformat()})
    day = lambda n: (today + timedelta(days=n)).isoformat()  # noqa: E731
    br = lambda n: short_date(today + timedelta(days=n), today)  # noqa: E731
    b = await r.browser(p)

    # -- sem garantia nenhuma: nada a mais no Agora
    ctx, pg = await r.page(b, "c390", "light", accent="ouro")
    await r.open(pg, "#/", "#home-comodos")
    v = await pg.evaluate(CARD_ITEM)
    r.check("garantias" not in v["cartoes"] and v["numero"] == [None, None], f"sem uso, nada aparece ({v})")
    await ctx.close()

    # -- de hoje a 30 dias, a que acaba primeiro antes; a de 31, a que já acabou e a de um consumível ficam fora
    for iid, n in (("sal-001", 30), ("sal-002", 0), ("coz-001", 1), ("qua-001", 12), ("sal-003", 31), ("sal-004", -1)):
        r.api("PUT", f"api/items/{iid}", {"warranty": day(n)})
    names = {i["id"]: i["name"] for i in r.data()["items"]}
    wants = [[names["sal-002"], f"até {br(0)}", "acaba hoje"], [names["coz-001"], f"até {br(1)}", "falta 1 dia"],
            [names["qua-001"], f"até {br(12)}", "faltam 12 dias"], [names["sal-001"], f"até {br(30)}", "faltam 30 dias"]]
    for size, theme_name in (("c390", "light"), ("estreito", "dark"), ("t1000", "light"), ("pc", "dark"), ("pc", "light")):
        ctx, pg = await r.page(b, size, theme_name, accent="ouro")
        await r.open(pg, "#/", "#home-garantias")
        v = await pg.evaluate(CARD_ITEM)
        r.eq((v["titulo"], v["icone"], v["linhas"]), ("Garantias vencendo", "#i-calendar", wants), f"{size} {theme_name}: as quatro, na ordem")
        r.eq((v["cartoes"][:2], v["numero"]), (["garantias", "comodos"], [None, None]), f"{size} {theme_name}: antes dos Cômodos e fora do número vermelho")
        r.eq((await pg.evaluate(CUTOFFS), await pg.evaluate(OVERFLOW)), ([], True), f"{size} {theme_name}: nada cortado nem para fora do cartão")
        c = await pg.evaluate(CONTRAST, ["#home-garantias h2", "#home-garantias .nm", "#home-garantias .iv .val", "#home-garantias .iv .qty"])
        r.check(all(x and x >= 4.5 for x in c), f"{size} {theme_name}: contraste ({c})")
        await r.shot(pg, f"agora-{size}-{theme_name}")
        await ctx.close()

    # -- o toque abre a ficha; com a data mudada, a linha sai
    ctx, pg = await r.page(b, "c390", "light", accent="ouro", user="Ana", user_id="u-ana")
    await r.open(pg, "#/", "#home-garantias")
    await pg.locator("#home-garantias .irow", has_text=names["qua-001"]).click()
    await pg.wait_for_selector("dialog.sheet h1")
    r.eq(((await pg.inner_text("dialog.sheet h1")).strip(), "faltam 12 dias" in await pg.text_content('[data-slot="garantia"]')), (names["qua-001"], True), "o toque abre a ficha")
    r.api("PUT", "api/items/qua-001", {"warranty": day(400)})
    await pg.reload()
    await r.open(pg, "#/", "#home-garantias")
    r.eq([x[0] for x in (await pg.evaluate(CARD_ITEM))["linhas"]], [wants[0][0], wants[1][0], wants[3][0]], "com outra data, sai da lista")
    # duas no mesmo dia: por nome
    for iid, name in (("qua-001", "Zabumba do quarto"), ("coz-001", "Ábaco da cozinha")):
        r.api("PUT", f"api/items/{iid}", {"warranty": day(5), "name": name})
    await pg.reload()
    await r.open(pg, "#/", "#home-garantias")
    r.eq([x[0] for x in (await pg.evaluate(CARD_ITEM))["linhas"]], [wants[0][0], "Ábaco da cozinha", "Zabumba do quarto", wants[3][0]], "no mesmo dia, em ordem de nome")
    # o aviso com várias abre este mesmo endereço, com o app fechado ou aberto
    await r.open(pg, "#/agora", "#home-garantias")
    r.check(await pg.locator("#home-comodos").count() == 1, "o endereço do aviso (/agora) é o Agora")
    c3, p3 = await r.page(b, "c390", "light", init="window.INV_TESTE = true")
    await r.open(p3, "#/buscar", ".sbar")
    await p3.wait_for_function("() => typeof window.__haOpen === 'function'")
    await p3.evaluate("window.__haOpen('/agora')")
    await p3.wait_for_selector("#home-garantias")
    r.eq(await p3.evaluate("location.hash"), "#/", "com o app aberto noutra tela, o toque no aviso leva ao Agora")
    await c3.close()

    # -- Opções › Garantia: a chave desligada; ligada, o quadro com o Horário, o Quem recebe e o Testar
    await r.open(pg, "#/config/opcoes", "#p-garantia")
    r.eq([t.strip() for t in await pg.locator("#p-garantia .ot b").all_text_contents()], ["Controlar garantia", "Avisar a garantia que vence", "Avisar o prazo de devolver"], "a chave junto da garantia")
    r.eq((await pg.is_checked('[data-input="gar-aviso"]'), await pg.locator("#p-garantia .notice-when").count()), (False, 0), "desligada de início, sem o quadro")
    r.eq(await pg.locator("#warranty-window-90").get_attribute("aria-pressed"), "true", "o gráfico olha 90 dias de início")
    await pg.click('label.switch:has([data-input="gar-aviso"])')
    await pg.wait_for_selector("#p-garantia .who-p")
    r.eq([t.strip().split("\n")[0] for t in await pg.locator("#p-garantia .who-p").all_inner_texts()], ["Ana", "Beto", "Carla"], "Quem recebe: as pessoas da casa")
    s = r.data()["settings"]
    r.eq((s["garantia_aviso"], s["garantia_hora"], s["garantia_para"]), (True, "10:00", [ANA]), "ligada: às 10:00, para quem está na tela")
    await pg.select_option("#gar-hora", "18:30")
    await pg.wait_for_function("() => document.querySelector('#gar-hora').value === '18:30'")
    await pg.locator('#p-garantia .who-p', has_text="Carla").click()
    for _ in range(40):
        s = r.data()["settings"]
        if (s["garantia_hora"], s["garantia_para"]) == ("18:30", [ANA, "person.carla"]):
            break
        await pg.wait_for_timeout(100)
    r.eq((s["garantia_hora"], s["garantia_para"]), ("18:30", [ANA, "person.carla"]), "o horário e as pessoas ficam gravados")
    await pg.click('[data-act="garantia-notify-test"]')
    await pg.wait_for_function("() => [...document.querySelectorAll('.toast')].some((t) => /celular/i.test(t.textContent))", timeout=8000)
    c = ha.calls("POST", "/core/api/services/notify/")
    r.eq([x["body"]["title"] for x in c], ["InventarIA · 📅 Garantia (teste)"], "o Testar manda uma mensagem, no celular de quem está na tela")
    for size, theme_name in (("c390", "dark"), ("estreito", "light"), ("pc", "light")):
        c2, p2 = await r.page(b, size, theme_name, accent="ouro", user="Ana", user_id="u-ana")
        await r.open(p2, "#/config/opcoes", "#p-garantia .who-p")
        r.check(await p2.evaluate(OVERFLOW), f"{size} {theme_name}: Opções sem rolagem para o lado")
        m = await p2.evaluate("""() => { const c = document.querySelector('#p-garantia'), r = (s) => c.querySelector(s).getBoundingClientRect(), q = r('.sub-box'), t = r('.notice-test'), h = r('#gar-hora'), k = getComputedStyle(c), l = c.querySelector('.opts').getBoundingClientRect();
          return [Math.round(t.left - h.left), Math.round(t.right - h.right), Math.round(t.height), Math.round(c.getBoundingClientRect().bottom - q.bottom), Math.round(parseFloat(k.paddingBottom))]; }""")
        r.check(m[0] == 0 and m[1] == 0 and m[2] >= 44, f"{size} {theme_name}: o Testar na largura do horário ({m})")
        await r.shot(p2, f"opcoes-{size}-{theme_name}")
        await c2.close()

    # -- tirar uma pessoa, e desligar o aviso
    await pg.locator('#p-garantia .who-p', has_text="Carla").click()
    await pg.locator(".toast", has_text="Carla não recebe o aviso").wait_for(timeout=5000)
    r.eq(r.data()["settings"]["garantia_para"], [ANA], "sem a que saiu")
    await pg.click('label.switch:has([data-input="gar-aviso"])')
    await pg.locator(".toast", has_text="Aviso da garantia desligado").wait_for(timeout=5000)
    # quanto antes: a frase da chave acompanha, e o Outro aceita outro número
    await pg.click('label.switch:has([data-input="gar-aviso"])')
    await pg.click("#warranty-days-60")
    await pg.locator("#p-garantia", has_text="Uma mensagem no celular, 60 dias antes.").wait_for(timeout=5000)
    r.eq(r.data()["settings"]["garantia_dias"], 60, "o aviso sai 60 dias antes")
    await pg.click("#warranty-days-outro")
    await pg.fill("#warranty-days", "400")
    await pg.press("#warranty-days", "Tab")
    r.check(await pg.locator("#warranty-days-err").is_visible(), "fora da faixa: a frase diz qual é")
    await pg.fill("#warranty-days", "45")
    await pg.press("#warranty-days", "Tab")
    await pg.locator("#p-garantia", has_text="45 dias antes").wait_for(timeout=5000)
    await pg.click("#valuable-from-500")
    await pg.locator(".toast", has_text="Item valioso: a partir de R$ 500").wait_for(timeout=5000)
    r.eq((r.data()["settings"]["garantia_dias"], r.data()["settings"]["valioso_reais"]), (45, 500), "gravados na casa")
    await pg.click('label.switch:has([data-input="gar-aviso"])')
    await pg.locator(".toast", has_text="Aviso da garantia desligado").wait_for(timeout=5000)
    r.eq((r.data()["settings"]["garantia_aviso"], await pg.locator("#p-garantia .notice-when").count()), (False, 0), "desligado: o quadro sai")

    # -- a garantia desligada: some do Agora, e o aviso com ela
    await pg.click('label.switch:has([data-input="gar-on"])')
    await pg.locator(".toast", has_text="Garantia desligada").wait_for(timeout=5000)
    r.eq(await pg.locator("#p-garantia .ot b").count(), 1, "sem controlar, o aviso não aparece")
    await r.open(pg, "#/", "#home-comodos")
    r.check("garantias" not in (await pg.evaluate(CARD_ITEM))["cartoes"], "nem o cartão do Agora")
    await ctx.close()
    await b.close()
    ha.stop()


main("garantia-vence", body)
