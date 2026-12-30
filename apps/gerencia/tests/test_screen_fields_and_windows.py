"""Os campos e as janelas. O título de um campo é um só em toda tela (14 px, na cor secundária, com o ícone de 18 px, a 8 px do campo); no Editar
banco, os níveis fecham pelo título, com o escolhido ao lado; a cor de uma categoria e a de um banco se escolhem como a do app, nas etiquetas com
o nome; um vencimento tem atalhos de meses e anos; e os botões de quem está começando são do mesmo tamanho. (Os campos da conferência da leitura:
TestCheckFields, no test_tela_ia.)

Dados inventados (Ana, Beto, Banco Azul...); 02/11/2026."""
import unittest

from tests.screen_base import Screen, base, BANKS, sync_playwright

TWO_BOTH = [dict(BANKS[0], contas=[dict(BANKS[0]["contas"][0], nivel="Prime", cartao_nivel="Gold"),
                                {"id": "k-carla", "pessoa": "Carla", "cartao": True, "fechamento": 3, "vencimento": 10}]), *BANKS[1:]]
ACTIONS = {"id": "i-ac", "nome": "Ações", "tipo": "acoes", "banco": "b-azul", "valor": 5000, "indexador": "estimado", "taxa": 10, "liquidez": "diaria",
         "data_valor": "2026-11-01", "titular": "meu"}
MILES = {"id": "bn-voa", "tipo": "milhas", "nome": "Voa Mais", "pessoa": "Ana", "origem": "conta:k-ana", "saldo": 12300, "saldo_em": "2026-10-01", "nivel": "Prata",
          "proximo": {"nivel": "Ouro", "pede": 25000, "tem": 3200, "unidade": "milhas"}, "vantagens": [{"nome": "Bagagem extra"}, {"nome": "Embarque com prioridade"}],
          "resgates": [{"nome": "Cidade A – Cidade B", "milhas": 7500}], "usos": []}
SALARY = dict(id="r-sal", tipo="receita", descricao="Salário", valor=9000, dia=5, inicio="2026-01", conta="k-ana", categoria="c-salario")

# cada título de campo à vista: o nome, a letra, a cor (e a cor secundária do tema), o tamanho do ícone e a distância do campo
TITLES = """(sel) => [...document.querySelectorAll(sel)].filter(e => e.getClientRects().length).map(e => {
  const c = getComputedStyle(e), s = e.querySelector('svg'), m = document.createElement('i'); m.style.color = 'var(--text-2)'; e.append(m); const cor = getComputedStyle(m).color; m.remove();
  let p = e.nextElementSibling; while (p && !p.getClientRects().length) p = p.nextElementSibling;
  const nome = [...e.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join('').trim();
  return [nome, c.fontWeight + ' ' + c.fontSize, c.color === cor, s ? Math.round(s.getBoundingClientRect().width) : 0, p ? Math.round(p.getBoundingClientRect().top - e.getBoundingClientRect().bottom) : 8]; })"""

class _Screens(Screen):
    def width(self, w, h=900):
        self.pg.set_viewport_size({"width": w, "height": h})
        self.addCleanup(lambda: self.pg.set_viewport_size({"width": self.WIDTH, "height": self.HEIGHT}))

    def at(self, **ui):
        """Vai direto para uma tela (no computador, a barra de baixo não aparece)."""
        self.js("(Object.assign(T.S.ui, a), T.render(), true)", ui)
        self.wait()

    def speakers(self, sel):
        """[esquerda, topo, largura, altura] de cada um à vista."""
        return self.js("[...document.querySelectorAll(a)].filter(e => e.getClientRects().length).map(e => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.width, r.height].map(Math.round); })", sel)

    def dialog(self, js):
        self.js(f"({js}, true)")
        self.pg.wait_for_selector("#sheets .page-sheet .dialog-body")
        self.wait()

    def close_all(self):
        self.js("(T.closeSheet(true), document.getElementById('sheets').innerHTML = '', true)")

