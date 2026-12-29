"""Dá para devolver. No Editar, o Comprei pela internet (Não, Chegou hoje, Chegou ontem ou o Outro dia); a ficha diz até quando dá para devolver e,
depois dos 7 dias, até quando reclamar de defeito, com a garantia somada; o Agora tem o cartão Dá para devolver, fora do número vermelho. Em
Opções › Garantia, o Avisar o prazo de devolver, com o horário e as pessoas do aviso da garantia. 390, 320 e 1280 px, claro e escuro. Casa
inventada."""
import os
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from e2e_lib import OVERFLOW, SIZES, FakeHA, main, short_date

SIZES.update(c390=(390, 844, True))
ANA = "person.ana"
LINHAS = """() => [...document.querySelectorAll('#home-devolver .irow')].map((l) => ['.nm', '.iv .val', '.iv .qty'].map((s) => l.querySelector(s).textContent.replace(/\\s+/g, ' ').trim()))"""
FICHA = "() => { const d = document.querySelector('dialog.sheet [data-slot=\"prazo\"]'); return d ? [d.previousElementSibling.textContent, d.textContent] : null; }"
CORTES = """(s) => { const c = document.querySelector(s), f = c.getBoundingClientRect(); return [...c.querySelectorAll('*')].filter((e) => { const r = e.getBoundingClientRect(); return r.width && (r.right > f.right + 1 || r.left < f.left - 1); }).map((e) => e.className || e.tagName); }"""


