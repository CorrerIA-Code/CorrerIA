"""As seções e os filtros da tela (dados inventados: Ana, Beto, Banco Azul...).

- a Carteira, a Evolução e a Divisão são seções que fecham, com o Abrir tudo ao lado do Procurar;
- o Ocultar bens e imóveis fica dentro do Filtros;
- Mais › Bancos, Caixa, Invest e Benefícios com o Procurar e o Abrir tudo;
- o Ler com IA na cor do app, com o texto e o ícone na mesma linha, e o título sem a borda colada;
- o Relatório com os Filtros como os das outras telas e o Baixar PDF ao lado.
"""
import unittest

from tests.screen_base import base, BANKS
from tests.test_screen_invest import _InvestScreen, INVS, ASSETS


class TestInvestSections(_InvestScreen):
    def test_carteira_evolucao_e_divisao_sao_secoes_que_fecham(self):
        self.invest(assets=ASSETS)
        self.assertEqual(self.account('#app [data-a="inv-modo"]'), 0, "sem o menu Carteira | Evolução | Divisão")
        ids = self.js("[...document.querySelectorAll('#app section.card.invest-sec')].map(c => c.id)")
        self.assertEqual(ids, ["inv-carteira", "inv-evolucao", "inv-aporte", "inv-divisao"])
        # o Abrir tudo à direita do Procurar
        dt = '#app .invest-search-line > .fold-all-button'
        self.assertEqual(self.account('#app .invest-search-line > .invest-search'), 1)
        self.pg.wait_for_function("() => { const b = document.querySelector('#app .invest-search-line > .fold-all-button'); return b && !b.hidden; }")
        self.assertEqual(self.text(dt), "Fechar tudo")
        self.click(dt)
        self.assertEqual(self.js("[...document.querySelectorAll('#app .card.invest-sec')].map(c => c.classList.contains('folded'))"), [True, True, True, True])
        self.pg.wait_for_function("() => document.querySelector('#app .invest-search-line > .fold-all-button').textContent.includes('Abrir tudo')")
        # aberta de novo, a Evolução desenha o gráfico
        self.click('#inv-evolucao > .rot')
        self.assertFalse(self.js("document.getElementById('inv-evolucao').classList.contains('folded')"))
        self.assertGreater(self.js("document.querySelectorAll('#ch-evo *').length"), 0, "o gráfico desenhado depois de abrir")
        self.click(dt)
        self.click(dt)

    def test_ocultar_bens_dentro_do_filtros(self):
        self.invest(assets=ASSETS)
        self.assertEqual(self.account('#app .card.upper-list .filters-body > .filters-sw > .no-assets'), 1)
        self.assertEqual(self.account('#app .no-assets'), 1, "só dentro do Filtros")
        self.assertGreater(self.account('#app #inv-carteira .invest-ro'), 0, "os bens na Carteira")
        self.click('#app .no-assets [role="switch"]')
        self.assertTrue(self.js("T.S.ui.gSemBens"))
        self.assertEqual(self.account('#app #inv-carteira .invest-ro'), 0, "ligado, os bens saem também da Carteira")
        self.click('#filters-invest')
        self.assertIn("Sem bens", self.text('#app .upper-list .grouping-val'))
        self.click('#filters-invest')
        self.click('#app .no-assets [role="switch"]')

    def test_1_145_filtros_ate_o_fim_e_as_chaves_em_duas_colunas(self):
        self.pg.set_viewport_size({"width": 1450, "height": 900})
        self.addCleanup(lambda: self.pg.set_viewport_size({"width": self.WIDTH, "height": self.HEIGHT}))
        self.invest(assets=ASSETS)
        box = lambda sel: self.js(f"[...document.querySelectorAll('{sel}')].map(e => (r => [Math.round(r.top), Math.round(r.bottom), Math.round(r.left), Math.round(r.right)])(e.getBoundingClientRect()))")  # noqa: E731
        sec, = box('#app .filters-body .seg')
        chips = box('#app .filters-body .filter-chips > .chip')
        self.assertEqual(max(c[3] for c in chips), sec[3], "o último banco vai até o fim da linha, como o Todos, Meus, De terceiros")
        self.assertEqual(len({c[3] - c[2] for c in chips}), 1, "os bancos do mesmo tamanho")
        sw = box('#app .filters-sw > .line-sw')
        self.assertEqual(len(sw), 2)
        self.assertEqual(sw[0][0], sw[1][0], "as duas chaves lado a lado")
        self.assertEqual(sw[1][3], sec[3])
        # De quem e Banco são grupos com nome, como nos Gráficos: 8 px do nome aos botões e 16 px entre os grupos
        groups = box('#filters-invest + .filters-body > *')
        self.assertEqual({b[0] - a[1] for a, b in zip(groups, groups[1:])}, {16}, "o mesmo vão de 16 px entre os grupos")
        self.assertEqual(self.name_gaps(), [8, 8], "do nome aos botões")
        # no celular, as chaves uma embaixo da outra e o mesmo vão
        self.pg.set_viewport_size({"width": 390, "height": 800})
        sw = box('#app .filters-sw > .line-sw')
        self.assertLess(sw[0][1], sw[1][0], "no celular, uma embaixo da outra")
        groups = box('#filters-invest + .filters-body > *')
        self.assertEqual({b[0] - a[1] for a, b in zip(groups, groups[1:])}, {16}, "no celular também")
        self.assertEqual(self.name_gaps(), [8, 8], "no celular também")

    def name_gaps(self):
        return self.js("[...document.querySelectorAll('#filters-invest + .filters-body > .g-filter-g')].map(g => Math.round(g.children[1].getBoundingClientRect().top - g.children[0].getBoundingClientRect().bottom))")

    def test_filtros_cabem_no_celular(self):
        self.invest(assets=ASSETS)
        wides = self.js("""(() => { const card = document.querySelector('#app .card.upper-list'); const R = card.getBoundingClientRect().right;
          return [...card.querySelectorAll('.filters-body > *, .filters-body .seg, .filters-body .line-sw')]
            .filter(e => e.getBoundingClientRect().right > R + 0.5).map(e => e.className); })()""")
        self.assertEqual(wides, [])
        self.assertLessEqual(self.js("document.documentElement.scrollWidth"), 390)
        # os bancos começam alinhados com os botões de cima e vão até o fim da linha, como eles
        def border(sel):
            return self.js(f"(r => [Math.round(r.left), Math.round(r.right)])(document.querySelector('{sel}').getBoundingClientRect())")
        self.assertEqual(border('#app .filters-body .chips.filter-chips'), border('#app .filters-body .seg'))


