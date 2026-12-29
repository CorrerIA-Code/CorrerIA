"""À vista ou parcelado: a conta com o rendimento da casa, o aperto do mês e a ferramenta do CorrerIA. Valores inventados."""
import json
import unittest
from datetime import date

from tests.base import importar_servidor
S = importar_servidor()
from services import cash_or_installments as A  # noqa: E402
from ai import tools_gerencia as F  # noqa: E402
from assistant import definitions_gerencia as definitions  # noqa: E402

HOJE = date(2026, 11, 2)
CDI = {"cdi": 13.65, "selic": 13.75, "ipca": 4.5, "tr": 0.1}


def casa(entra=0, sai=0, invs=()):
    lancs = [{"id": "s", "tipo": "receita", "descricao": "Salário", "valor": entra, "data": "2026-11-05", "pago": False}] if entra else []
    lancs += [{"id": "c", "tipo": "despesa", "descricao": "Aluguel", "valor": sai, "data": "2026-11-10", "pago": False}] if sai else []
    d = S.normalizar({"lancamentos": lancs, "investimentos": list(invs)})
    d["indices"].update(CDI)
    return d


class AVista(unittest.TestCase):
    def test_o_exemplo_da_ideia(self):
        r = A.comparar(casa(), 1850, 10, 200, HOJE)
        self.assertEqual((r["melhor"], round(r["dif"], -1), r["total"], r["falta"]), ("avista", 60, 2000, 0))

    def test_sem_desconto_parcelar_rende(self):
        r = A.comparar(casa(), 2000, 10, 200, HOJE)
        self.assertEqual(r["melhor"], "parcelado")
        self.assertTrue(70 < r["dif"] < 110, r)
        self.assertEqual(A.comparar(casa(), 1911, 10, 200, HOJE)["melhor"], "tanto_faz")

    def test_o_investimento_da_casa_muda_a_conta(self):
        parado = {"id": "i1", "nome": "Poupança", "tipo": "poupanca", "valor": 9000, "data_valor": "2026-11-02", "indexador": "pre", "taxa": 1, "liquidez": "diaria", "titular": "meu", "banco": ""}
        self.assertGreater(A.comparar(casa(invs=[parado]), 1850, 10, 200, HOJE)["dif"], 130, "rendendo pouco, parcelar custa mais")

    def test_o_aperto_do_mes(self):
        r = A.comparar(casa(5000, 3500), 1850, 10, 200, HOJE)
        self.assertEqual((r["falta"], r["mes"]), (350, "2026-11"))
        self.assertEqual(A.comparar(casa(9000, 3500), 1850, 10, 200, HOJE)["falta"], 0)
        self.assertEqual(A.comparar(casa(3000, 3500), 1850, 10, 200, HOJE)["falta"], 0, "já ia faltar: a culpa não é da compra")

    def test_pelo_correria(self):
        t, mudou = F.chamar("avista_ou_parcelado", {"preco_a_vista": 1850, "parcelas": 10, "valor_da_parcela": 200}, casa(5000, 3500), HOJE)
        r = json.loads(t)
        self.assertEqual((r["melhor"], r["total_parcelado"], r["a_vista_falta_no_mes"], mudou), ("à vista", 2000, 350, False))
        self.assertEqual(json.loads(F.chamar("avista_ou_parcelado", {"preco_a_vista": 1850, "parcelas": 10, "total_parcelado": 2000}, casa(), HOJE)[0])["valor_da_parcela"], 200)
        for a in ({"preco_a_vista": 0, "parcelas": 10, "valor_da_parcela": 200}, {"preco_a_vista": 10, "parcelas": 1, "valor_da_parcela": 200},
                  {"preco_a_vista": 10, "parcelas": 3}, {"preco_a_vista": 10, "parcelas": True, "valor_da_parcela": 200}):
            with self.assertRaises(definitions.ErroFerramenta):
                F.chamar("avista_ou_parcelado", a, casa(), HOJE)


if __name__ == "__main__":
    unittest.main()
