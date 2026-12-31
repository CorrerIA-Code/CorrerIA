"""A tela Gráficos do Mais.

O Filtros (o período do caixa e o De quem do patrimônio), o Resumo com um cartão por número e os gráficos do Caixa e do Investimentos, cada um num
cartão que fecha; no computador, na barra lateral acima do Relatório e em mosaico. Relógio parado em 02/11/2026; dados inventados (Ana, Beto, Carla,
Banco Azul, Banco Verde)."""
import copy
import json
import unittest
from datetime import date

from tests import house_charts
from tests.screen_base import Screen, base, BANKS, RULER, GAPS, WIDTH
from tests.test_screen_cash import wake_alarm, rec
from tests.test_screen_invest import INVS

ENTRY_LIST = [rec("l-sal", "Salário", 5000, "2026-10-05", True, categoria="c-salario", conta="k-verde"),
         wake_alarm("l-mer", "Mercado", 800, "2026-10-10", True, categoria="c-mercado"),
         wake_alarm("l-res", "Restaurante", 200, "2026-11-01", True, categoria="c-restaurantes"),
         wake_alarm("l-mer2", "Mercado", 600, "2026-11-01", True, categoria="c-mercado"),
         rec("l-sal2", "Salário", 5000, "2026-11-05", False, categoria="c-salario", conta="k-verde")]
# Primeiro os que levam a uma ação; O que mais subiu no lugar dos Gastos por categoria; sem a Divisão do patrimônio 1.174.0: o O que mais subiu em
# dois cartões, contra o mês anterior (g-subiu) e contra a média de 3 meses (g-subiu3)
IDS = ["g-resumo", "g-renda", "g-subiu", "g-subiu3", "g-sobra", "g-fluxo", "g-saldo", "g-evolucao"]


class _Charts(Screen):
    def charts(self, d=None, ui=None):
        self.open_(d or base(bancos=BANKS, investimentos=INVS, lancamentos=ENTRY_LIST), ui=ui)
        self.go_to_more("graficos")

    def ids(self):
        return self.js("[...document.querySelectorAll('#app section.card.g-sec')].map(c => c.id)")

    def numbers(self):
        return self.js("[...document.querySelectorAll('#app .g-num')].map(n => [n.querySelector('.g-num-n').textContent, n.querySelector('b').textContent, !!n.querySelector('.g-num-ic svg')])")


