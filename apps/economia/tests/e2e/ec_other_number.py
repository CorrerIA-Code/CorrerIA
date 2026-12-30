# EconomIA: toda escolha de prazo termina no Outro, com o lápis, que abre embaixo o número e a unidade. São cinco: o Encontrar lojas, o Procurar os
# benefícios e o Buscar o preço dos postos (Configurações › Opções), o Espaço para estoque (Configurações › Casa) e o Dura quanto tempo? (Agora). E
# as chaves de uma janela no campo Opções (a Lista padrão da Nova lista) e os botões de escolha até a borda do campo. A Distância das lojas (era uma
# caixa fechada) também: 1, 2 e 5 km e o Outro, de 1 a 100 km, com a vírgula. Casa inventada.
import asyncio
import datetime
import json
import zoneinfo

from playwright.async_api import async_playwright

from base_e2e import CEP, SHOTS, App, open_more, check, waits, page, summary, shot

TODAY = datetime.datetime.now(zoneinfo.ZoneInfo("America/Sao_Paulo")).date()
day = lambda n: (TODAY + datetime.timedelta(days=n)).isoformat()  # noqa: E731

# os botões de uma escolha: o texto, a marca e o lápis só no Outro; o que o Outro mostra
CHOICE = """(id) => { const v = (e) => e.getClientRects().length > 0, o = document.getElementById(id + '-other'), n = document.getElementById(id + '-n');
  return {ops: [...document.querySelectorAll('#' + id + ' .pick')].map((b) => b.textContent.trim()), marca: [...document.querySelectorAll('#' + id + ' .pick[aria-pressed="true"]')].map((b) => b.textContent.trim()),
    lapis: document.querySelector('#' + id + ' .pick:last-child svg').innerHTML.includes('M21.174 6.812'), aberto: v(o), n: n.value, ruim: n.getAttribute('aria-invalid') || '',
    faixa: document.getElementById(id + '-strip').textContent, un: [...o.querySelectorAll('.choices [aria-pressed="true"]')].map((b) => b.textContent.trim()), foco: document.activeElement.id || document.activeElement.textContent.trim()}; }"""
# as fileiras até a borda do campo, com 50 px e o texto inteiro
MEASUREMENTS = """(id) => { const c = document.getElementById(id).closest('.deadline').getBoundingClientRect(), bs = [...document.querySelectorAll('#' + id + ' .pick, #' + id + '-other :is(.choices button, .field)')].filter((e) => e.getClientRects().length), R = (e) => e.getBoundingClientRect();
  const lin = {}; bs.forEach((b) => { (lin[Math.round(R(b).top)] = lin[Math.round(R(b).top)] || []).push(b); });
  return {alt: [...new Set(bs.map((b) => Math.round(R(b).height)))], cortado: bs.filter((b) => b.scrollWidth > b.clientWidth + 1).map((b) => b.textContent.trim()), letra: [...new Set(bs.map((b) => getComputedStyle(b).fontSize))],
    sobra: Object.values(lin).filter((l) => l.length > 1 || !l[0].matches('.field') || !document.querySelector('#' + id + '-other .single')).map((l) => Math.round(c.right - Math.max(...l.map((b) => R(b).right)))),
    vao: [...new Set(Object.keys(lin).map(Number).sort((a, b) => a - b).slice(1).map((t, i) => t - Object.keys(lin).map(Number).sort((a, b) => a - b)[i] - 50))]}; }"""