async def body(r, p):
    hoje = datetime.now(ZoneInfo(os.environ.get("TZ") or "America/Sao_Paulo")).date()
    ha = FakeHA()
    r.start(search=False, mock_ai=False, ha=ha, env={"INV_HOJE": hoje.isoformat()})
    dia = lambda n: (hoje + timedelta(days=n)).isoformat()  # noqa: E731
    brc = lambda n: (hoje + timedelta(days=n)).strftime("%d/%m/%Y")  # noqa: E731
    br = lambda n: short_date(hoje + timedelta(days=n), hoje)  # noqa: E731
    nomes = {i["id"]: i["name"] for i in r.data()["items"]}
    b = await r.browser(p)
    ctx, pg = await r.page(b, "c390", "light", accent="ouro", user="Ana", user_id="u-ana")
    await r.open(pg, "#/", "#home-comodos")
    r.eq(await pg.locator("#home-devolver").count(), 0, "sem uso, nada aparece no Agora")

    # -- o campo: fechado, com «Não»; os quatro botões; o que fica gravado
    async def editar(iid):
        await r.open(pg, f"#/i/{iid}", "dialog.sheet h1")
        await pg.locator('dialog.sheet [data-act="item-edit"]').first.click()
        await pg.wait_for_selector("#f-che-f")

    async def salvar():
        await pg.locator('dialog.editor button[type="submit"], dialog button[data-ed="save"]').last.click()
        await pg.wait_for_selector("#f-che-f", state="detached")
    await editar("sal-001")
    r.eq((await pg.get_attribute("#f-che-l", "data-val"), await pg.locator("#f-che-f.shut").count()), ("Não", 1), "fechado de início")
    await pg.click("#f-che-l")
    r.eq([t.strip() for t in await pg.locator("#f-che-f .chip").all_inner_texts()], ["Não", "Chegou hoje", "Chegou ontem", "Outro dia"], "os botões")
    await pg.locator("#f-che-f .chip", has_text="Chegou ontem").click()
    await pg.locator("#f-che-f").scroll_into_view_if_needed()
    await r.shot(pg, "campo-c390-light")
    await salvar()
    r.eq(next(i for i in r.data()["items"] if i["id"] == "sal-001").get("arrived"), dia(-1), "gravou o dia")
    await r.open(pg, "#/i/sal-001", "dialog.sheet h1")
    r.eq(await pg.evaluate(FICHA), ["Devolver até", f"{brc(6)} · faltam 6 dias"], "a ficha")
    await r.shot(pg, "ficha-c390-light")
    # o Outro dia abre o mês, e o dia marcado vai para o botão
    await editar("sal-001")
    r.eq((await pg.get_attribute("#f-che-l", "data-val"), await pg.locator("#f-che-f.shut").count()), (f"Chegou em {br(-1)}", 0), "aberto, com o dia")
    await pg.locator("#f-che-f .chip", has_text="Outro dia").click()
    if hoje.day == 1:  # no dia 1º, o mês do dia marcado (ontem) é o de antes
        await pg.locator('#f-che-f [data-che-cal] [data-cal="1"]').click()
    await pg.locator(f'#f-che-f [data-che-cal] [data-day="{dia(0)}"]').click()
    r.eq(await pg.input_value('#f-che-f input[name="cheEsc"]:checked'), "outra", "o Outro dia fica marcado")
    await salvar()
    r.eq(next(i for i in r.data()["items"] if i["id"] == "sal-001").get("arrived"), dia(0), "o dia do mês")
    # tirar
    await editar("sal-001")
    await pg.locator("#f-che-f .chip", has_text="Não").click()
    await salvar()
    r.check("arrived" not in next(i for i in r.data()["items"] if i["id"] == "sal-001"), "o Não tira")

    # -- depois dos 7 dias, os 90 do defeito; com a garantia, contados do fim dela
    for iid, ch, gar in (("sal-002", -7, ""), ("coz-001", 0, ""), ("qua-001", -8, ""), ("sal-003", -8, dia(365)), ("sal-004", -98, "")):
        r.api("PUT", f"api/items/{iid}", {"arrived": dia(ch), "warranty": gar})
    await pg.reload()
    for iid, quer in (("sal-002", ["Devolver até", f"{brc(0)} · acaba hoje"]), ("qua-001", ["Reclamar de defeito até", f"{brc(82)}"]),
                      ("sal-003", ["Reclamar de defeito até", brc(455)]), ("sal-004", None)):
        await r.open(pg, f"#/i/{iid}", "dialog.sheet h1")
        r.eq(await pg.evaluate(FICHA), quer, f"a ficha de {iid}")
    await ctx.close()
    quer = [[nomes["sal-002"], f"até {br(0)}", "acaba hoje"], [nomes["coz-001"], f"até {br(7)}", "faltam 7 dias"]]
    for tam, tema in (("c390", "dark"), ("estreito", "light"), ("pc", "light")):
        ctx, pg = await r.page(b, tam, tema, accent="ouro", user="Ana", user_id="u-ana")
        await r.open(pg, "#/", "#home-devolver")
        r.eq(await pg.evaluate(LINHAS), quer, f"{tam} {tema}: o cartão do Agora")
        r.eq((await pg.locator("#side .side-badge, #tabbar .badge").count(), await pg.evaluate(CORTES, "#home-devolver"), await pg.evaluate(OVERFLOW)), (0, [], True), f"{tam}: só informa, e nada corta")
        await r.shot(pg, f"agora-{tam}-{tema}")
        await r.open(pg, "#/i/sal-003", "dialog.sheet h1")
        r.eq(await pg.evaluate(CORTES, "dialog.sheet dl"), [], f"{tam}: a ficha não corta")
        await r.shot(pg, f"ficha-defeito-{tam}-{tema}")
        await r.open(pg, "#/i/coz-001", "dialog.sheet h1")
        await pg.locator('dialog.sheet [data-act="item-edit"]').first.click()
        await pg.wait_for_selector("#f-che-f")
        await pg.locator("#f-che-f").scroll_into_view_if_needed()
        r.eq(await pg.evaluate(CORTES, "#f-che-f"), [], f"{tam}: o campo não corta")
        await r.shot(pg, f"campo-{tam}-{tema}")
        await ctx.close()

    # -- Dados › Tabelas: o dia e a fonte; sem internet, fica a que está; a nova vale na hora
    ctx, pg = await r.page(b, "c390", "light", accent="ouro", user="Ana", user_id="u-ana")
    await r.open(pg, "#/config/dados", "#p-tables .ot")
    law = {**r.data(), **r.api("GET", "api/tables")}
    shown = " ".join((await pg.locator("#p-tables").inner_text()).split())
    r.check(f"Prazos do Código do Consumidor Conferida em {'/'.join(reversed(law['tables'][0]['conferida'].split('-')))}. Ver a fonte Consulta da nota em cada estado" in shown, f"a linha da tabela ({shown})")
    r.eq(await pg.locator("#p-tables a").first.get_attribute("href"), law["tables"][0]["fonte"], "a fonte")
    r.eq((await pg.evaluate(CORTES, "#p-tables"), await pg.evaluate(OVERFLOW)), ([], True), "o cartão Tabelas não corta")
    await pg.click('[data-act="tables-refresh"]')
    await pg.locator(".toast", has_text="Não consegui buscar agora. Continua valendo a tabela que está aqui.").wait_for(timeout=30000)
    new = {"changed": ["Prazos do Código do Consumidor"], "failed": 0, "tables": [dict(law["tables"][0], conferida="2027-01-02")], "prazos": dict(law["prazos"], desistir=14)}

    async def answer(route):
        await route.fulfill(json=new)
    await pg.route("**/api/tables/refresh", answer)
    await pg.click('[data-act="tables-refresh"]')
    await pg.locator(".toast", has_text="Tabela nova: Prazos do Código do Consumidor").wait_for(timeout=5000)
    r.check("Conferida em 02/01/2027." in await pg.locator("#p-tables").inner_text(), "o dia da nova")
    await r.shot(pg, "tabelas-c390")
    await pg.evaluate("location.hash = '#/i/qua-001'")
    await pg.wait_for_selector("dialog.sheet h1")
    r.eq(await pg.evaluate(FICHA), ["Devolver até", f"{brc(6)} · faltam 6 dias"], "com 14 dias, ainda dá para devolver o que chegou há 8")
    await ctx.close()

    # -- Opções › Garantia: o aviso, com o quadro do horário e de quem recebe
    ctx, pg = await r.page(b, "estreito", "dark", accent="ouro", user="Ana", user_id="u-ana")
    await r.open(pg, "#/config/opcoes", "#p-garantia")
    await pg.click('label.switch:has([data-input="dev-aviso"])')
    await pg.locator(".toast", has_text="Aviso do prazo de devolver ligado").wait_for(timeout=5000)
    await pg.wait_for_selector("#p-garantia .quem-p")
    s = r.data()["settings"]
    r.eq((s["devolver_aviso"], s.get("garantia_aviso") is True, s["garantia_para"]), (True, False, [ANA]), "só este aviso, para quem está na tela")
    await pg.click('[data-act="garantia-notify-test"]')
    await pg.wait_for_function("() => [...document.querySelectorAll('.toast')].some((t) => /celular/i.test(t.textContent))", timeout=8000)
    r.eq([x["body"]["title"] for x in ha.calls("POST", "/core/api/services/notify/")], ["InventarIA · 📦 Devolução (teste)"], "o Testar")
    r.check(await pg.evaluate(OVERFLOW), "Opções sem rolagem para o lado")
    await pg.locator("#p-garantia").scroll_into_view_if_needed()
    await r.shot(pg, "opcoes-estreito-dark")
    await pg.click('label.switch:has([data-input="gar-on"])')
    await pg.locator(".toast", has_text="Garantia desligada").wait_for(timeout=5000)
    await r.open(pg, "#/", "#home-comodos")
    r.eq(await pg.locator("#home-devolver").count(), 0, "sem controlar a garantia, o cartão sai")
    await ctx.close()
    await b.close()
    ha.stop()


main("devolver", body)
