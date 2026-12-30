# EconomIA 1.112.0, os Gráficos e o Relatório.. Mais › Gráficos: cada gráfico com a frase boa ou ruim (o pago acima do menor preço, a economia de
# verdade, o gasto por mês e por loja, a Reposição real × planejada, o combustível); sem histórico, o que falta para o gráfico. Mais › Relatório
# (#/relatorio): o Baixar PDF e o Mostrar itens em cima (desligado de início; o aparelho guarda), o cartão do app, os números, os mesmos gráficos e a
# marca CorrerIA Code. A página do add-on com a API de mentira; o que ela responde sai do graficos.py, com lojas e itens inventados.
import asyncio
import json
import os
import sys
from urllib.parse import parse_qs, urlsplit

from playwright.async_api import async_playwright

from fake_api import URL, FakeApi
from base_e2e import open_more, check, waits, page, summary, shot

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "app"))
from services import charts_economia as G  # noqa: E402

TODAY = "2026-12-14"
PAID_ALL = {"cafe": [["2026-10-03", 18.9, "Mercado Sol"], ["2026-11-05", 21.5, "Mercado Lua"], ["2026-12-10", 19.0, "Mercado Sol"]],
         "arroz": [["2026-12-01", 30.0, "Mercado Lua"]]}
PRICES = {"cafe": {"nome": "Café Serra Azul", "dias": {"2026-10-01": [18.9, "Mercado Sol", 20.5], "2026-11-04": [19.5, "Mercado Sol", 21.0],
                                                   "2026-12-09": [18.5, "Mercado Estrela", 19.9]}},
          "arroz": {"nome": "Arroz Doce Lar", "dias": {"2026-11-30": [27.0, "Mercado Sol"]}}}
EXPENSES = {"dias": {"2026-08-10": [{"loja": "Mercado Estrela", "total": 150, "fonte": "item"}], "2026-09-10": [{"loja": "Solaris", "total": 50, "fonte": "item"}],
                   "2026-10-03": [{"loja": "Mercado Sol", "total": 210.5, "fonte": "nota"}], "2026-11-05": [{"loja": "Mercado Lua", "total": 180, "fonte": "item"}],
                   "2026-12-10": [{"loja": "Mercado Sol", "total": 95.2, "fonte": "nota"}]}}
REP = [{"nome": "Café", "cada": 30, "unidade": "dia"}, {"nome": "Sabão", "cada": 1, "unidade": "mes"}, {"nome": "Detergente", "cada": 2, "unidade": "semana"}]
SHOPPING = {"cafe": ["2026-10-01", "2026-10-20", "2026-11-08"], "sabao em po": ["2026-08-01", "2026-09-30", "2026-11-29"],
           "detergente": ["2026-11-01", "2026-11-15", "2026-11-28"]}
