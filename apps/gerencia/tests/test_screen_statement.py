"""O Trazer o extrato: o arquivo OFX ou CSV do banco, sem IA, do botão ao lançamento. O arquivo é lido pelo leitor de verdade (bank_statement.py), no lugar
do servidor; a página é a dos outros testes de tela (relógio em 02/11/2026, 390 px). Tudo inventado."""
import base64
import os
import sys
import unittest
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app"))
from services import bank_statement  # noqa: E402
from tests.screen_base import BANKS, WIDTH, Screen, base  # noqa: E402

AI_DISABLED = {"corrigir": True, "ia": False}
RECURRING = {"id": "r-net", "tipo": "despesa", "descricao": "Internet", "valor": 120, "dia": 10, "inicio": "2026-11", "fim": None, "categoria": "c-moradia", "conta": "k-ana"}
SALARY = {"id": "r-sal", "tipo": "receita", "descricao": "Salário", "valor": 4200, "dia": 5, "inicio": "2026-11", "fim": None, "categoria": "c-salario", "conta": "k-ana"}
GROCERY = {"id": "m", "tipo": "despesa", "descricao": "Mercado", "valor": 187.4, "data": "2026-10-27", "categoria": "c-mercado", "conta": "k-ana", "pago": True}
WATER = {"id": "agua", "tipo": "despesa", "descricao": "Conta de água", "valor": 88.15, "data": "2026-11-05", "categoria": "c-moradia", "conta": "", "pago": False}


def ofx(*rows, card=False, bank="BANCO AZUL"):
    """O OFX antigo: (dia, valor, o que o banco escreveu[, o id])."""
    a, b = ("CREDITCARDMSGSRSV1", "CCSTMTRS") if card else ("BANKMSGSRSV1", "STMTRS")
    body = "".join(f"<STMTTRN>\n<TRNTYPE>{'CREDIT' if x[1] > 0 else 'DEBIT'}\n<DTPOSTED>{x[0].replace('-', '')}\n<TRNAMT>{x[1]:.2f}\n"
                    f"<FITID>{x[3] if len(x) > 3 else f'N{n:04d}'}\n<MEMO>{x[2]}\n</STMTTRN>\n" for n, x in enumerate(rows, 1))
    return (f"OFXHEADER:100\nDATA:OFXSGML\nCHARSET:1252\n\n<OFX>\n<SIGNONMSGSRSV1><SONRS><FI><ORG>{bank}\n</FI></SONRS></SIGNONMSGSRSV1>\n"
            f"<{a}><{b}>\n<BANKTRANLIST>\n{body}</BANKTRANLIST>\n</{b}></{a}>\n</OFX>").encode("cp1252")


ACCOUNT = ofx(("2026-10-27", -187.4, "COMPRA CARTAO DEBITO SUPERMERCADO BOM PRECO"), ("2026-10-30", -50, "PIX ENVIADO BETO"),
            ("2026-10-30", 4200, "CREDITO DE SALARIO"), ("2026-11-01", -120, "PAG BOLETO NET SERVICOS"), ("2026-11-02", -88.15, "PGTO TITULO AGUAS DO VALE"))


class BankStatementScreen(Screen):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.pg.emulate_media(reduced_motion="reduce")
        cls.pg.expose_function("__lerExtrato", cls.read)
        cls.pg.evaluate("() => { window.__extratoDemo = window.GERENCIA_TESTE.api.extrato; }")

    @staticmethod
    def read(c):
        try:
            read_data = bank_statement.read(base64.b64decode(c["b64"].split(",", 1)[-1]))
            return {"lancamentos": [dict(x, banco=read_data["banco"]) for x in bank_statement.to_check(read_data, date(2026, 11, 2))], "investimentos": []}
        except ValueError as e:
            return {"erro": str(e)}

    def setUp(self):
        self.js("(T.api.extrato = async c => { const r = await window.__lerExtrato(c); if (r.erro) throw new Error(r.erro); return r; }, true)")

    def choose(self, content, name="extrato.ofx"):
        with self.pg.expect_file_chooser() as fc:
            self.pg.click('#sheets [data-a="ext-arq"]')
        fc.value.set_files({"name": name, "mimeType": "application/octet-stream", "buffer": content})
        self.pg.wait_for_function("() => { const s = window.GERENCIA_TESTE.AIS; return s && s.etapa !== 'lendo' && (s.etapa === 'revisao' || s.erro); }")
        self.wait()

    def bring(self, content, name="extrato.ofx"):
        """Início › Adicionar › Trazer o extrato › o arquivo."""
        self.go_to("inicio")
        self.click('#nav [data-a="novo"]')
        self.click('#sheets .op[data-a="extrato"]')
        self.choose(content, name)

    def post_entry(self):
        self.click('#sheets [data-a="ia-salvar"]')
        self.pg.wait_for_function("() => !window.GERENCIA_TESTE.AIS")
        self.wait()

    def rows(self):
        """O nome, a linha de baixo e o botão da baixa de cada linha à vista."""
        return self.js("""[...document.querySelectorAll('#sheets .ai-item')].map(e => [e.querySelector('.ai-item-t b').textContent, e.querySelector('.ai-item-t > span').innerText.trim(),
            (e.querySelector('[data-a="ia-estava"]') || {}).innerText || '', !e.classList.contains('off')])""")

    def found(self):
        return self.text("#sheets .dialog-body > p")

    def entry(self, **which_ones):
        return [l for l in self.data()["lancamentos"] if all(l.get(k) == v for k, v in which_ones.items())]


