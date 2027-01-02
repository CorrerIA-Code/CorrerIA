"""As frases, o que se guarda, a volta de minuto em minuto (chegou, ainda não chegou, já estava lá), o descanso do feriado e das férias, quem pode
mudar e o aviso a quem é acompanhado. Tudo inventado: Ana, Beto, Davi e a Escola."""
import json
import os
import unittest
import urllib.error
from datetime import datetime, timedelta, timezone
import unittest.mock as mock

from tests.base import FakeApp, says_who_manages
from tests.test_rounds import Base, S
from tests.test_last_one_out import est

C = S.arrival_rules
BRT = timezone(timedelta(hours=-3))
MONDAY = datetime(2026, 11, 2, 12, 40, tzinfo=BRT)
DAVI = {"id": "aaaa0001", "pessoa": "person.davi", "lugar": "zone.home", "ate": "12:40", "dias": [0, 1, 2, 3, 4], "para": ["person.ana"], "descansa": True}
TRACKER = ["device_tracker.celular_davi"]


def h(time, day=2):
    a, b = map(int, time.split(":"))
    return datetime(2026, 11, day, a, b, tzinfo=BRT)


def home(where="not_home", since="07:05", trackers=TRACKER, at_school=()):
    return {"gente": [["person.ana", "Ana", "home", h("06:00").timestamp(), ["device_tracker.celular_ana"]], ["person.davi", "Davi", where, h(since).timestamp(), trackers],
                      ["person.carla", "Carla", "unknown", 0, []]],
            "lugares": [["zone.home", "Casa", ["person.ana"]], ["zone.escola", "Escola", list(at_school)]]}


