"""O que é comprido vai inteiro, ou diz que não coube: a pergunta, a conversa que a IA lembra, o Resumo no celular, a resposta de um módulo e a pesquisa. E as opções da
dobra Mais opções (o capricho, quanto a IA lembra, quanto esperar e quando o Chrome fecha)."""
import unittest
import unittest.mock as mock
from datetime import datetime, timedelta

from tests import test_server as TS
from tests.base import ANA, ANA_WA
from tests.test_server import delivery, text

S = TS.S
from ai import answer_care, direct, provider_apis as P  # noqa: E402
from helpers.cut import cut, cut_lines  # noqa: E402
from integrations import apps, chrome, notebook, tavily, whatsapp  # noqa: E402
from services import gov_rules, messages, notices, number_options as N, tracking  # noqa: E402
from shared import home_country, phone_codes  # noqa: E402

LONG = " ".join(f"Item inventado {n}." for n in range(400))  # uns 8 mil letras


class Long(TS.Base):
    def setUp(self):
        super().setUp()
        self.addCleanup(S.save_config, {"numeros": {k: spec.start for k, spec in N.NUMBERS.items()}, "capricho": "medio"})

    def test_the_whole_question(self):
        """A lista de compras colada não perde o fim: na tela, no WhatsApp e na legenda de uma foto."""
        self.configure()
        person, key = S.screen_person({"X-Remote-User-Id": "u-ana", "X-Remote-User-Name": "ana", "X-Remote-User-Display-Name": "Ana"})
        r = S.talk({"texto": LONG}, person, key)
        self.assertEqual((self.gerencia.requests[-1][3]["texto"], r["mensagens"][0]["texto"]), (LONG, LONG))
        S.receive(delivery(text(LONG)))
        self.assertEqual(self.gerencia.requests[-1][3]["texto"], LONG)
        S.receive(delivery(text("e o resto?", mid="wamid.2")))
        self.assertEqual(self.gerencia.requests[-1][3]["historico"][0]["texto"], LONG, "e a IA lembra dela inteira")

    def test_how_much_the_ai_remembers(self):
        self.configure()
        folder, key = messages._place(ANA_WA)
        for n in range(30):
            messages.store_conversation(ANA_WA, f"pergunta {n}", f"resposta {n}")
        self.assertEqual((len(messages.history_log(ANA_WA)), messages.history_log(ANA_WA)[-1]["texto"]), (16, "resposta 29"))
        S.save_config({"numeros": {"conversa_mensagens": 60}})
        self.assertEqual(len(messages.history_log(ANA_WA)), 60, "quem aumenta o número já tem as de antes")
        c = S.read_conversations()
        for m in c[folder][key]:
            m["em"] = (datetime.now() - timedelta(hours=20)).isoformat(timespec="seconds")
        S.write_file(S.settings.CONVERSATIONS_FILE, S.json.dumps(c))
        self.assertEqual(messages.history_log(ANA_WA), [], "depois de 12 horas, recomeça")
        S.save_config({"numeros": {"conversa_horas": 24}})
        self.assertEqual(len(messages.history_log(ANA_WA)), 60)
        turns = direct.messages([{"papel": "eu", "texto": LONG}, {"papel": "ia", "texto": LONG}, {"papel": "eu", "texto": "e?"}], "")
        self.assertIn(LONG, str(turns[0]["content"]))

    def test_the_phone_of_another_country(self):
        """O número sem código leva o do país da casa; o que já estava guardado, e o jeito de reconhecer quem escreve, não mudam."""
        self.configure()
        before = dict(S.load_config()["pessoas"])
        self.addCleanup(phone_codes.set_country, "BR")
        self.addCleanup(home_country.use, None)
        home_country.use(lambda: {"country": "PT"})
        S.save_person("person.carla", "912 345 678")
        S.save_person("person.davi", "+1 (415) 555-0123")
        self.assertEqual(S.load_config()["pessoas"], {**before, "person.carla": "351912345678", "person.davi": "14155550123"})
        S.save_person("person.davi", "+14155550123")  # a tela mostra com o +, e salvar de novo não muda
        self.assertEqual(S.load_config()["pessoas"]["person.davi"], "14155550123")
        with self.assertRaisesRegex(ValueError, "código do país"):
            S.save_person("person.carla", "12")
        self.assertTrue(whatsapp.same_number(before["person.ana"], ANA_WA), "reconhecido como antes")
        S.receive(delivery(text("Quanto gastei?")))
        self.assertEqual(self.gerencia.requests[-1][3]["pessoa"], {"id": "person.ana", "nome": "Ana"})
        home_country._now.update(until=0.0, read=mock.Mock(side_effect=OSError))
        S.save_person("person.carla", "912 000 009")
        self.assertEqual(S.load_config()["pessoas"]["person.carla"], "351912000009", "sem resposta, vale o país de antes")

    def test_the_summary(self):
        whole = "\n".join(f"- {n:02}:00 Compromisso inventado número {n}" for n in range(80))
        sent = []
        with mock.patch.object(notices, "send_notice", lambda targets, title, message, *a, **k: sent.append(message) or 1), mock.patch.object(notices.screen_chat, "_append_screen", lambda key, cid, msgs: sent.append(msgs[0]["texto"])):
            notices.deliver_summary("dia", whole, [{"id": "person.ana", "usuario": "u-ana", "celulares": ["mobile_app_x"]}])
        chat, phone = sent
        self.assertTrue(chat.endswith(whole), "na Conversa, inteiro")
        self.assertTrue(len(phone) <= notices.PHONE_LETTERS and phone.endswith("…\nO resto está na Conversa."), phone[-80:])
        self.assertIn(phone.split("…")[0].splitlines()[-1], whole.splitlines(), "para no fim de uma linha")

    def test_a_text_that_does_not_fit_says_so(self):
        self.assertEqual((cut("a  b\nc", 9), cut("abcdef", 4), cut(None, 4)), ("a b c", "abc…", ""))
        self.assertEqual((cut_lines("a\nb", 9), cut_lines("palavra " * 30, 40, "Mais.")), ("a\nb", "palavra palavra palavra palavra…\nMais."))
        a = apps.Apps.__new__(apps.Apps)
        a._ask_for = lambda *x, **k: {"texto": "x" * 70_000}
        got = a.use({"nome": "GerencIA", "ferramentas": "/f"}, "extrato", {}, None, "CorrerIA")
        self.assertEqual((len(got), got.endswith(apps.TOO_LONG)), (apps.MAX_TEXT + len(apps.TOO_LONG), True))
        self.assertEqual(len(a.use({"nome": "GerencIA", "ferramentas": "/f"}, "extrato", {}, None, "CorrerIA", maximum=None)), 70_000)

    def test_lists_and_titles_come_whole(self):
        self.assertEqual(notebook.json_to_md({"dias": list(range(90))}).count("\n"), 90)
        events = [{"timestamp": f"2026-12-{n % 28 + 1:02}T10:00:00Z", "description": f"Passo {n}", "status": "in_transit"} for n in range(90)]
        self.assertEqual(len(tracking.read_events({"events": events})), 90)
        results = {"results": [{"title": f"Loja {n}", "url": f"https://loja{n}.exemplo.com/{'x' * 300}", "content": "Preço inventado. " * 60} for n in range(6)]}
        self.assertEqual((tavily.as_text(results).count("Preço inventado."), tavily.as_text(results).count("\n- Loja")), (360, 6))
        title = "Assembleia do condomínio para escolher a cor nova da fachada e a data da pintura dos corredores do prédio"
        self.assertEqual(gov_rules.checks({"tipo": "aviso", "titulo": title, "resumo": "r"}, "t", "s", datetime(2026, 12, 1).date())["titulo"], title)

    def test_the_care_of_the_answer(self):
        body = lambda: P.claude_body("claude-opus-5-6", [])[0]  # noqa: E731
        self.assertEqual((body()["output_config"], body()["max_tokens"]), ({"effort": "medium"}, 16000))
        S.save_config({"capricho": "caprichado"})
        self.assertEqual((body()["output_config"], body()["max_tokens"], S.app_state()["capricho"]), ({"effort": "high"}, 32000, "caprichado"))
        with self.assertRaisesRegex(ValueError, "Capricho da resposta"):
            S.save_config({"capricho": "máximo"})
        self.assertEqual(S.round_tools.change_options({"capricho_da_resposta": "rapido"}), "Opções mudadas: Capricho da resposta: Rápido.")
        self.assertEqual((P.effort(), P.max_tokens()), ("low", 16000))
        answer_care.use_care("outro")
        self.assertEqual(answer_care.care(), "medio")

    def test_how_long_to_wait(self):
        self.assertEqual((apps.Apps.list_wait(), S.context.CHROME.minutes()), (4, 20))
        S.save_config({"numeros": {"modulo_espera": 15, "leitor_espera": 90, "chrome_minutos": 0}})
        from integrations import page_reader
        self.assertEqual((apps.Apps.list_wait(), page_reader.patience(), S.context.CHROME.state()["minutos"]), (15, 90, 0))
        clock = [0]
        for minutes, stops in ((20, True), (0, False)):
            c = chrome.Chrome("/tmp", lambda *a: None, now=lambda: clock[0], minutes=lambda minutes=minutes: minutes)
            clock[0] += 9 * 3600
            self.assertEqual(c.stopped(), stops, "Nunca: nem depois de nove horas")


if __name__ == "__main__":
    unittest.main()
