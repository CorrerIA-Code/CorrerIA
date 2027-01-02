"""O que o GerencIA conta aos outros módulos e ao celular (contas, avisos, sensores) e a procura das faturas no e-mail, no limite: o último dia que ainda entra, o centavo que
não some, a caixa com um e-mail só, a conexão que caiu calada. Casa inventada (Ana, Banco Sol), hoje 20/06/2026."""
import unittest
from datetime import date, timedelta
from unittest import mock

from tests.base import import_server
S = import_server()
from ai import conversation  # noqa: E402
from ai.chat import Conversation  # noqa: E402
from integrations import bill_emails as B, emails as E, shared_data as I  # noqa: E402
import settings  # noqa: E402

TODAY = date(2026, 6, 20)


def l(id, value, day="2026-06-10", /, **more):
    return {"id": id, "tipo": "despesa", "descricao": id, "valor": value, "data": day, "pago": False, "conta": "", "categoria": "", "cartao": False, **more}


def home(ls=(), recs=(), **more):
    d = S.empty()
    d["bancos"] = [{"id": "b1", "nome": "Banco Sol", "contas": [{"id": "k-ana", "pessoa": "Ana", "cartao": True, "fechamento": 3, "vencimento": 10}]}]
    d["ajustes"] |= more.pop("ajustes", {})
    return {**d, "lancamentos": list(ls), "recorrencias": list(recs), **more}


def rec(id, value, **more):
    return {"id": id, "tipo": "despesa", "descricao": id, "valor": value, "dia": 10, "inicio": "2026-01", "categoria": "", "conta": "", **more}


def titles(d, emails=(), **more):
    return {a["id"]: a for a in I.notices(d, emails, TODAY, **more)}


class Bills(unittest.TestCase):
    def test_the_period(self):
        """Até 400 dias; a conta sem uma data que se leia não derruba a lista."""
        d = home([l("boa", 10, "2026-06-25"), l("torta", 5, "um dia")])
        self.assertEqual([c["id"] for c in I.list_items(d, TODAY, TODAY + timedelta(days=400), TODAY)["contas"]], ["boa"])
        with self.assertRaises(ValueError):
            I.list_items(d, TODAY, TODAY + timedelta(days=401), TODAY)

    def test_the_bill_of_the_next_month_that_comes_before(self):
        """Dia 1 de agosto de 2026 é um sábado: a conta do dia 1 que se paga antes sai em 31 de julho."""
        d = home(recs=[rec("Aluguel", 900, dia=1, fds="sex")])
        got = I.list_items(d, date(2026, 7, 2), date(2026, 7, 31), date(2026, 7, 2))["contas"]
        self.assertIn("2026-07-31", [c["vencimento"] for c in got if c["id"] == "v:Aluguel:2026-08"])

    def test_the_bill_keeps_its_id(self):
        d = home([l("a", 5, "2026-06-25", recorrencia="luz"), l("b", 6, "2026-06-25", recorrencia="gás", competencia="2026-06")], [rec("gás", 6, inicio="2026-06")])
        ids = [c["id"] for c in I.list_items(d, TODAY, date(2026, 6, 30), TODAY)["contas"]]
        self.assertEqual(sorted(ids), ["a", "v:gás:2026-06"])

    def test_the_card_bill_of_cents(self):
        """Uma fatura de R$ 0,50 é uma conta; a que o estorno zerou, não."""
        buy = l("a", 0.5, "2026-06-10", conta="k-ana", cartao=True)
        bills = lambda *ls: [c["valor"] for c in I.list_items(home(ls), TODAY, date(2026, 7, 31), TODAY)["contas"]]  # noqa: E731
        self.assertEqual([bills(buy), bills(buy, dict(buy, id="b", tipo="receita"))], [[0.5], []])

    def test_paying(self):
        d = home([l("outra", 7, recorrencia="luz", competencia="2026-05"), l("a", 0), l("b", 9)], [rec("luz", 80)])
        for value in (None, 0, -1):
            with self.assertRaises(ValueError):
                I.pay(d, "a", value, today=TODAY)
        I.pay(d, "a", 0.5, today=TODAY)
        I.pay(d, "b", 0, today=TODAY)
        I.pay(d, "v:luz:2026-06", 85, today=TODAY)
        self.assertEqual([(x["valor"], x["pago"]) for x in d["lancamentos"]], [(7, False), (0.5, True), (9, True), (85, True)])
        x = I._mark(d, {"id": "v:luz:2026-06", "recorrencia": "luz", "competencia": "2026-06"}, False, today=TODAY)
        self.assertEqual((x["valor"], x["pago"], len(d["lancamentos"])), (85, False, 4), "pelo id do fixo, mesmo sem dizer que é previsto")

    def test_the_bill_that_the_bank_says_is_other(self):
        for bank, kind, value in ((100.5, "despesa", 0.5), (99.5, "receita", 0.5)):
            d = home([l("a", 100, conta="k-ana", cartao=True)])
            f = I.list_items(d, TODAY, date(2026, 7, 31), TODAY)["contas"][0]
            I.pay(d, f["id"], today=TODAY)
            I.statement_diff(d, f, bank, TODAY)
            self.assertEqual([(x["tipo"], x["valor"]) for x in d["lancamentos"][1:]], [(kind, value)])
        self.assertEqual(I.statement_diff(d, f, 100, TODAY), 0)

    def test_a_new_bill(self):
        for value, ok in ((0.5, True), (0, False), (float("inf"), False), (float("nan"), False)):
            d = home()
            try:
                I.new_one(d, {"descricao": "Pão", "valor": value, "vencimento": "2026-06-25", "data": "2026-06-25"})
            except ValueError:
                self.assertFalse(ok, value)
            else:
                self.assertEqual((ok, d["lancamentos"][0]["valor"]), (True, 0.5))

    def test_the_numbers_for_home_assistant(self):
        """Em 7 dias e em 30, contando o último: 27/6 e 20/7."""
        d = home([l("hoje", 1, "2026-06-20"), l("sete", 2, "2026-06-27"), l("oito", 4, "2026-06-28"), l("trinta", 8, "2026-07-20"), l("trinta e um", 16, "2026-07-21")])
        a = I.bill_sensors(d, TODAY)["sensor.gerencia_proxima_conta"][1]
        self.assertEqual((a["a_pagar_7_dias"], len(a["proximas"]), a["vence_hoje"]), (3, 4, 1))

    def test_an_id_never_repeats(self):
        """O fim do número é a hora em milésimos, que recomeça a cada 1.679,616 s (36 vezes 36 vezes 36 vezes 36): o tamanho não cresce."""
        with mock.patch.object(I.secrets, "token_hex", lambda n: "a" * 8), mock.patch.object(I.time, "time", side_effect=[1.5, 2.5, 1679.5, 1679.75]):
            got = [I.uid() for _ in range(4)]
        self.assertEqual(got, ["aaaaaaaa5dc", "aaaaaaaa9c4", "aaaaaaaa19a08c", "aaaaaaaa86"])