# as fileiras de botões de escolha que não chegam à borda do campo, ou que deixam um vão no fim (o − e o + da quantidade não são escolha)
GAPS = """() => { const v = (e) => e.getClientRects().length > 0, R = (e) => e.getBoundingClientRect(), fora = [], borda = (e) => { const c = getComputedStyle(e); return R(e).right - parseFloat(c.paddingRight) - parseFloat(c.borderRightWidth); };
  let n = 0;
  document.querySelectorAll('.picks, .seg.choices, .lists-bar, .list-icons, [role="radiogroup"], [role="group"]:not(.quantity)').forEach((g) => {
    const bs = [...g.children].filter((b) => v(b) && b.matches('button, label')); if (!v(g) || bs.length < 2) return;
    n++;
    const lin = {}; bs.forEach((b) => { const t = Math.round(R(b).top / 4); lin[t] = Math.max(lin[t] || 0, R(b).right); });
    const sobra = Object.values(lin).map((x) => Math.round(borda(g) - x)).concat(Math.round(borda(g.parentElement) - R(g).right));
    if (Math.max(...sobra) > 1) fora.push((g.id || g.className) + ' ' + sobra.join('/') + ' ' + bs.map((b) => b.textContent.trim()).join('|')); });
  return [n, fora]; }"""


# a casa inventada, refeita antes de cada largura (um servidor só para o teste todo)
HOME = {"cep": CEP, "raio_km": 2, "categorias": ["mercados"], "lojas_cada": 0, "lojas_aviso": False, "ben_cada": 45, "comb_cada": 0, "cotidiano": {"estoque": "normal"},
        "opcoes": {"listas": True}, "listas": [{"id": "sem", "nome": "Semanal", "padrao": True}], "lista": [{"produto": "Filtro de água", "listas": ["sem"]}], "historico": [],
        "repor": {"inventario": True}, "reposicao": [{"id": "fff1", "nome": "Filtro de água", "cada": 40, "unidade": "dia", "desde": day(-60)}]}
SOURCES = {"cronologia": {}, "inventario": {"tem": True, "itens": [{"nome": "Filtro de água", "dias": 180, "dura_ate": day(-1)}]}}


async def opens(app, p, w, **more):
    """A casa como no começo, numa página nova; o InventarIA é de mentira, e o que ele recebe fica em `mandados`."""
    app.api("PUT", "/api/config", {**app.api("GET", "/api/estado")["config"], **HOME, **more})
    pc = w >= 1000
    b, pg = await page(p, w, 900 if pc else 844, tap=not pc, dark_tone=w in (390, 1000), open_items=True)
    pg.sent_items = []

    async def bought(r):
        pg.sent_items.append(json.loads(r.request.post_data))
        await r.fulfill(status=200, content_type="application/json", body="{}")
    await pg.route("**/api/reposicao/comprado", bought)
    await pg.route("**/api/reposicao/fontes", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(SOURCES)))
    await pg.goto(app.url)
    await pg.wait_for_selector("[data-comprei]")
    await pg.wait_for_timeout(500)
    return b, pg


async def notice(pg, wants=""):
    """O aviso na tela; quer: o que deve vir, esperado até 4 s (a gravação demora numa máquina ocupada)."""
    for _ in range(16):
        await pg.wait_for_timeout(250)
        t = " ".join((await pg.locator("#toast").inner_text()).split())
        if not wants or t == wants:
            break
    return t


async def writes_text(pg, id, text):
    """Toca no Outro e escreve o número. No celular, o teclado não abre sozinho (o phone-keyboard.js, igual em todos os apps): é o toque no campo."""
    await pg.click(f'#{id} [data-v="outro"]')
    if await pg.evaluate("document.activeElement.id") != id + "-n":
        await pg.click(f"#{id}-n")
    await pg.keyboard.type(text)


