"""Tela: os cantos que nenhum outro teste alcança: o endereço que chega com uma janela aberta, o campo que se apaga, o número
fora do que vale, o pedido que falha no meio de uma ação, o aparelho que não guarda nada (janela anônima) e o teclado do
celular, que só abre com o toque da pessoa. Dados inventados (Ana, Beto, Banco Azul)."""
import unittest

from tests import test_screen_system as TS
from tests.screen_base import BANCOS, base
from tests.test_screen_cases import DIGITAR, Casos

setUpModule, tearDownModule = TS.setUpModule, TS.tearDownModule

TV = {"id": "i2", "nome": "TV", "tipo": "bens", "valor": 2000, "data_valor": "2026-11-02", "indexador": "deprecia", "taxa": 10, "liquidez": "diaria", "titular": "meu"}
CDB = {"id": "i1", "nome": "CDB Azul", "tipo": "cdb", "banco": "b-azul", "valor": 1000, "data_valor": "2026-11-02", "indexador": "cdi_pct", "taxa": 100, "liquidez": "diaria", "titular": "meu"}
SALARIO = {"id": "r-sal", "tipo": "receita", "descricao": "Salário", "valor": 4000, "dia": 5, "categoria": "c-salario", "inicio": "2026-01", "conta": "k-ana"}
NUVEM = {"id": "r-nuvem", "tipo": "despesa", "descricao": "Nuvem Sol", "valor": 30, "dia": 1, "categoria": "c-assinaturas", "inicio": "2026-01", "conta": "k-ana", "cartao": True}


class Cantos(TS.TelaSistema):
    espera_aviso = Casos.espera_aviso

    def casa(self, **ajustes):
        self.abrir(base(bancos=BANCOS, investimentos=[CDB, TV], recorrencias=[SALARIO, NUVEM],
                        lancamentos=[{"id": "l1", "tipo": "despesa", "descricao": "Feira", "valor": 80, "data": "2026-11-01", "categoria": "c-mercado", "conta": "k-verde", "pago": True}],
                        ajustes=ajustes))

    def digitar_em(self, ds, valor, tipo=""):
        return self.js(f"({DIGITAR})(a)", [ds, valor, tipo])

    def tocar_em(self, a, **ds):
        """Um toque num botão com esta ação, onde quer que ele esteja na tela."""
        self.js("""(([a, ds]) => { const b = document.createElement('button'); b.dataset.a = a; Object.assign(b.dataset, ds); document.body.appendChild(b); b.click(); b.remove(); return true; })(a)""", [a, ds])
        self.esperar()

    def mudar_em(self, html, valor):
        return self.js("""(([h, v]) => { const d = document.createElement('div'); d.hidden = true; d.innerHTML = h; document.body.appendChild(d);
            const e = d.querySelector('input, select'); e.value = v; e.dispatchEvent(new Event('change', { bubbles: true })); const r = e.value; d.remove(); return r; })(a)""", [html, valor])


class TestEndereco(Cantos):
    """O toque num aviso, na barra lateral ou no Procurar chega como um endereço, também com uma janela aberta: ela fecha e a
    tela certa aparece."""

    def test_cada_endereco_fecha_a_janela_de_antes(self):
        self.casa(hora_on=True, hora_fixo="r-sal")
        onde = "[T.S.ui.tab, T.S.ui.tab === 'mais' ? T.S.ui.maisTela : null, !!T.FOLHA]"
        for r, esperado in (("/oportunidades", ["mais", "invest", False]), ("/agora", ["inicio", None, False]), ("/beneficios", ["mais", "beneficios", False]),
                            ("/promocoes", ["mais", "beneficios", False]), ("/caixa", ["caixa", None, False]), ("/investimentos", ["investimentos", None, False]),
                            ("/graficos", ["mais", "graficos", False]), ("/relatorio", ["mais", "relatorio", False]), ("/buscar", ["investimentos", None, False]),
                            ("/banco/b-azul", ["investimentos", None, False]), ("/pessoa/Beto", ["investimentos", None, False])):
            with self.subTest(endereco=r):
                self.js("(T.fecharFolha(true), T.abrirPeriodo(), T.ROTA_HA = a, T.irRotaHA(), true)", r)
                self.esperar()
                self.assertEqual(self.js(onde), esperado)
        self.js("(T.abrirPeriodo(), T.ROTA_HA = '/horas', T.irRotaHA(), true)")
        self.esperar()
        self.assertTrue(self.js("!!T.HF"), "o aviso das horas abre a janela delas")
        self.js("(T.fecharFolha(true), T.ROTA_HA = '/novo/banco', T.irRotaHA(), true)")
        self.esperar()
        self.assertEqual(self.folha(), "Novo banco")
        self.js("(T.ROTA_HA = '/novo/despesa', T.irRotaHA(), true)")
        self.esperar()
        self.assertEqual((self.folha(), self.niveis()), ("Nova despesa", 1), "uma janela só, não uma em cima da outra")

    def test_um_lancamento_pelo_endereco(self):
        self.casa()
        for r, titulo in (("/lancamento/l1", "Despesa"), ("/lancamento/v%3Ar-nuvem%3A2026-11", None)):
            self.js("(T.fecharFolha(true), T.ROTA_HA = a, T.irRotaHA(), true)", r)
            self.esperar()
            self.assertIsNotNone(self.folha(), r)
            if titulo:
                self.assertEqual(self.folha(), titulo)
        for r in ("/lancamento/nada", "/lancamento/v:r-que-saiu:2026-11", "/lancamento/%E0%A4%A"):
            self.js("(T.fecharFolha(true), T.ROTA_HA = a, T.irRotaHA(), true)", r)
            self.assertEqual((self.aviso(), self.folha()), ("Este lançamento não existe mais.", None), r)
        antes = self.js("JSON.stringify(T.S.ui)")
        self.js("(T.ROTA_HA = '/ir/%E0%A4%A', T.irRotaHA(), T.ROTA_HA = '/qualquer', T.irRotaHA(), T.irRotaHA(), true)")
        self.assertEqual(self.js("JSON.stringify(T.S.ui)"), antes, "um endereço quebrado ou que não há só abre o app")