@unittest.skipUnless(sync_playwright, "precisa do playwright")
class TestFieldTitle(_Screens):
    """O mesmo título em todo campo: antes, na Conta de luz e no Salário por hora ele era claro e forte, e no Horário das
    Oportunidades, nos níveis de Editar banco e no Código na bolsa, claro, maior e sem o ícone."""
    CORRECT = ["500 14px", True, 18, 8]

    def check(self, sel, names):
        ts = self.pg.evaluate(TITLES, sel)
        self.assertEqual([t[0] for t in ts], names)
        self.assertEqual([t for t in ts if t[1:] != self.CORRECT], [], "a letra, a cor, o ícone e a distância do campo")

    def test_nas_configuracoes(self):
        self.open_(base(bancos=BANKS, investimentos=[ACTIONS], recorrencias=[SALARY],
                        ajustes={"hora_on": True, "hora_fixo": "r-sal", "hora_valor": 78, "hora_mes": 160, "op_aviso": True, "ben_auto": True, "mes_fecha": "dia", "mes_dia": 25}))
        self.js("(T.api._en = {ligado: true, fixo: '', sensor: '', preco: 0.98, extra: 10, onde: '', tarifa: null, ultimo: null, erro: ''}, T.S.energia = undefined, T.S.energiaPedido = null, true)")
        for w in (390, 320, 1280):
            with self.subTest(largura=w):
                self.width(w)
                self.at(tab="mais", maisTela="config", maisAba="integracoes")
                self.pg.wait_for_selector("#energia #en-preco")
                self.check("#energia .form-field > :is(label, .lbl)", ["Fixo (a conta de luz)", "Medidor de energia", "Preço do kWh", "A mais (%)", "Cidade ou distribuidora", "Buscar o preço a cada"])
                self.check("#salario-hora .form-field > :is(label, .lbl)", ["Fixo (o salário)", "Valor da hora", "Estimativa"])
                self.assertEqual(self.account("#energia .form-field > b, #salario-hora .form-field > b"), 0)
                for pair in ("#energia .energy-2 .inp", "#salario-hora .hours-2 .prefix"):
                    a, b = self.speakers(pair)
                    self.assertEqual((a[1], a[3]), (b[1], b[3]), f"{pair}: lado a lado, na mesma linha")
                self.at(maisAba="opcoes")
                self.check(".op-time-l > div > label", ["Horário", "A cada"])
                self.check("#op-ben .benefit-days > .lbl", ["A cada"])
                self.check(".composition-field .form-field > :is(label, .lbl)", ["Dia"])

    def test_o_titulo_e_o_nome_do_campo(self):
        """O título é o <label>: tocar nele põe o cursor no campo, e quem usa leitor de tela ouve o mesmo nome."""
        self.open_(base(bancos=BANKS, recorrencias=[SALARY], ajustes={"hora_on": True, "hora_fixo": "r-sal", "hora_valor": 78}))
        self.go_to_more("config", "integracoes")
        self.pg.locator("#salario-hora label[for='hours-value']").click()
        self.assertEqual(self.js("document.activeElement.id"), "hours-value")
        self.assertEqual(self.js("[...document.querySelectorAll('#salario-hora .hours-2 input, #hours-fixed')].map(i => i.labels.length)"), [1, 1, 1])

    def test_nas_janelas(self):
        self.open_(base(bancos=TWO_BOTH, investimentos=[ACTIONS], beneficios=[MILES], lancamentos=[]))
        for w in (390, 320):
            with self.subTest(largura=w):
                self.width(w)
                self.dialog("T.openBank('b-azul')")
                self.check("#sheets .account-ed .level-c > .lbl", ["Nível da conta", "Próximo nível", "Investimento pedido"] * 2)
                self.click('#sheets [data-a="bc-aba"][data-i="0"][data-v="cartoes"]')
                self.check("#sheets .account-ed .duo > div > .lbl", ["Fecha dia", "Vence dia", "Limite"])
                self.assertEqual(self.js("[...document.querySelectorAll('#sheets [data-fbc=\"fechamento\"], #sheets [data-fbc=\"vencimento\"]')].map(i => i.getAttribute('aria-label'))"), ["Fecha dia", "Vence dia"])
                self.close_all()
                self.dialog("T.openInvestment('i-ac')")
                self.check("#sheets .paper-2 > div > label", ["Código na bolsa", "Quantidade"])
                self.close_all()
                self.dialog("T.openBenefit('bn-voa')")
                self.check("#sheets .duo > div > :is(label, .lbl)", ["Saldo", "Nível", "Nível", "O que se junta", "Pede", "Você tem"])
                self.close_all()

    def test_o_icone_e_o_do_assunto(self):
        self.open_(base())
        names = {"O que se junta": "plane", "Pede": "target", "Você tem": "check", "Nível do cartão": "card", "Nível da conta": "gift", "Próximo nível": "gift",
                 "Lançar todos em": "bank", "No CorrerIA": "chart-column", "Nível": "gift", "Fecha dia": "calendar", "Investimento pedido": "trend", "Nome": "edit"}
        self.assertEqual({n: self.js("T.fieldIcon(a)", n) for n in names}, names)