class TheRules(unittest.TestCase):
    def test_o_que_se_guarda(self):
        x = C.single({**DAVI, "id": "", "dias": [4, 0, 0, 9, True], "para": ["person.davi", "person.ana", "person.ana", 3], "a_mais": 1})
        self.assertRegex(x["id"], r"^[0-9a-f]{8}$")
        self.assertEqual({k: x[k] for k in x if k != "id"}, {"pessoa": "person.davi", "lugar": "zone.home", "ate": "12:40", "dias": [0, 4], "para": ["person.ana"], "descansa": True})
        for bad, error in (({"pessoa": "davi"}, "Escolha a pessoa."), ({"lugar": ""}, "Escolha o lugar."), ({"ate": "24:00"}, "Escreva até que horas, como 12:40."), ({"dias": []}, "Escolha ao menos um dia."),
                           ({"dias": "x"}, "Escolha ao menos um dia."), ({"para": ["person.davi"]}, "Escolha quem recebe o aviso."), ({"para": None}, "Escolha quem recebe o aviso.")):
            with self.assertRaisesRegex(ValueError, error):
                C.single({**DAVI, **bad})
        self.assertEqual(C.clean([DAVI, {"x": 1}, None]), [DAVI])
        self.assertEqual(C.clean("x"), [])

    def test_as_frases(self):
        self.assertEqual([C.days(d) for d in ([0, 1, 2, 3, 4], [5, 6], [0, 2, 4], [1], list(range(7)))], ["de segunda a sexta", "sábado e domingo", "segunda, quarta e sexta", "terça", "todos os dias"])
        self.assertEqual(C.arrived("Davi", "Em casa", "12:22"), ("🏠 Davi chegou", "Em casa, às 12:22."))
        cel = lambda t, b=None: {"noticia": t, "bateria": b}  # noqa: E731
        says = lambda where, c: C.was_delayed("Davi", "Em casa", DAVI, where, c, MONDAY)[1]  # noqa: E731
        self.assertEqual(C.was_delayed("Davi", "Em casa", DAVI, "", cel(None), MONDAY), ("🕒 Davi ainda não chegou", "Em casa, até 12:40. O celular não manda a localização."))
        self.assertEqual(says("Escola", cel(h("12:37"))), "Em casa, até 12:40. Agora: Escola. O celular deu notícia há 3 minutos.")
        self.assertEqual(says("", cel(h("12:40"), 60)), "Em casa, até 12:40. O celular deu notícia agora.")
        self.assertEqual(says("", cel(h("10:05"), 4)), "Em casa, até 12:40. O celular está sem notícia há 2 horas e 35 minutos. A bateria estava em 4%.")
        self.assertEqual(C.followed(DAVI, "Em casa", "Ana"), ("🏠 Sua chegada avisa", "Ana recebe um aviso quando você chegar em casa: de segunda a sexta, até 12:40."))
        self.assertEqual(C.followed({**DAVI, "lugar": "zone.escola", "para": ["person.ana", "person.beto"]}, "Escola", "Ana e Beto")[1],
                         "Ana e Beto recebem um aviso quando você chegar a este lugar: Escola, de segunda a sexta, até 12:40.")

    def test_onde_a_pessoa_esta(self):
        g = lambda *a, **k: C.folks(json.dumps(home(*a, **k)))  # noqa: E731
        school = {**DAVI, "lugar": "zone.escola"}
        self.assertEqual([C.this_one(DAVI, g(o)) for o in ("home", "not_home", "Escola", "unknown")], [True, False, False, None])
        self.assertEqual([C.this_one(school, x) for x in (g("Escola"), g("home"), g("not_home", at_school=["person.davi"]))], [True, False, True])
        self.assertIsNone(C.this_one({**DAVI, "pessoa": "person.x"}, g()))
        says = lambda x, gg: C.situation(x, gg, MONDAY)  # noqa: E731
        self.assertEqual(says(DAVI, g("home", "12:22")), {"tem": True, "texto": "Em casa agora, desde 12:22"})
        self.assertEqual([says(DAVI, g(o))["texto"] for o in ("not_home", "Escola", "unknown")], ["Fora agora", "Agora: Escola", "Sem notícia agora"])
        self.assertEqual(says(school, g("home"))["texto"], "Agora: em casa")
        self.assertEqual(says({**DAVI, "pessoa": "person.carla"}, g()), {"tem": False, "texto": "Sem localização"})
        for bad in ("", "[]", None, '{"gente": [[1]], "lugares": []}'):
            self.assertIsNone(C.folks(bad))

    def test_a_ultima_noticia_do_celular(self):
        def s(eid, state, when, field="last_updated"):
            return {**est(eid, state), field: when}
        est_ = [s("device_tracker.celular_davi", "not_home", "2026-11-02T15:00:00+00:00"), s("sensor.celular_davi_battery_level", "14", "2026-11-02T15:20:00Z", "last_reported"),
                s("sensor.celular_davi_steps", "9", "ruim"), s("sensor.celular_ana_battery_level", "80", "2026-11-02T15:39:00Z")]
        self.assertEqual(C.phone(TRACKER, est_, MONDAY), {"noticia": h("12:20"), "bateria": 14})
        self.assertEqual(C.phone([], est_, MONDAY), {"noticia": None, "bateria": None})

    def test_o_celular_de_nome_parecido(self):
        s = lambda eid, state, when: {**est(eid, state), "last_updated": f"2026-11-02T{when}:00+00:00"}  # noqa: E731
        both = [s("device_tracker.iphone", "not_home", "15:00"), s("sensor.iphone_battery_level", "9", "15:10"),
                s("device_tracker.iphone_2", "home", "15:35"), s("sensor.iphone_2_battery_level", "88", "15:38")]
        self.assertEqual(C.phone(["device_tracker.iphone"], both, MONDAY), {"noticia": h("12:10"), "bateria": 9}, "o «iphone_2» é de outra pessoa")
        self.assertEqual(C.phone(["device_tracker.iphone_2"], both, MONDAY), {"noticia": h("12:38"), "bateria": 88})
        self.assertEqual(C.phone(["device_tracker.iphone", "device_tracker.iphone_2"], both, MONDAY)["noticia"], h("12:38"), "os dois são dela")

    def test_o_dia_sem_aula(self):
        ev = lambda t, **k: {"titulo": t, "dia_todo": True, "de": "Davi", **k}  # noqa: E731
        yes = [ev("Férias da escola"), ev("Recesso", de="casa"), ev("Sem aula"), ev("Não tem aula")]
        no = [ev("Férias", de="Beto"), ev("Férias", dia_todo=False), ev("Aula de férias", modelo="rotina"), ev("Prova de matemática"), "x"]
        self.assertEqual([C.rest_break([e], "davi") for e in yes + no], [True] * 4 + [False] * 5)