class TestCampoQueSeApaga(Cantos):
    """Apagar o que estava num campo de dinheiro deixa zero, nunca o valor de antes; e um campo sem a janela dele não faz nada."""

    def test_a_vista_ou_parcelado(self):
        self.casa()
        self.js("(T.abrirAVista(300, 3), true)")
        self.esperar()
        for k in ("total", "avista"):
            if self.conta(f'#folhas [data-av="{k}"]'):
                self.assertEqual(self.digitar_em({"av": k}, "12345"), "123,45")
                self.assertEqual((self.digitar_em({"av": k}, ""), self.js(f"T.AV.{k}")), ("", 0))
        self.assertEqual(self.digitar_em({"av": "vezes"}, "12x4"), "124")

    def test_cofrinho_financiamento_e_pagamento(self):
        self.casa()
        self.js("(T.S.d.cofrinhos = [{ id: 'cf1', nome: 'Beto', mov: [] }], T.abrirCofre('cf1'), T.abrirMovCofre(1), true)")
        self.esperar()
        self.assertEqual((self.digitar_em({"cof": "valor"}, "5000"), self.js("T.FCOF.valor")), ("50,00", 50))
        self.assertEqual((self.digitar_em({"cof": "valor"}, ""), self.js("T.FCOF.valor")), ("", 0))
        self.js("(T.fecharFolha(true), T.abrirFormFin(null), true)")
        self.esperar()
        self.assertEqual((self.digitar_em({"fin": "valor"}, "250000"), self.js("T.FFIN.valor")), ("2.500,00", 2500))
        self.assertEqual((self.digitar_em({"fin": "valor"}, ""), self.js("T.FFIN.valor")), ("", 0))
        self.assertEqual(self.digitar_em({"fin": "juros"}, "1.5,2x"), "1,52")
        self.js("(T.fecharFolha(true), T.abrirPagar('v:r-nuvem:2026-11'), true)")
        self.esperar()
        if self.js("!!T.PG"):
            self.assertEqual((self.digitar_em({"pg": "valor"}, "3100"), self.digitar_em({"pg": "valor"}, "")), ("31,00", ""))

    def test_as_partes_e_os_valores_do_lancamento(self):
        self.casa()
        self.js("(T.abrirLancamento(null, { tipo: 'receita' }), T.LF.partes = [{ descricao: 'Bônus', valor: 10 }], true)")
        self.esperar()
        self.assertEqual((self.digitar_em({"lfp": "valor", "i": "0"}, "2050"), self.js("T.LF.partes[0].valor")), ("20,50", 20.5))
        self.assertEqual((self.digitar_em({"lfp": "valor", "i": "0"}, ""), self.js("T.LF.partes[0].valor")), ("", 0))
        self.digitar_em({"lfp": "descricao", "i": "0"}, "Prêmio")
        self.digitar_em({"lfp": "descricao", "i": "7"}, "Nada")
        self.assertEqual(self.js("T.LF.partes.map(p => p.descricao)"), ["Prêmio"])
        for k in ("irVolta", "rxValor", "rbEspera"):
            self.assertEqual((self.digitar_em({"lf": k}, "1234"), self.js(f"T.LF.{k}")), ("12,34", 12.34), k)
            self.assertEqual((self.digitar_em({"lf": k}, ""), self.js(f"T.LF.{k}")), ("", 0), k)

    def test_o_nivel_do_banco_que_nao_esta_na_lista(self):
        """O Outro do nível vira um campo de texto; uma opção da lista fica guardada na conta."""
        self.casa()
        self.js("(T.abrirBanco('b-azul'), true)")
        self.esperar()
        self.mudar_nivel("nivel", "Ouro")
        self.assertEqual(self.js("T.FB.contas[0].nivel"), "Ouro")
        self.mudar_nivel("meta_nivel", "Black")
        self.assertEqual(self.js("T.FB.contas[0].meta_nivel"), "Black")
        self.mudar_nivel("nivel", "__outro")
        self.assertEqual(self.js("[T.FB.contas[0].nivel, T.FB.contas[0]._outro.nivel]"), ["", True])
        self.mudar_nivel("nivel", "x", i="9")

    def mudar_nivel(self, k, v, i="0"):
        self.js("""(([k, v, i]) => { const s = document.createElement('select'); s.dataset.fbcs = k; s.dataset.i = i; s.innerHTML = `<option value="${v}">x</option>`;
            document.body.appendChild(s); s.value = v; s.dispatchEvent(new Event('input', { bubbles: true })); s.remove(); return true; })(a)""", [k, v, i])
        self.esperar()


class TestForaDoQueVale(Cantos):
    def test_o_numero_que_nao_serve_volta_ao_de_antes(self):
        self.casa(op_simular=10000, op_dias=3, op_pre=12.5, reserva_meta=6, conta_aviso_dias=3)
        for html, v, frase, volta in (("<input data-op-simular>", "abc", "Use um valor a partir de R$ 100.", "10.000"), ("<input data-op-dias>", "0", "Use de 1 a 30 dias.", "3"),
                                      ("<input data-reserva-meta>", "7 meses", "Use de 1 a 60 meses.", "6"), ("<input data-reserva-meta>", "61", "Use de 1 a 60 meses.", "6"),
                                      ('<input data-outro-dias="conta_aviso_dias">', "31", "Use de 1 a 30 dias.", "3"), ('<input data-outro-dias="conta_aviso_dias">', "x", "Use de 1 a 30 dias.", "3"),
                                      ('<input data-op-alvo="op_pre">', "99", "Use um número de 1 a 60.", "12,5"), ('<input data-op-alvo="op_ipca">', "99", "Use um número de 0 a 30.", "")):
            with self.subTest(campo=html, valor=v):
                self.assertEqual((self.mudar_em(html, v), self.aviso()), (volta, frase))
        self.esperar()
        a = self.dados()["ajustes"]
        self.assertEqual((a["op_simular"], a["op_dias"], a["op_pre"], a["reserva_meta"], a["conta_aviso_dias"]), (10000, 3, 12.5, 6, 3), "nada disso foi guardado")

    def test_sem_escolha_nenhuma_volta_ao_de_inicio(self):
        self.casa()
        self.js("(delete T.S.d.ajustes.op_simular, delete T.S.d.ajustes.op_dias, delete T.S.d.ajustes.reserva_meta, true)")
        self.assertEqual([self.mudar_em(h, "0") for h in ("<input data-op-simular>", "<input data-op-dias>", "<input data-reserva-meta>")], ["10.000", "1", "6"])
        self.mudar_em("<input data-op-dias>", "1")
        self.assertNotIn("op_dias", self.js("T.S.d.ajustes"), "um dia já é o de início: nada a guardar")

    def test_o_dia_do_aviso_das_horas(self):
        self.casa(hora_on=True, hora_fixo="r-sal")
        self.js("(delete T.S.d.ajustes.hora_aviso_dias, true)")
        self.tocar_em("hora-aviso-dia", v="6")
        self.espera_aviso("Dias salvos")
        self.assertEqual(self.dados()["ajustes"]["hora_aviso_dias"], [1, 2, 3, 4, 5, 6])
        for d in "12345":
            self.tocar_em("hora-aviso-dia", v=d)
        self.tocar_em("hora-aviso-dia", v="6")
        self.assertEqual((self.aviso(), self.dados()["ajustes"]["hora_aviso_dias"]), ("Escolha pelo menos um dia.", [6]))

    def test_o_salario_por_hora_comeca_com_o_recebimento_fixo(self):
        self.casa()
        self.tocar_em("ajuste", k="hora_on")
        self.assertEqual(self.dados()["ajustes"].get("hora_fixo"), "r-sal")
        self.abrir(base(bancos=BANCOS))
        self.tocar_em("ajuste", k="hora_on")
        self.assertFalse(self.dados()["ajustes"].get("hora_fixo"), "sem nenhum recebimento fixo, a pessoa escolhe depois")