async def options(app, pg, w):
    """Os três «a cada» de Configurações › Opções, em dias."""
    pc = w >= 1000
    await open_more(pg, "opcoes", computer=pc)
    for k, ops in (("option-stores-every", ["Nunca", "7 dias", "15 dias", "30 dias", "Outro"]), ("option-ben-every", ["Nunca", "30 dias", "60 dias", "90 dias", "Outro"]), ("option-fuel-every", ["Nunca", "7 dias", "15 dias", "30 dias", "Outro"])):
        e = await pg.evaluate(CHOICE, k)
        check(e["ops"] == ops and e["lapis"], f"{w} {k}: o Outro no fim, com o lápis ({e['ops']})")
    e = await pg.evaluate(CHOICE, "option-ben-every")
    check(e["marca"] == ["Outro"] and e["aberto"] and e["n"] == "45", f"{w}: o guardado que não é um dos prontos abre no Outro ({e})")
    e = await pg.evaluate(CHOICE, "option-stores-every")
    check(e["marca"] == ["Nunca"] and not e["aberto"], f"{w}: de início, Nunca, com o Outro fechado ({e})")

    # tocar no Outro abre o número (no computador, já com o foco) e ainda não muda nada
    await pg.click('#option-stores-every [data-v="outro"]')
    e = await pg.evaluate(CHOICE, "option-stores-every")
    check(e["marca"] == ["Outro"] and e["aberto"] and e["n"] == "" and (not pc or e["foco"] == "option-stores-every-n"), f"{w}: o Outro abre o número, vazio ({e})")
    await pg.wait_for_timeout(400)
    check(not app.saved_config().get("lojas_cada") and await pg.locator("#opLojas-notice-op").is_hidden(), f"{w}: sem o número, nada muda")
    m = await pg.evaluate(MEASUREMENTS, "option-stores-every")
    check(m["alt"] == [50] and not m["cortado"] and max(m["sobra"]) <= 1 and set(m["vao"]) == {8}, f"{w}: as fileiras até a borda, 50 px e 8 px entre elas ({m})")
    await writes_text(pg, "option-stores-every", "10")
    await pg.keyboard.press("Tab")
    check(await notice(pg, "Encontrar lojas a cada 10 dias") == "Encontrar lojas a cada 10 dias", f"{w}: o aviso diz o escolhido ({await notice(pg)})")
    await pg.wait_for_timeout(300)
    check(app.saved_config().get("lojas_cada") == 10 and await pg.locator("#opLojas-notice-op").is_visible(), f"{w}: guardado, e o Avisar aparece ({app.saved_config().get('lojas_cada')})")

    # fora da faixa: a tela diz qual é, e o guardado fica
    await pg.fill("#option-stores-every-n", "400")
    await pg.keyboard.press("Enter")
    e = await pg.evaluate(CHOICE, "option-stores-every")
    check(e["faixa"] == "De 1 a 365 dias." and e["ruim"] == "true" and e["marca"] == ["Outro"], f"{w}: fora da faixa, a tela diz qual é ({e})")
    await pg.locator("#opLojas-notice").click()  # a tela se refaz, e o que a pessoa está arrumando fica
    await pg.wait_for_timeout(400)
    e = await pg.evaluate(CHOICE, "option-stores-every")
    check(e["n"] == "400" and e["faixa"] == "De 1 a 365 dias." and app.saved_config().get("lojas_cada") == 10, f"{w}: nada gravado, e o número fica para arrumar ({e})")
    await shot(pg, f"outro-opcoes-{w}")

    # um dos prontos, escrito no Outro: marca o botão dele, com o foco
    await pg.fill("#option-stores-every-n", "15")
    await pg.keyboard.press("Enter")
    e = await pg.evaluate(CHOICE, "option-stores-every")
    check(e["marca"] == ["15 dias"] and not e["aberto"] and e["foco"] == "15 dias" and e["faixa"] == "", f"{w}: escrito 15, fica o botão de 15 dias ({e})")
    # escrever e tocar logo em outro botão: o toque não se perde
    await writes_text(pg, "option-stores-every", "20")
    await pg.click('#option-stores-every [data-v="7"]')
    await pg.wait_for_timeout(500)
    e = await pg.evaluate(CHOICE, "option-stores-every")
    check(e["marca"] == ["7 dias"] and app.saved_config().get("lojas_cada") == 7, f"{w}: escrito 20 e tocado em 7 dias, valem os 7 ({e['marca']}, {app.saved_config().get('lojas_cada')})")
    # abrir o Outro e sair da tela sem o número: na volta, a escolha de antes
    await pg.click('#option-stores-every [data-v="outro"]')
    await pg.click("#tab-casa")
    await pg.click("#tab-opcoes")
    e = await pg.evaluate(CHOICE, "option-stores-every")
    check(e["marca"] == ["7 dias"] and not e["aberto"], f"{w}: aberto e largado, volta a escolha de antes ({e})")
    await pg.click('#option-stores-every [data-v="0"]')
    check(await notice(pg, "Encontrar lojas só quando você pedir") == "Encontrar lojas só quando você pedir", f"{w}: o Nunca ({await notice(pg)})")

    await pg.fill("#option-ben-every-n", "1")
    await pg.keyboard.press("Enter")
    check(await notice(pg, "Procurar os benefícios a cada 1 dia") == "Procurar os benefícios a cada 1 dia", f"{w}: 1 dia, no singular ({await notice(pg)})")
    await pg.click('#option-fuel-every [data-v="outro"]')
    await pg.fill("#option-fuel-every-n", "120")
    await pg.keyboard.press("Enter")
    check(await notice(pg, "O preço a cada 120 dias") == "O preço a cada 120 dias", f"{w}: o preço dos postos ({await notice(pg)})")
    await pg.wait_for_timeout(400)
    c = app.saved_config()
    check((c.get("ben_cada"), c.get("comb_cada")) == (1, 120), f"{w}: os dois guardados ({c.get('ben_cada')}, {c.get('comb_cada')})")
    await pg.reload()
    await pg.wait_for_timeout(900)
    await open_more(pg, "opcoes", computer=pc)
    e = await pg.evaluate(CHOICE, "option-fuel-every")
    check(e["marca"] == ["Outro"] and e["n"] == "120", f"{w}: recarregada, o Outro com o número ({e})")
    check(not await pg.evaluate("document.documentElement.scrollWidth > innerWidth"), f"{w}: nada passa da largura em Opções")


