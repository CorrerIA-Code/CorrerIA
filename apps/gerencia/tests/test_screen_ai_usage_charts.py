"""O cartão Uso da IA dos Gráficos, o do CorrerIA. Em cima, o custo do mês (com a previsão), os tokens (com os pedidos ao CorrerIA) e o de hoje (com
os 7 dias); embaixo, o Custo por tipo e o Custo por IA meio a meio e o Tokens por tipo sozinho na largura do cartão. Na cor do tema, na Ordem dos
cartões, sem pular ao abrir e fechar, e sem custo no mês, sem o cartão. Relógio parado em 02/11/2026; dados inventados (Ana, Beto, Banco Azul)."""
import os
import tempfile
import unittest

from tests.test_screen_order import _Order
from tests.screen_base import RULER, GAPS, WIDTH

CARD = "#g-uso_ia"
# o mês: o Ler arquivo com as duas IAs, o Ler lançamentos e o recibo pelo Gemini e a Conversa sem a IA anotada
USAGE = {"today": {"calls": 9, "custo_usd": 0.36}, "week": {"calls": 12, "custo_usd": 0.5},
       "month": {"calls": 16, "custo_usd": 0.76,
                 "entities": {"correria.claude": 6, "correria.gemini": 3, "Gemini pelo CorrerIA": 5, "ai_task.google_ai_task": 2},
                 "custo_tipos": {"ler": {"usd": 0.45, "tokens": 150000, "chamadas": 6, "ias": {"gemini": {"usd": 0.25, "tokens": 60000, "chamadas": 3},
                                                                                           "claude": {"usd": 0.2, "tokens": 90000, "chamadas": 3}}},
                                 "caixa": {"usd": 0.15, "tokens": 9000, "ias": {"gemini": {"usd": 0.15, "tokens": 9000}}},
                                 "holerite": {"usd": 0.11, "tokens": 30000, "ias": {"gemini": {"usd": 0.11, "tokens": 30000}}},
                                 "chat": {"usd": 0.05, "tokens": 4000}}},
       "days": []}
NO_COST = {"today": {"calls": 2, "custo_usd": 0}, "week": {"calls": 2, "custo_usd": 0}, "month": {"calls": 2, "custo_usd": 0, "custo_tipos": {}}, "days": []}
# nada cortado nem para fora do cartão
FITS = """(() => { const c = document.querySelector('#g-uso_ia'), rc = c.getBoundingClientRect(), r = [];
  for (const e of c.querySelectorAll('.uk, .v, .s, .ai-chart-b > .lbl, .ai-chart-n, .ai-chart-v, .ai-chart-leg span, .ai-chart-bar, .ai-chart-div')) {
    const b = e.getBoundingClientRect();
    if (e.scrollWidth > e.clientWidth + 1 && getComputedStyle(e).display !== 'inline') r.push('cortado: ' + e.className + ' ' + e.textContent);
    if (b.left < rc.left - 0.5 || b.right > rc.right + 0.5) r.push('fora: ' + e.className + ' ' + e.textContent);
  }
  return r; })()"""

# as barras de uma lista do mesmo tamanho (as linhas nas mesmas colunas)
EQUALS = """[...document.querySelectorAll('#g-uso_ia ul.ai-chart-bars')].map(u => new Set([...u.querySelectorAll('.ai-chart-bar')].map(b => Math.round(b.getBoundingClientRect().width))).size === 1)"""


def _shot(pg, name):
    pg.locator(CARD).screenshot(path=os.path.join(os.environ.get("GERENCIA_SHOTS") or tempfile.gettempdir(), name))


class _Usage(_Order):
    def with_usage(self, usage, **settings):
        """Os Gráficos com este uso da IA (no lugar do da prévia, que não tem custo)."""
        self.js("(localStorage.removeItem('gerencia.fechadas'), true)")  # o cartão fechado num teste não passa para o próximo
        self.charts(**settings)
        self.pg.wait_for_function("!window.GERENCIA_TESTE.S.usoPedido")
        self.js("(T.S.uso = a, T.S.usoEm = Date.now(), T.render(), true)", usage)
        self.wait()

    def tiles(self):
        return self.js("[...document.querySelectorAll('#g-uso_ia .usage-tile')].map(t => [...t.children].map(e => e.textContent.replace(/\\s+/g, ' ').trim()))")

    def bars(self, sel):
        return self.js(f"[...document.querySelectorAll('{CARD} {sel} li')].map(l => [l.querySelector('.ai-chart-n').textContent, l.querySelector('.ai-chart-v').textContent.replace(/\\s+/g, ' ')])")