class TestMoreSearch(_InvestScreen):
    def test_bancos_caixa_invest_e_beneficios_com_procurar_e_abrir_tudo(self):
        for screen in ("bancos", "caixa", "invest", "beneficios"):
            self.open_(base(bancos=BANKS, investimentos=INVS))
            self.go_to_more(screen)
            self.assertEqual(self.account(f'#app .search-line input[data-busca="mais-{screen}"]'), 1, screen)
            self.assertEqual(self.pg.get_attribute(f'#app input[data-busca="mais-{screen}"]', "placeholder"), "Procurar")
            self.assertEqual(self.account('#app .search-line > .fold-all-button'), 1, screen)

    def test_procurar_esconde_o_que_nao_casa(self):
        self.open_(base(bancos=BANKS, investimentos=INVS))
        self.go_to_more("bancos")
        self.fill_in('#app input[data-busca="mais-bancos"]', "verde")
        vis = self.js("[...document.querySelectorAll('#app .bank-row')].filter(r => !r.hidden).map(r => r.textContent)")
        self.assertTrue(vis and all("Verde" in t for t in vis), vis)
        self.fill_in('#app input[data-busca="mais-bancos"]', "verde banco")
        self.assertEqual(self.js("[...document.querySelectorAll('#app .bank-row')].filter(r => !r.hidden).map(r => r.textContent)"), vis, "1.193.1: as palavras em qualquer ordem")
        self.fill_in('#app input[data-busca="mais-bancos"]', "zzzz")
        self.assertFalse(self.js("document.querySelector('#app [data-busca-nada=\"mais-bancos\"]').hidden"), "diz quando nada casa")
        self.fill_in('#app input[data-busca="mais-bancos"]', "")
        self.assertTrue(self.js("[...document.querySelectorAll('#app .bank-row')].every(r => !r.hidden)"))

    def test_caixa_fecha_tudo(self):
        self.open_(base(bancos=BANKS, investimentos=INVS))
        self.go_to_more("caixa")
        self.pg.wait_for_function("() => { const b = document.querySelector('#app .search-line > .fold-all-button'); return b && !b.hidden; }")
        self.click('#app .search-line > .fold-all-button')
        self.assertTrue(self.js("[...document.querySelectorAll('#app .more-panel > section.card')].every(c => c.classList.contains('folded'))"))
        self.click('#app .search-line > .fold-all-button')


