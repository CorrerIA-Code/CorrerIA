"""Os limites do que vem do celular, da pesquisa na internet, das rondas pela IA e dos avisos da casa: o nome que fica de uma página, o que vai para o
Uso da IA e o que se diz quando o Home Assistant não responde. Lojas, páginas e pessoas inventadas."""
import io
import json
import unittest
import unittest.mock as mock
from datetime import datetime
from email.message import Message
from types import SimpleNamespace

from tests.base import import_server
import_server()
from ai import round_tools as R  # noqa: E402
from ai import web_research as Q  # noqa: E402
from integrations import phone_share as C  # noqa: E402
from services import home_alerts as H  # noqa: E402

NOW = 1_800_000_000.0
DAY = 86_400
SHOP = "https://www.lojasol.exemplo/p"


class TestFromPhone(unittest.TestCase):
    def test_the_longest_link(self):
        for size, good in ((2000, True), (2001, False), (2002, False)):
            url = "https://loja.exemplo/".ljust(size, "a")
            self.assertEqual(C.link(url), url if good else "", size)

    def test_an_event_without_its_parts(self):
        good = {"data": {"text": "Comprar pão"}, "context": {"user_id": "u-ana"}}
        self.assertEqual(C.read(good)["texto"], "Comprar pão")
        for bad in ({**good, "data": None}, {**good, "context": None}, {"data": "x", "context": "y"}):
            self.assertIsNone(C.read(bad))

    def test_the_name_without_the_one_of_the_site(self):
        for title, url, name in (
                ("Mar Alto: Parte Dois", SHOP, "Mar Alto: Parte Dois"),  # curto, mas não é o nome da loja
                ("Lojasol Brasil: Fone Lume", SHOP, "Fone Lume"),  # lojasolbrasil: as 7 letras da loja e mais 6
                ("Lojasol Brasil1: Fone Lume", SHOP, "Lojasol Brasil1: Fone Lume"),
                ("Lojasol " + "a" * 14 + " | Fone", SHOP, "Fone"), ("Lojasol " + "a" * 15 + " | Fone", SHOP, "Lojasol " + "a" * 15),
                ("Fone | Lojasol", SHOP, "Fone"), ("Fone | A Lojasol Oficial", SHOP, "Fone"), ("Azul | Fone Lume", SHOP, "Fone Lume"), ("!!!!!!!! | Fone", SHOP, "Fone"),
                ("Sol Loja Grande | Fone", "https://sol.exemplo/p", "Fone"), ("Abajur azul | Fone", "https://ab.exemplo/p", "Abajur azul")):  # duas letras não dizem que é o site
            self.assertEqual(C.condense(title, url), name, title)

    def test_the_name_in_the_address(self):
        for path, name in (("racao-lume/p", "Racao lume"), ("racao/p", ""), ("racao-7-5kg/p", ""), ("racao-lume-gatos.html", "Racao lume gatos")):
            self.assertEqual(C.from_address("https://loja.exemplo/" + path), name, path)

    def test_what_the_page_says_of_itself(self):
        for meta in ('<meta property="og:title" content="">', '<meta property="og:title">'):
            self.assertEqual(C.of_page(f"{meta}<title>Fone Lume</title>")["titulo"], "Fone Lume", meta)
        self.assertEqual(C.of_page('<meta name="description" content="x"><title>Fone</title>'), {"titulo": "Fone", "site": "", "receita": False})

    def test_the_letters_of_the_page(self):
        for charset, body in (("text/html; charset=iso-8859-1", "<title>Pão</title>".encode("latin-1")), ("text/html", "<title>Pão</title>".encode())):
            r = io.BytesIO(body)
            r.headers = Message()
            r.headers["Content-Type"] = charset
            self.assertEqual(C.open_("https://a.exemplo", lambda req, timeout, r=r: r)["titulo"], "Pão", charset)

    def test_a_name_of_one_letter_says_nothing(self):
        for title, name in (("TV", "TV"), ("T", "Fone Lume")):
            self.assertEqual(C.name({"url": "", "titulo": title, "texto": "Fone Lume"}), name)

    def box(self, *items, days=7):
        kept = [{"id": f"i{n}", "login": "u-ana", "nome": "x", "url": "", "texto": "x", **x} for n, x in enumerate(items)]
        return C.SentItems(lambda: kept, lambda items: None, now=lambda: NOW, days=lambda: days)

    def test_how_many_days_it_waits(self):
        b = self.box({"em": NOW - 7 * DAY}, {"em": NOW - 7 * DAY + 1}, {"em": NOW - 9, "feito": {"em": NOW - DAY}}, {"em": NOW - 9, "feito": {"em": NOW - DAY - 1}})
        self.assertEqual(sorted(x["id"] for x in b._all()), ["i1", "i2"])

    def test_the_same_sent_again(self):
        new = {"login": "u-ana", "url": "", "texto": "x"}
        for seconds, goes in ((59, False), (60, True)):
            self.assertEqual(bool(self.box({"em": NOW - seconds}).by(new)), goes, seconds)

    def test_thirty_an_hour(self):
        for how_many, seconds, goes in ((30, 3599, False), (30, 3600, True), (29, 3599, True)):
            b = self.box(*({"em": NOW - seconds, "texto": f"n{n}"} for n in range(how_many)))
            self.assertEqual(bool(b.by({"login": "u-ana", "url": "", "texto": "outro"})), goes, (how_many, seconds))