class TestTheButton(BankStatementScreen):
    def visible(self, sel):
        return self.account(sel) > 0 and self.pg.locator(sel).first.is_visible()

    def test_no_adicionar_e_na_nova_despesa_tambem_com_a_ia_desligada(self):
        for ia, aj in (("ligada", {"corrigir": True}), ("desligada", AI_DISABLED)):
            with self.subTest(ia=ia):
                self.open_(base(bancos=BANKS, ajustes=aj))
                self.click('#nav [data-a="novo"]')
                self.assertTrue(self.visible('#sheets .op[data-a="extrato"]'))
                self.assertEqual(self.visible('#sheets .op[data-a="ia"]'), ia == "ligada")
                self.js("(T.closeSheet(true), true)")
                self.go_to("caixa")
                self.click('#nav [data-a="novo"]')
                self.assertTrue(self.visible('#sheets .imp-balances[data-a="extrato"]'))
                self.js("(T.closeSheet(true), true)")
                self.go_to("investimentos")
                self.click('#nav [data-a="novo"]')
                self.assertEqual(self.account('#sheets [data-a="extrato"]'), 0, "o extrato é do caixa")
                self.js("(T.closeSheet(true), true)")

    def test_na_nova_despesa_o_voltar_volta_para_ela(self):
        self.open_(base(bancos=BANKS))
        self.go_to("caixa")
        self.click('#nav [data-a="novo"]')
        self.click('#sheets .imp-balances[data-a="extrato"]')
        self.assertEqual((self.sheet(), self.levels_list()), ("Trazer o extrato", 2))
        self.go_back()
        self.assertEqual((self.sheet(), self.levels_list()), ("Nova despesa", 1))

    def test_o_que_nao_da_para_ler_diz_por_que_e_deixa_escolher_outro(self):
        self.open_(base(bancos=BANKS))
        self.bring(b"%PDF-1.4 nada")
        self.assertEqual(self.sheet(), "Trazer o extrato")
        self.assertEqual(self.text("#sheets .msg-error"), "Não consegui ler o arquivo. Esse arquivo é um PDF. No site do banco, escolha OFX ou CSV.")
        self.js("(window.__foi = 0, T.api.extrato = async () => { window.__foi++; }, true)")
        self.choose(b"x" * (3 * 1024 * 1024 + 1))
        self.assertEqual((self.text("#sheets .msg-error"), self.js("window.__foi")), ("Não consegui ler o arquivo. O arquivo é grande demais. Baixe um período menor.", 0), "nem chega a ir")
        self.setUp()
        self.choose(ACCOUNT)
        self.assertEqual(self.sheet(), "Conferir lançamentos")

    def test_fechada_durante_a_leitura_nada_volta(self):
        self.open_(base(bancos=BANKS))
        self.js("(T.api.extrato = () => new Promise(r => { window.__solta = () => r({ lancamentos: [], investimentos: [] }); }), true)")
        self.click('#nav [data-a="novo"]')
        self.click('#sheets .op[data-a="extrato"]')
        with self.pg.expect_file_chooser() as fc:
            self.pg.click('#sheets [data-a="ext-arq"]')
        fc.value.set_files({"name": "e.ofx", "mimeType": "text/plain", "buffer": ACCOUNT})
        self.pg.wait_for_function("() => !!window.__solta")
        self.assertIn("Lendo o arquivo…", self.sheet_text())
        self.js("(T.closeSheet(true), window.__solta(), true)")
        self.wait()
        self.assertIsNone(self.sheet())

    def test_a_previa(self):
        """A prévia da página do GitHub tem um extrato de mentira."""
        self.open_(base(bancos=BANKS))
        self.js("(T.api.extrato = window.__extratoDemo, true)")
        self.bring(b"qualquer")
        self.assertEqual(self.found(), "Achei 4 lançamentos. Desmarque o que não quiser.")


