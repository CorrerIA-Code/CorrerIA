"""Os limites das telas do CorrerIA dentro de uma IA: quais contas entram, a cor da que vence hoje e o que vai no texto. Contas inventadas."""
import datetime
import unittest
import unittest.mock as mock
from types import SimpleNamespace

from tests.base import import_server
import_server()
from ai import chat_apps as T  # noqa: E402

TODAY = datetime.date(2026, 12, 26)


def bill(name, due, situation="aberta", **more):
    return {"id": name, "descricao": name, "nome": name, "valor": 10, "vencimento": due, "vence": due, "situacao": situation, **more}


def no(*a):
    return False


class TestBills(unittest.TestCase):
    def shown(self, ger=None, cron=None):
        t = T.accounts(ger and {"contas": ger}, cron and {"contas": cron}, TODAY, 7, no)
        return {g["titulo"]: [(i["nome"], i.get("tom", "")) for i in g["itens"]] for g in t["grupos"] if g["itens"]}

    def test_which_ones_and_in_what_colour(self):
        r = self.shown([bill("Luz", "2026-12-26"), bill("Água", "2027-01-02"), bill("Gás", "2027-01-03"), bill("Antiga", "2026-12-20"), bill("Internet", "2026-12-20", "atrasada"),
                        bill("Aluguel", "2026-12-26", "paga"), bill("Escola", "2026-12-20", "paga"), bill("Futura", "2027-01-03", "paga")])
        self.assertEqual(r, {"Atrasadas": [("Internet", "atrasado")], "Até 02/01": [("Luz", "hoje"), ("Água", "")], "Pagas": [("Escola", ""), ("Aluguel", "")]})

    def test_the_same_bill_in_two_places(self):
        one, other = bill("Luz", "2026-12-28", origem="Agenda da Ana"), bill("Luz", "2026-12-28")
        self.assertEqual(self.shown(None, [one, other]), {"Até 02/01": [("Luz", "")]})
        self.assertEqual(self.shown(None, [one, {**one, "origem": "Agenda do Beto"}]), {"Até 02/01": [("Luz", "")]})
        self.assertEqual(self.shown(None, [other, other]), {"Até 02/01": [("Luz", "")] * 2}, "no mesmo lugar, são duas contas")


class TestScreens(unittest.TestCase):
    def test_eighty_lines_in_the_text(self):
        item = {"nome": "Luz", "detalhe": "", "feito": False}
        for how_many, rest in ((80, None), (81, "E mais 1 na tela.")):
            rows = T.as_text({"titulo": "Contas", "grupos": [{"titulo": "Hoje", "itens": [item] * how_many}], "vazio": "", "avisos": []}).split("\n")
            self.assertEqual((len(rows), rows[-1] if rest else None), (81 + bool(rest), rest), how_many)

    def test_what_each_screen_asks(self):
        asked = []
        tools = SimpleNamespace(every_one=lambda: [], find=lambda fid, *a: {"id": fid, "entrada": {}}, use=lambda f, args, person, client: asked.append((f["id"], args, client)) or ("{}", False))
        s = T.Screens(tools, lambda: True, no, today=lambda: TODAY)
        with mock.patch.object(T.time, "time", lambda: 1000.5):
            for who, client in (({"cliente": "IA da Ana"}, "IA da Ana"), ({}, "MCP")):
                asked.clear()
                r = s.open_("correria_ver_contas", {}, who)["structuredContent"]
                self.assertEqual(asked[0], ("gerencia_contas_a_pagar", {"ate": "2027-01-02"}, client))
                self.assertEqual(r["em"], 1_000_500)


if __name__ == "__main__":
    unittest.main()