@unittest.skipUnless(sync_playwright, "precisa do playwright")
class TestBankLevels(_Screens):
    """O Editar banco passava de quatro telas de celular, quase todas de nomes de nível. Os níveis seguem em botões, direto na janela, e cada um
    fecha pelo título, como os outros campos."""

    def tearDown(self):
        self.js("(localStorage.removeItem('gerencia.campos'), T.FIELDS_F = null, true)")

    def level(self, k, i=0):
        return f'#sheets .fold-c[data-fold="nivel:{i}:{k}"]'

    def is_open(self, k, i=0):
        return self.js("[...document.querySelectorAll(a + ' [data-a=\"bc-nivel\"]')].some(b => b.getClientRects().length > 0)", self.level(k, i))

    def test_no_editar_comeca_fechado_com_o_escolhido_ao_lado(self):
        self.open_(base(bancos=TWO_BOTH))
        self.dialog("T.openBank('b-azul')")
        self.assertEqual([self.text(self.level(k, i) + " > .lbl > .fl-val") for i in (0, 1) for k in ("nivel", "meta_nivel")], ["· Prime", "· Nenhum", "· Nenhum", "· Nenhum"])
        self.assertEqual([self.is_open(k, i) for i in (0, 1) for k in ("nivel", "meta_nivel")], [False] * 4)
        self.assertLess(self.js("document.querySelector('#sheets .dialog-body').scrollHeight"), 2000, "com duas pessoas, passava de 3.400 px")
        self.click(self.level("nivel") + " > .lbl")
        self.assertEqual([self.is_open(k, i) for i in (0, 1) for k in ("nivel", "meta_nivel")], [True, False, False, False], "abre só o que foi tocado")
        self.assertEqual(self.texts(self.level("nivel") + " .chip.on"), ["Prime"])
        self.click(self.level("nivel") + ' [data-v="Black"]')
        self.assertTrue(self.is_open("nivel"), "escolher não fecha")
        self.click(self.level("nivel") + " > .lbl")
        self.assertEqual(self.text(self.level("nivel") + " > .lbl > .fl-val"), "· Black")
        self.click('#sheets [data-a="bc-aba"][data-i="0"][data-v="cartoes"]')
        self.assertEqual((self.text(self.level("cartao_nivel") + " > .lbl > .fl-val"), self.is_open("cartao_nivel")), ("· Gold", False))
        self.assertEqual(self.account("#sheets .account-ed select"), 0, "botões, nunca a caixa de seleção")
        self.click('[data-a="b-salvar"]:not([data-mais])')
        self.assertEqual(self.data()["bancos"][0]["contas"][0]["nivel"], "Black")

    def test_o_aparelho_lembra_e_o_abrir_tudo_abre(self):
        self.open_(base(bancos=TWO_BOTH))
        self.dialog("T.openBank('b-azul')")
        self.click(self.level("meta_nivel") + " > .lbl")
        self.close_all()
        self.dialog("T.openBank('b-azul')")
        self.assertEqual((self.is_open("meta_nivel"), self.is_open("nivel")), (True, False))
        self.click("#sheets .dialog-header .fold-all-button")
        self.click("#sheets .dialog-header .fold-all-button")
        self.assertEqual([self.is_open(k, i) for i in (0, 1) for k in ("nivel", "meta_nivel")], [True] * 4, "o Abrir tudo abre os níveis também")

    def test_o_abrir_tudo_abre_tambem_a_observacao(self):
        self.open_(base(bancos=BANKS))
        obs = "(e => [e.getAttribute('aria-expanded'), !!document.querySelector('#sheets .remark-txt')])(document.querySelector('#sheets .opener.ttl'))"
        for opens in ("T.openEntry(null, { tipo: 'despesa' })", "T.openInvestment(null)"):
            with self.subTest(janela=opens):
                self.dialog(opens)
                self.assertEqual(self.js(obs), ["false", False])
                self.click("#sheets .dialog-header .fold-all-button")  # Fechar tudo
                self.click("#sheets .dialog-header .fold-all-button")  # Abrir tudo
                self.assertEqual(self.js(obs), ["true", True])
                self.assertEqual(self.js("[...document.querySelectorAll('#sheets .fold-c.shut')].length"), 0)
                self.click("#sheets .dialog-header .fold-all-button")
                self.assertEqual(self.js(obs), ["false", False])
                self.click("#sheets .dialog-header .fold-all-button")
                self.close_all()

    def test_no_novo_banco_as_opcoes_ficam_a_vista(self):
        self.open_(base(bancos=BANKS))
        self.dialog("T.openBank(null)")
        self.assertEqual((self.is_open("nivel"), self.is_open("meta_nivel")), (True, True))