class TestAIUsageInCharts(_Usage):
    def test_os_numeros_do_mes_nos_tres_blocos(self):
        self.with_usage(USAGE)
        self.assertEqual(self.text(f"{CARD} .rot .rot-t"), "Uso da IA")
        self.assertEqual(self.account(f"{CARD} .rot svg"), 1, "o ícone da IA (a seta é a dos outros cartões)")
        self.assertEqual(self.js(f"[document.querySelector('{CARD}').classList.contains('fold'), getComputedStyle(document.querySelector('{CARD} > .rot'), '::after').content !== 'none']"), [True, True])
        self.assertEqual(self.tiles(), [["Custo do mês", "US$ 0,76", "previsão: US$ 11,40"], ["Tokens do mês", "193 mil", "14 pedidos"],
                                        ["Hoje", "US$ 0,36", "7 dias: US$ 0,50"]],
                         "a previsão pelo dia 2 de 30; os pedidos são só os do CorrerIA (também pelo nome); os tokens, os de todos os tipos")
        self.assertEqual(self.texts(f"{CARD} .ai-chart-b > .lbl"), ["Custo por tipo", "Custo por IA", "Tokens por tipo"])
        self.assertEqual(self.bars(".ai-chart-b:nth-child(1)"), [["GerencIA: Ler arquivo com IA", "US$ 0,45"], ["GerencIA: Ler lançamentos", "US$ 0,15"],
                                                               ["GerencIA: Ler recibo de pagamento", "US$ 0,11"], ["GerencIA: Conversa por chat", "US$ 0,05"]],
                         "os nomes do custo do Uso da IA, do maior para o menor")
        self.assertEqual(self.texts(f"{CARD} .ai-chart-leg li span"), ["Gemini pelo CorrerIA · US$ 0,51 (67%)", "Claude pelo CorrerIA · US$ 0,20 (26%)",
                                                                   "IA não anotada · US$ 0,05 (7%)"])
        self.assertEqual(self.js(f"[...document.querySelectorAll('{CARD} .ai-chart-div i')].map(i => i.className)"), ["ai-chart-gem", "iag-c", "ai-chart-o"])
        self.assertEqual(self.bars(".ai-chart-wide"), [["GerencIA: Ler arquivo com IA", "150 mil"], ["GerencIA: Ler recibo de pagamento", "30 mil"],
                                                     ["GerencIA: Ler lançamentos", "9 mil"], ["GerencIA: Conversa por chat", "4 mil"]], "os tokens por tipo")
        self.assertEqual(self.js(f"[...document.querySelectorAll('{CARD} .ai-chart-b:nth-child(1) .ai-chart-bar i')].map(i => i.style.width)"), ["100%", "33%", "24%", "11%"])
        self.assertEqual(self.ids()[-1], "uso_ia", "no fim da aba, na ordem de sempre")
        # a régua da skill padroes-tela: o nome de cada bloco é o título de um grupo dentro do cartão, igual ao do Filtros
        self.assertEqual(self.js(RULER % ("#g-uso_ia .ai-chart-b > .lbl", "#app .g-filter-g > .lbl")), [])
        self.assertEqual(self.js(GAPS % ("#g-uso_ia", ".ai-chart-b > .lbl", ".ai-chart-b > ul"))["titulo"], 8, "8 px do nome à lista")
        self.assertEqual(self.js("(s => [s.textTransform, s.letterSpacing, s.fontSize])(getComputedStyle(document.querySelector('#g-uso_ia .usage-tile .uk')))"), ["none", "normal", "13px"],
                         "o nome do quadro como se escreve, sem as maiúsculas espaçadas")

    def test_as_tres_ias(self):
        """O ChatGPT no Custo por IA, com a cor dele."""
        three_items = {k: {"usd": v, "tokens": 1000, "chamadas": 1} for k, v in (("claude", 0.3), ("gemini", 0.2), ("chatgpt", 0.5))}
        self.with_usage({**USAGE, "month": {"calls": 3, "custo_usd": 1.0, "entities": {f"correria.{k}": 1 for k in three_items},
                                       "custo_tipos": {"ler": {"usd": 1.0, "tokens": 3000, "chamadas": 3, "ias": three_items}}}})
        self.assertEqual(self.texts(f"{CARD} .ai-chart-leg li span"), ["ChatGPT pelo CorrerIA · US$ 0,50 (50%)", "Claude pelo CorrerIA · US$ 0,30 (30%)", "Gemini pelo CorrerIA · US$ 0,20 (20%)"])
        self.assertEqual(self.js(f"[...document.querySelectorAll('{CARD} .ai-chart-div i')].map(i => i.className)"), ["ai-chart-gpt", "iag-c", "ai-chart-gem"])
        self.assertEqual(self.js("new Set([...document.querySelectorAll('#g-uso_ia .ai-chart-div i')].map(i => getComputedStyle(i).backgroundColor)).size"), 3)
        self.assertEqual(self.js(FITS), [])

    def test_na_cor_do_tema(self):
        self.with_usage(USAGE)
        colors = self.js("""(() => { const q = s => getComputedStyle(document.querySelector(s)).backgroundColor, p = document.createElement('i');
          document.body.append(p); const cor = v => { p.style.background = v; return getComputedStyle(p).backgroundColor; };
          const r = [q('#g-uso_ia .ai-chart-bar i') === cor('var(--accent)'), q('#g-uso_ia .ai-chart-div .iag-c') === cor('var(--accent)'),
            q('#g-uso_ia .ai-chart-div .ai-chart-gem') === cor('color-mix(in srgb, var(--accent) 40%, var(--card))'), q('#g-uso_ia .ai-chart-div .ai-chart-o') === cor('var(--line-2)'),
            q('#g-uso_ia .ai-chart-leg .ai-chart-gem') === q('#g-uso_ia .ai-chart-div .ai-chart-gem'), q('#g-uso_ia .ai-chart-div .ai-chart-gem') !== q('#g-uso_ia .ai-chart-div .iag-c')];
          p.remove(); return r; })()""")
        self.assertEqual(colors, [True] * 6, "as barras e o Claude na cor do app, o Gemini mais claro, a IA não anotada na cor das linhas")

    def test_sem_custo_no_mes_sem_o_cartao(self):
        self.with_usage(NO_COST)
        self.assertEqual(self.account(CARD), 0)
        self.order()
        self.assertNotIn("uso_ia", self.rows(), "nem na Ordem dos cartões")
        self.js("(T.closeSheet(true), true)")
        self.with_usage(USAGE, ia=False)
        self.assertEqual(self.account(CARD), 0, "com a IA desligada também não")

    def test_na_ordem_dos_cartoes_esconde_e_muda_de_lugar(self):
        self.with_usage(USAGE)
        self.order()
        self.assertEqual(self.rows()[-1], "uso_ia")
        self.assertEqual(self.js("(l => [l.querySelector('.ord-name').textContent, l.querySelector('.sw').getAttribute('aria-label'), !!l.querySelector('.more-ic svg')])"
                                 "(document.querySelector('#sheets .ord-line[data-cartao=\"uso_ia\"]'))"), ["Uso da IA", "Mostrar Uso da IA", True])
        self.click('#sheets [data-a="graf-mostrar"][data-v="uso_ia"]')
        self.assertEqual(self.account(CARD), 0, "escondido, sai da aba")
        self.assertEqual(self.data()["ajustes"]["graficos_ocultos"], ["uso_ia"], "para todos da casa")
        self.click('#sheets [data-a="graf-mostrar"][data-v="uso_ia"]')
        self.assertEqual(self.account(CARD), 1)
        self.drag("uso_ia", "resumo")
        self.assertEqual(self.ids()[0], "uso_ia", "o primeiro da aba")
        self.assertEqual(self.data()["ajustes"]["graficos_ordem"][0], "uso_ia")

    def test_no_celular_nada_cortado_nem_para_fora(self):
        self.with_usage(USAGE)
        self.assertFalse(self.js("document.documentElement.scrollWidth > innerWidth"), "nada sai da tela")
        self.assertEqual(self.js(FITS), [])
        self.assertEqual(self.js(EQUALS), [True, True], "as barras de uma lista do mesmo tamanho")
        self.assertEqual(self.js(f"[...document.querySelectorAll('{CARD} .usage-tile .s')].map(s => s.innerHTML.includes('US$&nbsp;'))"), [True, False, True],
                         "embaixo dos quadros, o US$ junto do número também")
        blocks = self.js(f"[...document.querySelectorAll('{CARD} .ai-chart-b')].map(b => (r => [Math.round(r.left), Math.round(r.width)])(b.getBoundingClientRect()))")
        self.assertEqual(len({x for x, _ in blocks}), 1, f"um embaixo do outro: {blocks}")
        self.assertTrue(all(w >= 40 for w in self.js(f"[...document.querySelectorAll('{CARD} .ai-chart-bar')].map(b => b.getBoundingClientRect().width)")), "as barras à vista")
        self.assertEqual(self.js(f"[...document.querySelectorAll('{CARD} .usage-tile .v')].map(v => v.scrollWidth <= v.clientWidth + 1)"), [True] * 3, "o número inteiro, nunca cortado")
        self.assertEqual(self.js(f"[...document.querySelectorAll('{CARD} .usage-tile .v')].map(v => v.innerHTML.includes('US$&nbsp;') || !v.textContent.includes('US$'))"), [True] * 3,
                         "o US$ junto do número")
        _shot(self.pg, "gerencia-graficos-uso-ia-390.png")
        self.pg.set_viewport_size({"width": 320, "height": 844})
        self.addCleanup(lambda: self.pg.set_viewport_size({"width": self.WIDTH, "height": self.HEIGHT}))
        self.pg.wait_for_timeout(300)  # os gráficos se redesenham 150 ms depois de a janela mudar
        self.wait()
        self.assertEqual(self.js(WIDTH), {"passa": False, "fora": [], "cortados": []}, "320 px")
        self.assertEqual(self.js(FITS), [], "320 px: nada cortado nem para fora do cartão")
        self.assertEqual(self.js(f"new Set([...document.querySelectorAll('{CARD} .usage-tile')].map(t => Math.round(t.getBoundingClientRect().left))).size"), 1,
                         "320 px: os três quadros um embaixo do outro")
        _shot(self.pg, "gerencia-graficos-uso-ia-320.png")