async def stock(app, pg, w):
    """O Espaço para estoque: 1 mês, 2 meses, 6 meses, 1 ano e o Outro, em dias, semanas ou meses."""
    pc = w >= 1000
    await open_more(pg, "casa", computer=pc)
    kept = lambda: app.saved_config()["cotidiano"]["estoque"]  # noqa: E731
    e = await pg.evaluate(CHOICE, "estoque")
    check(e["ops"] == ["1 mês", "2 meses", "6 meses", "1 ano", "Outro"] and e["marca"] == ["6 meses"], f"{w}: os prazos do estoque em botões ({e})")
    await writes_text(pg, "estoque", "45")
    await pg.keyboard.press("Enter")
    check(await notice(pg, "Espaço para estoque: 45 dias") == "Espaço para estoque: 45 dias", f"{w}: 45 dias ({await notice(pg)})")
    await pg.wait_for_timeout(300)
    check(kept() == "45dia", f"{w}: guardado ({kept()})")
    m = await pg.evaluate(MEASUREMENTS, "estoque")
    check(m["alt"] == [50] and not m["cortado"] and max(m["sobra"]) <= 1 and set(m["vao"]) == {8}, f"{w}: o número e as unidades até a borda, 50 px ({m})")
    await shot(pg, f"outro-estoque-{w}")
    # escrever e tocar na unidade: o toque não se perde
    await pg.fill("#estoque-n", "6")
    await pg.click('#estoque-other [data-v="semana"]')
    check(await notice(pg, "Espaço para estoque: 6 semanas") == "Espaço para estoque: 6 semanas", f"{w}: 6 semanas ({await notice(pg)})")
    await pg.wait_for_timeout(300)
    check(kept() == "6semana", f"{w}: guardado ({kept()})")
    await pg.fill("#estoque-n", "105")
    await pg.keyboard.press("Enter")
    e = await pg.evaluate(CHOICE, "estoque")
    check(e["faixa"] == "De 1 a 104 semanas." and kept() == "6semana", f"{w}: a faixa de cada unidade ({e['faixa']})")
    await pg.reload()
    await pg.wait_for_timeout(900)
    await open_more(pg, "casa", computer=pc)
    e = await pg.evaluate(CHOICE, "estoque")
    check(e["marca"] == ["Outro"] and e["n"] == "6" and e["un"] == ["Semanas"], f"{w}: recarregada, o Outro com as 6 semanas ({e})")
    await pg.fill("#estoque-n", "12")
    await pg.click('#estoque-other [data-v="mes"]')
    await pg.wait_for_timeout(500)
    e = await pg.evaluate(CHOICE, "estoque")
    check(e["marca"] == ["1 ano"] and not e["aberto"] and kept() == "bastante", f"{w}: 12 meses é o 1 ano ({e['marca']}, {kept()})")
    check(not await pg.evaluate("document.documentElement.scrollWidth > innerWidth"), f"{w}: nada passa da largura na Casa")