@unittest.skipUnless(sync_playwright, "precisa do playwright")
class TestColorChoice(_Screens):
    """A cor se escolhe do mesmo jeito em toda tela: as 12 etiquetas com o nome embaixo (nas janelas eram bolinhas sem nome)."""
    NAMES = ["Vermelho", "Coral", "Laranja", "Ouro", "Verde", "Menta", "Turquesa", "Azul", "Índigo", "Lilás", "Rosa", "Grafite"]

    def check(self, action, is_marked, columns=4):
        sel = f'.tag-colors > .tsw[data-a="{action}"]'
        self.assertEqual(self.texts(sel), self.NAMES)
        self.assertEqual((self.texts(sel + '[aria-checked="true"]'), self.texts(sel + ".on")), ([is_marked], [is_marked]))
        self.assertEqual(len({x[0] for x in self.speakers(sel)}), columns, "as etiquetas por linha")
        self.assertEqual(self.js("(e => [e.getAttribute('role'), e.scrollWidth <= e.clientWidth])(document.querySelector(a).parentNode)", sel), ["radiogroup", True])

    def test_na_aparencia_na_categoria_e_no_banco(self):
        self.open_(base(bancos=BANKS, ajustes={"cor": "#B99BFF", "cor_dia": False}))
        self.go_to_more("config", "aparencia")
        self.check("cor", "Lilás")
        for w, columns in ((390, 4), (320, 4), (1280, 6)):
            with self.subTest(largura=w):
                self.width(w)
                self.dialog("T.openCategory(null)")
                self.click('#sheets [data-a="cat-cor"][data-v="#FFA23E"]')
                self.check("cat-cor", "Laranja", columns)
                self.close_all()
                self.dialog("T.openBank('b-verde')")
                self.check("b-cor", self.js("T.APP_COLORS.find(c => c.fill === T.colorInPalette(T.FB.cor)).nome"), columns)
                self.assertEqual(self.account("#sheets .colors, #sheets .color"), 0)
                self.close_all()

    def test_no_banco_novo_do_investimento(self):
        self.open_(base(bancos=BANKS))
        self.dialog("T.openInvestment(null)")
        self.click('#sheets [data-a="f-nb"]')
        self.click('#sheets [data-a="f-nbcor"][data-v="#3CCBDA"]')
        self.check("f-nbcor", "Turquesa")
        self.assertEqual(self.js("T.F.novoBanco.cor"), "#3CCBDA")

@unittest.skipUnless(sync_playwright, "precisa do playwright")
class TestFarDueDate(_Screens):
    """O vencimento de um investimento, a validade de um benefício e as milhas que vencem: 6 meses, 1 ano e 2 anos, no lugar de
    Hoje, Amanhã, Sábado e Próx. semana."""

    def test_os_atalhos(self):
        self.open_(base(bancos=BANKS, investimentos=[ACTIONS], beneficios=[MILES]))
        self.assertEqual(self.js("T.dateShortcuts('longe', new Date(2026, 10, 2))"), [["6 meses", "2027-05-02"], ["1 ano", "2027-11-02"], ["2 anos", "2028-11-02"]])
        self.assertEqual(self.js("T.dateShortcuts('longe', new Date(2026, 7, 31))"), [["6 meses", "2027-02-28"], ["1 ano", "2027-08-31"], ["2 anos", "2028-08-31"]], "no fim do mês, o último dia")
        self.assertEqual(self.js("T.dateShortcuts('longe', new Date(2028, 1, 29))"), [["6 meses", "2028-08-29"], ["1 ano", "2029-02-28"], ["2 anos", "2030-02-28"]], "em 29/02")
        for js, id in (("T.openInvestment(null)", "f-venc"), ("T.openBenefit(null)", "fben-validade"), ("T.openBenefit('bn-voa')", "fben-venc-data")):
            with self.subTest(id):
                self.dialog(js)
                self.assertEqual(self.texts(f'#sheets [data-dc="{id}"] .date-choice-ch .chip'), ["6 meses", "1 ano", "2 anos", "Outra data"])
                self.close_all()

    def test_um_toque_poe_o_vencimento(self):
        self.open_(base(bancos=BANKS))
        self.dialog("T.openInvestment(null)")
        self.click('#sheets [data-dc="f-venc"] .chip:has-text("2 anos")')
        self.assertEqual(self.js("T.F.vencimento"), "2028-11-02")
        self.assertEqual(self.texts('#sheets [data-dc="f-venc"] .date-choice-ch .chip.on'), ["2 anos"])

    def test_fechado_o_campo_diz_sem_data(self):
        self.open_(base(bancos=BANKS, beneficios=[MILES]))
        self.dialog("T.openBenefit('bn-voa')")
        beside = lambda name: self.js("(c => c.querySelector('.fl-val').textContent)([...document.querySelectorAll('#sheets .form-field > .lbl')].find(l => l.textContent.trim().startsWith(a)))", name)  # noqa: E731
        self.assertEqual({n: beside(n) for n in ("Vencem em", "Do seu nível", "Para trocar", "Página do programa", "Milhas que vencem")},
                         {"Vencem em": "· Sem data", "Do seu nível": "· 2", "Para trocar": "· 1", "Página do programa": "· Nenhuma", "Milhas que vencem": "· Nenhuma"})