class TestCharts(_Charts):
    def test_no_menu_acima_do_relatorio(self):
        self.open_(base(bancos=BANKS))
        self.go_to("mais")
        rows = self.js("[...document.querySelectorAll('#app .menu-row')].map(r => r.dataset.v)")
        self.assertEqual(rows.index("graficos"), rows.index("relatorio") - 1, "logo acima do Relatório")
        self.assertEqual(self.text('#app .menu-row[data-v="graficos"] b'), "Gráficos")
        self.assertEqual(self.account('#app li.in-side > .menu-row[data-v="graficos"]'), 1, "no computador, só na barra lateral")

    def test_o_resumo_e_os_graficos(self):
        self.charts()
        self.assertEqual(self.text("#app .header h1"), "Gráficos")
        self.assertEqual(self.account("#app .header h1 .more-ic svg"), 1, "o título com o ícone")
        self.assertEqual(self.ids(), IDS)
        nums = self.numbers()
        self.assertEqual([n[0] for n in nums], ["Saldo em caixa", "Saiu em novembro", "Sobrou por mês", "Patrimônio"])
        self.assertTrue(all(n[2] for n in nums), "cada número com o ícone (o PADROES.md, «Os números do resumo»)")
        self.assertEqual(nums[1][1], "R$ 800", "os gastos do mês: o mercado e o restaurante")
        self.assertIn("19.600", nums[3][1], "Todos: os meus e os de terceiros")
        # os gráficos desenhados, sem a chave do Prever o dia a dia (uma opção, não um gráfico)
        for ch in ("#ch-flow", "#ch-balance", "#ch-evo"):
            self.assertEqual(self.account(f"#app {ch} svg"), 1, ch)
        self.assertEqual(self.account('#g-fluxo [role="switch"]'), 0)
        self.assertEqual(self.account("#g-subiu svg.g-svg rect"), 2, "o mercado subiu, o restaurante também (contra nada)")
        self.assertEqual(self.account('#app [data-a="g-subiu"], #app .g-seg'), 0, "sem a escolha")
        self.assertEqual((self.text("#g-subiu .rot-t"), self.text("#g-subiu3 .rot-t")), ("O que mais subiu no mês", "O que mais subiu em 3 meses"))
        self.assertEqual(self.account("#g-subiu3 svg.g-svg rect"), 2, "contra a média de 3 meses também")
        self.assertEqual(self.account("#g-renda svg.g-svg"), 1, "outubro e novembro")
        self.assertIn("O gráfico aparece depois de 2 meses fechados.", self.text("#g-sobra .g-no-data"), "um mês fechado só: o aviso, não um gráfico")
        self.assertEqual(self.account("#app .uplink"), 1, "o ‹ Mais no celular")

    def test_o_filtro_de_quem_vale_no_patrimonio(self):
        # o banco escolhido no Filtros do Investimentos não vale aqui (esta tela não o mostra) e continua lá
        self.charts(ui={"banco": "b-azul"})
        self.assertEqual(self.text("#app .g-filters .grouping-l"), "Filtros")
        self.assertIn("19.600", self.numbers()[3][1])
        self.click('#app .g-filters [data-a="filtro"][data-v="meus"]')
        self.assertEqual(self.numbers()[3][:2], ["Patrimônio", "R$ 17.300"])
        self.click('#app .g-filters [data-a="filtro"][data-v="terc"]')
        self.assertEqual(self.numbers()[3][:2], ["De terceiros", "R$ 2.300"])
        self.assertEqual(self.js("T.S.ui.banco"), "b-azul", "o banco do Investimentos fica como estava")
        self.click('#filters-graficos')  # fechado, o escolhido ao lado
        self.assertEqual(self.text("#app .g-filters .grouping-val"), "· Meio a meio · De terceiros")
        self.click('#filters-graficos')
        self.click('#app .g-filters [data-a="filtro"][data-v="todos"]')

    def test_trocar_o_periodo_nao_pisca(self):
        """O PADROES.md, «Trocar o filtro não pisca»: aqui a tela toda sai de uma vez, sem esperar o servidor; no mesmo
        instante do toque, o gráfico novo já está desenhado e a tela não sobe."""
        self.charts()
        self.pg.mouse.wheel(0, 300)
        self.wait()
        before = self.js("[scrollY, document.querySelectorAll('#ch-flow svg rect, #ch-flow svg path').length]")
        after = self.js("""(() => {
          document.querySelector('#app .g-filters [data-a="cx-periodo"][data-v="passado"]').click();
          return [scrollY, !!document.querySelector('#ch-flow svg'), T.S.ui.cxPeriodo, !!document.querySelector('#app [aria-busy="true"]')];
        })()""")
        self.assertEqual(after[1:], [True, "passado", False], "desenhado no mesmo toque, sem esqueleto")
        self.assertEqual(after[0], before[0], "a tela fica onde estava")
        self.click('#app .g-filters [data-a="cx-periodo"][data-v="meio"]')

    def test_abrir_tudo_e_fechar_tudo(self):
        self.charts()
        dt = "#app .g-fold-all > .fold-all-button"
        self.pg.wait_for_function("() => { const b = document.querySelector('#app .g-fold-all > .fold-all-button'); return b && !b.hidden; }")
        self.assertEqual(self.text(dt), "Fechar tudo")
        # A linha antes do Filtros
        self.assertTrue(self.js("document.querySelector('#app .g-fold-all').compareDocumentPosition(document.querySelector('#app .g-filters')) & Node.DOCUMENT_POSITION_FOLLOWING"),
                        "o Abrir tudo acima do Filtros")
        self.click(dt)
        self.assertEqual(self.js("[...document.querySelectorAll('#app .card.g-sec')].map(c => c.classList.contains('folded'))"), [True] * len(IDS))
        self.click(dt)
        self.assertEqual(self.js("[...document.querySelectorAll('#app .card.g-sec.folded')].length"), 0)
        self.assertEqual(self.account("#app #ch-flow svg"), 1, "aberto de novo, o gráfico desenhado")

    def test_sem_dados(self):
        self.charts(base())
        self.assertIn("Os gráficos aparecem", self.text("#app .empty-text"))
        self.assertEqual([t.strip() for t in self.texts("#app .empty-text .btn.new-button")], ["Adicionar"], "1.195.0: e o botão que resolve")
        self.assertEqual(self.ids(), [])

    def test_so_o_caixa_ou_so_os_investimentos(self):
        self.charts(base(bancos=BANKS, lancamentos=ENTRY_LIST))
        self.assertEqual(self.ids(), ["g-resumo", "g-renda", "g-subiu", "g-subiu3", "g-sobra", "g-fluxo", "g-saldo"])
        self.assertEqual(self.account('#app .g-filters [data-a="filtro"]'), 0, "sem investimentos, sem o De quem")
        self.charts(base(bancos=BANKS, investimentos=INVS))
        self.assertEqual(self.ids(), ["g-resumo", "g-evolucao"])
        self.assertEqual(self.account('#app .g-filters [data-a="cx-periodo"]'), 0, "sem o caixa, sem o período")
        self.assertEqual([n[0] for n in self.numbers()], ["Patrimônio"])

    def test_pelo_caminho(self):
        # o /graficos (o new-tab.js e os links /app/<slug>/graficos) abre a tela
        self.open_(base(bancos=BANKS, lancamentos=ENTRY_LIST))
        self.js("(T.HA_ROUTE = '/graficos', T.goToHARoute(), true)")
        self.wait()
        self.assertEqual(self.js("[T.S.ui.tab, T.S.ui.maisTela]"), ["mais", "graficos"])
        self.assertEqual(self.text("#app .header h1"), "Gráficos")


def home(settings=None):
    d = base(**copy.deepcopy(house_charts.all_lists()))
    d["ajustes"].update(house_charts.SETTINGS, **(settings or {}))
    return d


