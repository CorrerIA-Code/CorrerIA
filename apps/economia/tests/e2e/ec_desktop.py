# EconomIA 0.19.0: no computador (1280 px): a barra lateral (telas, itens acabando, Buscar ofertas com o andamento, as
# ofertas por tipo de loja), sem a barra de abas de baixo, as ações no alto (Ler com IA, Adicionar) e as colunas
# lado a lado (Ofertas e cupons, Configurações › Casa).
import asyncio
import threading
from datetime import datetime, timedelta, timezone

from playwright.async_api import async_playwright

from base_e2e import CEP, SHOTS, App, FakeHA, open_more, category, check, waits, close_dialog, page, summary

TODAY = (datetime.now(timezone.utc) - timedelta(hours=3)).date()
D = lambda n: (TODAY + timedelta(days=n)).isoformat()  # noqa: E731
OF = lambda i, network, prod, by, src: {"id": i, "rede": network, "produto": prod, "preco_oferta": by, "preco_normal": src, "tipo": "promo", "tags": []}  # noqa: E731
OFFERS = {"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "lista": [{"produto": "Leite integral", "precos": {"merc-mercado-sol": 4.89, "merc-atacado-norte": 4.49}}],
           "categorias": [category("mercados", [("merc-mercado-sol", "Mercado Sol", 1.0), ("merc-atacado-norte", "Atacado Norte", 2.0)],
                                    offers=[OF("a", "merc-mercado-sol", "Arroz 5 kg", 21.9, 27.9), OF("b", "merc-atacado-norte", "Feijão 1 kg", 6.9, 8.9)],
                                    coupons=[{"rede": "merc-mercado-sol", "codigo": "GI10", "valor": 10, "beneficio": "R$ 10", "condicao": "", "valido_ate": D(5), "status": "confirmado"}]),
                          category("farmacias", [("farm-farmacia-azul", "Farmácia Azul", 1.0)], offers=[OF("c", "farm-farmacia-azul", "Dipirona 1 g", 8.9, 12.9)])]}


async def box(pg, sel):
    return await pg.locator(sel).bounding_box()


