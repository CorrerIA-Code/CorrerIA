"""Tela: os cantos que nenhum outro teste alcança: o endereço que chega com uma janela aberta, o campo que se apaga, o número
fora do que vale, o pedido que falha no meio de uma ação, o aparelho que não guarda nada (janela anônima) e o teclado do
celular, que só abre com o toque da pessoa. Dados inventados (Ana, Beto, Banco Azul)."""
import unittest

from tests import test_screen_system as TS
from tests.screen_base import BANKS, base
from tests.test_screen_cases import TYPE_IN, Cases

setUpModule, tearDownModule = TS.setUpModule, TS.tearDownModule

TV = {"id": "i2", "nome": "TV", "tipo": "bens", "valor": 2000, "data_valor": "2026-11-02", "indexador": "deprecia", "taxa": 10, "liquidez": "diaria", "titular": "meu"}
CDB = {"id": "i1", "nome": "CDB Azul", "tipo": "cdb", "banco": "b-azul", "valor": 1000, "data_valor": "2026-11-02", "indexador": "cdi_pct", "taxa": 100, "liquidez": "diaria", "titular": "meu"}
SALARY = {"id": "r-sal", "tipo": "receita", "descricao": "Salário", "valor": 4000, "dia": 5, "categoria": "c-salario", "inicio": "2026-01", "conta": "k-ana"}
CLOUD = {"id": "r-nuvem", "tipo": "despesa", "descricao": "Nuvem Sol", "valor": 30, "dia": 1, "categoria": "c-assinaturas", "inicio": "2026-01", "conta": "k-ana", "cartao": True}


class Corners(TS.SystemScreen):
    wait_notice = Cases.wait_notice

    def home(self, **settings):
        self.open_(base(bancos=BANKS, investimentos=[CDB, TV], recorrencias=[SALARY, CLOUD],
                        lancamentos=[{"id": "l1", "tipo": "despesa", "descricao": "Feira", "valor": 80, "data": "2026-11-01", "categoria": "c-mercado", "conta": "k-verde", "pago": True}],
                        ajustes=settings))

    def type_into(self, ds, value, kind=""):
        return self.js(f"({TYPE_IN})(a)", [ds, value, kind])

    def play_on(self, a, **ds):
        """Um toque num botão com esta ação, onde quer que ele esteja na tela."""
        self.js("""(([a, ds]) => { const b = document.createElement('button'); b.dataset.a = a; Object.assign(b.dataset, ds); document.body.appendChild(b); b.click(); b.remove(); return true; })(a)""", [a, ds])
        self.wait()

    def change_in(self, html, value):
        return self.js("""(([h, v]) => { const d = document.createElement('div'); d.hidden = true; d.innerHTML = h; document.body.appendChild(d);
            const e = d.querySelector('input, select'); e.value = v; e.dispatchEvent(new Event('change', { bubbles: true })); const r = e.value; d.remove(); return r; })(a)""", [html, value])


class TestAddress(Corners):
    """O toque num aviso, na barra lateral ou no Procurar chega como um endereço, também com uma janela aberta: ela fecha e a
    tela certa aparece."""

    def test_cada_endereco_fecha_a_janela_de_antes(self):
        self.home(hora_on=True, hora_fixo="r-sal")
        where = "[T.S.ui.tab, T.S.ui.tab === 'mais' ? T.S.ui.maisTela : null, !!T.TOP_SHEET]"
        for r, awaited in (("/oportunidades", ["mais", "invest", False]), ("/agora", ["inicio", None, False]), ("/beneficios", ["mais", "beneficios", False]),
                            ("/promocoes", ["mais", "beneficios", False]), ("/caixa", ["caixa", None, False]), ("/investimentos", ["investimentos", None, False]),
                            ("/graficos", ["mais", "graficos", False]), ("/relatorio", ["mais", "relatorio", False]), ("/buscar", ["investimentos", None, False]),
                            ("/banco/b-azul", ["investimentos", None, False]), ("/pessoa/Beto", ["investimentos", None, False])):
            with self.subTest(endereco=r):
                self.js("(T.closeSheet(true), T.openPeriod(), T.HA_ROUTE = a, T.goToHARoute(), true)", r)
                self.wait()
                self.assertEqual(self.js(where), awaited)
        self.js("(T.openPeriod(), T.HA_ROUTE = '/horas', T.goToHARoute(), true)")
        self.wait()
        self.assertTrue(self.js("!!T.HF"), "o aviso das horas abre a janela delas")
        self.js("(T.closeSheet(true), T.HA_ROUTE = '/novo/banco', T.goToHARoute(), true)")
        self.wait()
        self.assertEqual(self.sheet(), "Novo banco")
        self.js("(T.HA_ROUTE = '/novo/despesa', T.goToHARoute(), true)")
        self.wait()
        self.assertEqual((self.sheet(), self.levels_list()), ("Nova despesa", 1), "uma janela só, não uma em cima da outra")

    def test_um_lancamento_pelo_endereco(self):
        self.home()
        for r, title in (("/lancamento/l1", "Despesa"), ("/lancamento/v%3Ar-nuvem%3A2026-11", None)):
            self.js("(T.closeSheet(true), T.HA_ROUTE = a, T.goToHARoute(), true)", r)
            self.wait()
            self.assertIsNotNone(self.sheet(), r)
            if title:
                self.assertEqual(self.sheet(), title)
        for r in ("/lancamento/nada", "/lancamento/v:r-que-saiu:2026-11", "/lancamento/%E0%A4%A"):
            self.js("(T.closeSheet(true), T.HA_ROUTE = a, T.goToHARoute(), true)", r)
            self.assertEqual((self.notice(), self.sheet()), ("Este lançamento não existe mais.", None), r)
        before = self.js("JSON.stringify(T.S.ui)")
        self.js("(T.HA_ROUTE = '/ir/%E0%A4%A', T.goToHARoute(), T.HA_ROUTE = '/qualquer', T.goToHARoute(), T.goToHARoute(), true)")
        self.assertEqual(self.js("JSON.stringify(T.S.ui)"), before, "um endereço quebrado ou que não há só abre o app")


