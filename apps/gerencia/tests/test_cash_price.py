"""À vista ou parcelado: a conta com o rendimento da casa, o aperto do mês e a ferramenta do CorrerIA. Valores inventados."""
import json
import unittest
from datetime import date

from tests.base import import_server
S = import_server()
from services import cash_or_installments as A  # noqa: E402
from ai import tools_gerencia as F  # noqa: E402
from assistant import definitions_gerencia as definitions  # noqa: E402

TODAY = date(2026, 11, 2)
CDI = {"cdi": 13.65, "selic": 13.75, "ipca": 4.5, "tr": 0.1}


def home(enters=0, leaves=0, invs=()):
    entry_list = [{"id": "s", "tipo": "receita", "descricao": "Salário", "valor": enters, "data": "2026-11-05", "pago": False}] if enters else []
    entry_list += [{"id": "c", "tipo": "despesa", "descricao": "Aluguel", "valor": leaves, "data": "2026-11-10", "pago": False}] if leaves else []
    d = S.normalize({"lancamentos": entry_list, "investimentos": list(invs)})
    d["indices"].update(CDI)
    return d


class CashPayment(unittest.TestCase):
    def test_o_exemplo_da_ideia(self):
        r = A.compare(home(), 1850, 10, 200, TODAY)
        self.assertEqual((r["melhor"], round(r["dif"], -1), r["total"], r["falta"]), ("avista", 60, 2000, 0))

    def test_sem_desconto_parcelar_rende(self):
        r = A.compare(home(), 2000, 10, 200, TODAY)
        self.assertEqual(r["melhor"], "parcelado")
        self.assertTrue(70 < r["dif"] < 110, r)
        self.assertEqual(A.compare(home(), 1911, 10, 200, TODAY)["melhor"], "tanto_faz")

    def test_o_investimento_da_casa_muda_a_conta(self):
        stopped = {"id": "i1", "nome": "Poupança", "tipo": "poupanca", "valor": 9000, "data_valor": "2026-11-02", "indexador": "pre", "taxa": 1, "liquidez": "diaria", "titular": "meu", "banco": ""}
        self.assertGreater(A.compare(home(invs=[stopped]), 1850, 10, 200, TODAY)["dif"], 130, "rendendo pouco, parcelar custa mais")

    def test_o_aperto_do_mes(self):
        r = A.compare(home(5000, 3500), 1850, 10, 200, TODAY)
        self.assertEqual((r["falta"], r["mes"]), (350, "2026-11"))
        self.assertEqual(A.compare(home(9000, 3500), 1850, 10, 200, TODAY)["falta"], 0)
        self.assertEqual(A.compare(home(3000, 3500), 1850, 10, 200, TODAY)["falta"], 0, "já ia faltar: a culpa não é da compra")

    def test_pelo_correria(self):
        t, changed = F.call_fn("avista_ou_parcelado", {"preco_a_vista": 1850, "parcelas": 10, "valor_da_parcela": 200}, home(5000, 3500), TODAY)
        r = json.loads(t)
        self.assertEqual((r["melhor"], r["total_parcelado"], r["a_vista_falta_no_mes"], changed), ("à vista", 2000, 350, False))
        self.assertEqual(json.loads(F.call_fn("avista_ou_parcelado", {"preco_a_vista": 1850, "parcelas": 10, "total_parcelado": 2000}, home(), TODAY)[0])["valor_da_parcela"], 200)
        for a in ({"preco_a_vista": 0, "parcelas": 10, "valor_da_parcela": 200}, {"preco_a_vista": 10, "parcelas": 1, "valor_da_parcela": 200},
                  {"preco_a_vista": 10, "parcelas": 3}, {"preco_a_vista": 10, "parcelas": True, "valor_da_parcela": 200}):
            with self.assertRaises(definitions.ToolError):
                F.call_fn("avista_ou_parcelado", a, home(), TODAY)


if __name__ == "__main__":
    unittest.main()
