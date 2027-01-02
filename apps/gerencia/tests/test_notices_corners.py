"""O aviso do banco e o extrato, no limite: a forma que se aprende sem levar um nome, o mesmo gasto noutro dia, o aviso que chega em dois celulares, a coluna sem nome do
arquivo, e o código do boleto de outro valor. Casa inventada (Ana, Bia, Banco Lua, Mercado Sol)."""
import threading
import unittest
from datetime import date, datetime, timedelta
from unittest import mock

from tests.base import import_server
S = import_server()
from assistant import definitions_gerencia as definitions, hours  # noqa: E402
from integrations import card_purchases as C, unread_purchases as P  # noqa: E402
from services import bank_statement, notice_sensors, payment_code, purchase_notices, unread_notices as U  # noqa: E402
from tests.test_payment_code import of_bank  # noqa: E402
import settings  # noqa: E402

TODAY = date(2026, 6, 20)


def shape(text, *names):
    return U.shape(U.without_numbers("", text), names)


class Shapes(unittest.TestCase):
    def test_all_in_small_letters(self):
        """O «R$» não conta como letra maiúscula: sem nenhuma, o que não é da tabela pode ser um nome."""
        self.assertEqual(shape("saída de R$ 30,00 em padaria lume"), "saida de R$ em …")

    def test_the_word_glued_to_a_name(self):
        """Em maiúsculas, a palavra da tabela colada num nome, antes ou depois dele, é do nome; a que está longe, não."""
        self.assertEqual([shape("Passou R$ 7,00 no cartão final 9876: " + name) for name in ("LUME LOJA", "LOJA LUME")], ["passou R$ no cartao final …"] * 2)
        self.assertEqual(shape("COMPRA NO LUME R$ 7,00"), "compra … R$")
        self.assertEqual(shape("LUME NO CARTAO R$ 7,00"), "… cartao R$")

    def test_a_name_that_was_said(self):
        """Um nome curto sai inteiro, no meio ou no fim; de um comprido, também um pedaço; a palavra da tabela fica, ainda que seja do nome."""
        text = "Olá, Passou R$ 30,00 no roxinho"
        self.assertEqual(shape(text + " da bia"), "ola passou R$ no roxinho da bia")
        self.assertEqual([shape(text + " da bia", "Bia"), shape(text + " da bia hoje", "Bia"), shape(text + " em ze da bia", "Zé da Bia")], ["ola passou R$ no roxinho da …", "ola passou R$ no roxinho da … hoje", "ola passou R$ no roxinho em …"])
        self.assertEqual(shape(text + " em lume", "Padaria Lume"), "ola passou R$ no roxinho em …")
        self.assertEqual(shape("Olá, Compra de R$ 5,00 no roxinho", "Compra Certa"), "ola compra de R$ no roxinho")

    def test_what_teaches_something(self):
        self.assertEqual([U.can_teach(f) for f in ("passou R$", "roxinho azulado", "roxo azul", "roxinho em …", "azul … em", "R$ … em …")], [True, True, True, False, False, False])


class SamePurchase(unittest.TestCase):
    def same(self, entry, bank="", **notice):
        return U.is_same_purchase({"quando": "2026-06-10T09:20:00", "banco": "Banco Lua", "texto": "Passou R$ 30,00 em SOL", "valor": 30, "total": 30, "vezes": 0, **notice}, {"tipo": "despesa", "descricao": "Sol", "valor": 30, "data": "2026-06-10", **entry}, bank)

    def test_the_value_of_the_installment(self):
        """Em 3x, a parcela vale até dez centavos a mais ou a menos, dita no lançamento ou na linha da conferência."""
        three = {"valor": 10, "total": 30, "vezes": 3}
        self.assertEqual([self.same({"valor": v, **how}, **three) for v, how in ((10, {"parcela": "1/3"}), (10.1, {"parcelas_total": 3}), (10.2, {"parcelas_total": 3}), (11, {"parcela": "1/3"}), (10, {"parcela": "1/2"}), (30, {}), (30.5, {}))],
                         [True, True, False, False, False, True, False])

    def test_the_name_in_another_day(self):
        """Com três letras do nome no aviso, até dois dias depois."""
        self.assertEqual([self.same({"data": d}) for d in ("2026-06-12", "2026-06-13", "2026-06-08")], [True, False, True])
        self.assertFalse(self.same({"data": "2026-06-11", "descricao": "em"}), "duas letras não são um nome")


