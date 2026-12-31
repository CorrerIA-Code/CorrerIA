"""Dois aparelhos salvando ao mesmo tempo: a mudança desta tela entra em cima do que o outro gravou, sem pedir para salvar de novo e sem desfazer
nada do outro. O outro aparelho é a mesma prévia, gravando com a revisão de agora."""
import json
import unittest

from tests.screen_base import BANKS, Screen, base


def wake_alarm(id, description, value, **more):
    return dict({"id": id, "tipo": "despesa", "descricao": description, "valor": value, "categoria": "", "conta": "k-ana", "cartao": False,
                 "data": "2026-11-05", "pago": False, "obs": ""}, **more)


LIGHT = {"id": "r-luz", "tipo": "despesa", "descricao": "Luz", "valor": 150, "categoria": "", "conta": "k-ana", "cartao": False, "obs": "",
       "dia": 10, "inicio": "2026-01", "fim": None}
CDB = {"id": "i-cdb", "nome": "CDB Azul", "banco": "b-azul", "tipo": "cdb", "valor": 1000, "data_valor": "2026-11-02", "indexador": "cdi_pct",
       "taxa": 100, "titular": "meu", "liquidez": "diaria"}
TES = dict(CDB, id="i-tes", nome="Tesouro Selic", valor=500)
CONTRIBUTION = {"id": "r-apo", "tipo": "despesa", "descricao": "Aporte mensal", "valor": 300, "categoria": "c-investimentos", "conta": "k-ana", "cartao": False, "obs": "",
          "dia": 10, "inicio": "2026-11", "fim": None, "aporte": True, "investimento": "i-cdb"}
HAVE_CHANGED = "Os dados mudaram em outro aparelho. Confira e tente de novo."
GONE = "Esse investimento foi apagado em outro aparelho."
DONE = "Já foi salvo em outro aparelho."


def read_data(description, value, **more):
    """Uma linha do que a IA leu."""
    return dict({"tipo": "despesa", "descricao": description, "valor": value, "data": "2026-11-02", "categoria": "", "parcela_atual": 0, "parcelas_total": 0, "cartao": False,
                 "banco": "", "situacao": "feito", "confianca": "alta"}, **more)


def inv_read(name, value=0, contribution=0, existing=""):
    return {"existente": existing, "nome": name, "banco": "Banco Azul", "tipo": "cdb", "valor": value, "aporte": contribution, "indexador": "cdi_pct", "taxa": 100, "vencimento": "",
            "liquidez": "diaria", "dono": "", "confianca": "alta"}


