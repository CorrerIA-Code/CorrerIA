"""OdisseIA: o no-clipping.js (igual em todos os apps) confere os botões quando a tela muda. Uma fileira que não cabe (a letra maior do celular) leva o
nome para a linha de baixo, diminui a letra e só então perde o ícone: nenhum botão corta o texto; com a largura de volta, os botões voltam ao de
sempre. E a janela sem a linha dobrada no alto. O servidor e o TMDB de mentira do tests/test_screen.py."""
import os
import unittest
from pathlib import Path

from tests import support, test_screen as T
from tests import test_screen_more as M
from tests.support import S

SEL = ".seg > button, .mode > button, .btn, .choice, .chip"
CLIPPED = """(sel) => [...document.querySelectorAll(sel)].filter(b => b.offsetParent && b.textContent.trim()
  && window.semCorte.corta(b)).map(b => b.textContent.replace(/\\s+/g, ' ').trim())"""
LANE = """() => { const d = document.createElement('div'); d.className = 'seg'; d.id = 'sc-teste';
  d.style.cssText = 'display:flex;gap:6px;width:300px;margin:10px';
  d.innerHTML = ['Lançamentos', 'Recebimento', 'Categorias'].map(t => `<button type="button" style="flex:1 1 0;min-width:0;white-space:nowrap;overflow:hidden;font-size:15px;padding:0 6px;display:flex;align-items:center;gap:5px"><svg width="18" height="18"></svg>${t}</button>`).join('');
  document.body.prepend(d); }"""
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


# Uma fileira com a borda e o ícone, com o que cada nome precisa medido na hora: o botão fica com o nome mais a sobra pedida de cada lado, e o
# respiro (18 px) não conta
TOUCHES = """([nomes, sobra, solto]) => { const d = document.createElement('div'); d.id = 'sc-teste'; d.className = 'seg';
  d.style.cssText = 'display:flex;gap:8px;margin:10px;width:max-content';
  d.innerHTML = nomes.map(t => `<button type="button" style="flex:none;display:flex;align-items:center;justify-content:center;gap:8px;min-height:50px;box-sizing:border-box;` +
    `white-space:nowrap;font:500 15px/1.2 sans-serif;padding:0 18px;${solto ? 'border:0;background:none' : 'border:1.5px solid #888;background:#fff'}"><svg style="flex:none" width="17" height="17"><rect width="17" height="17"/></svg><span>${t}</span></button>`).join('');
  document.body.prepend(d);
  for (const b of d.children) { const n = b.lastElementChild.getBoundingClientRect().width + 25; b.style.width = (n + 3 + 2 * sobra) + 'px'; b.dataset.cortava = semCorte.corta(b); b.dataset.encostava = semCorte.encosta(b); }
  semCorte.conferir(document); }"""
HAS_READ = """() => [...document.querySelectorAll('#sc-teste > button')].map(b => ({ cortava: b.dataset.cortava, encostava: b.dataset.encostava, corta: semCorte.corta(b),
  linhas: Math.round(b.lastElementChild.getBoundingClientRect().height / (parseFloat(getComputedStyle(b).fontSize) * 1.15)), letra: parseFloat(getComputedStyle(b).fontSize),
  icone: getComputedStyle(b.querySelector('svg')).display !== 'none', parte: b.classList.contains('choice-part'), alto: b.offsetHeight }))"""