class TestCheck(BankStatementScreen):
    def home(self, **more):
        return base(bancos=BANKS, **dict({"lancamentos": [GROCERY, WATER], "recorrencias": [RECURRING, SALARY]}, **more))

    def test_o_novo_entra_o_lancado_fica_de_fora_e_o_que_estava_a_pagar_recebe_a_baixa(self):
        self.open_(self.home())
        self.bring(ACCOUNT)
        self.assertEqual((self.sheet(), self.found()), ("Conferir lançamentos", "Achei 5 lançamentos, 1 já lançado. Desmarque o que não quiser."))
        self.assertEqual(self.rows(), [["PIX ENVIADO BETO", "30/10", "", True], ["CREDITO DE SALARIO", "30/10", "Estava a receber: Salário, 05/11", True],
                                         ["PAG BOLETO NET SERVICOS", "01/11", "Estava a pagar: Internet, 10/11", True],
                                         ["PGTO TITULO AGUAS DO VALE", "02/11", "Estava a pagar: Conta de água, 05/11", True]])
        self.assertNotIn("Situação", self.sheet_text(), "o extrato já diz que foi")
        self.click('#sheets [data-a="recolher"][data-v="ia-rep"]')
        self.assertEqual(self.rows()[-1], ["COMPRA CARTAO DEBITO SUPERMERCADO BOM PRECO", "27/10 · já lançado como Mercado", "", False])
        self.assertEqual(self.text('#sheets [data-a="ia-salvar"]'), "Adicionar 4 · R$ 3.942")
        self.post_entry()
        self.assertEqual(self.notice(), "4 lançamentos do extrato")
        ls = self.data()["lancamentos"]
        self.assertEqual(len(ls), 5, "o Mercado e a água de antes, e mais três")
        fields = ("descricao", "valor", "data", "pago", "competencia", "id_banco")
        view = {l["descricao"]: tuple(l.get(k) for k in fields[1:]) for l in ls}
        self.assertEqual(view, {"Mercado": (187.4, "2026-10-27", True, None, None), "Conta de água": (88.15, "2026-11-02", True, None, "N0005"),
                               "Internet": (120, "2026-11-01", True, "2026-11", "N0004"), "Salário": (4200, "2026-10-30", True, "2026-11", "N0003"),
                               "PIX ENVIADO BETO": (50, "2026-10-30", True, None, "N0002")})
        self.assertEqual(self.entry(id="agua")[0]["conta"], "k-ana", "a conta de água estava sem conta: fica com a do extrato")
        # o mesmo arquivo de novo: nada para lançar
        self.bring(ACCOUNT)
        self.assertEqual(self.found(), "Achei 5 lançamentos, todos já lançados.")
        self.assertEqual(self.rows(), [], "todos no grupo fechado")
        self.assertTrue(self.pg.locator('#sheets [data-a="ia-salvar"]').is_disabled())

    def test_lancar_separado(self):
        self.open_(self.home(lancamentos=[], recorrencias=[RECURRING]))
        self.bring(ofx(("2026-11-01", -120, "PAG BOLETO NET SERVICOS")))
        self.assertEqual(self.found(), "Achei 1 lançamento. Desmarque o que não quiser.")
        self.click('#sheets [data-a="ia-estava"]')
        self.assertEqual((self.sheet(), self.texts("#sheets .page-sheet:last-child .op-t b")), ("Estava a pagar", ["É Internet, de 10/11", "Lançar separado"]))
        self.click('#sheets [data-a="ia-estava-usar"][data-v=""]')
        self.assertEqual(self.rows()[0][2], "Separado de Internet, 10/11")
        self.post_entry()
        self.assertEqual([(l["descricao"], l.get("recorrencia")) for l in self.data()["lancamentos"]], [("PAG BOLETO NET SERVICOS", None)], "a Internet continua a pagar")

    def test_a_volta_atras_do_separado(self):
        self.open_(self.home(lancamentos=[], recorrencias=[RECURRING]))
        self.bring(ofx(("2026-11-01", -120, "PAG BOLETO NET SERVICOS")))
        for v in ("", "1"):
            self.click('#sheets [data-a="ia-estava"]')
            self.click(f'#sheets [data-a="ia-estava-usar"][data-v="{v}"]')
        self.post_entry()
        self.assertEqual([(l["descricao"], l["pago"]) for l in self.data()["lancamentos"]], [("Internet", True)])

    def test_o_fixo_que_muda_de_valor_pelo_nome(self):
        light_power = dict(RECURRING, id="r-luz", descricao="Conta de energia", valor=200, dia=3)
        purchases = dict(RECURRING, id="r-mer", descricao="Mercado do mês", valor=900, dia=2)
        self.open_(self.home(lancamentos=[], recorrencias=[light_power, purchases]))
        self.bring(ofx(("2026-11-02", -231.77, "DEB AUTOM ENERGIA DO SUL"), ("2026-11-01", -45, "COMPRA MERCADO DA PRACA")))
        self.assertEqual([x[2] for x in self.rows()], ["Estava a pagar: Conta de energia, 03/11", ""], "45 não é o mercado de 900")
        self.post_entry()
        l = self.entry(recorrencia="r-luz")[0]
        self.assertEqual((l["valor"], l["data"], l["pago"]), (231.77, "2026-11-02", True))
        self.assertEqual(self.data()["recorrencias"][0]["valor"], 200, "o valor dos outros meses não muda")

    def test_o_salario_com_descontos_recebe_a_baixa_sem_mudar_os_valores(self):
        salt = dict(SALARY, valor=5000, descontos=[{"id": "d1", "descricao": "INSS", "modo": "valor", "valor": 800}])
        self.open_(self.home(lancamentos=[], recorrencias=[salt]))
        self.bring(ofx(("2026-10-30", 4200, "CREDITO DE SALARIO")))
        self.assertEqual(self.rows()[0][2], "Estava a receber: Salário, 05/11", "4.200 é o que cai, sem os 800")
        self.post_entry()
        l = self.data()["lancamentos"][0]
        self.assertEqual((l["valor"], l["pago"], l["descontos"][0]["valor"]), (5000, True, 800))

    def test_o_aporte_a_confirmar_continua_com_a_janela_dele(self):
        apo = {"id": "ap", "tipo": "despesa", "descricao": "Aporte do CDB", "valor": 500, "data": "2026-11-03", "categoria": "c-investimentos", "conta": "k-ana", "pago": False, "aporte": True}
        self.open_(self.home(lancamentos=[apo], recorrencias=[]))
        self.bring(ofx(("2026-11-02", -500, "APLICACAO CDB")))
        self.assertEqual(self.found(), "Achei 1 lançamento, já lançado.")

    def test_duas_compras_iguais_no_mesmo_dia_sao_duas(self):
        coffee = {"id": "c1", "tipo": "despesa", "descricao": "Cafeteria", "valor": 9.5, "data": "2026-10-30", "categoria": "c-mercado", "conta": "k-ana", "pago": True}
        self.open_(self.home(lancamentos=[coffee], recorrencias=[]))
        self.bring(ofx(("2026-10-30", -9.5, "CAFETERIA DA PRACA"), ("2026-10-30", -9.5, "CAFETERIA DA PRACA")))
        self.assertEqual(self.found(), "Achei 2 lançamentos, 1 já lançado. Desmarque o que não quiser.")
        self.post_entry()
        self.assertEqual(len(self.data()["lancamentos"]), 2)
        self.bring(ofx(("2026-10-30", -9.5, "CAFETERIA DA PRACA"), ("2026-10-30", -9.5, "CAFETERIA DA PRACA")))
        self.assertEqual(self.found(), "Achei 2 lançamentos, todos já lançados.")

    def test_o_id_do_banco_reconhece_com_o_nome_e_o_dia_mudados(self):
        """A pessoa troca o nome depois, e o banco às vezes muda o dia ao efetivar."""
        self.open_(self.home(lancamentos=[dict(GROCERY, id="p", descricao="Presente do Davi", valor=80, data="2026-10-20", id_banco="ABC-1")], recorrencias=[]))
        self.bring(ofx(("2026-10-24", -80, "PIX ENVIADO LOJA", "ABC-1"), ("2026-10-20", -80, "PRESENTES DO CENTRO", "ABC-2")))
        self.click('#sheets [data-a="recolher"][data-v="ia-rep"]')
        self.assertEqual([(x[0], x[3]) for x in self.rows()], [("PRESENTES DO CENTRO", True), ("PIX ENVIADO LOJA", False)], "o outro id, do mesmo desenho, é outra compra")

    def test_a_conta_de_outro_banco_nao_explica(self):
        self.open_(self.home(lancamentos=[dict(GROCERY, conta="k-verde", descricao="Farmácia")], recorrencias=[]))
        self.bring(ofx(("2026-10-27", -187.4, "COMPRA LOJA")))
        self.assertEqual(self.found(), "Achei 1 lançamento. Desmarque o que não quiser.", "o mesmo valor, noutro banco")

    def test_o_que_ainda_vai_cair_fica_pendente(self):
        self.open_(self.home(lancamentos=[], recorrencias=[]))
        self.bring(ofx(("2026-11-02", -30, "PADARIA"), ("2026-11-06", -60, "BOLETO AGENDADO")))
        self.assertEqual([x[1] for x in self.rows()], ["02/11", "06/11 · a pagar"])
        self.post_entry()
        self.assertEqual([(l["valor"], l["pago"]) for l in self.data()["lancamentos"]], [(30, True), (60, False)])

    def test_o_pagamento_da_fatura_vem_desmarcado(self):
        purchase = {"id": "k", "tipo": "despesa", "descricao": "Loja", "valor": 333.3, "data": "2026-10-01", "categoria": "c-mercado", "conta": "k-ana", "cartao": True, "pago": False}
        self.open_(self.home(lancamentos=[purchase], recorrencias=[]))
        self.bring(ofx(("2026-10-10", -900, "PAGAMENTO CARTAO DE CREDITO"), ("2026-10-13", -333.3, "DEBITO AUTOMATICO 0098"), ("2026-10-14", -59.9, "PAGTO FATURA CELULAR")))
        self.assertEqual([x[0] for x in self.rows()], ["PAGTO FATURA CELULAR"], "a fatura do celular não é a do cartão")
        self.click('#sheets [data-a="recolher"][data-v="ia-fora"]')
        self.assertIn("A fatura já conta pelas compras dela. Marque se quiser lançar também o pagamento.", self.sheet_text())
        self.assertEqual([x[0] for x in self.rows()][1:], ["PAGAMENTO CARTAO DE CREDITO", "DEBITO AUTOMATICO 0098"], "pelo nome, e pelo total da fatura daqui")

    def test_sem_cartao_no_app_o_pagamento_da_fatura_entra(self):
        self.open_(base(bancos=[BANKS[1]]))
        self.bring(ofx(("2026-10-10", -900, "PAGAMENTO CARTAO DE CREDITO"), bank="BANCO VERDE"))
        self.assertEqual(self.found(), "Achei 1 lançamento. Desmarque o que não quiser.")

    def test_pago_em_outro_aparelho_enquanto_conferia(self):
        self.open_(self.home(lancamentos=[WATER], recorrencias=[]))
        self.bring(ofx(("2026-11-02", -88.15, "PGTO TITULO AGUAS DO VALE"), ("2026-11-01", -10, "PADARIA")))
        self.js("T.api.save(Object.assign(T.clone(T.S.d), { lancamentos: T.S.d.lancamentos.map(l => Object.assign({}, l, { pago: true })) })).then(() => true)")
        self.click('#sheets [data-a="ia-salvar"]')
        self.pg.wait_for_function("() => { const s = window.GERENCIA_TESTE.AIS; return !s || s.itens.some(i => i.dup); }")
        self.wait()
        self.assertTrue(self.js("T.AIS.itens[0].dup"))
        self.assertEqual([l["descricao"] for l in self.data()["lancamentos"]], ["Conta de água"], "a pessoa confere antes")

    def test_adicionar_e_abrir_outro_e_o_voltar(self):
        self.open_(self.home(lancamentos=[], recorrencias=[]))
        self.bring(ofx(("2026-11-01", -10, "PADARIA")))
        self.click('#sheets [data-a="ia-voltar"]')
        self.assertEqual(self.sheet(), "Trazer o extrato", "volta para o arquivo")
        self.choose(ofx(("2026-11-01", -10, "PADARIA")))
        self.click('#sheets [data-a="ia-outro"]')
        self.pg.wait_for_function("() => document.getElementById('toast').textContent.includes('Adicionado')")
        self.assertEqual((self.sheet(), self.js("document.activeElement.dataset.a")), ("Trazer o extrato", "ext-arq"))
        self.choose(ofx(("2026-11-01", -12, "FARMACIA", "Z9")))
        self.post_entry()
        self.assertEqual([l["valor"] for l in self.data()["lancamentos"]], [10, 12])


