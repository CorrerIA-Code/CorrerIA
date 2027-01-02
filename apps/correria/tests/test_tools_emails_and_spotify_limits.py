"""Os limites da lista de ferramentas dos módulos, dos e-mails do governo e da conta do Spotify: o que depende da IA, quem recebe cada aviso e o
segundo em que um acesso vence. Contas, e-mails e pessoas inventados."""
import io
import json
import os
import threading
import unittest
import unittest.mock as mock
import urllib.error
import urllib.parse
from types import SimpleNamespace

from tests.base import import_server, temp_folder
import_server()
from ai import tools_correria as T  # noqa: E402
from integrations import spotify_account as P  # noqa: E402
from services import government_emails as G  # noqa: E402

NOW = 1_800_000_000.0
ANA = {"id": "person.ana", "nome": "Ana"}


class TestTools(unittest.TestCase):
    def setUp(self):
        self.list, self.log, self.asked = [self.app("gerencia"), self.app("economia")], [], []
        self.answer = lambda app: {"ferramentas": [], "instrucoes": ""}
        apps = SimpleNamespace(item_list=lambda: self.list, tools=lambda app: self.answer(app), kept=lambda app: None, feature=lambda *a: None,
                               ask=lambda app, text, log, person, channel: self.asked.append((text, person)) or "Sobram R$ 100,00.",
                               use=lambda app, name, args, person, client, **k: f"li {len(k.get('attachments', []))}")
        self.t = T.Tools(apps, lambda *a: self.log.append(str(a[1])))

    def app(self, name, **more):
        return {"app": name, "nome": name.title(), "ferramentas": "/x", "rota": "", "assunto": "", **more}

    def test_what_needs_the_ai(self):
        for name, needs in (("ler_arquivo", "memoria.ia"), (T.ASK, "memoria.ia"), ("outra", "")):
            self.assertEqual(T.only_with({"app": "memoria"}, {"nome": name}), needs)
        self.assertEqual(T.only_with({"app": "memoria"}, {"nome": "outra", "so_com": "fotos"}), "memoria.fotos")

    def test_who_manages(self):
        self.assertTrue(T.Tools(None, None, admin=lambda: True).admin())
        self.assertFalse(T.Tools(None, None).admin())

    def test_two_modules_are_read_together(self):
        together = threading.Barrier(2)

        def answer(app):
            together.wait(5)  # um de cada vez, o primeiro esperaria à toa
            return {"ferramentas": []}
        self.answer = answer
        self.assertEqual([app["app"] for app, _ in self.t._read_items()], ["gerencia", "economia"])

    def test_a_failure_is_noted_once(self):
        said = ["fora do ar"]

        def answer(app):
            raise T.A.AppError(said[0])
        self.list, self.answer = self.list[:1], answer
        for said[0] in ("fora do ar", "fora do ar", "recusou a chave"):
            self.t.every_one()
        self.assertEqual(self.log, ["fora do ar", "recusou a chave"])

    def test_a_module_that_only_answers_questions(self):
        for subject, says in (("as compras", "(as compras)"), ("", "(um módulo do CorrerIA)")):
            self.list = [self.app("economia", ferramentas="", rota="/perguntar", assunto=subject)]
            self.answer = lambda app: None
            self.assertIn(says, self.t.every_one()[0]["descricao"])

    def test_a_decision_crosses_two_modules(self):
        ids = {"gerencia": "gerencia_resumo", "economia": "economia_historico_precos"}
        for names, crosses in ((("gerencia", "economia"), True), (("gerencia",), False)):
            with mock.patch.object(self.t, "every_one", lambda names=names: [{"id": ids[n]} for n in names]):
                self.assertEqual(bool(self.t.cross_match()), crosses, names)

    def test_who_asks_the_module(self):
        f = {"id": "gerencia_perguntar", "nome": T.ASK, "app": self.list[0], "entrada": {"type": "object", "properties": {"pergunta": {"type": "string"}}}, "grava": False, "apaga": False}
        for person, goes in ((ANA, ANA), (None, {})):
            self.assertEqual(self.t.use(f, {"pergunta": "Quanto sobra?"}, person, "Conversa"), ("Sobram R$ 100,00.", False))
            self.assertEqual(self.asked.pop(), ("Quanto sobra?", goes))

    def test_six_files_fit_in_a_call(self):
        f = {"nome": "ler_notas", "app": self.list[0], "grava": False}
        for how_many, says in ((6, "li 6"), (7, "Arquivos 1 a 6 de 7:\nli 6\n\nArquivos 7 a 7 de 7:\nli 1")):
            self.assertEqual(self.t._with_files(f, {}, ANA, "Conversa", ["x"] * how_many), says)

    def test_what_an_ai_from_outside_sees(self):
        every = [{"id": "a", "app": {"app": "memoria"}}, {"id": "b", "app": {"app": "fora", "mcp": True}}, {"id": "c", "app": {"app": "memoria"}, "so_conversa": True}]
        self.assertEqual([f["id"] for f in T.LocalOnly(SimpleNamespace(every_one=lambda: every)).every_one()], ["a"])


