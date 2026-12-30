"""O Agora mais caprichado e na ordem da casa.

- o Caixa do mês com cara de valores: o Entrou, o Saiu e o Sobrou em números grandes;
- o Procurar em cima do Resumo, com o Abrir tudo e o Fechar tudo à direita;
- a Ordem dos cartões do Agora: o alto (o placar, o Procurar e o Resumo) fixo e os cartões de baixo na ordem guardada em
  agora_ordem e agora_ocultos.

Dados inventados (Ana, Beto, Banco Azul, Banco Verde)."""
import unittest

import tests.base  # põe a pasta do app no caminho, para o calc

assert tests.base
from tests.screen_base import base, BANKS
from tests.test_screen_more import MoreScreen, ENTRY_DATA, INVS
from tests.test_screen_order import _Order
from services import calc, chosen_cards  # noqa: E402

# a cor que uma variável do CSS dá ao texto, para comparar com a cor de um número
COLOR = """(a) => { const e = document.createElement('i'); e.style.color = `var(${a[1]})`; document.querySelector('#app').append(e);
  const c = getComputedStyle(e).color; e.remove(); return getComputedStyle(document.querySelector(a[0])).color === c; }"""


class TestMonthCash(MoreScreen):
    def rows(self):
        """[nome, valor, a linha de baixo] de cada linha do Caixa do mês (o texto de verdade, sem as maiúsculas do CSS)."""
        return self.js("""[...document.querySelectorAll('#app .cash-card .cash-view-l')].map(l => [l.querySelector('.cash-view-k').textContent.trim(),
          l.querySelector('.cash-view-v').textContent.trim(), (l.querySelector('.cash-view-s') || {textContent: ''}).textContent.trim()])""")

    def dimension(self, sel):
        return self.js("parseFloat(getComputedStyle(document.querySelector(a)).fontSize)", sel)

    def test_entrou_saiu_e_sobrou_em_numeros_grandes(self):
        self.open_(base(bancos=BANKS, investimentos=INVS, lancamentos=ENTRY_DATA))
        self.assertTrue(self.text("#app .cash-card .rot-t").startswith("Caixa de novembro"))
        self.assertEqual(self.rows(), [["Entrou", "R$ 5.000", ""], ["Saiu", "R$ 1.200", "+ R$ 190 a pagar"], ["Sobrou", "R$ 3.800", "previsto R$ 3.610"]],
                         "entrou 5.000 e saiu 1.200; a internet e a academia de novembro a pagar")
        self.assertEqual(self.account("#app .cash-card .cash-summary"), 0, "no lugar das três colunas pequenas")
        self.assertEqual(self.account("#app .cash-card .cash-view-ic svg"), 3, "cada linha com o seu ícone")
        # números grandes, o Sobrou o maior; cada um na sua cor
        self.assertGreaterEqual(self.dimension("#app .cash-view-l.incoming .cash-view-v"), 24)
        self.assertGreaterEqual(self.dimension("#app .cash-view-l.outgoing .cash-view-v"), 24)
        self.assertGreater(self.dimension("#app .cash-view-l.under .cash-view-v"), self.dimension("#app .cash-view-l.incoming .cash-view-v"))
        for sel, var in ((".cash-view-l.incoming .cash-view-v", "--enter"), (".cash-view-l.outgoing .cash-view-v", "--out"), (".cash-view-l.under .cash-view-v", "--good")):
            self.assertTrue(self.pg.evaluate(COLOR, ["#app " + sel, var]), sel)
        self.assertNotEqual(self.js("getComputedStyle(document.querySelector('#app .cash-view-l.under')).backgroundImage"), "none", "o Sobrou num quadro")
        # o pé de antes continua: o Saldo hoje abre o Caixa
        self.assertIn("Saldo hoje R$ 3.800 · fim do mês R$ 3.460", self.row(".cash-card", "Saldo hoje"))
        self.click("#app .cash-balance-footer")
        self.assertEqual(self.js("T.S.ui.tab"), "caixa")

    def test_fechado_o_sobrou_ao_lado_do_nome(self):
        self.open_(base(bancos=BANKS, investimentos=INVS, lancamentos=ENTRY_DATA))
        self.assertFalse(self.visible("#app .cash-card .cash-rv"), "aberto, o Sobrou só embaixo")
        self.click("#app .cash-card > .rot")
        self.assertEqual(self.text("#app .cash-card .cash-rv"), "R$ 3.800")
        self.assertFalse(self.visible("#app .cash-card .cash-view"))
        self.click("#app .cash-card > .rot")
        self.assertTrue(self.visible("#app .cash-card .cash-view"))

    def test_sobrou_negativo_em_vermelho(self):
        entry = ENTRY_DATA + [{"id": "l-tv", "tipo": "despesa", "descricao": "Televisão", "valor": 6000, "data": "2026-11-01", "pago": True, "conta": "k-verde", "categoria": "c-casa"}]
        self.open_(base(bancos=BANKS, investimentos=INVS, lancamentos=entry))
        self.assertEqual(self.rows()[2][:2], ["Faltou", "R$ 2.200"])
        self.assertTrue(self.js("document.querySelector('#app .cash-card').classList.contains('missing')"))
        self.assertTrue(self.pg.evaluate(COLOR, ["#app .cash-view-l.under .cash-view-v", "--danger"]))
        self.assertTrue(self.pg.evaluate(COLOR, ["#app .cash-card .rot-ic", "--danger-ink"]), "o ícone do título também, em cima do vermelho clarinho")

    def test_numero_grande_cabe_em_320(self):
        entry = [dict(ENTRY_DATA[0], valor=987654), dict(ENTRY_DATA[1], valor=123456)]
        self.open_(base(bancos=BANKS, investimentos=INVS, lancamentos=entry))
        self.addCleanup(lambda: self.pg.set_viewport_size({"width": 390, "height": 844}))
        for w in (390, 320):
            self.pg.set_viewport_size({"width": w, "height": 800})
            self.js("(T.adjustTexts(), true)")
            self.assertFalse(self.pg.evaluate("document.documentElement.scrollWidth > innerWidth"), w)
            self.assertEqual(self.js("[...document.querySelectorAll('#app .cash-view-v')].filter(b => b.scrollWidth > b.clientWidth + 1).map(b => b.textContent)"), [],
                             f"nenhum número cortado em {w} px")


