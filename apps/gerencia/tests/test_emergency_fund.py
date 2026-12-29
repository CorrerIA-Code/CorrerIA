"""Quantos meses a reserva cobre: o que conta, o gasto de um mês comum, a meta e as ferramentas do CorrerIA. Investimentos, gastos e números
inventados."""
import copy
import json
import unittest
from datetime import date

from tests.base import importar_servidor
S = importar_servidor()
from ai import tools_gerencia as F  # noqa: E402
from services import emergency_fund as R  # noqa: E402
from assistant import definitions_gerencia as definitions  # noqa: E402

HOJE = date(2026, 11, 2)


def inv(nome="Caixinha", valor=20000, tipo="caixinha", liquidez="diaria", **k):
    return {"id": "i-" + nome.lower().replace(" ", "-"), "nome": nome, "tipo": tipo, "valor": valor, "data_valor": "2026-11-02", "indexador": "parado", "taxa": 0,
            "liquidez": liquidez, "titular": "meu", "banco": "", **k}


def gasto(mes, valor, nome="Compras", **k):
    return {"id": f"g-{nome}-{mes}", "tipo": "despesa", "descricao": nome, "valor": valor, "data": f"2026-{mes:02d}-10", "pago": True, "categoria": "", **k}


def fixo(id, desc, valor, inicio="2026-01", **k):
    return {"id": id, "tipo": "despesa", "descricao": desc, "valor": valor, "dia": 5, "inicio": inicio, "fim": None, "categoria": "", "conta": "", "cartao": False, **k}


SEIS = [gasto(m, 4000) for m in range(5, 11)]


def casa(lancs=SEIS, invs=(inv(),), fixos=(), **aj):
    d = S.normalizar({"lancamentos": copy.deepcopy(list(lancs)), "investimentos": copy.deepcopy(list(invs)), "recorrencias": copy.deepcopy(list(fixos))})
    d["ajustes"].update(aj)
    return d


class Reserva(unittest.TestCase):
    def test_quantos_meses(self):
        r = R.resumo(casa(), HOJE)
        self.assertEqual((r["tem"], r["gasto"], r["meses"], r["meta"], r["falta"]), (20000, 4000, 5, 6, 4000))
        self.assertEqual((R.resumo(casa(reserva_meta=3), HOJE)["falta"], R.resumo(casa(reserva_meta=12), HOJE)["falta"]), (0, 28000))
        self.assertEqual([R.cobre(n) for n in (0, 1, 5)], ["menos de 1 mês", "1 mês", "5 meses"])
        self.assertIsNone(R.resumo(casa(lancs=[]), HOJE), "sem gasto")
        self.assertIsNone(R.resumo(casa(lancs=[gasto(11, 4000)]), HOJE), "o mês de agora ainda não fechou")
        self.assertIsNone(R.resumo(casa(invs=[inv(titular="terceiros", terceiro="Beto")]), HOJE), "sem investimento seu")

    def test_o_que_conta(self):
        invs = [inv("Caixinha", 1000), inv("Poupança", 3000, "poupanca"), inv("Ações", 9000, "acoes"), inv("Ouro", 9000, "ouro"), inv("Carro", 9000, "bens"),
                inv("CDB", 9000, "cdb", "vencimento"), inv("Do Beto", 9000, titular="terceiros", terceiro="Beto")]
        r = R.resumo(casa(invs=invs), HOJE)
        self.assertEqual((r["itens"], r["tem"], r["meses"]), ([("Poupança", 3000), ("Caixinha", 1000)], 4000, 1))
        r = R.resumo(casa(invs=[inv("CDB", 9000, "cdb", "vencimento")]), HOJE)
        self.assertEqual((r["tem"], r["meses"], r["falta"]), (0, 0, 24000))

    def test_o_mes_comum(self):
        fogao = [gasto(8, 9000, "Fogão")]
        self.assertEqual(R.gasto_do_mes(casa(SEIS + fogao), HOJE), (4000, 6), "a compra grande de um mês não puxa a conta")
        self.assertEqual(R.gasto_do_mes(casa([gasto(9, 3000), gasto(10, 4000)]), HOJE), (3500, 2), "com um número par, entre os dois do meio")
        fora = [gasto(10, 500, "Aporte", aporte=True), gasto(10, 500, "Acerto do saldo", ajuste=True), gasto(10, 9000, "Salário", tipo="receita"), gasto(11, 700, "Hoje")]
        self.assertEqual(R.gasto_do_mes(casa(SEIS + fora), HOJE)[0], 4000)
        fixos = [fixo("r-net", "Internet", 100), fixo("r-ap", "Aporte", 800, aporte=True), fixo("r-ipva", "IPVA", 1200, "2026-08", freq="anual")]
        self.assertEqual(R.gasto_do_mes(casa(fixos=fixos), HOJE)[0], 4200, "a internet de todo mês e um doze avos do IPVA, que não pesa no mês dele")
        self.assertEqual(R.gasto_do_mes(casa([gasto(10, 4000), gasto(10, 1000, "Troca", tipo="receita", cartao=True)]), HOJE)[0], 3000, "a compra devolvida desconta")

    def test_a_meta_guardada(self):
        for v, fica in ((9, 9), (0, 6), (61, 6), ("9", 6), (True, 6), (None, 6), (float("nan"), 6)):
            self.assertEqual(S.normalizar({"ajustes": {"reserva_meta": v}})["ajustes"]["reserva_meta"], fica, v)

    def test_pelo_correria(self):
        d = casa()
        t, mudou = F.chamar("reserva", {}, d, HOJE)
        r = json.loads(t)
        self.assertEqual((r["cobre"], r["da_para_sacar"], r["gasto_por_mes"], r["falta_para_a_meta"], r["investimentos_que_contam"], mudou),
                         ("5 meses", 20000, 4000, 4000, [{"nome": "Caixinha", "valor": 20000}], False))
        self.assertIn("aviso", json.loads(F.chamar("reserva", {}, casa(lancs=[]), HOJE)[0]))
        t, mudou = F.chamar("meta_da_reserva", {"meses": 3}, d, HOJE)
        self.assertEqual((t, mudou, d["ajustes"]["reserva_meta"]), ("Meta da reserva: 3 meses. Hoje ela cobre 5 meses.", True, 3))
        self.assertIn("faltam R$ 28.000,00", F.chamar("meta_da_reserva", {"meses": 12}, d, HOJE)[0].replace("\u00a0", " "))
        self.assertEqual(F.chamar("meta_da_reserva", {"meses": 9}, casa(lancs=[]), HOJE)[0], "Meta da reserva: 9 meses.")
        for v in (0, 61, "6", True):
            with self.assertRaises(definitions.ErroFerramenta):
                F.chamar("meta_da_reserva", {"meses": v}, d, HOJE)


if __name__ == "__main__":
    unittest.main()
