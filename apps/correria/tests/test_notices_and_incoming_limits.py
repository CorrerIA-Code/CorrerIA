"""Os limites do que chega e do que se avisa: a ronda pelo WhatsApp, a foto que vai com a pergunta, a hora exata do Resumo e o que era de um item
vendido nos outros módulos. A casa é inventada (Ana, Beto)."""
import unittest
import unittest.mock as mock
from datetime import date, datetime

from tests.base import import_server
import_server()
from services import incoming as I  # noqa: E402
from services import notices as N  # noqa: E402
from services import sold_item as V  # noqa: E402

ANA = {"id": "person.ana", "nome": "Ana"}
PHONE = "5511999990001"


class TestRoundByMessage(unittest.TestCase):
    def setUp(self):
        self.k = I.messages.conversation_key(PHONE)
        self.rounds = [{"id": "casa", "nome": "Ronda da casa", "sem_onde": False, "livre": False, "onde": ["Sala de jantar", "Sala"], "etapas": [{"id": "e1"}], "opcoes": {}},
                       {"id": "compras", "nome": "Ronda de compras", "sem_onde": True, "livre": False, "onde": [], "etapas": [{"id": "e1"}], "opcoes": {}}]
        self.active = {}
        for where, name, new in ((I.config, "enabled_rounds", lambda *a: True), (I.round_steps, "available_rounds", lambda *a: self.rounds),
                                 (I.round_steps, "ACTIVE_ROUNDS", self.active), (I.round_steps, "leave_round", lambda k: self.active.pop(k, None)),
                                 (I.context.TOOL_DEF, "has", lambda: True), (I.rounds, "stage_of", lambda *a: {}), (I.rounds, "valid_at", lambda *a: True),
                                 (I, "_wa_round_stage", lambda k, src, r, person: (f"{r['id']} · {r['onde']} · {r['i']}", None)), (I.time, "time", lambda: 100_000.0)):
            p = mock.patch.object(where, name, new)
            p.start()
            self.addCleanup(p.stop)
        I.WA_ROUNDS.clear()
        self.addCleanup(I.WA_ROUNDS.clear)

    def say(self, text):
        r = I.whatsapp_round(PHONE, ANA, text)
        return r and r[0]

    def going(self, i, stages=3, ago=0):
        self.active[self.k] = {"id": "casa", "onde": "Sala", "i": i, "etapas": [f"e{n}" for n in range(stages)], "opcoes": {}, "em": 100_000.0 - ago}

    def test_one_step_at_a_time(self):
        self.going(0, stages=2)
        self.assertEqual(self.say("próxima"), "casa · Sala · 1", "a última ainda é mostrada")
        self.going(2)
        self.assertEqual(self.say("voltar"), "casa · Sala · 1")

    def test_a_round_left_alone_ends_after_two_hours(self):
        self.going(0, ago=7200)
        self.assertEqual(self.say("próxima"), "casa · Sala · 1")
        self.going(0, ago=7201)
        self.assertIsNone(self.say("próxima"))
        self.assertEqual(self.active, {})

    def test_the_number_counts_the_rounds_that_are_still_there(self):
        I.WA_ROUNDS[self.k] = {"rondas": ["que-saiu", "compras", "casa"]}
        self.assertEqual(self.say("1"), "compras ·  · 0")

    def test_the_whole_name_of_the_room_comes_first(self):
        for said, room in (("sala", "Sala"), ("sala de", "Sala de jantar")):
            self.assertEqual(self.say("ronda da casa na " + said), f"casa · {room} · 0")

    def test_an_unknown_room(self):
        self.assertEqual(self.say("ronda da casa na varanda").splitlines()[0], "Ronda da casa: qual cômodo?", "pediu a ronda: pergunta onde")
        self.assertIsNone(self.say("varanda"), "a resposta não é um cômodo: é outro assunto")