class TestTopAndFields(_InvestScreen):
    def test_ler_com_ia_na_cor_do_app_e_o_respiro_do_titulo(self):
        self.open_(base(bancos=BANKS, investimentos=INVS))
        self.go_to("caixa")
        ia = '#app .top-acts [data-a="ia"]'
        if self.account(ia):
            self.assertIn("mic-top", self.pg.get_attribute(ia, "class"))
            self.assertEqual(self.js("getComputedStyle(document.querySelector(a)).backgroundColor", ia),
                             self.js("getComputedStyle(document.querySelector('#app .top-acts [data-a=\"chat\"], #app .top-acts .mic-top')).backgroundColor"))
        self.assertGreaterEqual(self.js("parseFloat(getComputedStyle(document.querySelector('#app header.header')).marginBottom)"), 14)

    def test_rotulo_do_campo_com_o_icone_na_mesma_linha(self):
        self.open_(base(bancos=BANKS, investimentos=INVS))
        self.js("""(() => { const d = document.createElement('div'); d.className = 'form-field'; d.id = 'campo-teste';
          d.innerHTML = '<div class="lbl"><svg class="ic-s" width="18" height="18"></svg>Cidade ou distribuidora com um nome comprido</div>';
          document.getElementById('app').appendChild(d); return true; })()""")
        self.assertEqual(self.js("getComputedStyle(document.querySelector('#campo-teste > .lbl')).display"), "flex", "1.192.0: o título de campo é um só, o .lbl")


class TestReportFilters(_InvestScreen):
    CAR = dict(id="i-carro", nome="Carro", tipo="bens", valor=40000, indexador="deprecia", taxa=15, data_valor="2026-10-30")

    def report(self, *more, assets=None):
        self.open_(base(bancos=BANKS, investimentos=INVS + list(more)), assets=assets)
        if self.WIDTH >= 1000:  # no computador, o Relatório fica na barra lateral
            self.click('#sidebar .side-link[data-v="relatorio"]')
        else:
            self.go_to_more("relatorio")

    def test_filtros_num_cartao_e_o_pdf_embaixo_no_celular(self):
        self.report(self.CAR)
        # No Filtros, só o Detalhar
        self.assertEqual(self.account('#app .report-tools > .card.upper-list > .grouping.filters .filters-body > *'), 1)
        self.assertEqual(self.text('#app .report-tools .filters-body > .line-sw.report-detail > div').split("\n"), ["Detalhar bens", "Um bem por linha, no relatório e no PDF."])
        card = self.js("(() => { const r = document.querySelector('#app .report-tools > .card').getBoundingClientRect(); return [r.left, r.right, r.bottom]; })()")
        pdf = self.js("(() => { const r = document.querySelector('#app [data-a=\"rel-pdf\"]').getBoundingClientRect(); return [r.left, r.right, r.top]; })()")
        self.assertAlmostEqual(pdf[0], card[0], delta=1)
        self.assertAlmostEqual(pdf[1], card[1], delta=1)
        self.assertGreaterEqual(pdf[2], card[2], "no celular, o Baixar PDF embaixo do Filtros")
        # fechado, o escolhido ao lado do nome
        for turns_on, href, val in ((True, "relatorio.pdf?detalhar=1", "· Bens detalhados"), (False, "relatorio.pdf", "· Bens resumidos")):
            self.click('#app [data-a="rel-det"]')
            self.assertEqual(self.js("document.querySelector('#app [data-a=\"rel-det\"]').getAttribute('aria-checked')"), str(turns_on).lower())
            self.assertEqual(self.js("document.querySelector('#app [data-a=\"rel-pdf\"]').getAttribute('href')"), href)
            self.click('#filters-relatorio')
            self.assertEqual(self.text('#app .report-tools .grouping-val'), val)
            self.click('#filters-relatorio')

    def test_1192_sem_bens_so_o_baixar_pdf(self):
        self.report()
        self.assertEqual((self.account('#app .report-tools.report-only-pdf > a.btn.pri[data-a="rel-pdf"]'), self.account('#app .report-tools > *')), (1, 1), "sem o que escolher, sem o Filtros")
        self.report(dict(self.CAR, titular="terceiros", terceiro="Beto"))
        self.assertEqual(self.account('#app .report-tools > *'), 1, "o carro do Beto fica na parte dele: nada para detalhar")
        self.report(assets=ASSETS)
        self.assertEqual(self.account('#app .report-tools [data-a="rel-det"]'), 1, "com os bens do InventarIA")