class TestSelfClearingField(Corners):
    """Apagar o que estava num campo de dinheiro deixa zero, nunca o valor de antes; e um campo sem a janela dele não faz nada."""

    def test_a_vista_ou_parcelado(self):
        self.home()
        self.js("(T.openCashPrice(300, 3), true)")
        self.wait()
        for k in ("total", "avista"):
            if self.account(f'#sheets [data-av="{k}"]'):
                self.assertEqual(self.type_into({"av": k}, "12345"), "123,45")
                self.assertEqual((self.type_into({"av": k}, ""), self.js(f"T.AV.{k}")), ("", 0))
        self.assertEqual(self.type_into({"av": "vezes"}, "12x4"), "124")

    def test_cofrinho_financiamento_e_pagamento(self):
        self.home()
        self.js("(T.S.d.cofrinhos = [{ id: 'cf1', nome: 'Beto', mov: [] }], T.openSafe('cf1'), T.openSafeMove(1), true)")
        self.wait()
        self.assertEqual((self.type_into({"cof": "valor"}, "5000"), self.js("T.FCOF.valor")), ("50,00", 50))
        self.assertEqual((self.type_into({"cof": "valor"}, ""), self.js("T.FCOF.valor")), ("", 0))
        self.js("(T.closeSheet(true), T.openFinForm(null), true)")
        self.wait()
        self.assertEqual((self.type_into({"fin": "valor"}, "250000"), self.js("T.FFIN.valor")), ("2.500,00", 2500))
        self.assertEqual((self.type_into({"fin": "valor"}, ""), self.js("T.FFIN.valor")), ("", 0))
        self.assertEqual(self.type_into({"fin": "juros"}, "1.5,2x"), "1,52")
        self.js("(T.closeSheet(true), T.openPay('v:r-nuvem:2026-11'), true)")
        self.wait()
        if self.js("!!T.PG"):
            self.assertEqual((self.type_into({"pg": "valor"}, "3100"), self.type_into({"pg": "valor"}, "")), ("31,00", ""))

    def test_as_partes_e_os_valores_do_lancamento(self):
        self.home()
        self.js("(T.openEntry(null, { tipo: 'receita' }), T.LF.partes = [{ descricao: 'Bônus', valor: 10 }], true)")
        self.wait()
        self.assertEqual((self.type_into({"lfp": "valor", "i": "0"}, "2050"), self.js("T.LF.partes[0].valor")), ("20,50", 20.5))
        self.assertEqual((self.type_into({"lfp": "valor", "i": "0"}, ""), self.js("T.LF.partes[0].valor")), ("", 0))
        self.type_into({"lfp": "descricao", "i": "0"}, "Prêmio")
        self.type_into({"lfp": "descricao", "i": "7"}, "Nada")
        self.assertEqual(self.js("T.LF.partes.map(p => p.descricao)"), ["Prêmio"])
        for k in ("irVolta", "rxValor", "rbEspera"):
            self.assertEqual((self.type_into({"lf": k}, "1234"), self.js(f"T.LF.{k}")), ("12,34", 12.34), k)
            self.assertEqual((self.type_into({"lf": k}, ""), self.js(f"T.LF.{k}")), ("", 0), k)

    def test_o_nivel_do_banco_que_nao_esta_na_lista(self):
        """O Outro do nível vira um campo de texto; uma opção da lista fica guardada na conta."""
        self.home()
        self.js("(T.openBank('b-azul'), true)")
        self.wait()
        self.change_level("nivel", "Ouro")
        self.assertEqual(self.js("T.FB.contas[0].nivel"), "Ouro")
        self.change_level("meta_nivel", "Black")
        self.assertEqual(self.js("T.FB.contas[0].meta_nivel"), "Black")
        self.change_level("nivel", "__outro")
        self.assertEqual(self.js("[T.FB.contas[0].nivel, T.FB.contas[0]._outro.nivel]"), ["", True])
        self.change_level("nivel", "x", i="9")

    def change_level(self, k, v, i="0"):
        self.js("""(([k, v, i]) => { const s = document.createElement('select'); s.dataset.fbcs = k; s.dataset.i = i; s.innerHTML = `<option value="${v}">x</option>`;
            document.body.appendChild(s); s.value = v; s.dispatchEvent(new Event('input', { bubbles: true })); s.remove(); return true; })(a)""", [k, v, i])
        self.wait()


class TestOutsideValid(Corners):
    def test_o_numero_que_nao_serve_volta_ao_de_antes(self):
        self.home(op_simular=10000, op_dias=3, op_pre=12.5, reserva_meta=6, conta_aviso_dias=3)
        for html, v, sentence, back in (("<input data-op-simular>", "abc", "Use um valor a partir de R$ 100.", "10.000"), ("<input data-op-dias>", "0", "Use de 1 a 30 dias.", "3"),
                                      ("<input data-reserva-meta>", "7 meses", "Use de 1 a 60 meses.", "6"), ("<input data-reserva-meta>", "61", "Use de 1 a 60 meses.", "6"),
                                      ('<input data-outro-dias="conta_aviso_dias">', "31", "Use de 1 a 30 dias.", "3"), ('<input data-outro-dias="conta_aviso_dias">', "x", "Use de 1 a 30 dias.", "3"),
                                      ('<input data-op-alvo="op_pre">', "99", "Use um número de 1 a 60.", "12,5"), ('<input data-op-alvo="op_ipca">', "99", "Use um número de 0 a 30.", "")):
            with self.subTest(campo=html, valor=v):
                self.assertEqual((self.change_in(html, v), self.notice()), (back, sentence))
        self.wait()
        a = self.data()["ajustes"]
        self.assertEqual((a["op_simular"], a["op_dias"], a["op_pre"], a["reserva_meta"], a["conta_aviso_dias"]), (10000, 3, 12.5, 6, 3), "nada disso foi guardado")

    def test_sem_escolha_nenhuma_volta_ao_de_inicio(self):
        self.home()
        self.js("(delete T.S.d.ajustes.op_simular, delete T.S.d.ajustes.op_dias, delete T.S.d.ajustes.reserva_meta, true)")
        self.assertEqual([self.change_in(h, "0") for h in ("<input data-op-simular>", "<input data-op-dias>", "<input data-reserva-meta>")], ["10.000", "1", "6"])
        self.change_in("<input data-op-dias>", "1")
        self.assertNotIn("op_dias", self.js("T.S.d.ajustes"), "um dia já é o de início: nada a guardar")

    def test_o_dia_do_aviso_das_horas(self):
        self.home(hora_on=True, hora_fixo="r-sal")
        self.js("(delete T.S.d.ajustes.hora_aviso_dias, true)")
        self.play_on("hora-aviso-dia", v="6")
        self.wait_notice("Dias salvos")
        self.assertEqual(self.data()["ajustes"]["hora_aviso_dias"], [1, 2, 3, 4, 5, 6])
        for d in "12345":
            self.play_on("hora-aviso-dia", v=d)
        self.play_on("hora-aviso-dia", v="6")
        self.assertEqual((self.notice(), self.data()["ajustes"]["hora_aviso_dias"]), ("Escolha pelo menos um dia.", [6]))

    def test_o_salario_por_hora_comeca_com_o_recebimento_fixo(self):
        self.home()
        self.play_on("ajuste", k="hora_on")
        self.assertEqual(self.data()["ajustes"].get("hora_fixo"), "r-sal")
        self.open_(base(bancos=BANKS))
        self.play_on("ajuste", k="hora_on")
        self.assertFalse(self.data()["ajustes"].get("hora_fixo"), "sem nenhum recebimento fixo, a pessoa escolhe depois")


