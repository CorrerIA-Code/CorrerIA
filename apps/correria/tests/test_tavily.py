"""O Tavily na pesquisa da Conversa (tavily.py): o que vai e o que volta, a conta do mês, os créditos que acabam (volta a IA de sempre), a falta de resposta, a
chave e a escolha. O Tavily é de mentira, com a forma da documentação; as pesquisas são inventadas."""
import json
import unittest.mock as mock

from integrations import tavily as V
from shared import home_country
from tests import test_server as TS
from tests.base import FakeServer

S = TS.S
KEY = "tvly-chaveInventadaDoTavily1234"


def found(*titles):
    return {"query": "x", "images": [], "results": [{"title": t, "url": f"https://{t.split()[0].lower()}.exemplo.com/p", "content": f"O texto de {t}.", "score": 0.8, "raw_content": None} for t in titles],
            "response_time": 1.67, "usage": {"credits": 1}, "request_id": "r1"}


class FakeTavily(FakeServer):
    def __init__(self):
        self.reply, self.used, self.limit, self.usage_status = (200, found("Loja Azul", "Loja Verde")), 150, 1000, 200
        super().__init__({"/search": lambda h, body: self.reply, "/usage": self.usage})

    def usage(self, h, body):
        if self.usage_status != 200:
            return self.usage_status, {"detail": {"error": "Unauthorized: missing or invalid API key."}}
        return 200, {"key": {"usage": self.used, "limit": None, "search_usage": self.used}, "account": {"current_plan": "Researcher", "plan_usage": self.used, "plan_limit": self.limit}}

    def asked(self, path="/search"):
        return [body for _, p, _, body in self.requests if p == path]


class Base(TS.Base):
    def setUp(self):
        super().setUp()
        self.api = FakeTavily()
        self.addCleanup(self.api.close)
        self.others = []
        for target, name, value in ((V, "API", self.api.url), (S, "research_directly", lambda c, prov, q: self.others.append((prov, q)) or "pela IA de sempre")):
            p = mock.patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.now = 1_800_000_000
        p = mock.patch.object(V.time, "time", lambda: self.now)
        p.start()
        self.addCleanup(p.stop)
        S.TAVILY.reset()

    def on(self, **more):
        S.save_config(dict({"gemini_chave": "AIza" + "x" * 35, "ia_pesquisa": "gemini", "tavily_key": KEY}, **more))
        self.api.requests.clear()