class Waiting(unittest.TestCase):
    """O aviso que a tabela não entendeu."""
    NOTICE = {"id": "1", "app": "lua", "banco": "Banco Lua", "pessoa": "Ana", "quando": "2026-06-10T09:20:00", "texto": "Passou R$ 30,00 em SOL", "loja": "Sol", "valor": 30, "total": 30, "vezes": 0, "cartao": False}

    def setUp(self):
        self.pending, self.learned, self.kept, self.checked = [], [], [], []
        self.d = {**S.empty(), "rev": 7, "bancos": [{"id": "b0", "nome": None, "contas": None}, {"id": "b1", "nome": "Banco Lua", "contas": [{"id": "k", "pessoa": "Bia"}]}]}
        for thing, name, new in ((P.bank_notices, "pending", lambda now=None: list(self.pending)), (P.bank_notices, "learned", lambda: list(self.learned)), (P.bank_notices, "save_pending", lambda x: self.kept.append([i["id"] for i in x])),
                                 (P.bank_notices, "save_learned", self.learn), (P.card_purchases, "to_check", lambda rows: self.checked.append(rows) or "e1"), (P.store, "load", lambda: self.d), (P.store, "read_correctly", lambda: self.d), (P, "is_on", lambda d: True),
                                 (P.bill_emails, "read_emails", lambda: {"itens": self.emails, "vistos": self.seen}), (P.bill_emails, "_write_emails", lambda e: None), (settings, "log", lambda *a: self.logs.append(a[0])), (P.people_colors, "read", lambda path: [])):
            p = mock.patch.object(thing, name, new)
            p.start()
            self.addCleanup(p.stop)
        self.emails, self.seen, self.logs = [], [], []

    def learn(self, items):
        self.learned = items

    def test_who_never_stays_in_the_shape(self):
        self.assertEqual(P._names(self.d, "Sol", None), ["Sol", "Bia"])

    def test_what_is_read_of_the_sensor(self):
        """O texto do aviso ou, sem ele, o estado do sensor; sem título, só o texto."""
        asked = []
        with mock.patch.object(P.purchase_notices, "notice_bank", lambda app, text, banks: asked.append(text) or ""), mock.patch.object(P.unread_notices, "read", lambda title, text, app, bank: asked.append((title, text))):
            P.read({"state": "estado", "attributes": {"package": "lua", "android.title": "Título", "android.text": "texto"}}, self.d)
            P.read({"state": "estado", "attributes": {"package": "lua"}}, self.d)
            P.read({"state": None, "attributes": {"package": "lua", "android.title": "Título"}}, self.d)
        self.assertEqual(asked, ["Título texto", ("Título", "texto"), " estado", (None, "estado"), "Título ", ("Título", None)])

    def test_the_bank_repeats_the_notice(self):
        """O mesmo texto do mesmo aplicativo em até três minutos é o mesmo aviso."""
        new = {**self.NOTICE, "id": "2"}
        for change, repeated in (({"quando": "2026-06-10T09:17:00"}, True), ({"quando": "2026-06-10T09:16:59"}, False), ({"app": "outro"}, False), ({"texto": "outro"}, False)):
            self.pending, self.kept = [{**self.NOTICE, **change}], []
            P.arrived(new, None)
            self.assertEqual(self.kept, [] if repeated else [["2", "1"]], change)

    def test_what_is_already_here(self):
        self.d["lancamentos"] = [{"id": "a", "tipo": "despesa", "valor": 5, "conta": "k", "pago": True}, {"id": "b", "tipo": "despesa", "valor": 5, "conta": "k", "pago": False}]
        self.emails = [{"estado": "conferir", "resultado": {"lancamentos": [{"valor": 6, "banco": None}, {"valor": 7, "banco": "Banco Lua"}, "torto"]}}, {"estado": "lendo", "resultado": {"lancamentos": [{"valor": 8}]}}]
        self.assertEqual([(x["valor"], bank) for x, bank in P._entries(self.d)], [(5, "Banco Lua"), (6, ""), (7, "Banco Lua")])

    def test_the_store_of_what_is_now_read(self):
        """A tabela nova entende o aviso: a loja que ela leu vale; sem ela, a que já estava."""
        self.pending = [dict(self.NOTICE)]
        for store_name, want in (("Mercado Sol", "Mercado Sol"), ("", "Sol")):
            with mock.patch.object(P.bank_notices, "has_pending_file", lambda: True), mock.patch.object(P.bank_notices, "drop_expired", lambda: None), mock.patch.object(P.purchase_notices, "read", lambda title, text, got=store_name: {"loja": got, "cartao": True}):
                P.tidy()
            self.assertEqual(self.checked[-1][0]["descricao"], want)

    def test_the_answer_of_the_person(self):
        said = []
        with mock.patch.object(P, "_teach", lambda d, *a: said.append(a)), mock.patch.object(P, "for_screen", lambda d: {}), mock.patch.object(P.bill_emails, "emails_state", lambda **k: {}):
            P.answer({"id": "1", "resposta": "compra", "loja": "Sol", "cartao": True})
            P.answer({"resposta": "nao"})
            self.learned = [{"id": "a"}, {"id": "b"}]
            P.answer({"esquecer": "a"})
        self.assertEqual((said, self.learned), ([("1", True, "Sol", True), ("", False, "", False)], [{"id": "b"}]))

    def test_teaching_again_changes_the_answer(self):
        """A forma já respondida fica uma vez só, com a resposta nova; as outras continuam."""
        self.pending = [dict(self.NOTICE)]
        form = shape(self.NOTICE["texto"], "Sol")
        self.learned = [{"id": "x", "app": "lua", "banco": "Banco Lua", "forma": form, "compra": True}, {"id": "y", "app": "lua", "banco": "Banco Sol", "forma": form, "compra": True}]
        P._teach(self.d, "1", False, "", False)
        self.assertEqual([(x["banco"], x["compra"]) for x in self.learned], [("Banco Lua", False), ("Banco Sol", True)])

    def test_the_same_notice_in_two_phones(self):
        """O aviso com o mesmo final do cartão, em outro celular da casa, em até três minutos, é uma compra só."""
        now = datetime.now().replace(microsecond=0)
        got = {"tipo": "despesa", "valor": 5}
        text = {"package": "lua", "android.title": "Compra", "android.text": "final 1234"}
        self.d["ajustes"].update(compras=True, compras_sensores={"sensor.a": "Ana", "sensor.b": ""})
        with mock.patch.object(C.purchase_notices, "when", lambda state: now + timedelta(seconds=state["s"])), mock.patch.object(C.purchase_notices, "of_sensor", lambda state, banks: dict(got)), \
                mock.patch.object(C, "to_check", lambda rows: self.checked.append(rows) or "e1"), mock.patch.object(C, "notice_sensors_of_house", lambda force=False: []):
            def arrives(ent, s, **change):
                return C.purchase_arrived({"entity_id": ent, "s": s, "attributes": {**text, **change}})
            book = {"itens": [], "vistos": ["imap:outra:coisa"]}
            with mock.patch.object(C.bill_emails, "read_emails", lambda: book), mock.patch.object(C.bill_emails, "_write_emails", lambda e: None):
                first = arrives("sensor.a", -600)
                brand = book["vistos"][-1].split(":")[-1]
                book["vistos"].append("email:x:y:" + brand)
                self.assertEqual([first, arrives("sensor.a", -500), arrives("sensor.b", -500 + 180), arrives("sensor.b", -600 - 181)], ["e1", "e1", None, "e1"])
                self.assertEqual(arrives("sensor.b", -600, **{"android.text": "final 99"}), "e1", "outro aviso")