class TestChartsThatLeadToAction(_Charts):
    """As mesmas contas do graficos.py (o Relatório › Gráficos e a ferramenta indicadores do CorrerIA)."""

    def test_o_espelho_do_graficos_py(self):
        from services import charts_gerencia as charts
        self.use(home())
        d = self.js("T.S.d")
        for js, day in (("T.chartsData(new Date(2026, 11, 13))", date(2026, 12, 13)), ("T.chartsData()", date(2026, 11, 2))):
            self.assertEqual(self.js(js), json.loads(json.dumps(charts.data(d, day))), js)
        other = {**home(), "ajustes": {**home().get("ajustes", {}), "renda_max": 30, "cartao_max": 40, "sobra_de": 5, "sobra_ate": 35, "subiu_reais": 500, "subiu_pct": 50}}
        self.use(other)
        other = self.js("T.S.d")
        self.assertEqual(self.js("T.chartsData()"), json.loads(json.dumps(charts.data(other, date(2026, 11, 2)))), "com as linhas que a casa escolheu")
        self.use(home())
        self.assertEqual(self.js("T.expensesCategories('2026-12', 13)"), charts.calc.expenses_categories(d, "2026-12", 13))
        # E o fixo que o dia útil leva para o mês vizinho
        d2 = home()
        d2["recorrencias"] += [{"id": "fv1", "tipo": "despesa", "descricao": "Aluguel", "valor": 1000, "dia": 31, "inicio": "2026-10", "fds": "seg"},
                               {"id": "fv2", "tipo": "despesa", "descricao": "Internet", "valor": 100, "dia": 1, "inicio": "2026-10", "fds": "sex"}]
        self.use(d2)
        d2 = self.js("T.S.d")
        for ym in ("2026-10", "2026-11", "2026-12", "2027-01"):
            self.assertEqual(self.js(f"T.expensesCategories('{ym}')"), charts.calc.expenses_categories(d2, ym), ym)
        self.assertGreaterEqual(charts.calc.expenses_categories(d2, "2026-11").get("", 0), 2000, "o de 31/10, no dia 3, e o de novembro")
        g = charts.data(d, date(2026, 12, 13))
        self.assertEqual(self.js("[T.incomeText(a.renda), T.leftoverText(a.sobra), T.hoursTextG(a.horas), T.cardText(a.cartoes), T.roseText(a.subiu)]", g),
                         [charts.income_text(g["renda"]), charts.leftover_text(g["sobra"]), charts.hours_text(g["horas"]),
                          charts.card_text(g["cartoes"]), charts.rose_text(g["subiu"])])
        self.assertEqual(self.js("['Supermercado X', 'Drogaria', 'Auto Posto', 'Lazer'].map(T.indicatorByName)"), ["mercado", "farmacia", "combustivel", ""])

    def test_o_espelho_nos_casos_de_borda(self):
        """O mesmo espelho com os casos de borda (home_charts.bordas), também na tela em 13/12."""
        from services import charts_gerencia as charts
        d0 = base(**copy.deepcopy(house_charts.borders()))
        d0["ajustes"].update(house_charts.SETTINGS)
        self.addCleanup(lambda: self.pg.clock.set_fixed_time("2026-11-02T10:00:00-03:00"))
        self.pg.clock.set_fixed_time("2026-12-13T10:00:00-03:00")
        self.charts(d0)
        d = self.js("T.S.d")
        for js, day in (("T.chartsData(new Date(2026, 11, 13))", date(2026, 12, 13)), ("T.chartsData(new Date(2026, 10, 2))", date(2026, 11, 2))):
            self.assertEqual(self.js(js), json.loads(json.dumps(charts.data(d, day))), js)
        g = charts.data(d, date(2026, 12, 13))
        texts = [charts.income_text(g["renda"]), charts.leftover_text(g["sobra"]), charts.hours_text(g["horas"]),
                  charts.card_text(g["cartoes"]), charts.rose_text(g["subiu"])]
        self.assertEqual(self.js("[T.incomeText(a.renda), T.leftoverText(a.sobra), T.hoursTextG(a.horas), T.cardText(a.cartoes), T.roseText(a.subiu)]", g), texts)
        self.assertIn("passou de 70% da renda", texts[0])
        self.assertIn("Novembro fechou no vermelho", texts[1])
        self.assertIn("acima da estimativa", texts[2])
        names = [x["nome"] for x in g["subiu"]["itens"]]
        self.assertEqual((names.count("Lazer"), "Sem categoria" in names), (2, True))
        self.assertEqual([c["pct"] for c in g["cartoes"]["cartoes"] if c["id"] == "k-mar"], [None])
        # na tela: a renda e o mês no vermelho, o cartão sem limite e o ranking cortado em 8
        self.assertEqual(self.js("['renda', 'sobra', 'horas'].map(k => document.querySelector('#g-' + k + ' .rot-ic').className)"),
                         ["rot-ic missing", "rot-ic missing", "rot-ic bom"], "as horas acima da estimativa: o salário vem maior")
        self.assertIn("Sem limite cadastrado", self.text("#g-cartoes"))
        self.assertLessEqual(self.js("document.querySelectorAll('#g-subiu svg text').length"), 2 * 8 + 1)

    def test_os_cartoes_com_o_sinal(self):
        self.charts(home())
        self.assertEqual(self.ids(), ["g-resumo", "g-renda", "g-subiu", "g-subiu3", "g-sobra", "g-horas", "g-cartoes", "g-fluxo", "g-saldo"])
        self.assertEqual(self.js("['renda', 'subiu', 'sobra', 'horas', 'cartoes'].map(k => document.querySelector('#g-' + k + ' .rot-ic').className)"),
                         ["rot-ic ", "rot-ic bom", "rot-ic bom", "rot-ic ", "rot-ic missing"],
                         "em 02/11: nada subiu, sobrou 3 meses seguidos, as horas ainda pela estimativa, o cartão passou de 70%")
        self.assertIn("pelo menos R$\u00a020 e 10%.", self._raw("document.querySelector('#g-subiu .note-text').textContent"), "num mês de nome curto, o R$ ficava no fim da linha e o 20 na outra")
        self.assertIn("passou de 70%", self.text("#g-cartoes .g-txt.ruim"))
        self.assertEqual(self.account("#g-renda svg.g-svg"), 1)
        self.assertEqual(self.account("#g-cartoes svg.g-svg"), 2, "sem 2 meses de uso, só o anel e as faturas")
        self.assertNotIn("aparece depois de 2 meses", self.text("#g-cartoes"), "1.192.0: sem a frase repetida em cada cartão")
        self.js("(T.S.usoCartoes = { meses: { '2026-10': { 'k-lua': 60 }, '2026-11': { 'k-lua': 80 } } }, T.render(), true)")
        self.wait()
        self.assertEqual(self.account("#g-cartoes svg.g-svg"), 3, "o anel, as faturas e o uso mês a mês")
        # O que mais subiu: um cartão contra o mês anterior, outro contra a média de 3 meses
        self.assertIn("contra o mês anterior até o mesmo dia", self.text("#g-subiu .note-text"))
        self.assertIn("a média dos 3 meses antes", self.text("#g-subiu3 .note-text"))

    def test_a_categoria_no_correria(self):
        d = home({"correria": True})
        self.open_(d)
        self.js("(T.openCategory('c-saude'), true)")
        self.wait()
        self.assertEqual(self.js("[...document.querySelectorAll('#sheets [data-a=\"cat-ind\"]')].map(b => b.textContent)"),
                         ["Automático", "Mercado", "Farmácia", "Combustível", "Nenhum"])
        self.assertEqual(self.account('#sheets [data-a="cat-ind"] svg'), 5, "1.173.2: cada uma com o ícone")
        self.click('#sheets [data-a="cat-ind"][data-v="farmacia"]')
        self.click('#sheets [data-a="cat-salvar"]')
        self.assertEqual(self.js("T.S.d.categorias.find(c => c.id === 'c-saude').indicador"), "farmacia")
        self.js("(T.openCategory('c-mercado'), true)")
        self.wait()
        self.assertEqual(self.text('#sheets [data-a="cat-ind"][data-v=""]'), "Automático (Mercado)", "pelo nome")
        self.js("T.closeSheet(true)")
        self.open_(home())
        self.js("(T.openCategory('c-saude'), true)")
        self.wait()
        self.assertEqual(self.account('#sheets [data-a="cat-ind"]'), 0, "sem o CorrerIA ligado, o campo não aparece")
        self.js("T.closeSheet(true)")