class TestOPedidoQueFalha(Cantos):
    """O erro do servidor no meio de uma ação aparece inteiro, e a tela continua como estava."""

    def falhar(self, nome, acao, frase, prepara="true", **ds):
        self.js(f"(window.__antes = T.api.{nome}, T.api.{nome} = () => Promise.reject(new Error('Não foi desta vez.')), {prepara}, true)")
        try:
            self.tocar_em(acao, **ds)
            if self.conta("#folhas .folha-pe .btn") and acao == "restaurar":
                self.clicar('#folhas [data-a="confirma-ok"], #folhas .folha-pe .btn.pri')
            self.espera_aviso(frase)
        finally:
            self.js(f"(T.api.{nome} = window.__antes, true)")

    def test_cada_acao(self):
        self.casa()
        self.falhar("dadosEntendi", "dados-entendi", "Não foi desta vez.")
        self.falhar("beneficiosLoteParar", "lote-parar", "Não foi desta vez.")
        self.falhar("indices", "indices-auto", "Não foi desta vez.")
        self.falhar("backup", "backup", "Não consegui criar o backup. Não foi desta vez.")
        self.falhar("restaurar", "restaurar", "Não foi desta vez.", v="config-1.json")

    def test_abrir_o_buscar_e_o_periodo_seguinte_das_horas(self):
        self.casa(hora_on=True, hora_fixo="r-sal")
        self.tocar_em("buscar")
        self.assertEqual(self.js("[T.S.ui.tab, document.activeElement.id]"), ["investimentos", "q"])
        self.js("(T.abrirVerHoras(), true)")
        self.esperar()
        mes = self.js("T.HV.ym")
        self.tocar_em("hv-mes", v="1")
        self.assertEqual(self.js("T.HV.ym"), mes, "o mês que vem ainda não tem horas")
        self.tocar_em("hv-mes", v="-1")
        self.assertEqual(self.js("T.HV.ym"), "2026-10")

    def test_o_banco_comum_e_o_que_nao_esta_na_lista(self):
        self.casa()
        self.js("(T.abrirBanco(null), T.FB.codigo = '999', T.FB.ispb = '1', true)")
        self.esperar()
        self.tocar_em("b-sug", v="Banco que ninguém conhece")
        self.assertEqual(self.js("[T.FB.nome, T.FB.codigo === undefined, T.FB.ispb === undefined]"), ["Banco que ninguém conhece", True, True], "o código do de antes não fica")

    def test_apagar_o_banco_com_um_fixo_na_fatura(self):
        """O fixo que já caiu na fatura vira a conta do vencimento dela, uma vez só."""
        self.casa()
        self.js("(T.abrirBanco('b-azul'), true)")
        self.esperar()
        self.tocar_em("b-excluir")
        self.assertIn("As compras da fatura aberta viram contas a pagar no vencimento dela", self.folha_texto())
        self.clicar('#folhas .folha-pe .btn.perigo, #folhas .folha-pe .btn.del, #folhas .folha-pe .btn:last-child')
        self.esperar()
        d = self.dados()
        self.assertEqual([b["id"] for b in d["bancos"]], ["b-verde"])
        meses = [x["competencia"] for x in d["lancamentos"] if x.get("recorrencia") == "r-nuvem"]
        self.assertEqual(len(meses), len(set(meses)))
        self.assertEqual(next(i for i in d["investimentos"] if i["id"] == "i1")["banco"], "")


class TestAparelhoQueNaoGuarda(Cantos):
    """A janela anônima (ou o navegador que não deixa guardar): dobrar um cartão e um campo vale só por agora, sem erro."""

    def setUp(self):
        self.casa()
        self.js("""(window.__set = Storage.prototype.setItem, window.__get = Storage.prototype.getItem,
            Storage.prototype.setItem = Storage.prototype.getItem = () => { throw new Error('sem lugar'); }, T.FECHADAS = null, T.CAMPOS_F = null, true)""")

    def tearDown(self):
        self.js("(Storage.prototype.setItem = window.__set, Storage.prototype.getItem = window.__get, T.FECHADAS = null, T.CAMPOS_F = null, true)")
        super().tearDown()

    def test_dobrar_um_cartao_e_um_campo(self):
        self.js("(T.irPara('mais', 'aparencia', 'config'), true)")
        self.esperar()
        cab = "document.querySelector('#app .card > .mais-head, #app .card > .rot')"
        antes = self.js(f"{cab}.getAttribute('aria-expanded')")
        self.js(f"(T.alternarDobra({cab}), true)")
        self.assertNotEqual(self.js(f"{cab}.getAttribute('aria-expanded')"), antes)
        self.js(f"(T.alternarDobra({cab}), true)")
        self.assertEqual(self.js(f"{cab}.getAttribute('aria-expanded')"), antes)
        self.js("(T.abrirLancamento(null, { tipo: 'despesa' }), true)")
        self.esperar()
        rot = "document.querySelector('#folhas .dobra-c > .lbl')"
        fechado = self.js(f"{rot}.parentElement.classList.contains('shut')")
        self.js(f"(T.alternarCampo({rot}), true)")
        self.assertNotEqual(self.js(f"{rot}.parentElement.classList.contains('shut')"), fechado)

    def test_um_cartao_sem_nome_nao_dobra(self):
        self.assertTrue(self.js("""(() => { const c = document.createElement('section'); c.className = 'card'; c.innerHTML = '<div class="rot"></div>'; document.getElementById('app').appendChild(c);
            T.aplicarDobras(); T.alternarDobra(c.firstChild); const r = !c.classList.contains('dobra'); c.remove(); return r; })()"""))