class TestFailingRequest(Corners):
    """O erro do servidor no meio de uma ação aparece inteiro, e a tela continua como estava."""

    def fail_now(self, name, action, sentence, prepares="true", **ds):
        self.js(f"(window.__antes = T.api.{name}, T.api.{name} = () => Promise.reject(new Error('Não foi desta vez.')), {prepares}, true)")
        try:
            self.play_on(action, **ds)
            if self.account("#sheets .dialog-footer .btn") and action == "restaurar":
                self.click('#sheets [data-a="confirma-ok"], #sheets .dialog-footer .btn.pri')
            self.wait_notice(sentence)
        finally:
            self.js(f"(T.api.{name} = window.__antes, true)")

    def test_cada_acao(self):
        self.home()
        self.fail_now("dadosEntendi", "dados-entendi", "Não foi desta vez.")
        self.fail_now("benefitsBatchStop", "lote-parar", "Não foi desta vez.")
        self.fail_now("indices", "indices-auto", "Não foi desta vez.")
        self.fail_now("backup", "backup", "Não consegui criar o backup. Não foi desta vez.")
        self.fail_now("restaurar", "restaurar", "Não foi desta vez.", v="config-1.json")

    def test_abrir_o_buscar_e_o_periodo_seguinte_das_horas(self):
        self.home(hora_on=True, hora_fixo="r-sal")
        self.play_on("buscar")
        self.assertEqual(self.js("[T.S.ui.tab, document.activeElement.id]"), ["investimentos", "q"])
        self.js("(T.openViewHours(), true)")
        self.wait()
        month = self.js("T.HV.ym")
        self.play_on("hv-mes", v="1")
        self.assertEqual(self.js("T.HV.ym"), month, "o mês que vem ainda não tem horas")
        self.play_on("hv-mes", v="-1")
        self.assertEqual(self.js("T.HV.ym"), "2026-10")

    def test_o_banco_comum_e_o_que_nao_esta_na_lista(self):
        self.home()
        self.js("(T.openBank(null), T.FB.codigo = '999', T.FB.ispb = '1', true)")
        self.wait()
        self.play_on("b-sug", v="Banco que ninguém conhece")
        self.assertEqual(self.js("[T.FB.nome, T.FB.codigo === undefined, T.FB.ispb === undefined]"), ["Banco que ninguém conhece", True, True], "o código do de antes não fica")

    def test_apagar_o_banco_com_um_fixo_na_fatura(self):
        """O fixo que já caiu na fatura vira a conta do vencimento dela, uma vez só."""
        self.home()
        self.js("(T.openBank('b-azul'), true)")
        self.wait()
        self.play_on("b-excluir")
        self.assertIn("As compras da fatura aberta viram contas a pagar no vencimento dela", self.sheet_text())
        self.click('#sheets .dialog-footer .btn.risk, #sheets .dialog-footer .btn.del, #sheets .dialog-footer .btn:last-child')
        self.wait()
        d = self.data()
        self.assertEqual([b["id"] for b in d["bancos"]], ["b-verde"])
        months = [x["competencia"] for x in d["lancamentos"] if x.get("recorrencia") == "r-nuvem"]
        self.assertEqual(len(months), len(set(months)))
        self.assertEqual(next(i for i in d["investimentos"] if i["id"] == "i1")["banco"], "")


class TestDeviceThatDoesNotStore(Corners):
    """A janela anônima (ou o navegador que não deixa guardar): dobrar um cartão e um campo vale só por agora, sem erro."""

    def setUp(self):
        self.home()
        self.js("""(window.__set = Storage.prototype.setItem, window.__get = Storage.prototype.getItem,
            Storage.prototype.setItem = Storage.prototype.getItem = () => { throw new Error('sem lugar'); }, T.CLOSED_LIST = null, T.FIELDS_F = null, true)""")

    def tearDown(self):
        self.js("(Storage.prototype.setItem = window.__set, Storage.prototype.getItem = window.__get, T.CLOSED_LIST = null, T.FIELDS_F = null, true)")
        super().tearDown()

    def test_dobrar_um_cartao_e_um_campo(self):
        self.js("(T.goTo('mais', 'aparencia', 'config'), true)")
        self.wait()
        hdr = "document.querySelector('#app .card > .more-head, #app .card > .rot')"
        before = self.js(f"{hdr}.getAttribute('aria-expanded')")
        self.js(f"(T.toggleFold({hdr}), true)")
        self.assertNotEqual(self.js(f"{hdr}.getAttribute('aria-expanded')"), before)
        self.js(f"(T.toggleFold({hdr}), true)")
        self.assertEqual(self.js(f"{hdr}.getAttribute('aria-expanded')"), before)
        self.js("(T.openEntry(null, { tipo: 'despesa' }), true)")
        self.wait()
        label_text = "document.querySelector('#sheets .fold-c > .lbl')"
        closed = self.js(f"{label_text}.parentElement.classList.contains('shut')")
        self.js(f"(T.toggleField({label_text}), true)")
        self.assertNotEqual(self.js(f"{label_text}.parentElement.classList.contains('shut')"), closed)

    def test_um_cartao_sem_nome_nao_dobra(self):
        self.assertTrue(self.js("""(() => { const c = document.createElement('section'); c.className = 'card'; c.innerHTML = '<div class="rot"></div>'; document.getElementById('app').appendChild(c);
            T.applyFolds(); T.toggleFold(c.firstChild); const r = !c.classList.contains('fold'); c.remove(); return r; })()"""))