COMB = {"cidade": "Exemplópolis", "meses": {"2026-09": {"gasolina": [6.05, 10], "etanol": [4.10, 8]}, "2026-12": {"gasolina": [6.29, 12], "etanol": [4.30, 9]}}}
ITEM_LIST = [{"produto": "Café Serra Azul", "loja": "Mercado Sol", "preco": 18.5}, {"produto": "Vela Flor"}]
FULL = json.loads(json.dumps(G.to_screen(G.data(PAID_ALL, PRICES, EXPENSES, REP, SHOPPING, TODAY, comb=COMB, item_list=ITEM_LIST, restock_time=2, to_restock=3))))
EMPTY = json.loads(json.dumps(G.to_screen(G.data({}, {}, {}, [], {}, TODAY, comb=None, item_list=[]))))
IDS = ["pago_acima", "economia", "gasto", "reposicao", "combustivel"]
# Um ano cheio, com gastos em milhares, para o que não cabe lado a lado no celular
YEAR = {"dias": {f"2026-{m:02d}-10": [{"loja": "Mercado Sol", "total": t, "fonte": "nota"}] for m, t in enumerate((1350, 1820, 990, 2140, 1760, 1240, 1980, 2310, 1450, 1120, 2650, 1430), 1)}}
FULL_YEAR = G.data(PAID_ALL, PRICES, YEAR, REP + [{"nome": "Filtro da geladeira da cozinha nova", "cada": 6, "unidade": "mes"}], dict(SHOPPING, **{"filtro da geladeira da cozinha nova": ["2025-12-01", "2026-06-01"]}), TODAY, comb=COMB, item_list=ITEM_LIST, restock_time=2, to_restock=3)
# as letras (o tamanho na tela), o desenho e o cartão, e os textos que encostam um no outro ou saem do cartão
DRAWINGS = """(onde) => [...document.querySelectorAll(onde + ' .g-drawing svg.chart-figure')].filter((s) => s.getClientRects().length).map((s) => {
  const R = (e) => e.getBoundingClientRect(), d = R(s.parentElement), c = R(s.closest('.panel')), ts = [...s.querySelectorAll('text')], rs = ts.map(R), bate = [];
  rs.forEach((a, i) => rs.slice(i + 1).forEach((b, j) => { if (Math.min(a.right, b.right) - Math.max(a.left, b.left) > 0.5 && Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 5) bate.push(ts[i].textContent + '×' + ts[i + 1 + j].textContent); }));
  return {g: s.closest('.panel').dataset.g, letras: [...new Set(ts.map((t) => Math.round(parseFloat(getComputedStyle(t).fontSize) * t.getScreenCTM().a * 10) / 10))], larg: Math.round(R(s).width - d.width),
    bate, fora: rs.filter((r) => r.left < c.left + 6 || r.right > c.right - 6).length, ultimo: ts.some((t) => t.textContent === 'dez')}; })"""
# os cartões dos gráficos, linha por linha: o topo, o fim e a largura
SPEAKERS = "(onde) => [...document.querySelectorAll(onde + ' > .g-block')].map((e) => { const r = e.getBoundingClientRect(); return [Math.round(r.top + scrollY), Math.round(r.bottom + scrollY), Math.round(r.width)]; })"


def in_width(data):
    """O servidor de mentira que desenha na largura que a página pede (o larg e o cheia), como o server.py."""
    requests = []

    def answers(req):
        q = parse_qs(urlsplit(req.url).query)
        requests.append([(q.get(k) or [""])[0] for k in ("larg", "cheia")])
        return 200, G.to_screen(data, *((q.get(k) or [None])[0] for k in ("larg", "cheia")))
    return requests, answers


async def blocks(pg, where):
    return await pg.evaluate("""(onde) => Array.from(document.querySelectorAll(onde + ' .g-block')).map(function(b){
      var f = b.querySelector('.g-phrase'), s = b.querySelector('.g-sign');
      return {id: b.dataset.g, frase: f ? f.className : '', sinal: s ? s.textContent : '', svg: !!b.querySelector('.g-drawing svg.chart-figure'),
              vazio: (b.querySelector('.g-no-data') || {}).textContent || '', leg: b.querySelectorAll('.g-leg li').length};
    })""", where)


