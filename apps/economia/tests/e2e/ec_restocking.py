# EconomIA 1.46.0: Reposição. Mais › Reposição guarda o que se compra de tempos em tempos, cada item com o seu "A cada"
# (dias, semanas ou meses). Na hora, o item aparece no cartão Hora de repor, no alto da Minha lista, com Pôr na lista e
# Já tenho (os dois recomeçam a contagem). Em Opções › Reposição, as chaves Remédios e limpeza do CronologIA e Consumíveis do
# InventarIA (desligadas de início) deixam escolher o item desses apps. Casa inventada; 390 px escuro, 320 px claro e o
# computador, sem nada passando da largura.
import asyncio
import datetime
import json
import os
import re
import zoneinfo

from playwright.async_api import async_playwright

from base_e2e import CEP, SHOTS, App, open_more, check, waits, page, summary
from test_restocking import InventariaFalso

TODAY = datetime.datetime.now(zoneinfo.ZoneInfo("America/Sao_Paulo")).date()
day = lambda n: (TODAY + datetime.timedelta(days=n)).isoformat()


def add_months(d, n):
    """O mesmo dia, n meses depois (ou o último dia desse mês), como a página."""
    m = d.month - 1 + n
    year, month = d.year + m // 12, m % 12 + 1
    end = (datetime.date(year + month // 12, month % 12 + 1, 1) - datetime.timedelta(days=1)).day
    return datetime.date(year, month, min(d.day, end))


def config():
    return {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "lista": [{"produto": "Leite integral"}],
            "reposicao": [{"id": "aaaa1", "nome": "Filtro de água", "cada": 6, "unidade": "mes", "desde": day(-200)},
                          {"id": "bbbb2", "nome": "Leite integral", "cada": 1, "unidade": "semana", "desde": day(-7)},
                          {"id": "cccc3", "nome": "Ração 15 kg", "cada": 30, "unidade": "dia", "desde": day(-10)}]}


def home(app, inv):
    """Os outros apps na pasta share da casa: o CronologIA com dois remédios e o InventarIA (de mentira) com dois consumíveis."""
    root = os.path.dirname(os.path.join(app.folder, "share"))
    for name, datum in (("cronologia", {"app": "CronologIA", "versao": "1.106.0", "remedios": [{"nome": "Vitamina D", "dose": "1 cápsula", "vezes": 1},
                                                                                           {"nome": "Antialérgico", "dose": "", "vezes": 2}]}),
                       ("inventario", {"url": inv.url, "chave": inv.key})):
        os.makedirs(os.path.join(root, name), exist_ok=True)
        with open(os.path.join(root, name, "integracao.json"), "w", encoding="utf-8") as f:
            json.dump(datum, f)


async def play(pg, sel):
    loc = pg.locator(sel).first
    await loc.scroll_into_view_if_needed()
    bx = await loc.bounding_box()
    await pg.touchscreen.tap(bx["x"] + bx["width"] / 2, bx["y"] + bx["height"] / 2)
    await pg.wait_for_timeout(450)


ROWS = "() => [...document.querySelectorAll('#restock-items .hist-row')].map((l) => [l.querySelector('b').textContent, l.querySelector('small').textContent])"
TURN = "() => [...document.querySelectorAll('#restock-now-list .restock-turn')].map((l) => [l.querySelector('b').textContent, l.querySelector('small').textContent])"
OUT_MARK = "() => document.documentElement.scrollWidth - innerWidth"
DIALOG = "() => !document.getElementById('window').hidden && document.getElementById('window-body').contains(document.getElementById('restock-form'))"


async def new_one(pg):
    """A Nova reposição abre o formulário na janela. O + do meio da barra no celular e o Adicionar do alto no computador. Nem com a lista vazia há o
    botão do fim."""
    if await pg.locator('.top-acts [data-acao="adicionar"]').is_visible():
        await pg.click('.top-acts [data-acao="adicionar"]')
    else:
        await pg.click("#tabAdd")
    await waits(pg, DIALOG)


async def closed(pg):
    await waits(pg, "() => document.getElementById('window').hidden && document.getElementById('restock-form-house').contains(document.getElementById('restock-form'))")


async def notice(pg, *has):
    """O aviso na tela. Com as frases que ele traz, espera por elas até 8 s: o de antes fica até o servidor responder."""
    text = ""
    for _ in range(32):
        await pg.wait_for_timeout(250)
        text = (await pg.locator("#toast").inner_text()).strip()
        if all(t in text for t in has):
            break
    return text


async def everything(p, inv):
    """390 px, do começo ao fim."""
    with App(config(), fetch=False) as app:
        home(app, inv)
        b, pg = await page(p)
        await pg.goto(app.url)
        await pg.wait_for_timeout(1200)
        # ---- a Minha lista: o cartão Hora de repor
        card = pg.locator("#repAgora")
        # O cartão Para repor (até a 1.133.0, Hora de repor), com o quando em cada linha
        check(await card.is_visible() and (await pg.locator("#h-repagora").inner_text()).strip() == "Para repor"
              and await pg.locator("#h-repagora .h-ic svg").count() == 1, "o cartão Para repor na Minha lista, com o ícone")
        check((await pg.locator("#restock-now-n").inner_text()).strip().lower() == "2 itens", "a contagem: 2 itens")
        occasion = await pg.evaluate(TURN)
        is_expired = add_months(TODAY - datetime.timedelta(days=200), 6).strftime("%d/%m")
        check(occasion == [["Filtro de água", f"Venceu em {is_expired}"], ["Leite integral", "Hora de repor"]], f"o vencido e o do dia, o mais atrasado primeiro; a ração, daqui a 20 dias, fica de fora ({occasion})")
        # O que já está na lista tem o Tirar da lista, marcado
        lt = await pg.evaluate("() => { const b = document.querySelector('[data-rep-por=\"bbbb2\"]'); return [b.textContent.trim(), b.getAttribute('aria-pressed')]; }")
        check(lt == ["Tirar da lista", "true"] and await pg.locator("#restock-now-all").is_hidden(), f"o leite, já na lista: Tirar da lista; um só faltando, sem o Pôr todos ({lt})")
        order = await pg.evaluate("() => [...document.querySelectorAll('#v-lista > section')].filter((s) => s.getClientRects().length).map((s) => s.id || s.getAttribute('aria-labelledby') || s.className)")
        check(order.index("repAgora") < order.index("h-lista"), f"antes dos Itens da lista ({order})")
        bt = await pg.evaluate("() => [...document.querySelectorAll('#restock-now-list .restock-turn:first-child button')].map((x) => { const r = x.getBoundingClientRect(); return [x.textContent.trim(), Math.round(r.width), Math.round(r.height), Math.round(r.top), !!x.querySelector('svg')]; })")
        check([x[0] for x in bt] == ["Pôr na lista", "Já tenho"] and abs(bt[0][1] - bt[1][1]) <= 1 and bt[0][2] == bt[1][2] == 50 and bt[0][3] == bt[1][3] and bt[0][4] and bt[1][4],
              f"Pôr na lista e Já tenho lado a lado, do mesmo tamanho, com 50 px e o ícone ({bt})")
        check(await pg.evaluate(OUT_MARK) <= 0, "nada passa da largura")
        await card.screenshot(path=f"{SHOTS}/ec-reposicao-agora-390.png")
        # Já tenho: sai do cartão e a contagem recomeça hoje
        await pg.click('[data-rep-tenho="bbbb2"]')
        check("em 7 dias" in await notice(pg, "Leite integral", "em 7 dias"), f"Já tenho: o aviso diz quando volta ({await notice(pg)})")
        await waits(pg, "() => document.querySelectorAll('#restock-now-list .restock-turn').length === 1")
        check((await pg.locator("#restock-now-n").inner_text()).strip().lower() == "1 item", "ficou 1 item")
        await waits(pg, "() => true")
        await pg.wait_for_timeout(400)
        was_saved = {r["id"]: r for r in app.saved_config()["reposicao"]}
        check(was_saved["bbbb2"]["desde"] == day(0) and was_saved["aaaa1"]["desde"] == day(-200), f"guardado: o tempo do leite conta de hoje ({was_saved['bbbb2']})")
        # Pôr na lista: entra na lista, o cartão some
        await pg.click('[data-rep-por="aaaa1"]')
        check("entrou na lista" in await notice(pg, "entrou na lista"), f"Pôr na lista: o aviso ({await notice(pg)})")
        check(await card.is_hidden(), "nada mais na hora: o cartão some")
        await pg.wait_for_timeout(400)
        c = app.saved_config()
        check([i["produto"] for i in c["lista"]] == ["Leite integral", "Filtro de água"] and {r["id"]: r["desde"] for r in c["reposicao"]}["aaaa1"] == day(0),
              f"o item entrou na lista e o tempo dele recomeçou ({[i['produto'] for i in c['lista']]})")
        check("Filtro de água" in await pg.locator("#wish").inner_text(), "e aparece nos Itens da lista")
        # ---- Mais › Reposição
        await pg.click('.tabbar [data-view="mais"]')
        rows = await pg.evaluate("() => [...document.querySelectorAll('#more-menu .menu-row')].map((r) => [r.dataset.mais, r.querySelector('.mb b').textContent, r.querySelector('.mb > span').textContent, !!r.querySelector('.h-ic svg')])")
        check(rows[1] == ["reposicao", "Reposição", "O que comprar de novo de tempos em tempos.", True] and [x[0] for x in rows] == ["lojas", "reposicao", "combustivel", "graficos", "relatorio", "config", "sobre"],
              f"Reposição no menu de Mais, depois de Lojas ({rows})")
        await pg.click('#more-menu [data-mais="reposicao"]')
        await waits(pg, "() => history.state && history.state.tela === 'reposicao'")
        check((await pg.locator("#screenTitle").inner_text()).strip() == "Reposição" and await pg.locator("#mp-reposicao").is_visible()
              and await pg.locator("#more-tabs").is_hidden(), "a tela Reposição, sem as abas de Configurações")
        # O título da tela com o ícone num quadrado de 44 px; o cabeçalho do cartão com 23 px, peso 700 e o quadrado de 38 px
        top_edge = await pg.evaluate("() => { const t = document.querySelector('#screenTitle .screen-ic'), h = document.querySelector('#restock-items .restock-grp h2'), c = getComputedStyle(h); return [t ? Math.round(t.getBoundingClientRect().width) : 0, getComputedStyle(document.getElementById('screenTitle')).fontSize, c.fontSize, c.fontWeight, Math.round(h.querySelector('.h-ic').getBoundingClientRect().width)]; }")
        check(top_edge == [44, "34px", "23px", "700", 38], f"o título da tela e o cabeçalho no padrão da família ({top_edge})")
        # O Procurar e o Abrir tudo no alto, o Agrupar por (de início, Categoria) e cada grupo num cartão
        top2 = await pg.evaluate("""() => { const l = document.getElementById('restock-line'), d = document.getElementById('restock-fold-all');
            return [!l.hidden, document.getElementById('restock-search').placeholder, !d.hidden && d.textContent.trim(), l.contains(d),
                    [...document.querySelectorAll('#restock-grouping [data-rep-agrupar]')].map((b) => [b.dataset.repAgrupar, b.getAttribute('aria-pressed')]),
                    [...document.querySelectorAll('#restock-items .restock-grp')].map((g) => Number(g.querySelector('.sec-n').textContent)).reduce((a, b) => a + b, 0),
                    document.querySelectorAll('#restock-items #repNova').length, document.getElementById('tabAdd').getAttribute('aria-label')]; }""")
        check(top2 == [True, "Procurar", "Fechar tudo", True, [["categoria", "true"], ["quando", "false"], ["origem", "false"], ["nenhum", "false"]], 3, 0, "Adicionar: nova reposição"],
              f"o Procurar e o Fechar tudo na mesma linha, o Agrupar por na Categoria, os 3 itens nos grupos; sem a Nova reposição no fim, o + do meio é ela ({top2})")
        # No celular, as quatro escolhas em duas linhas, com a letra de sempre (a do título do campo), o ícone e nada cortado
        ag = await pg.evaluate("""() => { const bs = [...document.querySelectorAll('#restock-grouping [data-rep-agrupar]')], tops = new Set(bs.map((b) => Math.round(b.getBoundingClientRect().top)));
            return [tops.size, bs.map((b) => getComputedStyle(b.querySelector('span')).fontSize), bs.every((b) => b.querySelector('svg') && getComputedStyle(b.querySelector('svg')).display !== 'none'),
                    bs.filter((b) => b.scrollWidth > b.clientWidth + 1).length, bs.every((b) => Math.round(b.getBoundingClientRect().height) >= 50)]; }""")
        check(ag[0] == 2 and len(set(ag[1])) == 1 and float(ag[1][0][:-2]) >= 14 and ag[2] and ag[3] == 0 and ag[4], f"o Agrupar por em duas linhas, a letra de 14 px, com o ícone, nada cortado, 50 px ({ag})")
        # A linha como a dos postos (10 px em cima e embaixo, a de baixo com 14 px) e o Procurar com o fundo cinza, não o da página
        lin = await pg.evaluate("""() => { const r = document.querySelector('#restock-items .hist-row'), s = getComputedStyle(r), m = getComputedStyle(r.querySelector('.hist-add small'));
            const b = getComputedStyle(document.getElementById('restock-search')).backgroundColor, f = getComputedStyle(document.body).backgroundColor;
            return [s.paddingTop, s.paddingBottom, m.fontSize, b !== f]; }""")
        check(lin == ["10px", "10px", "14px", True], f"a linha da Reposição no padrão e o Procurar cinza ({lin})")
        await pg.fill("#restock-search", "leite")
        await waits(pg, "() => document.querySelectorAll('#restock-items .hist-row').length === 1")
        check((await pg.evaluate(ROWS))[0][0] == "Leite integral", "o Procurar deixa só o que casa")
        await pg.fill("#restock-search", "zzz")
        await waits(pg, "() => !document.getElementById('restock-nothing').hidden")
        check(await pg.locator("#restock-items .hist-row").count() == 0, "sem nada que case, o aviso")
        await pg.fill("#restock-search", "")
        await waits(pg, "() => document.querySelectorAll('#restock-items .hist-row').length === 3")
        await pg.click('#restock-grouping [data-rep-agrupar="nenhum"]')
        await waits(pg, "() => document.querySelectorAll('#restock-items .restock-grp').length === 1")
        check((await pg.locator("#restock-items .restock-grp h2").inner_text()).replace("3", "").strip() == "Itens da reposição", "Nenhum: um cartão só, Itens da reposição")
        ls = await pg.evaluate(ROWS)
        check(ls == [["Leite integral", "A cada 1 semana · em 7 dias"], ["Ração 15 kg", "A cada 30 dias · em 20 dias"], ["Filtro de água", "A cada 6 meses · em " + add_months(TODAY, 6).strftime("%d/%m")]],
              f"os itens, do que volta antes para o que volta depois ({ls})")
        # Com a lista, sem a Nova reposição no fim (o + do meio cria) e nenhum campo à vista
        nv = await pg.evaluate("""() => [document.querySelectorAll('#repNova').length, document.querySelectorAll('#mp-reposicao .field:not([type="search"])').length - document.querySelectorAll('#restock-form-house .field').length]""")
        check(nv == [0, 0], f"sem a Nova reposição no fim da lista; nenhum campo à vista ({nv})")
        await new_one(pg)
        check((await pg.locator("#window-heading-txt").inner_text()).strip() == "Nova reposição" and await pg.locator("#window-ic svg").count() == 1, "a janela Nova reposição, com o ícone")
        check(await pg.locator("#restock-source").is_hidden(), "sem as chaves de Opções, nada de escolher de outro app")
        # Sem o Cancelar; a nova com o Adicionar, com o ícone e 50 px
        bt = await pg.evaluate("() => { const x = document.getElementById('restock-save'), r = x.getBoundingClientRect(); return [x.textContent.trim(), x.querySelectorAll('svg').length, Math.round(r.height), !!document.getElementById('repCancelar')]; }")
        check(bt == ["Adicionar", 1, 50, False], f"a Nova reposição com o Adicionar, um ícone e 50 px ({bt})")
        tit = await pg.evaluate("() => [...document.querySelectorAll('#restock-form .window-heading')].map((t) => { const c = getComputedStyle(t), i = t.querySelector('svg').getBoundingClientRect(); return [t.childNodes[1].textContent.trim(), c.fontSize, c.fontWeight, Math.round(i.width)]; })")
        check(tit == [["Item", "14px", "500", 18], ["A cada", "14px", "500", 18]], f"os títulos dos campos no padrão da família: 14 px, peso 500, o ícone de 18 px ({tit})")
        # o A cada fecha pelo título, com o escolhido ao lado; o Item (o nome) não fecha
        await pg.click("#restock-every-heading")
        check(await pg.locator("#restock-every").is_hidden() and (await pg.locator("#restock-every-val").inner_text()).strip() == "· 30 dias", "fechado, o A cada mostra «· 30 dias»")
        check("cada" in await pg.evaluate("localStorage.getItem('economia.campos')"), "o aparelho lembra")
        await pg.click("#restock-every-heading")
        check(await pg.locator("#restock-every").is_visible() and await pg.locator("#restock-every-val").is_hidden(), "aberto de novo")
        check(await pg.locator('#restock-form label[for="restock-name"] .arrow').count() == 0, "o Item não fecha")
        await pg.screenshot(path=f"{SHOTS}/ec-reposicao-nova-390.png")
        # o Voltar do celular fecha a janela e fica na Reposição
        await pg.go_back()
        await closed(pg)
        check(await pg.locator("#mp-reposicao").is_visible(), "o Voltar fecha a janela e fica na Reposição")
        await new_one(pg)
        # o que não vale
        await pg.click("#restock-save")
        check(await notice(pg, "Escreva o item.") == "Escreva o item.", "sem nome: pede o item")
        await pg.fill("#restock-name", "ração 15 KG")
        await pg.click("#restock-save")
        check("já está na reposição" in await notice(pg, "já está na reposição"), f"o mesmo item duas vezes: não ({await notice(pg)})")
        await pg.fill("#restock-every", "0")
        await pg.fill("#restock-name", "Sabão em pó")
        await pg.click("#restock-save")
        check(await notice(pg, "A cada quanto? De 1 a 365.") == "A cada quanto? De 1 a 365.", "A cada 0: não")
        # um item digitado, a cada 2 semanas
        await pg.fill("#restock-every", "2")
        check([t.strip() for t in await pg.locator("#restock-unit-choice button").all_inner_texts()] == ["Dias", "Semanas", "Meses"], "dias, semanas ou meses, em botões (1.144.0)")
        await play(pg, '#restock-unit-choice [data-v="semana"]')
        await pg.click("#restock-save")
        check("em 14 dias" in await notice(pg, "Sabão em pó", "em 14 dias"), f"adicionado: o aviso diz quando volta ({await notice(pg)})")
        ls = await pg.evaluate(ROWS)
        await closed(pg)
        check(["Sabão em pó", "A cada 2 semanas · em 14 dias"] in ls and len(ls) == 4 and await pg.input_value("#restock-name") == "" and await pg.input_value("#restock-every") == "30",
              f"entrou na lista da tela, a janela fechou e o campo ficou limpo ({ls})")
        check(await pg.evaluate("() => !(history.state && history.state.janela)"), "sem a entrada da janela no histórico")
        await pg.wait_for_timeout(400)
        new_item = [r for r in app.saved_config()["reposicao"] if r["nome"] == "Sabão em pó"][0]
        check((new_item["cada"], new_item["unidade"], new_item["desde"], "origem" in new_item) == (2, "semana", day(0), False), f"guardado ({new_item})")
        # Mudou e fechou sem salvar: a pergunta
        await new_one(pg)
        await pg.click("#window-x")
        check(await pg.is_hidden("#window"), "sem mudança, o X fecha direto")
        await new_one(pg)
        await pg.fill("#restock-name", "Detergente")
        await pg.click("#window-x")
        check(await pg.is_visible("#leave-window"), "mudou: o X pergunta Salvar as mudanças?")
        # o PADROES.md: o Voltar com a pergunta aberta fecha a janela sem salvar
        await pg.go_back(); await pg.wait_for_timeout(300)
        check(await pg.is_hidden("#leave-window") and await pg.is_hidden("#window") and not [r for r in app.saved_config()["reposicao"] if r["nome"] == "Detergente"],
              "o Voltar com a pergunta aberta fecha a janela sem salvar")
        await new_one(pg)
        await pg.fill("#restock-name", "Detergente")
        await pg.go_back(); await pg.wait_for_timeout(300)
        check(await pg.is_visible("#leave-window") and await pg.is_visible("#window"), "o Voltar na janela com mudança pergunta, e a janela fica")
        await pg.click("#leave-discard-button"); await pg.wait_for_timeout(300)
        check(await pg.is_hidden("#window") and not [r for r in app.saved_config()["reposicao"] if r["nome"] == "Detergente"], "Descartar fecha sem salvar")
        # Na nova, o Adicionar e abrir outro à esquerda do Adicionar, do mesmo tamanho; grava e deixa a janela aberta, limpa, com o A cada de antes
        await new_one(pg)
        bt = await pg.evaluate("""() => { const o = document.getElementById('restock-other'), a = document.getElementById('restock-save'), ro = o.getBoundingClientRect(), ra = a.getBoundingClientRect();
          return [o.hidden, o.textContent.trim(), o.querySelectorAll('svg').length, Math.round(ro.width) === Math.round(ra.width), Math.round(ro.top) === Math.round(ra.top), ro.left < ra.left]; }""")
        check(bt == [False, "Adicionar e abrir outro", 1, True, True, True], f"o Adicionar e abrir outro, com o ícone, à esquerda do Adicionar ({bt})")
        await pg.fill("#restock-name", "Esponja de aço")
        await pg.fill("#restock-every", "3")
        await pg.click("#restock-other")
        check(await notice(pg, "Adicionado. Pode adicionar o próximo.") == "Adicionado. Pode adicionar o próximo.", f"o aviso do próximo ({await notice(pg)})")
        check(await pg.is_visible("#window") and await pg.input_value("#restock-name") == "" and await pg.input_value("#restock-every") == "3", "a janela fica, sem o nome, com o A cada")
        await pg.wait_for_timeout(400)
        check([r for r in app.saved_config()["reposicao"] if r["nome"] == "Esponja de aço"], "guardada")
        await pg.click("#window-x")
        check(await pg.is_hidden("#window"), "sem mudança depois, o X fecha direto")
        esp = [r for r in app.saved_config()["reposicao"] if r["nome"] == "Esponja de aço"][0]
        await pg.click(f'#restock-items [data-rep="{esp["id"]}"]')
        await waits(pg, DIALOG)
        check(await pg.locator("#restock-other").is_hidden(), "ao editar, sem o Adicionar e abrir outro")
        await pg.click("#restock-delete")
        await closed(pg)
        await pg.wait_for_timeout(400)
        # ---- Opções › Reposição: as chaves
        await open_more(pg, "opcoes")
        await waits(pg, "() => document.getElementById('option-rep-cron-st').textContent !== ''")
        sec = pg.locator('section[aria-labelledby="h-oprep"]')
        await sec.scroll_into_view_if_needed()
        tit = await sec.evaluate("(s) => [...s.querySelectorAll('.set-t')].map((t) => [t.textContent.trim(), !!t.querySelector('svg')])")
        check(tit == [["Remédios e limpeza do CronologIA", True], ["Consumíveis do InventarIA", True]] and (await pg.locator("#h-oprep").inner_text()).strip() == "Reposição",
              f"Opções › Reposição: as duas chaves, cada uma com o ícone ({tit})")
        check(not await pg.is_checked("#option-rep-cron") and not await pg.is_checked("#option-rep-inv")
              and [(await pg.locator(i).inner_text()).strip() for i in ("#option-rep-cron-st", "#option-rep-inv-st")] == ["Os remédios do CronologIA entram na escolha da Reposição.", "Os consumíveis do InventarIA entram na escolha da Reposição."], "desligadas de início: o que fazem")
        check(inv.requests == [], "desligado, o InventarIA nem é chamado")
        await pg.click("#option-rep-cron")
        await waits(pg, "() => document.getElementById('option-rep-cron-st').textContent === '2 remédios.'")
        check(await pg.get_attribute("#option-rep-cron-st", "class") == "ai-st ok" and await pg.get_attribute("#option-rep-inv-st", "class") == "ai-st", "Remédios e limpeza do CronologIA ligado: 2 remédios., com o ponto aceso")
        await pg.click("#option-rep-inv")
        await waits(pg, "() => document.getElementById('option-rep-inv-st').textContent === '2 consumíveis.'")
        check(inv.requests and inv.requests[-1][1] == "Bearer " + inv.key, "Consumíveis do InventarIA ligado: 2 consumíveis., pedidos com a chave")
        check(await pg.evaluate(OUT_MARK) <= 0, "Opções: nada passa da largura")
        await sec.screenshot(path=f"{SHOTS}/ec-reposicao-opcoes-390.png")
        check(app.saved_config()["repor"] == {"cronologia": True, "inventario": True, "memoria": False, "sair": False, "limite": False, "limite_cat": "", "casa": False, "alergia": False, "generico": False, "fotos": False}, "as chaves ficam guardadas")
        # ---- Opções › Lista de compras › Receitas do MemorIA
        lis = pg.locator("#opListaSec")
        check(not await pg.is_checked("#option-recipes") and await lis.locator(".set-t:has([for=option-recipes]) svg").count() == 1, "Receitas do MemorIA: desligada de início, com o ícone")
        await pg.click("#option-recipes")
        await waits(pg, "() => estado.repor.memoria === true") if await pg.evaluate("() => typeof estado !== 'undefined'") else await pg.wait_for_timeout(600)
        await pg.wait_for_timeout(500)
        check(app.saved_config()["repor"]["memoria"] is True, "Receitas do MemorIA ligada e guardada")
        await lis.scroll_into_view_if_needed()
        await lis.screenshot(path=f"{SHOTS}/ec-opcoes-receitas-390.png")
        # ---- escolher de outro app
        await open_more(pg, "reposicao")
        await new_one(pg)
        await waits(pg, "() => !document.getElementById('restock-source').hidden")
        await play(pg, "#restock-source")
        sheet = pg.locator(".ss-wrap.in .ss-sheet")
        groups = [(t or "").strip() for t in await sheet.locator(".ss-group").all_text_contents()]
        ops = [t.strip() for t in await sheet.locator(".ss-opt").all_inner_texts()]
        check(groups == ["Remédios e limpeza do CronologIA", "Consumíveis do InventarIA"]
              and ops == ["Escolher de outro módulo", "Vitamina D · 1 cápsula", "Antialérgico", "Pasta de polir · Manutenção", "Pilhas AA"], f"a janela do app, com os remédios e os consumíveis ({groups} {ops})")
        await pg.screenshot(path=f"{SHOTS}/ec-reposicao-escolher-390.png")
        await play(pg, ".ss-opt >> nth=1")
        # Cada escolhido vira uma linha em cima do campo; o repetido não; o X tira
        rows = "() => [...document.querySelectorAll('#restock-several .restock-several-n')].map((x) => x.textContent)"
        check(await pg.evaluate(rows) == ["Vitamina D"] and await pg.input_value("#restock-name") == "" and await pg.input_value("#restock-source") == "", "escolher cria a linha")
        await play(pg, "#restock-source")
        await play(pg, ".ss-opt >> nth=2")
        await play(pg, "#restock-source")
        await play(pg, ".ss-opt >> nth=1")
        check(await pg.evaluate(rows) == ["Vitamina D", "Antialérgico"], "a segunda linha; a repetida não entra")
        alt = await pg.evaluate("() => [...document.querySelectorAll('#restock-several .restock-varies')].map((x) => Math.round(x.getBoundingClientRect().height))")
        check(alt == [50, 50], f"as linhas na altura dos campos ({alt})")
        await pg.screenshot(path=f"{SHOTS}/ec-reposicao-varios-390.png")
        await pg.click('#restock-several [data-rep-tira="1"]')
        check(await pg.evaluate(rows) == ["Vitamina D"], "o X tira a linha")
        await pg.fill("#restock-every", "2")
        await play(pg, '#restock-unit-choice [data-v="mes"]')
        await pg.click("#restock-save")
        await closed(pg)
        await pg.wait_for_timeout(300)
        vit = [r for r in app.saved_config()["reposicao"] if r["nome"] == "Vitamina D"][0]
        check((vit["cada"], vit["unidade"], vit.get("origem")) == (2, "mes", "cronologia"), f"guardado com o app de onde veio ({vit})")
        check(await pg.evaluate("() => [...document.querySelectorAll('#restock-items .hist-row')].filter((l) => l.querySelector('.restock-from')).map((l) => l.querySelector('.restock-from').textContent)") == ["CronologIA"],
              "a linha diz de qual app é")
        # O Escolher de outro app só na Nova reposição
        await pg.locator("#restock-items .hist-row", has_text="Vitamina D").locator("[data-rep]").click()
        await waits(pg, DIALOG)
        check((await pg.locator("#window-heading-txt").inner_text()).strip() == "Editar reposição" and await pg.locator("#restock-source").is_hidden(), "o Editar reposição sem o Escolher de outro app")
        await pg.go_back()
        await closed(pg)
        await new_one(pg)
        check(await pg.locator("#restock-source").is_visible(), "a Nova reposição, com ele")
        await play(pg, "#restock-source")
        ops = [t.strip() for t in await pg.locator(".ss-wrap.in .ss-opt").all_inner_texts()]
        check("Vitamina D · 1 cápsula" not in ops and len(ops) == 4, f"o que já está na reposição sai da escolha ({ops})")
        await play(pg, ".ss-opt >> nth=3")
        check(await pg.evaluate(rows) == ["Pilhas AA"], "um consumível do InventarIA")
        check((await pg.input_value("#restock-every"), await pg.input_value("#restock-unit")) == ("6", "mes"), "1.46.3: o A cada já vem com a duração estimada do InventarIA (180 dias = 6 meses)")
        await pg.fill("#restock-name", "Pilhas AAA")
        await pg.click("#restock-save")
        await pg.wait_for_timeout(500)
        saved_items = {r["nome"]: r for r in app.saved_config()["reposicao"]}
        pill_el = saved_items["Pilhas AAA"]
        check("origem" not in pill_el and saved_items["Pilhas AA"].get("origem") == "inventario", f"1.143.0: a linha e o escrito vão juntos; o escrito sem o app ({pill_el})")
        check((saved_items["Pilhas AA"]["cada"], saved_items["Pilhas AA"]["unidade"], pill_el["cada"], pill_el["unidade"]) == (6, "mes", 6, "mes"), "os dois com o mesmo A cada")
        # ---- editar e apagar
        await pg.click(f'#restock-items [data-rep="{vit["id"]}"]')
        await waits(pg, DIALOG)
        check(await pg.input_value("#restock-name") == "Vitamina D" and await pg.input_value("#restock-every") == "2" and await pg.input_value("#restock-unit") == "mes"
              and (await pg.locator("#window-heading-txt").inner_text()).strip() == "Editar reposição", "tocar no item abre a janela Editar reposição")
        check((await pg.locator("#restock-save").inner_text()).strip() == "Salvar", "a que já existe com o Salvar (1.87.3)")
        await pg.click("#window-x")  # Sem o Cancelar, o X fecha
        await closed(pg)
        check(await pg.input_value("#restock-name") == "" and await pg.evaluate("() => !(history.state && history.state.janela)"), "o X fecha a janela, sem mudar nada")
        await pg.click(f'#restock-items [data-rep="{vit["id"]}"]')
        await waits(pg, DIALOG)
        await pg.fill("#restock-every", "3")
        await pg.click("#restock-save")
        await closed(pg)
        await pg.wait_for_timeout(300)
        vit2 = [r for r in app.saved_config()["reposicao"] if r["nome"] == "Vitamina D"][0]
        check((vit2["id"], vit2["cada"], vit2["desde"], vit2.get("origem")) == (vit["id"], 3, vit["desde"], "cronologia"), f"editado: o mesmo item, a cada 3 meses, sem recomeçar o tempo ({vit2})")
        n = await pg.locator("#restock-items .hist-row").count()
        # O Apagar fica no Editar
        check(await pg.locator("[data-rep-rm]").count() == 0, "a linha não tem mais o X")
        await pg.click(f'#restock-items [data-rep="{pill_el["id"]}"]')
        await waits(pg, DIALOG)
        check(await pg.evaluate("(() => { const a = document.getElementById('restock-delete'); return !a.hidden && a.classList.contains('risk') && a.getAttribute('aria-label') === 'Apagar'; })()"), "o Apagar vermelho no Editar reposição")
        await pg.click("#restock-delete")
        await closed(pg)
        check("saiu da reposição" in await notice(pg, "saiu da reposição") and await pg.locator("#restock-items .hist-row").count() == n - 1, "Apagar tira da reposição")
        await pg.wait_for_timeout(400)
        check("Pilhas AAA" not in [r["nome"] for r in app.saved_config()["reposicao"]], "e do que está guardado")
        check(await pg.evaluate(OUT_MARK) <= 0, "Reposição: nada passa da largura")
        await pg.locator("#mp-reposicao").screenshot(path=f"{SHOTS}/ec-reposicao-390.png")
        # desligar a chave: a escolha some, os itens ficam
        await open_more(pg, "opcoes")
        await pg.click("#option-rep-cron")
        await pg.click("#option-rep-inv")
        await waits(pg, "() => document.getElementById('option-rep-inv-st').textContent === 'Os consumíveis do InventarIA entram na escolha da Reposição.'")
        await open_more(pg, "reposicao")
        await pg.wait_for_timeout(500)
        await new_one(pg)
        check(await pg.locator("#restock-source").is_hidden() and "Vitamina D" in [x[0][:10] for x in await pg.evaluate(ROWS)], "chaves desligadas: sem a escolha, e o item que veio de lá continua")
        await pg.click("#window-x")
        await closed(pg)
        # o Voltar do celular volta ao menu
        await pg.go_back()
        await waits(pg, "() => !document.getElementById('more-menu').hidden")
        check((await pg.locator("#screenTitle").inner_text()).strip() == "Mais", "o Voltar do celular volta ao menu de Mais")
        check(not pg.errors, f"sem erros na página {pg.errors}")
        await b.close()


async def other_ones(p, inv):
    """320 px claro e o computador: nada cortado nem fora da largura; sem os outros apps na casa, as chaves dizem."""
    for width, dark_tone in ((320, False), (1280, True)):
        pc, tag = width >= 1000, f"{width} px"
        cfg = dict(config(), repor={"cronologia": True, "inventario": True})
        with App(cfg, fetch=False) as app:
            b, pg = await page(p, width=width, height=900 if pc else 720, dark_tone=dark_tone, tap=not pc)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1200)
            check(await pg.locator("#repAgora").is_visible() and await pg.evaluate(OUT_MARK) <= 0, f"{tag}: o Hora de repor, sem passar da largura")
            cut_text = await pg.evaluate("() => [...document.querySelectorAll('#repAgora button')].filter((x) => x.scrollWidth > x.clientWidth + 1).map((x) => x.textContent)")
            bt = await pg.evaluate("() => [...document.querySelectorAll('#restock-now-list .restock-turn:first-child button')].map((x) => { const r = x.getBoundingClientRect(); return [Math.round(r.width), Math.round(r.height), Math.round(r.top)]; })")
            check(cut_text == [] and abs(bt[0][0] - bt[1][0]) <= 1 and bt[0][1:] == bt[1][1:], f"{tag}: os botões inteiros, iguais e alinhados ({bt} {cut_text})")
            await pg.locator("#repAgora").screenshot(path=f"{SHOTS}/ec-reposicao-agora-{width}.png")
            await open_more(pg, "reposicao", pc)
            await pg.wait_for_timeout(500)
            check(len(await pg.evaluate(ROWS)) == 3 and await pg.evaluate(OUT_MARK) <= 0, f"{tag}: a tela Reposição")
            nv = await pg.locator("#repNova").count()
            # Sem o botão do fim; o Adicionar do alto (no computador) e o + do meio da barra (no celular) são a Nova reposição
            if pc:
                top_edge = pg.locator('.top-acts [data-acao="adicionar"]')
                txt, lbl, tit = (await top_edge.inner_text()).strip(), await top_edge.get_attribute("aria-label"), await top_edge.get_attribute("title")
                check(nv == 0 and txt == "Adicionar" and lbl == "Adicionar: nova reposição" and tit == "Nova reposição",
                      f"{tag}: sem o botão do fim; o Adicionar do alto é a Nova reposição ({nv} {txt} {lbl} {tit})")
            else:
                lbl = await pg.get_attribute("#tabAdd", "aria-label")
                check(nv == 0 and lbl == "Adicionar: nova reposição" and await pg.locator("#tabAdd").is_visible(), f"{tag}: sem o botão do fim; o + do meio é a Nova reposição ({nv} {lbl})")
            await pg.locator("#mp-reposicao").screenshot(path=f"{SHOTS}/ec-reposicao-{width}.png")
            await new_one(pg)
            check(await pg.locator("#restock-source").is_hidden() and await pg.evaluate(OUT_MARK) <= 0, f"{tag}: sem os outros apps na casa, sem a escolha; a janela sem passar da largura")
            hdr = await pg.evaluate("() => { const a = document.getElementById('restock-every').getBoundingClientRect(), u = document.querySelector('#restock-unit-choice button').getBoundingClientRect(), n = document.getElementById('restock-name').getBoundingClientRect(); return [Math.round(a.height), Math.round(u.height), Math.round(n.height), Math.round(a.top), Math.round(u.top), u.right <= n.right + 1]; }")
            # A unidade em botões; no celular, embaixo do número (8 px), e no computador, na mesma linha
            check(hdr[0] == hdr[1] == hdr[2] and hdr[4] - hdr[3] == (0 if width >= 600 else 58) and hdr[5], f"{tag}: o número e a unidade da altura do campo, na mesma linha no computador ({hdr})")
            # O formulário e o Adicionar na largura da janela
            lg = await pg.evaluate("() => { const c = document.getElementById('window-body').getBoundingClientRect(), f = document.getElementById('restock-form').getBoundingClientRect(), s = document.getElementById('restock-save').getBoundingClientRect(), o = document.getElementById('restock-other').getBoundingClientRect(); return [Math.round(c.width), Math.round(f.width), Math.round(s.right - o.left), Math.round(o.width - s.width)]; }")
            # Na nova, o Adicionar e abrir outro e o Adicionar dividem a largura, do mesmo tamanho
            check(lg[0] - lg[1] < 60 and abs(lg[1] - lg[2]) <= 1 and abs(lg[3]) <= 1, f"{tag}: o formulário, e o Adicionar e abrir outro com o Adicionar, na largura da janela ({lg})")
            await pg.screenshot(path=f"{SHOTS}/ec-reposicao-nova-{width}.png")
            await pg.click("#window-x")
            await closed(pg)
            await open_more(pg, "opcoes", pc)
            await waits(pg, "() => document.getElementById('option-rep-cron-st').textContent !== ''")
            st = [(await pg.locator(i).inner_text()).strip() for i in ("#option-rep-cron-st", "#option-rep-inv-st")]
            check(st == ["O CronologIA não está nesta casa.", "O InventarIA não está nesta casa."], f"{tag}: sem os apps na casa, as chaves dizem ({st})")
            # o CronologIA de antes da 1.106.0 e o InventarIA que não liga os consumíveis
            home(app, inv)
            root = os.path.dirname(os.path.join(app.folder, "share"))
            with open(os.path.join(root, "cronologia", "integracao.json"), "w", encoding="utf-8") as f:
                json.dump({"app": "CronologIA", "versao": "1.105.1"}, f)
            inv.response = (200, {"versao": "1.81.0", "ligado": False, "consumiveis": []})
            await open_more(pg, "reposicao", pc)
            await open_more(pg, "opcoes", pc)
            await waits(pg, "() => document.getElementById('option-rep-inv-st').textContent.indexOf('Ligue') === 0")
            st = [(await pg.locator(i).inner_text()).strip() for i in ("#option-rep-cron-st", "#option-rep-inv-st")]
            check(st == ["Atualize o CronologIA (1.106.0 ou mais novo).", "Ligue Usar consumíveis no InventarIA."], f"{tag}: o que falta no outro app ({st})")
            check(await pg.get_attribute("#option-rep-cron-st", "class") == "ai-st error", f"{tag}: o que falta, em destaque")
            inv.response = None
            check(await pg.evaluate(OUT_MARK) <= 0, f"{tag}: Opções sem passar da largura")
            check(not pg.errors, f"{tag}: sem erros na página {pg.errors}")
            await b.close()


async def in_notebook(p):
    """Em telas de 1000 a 1366 px, o Para repor em duas colunas escrevia o nome uma letra por linha, com os botões por cima. O nome fica inteiro, e
    os botões descem para baixo dele quando não cabem ao lado."""
    cfg = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "lista": [], "reposicao": [
        {"id": "aaaa1", "nome": "Filtro de água da geladeira", "cada": 6, "unidade": "mes", "desde": day(-200)},
        {"id": "bbbb2", "nome": "Ração para cachorro adulto 15 kg", "cada": 1, "unidade": "semana", "desde": day(-7)},
        {"id": "cccc3", "nome": "Pilhas AA", "cada": 30, "unidade": "dia", "desde": day(-31)}]}
    measures = """() => [...document.querySelectorAll('#restock-now-list .restock-turn')].map((l) => { const q = l.getBoundingClientRect(), b = l.querySelector('b').getBoundingClientRect(),
      bt = [...l.querySelectorAll('.row-form > button')].map((x) => x.getBoundingClientRect());
      return {nome: Math.round(b.width), linhas: Math.round(b.height / 24), fora: bt.some((x) => x.right > q.right + 1 || x.left < q.left - 1), porCima: bt.some((x) => x.left < b.right && x.top < b.bottom && x.bottom > b.top), alt: bt.map((x) => Math.round(x.height)), lado: Math.round(q.left)}; })"""
    with App(cfg, fetch=False) as app:
        for width in (1000, 1024, 1110, 1280, 1366, 1600):
            b, pg = await page(p, width=width, height=900, tap=False)
            await pg.goto(app.url)
            await waits(pg, "() => document.querySelectorAll('#restock-now-list .restock-turn').length === 3")
            m = await pg.evaluate(measures)
            check(all(x["linhas"] == 1 and x["nome"] >= 60 and not x["fora"] and not x["porCima"] and x["alt"] == [50, 50] for x in m), f"{width} px: cada nome numa linha, com os botões inteiros ({m})")
            check(len({x["lado"] for x in m}) == 2, f"{width} px: em duas colunas")
            await b.close()