class TestPreviaRecusa(Cantos):
    """Na prévia (sem servidor), cada cadastro recusa o que o de verdade recusaria, com a mesma frase."""

    def erro(self, chamada, arg=None):
        return self.js(f"(async a => {{ try {{ await {chamada}; return null; }} catch (e) {{ return e.message; }} }})(a)", arg)

    def test_open_finance(self):
        self.casa(email=True, open_finance=True)
        cod = "0a1b2c3d-1111-2222-3333-444455556666"
        self.assertEqual(self.erro("T.api.bancosMudar({ id: 'x' })"), "Cole o Client ID do Meu Pluggy.")
        self.assertEqual(self.erro("T.api.bancosMudar({ id: a, segredo: 'curto' })", cod), "Cole o Client Secret do Meu Pluggy.")
        self.assertEqual(self.erro("T.api.bancosMudar({ item: 'x' })"), "Cole o itemId da conexão, como está no Meu Pluggy.")
        self.assertIsNone(self.erro("T.api.bancosMudar({ id: a, segredo: 'exemplo-de-teste', item: a })", cod))
        self.assertEqual(self.js("[T.api._of.tem, T.api._of.bancos.length, !!T.api._of.atualizado_em]"), [True, 1, True])
        self.js("T.api.bancosMudar({ conta: a + '1', on: false })", cod)
        self.assertEqual(self.js("T.api._of.bancos[0].contas.map(c => c.on)"), [False, True])
        self.js("T.api.bancosMudar({ tirar: a })", cod)
        self.assertEqual(self.js("T.api._of.bancos"), [])
        self.js("T.api.bancosMudar({ apagar: true })")
        self.assertIsNone(self.js("T.api._of"))

    def test_conta_de_email_e_senhas(self):
        self.casa(email=True)
        self.js("(T.api._caixas = undefined, T.api._senhas = undefined, true)")
        self.js("T.api.emailConta({ tirar: 'nada' })")
        self.assertEqual(self.erro("T.api.emailConta({})"), "Escreva o e-mail inteiro, como ana@exemplo.com.")
        self.assertEqual(self.erro("T.api.emailConta({ email: 'ana@exemplo.com' })"), "Cole a senha de app.")
        for _ in range(2):
            self.assertIsNone(self.erro("T.api.emailConta({ email: 'ana@exemplo.com', senha: 'invento' })"))
        self.assertEqual(self.js("T.api._caixas.map(c => c.nome)"), ["ana@exemplo.com"], "a mesma conta não entra duas vezes")
        self.js("T.api.emailConta({ tirar: T.api._caixas[0].id })")
        self.assertEqual(self.js("T.api._caixas"), [])
        self.assertEqual(self.js("T.api.senhas().then(r => r.senhas)"), [])
        self.js("T.api.senhaApagar('nada')")
        for v in (None, "  "):
            self.assertEqual(self.erro("T.api.senhaNova('Cofre', a)", v), "Digite a senha.")
        self.js("T.api.senhaNova('', 'abc')")
        self.js("T.api.senhaNova('Cofre', 'invento1')")
        self.assertEqual(self.js("T.api.senhas().then(r => r.senhas.map(s => [s.nome, s.fim]))"), [["Senha", "••••"], ["Cofre", "••••o1"]])
        self.js("(T.api._senhas = undefined, T.api._caixas = undefined, true)")

    def test_o_que_ficou_de_um_email(self):
        self.casa(email=True)
        self.assertEqual(self.erro("T.api.emailAcao('ler', 'nada')"), "Esse e-mail não está mais aqui.")
        self.assertEqual(self.erro("T.api.emailResto('nada', { lancamentos: [], investimentos: [] })"), "Esse e-mail não está mais aqui.")
        self.js("(T.api._emails = [{ id: 'e1', estado: 'lido', resultado: { lancamentos: [{ a: 1 }, { a: 2 }] } }, { id: 'e2', estado: 'lido', resultado: { investimentos: [{ b: 1 }] } }], true)")
        try:
            self.js("T.api.emailResto('e1', { lancamentos: [1], investimentos: [] })")
            self.assertEqual(self.js("T.api._emails[0].resultado.lancamentos"), [{"a": 2}])
            self.js("T.api.emailResto('e2', { lancamentos: [], investimentos: [] })")
            self.assertEqual(self.js("[T.api._emails[1].estado, 'resultado' in T.api._emails[1]]"), ["feito", False])
        finally:
            self.js("(T.api._emails = undefined, true)")

    def test_o_procurar_de_todos_e_o_que_ele_achou(self):
        self.casa()
        self.js("(T.api._lb = undefined, true)")
        self.assertEqual(self.js("T.api.beneficiosLoteParar()"), {"lote": None, "achados": {}})
        self.js("(T.api._lb = undefined, true)")
        self.assertEqual(self.js("T.api.beneficiosAchadoTirar('conta:k-ana')"), {"lote": None, "achados": {}})
        self.assertIn("benefício de exemplo", self.js("T.api.beneficiosExplicar({}).then(r => r.descricao)"))
        self.assertEqual(self.erro("T.api.milhasLer({ texto: '' })"), "A IA não achou milhas aqui.")
        self.assertEqual(self.js("T.api.milhasLer({ texto: 'milhas.exemplo.com/promo' }).then(r => r.url)"), "https://milhas.exemplo.com/promo")
        self.assertEqual(self.js("T.api.milhasLer({ texto: 'https://milhas.exemplo.com' }).then(r => r.url)"), "https://milhas.exemplo.com")


