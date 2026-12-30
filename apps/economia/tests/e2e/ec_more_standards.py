# O padrão das telas do Mais: a Reposição; o Abrir tudo e o Fechar tudo dos Gráficos; o espaço entre os cartões e o Baixar PDF do Relatório; os
# espaços de Configurações › Opções; as escolhas em botões; o aviso embaixo; e, no Relatório aberto pelo CorrerIA, sem a seta de fechar. Casa inventada.
import asyncio
import datetime
import zoneinfo

from playwright.async_api import async_playwright

from base_e2e import TABS, CEP, App, open_more, check, waits, page, summary

TODAY = datetime.datetime.now(zoneinfo.ZoneInfo("America/Sao_Paulo")).date()
DAY = lambda n: (TODAY + datetime.timedelta(days=n)).isoformat()  # noqa: E731
CFG = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "lista": [{"produto": "Café Sol 500 g"}],
       "reposicao": [{"id": "aaaa1", "nome": "Ração Rex", "cada": 30, "unidade": "dia", "desde": DAY(-10)},
                     {"id": "bbbb2", "nome": "Sabão Coral", "cada": 2, "unidade": "semana", "desde": DAY(-3)},
                     {"id": "cccc3", "nome": "Vitamina D", "cada": 2, "unidade": "dia", "desde": DAY(0), "origem": "cronologia"}]}
GAPS = """(onde) => { const es = [...document.querySelectorAll(onde)].filter((e) => e.getClientRects().length);
  return es.slice(1).map((e, i) => Math.round(e.getBoundingClientRect().top - es[i].getBoundingClientRect().bottom)); }"""


def names(app):
    return sorted(r["nome"] for r in app.saved_config().get("reposicao", []))