class TestSignedBalanceAndNetWorth(_Charts):
    """O Saldo em caixa (nos Gráficos e no Caixa › Fluxo) e a Evolução do patrimônio com o sinal e a frase: o month_cash e o net_worth_change do
    graficos.py."""

    def test_o_espelho_do_caixa_do_mes(self):
        from services import charts_gerencia as charts
        self.use(home())
        d = self.js("T.S.d")
        for day in (date(2026, 12, 13), date(2026, 11, 2), date(2026, 12, 31)):
            self.assertEqual(self.js(f"T.monthCash(new Date({day.year}, {day.month - 1}, {day.day}))"), charts.month_cash(d, day), day)
        x = home()
        x["lancamentos"] += [house_charts.l("big", "despesa", "Reforma da casa", 15000, "2026-12-20", "c-moradia", paid=False),
                             house_charts.l("ant", "receita", "Reembolso", 100, "2026-12-19", "c-salario")]
        for aj in ({}, {"mes_fecha": "dia", "mes_dia": 15}):
            x["ajustes"].update(aj)
            self.use(x)
            d = self.js("T.S.d")
            c = self.js("T.monthCash(new Date(2026, 11, 13))")
            self.assertEqual(c, charts.month_cash(d, date(2026, 12, 13)), aj)
        self.assertEqual(c["sinal"], "bom", "o mês do caixa acaba em 15/12: a reforma fica para o outro")
        self.use(dict(x, ajustes=home()["ajustes"]))
        self.assertEqual(self.js("T.monthCash(new Date(2026, 11, 13)).texto"), "O caixa fica negativo em 20/12")
        # a conta aberta há mais de dois meses também conta, aqui e no servidor
        x = home()
        self.use(x)
        end = self.js("T.monthCash(new Date(2026, 11, 13)).fim")
        x["lancamentos"].append(house_charts.l("velha", "despesa", "Reforma do muro", 2000, "2026-06-10", "c-moradia", paid=False))
        self.use(x)
        c = self.js("T.monthCash(new Date(2026, 11, 13))")
        self.assertEqual((round(end - c["fim"], 2), c), (2000, charts.month_cash(self.js("T.S.d"), date(2026, 12, 13))))

    def test_o_espelho_da_variacao_do_patrimonio(self):
        from services import charts_gerencia as charts
        self.use(home())
        cases = [[{"d": "2025-11-20", "meu": 9500}, {"d": "2025-12-13", "meu": 10000, "total": 12000, "terceiros": 2000},
                  {"d": "2026-06-01", "meu": 9800}, {"d": "2026-12-13", "meu": 9000, "total": 12600, "terceiros": 3600}, {"d": "lixo"}, "lixo"],
                 [{"d": "2026-01-10", "total": 500}, {"d": "2026-12-13", "total": 500}],
                 [{"d": "2026-12-13", "meu": 7}, {"d": "2026-02-28", "meu": 3}],
                 [], [{"d": "2026-12-01", "meu": 1}, {"d": "2026-12-13", "meu": 2}], [{"d": "2026-01-01", "meu": 0}, {"d": "2026-12-13", "meu": 2}]]
        for h in cases:
            self.js("(T.S.d.historico = a, true)", h)
            for field in ("meu", "total", "terceiros"):
                self.assertEqual(self.js(f"T.netWorthChange('{field}')"), charts.net_worth_change({"historico": h}, field), (h, field))

    def test_na_tela(self):
        from services import charts_gerencia as charts
        d = base(bancos=BANKS, investimentos=INVS, lancamentos=ENTRY_LIST)
        d["historico"] = [{"d": "2025-10-30", "total": 18000, "meu": 16000, "terceiros": 2000},
                          {"d": "2026-11-01", "total": 19000, "meu": 16800, "terceiros": 2200}]
        self.charts(d)
        self.assertEqual(self.js("document.querySelector('#g-saldo .rot-ic').className"), "rot-ic bom")
        self.assertEqual(self.text("#g-saldo .g-txt.bom"), "O caixa fecha o mês positivo")
        hist = {"historico": self.js("T.S.d.historico")}
        v = charts.net_worth_change(hist, "total")
        self.assertTrue(v["texto"].startswith("Subiu"), v)
        self.assertEqual(self.text("#g-evolucao .g-txt.bom"), v["texto"], "Todos: o total")
        self.assertEqual(self.js("document.querySelector('#g-evolucao .rot-ic').className"), "rot-ic bom")
        self.click('#app .g-filters [data-a="filtro"][data-v="terc"]')
        self.assertEqual(self.text("#g-evolucao .g-txt"), charts.net_worth_change(hist, "terceiros")["texto"], "De terceiros")
        self.click('#app .g-filters [data-a="filtro"][data-v="todos"]')
        # uma conta grande no dia 20: o caixa fica negativo, nos Gráficos e no Caixa › Fluxo
        d["lancamentos"] = ENTRY_LIST + [wake_alarm("l-big", "Reforma", 20000, "2026-11-20", False, categoria="c-mercado")]
        d["historico"] = []
        self.charts(d)
        self.assertEqual(self.js("document.querySelector('#g-saldo .rot-ic').className"), "rot-ic missing")
        self.assertEqual(self.text("#g-saldo .g-txt.ruim"), "O caixa fica negativo em 20/11")
        self.assertEqual(self.account("#g-evolucao .g-txt"), 0, "sem histórico, sem a frase")
        self.assertEqual(self.js("document.querySelector('#g-evolucao .rot-ic').className"), "rot-ic ")
        self.open_(d, ui={"tab": "caixa", "cxModo": "fluxo", "cxPeriodo": "meio"})
        self.assertEqual(self.js("document.querySelector('#cx-saldo-caixa .rot-ic').className"), "rot-ic missing")
        self.assertEqual(self.text("#cx-saldo-caixa .g-txt.ruim"), "O caixa fica negativo em 20/11")

    def test_o_caixa_negativo_no_agora_e_no_resumo_e_a_frase_no_investimentos(self):
        """O caixa que fica negativo aparece também no Agora (uma linha no Fim do mês) e no Resumo dos Gráficos (no Saldo em caixa), com a frase e a
        cor do sinal; a frase da Evolução do patrimônio, a mesma dos Gráficos, no Investimentos."""
        from services import charts_gerencia as charts
        d = base(bancos=BANKS, investimentos=INVS, lancamentos=ENTRY_LIST)
        d["historico"] = [{"d": "2025-10-30", "total": 18000, "meu": 16000, "terceiros": 2000},
                          {"d": "2026-11-01", "total": 19000, "meu": 16800, "terceiros": 2200}]
        self.charts(d)
        hist = {"historico": self.js("T.S.d.historico")}  # com o ponto de hoje
        self.assertEqual(self.account("#g-resumo .g-num-neg"), 0, "o caixa fecha o mês positivo: nenhuma linha")
        self.go_to("inicio")
        self.assertEqual(self.account("#fim-mes"), 1)
        self.assertEqual(self.account("#fim-mes .end-neg"), 0)
        # a frase da Evolução no Investimentos: a mesma dos Gráficos, pelo De quem, com o sinal no ícone
        self.go_to("investimentos")
        self.assertEqual(self.text("#inv-evolucao .g-txt.bom"), charts.net_worth_change(hist, "total")["texto"])
        self.assertEqual(self.js("document.querySelector('#inv-evolucao .rot-ic').className"), "rot-ic bom")
        for filter_sel, field in (("meus", "meu"), ("terc", "terceiros")):
            self.js(f"(T.S.ui.filtro = '{filter_sel}', T.render(), true)")
            self.assertEqual(self.text("#inv-evolucao .g-txt"), charts.net_worth_change(hist, field)["texto"], filter_sel)
        self.go_to_more("graficos")
        self.assertEqual(self.text("#g-evolucao .g-txt"), charts.net_worth_change(hist, "terceiros")["texto"], "o mesmo De quem")
        self.js("(T.S.ui.filtro = 'todos', T.S.ui.banco = T.S.d.investimentos[0].banco || '-', T.S.ui.tab = 'investimentos', T.render(), true)")
        self.wait()
        self.assertEqual(self.account("#inv-evolucao .g-txt"), 0, "com um banco no Filtros, nenhuma: o histórico é de todos")
        self.assertEqual(self.js("document.querySelector('#inv-evolucao .rot-ic').className"), "rot-ic ")
        # uma conta grande no dia 20: o caixa fica negativo
        d["lancamentos"] = ENTRY_LIST + [wake_alarm("l-big", "Reforma", 20000, "2026-11-20", False, categoria="c-mercado")]
        d["historico"] = []
        self.charts(d)
        self.assertEqual(self.text("#g-resumo .g-num-neg.ruim"), "O caixa fica negativo em 20/11")
        color = self.js("getComputedStyle(document.querySelector('#g-saldo .g-txt.ruim')).color")
        self.assertEqual(self.js("getComputedStyle(document.querySelector('#g-resumo .g-num-neg')).color"), color, "a mesma cor do sinal")
        self.go_to("inicio")
        self.assertEqual(self.text("#fim-mes .end-neg.ruim"), "O caixa fica negativo em 20/11")
        inks = self.js("""(() => { const card = document.querySelector('#fim-mes'), i = document.createElement('i'); i.style.color = 'var(--danger-ink)'; card.append(i);
          const ink = getComputedStyle(i).color; i.remove(); return [getComputedStyle(card.querySelector('.end-neg')).color, ink]; })()""")
        self.assertEqual(inks[0], inks[1], "em cima do vermelho clarinho, o vermelho das letras")
        self.assertEqual(self.account("#fim-mes .end-neg svg"), 1, "com o ícone de alerta")
        self.go_to("investimentos")
        self.assertEqual(self.account("#inv-evolucao .g-txt"), 0, "sem histórico, sem a frase")
        # o caixa já negativo hoje (um saldo de abertura negativo): a frase do dia de hoje
        d["lancamentos"] = ENTRY_LIST + [wake_alarm("l-ant", "Conserto", 30000, "2026-10-20", True, categoria="c-mercado")]
        self.open_(d)
        self.assertEqual(self.text("#fim-mes .end-neg.ruim"), "O caixa fica negativo em 02/11")
        self.assertFalse(self.js("document.documentElement.scrollWidth > innerWidth"), "nada sai da tela")