class Notices(unittest.TestCase):
    def test_the_value_of_what_waits(self):
        read = lambda value, kind="despesa", **more: {"id": "1", "de": "Banco Sol", "estado": "conferir", "resultado": {"lancamentos": [{"tipo": kind, "valor": value, "descricao": "x"}]}, **more}  # noqa: E731
        for more in ({"origem": "celular"}, {"origem": "banco"}, {}):
            got = [next(iter(titles(home(), [it]).values()))["valor"] for it in (read(0.5, **more), read(0, **more), read(5, "receita", **more))]
            self.assertEqual(got, [0.5, None, None], more)

    def test_ten_one_by_one(self):
        its = [{"id": str(k), "de": "Banco Sol", "estado": "lendo"} for k in range(12)]
        self.assertEqual([titles(home(), its[:n]).get("email:mais", {}).get("n") for n in (10, 11, 12)], [None, 1, 2])

    def test_the_free_trial_that_ends_today(self):
        with mock.patch.object(I.free_trials, "open_items", lambda d, today: [{"id": str(k), "faltam": k, "valor": 5, "nome": "Filmes"} for k in (-1, 0, 1)]):
            self.assertEqual([titles(home())[f"teste:{k}"]["tipo"] for k in (-1, 0, 1)], ["venceu", "vence", "vence"])

    def test_the_values_that_got_old(self):
        """O investimento com 61 dias e os índices com 4 já pedem; com 60 e com 3, não."""
        inv = lambda days: home(investimentos=[{"id": "i", "nome": "CDB", "tipo": "cdb", "valor": 5, "indexador": "nenhum", "data_valor": (TODAY - timedelta(days=days)).isoformat()}])  # noqa: E731
        ind = lambda days: home(indices={"fonte": "bcb", "atualizado_em": (TODAY - timedelta(days=days)).isoformat()})  # noqa: E731
        self.assertEqual(["inv:valores" in titles(inv(n)) for n in (60, 61)], [False, True])
        self.assertEqual(["indices" in titles(ind(n)) for n in (3, 4)], [False, True])

    def test_the_benefits_that_end(self):
        def found(key, **b):
            return any(a["id"].startswith(key) for a in I.notices(home(beneficios=[{"id": "x", "nome": "Sala", **b}]), [], TODAY))
        for days, said in ((60, True), (61, False)):
            lot = {"tipo": "milhas", "saldo": 1000, "saldo_em": "2026-06-01", "vencem": [{"id": "v", "qtd": 100, "data": (TODAY + timedelta(days=days)).isoformat()}]}
            with mock.patch.object(I.calc, "miles_of", lambda b, today, days=days: {"vence": {"data": (TODAY + timedelta(days=days)).isoformat(), "qtd": 100}}):
                self.assertEqual(found("ben:", **lot), said, days)
        for days, left, said in ((30, 1, True), (31, 1, False), (30, 0.5, True), (30, 0, False)):
            with mock.patch.object(I.calc, "benefit_cycle", lambda b, today, days=days, left=left: {"restante": left, "vencido": False, "ate": (TODAY + timedelta(days=days)).isoformat()}):
                self.assertEqual(found("ben:", tipo="saldo", total=5, renova="nunca"), said, (days, left))

    def test_the_subscriptions_on_sale(self):
        a = titles(home(), promos=[{"nome": "Filmes", "preco": 10, "meses": 1}, {"nome": "Músicas", "preco": 5, "meses": 2}])["promocoes"]
        self.assertEqual((a["titulo"], a["texto"]), ("2 assinaturas em promoção", "Filmes: R$ 10,00 por mês por 1 mês, Músicas: R$ 5,00 por mês por 2 meses"))