class TestPreviewRefusal(Corners):
    """Na prévia (sem servidor), cada cadastro recusa o que o de verdade recusaria, com a mesma frase."""

    def error(self, call, arg=None):
        return self.js(f"(async a => {{ try {{ await {call}; return null; }} catch (e) {{ return e.message; }} }})(a)", arg)

    def test_open_finance(self):
        self.home(email=True, open_finance=True)
        code_id = "0a1b2c3d-1111-2222-3333-444455556666"
        self.assertEqual(self.error("T.api.banksChange({ id: 'x' })"), "Cole o Client ID do Meu Pluggy.")
        self.assertEqual(self.error("T.api.banksChange({ id: a, segredo: 'curto' })", code_id), "Cole o Client Secret do Meu Pluggy.")
        self.assertEqual(self.error("T.api.banksChange({ item: 'x' })"), "Cole o itemId da conexão, como está no Meu Pluggy.")
        self.assertIsNone(self.error("T.api.banksChange({ id: a, segredo: 'exemplo-de-teste', item: a })", code_id))
        self.assertEqual(self.js("[T.api._of.tem, T.api._of.bancos.length, !!T.api._of.atualizado_em]"), [True, 1, True])
        self.js("T.api.banksChange({ conta: a + '1', on: false })", code_id)
        self.assertEqual(self.js("T.api._of.bancos[0].contas.map(c => c.on)"), [False, True])
        self.js("T.api.banksChange({ tirar: a })", code_id)
        self.assertEqual(self.js("T.api._of.bancos"), [])
        self.js("T.api.banksChange({ apagar: true })")
        self.assertIsNone(self.js("T.api._of"))

    def test_conta_de_email_e_senhas(self):
        self.home(email=True)
        self.js("(T.api._mailboxes = undefined, T.api._passwords = undefined, true)")
        self.js("T.api.emailAccount({ tirar: 'nada' })")
        self.assertEqual(self.error("T.api.emailAccount({})"), "Escreva o e-mail inteiro, como ana@exemplo.com.")
        self.assertEqual(self.error("T.api.emailAccount({ email: 'ana@exemplo.com' })"), "Cole a senha de app.")
        for _ in range(2):
            self.assertIsNone(self.error("T.api.emailAccount({ email: 'ana@exemplo.com', senha: 'invento' })"))
        self.assertEqual(self.js("T.api._mailboxes.map(c => c.nome)"), ["ana@exemplo.com"], "a mesma conta não entra duas vezes")
        self.js("T.api.emailAccount({ tirar: T.api._mailboxes[0].id })")
        self.assertEqual(self.js("T.api._mailboxes"), [])
        self.assertEqual(self.js("T.api.senhas().then(r => r.senhas)"), [])
        self.js("T.api.passwordDelete('nada')")
        for v in (None, "  "):
            self.assertEqual(self.error("T.api.passwordNew('Cofre', a)", v), "Digite a senha.")
        self.js("T.api.passwordNew('', 'abc')")
        self.js("T.api.passwordNew('Cofre', 'invento1')")
        self.assertEqual(self.js("T.api.senhas().then(r => r.senhas.map(s => [s.nome, s.fim]))"), [["Senha", "••••"], ["Cofre", "••••o1"]])
        self.js("(T.api._passwords = undefined, T.api._mailboxes = undefined, true)")

    def test_o_que_ficou_de_um_email(self):
        self.home(email=True)
        self.assertEqual(self.error("T.api.emailAction('ler', 'nada')"), "Esse e-mail não está mais aqui.")
        self.assertEqual(self.error("T.api.emailRest('nada', { lancamentos: [], investimentos: [] })"), "Esse e-mail não está mais aqui.")
        self.js("(T.api._emails = [{ id: 'e1', estado: 'lido', resultado: { lancamentos: [{ a: 1 }, { a: 2 }] } }, { id: 'e2', estado: 'lido', resultado: { investimentos: [{ b: 1 }] } }], true)")
        try:
            self.js("T.api.emailRest('e1', { lancamentos: [1], investimentos: [] })")
            self.assertEqual(self.js("T.api._emails[0].resultado.lancamentos"), [{"a": 2}])
            self.js("T.api.emailRest('e2', { lancamentos: [], investimentos: [] })")
            self.assertEqual(self.js("[T.api._emails[1].estado, 'resultado' in T.api._emails[1]]"), ["feito", False])
        finally:
            self.js("(T.api._emails = undefined, true)")

    def test_o_procurar_de_todos_e_o_que_ele_achou(self):
        self.home()
        self.js("(T.api._lb = undefined, true)")
        self.assertEqual(self.js("T.api.benefitsBatchStop()"), {"lote": None, "achados": {}})
        self.js("(T.api._lb = undefined, true)")
        self.assertEqual(self.js("T.api.benefitsRemoveFind('conta:k-ana')"), {"lote": None, "achados": {}})
        self.assertIn("benefício de exemplo", self.js("T.api.benefitsExplain({}).then(r => r.descricao)"))
        self.assertEqual(self.error("T.api.readMiles({ texto: '' })"), "A IA não achou milhas aqui.")
        self.assertEqual(self.js("T.api.readMiles({ texto: 'milhas.exemplo.com/promo' }).then(r => r.url)"), "https://milhas.exemplo.com/promo")
        self.assertEqual(self.js("T.api.readMiles({ texto: 'https://milhas.exemplo.com' }).then(r => r.url)"), "https://milhas.exemplo.com")