class TestNowSearch(MoreScreen):
    def box(self, sel):
        r = self.js("(e => { const b = e.getBoundingClientRect(); return [b.left, b.top, b.right, b.bottom]; })(document.querySelector(a))", sel)
        return dict(zip(("l", "t", "r", "b"), r))

    def test_em_cima_do_resumo_com_o_abrir_tudo_a_direita(self):
        self.open_(base(bancos=BANKS, investimentos=INVS, lancamentos=ENTRY_DATA))
        self.assertEqual(self.account("#app .now-fold-all"), 0, "saiu a linha fina solta do alto")
        q = self.js("(e => [e.type, e.placeholder, e.getAttribute('aria-label'), e.closest('.search-line').lastElementChild.className])(document.querySelector('#home-q'))")
        self.assertEqual(q, ["search", "Procurar", "Procurar nos lançamentos e nos investimentos", "fold-all-button"])
        self.assertEqual(self.text("#app .home-search-line .fold-all-button"), "Fechar tudo")
        self.assertEqual(self.account("#app .fold-all-button"), 1, "um só no Agora")
        p, b, r = self.box("#app .scoreboard"), self.box("#home-q"), self.box("#ini-resumo")
        self.assertLess(p["b"], b["t"], "no celular, depois do placar")
        self.assertLess(b["b"], r["t"], "em cima do Resumo")
        self.assertGreater(self.box("#app .home-search-line .fold-all-button")["l"], b["r"], "o Abrir tudo à direita")
        # o mesmo visual do Procurar do Caixa
        style = "(e => { const s = getComputedStyle(e); return [s.backgroundColor, s.borderRadius, Math.round(e.offsetHeight)]; })(document.querySelector(a))"
        now = self.js(style, "#app .home-search")
        self.go_to("caixa")
        self.assertEqual(self.js(style, "#app .cash-search"), now)
        # o Fechar tudo fecha também o Resumo e os cartões de baixo
        self.go_to("inicio")
        self.click("#app .home-search-line .fold-all-button")
        self.assertEqual(self.js("[...document.querySelectorAll('#app .card > .rot')].filter(r => !r.parentElement.classList.contains('folded')).length"), 0)
        self.assertEqual(self.text("#app .home-search-line .fold-all-button"), "Abrir tudo")
        self.click("#app .home-search-line .fold-all-button")

    def test_no_computador_numa_linha_em_cima(self):
        self.pg.set_viewport_size({"width": 1280, "height": 900})
        self.addCleanup(lambda: self.pg.set_viewport_size({"width": 390, "height": 844}))
        self.open_(base(bancos=BANKS, investimentos=INVS, lancamentos=ENTRY_DATA))
        p, b, r, d = self.box("#app .scoreboard"), self.box("#app .home-search-line"), self.box("#ini-resumo"), self.box("#app .home-search-line .fold-all-button")
        # O Procurar e o Abrir tudo numa linha inteira, ainda em cima do Resumo; embaixo dela, o placar e o Resumo lado a lado, com a mesma altura
        # (antes, o placar ficava solto no meio de um vazio)
        self.assertLess(b["b"], r["t"], "em cima do Resumo")
        self.assertAlmostEqual(b["l"], p["l"], delta=1, msg="a linha começa no placar")
        self.assertAlmostEqual(d["r"], r["r"], delta=1, msg="o Abrir tudo na beira direita do Resumo")
        self.assertGreater(r["l"], p["r"], "o Resumo à direita do placar")
        self.assertAlmostEqual(p["t"], r["t"], delta=1, msg="o placar na altura do Resumo")
        self.assertAlmostEqual(p["b"], r["b"], delta=1, msg="o placar na altura do Resumo")
        # sem investimentos (o placar é o caixa), o Procurar em cima do placar também, os dois na largura toda
        self.open_(base(bancos=BANKS, lancamentos=ENTRY_DATA))
        self.assertEqual(self.js("document.querySelector('#home-q').getAttribute('aria-label')"), "Procurar nos lançamentos")
        b, p, d = self.box("#app .home-search-line"), self.box("#app .scoreboard"), self.box("#app .home-search-line .fold-all-button")
        self.assertLess(b["b"], p["t"])
        self.assertAlmostEqual(b["l"], p["l"], delta=1)
        self.assertAlmostEqual(d["r"], p["r"], delta=1)

    def test_acha_lancamentos_e_investimentos(self):
        self.open_(base(bancos=BANKS, investimentos=INVS, lancamentos=ENTRY_DATA))
        self.type_in("#home-q", "alug")
        self.assertEqual(self.js("document.activeElement.id"), "home-q", "o cursor fica no campo")
        self.assertEqual(self.texts("#app #ini-achados-lanc .entry-t b"), ["Aluguel"])
        self.assertEqual(self.text("#ini-achados-lanc > .rot"), "Lançamentos\n1")
        self.assertEqual(self.account("#ini-resumo"), 0, "os achados no lugar do Resumo e dos cartões")
        self.assertEqual(self.account("#app .cash-card, #app .order-end"), 0)
        self.assertEqual(self.account("#app .scoreboard"), 1, "o placar fica")
        # um toque abre o lançamento
        self.click("#ini-achados-lanc .entry")
        self.assertEqual(self.sheet(), "Despesa")
        self.assertEqual(self.js("document.querySelector('#lf-desc').value"), "Aluguel")
        self.go_back()
        # o nome do banco acha os investimentos e os lançamentos da conta dele
        self.type_in("#home-q", "banco verde")
        self.assertEqual(self.texts("#ini-achados-lanc .entry-t b"), ["Salário", "Aluguel"], "no mesmo dia, como no Caixa")
        self.assertEqual(self.texts("#ini-achados-inv .invest-name"), ["Tesouro Verde", "Poupança da Carla"], "o maior primeiro")
        # nada com isso
        self.type_in("#home-q", "zzz")
        self.assertIn("Nada com esse nome. Tente outra palavra.", self.text("#app .home-nothing"))
        # o X limpa e devolve o Agora; o Esc também (e o Limpar de baixo)
        self.assertEqual(self.account('#app [data-a="ini-busca-limpar"]'), 2)
        self.click('#app .home-search [data-a="ini-busca-limpar"]')
        self.assertEqual(self.js("[document.querySelector('#home-q').value, document.activeElement.id]"), ["", "home-q"])
        self.assertEqual(self.account('#app [data-a="ini-busca-limpar"]'), 0, "o X só com algo escrito")
        self.assertEqual(self.account("#ini-resumo"), 1)
        self.type_in("#home-q", "luz")
        self.pg.keyboard.press("Escape")
        self.wait()
        self.assertEqual(self.account("#ini-resumo"), 1)
        self.assertEqual(self.js("T.S.ui.agoraBusca"), "")

    def test_outros_anos_com_o_ano_e_os_30_mais_novos(self):
        grocery = [{"id": f"m{i}", "tipo": "despesa", "descricao": "Mercado", "valor": 100 + i, "data": f"{2025 + (i >= 20)}-{1 + i % 10:02d}-1{i % 10}",
                    "pago": True, "conta": "k-verde", "categoria": "c-mercado"} for i in range(35)]
        self.open_(base(bancos=BANKS, lancamentos=grocery))
        self.type_in("#home-q", "mercado")
        self.assertEqual(self.account("#ini-achados-lanc .entry"), 30)
        self.assertEqual(self.text("#app .home-more"), "Os 30 mais recentes de 35.")
        dates = [t.split(" · ")[0] for t in self.texts("#ini-achados-lanc .entry-t span")]
        self.assertEqual(dates[0], "19/10", "deste ano, só o dia e o mês; o mais novo primeiro")
        self.assertIn("19/10/2025", dates, "de outro ano, com o ano")