async def distance(app, pg, w):
    """A Distância das lojas (Configurações › Casa › Onde): os km de sempre em botões e o Outro com o número."""
    pc = w >= 1000
    await open_more(pg, "casa", computer=pc)
    kept = lambda: app.saved_config()["raio_km"]  # noqa: E731
    where = lambda: [app.saved_config()["cep"].replace("-", ""), app.saved_config()["categorias"]]  # noqa: E731 (o CEP ganha o traço)
    before = where()
    e = await pg.evaluate(CHOICE, "raio")
    check(e["ops"] == ["1 km", "2 km", "5 km", "Outro"] and e["marca"] == ["2 km"] and e["lapis"] and not e["aberto"], f"{w}: a distância em botões, com o Outro no fim ({e})")
    check(await pg.locator("#where-form select").count() == 0, f"{w}: nenhuma caixa fechada no Onde")
    await writes_text(pg, "raio", "3,5")
    await pg.keyboard.press("Enter")
    await waits(pg, "() => document.getElementById('toast').textContent === 'Distância salva'")  # gravado no servidor
    check(kept() == 3.5, f"{w}: 3,5 km, guardado com o meio ({kept()})")
    m = await pg.evaluate(MEASUREMENTS, "raio")
    check(m["alt"] == [50] and not m["cortado"] and max(m["sobra"]) <= 1 and set(m["vao"]) == {8}, f"{w}: até a borda do campo, 50 px ({m})")
    await shot(pg, f"outro-distancia-{w}")
    # fora da faixa: a tela diz qual é, e o guardado fica
    for bad in ("101", "0"):
        await pg.fill("#raio-n", bad)
        await pg.keyboard.press("Enter")
        e = await pg.evaluate(CHOICE, "raio")
        check(e["faixa"] == "De 1 a 100 km." and e["ruim"] == "true" and kept() == 3.5, f"{w}: {bad} km não vale ({e}, {kept()})")
    await pg.reload()
    await pg.wait_for_timeout(900)
    await open_more(pg, "casa", computer=pc)
    e = await pg.evaluate(CHOICE, "raio")
    check(e["marca"] == ["Outro"] and e["aberto"] and e["n"] == "3,5", f"{w}: recarregada, o Outro aberto com os 3,5 ({e})")
    # um dos prontos, escrito no Outro, marca o botão dele; o toque no botão vale na hora
    await pg.fill("#raio-n", "5")
    await pg.keyboard.press("Enter")
    await pg.wait_for_timeout(300)
    e = await pg.evaluate(CHOICE, "raio")
    check(e["marca"] == ["5 km"] and not e["aberto"] and kept() == 5, f"{w}: escrito 5, fica o botão de 5 km ({e}, {kept()})")
    await pg.click('#raio [data-v="1"]')
    await pg.wait_for_timeout(500)
    check((await pg.evaluate(CHOICE, "raio"))["marca"] == ["1 km"] and kept() == 1, f"{w}: o toque em 1 km ({kept()})")
    check(where() == before and before[0] == CEP, f"{w}: o CEP e os tipos de loja como estavam ({before}, {where()})")


