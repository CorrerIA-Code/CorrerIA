"""CorrerIA: o no-clipping.js (igual em todos os apps) confere os botões quando a tela muda. Uma fileira que não cabe (a letra maior do celular) leva o
nome para a linha de baixo, diminui a letra e só então perde o ícone: nenhum botão corta o texto; com a largura de volta, os botões voltam ao de
sempre. Só ele tira o ícone; o CSS não esconde mais nenhum (o Tema e o Agrupar por do Uso da IA ficavam sem, no celular)."""
import unittest

from tests import test_screen_states as E

SEL = ".seg > button, .theme-list > button, .btn, .chip, .who-p"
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

# os botões de uma fileira: [o nome, o ícone aparece?, corta?, a altura]
BUTTONS = """(sel) => [...document.querySelectorAll(sel)].map(b => [b.textContent.trim(), !!b.querySelector('svg')?.getClientRects().length,
  window.semCorte.corta(b), Math.round(b.getBoundingClientRect().height * 10) / 10])"""


# com 2 anos de uso, as 2.500 ofertas do EconomIA paravam a tela por mais de um minuto: medir um botão que o navegador não montou
# (content-visibility: auto) obriga a montar o pedaço dele, com a lista inteira em volta
LONG_ONE = """() => { const d = document.createElement('div'); d.id = 'sc-longa'; d.style.cssText = 'position:absolute;top:0;left:0;width:300px;z-index:99';
  d.innerHTML = Array.from({length: 1500}, () => `<div style="content-visibility:auto;contain-intrinsic-size:auto none auto 84px;height:84px"><div class="seg" style="display:flex;gap:6px;width:300px">` +
    ['Lançamentos', 'Recebimento', 'Categorias'].map(t => `<button type="button" style="flex:1 1 0;min-width:0;white-space:nowrap;overflow:hidden;font-size:15px;padding:0 6px">${t}</button>`).join('') + '</div></div>').join('');
  document.body.append(d); void d.offsetHeight; const t = performance.now(); window.semCorte.conferir(document); return performance.now() - t; }"""
HELPED = "() => [...document.querySelectorAll('#sc-longa > div')].map(d => [...d.querySelectorAll('button')].every(b => b.classList.contains('choice-wrap')))"


