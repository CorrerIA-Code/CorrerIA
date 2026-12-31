"""O extrato de um banco pelas ferramentas do CorrerIA: o que a conferência da tela separa (o pagamento da fatura, a conta já paga com outro nome) não
entra de novo no caixa. Casa inventada."""
import unittest
from datetime import date

from tests.test_tools import calc, dados_base, email_bills

TODAY = date(2026, 11, 20)


def row(name, value, day, bank_id="", **more):
    return dict({"descricao": name, "valor": value, "tipo": "despesa", "data": day, "situacao": "feito", "id_banco": bank_id}, **more)


def entry(eid, name, value, day, **more):
    return dict({"id": eid, "tipo": "despesa", "descricao": name, "valor": value, "data": day, "conta": "cc", "cartao": False, "pago": True}, **more)


class StatementRows(unittest.TestCase):
    def setUp(self):
        self.d = dict(dados_base(), recorrencias=[], lancamentos=[])

    def of_the_bank(self, *rows, origin="banco"):
        return {"id": "e1", "estado": "conferir", "origem": origin, "de": "Banco Azul", "resultado": {"lancamentos": list(rows), "investimentos": []}}

    def rows(self, *rows):
        """{o nome: o que foi feito da linha}: fatura, já lançado, a conta que ela paga, ou novo."""
        out = email_bills.email_rows(self.d, {"lancamentos": list(rows)}, "", TODAY, True)
        return {i["descricao"]: "fatura" if i["desconsiderado"] else "já lançado" if i["dup"] else i["baixa"] or "novo" for i in out}

    def test_a_fatura_paga_e_a_conta_com_outro_nome_nao_entram_de_novo(self):
        self.d["lancamentos"] = [entry("c1", "Loja", 1500, "2026-10-28", cartao=True, fatura="2026-11-10"), entry("n1", "Internet", 99.9, "2026-11-10")]
        it = self.of_the_bank(row("PAGAMENTO DE FATURA", 1500, "2026-11-10", "a1"), row("PAG BOLETO NET", 99.9, "2026-11-10", "a2"), row("Padaria", 18.5, "2026-11-19", "a3"))
        before = calc.box(self.d, TODAY)["saldo"]
        text = email_bills.email_statements_text(self.d, [it], {}, TODAY)
        self.assertIn("é o pagamento da fatura do cartão, e as compras já contam (não se lança)", text)
        email_bills.post_email(self.d, it, {}, "", TODAY)
        self.assertEqual([l["descricao"] for l in self.d["lancamentos"]], ["Loja", "Internet", "Padaria"])
        self.assertAlmostEqual(calc.box(self.d, TODAY)["saldo"], before - 18.5)

    def test_o_pagamento_da_fatura_pelo_total(self):
        self.d["lancamentos"] = [entry("c1", "Loja", 300, "2026-10-28", cartao=True, pago=False), entry("c2", "Cinema", 50, "2026-11-02", cartao=True, pago=False),
                                 entry("c3", "Loja devolveu", 20, "2026-11-03", cartao=True, pago=False, tipo="receita")]
        self.assertEqual(self.rows(row("DEB BANCO AZUL", 330, "2026-11-11"), row("FATURA CELULAR", 45, "2026-11-11"), row("DEBITO CARTAO DE CREDITO", 12, "2026-11-11")),
                         {"DEB BANCO AZUL": "fatura", "FATURA CELULAR": "novo", "DEBITO CARTAO DE CREDITO": "fatura"})
        self.d["bancos"] = [{"id": "b1", "nome": "Banco Azul", "contas": [{"id": "cc", "pessoa": "Ana"}]}]
        self.assertEqual(self.rows(row("PAGAMENTO DE FATURA", 330, "2026-11-11")), {"PAGAMENTO DE FATURA": "novo"}, "sem cartão no app, é um gasto")

    def test_cada_lancamento_explica_uma_linha_so(self):
        self.d["lancamentos"] = [entry("p1", "Padaria", 20, "2026-11-10")]
        out = email_bills.email_rows(self.d, {"lancamentos": [row("Padaria", 20, "2026-11-10", "a1"), row("Padaria", 20, "2026-11-10", "a2")]}, "", TODAY, True)
        self.assertEqual([i["dup"] for i in out], [True, False], "duas compras iguais no mesmo dia são duas")
        self.assertEqual(self.rows(row("MERCADO SOL", 20, "2026-11-14")), {"MERCADO SOL": "novo"}, "só o valor, a mais de 3 dias: é outra")

    def test_o_que_esta_a_pagar_espera_a_baixa(self):
        self.d["recorrencias"] = [{"id": "r-luz", "tipo": "despesa", "descricao": "Energia do sítio", "valor": 150, "dia": 12, "inicio": "2026-01", "fim": None, "conta": "cc"}]
        self.d["lancamentos"] = [entry("x", "Encanador", 80, "2026-11-08", pago=False)]
        found = self.rows(row("DEB AUT ENERGIA ELETRICA", 171.3, "2026-11-13"), row("PIX JOAO", 80, "2026-11-10"), row("PIX JOAO 2", 80, "2026-11-10", situacao="pendente"))
        self.assertEqual(found, {"DEB AUT ENERGIA ELETRICA": "Energia do sítio", "PIX JOAO": "Encanador", "PIX JOAO 2": "novo"})

    def test_a_compra_parcelada_do_aviso_fecha_o_preco(self):
        it = self.of_the_bank(row("Loja Lume", 33.33, "2026-11-10", cartao=True, banco="Banco Azul", parcela_atual=1, parcelas_total=3, valor_total=100), origin="celular")
        email_bills.post_email(self.d, it, {}, "", TODAY)
        self.assertEqual([(l["parcela"], l["valor"]) for l in self.d["lancamentos"]], [("1/3", 33.33), ("2/3", 33.33), ("3/3", 33.34)])

    def test_a_fatura_do_email_continua_como_era(self):
        self.d["lancamentos"] = [entry("n1", "Internet", 99.9, "2026-11-10")]
        it = self.of_the_bank(row("PAG BOLETO NET", 99.9, "2026-11-10"), origin="email")
        email_bills.post_email(self.d, it, {}, "", TODAY)
        self.assertEqual(len(self.d["lancamentos"]), 2)


if __name__ == "__main__":
    unittest.main()