class TestNowOrder(_Order):
    def now(self, d=None, **settings):
        d = d or base(bancos=BANKS, investimentos=INVS, lancamentos=ENTRY_DATA)
        d["ajustes"].update(settings)
        self.open_(d)

    def card_list(self):
        return self.js("[...document.querySelectorAll('#app .home-c')].map(c => c.dataset.agora)")

    def test_os_mesmos_cartoes_no_calc(self):
        self.now()
        self.assertEqual(self.js("T.NOW_IDS"), list(calc.NOW_CARDS))
        for aj in ({}, {"agora_ordem": ["avisos", "x", "avisos", "fim"], "agora_ocultos": ["caixa", "y"]}, {"agora_ordem": "fim", "agora_ocultos": None}):
            self.assertEqual(self.js("T.chartsToShow({graficos_ordem: a.agora_ordem, graficos_ocultos: a.agora_ocultos}, T.NOW_IDS)", aj),
                             chosen_cards.charts_to_show({"graficos_ordem": aj.get("agora_ordem"), "graficos_ocultos": aj.get("agora_ocultos")}, calc.NOW_CARDS), aj)

    def test_o_botao_no_fim_do_agora_e_a_janela(self):
        self.now()
        self.assertEqual(self.card_list(), ["fim", "caixa", "avisos"], "a ordem de sempre (sem as Horas e sem dica hoje)")
        self.assertTrue(self.js("document.querySelector('#app').lastElementChild.matches('button.order-end')"), "o último do Agora")
        self.assertEqual(self.text("#app .order-end"), "Ordem dos cartões")
        self.order()
        self.assertEqual(self.text("#sheets .ord-note"), "A ordem do Agora e quais cartões aparecem, para todos da casa.")
        self.assertEqual(self.rows(), ["fim", "caixa", "dicas", "avisos"], "as Dicas, ligadas, aparecem na janela mesmo sem dica hoje")
        self.assertEqual(self.texts("#sheets .ord-name"), ["Fim do mês", "Caixa do mês", "Dicas de economia", "Avisos"])
        self.assertEqual(self.restore_order()[:2], [True, "Voltar à ordem de sempre"])

    def test_esconder_arrastar_e_voltar_a_ordem_de_sempre(self):
        self.now()
        self.order()
        self.click('#sheets .ord-line[data-cartao="caixa"] .sw')
        self.assertEqual(self.card_list(), ["fim", "avisos"])
        self.assertEqual(self.account("#app .cash-card"), 0)
        self.assertEqual(self.data()["ajustes"]["agora_ocultos"], ["caixa"])
        self.assertTrue(self.js("document.querySelector('#sheets .ord-line[data-cartao=\"caixa\"]').classList.contains('off')"), "apagado na janela")
        self.drag("avisos", "fim")  # para cima
        self.assertEqual(self.rows(), ["avisos", "fim", "caixa", "dicas"])
        self.assertEqual(self.card_list(), ["avisos", "fim"])
        self.assertEqual(self.data()["ajustes"]["agora_ordem"], ["horas", "avisos", "fim", "caixa", "dicas"])
        self.assertEqual(self.data()["ajustes"]["graficos_ordem"], [], "a dos Gráficos não muda")
        # o alto não muda de lugar
        top = self.js("[...document.querySelectorAll('#app .scoreboard, #home-q, #ini-resumo, #app .home-c')].map(e => e.id || e.dataset.agora || 'placar')")
        self.assertEqual(top, ["placar", "home-q", "ini-resumo", "avisos", "fim"])
        # o Voltar à ordem de sempre volta só a ordem
        self.assertFalse(self.restore_order()[0])
        self.click("#sheets .ord-back")
        self.assertEqual(self.rows(), ["fim", "caixa", "dicas", "avisos"])
        self.assertEqual(self.card_list(), ["fim", "avisos"], "o Caixa continua escondido")
        self.assertEqual((self.data()["ajustes"]["agora_ordem"], self.data()["ajustes"]["agora_ocultos"]), ([], ["caixa"]))
        self.assertTrue(self.restore_order()[0])
        self.click('#sheets .ord-line[data-cartao="caixa"] .sw')
        self.assertEqual(self.card_list(), ["fim", "caixa", "avisos"])

    def test_a_ordem_guardada_vale_ao_abrir(self):
        self.now(agora_ordem=["avisos", "caixa"], agora_ocultos=["fim"])
        self.assertEqual(self.card_list(), ["avisos", "caixa"])
        # todos escondidos: a frase e o botão para voltar
        self.now(agora_ocultos=list(calc.NOW_CARDS))
        self.assertEqual(self.card_list(), [])
        self.assertEqual(self.text("#app .empty-text"), "Todos os cartões estão escondidos. Mostre algum em Ordem dos cartões.")
        self.assertEqual(self.account("#app .order-end"), 1)