class Sensors(unittest.TestCase):
    def test_five_minutes_of_memory(self):
        asked = []
        with mock.patch.object(C, "_SIMULATED", None), mock.patch.object(settings, "TOKEN", "t"), mock.patch.object(settings, "IA_MOCK", False), mock.patch.object(C.time, "time", lambda: now[0]), \
                mock.patch.object(C.ws_ha, "ask", lambda *a: asked.append(1) or []), mock.patch.object(C.home_assistant, "ha_request", lambda *a, **k: []), mock.patch.object(C.savings_tips.TIP_NOTICES, "people_list", lambda **k: []), \
                mock.patch.object(C.notice_sensors, "candidates", lambda states, owners: ["s"]), mock.patch.object(C, "_bring_old_choice", lambda reg, states: None), mock.patch.dict(C._house, t=1000.0, v=["antes"]):
            now = [1299.9]
            self.assertEqual((C.notice_sensors_of_house(), asked), (["antes"], []))
            self.assertEqual(C.notice_sensors_of_house(True), ["s"], "pedido agora, pergunta de novo")
            C._house.update(t=1000.0, v=["antes"])
            now[0] = 1300.0
            self.assertEqual(C.notice_sensors_of_house(), ["s"])
            C._house.update(t=1300.0, v=None)
            self.assertEqual(C.notice_sensors_of_house(), ["s"], "sem nada guardado, pergunta")

    def test_whose_phone_it_is(self):
        reg = ["torto", {"entity_id": "sensor.sem_aparelho"}, {"entity_id": "sensor.celular_da_ana_last_notification", "device_id": "d1", "platform": "mobile_app"}]
        with mock.patch.object(C.purchase_notices, "owners", lambda reg, states: {}):
            owners = C._owners(reg, [{"id": "d1", "name": "Celular da Ana"}], [], [{"nome": "Ana", "celulares": ["mobile_app_celular_da_ana"]}])
        self.assertEqual(owners, {"sensor.celular_da_ana_last_notification": "Ana"})

    def test_the_old_choice_raises_the_number(self):
        d, saved = {**S.empty(), "rev": 7}, []
        d["ajustes"]["compras_sensores"] = None
        with mock.patch.object(C.store, "load", lambda: d), mock.patch.object(C.store, "save", lambda d, **k: saved.append(d["rev"])), mock.patch.object(C.store, "LOCK", threading.RLock()), mock.patch.object(C.notice_sensors, "old_choice", lambda *a: {}):
            C._bring_old_choice([], [])
            C._bring_old_choice([], [])
        self.assertEqual(saved, [8], "uma vez só")

    def test_the_listener_wakes_only_if_it_sleeps(self):
        for connected in (True, False):
            listener = mock.Mock(is_connected=connected)
            with mock.patch.object(C, "SHOPPING_LISTENING", listener), mock.patch.object(C, "notice_sensors_of_house", lambda force=False: None), mock.patch.object(C, "chosen_sensors", lambda d: {}), mock.patch.object(C.unread_purchases, "for_screen", lambda d: {}):
                C.shopping_state(S.empty())
            self.assertEqual(listener.wake_up.called, not connected)

    def test_how_many_purchases(self):
        said = []
        with mock.patch.object(C.bill_emails, "read_emails", lambda: {"itens": [], "vistos": []}), mock.patch.object(C.bill_emails, "_write_emails", lambda e: None), mock.patch.object(settings, "log", lambda *a: said.append(a[0])):
            for n in (1, 2):
                C.to_check([{"valor": 1}] * n)
        self.assertEqual([x.split(": ")[1] for x in said], ["uma compra ficou para conferir", "2 compras ficaram para conferir"])

    def test_what_is_a_notice(self):
        name = next(iter(notice_sensors.NOTICE))
        self.assertEqual([notice_sensors.is_notice({"attributes": a}) for a in ({"package": "lua", name: "x"}, {"package": "lua"}, {name: "x"}, {})], [True, False, False, False])

    def test_the_bank_of_a_notice(self):
        """Pelo nome do aplicativo, com quatro letras ou mais; no texto do SMS, com três."""
        bank = purchase_notices.notice_bank
        self.assertEqual([bank("com.luas.app", "", ["Luas"]), bank("com.sol.app", "", ["Sol"]), bank("sms", "SOL: compra", ["Sol"]), bank("sms", "ZZ: compra", ["ZZ"]), bank("sms", "solar: compra", ["Sol"])], ["Luas", "", "Sol", "", ""])
        asked = []
        with mock.patch.object(purchase_notices, "notice_bank", lambda package, text, banks: asked.append(text) or ""), mock.patch.object(purchase_notices, "read", lambda title, text: {"loja": "", "valor": 5, "parcelas_total": 0, "cartao": True}), \
                mock.patch.object(purchase_notices, "when", lambda state: datetime(2026, 6, 10)):
            purchase_notices.of_sensor({"state": "x", "attributes": {"android.title": "Título", "android.text": "texto"}})
            purchase_notices.of_sensor({"state": None, "attributes": {}})
        self.assertEqual(asked, ["Título texto", " "])


