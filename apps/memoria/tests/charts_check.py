# MemorIA Mais › Gráficos. Os 3
# números do alto (o ruim em vermelho), os gráficos na ordem (Blocos parados primeiro, Hábito de escrita com o calendário,
# Checklists abertos há muito tempo, Ritmo de escrita, Quem escreve; 1.108.2: sem o Abrem sozinhos, sem escrita), nada para clicar dentro dos cartões, o
# diário parado em vermelho e o Quem escreve com a frase de quando aparece. 390 e 320 px, claro e escuro, e 1280 px.
# O Filtros igual ao de Folhas (o cartão, o título e os botões com as mesmas medidas; fechado no celular, com o que
# vale ao lado do nome), nenhuma palavra do Resumo partida em 320 px, a linha dos números sem vão e as telas sem folha.
#
# Usa a prévia (sem servidor), com blocos velhos inventados postos pela página: cd frontend && npm run build, depois
#   python3 tests/charts_check.py [pasta das capturas]
import os, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parent.parent
PREVIEW = os.environ.get("MEMORIA_PREVIEW_URL") or (REPO / "preview" / "memoria-preview.html").as_uri()
SHOTS = Path(sys.argv[1] if len(sys.argv) > 1 else os.environ.get("MEMORIA_SHOTS", Path(tempfile.gettempdir()) / "memoria-shots"))
SHOTS.mkdir(parents=True, exist_ok=True)

n_ok, failed = 0, []


def check(c, label):
    global n_ok
    print(("PASS " if c else "FAIL ") + label, flush=True)
    if c:
        n_ok += 1
    else:
        failed.append(label)


# blocos inventados: um parado há 120 dias (com um item aberto desde então) e um que abre de manhã e ninguém escreve
STALE_LIST = """(el) => {
  const d = el.api.data, now = Date.now(), day = 86400000;
  d.blocks.push({ id: "receitas001", name: "Receitas antigas", color: "rosa", paper: "pautado", periods: [], times: [], order: 9, created: now - 200 * day, updated: now - 120 * day });
  d.blocks.push({ id: "alonga00001", name: "Alongamento", color: "verde", paper: "pautado", periods: ["manha"], times: [], order: 10, created: now - 60 * day, updated: now - 60 * day });
  d.pages.push({ id: "pgrecei0001", block: "receitas001", text: "Bolo de fubá\\n☐ Comprar fubá", times: [], created: now - 150 * day, updated: now - 120 * day });
  d.pages.push({ id: "pgalong0001", block: "alonga00001", text: "Pescoço e ombros", times: [], created: now - 60 * day, updated: now - 60 * day });
  el._applyReset(structuredClone(d));
}"""
Q = "(el, s) => [...el.renderRoot.querySelectorAll(s)].map((x) => x.textContent.replace(/\\s+/g, ' ').trim())"
IDS = "(el) => [...el.renderRoot.querySelectorAll('.chart-grid > .panel')].map((p) => p.id)"
# as linhas da grade: [[id, altura],...] dos cartões com o mesmo alto
ROWS = """(el) => { const l = {}; for (const p of el.renderRoot.querySelectorAll('.chart-grid > .panel')) { const r = p.getBoundingClientRect();
  (l[Math.round(r.top)] ||= []).push([p.id, Math.round(r.height), Math.round(r.width)]); } return Object.values(l); }"""
BLOCK = "(el, id) => { const b = el._data.blocks.find((x) => x.id === id); return b ? { archived: !!b.archived, periods: b.periods || [], times: b.times || [] } : null; }"
TOAST = "(el) => { const t = el.renderRoot.querySelector('.toast'); return t ? t.textContent.replace(/\\s+/g, ' ').trim() : ''; }"
OVER = "(el) => { const p = el.renderRoot.querySelector('.chart-page'); return [document.documentElement.scrollWidth - innerWidth, p.scrollWidth - p.clientWidth]; }"
LOOSE_ONES = "(el) => [...el.renderRoot.querySelectorAll('.chart-page .panel[id^=mg-]')].flatMap((p) => [...p.querySelectorAll('a, button, [role=button]')].filter((e) => !e.closest('.more-head')).map((e) => p.id + ': ' + e.outerHTML.slice(0, 80)))"