class TestUndoAndTheme(Corners):
    def test_desfazer_so_o_que_foi_dele(self):
        """O que outro aparelho mudou depois fica; o que não tem id nunca é tocado."""
        r = self.js("""(() => { const antes = { lancamentos: [{ id: 'a', v: 1 }, { id: 'b', v: 1 }, { id: 'c', v: 1 }, { sem: 1 }, null] }, depois = { lancamentos: [{ id: 'b', v: 2 }, { id: 'c', v: 2 }, { id: 'n', v: 1 }] };
            for (const k of T.LISTS_UNDO) { antes[k] = antes[k] || []; depois[k] = depois[k] || []; }
            const d = { lancamentos: [{ id: 'b', v: 2 }, { id: 'c', v: 3 }, { id: 'n', v: 1 }, { sem: 2 }] }; T.undoFor(d, antes, depois); return d.lancamentos; })()""")
        self.assertEqual(r, [{"id": "a", "v": 1}, {"id": "b", "v": 1}, {"id": "c", "v": 3}, {"sem": 2}])

    def test_a_cor_de_antes_e_o_tema_de_antes(self):
        self.home(cor_dia=False, cor="#56aeff", tema="escuro")
        self.assertEqual(self.js("T.appColor()"), "#62B5FF", "o azul de antes vira o de agora")
        self.js("(T.S.d.ajustes.cor = 'azul', true)")
        self.assertEqual(self.js("T.appColor() === T.DEFAULT_SETTINGS.cor"), True)
        kept = self.js("localStorage.getItem('gerencia.tema')")
        self.js("(Object.keys(localStorage).filter(k => /tema$/.test(k)).forEach(k => localStorage.removeItem(k)), true)")
        self.assertEqual(self.js("T.themeHere()"), "escuro", "quem tinha escolhido para a casa toda continua com ele")
        self.js("(T.S.d.ajustes.tema = 'xadrez', true)")
        self.assertEqual(self.js("T.themeHere()"), "auto")
        self.js("(a => (a === null || localStorage.setItem('gerencia.tema', a), T.applyTheme(), true))(a)", kept)

    def test_o_mes_que_fecha_no_dia_do_salario(self):
        """Uma escolha que não serve (o dia fora do que vale, o fixo que saiu) volta ao jeito de sempre, sem quebrar as contas."""
        self.open_(base(bancos=BANKS, recorrencias=[SALARY], ajustes={"mes_fecha": "dia", "mes_dia": 40}))
        self.assertEqual(self.js("(c => [c.modo, c.dia])(T.closesCfg())"), ["dia", 10])
        self.open_(base(bancos=BANKS, recorrencias=[SALARY], ajustes={"mes_fecha": "salario", "mes_fixo": "r-sal"}))
        self.assertEqual(self.js("(c => [c.modo, c.dia])(T.closesCfg())"), ["salario", 5])
        self.open_(base(bancos=BANKS, ajustes={"mes_fecha": "salario", "mes_fixo": "r-sal"}))
        self.assertEqual(self.js("(c => [c.modo, c.dia])(T.closesCfg())"), ["ultimo", 31])

    def test_o_teste_gratis_que_outro_aparelho_ja_resolveu(self):
        self.home()
        self.js("(T.openFreebie('r-que-saiu'), true)")
        self.wait()
        self.assertIn("Esse teste já foi resolvido.", self.sheet_text())
        before = self.js("JSON.stringify(T.S.d)")
        self.js("(T.resolveFree('r-que-saiu', true), true)")
        self.assertEqual(self.js("JSON.stringify(T.S.d)"), before)

    def test_um_cofrinho_que_saiu_em_outro_aparelho(self):
        self.open_(base(bancos=BANKS, cofrinhos=[{"id": "cf1", "nome": "Beto", "mov": [{"id": "m1", "nome": "Mesada", "valor": 50, "data": "2026-11-01"}, {"id": "m2", "nome": "Gibi", "valor": -20, "data": "2026-11-01"}]}]))
        self.js("(T.openSafe('nada'), true)")
        self.assertIsNone(self.sheet())
        self.js("(T.openSafe('cf1'), true)")
        self.wait()
        self.assertEqual(self.sheet(), "Cofrinho de Beto")
        self.js("(T.S.d.cofrinhos = [], T.renderSheet(), T.openSafeMove(1), T.openWantSafe(), true)")
        self.assertIn("Esse cofrinho foi apagado em outro aparelho.", self.sheet_text())

    def test_um_dia_no_campo_de_data(self):
        """O mês do calendário abre no dia escrito; vazio, no de hoje ou no mais perto do que o campo aceita."""
        self.home()
        r = self.js("""(() => { const i = document.createElement('input'); i.id = 'dc-teste'; document.body.appendChild(i); const mes = (v, min, max) => { i.value = v; T.DC['dc-teste'] = { min, max, mes: null }; T.dcAction('dc-cal', 'dc-teste'); return T.DC['dc-teste'].mes; };
            const m = [mes('2026-05-10', '', ''), mes('', '', ''), mes('', '2027-02-01', ''), mes('', '', '2026-03-31')]; T.dcAction('dc-cal', 'dc-teste'); m.push(T.DC['dc-teste'].mes); delete T.DC['dc-teste']; i.remove();
            T.dcAction('dc-cal', 'dc-teste'); T.dcChoose('dc-teste', '2026-01-01'); return m; })()""")
        self.assertEqual(r, ["2026-05", "2026-11", "2027-02", "2026-03", None])