class TestResearch(unittest.TestCase):
    def test_who_writes_what_was_found(self):
        for who, home, writes in (("claude", [], True), ("ha", [], False), ("ha", ["ai_task.x"], True)):
            with mock.patch.object(Q.answer, "who_answers", lambda c, who=who: who), mock.patch.object(Q.home_assistant, "ha_ais", lambda home=home: home):
                self.assertEqual(Q._has_writer({}), writes, (who, home))

    def test_what_claude_found(self):
        content = [{"type": "web_search_tool_result", "content": [{"url": "https://a.exemplo"}, "solto"]}, {"type": "outro", "content": [{"url": "https://b.exemplo"}]},
                   {"type": "web_search_tool_result", "content": {"error_code": "x"}}]
        for last, model in (({"model": "claude-novo"}, "claude-novo"), ({}, "claude-pedido")):
            with mock.patch.object(Q.provider_apis, "_claude_pauses", lambda *a, last=last, **k: (content, {}, last)), mock.patch.object(Q.provider_apis, "claude_body", lambda *a, **k: ({}, "")), \
                    mock.patch.object(Q.provider_apis, "_final_text", lambda c: "texto"):
                self.assertEqual(Q._claude("k", "claude-pedido", "p", True, []), ("texto", ["https://a.exemplo"], [], {}, model))

    def test_what_chatgpt_found(self):
        output = [{"type": "web_search_call", "action": {"url": "https://a.exemplo"}}, {"type": "web_search_call", "action": "solta"}, {"type": "outro", "action": {"url": "https://b.exemplo"}}]
        for more, model in (({"model": "gpt-novo"}, "gpt-novo"), ({}, "gpt-pedido")):
            with mock.patch.object(Q.provider_apis, "openai_answer", lambda *a, more=more, **k: {"output": output, **more}), mock.patch.object(Q.provider_apis, "chatgpt_parts", lambda r: ("texto", [], "")), \
                    mock.patch.object(Q.provider_apis, "usage_chatgpt", lambda r: {}), mock.patch.object(Q.provider_apis, "chatgpt_stop", lambda r: ""):
                self.assertEqual(Q._chatgpt("k", "gpt-pedido", "p", True, []), ("texto", ["https://a.exemplo"], [], {}, model))

    def test_how_many_searches_gemini_made(self):
        chunk = [{"web": {"uri": "https://a.exemplo"}}]
        for meta, searches in (({"webSearchQueries": ["a", "b"], "groundingChunks": chunk}, 2), ({"groundingChunks": chunk}, 1), ({}, 0), ({"webSearchQueries": ["a", "b"]}, 2)):
            with mock.patch.object(Q.provider_apis, "gemini_generate", lambda *a: {}), mock.patch.object(Q.provider_apis, "_candidate", lambda r, meta=meta: ({"groundingMetadata": meta}, "x")), \
                    mock.patch.object(Q.provider_apis, "_gemini_usage", lambda r: {}), mock.patch.object(Q, "_real_link", lambda link: link):
                self.assertEqual(Q._gemini("k", "m", "p", True, [])[3]["buscas"], searches, meta)

    def test_which_model_openrouter_used(self):
        for usage, model in (({"modelo": "ana/usado"}, "ana/usado"), ({}, "ana/pedido")):
            with mock.patch.object(Q.openrouter, "chat", lambda *a: {}), mock.patch.object(Q.openrouter, "usage", lambda r, m, usage=usage: usage), mock.patch.object(Q.openrouter, "read_answer", lambda r: ("x",)):
                self.assertEqual(Q._openrouter("k", "ana/pedido", "p", False, [])[4], model)

    def counted(self, call, **asks):
        """O que foi para o Uso da IA, com a resposta chegando 4 segundos depois."""
        clock, noted = iter([NOW, NOW + 4]), []
        with mock.patch.object(Q, "time", SimpleNamespace(time=lambda: next(clock))), mock.patch.object(Q.config, "load_config", lambda: {"claude_chave": "k", "claude_modelo": "pedido"}), \
                mock.patch.object(Q.settings, "TOKEN", "t"), mock.patch.object(Q.settings, "log", lambda *a: None), mock.patch.object(Q.home_assistant, "ai_name", lambda *a: "IA da casa"), \
                mock.patch.object(Q.home_assistant, "count_usage", lambda *a, **k: noted.append(a[3:])), mock.patch.object(Q.providers, "record_direct", lambda *a: noted.append((a[1], *a[3:]))), \
                mock.patch.object(Q.home_assistant, "ha_post", asks.get("ha")), mock.patch.dict(Q.CALLS, claude=asks.get("claude")):
            try:
                call()
            except Q.ia.AiError:
                pass
        return noted

    def test_what_is_counted(self):
        home, direct = lambda: Q._home("p", ""), lambda: Q._direct("claude", "p")
        self.assertEqual(self.counted(home, ha=lambda *a, **k: {"service_response": {"data": "texto"}}), [(4,)])
        self.assertEqual(self.counted(home, ha=mock.Mock(side_effect=OSError("caiu")))[0][0], 4)
        for usage, model in (({"modelo": "usado"}, "usado"), ({}, "devolvido")):
            self.assertEqual(self.counted(direct, claude=lambda *a, usage=usage: ("texto", [], [], usage, "devolvido")), [(model, 4, None)])
            self.assertEqual(self.counted(direct, claude=lambda *a, usage=usage: ("", [], [], usage, "devolvido")), [(model, 4, "sem resposta")])
            error = Q.provider_apis.ProviderError(503, "x", technical="caiu", usage=usage)
            self.assertEqual(self.counted(direct, claude=mock.Mock(side_effect=error)), [(usage.get("modelo", "pedido"), 4, "caiu")])

    def test_the_pretend_ai_knows_which_question_it_is(self):
        self.assertEqual(json.loads(Q._pretend("Como exemplo.com.br: o endereço de «Steam»")), {"endereco": "steampowered.com"})
        self.assertIn("novidades", json.loads(Q._pretend("As novidades de «Steam», com o endereço como exemplo.com.br")))
        self.assertIn("novidades", json.loads(Q._pretend("Traga o que saiu de «Steam»")))