class Emails(unittest.TestCase):
    """A procura das faturas numa caixa do Home Assistant, sem a rede."""

    def last(self, size, guess=1):
        opened = []
        with mock.patch.object(B, "_imap_fetch", lambda entry, n: opened.append(n) or (1 <= n <= size)):
            return B._last_email("e", guess), len(opened)

    def test_the_newest_one(self):
        """Com um e-mail, com nenhum, com o palpite além do fim: sempre o último, e em poucos passos."""
        self.assertEqual([self.last(n, g)[0] for n, g in ((0, 1), (0, 9), (1, 1), (1, 2), (1, 50), (37, 1), (37, 37), (37, 90), (20000, 1))], [0, 0, 1, 1, 1, 37, 37, 37, 20000])
        self.assertLess(self.last(20000)[1], 32)

    def test_an_email_that_has_something(self):
        for r, ok in (({"subject": "x"}, True), ({"sender": "x"}, True), ({"date": "x"}, True), ({}, False), ("torta", False)):
            with mock.patch.object(B, "_simulated_email", lambda: False), mock.patch.object(B.home_assistant, "ha_request", lambda *a, r=r, **k: {"service_response": r}):
                self.assertEqual(B._imap_fetch("e", 1) is not None, ok, r)

    def test_looking_in_a_mailbox(self):
        """Começa do maior número que a casa já viu daquela conta, pula o que falta e o sem PDF, e conta só o que é fatura."""
        items = [{"id": "a", "entry": "e", "uid": "5"}, {"id": "b", "entry": "outra", "uid": "90"}, {"id": "c", "entry": "e", "uid": None}, {"id": "d", "entry": "e", "uid": "x7"}]
        pdf = {"1": {"content_type": "application/pdf", "filename": "f.pdf"}}
        box = {1: {"parts": pdf, "uid": "u1"}, 2: None, 3: {"parts": {}}, 4: {"parts": pdf}}
        guesses, seen = [], []
        with mock.patch.object(B, "read_emails", lambda: {"itens": items}), mock.patch.object(B, "_last_email", lambda e, g: guesses.append(g) or 4), mock.patch.object(B, "_imap_fetch", lambda e, n: box[n]), \
                mock.patch.object(B, "_search_one", seen.append), mock.patch.dict(B.SEARCH):
            B._search_account({"id": "e", "nome": "Ana"})
        self.assertEqual((guesses, [x["uid"] for x in seen]), ([5], ["4", "u1"]))
        with mock.patch.object(B, "email_arrived", lambda ev, notify: ev["id"]), mock.patch.object(B, "read_emails", lambda: {"itens": [{"id": "a", "estado": "fora"}, {"id": "b", "estado": "lendo"}]}), mock.patch.dict(B.SEARCH, pdfs=0, achados=0):
            for id in ("a", "a", "b", None):
                B._search_one({"id": id, "parts": pdf})
            self.assertEqual((B.SEARCH["pdfs"], B.SEARCH["achados"]), (4, 1))

    def test_how_many_it_will_open(self):
        account = {"id": "e", "nome": "Ana", "ok": True}
        with mock.patch.object(B.store, "load", lambda: home(ajustes={"email": True})), mock.patch.object(B.usage, "is_ai_enabled", lambda d: True), mock.patch.object(B, "imap_accounts", lambda force: [account, account, dict(account, ok=False)]), \
                mock.patch.object(B.threading, "Thread"), mock.patch.dict(B.SEARCH, rodando=False), mock.patch.object(B, "emails_state", lambda: dict(B.SEARCH)):
            self.assertEqual(B.email_search()["total"], 60)

    def test_which_door_is_open(self):
        on = lambda **aj: {k for k, v in B._origins_on(home(ajustes=aj)).items() if v}  # noqa: E731
        with mock.patch.object(B.usage, "is_ai_enabled", lambda d: d["ajustes"].get("x") is True):
            self.assertEqual([on(x=True, email=True), on(x=True, correria=True), on(correria=True, email=True), on(x=True)], [{"email", "whatsapp"}, {"whatsapp"}, set(), set()])

    def test_the_simulated_one(self):
        with mock.patch.object(settings, "IA_MOCK", False), mock.patch.dict(B.os.environ):
            B.os.environ.pop("GERENCIA_HA_WS", None)
            self.assertFalse(B._simulated_email())

    def test_the_first_of_two_equal(self):
        it = lambda id, state: {"id": id, "ck": "k", "estado": state}  # noqa: E731
        self.assertEqual([[x["id"] for x in B._dedupe([it("a", s), it("b", t)])] for s, t in (("conferir", "conferir"), ("lendo", "conferir"), ("feito", "conferir"))], [["a"], ["b"], ["a"]])

    def test_the_password_that_came(self):
        """Só as que esperam a senha são tentadas, e só havendo alguma cadastrada."""
        later, opened = [], []
        its = [{"id": "a" * 12, "estado": "feito"}, {"id": "b" * 12, "estado": "senha"}]
        with mock.patch.object(B.store, "load", lambda: home(ajustes={"email": True})), mock.patch.object(B.usage, "is_ai_enabled", lambda d: True), mock.patch.object(B, "read_emails", lambda: {"itens": its}), \
                mock.patch.object(B, "email_read_later", lambda id, **k: later.append(id)), mock.patch.object(B.locked_pdf, "open_", lambda raw, ps: opened.append(ps)), mock.patch("builtins.open", mock.mock_open(read_data=b"x")):
            for passwords in ([], [{"senha": "12345"}]):
                with mock.patch.object(B.pdf_passwords, "pdf_passwords", lambda p=passwords: p):
                    B.reread_emails_with_password()
        self.assertEqual((later, opened), (["b" * 12], [["12345"]]))

    def test_the_file_that_is_not_here(self):
        for eid in ("../x", "a" * 12, None):
            with self.assertRaisesRegex(ValueError, "não está mais aqui"):
                B.email_pdf_file(eid)

    def test_what_the_notice_sums(self):
        say = lambda *ls, **more: B._statement_summary({"resultado": {"lancamentos": [{"tipo": k, "valor": v, "descricao": "x"} for k, v in ls], **more}})  # noqa: E731
        self.assertEqual([say(("despesa", 10), ("receita", 4)), say(("despesa", 0.5)), say(("receita", 5)), say(("despesa", 0)), say(investimentos=[{}])],
                         ["2 lançamentos · R$ 6,00", "1 lançamento · R$ 0,50", "1 lançamento", "1 lançamento", "1 investimento"])

    def test_the_mailboxes_are_asked_again(self):
        answers = [[{"entry_id": "a", "title": "Ana", "state": "loaded"}, {"domain": "outro"}, "torta"], []]
        with mock.patch.object(settings, "TOKEN", "t"), mock.patch.object(B, "_simulated_email", lambda: False), mock.patch.object(B.ws_ha, "ask", lambda *a: answers.pop(0)), mock.patch.object(B.time, "time", side_effect=lambda: now[0]), \
                mock.patch.dict(B._imap_accounts, t=0.0, v=None):
            now = [1000.0]
            self.assertEqual(B.imap_accounts(), [{"id": "a", "nome": "Ana", "ok": True}])
            now[0] = 1299.9
            self.assertEqual(len(B.imap_accounts()), 1, "dentro de cinco minutos, o que já se sabe")
            now[0] = 1300.0
            self.assertEqual(B.imap_accounts(), [])

    def test_the_address_of_nobody(self):
        self.assertEqual([E.address(x) for x in (None, "", "Banco Sol", "Banco Sol <FATURA@sol.com>", "ana@sol.com")], ["", "", "banco sol", "fatura@sol.com", "ana@sol.com"])