# As fileiras de botões de escolha que não vão de borda a borda; os botões sem o ícone, cortados, encostados na borda ou (os de escolha) fora dos 50
# px; e quantas fileiras a tela tem, para o teste não passar sem olhar nada
LOOK_AT = """(sel) => { const fora = [], ruim = [], nome = e => e.textContent.replace(/\\s+/g, ' ').trim().slice(0, 40), some = b => [...b.querySelectorAll('svg')].some(s => getComputedStyle(s).display === 'none');
  const grades = [...document.querySelectorAll('.choices, .fg-ops, .mode, .theme-list')].filter(g => g.offsetWidth);
  for (const g of grades) {
    const c = g.getBoundingClientRect(), p = getComputedStyle(g.parentElement), linhas = {};
    const sobra = g.parentElement.getBoundingClientRect().width - ['paddingLeft', 'paddingRight', 'borderLeftWidth', 'borderRightWidth'].reduce((t, k) => t + parseFloat(p[k]), c.width);
    if (Math.abs(sobra) > 1.5) fora.push(nome(g) + ': sobram ' + Math.round(sobra) + ' px do lado');
    for (const b of g.children) { const r = b.getBoundingClientRect(); if (r.width) (linhas[Math.round(r.top)] = linhas[Math.round(r.top)] || []).push(r); }
    for (const l of Object.values(linhas)) if (Math.min(...l.map(r => r.left)) - c.left > 1.5 || c.right - Math.max(...l.map(r => r.right)) > 1.5) fora.push(nome(g) + ': uma linha com ' + l.length + ' não vai até a borda');
  }
  for (const b of document.querySelectorAll('button, a.btn')) {
    if (!b.offsetWidth || !b.textContent.trim() || b.closest('.tab-row-wrap.cfg')) continue;
    if (some(b)) ruim.push(nome(b) + ': sem o ícone');
    if (b.matches(sel) && semCorte.corta(b)) ruim.push(nome(b) + ': cortado');
    if (b.matches(sel) && semCorte.encosta(b)) ruim.push(nome(b) + ': encostado na borda');
    if (b.matches('.choice, .f-chip, .theme-list > button, .mode > button') && Math.abs(b.getBoundingClientRect().height - 50) > 0.6) ruim.push(nome(b) + ': ' + b.getBoundingClientRect().height + ' px de altura');
  }
  return { fora, ruim, grades: grades.length }; }"""


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class NoCut(unittest.TestCase):
    setUpClass = classmethod(T.TestScreen.setUpClass.__func__)
    tearDownClass = classmethod(T.TestScreen.tearDownClass.__func__)
    setUp = T.TestScreen.setUp
    open_ = M.More.open_

    def test_nenhum_botao_corta(self):
        pg = self.open_(width=320, theme_name="light")
        self.assertEqual(pg.evaluate("() => typeof window.semCorte"), "object")
        for v in ("agora", "buscar", "vistos"):
            pg.click(f"#nav [data-v={v}]")
            pg.wait_for_timeout(150)
            self.assertEqual(pg.evaluate(CLIPPED, SEL), [], f"{v}: nenhum botão corta")
        # Os Gráficos e o Relatório (o Mostrar itens ao lado do Baixar PDF, em 320 px)
        for v in ("graficos", "relatorio"):
            pg.click("#nav [data-v=mais]")
            pg.click(f"[data-a=ir-{v}]")
            pg.wait_for_selector("#g-resumo .lead")  # a lista vazia: o Resumo diz
            pg.wait_for_timeout(150)
            self.assertEqual(pg.evaluate(CLIPPED, SEL), [], f"{v}: nenhum botão corta")
        pg.evaluate(LANE)
        pg.wait_for_function("() => [...document.querySelectorAll('#sc-teste > button')].every(b => b.classList.contains('choice-wrap'))")
        self.assertEqual(pg.evaluate(CLIPPED, "#sc-teste > button"), [], "a fileira estreita: nenhum botão corta")
        # O ícone sai só quando nem com a letra em 80% cabe; sem ele, a letra volta à maior que cabe (ficava em 80%, com lugar sobrando): com o ícone
        # de volta na mesma letra, um nome corta; e 5% a mais também cortaria
        without, with_, more, letter, normal = pg.evaluate("""() => { const bs = [...document.querySelectorAll('#sc-teste > button')], corta = () => bs.some(b => b.scrollWidth > b.clientWidth + 1);
          if (!bs.some(b => b.classList.contains('choice-no-ic'))) return [false, true, true, 0, 0];
          const antes = bs.map(b => b.style.fontSize), um = parseFloat(antes[0]), sem = corta();
          bs.forEach(b => b.classList.remove('choice-no-ic')); const com = corta(); bs.forEach(b => b.classList.add('choice-no-ic'));
          bs.forEach(b => b.style.setProperty('font-size', um + 0.75 + 'px', 'important')); const mais = corta();
          bs.forEach(b => b.style.removeProperty('font-size')); const normal = parseFloat(getComputedStyle(bs[0]).fontSize);
          bs.forEach((b, i) => b.style.setProperty('font-size', antes[i], 'important')); return [sem, com, mais, um, normal]; }""")
        self.assertEqual((without, with_), (False, True), "sem o ícone cabe, com ele não")
        self.assertTrue(more or letter == normal, f"a maior letra que cabe ({letter} de {normal})")
        pg.evaluate("() => { document.getElementById('sc-teste').style.width = '600px'; window.semCorte.conferir(document); }")
        self.assertEqual(pg.evaluate("() => document.querySelectorAll('#sc-teste .choice-no-ic').length"), 0, "com lugar, o ícone volta")
        pg.evaluate("() => document.getElementById('sc-teste').remove()")
        # a janela: a linha do Abrir tudo logo embaixo do título fica sem o traço
        css = Path(os.path.join(support.ROOT, "app/www/styles.css")).read_text(encoding="utf-8")
        self.assertIn(".dialog-body > .fold-all-line.dt-window:first-child::before { background: transparent; }", css)

    def test_0_77_1_a_ultima_escolha_sozinha_e_a_letra_de_12(self):
        pg = self.open_(width=390)
        widths = pg.evaluate(GRID, "escolha")
        self.assertEqual((widths[4], len(set(widths[:4]))), (280, 1), widths)
        widths = pg.evaluate(GRID, "btn")
        self.assertEqual(widths[4], widths[0], f"os botões de ação ficam do mesmo tamanho: {widths}")
        self.assertEqual(pg.evaluate(LETTERS), [])

    def test_0_75_os_botoes_de_escolha_em_todas_as_telas(self):
        """Em cada tela, do celular estreito ao computador, cada linha de botões de escolha vai de borda a borda, com o ícone, 50 px e nenhum nome
        cortado."""
        S.store_igdb(support.IGDB_ID, support.IGDB_SECRET)
        S.change_settings({"tipos": {"livro": True}, "novidades": True, "nov_aviso": True, "precos": True, "pre_aviso": True})
        for body in ({"tipo": "filme", "tmdb": 101}, {"tipo": "serie", "tmdb": 202}, {"tipo": "livro", "ol": 901}):
            S.add(dict(body, situacao="quero"), "person.ana")
        game = S.add({"tipo": "jogo", "igdb": 705, "situacao": "quero"}, "person.ana")["titulo"]["id"]
        sel = SEL + ", .f-chip, .theme-list > button"
        for width in (320, 360, 390, 1000, 1280):
            pg, cel = self.open_(width, "light" if width == 360 else "dark"), width < 1000
            menu = "#nav" if cel else "#sidebar"

            def view(screen, grids, waits=None):
                with self.subTest(largura=width, tela=screen):
                    pg.wait_for_selector(waits or "#app .card")
                    pg.wait_for_timeout(200)  # o no-clipping.js confere logo depois do desenho
                    r = pg.evaluate(LOOK_AT, sel)
                    self.assertEqual(r["fora"], [])
                    self.assertEqual(r["ruim"], [])
                    self.assertGreaterEqual(r["grades"], grids, "as fileiras que a tela tem")

            def close():
                pg.keyboard.press("Escape")
                pg.wait_for_selector(".page-sheet", state="detached")

            def more(screen):  # no computador, os Gráficos e o Relatório estão na barra do lado
                if not cel and screen in ("graficos", "relatorio"):
                    return pg.click(f"#sidebar [data-v={screen}]")
                pg.click(f"{menu} [data-v=mais]")
                return pg.click(f"#app [data-a=ir-{screen}]")

            pg.click(f"{menu} [data-v=buscar]")
            view("Mídias", 5)
            pg.click(f"#app [data-a=abrir][data-id={game}]")
            view("a ficha do jogo", 2, ".page-sheet .top-heading")
            close()
            pg.click("[data-a=sel-comecar]")
            pg.click("#app .list-g :is(.heading, .poster-cover):not([disabled]) >> nth=0")
            pg.click("[data-a=sel-alterar]")
            view("Alterar vários", 2, ".page-sheet .choices")
            close()
            more("graficos")
            view("Gráficos", 2)
            pg.click("[data-a=filtro-set][data-k=g-periodo][data-v=outro]")
            view("Gráficos, o Outro", 2, ".fg-dates")
            more("relatorio")
            view("Relatório", 2)
            more("categorias")
            pg.click("#nav .add" if cel else ".add-top")
            view("a categoria nova", 1, "#cat-nome")
            close()
            for tab, grids in (("integracoes", 1), ("opcoes", 2), ("aparencia", 1)):
                more("config")
                pg.click(f"[data-a=aba][data-v={tab}]")
                view("Configurações, " + tab, grids)
            pg.click(f"{menu} [data-v=agora]")
            pg.click("#nav .add" if cel else ".add-top")
            view("Adicionar", 1, ".posters .poster-status")
            badges = pg.evaluate("[...document.querySelectorAll('.poster-status')].map(s => [s.textContent, s.scrollWidth <= s.clientWidth + 1 && s.scrollHeight <= s.clientHeight + 1, getComputedStyle(s.querySelector('svg')).display !== 'none'])")
            self.assertEqual([x for x in badges if not (x[1] and x[2])], [], "o selo da capa inteiro, com o ícone")
            self.assertIn("Quero jogar", [x[0] for x in badges])
            # as capas ficam fora do grupo dos botões, com o vão delas (16 px)
            self.assertEqual(pg.evaluate("() => { const g = document.querySelector('.lists-ready'), c = document.querySelector('.posters'); return [g.parentElement.children.length, Math.round(c.getBoundingClientRect().top - g.getBoundingClientRect().bottom)]; }"), [1, 16])
            pg.close()

    def lane(self, pg, names, leftover, loose=False):
        pg.evaluate("() => { const d = document.getElementById('sc-teste'); if (d) d.remove(); }")
        pg.evaluate(TOUCHES, [names, leftover, loose])
        return pg.evaluate(HAS_READ)

    def test_o_nome_que_encosta_na_borda(self):
        """O nome que cabe mas fica a menos de 6 px da borda vai para a linha de baixo, com a letra e o ícone de sempre; uma palavra sozinha perde no
        máximo 10% da letra, também com o ícone; com 6 px ou mais, nada muda; e o botão que é só o texto não conta."""
        pg = self.open_(width=390, theme_name="light")
        b = self.lane(pg, ["Ler código de barras"], 2)[0]
        self.assertEqual([b["cortava"], b["encostava"]], ["false", "true"], "cabia, mas encostado")
        self.assertEqual([b["corta"], b["linhas"], b["letra"], b["icone"], b["alto"]], [False, 2, 15, True, 50], "em duas linhas, igual aos outros")
        b = self.lane(pg, ["Recebimento"], 2)[0]
        self.assertEqual([b["encostava"], b["corta"], b["linhas"], b["icone"], b["parte"]], ["true", False, 1, True, False], "uma palavra: numa linha, com o ícone e inteira")
        self.assertGreaterEqual(b["letra"], 13.5, "no máximo 10% menor")
        self.assertLess(b["letra"], 15)
        b = self.lane(pg, ["Ler código de barras"], 7)[0]
        self.assertEqual([b["encostava"], b["linhas"], b["letra"]], ["false", 1, 15], "com folga, como estava")
        b = self.lane(pg, ["Ler código de barras"], 0, True)[0]
        self.assertEqual([b["encostava"], b["linhas"], b["letra"]], ["false", 1, 15], "sem borda nem fundo não há onde encostar")

    def test_as_reticencias_por_uma_fracao_de_pixel(self):
        """«Categoria» aparecia «Catego…» no Agrupar por, com 1000 px: o texto passava 0,4 px do espaço, e o scrollWidth arredonda."""
        d = S.read()
        d["titulos"] = [{"id": f"t0000c00{i}", "tipo": t, "nome": n, "situacao": "quero", "quem": []} for i, (t, n) in enumerate((("filme", "Rio Lua"), ("serie", "Casa no Morro"), ("jogo", "Ilha Azul")))]
        S.save_titles(d)
        pg = self.open_(width=390, theme_name="light")
        view = "() => { const s = document.querySelector('#sc-teste span'); return [s.scrollWidth <= s.clientWidth + 1, semCorte.corta(s.parentElement), getComputedStyle(s).textOverflow, parseFloat(getComputedStyle(s).fontSize)]; }"
        # põe e mede de uma vez: o no_cut.observar conserta a fileira nova sozinho logo depois
        before = pg.evaluate("""() => { const d = document.createElement('div'); d.id = 'sc-teste'; d.className = 'seg'; d.style.cssText = 'display:flex;margin:10px;width:max-content';
          d.innerHTML = '<button type="button" style="display:flex;align-items:center;justify-content:center;min-height:50px;font:500 14px/1.2 sans-serif;padding:0 6px;border:1.5px solid #888"><span style="overflow:hidden;white-space:nowrap;text-overflow:ellipsis">Categoria</span></button>';
          document.body.prepend(d); const s = d.querySelector('span'); s.style.width = (s.getBoundingClientRect().width - 0.4) + 'px'; return (""" + view + """)(); }""")
        self.assertEqual(before, [True, True, "ellipsis", 14], "a conta de antes não via; a de agora vê")
        pg.evaluate("() => semCorte.conferir(document)")
        self.assertEqual(pg.evaluate(view), [True, False, "clip", 14], "o nome inteiro, com a mesma letra")
        pg.evaluate("() => { document.getElementById('sc-teste').remove(); }")
        support.dimension(pg, 1000, 800)
        pg.click("#sidebar [data-v=buscar]")
        pg.wait_for_selector(".grouping-seg")
        pg.wait_for_timeout(200)
        self.assertEqual(pg.evaluate(CLIPPED, SEL), [], "com 1000 px, nenhum botão do Buscar corta")

    def test_numa_linha_so_sem_encostar(self):
        """Com 1000 px ou mais, a grade que quebrou vai para uma linha só quando cada nome fica com folga; colado na borda, continua como estava."""
        pg = self.open_(width=1280, theme_name="light")
        GRID = """(sobra) => { let d = document.getElementById('sc-teste'); if (d) d.remove(); d = document.createElement('div'); d.id = 'sc-teste'; d.className = 'choices';
          d.innerHTML = ['Mercado', 'Farmácia', 'Restaurante'].map(t => `<button type="button" class="choice" style="min-width:0;padding:0 14px"><span>${t}</span></button>`).join('');
          document.body.prepend(d); const n = Math.max(...[...d.querySelectorAll('span')].map(s => s.getBoundingClientRect().width));
          d.style.cssText = 'display:grid;gap:8px;grid-template-columns:repeat(2,minmax(0,1fr));width:' + (3 * (n + 3 + 2 * sobra) + 16) + 'px'; semCorte.conferir(document); return d.classList.contains('choice-line'); }"""
        self.assertTrue(pg.evaluate(GRID, 8), "com folga, uma linha só")
        self.assertFalse(pg.evaluate(GRID, 3), "colado na borda, fica como estava")


if __name__ == "__main__":
    unittest.main()
