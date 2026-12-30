# EconomIA 1.3.0: Mais é um menu, como no GerencIA e no InventarIA: Casa, Lojas, Reposição, Configurações e, por último, Sobre, cada linha com o
# ícone no quadradinho, o título, uma linha do que tem e a seta, e cada uma abre a sua tela. Configurações tem as abas Integrações, Dados, Aparência
# e Opções (a aba fica guardada). O ‹ Mais, o Voltar do celular, arrastar para a direita e o Mais de baixo (ou da barra lateral) voltam ao menu;
# recarregar volta na mesma tela. Um atalho de fora (Preencher o perfil) abre Casa e o Voltar volta para a Minha lista. Quem vinha das abas da 1.2
# volta no mesmo lugar, já no caminho novo. 390 px escuro, 320 px claro e o computador, sem nada passando da borda.
import asyncio
import json
import os
import re
from pathlib import Path

from playwright.async_api import async_playwright

from base_e2e import CEP, SHOTS, App, check, waits, page, summary

# A Casa virou uma aba das Configurações e o Combustível, a tela Combustíveis
ROWS = [("lojas", "Lojas", "Perto de casa, clubes e cupons do app."),
          ("reposicao", "Reposição", "O que comprar de novo de tempos em tempos."),
          ("combustivel", "Combustíveis", "O preço dos postos perto de casa."),
          ("graficos", "Gráficos", "O que vai bem e o que precisa de atenção nas compras."),
          ("relatorio", "Relatório", "Os números e os gráficos, para baixar em PDF."),
          ("config", "Configurações", "Integrações, casa, dados, aparência e opções."),
          ("sobre", "Sobre", "CorrerIA Code, os módulos e o GitHub.")]
TABS = [("integracoes", "Integrações"), ("casa", "Casa"), ("dados", "Dados"), ("aparencia", "Aparência"), ("opcoes", "Opções")]
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
VERSION = re.search(r'^version:\s*"?([\d.]+)', Path(os.path.join(ROOT, "config.yaml")).read_text(encoding="utf-8"), re.M).group(1)

# o que está à vista e o que ficou guardado
SCREEN = """() => { const vis = (el) => !!el && el.getClientRects().length > 0, ui = JSON.parse(localStorage.getItem('ofertas-bairro:ui') || '{}');
  return {titulo: document.getElementById('screenTitle').textContent, volta: vis(document.getElementById('more-back')),
    menu: vis(document.getElementById('more-menu')), abas: vis(document.getElementById('more-tabs')),
    paineis: [...document.querySelectorAll('#v-mais > .more-panel')].filter(vis).map((p) => p.id),
    linha: vis(document.querySelector('.header .sync')), pe: vis(document.getElementById('more-footer')),
    telas: [...document.querySelectorAll('.wrap > .view')].filter(vis).map((v) => v.id),
    hist: (history.state && history.state.tela) || '', tela: ui.maisTela || '', aba: ui.maisAba || '', y: Math.round(scrollY),
    fora: document.documentElement.scrollWidth - innerWidth}; }"""
# o Mais é um cartão: as linhas vão de uma borda à outra de dentro dele, sem o respiro
JS_LINES = """() => { const ul = document.querySelector('#more-menu .menu-list'), cs = getComputedStyle(ul), b0 = ul.getBoundingClientRect(),
    d = (p) => parseFloat(cs['padding' + p]) + parseFloat(cs['border' + p + 'Width']), lista = {left: b0.left + d('Left'), width: b0.width - d('Left') - d('Right')};
  return [...document.querySelectorAll('#more-menu .menu-row')].filter((r) => r.getClientRects().length).map((r) => { const b = r.getBoundingClientRect(), t = r.querySelector('.mb b'), s = r.querySelector('.mb > span');
    return {k: r.dataset.mais, t: t.textContent, s: s.textContent, ic: !!r.querySelector('.h-ic svg'), chev: !!r.querySelector('svg.chev'),
      x: b.left - lista.left, w: b.width - lista.width, y: b.top, fim: b.bottom, h: b.height,
      cortado: [t, s].some((e) => e.scrollWidth > e.clientWidth + 1 || e.getBoundingClientRect().right > b.right + 1)}; }); }"""