class TheReturn(unittest.TestCase):
    def setUp(self):
        self.mem, self.sent_posts, self.xs, self.home, self.is_accepted, self.leeway, self.questions = {}, [], [dict(DAVI)], home(), True, False, 0
        self.states = [{**est("device_tracker.celular_davi", "not_home"), "last_updated": h("12:35").isoformat()}]
        self.c = C.Arrivals("x", lambda: self.xs, lambda _: json.loads(json.dumps(self.mem)), self.stashes, lambda: json.dumps(self.home), lambda: self.states, self.send, self.rests, lambda *a: None)

    def stashes(self, _, txt):
        self.mem = json.loads(txt)

    def send(self, x, title, text):
        if self.is_accepted:
            self.sent_posts.append((title, text))
        return int(self.is_accepted)

    def rests(self, name, day):
        self.questions += 1
        return self.leeway

    def goes(self, *hour_list, day=2):
        for x in hour_list:
            self.c.back(h(x, day))
        sent_posts, self.sent_posts = self.sent_posts, []
        return sent_posts

    def test_chegou_na_hora(self):
        self.assertEqual(self.goes("08:39"), [])
        self.assertEqual(self.mem, {}, "antes das 4 horas, nada se olha")
        self.assertEqual(self.goes("08:40", "12:00", "12:21"), [])
        self.home = home("home", "12:22")
        self.assertEqual(self.goes("12:23"), [("🏠 Davi chegou", "Em casa, às 12:22.")])
        self.home = home("not_home", "12:30")
        self.assertEqual(self.goes("12:31", "12:41", "13:00"), [], "uma chegada por dia")
        self.home = home("home", "13:05")
        self.assertEqual(self.goes("13:06"), [])
        self.assertEqual(self.questions, 1, "a agenda, uma vez por dia")
        self.home = home()
        self.assertEqual(self.goes("12:00", "12:40", day=3)[0][0], "🕒 Davi ainda não chegou", "no outro dia, tudo de novo")
        self.assertEqual(self.goes("12:00", "12:40", day=7), [], "sábado não conta")

    def test_a_hora_da_madrugada(self):
        self.xs[0]["ate"] = "01:00"
        self.assertEqual(self.goes("20:59"), [])
        self.assertEqual((self.goes("21:00", "23:10"), self.mem["aaaa0001"]["dia"]), ([], "2026-11-02"), "a madrugada conta como parte da noite escolhida")
        self.home = home("home", "23:20")
        self.assertEqual(self.goes("23:21"), [("🏠 Davi chegou", "Em casa, às 23:20.")])
        self.assertEqual(self.goes("00:30", "01:00", "01:10", day=3), [], "uma vez só")
        self.mem, self.home = {}, home()
        self.goes("23:00")
        self.assertEqual(self.goes("01:00", day=3)[0][0], "🕒 Davi ainda não chegou")

    def test_madrugada_conta_na_noite_escolhida(self):
        rest_days = []
        self.c.rests = lambda name, day: rest_days.append(day) or self.leeway
        self.xs[0] = {**DAVI, "ate": "01:00", "dias": [4]}  # só sexta (2026-11-06)
        # noite de quinta para madrugada de sexta não conta
        self.assertEqual(self.goes("22:00", day=5), [])
        self.assertEqual(self.goes("00:30", "01:00", day=6), [], "madrugada de sexta é da noite de quinta")
        self.assertEqual(self.mem, {})
        # noite de sexta para madrugada de sábado conta
        self.assertEqual(self.goes("22:00", day=6), [])
        self.assertEqual(self.goes("01:00", day=7)[0][0], "🕒 Davi ainda não chegou")
        self.assertEqual(rest_days, ["2026-11-06"], "o descanso confere a sexta escolhida")
        # feriado na sexta faz a madrugada de sábado descansar
        self.mem, self.home, self.leeway = {}, home(), True
        self.assertEqual(self.goes("22:00", day=6), [])
        self.assertEqual(self.goes("01:00", day=7), [])

    def test_ainda_nao_chegou(self):
        self.home = home("Escola")
        self.assertEqual(self.goes("12:39"), [])
        self.assertEqual(self.goes("12:40"), [("🕒 Davi ainda não chegou", "Em casa, até 12:40. Agora: Escola. O celular deu notícia há 5 minutos.")])
        self.assertEqual(self.goes("12:41", "13:30"), [], "uma vez só")
        self.home = home("home", "13:41")
        self.assertEqual(self.goes("13:42"), [("🏠 Davi chegou", "Em casa, às 13:41.")], "e a chegada, mesmo atrasada")
        self.assertEqual(self.goes("13:43"), [])

    def test_ja_estava_la(self):
        self.home = home("home", "06:00")
        self.assertEqual(self.goes("09:00", "12:39", "12:40", "13:00"), [], "não saiu: nada a dizer")
        self.assertTrue(self.mem["aaaa0001"]["fim"])

    def test_a_hora_que_nao_cabe(self):
        self.goes("12:00")
        self.home = home("home", "06:00")  # o Home Assistant devolveu a hora de antes
        self.assertEqual(self.goes("12:10"), [("🏠 Davi chegou", "Em casa, às 12:10.")])

    def test_sem_noticia(self):
        self.home = home("unknown")
        self.assertEqual(self.goes("12:40", "12:44"), [], "o Home Assistant pode estar reiniciando")
        self.states = []
        self.assertEqual(self.goes("12:45"), [("🕒 Davi ainda não chegou", "Em casa, até 12:40. O celular não manda a localização.")])

    def test_o_aviso_que_nao_foi(self):
        self.is_accepted = False
        self.assertEqual(self.goes("12:39", "12:40"), [])
        self.is_accepted = True
        self.assertEqual(len(self.goes("12:41")), 1, "tenta de novo")
        self.home, self.is_accepted = home("home", "12:50"), False
        self.assertEqual(self.goes("12:51"), [])
        self.is_accepted = True
        self.assertEqual(self.goes("12:52"), [("🏠 Davi chegou", "Em casa, às 12:50.")], "com a hora de verdade")
        self.assertEqual(self.goes("12:53"), [])
        self.mem, self.home, self.is_accepted = {}, home(), False
        self.goes("12:39", "13:11")
        self.is_accepted = True
        self.assertEqual(self.goes("13:12"), [], "meia hora depois, desiste")

    def test_a_chegada_que_nao_foi_dita_tenta_por_meia_hora(self):
        for back, said in (("12:50", 1), ("12:52", 0)):  # chegou às 12:21: até 12:50, ainda vale; às 12:51, desiste
            self.mem, self.home, self.is_accepted = {}, home(), True
            self.goes("12:20")
            self.home, self.is_accepted = home("home", "12:21"), False
            self.assertEqual(self.goes("12:22", "12:49", *(["12:51"] if not said else [])), [])
            self.is_accepted = True
            self.assertEqual(self.goes(back), [("🏠 Davi chegou", "Em casa, às 12:21.")] * said, back)

    def test_o_descanso(self):
        self.leeway = None
        self.goes("12:00", "12:01", "12:04")
        self.assertEqual(self.questions, 1, "sem resposta, pergunta de novo em 5 minutos")
        self.leeway = True
        self.goes("12:05")
        self.assertEqual((self.questions, self.goes("12:40", "13:00")), (2, []), "feriado")
        self.mem, self.leeway = {}, None
        self.assertEqual(len(self.goes("12:40")), 1, "sem a resposta do CronologIA, avisa")
        self.mem, self.xs[0]["descansa"], self.leeway = {}, False, True
        self.assertEqual(len(self.goes("12:40")), 1, "sem a escolha, feriado é dia comum")

    def test_de_noite_e_o_que_mudou(self):
        self.xs[0]["ate"] = "23:30"
        self.assertEqual(self.goes("23:00", "23:30")[0][0], "🕒 Davi ainda não chegou")
        self.home["gente"][1][2:4] = ["home", h("00:20", 3).timestamp()]
        self.assertEqual(self.goes("00:21", day=3), [("🏠 Davi chegou", "Em casa, às 00:20.")], "depois da meia-noite, ainda é a de ontem")
        self.home = home()
        self.xs[0]["ate"] = "23:45"
        self.assertEqual(self.goes("23:45")[0][0], "🕒 Davi ainda não chegou", "mudou a hora: a conta recomeça")
        self.xs = []
        self.assertEqual(self.c.back(h("23:46")), 0)

    def test_o_que_nao_responde(self):
        self.xs.append({**DAVI, "id": "aaaa0002", "lugar": "zone.sumiu"})
        self.assertEqual(len(self.goes("12:40")), 1, "o lugar que saiu do Home Assistant não segura os outros")
        self.mem, self.home = {}, None
        self.assertEqual(self.goes("12:40"), [])
        self.home, self.states = home(), None  # uma falha no meio
        self.assertEqual(self.goes("12:40"), [])
        with self.c.lock:
            self.assertEqual(self.c.back(h("12:41")), 0, "uma volta por vez")


