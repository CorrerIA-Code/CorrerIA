"""O relatório e os Gráficos:

- **Mostrar itens**: no alto do relatório, junto do Mostrar fotos e do Baixar PDF, ligado de início; desligado, o relatório fica com
  o cabeçalho, os números e os gráficos, sem as tabelas dos cômodos, na tela e no PDF (o Baixar PDF leva itens=0), e o
  Mostrar fotos fica só de leitura. O aparelho lembra; o Mais diz o que o relatório tem. Os três botões do mesmo
  tamanho, num cartão: lado a lado no computador, na largura toda dele; no celular, as duas chaves numa linha e o
  Baixar PDF embaixo, na largura toda.
- **O mosaico**: os cartões em duas colunas, cada um na coluna mais curta, na ordem, logo embaixo do anterior da coluna, sem o
  vão; no fim, as duas colunas terminam juntas. No relatório e nos Gráficos (as partes de «Onde está o valor», que
  nos Gráficos começa fechado; abrir refaz o mosaico); no celular, uma coluna. A casa de teste, com um bem inventado."""
import re
import zlib

from e2e_lib import OVERFLOW, main
import contextlib

# cada cartão do mosaico: a coluna (o x), o alto e o fim
CARDS = """(sel) => [...document.querySelectorAll(sel)].map((c) => { const r = c.getBoundingClientRect();
  return { id: c.id, x: Math.round(r.left), top: r.top + scrollY, bottom: r.bottom + scrollY, fechada: c.classList.contains('fechada') }; })"""


def texts(raw):
    out = []
    for m in re.finditer(rb"stream\n(.*?)\nendstream", raw, re.S):
        with contextlib.suppress(zlib.error):
            out.append(zlib.decompress(m.group(1)).decode("latin-1"))
    return "\n".join(out)


def check_mosaic(r, cs, gap, where):
    """Cada cartão, do terceiro em diante, entra na coluna que estava mais curta, logo embaixo do último dela (com o vão);
    no fim, as duas colunas terminam na mesma linha."""
    xs = sorted({c["x"] for c in cs})
    r.eq(len(xs), 2, f"{where}: duas colunas")
    background = {x: None for x in xs}
    for k, c in enumerate(cs):
        if k >= 2:
            is_short = min(xs, key=lambda x: (background[x], x))
            r.check(c["x"] == is_short, f"{where}: {c['id']} na coluna mais curta ({c['x']} e {is_short}; {background})")
            r.check(abs(c["top"] - background[c["x"]] - gap) <= 2.5, f"{where}: {c['id']} logo embaixo do anterior da coluna, {gap} px ({c['top'] - background[c['x']]:.1f})")
        background[c["x"]] = c["bottom"]
    r.check(abs(background[xs[0]] - background[xs[1]]) <= 2.5, f"{where}: as duas colunas terminam juntas ({background})")