# As medidas do cartão do Filtros (o de Folhas e o dos Gráficos têm de dar o mesmo)
CASH = """(el) => { const p = el.renderRoot.querySelector('.panel.upper-list'); if (!p) return null;
  const m = (s, ks) => { const e = s ? p.querySelector(s) : p; if (!e) return null; const c = getComputedStyle(e); return ks.map((k) => c[k]).concat(s ? Math.round(e.getBoundingClientRect().height) : []); };
  const letra = ['fontSize', 'fontWeight', 'color'], bot = [...letra, 'borderTopWidth', 'borderRadius', 'backgroundColor', 'padding'];
  return { painel: m('', ['padding', 'borderRadius', 'marginBottom', 'backgroundColor', 'borderTopWidth', 'width']), cabeca: m('.filters-label', letra), dentro: [getComputedStyle(p.querySelector('.filters')).margin],
    titulo: m('.filters .field > .flabel', letra), pessoa: m('.who-filter .pick:not(.on)', bot), ligado: m('.who-filter .pick.on', bot), arquivados: m('.search-opts .pick', bot) }; }"""
# as linhas de um grupo de botões ou de números: [quantos, a distância do último até a borda], de cada linha
FULL_ROW = """(el, [grupo, item]) => { const g = el.renderRoot.querySelector(grupo), r = g.getBoundingClientRect(), l = {};
  for (const x of g.querySelectorAll(item)) { const b = x.getBoundingClientRect(); (l[Math.round(b.top)] ||= []).push(b.right); }
  return Object.values(l).map((d) => [d.length, Math.round(r.right - Math.max(...d))]); }"""
# as palavras que ficaram em duas linhas (partidas no meio)
MATCHES = """(el, s) => { const out = []; for (const e of el.renderRoot.querySelectorAll(s)) { const w = document.createTreeWalker(e, NodeFilter.SHOW_TEXT);
  for (let n; (n = w.nextNode()); ) for (const m of n.data.matchAll(/\\S+/g)) { const r = document.createRange(); r.setStart(n, m.index); r.setEnd(n, m.index + m[0].length); if (r.getClientRects().length > 1) out.push(m[0]); } } return out; }"""


def charts(a, pg):
    a.evaluate("(el) => el._go('/graficos')")
    pg.wait_for_timeout(700)