class InServer(Base):
    FOLKS = [{"id": "person.ana", "nome": "Ana", "usuario": "u-ana", "celulares": ["mobile_app_ana"]}, {"id": "person.davi", "nome": "Davi", "usuario": "u-davi", "celulares": ["mobile_app_davi"]}]

    def setUp(self):
        super().setUp()
        self.sent_posts, self.home = [], home("home", "12:22")
        self.addCleanup(lambda: os.path.exists(S.ARRIVALS.file) and os.remove(S.ARRIVALS.file))
        self.thread = mock.Mock(side_effect=lambda target, args=(), daemon=True: mock.Mock(start=lambda: target(*args)))
        for where, name, v in ((S, "TOKEN", "t"), (S, "people_with_phone", lambda force=False: self.FOLKS), (S, "shortcut", lambda: "/app/abc"), (S, "ha_get", lambda c, *a: []),
                              (S, "ha_post", lambda c, body, timeout=0: self.sent_posts.append((c.rsplit("/", 1)[1], body["title"], body["message"], body["data"]["tag"])) or {}),
                              (S, "ha_text", lambda c, body, timeout=0: json.dumps(self.home))):
            p = mock.patch.object(where, name, v)
            p.start()
            self.addCleanup(p.stop)
        says_who_manages(self, S)

    def change(self, route, body):
        with mock.patch.object(S.threading, "Thread", self.thread):
            return S.arrivals_post("/api/chegadas/" + route, body)

    def test_salvar_mudar_e_apagar(self):
        c = S.load_config()
        self.assertEqual((c["chegada_on"], c["chegadas"]), (False, []), "de início, desligado")
        st, r = self.j("/api/chegadas/salvar", {**DAVI, "id": ""})
        self.assertEqual((st, r["on"], r["agenda"], len(r["lista"])), (200, False, False, 1))
        self.assertEqual(self.sent_posts, [], "com a chave desligada, ninguém recebe nada")
        x = r["lista"][0]
        self.assertEqual({k: x[k] for k in ("nome", "onde", "quando", "recebe")}, {"nome": "Davi", "onde": "Em casa", "quando": "Até 12:40, de segunda a sexta", "recebe": ["Ana"]})
        self.assertEqual([(p["nome"], p["tem"]) for p in r["pessoas"]], [("Ana", True), ("Carla", False), ("Davi", True)])
        self.assertEqual([z["nome"] for z in r["lugares"]], ["Em casa", "Escola"])
        self.change("ligar", {"on": True})
        self.assertEqual(self.sent_posts.pop(), ("mobile_app_davi", "CorrerIA · 🏠 Sua chegada avisa", "Ana recebe um aviso quando você chegar em casa: de segunda a sexta, até 12:40.", f"correria-chegada-{x['id']}-sabe"))
        stored = S.load_config()["chegadas"][0]
        self.change("salvar", stored)
        self.assertEqual(self.sent_posts, [], "salvar sem mudar não avisa de novo")
        self.change("salvar", {**stored, "ate": "13:00"})
        self.assertIn("até 13:00", self.sent_posts.pop()[2])
        self.change("salvar", {**stored, "ate": "13:00", "para": ["person.ana", "person.carla"]})
        self.assertIn("Ana e Carla recebem um aviso quando você chegar", self.sent_posts.pop()[2], "quem é acompanhado sabe quem vê")
        self.assertEqual(self.j("/api/chegadas")[1]["lista"][0]["ate"], "13:00")
        self.assertEqual(self.j("/api/chegadas/salvar", {**DAVI, "dias": []}), (400, {"erro": "Escolha ao menos um dia."}))
        self.assertEqual(self.j("/api/chegadas/apagar", {"id": x["id"]})[1]["lista"], [])
        self.assertEqual(self.j("/api/chegadas/nada", {})[0], 404)
        S.write_config(dict(S.load_config(), chegadas=[{**DAVI, "id": f"{n:08x}"} for n in range(4)]))
        self.change("salvar", {**DAVI, "id": "00000001", "ate": "14:00"})
        self.assertEqual([(x["id"][-1], x["ate"]) for x in S.load_config()["chegadas"]], [("0", "12:40"), ("1", "14:00"), ("2", "12:40"), ("3", "12:40")], "mudar uma não mexe nas outras")
        self.change("apagar", {"id": "00000002"})
        self.assertEqual([x["id"][-1] for x in S.load_config()["chegadas"]], ["0", "1", "3"])
        S.write_config(dict(S.load_config(), chegadas=[{**DAVI, "id": f"{n:08x}"} for n in range(25)]))
        self.assertEqual(len(S.load_config()["chegadas"]), 25)
        self.assertEqual(len(self.j("/api/chegadas/salvar", {**DAVI, "id": ""})[1]["lista"]), 26, "quantas a casa quiser")

    def test_so_quem_administra_muda(self):
        self.HDR = {"X-Remote-User-Id": "u-beto", "X-Remote-User-Display-Name": "Beto Exemplo"}
        for route, body in (("ligar", {"on": True}), ("salvar", DAVI), ("apagar", {"id": "x"})):
            st, r = self.j("/api/chegadas/" + route, body)
            self.assertEqual((st, r["erro"]), (403, "Só quem administra escolhe quem é acompanhado."))
        self.assertEqual(self.j("/api/chegadas")[0], 200, "mas todos veem")
        S.save_config({"chegada_on": True, "chegadas": [DAVI]})
        self.assertEqual((S.load_config()["chegada_on"], S.load_config()["chegadas"]), (False, []), "nem pelas opções")
        self.assertIs(json.loads(S.options_text())["aviso_chegou_em_casa"], False)

    def test_o_home_assistant_que_nao_responde(self):
        self.home = None
        outside = {"erro": "O Home Assistant não respondeu. Espere um pouco e tente de novo."}
        self.assertEqual(self.j("/api/chegadas"), (502, outside))
        with mock.patch.object(S, "ha_text", side_effect=OSError("fora")):
            self.assertEqual(self.j("/api/chegadas"), (502, outside))
            S._tell_watched_person([DAVI])  # não derruba o Salvar
            st, r = self.j("/api/chegadas/salvar", DAVI)
            self.assertEqual((st, r["lista"][0]["nome"], r["lista"][0]["onde"], r["pessoas"]), (200, "Davi", "Em casa", []), "gravou: a resposta não é um erro")
        with mock.patch.object(S, "TOKEN", ""):
            with mock.patch.object(S, "DEV", False):
                self.assertEqual(S.arrivals_screen()["pessoas"], [])
            with mock.patch.object(S, "DEV", True):
                self.assertEqual([p["nome"] for p in S.arrivals_screen()["pessoas"]], ["Ana", "Beto", "Davi"])

    def test_testar_no_meu_celular(self):
        S.write_config(dict(S.load_config(), chegadas=[DAVI]))
        self.home = home("Escola")
        self.assertEqual(self.j("/api/chegadas/testar", {}), (200, {"ok": True, "celulares": 1}))
        self.assertEqual(self.sent_posts.pop()[:3], ("mobile_app_ana", "CorrerIA · 🏠 Chegou em casa", "Davi: agora: Escola."))
        with mock.patch.object(S, "send_notice", lambda *a, **k: 0):
            self.assertEqual(self.j("/api/chegadas/testar", {}), (400, {"erro": "O Home Assistant não aceitou o aviso."}))

    def test_a_volta_de_verdade(self):
        S.write_config(dict(S.load_config(), chegada_on=True, chegadas=[DAVI]))
        self.home = home()
        S.ARRIVALS.back(h("12:00"))
        self.home = home("home", "12:22")
        S.ARRIVALS.back(h("12:23"))
        self.assertEqual(self.sent_posts, [("mobile_app_ana", "CorrerIA · 🏠 Davi chegou", "Em casa, às 12:22.", "correria-chegada-aaaa0001")])
        self.assertTrue(S.read_json(S.ARRIVALS.file)["aaaa0001"]["fim"])

    def test_o_descanso_pela_agenda(self):
        self.assertIs(S._rests_today("Davi", "2026-11-02"), False, "sem o CronologIA")
        a = FakeApp("CronologIA", [{"nome": "agenda", "titulo": "Agenda", "descricao": "A agenda", "entrada": {"type": "object"}, "grava": False, "apaga": False}])
        self.addCleanup(a.close)
        a.publish(S.SHARE_DIR, "cronologia")
        datum = {"resumo": {}, "agenda": {"eventos": []}, "feriados": "Nenhum feriado nacional nesse período."}

        def use(app, name, args, *r, **k):
            v = datum[name]
            if isinstance(v, Exception):
                raise v
            return v if isinstance(v, str) else json.dumps(v)
        with mock.patch.object(S.APPS, "use", use):
            says = lambda: S._rests_today("Davi", "2026-11-02")  # noqa: E731
            self.assertIs(says(), False)
            datum["feriados"] = "2026-11-02 (segunda): Finados"
            self.assertIs(says(), True)
            datum["feriados"] = S.apps.ToolError("Os feriados estão desligados no CronologIA")
            self.assertIs(says(), False)
            datum["feriados"] = OSError("fora")
            self.assertIsNone(says())
            datum["agenda"] = {"eventos": [{"titulo": "Recesso da escola", "dia_todo": True, "de": "Davi"}]}
            self.assertIs(says(), True)
            datum.update(agenda={"eventos": []}, feriados="Nenhum feriado nacional nesse período.")
            for src, until, rests in (("2026-10-30", "2026-11-05", True), ("2026-11-02", "2026-11-02", True), ("2026-11-03", "2026-11-05", False), ("2026-10-20", "2026-11-01", False), ("2026-10-30", None, False)):
                datum["resumo"] = {"ferias": {"de": src, "ate": until}}
                self.assertIs(says(), rests, (src, until))
            datum["resumo"] = OSError("fora")
            self.assertIsNone(says())