class TestTwoDevices(Screen):
    def open_(self, **more):
        super().open_(base(bancos=BANKS, **more), ui={"tab": "caixa"})

    def other(self, change_info):
        """O outro aparelho grava (mudanca: o que ele faz com os dados d); esta tela continua com a revisão de antes."""
        self._raw(f"""(async () => {{ const d = await T.api.state(); const f = d => {{ {change_info} }}; f(d); await T.api.save(d); return true; }})()""")

    def save(self, mut, ok="Salvo", undo=False):
        self._raw(f"T.persist(d => {{ {mut} }}, a[0], a[1])", [ok, undo])
        self.wait()

    def entry(self, id):
        return next((x for x in self.data()["lancamentos"] if x["id"] == id), None)

    def edit(self, id):
        self._raw("(T.openEntry(a), true)", id)
        self.wait()

    def test_cada_um_lanca_uma_coisa(self):
        self.open_(lancamentos=[wake_alarm("l1", "Padaria", 12)])
        self._raw("(T.openEntry(null, { tipo: 'despesa' }), true)")
        self.type_in("#lf-value", "5000")
        self.fill_in("#lf-desc", "Farmácia")
        self.other("d.lancamentos.push({ id: 'x-beto', tipo: 'despesa', descricao: 'Mercado do Beto', valor: 80, categoria: '', conta: '', cartao: false, data: '2026-11-02', pago: true, obs: '' });")
        self.click('.page-sheet [data-a="lf-salvar"]:not([data-mais])')
        self.assertIsNone(self.sheet(), "salvou na primeira vez")
        self.assertNotIn("aparelho", self.notice() or "")
        self.assertEqual(sorted(x["descricao"] for x in self.data()["lancamentos"]), ["Farmácia", "Mercado do Beto", "Padaria"])

    def test_o_mesmo_lancamento_cada_um_num_campo(self):
        """O do achado: a Ana pôs R$ 333 e o Beto só mudou o nome; os R$ 333 sumiam no segundo Salvar dele."""
        self.open_(lancamentos=[wake_alarm("l1", "Dentista", 300)])
        self.edit("l1")
        self.other("d.lancamentos[0].valor = 333; d.lancamentos[0].categoria = 'c-saude';")
        self.fill_in("#lf-desc", "Dentista do Beto")
        self.click('.page-sheet [data-a="lf-salvar"]:not([data-mais])')
        self.assertIsNone(self.sheet())
        l = self.entry("l1")
        self.assertEqual((l["descricao"], l["valor"], l["categoria"]), ("Dentista do Beto", 333, "c-saude"))

    def test_no_mesmo_campo_vale_o_de_quem_salvou_por_ultimo(self):
        self.open_(lancamentos=[wake_alarm("l1", "Dentista", 300)])
        self.edit("l1")
        self.other("d.lancamentos[0].valor = 333; d.lancamentos[0].obs = 'com recibo';")
        self.type_in("#lf-value", "31000")
        self.click('.page-sheet [data-a="lf-salvar"]:not([data-mais])')
        self.assertEqual((self.entry("l1")["valor"], self.entry("l1")["obs"]), (310, "com recibo"))

    def test_um_apaga_o_que_o_outro_muda(self):
        self.open_(lancamentos=[wake_alarm("l1", "Dentista", 300), wake_alarm("l2", "Luz", 90)])
        self.edit("l1")
        self.other("d.lancamentos = d.lancamentos.filter(l => l.id !== 'l1');")
        self.fill_in("#lf-desc", "Dentista do Beto")
        self.click('.page-sheet [data-a="lf-salvar"]:not([data-mais])')
        self.assertEqual([x["descricao"] for x in self.data()["lancamentos"]], ["Dentista do Beto", "Luz"], "quem acabou de escrever não perde o que fez")
        self.other("d.lancamentos.find(l => l.id === 'l2').valor = 95;")
        self.save("d.lancamentos = d.lancamentos.filter(l => l.id !== 'l2');", "Lançamento apagado", True)
        self.assertIsNone(self.entry("l2"), "o Apagar vale")
        self.click("#toast button")
        self.assertEqual(self.entry("l2")["valor"], 95, "e o Desfazer traz como o outro tinha deixado")

    def test_mudar_varios_nao_traz_de_volta_o_que_o_outro_apagou(self):
        self.open_(lancamentos=[wake_alarm("l1", "A", 1), wake_alarm("l2", "B", 2), wake_alarm("l3", "C", 3)])
        self.other("d.lancamentos = d.lancamentos.filter(l => l.id !== 'l2');")
        self.save("for (const l of d.lancamentos) l.categoria = 'c-lazer';")
        self.assertEqual([(x["id"], x["categoria"]) for x in self.data()["lancamentos"]], [("l1", "c-lazer"), ("l3", "c-lazer")])

    def test_apagar_o_banco_limpa_tambem_o_que_o_outro_acabou_de_lancar(self):
        self.open_()
        self.other("d.lancamentos.push({ id: 'x-beto', tipo: 'despesa', descricao: 'Mercado', valor: 80, categoria: '', conta: 'k-ana', cartao: true, data: '2026-11-02', pago: false, obs: '' });")
        self.save("d.bancos = d.bancos.filter(b => b.id !== 'b-azul'); for (const l of d.lancamentos) if (l.conta === 'k-ana') { l.conta = ''; l.cartao = false; }")
        self.assertEqual((self.entry("x-beto")["conta"], self.entry("x-beto")["cartao"]), ("", False))

    def test_os_dois_tocam_em_paguei_no_mesmo_fixo(self):
        self.open_(recorrencias=[LIGHT])
        self.click('button.watched[data-id="v:r-luz:2026-11"]')
        self.type_in("#pay-v", "18000")
        self.other("""d.lancamentos.push({ id: 'x-beto', tipo: 'despesa', descricao: 'Luz', valor: 175, categoria: '', conta: 'k-ana', cartao: false, data: '2026-11-10', pago: true, obs: 'no app do banco',
            recorrencia: 'r-luz', competencia: '2026-11' });""")
        self.click('.dialog-footer [data-a="pg-ok"]')
        ls = self.data()["lancamentos"]
        self.assertEqual([(x["id"], x["valor"], x["pago"]) for x in ls], [("x-beto", 180, True)], "a conta entra uma vez só no caixa")

    def test_um_apaga_so_este_mes_e_o_outro_toca_em_paguei(self):
        """A tela dizia «Pagamento confirmado», e a conta não entrava no caixa: ficava paga e apagada ao mesmo tempo."""
        self.open_(recorrencias=[LIGHT])
        self.other("d.lancamentos.push({ id: 'x-pulado', tipo: 'despesa', descricao: 'Luz', valor: 150, categoria: '', conta: 'k-ana', cartao: false, data: '2026-11-10',"
                   " pago: false, obs: '', recorrencia: 'r-luz', competencia: '2026-11', pulado: true });")
        self.save("d.lancamentos.push({ id: 'x-pago', tipo: 'despesa', descricao: 'Luz', valor: 150, categoria: '', conta: 'k-ana', cartao: false, data: '2026-11-10',"
                  " pago: true, obs: '', recorrencia: 'r-luz', competencia: '2026-11' });", "Pagamento confirmado")
        (l,) = self.data()["lancamentos"]
        self.assertEqual((l["pago"], l.get("pulado")), (True, None))
        self.assertEqual(self.js("T.S.d.lancamentos.filter(l => !l.pulado && l.pago).length"), 1, "e entra no caixa")

    def test_os_dois_aplicam_no_mesmo_investimento(self):
        self.open_(investimentos=[CDB, TES])
        self._raw("(T.openInvest('i-cdb'), true)")
        self.type_in("#apply-v", "10000")
        self.click('.page-sheet [data-a="ap-destino"][data-v="nenhum"]')
        self.other("const i = d.investimentos.find(x => x.id === 'i-cdb'); i.valor = 1050; i.nome = 'CDB do Azul';")
        self.click('.dialog-footer [data-a="ap-ok"]')
        self.assertIsNone(self.sheet())
        i = self.data()["investimentos"][0]
        self.assertEqual((i["valor"], i["nome"]), (1150, "CDB do Azul"), "R$ 50 dele e R$ 100 daqui")

    def test_transferir_depois_de_o_outro_aplicar(self):
        self.open_(investimentos=[CDB, TES])
        self._raw("(T.openTransfer('i-cdb'), true)")
        self.click('.page-sheet [data-a="tr-tudo"]')
        self.click('.page-sheet [data-a="tr-para"][data-v="i-tes"]')
        self.other("d.investimentos.find(x => x.id === 'i-cdb').valor = 1050;")
        self.click('.dialog-footer [data-a="tr-ok"]')
        self.assertIsNone(self.sheet())
        self.assertEqual([i["valor"] for i in self.data()["investimentos"]], [50, 1500], "o dinheiro do outro não some")

    def test_os_dois_ajustam_o_saldo(self):
        self.open_(lancamentos=[wake_alarm("l1", "Salário", 1000, tipo="receita", pago=True, data="2026-11-01")])
        self._raw("(T.openSetting(), true)")
        self.type_in("#adjust-v", "120000")
        self.other("d.lancamentos.push({ id: 'x-beto', tipo: 'receita', descricao: 'Ajuste de saldo', valor: 200, categoria: '', conta: '', cartao: false, data: '2026-11-02', pago: true, ajuste: true, obs: '' });")
        self.click('.dialog-footer [data-a="aj-ok"]')
        self.assertIsNone(self.sheet())
        self.assertEqual(self.js("T.round2(T.cashBalance())"), 1200)
        self.assertEqual(len(self.data()["lancamentos"]), 2, "o ajuste do outro já deixou certo")

    def test_uma_conta_a_mais_no_banco_que_esta_aberto(self):
        self.open_()
        self._raw("(T.openBank('b-azul'), true)")
        self.wait()
        self.other("d.bancos[0].contas.push({ id: 'k-caio', pessoa: 'Caio', cartao: false, fechamento: 1, vencimento: 10 });")
        self.fill_in("#b-name", "Banco Azul Claro")
        self.click('[data-a="b-salvar"]:not([data-mais])')
        b = self.data()["bancos"][0]
        self.assertEqual((b["nome"], [k["id"] for k in b["contas"]]), ("Banco Azul Claro", ["k-ana", "k-beto", "k-caio"]))

    def test_uma_chave_cada_um(self):
        self.open_()
        self.other("d.ajustes.dicas = false;")
        self.save("d.ajustes.op_dias = 3;")
        a = self.data()["ajustes"]
        self.assertEqual((a["dicas"], a["op_dias"]), (False, 3))

    def test_o_outro_nao_para_de_salvar(self):
        """Depois de quatro tentativas, o aviso de antes: os dados do outro na tela e a janela aberta, com o que foi digitado."""
        self.open_(lancamentos=[wake_alarm("l1", "Dentista", 300)])
        self.edit("l1")
        self.fill_in("#lf-desc", "Dentista do Beto")
        self._raw("""(() => { const de = T.api.save; let n = 0; window.__vezes = () => n;
            T.api.save = async c => { n++; const d = await T.api.state(); d.lancamentos[0].valor++; await de(d); return de(c); };
            window.__volta = () => { T.api.save = de; }; return true; })()""")
        self.addCleanup(self._raw, "(window.__volta(), true)")
        self.click('.page-sheet [data-a="lf-salvar"]:not([data-mais])')
        self.assertEqual(self.notice(), "Os dados mudaram em outro aparelho. Confira e tente de novo.")
        self.assertEqual(self._raw("window.__vezes()"), 4)
        self.assertEqual((self.sheet(), self.pg.input_value("#lf-desc")), ("Despesa", "Dentista do Beto"))
        self.assertEqual(self.entry("l1")["valor"], 304, "os dados do outro aparelho")
        self._raw("(window.__volta(), true)")
        self.click('.page-sheet [data-a="lf-salvar"]:not([data-mais])')
        self.assertEqual(self.entry("l1")["descricao"], "Dentista do Beto")

    # ---- a mesma coisa feita nos dois aparelhos: vale uma vez (antes da 1.192.0, o segundo só avisava)
    def values(self):
        return [i["valor"] for i in self.data()["investimentos"]]

    def test_os_dois_transferem_o_mesmo_dinheiro(self):
        self.open_(investimentos=[CDB, TES])
        self._raw("(T.openTransfer('i-cdb'), true)")
        self.click('.page-sheet [data-a="tr-tudo"]')
        self.click('.page-sheet [data-a="tr-para"][data-v="i-tes"]')
        self.other("d.investimentos[1].valor += d.investimentos[0].valor; d.investimentos[0].valor = 0;")
        self.click('.dialog-footer [data-a="tr-ok"]')
        self.assertEqual((self.notice(), self.values()), (HAVE_CHANGED, [0, 1500]), "o dinheiro não se multiplica")
        self.assertEqual(self.sheet(), "Transferir de CDB Azul")
        self.assertIn("Tudo (R$ 0)", self.sheet_text(), "a janela mostra o que há agora")
        self.click('.dialog-footer [data-a="tr-ok"]')
        self.assertIn("Passa do valor de hoje (R$ 0,00).", self.sheet_text())
        self.assertEqual(self.values(), [0, 1500])

    def test_transferir_do_que_o_outro_apagou(self):
        self.open_(investimentos=[CDB, TES])
        self._raw("(T.openTransfer('i-cdb'), true)")
        self.type_in("#transfer-v", "20000")
        self.click('.page-sheet [data-a="tr-para"][data-v="i-tes"]')
        self.other("d.investimentos = d.investimentos.filter(i => i.id !== 'i-tes');")
        self.click('.dialog-footer [data-a="tr-ok"]')
        self.assertEqual((self.notice(), self.values(), self.sheet()), (HAVE_CHANGED, [1000], "Transferir de CDB Azul"), "o destino sumiu: escolhe outro")
        self.other("d.investimentos = [];")
        self._raw("(T.S.d.investimentos.push(a), true)", TES)  # a tela de antes
        self.click('.page-sheet [data-a="tr-apagar"][data-v=""]') if self.account('.page-sheet [data-a="tr-apagar"]') else None
        self._raw("(T.TR.para = 'i-tes', true)")
        self.click('.dialog-footer [data-a="tr-ok"]')
        self.assertEqual((self.notice(), self.values(), self.sheet()), (GONE, [], None))

    def test_o_mesmo_aporte_confirmado_nos_dois(self):
        """O Apliquei, a janela do lançamento e o Aplicar mais com baixa no aporte do mês."""
        i_paid = """const i = d.investimentos.find(x => x.id === 'i-cdb'); i.valor = 1300; d.lancamentos.push({ id: 'x-beto', tipo: 'despesa', descricao: 'Aporte mensal', valor: 300,
            categoria: 'c-investimentos', conta: 'k-ana', cartao: false, data: '2026-11-10', pago: true, obs: '', recorrencia: 'r-apo', competencia: '2026-11', aporte: true, investimento: 'i-cdb' });"""

        def i_applied():
            self._raw("(T.openPay('v:r-apo:2026-11'), true)")
            return '.dialog-footer [data-a="pg-ok"]'

        def ledger_entry():
            self.edit("v:r-apo:2026-11")
            self._raw("(Object.assign(T.LF, { pago: true, investimento: 'i-cdb' }), T.renderSheet(), true)")
            return '.page-sheet [data-a="lf-salvar"]:not([data-mais])'

        def apply():
            self._raw("(T.openInvest('i-cdb'), true)")
            self.type_in("#apply-v", "30000")
            self.assertEqual(self._raw("T.AP.destino"), "v:r-apo:2026-11")
            return '.dialog-footer [data-a="ap-ok"]'
        for opens in (i_applied, ledger_entry, apply):
            with self.subTest(opens.__name__):
                self.open_(investimentos=[CDB, TES], recorrencias=[CONTRIBUTION])
                button = opens()
                self.other(i_paid)
                self.click(button)
                self.assertEqual((self.notice(), self.sheet()), ("Esse aporte já foi confirmado em outro aparelho.", None))
                self.assertEqual((self.values(), len(self.data()["lancamentos"])), ([1300, 500], 1), "soma uma vez no investimento")

    def test_aplicar_no_que_o_outro_apagou(self):
        self.open_(investimentos=[CDB, TES], recorrencias=[CONTRIBUTION])
        self._raw("(T.openInvest('i-cdb'), true)")
        self.type_in("#apply-v", "10000")
        self.other("d.investimentos = d.investimentos.filter(i => i.id !== 'i-cdb');")
        self.click('.dialog-footer [data-a="ap-ok"]')
        self.assertEqual((self.notice(), self.sheet(), self.values(), self.data()["lancamentos"]), (GONE, None, [500], []), "o investimento não volta")
        # no Apliquei, a janela fica: dá para escolher outro investimento
        self.open_(investimentos=[CDB, TES], recorrencias=[CONTRIBUTION])
        self._raw("(T.openPay('v:r-apo:2026-11'), true)")
        self.other("d.investimentos = d.investimentos.filter(i => i.id !== 'i-cdb');")
        self.click('.dialog-footer [data-a="pg-ok"]')
        self.assertEqual((self.notice(), self.sheet(), self.values(), self.data()["lancamentos"]), (GONE, "Confirmar aporte", [500], []))

    def test_os_dois_dizem_quanto_tem_agora(self):
        """O total novo, visto no app do banco pelos dois: o aporte é a diferença para o que já está lançado."""
        self.open_(investimentos=[CDB, TES])
        self._raw("(T.openInvest('i-cdb'), true)")
        self.click('.page-sheet [data-a="ap-modo"][data-v="total"]')
        self.type_in("#apply-v", "150000")
        self.other("d.investimentos[0].valor = 1400;")
        self.click('.dialog-footer [data-a="ap-ok"]')
        self.assertEqual((self.values(), [x["valor"] for x in self.data()["lancamentos"]]), ([1500, 500], [100]))
        self._raw("(T.openInvest('i-cdb'), true)")
        self.click('.page-sheet [data-a="ap-modo"][data-v="total"]')
        self.type_in("#apply-v", "160000")
        self.other("d.investimentos[0].valor = 1600;")
        self.click('.dialog-footer [data-a="ap-ok"]')
        self.assertEqual((self.notice(), self.values(), len(self.data()["lancamentos"])), (HAVE_CHANGED, [1600, 500], 1), "o outro já tinha posto")

    def check(self, items=(), invs=()):
        """A conferência do que a IA leu, aberta."""
        self._raw("(T.openIA('caixa'), T.aiResult(a), true)", {"lancamentos": list(items), "investimentos": list(invs)})
        self.wait()

    def test_a_mesma_fatura_conferida_nos_dois(self):
        fair = "d.lancamentos.push({ id: 'x-feira', tipo: 'despesa', descricao: 'Feira', valor: 40, categoria: '', conta: '', cartao: false, data: '2026-11-02', pago: true, obs: '' });"
        bread = fair.replace("x-feira", "x-pao").replace("Feira", "Pão").replace("40", "12")
        self.open_()
        self.check([read_data("Feira", 40), read_data("Pão", 12)])
        self.other(fair + bread)
        self.click('.dialog-footer [data-a="ia-salvar"]')
        self.assertEqual((self.notice(), self.sheet(), len(self.data()["lancamentos"])), (DONE, None, 2), "tudo já estava lá")
        # só uma das linhas: as outras continuam marcadas, e ela mostra que já foi lançada
        self.open_()
        self.check([read_data("Feira", 40), read_data("Pão", 12)])
        self.other(fair)
        self.click('.dialog-footer [data-a="ia-salvar"]')
        self.assertEqual((self.notice(), len(self.data()["lancamentos"])), (HAVE_CHANGED, 1))
        self.assertEqual(self._raw("T.AIS.itens.map(i => [i.marcado, i.dup])"), [[False, True], [True, False]])
        self.assertEqual(self.account('.page-sheet .ai-item.off'), 1, "a janela já mostra")
        self.click('.dialog-footer [data-a="ia-salvar"]')
        self.assertEqual(sorted(x["descricao"] for x in self.data()["lancamentos"]), ["Feira", "Pão"])
        # quem marca de novo quer lançar mesmo assim
        self.open_()
        self.check([read_data("Feira", 40), read_data("Pão", 12)])
        self.other(fair)
        self.click('.dialog-footer [data-a="ia-salvar"]')
        self.click('.page-sheet [data-a="ia-marca"]')
        self.click('.dialog-footer [data-a="ia-salvar"]')
        self.assertEqual(sorted(x["descricao"] for x in self.data()["lancamentos"]), ["Feira", "Feira", "Pão"])

    def test_o_que_a_ia_leu_e_vai_para_o_fixo(self):
        self.open_(recorrencias=[LIGHT])
        self.check([read_data("Luz", 180)])
        self._raw("(Object.assign(T.AIS.itens[0], { fixo: 'r-luz', fixoNome: 'Luz', fixoMes: '2026-11' }), true)")
        self.other("""d.lancamentos.push({ id: 'x-beto', tipo: 'despesa', descricao: 'Luz', valor: 180, categoria: '', conta: 'k-ana', cartao: false, data: '2026-11-10', pago: true, obs: '',
            recorrencia: 'r-luz', competencia: '2026-11' });""")
        self.click('.dialog-footer [data-a="ia-salvar"]')
        self.assertEqual((self.notice(), self.sheet(), len(self.data()["lancamentos"])), (DONE, None, 1))

    def test_o_investimento_que_a_ia_leu_nos_dois(self):
        self.open_(investimentos=[CDB])
        self.check(invs=[inv_read("CDB Azul", contribution=200, existing="i-cdb"), inv_read("LCA Azul", value=700)])
        self.other("d.investimentos[0].valor = 1200; d.investimentos.push(Object.assign({}, d.investimentos[0], { id: 'x-lca', nome: 'LCA Azul', valor: 700 }));")
        self.click('.dialog-footer [data-a="ia-salvar"]')
        self.assertEqual((self.notice(), self.sheet(), self.values()), (DONE, None, [1200, 700]))
        # o saldo lido por inteiro não soma: pode gravar de novo
        self.open_(investimentos=[CDB])
        self.check(invs=[inv_read("CDB Azul", value=1250, existing="i-cdb")])
        self.other("d.investimentos[0].valor = 1200;")
        self.click('.dialog-footer [data-a="ia-salvar"]')
        self.assertEqual((self.sheet(), self.values()), (None, [1250]))

    def test_a_conversa_confirmada_nos_dois(self):
        self.open_()
        self._raw("""(T.CH = { msgs: [{ id: 'm1', acoes: { lancamentos: a }, estado: {} }] }, window.__de = T.api.chatDoAction, T.api.chatDoAction = async () => ({ mensagens: null }), true)""",
                  [read_data("Feira", 40), read_data("Pão", 12)])
        self.addCleanup(self._raw, "(T.api.chatDoAction = window.__de, T.CH = null, T.closeSheet(true), true)")
        self.other("d.lancamentos.push({ id: 'x-feira', tipo: 'despesa', descricao: 'Feira', valor: 40, categoria: '', conta: '', cartao: false, data: '2026-11-02', pago: true, obs: '' });")
        self._raw("(T.confirmChatAction('m1', 'lancamentos'), true)")
        self.wait()
        self.assertEqual((self.notice(), self.sheet()), (HAVE_CHANGED, "Conferir lançamentos"), "abre a conferência, com a que falta marcada")
        self.assertEqual(self._raw("T.AIS.itens.map(i => i.marcado)"), [False, True])
        self._raw("(T.closeSheet(true), true)")
        self.other("d.lancamentos.push({ id: 'x-pao', tipo: 'despesa', descricao: 'Pão', valor: 12, categoria: '', conta: '', cartao: false, data: '2026-11-02', pago: true, obs: '' });")
        self._raw("(T.S.d.lancamentos = [], T.confirmChatAction('m1', 'lancamentos'), true)")
        self.wait()
        self.assertEqual((self.notice(), self.sheet(), len(self.data()["lancamentos"])), (DONE, None, 2))
        self.assertEqual(self._raw("T.CH.msgs[0].estado"), {"lancamentos": "feito"})

    def test_o_plano_anual_confirmado_nos_dois(self):
        recurring = {"id": "r-str", "tipo": "despesa", "descricao": "Streaming", "valor": 40, "categoria": "", "conta": "k-ana", "cartao": False, "obs": "", "dia": 22, "inicio": "2026-01", "fim": None}
        hint = {"id": "d1", "rid": "r-str", "origem": "fixo", "nome": "Streaming", "descricao": "Streaming", "valor": 40, "conta": "k-ana", "cartao": False, "categoria": "", "dia": 22,
                "fonte": "https://site.exemplo/", "dominio": "site.exemplo", "moeda": "BRL", "anual": 400, "preco_anual": 400, "estimado": False}
        yearly = """d.recorrencias[0].fim = '2026-10'; d.recorrencias.push({ id: 'x-anual', tipo: 'despesa', descricao: 'Streaming', valor: 400, categoria: '', conta: 'k-ana', cartao: false,
            obs: '', dia: 22, inicio: '2026-11', fim: null, freq: 'anual' });"""
        for other, notice, they_stay in ((yearly, "Essa assinatura já mudou para anual em outro aparelho.", ["r-str", "x-anual"]),
                                    ("d.recorrencias = [];", "Essa dica não está mais disponível.", [])):
            with self.subTest(notice):
                self.open_(recorrencias=[recurring])
                self._raw("(T.S.dicas = { dicas: [a], assinaturas: [] }, T.openYearlyTip('d1'), true)", hint)
                self.other(other)
                self.click('.dialog-footer [data-a="da-ok"]')
                self.assertEqual((self.notice(), self.sheet(), [r["id"] for r in self.data()["recorrencias"]]), (notice, None, they_stay))
        # um anual do mesmo nome que já havia antes não impede
        self.open_(recorrencias=[recurring, dict(recurring, id="r-velho", freq="anual", inicio="2024-03", fim="2025-02")])
        self._raw("(T.S.dicas = { dicas: [a], assinaturas: [] }, T.openYearlyTip('d1'), true)", hint)
        self.click('.dialog-footer [data-a="da-ok"]')
        self.assertEqual((self.notice(), len(self.data()["recorrencias"])), ("Pronto: agora é anual", 3))

    def test_o_que_o_outro_tirou_de_dentro_nao_volta(self):
        """A janela grava o cadastro inteiro: a conta e o uso que o outro tirou voltavam com ela."""
        self.open_()
        self._raw("(T.openBank('b-azul'), true)")
        self.wait()
        self.other("d.bancos[0].contas = d.bancos[0].contas.filter(c => c.id !== 'k-beto');")
        self.fill_in("#b-name", "Banco Azul Claro")
        self.click('[data-a="b-salvar"]:not([data-mais])')
        b = self.data()["bancos"][0]
        self.assertEqual((b["nome"], [k["id"] for k in b["contas"]]), ("Banco Azul Claro", ["k-ana"]))
        ben = {"id": "bf", "nome": "Sala VIP", "qtd": 6, "usos": [{"id": "u1", "data": "2026-10-01", "qtd": 1}, {"id": "u2", "data": "2026-10-05", "qtd": 2}]}
        self.open_(beneficios=[ben])
        self.other("d.beneficios[0].usos = d.beneficios[0].usos.filter(u => u.id !== 'u1');")
        self.save("d.beneficios[0] = Object.assign(JSON.parse('%s'), { nome: 'Sala VIP do aeroporto' });" % json.dumps(ben))
        b = self.data()["beneficios"][0]
        self.assertEqual((b["nome"], [u["id"] for u in b["usos"]]), ("Sala VIP do aeroporto", ["u2"]))
        # quem mudou a conta que o outro tirou fica com ela
        self.open_()
        self._raw("(T.openBank('b-azul'), T.FB.contas[1].pessoa = 'Beto e Ana', T.renderSheet(), true)")
        self.other("d.bancos[0].contas = d.bancos[0].contas.filter(c => c.id !== 'k-beto');")
        self.click('[data-a="b-salvar"]:not([data-mais])')
        self.assertEqual([k["pessoa"] for k in self.data()["bancos"][0]["contas"]], ["Ana", "Beto e Ana"])

    def test_comecar_do_zero_apaga_tudo_mesmo(self):
        self.open_(lancamentos=[wake_alarm("l1", "Dentista", 300)])
        self.other("d.lancamentos.push({ id: 'x-beto', tipo: 'despesa', descricao: 'Mercado', valor: 80, categoria: '', conta: '', cartao: false, data: '2026-11-02', pago: false, obs: '' });")
        self.save("d.bancos = []; d.lancamentos = []; d._hist = []; d._zerar = true;", "Tudo apagado")
        self.assertEqual((self.data()["lancamentos"], self.data()["bancos"]), ([], []))


if __name__ == "__main__":
    unittest.main()
