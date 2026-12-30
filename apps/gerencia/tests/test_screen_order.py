"""Gráficos › Ordem dos cartões, a do ResolvIA: o botão no fim da aba (nada em Configurações), a janela com a alça e a chave Mostrar de cada cartão,
o Voltar à ordem de sempre e a ordem guardada nos ajustes. Dados inventados (Ana, Beto, Banco Azul)."""
import unittest

import tests.base  # põe a pasta do app no caminho, para o calc

assert tests.base
from tests.screen_base import Screen, base, BANKS
from tests.test_screen_charts import IDS, ENTRY_LIST
from tests.test_screen_invest import INVS
from services import calc, chosen_cards  # noqa: E402
from shared.card_order import charts_order  # noqa: E402

NAMES = {"resumo": "Resumo", "renda": "Renda comprometida", "subiu": "O que mais subiu no mês", "subiu3": "O que mais subiu em 3 meses", "sobra": "Quanto sobrou",
         "fluxo": "Fluxo de caixa mensal", "saldo": "Saldo em caixa", "evolucao": "Evolução do patrimônio"}
CARDS = [i[2:] for i in IDS]  # os desta casa, na ordem de sempre (sem as Horas e os Cartões, que ela não tem)


class _Order(Screen):
    def charts(self, d=None, **settings):
        d = d or base(bancos=BANKS, investimentos=INVS, lancamentos=ENTRY_LIST)
        d["ajustes"].update(settings)
        self.open_(d)
        if self.WIDTH >= 1000:
            self.click('#sidebar .side-link[data-v="graficos"]')  # no computador, pela barra lateral
        else:
            self.go_to_more("graficos")

    def ids(self):
        return [i[2:] for i in self.js("[...document.querySelectorAll('#app section.card.g-sec')].map(c => c.id)")]

    def rows(self):
        return self.js("[...document.querySelectorAll('#sheets .ord-line')].map(l => l.dataset.cartao)")

    def order(self):
        self.click("#app .order-end")
        self.assertEqual(self.sheet(), "Ordem dos cartões")
        self.pg.wait_for_function("document.querySelector('#sheets .page-sheet').getAnimations().length === 0")  # a janela já no lugar

    def drag(self, src, to):
        """Segura a alça de um cartão e solta em cima de outro (pelo ponteiro: o mouse, como o dedo)."""
        g = self.pg.locator(f'#sheets .ord-line[data-cartao="{src}"] .grip').bounding_box()
        a = self.pg.locator(f'#sheets .ord-line[data-cartao="{to}"]').bounding_box()
        x, y = g["x"] + g["width"] / 2, g["y"] + g["height"] / 2
        self.pg.mouse.move(x, y)
        self.pg.mouse.down()
        self.pg.mouse.move(x, a["y"] + a["height"] / 2 + (8 if a["y"] > g["y"] else -8), steps=8)
        self.pg.mouse.up()
        self.wait()

    def boards(self, n):
        """Espera n quadros da tela: o arrastar rola um pouco em cada um."""
        self.js("(async n => { for (let i = 0; i < n; i++) await new Promise(r => requestAnimationFrame(r)); return true; })(a)", n)

    def restore_order(self):
        return self.js("(b => [b.disabled, b.textContent.trim(), !!b.querySelector('svg'), getComputedStyle(b).opacity])(document.querySelector('#sheets .ord-back'))")

    def reopen(self):
        """Como abrir o app de novo: os dados vêm outra vez do servidor (aqui, o da prévia)."""
        self.js("T.api.state().then(d => { T.closeSheet(true); T.S.d = T.normalize(d); T.render(); return true; })")
        self.wait()


