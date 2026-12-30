"""Uma altura só, a mesma em todos os apps da família (50 px): botões, campos, caixas de seleção, botões de escolha (as abas de Configurações, o
Tema) e as escolhas em botões nas quatro abas de Configurações, em Bens, Categorias, Novidades, Buscar e na ficha de um item novo; no celular (384
e 320 px) e no computador. Ficam de fora os botões só com ícone, os quadrinhos da IA, as linhas compactas da conferência da IA, as linhas das
listas, os interruptores e as cores."""
from e2e_lib import main

H = 50
# a grade de escolha (.seg.grouping-seg) pode ter mais de uma linha (o Ordenar por: 6 opções, 3 por linha): cada botão
# dela tem 50 px; os outros .seg são uma fileira só e contam inteiros
CONTROL_LIST = ".btn:not(.icon), .input, .select, .seg:not(.grouping-seg), .seg.grouping-seg > button, .chip, .who-p, .more-tabs"
MEASURE_IT = """(sel) => [...document.querySelectorAll(sel)].filter(e => e.offsetParent && e.getBoundingClientRect().width > 4 && !e.closest('.found, .imp-tiles, .rph, .chat-in, .tabbar, .side'))
  .map(e => [e.offsetHeight, (e.className || e.tagName) + ' ' + (e.textContent || e.placeholder || '').replace(/\\s+/g, ' ').trim().slice(0, 30)])"""


async def body(r, p):
    r.start(search=False)
    b = await r.browser(p)
    for size in ("cel", "estreito", "pc"):
        ctx, pg = await r.page(b, size, "dark")
        for route in ("#/config", "#/config/dados", "#/config/aparencia", "#/config/opcoes", "#/bens", "#/categorias", "#/novidades", "#/buscar", "#/item/novo"):
            await r.open(pg, route, "#view")
            await pg.wait_for_timeout(500)
            hs = await pg.evaluate(MEASURE_IT, CONTROL_LIST)
            outside = [x for x in hs if x[0] != H]
            r.check(not outside, f"[{size}] {route}: {len(hs)} controles, todos com {H} px {outside[:4]}")
        await r.shot(pg, f"alturas-{size}")
        await ctx.close()
    await b.close()


main("alturas", body)