class TestStandardFilters(_Charts):
    """Cada grupo com o nome de um campo (o ícone e o nome, como o Vários de uma vez), o Período com os mesmos botões do De quem (o ícone ao lado do
    nome, a mesma altura e a mesma letra) e, aberto, o mesmo vão do último botão até a borda de baixo que dos lados."""
    FIL = "#app .g-filters"

    def filters(self):
        return self.js("""(() => {
          const card = document.querySelector('#app .g-filters'), cs = getComputedStyle(card), rc = card.getBoundingClientRect();
          const p = document.createElement('div'); p.className = 'benefit-batch'; p.innerHTML = '<div class="lbl">x</div>'; document.querySelector('#app').append(p);
          const est = e => (s => [s.display, s.alignItems, s.gap, s.font, s.color, s.marginBottom, s.textTransform, s.letterSpacing])(getComputedStyle(e));
          const padrao = est(p.firstChild); p.remove();
          const tits = [...card.querySelectorAll('.g-filter-g > .lbl')];
          const bts = [...card.querySelectorAll('[data-a="cx-periodo"], [data-a="filtro"]')];
          const linha = b => { const s = b.querySelector('svg').getBoundingClientRect(), r = b.getBoundingClientRect(), t = document.createRange(); t.selectNodeContents([...b.childNodes].filter(n => n.nodeType !== 8).pop());
            const tr = t.getBoundingClientRect(); return Math.abs((s.top + s.bottom) / 2 - (tr.top + tr.bottom) / 2) < 3 && s.right <= tr.left + 1; };
          const ult = bts[bts.length - 1].getBoundingClientRect();
          return { titulos: tits.map(t => t.textContent.trim()), icones: tits.map(t => t.querySelectorAll('svg').length),
            mesmoEstilo: tits.map(t => JSON.stringify(est(t)) === JSON.stringify(padrao)),
            aoLado: bts.map(linha), alturas: [...new Set(bts.map(b => Math.round(b.getBoundingClientRect().height)))],
            letras: [...new Set(bts.filter(b => !b.classList.contains('on')).map(b => getComputedStyle(b).font))].length,
            vaoEmbaixo: Math.round(rc.bottom - parseFloat(cs.borderBottomWidth) - ult.bottom), lado: parseFloat(cs.paddingLeft),
            dentro: bts.every(b => { const r = b.getBoundingClientRect(); return r.left >= rc.left && r.right <= rc.right; }),
            semIcone: card.querySelectorAll('.choice-no-ic').length, largura: document.documentElement.scrollWidth <= innerWidth }; })()""")

    def test_os_nomes_e_os_botoes_no_padrao(self):
        self.charts()
        f = self.filters()
        self.assertEqual(f["titulos"], ["Período do caixa", "De quem"], "o nome como se fala, sem as maiúsculas")
        self.assertEqual(f["icones"], [1, 1], "cada um com o seu ícone")
        self.assertEqual(f["mesmoEstilo"], [True, True], "a letra, a cor e o vão do nome de um campo (o Vários de uma vez)")
        self.assertEqual(f["aoLado"], [True] * 7, "o ícone ao lado do nome, nos dois grupos")
        self.assertEqual(len(f["alturas"]), 1, f"a mesma altura: {f['alturas']}")
        self.assertEqual(f["letras"], 1, "a mesma letra")
        self.assertEqual(f["vaoEmbaixo"], f["lado"], "do último botão até a borda de baixo, o vão dos lados")
        self.assertEqual((f["dentro"], f["semIcone"], f["largura"]), (True, 0, True), "nada sai do cartão nem da tela; nenhum perde o ícone")
        per = self.js("[...document.querySelectorAll('#app .g-filters [data-a=\"cx-periodo\"]')].map(b => (r => [Math.round(r.left), Math.round(r.top)])(b.getBoundingClientRect()))")
        self.assertEqual((len({x for x, _ in per}), len({y for _, y in per})), (2, 2), "no celular, dois por linha")
        self.assertEqual(self.texts('#app .g-filters [data-a="cx-periodo"]'), ["Último ano", "Meio a meio", "Próximo ano", "Outro"])
        self.click('#app .g-filters [data-a="cx-periodo"][data-v="futuro"]')
        self.assertEqual(self.texts('#app .g-filters [data-a="cx-periodo"].on'), ["Próximo ano"], "o escolhido marcado, como no De quem")
        self.click('#app .g-filters [data-a="cx-periodo"][data-v="meio"]')
        self.measurements()
        self.photo("gerencia-graficos-filtros-390.png")
        self.pg.set_viewport_size({"width": 320, "height": 844})  # 320 px: nada passa da largura, nenhum botão corta
        self.addCleanup(lambda: self.pg.set_viewport_size({"width": self.WIDTH, "height": self.HEIGHT}))
        self.pg.wait_for_timeout(300)  # os gráficos se redesenham 150 ms depois de a janela mudar
        self.wait()
        self.assertEqual(self.js(WIDTH), {"passa": False, "fora": [], "cortados": []})
        self.assertEqual(self.js(GAPS % ("#app .g-filters", ".g-filter-g > .lbl", ".g-filter-g > .seg"))["titulo"], 8)

    def measurements(self):
        """A régua da skill padroes-tela: o botão de escolha (500 14px/1.2, borda 1.5px, cantos 12, 50 px, ícone de 17 px ao
        lado, 6 px de vão), o Período igual ao De quem, e os vãos do cartão: 8 px do nome aos botões, embaixo igual em cima."""
        self.assertEqual(self.js(RULER % ('#app .g-filter-g [data-a="cx-periodo"]:not(.on)', '#app .g-filter-g [data-a="filtro"]:not(.on)')), [], "o Período com os botões do De quem")
        # a borda de 1.5px vira pixels inteiros da tela (num computador com 1 pixel por ponto, 1px)
        b = self.js("""(b => (s => [s.fontSize, s.fontWeight, s.lineHeight, parseFloat(s.borderTopWidth) === Math.floor(1.5 * devicePixelRatio) / devicePixelRatio ? '1.5px' : s.borderTopWidth, s.borderTopLeftRadius, s.columnGap, s.flexDirection,
          Math.round(b.getBoundingClientRect().height), Math.round(b.querySelector('svg').getBoundingClientRect().width)])(getComputedStyle(b)))
          (document.querySelector('#app .g-filter-g [data-a="filtro"]:not(.on)'))""")
        self.assertEqual(b, ["14px", "500", "16.8px", "1.5px", "12px", "6px", "row", 50, 17], "o botão de escolha da tabela")
        self.assertEqual(self.js("""getComputedStyle(document.querySelector('#app .g-filter-g [data-a="filtro"].on')).fontWeight"""), "600", "o marcado em 600")
        self.assertTrue(self.js("getComputedStyle(document.querySelector('#app .g-filter-g > .lbl > svg')).color === getComputedStyle(document.querySelector('#app .grouping-l > svg')).color"),
                        "o ícone do nome na cor do app, como o do Filtros")
        v = self.js(GAPS % ("#app .g-filters", ".g-filter-g > .lbl", ".g-filter-g > .seg"))
        self.assertEqual(v["titulo"], 8, f"do nome aos botões: {v}")
        # em cima, o que se vê é o ícone e o nome da linha do Filtros (um botão sem borda de 40 px, que o VAOS conta inteiro)
        upward = self.js("(c => Math.round(c.querySelector('.grouping-l > svg').getBoundingClientRect().top - c.getBoundingClientRect().top))(document.querySelector('#app .g-filters'))")
        self.assertLessEqual(abs(upward - v["baixo"]), 2, f"o respiro de baixo igual ao de cima: {upward} em cima, {v}")

    def photo(self, name):
        import os
        import tempfile
        self.pg.locator(self.FIL).screenshot(path=os.path.join(os.environ.get("GERENCIA_SHOTS") or tempfile.gettempdir(), name))