async def example(p):
    """Fora do add-on (a página sozinha, com o exemplo): a Reposição funciona, com uma casa inventada para escolher."""
    b, pg = await page(p)
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    await pg.context.route(re.compile("^https?://"), lambda route: route.abort())  # Nada de fora (as letras do Google seguravam o carregar)
    await pg.goto("file://" + os.path.join(root, "page", "painel.html"))
    await pg.wait_for_timeout(3500)
    await open_more(pg, "opcoes")
    await pg.click("#option-rep-cron")
    await open_more(pg, "reposicao")
    await new_one(pg)
    await waits(pg, "() => !document.getElementById('restock-source').hidden")
    await play(pg, "#restock-source")
    ops = [t.strip() for t in await pg.locator(".ss-wrap.in .ss-opt").all_inner_texts()]
    check(ops == ["Escolher de outro módulo", "Vitamina C · 1 comprimido", "Vitamina D · 1 comprimido"], f"no exemplo: os remédios de uma casa inventada ({ops})")
    await play(pg, ".ss-opt >> nth=2")
    await pg.click("#restock-save")
    await closed(pg)
    check([x[0] for x in await pg.evaluate(ROWS)] == ["Vitamina DCronologIA"], f"no exemplo: o item entra ({await pg.evaluate(ROWS)})")
    check(not pg.errors, f"no exemplo: sem erros na página {pg.errors}")
    await b.close()


async def main():
    inv = InventariaFalso()
    try:
        async with async_playwright() as p:
            await everything(p, inv)
            await other_ones(p, inv)
            await in_notebook(p)
            await example(p)
    finally:
        inv.closes()


asyncio.run(main())
summary()