class TestGovernmentEmails(unittest.TestCase):
    def setUp(self):
        self.c = {"ia_on": True, "ia_entidade": "", "gemini_chave": "k", "gemini_modelo": "m"}
        self.emails = SimpleNamespace(now=lambda: NOW, choices=lambda: {"recebe": ["person.ana", "person.beto", "person.caio"]})
        for where, name, new in ((G.config, "load_config", lambda: self.c), (G.context, "EMAILS", self.emails)):
            p = mock.patch.object(where, name, new)
            p.start()
            self.addCleanup(p.stop)

    def test_what_is_missing_for_the_calendar(self):
        for ai, app, missing in ((True, "cronologia", ""), (True, "memoria", "cronologia"), (False, "cronologia", "ia")):
            self.c["ia_on"] = ai
            with mock.patch.object(G.context.APPS, "item_list", lambda app=app: [{"app": app}]):
                self.assertEqual(G.calendar_missing(), missing)

    def test_how_long_the_ai_took(self):
        took = []
        for who in ("gemini", "ha"):
            clock = iter([NOW, NOW + 3])
            with mock.patch.object(G, "time", SimpleNamespace(time=lambda clock=clock: next(clock))), mock.patch.object(G.settings, "TOKEN", "t"), \
                    mock.patch.object(G.home_assistant, "ha_ais", lambda: ["x"]), mock.patch.object(G.home_assistant, "ai_name", lambda c: "IA da casa"), \
                    mock.patch.object(G, "_summarize_via_ha", lambda *a: ({"a": 1}, "")), mock.patch.object(G.provider_apis, "generate", lambda *a: ({"a": 1}, {}, "m")), \
                    mock.patch.object(G.home_assistant, "count_usage", lambda *a, **k: took.append(a[3])), mock.patch.object(G.providers, "record_direct", lambda *a: took.append(a[3])):
                self.assertEqual(G.emails_ai("resuma", who=who), {"a": 1})
        self.assertEqual(took, [3, 3])

    def test_each_conversation_has_its_own_kind(self):
        heads = [{"id": "c1"}, {"id": "c2", "gov": True, "agenda": True}, {"id": "c3", "gov": True}]
        with mock.patch.object(G.screen_chat, "_heads", lambda key: heads):
            self.assertEqual([G._email_conversation("u-ana", it)["id"] for it in ({"agenda": True}, {})], ["c2", "c3"])

    def test_who_gets_the_message(self):
        folks = [{"id": "person.ana", "usuario": "u-ana", "celulares": []}, {"id": "person.beto", "usuario": "u-beto", "celulares": []}, {"id": "person.caio", "usuario": "", "celulares": []}]
        told, it = [], {"id": "e1", "tipo": "aviso", "foram": ["person.beto"]}
        with mock.patch.object(G.notices, "people_with_phone", lambda force: folks), mock.patch.object(G.gov_mailbox, "notice", lambda it: None), \
                mock.patch.object(G, "email_in_conversation", lambda key, it: told.append(key)), mock.patch.object(G, "_email_conversation", lambda *a: None):
            G.email_arrived(it)
        self.assertEqual((told, it["foram"]), (["u-ana"], ["person.beto", "person.ana"]), "Beto já tinha recebido, e Caio não tem login")

    def test_an_event_that_begins_now_is_not_asked(self):
        for until, asks in ((NOW, False), (NOW + 1, True)):
            asked = []
            with mock.patch.object(G.email_events, "until_when", lambda it, now, until=until: until), mock.patch.object(G.email_events, "question", lambda *a: ("t", "x")), \
                    mock.patch.object(G.home_alerts.BUTTONS, "new_ones", lambda *a: []), mock.patch.object(G, "_calendar_notice", lambda *a: asked.append(1) or True):
                self.assertTrue(G.ask_calendar({"id": "e1"}, "mobile_app_ana", {}))
            self.assertEqual(bool(asked), asks)

    def test_which_question_leaves_the_phones(self):
        items = [{"id": "e1", "tipo": "conta", "foram": ["mobile_app_ana"]}, {"id": "e2", "tipo": "compromisso", "foram": ["mobile_app_ana"]}, {"id": "e3", "tipo": "compromisso", "foram": ["mobile_app_beto"]}]
        self.emails.state = lambda: {"itens": items}
        for mid, phones in (("e1", []), ("e3", ["mobile_app_beto"])):
            left = []
            with mock.patch.object(G.home_alerts.BUTTONS, "remove", lambda *a: None), mock.patch.object(G.mcp_server, "send_for_approval", lambda cel, *a: left.append(cel)):
                G.close_question(mid)
            self.assertEqual(left, phones, mid)

    def test_the_false_ones_are_shown_without_the_conversation(self):
        self.emails.public_item = lambda fakes: {"itens": [], "falsos": fakes}
        for self.c["ia_on"], fakes in ((True, False), (False, True)):
            self.assertEqual(G.screen_emails(), {"falsos": fakes})

    def test_which_page_of_stores(self):
        self.emails.stores = lambda turn: turn
        for turn, page in ((0, 0), (99, 99), (100, 0), (-1, 0), (True, 0)):
            self.assertEqual(G.emails_post("/api/emails/lojas", {"vez": turn}, {}, "u-ana"), page)