async def main():
    ha = FakeHA()
    release = threading.Event()
    ha.ai_answers(("Pesquisar preços", "de supermercados, hipermercados"), lambda c: (release.wait(30), {"lojas": []})[1])
    ha.ai_answers(("Pesquisar preços", "de farmácias e drogarias"), {"lojas": []})
    cfg = {"cep": CEP, "raio_km": 5, "categorias": ["mercados", "farmacias"], "opcoes": {"itens_sem_preco": False},
           "lista": [{"produto": "Leite integral", "compras": [D(-14), D(-7)]}, {"produto": "Café"}]}
    with App(cfg, fetch=False, before=lambda S: S.write_json(S.OFFERS, OFFERS), ha=ha) as app:
        async with async_playwright() as p:
            b, pg = await page(p, width=1280, height=900, tap=False)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1200)
            check(await pg.locator("#sidebar").is_visible() and await pg.locator("#views").is_hidden(), "barra lateral no lugar da barra de abas")
            nav = [t.strip() for t in await pg.locator("#sidebar .side-link span:not(.sl-num):not(.side-badge)").all_inner_texts()]
            # A Reposição, antes do Mais
            check(nav == ["Agora", "Roteiro", "Ofertas", "Reposição", "Gráficos", "Relatório", "Mais"], f"as telas na barra lateral ({nav})")
            # Só o que espera uma ação (era o item da lista acabando ou, em cinza, o total)
            check(await pg.locator('#sidebar [data-lado="lista"] :is(.side-badge, .sl-num)').count() == 0, "nada para repor nem acabando: o Agora sem número")
            # Para comprar
            items = [await x.locator(".sl-name").inner_text() for x in await pg.locator("#sidebar .side-item").all()]
            check(sorted(items) == ["Café", "Leite integral"] and await pg.text_content("#sidebar .side-h small") == "2", f"os itens para comprar ({items})")
            check(await pg.locator("#side-search-in").is_visible(), "o Procurar dos itens à vista")
            check(await pg.locator(".top-acts").is_visible() and await pg.locator(".header-top .mic-top.only-speech").is_hidden(), "as ações no alto")
            # O cupom à esquerda e as Oportunidades à direita, no alto, num cartão que fecha
            rc, op = await box(pg, "#v-lista .receipt-wrap"), await box(pg, "#heroChips")
            check(op["x"] > rc["x"] + rc["width"] - 1 and abs(op["y"] - rc["y"]) < 2 and "fold" in await pg.get_attribute("#heroChips", "class"),
                  f"o cupom e as Oportunidades lado a lado, no alto ({rc}, {op})")
            await pg.screenshot(path=SHOTS + "/ecdk-lista.png")
            # ofertas pela barra lateral, com as colunas lado a lado
            await pg.click('#sidebar [data-lado="ofertas"]')
            await pg.click('#cats [data-cat="farmacias"]')
            check(await pg.locator("#v-ofertas").is_visible() and await pg.get_attribute('#cats [data-cat="farmacias"]', "aria-selected") == "true", "a categoria abre em Ofertas")
            await pg.click('#cats [data-cat="mercados"]')
            a, c = await box(pg, 'section[aria-labelledby="h-ofertas"]'), await box(pg, 'section[aria-labelledby="h-cupons"]')
            r = await box(pg, "#resumo")
            # O Resumo e os Cupons lado a lado, da mesma altura; as Ofertas embaixo, da borda do Resumo à dos Cupons
            check(abs(r["y"] - c["y"]) < 2 and abs(r["height"] - c["height"]) < 2 and c["x"] > r["x"] + r["width"] - 1 and abs(r["width"] - c["width"]) < 2
                  and a["y"] > r["y"] + r["height"] and abs(a["x"] - r["x"]) < 1 and abs((a["x"] + a["width"]) - (c["x"] + c["width"])) < 1,
                  f"o Resumo e os Cupons no alto, lado a lado, e as Ofertas embaixo na largura toda ({r}, {c}, {a})")
            # A busca com o fundo cinza, não o da página
            background = await pg.evaluate("[getComputedStyle(document.getElementById('of-search')).backgroundColor, getComputedStyle(document.body).backgroundColor, getComputedStyle(document.getElementById('resumo')).backgroundColor]")
            check(background[0] not in (background[1], background[2]), f"o Procurar cinza, nem o fundo da página nem o do cartão ({background})")
            # Procurar acima das abas de categoria, da mesma largura
            k, v = await box(pg, "#cats"), await box(pg, "#of-line")
            check(abs(k["width"] - v["width"]) < 2 and v["y"] + v["height"] <= k["y"] + 2, f"Procurar acima das abas, na largura toda ({v}, {k})")
            await pg.screenshot(path=SHOTS + "/ecdk-ofertas.png")
            # O Mais não repete as telas da barra lateral (a Reposição sai do Mais no computador; Os Gráficos e o Relatório também)
            await pg.click('#sidebar [data-lado="mais"]')
            more = await pg.evaluate("[...document.querySelectorAll('#more-menu .menu-row')].filter(r => r.offsetParent).map(r => r.querySelector('.mb b').textContent)")
            check(more == ["Lojas", "Combustíveis", "Configurações", "Sobre"] and not set(more) & set(nav + ["Buscar ofertas"]), f"o Mais sem as telas da barra lateral ({more})")
            await open_more(pg, "casa", computer=True)
            a, c = await box(pg, 'section[aria-labelledby="h-onde"]'), await box(pg, 'section[aria-labelledby="h-restr"]')
            check(abs(a["y"] - c["y"]) < 2 and c["x"] > a["x"], "Configurações › Casa em duas colunas")
            # As outras abas em linhas de dois: as colunas, no máximo dois por linha, os dois de cada linha (abertos) terminando juntos e uma linha
            # de dois
            measures = """(id) => { const g = document.getElementById(id), cs = [...g.children].filter(c => c.getClientRects().length)
                .map(c => ({r: c.getBoundingClientRect(), f: c.classList.contains('folded')}));
              const xs = new Set(cs.map(c => Math.round(c.r.left))).size, ls = {};
              cs.forEach(c => (ls[Math.round(c.r.top)] = ls[Math.round(c.r.top)] || []).push(c));
              const ps = Object.values(ls).filter(l => l.length === 2);
              return [xs, Object.values(ls).every(l => l.length <= 2), ps.filter(l => !l[0].f && !l[1].f).every(l => Math.abs(l[0].r.bottom - l[1].r.bottom) <= 1), ps.length > 0]; }"""
            # no cartão de meia largura, nenhum botão passa da borda dele (o Criar backup, os Baixar)
            outside = """(id) => [...document.getElementById(id).children].flatMap(p => { const c = p.getBoundingClientRect();
              return [...p.querySelectorAll('.btn, .ghost.big, button.ghost')].filter(b => b.getClientRects().length).map(b => b.getBoundingClientRect())
                .filter(r => r.left < c.left - 1 || r.right > c.right + 1).map(() => p.id || p.className); })"""
            for tab in ("dados", "integracoes", "opcoes"):
                await pg.click("#tab-" + tab)
                await waits(pg, f"() => !document.getElementById('mp-{tab}').hidden")
                await pg.wait_for_timeout(400)
                r = await pg.evaluate(measures, "mp-" + tab)
                check(r == [2, True, True, True], f"Configurações › {tab} em linhas de dois, cada par terminando junto ({r})")
                they_leave = await pg.evaluate(outside, "mp-" + tab)
                check(not they_leave, f"Configurações › {tab}: os botões dentro do cartão ({they_leave})")
                await pg.screenshot(path=SHOTS + f"/ecd-config-{tab}.png", full_page=True)
            # ações do alto
            await pg.click('.top-acts [data-acao="adicionar"]')
            check(await pg.text_content("#window-heading-txt") == "Novo item" and await pg.evaluate("document.activeElement.id") == "new-item", "Adicionar abre a janela Novo item, no campo do item (1.108.0)")
            await close_dialog(pg)
            # Em cada tela com o botão do alto, o texto visível é só Adicionar; o aria-label diz a coisa
            TOP = """() => { const b = document.getElementById('add-top'); return [!!b.getClientRects().length, b.innerText.trim(), b.getAttribute('aria-label'), b.title]; }"""
            seen_items = {}
            for screen in ("lista", "ofertas", "roteiro"):
                await pg.click(f'#sidebar [data-lado="{screen}"]')
                await pg.wait_for_timeout(300)
                seen_items[screen] = await pg.evaluate(TOP)
            await open_more(pg, "reposicao", computer=True)
            await pg.wait_for_timeout(300)
            seen_items["reposicao"] = await pg.evaluate(TOP)
            with_ = {k: v for k, v in seen_items.items() if v[0]}
            check(len(with_) >= 2 and all(v[1] == "Adicionar" for v in with_.values()), f"o botão do alto diz só Adicionar em todas as telas ({seen_items})")
            check(seen_items["lista"][2:] == ["Adicionar: novo item", "Novo item"] and seen_items["reposicao"][1:] == ["Adicionar", "Adicionar: nova reposição", "Nova reposição"],
                  f"o aria-label e o title dizem a coisa ({seen_items['lista']} {seen_items['reposicao']})")
            await pg.click('#sidebar [data-lado="lista"]')
            await pg.wait_for_timeout(300)
            # O alto sem o Ler com IA
            check(await pg.locator('.top-acts [data-acao="ler"]').count() == 0, "sem o Ler com IA no alto")
            # O Buscar ofertas no alto
            await pg.click('#fetch-top')
            await waits(pg, "() => /Buscando…/.test(document.getElementById('fetch-top').textContent)")
            check(await pg.is_disabled("#fetch-top"), "Buscando… no alto, desligado")
            # antes dos mercados, as etapas sem a IA (os mercados da região, os sites, o mapa): aqui podem passar dos 8 s
            await waits(pg, "() => /Buscando mercados/.test(document.getElementById('search-msg').textContent) && /1 de 2/.test(document.getElementById('search-msg').textContent)", 25000)
            check(True, "o andamento com a categoria e quantas faltam")
            await pg.screenshot(path=SHOTS + "/ecdk-buscando.png")
            release.set()
            await waits(pg, "() => /Buscar ofertas/.test(document.getElementById('fetch-top').textContent)", 20000)
            check(not await pg.is_disabled("#fetch-top"), "terminou: Buscar ofertas de novo")
            check(not pg.errors, f"sem erros na página {pg.errors}")
            await b.close()

    # Com as listas prontas, o cupom e o cartão Listas terminam juntos e as Oportunidades vêm embaixo, na largura toda (antes, um buraco embaixo do
    # cupom); a barra Para comprar com o preço que a lista mostra e a conta na hora
    of = {"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "categorias": OFFERS["categorias"], "lista": [
        {"produto": "Pinho Sol", "precos": {"merc-mercado-sol": 21.9, "merc-atacado-norte": 19.9}, "base": {"quantidade": 1, "unidade": "L"},
         "tamanhos": [{"rede": "merc-atacado-norte", "embalagem": "Galão 5 L", "quantidade": 5, "preco": 69.9}]},
        {"produto": "Café Sol 500 g", "precos": {"merc-mercado-sol": 18.9, "merc-atacado-norte": 15.9}}]}
    cfg = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "opcoes": {"listas": True},
           "listas": [{"id": "semana", "nome": "Compra semanal", "icone": "🛒", "padrao": True}, {"id": "mes", "nome": "Compra mensal"}, {"id": "feira", "nome": "Farmácia da Ana e do Beto"}],
           "lista": [{"produto": "Pinho Sol", "listas": ["semana"], "compras": [D(-60), D(-30)]}, {"produto": "Café Sol 500 g", "listas": ["semana"], "compras": [D(-20), D(-10)]}]}
    with App(cfg, fetch=False, before=lambda S: S.write_json(S.OFFERS, of)) as app:
        async with async_playwright() as p:
            for width in (1280, 1000):
                b, pg = await page(p, width=width, height=900, tap=False, dark_tone=width == 1000)
                await pg.goto(app.url)
                await pg.wait_for_timeout(1200)
                await waits(pg, "() => !document.getAnimations().some((a) => a.effect.target.classList.contains('receipt') && a.playState === 'running')")  # o cupom saindo da impressora
                m = await pg.evaluate("""() => { const R = (s) => { const r = document.querySelector(s).getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom].map(Math.round); };
                  return {cupom: R('.receipt-wrap'), papel: R('.receipt'), listas: R('#listasWrap'), opps: R('#heroChips'), linhas: [...document.querySelectorAll('#heroChips .opp')].map((e) => { const r = e.getBoundingClientRect(); return [Math.round(r.left), Math.round(r.top)]; }),
                    cortado: [...document.querySelectorAll('#heroChips .opp-txt > *')].filter((e) => e.scrollWidth > e.clientWidth + 1).map((e) => e.textContent),
                    altos: [...document.querySelectorAll('#lists-bar .pick')].map((e) => Math.round(e.getBoundingClientRect().height)), topo: new Set([...document.querySelectorAll('.top-acts > *')].filter((e) => e.offsetParent).map((e) => Math.round(e.getBoundingClientRect().top))).size}; }""")
                c, li, op = m["cupom"], m["listas"], m["opps"]
                check(li[0] > c[2] and abs(c[1] - li[1]) <= 1 and abs(c[3] - li[3]) <= 1 and abs(m["papel"][3] - li[3]) <= 1, f"[{width}] o cupom e o cartão Listas começam e terminam juntos ({m})")
                check(op[1] - li[3] == 18 and op[0] == c[0] and op[2] == li[2], f"[{width}] as Oportunidades embaixo, na largura toda, a 18 px ({m})")
                check(len({x[0] for x in m["linhas"]}) == 2 and not m["cortado"], f"[{width}] em duas colunas, com os nomes inteiros ({m['linhas']}, {m['cortado']})")
                check(set(m["altos"]) == {50} and m["topo"] == 1, f"[{width}] os botões das listas com 50 px e os do alto numa linha só ({m['altos']}, {m['topo']})")
                await pg.screenshot(path=SHOTS + f"/ecdk-agora-listas-{width}.png", full_page=True)
                side = {await x.locator(".sl-name").inner_text(): " ".join((await x.locator(".sl-num").inner_text()).split()) for x in await pg.locator("#sidebar .side-item").all()}
                item_list = {await x.locator(".i-prod").inner_text(): " ".join((await x.inner_text()).split()) for x in await pg.locator("#wish li.item").all()}
                check(side == {"Pinho Sol": "R$ 69,90", "Café Sol 500 g": "R$ 15,90"} and all(v in item_list[k] for k, v in side.items()), f"[{width}] a barra com o preço da lista ({side}, {item_list})")
                # comprado, o item sai da barra na hora; o Desfazer põe de volta
                await pg.evaluate("() => { document.querySelector('#wish li.item .i-actions-detail').open = true; }")
                await pg.locator("#wish li.item [data-comprei]").first.click()
                await pg.wait_for_timeout(500)
                check(await pg.text_content("#sidebar .side-h small") == "1" and await pg.locator("#sidebar .side-item").count() == 1, f"[{width}] comprado, sai da barra na hora")
                await pg.click("#toast #sel-undo")
                await pg.wait_for_timeout(600)
                check(await pg.text_content("#sidebar .side-h small") == "2" and not app.saved_config()["listas"][0].get("comprados"), f"[{width}] o Desfazer põe de volta")
                check(not pg.errors, f"[{width}] sem erros na página {pg.errors}")
                await b.close()


asyncio.run(main())
summary()
