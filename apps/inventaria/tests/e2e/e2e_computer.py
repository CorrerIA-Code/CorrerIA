"""O layout do computador, em 1280 e 1920 de largura: a barra lateral (seções, cômodos com o código e o valor, Novo
cômodo, a versão), sem a barra de abas; os botões no alto alinhados à direita; o Início em duas colunas; o conteúdo
com largura máxima e centralizado; as janelas no meio da tela; a ficha do item à direita; o visualizador com o painel
ao lado; e o cursor já na busca ao abrir Buscar pelo menu."""
from e2e_lib import SIZES, add, main

SIZES.setdefault("pc-grande", (1920, 1080, False))  # só neste teste

MEASURE = """() => {
  const box = (s) => { const e = typeof s === 'string' ? document.querySelector(s) : s; if (!e) return null; const r = e.getBoundingClientRect();
    return { l: Math.round(r.left), r: Math.round(r.right), t: Math.round(r.top), b: Math.round(r.bottom), w: Math.round(r.width), h: Math.round(r.height) }; };
  const shown = (s) => { const e = document.querySelector(s); return !!e && getComputedStyle(e).display !== 'none' && e.getClientRects().length > 0; };
  return { vw: document.documentElement.clientWidth, vh: innerHeight, side: box('.side'), main: box('.main'), view: box('#view'), topbar: box('.topbar'),
    padR: parseFloat(getComputedStyle(document.querySelector('.topbar')).paddingRight), tabbar: shown('.tabbar'), brandWord: shown('.eyebrow .brand-word'),
    top: [...document.querySelectorAll('.top-actions .btn')].map(box), scrollX: document.documentElement.scrollWidth > document.documentElement.clientWidth + 1 };
}"""
DLG = "(() => { const d = [...document.querySelectorAll('dialog[open]')].pop(), r = d.getBoundingClientRect(); return {l: r.left, r: r.right, t: r.top, b: r.bottom, w: r.width, h: r.height, vw: document.documentElement.clientWidth, iw: innerWidth, vh: innerHeight}; })()"


def near(a, b, tol=2):
    return abs(a - b) <= tol


def centered(g):
    """No meio da tela (a sobra de cada lado igual, com a folga da barra de rolagem reservada à direita)."""
    return abs(g["l"] - (g["iw"] - g["r"])) <= 16 and near(g["t"], g["vh"] - g["b"])