class TestStandardFiltersComputer(TestStandardFilters):
    WIDTH, HEIGHT = 1280, 900

    def charts(self, d=None, ui=None):
        self.open_(d or base(bancos=BANKS, investimentos=INVS, lancamentos=ENTRY_LIST), ui=ui)
        self.click('#sidebar .side-link[data-v="graficos"]')  # no computador, pela barra lateral

    def test_os_nomes_e_os_botoes_no_padrao(self):
        self.charts()
        f = self.filters()
        self.assertEqual((f["mesmoEstilo"], f["aoLado"], len(f["alturas"]), f["vaoEmbaixo"] == f["lado"], f["dentro"], f["largura"]),
                         ([True, True], [True] * 7, 1, True, True, True))
        per = self.js("[...document.querySelectorAll('#app .g-filters [data-a=\"cx-periodo\"]')].map(b => Math.round(b.getBoundingClientRect().top))")
        self.assertEqual(len(set(per)), 1, "no computador, os quatro numa linha")
        self.measurements()
        self.photo("gerencia-graficos-filtros-1280.png")


class TestComputerCharts(_Charts):
    WIDTH, HEIGHT = 1280, 900

    def test_na_barra_lateral_acima_do_relatorio_e_em_linhas_de_dois(self):
        self.open_(base(bancos=BANKS, investimentos=INVS, lancamentos=ENTRY_LIST))
        names = self.js("[...document.querySelectorAll('#sidebar .side-nav .side-link span:first-of-type')].map(s => s.textContent)")
        self.assertEqual(names, ["Agora", "Caixa", "Investimentos", "Gráficos", "Relatório", "Mais"])
        self.click('#sidebar .side-link[data-v="graficos"]')
        self.assertEqual(self.js("[T.S.ui.tab, T.S.ui.maisTela]"), ["mais", "graficos"])
        self.assertEqual(self.js("[...document.querySelectorAll('#sidebar [aria-current=\"page\"]')].map(e => e.textContent.trim())"), ["Gráficos"])
        self.assertEqual(self.js("getComputedStyle(document.querySelector('#app .uplink')).display"), "none", "sem o ‹ Mais: veio da barra lateral")
        self.assertEqual(self.js("document.querySelector('#sidebar .side-link[data-v=\"graficos\"]').dataset.caminho"), "/graficos")
        # Em linhas de dois, como o .g-grid do ResolvIA: os dois de uma linha começam e acabam juntos (a altura do maior)
        self.assertEqual(self.account("#app .g-mosaic"), 0, "sem o mosaico")
        speakers = self.js("[...document.querySelectorAll('#app .g-pairs.g-cards > .card')].map(c => (r => [Math.round(r.left), Math.round(r.top), Math.round(r.bottom)])(c.getBoundingClientRect()))")
        self.assertEqual(len({x for x, _, _ in speakers}), 2, speakers)
        for a, b in zip(speakers[0::2], speakers[1::2]):
            self.assertEqual((a[1], a[2]), (b[1], b[2]), f"a linha alinhada: {a} {b}")
            self.assertLess(a[0], b[0])
        # no Mais, a linha dos Gráficos não aparece (já está na barra)
        self.click('#sidebar [data-a="tab"][data-v="mais"]')
        self.assertFalse(self.pg.locator('#app .menu-row[data-v="graficos"]').is_visible())


