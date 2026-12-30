"""O desenho: nenhum texto com menos de 12 px; o patrimônio inteiro na etiqueta, também com mais de um milhão em 320 px; o Agora em uma coluna até
1180 px; as barras dos cômodos começando no mesmo ponto; o IA do nome na cor do app; no Relatório largo, as colunas de todas as tabelas no mesmo
ponto; a soma das Vendas inteira; a Conversa com o nome, o campo e os ícones de todos os apps. Tudo com dados inventados."""
from e2e_lib import OVERFLOW, SIZES, main

SIZES.update(c390=(390, 844, True), t1000=(1000, 800, False))
# as letras com menos de 12 px (fora o desenho da marca do app e a marca do rodapé do Relatório)
TINY_ONES = """() => { const r = new Set(), w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); let n;
  while ((n = w.nextNode())) { const t = n.textContent.trim(), e = n.parentElement;
    if (!t || !e || !e.getClientRects().length || e.closest('.sr, script, style, svg.tagmark, .tag-rs, .rprosyst, .report footer, .report .rfoot')) continue;
    const f = parseFloat(getComputedStyle(e).fontSize); if (f < 12) r.add(f + ' px: ' + t.slice(0, 30) + ' (' + (e.className || e.tagName) + ')'); }
  return [...r]; }"""
SCREEN_LIST = ("#/", "#/buscar", "#/itens", "#/c/sala", "#/bens", "#/consumiveis", "#/vendas", "#/amados", "#/graficos", "#/relatorio", "#/mais", "#/comodos", "#/categorias",
         "#/pesquisas/novidades", "#/pesquisas/recursos", "#/config/opcoes", "#/config/aparencia", "#/config/integracoes", "#/config/dados", "#/i/sal-001")