class TestSpotifyAccount(unittest.TestCase):
    def setUp(self):
        self.t, self.answers, self.log = [NOW], [], []
        self.a = P.SpotifyAccounts(os.path.join(temp_folder(self), "spotify.json"), log=self.log.append, opener=self.open, now=lambda: self.t[0])
        self.put(access_token="de-antes", expires_at=NOW + 1000)

    def put(self, **k):
        self.a._write({"client_id": "id-inventado", "house": "", "accounts": {"u-ana": {"name": "Ana", "refresh_token": "duradouro", **k}}})

    def open(self, req, timeout=0):
        code, body = self.answers.pop(0)
        r = io.BytesIO(json.dumps(body).encode())
        if code == 200:
            return r
        raise urllib.error.HTTPError("https://exemplo", code, "erro", {}, r)

    def error(self, f, *a):
        with self.assertRaises(P.SpotifyError) as e:
            f(*a)
        return e.exception

    def test_how_much_of_an_answer_is_read(self):
        asked = []
        P._json_of(SimpleNamespace(read=lambda n: asked.append(n) or b"{}"))
        self.assertEqual(asked, [2_097_152])

    def test_how_long_to_wait_in_words(self):
        for seconds, says in ((5, "1 minuto"), (60, "1 minuto"), (61, "2 minutos"), (121, "3 minutos")):
            self.assertIn(f"de novo em {says}.", str(P.SpotifyError("busy", seconds)))

    def test_whose_fault_it_is(self):
        for code, kind in ((500, "offline"), (502, "offline"), (400, "restricted")):
            self.assertEqual(P._denied(SimpleNamespace(code=code, headers={}), {}).code, kind)

    def test_who_was_entering(self):
        first = self.states("u-ana")
        other = self.states("u-beto")
        again = self.states("u-ana")
        self.assertEqual(set(self.a.pending), {other, again}, "o segundo login da mesma pessoa vale no lugar do primeiro")
        self.assertNotIn(first, self.a.pending)
        self.a.unlink("u-ana")
        self.assertEqual(set(self.a.pending), {other})
        self.t[0] += P.LOGIN_LASTS
        self.assertEqual(self.states("u-ana"), *self.a.pending)  # o que venceu saiu

    def states(self, login):
        return urllib.parse.parse_qs(urllib.parse.urlsplit(self.a.login_url(login, "", "")).query)["state"][0]

    def test_the_address_of_the_end_of_the_login(self):
        state = self.states("u-ana")
        for query in ("code=c1", "error=access_denied", "state=" + state, ""):
            self.assertEqual(self.error(self.a.finish, "u-ana", "https://exemplo/?" + query).code, "bad_return", query)
        self.t[0] += P.LOGIN_LASTS
        self.assertEqual(self.error(self.a.finish, "u-ana", f"https://exemplo/?state={state}&code=c1").code, "stale_login")

    def test_until_when_the_access_lasts(self):
        for left, renews in ((1, False), (0, True)):
            self.put(access_token="de-antes", expires_at=NOW + left)
            self.answers = [(200, {"access_token": "novo", "expires_in": 1800})]
            self.assertEqual(self.a.access("u-ana"), ("novo", 1740) if renews else ("de-antes", 1))
        self.answers = [(200, {"access_token": "novo"})]
        self.assertEqual(self.a.access("u-ana", renew=True), ("novo", 3540), "sem dizer, uma hora")

    def test_why_the_login_was_refused(self):
        self.answers = [(400, {"error": "invalid_grant"}), (400, {})]
        self.assertEqual([self.a._ask_token({})[0] for _ in range(2)], [False, False])
        self.assertEqual(self.log, ["Spotify: o login voltou 400 invalid_grant", "Spotify: o login voltou 400"])
        for code in (429, 500):
            self.answers = [(code, {})]
            self.assertEqual(self.error(self.a._ask_token, {}).code, "offline", code)

    def test_when_it_may_ask_again(self):
        self.a.wait_until["u-ana"] = NOW + 1
        self.assertEqual(self.error(self.a.call, "u-ana", "GET", "/me").code, "busy")
        self.t[0] += 1
        self.answers = [(200, {"id": "ana"})]
        self.assertEqual(self.a.call("u-ana", "GET", "/me"), {"id": "ana"})


if __name__ == "__main__":
    unittest.main()