OUTSIDE_DRAWINGS = """() => { const out = [];
  for (const s of document.querySelectorAll('#app svg.g-svg:not(.g-ring), #app .chart svg')) {
    const c = s.getBoundingClientRect(), nome = s.getAttribute('aria-label') || s.parentElement.id;
    if (!c.width) continue;
    const vb = s.viewBox.baseVal, larg = s.parentElement.clientWidth;  // o clientWidth, sem o zoom da tela bem larga
    if (vb && vb.width && Math.abs(larg / vb.width - 1) > 0.02) out.push([nome, 'esticado', larg, vb.width]);
    const ts = [...s.querySelectorAll('text')].map(t => ({ t: t.textContent, r: t.getBoundingClientRect(), px: parseFloat(getComputedStyle(t).fontSize), a: getComputedStyle(t).textAnchor }));
    for (const t of ts) {
      if (t.px < 12) out.push([nome, t.t, 'letra ' + t.px]);
      if (t.r.left < c.left - 1.5 || t.r.right > c.right + 8) out.push([nome, t.t, 'fora', Math.round(t.r.left - c.left), Math.round(t.r.right - c.right)]);
    }
    for (const a of ts) for (const b of ts) {
      if (a === b || !a.t || !b.t) continue;
      const x = Math.min(a.r.right, b.r.right) - Math.max(a.r.left, b.r.left), y = Math.min(a.r.bottom, b.r.bottom) - Math.max(a.r.top, b.r.top);
      if (x > 1 && y > 5) out.push([nome, a.t, 'em cima de', b.t]);
    }
  }
  return out.slice(0, 20); }"""