async def lasts(app, pg, w):
    """O Dura quanto tempo? do Agora: o pronto vale no toque; o Outro, no Salvar, e o InventarIA fica sabendo dos dias."""
    await pg.locator('#wish li[data-k="filtro de agua"] [data-comprei]').click()
    await pg.wait_for_selector("#repComprou:not([hidden])")
    e = await pg.evaluate(CHOICE, "restock-bought-op")
    check(e["ops"][-2:] == ["2 anos", "Outro"] and e["marca"] == ["Outro"] and e["n"] == "40" and e["un"] == ["Dias"], f"{w}: o de hoje, 40 dias, vem no Outro ({e})")
    m = await pg.evaluate(MEASUREMENTS, "restock-bought-op")
    check(m["alt"] == [50] and not m["cortado"] and max(m["sobra"]) <= 1 and set(m["vao"]) == {8}, f"{w}: as fileiras até a borda, 50 px ({m})")
    await pg.locator("#repComprou").screenshot(path=f"{SHOTS}/ec-outro-dura-{w}.png")
    await pg.click('#restock-bought-op [data-v="outro"]')
    await pg.fill("#restock-bought-op-n", "")
    await pg.click("#restock-bought-ok")
    e = await pg.evaluate(CHOICE, "restock-bought-op")
    check(e["faixa"] == "De 1 a 365 dias." and await pg.locator("#repComprou").is_visible(), f"{w}: sem o número, o Salvar diz a faixa ({e['faixa']})")
    await pg.fill("#restock-bought-op-n", "10")
    await pg.click('#restock-bought-op-other [data-v="semana"]')
    check(app.saved_config()["reposicao"][0]["cada"] == 40, f"{w}: escolher a unidade ainda não grava: é o Salvar")
    await pg.click("#restock-bought-ok")
    await waits(pg, "() => document.getElementById('repComprou').hidden")
    await pg.wait_for_timeout(500)
    rep = app.saved_config()["reposicao"][0]
    check((rep["cada"], rep["unidade"], rep["desde"]) == (10, "semana", day(0)), f"{w}: o A cada vira 10 semanas, a contar de hoje ({rep})")
    check({k: v for k, v in pg.sent_items[-1].items() if k != "k"} == {"nome": "Filtro de água", "dias": 70, "em": day(0)}, f"{w}: e o InventarIA fica sabendo: 70 dias ({pg.sent_items})")


async def list_dialog(app, pg, w):
    """a Lista padrão num campo Opções que fecha, o último antes do pé."""
    await pg.click("[data-lnova]")
    await pg.wait_for_selector("#list-form")
    r = await pg.evaluate("""() => { const f = document.getElementById('list-form'), k = [...f.children], o = f.querySelector('[data-lcampo="opcoes"]'), s = document.getElementById('list-default'), R = (e) => e.getBoundingClientRect();
      return {ordem: k.map((e) => e.dataset.lcampo || (e.querySelector('#list-name') ? 'nome' : e.className.includes('window-actions') ? 'pe' : '?')), tit: o.querySelector('.window-heading').textContent.replace(/\\s+/g, ' ').trim(), ic: !!o.querySelector('.window-heading > svg:not(.arrow)'),
        dir: Math.round(R(o).right - R(s).right), chave: [Math.round(R(s).width), Math.round(R(s).height)], vaos: k.slice(1).map((e, i) => Math.round(R(e).top - R(k[i]).bottom)), soltas: [...f.querySelectorAll('.switch')].filter((e) => !e.closest('[data-lcampo="opcoes"]')).length}; }""")
    check(r["ordem"] == ["nome", "icone", "opcoes", "pe"] and r["soltas"] == 0 and r["ic"], f"{w}: o Nome, o Ícone, as Opções e o pé, sem chave solta ({r})")
    check(r["tit"] == "Opções· Nenhuma" and r["dir"] == 0 and r["chave"] == [50, 30] and set(r["vaos"]) == {18}, f"{w}: a chave no fim da linha, 18 px entre os campos ({r})")
    await pg.click("#list-default")
    await pg.click('[data-ldobra="opcoes"]')
    f = await pg.evaluate("() => { const o = document.querySelector('[data-lcampo=\"opcoes\"]'); return [o.classList.contains('is-closed'), o.querySelector('.fl-val').textContent, o.querySelector('.fl-val').getClientRects().length > 0, document.getElementById('list-default').getClientRects().length]; }")
    check(f == [True, "· Lista padrão", True, 0], f"{w}: fechado, o campo diz a chave ligada ({f})")
    await shot(pg, f"opcoes-lista-{w}")
    await pg.fill("#list-name", "Mensal")
    await pg.click('#list-form button.btn[type="submit"]')
    await pg.wait_for_timeout(600)
    ls = [(x["nome"], bool(x.get("padrao"))) for x in app.saved_config()["listas"]]
    check(ls == [("Semanal", False), ("Mensal", True)], f"{w}: com o campo fechado, a chave ligada vale ({ls})")