class TestRoundTools(unittest.TestCase):
    def test_how_long_ago(self):
        rooms = {"Sala": 0, "Cozinha": 1, "Quarto": 2}
        with mock.patch.object(R.config, "enabled_rounds", lambda: True), mock.patch.object(R.config, "load_config", lambda: {"ronda_prazos": {}}), mock.patch.object(R.context.TOOL_DEF, "has", lambda: True), \
                mock.patch.object(R.round_steps, "available_rounds", lambda p: [{"id": "casa", "nome": "Ronda da casa", "onde": [*rooms, "Varanda"]}]), \
                mock.patch.object(R.round_steps, "latest_of_all", lambda now: {"casa": rooms}), mock.patch.object(R.round_steps, "all_late", lambda *a: []):
            self.assertIn("Sala hoje; Cozinha ontem; Quarto há 2 dias; Varanda nunca", R.rounds_text())

    def test_a_name_that_is_not_of_the_house(self):
        for people, says in (([{"id": "person.ana", "nome": "Ana"}, {"id": "person.beto", "nome": "Beto"}], "(Ana, Beto)"), ([], "(nenhuma)")):
            with mock.patch.object(R.home_assistant, "ha_people", lambda people=people: people), self.assertRaises(ValueError) as e:
                R._people_by_names(["Caio"], "resumo_para")
            self.assertIn(says, str(e.exception))

    def test_the_names_of_the_speakers(self):
        with mock.patch.object(R.home_alerts, "speakers_screen", lambda: {"caixas": [{"id": "notify.s", "nome": "Sala"}]}):
            self.assertEqual(R._speakers_by_names(["sala", "notify.s"]), ["notify.s"])
            for bad in ("sala", [1], None):
                with self.assertRaisesRegex(ValueError, "uma lista com os nomes"):
                    R._speakers_by_names(bad)

    def test_the_hours_without_notices(self):
        saved = []
        with mock.patch.object(R.config, "save_config", saved.append):
            for said, body in (("nunca", {"quieto_de": "", "quieto_ate": ""}), ("22:00-07:00", {"quieto_de": "22:00", "quieto_ate": "07:00"})):
                R.change_options({"nao_avisar_entre": said})
                self.assertEqual(saved.pop(), body)

    def test_the_title_with_its_group(self):
        for group, title, says in (("Contas", "Vencem hoje", "Contas › Vencem hoje"), ("", "Vencem hoje", "Vencem hoje"), ("Itens", "itens", "itens")):
            self.assertEqual(R._group_title({"grupo": group, "titulo": title}), says)

    def steps(self, *titles):
        rows = [{"de": f"app/{n}", "app": ("gerencia", "memoria")[n % 2], "nome_app": "X", "titulo": t, "grupo": "", "pergunta": f"{t}?", "precisa": "f", "tambem": [], "so_com": ""} for n, t in enumerate(titles)]
        return mock.patch.object(R.rounds, "catalog", lambda: rows)

    def test_the_ready_steps_of_a_module(self):
        with self.steps("Contas", "Folhas"), mock.patch.object(R, "_enabled_rounds", lambda: None), mock.patch.object(R.context.TOOL_DEF, "every_one", lambda: [{"id": "f"}]), \
                mock.patch.object(R.round_steps, "switched_on", lambda: lambda x: True):
            for ask, both in (({}, (True, True)), ({"app": "gerencia"}, (True, False)), ({"app": "Memoria"}, (False, True))):
                text = R.ready_steps_text(ask)
                self.assertEqual(("«Contas?»" in text, "«Folhas?»" in text), both, ask)

    def test_two_steps_with_the_same_name(self):
        with self.steps("Contas", "Folhas", "folhas"):
            self.assertEqual(R._stage_of("contas", []), {"de": "app/0", "titulo": "Contas"})
            with self.assertRaisesRegex(ValueError, "app/1, app/2"):
                R._stage_of("Folhas", [])

    def test_the_goal_of_a_new_round(self):
        kept, asked = {}, []

        def edit(c):
            asked.append(c["ronda"]["resumo"])
            kept["r1"] = {"nome": "Nova", "etapas": []}
        for goal in ("Deixar tudo pronto", None):
            kept.clear()
            with mock.patch.object(R, "_enabled_rounds", lambda: None), mock.patch.object(R.rounds, "ROUNDS", kept), mock.patch.object(R.round_steps, "edit_rounds", edit):
                self.assertIn("Ronda criada: Nova", R.edit_round({"acao": "nova", "nome": "Nova", "objetivo": goal}))
        self.assertEqual(asked, ["Deixar tudo pronto", ""])


