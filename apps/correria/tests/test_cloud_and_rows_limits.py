"""As agendas de fora (integrations/cloud_calendars.py) e as linhas das planilhas (integrations/sheet_rows.py) no limite: a resposta torta, o site que pede outro acesso, a célula cheia e a ordem das linhas. Contas e módulos de mentira."""
import json
import unittest
import unittest.mock as mock
from datetime import date

from integrations import cloud_calendars as C
from integrations import sheet_rows as R


class TheAccounts(unittest.TestCase):
    def test_the_calendars_of_google(self):
        """A principal primeiro, com um nome no lugar do e-mail; a de outra pessoa fica com o nome que tem. As linhas tortas saem."""
        rows = [5, {"summary": "sem id"}, {"id": "b", "summary": "beto@exemplo.com", "accessRole": "reader"}, {"id": "ana@exemplo.com", "summary": "ana@exemplo.com", "primary": True, "accessRole": "owner"}]
        got = C.google_calendars(mock.Mock(ask_for=lambda *a: {"items": rows}), "http://google.exemplo")
        self.assertEqual(got, [{"la": "primary", "nome": "Agenda do Google", "grava": True}, {"la": "b", "nome": "beto@exemplo.com", "grava": False}])
        rows[3]["summary"] = "Casa"
        self.assertEqual(C.google_calendars(mock.Mock(ask_for=lambda *a: {"items": rows}), "http://google.exemplo")[0]["nome"], "Casa")

    def test_the_calendars_of_outlook(self):
        rows = [5, {"name": "sem id"}, {"id": "a", "name": "Trabalho"}, {"id": "b", "name": "Calendar", "isDefaultCalendar": True, "canEdit": True}]
        self.assertEqual([x["nome"] for x in C.outlook_calendars(mock.Mock(ask_for=lambda url: {"value": rows}), "https://graph.exemplo/v1.0/me/calendars")], ["Agenda do Outlook", "Trabalho"])

    def calendars(self, *answers):
        """As agendas de fora, com um site que responde isto, na ordem; self.carried: quantas vezes foi chamado, e self.logs."""
        self.carried, self.logs, left = [], [], list(answers)

        def site(accounts):
            self.carried.append(accounts)
            a = left.pop(0)
            if isinstance(a, Exception):
                raise a
            return a
        kept = {"google_agenda": {"on": True, "itens": [5, {"la": "x", "nome": "Casa", "sim": True}, {"nome": "sem id"}]}, "quem": {"google": "ana"}}
        account = mock.Mock(who=lambda: "ana", access_until=lambda renew=False: ("novo" if renew else "velho", 1))
        c = C.Calendars({"google": account, "outlook": mock.Mock(who=lambda: "")}, lambda: kept, lambda d: None, site, log=lambda *a: self.logs.append(a), now=lambda: 1000.0)
        for name, value in (("is_available", True), ("can", lambda self, k: True)):
            p = mock.patch.object(C.Calendars, name, value, create=True)
            p.start()
            self.addCleanup(p.stop)
        return c

    def test_what_was_chosen(self):
        self.assertEqual([i["nome"] for i in self.calendars().choices()["google_agenda"]["itens"]], ["Casa"])

    def test_the_site_asks_for_another_access(self):
        """O acesso que não serve mais é trocado e levado de novo; a resposta da segunda vez é a que vale."""
        c = self.calendars({"base": "b"}, {"base": "b"}, {"base": "b", "pede": ["google"], "itens": []}, {"base": "b", "itens": [5, {"id": "lido"}]}, {"base": "b", "pede": ["google"], "itens": [{"id": "antes"}]}, None, None)
        c.take()
        self.assertEqual(c.do_site, {"pede": [], "itens": []})
        c.take()
        self.assertEqual((c.do_site, [p["google"]["acesso"] for p in self.carried[-2:]]), ({"pede": [], "itens": [{"id": "lido"}]}, ["velho", "novo"]))
        c.take()
        self.assertEqual(c.do_site["itens"], [{"id": "antes"}], "sem uma segunda resposta, vale a primeira")
        self.assertEqual(c.do_site["pede"], ["google"])
        c.take()
        self.assertEqual(c.base, "", "não há site")

    def test_the_site_that_is_out(self):
        """Uma linha só no registro, até ele voltar."""
        c = self.calendars(OSError("x"), OSError("x"), {"base": "b"}, {"base": "b"}, OSError("x"))
        for lines in (1, 1, 1, 2):
            c.take()
            self.assertEqual(len(self.logs), lines)


class TheRows(unittest.TestCase):
    def test_a_full_cell(self):
        """Do tamanho certo, inteira; com uma letra a mais, cortada."""
        with mock.patch.object(R.tables, "service_limit", lambda *a: R.CELL_SPARE + 10):
            self.assertEqual([R._txt("a" * n) for n in (10, 11)], ["a" * 10, "a" * 10 + "…"])

    def test_the_months(self):
        """Até março, também os três últimos do ano passado."""
        self.assertEqual([len(R.year_months(date(2026, m, 1))) for m in (1, 3, 4, 12)], [15, 15, 12, 12])
        self.assertEqual(R.year_months(date(2026, 3, 1))[:4], [(2025, 10), (2025, 11), (2025, 12), (2026, 1)])

    def test_the_day_of_a_price(self):
        """O «visto em 21/12» de hoje é de hoje; o de um dia que ainda não chegou é do ano passado."""
        today = date(2026, 12, 21)
        for day, got in (("21", date(2026, 12, 21)), ("22", date(2025, 12, 22)), ("", None)):
            self.assertEqual(R._seen({"dia": day, "mes": "12"}, None, today), got)

    def test_the_order_of_the_entries(self):
        """Pelo dia e, no mesmo dia, pelo nome."""
        rows = [{"data": "2026-12-05", "descricao": "Zelo", "valor": 1}, {"data": "2026-12-05", "descricao": "Aurora", "valor": 2}, {"data": "2026-12-05", "valor": 3}, {"data": "2026-12-04", "descricao": "Mercado", "valor": 4}]
        tabs = R.entries(lambda tool, args: json.dumps({"lancamentos": rows, "total": len(rows)}), date(2026, 12, 21))
        self.assertEqual([r[1] for r in next(t for t in tabs if t.id == 202612).rows], ["Mercado", "", "Aurora", "Zelo"])

    def test_the_order_of_the_calendar(self):
        """Pelo dia, pela hora e pelo nome."""
        rows = [{"id": str(n), "data": "2026-12-22", "inicio": hour, "titulo": title} for n, (hour, title) in enumerate((("10:00", "Zelo"), ("10:00", "Aurora"), ("09:00", "Tarde"), (None, "Dia todo")))]
        with mock.patch.object(R, "_events", lambda *a: rows):
            (tab,) = R.calendar(lambda tool, args: json.dumps({"calendarios": [{"nome": "Casa"}]}), date(2026, 12, 21))
        self.assertEqual([next(x for x in r if x in ("Zelo", "Aurora", "Tarde", "Dia todo")) for r in tab.rows], ["Dia todo", "Tarde", "Aurora", "Zelo"])


if __name__ == "__main__":
    unittest.main()