class Search(Base):
    def test_the_country_of_the_house(self):
        self.on()
        self.addCleanup(home_country.use, None)
        for here, sent in (("BR", "brazil"), ("PT", None)):
            home_country.use(lambda code=here: {"country": code})
            S.research_internet("preço da geladeira Exemplo")
            self.assertEqual(self.api.asked()[-1].get("country"), sent, here)

    def test_searches_and_counts(self):
        self.on()
        text = S.research_internet("preço da geladeira Exemplo, meu telefone é 11 98765-0001")
        self.assertIn("Loja Azul: O texto de Loja Azul.", text)
        self.assertTrue(text.endswith("Fontes:\n- Loja Azul: https://loja.exemplo.com/p\n- Loja Verde: https://loja.exemplo.com/p"), text)
        self.assertEqual(self.others, [], "a IA paga não pesquisou")
        body = self.api.asked()[0]
        self.assertEqual((body["search_depth"], body["max_results"], "country" in body), ("basic", 6, False), "ninguém disse o país da casa")
        self.assertNotIn("98765", body["query"], "o telefone não sai")
        self.assertEqual(self.api.requests[-1][2]["Authorization"], f"Bearer {KEY}")
        self.assertEqual(S.app_state()["tavily"], {"on": True, "cota": {"usadas": 151, "limite": 1000, "restam": 849}, "acabou": False, "erro": ""})
        self.assertIn({"usadas": 151, "limite": 1000, "restam": 849, "nome": "Tavily", "periodo": "mes", "real": True}, json.loads(S.quotas_text())["apps"][0]["apis"])

    def test_spent_goes_back_to_the_usual_one_until_the_credits_return(self):
        self.on()
        self.api.reply = (432, {"detail": {"error": "This request exceeds your plan's set usage limit."}})
        self.assertEqual(S.research_internet("bolo de fubá"), "pela IA de sempre")
        self.assertEqual(S.research_internet("bolo de fubá"), "pela IA de sempre")
        self.assertEqual((len(self.api.asked()), S.app_state()["tavily"]["acabou"], S.app_state()["tavily"]["cota"]["restam"]), (1, True, 0), "não insiste")
        self.api.used, self.api.reply = 1000, (200, found("Loja Azul"))
        self.now += V.SYNC + 1
        self.assertEqual(S.research_internet("bolo de fubá"), "pela IA de sempre", "a conta do Tavily continua cheia")
        self.api.used = 0
        self.now += V.SYNC + 1
        self.assertIn("Loja Azul", S.research_internet("bolo de fubá"), "no mês novo, volta sozinho")

    def test_silent_wrong_key_or_nothing_found(self):
        self.on()
        for status, says in ((500, V.SILENT), (401, V.BAD_KEY), (429, V.SILENT)):
            self.api.reply = (status, {"detail": {"error": "x"}}, {"Retry-After": "60"})
            with self.subTest(status):
                self.assertEqual(S.research_internet("bolo"), "pela IA de sempre")
                self.assertEqual(S.app_state()["tavily"]["erro"], says)
                n = len(self.api.asked())
                S.research_internet("bolo")
                self.assertEqual(len(self.api.asked()), n, "espera antes de tentar de novo")
                self.now += 61
        self.api.reply = (200, {"results": [{"title": "x", "url": "javascript:alert(1)"}, "x"]})
        self.assertEqual(S.research_internet("bolo"), "pela IA de sempre", "sem nada que preste, a IA de sempre tenta")
        self.assertEqual(S.app_state()["tavily"]["erro"], "")

    def test_turned_off_or_without_the_key(self):
        self.on(tavily_on=False)
        self.assertEqual((S.research_internet("bolo"), self.api.requests), ("pela IA de sempre", []))
        self.assertFalse(S.app_state()["tavily"]["on"])
        self.on(tavily_key="", tavily_on=True)
        self.assertEqual((S.research_internet("bolo"), self.api.requests, S.app_state()["tavily"]), ("pela IA de sempre", [], None))

    def test_the_chosen_ai_stops_searching_by_itself(self):
        self.on(conversa_ia="gemini")
        self.assertIsNone(S.conversation_engine("tela").do_research, "a pergunta vai pela ferramenta, que usa o Tavily")
        S.save_config({"tavily_on": False})
        self.assertIsNotNone(S.conversation_engine("tela").do_research)


class Key(Base):
    def test_checks_without_spending(self):
        for key, status, says in (("outra-chave-qualquer", 401, "não aceitou a chave.*começam com tvly-"), (KEY, 401, "não aceitou a chave"), (KEY, 500, "O Tavily não respondeu. Tente de novo.")):
            self.api.usage_status = status
            with self.subTest(says), self.assertRaisesRegex(ValueError, says):
                S.outside_keys.tested({"service": "tavily", "key": key})
        self.api.usage_status = 200
        S.save_config(S.outside_keys.tested({"service": "tavily", "key": KEY}))
        self.assertEqual(self.api.asked(), [], "nenhum crédito gasto")
        self.assertEqual((S.app_state()["services"]["tavily"], S.app_state()["tavily"]["cota"]["usadas"]), ({"key": "••••1234"}, 150))
        self.assertNotIn(KEY, json.dumps(S.app_state()))

    def test_no_number_until_tavily_says_one(self):
        self.api.usage_status = 500  # salvar a chave já pergunta a conta do mês
        self.on()
        self.assertIsNone(S.app_state()["tavily"]["cota"])
        self.assertNotIn("Tavily", S.quotas_text())
        self.api.usage_status, self.api.limit = 200, None
        self.now += V.SYNC + 1
        S.TAVILY.sync()
        self.assertIsNone(S.TAVILY.quota(), "um plano sem limite não ganha um número daqui")
        self.assertTrue(S.TAVILY.ready())
        self.api.limit = 4000
        self.now += V.SYNC + 1
        S.TAVILY.sync()
        self.assertEqual(S.TAVILY.quota(), {"usadas": 150, "limite": 4000, "restam": 3850})

    def test_the_smallest_of_the_two_limits(self):
        self.assertEqual(V.read_usage({"key": {"usage": 90, "limit": 100}, "account": {"plan_usage": 200, "plan_limit": 1000}}), (90, 100))
        self.assertEqual(V.read_usage({"key": {"usage": 9, "limit": None}}), (9, None), "sem limite dito, nenhum é inventado")
        self.assertEqual(V.read_usage({}), (0, None))


del TS