class TestDesfazerETema(Cantos):
    def test_desfazer_so_o_que_foi_dele(self):
        """O que outro aparelho mudou depois fica; o que não tem id nunca é tocado."""
        r = self.js("""(() => { const antes = { lancamentos: [{ id: 'a', v: 1 }, { id: 'b', v: 1 }, { id: 'c', v: 1 }, { sem: 1 }, null] }, depois = { lancamentos: [{ id: 'b', v: 2 }, { id: 'c', v: 2 }, { id: 'n', v: 1 }] };
            for (const k of T.LISTAS_DESFAZER) { antes[k] = antes[k] || []; depois[k] = depois[k] || []; }
            const d = { lancamentos: [{ id: 'b', v: 2 }, { id: 'c', v: 3 }, { id: 'n', v: 1 }, { sem: 2 }] }; T.desfazerPara(d, antes, depois); return d.lancamentos; })()""")
        self.assertEqual(r, [{"id": "a", "v": 1}, {"id": "b", "v": 1}, {"id": "c", "v": 3}, {"sem": 2}])

    def test_a_cor_de_antes_e_o_tema_de_antes(self):
        self.casa(cor_dia=False, cor="#56aeff", tema="escuro")
        self.assertEqual(self.js("T.corDoApp()"), "#62B5FF", "o azul de antes vira o de agora")
        self.js("(T.S.d.ajustes.cor = 'azul', true)")
        self.assertEqual(self.js("T.corDoApp() === T.AJUSTES_PADRAO.cor"), True)
        guardado = self.js("localStorage.getItem('gerencia.tema')")
        self.js("(Object.keys(localStorage).filter(k => /tema$/.test(k)).forEach(k => localStorage.removeItem(k)), true)")
        self.assertEqual(self.js("T.temaAqui()"), "escuro", "quem tinha escolhido para a casa toda continua com ele")
        self.js("(T.S.d.ajustes.tema = 'xadrez', true)")
        self.assertEqual(self.js("T.temaAqui()"), "auto")
        self.js("(a => (a === null || localStorage.setItem('gerencia.tema', a), T.aplicarTema(), true))(a)", guardado)

    def test_o_mes_que_fecha_no_dia_do_salario(self):
        """Uma escolha que não serve (o dia fora do que vale, o fixo que saiu) volta ao jeito de sempre, sem quebrar as contas."""
        self.abrir(base(bancos=BANCOS, recorrencias=[SALARIO], ajustes={"mes_fecha": "dia", "mes_dia": 40}))
        self.assertEqual(self.js("(c => [c.modo, c.dia])(T.fechaCfg())"), ["dia", 10])
        self.abrir(base(bancos=BANCOS, recorrencias=[SALARIO], ajustes={"mes_fecha": "salario", "mes_fixo": "r-sal"}))
        self.assertEqual(self.js("(c => [c.modo, c.dia])(T.fechaCfg())"), ["salario", 5])
        self.abrir(base(bancos=BANCOS, ajustes={"mes_fecha": "salario", "mes_fixo": "r-sal"}))
        self.assertEqual(self.js("(c => [c.modo, c.dia])(T.fechaCfg())"), ["ultimo", 31])

    def test_o_teste_gratis_que_outro_aparelho_ja_resolveu(self):
        self.casa()
        self.js("(T.abrirGratis('r-que-saiu'), true)")
        self.esperar()
        self.assertIn("Esse teste já foi resolvido.", self.folha_texto())
        antes = self.js("JSON.stringify(T.S.d)")
        self.js("(T.resolverGratis('r-que-saiu', true), true)")
        self.assertEqual(self.js("JSON.stringify(T.S.d)"), antes)

    def test_um_cofrinho_que_saiu_em_outro_aparelho(self):
        self.abrir(base(bancos=BANCOS, cofrinhos=[{"id": "cf1", "nome": "Beto", "mov": [{"id": "m1", "nome": "Mesada", "valor": 50, "data": "2026-11-01"}, {"id": "m2", "nome": "Gibi", "valor": -20, "data": "2026-11-01"}]}]))
        self.js("(T.abrirCofre('nada'), true)")
        self.assertIsNone(self.folha())
        self.js("(T.abrirCofre('cf1'), true)")
        self.esperar()
        self.assertEqual(self.folha(), "Cofrinho de Beto")
        self.js("(T.S.d.cofrinhos = [], T.pintarFolha(), T.abrirMovCofre(1), T.abrirQuerCofre(), true)")
        self.assertIn("Esse cofrinho foi apagado em outro aparelho.", self.folha_texto())

    def test_um_dia_no_campo_de_data(self):
        """O mês do calendário abre no dia escrito; vazio, no de hoje ou no mais perto do que o campo aceita."""
        self.casa()
        r = self.js("""(() => { const i = document.createElement('input'); i.id = 'dc-teste'; document.body.appendChild(i); const mes = (v, min, max) => { i.value = v; T.DC['dc-teste'] = { min, max, mes: null }; T.dcAcao('dc-cal', 'dc-teste'); return T.DC['dc-teste'].mes; };
            const m = [mes('2026-05-10', '', ''), mes('', '', ''), mes('', '2027-02-01', ''), mes('', '', '2026-03-31')]; T.dcAcao('dc-cal', 'dc-teste'); m.push(T.DC['dc-teste'].mes); delete T.DC['dc-teste']; i.remove();
            T.dcAcao('dc-cal', 'dc-teste'); T.dcEscolher('dc-teste', '2026-01-01'); return m; })()""")
        self.assertEqual(r, ["2026-05", "2026-11", "2027-02", "2026-03", None])