async def body(r, p):
    r.start(search=False)
    d = r.data()
    totals = {x["id"]: sum(i["value"] for i in d["items"] if i["room"] == x["id"]) for x in d["rooms"]}
    want_rooms = [[x["code"], x["name"], f"{round(totals[x['id']]):,}".replace(",", ".")] for x in d["rooms"]]
    b = await r.browser(p)
    for size, scheme, accent in (("pc", "light", "azul"), ("pc-grande", "dark", "turquesa")):
        w = SIZES[size][0]
        ctx, pg = await r.page(b, size, scheme, accent=accent)
        await r.open(pg, "#/", ".tag")
        m = await pg.evaluate(MEASURE)
        tag = f"[{w}]"

        # -- barra lateral, sem a barra de abas
        nav = await pg.evaluate("[...document.querySelectorAll('.side .nav a')].map(a => a.textContent.trim())")
        r.check(m["side"]["l"] == 0 and m["side"]["w"] == 272 and m["side"]["h"] == m["vh"] and not m["tabbar"] and not m["brandWord"],
                f"{tag} barra lateral de 272 px na altura toda, sem a barra de abas embaixo nem o nome no alto")
        r.eq(nav, ["Agora", "Buscar/", "Itens", "Bens", "Gráficos", "Relatório", "Mais"], f"{tag} as seções na barra lateral, com o atalho / do Buscar (1.155.0: Itens no lugar de Cômodos; 1.171.0: os Gráficos)")
        rooms = await pg.evaluate("[...document.querySelectorAll('.side a.side-room')].map(a => [...a.children].map(c => c.textContent.trim()))")
        r.eq(rooms, want_rooms, f"{tag} os cômodos na ordem da casa, com o código e o valor")
        r.check(await pg.text_content(".side-h span") == "6" and (await pg.text_content(".side-foot")).strip() == f"Versão {d['version']}", f"{tag} quantos cômodos e a versão no pé")
        r.eq(await pg.get_attribute(".side .nav a[href='#/']", "aria-current"), "page", f"{tag} Início marcado")

        # -- botão no alto, à direita (Catalogar foi para dentro do menu Adicionar item)
        top = m["top"]
        r.check(len(top) == 1 and top[0]["h"] == 50
                and near(top[0]["r"], m["topbar"]["r"] - m["padR"]), f"{tag} Adicionar item no alto, à direita ({top})")

        # -- 1.216.0: o Procurar e o Fechar tudo numa linha inteira; embaixo, a etiqueta e o Resumo lado a lado, da mesma altura
        search, tag_label, summary = await pg.evaluate("['.home-search', '.tagwrap', '#home-resumo'].map(s => { const r = document.querySelector('.hero ' + s).getBoundingClientRect(); return [r.left, r.right, r.top, r.bottom].map(Math.round); })")
        r.check(search[3] < min(tag_label[2], summary[2]) and near(search[0], tag_label[0]) and near(search[1], summary[1]), f"{tag} o Procurar em cima, na largura toda ({search})")
        r.check(tag_label[1] < summary[0] and near(tag_label[2], summary[2]) and near(tag_label[3], summary[3]), f"{tag} a etiqueta e o Resumo lado a lado, da mesma altura ({tag_label}, {summary})")
        secs = await pg.evaluate("[...document.querySelectorAll('#view .sec:not(.home-summary)')].map(e => { const r = e.getBoundingClientRect(); return [Math.round(r.left), Math.round(r.right)]; })")
        r.check(len(secs) == 2 and all(s == secs[0] for s in secs), f"{tag} Cômodos e Cadastrados recentemente na largura toda ({secs})")
        if w == 1920:
            r.check(m["view"]["w"] > 1500 and m["view"]["l"] == m["main"]["l"] and near(m["view"]["r"], m["main"]["r"]), f"{tag} 1.147.0: o conteúdo na largura toda, sem sobrar os lados ({m['view']}, {m['main']})")
        else:
            r.check(m["view"]["l"] == m["main"]["l"] == 272 and near(m["view"]["r"], m["main"]["r"]), f"{tag} conteúdo ocupa a área ao lado da barra ({m['view']})")
        r.check(not m["scrollX"], f"{tag} sem rolagem para o lado")
        await r.shot(pg, f"inicio-{w}")

        # -- abrir pelo menu: o cômodo fica marcado; Buscar já com o cursor
        await pg.click(".side a.side-room[href='#/c/escritorio']")
        await pg.wait_for_selector(".rhead h1")
        r.eq(await pg.evaluate("[...document.querySelectorAll('.side [aria-current=page]')].map(a => [...a.children].map(c => c.textContent.trim()))"),
             [want_rooms[3]], f"{tag} o cômodo aberto fica marcado na barra lateral")
        await pg.click(".side .nav a[href='#/buscar']")
        await pg.wait_for_selector(".sbar")
        await pg.wait_for_timeout(200)
        r.eq(await pg.evaluate("document.activeElement.dataset.input"), "search-q", f"{tag} Buscar pelo menu: o cursor já na busca")

        # -- janelas no meio da tela
        await add(pg)
        await pg.wait_for_selector("#f-name")
        await pg.wait_for_timeout(300)
        g = await pg.evaluate(DLG)
        broad = min(1280, w - 272 - 48)  # Até 1280 px, sem passar da tela ao lado da barra
        r.check(abs(g["w"] - broad) <= 1 and centered(g), f"{tag} Novo item no meio da tela, larga, com {broad} px ({g})")
        await r.shot(pg, f"janela-item-{w}")
        await pg.click('[data-ed="cancel"]')
        await pg.click('.side [data-act="room-new"]')
        await pg.wait_for_selector("#rn-name")
        await pg.wait_for_timeout(300)
        g = await pg.evaluate(DLG)
        r.check(abs(g["w"] - broad) <= 1 and centered(g), f"{tag} Novo cômodo, pela barra lateral: a janela de adicionar também larga, no meio ({g})")
        await pg.click("dialog [data-x]")

        # -- a ficha do item à direita, com a página atrás
        await r.open(pg, "#/i/sal-001", "dialog.sheet h1")
        await pg.wait_for_timeout(350)
        g = await pg.evaluate(DLG)
        r.check(g["w"] == 560 and g["r"] > g["iw"] - 20 and g["t"] == 0 and near(g["h"], g["vh"]), f"{tag} a ficha abre à direita, na altura toda, com 560 px")
        r.check(near(g["r"], g["iw"]), f"{tag} a ficha encosta na borda direita da janela ({g['r']} de {g['iw']})")
        await r.shot(pg, f"ficha-{w}")

        # -- visualizador: a foto e o painel ao lado
        await r.open(pg, "#/c/sala", ".rhead")
        await pg.click(".strip .ph")
        await pg.wait_for_selector("dialog.viewer .vside")
        await pg.wait_for_timeout(300)
        v = await pg.evaluate("['.vimg', '.vside'].map(s => { const r = document.querySelector('dialog.viewer ' + s).getBoundingClientRect(); return [Math.round(r.left), Math.round(r.right), Math.round(r.width)]; })")
        r.check(v[1][2] == 340 and v[1][0] >= v[0][1] - 1, f"{tag} visualizador: o painel de 340 px ao lado da foto ({v})")
        await r.shot(pg, f"visualizador-{w}")
        await pg.keyboard.press("Escape")

        # --: os cartões de cada aba das Configurações em linhas de dois: as colunas, no máximo dois por linha, os dois de cada linha (abertos)
        # terminando juntos e uma linha de dois
        measures = """() => { const g = document.querySelector('#mp.cfg-pairs'), cs = [...g.children].filter(c => c.getClientRects().length)
            .map(c => ({r: c.getBoundingClientRect(), f: c.classList.contains('folded')}));
          const xs = new Set(cs.map(c => Math.round(c.r.left))).size, ls = {};
          cs.forEach(c => (ls[Math.round(c.r.top)] = ls[Math.round(c.r.top)] || []).push(c));
          const ps = Object.values(ls).filter(l => l.length === 2);
          return [xs, Object.values(ls).every(l => l.length <= 2), ps.filter(l => !l[0].f && !l[1].f).every(l => Math.abs(l[0].r.bottom - l[1].r.bottom) <= 1), ps.length > 0]; }"""
        # no cartão de meia largura, nenhum botão passa da borda dele (o Criar backup, os Baixar)
        outside = """() => [...document.querySelectorAll('#mp.cfg-pairs > .panel')].flatMap(p => { const c = p.getBoundingClientRect();
          return [...p.querySelectorAll('.btn')].filter(b => b.getClientRects().length).map(b => b.getBoundingClientRect())
            .filter(r => r.left < c.left - 1 || r.right > c.right + 1).map(() => p.id); })"""
        for tab in ("dados", "integracoes", "opcoes"):
            await r.open(pg, f"#/config/{tab}", "#mp")
            await pg.wait_for_timeout(600)
            mos = await pg.evaluate(measures)
            r.check(mos == [2, True, True, True], f"{tag} Configurações › {tab}: em linhas de dois, cada par terminando junto ({mos})")
            they_leave = await pg.evaluate(outside)
            r.check(not they_leave, f"{tag} Configurações › {tab}: os botões dentro do cartão ({they_leave})")
            await r.shot(pg, f"config-{tab}-{w}")
        # Todos fechados, cada linha com a altura do cartão e o vão de 18 px (antes, a grade esticava as linhas até a altura da tela)
        await r.open(pg, "#/config/integracoes", "#mp")
        await pg.click("#view .fold-all-button")
        await pg.wait_for_timeout(400)
        gaps = await pg.evaluate("""() => { const cs = [...document.querySelectorAll('#mp.cfg-pairs > *')].filter(c => c.getClientRects().length)
            .map(c => c.getBoundingClientRect()), ls = [...new Set(cs.map(r => Math.round(r.top)))].sort((a, b) => a - b);
          return ls.slice(1).map((t, i) => t - Math.round(Math.max(...cs.filter(r => Math.round(r.top) === ls[i]).map(r => r.bottom)))); }""")
        r.check(len(gaps) >= 1 and all(17 <= v <= 19 for v in gaps), f"{tag} Configurações fechadas: 18 px entre as linhas ({gaps})")
        await pg.click("#view .fold-all-button")
        await ctx.close()
    await b.close()


main("computador", body)
