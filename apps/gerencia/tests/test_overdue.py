"""A conta atrasada aparece até alguém pagar ou apagar, por mais velha que seja, e as de mesmo nome contam juntas nos avisos."""
import json
import time
import unittest
from datetime import date

from tests.test_notices import S  # noqa: F401  # põe o app no caminho
from ai import chat
from assistant import analysis
from integrations import shared_data
from services import calc, due_notices, overdue

TODAY = date(2026, 11, 15)


def bill(id, description, value, day, **more):
    return {"id": id, "tipo": "despesa", "descricao": description, "valor": value, "data": day, "pago": False, **more}


def rent(start="2024-01", **more):
    return {"id": "r-alu", "tipo": "despesa", "descricao": "Aluguel", "valor": 1000, "dia": 10, "inicio": start, **more}


def house(entries=(), recurring=()):
    return {"lancamentos": list(entries), "recorrencias": list(recurring), "bancos": [], "categorias": [], "ajustes": {}}


class TestFirstMonth(unittest.TestCase):
    def test_da_mais_velha_que_falta(self):
        self.assertEqual(overdue.first_month(house(), TODAY), "2026-11", "nada a pagar")
        self.assertEqual(overdue.first_month(house([bill("a", "IPTU", 90, "2023-02-10"), bill("b", "Luz", 90, "2021-02-10", pago=True), bill("c", "Gás", 9, "2020-01-01", pulado=True)]), TODAY), "2023-02")
        paid = [bill(f"p{m}", "Aluguel", 1000, f"2024-{m:02d}-10", pago=True, recorrencia="r-alu", competencia=f"2024-{m:02d}") for m in (1, 2, 3)]
        self.assertEqual(overdue.first_month(house(paid, [rent()]), TODAY), "2024-04", "o primeiro mês do fixo que ninguém marcou")
        self.assertEqual(overdue.first_month(house(paid, [rent(fim="2024-03")]), TODAY), "2026-11", "o fixo que acabou, todo pago")

    def test_a_data_errada_nao_vira_milhares_de_meses(self):
        self.assertEqual(overdue.first_month(house([bill("a", "Luz", 9, "0202-05-10")], [rent("0202-01"), rent("sem mês"), rent(None)]), TODAY), "2000-01")


class TestStays(unittest.TestCase):
    def test_fica_ate_pagar_ou_apagar(self):
        d = house([bill("a", "IPTU", 900, "2023-02-10")], [rent("2026-10")])
        late = lambda: [c["id"] for c in shared_data.list_items(d, TODAY, TODAY, TODAY)["contas"] if c["atrasada"]]  # noqa: E731
        self.assertEqual(late(), ["a", "v:r-alu:2026-10", "v:r-alu:2026-11"])
        self.assertEqual(calc.box(d, TODAY)["atrasado"], 2900)
        shared_data.pay(d, "a", today=TODAY)
        self.assertEqual((late(), calc.box(d, TODAY)["atrasado"]), (["v:r-alu:2026-10", "v:r-alu:2026-11"], 2000))
        d["lancamentos"].append(shared_data._materialize(shared_data._find(d, "v:r-alu:2026-10"), pulado=True))
        self.assertEqual((late(), calc.box(d, TODAY)["atrasado"]), (["v:r-alu:2026-11"], 1000), "o mês apagado sai")

    def test_a_ia_paga_uma_de_tres_anos_atras(self):
        d = house([bill("a", "IPTU", 900, "2023-02-10")])
        self.assertEqual([x["id"] for x in chat.clear_payable([{"id": "a"}], d, TODAY)], ["a"])


class TestNoWall(unittest.TestCase):
    """Quem começou há pouco, ou nunca marcou nada: 35 meses de aluguel são uma linha."""

    def test_no_agora_do_correria(self):
        d = house([bill("h", "Gás", 90, "2026-11-15")], [rent()])
        rows = json.loads(analysis.now_text(d, TODAY))["linhas"]
        self.assertEqual([(l["texto"], l["detalhe"]) for l in rows], [("Aluguel", "35 atrasadas · R$ 35.000,00 · desde 10/01/2024"), ("Gás", "vence hoje · R$ 90,00")])

    def test_no_aviso_do_celular(self):
        d = house((), [rent("2024-12"), *(dict(rent("2024-12"), id=f"r{k}", descricao=f"Conta {k}") for k in range(9))])
        message, marks = due_notices.what_to_notify("contas", d, TODAY)
        self.assertEqual(message["title"], "💸 Contas atrasadas: 10")
        self.assertEqual(message["message"].splitlines()[0], "• 24 atrasadas desde 10/12/2024: Aluguel, R$ 24.000,00")
        self.assertEqual((len(message["message"].splitlines()), message["message"].splitlines()[-1]), (6, "e mais 5"))
        for n in range(3):  # os dias seguintes, com as marcas guardadas como o due_dates guarda
            marks = due_notices.stash(marks, TODAY)
            self.assertIsNone(due_notices.what_to_notify("contas", d, TODAY, marks), "a de sempre não avisa todo dia")
        d["lancamentos"].append(bill("n", "Zelador", 50, "2026-11-14"))
        self.assertEqual(due_notices.what_to_notify("contas", d, TODAY, marks)[0]["message"].splitlines()[0], "• Atrasada desde 14/11: Zelador, R$ 50,00", "a de agora vem na frente")

    def test_na_conversa_a_ia_sabe_de_todas(self):
        d = house([bill("p", "Escola", 300, "2026-11-20")], [rent("2020-01")])
        text = chat.summary(d, TODAY)
        self.assertLess(text.index("p | Escola"), text.index("ATRASADA"), "as que vencem logo não ficam de fora")
        self.assertIn("v:r-alu:2026-11 | Aluguel | R$ 1.000,00 | 2026-11-10 | ATRASADA", text)
        self.assertIn("(são 83 ao todo)", text)
        self.assertIn("43 de Aluguel, R$ 43.000,00, desde 2020-01-10", text)


class TestBigHouse(unittest.TestCase):
    def test_vinte_anos_de_casa_respondem_logo(self):
        entries = [bill(f"l{k}", f"Compra {k % 300}", 10 + k % 90, f"{2007 + k % 20}-{1 + k % 12:02d}-{1 + k % 28:02d}", pago=k % 10 != 0) for k in range(20000)]
        d = house(entries, [dict(rent("2007-01"), id=f"r{k}", descricao=f"Fixo {k}") for k in range(30)])
        t = time.perf_counter()
        late = [c for c in shared_data.list_items(d, TODAY, TODAY, TODAY)["contas"] if c["atrasada"]]
        first, t = time.perf_counter() - t, time.perf_counter()
        calc.box(d, TODAY)
        self.assertGreater(len(late), 9000)
        self.assertLess(max(first, time.perf_counter() - t), 4, "folga para uma máquina lenta")


if __name__ == "__main__":
    unittest.main()