class TestContasCertas(Cantos):
    """As contas que não podem errar em silêncio: o acerto entre duas pessoas, a chave Pix, o código de barras e o que se guarda de
    um reembolso, com o que falta, o que não serve e o que está repetido."""

    def test_a_parte_de_cada_um(self):
        for valor, x, parte in ((10.01, {}, 5), (10.01, {"quanto": "tudo"}, 10.01), (10, {"quanto": "valor", "valor": 3.335}, 3.34), (10, {"quanto": "valor", "valor": 99}, 10),
                                (10, {"quanto": "valor"}, 0), (10, {"quanto": "valor", "valor": -4}, 0), (None, {}, 0)):
            self.assertEqual(self.js("T.parteRacha(a[0], a[1])", [valor, x]), parte, (valor, x))

    def test_o_acerto_so_com_o_que_da_para_acertar(self):
        def gasto(i, **k):
            return {"id": f"g{i}", "tipo": "despesa", "descricao": f"Gasto {i}", "valor": 10, "data": "2026-11-01", "pago": True, "conta": "k-ana", "racha": {"com": "Beto", "pagou": "Ana"}, **k}
        ls = [gasto(1), gasto(2, racha={"com": "Ana", "pagou": "Beto"}, valor=4), gasto(3, racha={"com": "Ana", "pagou": "Ana"}), gasto(4, racha={"com": "", "pagou": "Ana"}), gasto(5, racha={"com": "Beto", "pagou": "Ana", "ok": "2026-11-01"}),
              gasto(6, data="2026-12-01"), gasto(7, data=""), gasto(8, pago=False), gasto(9, tipo="receita"), gasto(10, valor=0), gasto(11, pulado=True), gasto(12, racha=None), gasto(13, descricao=None, valor=2)]
        self.abrir(base(bancos=BANCOS, lancamentos=ls))
        r = self.js("T.acertos().map(p => [p.deve, p.recebe, p.valor, p.itens.map(i => [i.id, i.parte])])")
        self.assertEqual(len(r), 1)
        self.assertEqual(r[0][:3], ["Beto", "Ana", 4])
        self.assertEqual(sorted(map(tuple, r[0][3])), [("g1", 5), ("g13", 1), ("g2", -2)])
        self.js("(T.abrirPix('par-que-nao-ha'), true)")
        self.assertIsNone(self.folha())
        self.js("(T.gerarPix(), true)")

    def test_a_chave_pix(self):
        self.abrir(base(bancos=BANCOS, lancamentos=[{"id": "g1", "tipo": "despesa", "descricao": "Pizza", "valor": 60, "data": "2026-11-01", "pago": True, "conta": "k-ana", "racha": {"com": "Beto", "pagou": "Ana"}}]))
        self.js("(T.abrirPix(T.acertos()[0].k), true)")
        self.esperar()
        self.tocar_em("pix-gerar")
        self.assertIn("Escreva a chave Pix de quem recebe.", self.folha_texto())
        self.js("(window.__pix = T.api.pix, T.api.pix = () => Promise.resolve({ chave: 'ana@exemplo.com', tipo: 'e-mail', lado: 21, desenho: 'M0 0h1v1H0z', codigo: '0002EXEMPLO' }), T.PIX.chave = 'ana@exemplo.com', true)")
        try:
            self.tocar_em("pix-gerar")
            self.pg.wait_for_function("window.GERENCIA_TESTE.PIX.cod && !window.GERENCIA_TESTE.PIX.lendo")
            self.assertIn("Chave do tipo e-mail.", self.folha_texto())
            self.assertEqual(self.dados()["ajustes"]["pix"], {"Ana": "ana@exemplo.com"})
            self.js("(T.fecharFolha(true), T.abrirPix(T.acertos()[0].k), true)")
            self.pg.wait_for_function("window.GERENCIA_TESTE.PIX.cod && !window.GERENCIA_TESTE.PIX.lendo")
            self.js("(T.PIX.lendo = true, T.gerarPix(), T.PIX.lendo = false, true)")
        finally:
            self.js("(T.api.pix = window.__pix, true)")

    def test_o_codigo_de_barras(self):
        """Feitos aqui, com os dígitos certos: o de consumo (com e sem o valor), o do banco e o de cada erro."""
        self.casa()
        consumo = """(seg, valor) => { const d = '8' + '1' + seg, dv = '67'.includes(seg) ? T.codMod10 : x => T.codMod11(x, false); const resto = String(Math.round(valor * 100)).padStart(11, '0') + '1'.repeat(29); return d + dv(d + resto) + resto; }"""
        for seg, valor in (("6", 12.34), ("8", 12.34), ("7", None), ("9", None)):
            r = self.js(f"(a => T.lerCodigo(({consumo})(a, 12.34)))(a)", seg)
            self.assertEqual((r.get("erro"), r.get("tipo"), r.get("valor"), len(r.get("codigo", ""))), (None, "consumo", valor, 48), seg)
            self.assertEqual(self.js("T.lerCodigo(a).codigo", r["codigo"]), r["codigo"], "os 48 números dão o mesmo")
            ruim = r["codigo"][:11] + str((int(r["codigo"][11]) + 1) % 10) + r["codigo"][12:]
            self.assertEqual(self.js("T.lerCodigo(a).erro === T.COD_NAO_BATE", ruim), True)
        self.assertTrue(self.js("T.lerCodigo('81' + '5' + '1'.repeat(41)).erro === T.COD_NAO_BATE"), "um segmento que não há")
        banco = """(fator, cent) => { const a = '0019', r = String(fator).padStart(4, '0') + String(cent).padStart(10, '0') + '1'.repeat(25); return a + T.codMod11(a + r, true) + r; }"""
        for fator, cent, vence, valor in ((1001, 1234, "2025-02-23", 12.34), (0, 0, None, None)):
            r = self.js(f"(a => T.lerCodigo(({banco})(a[0], a[1])))(a)", [fator, cent])
            self.assertEqual((r.get("erro"), r["tipo"], r["vence"], r["valor"], len(r["codigo"])), (None, "banco", vence, valor, 47))
            self.assertEqual(self.js("T.lerCodigo(a).codigo", r["codigo"]), r["codigo"])
            self.assertTrue(self.js("T.lerCodigo(a).erro === T.COD_NAO_BATE", r["codigo"][:9] + str((int(r["codigo"][9]) + 1) % 10) + r["codigo"][10:]))
        for ruim, erro in (("", "COD_NAO_E"), ("abc", "COD_NAO_E"), ("1" * 701, "COD_NAO_E"), ("1" * 20, "COD_NAO_E"), ("1" * 40, "COD_INCOMPLETO"), ("8" * 47, "COD_INCOMPLETO")):
            self.assertTrue(self.js(f"T.lerCodigo(a).erro === T.{erro}", ruim), ruim[:12])
        self.assertIn("não traz o valor", self.js(f"T.avisoCodigo({{ codigo: ({consumo})('9', 1), valor: 5 }})"))
        self.assertIn("é de R$", self.js(f"T.avisoCodigo({{ codigo: ({consumo})('6', 12.34) }})"))
        self.assertEqual(self.js(f"T.avisoCodigo({{ codigo: ({consumo})('6', 12.34), valor: 12.34 }})"), "")

    def test_o_que_se_guarda_de_um_reembolso(self):
        for x, fixo, o in ((None, False, None), ("x", False, None), ({"a": "vizinho"}, False, None), ({"a": "plano", "nome": "Ana", "espera": 12.345}, False, {"a": "plano", "espera": 12.35}),
                           ({"a": "pessoa", "nome": "  Beto   Lua ", "prazo": 400}, False, {"a": "pessoa", "nome": "Beto Lua", "prazo": None}), ({"a": "empresa", "prazo": 9.7, "pedido": "2026-11-01", "desistiu": "2026-11-02"}, False,
                            {"a": "empresa", "prazo": 9, "pedido": "2026-11-01", "desistiu": "2026-11-02"}), ({"a": "outro", "prazo": -1, "entrada": "l9", "ok": "2026-11-02", "voltou": 5}, False, {"a": "outro", "prazo": None, "entrada": "l9", "ok": "2026-11-02", "voltou": 5}),
                           ({"a": "plano", "entrada": "l9", "ok": "nunca"}, False, {"a": "plano"}), ({"a": "plano", "desde": "2026-13"}, True, {"a": "plano"}), ({"a": "plano", "desde": "2026-11"}, True, {"a": "plano", "desde": "2026-11"})):
            r = self.js("T.limparReembolso(a[0], a[1])", [x, fixo])
            if o and o.get("prazo", 0) is None:
                o["prazo"] = self.js("T.REEMB_PRAZO")
            self.assertEqual(r, o, x)

    def test_o_microfone_que_nao_abre(self):
        frases = {n: self.js("T.erroMicrofone(a && { name: a })", n) for n in ("NotAllowedError", "SecurityError", "NotFoundError", "OverconstrainedError", "NotReadableError", "NoApi", "Outro", None)}
        self.assertEqual(frases["NotAllowedError"], frases["SecurityError"])
        self.assertIn("está bloqueado", frases["SecurityError"])
        self.assertEqual(frases["OverconstrainedError"], "Não achei um microfone neste aparelho.")
        self.assertIn("usado por outro app", frases["NotReadableError"])
        self.assertIn("microfone", frases["NoApi"])
        self.assertEqual((frases["Outro"], frases[None]), ("Não consegui abrir o microfone. Tente de novo.",) * 2)

    def test_o_campo_recusado_fora_da_vista_aparece(self):
        """No celular o teclado não abre sozinho: a tela rola até o campo; com mouse, o foco vai nele."""
        r = self.js("""(() => { const c = y => ({ rolou: 0, focou: 0, focus() { this.focou++; }, scrollIntoView() { this.rolou++; }, getBoundingClientRect: () => ({ top: y, bottom: y + 50 }) });
            const dedo = { innerHeight: 800, matchMedia: () => ({ matches: false }) }, mouse = { innerHeight: 800, matchMedia: () => ({ matches: true }) };
            return [[-10, dedo], [900, dedo], [100, dedo], [100, { innerHeight: 800 }], [100, mouse], [10, { }]].map(([y, w]) => { const e = c(y); return [T.focarRecusado(e, w), e.rolou, e.focou]; }); })()""")
        self.assertEqual(r, [["rolou", 1, 0], ["rolou", 1, 0], ["", 0, 0], ["", 0, 0], ["foco", 1, 1], ["rolou", 1, 0]])

    def test_sair_do_selecionar(self):
        self.casa()
        self.js("(T.irPara('caixa'), T.lselComecar('l1'), true)")
        self.assertTrue(self.js("history.state.lsel === 1 && T.S.lsel.has('l1')"))
        self.js("(T.lselFim(), true)")
        self.pg.wait_for_function("window.GERENCIA_TESTE.S.lsel === null")