class TestAIUsageInComputerCharts(_Usage):
    WIDTH, HEIGHT = 1280, 900

    def test_meio_a_meio_e_o_tokens_por_tipo_na_largura_toda(self):
        self.with_usage(USAGE)
        c = self.js(f"(r => [r.left, r.width])(document.querySelector('{CARD}').getBoundingClientRect())")
        summary = self.js("(r => [r.left, r.width])(document.querySelector('#g-resumo').getBoundingClientRect())")
        self.assertEqual([round(x) for x in c], [round(x) for x in summary], "na largura toda, como o Resumo")
        b = self.js(f"[...document.querySelectorAll('{CARD} .ai-chart-b')].map(e => (r => [Math.round(r.left), Math.round(r.top), Math.round(r.width)])(e.getBoundingClientRect()))")
        self.assertEqual(b[0][1], b[1][1], f"os dois de cima na mesma linha: {b}")
        self.assertLess(b[0][0], b[1][0])
        self.assertLessEqual(abs(b[0][2] - b[1][2]), 1, "meio a meio")
        self.assertGreater(b[2][1], b[0][1], "o Tokens por tipo embaixo dos dois")
        self.assertEqual(b[2][0], b[0][0])
        self.assertGreaterEqual(b[2][2], b[0][2] + b[1][2], "sozinho, na largura do cartão")
        self.assertEqual(self.js(FITS), [])
        self.assertEqual(self.js(EQUALS), [True, True], "as barras de uma lista do mesmo tamanho")
        self.assertFalse(self.js("document.documentElement.scrollWidth > innerWidth"))
        _shot(self.pg, "gerencia-graficos-uso-ia-1280.png")

    def test_abrir_e_fechar_nao_pula(self):
        self.with_usage(USAGE)
        hdr = f"{CARD} > .rot"
        top = lambda: self.js(f"document.querySelector('{hdr}').getBoundingClientRect().top")
        for step, closed in (("fechar", True), ("abrir", False), ("fechar de novo", True)):
            self.js(f"(document.querySelector('{hdr}').scrollIntoView({{ block: 'end' }}), true)")  # o título lá embaixo da tela, como quem rolou até ele
            self.wait()
            y0 = top()
            self.click(hdr)
            self.assertEqual(self.js(f"[document.querySelector('{CARD}').classList.contains('folded'), document.querySelector('{hdr}').getAttribute('aria-expanded')]"),
                             [closed, "false" if closed else "true"], step)
            self.assertLessEqual(abs(top() - y0), 2, f"{step}: o título no mesmo lugar")
        self.js("(T.render(), true)")
        self.wait()
        self.assertTrue(self.js(f"document.querySelector('{CARD}').classList.contains('folded')"), "o aparelho lembra fechado")
        self.click(hdr)


if __name__ == "__main__":
    unittest.main()