del Base


class OnOwnSite(unittest.TestCase):
    """O site do CorrerIA não responde a modelos; as pessoas e os lugares saem dos estados."""
    STATES = [{"entity_id": "person.ana", "state": "home", "last_changed": "2026-11-02T10:05:00+00:00", "attributes": {"friendly_name": "Ana", "device_trackers": ["device_tracker.site_a1"]}},
               {"entity_id": "person.davi", "state": "Escola", "last_changed": None, "attributes": {"friendly_name": "Davi"}},
               {"entity_id": "zone.home", "state": "1", "attributes": {"friendly_name": "Casa", "persons": ["person.ana"]}},
               {"entity_id": "zone.site_escola", "state": "1", "attributes": {"friendly_name": "Escola"}}, {"entity_id": "light.sala", "state": "on"}]

    def refusal(self, code):
        return mock.patch.object(S, "ha_text", side_effect=urllib.error.HTTPError("http://supervisor/core/api/template", code, "x", {}, None))

    def test_o_mesmo_do_modelo(self):
        with self.refusal(404), mock.patch.object(S, "ha_get", lambda c: self.STATES):
            g = C.folks(S.by_model(C.MODEL, C.of_states))
            self.assertEqual(g["pessoas"]["person.ana"], {"nome": "Ana", "onde": "home", "desde": h("07:05").timestamp(), "celulares": ["device_tracker.site_a1"]})
            self.assertEqual(g["pessoas"]["person.davi"]["desde"], 0)
            self.assertEqual(g["lugares"], {"zone.home": {"nome": "Em casa", "tem": ["person.ana"]}, "zone.site_escola": {"nome": "Escola", "tem": []}})
            self.assertEqual(S.last_one_out.who(S.by_model(S.last_one_out.FOLKS, S.last_one_out.of_states)), {"em": ["Ana"], "fora": [], "mudas": [], "sem": ["Davi"]})

    def test_o_home_assistant_que_responde_ou_falha_continua_igual(self):
        with mock.patch.object(S, "ha_text", lambda c, body: body["template"]):
            self.assertEqual(S.by_model("oi", None), "oi")
        with self.refusal(502), self.assertRaises(urllib.error.HTTPError):
            S.by_model("oi", None)


if __name__ == "__main__":
    unittest.main()