class TestCorrectBills(Corners):
    """As contas que não podem errar em silêncio: o acerto entre duas pessoas, a chave Pix, o código de barras e o que se guarda de
    um reembolso, com o que falta, o que não serve e o que está repetido."""

    def test_a_parte_de_cada_um(self):
        for value, x, part in ((10.01, {}, 5), (10.01, {"quanto": "tudo"}, 10.01), (10, {"quanto": "valor", "valor": 3.335}, 3.34), (10, {"quanto": "valor", "valor": 99}, 10),
                                (10, {"quanto": "valor"}, 0), (10, {"quanto": "valor", "valor": -4}, 0), (None, {}, 0)):
            self.assertEqual(self.js("T.splitShare(a[0], a[1])", [value, x]), part, (value, x))

    def test_o_acerto_so_com_o_que_da_para_acertar(self):
        def expense(i, **k):
            return {"id": f"g{i}", "tipo": "despesa", "descricao": f"Gasto {i}", "valor": 10, "data": "2026-11-01", "pago": True, "conta": "k-ana", "racha": {"com": "Beto", "pagou": "Ana"}, **k}
        ls = [expense(1), expense(2, racha={"com": "Ana", "pagou": "Beto"}, valor=4), expense(3, racha={"com": "Ana", "pagou": "Ana"}), expense(4, racha={"com": "", "pagou": "Ana"}), expense(5, racha={"com": "Beto", "pagou": "Ana", "ok": "2026-11-01"}),
              expense(6, data="2026-12-01"), expense(7, data=""), expense(8, pago=False), expense(9, tipo="receita"), expense(10, valor=0), expense(11, pulado=True), expense(12, racha=None), expense(13, descricao=None, valor=2)]
        self.open_(base(bancos=BANKS, lancamentos=ls))
        r = self.js("T.adjustments().map(p => [p.deve, p.recebe, p.valor, p.itens.map(i => [i.id, i.parte])])")
        self.assertEqual(len(r), 1)
        self.assertEqual(r[0][:3], ["Beto", "Ana", 4])
        self.assertEqual(sorted(map(tuple, r[0][3])), [("g1", 5), ("g13", 1), ("g2", -2)])
        self.js("(T.openPix('par-que-nao-ha'), true)")
        self.assertIsNone(self.sheet())
        self.js("(T.generatePix(), true)")

    def test_a_chave_pix(self):
        self.open_(base(bancos=BANKS, lancamentos=[{"id": "g1", "tipo": "despesa", "descricao": "Pizza", "valor": 60, "data": "2026-11-01", "pago": True, "conta": "k-ana", "racha": {"com": "Beto", "pagou": "Ana"}}]))
        self.js("(T.openPix(T.adjustments()[0].k), true)")
        self.wait()
        self.play_on("pix-gerar")
        self.assertIn("Escreva a chave Pix de quem recebe.", self.sheet_text())
        self.js("(window.__pix = T.api.pix, T.api.pix = () => Promise.resolve({ chave: 'ana@exemplo.com', tipo: 'e-mail', lado: 21, desenho: 'M0 0h1v1H0z', codigo: '0002EXEMPLO' }), T.PIX.chave = 'ana@exemplo.com', true)")
        try:
            self.play_on("pix-gerar")
            self.pg.wait_for_function("window.GERENCIA_TESTE.PIX.cod && !window.GERENCIA_TESTE.PIX.lendo")
            self.assertIn("Chave do tipo e-mail.", self.sheet_text())
            self.assertEqual(self.data()["ajustes"]["pix"], {"Ana": "ana@exemplo.com"})
            self.js("(T.closeSheet(true), T.openPix(T.adjustments()[0].k), true)")
            self.pg.wait_for_function("window.GERENCIA_TESTE.PIX.cod && !window.GERENCIA_TESTE.PIX.lendo")
            self.js("(T.PIX.lendo = true, T.generatePix(), T.PIX.lendo = false, true)")
        finally:
            self.js("(T.api.pix = window.__pix, true)")

    def test_o_codigo_de_barras(self):
        """Feitos aqui, com os dígitos certos: o de consumo (com e sem o valor), o do banco e o de cada erro."""
        self.home()
        consumption = """(seg, valor) => { const d = '8' + '1' + seg, dv = '67'.includes(seg) ? T.codeMod10 : x => T.codeMod11(x, false); const resto = String(Math.round(valor * 100)).padStart(11, '0') + '1'.repeat(29); return d + dv(d + resto) + resto; }"""
        for sec, value in (("6", 12.34), ("8", 12.34), ("7", None), ("9", None)):
            r = self.js(f"(a => T.readCode(({consumption})(a, 12.34)))(a)", sec)
            self.assertEqual((r.get("erro"), r.get("tipo"), r.get("valor"), len(r.get("codigo", ""))), (None, "consumo", value, 48), sec)
            self.assertEqual(self.js("T.readCode(a).codigo", r["codigo"]), r["codigo"], "os 48 números dão o mesmo")
            bad = r["codigo"][:11] + str((int(r["codigo"][11]) + 1) % 10) + r["codigo"][12:]
            self.assertEqual(self.js("T.readCode(a).erro === T.CODE_MISMATCH", bad), True)
        self.assertTrue(self.js("T.readCode('81' + '5' + '1'.repeat(41)).erro === T.CODE_MISMATCH"), "um segmento que não há")
        bank = """(fator, cent) => { const a = '0019', r = String(fator).padStart(4, '0') + String(cent).padStart(10, '0') + '1'.repeat(25); return a + T.codeMod11(a + r, true) + r; }"""
        for factor, cent, due, value in ((1001, 1234, "2025-02-23", 12.34), (0, 0, None, None)):
            r = self.js(f"(a => T.readCode(({bank})(a[0], a[1])))(a)", [factor, cent])
            self.assertEqual((r.get("erro"), r["tipo"], r["vence"], r["valor"], len(r["codigo"])), (None, "banco", due, value, 47))
            self.assertEqual(self.js("T.readCode(a).codigo", r["codigo"]), r["codigo"])
            self.assertTrue(self.js("T.readCode(a).erro === T.CODE_MISMATCH", r["codigo"][:9] + str((int(r["codigo"][9]) + 1) % 10) + r["codigo"][10:]))
        for bad, error in (("", "CODE_IS_NOT"), ("abc", "CODE_IS_NOT"), ("1" * 701, "CODE_IS_NOT"), ("1" * 20, "CODE_IS_NOT"), ("1" * 40, "CODE_INCOMPLETE"), ("8" * 47, "CODE_INCOMPLETE")):
            self.assertTrue(self.js(f"T.readCode(a).erro === T.{error}", bad), bad[:12])
        self.assertIn("não traz o valor", self.js(f"T.codeNotice({{ codigo: ({consumption})('9', 1), valor: 5 }})"))
        self.assertIn("é de R$", self.js(f"T.codeNotice({{ codigo: ({consumption})('6', 12.34) }})"))
        self.assertEqual(self.js(f"T.codeNotice({{ codigo: ({consumption})('6', 12.34), valor: 12.34 }})"), "")

    def test_o_que_se_guarda_de_um_reembolso(self):
        for x, recurring, o in ((None, False, None), ("x", False, None), ({"a": "vizinho"}, False, None), ({"a": "plano", "nome": "Ana", "espera": 12.345}, False, {"a": "plano", "espera": 12.35}),
                           ({"a": "pessoa", "nome": "  Beto   Lua ", "prazo": 4000}, False, {"a": "pessoa", "nome": "Beto Lua", "prazo": None}), ({"a": "empresa", "prazo": 9.7, "pedido": "2026-11-01", "desistiu": "2026-11-02"}, False,
                            {"a": "empresa", "prazo": 9, "pedido": "2026-11-01", "desistiu": "2026-11-02"}), ({"a": "outro", "prazo": -1, "entrada": "l9", "ok": "2026-11-02", "voltou": 5}, False, {"a": "outro", "prazo": None, "entrada": "l9", "ok": "2026-11-02", "voltou": 5}),
                           ({"a": "plano", "entrada": "l9", "ok": "nunca"}, False, {"a": "plano"}), ({"a": "plano", "desde": "2026-13"}, True, {"a": "plano"}), ({"a": "plano", "desde": "2026-11"}, True, {"a": "plano", "desde": "2026-11"})):
            r = self.js("T.clearRefund(a[0], a[1])", [x, recurring])
            if o and o.get("prazo", 0) is None:
                o["prazo"] = self.js("T.REFUND_DUE_DATE")
            self.assertEqual(r, o, x)

    def test_o_microfone_que_nao_abre(self):
        sentences = {n: self.js("T.micError(a && { name: a })", n) for n in ("NotAllowedError", "SecurityError", "NotFoundError", "OverconstrainedError", "NotReadableError", "NoApi", "Outro", None)}
        self.assertEqual(sentences["NotAllowedError"], sentences["SecurityError"])
        self.assertIn("está bloqueado", sentences["SecurityError"])
        self.assertEqual(sentences["OverconstrainedError"], "Não achei um microfone neste aparelho.")
        self.assertIn("usado por outro app", sentences["NotReadableError"])
        self.assertIn("microfone", sentences["NoApi"])
        self.assertEqual((sentences["Outro"], sentences[None]), ("Não consegui abrir o microfone. Tente de novo.",) * 2)

    def test_o_campo_recusado_fora_da_vista_aparece(self):
        """No celular o teclado não abre sozinho: a tela rola até o campo; com mouse, o foco vai nele."""
        r = self.js("""(() => { const c = y => ({ rolou: 0, focou: 0, focus() { this.focou++; }, scrollIntoView() { this.rolou++; }, getBoundingClientRect: () => ({ top: y, bottom: y + 50 }) });
            const dedo = { innerHeight: 800, matchMedia: () => ({ matches: false }) }, mouse = { innerHeight: 800, matchMedia: () => ({ matches: true }) };
            return [[-10, dedo], [900, dedo], [100, dedo], [100, { innerHeight: 800 }], [100, mouse], [10, { }]].map(([y, w]) => { const e = c(y); return [T.focusRejected(e, w), e.rolou, e.focou]; }); })()""")
        self.assertEqual(r, [["rolou", 1, 0], ["rolou", 1, 0], ["", 0, 0], ["", 0, 0], ["foco", 1, 1], ["rolou", 1, 0]])

    def test_sair_do_selecionar(self):
        self.home()
        self.js("(T.goTo('caixa'), T.lselStart('l1'), true)")
        self.assertTrue(self.js("history.state.lsel === 1 && T.S.lsel.has('l1')"))
        self.js("(T.lselEnd(), true)")
        self.pg.wait_for_function("window.GERENCIA_TESTE.S.lsel === null")