class TestStatement(BankStatementScreen):
    def csv(self, *rows):
        return ("Data da compra;Estabelecimento;Parcela;Valor (em R$)\n" + "\n".join(rows)).encode("utf-8")

    def test_as_parcelas_caem_na_fatura_certa_e_no_mes_seguinte_ja_estao_la(self):
        self.open_(base(bancos=[BANKS[0]]))
        self.bring(self.csv("15/08/2026;LOJA DA PRACA;Parcela 3 de 5;100,00", "28/10/2026;PADARIA SOL;Única;25,50", "02/11/2026;POSTO LUA;Única;150,00"), "fatura.csv")
        self.assertEqual([x[:2] for x in self.rows()], [["LOJA DA PRACA", "15/10 · parcela 3/5 · na fatura"], ["PADARIA SOL", "28/10 · na fatura"], ["POSTO LUA", "02/11 · na fatura"]])
        self.post_entry()
        ls = self.entry(descricao="LOJA DA PRACA")
        self.assertEqual([(l["parcela"], l["data"]) for l in ls], [("3/5", "2026-10-15"), ("4/5", "2026-11-15"), ("5/5", "2026-12-15")])
        self.bring(self.csv("15/08/2026;LOJA DA PRACA;Parcela 4 de 5;100,00", "29/11/2026;MERCADO LUA;Única;60,00"), "fatura.csv")
        self.assertEqual(self.found(), "Achei 2 lançamentos, 1 já lançado. Desmarque o que não quiser.")
        self.assertEqual([x[0] for x in self.rows()], ["MERCADO LUA"])

    def test_a_compra_do_cartao_nunca_vira_baixa(self):
        purchase = {"id": "k", "tipo": "despesa", "descricao": "Tênis", "valor": 300, "data": "2026-10-28", "categoria": "c-mercado", "conta": "k-ana", "cartao": True, "pago": False}
        self.open_(base(bancos=BANKS, lancamentos=[purchase]))
        self.bring(ofx(("2026-10-28", -300, "LOJA DE CALCADOS"), ("2026-10-29", -20, "PADARIA"), card=True))
        self.click('#sheets [data-a="recolher"][data-v="ia-rep"]')
        self.assertEqual([(x[0], x[1], x[2]) for x in self.rows()], [("PADARIA", "29/10 · na fatura", ""), ("LOJA DE CALCADOS", "28/10 · na fatura · já lançado como Tênis", "")])