DRAGS = """(dx) => { const el = document.getElementById('screenTitle'), r = el.getBoundingClientRect();
  const x = innerWidth / 2 - dx / 2, y = r.top + r.height / 2, t0 = new Touch({identifier: 1, target: el, clientX: x, clientY: y});
  el.dispatchEvent(new TouchEvent('touchstart', {touches: [t0], changedTouches: [t0], bubbles: true}));
  const t1 = new Touch({identifier: 1, target: el, clientX: x + dx, clientY: y + 4});
  el.dispatchEvent(new TouchEvent('touchend', {touches: [], changedTouches: [t1], bubbles: true})); }"""


async def screen(pg):
    return await pg.evaluate(SCREEN)


async def no_menu(pg, txt):
    """O menu de Mais: título Mais, o menu e o rodapé; sem o ‹ Mais, as abas, os painéis, a linha da busca e a entrada no histórico."""
    await waits(pg, "() => !(history.state && history.state.tela) && !document.getElementById('more-menu').hidden")
    t = await screen(pg)
    check(t["titulo"] == "Mais" and t["menu"] and not t["volta"] and not t["abas"] and t["paineis"] == [] and t["pe"] and not t["linha"]
          and t["tela"] == "" and t["telas"] == ["v-mais"] and t["fora"] == 0, f"{txt}: o menu de Mais ({t})")


async def opens(pg, k):
    await pg.click(f'#more-menu [data-mais="{k}"]')
    await waits(pg, f"() => history.state && history.state.tela === '{k}'")


async def on_screen(pg, k, title, panels, txt):
    t = await screen(pg)
    check(t["titulo"] == title and t["volta"] and not t["menu"] and t["abas"] == (k == "config") and t["paineis"] == panels
          and not t["linha"] and not t["pe"] and t["hist"] == k and t["tela"] == k and t["telas"] == ["v-mais"] and t["fora"] == 0,
          f"{txt}: a tela {title}, com o ‹ Mais no alto e só {panels} ({t})")
    return t