with sync_playwright() as p:
    b = p.chromium.launch()
    for scheme, w in (("light", 390), ("dark", 390), ("light", 320), ("dark", 1280)):
        tag = f"{scheme} {w}px"
        ctx = b.new_context(viewport={"width": w, "height": 860}, color_scheme=scheme, has_touch=w < 1000)
        ctx.set_default_timeout(8000)
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(PREVIEW)
        a = pg.locator("memoria-app")
        a.locator(".page-title").first.wait_for()
        pg.wait_for_timeout(400)
        a.evaluate(STALE_LIST)
        charts(a, pg)

        # ---- a ordem: os números, depois os gráficos (Blocos parados primeiro)
        ids = a.evaluate(IDS)
        check(ids == ["mg-resumo", "mg-parados", "mg-habito", "mg-checklists", "mg-ritmo", "mg-pessoas"], f"{tag}: os gráficos na ordem, sem o Abrem sozinhos ({ids})")
        check("Abrem" not in a.locator(".chart-page").inner_text(), f"{tag}: nada do Abrem sozinhos, sem escrita")
        nums = a.evaluate(Q, "#mg-resumo .chart-kpi")
        check(len(nums) == 3 and "Parados" in nums[0] and "Sem escrever" in nums[1] and "Itens abertos" in nums[2], f"{tag}: os 3 números ({nums})")
        kpis = a.evaluate("(el) => [...el.renderRoot.querySelectorAll('#mg-resumo .chart-kpi')].map((k) => Math.round(k.getBoundingClientRect().top))")
        check(w < 640 or len(set(kpis)) == 1, f"{tag}: os 3 números numa linha, sem buraco ({kpis})")
        if w >= 1000:
            lines = a.evaluate(ROWS)
            equal = all(len({h for _, h, _ in l}) == 1 for l in lines)
            check(equal and [len(l) for l in lines] == [1, 2, 2, 1], f"{tag}: como no ResolvIA, duas colunas e os cartões de uma linha com a altura do maior ({lines})")
        check(a.locator("#mg-resumo .chart-kpi.ruim[data-n=parados]").count() == 1, f"{tag}: Parados em vermelho (um bloco há 120 dias)")
        check(a.locator("#mg-resumo .chart-kpi .chart-kpi-ic svg").count() == 3, f"{tag}: o ícone em cada número")
        color = a.evaluate("(el) => getComputedStyle(el.renderRoot.querySelector('#mg-resumo .chart-kpi.ruim b')).color")
        check(color in ("rgb(198, 61, 47)", "rgb(255, 122, 107)"), f"{tag}: o vermelho da família ({color})")

        # ---- Blocos parados: o ranking, 🔴 mais de 60 dias; Sem botão nenhum
        rows = a.evaluate(Q, "#mg-parados .chart-bar-name")
        check(rows[:1] == ["Receitas antigas"], f"{tag}: o mais parado primeiro ({rows})")
        check(a.locator("#mg-parados .chart-bar-row").first.locator(".chart-bar-val.ruim").count() == 1, f"{tag}: 120 dias em vermelho")
        check(a.locator("#mg-parados .panel-lead.ruim").count() == 1, f"{tag}: a linha de cima diz o ruim")
        loose = a.evaluate(LOOSE_ONES)
        check(loose == [], f"{tag}: nada para clicar dentro dos gráficos ({loose})")
        clipped = a.evaluate("(el) => [...el.renderRoot.querySelectorAll('.chart-kpi-t, .chart-bar-name span')].filter((x) => x.scrollWidth > x.clientWidth + 1).map((x) => x.textContent)")
        check(clipped == [], f"{tag}: nenhum nome cortado ({clipped})")

        # ---- Hábito de escrita: o calendário de 16 semanas
        check(a.locator("#mg-habito .chart-cal i").count() == 16 * 7, f"{tag}: 16 semanas de domingo a sábado")
        check(a.locator("#mg-habito .chart-cal i.n1, #mg-habito .chart-cal i.n2, #mg-habito .chart-cal i.n3, #mg-habito .chart-cal i.n4").count() >= 20, f"{tag}: os dias com escrita pintados")
        check(a.locator("#mg-habito .chart-legend").count() == 1, f"{tag}: Menos … Mais")
        lead = a.evaluate(Q, "#mg-habito .panel-lead")
        check(len(lead) == 1 and lead[0].startswith(("Escrito hoje", "Última escrita")), f"{tag}: o hábito em dia ({lead})")

        # ---- Checklists; Quem escreve
        items = a.evaluate(Q, "#mg-checklists .chart-bar-name")
        check(items[:1] == ["Comprar fubá"], f"{tag}: o item aberto mais velho primeiro ({items})")
        check(a.evaluate(Q, "#mg-checklists .chart-bar-detail")[:1] == ["Receitas antigas"], f"{tag}: o bloco do item embaixo")
        who = a.evaluate(Q, "#mg-pessoas .chart-bar-name")
        check(who == ["Ana", "Beto"], f"{tag}: quem escreve, do registro ({who})")
        check(a.locator("#mg-ritmo .chart-col").count() == 6, f"{tag}: o ritmo dos 6 meses")

        # ---- O Resumo: a palavra inteira, a linha dos números sem vão
        check(a.evaluate(MATCHES, ".chart-kpi-t, .chart-kpi small") == [], f"{tag}: nenhuma palavra do Resumo partida ({a.evaluate(MATCHES, '.chart-kpi-t, .chart-kpi small')})")
        full = a.evaluate(FULL_ROW, ["#mg-resumo .chart-kpis", ".chart-kpi"])
        check([n for n, _ in full] == ([3] if w >= 640 else [2, 1]) and all(abs(d) <= 1 for _, d in full), f"{tag}: as linhas dos números vão até a borda ({full})")
        # ---- O Filtros: fechado no celular na primeira vez, aberto no computador; o que vale ao lado do nome
        hdr = a.locator(".chart-page .filters-label")
        is_open = hdr.get_attribute("aria-expanded") == "true"
        check(hdr.count() == 1 and is_open == (w >= 1000), f"{tag}: o Filtros {'aberto' if w >= 1000 else 'fechado'} na primeira vez")
        if not is_open:
            check(" ".join(hdr.inner_text().split()) == "Filtros · Todos", f"{tag}: fechado, o que vale ao lado ({hdr.inner_text()!r})")
            hdr.click()
            pg.wait_for_timeout(300)
        names = a.evaluate(Q, ".chart-page .upper-list .pick")
        check(names == ["Ana", "Beto", "Da casa", "Todos", "Incluir arquivados"], f"{tag}: De quem é e o Incluir arquivados ({names})")
        full = a.evaluate(FULL_ROW, [".chart-page .who-filter .chip-track", ".pick"]) + a.evaluate(FULL_ROW, [".chart-page .search-opts", ".pick"])
        check(all(abs(d) <= 1 for _, d in full), f"{tag}: as linhas de botões vão até a borda ({full})")
        gap = a.evaluate("(el) => { const r = (s) => el.renderRoot.querySelector(s).getBoundingClientRect(); return Math.round(r('.chart-grid').top - r('.upper-list').bottom); }")
        check(gap == 18, f"{tag}: 18 px até o primeiro cartão ({gap})")
        from_here = a.evaluate(CASH)
        a.evaluate("(el) => el._go('/buscar')")
        pg.wait_for_timeout(600)
        if a.locator(".filters-label[aria-expanded=false]").count():
            a.locator(".filters-label[aria-expanded=false]").first.click()
            pg.wait_for_timeout(300)
        a.locator(".who-filter .pick", has_text="Todos").click()
        pg.wait_for_timeout(300)
        from_sheets = a.evaluate(CASH)
        check(from_here == from_sheets and None not in from_here.values(), f"{tag}: a caixa Filtros igual à de Folhas ({ {k: (from_here[k], from_sheets[k]) for k in from_here if from_here[k] != from_sheets[k]} })")
        charts(a, pg)

        over = a.evaluate(OVER)
        check(over[0] <= 0 and over[1] <= 0, f"{tag}: nada passa da borda ({over})")
        check(not errs, f"{tag}: sem erros {errs}")
        pg.screenshot(path=str(SHOTS / f"graficos-{scheme}-{w}.png"), full_page=True)

        if (scheme, w) != ("light", 390):
            ctx.close()
            continue

        # ---- O Filtros muda os números; o que não deixa folha diz isso e tem o botão
        summary = lambda: a.evaluate(Q, "#mg-resumo .panel-lead")
        all_items = summary()
        a.locator(".who-filter .pick", has_text="Beto").click()
        pg.wait_for_timeout(300)
        check(summary() != all_items and a.evaluate(Q, ".who-filter .pick.on") == ["Beto"], f"o Beto: só os blocos dele ({all_items} {summary()})")
        a.locator(".chart-page .filters-label").click()
        pg.wait_for_timeout(300)
        check(" ".join(a.locator(".chart-page .filters-label").inner_text().split()) == "Filtros · Beto", "fechado: Filtros · Beto")
        a.locator(".chart-page .filters-label").click()
        a.evaluate("(el) => { el._guardaDados = structuredClone(el.api.data); const d = structuredClone(el.api.data); d.pages = d.pages.filter((p) => (d.blocks.find((b) => b.id === p.block) || {}).owner !== 'Beto'); el._applyReset(d); }")
        pg.wait_for_timeout(400)
        nothing_val = a.locator(".chart-page .search-nothing")
        check(nothing_val.count() == 1 and " ".join(nothing_val.inner_text().split()) == "Nenhuma folha com esses filtros. Limpar filtros" and a.locator(".chart-page .chart-grid").count() == 0, "sem folha do Beto: a frase e o Limpar filtros")
        pg.screenshot(path=str(SHOTS / "graficos-sem-folha-dele.png"))
        nothing_val.locator(".btn").click()
        pg.wait_for_timeout(300)
        check(a.evaluate(Q, ".who-filter .pick.on") == ["Todos"] and a.locator(".chart-page .chart-grid").count() == 1, "o Limpar filtros traz tudo de volta")
        a.evaluate("(el) => { const d = structuredClone(el.api.data); d.pages = []; el._applyReset(d); }")
        pg.wait_for_timeout(400)
        read_data = " ".join(a.locator(".chart-page").inner_text().split())
        check("Os gráficos aparecem quando houver folhas escritas." in read_data and a.locator(".chart-page .panel").count() == 1 and a.locator(".chart-page .now-order").count() == 0, f"a casa sem folha: um cartão só ({read_data[:160]!r})")
        wid = a.evaluate("(el) => [...el.renderRoot.querySelectorAll('.chart-page .sheet-actions .btn')].map((b) => [b.textContent.trim(), Math.round(b.getBoundingClientRect().width), Math.round(b.getBoundingClientRect().height)])")
        check([x[0] for x in wid] == ["Ver blocos", "Adicionar"] and len({tuple(x[1:]) for x in wid}) == 1, f"os botões do mesmo tamanho ({wid})")
        pg.screenshot(path=str(SHOTS / "graficos-sem-folhas.png"))
        a.locator(".chart-page .sheet-actions .btn", has_text="Adicionar").click()
        pg.wait_for_timeout(500)
        check(a.locator(".sheet").count() == 1, "o Adicionar abre a janela de sempre")
        a.evaluate("(el) => el._closeSheet()")
        pg.wait_for_timeout(400)
        a.evaluate("(el) => el._applyReset(el._guardaDados)")
        charts(a, pg)

        # ---- o diário parado: 20 dias depois, em vermelho
        a.evaluate("async (el) => { el._now = Date.now() + 20 * 86400000; await el.updateComplete; }")
        lead = a.evaluate(Q, "#mg-habito .panel-lead.ruim")
        check(len(lead) == 1 and lead[0].startswith("Diário parado: nada escrito há"), f"o diário parado ({lead})")
        check(a.locator("#mg-resumo .chart-kpi.ruim[data-n=sem_escrever]").count() == 1, "Sem escrever em vermelho")
        pg.screenshot(path=str(SHOTS / "graficos-diario-parado.png"), full_page=True)
        # ---- sem histórico ainda: o Quem escreve junta dados
        a.evaluate("async (el) => { el._now = Date.now(); el._hist = { desde: '', edicoes: [], marcas: [], checks: {} }; await el.updateComplete; }")
        empty = a.evaluate(Q, "#mg-pessoas .chart-empty")
        check(empty == ["O gráfico aparece com 2 semanas de histórico."], f"Quem escreve com a frase de quando aparece ({empty})")
        # ----: o botão Ordem dos cartões no fim dos
        # Gráficos abre a janela, cada cartão com a alça e a chave Mostrar; arrastar o Ritmo de escrita para o alto e
        # desligar o Hábito de escrita; os Gráficos seguem, e a ordem fica (ida e volta)
        a.evaluate("(el) => el._go('/config/opcoes')")
        pg.wait_for_timeout(700)
        check(a.locator("#graficos-ordem").count() == 0 and "Ordem dos cartões" not in a.locator(".page").first.inner_text(), "Configurações › Opções: sem o cartão Gráficos")
        charts(a, pg)
        end = a.evaluate("(el) => { const p = el.renderRoot.querySelector('.chart-page'); return p.lastElementChild.className; }")
        btn = a.locator(".chart-page .now-order")
        style = a.evaluate("(el) => { const s = getComputedStyle(el.renderRoot.querySelector('.chart-page .now-order')); return [s.display, s.justifyContent, s.minHeight, s.fontWeight, s.fontSize]; }")
        check(btn.count() == 1 and btn.inner_text().strip() == "Ordem dos cartões" and "now-order" in end and style == ["flex", "center", "50px", "600", "14px"],
              f"Gráficos: o Ordem dos cartões, o último da aba, como o do Agora do ResolvIA ({end}, {style})")
        btn.scroll_into_view_if_needed()
        pg.screenshot(path=str(SHOTS / "graficos-ordem-botao-390.png"))
        btn.click()
        pg.wait_for_timeout(600)
        box = a.locator(".sheet")
        check(box.locator("h3").first.inner_text().strip() == "Ordem dos cartões" and "A ordem dos Gráficos e quais cartões aparecem, para todos da casa." in box.inner_text(), "a janela: Ordem dos cartões e a frase")
        check(box.locator(".sheet-actions .btn:disabled").count() == 1, "na ordem de sempre: o Voltar à ordem de sempre apagado (1.110.3)")
        names = a.evaluate(Q, ".sheet .nc-row .label")
        check(names == ["Resumo", "Blocos parados", "Hábito de escrita", "Itens sem marcar há muito tempo", "Ritmo de escrita", "Quem escreve"] and box.locator(".nc-row .grip").count() == 6
              and box.locator("input[aria-label='Mostrar Ritmo de escrita']").count() == 1, f"Ordem dos cartões: cada cartão com a alça e a chave ({names})")
        handle = box.locator(".nc-row[data-card=ritmo] .grip").bounding_box()
        top = box.locator(".nc-row").first.bounding_box()
        pg.mouse.move(handle["x"] + handle["width"] / 2, handle["y"] + handle["height"] / 2)
        pg.mouse.down()
        pg.mouse.move(handle["x"] + handle["width"] / 2, top["y"] + 4, steps=14)
        pg.mouse.up()
        pg.wait_for_timeout(600)
        names = a.evaluate(Q, ".sheet .nc-row .label")
        check(names[:2] == ["Ritmo de escrita", "Resumo"], f"arrastado pela alça: o Ritmo de escrita no alto ({names[:3]})")
        box.locator("input[aria-label='Mostrar Hábito de escrita']").uncheck()
        pg.wait_for_timeout(500)
        check(box.locator(".nc-row.off[data-card=habito]").count() == 1, "o escondido fica apagado")
        check(box.locator(".sheet-actions .btn:enabled").count() == 1, "com uma ordem própria: Voltar à ordem de sempre, que se pode tocar")
        pg.screenshot(path=str(SHOTS / "graficos-ordem-390.png"))
        a.locator(".sheet .icon-btn[aria-label='Fechar']").click()
        pg.wait_for_timeout(500)
        charts(a, pg)
        ids = a.evaluate(IDS)
        check(ids[:2] == ["mg-ritmo", "mg-resumo"] and "mg-habito" not in ids and len(ids) == 5, f"os Gráficos na ordem nova, sem o Hábito de escrita ({ids})")
        a.locator(".chart-page .now-order").click()
        pg.wait_for_timeout(500)
        check(a.evaluate(Q, ".sheet .nc-row .label")[:2] == ["Ritmo de escrita", "Resumo"], "a ordem ficou (ida e volta)")
        a.locator(".sheet .sheet-actions .btn").click()
        pg.wait_for_timeout(500)
        # It stays, disabled
        check(a.evaluate(Q, ".sheet .nc-row .label")[:2] == ["Resumo", "Blocos parados"] and a.locator(".sheet .sheet-actions .btn:disabled").count() == 1, "Voltar à ordem de sempre: the order of always, the button disabled")
        # A lista maior que a janela: a última linha vai ao alto num gesto só, porque perto do título a janela rola
        pg.set_viewport_size({"width": 390, "height": 520})
        pg.wait_for_timeout(400)
        scrolls = "(el) => Math.round(el.renderRoot.querySelector('.sheet').scrollTop)"
        background = a.evaluate("(el) => { const s = el.renderRoot.querySelector('.sheet'); s.scrollTop = 9999; return Math.round(s.scrollTop); }")
        last, hdr = box.locator(".nc-row .grip").last.bounding_box(), box.locator(".sheet-head").bounding_box()
        x, y = last["x"] + last["width"] / 2, last["y"] + last["height"] / 2
        pg.mouse.move(x, y)
        pg.mouse.down()
        pg.wait_for_timeout(250)
        stop_point = a.evaluate(scrolls)
        pg.mouse.move(x, hdr["y"] + hdr["height"] + 4, steps=6)
        pg.wait_for_timeout(1200)
        pg.screenshot(path=str(SHOTS / "graficos-ordem-rola-390.png"))
        top_edge = a.evaluate(scrolls)
        pg.mouse.up()
        pg.wait_for_timeout(500)
        names = a.evaluate(Q, ".sheet .nc-row .label")
        check(background > 60 and stop_point == background and top_edge == 0 and names[:2] == ["Quem escreve", "Resumo"], f"arrastar até a borda rola a janela ({background}, {stop_point}, {top_edge}, {names[:2]})")
        a.locator(".sheet .sheet-actions .btn").click()
        pg.set_viewport_size({"width": 390, "height": 844})
        pg.wait_for_timeout(500)
        a.locator(".sheet .icon-btn[aria-label='Fechar']").click()
        pg.wait_for_timeout(400)
        a.evaluate("(el) => el._saveSettings({ app: { charts_order: null, charts_hidden: null } })")
        pg.wait_for_timeout(300)
        charts(a, pg)
        ids = a.evaluate(IDS)
        check(ids[:2] == ["mg-resumo", "mg-parados"] and len(ids) == 6, f"de volta à ordem de sempre ({ids})")
        check(not errs, f"as ações sem erros {errs}")
        ctx.close()
    b.close()

print(f"\n{n_ok} ok, {len(failed)} falharam")
if failed:
    for f in failed:
        print("  -", f)
    sys.exit(1)
