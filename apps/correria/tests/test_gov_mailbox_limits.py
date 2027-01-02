"""O gov_mailbox.py no limite: as escolhas mexidas à mão, o que já foi lido, as esperas depois de um erro, as lojas achadas e a nota que cabe. Um Gmail de mentira."""
import unittest
import unittest.mock as mock
from datetime import date

from tests import test_gov_mailbox as G
from tests.test_gov import PASSED, b64, msg

E = G.E
DAY = 86400
SHOP = "envios.lojasol.exemplo"
OK = PASSED.replace("exemplo.gov.br", SHOP)


def store(subject="Seu pedido foi enviado", text="A Ração está a caminho.", **k):
    return msg(src=f"Loja Sol <pedidos@{SHOP}>", air=OK, subject=subject, pure=text, **k)


class Base(unittest.TestCase):
    setUp, new_item, enable, passes, ipva = (vars(G.Base)[k] for k in ("setUp", "new_item", "enable", "passes", "ipva"))

    def put(self, **k):
        self.e._write_state({**self.e.state(), **k})


class TheChoices(Base):
    def test_what_was_kept_by_hand(self):
        """A hora e as pessoas do arquivo: o que não serve volta ao de fábrica ou sai."""
        for kept, shown in (("07:30", "07:30"), ("", ""), ("25:99", "08:00"), (None, "08:00")):
            self.choices = {"entregas_hora": kept, "recebe": ["person.ana", 5, "", None]}
            e = self.new_item().choices()
            self.assertEqual((e["entregas_hora"], e["recebe"]), (shown, ["person.ana"]))

    def test_what_a_person_changes(self):
        self.e.do_change({"entregas_hora": "07:30", "recebe": ["person.ana", "", 5, "person.beto"]})
        self.assertEqual((self.choices["entregas_hora"], self.choices["recebe"]), ("07:30", ["person.ana", "person.beto"]))
        self.assertRaises(ValueError, self.e.do_change, {"entregas_hora": "7h"})

    def test_on_again_does_not_start_over(self):
        """Ligar o que já está ligado não perde os e-mails que chegaram no meio."""
        self.enable()
        self.ipva()
        self.enable()
        self.assertEqual(self.e.check(), 1)

    def test_the_stores_only_with_their_option(self):
        """Sem «Encomendas» ligado, as lojas escolhidas não são lidas; e nada é lido com tudo desligado."""
        for on, parcels, reads in ((True, True, True), (True, False, False), (False, True, False)):
            self.choices = {"on": on, "entregas_on": parcels, "entregas": ["@lojasol.exemplo"], "remetentes": ["gov.br"]}
            e = self.new_item()
            self.assertEqual((e.read_deliveries(), len(e.whose())), (reads, 1 + parcels))

    def test_the_store_of_an_address(self):
        """Um nome de quatro letras já é o da loja, e não parte do «com.br»."""
        self.assertEqual([E.domain_store(d) for d in ("envios.loja.br", "envios.sol.com.br", "envios.loja.net.br")], ["loja.br", "sol.com.br", "loja.net.br"])

    def test_a_broken_file(self):
        self.put(encomendas=[5, {"id": "a"}, {"id": "b", "situacao": next(iter(E.parcel_rules.ORDER))}])
        self.assertEqual([x["id"] for x in self.e.state()["encomendas"]], ["b"])


class WhatWasRead(Base):
    def test_the_last_thirty_days(self):
        """Sai da lista depois de 30 dias; o que já foi lido é lembrado um pouco mais, para não chegar de novo."""
        item = {"id": "velho", "tipo": "conta", "avisado": True}
        self.enable()
        for days, shown, known in ((0, 1, 1), (29, 1, 1), (30, 1, 1), (31, 0, 1), (33, 0, 0)):
            self.put(itens=[{**item, "quando": self.time - days * DAY}], vistos={"velho": self.time - days * DAY})
            self.assertEqual(len(self.e.items()), shown, days)
            self.e.check()
            st = self.e.state()
            self.assertEqual((len(st["itens"]), len(st["vistos"])), (known, known), days)

    def test_the_second_it_was_turned_on(self):
        """O e-mail que chega no segundo em que a pessoa liga já conta; o de um antes, não."""
        self.enable()
        self.account.arrives("antes", self.time - 1, subject="IPVA 2027", pure=G.TEXT)
        self.account.arrives("junto", self.time, subject="IPVA 2027", pure=G.TEXT)
        self.assertEqual((self.e.check(), [i["id"] for i in self.arrived]), (1, ["junto"]))

    def test_exactly_one_round(self):
        """Com vinte novos, tudo foi lido nesta volta; com vinte e um, sobra um para a seguinte."""
        for n, more in ((E.PER_TIME, False), (E.PER_TIME + 1, True)):
            self.setUp()
            self.enable()
            self.passes(1)
            for i in range(n):
                self.account.arrives(f"m{i}", self.time, subject="IPVA 2027", pure=G.TEXT)
            self.assertEqual((self.e.check(), self.e.state()["mais"]), (E.PER_TIME, more))

    def test_a_list_with_junk(self):
        self.account.ask_for = lambda method, url: {"messages": [5, {}, {"id": "a"}, {"id": "a"}, {"id": "b"}]}
        self.assertEqual(self.e._ids("x"), ["a", "b"])


