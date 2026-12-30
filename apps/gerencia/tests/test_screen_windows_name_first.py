"""A tela: as janelas que criam e editam. O nome em primeiro e sempre aberto.

O relógio fica em 02/11/2026. Dados inventados (Ana, Beto, Banco Azul...)."""
import unittest

from tests.screen_base import BANKS, base, sync_playwright
from tests.test_screen_colors_and_layout import CONTRAST, _Screens

CDB = {"id": "i-cdb", "nome": "CDB Azul 2028", "banco": "b-azul", "conta": "k-ana", "tipo": "cdb", "valor": 10000, "data_valor": "2026-10-01", "indexador": "cdi_pct",
       "taxa": 110, "liquidez": "vencimento", "vencimento": "2028-05-10", "titular": "meu", "terceiro": "", "obs": "", "fotos": []}
BOX = dict(CDB, id="i-cx", nome="Caixinha", liquidez="diaria", vencimento=None)
LIGHT = {"id": "r-luz", "tipo": "despesa", "descricao": "Luz", "valor": 150, "dia": 10, "inicio": "2026-01", "conta": "k-verde"}
GROCERY = {"id": "l-1", "tipo": "despesa", "descricao": "Mercado", "valor": 80, "data": "2026-11-01", "pago": True, "conta": "k-verde"}
VIP = {"id": "bn-vip", "nome": "Sala VIP", "origem": "conta:k-ana", "tipo": "contagem", "total": 6, "renova": "ano", "desde": "2026-03-15", "usos": []}
FLIES = {"id": "bn-voa", "nome": "Voa Mais", "origem": "", "tipo": "milhas", "pessoa": "Ana", "saldo": 12300, "saldo_em": "2026-10-01", "usos": []}
META = {"id": "mt-1", "tipo": "investido", "origem": "conta:k-ana", "valor": 5000, "ganha": "Anuidade grátis"}
PET = {"id": "c-pet", "nome": "Pet", "tipo": "despesa", "cor": "#FF77A9"}
WAS_READ = {"sel": True, "nome": "LCI Verde", "banco": "Banco Verde", "tipo": "lci_lca", "valor": 3000, "indexador": "cdi_pct", "taxa": 95, "liquidez": "vencimento", "vencimento": "2029-01-10"}
# cada janela que cria ou edita: o que abre, o campo do nome e se tem o Trazer de mensagem ou imagem
DIALOGS = (
    ("T.openEntry(null, { tipo: 'despesa' })", "lf-desc", True), ("T.openEntry(null, { tipo: 'receita' })", "lf-desc", True),
    ("T.openEntry(null, { tipo: 'despesa', aporte: true })", "lf-desc", True), ("T.openEntry('l-1')", "lf-desc", False), ("T.openEntry('v:r-luz:2026-11')", "lf-desc", False),
    ("T.openInvestment(null)", "f-nome", True), ("T.openInvestment('i-cdb')", "f-nome", False),
    ("T.openBank(null)", "b-name", False), ("T.openBank('b-azul')", "b-name", False), ("T.openCategory(null, 'despesa')", "cat-nome", False), ("T.openCategory('c-pet')", "cat-nome", False),
    ("T.openBenefit(null)", "fben-nome", True), ("T.openBenefit('bn-vip')", "fben-nome", True), ("T.openBenefit(null, false, { tipo: 'milhas' })", "fben-nome", True),
    ("T.openBenefit('bn-voa')", "fben-nome", True), ("T.openGoal(null)", "fmeta-gain", True), ("T.openGoal('mt-1')", "fmeta-gain", False), ("T.openNewPassword()", "password-form-name", False))


@unittest.skipUnless(sync_playwright, "precisa do playwright")
class _Dialogs(_Screens):
    def home(self, **more):
        d = dict(bancos=BANKS, investimentos=[CDB, BOX], recorrencias=[LIGHT], lancamentos=[GROCERY], beneficios=[VIP, FLIES], metas=[META], categorias=[PET])
        d.update(more)
        return base(**d)

    def dialog(self, code_id):
        self.js("(T.closeSheet(true), true)")
        self.pg.wait_for_timeout(260)
        self.js(f"({code_id}, true)")
        self.pg.wait_for_timeout(260)  # a janela sobe