class TestCardOrder(_Order):
    def test_o_botao_no_fim_da_aba_e_nada_em_configuracoes(self):
        self.charts()
        self.assertEqual(self.ids(), CARDS)
        self.assertEqual(self.text("#app .order-end"), "Ordem dos cartões")
        self.assertEqual(self.account("#app .order-end svg"), 1, "o ícone sliders-horizontal")
        self.assertTrue(self.js("document.querySelector('#app').lastElementChild.matches('button.order-end')"), "o último da aba")
        for tab in ("integracoes", "dados", "aparencia", "opcoes"):
            self.go_to_more("config", tab)
            self.assertNotIn("Ordem dos cartões", self.screen(), tab)
        self.go_to("inicio")
        self.assertEqual(self.account('#app .order-end[data-a="graf-ordem"]'), 0, "só nos Gráficos")
        self.assertEqual(self.account('#app .order-end[data-a="agora-ordem"]'), 1, "1.177.0: o Agora tem a dele")

    def test_a_janela(self):
        self.charts()
        self.order()
        self.assertEqual(self.account("#sheets .dialog-header .dialog-ic svg"), 1)
        self.assertIn('<path d="M10 5H3"', self.js("document.querySelector('#sheets .dialog-header .dialog-ic svg').innerHTML"), "o do botão, sliders-horizontal")
        self.assertEqual(self.text("#sheets .ord-note"), "A ordem dos Gráficos e quais cartões aparecem, para todos da casa.")
        self.assertEqual(self.rows(), CARDS)
        rows = self.js("""[...document.querySelectorAll('#sheets .ord-line')].map(l => {
          const g = l.querySelector('.grip'), s = l.querySelector('.sw');
          return [l.querySelector('.ord-name').textContent, !!l.querySelector('.more-ic svg'), g.getAttribute('tabindex'), g.getAttribute('aria-label'),
            g.title, s.getAttribute('role'), s.getAttribute('aria-label'), s.getAttribute('aria-checked'), l.classList.contains('off')];
        })""")
        for c, l in zip(CARDS, rows):
            n = NAMES[c]
            self.assertEqual(l, [n, True, "-1", f"Arrastar {n}", "Arrastar para mudar a ordem", "switch", f"Mostrar {n}", "true", False])
        # o Voltar à ordem de sempre: no pé da janela, de contorno e na largura toda; na ordem de sempre, desativado e apagado
        self.assertEqual(self.restore_order(), [True, "Voltar à ordem de sempre", True, "0.45"])
        self.assertEqual(self.js("[...document.querySelectorAll('#sheets .dialog-footer > *')].map(e => e.matches('.btn.out.ord-back'))"), [True])
        self.assertLess(self.js("Math.abs(document.querySelector('#sheets .ord-back').offsetWidth - document.querySelector('#sheets .ord-list').offsetWidth)"), 1, "na largura toda")
        self.assertFalse(self.js("document.documentElement.scrollWidth > innerWidth"), "nada sai da tela")

    def test_arrastar_um_cartao_e_a_ordem_continua_ao_abrir_de_novo(self):
        self.charts()
        self.order()
        self.drag("evolucao", "renda")  # para cima
        order = ["resumo", "evolucao", "renda", "subiu", "subiu3", "sobra", "fluxo", "saldo"]
        self.assertEqual(self.rows(), order)
        self.assertEqual(self.ids(), order, "a aba já na ordem nova")
        self.assertEqual(self.data()["ajustes"]["graficos_ordem"], ["resumo", "evolucao", "renda", "subiu", "subiu3", "sobra", "horas", "cartoes", "fluxo", "saldo", "cotas", "uso_ia"],
                         "a ordem inteira nos ajustes; as Horas, os Cartões, as Cotas e o Uso da IA, que a casa não tem, ficam no lugar deles")
        self.assertFalse(self.restore_order()[0], "fora da ordem de sempre, o Voltar à ordem de sempre vale")
        self.drag("resumo", "subiu")  # para baixo
        order = ["evolucao", "renda", "subiu", "resumo", "subiu3", "sobra", "fluxo", "saldo"]
        self.assertEqual(self.rows(), order)
        self.reopen()
        self.assertEqual(self.ids(), order, "de novo do servidor, a mesma ordem")
        # o Resumo fora do alto: na largura toda, entre um grupo de cartões e outro
        self.assertEqual(self.js("[...document.querySelectorAll('#app .g-pairs.g-cards')].map(m => [...m.children].map(c => c.id.slice(2)))"),
                         [["evolucao", "renda", "subiu"], ["subiu3", "sobra", "fluxo", "saldo"]])
        self.assertEqual(self.js("document.querySelector('#g-resumo').parentElement.id"), "app")

    def test_a_janela_rola_ao_arrastar_ate_a_borda(self):
        """Com a lista maior que a janela, a última linha vai ao alto num gesto só. Pegar a que já está na borda não rola nada, e a linha levada não
        faz a janela crescer."""
        self.pg.set_viewport_size({"width": 390, "height": 560})
        try:
            self.charts()
            self.order()
            body = "document.querySelector('#sheets .dialog-body')"
            top_edge, maximum = self.js(f"(c => [c.getBoundingClientRect().top, c.scrollHeight - c.clientHeight])({body})")
            self.assertGreater(maximum, 60, "a lista é maior que a janela")
            self.js(f"({body}.scrollTop = 9999, true)")
            g = self.pg.locator('#sheets .ord-line[data-cartao="evolucao"] .grip').bounding_box()
            x, y = g["x"] + g["width"] / 2, g["y"] + g["height"] / 2
            self.pg.mouse.move(x, y)
            self.pg.mouse.down()
            self.pg.mouse.move(x, y + 3)
            self.pg.mouse.move(x, y - 2)
            self.boards(6)
            self.assertEqual(self.js(f"{body}.scrollTop"), maximum, "na borda, parada")
            self.pg.mouse.move(x, y + 60)
            self.boards(6)
            self.assertEqual(self.js(f"{body}.scrollTop"), maximum, "para baixo não há mais nada")
            self.pg.mouse.move(x, top_edge + 4, steps=6)
            self.pg.wait_for_function(f"{body}.scrollTop === 0")
            self.assertEqual(self.js("document.querySelector('#sheets .ord-line.drag-active').dataset.cartao"), "evolucao", "sem soltar")
            self.pg.mouse.up()
            self.wait()
            self.assertEqual(self.rows(), ["evolucao"] + [c for c in CARDS if c != "evolucao"])
            # e a primeira, ao fim, num gesto só
            g = self.pg.locator('#sheets .ord-line[data-cartao="evolucao"] .grip').bounding_box()
            end = self.js(f"{body}.getBoundingClientRect().bottom")
            self.pg.mouse.move(x, g["y"] + 20)
            self.pg.mouse.down()
            self.pg.mouse.move(x, end - 4, steps=6)
            self.pg.wait_for_function(f"{body}.scrollTop >= {maximum} - 1")
            self.pg.mouse.up()
            self.wait()
            self.assertEqual(self.rows(), CARDS)
        finally:
            self.pg.set_viewport_size({"width": 390, "height": 844})

    def test_os_vizinhos_abrem_a_altura_da_linha_levada(self):
        """Um nome de duas linhas não encosta no de baixo."""
        self.charts()
        self.order()
        self.js("(document.querySelector('#sheets .ord-line[data-cartao=\"sobra\"] .ord-name').insertAdjacentHTML('beforeend', '<br>Um nome de<br>três linhas'), true)")
        height = self.js("document.querySelector('#sheets .ord-line[data-cartao=\"sobra\"]').getBoundingClientRect().height")
        g = self.pg.locator('#sheets .ord-line[data-cartao="sobra"] .grip').bounding_box()
        a = self.pg.locator('#sheets .ord-line[data-cartao="subiu3"]').bounding_box()
        x = g["x"] + g["width"] / 2
        self.assertGreater(height, a["height"] + 10)
        self.pg.mouse.move(x, g["y"] + g["height"] / 2)
        self.pg.mouse.down()
        self.pg.mouse.move(x, a["y"] + 4, steps=6)
        did_open = self.js("new DOMMatrix(document.querySelector('#sheets .ord-line[data-cartao=\"subiu3\"]').style.transform).m42")
        self.pg.mouse.up()
        self.assertAlmostEqual(did_open, height, delta=1)

    def test_desligar_um_cartao(self):
        self.charts()
        self.order()
        self.click('#sheets .ord-line[data-cartao="subiu"] .sw')
        self.assertEqual(self.account("#g-subiu"), 0, "saiu dos Gráficos")
        self.assertEqual(self.ids(), [c for c in CARDS if c != "subiu"])
        self.assertEqual(self.rows(), CARDS, "e continua na janela")
        sub = '#sheets .ord-line[data-cartao="subiu"]'
        self.assertEqual(self.js(f"document.querySelector('{sub} .sw').getAttribute('aria-checked')"), "false")
        self.assertTrue(self.js(f"document.querySelector('{sub}').classList.contains('off')"))
        color = "(s => getComputedStyle(document.querySelector(s)).color)"
        deleted = self.js("""(() => { const e = document.createElement('b'); e.style.color = 'var(--muted)'; document.querySelector('#sheets .page-sheet').append(e);
          const c = getComputedStyle(e).color; e.remove(); return c; })()""")
        self.assertEqual(self.js(f"{color}('{sub} .ord-name')"), deleted, "o nome apagado")
        self.assertNotEqual(self.js(f"{color}('{sub} .ord-name')"), self.js(f"{color}('#sheets .ord-line[data-cartao=\"renda\"] .ord-name')"))
        self.assertEqual(self.data()["ajustes"]["graficos_ocultos"], ["subiu"])
        self.assertTrue(self.restore_order()[0], "esconder não muda a ordem")
        self.click(f"{sub} .sw")
        self.assertEqual(self.ids(), CARDS, "ligado de novo, no lugar dele")
        self.assertEqual(self.data()["ajustes"]["graficos_ocultos"], [])

    def test_voltar_a_ordem_de_sempre_volta_so_a_ordem(self):
        self.charts()
        self.order()
        self.click('#sheets .ord-line[data-cartao="sobra"] .sw')
        self.drag("saldo", "resumo")
        self.assertEqual(self.ids(), ["saldo", "resumo", "renda", "subiu", "subiu3", "fluxo", "evolucao"])
        self.assertFalse(self.restore_order()[0])
        self.click("#sheets .ord-back")
        self.assertEqual(self.rows(), CARDS)
        self.assertEqual(self.ids(), [c for c in CARDS if c != "sobra"], "a ordem de sempre, e o escondido continua escondido")
        aj = self.data()["ajustes"]
        self.assertEqual((aj["graficos_ordem"], aj["graficos_ocultos"]), ([], ["sobra"]))
        self.assertEqual(self.restore_order()[0], True, "de novo desativado")
        self.assertEqual(self.sheet(), "Ordem dos cartões", "a janela continua aberta")

    def test_todos_escondidos_e_so_os_que_a_casa_tem(self):
        self.charts(graficos_ocultos=CARDS)
        self.assertEqual(self.ids(), [])
        self.assertEqual(self.text("#app .empty-text"), "Todos os cartões estão escondidos. Mostre algum em Ordem dos cartões.")
        self.assertEqual(self.account("#app .order-end"), 1)
        # só os investimentos: a janela tem só os cartões que a aba tem
        self.charts(base(bancos=BANKS, investimentos=INVS))
        self.order()
        self.assertEqual(self.rows(), ["resumo", "evolucao"])
        # sem nada para mostrar, sem o botão
        self.charts(base())
        self.assertEqual(self.account("#app .order-end"), 0)

    def test_o_escondido_tambem_muda_de_lugar(self):
        self.charts(base(bancos=BANKS, investimentos=INVS), graficos_ocultos=["evolucao"])
        self.order()
        self.drag("evolucao", "resumo")
        self.assertEqual(self.rows(), ["evolucao", "resumo"], "o escondido também muda de lugar")
        self.assertEqual(self.ids(), ["resumo"])

    def test_o_espelho_do_calc_py(self):
        cases = [{}, {"graficos_ordem": ["saldo", "x", "saldo", "resumo"], "graficos_ocultos": ["renda", "y"]},
                 {"graficos_ordem": "fluxo", "graficos_ocultos": None}, {"graficos_ordem": list(calc.CARD_GRAPHS)[::-1]}]
        self.open_()
        self.assertEqual(self.js("Object.fromEntries(Object.entries(T.REL_CARDS).map(([k, v]) => [k, v.map(c => c[0])]))"), {k: list(v) for k, v in calc.REL_CARDS.items()}, "1.199.0: os do Relatório")
        self.assertEqual(self.js("T.REL_IDS"), list(calc.REL_ALL))
        self.assertEqual(self.js("T.GRAPH_IDS"), list(calc.CARD_GRAPHS))
        for aj in cases:
            self.assertEqual(self.js("T.chartsToShow(a)", aj), chosen_cards.charts_to_show(aj), aj)
            self.assertEqual(self.js("T.chartsSortOrder(a.graficos_ordem)", aj), charts_order(aj.get("graficos_ordem"), calc.CARD_GRAPHS), aj)
        all_items = list(calc.CARD_GRAPHS) + ["novo"]
        self.assertEqual(self.js("T.chartsToShow(a[0], a[1])", [cases[1], all_items]), chosen_cards.charts_to_show(cases[1], all_items))
        self.assertEqual(self.js("T.moveChart(['a', 'b', 'c'], 'a', 'x')"), ["a", "b", "c"], "um que não está, nada muda")


class TestComputerOrder(_Order):
    WIDTH, HEIGHT = 1280, 900

    def test_no_fim_da_aba_e_a_janela_no_meio(self):
        self.charts()
        self.assertTrue(self.js("document.querySelector('#app').lastElementChild.matches('button.order-end')"))
        self.order()
        self.drag("saldo", "renda")
        self.assertEqual(self.ids(), ["resumo", "saldo", "renda", "subiu", "subiu3", "sobra", "fluxo", "evolucao"])
        self.assertEqual(self.js("getComputedStyle(document.querySelector('#app .g-pairs.g-cards')).gridTemplateColumns.split(' ').length"), 2, "em linhas de dois")
        self.assertFalse(self.js("document.documentElement.scrollWidth > innerWidth"))


if __name__ == "__main__":
    unittest.main()