class TestAttachment(unittest.TestCase):
    def setUp(self):
        self.sent, self.album, self.asked, self.kind = [], [], [], ""
        self.for_tool, self.now = True, 50_000.0
        k = I.messages.conversation_key(PHONE)
        app = {"app": "gerencia", "nome": "GerencIA"}

        def ask(app, caption, log, person, timeout=0, attachment=None):
            self.asked.append(attachment)
            return "Anotado."
        for where, name, new in ((I.messages, "record", lambda *a, **b: None), (I.messages, "last_app", lambda src: None), (I.messages, "store_conversation", lambda *a: None),
                                 (I.messages, "history_log", lambda src: []), (I.answer, "photo_for_tool", lambda *a: self.for_tool), (I.answer, "store_pending", lambda *a: None),
                                 (I, "album_merge", lambda wa, src, who, photo, caption: self.album.append(photo)), (I, "submit", lambda *a: self.sent.append(a[3])),
                                 (I.scam_check, "is_scam", lambda *a: None), (I.scam_check, "SCAM_ASKS", {k: self.now}),
                                 (I.context.APPS, "choose", lambda *a, **b: app), (I.context.APPS, "ask", ask), (I.time, "time", lambda: self.now)):
            p = mock.patch.object(where, name, new)
            p.start()
            self.addCleanup(p.stop)

    def arrive(self, **info):
        wa = mock.Mock(download=lambda media_id: (b"foto", self.kind))
        I.handle_attachment(wa, {"type": "image", "image": {"id": "f1", "mime_type": "image/jpeg; q=1", **info}}, PHONE, ANA)

    def test_the_kind_is_the_one_of_the_file(self):
        for self.kind, goal in (("image/png", "image/png"), ("", "image/jpeg")):  # sem o tipo no arquivo, o da mensagem
            expected = {"tipo": goal, "b64": f"data:{goal};base64,Zm90bw=="}
            self.for_tool = True
            self.arrive()
            self.assertEqual(self.album.pop(), {**expected, "nome": "foto"})
            self.arrive(filename="nota.jpg")
            self.assertEqual(self.album.pop()["nome"], "nota.jpg")
            self.now, self.for_tool = 99_000.0, False
            self.arrive()
            self.assertEqual(self.asked.pop(), {**expected, "nome": ""})
            self.now = 50_000.0

    def test_the_question_about_a_scam_waits_ten_minutes(self):
        self.for_tool, start = False, self.now
        for seconds, here in ((599, 1), (600, 0)):
            self.now = start + seconds
            self.arrive()
            self.assertEqual((len(self.album), len(self.asked)), (here, 1 - here), seconds)
            self.album.clear()
            self.asked.clear()

    def test_each_login_opens_only_its_modules(self):
        people = [{"id": "person.beto", "usuario": "u-beto"}, {"id": "person.ana", "usuario": "u-ana"}]
        with mock.patch.object(I.home_assistant, "ha_people", lambda: people), mock.patch.object(I.messengers, "is_telegram", lambda a: True), \
                mock.patch.object(I.access_control, "opens", lambda folder, app, login: login == "u-ana" or app != "gerencia"), \
                mock.patch.object(I.apps, "without_opening", lambda ids: closed.append(sorted(ids))):
            for who, shut in (("ana", []), ("beto", ["gerencia"])):
                closed = []
                with I.only_open_modules("tg:1", {"id": "person." + who}):
                    self.assertEqual(closed, [shut], who)


class TestNotices(unittest.TestCase):
    def setUp(self):
        self.told, self.written, self.token = [], {}, "token-inventado"
        self.c = {"resumo": True, "resumo_semana": True, "ia_on": True, "resumo_para": ["person.ana"], "resumo_hora": "07:00", "rondas": True, "ronda_prazos": {"casa": 7},
                  "ronda_aviso": True, "ronda_para": ["person.ana"], "ronda_hora": "07:00"}
        folks = [{"id": "person.ana", "celulares": ["mobile_app_ana"]}]

        def deliver(kind, text, people, were=None):
            self.told.append(kind)
            were.append(f"{kind} mobile_app_ana")
            return 1
        for where, name, new in ((N.config, "load_config", lambda: self.c), (N.config, "enabled_rounds", lambda *a: True), (N.settings, "TOKEN", self.token), (N.settings, "STATE", {}),
                                 (N.store, "read_json", lambda f: {}), (N.store, "write_file", lambda f, text: self.written.update({f: text})), (N, "deliver_summary", deliver),
                                 (N, "generate_summary", lambda kind: f"O texto: {kind}"), (N.sensors, "publish_app_sensors", lambda: None)):
            p = mock.patch.object(where, name, new)
            p.start()
            self.addCleanup(p.stop)
        self.people = mock.patch.object(N, "people_with_phone", lambda force=False: folks)

    def test_the_summary_leaves_at_the_chosen_minute(self):
        with self.people:
            self.assertIsNone(N.notify_summary(datetime(2026, 12, 26, 6, 59)))
            self.assertEqual(N.notify_summary(datetime(2026, 12, 26, 7, 0)), 1)
        self.assertEqual(self.told, ["dia"], "no sábado, só o do dia")

    def test_the_sensor_has_the_text_of_the_day_and_not_of_the_week(self):
        for day, texts in ((True, "O texto: dia"), (False, None)):
            self.c["resumo"] = day
            N.settings.STATE.clear()
            with self.people:
                N.notify_summary(datetime(2026, 12, 27, 7, 0))  # um domingo
            self.assertEqual(N.json.loads(self.written[N.SUMMARIES_FILE]).get("texto"), texts)
        self.assertEqual(self.told, ["dia", "semana", "semana"])

    def test_without_home_assistant_no_notice_of_rounds(self):
        with mock.patch.object(N.settings, "TOKEN", ""), mock.patch.object(N, "check_rounds", side_effect=AssertionError("nem confere")):
            self.assertIsNone(N.notify_rounds(datetime(2026, 12, 26, 8, 0)))

    def test_the_phones_are_kept_for_a_minute(self):
        now, reads = [1000.0], []

        def people(states, services, ask):
            reads.append(now[0])
            return [{"id": "person.ana"}]
        with mock.patch.object(N.time, "time", lambda: now[0]), mock.patch.object(N, "_phones_cache", {"t": 1000.0, "v": ["guardada"]}), \
                mock.patch.object(N.home_assistant.STATES, "read", lambda age: ([], now[0])), mock.patch.object(N.home_assistant, "ha_get", lambda p: []), \
                mock.patch.object(N.notices, "people_list", people):
            now[0] = 1059.0
            self.assertEqual(N.people_with_phone(), ["guardada"])
            now[0] = 1060.0
            self.assertEqual(N.people_with_phone(), [{"id": "person.ana"}])
            self.assertEqual(reads, [1060.0])
            N.people_with_phone(True)
            self.assertEqual(reads, [1060.0, 1060.0], "pedindo de novo, nem a de agora vale")