async def main():
    with App(CFG, fetch=False) as app:
        async with async_playwright() as p:
            b, pg = await page(p)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1200)
            # ---- Reposição: a linha da contagem com o Selecionar
            await open_more(pg, "reposicao")
            await waits(pg, "() => document.querySelectorAll('#restock-items .hist-row').length === 3")
            check(await pg.text_content("#restock-n") == "3 itens" and await pg.is_visible("#restock-sel"), "a contagem e o Selecionar em cima da lista")
            lb = await pg.evaluate("""() => { const R = (i) => document.getElementById(i).getBoundingClientRect(), b = R('restock-bar');
              return [Math.round(b.top - R('restock-upper').bottom), Math.round(b.height), Math.round(R('restock-items').top - b.bottom)]; }""")
            check(lb == [8, 40, 8], f"a linha da contagem: 40 px, a 8 px do Agrupar por e da lista ({lb})")
            await pg.click("#restock-sel")
            await waits(pg, "() => document.querySelectorAll('#restock-items .restock-sel').length === 3 && !document.getElementById('selBar').hidden")
            m = await pg.evaluate("""() => { const li = document.querySelector('#restock-items .restock-sel'), mk = li.querySelector('.sel-brand').getBoundingClientRect(), nm = li.querySelector('b').getBoundingClientRect();
              return {marca: mk.left < nm.left, largura: Math.round(mk.width), barra: document.getElementById('restock-bar').hidden, acoes: [...document.querySelectorAll('#sel-actions button')].map((b) => [b.textContent.trim(), b.disabled])}; }""")
            check(m["marca"] and m["largura"] == 26 and m["barra"] and m["acoes"] == [["Apagar", True]], f"a marca na ponta esquerda; embaixo só o Apagar, apagado sem nada marcado ({m})")
            await pg.click('#restock-items [data-selrep="aaaa1"]')
            await pg.click('#restock-items [data-selrep="cccc3"]')
            check(await pg.text_content("#selN") == "2 selecionados", "dois marcados")
            await pg.click("#sel-delete-rep")
            await waits(pg, "() => document.getElementById('selBar').hidden && document.querySelectorAll('#restock-items .hist-row').length === 1")
            # o aviso como o dos outros apps: o retângulo de cantos redondos, o Desfazer com o ícone, sem o sublinhado
            ts = await pg.evaluate("""() => { const t = document.getElementById('toast'), d = document.getElementById('sel-undo'), c = getComputedStyle(t);
              return {raio: c.borderTopLeftRadius, flex: c.display, ic: !!d.querySelector('svg'), sub: getComputedStyle(d).textDecorationLine, peso: c.fontWeight}; }""")
            check(ts == {"raio": "16px", "flex": "flex", "ic": True, "sub": "none", "peso": "500"}, f"o aviso: cantos de 16 px, o Desfazer com o ícone e sem o sublinhado ({ts})")
            await pg.wait_for_timeout(900)
            check("2 itens saíram da reposição" in await pg.text_content("#toast") and names(app) == ["Sabão Coral"], f"o Apagar tira os dois e grava ({names(app)})")
            await pg.click("#sel-undo")
            await waits(pg, "() => document.querySelectorAll('#restock-items .hist-row').length === 3")
            await pg.wait_for_timeout(900)
            check(names(app) == ["Ração Rex", "Sabão Coral", "Vitamina D"], f"o Desfazer volta os dois ({names(app)})")
            # segurar o dedo num item começa com ele marcado; o Todos e o X
            await pg.dispatch_event('#restock-items [data-rep="bbbb2"]', "contextmenu")
            await waits(pg, "() => !document.getElementById('selBar').hidden")
            check(await pg.text_content("#selN") == "1 selecionado" and await pg.get_attribute('#restock-items [data-selrep="bbbb2"]', "aria-pressed") == "true", "segurar o dedo marca o item")
            await pg.click("#sel-all")
            check(await pg.text_content("#selN") == "3 selecionados", "o Todos marca os três")
            await pg.click("#sel-end")
            await waits(pg, "() => document.getElementById('selBar').hidden && !!document.querySelector('#restock-items [data-rep]')")
            # sair da tela acaba a seleção
            await pg.click("#restock-sel")
            await waits(pg, "() => !document.getElementById('selBar').hidden")
            await open_more(pg, "graficos")
            check(await pg.evaluate("() => document.getElementById('selBar').hidden"), "sair da Reposição acaba o Selecionar")
            # ---- Configurações: as cinco abas inteiras no celular, só o nome, com 13 px (a revisão final: com o ícone, a
            # última ficava cortada em 390 px); no computador, com o ícone
            await open_more(pg, "integracoes")
            for wid in (390, 600, 1280):
                await pg.set_viewport_size({"width": wid, "height": 844})
                await pg.wait_for_timeout(250)
                ab = await pg.evaluate(TABS, "#more-tabs")
                check(ab["cabe"] and ab["alto"] == 50 and ab["marcadas"] == 1 and (ab["icones"] == 0 and ab["letra"] == "13px" if wid <= 600 else ab["icones"] == 5),
                      f"{wid} px: as abas das Configurações inteiras ({ab})")
            await pg.set_viewport_size({"width": 390, "height": 844})
            await pg.wait_for_timeout(250)
            await open_more(pg, "graficos")
            # ---- Gráficos: a seta em cada cartão e o Abrir tudo / Fechar tudo
            await waits(pg, "() => document.querySelectorAll('#gr-body .g-block').length >= 3")
            await waits(pg, "() => !document.querySelector('#mp-graficos .fold-all-button').hidden")
            g = await pg.evaluate("() => [document.querySelectorAll('#gr-body .g-block.fold').length, document.querySelectorAll('#gr-body .g-block').length, document.querySelector('#mp-graficos .fold-all-button').textContent.trim()]")
            check(g[0] == g[1] and g[2] == "Fechar tudo", f"cada cartão abre e fecha; no alto, o Fechar tudo ({g})")
            await pg.click("#mp-graficos .fold-all-button")
            await waits(pg, "() => [...document.querySelectorAll('#gr-body .g-block')].every((b) => b.classList.contains('folded'))")
            check(await pg.text_content("#mp-graficos .fold-all-button") == "Abrir tudo", "o Fechar tudo fecha todos e vira o Abrir tudo")
            dl = await pg.evaluate("() => { const l = document.querySelector('#mp-graficos .fold-all-line').getBoundingClientRect(); return [Math.round(l.height), Math.round(document.getElementById('gr-body').getBoundingClientRect().top - l.bottom)]; }")
            check(dl == [40, 8], f"a linha do Abrir tudo: 40 px, a 8 px do primeiro cartão ({dl})")
            await pg.click("#mp-graficos .fold-all-button")
            await waits(pg, "() => ![...document.querySelectorAll('#gr-body .g-block')].some((b) => b.classList.contains('folded'))")
            v = await pg.evaluate("""() => { const c = document.querySelector('#gr-body .g-block'), k = [...c.children].filter((e) => e.getClientRects().length);
              return k.slice(1).map((e, i) => Math.round(e.getBoundingClientRect().top - k[i].getBoundingClientRect().bottom)); }""")
            check(v and all(x == 18 for x in v), f"dentro do cartão, um vão só, 18 px ({v})")  # Os 18 px da skill padroes-tela
            # ---- Relatório: 18 px entre os blocos; o Mostrar itens no cartão do Filtros e o Baixar PDF embaixo dele
            for w in (430, 390):
                await pg.set_viewport_size({"width": w, "height": 844})
                await open_more(pg, "relatorio")
                await waits(pg, "() => document.querySelectorAll('#report-body .g-block').length >= 3")
                vs = await pg.evaluate(GAPS, "#report-body > *")
                check(vs and all(x == 18 for x in vs), f"{w} px › Relatório: 18 px entre os blocos ({vs})")
                t = await pg.evaluate("""() => { const t = document.querySelector('#mp-relatorio .report-top'), [a, b] = [...t.children].map((e) => e.getBoundingClientRect());
                  const pdf = document.getElementById('report-pdf'), it = document.querySelector('#report-filters .report-items');
                  return {cartao: t.firstElementChild.classList.contains('upper-list') && t.firstElementChild.contains(it), mesma: Math.round(a.width) === Math.round(b.width), entre: Math.round(b.top - a.bottom),
                    pdf: pdf.classList.contains('btn') && pdf.textContent.trim(), fora: pdf.parentElement === t, chave: it.querySelector('.switch').getBoundingClientRect().right > it.querySelector('.report-items-l').getBoundingClientRect().right,
                    vao: Math.round(document.getElementById('report-body').getBoundingClientRect().top - t.getBoundingClientRect().bottom)}; }""")
                # A chave tem 50×30, como a .switch dos outros apps
                sw = await pg.evaluate("() => { const r = document.querySelector('#report-filters .report-items .switch').getBoundingClientRect(); return [Math.round(r.width), Math.round(r.height)]; }")
                check(sw == [50, 30], f"{w} px · a chave com 50×30 ({sw})")
                rs = await pg.evaluate("""() => [document.querySelectorAll('#report-body .fold, #report-body [aria-expanded]').length, getComputedStyle(document.getElementById('report-pdf')).backgroundColor,
                  Math.round(document.getElementById('report-pdf').getBoundingClientRect().height)]""")
                check(rs == [0, "rgb(26, 127, 55)", 50], f"{w} px › o Relatório sem a seta de fechar; o Baixar PDF no verde, com 50 px ({rs})")
                check(t["cartao"] and t["mesma"] and t["entre"] == 18 and t["pdf"] == "Baixar PDF" and t["fora"] and t["chave"] and t["vao"] == 18,
                      f"{w} px › o Mostrar itens no cartão do Filtros e o Baixar PDF embaixo, na mesma largura ({t})")
            # ---- Configurações › Opções: 20 px entre uma opção e outra; entre o quadro de uma opção e a seguinte, o mesmo vão
            await open_more(pg, "opcoes")
            o = await pg.evaluate("""() => { const p = document.querySelector('#mp-opcoes .panel.settings'), rs = [...p.querySelectorAll(':scope > .set-row, :scope > .sub-op')].filter((e) => e.getClientRects().length);
              return rs.slice(1).map((e, i) => e.matches('.sub-op') ? ['quadro', Math.round(e.querySelector('.sub-box').getBoundingClientRect().top - rs[i].getBoundingClientRect().bottom)]
                : [rs[i].matches('.sub-op') ? 'depois' : 'opcao', Math.round(e.querySelector('.set-t').getBoundingClientRect().top - (rs[i].querySelector(':scope > .sub-box') || rs[i]).getBoundingClientRect().bottom + (rs[i].matches('.sub-op') ? 0 : parseFloat(getComputedStyle(rs[i]).paddingBottom)))]); }""")
            check(o and all(px == {"opcao": 20, "quadro": 18, "depois": 19}[kind] for kind, px in o) and {"quadro", "depois"} <= {kind for kind, _ in o}, f"Opções: 20 px do fim de uma opção ao título da seguinte, também depois de um quadro ({o})")
            # as escolhas em botões como as do CorrerIA: a borda, sem o fundo, o ícone, a marcada cheia e sem o ✓
            e = await pg.evaluate("""() => [...document.querySelectorAll('#option-fuel-every .pick, #option-fuel .pick')].map((b) => { const c = getComputedStyle(b);
              return [b.textContent.trim(), !!b.querySelector('svg.pick-ic'), c.borderTopLeftRadius, c.backgroundColor, getComputedStyle(b.querySelector('span'), '::before').content, Math.round(b.getBoundingClientRect().height)]; })""")
            check(len(e) == 11 and all(x[1] and x[2] == "12px" and x[4] in ("none", "normal") and x[5] == 50 for x in e)
                  and all(x[3] == "rgba(0, 0, 0, 0)" for x in e if x[0] in ("7 dias", "15 dias", "30 dias")), f"Combustíveis e Buscar o preço a cada: o ícone, a borda, sem fundo e sem o ✓ ({e[:3]})")
            await open_more(pg, "casa")
            g7 = await pg.evaluate("""() => [...document.querySelectorAll('#mp-casa .group > h3')].filter((h) => h.getClientRects().length).map((h) => { let n = h.nextElementSibling;
              while (n && !n.getClientRects().length) n = n.nextElementSibling; return n ? Math.round(n.getBoundingClientRect().top - h.getBoundingClientRect().bottom) : 7; })""")
            check(g7 and all(x == 7 for x in g7), f"Casa: o título de cada campo a 7 px do que vem embaixo ({g7})")
            ic = await pg.evaluate("() => [...document.querySelectorAll('#catsCfg .pick, #household-restriction .pick')].every((b) => !!b.querySelector('svg.pick-ic'))")
            check(ic, "Casa: os tipos de loja e as restrições com o ícone")
            check(not pg.errors, f"sem erros na página {pg.errors}")
            await b.close()
    summary()


asyncio.run(main())