class TestSemAJanela(Cantos):
    """O que chega depois de a janela fechar (a foto, a voz, um toque atrasado) ou de outro aparelho apagar: nada muda e nada quebra."""

    def test_nada_acontece(self):
        self.casa()
        antes = self.js("JSON.stringify([T.S.d, T.S.ui])")
        self.js("""(async () => { T.fecharFolha(true); Object.assign(T, { IAS: null, CH: null, CAM: null, FIN: { id: 'nada', valor: 0, corta: 'parcelas' }, FFIN: null });
            T.iaUsarFotos(['x']); T.anexoDe('camera'); T.camPronto(); await T.camLuz(); T.camGaleria(); T.abrirEstava(0); T.abrirFixoIA(0); T.usarFixoIA(0, 'novo'); T.perguntaNova(); await T.comecarDitado();
            T.abrirFin('nada'); T.abrirExtraFin(); T.abrirBancoFin(); T.conferirAchado('conta:nada'); return true; })()""")
        self.esperar()
        self.assertIsNone(self.folha())
        self.assertEqual(self.js("JSON.stringify([T.S.d, T.S.ui])"), antes)

    def test_a_luz_da_camera(self):
        """A lanterna liga e desliga; no aparelho que não deixa, o botão dela sai."""
        self.casa()
        r = self.js("""(async () => { const pedidos = [], tr = { applyConstraints: c => { pedidos.push(c.advanced[0].torch); return window.__semLuz ? Promise.reject(new Error('não')) : Promise.resolve(); } };
            T.CAM = { stream: { getVideoTracks: () => [tr], getTracks: () => [] }, fotos: [], luz: false, temLuz: true, h: 0 };
            await T.camLuz(); const a = T.CAM.luz; await T.camLuz(); const b = T.CAM.luz; window.__semLuz = true; await T.camLuz(); const c = [T.CAM.luz, T.CAM.temLuz]; delete window.__semLuz; T.CAM = null; return [a, b, c, pedidos]; })()""")
        self.assertEqual(r, [True, False, [False, False], [True, False, True]])

    def test_um_financiamento_que_saiu_em_outro_aparelho(self):
        fin = {"id": "fi1", "nome": "Carro", "tipo": "veiculo", "valor": 10000, "juros": 1, "juros_em": "mes", "vezes": 12, "primeira": "2026-10-10", "sac": False, "extras": [{"id": "fx1", "data": "2026-10-20", "valor": 500, "corta": "parcelas"}]}
        self.abrir(base(bancos=BANCOS, financiamentos=[fin]))
        self.js("(T.abrirFin('fi1'), T.abrirExtraFin('nada'), true)")
        self.esperar()
        self.assertEqual((self.folha(), self.niveis()), ("Carro", 1), "a antecipação que saiu não abre")
        self.js("(T.abrirExtraFin('fx1'), true)")
        self.esperar()
        self.assertEqual(self.folha(), "Já antecipei")
        self.js("(T.S.d.financiamentos = [], true)")
        self.js("T.mudarFin(x => { x.nome = 'Outro'; }, 'Salvo')")
        self.assertEqual((self.aviso(), self.dados()["financiamentos"]), ("Esse financiamento foi apagado em outro aparelho.", []))

    def test_a_cota_das_cotacoes(self):
        self.assertEqual([self.js("T.cotaBrapiHtml(a)", c) for c in (None, {}, {"limite": 0})], ["", "", ""])
        for cota, tom in (({"limite": 100, "usadas": 10}, ""), ({"limite": 100, "usadas": 75}, " aviso"), ({"limite": 100, "usadas": 95}, " erro"), ({"limite": 100, "usadas": 1, "restam": 0}, " erro"), ({"limite": "x", "usadas": "y", "restam": "z"}, " erro")):
            h = self.js("T.cotaBrapiHtml(a)", cota)
            self.assertEqual((" erro" in h, " aviso" in h), (tom == " erro", tom == " aviso"), cota)

    def test_o_banco_pelo_nome(self):
        for nome in ("", "  ", "!!!", None):
            self.assertIsNone(self.js("T.bancoBrPorNome(a)", nome))
        comum = self.js("T.BANCOS_BR.find(b => b.comum).nome")
        self.assertEqual(self.js("T.bancoBrPorNome(a).nome", comum.upper()), comum)
        self.assertEqual(self.js("T.bancoBrPorNome(a).nome", comum + " da Ana"), comum)
        self.assertIsNone(self.js("T.bancoBrPorNome('Banco que ninguém conhece')"))

    def test_as_perguntas_guardadas(self):
        self.casa()
        padrao = self.js("T.perguntasPadrao()")
        self.js("T.guardarPerguntas(['Quanto gastei?', '  ', 3])")
        self.assertEqual(self.js("T.perguntasChat()"), ["Quanto gastei?"])
        self.js("(localStorage.setItem(T.PERG, '{quebrado'), true)")
        self.assertEqual(self.js("T.perguntasChat()"), padrao)
        self.js("(localStorage.setItem(T.PERG, '{}'), true)")
        self.assertEqual(self.js("T.perguntasChat()"), padrao)
        self.js("T.guardarPerguntas(null)")
        self.assertIsNone(self.js("localStorage.getItem(T.PERG)"))

    def test_o_que_falha_ao_carregar_fica_dito(self):
        """Um cartão que pede sozinho e não recebe diz por quê, com o Tentar de novo, e se completa quando a pessoa toca."""
        self.casa(email=True)
        for nome, api, campo in (("mem", "memoria", "mem"), ("senhas", "senhas", "senhas"), ("energia", "energia", "energia"), ("cotacoes", "cotacoes", "cotacoes")):
            with self.subTest(pedido=api):
                r = self.js("""(async ([nome, api, campo]) => { const antes = T.api[api], fn = { memoria: 'carregarMemoria', senhas: 'carregarSenhas', energia: 'carregarEnergia', cotacoes: 'carregarCotacoes' }[api];
                    delete T.S[campo]; let vezes = 0; T.api[api] = () => { vezes++; return vezes === 1 ? Promise.reject(new Error('Não foi desta vez.')) : antes.call(T.api); };
                    try { T[fn](); T[fn](); await new Promise(r => setTimeout(r, 30)); const falta = T.FALTA.has(nome) && T.faltaCartao(nome); T.pedirDeNovo(nome); T.pedirDeNovo('nada'); await new Promise(r => setTimeout(r, 30)); return [falta, T.FALTA.has(nome)]; }
                    finally { T.api[api] = antes; } })(a)""", [nome, api, campo])
                self.assertIn("Não foi desta vez.", r[0])
                self.assertIn("Tentar de novo", r[0])
                self.assertFalse(r[1])