class TestSoldItem(unittest.TestCase):
    def sale(self, **k):
        return V.Sale(mock.Mock(), lambda *a: None, today=lambda: date(2027, 1, 20), **k)

    def test_which_text_is_of_the_item(self):
        self.assertEqual(V.words("Sofá bom da Ana, de 2 m"), ["sofa", "bom", "ana"])
        for name, text, same in (("Sofá retrátil", "Limpar o sofá", True), ("Gás encanado", "Trocar o gás", False), ("Kit chave fenda", "Afiar a chave de fenda", True),
                                 ("Kit chave fenda", "Achar a chave", False)):
            self.assertEqual(V.similar(name, text), same, f"{name} / {text}")

    def test_only_a_car_leaves_the_list_of_kilometres(self):
        sale = self.sale()
        with mock.patch.object(sale, "_json", lambda *a: {}):
            for car, says in ((True, ["Solaris"]), (False, [])):
                p = {"id": "i1", "nome": "Solaris", "carro": car, "carros": ["Solaris"]}
                self.assertEqual([x["nome"] for x in sale._cronologia({"tem": {"anotar_quilometros": {"tirar_carro": {}}}}, p)], says)

    def test_the_fixed_bills_that_still_come(self):
        sale = self.sale()
        fixed = [{"id": x[0], "descricao": "Seguro do sofá", "valor": 10, "repete": "mensal", "desde": x[1], "ate": x[2]} for x in (
            ("começou agora", "2027-01", ""), ("começa depois", "2027-02", ""), ("acaba no mês que vem", "2026-01", "2027-02"), ("acaba agora", "2026-01", "2027-01"))]
        with mock.patch.object(sale, "_json", lambda *a: {"fixos": ["estragado", {"descricao": "Sofá sem id"}, *fixed]}):
            r = sale._gerencia({}, {"id": "i1", "nome": "Sofá", "carro": False, "carros": []})
        self.assertEqual([x["id"].split("|")[2] for x in r], ["começou agora", "acaba no mês que vem"])

    def test_the_cars_of_the_request(self):
        self.assertEqual(V.Sale._request({"id": "i1", "nome": "Carro", "carros": [7, "  ", "Solaris"]})["carros"], ["Solaris"])

    def test_the_last_second_still_counts(self):
        for late, did in ((0, 1), (1, 0)):
            clock = iter([100, 100 + V.DUE_DATE + late])
            sale = self.sale(now=lambda clock=clock: next(clock))
            with mock.patch.object(sale, "_app", lambda which: {"app": which}), mock.patch.object(sale, "_use", lambda *a: "Apagada."):
                done, failures = sale._make([{"tipo": "tarefa", "id": "t1", "nome": "Limpar o sofá"}], True)
            self.assertEqual((len(done), len(failures)), (did, 1 - did))

    def test_what_comes_back_has_a_limit_of_letters(self):
        sale = self.sale()
        with mock.patch.object(sale, "_make", lambda items, stop: (items, [])):
            self.assertEqual(sale.go_back({"feitos": [{"tipo": "tarefa", "volta": "x" * n} for n in (1, 300, 301)]})["voltaram"], 2)


if __name__ == "__main__":
    unittest.main()