class NoCut(E.Base):
    def width(self, px):
        self.pg.set_viewport_size({"width": px, "height": 800})
        self.pg.evaluate("() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(r, 120))))")

    def test_a_lista_comprida_nao_para_a_tela(self):
        self.open_(width=390, height=800)
        ms = self.pg.evaluate(LONG_ONE)
        self.assertLess(ms, 3000, "1.500 linhas conferidas")
        a = self.pg.evaluate(HELPED)
        self.assertTrue(all(a[:9]), "o que está à vista, conferido")
        self.assertFalse(any(a[200:]), "o que está longe espera")
        self.pg.evaluate("() => { const e = document.querySelectorAll('#sc-longa > div')[900]; e.scrollIntoView({block: 'center'}); }")
        self.pg.wait_for_function("() => [...document.querySelectorAll('#sc-longa > div')[900].querySelectorAll('button')].every(b => b.classList.contains('choice-wrap'))")

    def test_nenhum_botao_corta(self):
        self.open_(width=320, height=740)
        self.assertEqual(self.pg.evaluate("() => typeof window.semCorte"), "object")
        self.assertEqual(self.pg.evaluate(CLIPPED, SEL), [], "a Conversa: nenhum botão corta")
        self.pg.evaluate(LANE)
        self.pg.wait_for_function("() => [...document.querySelectorAll('#sc-teste > button')].every(b => b.classList.contains('choice-wrap'))")
        self.assertEqual(self.pg.evaluate(CLIPPED, "#sc-teste > button"), [], "a fileira estreita: nenhum botão corta")
        # O ícone sai só quando nem com a letra em 80% cabe; sem ele, a letra volta à maior que cabe (ficava em 80%, com lugar sobrando): com o ícone
        # de volta na mesma letra, um nome corta; e um pouco a mais também cortaria
        without, with_, more, letter, normal = self.pg.evaluate("""() => { const bs = [...document.querySelectorAll('#sc-teste > button')], corta = () => bs.some(b => b.scrollWidth > b.clientWidth + 1);
          if (!bs.some(b => b.classList.contains('choice-no-ic'))) return [false, true, true, 0, 0];
          const antes = bs.map(b => b.style.fontSize), um = parseFloat(antes[0]), sem = corta();
          bs.forEach(b => b.classList.remove('choice-no-ic')); const com = corta(); bs.forEach(b => b.classList.add('choice-no-ic'));
          bs.forEach(b => b.style.setProperty('font-size', um + 0.75 + 'px', 'important')); const mais = corta();
          bs.forEach(b => b.style.removeProperty('font-size')); const normal = parseFloat(getComputedStyle(bs[0]).fontSize);
          bs.forEach((b, i) => b.style.setProperty('font-size', antes[i], 'important')); return [sem, com, mais, um, normal]; }""")
        self.assertEqual((without, with_), (False, True), "sem o ícone cabe, com ele não")
        self.assertTrue(more or letter == normal, f"a maior letra que cabe ({letter} de {normal})")
        # mais largura: confere do começo, e os botões voltam com o ícone
        self.pg.evaluate("() => { document.getElementById('sc-teste').style.width = '600px'; window.semCorte.conferir(document); }")
        self.assertEqual(self.pg.evaluate("() => document.querySelectorAll('#sc-teste .choice-no-ic').length"), 0, "com lugar, o ícone volta")

    def test_1_160_1_a_ultima_escolha_sozinha_e_a_letra_de_12(self):
        self.open_(width=390)
        widths = self.pg.evaluate(GRID, "escolha")
        self.assertEqual((widths[4], len(set(widths[:4]))), (280, 1), widths)
        widths = self.pg.evaluate(GRID, "btn")
        self.assertEqual(widths[4], widths[0], f"os botões de ação ficam do mesmo tamanho: {widths}")
        self.assertEqual(self.pg.evaluate(LETTERS), [])

    def test_o_tema_e_o_agrupar_por_com_o_icone(self):
        """Em 320, 360 e 390 px, o Tema (com cada um marcado: o marcado é mais largo) e o Agrupar por do Uso da IA têm o ícone em todos os botões,
        nenhum corta, e todos têm 50 px."""
        def usage(e):
            e["ias"] = {"lista": [{"id": "ai_task.gemini", "nome": "Google Gemini"}], "escolhida": "ai_task.gemini", "pesquisa": ""}
            e["uso_ia"] = {"hoje": {"chamadas": 2, "tokens": 900}, "semana": {"chamadas": 2, "erros": 0, "tipos": {"conversa:claude": 2}}, "mes": {"chamadas": 2, "erros": 0}, "dias": [{"dia": "2026-12-15", "chamadas": 2}], "ultimas": []}
            e["custo_ia"] = {"hoje": 0.01, "semana": 0.01, "mes": 0.01, "precos_de": "2026-12", "tipos": [
                {"tipo": "conversa:claude", "usd": 0.01, "chamadas": 2, "entrada": 700, "saida": 200, "cache_lida": 0, "cache_gravada": 0, "buscas": 0}]}
        self.open_(width=320, before=lambda pg: self.replace("**/api/estado", usage, pg))
        self.tab("aparencia")
        for px in (320, 360, 390):
            self.width(px)
            for v in ("escuro", "claro", "auto"):
                self.pg.click(f'.theme-list [data-v="{v}"]')
                self.pg.wait_for_selector(f'.theme-list [data-v="{v}"].on')
                self.width(px)
                self.assertEqual(self.pg.evaluate(BUTTONS, ".theme-list > button"), [[n, True, False, 50] for n in ("Sistema", "Claro", "Escuro")], f"o Tema em {px} px, {v}")
        self.pg.click('.tab-row [data-v="apps"]')
        self.pg.wait_for_selector("#uso .usage-by")
        for px in (320, 360, 390):
            self.width(px)
            self.assertEqual(self.pg.evaluate(BUTTONS, ".usage-by > .chip"), [[n, True, False, 50] for n in ("Módulo e tipo", "Módulo", "IA", "Tipo")], f"o Agrupar por em {px} px")

    def test_o_nome_em_duas_linhas_nos_50_px(self):
        """Em 320 px, o nome que vai para a segunda linha não deixa o botão mais alto que os outros da grade: o Período do Relatório e o Adicionar e
        abrir outro."""
        self.publish_app()
        self.open_(width=320)
        self.pg.click('.header-bts [data-a="mais"]')
        self.pg.click('.more-list [data-a="tela-relatorio"]')
        self.pg.wait_for_selector("#rel-filtros")
        if self.pg.get_attribute("#rel-filtros", "aria-expanded") == "false":  # No celular, o Filtros do Relatório começa fechado
            self.pg.click("#rel-filtros")
        self.pg.wait_for_selector("#rel-periodo")
        self.pg.click('#rel-periodo [data-v="outro"]')
        self.pg.wait_for_selector("#rel-ate")
        self.width(320)
        for sel in ("#rel-periodo > .chip", ".report-dates > .chip"):
            bs = self.pg.evaluate(BUTTONS, sel)
            self.assertEqual([b[1:] for b in bs], [[True, False, 50]] * len(bs), bs)
        self.pg.go_back()
        self.pg.click('.more-list [data-a="tela-quadros"]')
        self.pg.click('[data-aqui="qd-nova"]')
        self.pg.wait_for_selector("#window .other-footer")
        for px in (320, 390):
            self.width(px)
            self.assertEqual(self.pg.evaluate(BUTTONS, "#window .other-footer > .btn"), [["Adicionar e abrir outro", True, False, 50], ["Adicionar", True, False, 50]], f"{px} px")


if __name__ == "__main__":
    unittest.main()
