"""O extrato do banco por arquivo (bank_statement.py): o OFX antigo e o novo e o CSV de jeitos diferentes, com os lançamentos inventados."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "app")]
from services import bank_statement  # noqa: E402

OFX_HDR = "OFXHEADER:100\r\nDATA:OFXSGML\r\nVERSION:102\r\nSECURITY:NONE\r\nENCODING:USASCII\r\nCHARSET:1252\r\nCOMPRESSION:NONE\r\n\r\n"


def short(read_data):
    return [(x["data"], x["nome"], x["valor"]) for x in read_data["itens"]]


def le(text, code_id="utf-8"):
    return bank_statement.read(text.encode(code_id))


def sgml(*entries, card=False, org="BANCO EXEMPLO S.A."):
    """O OFX antigo: as marcas dos valores não fecham."""
    body = "".join(f"<STMTTRN>\r\n<TRNTYPE>{t}\r\n<DTPOSTED>{d}\r\n<TRNAMT>{v}\r\n<FITID>{i}\r\n{n}</STMTTRN>\r\n" for t, d, v, i, n in entries)
    a, b = ("CREDITCARDMSGSRSV1", "CCSTMTRS") if card else ("BANKMSGSRSV1", "STMTRS")
    return (OFX_HDR + f"<OFX>\r\n<SIGNONMSGSRSV1><SONRS><FI><ORG>{org}\r\n<FID>999\r\n</FI></SONRS></SIGNONMSGSRSV1>\r\n<{a}><{b}>\r\n<BANKTRANLIST>\r\n"
            f"<DTSTART>20261201\r\n<DTEND>20261224\r\n{body}</BANKTRANLIST>\r\n<LEDGERBAL><BALAMT>1500.00\r\n<DTASOF>20261224\r\n</LEDGERBAL>\r\n</{b}></{a}>\r\n</OFX>")


class Ofx(unittest.TestCase):
    def test_o_antigo_sem_fechar_as_marcas_em_windows_1252(self):
        t = sgml(("DEBIT", "20261203120000[-3:BRT]", "-45.90", "A1", "<MEMO>Compra no débito - Padaria do Zé &amp; Cia\r\n"),
                 ("CREDIT", "20261205", "4200.00", "A2", "<MEMO>Salário\r\n"))
        read_data = le(t, "cp1252")
        self.assertEqual(short(read_data), [("2026-12-03", "Compra no débito - Padaria do Zé & Cia", -45.9), ("2026-12-05", "Salário", 4200.0)])
        self.assertEqual((read_data["formato"], read_data["banco"], read_data["cartao"], [x["id"] for x in read_data["itens"]]), ("ofx", "BANCO EXEMPLO S.A.", False, ["A1", "A2"]))

    def test_o_novo_em_xml_numa_linha_so(self):
        t = ('<?xml version="1.0" encoding="UTF-8"?><?OFX OFXHEADER="200" VERSION="211"?><OFX><BANKMSGSRSV1><STMTTRNRS><STMTRS><BANKTRANLIST>'
             "<STMTTRN><TRNTYPE>DEBIT</TRNTYPE><DTPOSTED>20261210000000[-3:GMT]</DTPOSTED><TRNAMT>-1234.56</TRNAMT><FITID>x-1</FITID><NAME>Pix enviado</NAME>"
             "<MEMO>Oficina Modelo</MEMO></STMTTRN><STMTTRN><TRNTYPE>CREDIT</TRNTYPE><DTPOSTED>20261211</DTPOSTED><TRNAMT>10</TRNAMT><FITID>x-2</FITID>"
             "<NAME>Rendimento</NAME><MEMO>Rendimento da conta</MEMO></STMTTRN></BANKTRANLIST></STMTRS></STMTTRNRS></BANKMSGSRSV1></OFX>")
        self.assertEqual(short(le(t)), [("2026-12-10", "Pix enviado - Oficina Modelo", -1234.56), ("2026-12-11", "Rendimento da conta", 10.0)])

    def test_a_fatura_do_cartao(self):
        read_data = le(sgml(("DEBIT", "20261201", "-120.00", "c1", "<MEMO>Loja Exemplo - Parcela 2/6\r\n"), ("CREDIT", "20261210", "980.00", "c2", "<MEMO>Pagamento recebido\r\n"),
                       ("CREDIT", "20261212", "30.00", "c3", "<MEMO>Estorno Loja Exemplo\r\n"), card=True))
        self.assertTrue(read_data["cartao"])
        x = bank_statement.to_check(read_data)
        self.assertEqual([(i["tipo"], i["descricao"], i["valor"], i["parcela_atual"], i["parcelas_total"], i.get("pagamento_fatura")) for i in x], [
            ("despesa", "Loja Exemplo", 120.0, 2, 6, None), ("receita", "Pagamento recebido", 980.0, 0, 0, True), ("receita", "Estorno Loja Exemplo", 30.0, 0, 0, None)])

    def test_o_banco_que_manda_tudo_sem_o_sinal_e_com_virgula(self):
        read_data = le(sgml(("DEBIT", "20261201", "1.045,90", "1", "<MEMO>Aluguel\r\n"), ("CREDIT", "20261202", "50,00", "2", "<MEMO>Pix de Beto\r\n")))
        self.assertEqual([x["valor"] for x in read_data["itens"]], [-1045.9, 50.0])

    def test_o_mesmo_numero_em_dois_lancamentos_nao_serve_para_reconhecer(self):
        read_data = le(sgml(("DEBIT", "20261201", "-10.00", "0", "<MEMO>Café\r\n"), ("DEBIT", "20261201", "-20.00", "0", "<MEMO>Almoço\r\n"), ("DEBIT", "20261202", "-5.00", "9", "<MEMO>Pão\r\n")))
        self.assertEqual([x["id"] for x in read_data["itens"]], ["", "", "9"])

    def test_o_saldo_e_o_valor_zero_ficam_de_fora(self):
        read_data = le(sgml(("OTHER", "20261201", "1500.00", "s", "<MEMO>SALDO ANTERIOR\r\n"), ("OTHER", "20261201", "0.00", "z", "<MEMO>Aviso\r\n"),
                       ("DEBIT", "20261231", "-9.90", "t", "<MEMO>Tarifa\r\n"), ("DEBIT", "20261399", "-9.90", "u", "<MEMO>Data ruim\r\n")))
        self.assertEqual(short(read_data), [("2026-12-31", "Tarifa", -9.9)])

    def test_o_codigo_do_banco_com_tres_numeros(self):
        one = sgml(("DEBIT", "20261201", "-10.00", "1", "<MEMO>Café\r\n"))
        read_data = {k: le(one.replace("<STMTRS>", f"<STMTRS>\r\n<BANKACCTFROM><BANKID>{k}\r\n"))["banco_codigo"] for k in ("001", "1", "0341", "77", "12345", "1234")}
        self.assertEqual(read_data, {"001": "001", "1": "001", "0341": "341", "77": "077", "12345": "", "1234": ""})

    def test_o_lancamento_sem_nome(self):
        x = bank_statement.to_check(le(sgml(("DEBIT", "20261201", "-10.00", "1", ""), ("CREDIT", "20261202", "30.00", "2", ""))))
        self.assertEqual([i["descricao"] for i in x], ["Gasto", "Recebimento"])


class Csv(unittest.TestCase):
    def test_virgula_ponto_nos_centavos_e_o_id(self):
        t = "Data,Valor,Identificador,Descrição\n01/12/2026,-45.90,6a1b-01,Compra no débito - Padaria Modelo\n02/12/2026,1200.00,6a1b-02,\"Transferência recebida pelo Pix - Beto, da oficina\"\n"
        read_data = le(t)
        self.assertEqual(short(read_data), [("2026-12-01", "Compra no débito - Padaria Modelo", -45.9), ("2026-12-02", "Transferência recebida pelo Pix - Beto, da oficina", 1200.0)])
        self.assertEqual(([x["id"] for x in read_data["itens"]], read_data["cartao"]), (["6a1b-01", "6a1b-02"], False))

    def test_a_fatura_com_a_compra_sem_sinal(self):
        read_data = le("date,title,amount\n2026-12-03,Mercado Exemplo,230.5\n2026-12-04,Loja Modelo - Parcela 1/3,99.9\n2026-12-10,Pagamento recebido,-1500\n")
        self.assertTrue(read_data["cartao"])
        self.assertEqual([(x["nome"], x["valor"], x["parcela_atual"], x["parcelas_total"]) for x in read_data["itens"]],
                         [("Mercado Exemplo", -230.5, 0, 0), ("Loja Modelo", -99.9, 1, 3), ("Pagamento recebido", 1500.0, 0, 0)])
        self.assertTrue(bank_statement.to_check(read_data)[2]["pagamento_fatura"])

    def test_o_alto_com_a_conta_ponto_e_virgula_e_o_saldo_do_lado(self):
        t = (" Extrato Conta Corrente \r\nConta ;0000000\r\nPeríodo ;01/12/2026 a 24/12/2026\r\nSaldo ;1.234,56\r\n\r\n"
             "Data Lançamento;Histórico;Descrição;Valor;Saldo\r\n03/12/2026;Pix enviado;Farmácia Modelo;-1.045,90;1.188,66\r\n04/12/2026;Pix recebido;Ana;\"2.000,00\";3.188,66\r\n")
        read_data = le(t)
        self.assertEqual(short(read_data), [("2026-12-03", "Pix enviado - Farmácia Modelo", -1045.9), ("2026-12-04", "Pix recebido - Ana", 2000.0)])
        self.assertFalse(read_data["cartao"])

    def test_colunas_de_credito_e_debito_com_o_nome_quebrado_em_duas_linhas(self):
        t = ("Extrato de: Ag: 0000 | Conta: 00000-0\r\nData;Histórico;Docto.;Crédito (R$);Débito (R$);Saldo (R$);\r\n01/12/2026;SALDO ANTERIOR;;;;100,00;\r\n"
             "02/12/2026;PIX QR CODE;123;;45,90;54,10;\r\n;PADARIA MODELO;;;;;\r\n05/12/2026;SALARIO;124;4.200,00;;4.254,10;\r\nTotal;;;4.200,00;45,90;4.254,10;\r\n")
        self.assertEqual(short(le(t, "cp1252")), [("2026-12-02", "PIX QR CODE PADARIA MODELO", -45.9), ("2026-12-05", "SALARIO", 4200.0)])

    def test_a_coluna_que_diz_se_entrou_ou_saiu(self):
        t = '"Data","Lançamento","Detalhes","N° documento","Valor","Tipo Lançamento"\n"01/12/2026","Pix - Enviado","Mercado Exemplo","1","45,90","Saída"\n"02/12/2026","Pix - Recebido","Beto","2","50,00","Entrada"\n"00/00/0000","S A L D O","","","1.000,00",""\n'
        self.assertEqual(short(le(t)), [("2026-12-01", "Pix - Enviado - Mercado Exemplo", -45.9), ("2026-12-02", "Pix - Recebido - Beto", 50.0)])

    def test_sem_cabecalho_e_com_tabulacao(self):
        self.assertEqual(short(le("01/12/2026;PIX TRANSF ANA;-45,90\n02/12/2026;SALARIO;4.200,00\n")), [("2026-12-01", "PIX TRANSF ANA", -45.9), ("2026-12-02", "SALARIO", 4200.0)])
        self.assertEqual(short(le("RELEASE_DATE\tTRANSACTION_TYPE\tREFERENCE_ID\tTRANSACTION_NET_AMOUNT\tPARTIAL_BALANCE\n01-12-2026\tPagamento Mercado Exemplo\t77\t-45,90\t10,00\n")),
                         [("2026-12-01", "Pagamento Mercado Exemplo", -45.9)])

    def test_a_coluna_da_parcela_com_o_nome_dentro(self):
        read_data = le("Data;Estabelecimento;Parcela;Valor\n01/12/2026;LOJA MODELO;Parcela 3 de 5;R$ 100,00\n02/12/2026;LOJA CLARA;Parc. 2/4;R$ 50,00\n03/12/2026;PADARIA MODELO;Única;R$ 12,00")
        self.assertEqual([(x["parcela_atual"], x["parcelas_total"]) for x in read_data["itens"]], [(3, 5), (2, 4), (0, 0)])

    def test_a_fatura_com_a_coluna_da_parcela(self):
        t = "Data;Estabelecimento;Portador;Valor;Parcela\n01/12/2026;LOJA MODELO;ANA;R$ 1.099,90;3 de 10\n02/12/2026;PADARIA MODELO;ANA;R$ 12,00;-\n05/12/2026;PAGAMENTO DE FATURA;ANA;-R$ 500,00;-\n"
        read_data = le(t)
        self.assertEqual([(x["nome"], x["valor"], x["parcela_atual"], x["parcelas_total"]) for x in read_data["itens"]],
                         [("LOJA MODELO", -1099.9, 3, 10), ("PADARIA MODELO", -12.0, 0, 0), ("PAGAMENTO DE FATURA", 500.0, 0, 0)])
        self.assertTrue(read_data["cartao"])

    def test_so_gastos_na_conta_continuam_gastos(self):
        read_data = le("Data;Descrição;Valor\n01/12/2026;Mercado Exemplo;-45,90\n02/12/2026;Farmácia Modelo;-10,00\n")
        self.assertEqual(([x["valor"] for x in read_data["itens"]], read_data["cartao"]), ([-45.9, -10.0], False))


    def test_quem_decide_se_a_compra_vem_sem_o_sinal(self):
        def v(*rows, hdr="Data;Descrição;Valor"):
            read_data = le(hdr + "\n" + "".join(f"01/12/2026;{n};{x}\n" for n, x in rows))
            return [x["valor"] for x in read_data["itens"]], read_data["cartao"]
        self.assertEqual(v(("Pagamento de boleto", "-100,00"), ("Pagamento de fatura", "-500,00"), ("Pix recebido", "900,00"), ("Salário", "10,00")), ([-100.0, -500.0, 900.0, 10.0], False), "a conta")
        self.assertEqual(v(("Pix recebido de Ana", "50,00"), ("Rendimento", "1,00")), ([50.0, 1.0], False), "só recebimentos")
        self.assertEqual(v(("Mercado Exemplo", "50,00"), ("Farmácia Modelo", "1,00")), ([-50.0, -1.0], False), "só gastos, sem o sinal")
        self.assertEqual(v(("Mercado Exemplo", "50,00"), ("Pagamento recebido", "-80,00")), ([-50.0, 80.0], True), "a fatura, sem dizer que é")
        self.assertEqual(v(("Mercado Exemplo", "-50,00"), ("Pagamento", "80,00"), hdr="Fatura do cartão\nData;Descrição;Valor"), ([-50.0, 80.0], True), "a fatura com o sinal certo")
        self.assertEqual(v(("Mercado Exemplo", "50,00"), ("Estorno Loja Modelo", "-8,00"), ("Pão", "2,00"), hdr="Fatura do cartão\nData;Descrição;Valor"), ([-50.0, 8.0, -2.0], True))

    def test_os_nomes_das_colunas_de_cada_banco(self):
        for hdr, row in {
            "Data Lançamento,Data Contábil,Título,Descrição,Entrada(R$),Saída(R$),Saldo do Dia(R$)": "01/12/2026,01/12/2026,Compra,Mercado Exemplo,0.00,45.90,10.00",
            "Data de Compra;Nome no Cartão;Final do Cartão;Categoria;Descrição;Parcela;Valor (em US$);Cotação (em R$);Valor (em R$)": "01/12/2026;ANA;0000;Mercado;Mercado Exemplo;Única;0;0;45,90",
            "Conta;Data_Mov;Nr_Doc;Historico;Valor;Deb_Cred": "0;20261201;1;Mercado Exemplo;45.90;D",
            "data;lançamento;ag./origem;valor (R$);saldos (R$)": "01/12/2026;Mercado Exemplo;0000;-45,90;",
            "Data/Hora;Tipo;Origem / Destino;Valor": "01/12/2026 10:20;Pix;Mercado Exemplo;-R$ 45,90",
            "CODIGO DA TRANSACAO|DATA|TIPO|DESCRICAO|VALOR": "77|01/12/2026|Débito|Mercado Exemplo|45,90",
        }.items():
            read_data = le(hdr + "\n" + row + "\n")
            self.assertEqual([(x["data"], x["nome"].split(" - ")[-1], x["valor"]) for x in read_data["itens"]], [("2026-12-01", "Mercado Exemplo", -45.9)], hdr)


class Refusals(unittest.TestCase):
    def refusal(self, data, part):
        with self.assertRaises(ValueError) as e:
            bank_statement.read(data)
        self.assertIn(part, str(e.exception))

    def test_o_que_nao_da_para_ler_diz_o_que_fazer(self):
        self.refusal(b"", "vazio")
        self.refusal(b"\xef\xbb\xbf \r\n", "vazio")
        self.refusal(b"PK\x03\x04resto", "Excel")
        self.refusal(b"\xd0\xcf\x11\xe0resto", "Excel")
        self.refusal(b"%PDF-1.7", "PDF")
        self.refusal(b"<html><table></table></html>", "Não achei a data e o valor")
        self.refusal("Nome;Telefone\nAna;0000\n".encode(), "Não achei a data e o valor")
        self.refusal("só um texto qualquer, sem nada".encode(), "Não achei a data e o valor")
        self.refusal(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR", "Não achei a data e o valor")
        self.refusal(b"Data;Valor\n", "nenhum lançamento")
        self.refusal((OFX_HDR + "<OFX></OFX>").encode(), "nenhum lançamento")
        self.refusal(b"x" * (bank_statement.MAX_BYTES + 1), "grande demais")
        many = "Data;Descrição;Valor\n" + "".join(f"01/12/2026;Item {i};-1,00\n" for i in range(3000))
        self.assertEqual(len(bank_statement.read(many.encode())["itens"]), 3000, "um ano de cartão passa de mil")


class Parts(unittest.TestCase):
    def test_datas(self):
        self.assertEqual([bank_statement._data(t) for t in ("20261215", "2026-12-15", "15/12/2026", "15-12-26", "5.1.2027", "2026-12-15T10:00:00", "15/12/2026 08:30",
                                                     "31/02/2026", "13/13/2026", "", None, "Total", "01/01/1900", "123")],
                         ["2026-12-15", "2026-12-15", "2026-12-15", "2026-12-15", "2027-01-05", "2026-12-15", "2026-12-15"] + [""] * 7)

    def test_valores(self):
        for t, v in {"1.234,56": 1234.56, "-1.234,56": -1234.56, "R$ 45,90": 45.9, "-R$ 45,90": -45.9, "R$ -45,90": -45.9, "45,90-": -45.9, "(45,90)": -45.9, "45,90 D": -45.9,
                     "45,90 C": 45.9, "−45,90": -45.9, "+45,90": 45.9, "1.234": 1234.0, "10": 10.0}.items():
            self.assertEqual(bank_statement._value(t, True), v, t)
        for t, v in {"1,234.56": 1234.56, "-45.9": -45.9, "1.234.567": 1234567.0}.items():
            self.assertEqual(bank_statement._value(t, False), v, t)
        for t in ("", None, "Total", "12/12/2026", "abc 12"):
            self.assertIsNone(bank_statement._value(t, True), t)

    def test_o_saldo_so_quando_e_o_saldo(self):
        for t in ("Saldo", "SALDO DO DIA", "Saldo anterior", "S A L D O", "Saldo em conta corrente", "Saldo em 01/12/2026", "Saldo disponível"):
            self.assertTrue(bank_statement.RE_BALANCE.fullmatch(bank_statement._annoying(t)), t)
        for t in ("Saldão da Loja Modelo", "Rendimento do saldo", "Saldo de férias"):
            self.assertFalse(bank_statement.RE_BALANCE.fullmatch(bank_statement._annoying(t)), t)

    def test_utf16(self):
        self.assertEqual(short(bank_statement.read("Data;Descrição;Valor\n01/12/2026;Café;-5,00\n".encode("utf-16"))), [("2026-12-01", "Café", -5.0)])


class Corners(unittest.TestCase):
    """O CSV que vem pela metade ou com mais coisa do que devia."""

    def test_sem_centavos_o_ponto_e_dos_milhares(self):
        self.assertEqual(short(le("Data;Descrição;Valor\n01/12/2026;Aluguel;-1.500\n02/12/2026;Padaria;-20\n")), [("2026-12-01", "Aluguel", -1500), ("2026-12-02", "Padaria", -20)])

    def test_o_resumo_em_cima_nao_e_o_cabecalho(self):
        t = "Descrição;Valor;\nTotal do mês;-65,90;\n\nData;Descrição;Valor\n01/12/2026;Padaria;-45,90\n02/12/2026;Farmácia;-20,00\n"
        self.assertEqual(short(le(t)), [("2026-12-01", "Padaria", -45.9), ("2026-12-02", "Farmácia", -20)])

    def test_a_linha_mais_curta_nao_derruba_o_arquivo(self):
        t = "Data;Valor;Descrição\n01/12/2026;-45,90;Padaria\n02/12/2026;-20,00\n03/12/2026\n"
        self.assertEqual(short(le(t)), [("2026-12-01", "Padaria", -45.9), ("2026-12-02", "", -20)])

    def test_a_virgula_no_nome_nao_e_coluna(self):
        """Sem cabeçalho: o ponto e vírgula dá 3 colunas em quatro linhas; a vírgula, 6 numa linha só."""
        t = "01/12/2026;Pão, leite, ovos, queijo, café;-45\n02/12/2026;Farmácia Sol;-20\n03/12/2026;Posto Lua;-90\n04/12/2026;Livraria;-30\n"
        self.assertEqual([x[2] for x in short(le(t))], [-45, -20, -90, -30])

    def test_a_parcela_que_existe(self):
        t = "Data;Descrição;Valor\n01/12/2026;Loja Sol Parcela 1/2;-50,00\n02/12/2026;Loja Lua Parcela 5/3;-60,00\n"
        self.assertEqual([(x["nome"], x["parcela_atual"], x["parcelas_total"]) for x in le(t)["itens"]], [("Loja Sol", 1, 2), ("Loja Lua Parcela 5/3", 0, 0)])

    def test_o_saldo_do_meio_nao_muda_o_sinal_das_compras(self):
        """A conta que traz tudo sem sinal, com o saldo negativo no fim: são gastos."""
        t = "Data;Descrição;Valor\n01/12/2026;Padaria;50,00\n02/12/2026;Farmácia;20,00\n02/12/2026;Saldo do dia;-70,00\n"
        self.assertEqual(short(le(t)), [("2026-12-01", "Padaria", -50), ("2026-12-02", "Farmácia", -20)])


if __name__ == "__main__":
    unittest.main()