class TestWithoutDialog(Corners):
    """O que chega depois de a janela fechar (a foto, a voz, um toque atrasado) ou de outro aparelho apagar: nada muda e nada quebra."""

    def test_nada_acontece(self):
        self.home()
        before = self.js("JSON.stringify([T.S.d, T.S.ui])")
        self.js("""(async () => { T.closeSheet(true); Object.assign(T, { AIS: null, CH: null, CAM: null, FIN: { id: 'nada', valor: 0, corta: 'parcelas' }, FFIN: null });
            T.aiUsePhotos(['x']); T.attachmentOf('camera'); T.camReady(); await T.camLight(); T.camGallery(); T.openWasThere(0); T.openRecurringIA(0); T.useRecurringAI(0, 'novo'); T.newQuestion(); await T.startDictation();
            T.openFin('nada'); T.openFinExtra(); T.openFinBank(); T.checkFind('conta:nada'); return true; })()""")
        self.wait()
        self.assertIsNone(self.sheet())
        self.assertEqual(self.js("JSON.stringify([T.S.d, T.S.ui])"), before)

    def test_a_luz_da_camera(self):
        """A lanterna liga e desliga; no aparelho que não deixa, o botão dela sai."""
        self.home()
        r = self.js("""(async () => { const pedidos = [], tr = { applyConstraints: c => { pedidos.push(c.advanced[0].torch); return window.__semLuz ? Promise.reject(new Error('não')) : Promise.resolve(); } };
            T.CAM = { stream: { getVideoTracks: () => [tr], getTracks: () => [] }, fotos: [], luz: false, temLuz: true, h: 0 };
            await T.camLight(); const a = T.CAM.luz; await T.camLight(); const b = T.CAM.luz; window.__semLuz = true; await T.camLight(); const c = [T.CAM.luz, T.CAM.temLuz]; delete window.__semLuz; T.CAM = null; return [a, b, c, pedidos]; })()""")
        self.assertEqual(r, [True, False, [False, False], [True, False, True]])

    def test_um_financiamento_que_saiu_em_outro_aparelho(self):
        fin = {"id": "fi1", "nome": "Carro", "tipo": "veiculo", "valor": 10000, "juros": 1, "juros_em": "mes", "vezes": 12, "primeira": "2026-10-10", "sac": False, "extras": [{"id": "fx1", "data": "2026-10-20", "valor": 500, "corta": "parcelas"}]}
        self.open_(base(bancos=BANKS, financiamentos=[fin]))
        self.js("(T.openFin('fi1'), T.openFinExtra('nada'), true)")
        self.wait()
        self.assertEqual((self.sheet(), self.levels_list()), ("Carro", 1), "a antecipação que saiu não abre")
        self.js("(T.openFinExtra('fx1'), true)")
        self.wait()
        self.assertEqual(self.sheet(), "Já antecipei")
        self.js("(T.S.d.financiamentos = [], true)")
        self.js("T.changeFin(x => { x.nome = 'Outro'; }, 'Salvo')")
        self.assertEqual((self.notice(), self.data()["financiamentos"]), ("Esse financiamento foi apagado em outro aparelho.", []))

    def test_a_cota_das_cotacoes(self):
        self.assertEqual([self.js("T.brapiQuotaHtml(a)", c) for c in (None, {}, {"limite": 0})], ["", "", ""])
        for quota, hue in (({"limite": 100, "usadas": 10}, ""), ({"limite": 100, "usadas": 75}, " notice"), ({"limite": 100, "usadas": 95}, " error"), ({"limite": 100, "usadas": 1, "restam": 0}, " error"), ({"limite": "x", "usadas": "y", "restam": "z"}, "")):
            h = self.js("T.brapiQuotaHtml(a)", quota)
            self.assertEqual((" error" in h, " notice" in h), (hue == " error", hue == " notice"), quota)

    def test_o_banco_pelo_nome(self):
        for name in ("", "  ", "!!!", None):
            self.assertIsNone(self.js("T.brBankByName(a)", name))
        common = self.js("T.commonBanks()[0].nome")
        self.assertEqual(self.js("T.brBankByName(a).nome", common.upper()), common)
        self.assertEqual(self.js("T.brBankByName(a).nome", common + " da Ana"), common)
        self.assertIsNone(self.js("T.brBankByName('Banco que ninguém conhece')"))

    def test_as_perguntas_guardadas(self):
        self.home()
        default_value = self.js("T.defaultQuestions()")
        self.js("T.storeAsked(['Quanto gastei?', '  ', 3])")
        self.assertEqual(self.js("T.chatQuestions()"), ["Quanto gastei?"])
        self.js("(localStorage.setItem(T.QUESTION_UI, '{quebrado'), true)")
        self.assertEqual(self.js("T.chatQuestions()"), default_value)
        self.js("(localStorage.setItem(T.QUESTION_UI, '{}'), true)")
        self.assertEqual(self.js("T.chatQuestions()"), default_value)
        self.js("T.storeAsked(null)")
        self.assertIsNone(self.js("localStorage.getItem(T.QUESTION_UI)"))

    def test_o_que_falha_ao_carregar_fica_dito(self):
        """Um cartão que pede sozinho e não recebe diz por quê, com o Tentar de novo, e se completa quando a pessoa toca."""
        self.home(email=True)
        for name, api, field in (("mem", "memoria", "mem"), ("senhas", "senhas", "senhas"), ("energia", "energia", "energia"), ("cotacoes", "cotacoes", "cotacoes")):
            with self.subTest(pedido=api):
                r = self.js("""(async ([nome, api, campo]) => { const antes = T.api[api], fn = { memoria: 'loadMemory', senhas: 'loadPasswords', energia: 'loadEnergy', cotacoes: 'loadQuotes' }[api];
                    delete T.S[campo]; let vezes = 0; T.api[api] = () => { vezes++; return vezes === 1 ? Promise.reject(new Error('Não foi desta vez.')) : antes.call(T.api); };
                    try { T[fn](); T[fn](); await new Promise(r => setTimeout(r, 30)); const falta = T.MISSING.has(nome) && T.missingCard(nome); T.requestAgain(nome); T.requestAgain('nada'); await new Promise(r => setTimeout(r, 30)); return [falta, T.MISSING.has(nome)]; }
                    finally { T.api[api] = antes; } })(a)""", [name, api, field])
                self.assertIn("Não foi desta vez.", r[0])
                self.assertIn("Tentar de novo", r[0])
                self.assertFalse(r[1])