class TestComputerReport(TestReportFilters):
    WIDTH = 1400
    HEIGHT = 900

    def test_filtros_num_cartao_e_o_pdf_embaixo_no_celular(self):  # noqa: D102 (no computador, é o teste de baixo)
        pass

    def test_no_computador_o_pdf_embaixo_a_direita(self):
        # Embaixo do cartão, à direita, com 280 px, nas duas abas
        for tab in ("patrimonio", "ob"):
            with self.subTest(aba=tab):
                self.report(self.CAR)
                if tab == "ob":
                    self.click('#app [data-a="rel-aba"][data-v="ob"]')
                card = self.js("(() => { const r = document.querySelector('#app .report-tools > .card').getBoundingClientRect(); return [r.right, r.bottom]; })()")
                pdf = self.js("(() => { const r = document.querySelector('#app [data-a=\"rel-pdf\"]').getBoundingClientRect(); return [r.right, r.top, r.width]; })()")
                self.assertAlmostEqual(pdf[0], card[0], delta=1, msg="alinhado pela direita com o Filtros")
                self.assertAlmostEqual(pdf[1] - card[1], 18, delta=1, msg="embaixo do Filtros, a 18 px")
                self.assertAlmostEqual(pdf[2], 280, delta=1)


class TestTopSameHeight(_InvestScreen):
    WIDTH = 1400
    HEIGHT = 900

    def test_todo_botao_do_alto_com_50_px(self):
        self.open_(base(bancos=BANKS, investimentos=INVS))
        for screen in ("caixa", "investimentos"):
            self.click(f'#sidebar .side-link[data-v="{screen}"]')  # no computador, pela barra lateral
            alt = self.js("[...document.querySelectorAll('#app .top-acts > *')].filter(b => b.offsetParent).map(b => Math.round(b.getBoundingClientRect().height))")
            self.assertGreaterEqual(len(alt), 3, screen)
            self.assertEqual(set(alt), {50}, screen)
            letters = self.js("[...document.querySelectorAll('#app .top-acts .top-lbl, #app .top-acts .btn.new-button')].filter(b => b.offsetParent).map(b => getComputedStyle(b).fontSize + ' ' + getComputedStyle(b).fontWeight)")
            self.assertEqual(set(letters), {"14px 600"}, screen)

    def test_filtro_do_relatorio_do_mesmo_tamanho(self):
        self.open_(base(bancos=BANKS, investimentos=INVS))
        self.click('#sidebar .side-link[data-v="relatorio"]')
        self.click('#app [data-a="rel-aba"][data-v="ob"]')  # O De quem saiu; o Mostrar tem o mesmo desenho
        wid = self.js("[...document.querySelectorAll('#app .report-who button')].map(b => Math.round(b.getBoundingClientRect().width))")
        self.assertEqual((len(wid), len(set(wid))), (3, 1), wid)


class TestPairs1163(_InvestScreen):
    WIDTH = 1600
    HEIGHT = 900

    def test_cartoes_fechados_sem_vao_a_mais(self):
        self.open_(base(bancos=BANKS, investimentos=INVS))
        self.click('#sidebar .side-link[data-v="mais"]')
        self.click('#app [data-a="mais-tela"][data-v="config"]')
        self.click('#app .more-tab-row [data-v="opcoes"]')
        self.click('#app .search-line .fold-all-button')  # Fechar tudo
        gaps = self.js("""(() => { const c = [...document.querySelectorAll('#app .more-panel.g-pairs > section.card')].filter(x => x.offsetParent);
          const r = c.map(x => x.getBoundingClientRect()); const v = [];
          for (let i = 2; i < r.length; i += 2) v.push(Math.round(r[i].top - r[i - 2].bottom));
          return [c.every(x => x.classList.contains('folded')), v]; })()""")
        self.assertTrue(gaps[0], "todos fechados")
        self.assertGreaterEqual(len(gaps[1]), 1)
        self.assertEqual(set(gaps[1]), {18}, "18 px entre as linhas, como entre os outros blocos")