class TestNowOrderOnComputer(TestNowOrder):
    WIDTH, HEIGHT = 1280, 900

    def places(self):
        """{cartão: [esquerda, topo, largura]} dos cartões de baixo."""
        return self.js("Object.fromEntries([...document.querySelectorAll('#app .home-c')].map(c => { const r = c.getBoundingClientRect(); return [c.dataset.agora, [Math.round(r.left), Math.round(r.top), Math.round(r.width)]]; }))")

    def test_a_grade_em_linhas_de_dois(self):
        self.now()
        g = self.places()
        self.assertEqual(g["fim"][1], g["caixa"][1], "o Fim do mês e o Caixa lado a lado")
        self.assertLess(g["fim"][0], g["caixa"][0])
        heights = self.js("['fim', 'caixa'].map(k => Math.round(document.querySelector(`[data-agora=${k}] > .card`).getBoundingClientRect().height))")
        self.assertEqual(heights[0], heights[1], "os dois com a altura do maior")
        self.assertGreater(g["avisos"][1], g["fim"][1], "os Avisos embaixo")
        self.assertAlmostEqual(g["avisos"][2], g["fim"][2] * 2 + 18, delta=2, msg="os Avisos na largura toda (18 px entre as colunas)")
        # os Avisos primeiro: na largura toda em cima, e os outros dois lado a lado embaixo
        self.now(agora_ordem=["avisos"])
        g = self.places()
        self.assertLess(g["avisos"][1], g["fim"][1])
        self.assertEqual(g["fim"][1], g["caixa"][1])
        # sozinho numa linha (o Caixa entre os Avisos), na largura toda
        self.now(agora_ordem=["fim", "avisos", "caixa"])
        g = self.places()
        self.assertEqual(g["fim"][2], g["avisos"][2])
        self.assertEqual(g["caixa"][2], g["avisos"][2])
        self.assertFalse(self.js("document.documentElement.scrollWidth > innerWidth"))


if __name__ == "__main__":
    unittest.main()
