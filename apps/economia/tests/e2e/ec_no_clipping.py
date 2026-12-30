# O page/no-clipping.js (igual em todos os apps) confere os botões quando a tela muda. Uma fileira que não cabe (a letra maior do celular) leva o nome
# para a linha de baixo, diminui a letra e só então perde o ícone: nenhum botão corta o texto. E a janela sem a linha dobrada no alto. Na página
# sozinha (o modo exemplo do ec_example), 320 px.
import asyncio

from playwright.async_api import async_playwright

from base_e2e import open_more, check, waits, summary, shot
from ec_example import open_

SEL = ".seg > button, .btn, .ghost.big, .pick, .chip"
CLIPPED = """(sel) => [...document.querySelectorAll(sel)].filter(b => b.offsetParent && b.textContent.trim()
  && window.semCorte.corta(b)).map(b => b.textContent.replace(/\\s+/g, ' ').trim())"""
LANE = """() => { const d = document.createElement('div'); d.className = 'seg'; d.id = 'sc-teste';
  d.style.cssText = 'display:flex;gap:6px;width:280px;margin:10px';
  d.innerHTML = ['Lançamentos', 'Recebimento', 'Categorias'].map(t => `<button type="button" style="flex:1 1 0;min-width:0;white-space:nowrap;overflow:hidden;font-size:20px;padding:0 6px;display:flex;align-items:center;gap:5px"><svg width="18" height="18"></svg>${t}</button>`).join('');
  document.querySelector('#v-lista').prepend(d); }"""
# Numa grade de escolhas, a última sozinha numa linha vai até a borda; a dos botões de ação, não. E a fileira de três nomes, de 120 a 420 px: com o
# ícone à vista, a letra nunca fica com menos de 12 px
GRID = """(cls) => { const d = document.createElement('div'); d.className = 'seg';
  d.style.cssText = 'display:grid;grid-template-columns:repeat(2,1fr);gap:8px;width:280px;margin:10px;padding:0;border:0';
  d.innerHTML = ['Uma', 'Duas', 'Três', 'Quatro', 'Cinco'].map(n => `<button type="button" class="${cls}">${n}</button>`).join('');
  document.body.prepend(d); window.semCorte.conferir(document);
  const l = [...d.children].map(b => Math.round(b.getBoundingClientRect().width)); d.remove(); return l; }"""
LETTERS = """() => { const ruins = [], d = document.createElement('div'); d.className = 'seg'; document.body.prepend(d);
  for (let w = 120; w <= 420; w += 10) {
    d.style.cssText = `display:flex;flex-wrap:nowrap;gap:6px;width:${w}px;margin:10px`;
    d.innerHTML = ['Lançamentos', 'Recebimento', 'Categorias'].map(t => `<button type="button" style="flex:1 1 0;min-width:0;white-space:nowrap;overflow:hidden;` +
      `font-size:14px;padding:0 6px;display:flex;align-items:center;gap:5px"><svg width="17" height="17" style="flex:none"></svg>${t}</button>`).join('');
    window.semCorte.conferir(document);
    for (const b of d.children) { const l = parseFloat(getComputedStyle(b).fontSize), ic = b.firstElementChild.getClientRects().length > 0;
      if (l < 11.15 || (ic && l < 11.99) || b.scrollWidth > b.clientWidth + 1) ruins.push([w, b.textContent, l, ic]); } }
  d.remove(); return ruins; }"""


async def main():
    async with async_playwright() as p:
        b, pg = await open_(p, width=320, height=740, dark_tone=False)
        check(await pg.evaluate("() => typeof window.semCorte === 'object'"), "o no-clipping.js está na página")
        await pg.evaluate("() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")  # a primeira conferida é no primeiro quadro
        check(await pg.evaluate(CLIPPED, SEL) == [], "no Agora, nenhum botão corta o texto")
        for where in ("casa", "lojas", "reposicao", "aparencia"):
            await open_more(pg, where)
            await pg.wait_for_timeout(200)
            check(await pg.evaluate(CLIPPED, SEL) == [], f"em {where}, nenhum botão corta o texto")
        await pg.click('.tabbar [data-view="lista"]')
        await pg.evaluate(LANE)
        await waits(pg, "() => [...document.querySelectorAll('#sc-teste > button')].every(b => b.classList.contains('choice-wrap'))")
        check(await pg.evaluate(CLIPPED, "#sc-teste > button") == [], "a fileira grande: nenhum botão corta")
        check(await pg.evaluate("() => [...document.querySelectorAll('#sc-teste > button')].every(b => { const l = parseFloat(b.style.fontSize || getComputedStyle(b).fontSize); return l >= 16 - 0.01 && l <= 20; })"),
              "a letra diminui primeiro, até 80%; sem os ícones, volta ao maior tamanho que cabe")
        await shot(pg, "semcorte-fileira")
        widths = await pg.evaluate(GRID, "escolha")
        check(widths[4] == 280 and len(set(widths[:4])) == 1, f"a última escolha sozinha vai até a borda ({widths})")
        widths = await pg.evaluate(GRID, "btn")
        check(widths[4] == widths[0], f"os botões de ação ficam do mesmo tamanho ({widths})")
        letters = await pg.evaluate(LETTERS)
        check(letters == [], f"com o ícone à vista, a letra nunca fica com menos de 12 px ({letters})")
        # a janela da família: o Abrir tudo no cabeçalho, logo antes do X, e nenhuma linha fina embaixo dele
        await open_more(pg, "reposicao")
        await pg.click("#tabAdd")  # A lista vazia sem a Nova reposição no fim; o + da barra é ela
        await waits(pg, "() => !document.getElementById('window').hidden")
        # o fold-all.js põe o botão depois que a janela aparece (o MutationObserver); no GitHub, mais lento
        await waits(pg, "() => !!document.querySelector('#window .window-header > .fold-all-button.dt-header')")
        top_edge = await pg.evaluate("() => { const b = document.querySelector('#window .window-header > .fold-all-button.dt-header'); return [b.nextElementSibling && b.nextElementSibling.id, document.querySelectorAll('#window .fold-all-line.dt-window').length]; }")
        check(top_edge == ["window-x", 0], f"o Abrir tudo no cabeçalho, antes do X, sem a linha fina ({top_edge})")
        check(pg.errors == [], f"sem erros na página ({pg.errors})")
        await b.close()
    summary()


if __name__ == "__main__":
    asyncio.run(main())