class TestHomeAlerts(unittest.TestCase):
    def patch(self, *more):
        for where, name, new in more:
            p = mock.patch.object(where, name, new)
            p.start()
            self.addCleanup(p.stop)

    def test_the_version_is_kept_for_five_minutes(self):
        now, asked = [NOW], []
        self.patch((H, "_ha_version", {"t": NOW, "v": "2026.12.1"}), (H.time, "time", lambda: now[0]), (H.home_assistant, "ha_get", lambda p: asked.append(now[0]) or {"version": "2026.12.2"}))
        for now[0], version in ((NOW + 299, "2026.12.1"), (NOW + 300, "2026.12.2")):
            self.assertEqual(H.ha_version(), version)
        self.assertEqual(asked, [NOW + 300])

    def test_what_the_house_answers(self):
        states, rows = [{"entity_id": "light.sala"}], [{"entity_id": "x"}]
        for answer in (True, False):
            self.patch((H.home_assistant, "ha_get", lambda p, answer=answer: states if answer else None),
                       (H.ws_ha, "ask", lambda url, token, m, answer=answer: ({"providers": rows} if m["type"].startswith("tts") else rows) if answer else None))
            self.assertEqual((H.EXIT.states(), H.SPEAKERS.states()), (states, states) if answer else ([], []))
            self.assertEqual((H.SPEAKERS.registry(), H.SPEAKERS.devices(), H.SPEAKERS.engines()), (rows, rows, rows) if answer else ([], [], []))

    def chronology(self, answer, tools=("agora",), there=True):
        a = {"app": "cronologia", "nome": "CronologIA"}
        self.patch((H.context.APPS, "item_list", lambda: [a] if there else [{"app": "memoria"}]), (H.context.APPS, "tools", lambda a: {"ferramentas": [{"nome": t} for t in tools]}),
                   (H.context.APPS, "use", lambda *a, **k: self.used.append(a[2]) or json.dumps(answer)))
        self.used = []

    def test_what_the_calendar_answers(self):
        for answer, now_, tomorrow in (({"linhas": [1], "eventos": [2]}, [1], [2]), ({"linhas": "x", "eventos": "x"}, None, None), ([1], None, None)):
            self.chronology(answer)
            self.assertEqual((H.cronologia_now(), H.tomorrow_calendar(datetime(2026, 12, 31, 20))), (now_, tomorrow), answer)
        self.assertEqual(self.used[-1]["de"], "2027-01-01")
        self.chronology({"linhas": [1]}, tools=("resumo",))
        self.assertEqual((H.cronologia_now(), self.used), (None, []), "uma versão de antes, sem o agora")
        notes = []
        self.chronology({}, there=False)
        with mock.patch.object(H.settings, "log", lambda *a: notes.append(a)):
            self.assertEqual((H.cronologia_now(), notes), (None, []), "sem ele, nada a anotar")

    def test_the_late_round_on_the_speakers(self):
        spoke = []
        for on, due, speaks in ((True, 7, True), (False, 7, False), (True, 0, False)):
            c = {"falar_on": True, "ronda_prazos": {"casa": due}, "ronda_hora": "09:00"}
            with mock.patch.object(H.settings, "TOKEN", "t"), mock.patch.object(H.config, "load_config", lambda c=c: c), mock.patch.object(H.config, "enabled_rounds", lambda c, on=on: on), \
                    mock.patch.object(H, "SPEAKERS", SimpleNamespace(speech=lambda k: False, late_round=lambda *a: spoke.append(1), view=lambda force: {"caixas": [], "voz": None})), \
                    mock.patch.object(H.context.APPS, "item_list", lambda: []):
                spoke.clear()
                H.speak_on_speakers()
                self.assertEqual(bool(spoke), speaks, (on, due))
                self.assertEqual("ronda_atrasada" in json.dumps(H.speakers_screen()), speaks, (on, due))

    def test_when_the_alarm_notice_leaves(self):
        folks = [{"id": "person.ana", "nome": "Ana", "celulares": ["ana"]}, {"id": "person.beto", "nome": "Beto", "celulares": ["beto"]}, {"id": "person.caio", "nome": "Caio", "celulares": []}]
        c, sent = {"desp_on": True, "desp_para": ["person.ana", "person.caio"], "desp_hora": "20:30", "desp_folga": 30}, []
        self.patch((H.config, "load_config", lambda: c), (H.store, "read_json", lambda f: {}), (H.store, "write_file", lambda *a: None), (H.notices, "people_with_phone", lambda force: folks),
                   (H, "tomorrow_calendar", lambda now: [1]), (H.home_assistant, "ha_get", lambda p: []), (H.alarm_clock, "phones", lambda *a: {p["id"]: p for p in folks}),
                   (H.alarm_clock, "first", lambda *a: {}), (H.alarm_clock, "sentence", lambda *a: "Amanhã às 8h"), (H.notices, "send_notice", lambda cels, *a, **k: sent.append(cels) or 1))
        for hour, minute, goes in ((20, 29, None), (20, 30, 1), (22, 29, 1), (22, 30, None)):
            with mock.patch.object(H.settings, "TOKEN", "t"):
                self.assertEqual(H.notify_alarm_clock(datetime(2026, 12, 26, hour, minute)), goes, (hour, minute))
        self.assertEqual(sent, [["ana"]] * 2, "só quem está em Quem recebe e tem celular")
        with mock.patch.object(H.settings, "TOKEN", ""):
            self.assertIsNone(H.notify_alarm_clock(datetime(2026, 12, 26, 20, 30)))

    def test_nobody_has_a_location(self):
        c = {"saiu_conta": [], "saiu_fora": []}
        self.patch((H.config, "load_config", lambda: c), (H.states, "board_states", lambda: ([{"entity_id": "x"}],)), (H.last_one_out, "things", lambda *a: []), (H.settings, "TOKEN", "t"))
        for home, out, mute, nobody in (([], [], [], True), (["Ana"], [], [], False), ([], ["Ana"], [], False), ([], [], ["Ana"], False)):
            with mock.patch.object(H.EXIT, "who", lambda q=(home, out, mute): {"em": q[0], "fora": q[1], "mudas": q[2], "sem": []}):
                self.assertEqual(H.screen_left()["ninguem"], nobody, (home, out, mute))

    def test_the_test_of_the_alarm(self):
        seen = []

        class Fixed(datetime):
            @classmethod
            def now(cls, tz=None):
                return cls(2026, 12, 31, 20)
        ana = {"nome": "Ana", "sabe": True, "certo": True, "alarme": None, "bateria": None}
        self.patch((H, "datetime", Fixed), (H.notices, "_my_phone", lambda u: {"id": "person.ana", "nome": "Ana", "celulares": ["ana"]}), (H, "tomorrow_calendar", lambda now: []),
                   (H.config, "load_config", lambda: {"desp_folga": 30}), (H.alarm_clock, "first", lambda events, name, day: seen.append(day)), (H.notices, "send_notice", lambda *a, **k: 1),
                   (H.alarm_clock, "teste", lambda x, *a: seen.append(x["sabe"]) or "x"), (H.alarm_clock, "phones", lambda states, now: seen.append(states) or known))
        for states, known, knows in (([{"entity_id": "x"}, "solto"], {"person.ana": ana}, True), (None, {}, False)):
            seen.clear()
            with mock.patch.object(H.home_assistant, "ha_get", lambda p, states=states: states):
                H.testar_despertador("u-ana")
            self.assertEqual(seen, [[x for x in states or [] if x != "solto"], "2027-01-01", knows])


if __name__ == "__main__":
    unittest.main()