async def measurements(app, pg, w):
    """O celular mais estreito e o notebook: as seis escolhas com o Outro aberto, sem nada cortado."""
    pc = w >= 1000
    await pg.locator('#wish li[data-k="filtro de agua"] [data-comprei]').click()
    await pg.wait_for_selector("#repComprou:not([hidden])")
    for where, ks in (("", ["restock-bought-op"]), ("opcoes", ["option-stores-every", "option-ben-every", "option-fuel-every"]), ("casa", ["raio", "estoque"])):
        if where:
            await open_more(pg, where, computer=pc)
            await pg.wait_for_timeout(200)
        for k in ks:
            e, m = await pg.evaluate(CHOICE, k), await pg.evaluate(MEASUREMENTS, k)
            check(e["marca"] == ["Outro"] and e["n"] in ("40", "10", "100", "365", "104", "12,5"), f"{w} {k}: o guardado abre no Outro ({e['n']}, {e['un']})")
            check(m["alt"] == [50] and not m["cortado"] and max(m["sobra"]) <= 1 and set(m["vao"]) == {8} and sorted(m["letra"]) == ["14px", "16px"],
                  f"{w} {k}: até a borda do campo, 50 px, a letra inteira e do mesmo tamanho ({m})")
        n, outside = await pg.evaluate(GAPS)
        check(n >= (3 if where else 2) and not outside, f"{w} {where or 'agora'}: as {n} fileiras de escolhas até a borda, sem vão no fim ({outside})")
        await shot(pg, f"outro-{where or 'agora'}-{w}")
        check(not await pg.evaluate("document.documentElement.scrollWidth > innerWidth"), f"{w} {where or 'agora'}: nada passa da largura")


async def main():
    with App(HOME, fetch=False) as app:
        async with async_playwright() as p:
            for w in (390, 1280):
                b, pg = await opens(app, p, w)
                await lasts(app, pg, w)
                await list_dialog(app, pg, w)
                await options(app, pg, w)
                await stock(app, pg, w)
                await distance(app, pg, w)
                check(not pg.errors, f"{w}: sem erros na página ({pg.errors})")
                await b.close()
            all_lists = [{"id": "sem", "nome": "Semanal", "padrao": True}, {"id": "men", "nome": "Mensal"}, {"id": "far", "nome": "Farmácia da Ana"}]
            for w in (320, 1000, 1600):  # com quatro botões nas Listas e seis combustíveis: no monitor, sobravam na última fileira
                b, pg = await opens(app, p, w, **{"raio_km": 12.5, "lojas_cada": 10, "ben_cada": 100, "comb_cada": 365, "cotidiano": {"estoque": "104semana"}, "listas": all_lists})
                await measurements(app, pg, w)
                check(not pg.errors, f"{w}: sem erros na página ({pg.errors})")
                await b.close()


asyncio.run(main())
summary()