class TestVisual(BankStatementScreen):
    def fits(self):
        """Nada passa da tela, e nenhum botão da janela corta o texto (os só de ícone têm a área do toque maior que o desenho)."""
        r = self.pg.evaluate(WIDTH)
        self.assertEqual((r["passa"], r["fora"]), (False, []))
        self.assertEqual(self.js("[...document.querySelectorAll('#sheets button')].filter(b => b.innerText.trim() && b.scrollWidth > b.clientWidth + 1).map(b => b.innerText)"), [])

    def test_cabe_e_segue_as_medidas(self):
        try:
            for wid in (390, 320, 1280):
                with self.subTest(larg=wid):
                    self.pg.set_viewport_size({"width": wid, "height": 844})
                    self.open_(base(bancos=BANKS, lancamentos=[GROCERY, WATER], recorrencias=[RECURRING, SALARY]))
                    self.js("(T.openBankStatement(), true)")
                    self.wait()
                    self.fits()
                    self.assertEqual(round(self.pg.locator('#sheets [data-a="ext-arq"]').bounding_box()["height"]), 50)
                    self.choose(ACCOUNT)
                    self.click('#sheets [data-a="recolher"][data-v="ia-rep"]')
                    self.fits()
                    self.js("(T.closeSheet(true), true)")
                    self.go_to("caixa") if wid < 1000 else self.js("(T.S.ui.tab = 'caixa', T.render(), true)")
                    self.js("(T.openEntry(null, { tipo: 'despesa' }), true)")
                    self.wait()
                    self.fits()
                    self.js("(T.closeSheet(true), true)")
        finally:
            self.pg.set_viewport_size({"width": self.WIDTH, "height": self.HEIGHT})


if __name__ == "__main__":
    unittest.main()