class TestNameFirst(_Dialogs):
    def name(self, id):
        """[o campo é o primeiro da janela, não fecha, aparece] do nome."""
        return self.js("""(() => { const e = document.getElementById(a), c = e && e.closest('.form-field'), corpo = c && c.closest('.dialog-body');
            return c ? [[...corpo.children].filter(x => !x.matches('.fold-all-line'))[0] === c, !c.matches('.fold-c') && !c.querySelector('.lbl[role="button"]'), e.getClientRects().length > 0 && c.getBoundingClientRect().top < innerHeight] : null; })()""", id)

    def test_em_toda_janela_que_cria_ou_edita(self):
        self.open_(self.home())
        for w in (390, 1280):
            self.width(w)
            for code_id, id, bring in DIALOGS:
                with self.subTest(janela=code_id, largura=w):
                    self.dialog(code_id)
                    self.assertEqual(self.name(id), [True, True, True])
                    self.assertEqual(self.account("#sheets .imp-field"), int(bring))
                    # o Fechar tudo não esconde o nome
                    if self.account("#sheets .dialog-header .fold-all-button:not([hidden])"):
                        self.click("#sheets .dialog-header .fold-all-button")
                        self.assertEqual(self.name(id), [True, True, True], "com tudo fechado")
                        self.click("#sheets .dialog-header .fold-all-button")

    def test_a_revisao_do_investimento_que_a_ia_leu(self):
        self.open_(self.home())
        self.js("(T.AIS = { dica: 'invest', etapa: 'lendo', texto: '', arquivo: null, invs: [a], itens: [] }, T.openSheet(T.buildAI), T.reviseInvestItem(0), true)", WAS_READ)
        self.pg.wait_for_timeout(260)
        self.assertEqual(self.sheet(), "Revisar investimento novo")
        self.assertEqual(self.name("iae-nome"), [True, True, True])
        self.assertEqual(self.js("[...document.querySelectorAll('#sheets .dialog-body > .form-field')].slice(0, 2).map(c => c.querySelector('label').textContent.trim().split('·')[0])"), ["Nome", "Valor de hoje"])

    def test_o_tab_comeca_no_nome(self):
        """No computador, o Tab depois do X vai para o nome: a ordem é a da tela."""
        self.open_(self.home())
        self.width(1280)
        for code_id, id, _ in DIALOGS:
            with self.subTest(janela=code_id):
                self.dialog(code_id)
                self.js("(document.querySelector('#sheets .dialog-header [data-a=\"fechar\"]').focus(), true)")
                self.pg.keyboard.press("Tab")
                self.assertEqual(self.js("document.activeElement.id"), id)

    def test_o_proximo_lancamento_comeca_na_descricao(self):
        self.open_(self.home(lancamentos=[]))
        self.dialog("T.openEntry(null, { tipo: 'despesa' })")
        self.fill_in("#lf-desc", "Padaria")
        self.fill_in("#lf-value", "1550")
        self.click("#sheets .dialog-footer .btn.other")
        self.assertEqual(self.js("[document.activeElement.id, document.querySelector('#lf-desc').value, document.querySelector('#lf-value').value]"), ["lf-desc", "", ""])
        self.assertEqual([(x["descricao"], x["valor"]) for x in self.data()["lancamentos"]], [("Padaria", 15.5)])

    def test_as_linhas_em_volta_do_nome(self):
        """O nome tem a linha fina embaixo e nenhuma em cima; nenhuma linha dobrada entre ele e o que vem depois."""
        self.open_(self.home())
        for code_id, id, _ in DIALOGS:
            with self.subTest(janela=code_id):
                self.dialog(code_id)
                self.assertEqual(self.js("""(() => { const c = document.getElementById(a).closest('.form-field'), px = (e, k) => e ? parseFloat(getComputedStyle(e)[k]) : 0, prox = c.nextElementSibling;
                    return [px(c, 'borderTopWidth'), px(c, 'borderBottomWidth') && px(prox, 'borderTopWidth') ? 'dobrada' : '']; })()""", id), [0, ""])

    def test_as_milhas_alinhadas(self):
        """O Saldo e o Nível lado a lado: os títulos na mesma altura e os campos com 50 px."""
        self.open_(self.home())
        self.dialog("T.openBenefit('bn-voa')")
        self.assertEqual(self.js("""[...document.querySelectorAll('#sheets .duo')].filter(d => d.querySelector('#fben-balance, #fben-asks')).map(d => { const y = s => [...d.querySelectorAll(s)].map(e => Math.round(e.getBoundingClientRect().top)), t = y('label');
            return [t[0] === t[1], [...d.querySelectorAll('.prefix, :scope > div > .inp')].map(e => Math.round(e.getBoundingClientRect().height))]; })"""), [[True, [50, 50]], [True, [50, 50]]])

    def test_da_para_ler_nos_dois_temas(self):
        self.open_(self.home())
        for theme_name in ("claro", "escuro"):
            self.theme_name(theme_name)
            for code_id, _, _ in DIALOGS[:1] + DIALOGS[5:7] + DIALOGS[11:12]:
                with self.subTest(tema=theme_name, janela=code_id):
                    self.dialog(code_id)
                    self.assertEqual(self.pg.evaluate(CONTRAST, "#sheets .dialog-body > *:nth-child(-n+3) *"), [])