class Statements(unittest.TestCase):
    def rows(self, *lines):
        return [(x["data"], x["nome"], x["valor"]) for x in bank_statement.read("\n".join(lines).encode())["itens"]]

    def test_only_the_lines(self):
        """Sem os nomes das colunas: a data, o número com centavos e o texto mais comprido. Uma linha em cinco pode ser outra coisa."""
        good = [f"1{k}/06/2026;{k};Mercado Sol da esquina;ab;-5{k},00" for k in range(4)]
        want = [(f"2026-06-1{k}", "Mercado Sol da esquina", -50 - k) for k in range(4)]
        self.assertEqual(self.rows(*good), want)
        self.assertEqual(self.rows("Extrato de junho", *good), want)
        for bad in (["Extrato", "de junho", *good], ["Mercado;5,00", "Padaria;6,00"], ["10/06/2026;11/06/2026", "12/06/2026;13/06/2026"], ["10/06/2026;5,00", "11/06/2026;6,00"], ["10/06/2026;Mercado", "11/06/2026;Padaria"]):
            with self.assertRaises(ValueError, msg=bad):
                self.rows(*bad)

    def test_the_sign_in_another_column(self):
        self.assertEqual([v for _, _, v in self.rows("Data;Descrição;Valor;D/C", "10/06/2026;Mercado;5,50;D", "11/06/2026;Salário;100,00;C")], [-5.5, 100])
        self.assertEqual([v for _, _, v in self.rows("Data;Descrição;Entrada", "10/06/2026;Mercado;5,50")], [5.5], "só a coluna do que entrou")
        self.assertEqual([v for _, _, v in self.rows("Data;Descrição;Entrada;Saída", "10/06/2026;Mercado;;5,50", "11/06/2026;Salário;100,00;")], [-5.5, 100])

    def test_a_bill_of_the_card_without_a_sign(self):
        """A compra vem sem sinal e fica como gasto. Só um pagamento recebido, com o menos, diz que o arquivo é a fatura do cartão."""
        for last, is_card, values in (("Pagamento recebido;-0,50", True, [-50, 0.5]), ("Loja;0,50", False, [-50, -0.5])):
            r = bank_statement.read(("Data;Estabelecimento;Valor\n10/06/2026;Mercado Sol;50,00\n13/06/2026;" + last).encode())
            self.assertEqual((r["cartao"], [x["valor"] for x in r["itens"]]), (is_card, values))