class TestCopy(Corners):
    def test_copiar_e_sem_deixar(self):
        self.home()
        self.js("""(() => { const i = document.createElement('input'); i.id = 'copia-teste'; i.value = 'abc'; document.body.appendChild(i);
            Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText: t => { window.__copiado = t; return Promise.resolve(); } } }); return true; })()""")
        self.js("T.copyField('copia-teste')")
        self.assertEqual((self.notice(), self.js("window.__copiado")), ("Copiado", "abc"))
        self.js("(Object.defineProperty(navigator, 'clipboard', { configurable: true, value: undefined }), true)")
        self.js("T.copyField('copia-teste')")
        self.assertEqual(self.notice(), "Toque e segure no texto para copiar")
        self.js("T.copyField('nada-com-este-id')")
        self.js("(document.getElementById('copia-teste').remove(), delete navigator.clipboard, true)")


class TestOutsidePreview(TS.SystemScreen):
    """Com o servidor: o PDF do relatório baixa pela página de fora, e o que outro app mudou aparece sozinho."""
    DEMO = False

    def test_o_pdf_do_relatorio(self):
        r = self.js("""(() => { const a = document.createElement('a'); a.href = 'api/relatorio.pdf'; a.setAttribute('download', 'relatorio.pdf'); let parou = 0, link = null;
            const o = HTMLAnchorElement.prototype.dispatchEvent; HTMLAnchorElement.prototype.dispatchEvent = function (e) { link = [this.download, this.target, e.type]; return true; };
            try { T.downloadReportPdf({ preventDefault: () => { parou++; } }, a); } finally { HTMLAnchorElement.prototype.dispatchEvent = o; }
            return [parou, link, document.querySelectorAll('body > a[download]').length]; })()""")
        self.assertEqual(r, [1, ["relatorio.pdf", "_blank", "click"], 0])
        self.assertEqual(self.notice(), "Baixando o PDF…")


class TestPhoneKeyboard(TS.SystemScreen):
    """Nada abre o teclado sozinho: num aparelho de toque, o foco num campo de texto só fica quando vem do toque da pessoa, ou
    quando ela já estava escrevendo."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.ctx.close()
        cls.ctx = cls.b.new_context(timezone_id="America/Sao_Paulo", locale="pt-BR", viewport={"width": 390, "height": 844}, reduced_motion="reduce", has_touch=True, is_mobile=True)
        cls.pg = cls.add_new_page(cls.errors)
        cls.pg.wait_for_function(TS.READY)
        cls.pg.evaluate("window.__UI0 = JSON.stringify(window.GERENCIA_TESTE.S.ui)")

    def setUp(self):
        self.js("""(() => { document.getElementById('mesa')?.remove(); const d = document.createElement('div'); d.id = 'mesa'; d.style.cssText = 'position:fixed;inset:0;background:#fff;z-index:99999';
            d.innerHTML = '<label for="t1" id="r1">Nome</label><input id="t1"><label><span id="r2">Outro</span> <input id="t2" type="search"></label><div data-escrever id="folha">papel<textarea id="t3"></textarea></div>'
              + '<input id="t4" type="checkbox"><button id="b1">Botão</button><div id="t5" contenteditable>texto</div><input id="t6" disabled>'; document.body.appendChild(d); return true; })()""")

    def tearDown(self):
        self.js("(document.getElementById('mesa').remove(), true)")
        super().tearDown()

    def focus(self):
        return self.js("document.activeElement.id || ''")

    def pass_(self):
        """O tempo de um toque valer (1,5 s) e o de quem estava escrevendo (1 s): o relógio da página anda."""
        self.pg.clock.set_fixed_time(self.js("new Date(Date.now() + 5000).toISOString()"))

    def test_so_com_o_toque(self):
        self.pass_()
        for c in ("t1", "t3", "t5"):
            self.js("(document.getElementById(a).focus(), true)", c)
            self.assertNotEqual(self.focus(), c, "o app pediu o foco sozinho")
        self.js("(document.getElementById('t4').focus(), true)")
        self.assertEqual(self.focus(), "t4", "o que não escreve pode")
        self.pg.tap("#t1")
        self.assertEqual(self.focus(), "t1")
        self.js("(document.getElementById('t3').focus(), true)")
        self.assertEqual(self.focus(), "t3", "já estava escrevendo: o app pode levar ao campo seguinte")
        self.js("(document.activeElement.blur(), document.getElementById('t1').focus(), true)")
        self.assertEqual(self.focus(), "t1", "saiu há menos de um segundo")
        self.js("(document.activeElement.blur(), true)")
        self.pass_()
        self.js("(document.getElementById('t1').focus(), true)")
        self.assertNotEqual(self.focus(), "t1", "saiu há mais tempo")

    def test_o_toque_no_rotulo_e_na_folha(self):
        for target, field in (("#r1", "t1"), ("#r2", "t2"), ("#folha", "t3")):
            with self.subTest(alvo=target):
                self.js("(document.activeElement.blur(), true)")
                self.pass_()
                self.pg.tap(target, position={"x": 4, "y": 4})
                self.js("(document.getElementById(a).focus(), true)", field)
                self.assertEqual(self.focus(), field)
        self.js("(document.activeElement.blur(), true)")
        self.pass_()
        self.pg.tap("#b1")
        self.js("(document.getElementById('t2').focus(), true)")
        self.assertNotEqual(self.focus(), "t2", "o toque num botão não vale para um campo")


if __name__ == "__main__":
    unittest.main()