def item(k, **more):
    return dict({"_k": k, "marcado": True, "tipo": "despesa", "descricao": "Mercado", "valor": 80, "data": "2026-10-29", "conta": "k-ana", "noCartao": True, "categoria": "mercado"}, **more)


IN_INSTALLMENTS = item(0, descricao="Loja Lua", valor=64.35, data="2026-10-28", parcela_atual=1, parcelas_total=3)
OPC = "#sheets .dialog-body > .form-field[data-options]"


class TestOptions(_Dialogs):
    """e "sempre vale para todos"."""

    def check(self, items, invs=()):
        self.js("(T.closeSheet(true), true)")
        self.pg.wait_for_timeout(260)
        self.js("(T.AIS = { dica: 'caixa', etapa: 'revisao', texto: '', arquivo: null, invs: a.invs, itens: a.itens, situacao: 'auto', futuras: true }, T.openSheet(T.buildAI), true)",
                {"itens": list(items), "invs": list(invs)})
        self.pg.wait_for_timeout(260)

    def closed(self, sel):
        return self.js("(() => { const l = document.querySelector(a + ' > .lbl'), v = l.querySelector('.fl-val'); return [l.parentElement.matches('.shut'), v && getComputedStyle(v).display !== 'none' ? v.textContent.trim() : '']; })()", sel)

    def test_e_o_ultimo_campo_e_diz_o_que_esta_ligado(self):
        self.open_(self.home(lancamentos=[]))
        for w in (390, 320, 1280):
            self.width(w)
            with self.subTest(largura=w):
                self.check([IN_INSTALLMENTS, item(1)])
                self.assertEqual(self.js("[...document.querySelector('#sheets .dialog-body').children].at(-1).matches('[data-options]')"), True, "o último antes do pé")
                self.assertEqual(self.text(OPC + " > .lbl").split("·")[0].strip(), "Opções")
                self.assertEqual(self.js("[...document.querySelectorAll(a + ' .sw')].map(b => [b.getAttribute('role'), b.getAttribute('aria-checked'), b.getAttribute('aria-label')])", OPC),
                                 [["switch", "true", "Lançar as próximas parcelas"]])
                self.assertEqual(self.closed(OPC), [False, ""])
                self.click(OPC + " > .lbl")
                self.assertEqual(self.closed(OPC), [True, "· Lançar as próximas parcelas"])
                self.assertEqual(self.account(OPC + " .sw:visible"), 0)
                self.click(OPC + " > .lbl")
                self.click(OPC + " .sw")
                self.click(OPC + " > .lbl")
                self.assertEqual(self.closed(OPC), [True, "· Nenhuma"])
                self.click(OPC + " > .lbl")

    def test_o_desenho(self):
        """18 px da lista até o título; a chave no quadro recuado, um tom acima da janela; nada passa da largura."""
        self.open_(self.home(lancamentos=[]))
        for w in (390, 320, 1000, 1280):
            for theme_name in ("claro", "escuro"):
                self.width(w)
                self.theme_name(theme_name)
                with self.subTest(largura=w, tema=theme_name):
                    self.check([IN_INSTALLMENTS, item(1)])
                    r = self.js("""(() => { const o = document.querySelector(a), q = o.querySelector('.sub-box'), t = o.querySelector('.lbl'), l = document.querySelector('#sheets .ai-items').getBoundingClientRect(), b = q.getBoundingClientRect(), c = o.getBoundingClientRect(), k = document.querySelector('#sheets .dialog-body');
                        return { vao: Math.round(t.getBoundingClientRect().top + parseFloat(getComputedStyle(t).paddingTop) - l.bottom), recuo: Math.round(b.left - c.left), direita: Math.round(c.right - b.right), fundo: getComputedStyle(q).backgroundColor !== getComputedStyle(document.querySelector('#sheets .page-sheet')).backgroundColor, sobra: k.scrollWidth - k.clientWidth }; })()""", OPC)
                    self.assertEqual(r, {"vao": 18, "recuo": 10 if w == 320 else 26, "direita": 0, "fundo": True, "sobra": 0})
                    self.assertEqual(self.pg.evaluate(CONTRAST, OPC + " *"), [])

    def test_sem_parcela_nao_aparece_e_com_investimento_fica_no_fim(self):
        self.open_(self.home(lancamentos=[]))
        self.check([item(0)])
        self.assertEqual(self.account(OPC), 0)
        self.check([IN_INSTALLMENTS], [dict(WAS_READ, marcado=True, _k=1)])
        self.assertEqual(self.texts("#sheets .ai-sec"), ["Lançamentos", "Investimentos"])
        self.assertTrue(self.js("[...document.querySelector('#sheets .dialog-body').children].at(-1).matches('[data-options]')"), "depois dos investimentos")

    def test_ligada_e_desligada_no_que_grava(self):
        for is_enabled, awaited in ((True, ["1/3", "2/3", "3/3"]), (False, ["1/3"])):
            with self.subTest(ligada=is_enabled):
                self.open_(self.home(lancamentos=[]))
                self.check([IN_INSTALLMENTS])
                if not is_enabled:
                    self.click(OPC + " .sw")
                self.click('#sheets .dialog-footer [data-a="ia-salvar"]:not([data-mais])')
                self.assertEqual(sorted(x["parcela"] for x in self.data()["lancamentos"]), awaited)

    def test_a_chave_da_senha_fica_no_campo_dela(self):
        """O Guardar para as próximas faturas é da Senha do PDF: fecha junto, e a senha não aparece com o campo fechado."""
        self.open_(self.home())
        self.js("(T.AIS = { dica: 'caixa', etapa: 'entrada', so: 'imagem', texto: '', erro: '', pedeSenha: true, senha: '12345', arquivo: { pdf: true, nome: 'fatura.pdf' }, invs: [], itens: [] }, T.openSheet(T.buildAI), true)")
        self.pg.wait_for_timeout(260)
        self.assertEqual(self.account('#sheets .ai-password [data-a="ias-guardar"]'), 1)
        self.click("#sheets .ai-password > .lbl")
        self.assertEqual(self.closed("#sheets .ai-password"), [True, "· ••••"])
        self.assertEqual(self.account('#sheets [data-a="ias-guardar"]:visible'), 0)
        self.click("#sheets .ai-password > .lbl")

    def test_nenhuma_chave_solta_nas_janelas(self):
        self.open_(self.home())
        tabs = ("cartoes", "global")
        for code_id in [j[0] for j in DIALOGS] + ["T.openHours(null)"]:
            self.dialog(code_id)
            for tab in tabs if "openBank" in code_id else ("",):
                if tab:
                    self.js("(document.querySelectorAll('#sheets [data-a=\"bc-aba\"]').forEach(b => b.dataset.v === a && b.click()), true)", tab)
                with self.subTest(janela=code_id, aba=tab):
                    self.assertEqual(self.js("[...document.querySelectorAll('#sheets .dialog-body .sw')].filter(b => !b.closest('.form-field')).map(b => b.getAttribute('aria-label'))"), [])


