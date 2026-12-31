"""Na tela: os Gráficos e o Relatório da jornada e o Guardar o que foi concluído desligado. O mesmo servidor, o TMDB e o IGDB de mentira (títulos
inventados) do tests/test_screen.py."""
import json
import os
import re
import unittest

from tests import support
from tests import test_screen as T
from tests.support import S, ask_for
from tests.test_report import pdf_text

# os cartões em que a folga do fim (embaixo das letras, das barras ou dos quadros) não é a do começo (em cima do título): {id: [em cima, embaixo]}
TIMEOFF = """q => { const cx = e => e.getBoundingClientRect(), fora = {};
  for (const c of document.querySelectorAll(`#app .card:is(${q})`)) { const k = cx(c), cima = cx(c.querySelector('.rot-ic')).top - k.top;
    const fim = Math.max(...[...c.querySelectorAll('.g-num, .report-track, .report-m, .report-r, .g-idle-t, .rank-row, .rank-one, p')].filter(e => e.getClientRects().length).map(e => cx(e).bottom)), baixo = k.bottom - fim;
    if (Math.abs(cima - baixo) > 1) fora[c.id] = [Math.round(cima), Math.round(baixo)]; }
  return fora; }"""


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class Charts(unittest.TestCase):
    setUpClass = classmethod(T.TestScreen.setUpClass.__func__)
    tearDownClass = classmethod(T.TestScreen.tearDownClass.__func__)
    setUp = T.TestScreen.setUp
    default_value = T.TestScreen.default_value

    def open_(self, width=390, theme_name="dark"):
        pg = T.TestScreen.open_(self, width, theme_name)
        self.addCleanup(lambda: self.assertEqual(self.errors, [], "nenhum erro na página"))
        return pg

    # O que dá para tocar num cartão, fora o título, que fecha
    LOOSE_ONES = """[...document.querySelectorAll('#app .card[id^=g-]')].flatMap(c => [...c.querySelectorAll('a, button, input, [data-a], [role=button]')]
        .filter(e => !e.closest('.rot')).map(e => c.id + ': ' + e.outerHTML.slice(0, 80)))"""

    def filter_sel(self, pg, k, v):
        """O Período e o Tipo são botões, nos Gráficos e no Relatório."""
        pg.click(f'[data-a="filtro-set"][data-k="{k}"][data-v="{v}"]')

    def home(self):
        S.add({"tipo": "filme", "tmdb": 101, "situacao": "quero"}, "person.ana")
        S.add({"tipo": "filme", "tmdb": 103, "situacao": "visto"}, "person.beto")
        S.add({"tipo": "serie", "tmdb": 202, "situacao": "quero"}, "person.ana")

    def test_o_nome_inteiro_nas_listas_dos_graficos(self):
        """A pessoa, a categoria e o título de nome comprido passam para a linha de baixo, a 390 e a 320 px, também com a letra um pouco mais larga."""
        self.home()
        pg = self.open_()
        pg.click("#nav [data-v=mais]")
        pg.click("[data-a=ir-graficos]")
        pg.wait_for_selector("#g-quem_filme .rank-name")
        name = "Maria Aparecida dos Santos Oliveira"
        for broad in (False, True):
            if broad:
                pg.add_style_tag(content="* { letter-spacing: .3px !important }")
            for w in (390, 320):
                pg.set_viewport_size({"width": w, "height": 800})
                outside = pg.evaluate("""nome => { const s = '.rank-name, .rank-one > b, .report-bar-top b, .g-idle-t b';
                  document.querySelectorAll('.rank-name, .rank-one > b').forEach(e => { e.textContent = nome; });
                  return [...document.querySelectorAll(s)].filter(e => e.getClientRects().length).flatMap(e => { const r = e.getBoundingClientRect(), c = e.closest('.card').getBoundingClientRect();
                    return e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > e.clientHeight + 2 || r.right > c.right - 8 ? [e.className + ': ' + e.textContent] : []; }); }""", name)
                self.assertEqual(outside, [], f"{w} px, letra larga: {broad}")
                self.assertFalse(pg.evaluate("document.documentElement.scrollWidth > innerWidth"), f"{w}: nada sai da tela")

    def test_graficos_no_celular(self):
        pg = self.open_()
        pg.click("#nav [data-v=mais]")
        pg.click("[data-a=ir-graficos]")
        pg.wait_for_selector("#g-resumo .lead >> text=Os números aparecem com o primeiro título na lista.")
        pg.close()
        self.home()
        pg = self.open_()
        pg.click("#nav [data-v=mais]")
        self.assertEqual(pg.evaluate("[...document.querySelectorAll('.line-card .line')].map(b => b.dataset.screen)"),
                         ["categorias", "graficos", "relatorio", "config", "sobre"], "no celular, os dois no Mais")
        pg.click("[data-a=ir-graficos]")
        pg.wait_for_selector(".g-nums")
        self.assertEqual(pg.evaluate("[...document.querySelectorAll('.g-num-n')].map(x => x.textContent)"), ["Na lista", "Quero", "Concluídos", "Em andamento"], "0.74.0: com todos os tipos, os nomes que servem a todos")
        self.assertEqual(pg.inner_text(".g-num.with-ring .progress-ring b"), "33%", "o Quantos de quantos: 1 de 3")
        # Os gêneros, onde a casa assiste e quem vê, um cartão de cada tipo, com o ícone do tipo
        self.assertEqual(pg.evaluate("[...document.querySelectorAll('#app .card h2')].map(x => x.textContent)"),
                         ["Resumo", "Entraram e concluídos", "Há quanto tempo esperam", "Episódios por mês", "Por tipo", "Gêneros dos filmes", "Gêneros das séries",
                          "Quem vê mais filmes", "Quem vê as séries"], "onde a casa assiste, só no Relatório; 0.78.0: os gêneros também aqui")
        self.assertEqual(pg.evaluate("[...document.querySelectorAll('#g-quem_filme .rank-row')].map(r => [r.querySelector('.rank-name').textContent, r.querySelector('.pav').textContent, r.classList.contains('front')])"),
                         [["Ana", "A", False], ["Beto", "B", False]], "o placar: empatados, ninguém na frente")
        self.assertEqual(pg.inner_text("#g-quem_serie .rank-one b"), "Ana", "uma pessoa só: sem o placar")
        self.assertEqual(pg.get_attribute(".report-bar.color, .report-bar", "class"), "report-bar")
        self.assertIn("Mais", pg.inner_text(".header-screen .go-back"), "o ‹ Mais no alto")
        self.assertEqual(pg.get_attribute("#nav .on", "data-v"), "mais", "na barra de baixo, o Mais aceso")
        self.default_value(pg, "Gráficos")
        # trocar o filtro não pisca: o de antes fica (sem o esqueleto) até o novo chegar
        pg.evaluate("""window.__pisca = false; new MutationObserver(() => { if (document.querySelector('#app .skeleton')) window.__pisca = true; })
            .observe(document.querySelector('#app'), { childList: true, subtree: true });""")
        self.filter_sel(pg, "g-tipo", "serie")
        pg.wait_for_function("() => document.querySelector('.g-num b').textContent === '1' && !document.querySelector('#app .reading')")
        self.assertFalse(pg.evaluate("window.__pisca"), "sem o esqueleto ao trocar o filtro")
        self.assertNotIn("Por tipo", pg.inner_text("#app"), "com um tipo, sem o Por tipo")
        self.assertEqual(pg.evaluate("[...document.querySelectorAll('#app .card h2')].filter(x => /Gêneros|Quem/.test(x.textContent)).map(x => x.textContent)"),
                         ["Gêneros das séries", "Quem vê as séries"], "com o tipo escolhido, só os cartões dele")
        self.filter_sel(pg, "g-periodo", "ano")
        pg.wait_for_function("() => !document.querySelector('#app .reading')")
        self.assertEqual(pg.evaluate("localStorage.getItem('odisseia-g-periodo')"), "ano", "o aparelho lembra o período")
        # o Voltar do celular volta para o Mais
        pg.go_back()
        pg.wait_for_selector(".line-card")

    def drag(self, pg, handle, until):
        """Segura a alça e solta na borda de cima da linha `ate`, pelo mouse (o ponteiro, como o dedo)."""
        # a janela parada (a linha do pé anda com a rolagem, não com o tempo: não conta)
        pg.wait_for_function("() => !document.querySelector('#window .page-sheet').getAnimations({ subtree: true }).filter(a => a.animationName !== 'footer-line').length")
        a, b = pg.locator(handle).bounding_box(), pg.locator(until).bounding_box()
        x, y = a["x"] + a["width"] / 2, a["y"] + a["height"] / 2
        pg.mouse.move(x, y)
        pg.mouse.down()
        pg.mouse.move(x, b["y"] + 2, steps=8)
        pg.mouse.up()

    def test_0_87_1_perto_da_borda_a_janela_rola(self):
        """A última linha vai ao alto num gesto só: com o dedo parado perto do título, a janela rola; e a linha que já está na borda não rola nada."""
        self.home()
        pg = self.open_()
        pg.set_viewport_size({"width": 390, "height": 560})
        pg.click("#nav [data-v=mais]")
        pg.click("[data-a=ir-graficos]")
        pg.click("#app .order-end")
        pg.wait_for_selector("#window .ord-list")
        pg.wait_for_function("() => !document.querySelector('#window .page-sheet').getAnimations({ subtree: true }).filter(a => a.animationName !== 'footer-line').length")
        ids = lambda: pg.evaluate("[...document.querySelectorAll('#window .ord-line')].map(l => l.dataset.cartao)")  # noqa: E731
        top = lambda: pg.evaluate("Math.round(document.querySelector('#window .dialog-body').scrollTop)")  # noqa: E731
        background = pg.evaluate("(() => { const c = document.querySelector('#window .dialog-body'); c.scrollTop = 9999; return Math.round(c.scrollTop); })()")
        self.assertGreater(background, 60, "a lista é maior que a janela")
        always, title = ids(), pg.locator("#window .dialog-header").bounding_box()
        g = pg.locator("#window .ord-line .grip").last.bounding_box()
        x, y = g["x"] + g["width"] / 2, g["y"] + g["height"] / 2
        pg.mouse.move(x, y)
        pg.mouse.down()
        pg.wait_for_timeout(200)
        self.assertEqual(top(), background, "pegar a de baixo não rola")
        pg.mouse.move(x, title["y"] + title["height"] + 4, steps=6)
        pg.wait_for_function("() => document.querySelector('#window .dialog-body').scrollTop === 0")
        # e até o fim de novo, sem a janela crescer
        pg.mouse.move(x, 540, steps=6)
        pg.wait_for_function("f => Math.round(document.querySelector('#window .dialog-body').scrollTop) >= f", arg=background)
        pg.wait_for_timeout(200)
        self.assertEqual(top(), background)
        pg.mouse.move(x, title["y"] + title["height"] + 4, steps=6)
        pg.wait_for_function("() => document.querySelector('#window .dialog-body').scrollTop === 0")
        pg.mouse.up()
        pg.wait_for_function("u => document.querySelector('#window .ord-line').dataset.cartao === u", arg=always[-1])
        self.assertEqual(ids(), [always[-1], *always[:-1]])

    def test_0_61_a_ordem_dos_cartoes(self):
        """No fim dos Gráficos, o botão Ordem dos cartões; a janela com a alça e a chave de cada cartão; o Voltar sempre no fim, apagado na ordem de
        sempre."""
        self.home()
        pg = self.open_()
        pg.click("#nav [data-v=mais]")
        pg.click("[data-a=ir-graficos]")
        pg.wait_for_selector(".g-nums")
        cards = lambda: pg.evaluate("[...document.querySelectorAll('#app .card[id^=g-]')].map(c => c.id)")  # noqa: E731
        always = ["g-resumo", "g-fila", "g-idade", "g-episodios", "g-tipos", "g-generos_filme", "g-generos_serie", "g-quem_filme", "g-quem_serie"]
        self.assertEqual(cards(), always)
        self.assertEqual(pg.evaluate("(() => { const b = document.querySelector('#app .order-end'); return b && !b.nextElementSibling && b.textContent.trim(); })()"),
                         "Ordem dos cartões", "o botão é o último da aba")
        pg.click("#app .order-end")
        pg.wait_for_selector("#window .ord-list")
        self.assertEqual(pg.inner_text("#window .dialog-tt"), "Ordem dos cartões")
        self.assertIn("A ordem dos Gráficos e quais cartões aparecem, para todos da casa.", pg.inner_text("#window"))
        ids = lambda: pg.evaluate("[...document.querySelectorAll('#window .ord-line')].map(l => l.dataset.cartao)")  # noqa: E731
        self.assertEqual(ids(), [c[2:] for c in always])
        self.assertEqual(pg.locator("#window .ord-line .grip[data-arrasta=gr]").count(), len(always), "uma alça por cartão")
        self.assertTrue(pg.is_disabled("#window .ord-back"), "na ordem de sempre, o Voltar à vista e apagado")
        # arrastar o Quem vê mais filmes para o alto: vale para a casa toda e a aba muda
        self.drag(pg, "#window .ord-line[data-cartao=quem_filme] .grip", "#window .ord-line[data-cartao=resumo]")
        pg.wait_for_function("() => document.querySelector('#window .ord-line').dataset.cartao === 'quem_filme'")
        self.assertEqual(S.read()["ajustes"]["graficos_ordem"][:2], ["quem_filme", "resumo"])
        pg.wait_for_function("() => document.querySelector('#app .card[id^=g-]').id === 'g-quem_filme'")
        self.assertTrue(pg.is_enabled("#window .ord-back"))
        # a chave esconde o cartão só nos Gráficos; ele fica na janela, apagado
        pg.click("#window .ord-line[data-cartao=idade] .sw")
        pg.wait_for_selector("#window .ord-line[data-cartao=idade].off")
        self.assertEqual(S.read()["ajustes"]["graficos_ocultos"], ["idade"])
        self.assertEqual(pg.get_attribute("#window .ord-line[data-cartao=idade] .sw", "aria-checked"), "false")
        self.assertEqual(pg.locator("#app #g-idade").count(), 0)
        pg.screenshot(path=os.path.join(os.environ.get("ODISSEIA_PRINTS", os.environ.get("TEMP", "/tmp")), "odisseia-ordem-cartoes.png"))
        # Voltar à ordem de sempre: só a ordem; o escondido segue escondido
        pg.click("#window .ord-back")
        pg.wait_for_function("() => document.querySelector('#window .ord-line').dataset.cartao === 'resumo'")
        self.assertEqual(S.read()["ajustes"]["graficos_ordem"], [])
        pg.wait_for_selector("#window .ord-back[disabled]")
        self.assertEqual(cards(), [c for c in always if c != "g-idade"])
        # fechar e mostrar de novo; o Relatório tem a ordem dele (test_a_ordem_do_relatorio)
        pg.click("#window .ord-line[data-cartao=idade] .sw")
        pg.wait_for_selector("#app #g-idade")
        pg.keyboard.press("Escape")
        pg.wait_for_selector("#window .page-sheet", state="detached")
        self.assertEqual(S.read()["ajustes"]["graficos_ocultos"], [])
        for wid in (390, 320):
            support.dimension(pg, wid, 800)
            self.assertFalse(pg.evaluate("document.documentElement.scrollWidth > innerWidth"), f"{wid} px: nada sai da tela")

    def test_a_ordem_do_relatorio(self):
        """O mesmo botão no fim do Relatório, com a ordem e os escondidos dele (os dos Gráficos são outros), que valem também no PDF; as listas do
        Mostrar itens entram na janela quando aparecem."""
        pg = self.open_(1280)
        pg.click("#sidebar [data-v=relatorio]")
        pg.wait_for_selector(".report-header")
        self.assertEqual(pg.locator("#app .order-end").count(), 0, "sem nenhum título, nada para ordenar")
        self.home()
        pg.reload()
        pg.click("#sidebar [data-v=relatorio]")
        pg.wait_for_selector("#g-fila")
        cards = lambda: pg.evaluate("[...document.querySelectorAll('#app .card:is([id^=g-], [id^=r-])')].map(c => c.id)")  # noqa: E731
        ids = lambda: pg.evaluate("[...document.querySelectorAll('#window .ord-line')].map(l => l.dataset.cartao)")  # noqa: E731
        always = cards()
        self.assertEqual(always[:3], ["g-resumo", "g-fila", "g-idade"])
        self.assertEqual(pg.evaluate("(() => { const b = document.querySelector('#app .order-end'); return b && !b.nextElementSibling && b.textContent.trim(); })()"),
                         "Ordem dos cartões", "o botão é o último da aba, depois da marca")
        pg.click("#app .order-end")
        pg.wait_for_selector("#window .ord-list")
        self.assertEqual(pg.inner_text("#window .ord-note"), "A ordem do Relatório e do PDF e quais cartões aparecem, para todos da casa.")
        self.assertEqual(ids(), [c[2:] for c in always], "sem o Mostrar itens, sem as listas")
        self.assertTrue(pg.is_disabled("#window .dialog-footer .ord-back"))
        self.drag(pg, "#window .ord-line[data-cartao=idade] .grip", "#window .ord-line[data-cartao=resumo]")
        pg.wait_for_function("() => document.querySelector('#app .card[id^=g-]').id === 'g-idade'")
        pg.click("#window .ord-line[data-cartao=fila] .sw")
        pg.wait_for_selector("#app #g-fila", state="detached")
        a = S.read()["ajustes"]
        self.assertEqual((a["relatorio_ordem"][:2], a["relatorio_ocultos"], a["graficos_ordem"], a["graficos_ocultos"]), (["idade", "resumo"], ["fila"], [], []))
        pg.keyboard.press("Escape")
        pg.wait_for_selector("#window .page-sheet", state="detached")
        # com o Mostrar itens, a lista de cada tipo é mais um cartão: os Filmes para o alto, e o PDF igual à tela
        pg.click("[data-a=rel-itens]")
        pg.wait_for_selector("#r-serie")
        pg.click("#app .order-end")
        pg.wait_for_selector("#window .ord-line[data-cartao=itens_filme]")
        self.assertEqual(pg.evaluate("[...document.querySelectorAll('#window .ord-line')].slice(-2).map(l => l.textContent.trim())"), ["Filmes", "Séries"])
        pg.locator("#window .ord-line[data-cartao=itens_filme] .grip").scroll_into_view_if_needed()
        self.drag(pg, "#window .ord-line[data-cartao=itens_filme] .grip", "#window .ord-line[data-cartao=generos_filme]")
        pg.wait_for_function("() => { const f = document.querySelector('#r-filme'), s = document.querySelector('#g-generos_filme'); return f.compareDocumentPosition(s) & Node.DOCUMENT_POSITION_FOLLOWING; }")
        pg.keyboard.press("Escape")
        pg.wait_for_selector("#window .page-sheet", state="detached")
        screen = cards()
        t = pdf_text(pg.request.get(self.base + "/" + pg.get_attribute(".rep-tools a.btn", "href")).body())
        names = {"g-idade": "H\xe1 quanto tempo esperam", "g-resumo": "(Na lista)", "r-filme": "(Farol Distante)", "g-generos_filme": "G\xeaneros dos filmes", "r-serie": "(Mar de Estrelas)"}
        self.assertEqual(sorted(names, key=lambda k: t.index(names[k])), [c for c in screen if c in names], "o PDF na ordem da tela")
        self.assertNotIn("Entraram e conclu\xeddos", t, "o escondido não sai no PDF")
        # guardado na casa: abre de novo igual; os Gráficos, na ordem de sempre e com todos
        pg.reload()
        pg.click("#sidebar [data-v=relatorio]")
        pg.wait_for_selector("#r-filme")
        self.assertEqual(cards(), screen)
        pg.click("#sidebar [data-v=graficos]")
        pg.wait_for_selector("#g-fila")
        self.assertEqual(cards()[:3], ["g-resumo", "g-fila", "g-idade"])
        # Com o Mostrar itens desligado, arrastar outro cartão não leva os Filmes para o fim: continuam depois do mesmo cartão
        before = S.read()["ajustes"]["relatorio_ordem"]
        i = before.index("itens_filme")
        pg.click("#sidebar [data-v=relatorio]")
        pg.wait_for_selector("#r-filme")
        pg.click("[data-a=rel-itens]")
        pg.wait_for_selector("#r-filme", state="detached")
        pg.click("#app .order-end")
        pg.wait_for_selector("#window .ord-list")
        self.drag(pg, "#window .ord-line[data-cartao=resumo] .grip", "#window .ord-line[data-cartao=idade]")
        pg.wait_for_function("() => document.querySelector('#app .card[id^=g-]').id === 'g-resumo'")
        after = S.read()["ajustes"]["relatorio_ordem"]
        self.assertEqual((after[:2], after[after.index("itens_filme") - 1], sorted(after)), (["resumo", "idade"], before[i - 1], sorted(before)))
        pg.keyboard.press("Escape")
        pg.wait_for_selector("#window .page-sheet", state="detached")
        # todos escondidos: a frase, o Baixar PDF apagado e o botão para mostrar de novo
        S.change_settings({"relatorio_ocultos": [c[2:] if c[0] == "g" else "itens_" + c[2:] for c in [*screen, "g-fila"]]})
        pg.reload()
        pg.click("#sidebar [data-v=relatorio]")
        pg.wait_for_selector("#app .gr-all-off")
        self.assertEqual((pg.inner_text("#app .gr-all-off"), cards()), ("Todos os cartões estão escondidos. Mostre algum em Ordem dos cartões.", []))
        self.assertTrue(pg.is_disabled(".rep-tools .rep-pdf"), "nada para baixar")
        pg.click("#app .order-end")
        pg.click("#window .ord-line[data-cartao=resumo] .sw")
        pg.wait_for_selector("#app #g-resumo")
        self.assertEqual(pg.locator(".rep-tools a.rep-pdf").count(), 1)
        # o Voltar, só a ordem
        pg.click("#window .ord-back")
        pg.wait_for_selector("#window .ord-back[disabled]")
        a = S.read()["ajustes"]
        self.assertEqual((a["relatorio_ordem"], "fila" in a["relatorio_ocultos"]), ([], True))
        S.change_settings({"relatorio_ocultos": []})
        pg.close()
        for wid in (390, 320):
            pg = self.open_(wid, "light")
            pg.click("#nav [data-v=mais]")
            pg.click("[data-a=ir-relatorio]")
            pg.wait_for_selector("#app .order-end")
            self.default_value(pg, f"Relatório com a Ordem dos cartões, {wid} px")
            # o botão termina antes da barra de baixo, com o mesmo espaço das outras telas
            pg.evaluate("() => scrollTo(0, document.documentElement.scrollHeight)")
            b = pg.evaluate("() => { const r = document.querySelector('#app .order-end').getBoundingClientRect(), n = document.querySelector('#nav').getBoundingClientRect(), m = document.querySelector('.report-brand').getBoundingClientRect(); return [r.top - m.bottom, n.top - r.bottom]; }")
            self.assertTrue(b[0] >= 18 and b[1] >= 0, b)
            pg.close()

    def test_os_graficos_tambem_no_relatorio(self):
        """Todo cartão dos Gráficos está no Relatório; o gráfico ainda sem dados diz quando aparece."""
        self.home()
        pg = self.open_(1280, "dark")
        pg.click("#sidebar [data-v=graficos]")
        pg.wait_for_selector("#g-episodios")
        self.assertEqual(pg.inner_text("#g-episodios .g-still"), "O gráfico aparece quando um episódio for marcado como visto.")
        self.assertEqual(pg.locator("#g-episodios .g-cols").count(), 0, "sem as colunas vazias")
        charts = pg.evaluate("[...document.querySelectorAll('#app .card[id^=g-]')].map(c => c.id)")
        # Um cartão fechado nos Gráficos
        pg.click("#g-episodios > .rot")
        self.assertIn("folded", pg.get_attribute("#g-episodios", "class"))
        # Fechado, 78 px por dentro mais a borda
        alt = pg.evaluate("document.querySelector('#g-episodios').getBoundingClientRect().height")
        self.assertTrue(78 <= alt <= 80.5, alt)
        pg.click("#sidebar [data-v=relatorio]")
        pg.wait_for_selector(".report-header")
        pg.wait_for_selector("#g-episodios")
        report = pg.evaluate("[...document.querySelectorAll('#app .card[id^=g-]')].map(c => c.id)")
        self.assertEqual([k for k in charts if k not in report], [], (charts, report))
        # No Relatório, os cartões ficam abertos, sem a seta, sem o Abrir tudo, e o toque no título não fecha
        without = pg.evaluate("({ seta: document.querySelectorAll('#app .fold-arrow, #app [data-fold], #app .rot[aria-expanded]').length, "
                          "fechados: document.querySelectorAll('#app .card.folded').length, tudo: document.querySelectorAll('#app .fold-all-button').length })")
        self.assertEqual(without, {"seta": 0, "fechados": 0, "tudo": 0}, "o Relatório não fecha")
        pg.click("#g-episodios > .rot")
        self.assertNotIn("folded", pg.get_attribute("#g-episodios", "class"), "o toque no título não fecha")
        self.assertIn("O gráfico aparece quando", pg.inner_text("#g-episodios"))
        # um episódio marcado: as colunas e a frase
        S.DATABASE.write("andamento", {"dias": {"2026-10-03": {"ep": {"t1": 3}}, "2026-11-02": {"ep": {"t1": 1}}}})
        pg.reload()
        pg.click("#sidebar [data-v=relatorio]")
        pg.wait_for_selector("#g-episodios .g-cols")
        self.assertIn("episódio", pg.inner_text("#g-episodios .g-phrase"))
        self.default_value(pg, "Relatório com o Episódios por mês")

    def dates(self, *when):
        """As datas dos títulos da casa: quando cada um entrou (e, no que foi concluído, quando foi)."""
        d = S.read()
        for t, x in zip(sorted(d["titulos"], key=lambda t: t["tmdb"]), when):
            t.update(criado=x + "T10:00:00", visto_em=x if t["situacao"] == "visto" else None)
        S.save_titles(d)

    def is_ready(self, pg, n):
        pg.wait_for_function("n => { const b = document.querySelector('.g-num b'); return b && b.textContent === String(n) && !document.querySelector('#app .reading'); }", arg=n)

    def test_0_75_o_outro_do_periodo(self):
        """O Período em botões, com o Outro no fim: ele abre o De e o Até com as datas do que está na tela, cada um com o mês logo embaixo; o Filtros
        fechado, o Relatório e o PDF dizem as datas, nunca «Outro»; o aparelho lembra."""
        self.home()
        self.dates("2026-11-20", "2026-10-15", "2026-09-10")
        pg = self.open_()
        pg.click("#nav [data-v=mais]")
        pg.click("[data-a=ir-graficos]")
        self.is_ready(pg, 3)
        names = ["Este mês", "Mês passado", "Últimos 3 meses", "Este ano", "Último ano", "Tudo", "Outro"]
        view = """() => { const g = document.querySelector('.fg-ops[aria-label="Período"]'), bs = [...g.children];
            return [bs.map(b => b.textContent), bs.filter(b => b.getAttribute('aria-pressed') === 'true').map(b => b.textContent), bs.every(b => b.querySelector('svg'))]; }"""
        self.assertEqual(pg.evaluate(view), [names, ["Tudo"], True])
        self.assertEqual(pg.locator(".fg-dates").count(), 0, "o De e o Até só com o Outro")
        self.filter_sel(pg, "g-periodo", "mes-passado")
        self.is_ready(pg, 1)
        self.assertEqual(pg.inner_text(".g-num small"), "mês passado")
        # o Outro abre com as datas do que está na tela, e o que ela mostra não muda
        self.filter_sel(pg, "g-periodo", "outro")
        self.assertEqual((pg.inner_text("#g-de").strip(), pg.inner_text("#g-ate").strip()), ("De 1 de out", "Até 31 de out"))
        self.is_ready(pg, 1)
        self.assertEqual(pg.inner_text(".g-num small"), "1 a 31 de out", "o número diz as datas, nunca «Outro»")
        self.filter_sel(pg, "g-periodo", "tudo")
        self.assertEqual(pg.locator(".fg-dates").count(), 0, "uma das prontas fecha o De e o Até")
        self.is_ready(pg, 3)
        self.filter_sel(pg, "g-periodo", "outro")
        self.assertEqual((pg.inner_text("#g-de").strip(), pg.inner_text("#g-ate").strip()), ("De 10 de set", "Até 24 de nov"), "no Tudo, do título mais antigo até hoje")
        # o De: o mês logo embaixo dele, com o dia marcado; no outro mês, a data escolhida fecha o mês
        pg.click("#g-de")
        self.assertEqual((pg.inner_text(".cal-heading"), pg.inner_text(".cal-d.on"), pg.get_attribute("#g-de", "aria-expanded")), ("Setembro de 2026", "10", "true"))
        self.assertTrue(pg.evaluate("() => { const b = document.querySelector('#g-de').getBoundingClientRect(), c = document.querySelector('.cal').getBoundingClientRect(), a = document.querySelector('#g-ate').getBoundingClientRect(); return c.top >= b.bottom && c.bottom <= a.top; }"))
        self.assertTrue(pg.evaluate("() => document.querySelector('.cal').getBoundingClientRect().bottom <= document.querySelector('#nav').getBoundingClientRect().top"), "o mês inteiro à vista, em cima da barra de baixo")
        self.assertEqual(pg.get_attribute('.cal-d[data-v="2026-09-10"]', "aria-label"), "quinta, 10 de setembro de 2026")
        pg.click("#cal-after")
        self.assertEqual((pg.inner_text(".cal-heading"), pg.evaluate("document.activeElement.id")), ("Outubro de 2026", "cal-after"), "o foco fica na seta")
        pg.click('.cal-d[data-v="2026-10-01"]')
        self.is_ready(pg, 2)
        self.assertEqual((pg.inner_text("#g-de").strip(), pg.locator(".cal").count(), pg.evaluate("document.activeElement.id")), ("De 1 de out", 0, "g-de"))
        # o Até: nada depois de hoje nem antes do De
        pg.click("#g-ate")
        self.assertEqual((pg.inner_text(".cal-heading"), pg.inner_text(".cal-d.on.hoje"), pg.is_disabled("#cal-after")), ("Novembro de 2026", "24", True))
        self.assertEqual(pg.evaluate("[...document.querySelectorAll('.cal-d:disabled')].map(b => b.textContent)"), ["25", "26", "27", "28", "29", "30"])
        pg.click("#cal-before")
        self.assertTrue(pg.is_disabled("#cal-before"), "o De é de outubro")
        self.assertEqual(pg.evaluate("document.activeElement.id"), "cal-heading", "a seta apagou: o foco vai para o nome do mês")
        pg.click('.cal-d[data-v="2026-10-31"]')
        self.is_ready(pg, 1)
        # o De depois do Até: o Até acompanha; pelos meses do ano, com os que não valem apagados
        pg.click("#g-de")
        pg.click(".cal-heading")
        self.assertEqual((pg.inner_text(".cal-heading"), pg.inner_text(".cal-m.on"), pg.evaluate("[...document.querySelectorAll('.cal-m:disabled')].map(b => b.textContent)")), ("2026", "out", ["dez"]))
        self.assertTrue(pg.is_disabled("#cal-after"), "nada de um ano que não chegou")
        pg.click('.cal-m[data-v="2026-11"]')
        pg.click('.cal-d[data-v="2026-11-05"]')
        pg.wait_for_selector("#g-resumo .empty-text >> text=Nenhum título nesse período.")
        self.assertEqual((pg.inner_text("#g-de").strip(), pg.inner_text("#g-ate").strip()), ("De 5 de nov", "Até 5 de nov"))
        pg.click("#g-ate")
        pg.click('.cal-d[data-v="2026-11-22"]')
        self.is_ready(pg, 1)
        # tocar de novo no botão fecha o mês sem mudar nada
        pg.click("#g-ate")
        pg.click("#g-ate")
        self.assertEqual((pg.locator(".cal").count(), pg.inner_text("#g-ate").strip()), (0, "Até 22 de nov"))
        # fechado, o Filtros diz as datas e o tipo; o aparelho lembra
        self.filter_sel(pg, "g-tipo", "filme")
        pg.click(".g-filters .filters-h")
        self.assertEqual(pg.inner_text(".g-filters .filters-h").strip(), "Filtros · 5 a 22 de nov, Filmes")
        self.assertEqual(pg.evaluate("[localStorage.getItem('odisseia-g-periodo'), JSON.parse(localStorage.getItem('odisseia-g-datas'))]"), ["outro", {"de": "2026-11-05", "ate": "2026-11-22"}])
        pg.reload()
        pg.click("#nav [data-v=mais]")
        pg.click("[data-a=ir-relatorio]")
        pg.wait_for_selector(".report-header")
        self.assertIn("1 título · 5 a 22 de nov", pg.inner_text(".report-meta"))
        self.assertEqual(pg.evaluate(view), [names, ["Outro"], True], "o mesmo Período no Relatório")
        self.default_value(pg, "Relatório com o Outro")
        pg.click(".g-filters .filters-h")  # O Filtros dos Gráficos, fechado lá, vale aqui
        pg.click("#g-de")
        self.default_value(pg, "Relatório com o mês aberto")
        href = pg.get_attribute(".rep-tools a.btn", "href")
        self.assertIn("periodo=outro&de=2026-11-05&ate=2026-11-22", href)
        r = pg.request.get(self.base + "/" + href)
        self.assertEqual((r.status, "5 a 22 de nov" in pdf_text(r.body())), (200, True), "o PDF com as mesmas datas")
        pg.click(".g-filters .filters-h")
        # de um ano para o outro, a tela e o servidor escrevem igual; uma data torta no aparelho volta para o Tudo
        for dates, name in (({"de": "2025-12-23", "ate": "2026-01-05"}, "23 dez 2025 a 5 jan"), ({"de": "2025-03-01", "ate": "2025-03-09"}, "1 a 9 de mar de 2025"), ({"de": "ontem"}, "Tudo")):
            pg.evaluate("d => localStorage.setItem('odisseia-g-datas', JSON.stringify(d))", dates)
            pg.reload()
            pg.click("#nav [data-v=mais]")
            pg.click("[data-a=ir-graficos]")
            pg.wait_for_selector("#g-resumo")
            self.assertEqual(pg.inner_text(".g-filters .filters-h").strip(), "Filtros · " + name)
            if name != "Tudo":
                self.assertIn(name, ask_for(self.base, "GET", f"/api/graficos?periodo=outro&de={dates['de']}&ate={dates['ate']}")[1]["contagem"])

    def test_0_75_o_periodo_no_computador(self):
        """No computador, quatro e três por linha, o De e o Até lado a lado, tudo até a borda; pelo teclado, o foco fica no botão escolhido quando os
        números chegam; e nem os Gráficos nem o Relatório filtram por pessoa."""
        self.home()
        pg = self.open_(1280, "light")
        for screen in ("graficos", "relatorio"):
            pg.click(f"#sidebar [data-v={screen}]")
            self.is_ready(pg, 3)
            pg.focus("#fs-g-periodo-mes")
            pg.keyboard.press("Enter")
            self.is_ready(pg, 3)
            self.assertEqual(pg.evaluate("document.activeElement.id"), "fs-g-periodo-mes", screen)
            self.filter_sel(pg, "g-periodo", "outro")
            rows = pg.evaluate("""() => [...document.querySelectorAll('.fg-ops, .fg-dates')].map(g => { const c = g.getBoundingClientRect(), l = {};
                [...g.children].forEach(b => { const r = b.getBoundingClientRect(); (l[Math.round(r.top)] = l[Math.round(r.top)] || []).push(r); });
                return Object.values(l).map(q => [q.length, Math.round(q[0].left - c.left), Math.round(c.right - q[q.length - 1].right)]); })""")
            self.assertEqual(rows, [[[4, 0, 0], [3, 0, 0]], [[2, 0, 0]], [[4, 0, 0]]], screen)
            self.assertEqual(pg.evaluate("[...new Set([...document.querySelectorAll('[data-a=filtro-set]')].map(b => b.dataset.k))]"), ["g-periodo", "g-tipo"], "sem o filtro por pessoa")
            self.assertEqual(pg.locator("text=De quem").count(), 0)
        self.assertNotIn("quem", pg.get_attribute(".rep-tools a.btn", "href"))

    def test_relatorio_no_computador(self):
        self.home()
        pg = self.open_(1280, "light")
        side = pg.evaluate("[...document.querySelectorAll('#sidebar .side-nav')[0].querySelectorAll('.side-link')].map(b => b.dataset.v)")
        self.assertEqual(side, ["agora", "buscar", "vistos", "graficos", "relatorio", "mais"], "no computador, os dois na barra lateral")
        pg.click("#sidebar [data-v=mais]")
        self.assertEqual(pg.evaluate("[...document.querySelectorAll('.line-card .line')].map(b => b.dataset.screen)"), ["categorias", "config", "sobre"], "o Mais não repete")
        pg.click("#sidebar [data-v=relatorio]")
        pg.wait_for_selector(".report-header")
        self.assertEqual(pg.get_attribute("#sidebar [data-v=relatorio]", "aria-current"), "page")
        self.assertEqual(pg.inner_text(".report-header .report-heading").strip(), "Relatório")
        self.assertEqual(pg.inner_text("#app h1").strip(), "Relatório")
        self.assertEqual(pg.inner_text("#sidebar [data-v=relatorio]").strip(), "Relatório")
        self.assertTrue(pg.get_attribute(".rep-tools a.btn", "download").startswith("relatorio-da-jornada-"), "o nome do arquivo")
        self.assertIn("3 títulos", pg.inner_text(".report-header .report-meta"))
        self.assertIn("Code", pg.inner_text(".report-brand"))
        self.assertEqual(pg.locator(".report-list").count(), 0, "o Mostrar itens começa desligado")
        self.assertEqual(pg.get_attribute("[data-a=rel-itens]", "aria-checked"), "false")
        href = pg.get_attribute(".rep-tools a.btn", "href")
        self.assertNotIn("itens=1", href)
        self.assertIn("cor=%23", href, "o PDF na cor do app")
        # os gráficos em duas colunas, em mosaico
        pg.wait_for_selector(".g-mosaic.mosaic-on")
        self.assertEqual(pg.evaluate("new Set([...document.querySelectorAll('.g-mosaic > .card')].map(c => Math.round(c.getBoundingClientRect().left))).size"), 2)
        self.default_value(pg, "Relatório")
        pg.click("[data-a=rel-itens]")
        pg.wait_for_selector(".report-list li")
        self.assertEqual(pg.evaluate("localStorage.getItem('odisseia-rel-itens')"), "1", "o aparelho lembra o Mostrar itens")
        self.assertIn("itens=1", pg.get_attribute(".rep-tools a.btn", "href"))
        self.assertIn("Farol Distante", pg.inner_text("#r-filme"))
        # A folga embaixo da última coisa de um cartão igual à de cima do título (a última linha de uma lista somava a dela)
        self.assertEqual(pg.evaluate(TIMEOFF, "[id^=r-]"), {}, "as listas, no computador")
        support.dimension(pg, 390, 800)
        pg.wait_for_function("() => !document.querySelector('.g-mosaic.mosaic-on')")
        self.assertEqual(pg.evaluate(TIMEOFF, "[id^=g-], [id^=r-]"), {}, "todos os cartões do Relatório, no celular")
        support.dimension(pg, 1280, 800)
        r = pg.request.get(self.base + "/" + pg.get_attribute(".rep-tools a.btn", "href"))
        self.assertEqual((r.status, r.headers["content-type"], r.body()[:5]), (200, "application/pdf", b"%PDF-"))
        self.assertIn("attachment", r.headers["content-disposition"])
        self.assertIn("relatorio-da-jornada-", r.headers["content-disposition"])
        # o Agora em duas colunas também
        pg.click("#sidebar [data-v=agora]")
        pg.wait_for_selector(".g-mosaic.mosaic-on")

    def measurements(self, pg):
        return pg.evaluate("""(() => { const r = s => document.querySelector(s).getBoundingClientRect();
          const ns = [...document.querySelectorAll('.g-num')].map(n => Math.round(n.getBoundingClientRect().height));
          const cards = [...document.querySelectorAll('#app > .g-mosaic > .card, #app > .card, #app > section.card')];
          return { ns, filtros: r('.g-filters .upper-card').height, sbar: r('.g-filters').bottom, resumo: r('#g-resumo').top,
                   resumoFim: r('#g-resumo').bottom, prox: document.querySelector('#g-resumo').nextElementSibling.getBoundingClientRect().top, linha: r('#app > .fold-all-line').bottom }; })()""")

    def test_tamanhos_e_espacos(self):
        """Os quatro números do mesmo tamanho (o do mais alto, o do anel); o Filtros fechado com 50 px (a linha de 40 px, como o .upper-list do
        ResolvIA e do CronologIA), aberto com o mesmo vão em cima e embaixo; 18 px entre os blocos. No Relatório, o cartão das opções sem título e
        sem fechar."""
        self.home()
        for width, theme_name in ((390, "dark"), (1280, "light")):
            pg = self.open_(width, theme_name)
            if width < 1000:
                pg.click("#nav [data-v=mais]")
                pg.click("[data-a=ir-graficos]")
            else:
                pg.click("#sidebar [data-v=graficos]")
            pg.wait_for_selector(".g-nums")
            m = self.measurements(pg)
            self.assertEqual(len(set(m["ns"])), 1, f"{width}: os números do mesmo tamanho ({m['ns']})")
            self.assertEqual(pg.evaluate("[...document.querySelectorAll('.g-num > small')].length"), 4, "a linha cinza, ou o mesmo espaço vazio")
            self.assertEqual(round(m["resumo"] - m["sbar"]), 18, f"{width}: do Filtros ao Resumo")
            self.assertEqual(round(m["prox"] - m["resumoFim"]), 18, f"{width}: do Resumo ao cartão seguinte")
            # o Filtros aberto: o mesmo vão em cima (até o ícone) e embaixo (das caixas até a borda)
            gaps = pg.evaluate("""(() => { const c = document.querySelector('.g-filters .upper-card').getBoundingClientRect();
              const ic = document.querySelector('.g-filters .filters-h > svg').getBoundingClientRect();
              const sf = document.querySelector('.g-filters .sfiltros-chips').getBoundingClientRect();
              return [ic.top - c.top, c.bottom - sf.bottom]; })()""")
            self.assertLess(abs(gaps[0] - gaps[1]), 2.5, f"{width}: aberto, o vão de cima igual ao de baixo ({gaps})")
            pg.click(".g-filters .filters-h")
            pg.wait_for_selector(".g-filters .sfiltros-chips[hidden]", state="attached")
            m = self.measurements(pg)
            self.assertTrue(50 <= m["filtros"] <= 68, f"{width}: o Filtros fechado com {m['filtros']} px")
            self.assertEqual(round(m["resumo"] - m["sbar"]), 18, f"{width}: fechado, do Filtros ao Resumo")
            # o Relatório: o Filtros dos Gráficos (aqui, fechado, como ficou lá), com o Período, o Tipo e o Mostrar itens; embaixo do cartão, sempre
            # à vista, o Baixar PDF: a largura toda no celular, 280 px à direita no computador
            if width < 1000:
                pg.go_back()
                pg.click("[data-a=ir-relatorio]")
            else:
                pg.click("#sidebar [data-v=relatorio]")
            pg.wait_for_selector(".rep-tools")
            speakers = lambda s: pg.evaluate("s => [...document.querySelectorAll(s)].map(c => { const r = c.getBoundingClientRect(); return [c.className.split(' ').pop(), Math.round(r.top), Math.round(r.width), Math.round(r.right), Math.round(r.bottom)]; })", s)  # noqa: E731
            self.assertEqual((pg.get_attribute(".rep-tools .filters-h", "aria-expanded"), pg.is_visible("[data-a=rel-itens]"), pg.is_visible(".rep-pdf")), ("false", False, True))
            self.default_value(pg, f"Relatório em {width}, com o Filtros fechado")
            for is_open in (False, True):
                if is_open:
                    pg.click(".rep-tools .filters-h")
                    pg.wait_for_selector("[data-a=rel-itens]")
                card, pdf = speakers(".rep-tools > *")
                self.assertEqual((card[0], pdf[0], pdf[1] - card[4], pdf[3]), ("g-filters", "rep-pdf", 18, card[3]), width)
                self.assertEqual(pdf[2], card[2] if width < 1000 else 280, width)
            inside = speakers(".rep-tools .sfiltros-chips > *")
            self.assertEqual(([c[0] for c in inside], len({c[1] for c in inside})), (["fg", "fg", "report-sw"], 3), "um por linha")
            self.assertEqual(inside[0][2], inside[1][2])
            self.assertEqual(inside[2][2], inside[0][2] if width < 1000 else 280)
            if width >= 1000:
                # o Mostrar mais (das listas do TMDB) como os botões de ação: à direita, com 280 px
                mp = pg.evaluate("""(() => { document.querySelector('#app').insertAdjacentHTML('beforeend', '<div class="actions more-footer" id="mp"><button class="btn out">Mostrar mais</button></div>');
                  const d = document.querySelector('#mp').getBoundingClientRect(), b = document.querySelector('#mp .btn').getBoundingClientRect();
                  document.querySelector('#mp').remove(); return [Math.round(b.width), Math.round(d.right - b.right)]; })()""")
                self.assertEqual(mp, [280, 0])
            no_cut = pg.evaluate("[...document.querySelectorAll('.rep-tools button')].every(s => s.scrollWidth <= s.clientWidth + 1)")
            self.assertTrue(no_cut, "os botões sem o texto cortado")
            self.assertEqual(len(set(self.report_measurements(pg))), 1, f"{width}: no Relatório, os números do mesmo tamanho")
            self.default_value(pg, f"Relatório em {width}")
            pg.close()

    def report_measurements(self, pg):
        pg.wait_for_selector(".g-nums")
        return pg.evaluate("[...document.querySelectorAll('.g-num')].map(n => Math.round(n.getBoundingClientRect().height))")

    def test_ver_como_onde_joga_e_as_pessoas(self):
        """O Capas e o Lista numa linha do cartão do alto, embaixo do Agrupar por; onde a casa joga, na janela do jogo (tocar de novo tira); a
        bolinha de cada pessoa na cor dela."""
        d = S.read()
        d["ajustes"]["tipos"] = {"filme": True, "serie": True, "jogo": True, "livro": True}
        d["titulos"] = [{"id": "t0000c001", "tipo": "jogo", "igdb": 9101, "nome": "Torre Azul", "situacao": "quero", "quem": ["person.ana", "person.beto"],
                         "generos": ["Adventure"], "plataformas": ["PC (Microsoft Windows)", "Nintendo Switch"]}]
        S.save_titles(d)
        pg = self.open_()
        pg.click("#nav [data-v=buscar]")
        self.assertEqual(pg.evaluate("[...document.querySelector('.sbar > .upper-card').children].map(c => c.className)").count("grouping view-as"), 1)
        self.assertEqual(pg.locator("#resultado .ssum .mode").count(), 0, "fora da linha do Selecionar")
        pg.click(".view-as [data-a=modo][data-v=lista]")
        pg.wait_for_selector("#resultado .headings.short-ones")
        pg.click("#view-as-l")
        self.assertEqual(" ".join(pg.inner_text("#view-as-l").split()), "Ver como · Lista", "fechado, o escolhido ao lado")
        self.assertTrue(pg.is_hidden(".view-as .grouping-seg"))
        pg.click("#view-as-l")
        self.assertEqual(pg.evaluate("[...document.querySelectorAll('#resultado .av')].map(a => a.getAttribute('style'))"),
                         ["--c:#62B5FF;--ci:#0B67A8", "--c:#FF77A9;--ci:#BE185D"], "Ana azul e Beto rosa, como no placar")
        self.default_value(pg, "Buscar com o Ver como")
        pg.click("#resultado .heading:has-text('Torre Azul')")
        pg.wait_for_selector(".page-sheet [data-a=plataforma]")
        self.assertEqual(pg.locator(".page-sheet [data-a=plataforma]").all_inner_texts(), ["PC", "Switch"])
        pg.click(".page-sheet [data-a=plataforma][data-v=Switch]")
        pg.wait_for_selector(".page-sheet [data-a=plataforma][data-v=Switch].on")
        self.assertEqual(S.read()["titulos"][0]["plataforma"], "Switch")
        pg.click(".page-sheet [data-a=plataforma][data-v=Switch]")
        pg.wait_for_selector(".page-sheet [data-a=plataforma].on", state="detached")
        self.assertEqual(S.read()["titulos"][0]["plataforma"], "")

    def test_placar_onde_assiste_e_a_aba_desligada(self):
        """O placar com quem está na frente (Ana com 2 filmes, Beto com 1 filme, no singular); num filme com dois serviços, onde a casa assiste; o
        jogo com uma plataforma só, sem escolher; a categoria do Concluídos com a aba guardada de um tipo desligado (vale a primeira aba ligada)."""
        A, B = "person.ana", "person.beto"
        d = S.read()
        d["ajustes"]["tipos"] = {"filme": True, "serie": False, "jogo": True, "livro": False}
        d["categorias"]["filme"] = [{"id": "c0000d1", "nome": "Favoritos", "cor": "azul"}]
        nowheretxt = {"assinatura": [], "gratis": [], "alugar": [], "comprar": [], "link": ""}
        d["titulos"] = [
            {"id": "t0000d001", "tipo": "filme", "tmdb": 9201, "nome": "Rio Lua", "situacao": "visto", "visto_em": "2026-12-01T10:00:00", "quem": [A, B],
             "categoria": "c0000d1", "onde": dict(nowheretxt, assinatura=["Netflix", "Max"])},
            {"id": "t0000d002", "tipo": "filme", "tmdb": 9202, "nome": "Cidade Sol", "situacao": "visto", "visto_em": "2026-12-02T10:00:00", "quem": [A], "onde": nowheretxt},
            {"id": "t0000d003", "tipo": "jogo", "igdb": 9203, "nome": "Jogo Coral", "situacao": "quero", "quem": [A], "plataformas": ["Nintendo Switch"]},
        ]
        S.save_titles(d)
        pg = self.open_()
        pg.evaluate("localStorage.setItem('odisseia-vistos', 'livro')")
        pg.click("#nav [data-v=mais]")
        pg.click("[data-a=ir-graficos]")
        pg.wait_for_selector("#g-quem_filme .ranking")
        rows = pg.evaluate("[...document.querySelectorAll('#g-quem_filme .rank-row')].map(r => [r.querySelector('.rank-name').textContent, r.classList.contains('front'), r.querySelector('.rank-pts').textContent])")
        self.assertEqual(rows, [["Ana", True, "2filmes"], ["Beto", False, "1filme"]])
        self.assertIn("Na frente", pg.inner_text("#g-quem_filme .rank-row.front"))
        self.assertEqual(pg.locator("#g-plataformas_filme").count(), 0, "nenhum filme com o serviço marcado: sem o cartão")
        self.default_value(pg, "Gráficos com o placar")
        # onde a casa assiste: dois serviços, um toque
        pg.click("#nav [data-v=buscar]")
        pg.click("#resultado .heading:has-text('Rio Lua')")
        pg.wait_for_selector(".page-sheet .where-tip >> text=Onde a casa assiste")
        self.assertEqual(pg.locator(".page-sheet [data-a=plataforma]").all_inner_texts(), ["Netflix", "HBO Max"], "o Max é a HBO Max")
        pg.click(".page-sheet [data-a=plataforma][data-v=\"HBO Max\"]")
        pg.wait_for_selector(".page-sheet [data-a=plataforma][data-v=\"HBO Max\"].on")
        self.assertEqual(S.read()["titulos"][0]["plataforma"], "HBO Max")
        pg.keyboard.press("Escape")
        pg.wait_for_selector(".page-sheet", state="detached")
        # o jogo com uma plataforma só: nada para escolher, ela vale
        pg.click("#resultado .heading:has-text('Jogo Coral')")
        pg.wait_for_selector(".page-sheet dl.where-to")
        self.assertEqual((pg.locator(".page-sheet [data-a=plataforma]").count(), pg.inner_text(".page-sheet dl.where-to dd")), (0, "Switch"))
        pg.keyboard.press("Escape")
        pg.wait_for_selector(".page-sheet", state="detached")
        # o Concluídos com a aba guardada dos livros (desligados): vale a dos filmes, e a categoria fica nela
        pg.click("#nav [data-v=vistos]")
        pg.wait_for_selector('[data-k="vcat"]')
        pg.click('[data-a="filtro-set"][data-k="vcat"][data-v="c0000d1"]')
        pg.wait_for_function("() => document.querySelectorAll('#vistos .line-heading').length === 1")
        self.assertEqual(json.loads(pg.evaluate("localStorage.getItem('odisseia-vistos-cat')"))["filme"], "c0000d1")

    def test_the_month_turns_with_the_screen_open(self):
        """Os Gráficos abertos na virada do mês: o «Este mês» passa a ser o novo, sem recarregar."""
        self.home()
        pg = self.open_()
        pg.click("#nav [data-v=mais]")
        pg.click("[data-a=ir-graficos]")
        pg.wait_for_selector("#g-resumo")
        asked = []

        def with_new_day(route):
            r = route.fetch()
            route.fulfill(response=r, json=dict(r.json(), hoje="2099-02-01"))

        def count(route):
            asked.append(route.request.url)
            route.continue_()
        pg.route(re.compile(r"/api/graficos"), count)
        pg.route(re.compile(r"/api/(rev|estado)(\?|$)"), with_new_day)
        for _ in range(450):  # a tela confere a cada 20 s
            if asked:
                break
            pg.wait_for_timeout(100)
        pg.wait_for_timeout(1500)
        self.assertEqual(len(asked), 1, "lê uma vez só, e não a cada desenho")

    def test_sem_guardar_o_que_foi_concluido(self):
        self.home()
        pg = self.open_()
        pg.click("#nav [data-v=mais]")
        pg.click("[data-a=ir-config]")
        pg.click("[data-a=aba][data-v=opcoes]")
        sw = "[data-a=aj][data-k=historico]"
        self.assertEqual(pg.get_attribute(sw, "aria-checked"), "true", "ligado de início")
        self.assertIn("fica no Concluídos", pg.inner_text("#historico"), "a frase do que o recurso faz")
        pg.click(sw)
        pg.wait_for_selector(sw + "[aria-checked=false]")
        self.assertFalse(S.read()["ajustes"]["historico"])
        self.assertEqual(pg.evaluate("[...document.querySelectorAll('#nav .in > button')].map(b => b.dataset.v || 'add')"), ["agora", "buscar", "add", "graficos", "mais"], "0.51.1: os Gráficos no lugar do Concluídos")
        self.assertEqual(pg.get_attribute("#nav .in", "class"), "in n5")
        # A ficha sem a Situação; terminar é a lixeira, que tira da lista
        pg.click("#nav [data-v=buscar]")
        self.assertEqual(pg.locator('[data-k="situacao"][data-v="visto"]').count(), 0, "sem o Visto na Situação dos filtros")
        self.assertEqual(pg.locator("#resultado .heading").count(), 2, "o Farol Distante (visto) não aparece")
        pg.click("#resultado .heading:has-text('A Grande Viagem')")
        pg.wait_for_selector(".page-sheet .top-heading")
        self.assertEqual(pg.locator(".page-sheet [data-a=sit]").count(), 0, "sem a Situação (só sobraria o Quero ver)")
        for txt in ("Situação", "Andamento", "Visto", "Quero ver"):
            self.assertNotIn(txt, pg.inner_text(".page-sheet"))
        pg.click(".page-sheet [data-a=conf]")
        self.assertEqual(pg.inner_text(".page-sheet .confirm"), "Terminou «A Grande Viagem»? Sai da lista.")
        self.default_value(pg, "A ficha sem guardar o que foi concluído")
        pg.click(".page-sheet [data-a=apagar]")
        pg.wait_for_function("() => document.querySelector('#toast').textContent.includes('Saiu da lista.')")
        self.assertEqual(pg.locator(".page-sheet").count(), 0, "a janela fecha")
        self.assertEqual(pg.locator("#resultado .heading").count(), 1)
        self.assertNotIn("A Grande Viagem", [t["nome"] for t in S.read()["titulos"]])
        # os Gráficos sem o que foi concluído (pela barra de baixo)
        pg.click("#nav [data-v=graficos]")
        pg.wait_for_selector(".g-nums")
        self.assertNotIn("Concluídos", pg.inner_text("#app"))
        self.default_value(pg, "Gráficos sem o que foi concluído")
        # o caminho do Concluídos leva ao Agora; ligado de novo, o que foi concluído volta
        pg.evaluate("history.pushState({ t: 'vistos' }, ''); dispatchEvent(new PopStateEvent('popstate', { state: { t: 'vistos' } }))")
        pg.wait_for_function("() => document.body.dataset.screen === 'agora'")
        pg.click("#nav [data-v=mais]")
        pg.click("[data-a=ir-config]")
        pg.click(sw)
        pg.wait_for_selector(sw + "[aria-checked=true]")
        pg.click("#nav [data-v=vistos]")
        pg.click("[data-a=hist][data-v=filme]")
        self.assertIn("Farol Distante", pg.inner_text("#app"), "o que foi concluído antes volta")

    def test_sinais_nos_graficos(self):
        """Nos Gráficos, a fila × concluídos, o que está parado (o Continuar abre a ficha; o Largar, depois do Sim, tira da lista) e a idade da lista
        Quero, cada um com a frase do bom ou do ruim, e o aviso dos jogos sem plataforma; os gêneros, as plataformas e as categorias só no
        Relatório (que não tem o Continuar e o Largar). No celular e no computador."""
        S.store_igdb(support.IGDB_ID, support.IGDB_SECRET)
        self.home()
        S.add({"tipo": "jogo", "igdb": 705, "situacao": "quero"}, "")
        d = S.read()
        series = next(t for t in d["titulos"] if t["tipo"] == "serie")
        series.update(temp=1, ep=2, atualizado="2026-09-01T10:00:00")
        S.save_titles(d)
        S.DATABASE.delete("andamento")  # o log diria que andou hoje
        pg = self.open_()
        pg.click("#nav [data-v=mais]")
        self.assertIn("O que está parado, o que espera há muito tempo e quem vê mais.", pg.inner_text("[data-a=ir-graficos]"))
        pg.click("[data-a=ir-graficos]")
        pg.wait_for_selector("#g-fila .g-phrase")
        cards = pg.evaluate("[...document.querySelectorAll('#app .card')].map(c => c.id)")
        self.assertEqual(cards[:5], ["g-resumo", "g-sem_plataforma", "g-fila", "g-parado", "g-idade"])
        self.assertFalse([c for c in cards if c.startswith(("g-plataformas", "g-categorias"))], "só no Relatório")
        self.assertIn("a fila", pg.inner_text("#g-fila .g-phrase"))
        self.assertEqual(pg.get_attribute("#g-parado .g-phrase", "class"), "g-phrase s-ruim")
        self.assertIn("Mar de Estrelas", pg.inner_text("#g-parado"))
        self.assertIn("T1 E2 · parado há 2 meses", pg.inner_text("#g-parado"))
        self.assertIn("1 jogo sem plataforma", pg.inner_text("#g-sem_plataforma"))
        self.default_value(pg, "Gráficos com os sinais")
        self.assertEqual(pg.evaluate(self.LOOSE_ONES), [], "nada para clicar dentro dos gráficos")
        # o Relatório: tudo, e os do Relatório; o O que está parado sem os botões
        pg.click("#nav [data-v=mais]")
        pg.click("[data-a=ir-relatorio]")
        pg.wait_for_selector("#g-plataformas_filme")
        self.assertEqual(pg.evaluate(self.LOOSE_ONES), [], "nem no Relatório")
        for k in ("g-fila", "g-parado", "g-idade", "g-sem_plataforma", "g-generos_filme", "g-plataformas_filme"):
            self.assertEqual(pg.locator(f"#{k}").count(), 1, k)
        pg.close()
        # no computador
        pc = self.open_(1280, "light")
        pc.click("#sidebar [data-v=graficos]")
        pc.wait_for_selector("#g-parado .g-idle")
        self.default_value(pc, "Gráficos com os sinais no computador")
        self.assertEqual(pc.evaluate(self.LOOSE_ONES), [], "nada para clicar no computador também")
        pc.close()

    def test_paginas_e_muitos_parados(self):
        """As páginas lidas por mês (colunas simples) e, com mais de 8, o «e mais» do O que está parado e dos jogos sem plataforma, só escrito."""
        S.store_igdb(support.IGDB_ID, support.IGDB_SECRET)
        d = S.read()
        d["ajustes"]["tipos"]["livro"] = True
        S.save_titles(d)
        S.add({"tipo": "serie", "tmdb": 202, "situacao": "quero"}, "")
        S.add({"tipo": "jogo", "igdb": 705, "situacao": "quero"}, "")
        S.add({"tipo": "livro", "isbn": "9786500000078"}, "")
        d = S.read()
        series, game, book = (next(t for t in d["titulos"] if t["tipo"] == k) for k in ("serie", "jogo", "livro"))
        series.update(temp=1, ep=2, atualizado="2026-09-01T10:00:00")
        book.update(pagina=60, paginas_mes={"2026-10": 20, "2026-11": 40})
        d["titulos"] += [dict(series, id=f"t{0xb0 + k:08x}", nome=f"Série Parada {k}") for k in range(9)]
        d["titulos"] += [dict(game, id=f"t{0xc0 + k:08x}", nome=f"Jogo Inventado {k}") for k in range(9)]
        S.save_titles(d)
        S.DATABASE.delete("andamento")
        pg = self.open_()
        pg.click("#nav [data-v=mais]")
        pg.click("[data-a=ir-graficos]")
        pg.wait_for_selector("#g-paginas .g-cols")
        self.assertIn("40", pg.inner_text("#g-paginas"))
        self.assertEqual(pg.locator("#g-parado .g-idle").count(), 8)
        self.assertEqual(pg.inner_text("#g-parado .g-more"), "e mais 2")
        self.assertIn("e mais 2", pg.inner_text("#g-sem_plataforma .lead"))
        self.assertEqual(pg.evaluate(self.LOOSE_ONES), [])
        self.default_value(pg, "Gráficos com muitos parados")

    def test_ficha_sem_situacao(self):
        """Sem guardar o que foi concluído, a ficha não tem a Situação em nenhum tipo (a série anda pelo Parou em; o livro, pelo Andamento: Quero ler
        ou Lendo, sem o Lido) e o Alterar do Selecionar também não oferece Visto, Jogado ou Lido; a lixeira diz que tira da lista. No celular e no
        computador. Ligado, tudo como antes."""
        S.store_igdb(support.IGDB_ID, support.IGDB_SECRET)
        d = S.read()
        d["ajustes"]["tipos"]["livro"] = True
        S.save_titles(d)
        ts = [S.add({"tipo": "filme", "tmdb": 101, "situacao": "quero"}, "person.ana")["titulo"],
              S.add({"tipo": "serie", "tmdb": 202, "situacao": "quero"}, "")["titulo"],
              S.add({"tipo": "jogo", "igdb": 705, "situacao": "quero"}, "")["titulo"],
              S.add({"tipo": "livro", "isbn": "9786500000078"}, "")["titulo"]]
        status_list = "[...document.querySelectorAll('.page-sheet [data-a=sit]')].map(b => b.dataset.v)"

        def info_card(pg, t):
            pg.click(f"#resultado [data-a=abrir][data-id={t['id']}]")
            pg.wait_for_selector(".page-sheet .top-heading")
            return pg.inner_text(".page-sheet")

        def fetch(pg, width):
            pg.click("#nav [data-v=buscar]" if width < 900 else "#sidebar [data-v=buscar]")
            pg.wait_for_selector("#resultado [data-a=abrir]")
        for history_log in (False, True):
            d = S.read()
            d["ajustes"]["historico"] = history_log
            S.save_titles(d)
            for width in (390, 1280):
                pg = self.open_(width, "dark" if width < 900 else "light")
                fetch(pg, width)
                for t in ts:
                    txt = info_card(pg, t)
                    if history_log:
                        self.assertEqual(pg.evaluate(status_list), {"livro": ["quero", "lendo", "visto"], "jogo": ["quero", "jogando", "acompanhando", "visto"]}.get(t["tipo"], ["quero", "visto"]), t["tipo"])
                        self.assertIn("Situação", txt)
                    else:
                        # O jogo, como o livro, fica com o Andamento (Quero jogar e Jogando); E o Acompanhando
                        self.assertEqual(pg.evaluate(status_list), {"livro": ["quero", "lendo"], "jogo": ["quero", "jogando", "acompanhando"]}.get(t["tipo"], []), t["tipo"])
                        for word in ("Situação", "Visto", "Jogado", "Lido", "Já vi"):
                            self.assertNotIn(word, txt, (t["tipo"], word))
                        self.assertEqual("Andamento" in txt, t["tipo"] in ("livro", "jogo"))
                        if t["tipo"] == "serie":
                            self.assertIn("Parou em", txt, "a série anda pelo episódio")
                    if t["tipo"] == "jogo":
                        pg.click(".page-sheet [data-a=conf]")
                        self.assertEqual(pg.inner_text(".page-sheet .confirm"), "Apagar «Ilha dos Ventos» da lista?" if history_log else "Terminou «Ilha dos Ventos»? Sai da lista.")
                        self.default_value(pg, f"A ficha do jogo, {width} px, guardando: {history_log}")
                        pg.click(".page-sheet [data-a=conf-nao]")
                    pg.keyboard.press("Escape")
                    pg.wait_for_selector(".page-sheet", state="detached")
                if not history_log and width == 390:  # o Alterar do Selecionar (o segurar numa linha)
                    pg.dispatch_event(f"#resultado .heading[data-a=abrir][data-id={ts[2]['id']}]", "contextmenu")
                    pg.click("[data-a=sel-alterar]")
                    pg.wait_for_selector(".page-sheet [data-a=lote-aplicar]")
                    for word in ("Situação", "Visto", "Jogado", "Lido"):
                        self.assertNotIn(word, pg.inner_text(".page-sheet"))
                pg.close()

    def test_graficos_na_barra_sem_guardar(self):
        """Desligado, os Gráficos ficam na barra de baixo no lugar do Concluídos, acesos na tela deles e sem o Voltar; o Mais fica sem a linha deles
        (o Relatório continua). No computador, a lateral tem os Gráficos uma vez só, logo depois do Buscar. Ligado de novo, tudo como antes."""
        self.home()
        d = S.read()
        d["ajustes"]["historico"] = False
        S.save_titles(d)
        bar = "[...document.querySelectorAll('#nav .in > button')].map(b => b.dataset.v || 'add')"
        pg = self.open_()
        self.assertEqual(pg.evaluate(bar), ["agora", "buscar", "add", "graficos", "mais"])
        b = "#nav [data-v=graficos]"
        self.assertEqual(pg.inner_text(b).strip(), "Gráficos")
        self.assertEqual(pg.inner_html(b).count("<svg"), 1, "o ícone do gráfico, o mesmo do Mais")
        self.assertEqual(pg.evaluate("document.querySelector('#nav [data-v=graficos]').className"), "", "apagado fora dos Gráficos")
        box = pg.evaluate("[...document.querySelectorAll('#nav .in > button')].map(b => Math.round(b.getBoundingClientRect().width))")
        self.assertEqual(len(set(box)), 1, "as cinco do mesmo tamanho")
        pg.click(b)
        pg.wait_for_selector(".g-nums")
        self.assertEqual(pg.get_attribute(b, "class"), "on")
        self.assertEqual(pg.get_attribute(b, "aria-current"), "page")
        self.assertIsNone(pg.get_attribute("#nav [data-v=mais]", "aria-current"), "o Mais apagado")
        self.assertEqual(pg.locator("#app .go-back").count(), 0, "na barra, sem o Voltar para o Mais")
        self.assertEqual(pg.evaluate("document.documentElement.scrollWidth <= innerWidth"), True)
        self.default_value(pg, "Gráficos na barra")
        pg.click("#nav [data-v=mais]")
        self.assertEqual(pg.evaluate("[...document.querySelectorAll('.line-card .line')].map(b => b.dataset.screen)"),
                         ["categorias", "relatorio", "config", "sobre"], "o Mais sem os Gráficos; o Relatório fica")
        pg.click("[data-a=ir-relatorio]")
        pg.wait_for_selector(".report-header")
        self.assertEqual(pg.get_attribute("#nav [data-v=mais]", "aria-current"), "page", "o Relatório é do Mais")
        self.assertEqual(pg.locator("#app .go-back").count(), 1)
        pg.close()
        # no computador: a lateral com os Gráficos uma vez só, no lugar do Concluídos
        pc = self.open_(1280, "light")
        side = "[...document.querySelectorAll('#sidebar .side-nav')[0].querySelectorAll('.side-link')].map(b => b.dataset.v)"
        self.assertEqual(pc.evaluate(side), ["agora", "buscar", "graficos", "relatorio", "mais"])
        pc.click("#sidebar [data-v=graficos]")
        pc.wait_for_selector(".g-nums")
        self.assertEqual(pc.get_attribute("#sidebar [data-v=graficos]", "aria-current"), "page")
        self.assertEqual(pc.locator("#sidebar [aria-current=page]").count(), 1)
        pc.click("#sidebar [data-v=mais]")
        self.assertEqual(pc.evaluate("[...document.querySelectorAll('.line-card .line')].map(b => b.dataset.screen)"), ["categorias", "config", "sobre"])
        pc.close()
        # ligado de novo: o Concluídos volta e os Gráficos voltam ao Mais
        d = S.read()
        d["ajustes"]["historico"] = True
        S.save_titles(d)
        pg = self.open_()
        self.assertEqual(pg.evaluate(bar), ["agora", "buscar", "add", "vistos", "mais"])
        pg.click("#nav [data-v=mais]")
        self.assertEqual(pg.evaluate("[...document.querySelectorAll('.line-card .line')].map(b => b.dataset.screen)"),
                         ["categorias", "graficos", "relatorio", "config", "sobre"])
        pg.click("[data-a=ir-graficos]")
        pg.wait_for_selector(".g-nums")
        self.assertEqual(pg.get_attribute("#nav [data-v=mais]", "aria-current"), "page", "ligado, os Gráficos são do Mais")
        self.assertEqual(pg.locator("#app .go-back").count(), 1)

    def test_sem_guardar_no_mais_lugares(self):
        """Desligado: o + sem o Já vi (a coleção só com o Quero ver todos), o último episódio de uma série que acabou tira ela
        da lista pelo Continuar vendo, e os sensores sem o dos concluídos."""
        S.add({"tipo": "serie", "tmdb": 204, "situacao": "quero"}, "person.ana")
        d = S.read()
        d["titulos"][0].update(temp=1, ep=1)
        d["ajustes"].update(historico=False, sensores=True)
        S.save_titles(d)
        pg = self.open_()
        self.assertEqual(pg.locator("#app .tela-vistos, #nav [data-v=vistos]").count(), 0)
        pg.click("#app [data-a=proximo]")
        pg.wait_for_function("() => document.querySelector('#toast').textContent.includes('Casa no Morro: concluído e fora da lista')")
        self.assertNotIn("Continuar vendo", pg.inner_text("#app"))
        self.assertEqual(S.read()["titulos"], [], "concluído, sai da lista (o Desfazer traz de volta)")
        pg.click("#toast .toast-a")
        pg.wait_for_function("() => document.querySelector('#toast').textContent.includes('Desfeito.')")
        self.assertEqual([(t["nome"], t["temp"], t["ep"]) for t in S.read()["titulos"]], [("Casa no Morro", 1, 1)], "o Desfazer põe de volta como estava")
        pg.click("#nav .add")
        pg.wait_for_selector(".posters .poster")
        self.assertEqual(pg.locator(".poster [data-a=cz-visto], .poster [data-a=cz-col-todos][data-v=visto]").count(), 0, "sem o Já vi")
        pg.fill("#add-q", "grande viagem")
        pg.wait_for_selector(".poster-name >> text=Coleção A Grande Viagem")
        pg.click(".poster:has-text('Coleção A Grande Viagem') .poster-cover")
        pg.wait_for_selector(".page-sheet [data-a=col-todos][data-v=quero].pri")
        self.assertEqual(pg.locator(".page-sheet [data-a=col-todos][data-v=visto]").count(), 0, "a coleção só com o Quero ver todos")
        pg.keyboard.press("Escape")
        pg.keyboard.press("Escape")
        pg.click("#nav [data-v=mais]")
        pg.click("[data-a=ir-config]")
        pg.click("[data-a=aba][data-v=integracoes]")
        pg.wait_for_selector("#sensores .sensor-row")
        self.assertNotIn("concluidos_no_mes", pg.inner_text("#sensores"))

    def test_relatorio_no_celular_e_os_estados(self):
        """O Relatório no celular com os itens (o ano, a categoria e o episódio), o filtro fechado, os Gráficos no computador
        com um tipo só, o período lembrado, nada no período e a resposta que falha."""
        self.home()
        _st, r = ask_for(self.base, "POST", "/api/categorias", {"acao": "nova", "tipo": "serie", "nome": "Para ver a dois", "cor": "rosa"})
        d = S.read()
        for t in d["titulos"]:
            if t["tipo"] == "serie":
                t.update(temp=1, ep=2, categoria=r["categorias"]["serie"][0]["id"])
        S.save_titles(d)
        pg = self.open_()
        pg.evaluate("localStorage.setItem('odisseia-rel-itens', '1')")
        pg.click("#nav [data-v=mais]")
        pg.click("[data-a=ir-relatorio]")
        pg.wait_for_selector("#r-serie .report-list li")
        self.assertIn("Para ver a dois", pg.inner_text("#r-serie"))
        self.assertIn("T1 E2", pg.inner_text("#r-serie"))
        self.assertEqual(pg.locator("#g-categorias .report-bar.color").count(), 1, "a categoria na cor dela")
        self.assertEqual(pg.locator("#g-categorias .report-bar.no").count(), 1, "o Sem categoria em cinza")
        self.default_value(pg, "Relatório no celular")
        pg.click("[data-a=rel-itens]")
        pg.wait_for_function("() => !document.querySelector('.report-list')")
        self.assertEqual(pg.evaluate("localStorage.getItem('odisseia-rel-itens')"), "0")
        # As opções no Filtros dos Gráficos; fechado, ele diz o que está escolhido, também o Mostrar itens
        self.assertEqual((pg.locator(".rep-tools > .g-filters").count(), pg.locator(".rep-tools .fg-ops[aria-label=Período]").count()), (1, 1))
        pg.click("[data-a=rel-itens]")
        pg.wait_for_selector(".report-list")
        pg.click(".rep-tools .filters-h")
        pg.wait_for_selector(".rep-tools .sfiltros-chips[hidden]", state="attached")
        self.assertIn("com os itens", pg.inner_text(".rep-tools .filters-h"))
        pg.click(".rep-tools .filters-h")
        pg.click("[data-a=rel-itens]")
        pg.wait_for_function("() => !document.querySelector('.report-list')")
        # nada no período: os títulos são de antes
        d = S.read()
        for t in d["titulos"]:
            t.update(criado="2020-01-01T10:00:00", visto_em="2020-01-01" if t["situacao"] == "visto" else None)
        S.save_titles(d)
        self.filter_sel(pg, "g-periodo", "mes")
        pg.wait_for_selector("#g-resumo .empty-text >> text=Nenhum título nesse período.")
        # os Gráficos no computador, com um tipo só e o período lembrado; a resposta que falha
        S.change_settings({"tipos": {"serie": False, "jogo": False}})
        pc = self.open_(1280, "light")
        pc.evaluate("localStorage.setItem('odisseia-g-periodo', 'mes')")  # cada página tem o seu aparelho
        pc.reload()
        pc.wait_for_selector("#app .card")
        pc.route(re.compile(r"/api/graficos\?"), lambda route: route.fulfill(status=500, body='{"erro": "Sem os números agora."}', content_type="application/json"))
        pc.click("#sidebar [data-v=graficos]")
        pc.wait_for_selector("#g-resumo .lead >> text=Sem os números agora.")
        self.assertEqual(pc.inner_text("#g-resumo [data-a=gr-de-novo]").strip(), "Tentar de novo")
        self.assertEqual(pc.locator('[data-k="g-tipo"]').count(), 0, "um tipo só: sem o filtro do tipo")
        self.assertEqual(pc.inner_text('[data-k="g-periodo"].on').strip(), "Este mês", "o período que o aparelho lembra")
        self.assertEqual(pc.locator(".header-screen .go-back").count(), 0, "no computador, sem o ‹ Mais")
        pc.unroute(re.compile(r"/api/graficos\?"))
        self.filter_sel(pc, "g-periodo", "tudo")
        pc.wait_for_selector(".g-num.with-ring .progress-ring")
        self.assertEqual(pc.locator(".progress-ring .a-fg").count(), 1)