async def main():
    cfg = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "lista": [{"produto": "Leite integral"}]}
    with App(cfg, fetch=False) as app:
        async with async_playwright() as p:
            for dark_tone, w in ((True, 390), (False, 320), (True, 1280)):
                pc = w >= 1000
                b, pg = await page(p, width=w, height=900 if pc else 844, dark_tone=dark_tone, tap=not pc)
                tag = f"{'escuro' if dark_tone else 'claro'} {w}px"
                await pg.goto(app.url)
                await pg.wait_for_timeout(1200)
                more_tab = '#sidebar [data-lado="mais"]' if pc else '.tabbar [data-view="mais"]'
                await pg.click(more_tab)
                await no_menu(pg, f"{tag}: Mais abre")
                if not dark_tone:
                    await opens(pg, "config")
                    await pg.click("#tab-aparencia")
                    await pg.click('#theme [data-v="claro"]')
                    check(await pg.get_attribute("html", "data-theme") == "light", f"{tag}: tema claro")
                    await pg.click("#tab-integracoes")
                    await pg.click("#more-back")
                    await no_menu(pg, f"{tag}: depois do tema")
                check(await pg.get_attribute(more_tab, "aria-current") == "page", f"{tag}: Mais marcado embaixo (ou na barra lateral)")
                # ----- o menu: uma linha por função, Configurações e Sobre por último -----
                rows = await pg.evaluate(JS_LINES)
                # No computador, a Reposição fica na barra lateral e sai do Mais; Os Gráficos e o Relatório também
                check([(x["k"], x["t"], x["s"]) for x in rows] == [x for x in ROWS if not (pc and x[0] in ("reposicao", "graficos", "relatorio"))],
                      f"{tag}: Lojas, Reposição, Gráficos e Relatório (no celular), Combustíveis, Configurações e Sobre, cada uma com a sua linha ({rows})")
                check(all(x["ic"] and x["chev"] for x in rows), f"{tag}: cada linha com o ícone no quadradinho e a seta")
                check(all(abs(x["x"]) <= 1 and abs(x["w"]) <= 1 and x["h"] >= 60 for x in rows), f"{tag}: as linhas na largura do menu, todas alinhadas")
                check(all(a["fim"] <= c["y"] + 1 for a, c in zip(rows, rows[1:])), f"{tag}: uma embaixo da outra, sem encostar")
                check(not any(x["cortado"] for x in rows), f"{tag}: nenhum texto cortado")
                colors = await pg.evaluate("[getComputedStyle(document.querySelector('#more-menu .h-ic')).color, getComputedStyle(document.querySelector('#hello .brand > span')).color]")
                check(colors[0] == colors[1], f"{tag}: o ícone na cor do app ({colors})")
                check(" ".join((await pg.locator("#more-footer").inner_text()).split()) == f"EconomIA v{VERSION} · Lista de compras com o melhor preço perto de você.", f"{tag}: o rodapé com a versão e o que o app é")
                # O «IA» do rodapé na cor do «IA» da marca; o «Econom», na cor do texto
                foot = await pg.evaluate("""() => { const b = document.querySelector('#more-footer b'), ia = b.querySelector('.ai-mark');
                  return [ia && ia.textContent, ia && getComputedStyle(ia).color, getComputedStyle(document.querySelector('#hello .brand > span')).color, getComputedStyle(b).color]; }""")
                check(foot[0] == "IA" and foot[1] == foot[2] and foot[1] != foot[3], f"{tag}: o IA do rodapé colorido como o da marca ({foot})")
                await pg.screenshot(path=f"{SHOTS}/ecmais-menu-{'escuro' if dark_tone else 'claro'}-{w}.png")
                # ----- cada tela e um jeito de voltar -----
                await opens(pg, "combustivel")
                await on_screen(pg, "combustivel", "Combustíveis", ["mp-combustivel"], f"{tag}: Combustíveis")
                check(await pg.evaluate("window.scrollY") == 0, f"{tag}: Combustíveis abre no alto")
                if pc:
                    # a linha da busca (.sync) só aparece com as ofertas velhas
                    hdr = await pg.evaluate("""() => ['more-back', 'screenTitle'].map((id) => document.getElementById(id).getBoundingClientRect())
                        .concat([document.querySelector('.top-acts').getBoundingClientRect()])
                        .map((r) => ({x: r.left, y: r.top, fim: r.bottom, dir: r.right}))""")
                    back, h1, acts = hdr
                    check(back["fim"] <= h1["y"] + 1 and h1["dir"] <= acts["x"], f"{tag}: ‹ Mais e o título um embaixo do outro, sem bater nas ações ({hdr})")
                await pg.screenshot(path=f"{SHOTS}/ecmais-combustivel-{'escuro' if dark_tone else 'claro'}-{w}.png")
                await pg.click("#more-back")
                await no_menu(pg, f"{tag}: ‹ Mais em Combustíveis")
                await opens(pg, "lojas")
                await on_screen(pg, "lojas", "Lojas", ["mp-lojas"], f"{tag}: Lojas")
                await pg.screenshot(path=f"{SHOTS}/ecmais-lojas-{'escuro' if dark_tone else 'claro'}-{w}.png")
                await pg.go_back()
                await no_menu(pg, f"{tag}: o Voltar em Lojas")
                if not pc:  # no computador, a Reposição abre pela barra lateral (o ec_now_running_out confere)
                    await opens(pg, "reposicao")
                    await on_screen(pg, "reposicao", "Reposição", ["mp-reposicao"], f"{tag}: Reposição")
                    await pg.go_back()
                    await no_menu(pg, f"{tag}: o Voltar em Reposição")
                # ----- Configurações: as abas -----
                await opens(pg, "config")
                await on_screen(pg, "config", "Configurações", ["mp-integracoes"], f"{tag}: Configurações abre em Integrações")
                names = [x.strip() for x in await pg.locator("#more-tabs [role=tab]").all_inner_texts()]
                check(names == [n for _, n in TABS], f"{tag}: as abas Integrações, Casa, Dados, Aparência e Opções ({names})")
                # Integrações na ordem da família (CorrerIA, IA do Home Assistant, Uso da IA, as daqui e os Sensores por último)
                ints = await pg.evaluate("() => [...document.querySelectorAll('#mp-integracoes > section > .set-head h2')].map((h) => h.id)")
                check(ints == ["h-correria", "h-ia", "h-memoria", "h-falar", "h-uso", "h-fontes", "h-ha", "h-sens"], f"{tag}: Integrações na ordem da família ({ints})")
                # Com os ícones, as cinco abas podem não caber; então rolam para o lado, com a seta de onde há mais (mark_tabs)
                fits = await pg.evaluate("(s => [s.scrollWidth, s.clientWidth, s.parentElement.classList.contains('has-right') || s.parentElement.classList.contains('has-left')])(document.getElementById('more-tabs'))")
                check(w < 390 or fits[0] <= fits[1] + 1 or fits[2], f"{tag}: as cinco abas cabem ou rolam com a seta ({fits})")
                for k, n in TABS:
                    await pg.click("#tab-" + k)
                    t = await screen(pg)
                    sel = await pg.evaluate("[...document.querySelectorAll('#more-tabs [role=tab]')].filter((b) => b.getAttribute('aria-selected') === 'true').map((b) => b.dataset.aba)")
                    inside = await pg.evaluate(f"""(() => {{ const s = document.getElementById('more-tabs').getBoundingClientRect(), b = document.getElementById('tab-{k}').getBoundingClientRect();
                        return b.left >= s.left - 1 && b.right <= s.right + 1; }})()""")
                    check(t["paineis"] == ["mp-" + k] and sel == [k] and t["aba"] == k and t["titulo"] == "Configurações" and inside and t["fora"] == 0,
                          f"{tag}: a aba {n} mostra só o painel dela, marcada e à vista ({t['paineis']}, {sel}, {inside})")
                # Procurando, o primeiro cartão achado vem logo abaixo do campo (ficava uma tela abaixo)
                await pg.click("#tab-dados")
                for q in ("memória", "backup", "tema"):
                    await pg.fill("#cfg-search-in", q)
                    v = await pg.evaluate("""() => { const c = document.getElementById('cfg-search-in').getBoundingClientRect().bottom,
                        s = [...document.querySelectorAll('#v-mais .more-panel > section, #v-mais .more-panel .col > section')].filter((x) => x.offsetParent !== null).map((x) => Math.round(x.getBoundingClientRect().top - c)).sort((a, b) => a - b),
                        vazias = [...document.querySelectorAll('#v-mais .more-panel')].filter((m) => m.offsetParent !== null && ![...m.querySelectorAll('section.panel')].some((x) => x.offsetParent !== null)).length;
                        return [s[0], vazias]; }""")
                    check(v[0] is not None and 0 <= v[0] <= 60 and v[1] == 0, f"{tag}: Procurar «{q}»: o achado logo abaixo do campo ({v})")
                    if q == "backup":  # a palavra achada tem a letra do app: a branca do botão verde sumia no fundo claro do realce
                        color = await pg.evaluate("""() => { const b = [...document.querySelectorAll('#v-mais button.btn')].find((x) => x.offsetParent !== null && /backup/i.test(x.textContent));
                            return [b.textContent.trim(), getComputedStyle(b, '::highlight(search-quick)').color, getComputedStyle(document.body).color, getComputedStyle(b).color]; }""")
                        check(color[1] == color[2] and color[1] != color[3], f"{tag}: o realce dentro do botão verde com a letra do app ({color})")
                await pg.screenshot(path=f"{SHOTS}/ecmais-procurar-{'escuro' if dark_tone else 'claro'}-{w}.png")
                await pg.fill("#cfg-search-in", "zzz")
                check(await pg.locator("#cfg-search-nothing").is_visible() and await pg.locator("#v-mais .more-panel:visible").count() == 0, f"{tag}: sem nada, só a frase")
                await pg.click("#cfg-search-x")
                check((await screen(pg))["paineis"] == ["mp-dados"], f"{tag}: o X volta à aba")
                await pg.click("#tab-dados")
                if pc:  # No computador
                    await waits(pg, "() => document.activeElement && document.activeElement.id === 'cfg-search-in'")
                    check(True, f"{tag}: o clique na aba põe o foco no Procurar")
                    # as setas andam nas abas com o foco nelas (pelo teclado: o Enter não leva ao Procurar)
                    await pg.focus("#tab-dados")
                    await pg.keyboard.press("Enter")
                await pg.keyboard.press("ArrowRight")
                check(await pg.get_attribute("#tab-aparencia", "aria-selected") == "true" and await pg.evaluate("document.activeElement.id") == "tab-aparencia",
                      f"{tag}: a seta para a direita vai para a próxima aba")
                await pg.screenshot(path=f"{SHOTS}/ecmais-config-{'escuro' if dark_tone else 'claro'}-{w}.png")
                if pc:
                    await pg.click(more_tab)
                    await no_menu(pg, f"{tag}: o Mais da barra lateral em Configurações")
                else:
                    await pg.evaluate(DRAGS, -120)
                    await pg.wait_for_timeout(300)
                    check((await screen(pg))["titulo"] == "Configurações", f"{tag}: arrastar para a esquerda fica em Configurações")
                    await pg.evaluate(DRAGS, 120)
                    await no_menu(pg, f"{tag}: arrastar para a direita em Configurações")
                await opens(pg, "config")
                await on_screen(pg, "config", "Configurações", ["mp-aparencia"], f"{tag}: Configurações volta na aba de antes")
                # recarregar (ou abrir o app de novo) volta na mesma tela e aba, e o Voltar ainda leva ao menu
                await pg.reload()
                await waits(pg, "() => document.getElementById('screenTitle').textContent === 'Configurações' && history.state && history.state.tela === 'config'")
                await on_screen(pg, "config", "Configurações", ["mp-aparencia"], f"{tag}: recarregado")
                await pg.go_back()
                await no_menu(pg, f"{tag}: recarregado, o Voltar")
                # saindo por outra aba de baixo, a entrada da tela é desfeita e Mais volta no menu
                await opens(pg, "lojas")
                await pg.click('#sidebar [data-lado="ofertas"]' if pc else '.tabbar [data-view="ofertas"]')
                await waits(pg, "() => !(history.state && history.state.tela) && !document.getElementById('v-ofertas').hidden")
                check(await pg.locator("#more-back").is_hidden() and (await screen(pg))["titulo"] == "Ofertas", f"{tag}: Ofertas, sem o ‹ Mais")
                await pg.click(more_tab)
                await no_menu(pg, f"{tag}: Mais de novo, depois de Ofertas")
                check(not pg.errors, f"{tag}: sem erros na página {pg.errors}")
                await b.close()

            # ----- quem vinha das abas da 1.2 volta no mesmo lugar, já no caminho novo -----
            b, pg = await page(p, width=390, height=844)
            await pg.goto(app.url)
            await pg.wait_for_timeout(800)
            for ui, title, panels, txt in (({"view": "mais", "maisTela": "", "maisAba": "lojas"}, "Lojas", ["mp-lojas"], "estava em Mais › Lojas"),
                                             ({"view": "mais", "maisTela": "", "maisAba": "dados"}, "Configurações", ["mp-dados"], "estava em Mais › Dados"),
                                             ({"view": "mais", "maisTela": "sobre", "maisAba": "casa"}, "Sobre", ["mp-sobre"], "estava em Mais › Sobre"),
                                             ({"view": "lista", "maisAba": "casa"}, "Agora", [], "estava na Minha lista")):
                await pg.evaluate("(u) => localStorage.setItem('ofertas-bairro:ui', JSON.stringify(u))", ui)
                await pg.reload()
                # o «Agora» já vem no HTML: espera também o app guardar a tela (com o computador ocupado, o teste lia antes)
                await waits(pg, f"() => document.getElementById('screenTitle').textContent === {json.dumps(title)} && JSON.parse(localStorage.getItem('ofertas-bairro:ui')).menuMais")
                t = await screen(pg)
                kept = await pg.evaluate("JSON.parse(localStorage.getItem('ofertas-bairro:ui'))")
                check(t["paineis"] == panels and kept.get("menuMais") == 1 and kept.get("maisAba") == (ui["maisAba"] if ui["maisAba"] in ("dados", "casa") else "integracoes"),
                      f"1.2 → 1.3, {txt}: abre em {title} ({t['paineis']}, {kept})")
                if panels:
                    # Aberto sem um toque, a entrada da tela vai no primeiro toque (o Chrome pula a posta sem toque)
                    await pg.click("#screenTitle")
                    t = await screen(pg)
                    check(t["volta"] and t["hist"] == t["tela"], f"1.2 → 1.3, {txt}: com o ‹ Mais e a entrada no histórico")
                    await pg.go_back()
                    await no_menu(pg, f"1.2 → 1.3, {txt}: o Voltar")
                else:
                    await pg.click('.tabbar [data-view="mais"]')
                    await no_menu(pg, f"1.2 → 1.3, {txt}: Mais abre no menu")
                    await opens(pg, "config")
                    check((await screen(pg))["paineis"] == ["mp-casa"], f"1.2 → 1.3, {txt}: Configurações na aba Casa")
                    await pg.go_back()
                    await no_menu(pg, f"1.2 → 1.3, {txt}: o Voltar em Configurações")
            # já no caminho novo, nada muda: em Mais, abre no menu
            await pg.evaluate("localStorage.setItem('ofertas-bairro:ui', JSON.stringify({view: 'mais', maisTela: '', maisAba: 'dados', menuMais: 1}))")
            await pg.reload()
            await pg.wait_for_timeout(1000)
            await no_menu(pg, "1.3: em Mais, o menu")
            # o endereço antigo #lojas abre Mais › Lojas
            await pg.goto(app.url + "#lojas")
            await pg.reload()
            await waits(pg, "() => document.getElementById('screenTitle').textContent === 'Lojas'")
            check((await screen(pg))["paineis"] == ["mp-lojas"], "o endereço antigo #lojas abre Mais › Lojas")
            check(not pg.errors, f"1.2 → 1.3: sem erros na página {pg.errors}")
            await b.close()

    # ----- um atalho de fora: Preencher o perfil abre Configurações › Casa; o Voltar volta para o Agora, o ‹ Mais vai ao menu -----
    with App({"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "lista": []}, fetch=False) as app:
        async with async_playwright() as p:
            b, pg = await page(p, width=390, height=844)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1200)
            await pg.click('.tabbar [data-view="lista"]')
            await pg.click('#comecar [data-ir="mais"]')
            await waits(pg, "() => history.state && history.state.tela === 'config'")
            await on_screen(pg, "config", "Configurações", ["mp-casa"], "Preencher o perfil")
            await pg.go_back()
            await waits(pg, "() => !(history.state && history.state.tela) && !document.getElementById('v-lista').hidden")
            t = await screen(pg)
            check(t["titulo"] == "Agora" and t["telas"] == ["v-lista"] and not t["volta"], f"Preencher o perfil, o Voltar: volta para a Minha lista ({t})")
            await pg.click('#comecar [data-ir="mais"]')
            await waits(pg, "() => history.state && history.state.tela === 'config'")
            await pg.click("#more-back")
            await no_menu(pg, "Preencher o perfil, o ‹ Mais")
            check(not pg.errors, f"atalho: sem erros na página {pg.errors}")
            await b.close()

    # Com a lista vazia depois de limpar (tudo no Histórico), sem o Vamos começar
    with App({"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "lista": [], "historico": [{"produto": "Leite integral", "compras": [], "saiu": "2026-11-10"}]}, fetch=False) as app:
        async with async_playwright() as p:
            b, pg = await page(p, width=390, height=844)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1200)
            await pg.click('.tabbar [data-view="lista"]')
            await pg.wait_for_timeout(300)
            check(await pg.locator("#comecar").is_hidden(), "lista limpa, com Histórico: sem o Vamos começar")
            await b.close()


asyncio.run(main())
summary()