class TestClosedField(_Dialogs):
    """Fechado, o campo diz o que está nele, e não uma parte."""

    def value(self, title):
        return self.js("(() => { const l = [...document.querySelectorAll('#sheets .fold-c > .lbl')].find(x => x.textContent.trim().startsWith(a)), v = l.querySelector('.fl-val'); return v ? v.textContent.trim() : ''; })()", title)

    def test_o_horario_das_horas(self):
        self.open_(self.home(ajustes={"hora_on": True, "hora_valor": 50}))
        self.dialog("T.openHours(null)")
        self.assertEqual(self.value("Horário"), "· Nenhum", "sem o início e o fim, nem a pausa")
        for ini, end, pause, says in (("07:30", "17:30", "60", "· 07:30 às 17:30, 1 h de pausa"), ("08:00", "12:00", "0", "· 08:00 às 12:00, sem pausa"), ("08:00", "17:15", "90", "· 08:00 às 17:15, 1h30 de pausa")):
            with self.subTest(diz=says):
                self.fill_in("#hf-ini", ini)
                self.fill_in("#hf-end", end)
                self.click(f'#sheets [data-a="hf-pausa"][data-v="{pause}"]')
                self.click("#sheets .hf-schedule > .lbl")
                self.assertEqual(self.value("Horário"), says)
                # a Pausa é do Horário: fecha junto, e não tem a seta de um campo
                self.assertEqual(self.account("#sheets .hf-schedule > *:visible"), 1)
                self.click("#sheets .hf-schedule > .lbl")
                self.assertEqual(self.account("#sheets .hf-schedule > .lbl"), 1)

    def test_as_pessoas_do_banco(self):
        self.open_(self.home())
        self.dialog("T.openBank('b-azul')")
        self.assertEqual(self.value("Quem tem conta"), "· Ana, Beto")
        self.js("(document.querySelector('#sheets [data-a=\"bc-aba\"][data-v=\"cartoes\"]').click(), true)")
        self.assertEqual(self.value("Quem tem conta"), "· Ana, Beto", "com a aba Cartões aberta também")
        self.dialog("T.openBank(null)")
        self.fill_in('#sheets [data-fbc="pessoa"]', "")
        self.click("#sheets [data-valor=pessoas] > .lbl")
        self.assertEqual(self.value("Quem tem conta"), "· Ninguém")
        self.click("#sheets [data-valor=pessoas] > .lbl")

    def test_o_mesmo_espaco_antes_do_escolhido(self):
        """No Lançar horas, o «·» ficava a 14 px do título; nos outros campos, a 6 px."""
        self.open_(self.home(ajustes={"hora_on": True, "hora_valor": 50}))
        self.dialog("T.openHours(null)")
        self.assertEqual(self.js("[...document.querySelectorAll('#sheets .fold-c > .lbl')].map(l => [getComputedStyle(l).display, l.querySelectorAll('svg').length])"), [["block", 1]] * 4)