class Money(unittest.TestCase):
    def test_a_code_of_another_value(self):
        """Cinquenta centavos de diferença já é outra conta; meio centavo, não."""
        bill = {"codigo": payment_code.read(of_bank())["codigo"], "data": "2027-01-15"}
        self.assertEqual([bool(payment_code.check({**bill, "valor": v})) for v in (123.45, 123.454, 123.95, 122.95)], [False, False, True, True])

    def test_the_hour_and_its_value(self):
        recs = [{"id": "s", "tipo": "receita", "descricao": "Salário", "valor": 5000, "dia": 5, "inicio": "2026-01"}, {"id": "s2", "tipo": "receita", "descricao": "Outro", "valor": 50, "dia": 5, "inicio": "2026-01"}]
        new = lambda **aj: {**S.empty(), "recorrencias": [dict(r) for r in recs], "ajustes": {**S.empty()["ajustes"], **aj}}  # noqa: E731
        d = new(hora_on=True, hora_fixo="s", hora_valor=0.5)
        self.assertEqual(hours._without_hours(d)["valor"], 0.5)
        hours._post_hours(d, {"horas": 8, "data": "2026-06-20"}, TODAY)
        self.assertEqual([(h["data"], h["horas"]) for h in d["horas"]], [("2026-06-20", 8)], "as de hoje entram")
        with self.assertRaises(definitions.ToolError):
            hours._post_hours(d, {"horas": 8, "data": "2026-06-21"}, TODAY)
        d["ajustes"]["hora_valor"] = 0
        with self.assertRaises(definitions.ToolError):
            hours._without_hours(d)
        for fixed, on, want in (("", True, "s"), ("s2", True, "s2"), ("", False, "")):
            d = new(hora_fixo=fixed)
            hours._salary_per_hour(d, {"ligado": on}, TODAY)
            self.assertEqual(d["ajustes"]["hora_fixo"], want, "liga no primeiro recebimento, sem trocar o escolhido")
        d = new(hora_on=True, hora_fixo="s", hora_valor=5)
        hours._salary_per_hour(d, {"valor_hora": 0, "estimativa_mes": 0}, TODAY)
        self.assertEqual((d["ajustes"]["hora_valor"], d["ajustes"]["hora_mes"]), (0, 0), "o zero apaga")
        for bad in ({"valor_hora": -1}, {"estimativa_mes": 745}, {}):
            with self.assertRaises(definitions.ToolError):
                hours._salary_per_hour(d, bad, TODAY)


if __name__ == "__main__":
    unittest.main()