async def main():
    async with async_playwright() as p:
        api = FakeApi("vazio")
        resp = {"dado": FULL}
        api.responses["GET api/graficos"] = lambda _r: (200, resp["dado"])
        b, pg = await page(p, dark_tone=False)
        await pg.context.route(URL + "**", api.serve)
        await pg.goto(URL)
        await waits(pg, "() => !!document.querySelector('.tabbar [data-view=\"mais\"]')")

        # Mais › Gráficos
        check(await pg.text_content('#menu-charts .mb b') == "Gráficos" and await pg.text_content('#menu-report .mb b') == "Relatório",
              "o Gráficos e o Relatório no menu de Mais")
        await open_more(pg, "graficos")
        await waits(pg, "() => document.querySelectorAll('#gr-body .g-block').length === 5")
        bs = await blocks(pg, "#gr-body")
        check([x["id"] for x in bs] == IDS, f"os gráficos, na ordem ({[x['id'] for x in bs]})")
        check(all(x["svg"] and not x["vazio"] and x["leg"] for x in bs), "cada um com o desenho e a legenda")
        check([x["frase"] for x in bs] == ["g-phrase s-ruim", "g-phrase s-bom", "g-phrase s-ruim", "g-phrase s-ruim", "g-phrase s-ruim"],
              f"a frase com o sinal de cada um ({[x['frase'] for x in bs]})")
        check([x["sinal"] for x in bs] == ["Atenção", "Bom", "Atenção", "Atenção", "Atenção"], "Atenção e Bom no alto do cartão")
        sentence = await pg.text_content('#gr-body [data-g="combustivel"] .g-phrase')
        check("abasteça com etanol" in sentence, f"a frase leva a uma ação ({sentence})")
        check(await pg.text_content("#screenTitle") == "Gráficos", "o título da tela")
        check(await pg.get_attribute("#gr-body", "aria-busy") is None and not await pg.evaluate("document.getElementById('gr-body').classList.contains('reading')"),
              "carregado: sem o aria-busy")
        await shot(pg, "graficos", full_page=True)

        # Mais › Relatório
        await open_more(pg, "relatorio")
        await waits(pg, "() => !!document.querySelector('#report-body .report-header')")
        check(await pg.evaluate("location.hash") == "#/relatorio", "a rota do Relatório")
        hdr = await pg.eval_on_selector_all("#report-body .report-header .report-app, #report-body .report-header .report-heading, #report-body .report-header .report-meta",
                                            "els => els.map(e => e.textContent.replace(/\\s+/g, ' ').trim())")
        check(hdr == ["EconomIA · compras", "Relatório", "2 itens na lista · 14/12/2026"] and await pg.locator("#report-body .report-ic svg").count() == 1,
              f"o cartão do app, com o ícone ({hdr})")
        nums = await pg.eval_on_selector_all("#report-body .g-num", "els => els.map(e => e.querySelector('.k').textContent + '=' + e.querySelector('.v').textContent + (e.querySelector('.s') ? ' ' + e.querySelector('.s').textContent : ''))")
        # O R$ com o espaço que não quebra, o Para repor com o nome e a conta do Agora e o ícone de cada número
        check(nums == ["Gasto no mês=R$\u00a095", "Pago a mais=R$\u00a05,50 em 3 meses", "Economia=R$\u00a02,00 em 3 meses", "Para repor=3 itens", "Gasolina=R$\u00a06,29"], f"os números ({nums})")
        ics = await pg.eval_on_selector_all("#report-body .g-num .fact-ic", "els => els.map(e => { const r = e.getBoundingClientRect(); return [Math.round(r.width), Math.round(r.height), e.querySelectorAll('svg > *').length > 0]; })")
        check(ics == [[30, 30, True]] * 5, f"o ícone de 30 px em cada número ({ics})")
        check([x["id"] for x in await blocks(pg, "#report-body")] == IDS, "os mesmos gráficos")
        check(await pg.locator("#report-body .report-brand").count() == 1 and "CorrerIA Code" in await pg.text_content("#report-body .report-brand"), "a marca CorrerIA Code no fim")
        end = await pg.evaluate("() => [...document.querySelectorAll('#report-body > *')].slice(-2).map((e) => e.id || e.className)")
        check(end == ["report-brand", "relOrdem"], f"e, embaixo dela, o Ordem dos cartões ({end})")
        href = await pg.get_attribute("#report-pdf", "href")
        # As duas cores do app, a cheia (as faixas e as barras) e a da letra (o que se lê no papel), também no tema escuro
        color, ink = await pg.evaluate("['--accent', '--accent-ink'].map(v => getComputedStyle(document.documentElement).getPropertyValue(v).trim().replace('#', '%23'))")
        check(href == f"api/relatorio.pdf?itens=0&cor={color}&tinta={ink}" and color != ink and await pg.get_attribute("#report-pdf", "download") is not None,
              f"o Baixar PDF, na cor do app ({href})")
        check(not await pg.is_checked("#report-items") and await pg.locator("#report-body .report-list").count() == 0, "o Mostrar itens começa desligado")
        # O Mostrar itens no Filtros, que fecha pelo título; embaixo do cartão, na largura toda, o Baixar PDF
        closes = "() => { const l = document.getElementById('report-filters-l'); return [l.getAttribute('aria-expanded'), l.textContent.trim(), document.querySelector('#report-filters .report-items').getClientRects().length > 0, document.getElementById('report-pdf').getClientRects().length > 0]; }"
        await pg.click("#report-filters-l")
        f = await pg.evaluate(closes)
        check(f == ["false", "Filtros· Sem os itens", False, True], f"fechado, o Filtros diz o que está escolhido, e o Baixar PDF fica à vista ({f})")
        await shot(pg, "relatorio-fechado")
        await pg.click("#report-filters-l")
        check((await pg.evaluate(closes))[2], "aberto de novo")
        speakers = await pg.eval_on_selector_all(".report-top > *", "els => els.map(e => { const r = e.getBoundingClientRect(); return [Math.round(r.width), Math.round(r.height), Math.round(r.left)]; })")
        check(len(speakers) == 2 and [speakers[0][0], speakers[0][2]] == [speakers[1][0], speakers[1][2]] and speakers[1][1] == 50, f"o cartão do Filtros e o Baixar PDF, um embaixo do outro, da mesma largura ({speakers})")
        await shot(pg, "relatorio", full_page=True)
        await pg.click("#report-filters .report-items")
        await waits(pg, "() => document.querySelectorAll('#report-body .report-list li').length === 2")
        check(await pg.get_attribute("#report-pdf", "href") == f"api/relatorio.pdf?itens=1&cor={color}&tinta={ink}", "o PDF sai igual à tela")
        rows = await pg.eval_on_selector_all("#report-body .report-list li", "els => els.map(e => e.textContent)")
        check([" ".join(x.split()) for x in rows] == ["Café Serra AzulMercado SolR$ 18,50", "Vela Flor—sem preço"], f"os itens com o mais barato ({rows})")

        # o aparelho guarda; o endereço #/relatorio abre o Relatório
        await pg.reload()
        await waits(pg, "() => location.hash === '#/relatorio' && !document.getElementById('mp-relatorio').hidden && document.querySelectorAll('#report-body .report-list li').length === 2")
        check(await pg.is_checked("#report-items"), "o Mostrar itens ficou ligado neste aparelho")
        await pg.go_back()
        await waits(pg, "() => document.getElementById('mp-relatorio').hidden")
        check(True, "o Voltar sai do Relatório")

        # sem histórico: o que falta, sem gráfico falso (sem o «Ainda juntando dados»)
        resp["dado"] = EMPTY
        await open_more(pg, "graficos")
        await waits(pg, "() => document.querySelectorAll('#gr-body .g-block').length === 4")
        bs = await blocks(pg, "#gr-body")
        check(all(x["vazio"].startswith("O gráfico aparece com 2 ") and not x["svg"] and not x["frase"] and not x["sinal"] for x in bs),
              f"sem histórico, o que falta, sem desenho ({[x['vazio'] for x in bs]})")
        check("combustivel" not in [x["id"] for x in bs], "Postos desligados: sem o combustível")
        await shot(pg, "graficos-vazio")

        # o servidor fora: diz, e o de antes fica
        resp["dado"] = FULL
        await open_more(pg, "relatorio")
        await waits(pg, "() => document.querySelectorAll('#report-body .g-block').length === 5")
        api.responses["GET api/graficos"] = lambda _r: (500, {"erro": "fora"})
        await open_more(pg, "graficos")
        await waits(pg, "() => !document.getElementById('gr-body').hasAttribute('aria-busy')")
        check(await pg.locator("#gr-body .g-block").count() == 5, "o que já estava à vista fica")
        await b.close()

        # Sem conexão, a frase da família e o botão; com a conexão de volta, carrega sozinho
        b, pg = await page(p, dark_tone=True)
        outside = {"on": True, "n": 0}

        async def network(r):
            outside["n"] += 1
            await (r.abort() if outside["on"] else r.fallback())
        await pg.context.route(URL + "**", api.serve)
        await pg.context.route("**/api/graficos*", network)
        api.responses["GET api/graficos"] = lambda _r: (200, FULL)
        await pg.goto(URL)
        await waits(pg, "() => !!document.querySelector('.tabbar [data-view=\"mais\"]')")
        for screen, body in (("graficos", "#gr-body"), ("relatorio", "#report-body")):
            await open_more(pg, screen)
            await waits(pg, f"() => !!document.querySelector('{body} [data-tenta]')")
            t = " ".join((await pg.inner_text(body)).split())
            check(t.startswith("Sem conexão com o Home Assistant. Tentar de novo") and "0 itens" not in t, f"{screen} sem conexão: a frase e o botão ({t[:90]})")
            cx = await pg.locator(body + " [data-tenta]").bounding_box()
            check(cx and cx["height"] >= 49.5, f"o botão com 50 px ({cx})")
            # O app tenta sozinho a cada 5 s; com a mesma resposta, o botão é o mesmo: nem o toque nem o cursor se perdem
            await pg.focus(body + " [data-tenta]")
            await pg.evaluate("c => { window.oBotao = document.querySelector(c + ' [data-tenta]'); }", body)
            before = outside["n"]
            await pg.evaluate("window.dispatchEvent(new Event('online'))")
            await waits(pg, f"() => !document.querySelector('{body}').hasAttribute('aria-busy')")
            check(outside["n"] > before, f"{screen}: tentou de novo sozinho ({before} → {outside['n']})")
            is_equal = await pg.evaluate("c => { const b = document.querySelector(c + ' [data-tenta]'); return b === window.oBotao && document.activeElement === b; }", body)
            check(is_equal, f"{screen}: o botão continua o mesmo, com o cursor nele")
        await shot(pg, "relatorio-sem-conexao")
        await pg.click("#report-body [data-tenta]")
        await waits(pg, "() => !!document.querySelector('#report-body [data-tenta]')")
        outside["on"] = False
        await pg.click("#report-body [data-tenta]")
        await waits(pg, "() => document.querySelectorAll('#report-body .g-block').length === 5")
        check(True, "o Tentar de novo carrega")
        outside["on"] = True
        await pg.reload()
        await waits(pg, "() => !!document.querySelector('#report-body [data-tenta]')")
        outside["on"] = False
        await pg.wait_for_function("() => document.querySelectorAll('#report-body .g-block').length === 5", timeout=9000)
        check(True, "com a conexão de volta, carrega sozinho")
        outside["on"] = True
        api.responses["GET api/graficos"] = lambda _r: (500, {"erro": "fora"})
        outside["on"] = False
        await pg.reload()
        await waits(pg, "() => !!document.querySelector('#report-body [data-tenta]')")
        check((await pg.inner_text("#report-body .hint")).strip() == "Não consegui abrir agora.", "o erro do app não vira falta de conexão")
        await b.close()

        # escuro e no computador
        b, pg = await page(p, width=1280, height=900, dark_tone=True)
        api.responses["GET api/graficos"] = lambda _r: (200, FULL)
        await pg.context.route(URL + "**", api.serve)
        await pg.goto(URL + "#/relatorio")
        await waits(pg, "() => document.querySelectorAll('#report-body .g-block').length === 5")
        await shot(pg, "relatorio-escuro-pc", full_page=True)
        await b.close()

        # O servidor desenha na largura do cartão, com a letra de 12 px, e no computador os gráficos ficam em linhas de dois
        for w in (390, 320, 1000, 1280, 1920):
            pc = w >= 1000
            requests, api.responses["GET api/graficos"] = in_width(FULL_YEAR)
            b, pg = await page(p, width=w, height=900 if pc else 844, dark_tone=w in (320, 1280), tap=not pc)
            await pg.context.route(URL + "**", api.serve)
            await pg.goto(URL)
            for screen, body in (("graficos", "#gr-body"), ("relatorio", "#report-body")):
                await open_more(pg, screen, computer=pc)
                await waits(pg, f"() => document.querySelectorAll('{body} .g-drawing svg.chart-figure').length === 5 && !document.querySelector('{body}').hasAttribute('aria-busy')")
                ds = await pg.evaluate(DRAWINGS, body)
                check(all(12 <= min(d["letras"]) and max(d["letras"]) <= 12.5 for d in ds), f"{w} · {screen}: toda letra dos gráficos com 12 px ({[d['letras'] for d in ds]})")
                check(all(d["larg"] == 0 and not d["bate"] and not d["fora"] for d in ds), f"{w} · {screen}: o desenho na largura do cartão, e nenhum texto em cima do outro nem fora ({[(d['g'], d['larg'], d['bate'], d['fora']) for d in ds]})")
                check(all(d["ultimo"] for d in ds if d["g"] != "reposicao"), f"{w} · {screen}: o mês de agora sempre escrito")
                sn = await pg.evaluate("""(onde) => [...document.querySelectorAll(onde + ' .g-sign')].map((s) => { const a = s.getBoundingClientRect(), b = s.parentElement.querySelector('h2').getBoundingClientRect();
                  return Math.abs(a.top + a.bottom - b.top - b.bottom) <= 3 && a.left >= b.right; })""", body)
                check(len(sn) == 5 and all(sn), f"{w} · {screen}: o Atenção e o Bom ao lado do título ({sn})")
                cx = await pg.evaluate(SPEAKERS, body)
                if pc:
                    check(cx[0][:2] == cx[1][:2] and cx[2][:2] == cx[3][:2] and cx[2][0] == cx[0][1] + 18 and cx[0][2] == cx[1][2], f"{w} · {screen}: em linhas de dois, os dois terminando juntos ({cx})")
                    check(cx[4][2] == cx[0][2] * 2 + 18, f"{w} · {screen}: o que sobra sozinho usa a largura toda ({cx[4]})")
                else:
                    check(len({c[2] for c in cx}) == 1 and all(cx[i + 1][0] - cx[i][1] == 18 for i in range(4)), f"{w} · {screen}: um embaixo do outro ({cx})")
                await shot(pg, f"{screen}-{w}", full_page=True)
            if w == 1280:
                # um fechado fica só com o título; com um a menos, ninguém sobra; e a janela que muda de tamanho pede de novo
                await open_more(pg, "graficos", computer=True)
                await waits(pg, "() => !document.querySelector('#gr-body').hasAttribute('aria-busy')")
                await pg.click('#gr-body [data-g="pago_acima"] > .sec-head')
                cx = await pg.evaluate(SPEAKERS, "#gr-body")
                check(cx[0][1] - cx[0][0] < 90 < cx[1][1] - cx[1][0], f"o cartão fechado não estica até o do lado ({cx[:2]})")
                await pg.click('#gr-body [data-g="pago_acima"] > .sec-head')
                n = len(requests)
                await pg.set_viewport_size({"width": 1284, "height": 900})
                await pg.wait_for_timeout(400)
                check(len(requests) == n, "4 px a mais não pedem tudo de novo")
                await pg.set_viewport_size({"width": 820, "height": 900})
                await waits(pg, f"() => document.querySelector('#gr-body .g-drawing svg.chart-figure').getAttribute('viewBox').startsWith('0 0 {820 - 32 - 38} ')")
                check(len(requests) == n + 1 and requests[-1][1] == "", f"a janela menor pede uma vez, na largura nova, sem a do que sobra ({requests[-1]})")
                ds = await pg.evaluate(DRAWINGS, "#gr-body")
                check(all(d["letras"] == [12] and d["larg"] == 0 for d in ds), f"e a letra continua com 12 px ({[(d['letras'], d['larg']) for d in ds]})")
            await b.close()
    summary()


asyncio.run(main())