# as fileiras de botões de escolha que não vão de um lado ao outro do campo. As que dividem a linha com outra coisa (o Perde ou
# Valoriza ao lado do %) ficam de fora, e a última linha de uma grade pode ter menos botões, do mesmo tamanho dos de cima
SHORT_LANES = """(() => {
  const ve = e => e.getClientRects().length > 0 && getComputedStyle(e).visibility !== 'hidden', q = e => e.getBoundingClientRect(), sai = [];
  const raiz = [...document.querySelectorAll('#sheets .page-sheet')].at(-1) || document.querySelector('#app');
  for (const f of raiz.querySelectorAll('.seg, .chips, [role="radiogroup"]')) {
    const bs = [...f.querySelectorAll('button')].filter(ve), p = f.parentElement;
    if (!ve(f) || !bs.length || [...p.children].some(x => x !== f && ve(x) && Math.min(q(x).bottom, q(f).bottom) - Math.max(q(x).top, q(f).top) > 6)) continue;
    const c = getComputedStyle(p), larg = p.clientWidth - parseFloat(c.paddingLeft) - parseFloat(c.paddingRight);
    const linha = bs.filter(b => Math.abs(q(b).top - q(bs[0]).top) < 8), vai = Math.max(...linha.map(b => q(b).right)) - Math.min(...linha.map(b => q(b).left));
    if (q(f).width < larg - 2 || vai < larg - 14) sai.push([bs[0].textContent.trim().slice(0, 24), Math.round(vai), Math.round(larg)]);
  }
  return sai; })()"""