class TestEyeAndIR(_InvestScreen):
    WIDTH = 1400
    HEIGHT = 900

    def test_o_olho_com_o_nome_e_a_cor_do_conversar(self):
        self.open_(base(bancos=BANKS, investimentos=INVS))
        self.click('#sidebar .side-link[data-v="investimentos"]')
        # O Ler com IA saiu do alto; a cor é a do Conversar
        eye, chat = '#app .top-acts [data-a="olho"]', '#app .top-acts [data-a="chat"]'
        self.assertEqual(self.text(eye), "Esconder valores")
        color = "(s) => { const c = getComputedStyle(document.querySelector(s)); return [c.backgroundColor, c.color]; }"
        self.assertEqual(self.pg.evaluate(color, eye), self.pg.evaluate(color, chat))
        self.click(eye)
        self.assertEqual(self.text(eye), "Mostrar valores")
        self.click(eye)

    def test_descontar_ir_dentro_do_filtros(self):
        self.invest(ui={"sec": "evolucao"})
        self.assertEqual(self.account('#app .filters-body [data-k="gIR"]'), 1, "no Filtros")
        self.assertEqual(self.account('#app #inv-evolucao [data-k="gIR"]'), 0, "não mais embaixo da Evolução")
        self.click('#app [data-k="gIR"]')
        self.click('#filters-invest')  # fechado, o escolhido ao lado do título
        self.assertIn("Sem o IR", self.text('#app .upper-list .grouping-val'))
        self.click('#filters-invest')
        self.click('#app [data-k="gIR"]')


class TestFixedRows(_InvestScreen):

    ROWS = """[...document.querySelector('#sheets .dialog-body').children].filter(e => e.offsetParent).map(e => [
        (e.querySelector(':scope > .lbl, :scope > label, :scope > .opener') || {textContent: e.className.split(' ')[0]}).textContent.split('·')[0].trim(),
        getComputedStyle(e).borderTopWidth !== '0px', getComputedStyle(e).borderBottomWidth !== '0px'])"""

    def test_nova_despesa_uma_linha_em_cima_e_uma_no_fim(self):
        self.open_(base(bancos=BANKS))
        self.go_to("caixa")
        self.click('#nav [data-a="novo"]')
        rows = self.js(self.ROWS)
        by = {n: (upward, low) for n, upward, low in rows}
        self.assertEqual(by["Trazer de mensagem ou imagem"], (False, True), "a linha que já existia")
        self.assertEqual(by["Tipo"], (False, False), "sem outra linha logo embaixo dela (1.140.0: o Tipo é um campo que fecha)")
        self.assertEqual(by["Descrição"], (False, True), "a linha no fim dos que nunca fecham")
        self.assertEqual(by["Categoria"], (False, False))
        self.assertEqual(by["Observação"], (False, False), "a Observação abre no botão dela: não é um campo fixo")
        # nenhuma linha dobrada: duas linhas seguidas (a de baixo de um e a de cima do seguinte)
        for (n1, _, low), (n2, upward, _) in zip(rows, rows[1:]):
            self.assertFalse(low and upward, f"linha dobrada entre {n1} e {n2}")

    def test_o_bloco_logo_no_alto_sem_a_linha_de_cima(self):
        """O nome (que nunca fecha) logo depois do Fechar tudo, que já tem a linha: só a do fim."""
        self.open_(base(bancos=BANKS), ui={"tab": "mais", "maisTela": "bancos"})
        self.click('#app [data-a="banco"]')
        rows = self.js(self.ROWS)
        self.assertFalse(rows[0][1], "o primeiro sem a linha de cima")
        for (n1, _, low), (n2, upward, _) in zip(rows, rows[1:]):
            self.assertFalse(low and upward, f"linha dobrada entre {n1} e {n2}")
        self.assertTrue(any(low for _, _, low in rows), "a linha embaixo do bloco que nunca fecha")