class Connection:
    """Uma conexão que responde o que se mandou, e anota o que se pediu e a hora."""

    def __init__(self, clock, *reads):
        self.clock, self.reads, self.sent = clock, [{"id": 1, "type": "result", "success": True}, *reads], []

    def submit(self, m):
        self.sent.append((m["id"], m["type"], self.clock[0]))

    def read(self, wait):
        if not self.reads:
            raise StopIteration("acabou")
        m = self.reads.pop(0)
        if isinstance(m, (int, float)):  # calada por esses segundos
            self.clock[0] += m
            return None
        return m

    def close(self):
        pass


class Listening(unittest.TestCase):
    def listen(self, *reads):
        clock = [1000.0]
        c = Connection(clock, *reads)
        x = E.Listener("", "", lambda e: None, lambda: True, lambda *a: None, waits=60, open_=lambda: c)
        with mock.patch.object(E.time, "monotonic", lambda: clock[0]), self.assertRaises((E.voice_input.ErroVoz, StopIteration)) as e:
            x._listen()
        return c.sent[1:], str(e.exception)

    def test_a_quiet_connection_is_asked_if_it_is_there(self):
        """Calada por mais de 60 s, vai um ping; sem resposta em mais de 30, caiu. Respondeu, a conta recomeça."""
        self.assertEqual(self.listen(60), ([], "acabou"))
        self.assertEqual(self.listen(60, 1), ([(2, "ping", 1061.0)], "acabou"))
        self.assertEqual(self.listen(61, 30), ([(2, "ping", 1061.0)], "acabou"))
        self.assertEqual(self.listen(61, 31), ([(2, "ping", 1061.0)], "O Home Assistant parou de responder."))
        pong = {"type": "pong"}
        self.assertEqual(self.listen(61, pong, 60), ([(2, "ping", 1061.0)], "acabou"))
        self.assertEqual(self.listen(61, pong, 61), ([(2, "ping", 1061.0), (3, "ping", 1122.0)], "acabou"))

    def test_each_time_it_waits_longer(self):
        """5 s, 10 s, 20 s… até 5 minutos; o mesmo erro aparece uma vez no registro."""
        waited, said = [], []
        x = E.Listener("", "", None, lambda: True, lambda *a: said.append(a), delay=5)
        errors = iter(["fora do ar"] * 7 + ["recusou"])

        def fail():
            raise OSError(next(errors))

        def wait(s):
            waited.append(s)
            if len(waited) == 8:
                x.stop()
        x._listen, x._wait = fail, wait
        x._loop_run()
        self.assertEqual((waited, len(said)), ([5, 10, 20, 40, 80, 160, 300, 300], 2))


class Actions(unittest.TestCase):
    def test_marking_one_of_the_bills(self):
        msgs = [{"id": "1", "papel": "ia", "texto": "x", "acoes": {"pagar": [{}, {}]}}]
        c = Conversation(lambda: {"mensagens": msgs}, lambda d: None)
        self.assertEqual(c.mark("1", "pagar.1", "feito")[0]["estado"], {"pagar.1": "feito"})
        with self.assertRaises(LookupError):
            c.mark("1", "pagar.2", "feito")

    def test_a_small_investment_is_an_action(self):
        it = lambda **more: conversation.chat_actions({"investimentos": [{"nome": "CDB", **more}]}, home())  # noqa: E731
        self.assertEqual([bool(it(**m)) for m in ({"valor": 0.5}, {"aporte": 0.5}, {"valor": 0})], [True, True, False])


if __name__ == "__main__":
    unittest.main()