class AfterAnError(Base):
    def test_how_long_it_waits(self):
        """5 minutos, 15, 1 hora, e daí em diante 3 horas."""
        self.enable()
        self.account.ask_for = mock.Mock(side_effect=E.GoogleError("fora do ar", after=True))
        for minutes in (5, 15, 60, 180, 180):
            self.assertRaises(E.GoogleError, self.e.check)
            self.assertEqual(self.e.state()["espera"] - self.time, minutes * 60)

    def test_until_when_it_waits(self):
        """Espera até as 3 horas; uma espera maior que isso é o relógio que voltou, e não segura nada."""
        self.enable()
        for wait, goes in ((1, False), (180 * 60, False), (180 * 60 + 1, True), (0, True)):
            self.put(espera=self.time + wait, falhas=1)
            self.assertEqual(self.e.immediately(), goes, wait)

    def test_the_ai_that_does_not_answer(self):
        """Nas três primeiras vezes o e-mail da loja segura a volta; depois, espera sozinho, sem segurar os outros."""
        self.e.delivery_ai = mock.Mock(side_effect=OSError)
        for falls, error in ((0, E.NoAi), (2, E.NoAi), (3, E.AiUnavailable), (4, E.AiUnavailable)):
            self.put(falhas=falls)
            self.assertRaises(error, self.e._delivery, "m1", store(), "Loja Sol", "lojasol.exemplo", date(2026, 12, 25))

    def test_the_store_nobody_read(self):
        """O e-mail que a IA não leu porque o dia já deu o limite não conta contra a loja; sem IA, conta."""
        for has_ai, counted in ((True, {}), (False, {"lojasol.exemplo": 1})):
            self.e.has_ai, self.e.delivery_ai = lambda: has_ai, mock.Mock()
            with mock.patch.object(self.e, "_may_ask", lambda site: False):
                self.assertFalse(self.e._delivery("m1", store("Novidades", "Veja a loja."), "Loja Sol", "lojasol.exemplo", date(2026, 12, 25)))
            self.assertEqual((self.e.state()["sem_encomenda"], self.e.delivery_ai.called), (counted, False))


class TheSearches(Base):
    def find(self, n, error=None):
        self.e._ids = lambda q, pages: self.pages.append(pages) or [f"m{i}" for i in range(n)]
        self.pages = []

        def ask(method, url):
            if error and "/m1?" in url:
                raise E.GoogleError("x", code=error)
            return store()
        self.account.ask_for = ask
        return self.e.stores()

    def test_the_stores_it_found(self):
        """Cem de cada vez; só há mais se passou de cem. O e-mail apagado no meio não para a procura."""
        self.assertEqual([(r["mais"], r["lojas"][0]["n"]) for r in (self.find(100), self.find(101))], [(False, 100), (True, 100)])
        self.assertEqual(self.pages, [2])
        self.assertEqual(self.find(3, 404)["lojas"], [{"dominio": "lojasol.exemplo", "nome": "Loja Sol", "n": 2}])
        for error in (403, 405, 500):
            self.assertRaises(E.GoogleError, self.find, 3, error)

    def invoice(self, *sizes, tags=("INBOX",)):
        """O e-mail da nota, com um PDF de cada tamanho."""
        m = {**store("Nota fiscal da geladeira", "A nota da geladeira."), "internalDate": str(int(self.time * 1000)), "labelIds": list(tags)}
        m["payload"]["parts"] += [{"mimeType": "application/pdf", "filename": f"nota{i}.pdf", "body": {"data": b64("%PDF-" + "x" * (n - 5))}} for i, n in enumerate(sizes)]
        self.e._ids, self.e._read_one = lambda q, pages: ["m1"], lambda mid: m
        found = self.e.search_invoice("ana", "Geladeira")
        return found and [len(f["b64"]) * 3 // 4 for f in self.e.grab_invoice("ana", "m1")["arquivos"]]

    def test_the_invoice_that_fits(self):
        """Os arquivos até o limite, juntos; o que passa fica de fora. O que a própria pessoa mandou não é nota."""
        with mock.patch.object(E.missing_receipt, "MAX_BYTES", 90):
            self.assertEqual([self.invoice(*s) for s in ((60, 30), (60, 33), (90,), (93,))], [[60, 30], [60], [90], []])
        self.assertEqual(self.invoice(30, tags=("SENT",)), [])


if __name__ == "__main__":
    unittest.main()