class TestTestAtWidth(_InvestScreen):
    WIDTH = 1400
    HEIGHT = 900

    def test_o_testar_na_largura_do_quadro(self):
        self.open_(base(bancos=BANKS, ajustes={"op_aviso": True, "op_para": ["person.ana"]}), ui={"tab": "mais", "maisTela": "config", "maisAba": "opcoes"})
        self.pg.wait_for_selector("#op-oport .op-test")
        wid = self.js("""[...document.querySelectorAll('.op-test')].filter(b => b.offsetParent).map(b => {
            const p = b.parentElement, c = getComputedStyle(p);
            return [Math.round(b.getBoundingClientRect().width), Math.round(p.clientWidth - parseFloat(c.paddingLeft) - parseFloat(c.paddingRight))]; })""")
        self.assertTrue(wid, "algum Testar à vista")
        for b, q in wid:
            self.assertEqual(b, q, wid)


if __name__ == "__main__":
    unittest.main()


class TestDialogs1145(_InvestScreen):
    """Com o do Período do fluxo: "meses para trás e meses para frente no mesmo 'expandir'"."""

    def test_bens_da_casa_sem_o_fechar(self):
        self.invest(assets=ASSETS)
        self.js("T.openSheet(T.buildAssets)")
        self.pg.wait_for_selector('.dialog-footer [data-a="bens-atualizar"]')
        self.assertEqual(self.js("[...document.querySelectorAll('.dialog-footer .btn')].map(b => b.dataset.a)"), ["bens-atualizar"], "só o Atualizar no pé")
        wid = self.js("(() => { const p = document.querySelector('.dialog-footer'), b = p.querySelector('.btn'), cs = getComputedStyle(p); return [Math.round(b.getBoundingClientRect().width), Math.round(p.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight))]; })()")
        self.assertEqual(wid[0], wid[1], "na largura da janela")
        self.click('.dialog-header [data-a="fechar"]')
        self.pg.wait_for_function("!document.querySelector('.page-sheet')")

    def test_os_beneficios_da_conta_sem_o_voltar_no_pe(self):
        self.invest()
        self.js("T.openViewBenefits('conta:nenhuma')")
        self.pg.wait_for_selector('.dialog-footer [data-a="ben-identificar"]')
        self.assertEqual(self.js("[...document.querySelectorAll('.dialog-footer .btn')].map(b => b.dataset.a)"), ["ben-identificar"])

    def test_periodo_os_meses_num_campo_so(self):
        self.invest()
        self.js("T.openPeriod()")
        self.pg.wait_for_selector('.page-sheet .per-months #per-behind')
        self.assertEqual(self.account('.page-sheet .per-months #per-front'), 1, "os dois no mesmo campo")
        self.assertEqual(self.account('.page-sheet .form-field:has(#per-behind)'), 1)
        self.assertIn("Os meses para trás contam o mês atual", self.text('.page-sheet .per-months .help-text'), "a ajuda é do campo e fecha junto")
        self.click('.page-sheet .per-months > [aria-expanded]')
        self.assertTrue(self.js("document.querySelector('.page-sheet .per-months').classList.contains('is-closed') || !document.querySelector('#per-behind').offsetParent"), "fecha pelo título")
        self.assertEqual(self.text('.page-sheet .per-months .fl-val').strip(), "· 24 para trás, 0 à frente", "fechado, os dois ao lado do título")
        self.click('.page-sheet .per-months > [aria-expanded]')
        # Campos de texto, sem as setas do navegador; o que não é dígito sai ao digitar
        self.assertEqual(self.js("[...document.querySelectorAll('#per-behind, #per-front')].map(e => [e.type, e.inputMode, e.className])"), [['text', 'numeric', 'inp']] * 2)
        self.pg.fill('#per-behind', '')
        self.pg.type('#per-behind', '1a2')
        self.assertEqual(self.pg.input_value('#per-behind'), '12')
        self.pg.fill('#per-behind', '12')
        self.pg.fill('#per-front', '12')
        self.pg.press('#per-front', 'Enter')
        self.pg.wait_for_function("!document.querySelector('.page-sheet')")
        self.assertEqual(self.js("[T.S.ui.cxPeriodo, T.S.ui.cxAtras, T.S.ui.cxFrente]"), ["outro", 12, 12])