@unittest.skipUnless(sync_playwright, "precisa do playwright")
class TestStart(_Screens):
    """Quem está começando: os botões do mesmo tamanho, o de cadastrar em laranja (como o Adicionar) e os outros de contorno."""

    def check(self, sel, names, stacked):
        self.assertEqual(self.texts(sel), names)
        cs = self.speakers(sel)
        self.assertEqual(({c[2] for c in cs} == {cs[0][2]}, {c[3] for c in cs}), (True, {50}), f"a mesma largura e 50 px {cs}")
        self.assertEqual(len({c[0] for c in cs}) == 1, stacked, cs)
        self.assertEqual(self.js("""(sel => { const m = document.createElement('i'); m.style.color = 'var(--new, #c83c0a)'; document.body.append(m); const l = getComputedStyle(m).color; m.remove();
            return [...document.querySelectorAll(sel)].map(b => getComputedStyle(b).backgroundColor === l); })(a)""", sel), [True] + [False] * (len(names) - 1))
        self.assertFalse(self.js("document.documentElement.scrollWidth > innerWidth"))

    def test_primeira_vez_caixa_e_investimentos(self):
        self.open_(base())
        for w in (320, 390, 1280):
            with self.subTest(largura=w):
                self.width(w)
                self.at(tab="inicio")
                self.check(".intro-acts > .btn", ["Cadastrar salário e gastos fixos", "Cadastrar investimento", "Ler fatura ou print com IA", "Importar backup"], w < 1000)
                self.at(tab="caixa")
                self.check("#app .empty-text .btns > .btn", ["Despesa", "Recebimento", "Ler com IA"], w < 600)
                self.at(tab="investimentos")
                self.check("#app .empty-text .btns > .btn", ["Cadastrar investimento", "Ler print com IA"], w < 600)

@unittest.skipUnless(sync_playwright, "precisa do playwright")
class TestButtonsThatFit(_Screens):
    """Num celular de 320 px, um nome em duas linhas cabe nos 50 px do botão, e três escolhas que não cabem lado a lado ficam uma
    embaixo da outra, com a letra e o ícone de sempre."""

    def test_o_botao_de_duas_linhas_tem_50_px(self):
        self.width(320)
        self.open_(base(bancos=BANKS, investimentos=[ACTIONS, dict(ACTIONS, id="i-b", nome="CDB", tipo="cdb")]))
        self.dialog("T.openInvestment('i-ac')")
        self.assertEqual([c[3] for c in self.speakers("#sheets .invest-actions > .btn")], [50, 50])

    def test_as_escolhas_com_a_letra_de_sempre(self):
        self.width(320)
        self.open_(base(bancos=BANKS, investimentos=[ACTIONS, dict(ACTIONS, id="i-b", nome="CDB", tipo="cdb")], beneficios=[MILES], ajustes={"ben_auto": True}))
        measure = """(sel) => (window.semCorte && window.semCorte.conferir(document), [...document.querySelectorAll(sel)].map(b => { const r = document.createRange(); r.selectNodeContents(b); const t = r.getBoundingClientRect(), e = b.getBoundingClientRect();
            return [getComputedStyle(b).fontSize, b.classList.contains('choice-no-ic'), Math.min(t.left - e.left, e.right - t.right) >= 3]; }))"""
        self.dialog("T.openBenefit('bn-voa')")
        self.assertEqual(self.pg.evaluate(measure, '#sheets [data-k="prox_unidade"]'), [["14px", False, True]] * 2)
        self.close_all()
        self.dialog("T.openTransfer('i-ac')")
        self.assertEqual(self.pg.evaluate(measure, '#sheets [data-a="tr-tudo"]'), [["14px", False, True]])
        self.close_all()
        self.go_to_more("config", "opcoes")
        self.assertEqual(self.pg.evaluate(measure, '#op-ben [data-a="ben-dias"]'), [["14px", False, True]] * 4)

if __name__ == "__main__":
    unittest.main()