async def body(r, p):
    r.start(search=False)
    r.api("PUT", "api/settings", {"consumiveis": True, "zones": True})
    assets = r.api("POST", "api/rooms", {"kind": "bens"})["room"]["id"]
    r.api("POST", "api/items", {"room": assets, "name": "Casa de praia", "cat": "imoveis", "value": 7654321})
    r.api("POST", "api/rooms", {"kind": "consumiveis"})
    for i, v in (("sal-001", 48000), ("sal-003", 11600)):
        r.api("PUT", f"api/items/{i}", {"sale": {"price": v}})
    b = await r.browser(p)

    # -- nada com menos de 12 px, em tela nenhuma
    for size in ("c390", "pc"):
        ctx, pg = await r.page(b, size, "light")
        for h in SCREEN_LIST:
            await r.open(pg, h)
            await pg.wait_for_timeout(200)
            r.eq(await pg.evaluate(TINY_ONES), [], f"[{size}] {h}: nenhum texto com menos de 12 px")
        await ctx.close()

    # -- o Agora: a etiqueta, a ordem e as barras dos cômodos
    for size, theme_name in (("estreito", "light"), ("c390", "dark"), ("t1000", "light"), ("pc", "dark"), ("largo", "light")):
        ctx, pg = await r.page(b, size, theme_name)
        await r.open(pg, "#/", "#home-comodos .rrow")
        await pg.wait_for_timeout(300)
        m = await pg.evaluate("""(() => { const q = (s) => document.querySelector(s).getBoundingClientRect(), v = document.querySelector('.tag-value'), c = document.querySelector('.tag-body'), w = document.createRange(); w.selectNodeContents(v);
          const s = getComputedStyle(c), t = q('.tagwrap'), u = q('#home-resumo'), f = q('.home-search');
          return { v: v.textContent, sobra: c.clientWidth - parseFloat(s.paddingLeft) - parseFloat(s.paddingRight) - v.scrollWidth, letra: parseFloat(getComputedStyle(v).fontSize),
            lado: Math.abs(t.top - u.top) < 2 && u.left > t.right, igual: Math.abs(t.bottom - u.bottom) < 2, busca: f.bottom <= t.top + 1 ? 'em cima' : 'embaixo', larga: Math.round(f.width) >= Math.round(u.right - t.left) - 8,
            barras: new Set([...document.querySelectorAll('#home-comodos .rrow .bar')].map((e) => Math.round(e.getBoundingClientRect().left))).size,
            nomes: [...document.querySelectorAll('#home-resumo .facts dd a')].filter((e) => e.scrollWidth > e.clientWidth + 1).map((e) => e.textContent) }; })()""")
        wide = size in ("pc", "largo")
        r.check(len(m["v"]) >= 11 and m["sobra"] >= -1 and m["letra"] >= 30, f"[{size}] o patrimônio de mais de um milhão cabe inteiro na etiqueta ({m['v']}, {m['letra']:.0f} px, sobram {m['sobra']:.0f})")
        r.eq([m["lado"], m["busca"], m["larga"]], [wide, "em cima" if size in ("t1000", "pc", "largo") else "embaixo", True],
             f"[{size}] " + ("o Procurar em cima, na linha inteira, e a etiqueta ao lado do Resumo" if wide else "tudo numa coluna só"))
        if wide:
            r.check(m["igual"], f"[{size}] a etiqueta e o Resumo com a mesma altura")
        r.eq([m["barras"], m["nomes"], await pg.evaluate(OVERFLOW)], [1, [], True], f"[{size}] as barras dos cômodos no mesmo ponto, os nomes do Resumo inteiros e nada passa da largura")
        if size in ("t1000", "pc"):
            r.check(await pg.evaluate("getComputedStyle(document.querySelector('.brand-name span')).color !== getComputedStyle(document.querySelector('.brand-name')).color && document.querySelector('.brand-name').textContent === 'InventarIA'"),
                    f"[{size}] InventarIA na barra lateral, com o IA na cor do app")
        await r.shot(pg, f"desenho-agora-{size}")

        # -- as Vendas: a contagem e a soma inteiras
        await r.open(pg, "#/vendas", ".mscreen.vendas .ssum")
        m = await pg.evaluate("""(() => { const n = document.querySelector('.vendas .ssum-n'), b = n.querySelector('b'); const q = b.getBoundingClientRect(), z = n.closest('.ssum').getBoundingClientRect();
          return [b.textContent.replace(/\\s/g, ' '), b.scrollWidth <= b.clientWidth + 1 || getComputedStyle(b).display === 'inline', q.right <= z.right + 1, getComputedStyle(n).textOverflow]; })()""")
        r.eq(m, ["R$ 59.600", True, True, "clip"], f"[{size}] Vendas: a soma inteira")

        # -- o Relatório: as colunas de todas as tabelas no mesmo ponto; no celular, os totais sem buraco
        await r.open(pg, "#/relatorio", ".report")
        m = await pg.evaluate("""(() => { const ts = [...document.querySelectorAll('.report .rcols')].filter((t) => t.getClientRects().length && getComputedStyle(t).display === 'table'), xs = (c) => new Set(ts.flatMap((t) => [...t.querySelectorAll('tbody tr:first-child td.' + c)].map((e) => Math.round(e.getBoundingClientRect().left)))).size;
          const k = [...document.querySelectorAll('.report .rtotal > .kpi')].map((e) => e.getBoundingClientRect()), d = Math.max(...k.map((q) => q.right)), ult = k[k.length - 1];
          return { tabelas: ts.length, v: xs('v'), q: xs('q'), z: xs('z'), total: Math.round(d - ult.right) }; })()""")
        if size in ("pc", "largo"):
            r.check(m["tabelas"] >= 5 and m["v"] == 1 and m["q"] == 1, f"[{size}] Relatório: a quantidade e o valor no mesmo ponto em todas as tabelas ({m})")
        r.eq([m["total"], await pg.evaluate(OVERFLOW)], [0, True], f"[{size}] Relatório: a última linha dos totais vai até o fim, e nada passa da largura")
        await ctx.close()

    # -- a Conversa
    for size, theme_name in (("c390", "dark"), ("pc", "light")):
        ctx, pg = await r.page(b, size, theme_name)
        await r.open(pg, "#/", ".chat-top")
        await pg.click(".chat-top")
        await pg.wait_for_selector("dialog[open] .chat-in")
        await pg.wait_for_timeout(400)
        m = await pg.evaluate("""(() => { const d = document.querySelector('dialog[open]'), i = d.querySelector('.chat-in .input'), s = getComputedStyle(i), us = [...d.querySelectorAll('.chat-in button')].filter((b) => b.getClientRects().length).map((b) => [b.getAttribute('aria-label') || b.textContent.trim(), (b.querySelector('use') || { getAttribute: () => '' }).getAttribute('href')]);
          return { nome: d.querySelector('.dlg-h h2').textContent.trim(), raio: s.borderTopLeftRadius, alto: Math.round(i.getBoundingClientRect().height), letra: s.fontSize, us }; })()""")
        r.eq([m["nome"], m["raio"], m["letra"]], ["Conversa", "23px", "16px"], f"[{size}] a janela se chama Conversa, com o campo arredondado")
        r.check(m["alto"] >= 46 and any(u[1] == "#i-clip" for u in m["us"]), f"[{size}] o clipe anexa ({m})")
        await ctx.close()
    await b.close()


main("desenho_1216", body)