async def body(r, p):
    r.start(search=False)
    area = r.api("POST", "api/rooms", {"kind": "bens"})["room"]
    r.api("POST", "api/items", {"room": area["id"], "name": "Terreno na serra", "cat": "imoveis", "value": 90000})
    r.api("POST", "api/items", {"room": area["id"], "name": "Carro de passeio", "cat": "veiculos", "value": 40000})
    b = await r.browser(p)
    ctx, pg = await r.page(b, "pc", "light")
    await r.open(pg, "#/relatorio", ".report")

    # -- Mostrar itens: ligado de início, ao lado do Mostrar fotos, no Filtros; o Baixar PDF fora dele
    r.check(await pg.is_checked('[data-input="rep-items"]'), "Mostrar itens ligado de início")
    r.eq(" ".join((await pg.inner_text(".rep-tools")).split()), "Filtros Tipo Completo Para o seguro Mostrar itens Mostrar fotos Baixar PDF", "no alto: o Filtros com o Tipo (1.225.0), o Mostrar itens e o Mostrar fotos, e o Baixar PDF")
    # Num cartão, do mesmo tamanho, na largura toda dele
    bb = [await pg.locator(s).bounding_box() for s in (".rep-itens", ".rep-fotos", '[data-act="rep-pdf"]')]
    card = await pg.locator(".rep-tools > .alto-lista").bounding_box()
    r.check(all(abs(x["width"] - bb[0]["width"]) <= 1.5 and abs(x["height"] - 50) <= 1 and abs(x["y"] - bb[0]["y"]) <= 1 for x in bb[:2])
            and abs(bb[0]["x"] - card["x"] - 15) <= 1.5 and abs(card["x"] + card["width"] - (bb[1]["x"] + bb[1]["width"]) - 15) <= 1.5 and bb[0]["width"] > 250,
            f"computador: os dois lado a lado, na largura toda do cartão ({[(round(x['x']), round(x['width'])) for x in bb]}, {card})")
    r.check(abs(bb[2]["width"] - 280) <= 1.5 and abs(bb[2]["height"] - 50) <= 1 and abs(card["x"] + card["width"] - (bb[2]["x"] + bb[2]["width"])) <= 1.5
            and abs(bb[2]["y"] - card["y"] - card["height"] - 18) <= 1.5, f"o Baixar PDF embaixo do cartão, à direita, com 280 px ({bb[2]}, {card})")
    background = await pg.evaluate("getComputedStyle(document.querySelector('.rep-tools > .alto-lista')).borderTopWidth")
    r.eq(background, "1px", "as escolhas num cartão, com a borda")
    await pg.click("#rep-filtros-h")
    r.eq([await pg.get_attribute("#rep-filtros-h", "aria-expanded"), " ".join((await pg.inner_text("#rep-filtros-h")).split()), await pg.is_visible(".rep-itens"), await pg.is_visible('[data-act="rep-pdf"]')],
         ["false", "Filtros · Completo, com itens, fotos", False, True], "o Filtros fechado diz o que mostra, e o Baixar PDF fica à vista")
    await r.shot(pg, "relatorio-filtros-fechado")
    await pg.reload()
    await pg.wait_for_selector(".report")
    r.check(not await pg.is_visible(".rep-itens"), "o aparelho lembra o Filtros fechado")
    await pg.click("#rep-filtros-h")
    r.check(await pg.is_visible(".rep-itens"), "e o toque abre de novo")
    r.eq(await pg.locator(".rep-room").count(), 7, "as tabelas dos 6 cômodos e a dos bens")

    # -- o mosaico de «Onde está o valor»: cada parte na coluna mais curta
    cs = await pg.evaluate(CARDS, "#rg-valor .valor-parte")
    r.eq([c["id"] for c in cs], ["rg-rooms", "rg-cats", "rg-top", "rg-bens"], "as partes na ordem de sempre")
    # No relatório, cada parte num cartão com borda, com os 18 px de sempre entre um e outro (Espaçamentos)
    check_mosaic(r, cs, 18, "relatório")
    await r.shot(pg, "relatorio-mosaico", full_page=True)

    # -- desligado: sem as tabelas e sem o Mostrar fotos; os números e os gráficos ficam
    await pg.uncheck('[data-input="rep-items"]')
    await pg.wait_for_selector(".rep-room", state="detached")
    r.eq(await pg.locator(".rep-fotos").count(), 1, "sem os itens, o Mostrar fotos fica à vista")
    r.check(await pg.is_disabled('[data-input="rep-photos"]') and await pg.is_checked('[data-input="rep-photos"]')
            and await pg.get_attribute(".rep-fotos", "aria-disabled") == "true", "só de leitura, com a escolha guardada")
    await pg.click(".rep-fotos", force=True)
    await pg.wait_for_timeout(200)
    r.check(await pg.is_checked('[data-input="rep-photos"]'), "o toque não muda o Mostrar fotos")
    r.eq(await pg.locator("#rg-valor .valor-parte").count(), 4, "os gráficos ficam")
    r.eq(await pg.locator(".rtotal > .kpi").count(), 4, "os números ficam")
    r.eq(await pg.evaluate("document.querySelector('.report').lastElementChild.className"), "marca", "a marca CorrerIA Code no fim")
    bb = [await pg.locator(s).bounding_box() for s in (".rep-itens", ".rep-fotos", '[data-act="rep-pdf"]')]
    r.check(all(abs(x["width"] - bb[0]["width"]) <= 1.5 and abs(x["y"] - bb[0]["y"]) <= 1 for x in bb[:2]), "os dois lado a lado, do mesmo tamanho")
    href = await pg.get_attribute('[data-act="rep-pdf"]', "href")
    r.check("itens=0" in href and "fotos=0" in href, f"o Baixar PDF leva a escolha ({href})")
    async with pg.expect_download(timeout=30000) as dl:
        await pg.click('[data-act="rep-pdf"]')
    with open(await (await dl.value).path(), "rb") as f:
        raw = f.read()
    t = texts(raw)
    r.check(raw.startswith(b"%PDF-") and "(Itens mais valiosos) Tj" in t and "(SAL-001) Tj" not in t and "(Subtotal) Tj" not in t,
            "o PDF sem as tabelas dos cômodos, com os gráficos")
    r.eq(int(re.search(rb"/Count (\d+)", raw).group(1)), 2, "o PDF em duas páginas (1.185.0: o «Valiosos sem foto» entra nos gráficos)")
    await r.shot(pg, "relatorio-sem-itens", full_page=True)
    await pg.reload()
    await pg.wait_for_selector(".report")
    r.check(not await pg.is_checked('[data-input="rep-items"]') and await pg.locator(".rep-room").count() == 0, "o aparelho lembra")
    await r.open(pg, "#/mais", ".menu-list")
    r.eq(await pg.evaluate("document.querySelector('.menu-row[href=\"#/relatorio\"] .mb > span').textContent"), "Os números e os gráficos. Baixa em PDF.",
         "o Mais diz o que o relatório tem")
    await r.open(pg, "#/relatorio", ".report")
    await pg.check('[data-input="rep-items"]')
    await pg.wait_for_selector(".rep-room")
    r.check(await pg.is_checked('[data-input="rep-photos"]') and await pg.locator(".rep-room td.t img").count() > 0, "ligado de novo: as tabelas, com as fotos")
    r.check("itens=0" not in await pg.get_attribute('[data-act="rep-pdf"]', "href"), "o PDF com as tabelas de novo")

    # -- os Gráficos: o mesmo mosaico, dentro de «Onde está o valor» (fechado de início; abrir refaz o mosaico)
    await r.open(pg, "#/graficos", ".kpis")
    value = (await pg.evaluate(CARDS, "#g-valor"))[0]
    r.check(value["fechada"] and value["bottom"] - value["top"] < 90, "Onde está o valor começa fechado, só com o título")
    await pg.click("#g-valor > h2")
    await pg.wait_for_timeout(300)
    cs = await pg.evaluate(CARDS, "#g-valor .valor-parte")
    r.eq([c["id"] for c in cs], ["g-rooms", "g-cats", "g-top", "g-bens"], "as partes na ordem de sempre")
    check_mosaic(r, cs, 22, "Gráficos")
    r.eq(await pg.locator("#g-time").count(), 1, "o mês a mês continua")
    duration = (await pg.evaluate(CARDS, "#g-time"))[0]
    width = await pg.evaluate("document.querySelector('#g-time').getBoundingClientRect().width")
    r.check(width > 900 and duration["bottom"] <= min(c["top"] for c in cs), f"o mês a mês na largura toda, antes de Onde está o valor ({width:.0f})")
    await r.shot(pg, "graficos-mosaico", full_page=True)
    # fechar e abrir de novo: o mosaico volta igual
    await pg.click("#g-valor > h2")
    await pg.wait_for_timeout(300)
    r.check((await pg.evaluate(CARDS, "#g-valor"))[0]["fechada"], "fecha num toque")
    await pg.click("#g-valor > h2")
    await pg.wait_for_timeout(300)
    check_mosaic(r, await pg.evaluate(CARDS, "#g-valor .valor-parte"), 22, "Gráficos, aberto de novo")
    await ctx.close()

    # -- celular: uma coluna, na ordem; as chaves (com 50 × 30 e o ícone) e o Baixar PDF um embaixo do outro, na largura toda
    for size in ("cel", "estreito"):
        ctx, pg = await r.page(b, size, "dark")
        await r.open(pg, "#/relatorio", ".report")
        cs = await pg.evaluate(CARDS, "#rg-valor .valor-parte")
        r.check(len(cs) == 4 and len({c["x"] for c in cs}) == 1 and [c["top"] for c in cs] == sorted(c["top"] for c in cs), f"{size}: os gráficos numa coluna, na ordem")
        r.eq([await pg.get_attribute("#rep-filtros-h", "aria-expanded"), await pg.is_visible(".rep-itens")], ["false", False], f"{size}: no celular, o Filtros começa fechado")
        await r.shot(pg, f"relatorio-{size}-fechado")
        await pg.click("#rep-filtros-h")
        bb = [await pg.locator(s).bounding_box() for s in (".rep-itens", ".rep-fotos", '[data-act="rep-pdf"]', ".rep-tools > .alto-lista")]
        r.check(bb[0]["y"] < bb[1]["y"] < bb[2]["y"] and len({(round(x["x"]), round(x["width"]), round(x["height"])) for x in bb[:2]}) == 1 and round(bb[2]["height"]) == 50 and abs(bb[2]["width"] - bb[3]["width"]) <= 1,
                f"{size}: as chaves e o Baixar PDF um embaixo do outro, até a borda ({[(round(x['x']), round(x['width']), round(x['height'])) for x in bb]})")
        keys = await pg.evaluate("() => [...document.querySelectorAll('.rep-sw')].map(b => { const s = b.querySelector('.switch').getBoundingClientRect(); return [s.width, s.height, b.querySelector('.ic').getBoundingClientRect().width > 0]; })")
        r.eq(keys, [[50, 30, True]] * 2, f"{size}: a chave com 50 × 30 e o ícone à vista")
        clipped = await pg.evaluate("() => [...document.querySelectorAll('.rep-tools .btn > span')].filter(s => s.scrollWidth > s.clientWidth + 1).map(s => s.textContent)")
        r.check(not clipped, f"{size}: nenhum nome cortado {clipped}")
        r.check(await pg.evaluate(OVERFLOW), f"{size}: sem rolagem para o lado")
        await r.shot(pg, f"relatorio-{size}")
        await r.open(pg, "#/graficos", ".kpis")
        await pg.click("#g-valor > h2")
        await pg.wait_for_timeout(300)
        cs = await pg.evaluate(CARDS, "#g-valor .valor-parte")
        r.check(len(cs) == 4 and len({c["x"] for c in cs}) == 1, f"{size}: os Gráficos numa coluna")
        await ctx.close()
    await b.close()


if __name__ == "__main__":
    main("e2e_report_items", body)