class TestChartsRightSize1192(_Charts):
    """Cada gráfico na largura do cartão, com a letra de 12 px, a escala inteira e nada em cima de nada."""

    def rich_home(self):
        d = json.loads(json.dumps(home()))
        for x in d["lancamentos"] + d["recorrencias"]:
            x["valor"] = round(x["valor"] * 31, 2)
        for b in d["bancos"]:
            for c in b.get("contas") or []:
                if c.get("limite"):
                    c["limite"] = c["limite"] * 31
        d["investimentos"] = [dict(i, valor=i["valor"] * 40) for i in INVS]
        return d

    def test_em_cada_largura(self):
        self.addCleanup(lambda: self.pg.set_viewport_size({"width": 390, "height": 844}))
        for home_, name in ((home(), "comum"), (self.rich_home(), "valores grandes")):
            self.charts(home_)
            self.js("(T.S.usoCartoes = { meses: { '2026-09': { 'k-lua': 60 }, '2026-10': { 'k-lua': 60 }, '2026-11': { 'k-lua': 80 } } }, T.render(), true)")
            for w in (320, 390, 768, 1000, 1280, 1920):
                self.pg.set_viewport_size({"width": w, "height": 900})
                self.pg.wait_for_timeout(260)
                with self.subTest(casa=name, largura=w):
                    self.assertGreater(self.account("#app svg.g-svg"), 5)
                    if w == 1280:  # GE-T32: cabem todos, como no Fluxo ao lado (antes, o Saldo pulava um sim, um não)
                        self.assertEqual(self.account("#ch-balance svg text.eixo-x, #ch-balance svg text[text-anchor=\"middle\"]"), self.js("T.flowSeries().length"))
                    self.assertEqual(self.pg.evaluate(OUTSIDE_DRAWINGS), [])
            self.pg.set_viewport_size({"width": 390, "height": 844})

    def test_os_mesmos_numeros_nos_dois_lados(self):
        """A escala e o número curto do app.js e do graficos.py (a tela e o relatório)."""
        from services import calc
        from services import charts_gerencia as charts
        self.charts()
        axes = [(v, st) for st in (0.5, 1, 2.5, 5, 25, 250, 1000, 2500, 50000, 2.5e6) for v in [k * st for k in range(-3, 7)]]
        self.assertEqual(self.js("a.map(([v, st]) => T.axisG(v, st))", axes), [charts.axis(v, st) for v, st in axes])
        nums = [0, 0.4, 0.5, -0.2, 7.5, 44.5, 711.9, 712.5, 999.4, 999.5, 999.7, 1000, 1049.9, 1050, 1250, 15499, 999949, 999960, 1250000, 2.45e6, 1.5e9, -712, -1500, -2.5e6]
        self.assertEqual(self.js("a.map(v => T.short(v).replace(/\\s/g, ' '))", nums), [charts.compact(v) for v in nums])
        values = [0.125, 1.005, 2.675, 44.5, 45.5, 1234.565, 99999.995, 0.5, 1.5, 2.5]
        self.assertEqual(self.js("a.map(v => T.NF2.format(v))", values), [calc.fmt_num(v) for v in values])
        self.assertEqual(self.js("a.map(v => T.NF0.format(v))", values), [calc.fmt_num(v, 0) for v in values], "44,5: 45 na tela e no relatório")

    def test_a_escala_diz_o_valor_da_linha(self):
        # de 2,5 em 2,5 mil: antes, a escala dizia 3 mil e 8 mil nas linhas de 2,5 e 7,5 mil
        self.charts(base(bancos=BANKS, lancamentos=[rec("l-a", "Salário", 7100, "2026-10-05", True, categoria="c-salario", conta="k-verde"),
                                                       wake_alarm("l-b", "Mercado", 6900, "2026-10-10", True, categoria="c-mercado")]))
        t = self.js("[...document.querySelectorAll('#ch-flow svg text')].map(x => x.textContent)")
        for x in ("−7,5 mil", "−2,5 mil", "2,5 mil", "7,5 mil") if "2,5 mil" in t else ("5 mil", "−5 mil"):
            self.assertIn(x, t)
        self.assertNotIn("3 mil", t)
        self.assertNotIn("8 mil", t)

    def test_escondidos_sem_numero_na_escala(self):
        self.charts()
        self.js("(T.S.oculto = true, T.render(), true)")
        self.wait()
        t = self.js("[...document.querySelectorAll('#ch-flow svg text[text-anchor=\"end\"], #ch-balance svg text[text-anchor=\"end\"]')].map(x => x.textContent)")
        self.assertTrue(t and set(t) == {"•••"}, t)
        self.js("(T.S.oculto = false, T.render(), true)")

    def test_um_nome_com_sinais_na_frase(self):
        """GE-F08: o nome da categoria e o do banco entram como texto na frase do cartão."""
        d = home()
        for c in d["categorias"]:
            if c["id"] == "c-mercado":
                c["nome"] = "Feira <b>&amp;</b> Cia"
        for b in d["bancos"]:
            b["nome"] = "Banco <i>Lua</i>"
        for x in d["lancamentos"]:
            if x.get("categoria") == "c-mercado" and str(x["data"])[:7] == "2026-11":
                x["valor"] = 9000
        self.charts(d)
        self.assertIn("Banco <i>Lua</i>", self.text("#g-cartoes .g-txt"))
        self.assertEqual(self.account("#g-cartoes .g-txt i, #g-subiu .g-txt b"), 0)


if __name__ == "__main__":
    unittest.main()