class TestCopiar(Cantos):
    def test_copiar_e_sem_deixar(self):
        self.casa()
        self.js("""(() => { const i = document.createElement('input'); i.id = 'copia-teste'; i.value = 'abc'; document.body.appendChild(i);
            Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText: t => { window.__copiado = t; return Promise.resolve(); } } }); return true; })()""")
        self.js("T.copiarCampo('copia-teste')")
        self.assertEqual((self.aviso(), self.js("window.__copiado")), ("Copiado", "abc"))
        self.js("(Object.defineProperty(navigator, 'clipboard', { configurable: true, value: undefined }), true)")
        self.js("T.copiarCampo('copia-teste')")
        self.assertEqual(self.aviso(), "Toque e segure no texto para copiar")
        self.js("T.copiarCampo('nada-com-este-id')")
        self.js("(document.getElementById('copia-teste').remove(), delete navigator.clipboard, true)")


class TestForaDaPrevia(TS.TelaSistema):
    """Com o servidor: o PDF do relatório baixa pela página de fora, e o que outro app mudou aparece sozinho."""
    DEMO = False

    def test_o_pdf_do_relatorio(self):
        r = self.js("""(() => { const a = document.createElement('a'); a.href = 'api/relatorio.pdf'; a.setAttribute('download', 'relatorio.pdf'); let parou = 0, link = null;
            const o = HTMLAnchorElement.prototype.dispatchEvent; HTMLAnchorElement.prototype.dispatchEvent = function (e) { link = [this.download, this.target, e.type]; return true; };
            try { T.baixarPdfRelatorio({ preventDefault: () => { parou++; } }, a); } finally { HTMLAnchorElement.prototype.dispatchEvent = o; }
            return [parou, link, document.querySelectorAll('body > a[download]').length]; })()""")
        self.assertEqual(r, [1, ["relatorio.pdf", "_blank", "click"], 0])
        self.assertEqual(self.aviso(), "Baixando o PDF…")


class TestTecladoDoCelular(TS.TelaSistema):
    """Nada abre o teclado sozinho: num aparelho de toque, o foco num campo de texto só fica quando vem do toque da pessoa, ou
    quando ela já estava escrevendo."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.ctx.close()
        cls.ctx = cls.b.new_context(timezone_id="America/Sao_Paulo", locale="pt-BR", viewport={"width": 390, "height": 844}, reduced_motion="reduce", has_touch=True, is_mobile=True)
        cls.pg = cls.nova_pagina(cls.erros)
        cls.pg.wait_for_function(TS.PRONTO)
        cls.pg.evaluate("window.__UI0 = JSON.stringify(window.GERENCIA_TESTE.S.ui)")

    def setUp(self):
        self.js("""(() => { document.getElementById('mesa')?.remove(); const d = document.createElement('div'); d.id = 'mesa'; d.style.cssText = 'position:fixed;inset:0;background:#fff;z-index:99999';
            d.innerHTML = '<label for="t1" id="r1">Nome</label><input id="t1"><label><span id="r2">Outro</span> <input id="t2" type="search"></label><div data-escrever id="folha">papel<textarea id="t3"></textarea></div>'
              + '<input id="t4" type="checkbox"><button id="b1">Botão</button><div id="t5" contenteditable>texto</div><input id="t6" disabled>'; document.body.appendChild(d); return true; })()""")

    def tearDown(self):
        self.js("(document.getElementById('mesa').remove(), true)")
        super().tearDown()

    def foco(self):
        return self.js("document.activeElement.id || ''")

    def passar(self):
        """O tempo de um toque valer (1,5 s) e o de quem estava escrevendo (1 s): o relógio da página anda."""
        self.pg.clock.set_fixed_time(self.js("new Date(Date.now() + 5000).toISOString()"))

    def test_so_com_o_toque(self):
        self.passar()
        for c in ("t1", "t3", "t5"):
            self.js("(document.getElementById(a).focus(), true)", c)
            self.assertNotEqual(self.foco(), c, "o app pediu o foco sozinho")
        self.js("(document.getElementById('t4').focus(), true)")
        self.assertEqual(self.foco(), "t4", "o que não escreve pode")
        self.pg.tap("#t1")
        self.assertEqual(self.foco(), "t1")
        self.js("(document.getElementById('t3').focus(), true)")
        self.assertEqual(self.foco(), "t3", "já estava escrevendo: o app pode levar ao campo seguinte")
        self.js("(document.activeElement.blur(), document.getElementById('t1').focus(), true)")
        self.assertEqual(self.foco(), "t1", "saiu há menos de um segundo")
        self.js("(document.activeElement.blur(), true)")
        self.passar()
        self.js("(document.getElementById('t1').focus(), true)")
        self.assertNotEqual(self.foco(), "t1", "saiu há mais tempo")

    def test_o_toque_no_rotulo_e_na_folha(self):
        for alvo, campo in (("#r1", "t1"), ("#r2", "t2"), ("#folha", "t3")):
            with self.subTest(alvo=alvo):
                self.js("(document.activeElement.blur(), true)")
                self.passar()
                self.pg.tap(alvo, position={"x": 4, "y": 4})
                self.js("(document.getElementById(a).focus(), true)", campo)
                self.assertEqual(self.foco(), campo)
        self.js("(document.activeElement.blur(), true)")
        self.passar()
        self.pg.tap("#b1")
        self.js("(document.getElementById('t2').focus(), true)")
        self.assertNotEqual(self.foco(), "t2", "o toque num botão não vale para um campo")


if __name__ == "__main__":
    unittest.main()
