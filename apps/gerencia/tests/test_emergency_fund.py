"""Quantos meses a reserva cobre: o que conta, o gasto de um mês comum, a meta e as ferramentas do CorrerIA. Investimentos, gastos e números
inventados."""
import copy
import json
import unittest
from datetime import date

from tests.base import import_server
S = import_server()
from ai import tools_gerencia as F  # noqa: E402
from services import emergency_fund as R  # noqa: E402
from assistant import definitions_gerencia as definitions  # noqa: E402

TODAY = date(2026, 11, 2)


def inv(name="Caixinha", value=20000, kind="caixinha", liquidity="diaria", **k):
    return {"id": "i-" + name.lower().replace(" ", "-"), "nome": name, "tipo": kind, "valor": value, "data_valor": "2026-11-02", "indexador": "parado", "taxa": 0,
            "liquidez": liquidity, "titular": "meu", "banco": "", **k}


def expense(month, value, name="Compras", **k):
    return {"id": f"g-{name}-{month}", "tipo": "despesa", "descricao": name, "valor": value, "data": f"2026-{month:02d}-10", "pago": True, "categoria": "", **k}


def recurring(id, desc, value, start="2026-01", **k):
    return {"id": id, "tipo": "despesa", "descricao": desc, "valor": value, "dia": 5, "inicio": start, "fim": None, "categoria": "", "conta": "", "cartao": False, **k}


SIX = [expense(m, 4000) for m in range(5, 11)]


def home(entry_list=SIX, invs=(inv(),), recurrings=(), **aj):
    d = S.normalize({"lancamentos": copy.deepcopy(list(entry_list)), "investimentos": copy.deepcopy(list(invs)), "recorrencias": copy.deepcopy(list(recurrings))})
    d["ajustes"].update(aj)
    return d


class Reserve(unittest.TestCase):
    def test_quantos_meses(self):
        r = R.summary(home(), TODAY)
        self.assertEqual((r["tem"], r["gasto"], r["meses"], r["meta"], r["falta"]), (20000, 4000, 5, 6, 4000))
        self.assertEqual((R.summary(home(reserva_meta=3), TODAY)["falta"], R.summary(home(reserva_meta=12), TODAY)["falta"]), (0, 28000))
        self.assertEqual([R.covers(n) for n in (0, 1, 5)], ["menos de 1 mês", "1 mês", "5 meses"])
        self.assertIsNone(R.summary(home(entry_list=[]), TODAY), "sem gasto")
        self.assertIsNone(R.summary(home(entry_list=[expense(11, 4000)]), TODAY), "o mês de agora ainda não fechou")
        self.assertIsNone(R.summary(home(invs=[inv(titular="terceiros", terceiro="Beto")]), TODAY), "sem investimento seu")

    def test_o_que_conta(self):
        invs = [inv("Caixinha", 1000), inv("Poupança", 3000, "poupanca"), inv("Ações", 9000, "acoes"), inv("Ouro", 9000, "ouro"), inv("Carro", 9000, "bens"),
                inv("CDB", 9000, "cdb", "vencimento"), inv("Do Beto", 9000, titular="terceiros", terceiro="Beto")]
        r = R.summary(home(invs=invs), TODAY)
        self.assertEqual((r["itens"], r["tem"], r["meses"]), ([("Poupança", 3000), ("Caixinha", 1000)], 4000, 1))
        r = R.summary(home(invs=[inv("CDB", 9000, "cdb", "vencimento")]), TODAY)
        self.assertEqual((r["tem"], r["meses"], r["falta"]), (0, 0, 24000))

    def test_o_mes_comum(self):
        stove = [expense(8, 9000, "Fogão")]
        self.assertEqual(R.month_expense(home(SIX + stove), TODAY), (4000, 6), "a compra grande de um mês não puxa a conta")
        self.assertEqual(R.month_expense(home([expense(9, 3000), expense(10, 4000)]), TODAY), (3500, 2), "com um número par, entre os dois do meio")
        outside = [expense(10, 500, "Aporte", aporte=True), expense(10, 500, "Acerto do saldo", ajuste=True), expense(10, 9000, "Salário", tipo="receita"), expense(11, 700, "Hoje")]
        self.assertEqual(R.month_expense(home(SIX + outside), TODAY)[0], 4000)
        recurrings = [recurring("r-net", "Internet", 100), recurring("r-ap", "Aporte", 800, aporte=True), recurring("r-ipva", "IPVA", 1200, "2026-08", freq="anual")]
        self.assertEqual(R.month_expense(home(recurrings=recurrings), TODAY)[0], 4200, "a internet de todo mês e um doze avos do IPVA, que não pesa no mês dele")
        self.assertEqual(R.month_expense(home([expense(10, 4000), expense(10, 1000, "Troca", tipo="receita", cartao=True)]), TODAY)[0], 3000, "a compra devolvida desconta")

    def test_a_meta_guardada(self):
        for v, stays in ((9, 9), (0, 6), (61, 6), ("9", 6), (True, 6), (None, 6), (float("nan"), 6)):
            self.assertEqual(S.normalize({"ajustes": {"reserva_meta": v}})["ajustes"]["reserva_meta"], stays, v)

    def test_pelo_correria(self):
        d = home()
        t, changed = F.call_fn("reserva", {}, d, TODAY)
        r = json.loads(t)
        self.assertEqual((r["cobre"], r["da_para_sacar"], r["gasto_por_mes"], r["falta_para_a_meta"], r["investimentos_que_contam"], changed),
                         ("5 meses", 20000, 4000, 4000, [{"nome": "Caixinha", "valor": 20000}], False))
        self.assertIn("aviso", json.loads(F.call_fn("reserva", {}, home(entry_list=[]), TODAY)[0]))
        t, changed = F.call_fn("meta_da_reserva", {"meses": 3}, d, TODAY)
        self.assertEqual((t, changed, d["ajustes"]["reserva_meta"]), ("Meta da reserva: 3 meses. Hoje ela cobre 5 meses.", True, 3))
        self.assertIn("faltam R$ 28.000,00", F.call_fn("meta_da_reserva", {"meses": 12}, d, TODAY)[0].replace("\u00a0", " "))
        self.assertEqual(F.call_fn("meta_da_reserva", {"meses": 9}, home(entry_list=[]), TODAY)[0], "Meta da reserva: 9 meses.")
        for v in (0, 61, "6", True):
            with self.assertRaises(definitions.ToolError):
                F.call_fn("meta_da_reserva", {"meses": v}, d, TODAY)


if __name__ == "__main__":
    unittest.main()