class TestFullWidth(_Dialogs):
    """Os botões ocupam a largura inteira da tela."""
    SCREEN_LIST = (dict(tab="caixa", cxModo="lista"), dict(tab="caixa", cxModo="fluxo"), dict(tab="caixa", cxModo="categorias"), dict(tab="investimentos", sec="lista"), dict(tab="investimentos", sec="evolucao"),
             dict(tab="mais", maisTela="graficos"), dict(tab="mais", maisTela="relatorio", relAba="ob"), dict(tab="mais", maisTela="config", maisAba="aparencia"),
             dict(tab="mais", maisTela="config", maisAba="opcoes"), dict(tab="mais", maisTela="config", maisAba="integracoes"), dict(tab="mais", maisTela="config", maisAba="dados"))
    MORE = ("T.openTransfer('i-cdb')", "T.openInvest('i-cdb')", "T.openHours(null)", "T.openPeriod()", "T.openMonthCat()")

    def test_nas_janelas(self):
        self.open_(self.home(ajustes={"hora_on": True, "hora_valor": 50}))
        for code_id in [j[0] for j in DIALOGS] + list(self.MORE):
            self.dialog(code_id)
            for w in (390, 320, 1000, 1280):
                with self.subTest(janela=code_id, largura=w):
                    self.width(w)
                    self.pg.wait_for_timeout(60)  # as fileiras se arrumam na largura nova
                    self.assertEqual(self.js(SHORT_LANES), [])

    def test_nas_telas(self):
        self.open_(self.home(ajustes={"hora_on": True, "hora_valor": 50}))
        for w in (390, 320, 1000, 1280):
            self.width(w)
            for ui in self.SCREEN_LIST:
                with self.subTest(tela=ui, largura=w):
                    self.at(**ui)
                    self.assertEqual(self.js(SHORT_LANES), [])

    def test_o_campo_sozinho_na_linha(self):
        """No Novo benefício, o Quantos ocupava metade da linha, com a outra metade vazia; com o Valor, a moeda fica ao lado."""
        self.open_(self.home())
        for w in (390, 1280):
            self.width(w)
            with self.subTest(largura=w):
                self.dialog("T.openBenefit(null)")
                wid = "['#fben-nome', '.prefix:has(#fben-total)'].map(s => Math.round(document.querySelector('#sheets ' + s).getBoundingClientRect().width))"
                name, total = self.js(wid)
                self.assertEqual(total, name)
                self.click('#sheets [data-k="tipo"][data-v="saldo"]')
                name, total = self.js(wid)
                self.assertEqual(self.js("[...document.querySelectorAll('#sheets [data-k=\"moeda\"]')].map(b => b.textContent.trim())"), ["Reais", "Dólares"])
                self.assertLess(total, name / 2, "o valor e a moeda dividem a linha")

    def test_o_tudo_da_transferencia(self):
        """Sozinho na linha, parava em 280 px."""
        self.open_(self.home())
        for w in (390, 320, 1280):
            self.width(w)
            with self.subTest(largura=w):
                self.dialog("T.openTransfer('i-cdb')")
                self.assertEqual(self.js("(q => [Math.round(q('.prefix').width - q('[data-a=\"tr-tudo\"]').width), Math.round(q('[data-a=\"tr-tudo\"]').height) >= 44])(s => document.querySelector('#sheets .dialog-body > .form-field ' + s).getBoundingClientRect())"),
                                 [0, True], "a mesma largura do valor em cima")
                self.click('#sheets [data-a="tr-tudo"]')
                self.assertEqual(self.account('#sheets [data-a="tr-tudo"].on'), 1)


if __name__ == "__main__":
    unittest.main()
