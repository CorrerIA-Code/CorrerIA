"""A pesquisa dos assuntos acompanhados em cada serviço: quem pesquisa, os sites no campo de cada um, todas as páginas que voltam, a resposta cortada, o limite do dia, o
Uso da IA e quem não pesquisa. As respostas têm a forma da documentação; nada sai daqui."""
import json
import unittest
import unittest.mock as mock
from datetime import date

from tests import test_central as TC
from ai import ai_correria as I
from ai import central
from ai import provider_apis as P
from ai import web_research as R
from integrations import tavily
from services import topic_rules as W

S = TC.S
SINCE = date(2026, 12, 14)
ZERO, CITY = "https://www.moddb.com/mods/entropy-zero-3", "https://www.nexusmods.com/halflife2/mods/1700"
KEYS = {"claude": "sk-ant-" + "a" * 40, "gemini": "AIza" + "a" * 35, "chatgpt": "sk-" + "a" * 40}
TEXT = json.dumps({"novidades": [{"nome": "Entropy: Zero 3", "porque": "É bom.", "link": ZERO, "quando": ""}]})


def ask(**how):
    return "PEDIDO" + (f" páginas: {how['found']}" if how.get("found") else "") + (" lista" if how.get("lists_pages") else "")


class Base(TC.Base):
    def setUp(self):
        super().setUp()
        self.asked = []
        S.TAVILY.reset()
        self.addCleanup(S.TAVILY.reset)

    def swap(self, target, name, value):
        p = mock.patch.object(target, name, value)
        p.start()
        self.addCleanup(p.stop)

    def on(self, who, **more):
        S.save_config({"ia_on": True, f"{who}_chave": KEYS[who], "conversa_ia": who, **more})

    def replies(self, name, *answers):
        """As respostas do provedor, uma por pedido; a última se repete."""
        left = list(answers)

        def reply(key, method, path, body=None, *_a, **_k):
            self.asked.append(body)
            got = left.pop(0) if len(left) > 1 else left[0]
            if isinstance(got, Exception):
                raise got
            return got
        self.swap(P, name, reply)

    def uses(self):
        return [(x["tipo"], x.get("erro") or "") for x in S.USAGE.read().get("ultimas") or []]


def claude(text=TEXT, stop="end_turn", results=(ZERO, CITY), searches=1, content=None):
    found = content or [{"type": "web_search_result", "url": u, "title": "t"} for u in results]
    return {"model": "claude-x", "stop_reason": stop, "usage": {"input_tokens": 10, "output_tokens": 5, "server_tool_use": {"web_search_requests": searches}},
            "content": [{"type": "text", "text": "Vou pesquisar."}, {"type": "web_search_tool_result", "content": found}, {"type": "text", "text": text}]}


class Claude(Base):
    def test_sites_pages_and_the_cut_answer(self):
        self.on("claude")
        many = [f"https://jogos.exemplo.com/{i}" for i in range(60)]
        self.replies("claude_ask", claude(TEXT[:40], "max_tokens", many))
        got = R.research(ask, "mods", ["moddb.com"], SINCE)
        self.assertEqual((self.asked[0]["tools"][0]["allowed_domains"], self.asked[0]["messages"][0]["content"][0]["text"]), (["moddb.com"], "PEDIDO"))
        self.assertEqual((got["text"], got["pages"]), (TEXT[:40], many), "a cortada volta como veio, e com todas as páginas")
        self.assertEqual(self.uses()[-1], ("assunto:claude", ""))

    def test_a_list_of_sites_it_does_not_take(self):
        self.on("claude")
        self.replies("claude_ask", claude(content={"type": "web_search_tool_result_error", "error_code": "request_too_large"}), claude())
        self.assertEqual(R.research(ask, "mods", ["moddb.com"], SINCE)["pages"], [ZERO, CITY])
        self.assertNotIn("allowed_domains", self.asked[1]["tools"][0], "vai de novo com os sites só no pedido")

    def test_the_search_never_leaves_the_request(self):
        self.on("claude")
        self.replies("claude_ask", P.ProviderError(502, "não aceitou", code=400))
        with self.assertRaises(I.AiError):
            R.research(ask, "mods", [], SINCE)
        self.assertTrue(all(b.get("tools") for b in self.asked), "sem a busca, a resposta seria de memória")

    def test_it_answered_from_memory(self):
        self.on("claude")
        self.replies("claude_ask", {**claude(searches=0), "content": [{"type": "text", "text": TEXT}]})
        with self.assertRaisesRegex(I.AiError, "sem pesquisar"):
            R.research(ask, "mods", [], SINCE)

    def test_the_search_is_down(self):
        self.on("claude")
        self.replies("claude_ask", claude(content={"error_code": "unavailable"}))
        with self.assertRaises(I.AiError):
            R.research(ask, "mods", ["moddb.com"], SINCE)
        self.assertEqual((len(self.asked), bool(self.uses()[-1][1])), (1, True))


class ChatGPT(Base):
    def answer(self, *urls, **more):
        return {"status": "completed", "model": "gpt-x", "usage": {"input_tokens": 10, "output_tokens": 5}, "output": [
            {"type": "web_search_call", "status": "completed", "action": {"type": "search", "sources": [{"type": "url", "url": u} for u in urls]}},
            {"type": "message", "content": [{"type": "output_text", "text": TEXT, "annotations": []}]}], **more}

    def test_sites_and_every_source(self):
        self.on("chatgpt")
        self.replies("openai_request", self.answer(ZERO, CITY))
        self.assertEqual(R.research(ask, "mods", ["moddb.com"], SINCE)["pages"], [ZERO, CITY])
        self.assertEqual((self.asked[0]["tools"][0]["filters"], self.asked[0]["include"]), ({"allowed_domains": ["moddb.com"]}, ["web_search_call.action.sources"]))

    def test_more_sites_than_fit_in_one_request(self):
        self.on("chatgpt")
        self.replies("openai_request", self.answer(ZERO), self.answer(CITY))
        got = R.research(ask, "mods", [f"s{i}.exemplo.com" for i in range(150)], SINCE)
        self.assertEqual([len(b["tools"][0]["filters"]["allowed_domains"]) for b in self.asked], [100, 50])
        self.assertEqual((got["pages"], len(W.read_answer(got["text"])[0])), ([ZERO, CITY], 2))

    def test_the_cut_one_and_the_refusal(self):
        self.on("chatgpt")
        self.replies("openai_request", self.answer(ZERO, status="incomplete", incomplete_details={"reason": "max_output_tokens"}), self.answer(ZERO, status="incomplete", incomplete_details={"reason": "content_filter"}))
        self.assertEqual(R.research(ask, "mods", [], SINCE)["text"], TEXT)
        with self.assertRaises(I.AiError):
            R.research(ask, "mods", [], SINCE)


class Gemini(Base):
    def test_the_real_address_behind_the_google_link(self):
        self.on("gemini")
        hidden = "https://vertexaisearch.cloud.google.com/grounding-api-redirect/abc"
        self.replies("gemini_request", {"candidates": [{"content": {"parts": [{"text": TEXT}]}, "finishReason": "MAX_TOKENS", "groundingMetadata": {
            "webSearchQueries": ["mods"], "groundingChunks": [{"web": {"uri": hidden, "title": "moddb.com"}}, {"web": {"uri": CITY}}, {}],
            "groundingSupports": [{"segment": {"text": '"nome": "Entropy: Zero 3"'}, "groundingChunkIndices": [0, 9]}, {"segment": {"text": "x"}}]}}]})
        self.swap(R, "_real_link", lambda link: ZERO if link == hidden else link)
        got = R.research(ask, "mods", ["moddb.com"], SINCE)
        self.assertEqual((got["pages"], got["cited"]), ([ZERO, CITY], [('"nome": "Entropy: Zero 3"', ZERO)]))
        self.assertEqual(self.asked[0]["tools"], [{"google_search": {}}], "a Busca do Google não tem o campo dos sites")

    def test_only_google_is_asked(self):
        google = mock.Mock()
        google.return_value.getresponse.return_value.getheader.return_value = ZERO
        self.swap(R.http.client, "HTTPSConnection", google)
        self.assertEqual((R._real_link("https://vertexaisearch.cloud.google.com/grounding-api-redirect/abc"), R._real_link(CITY)), (ZERO, CITY))
        self.assertEqual((google.call_count, google.return_value.request.call_args[0]), (1, ("HEAD", "/grounding-api-redirect/abc")))
        google.return_value.request.side_effect = OSError
        self.assertEqual(R._real_link("https://vertexaisearch.cloud.google.com/x"), "")

    def test_the_redirect_address_comes_from_the_table_and_stays_with_google(self):
        with mock.patch.object(R.tables, "address", lambda name: {"gemini_redirect": "https://novo.google.com"}[name]):
            self.assertEqual(R._real_link("https://vertexaisearch.cloud.google.com/x"), "https://vertexaisearch.cloud.google.com/x", "o velho já não é de passagem")
        data = R.tables.OTHERS.data(R.tables.ADDRESSES)
        with self.assertRaises(ValueError):
            R.tables.check_services({**data, "gemini_redirect": "https://google.com.exemplo.com"})


class Tavily(Base):
    def setUp(self):
        super().setUp()
        self.found, self.searches = [{"title": "Entropy", "url": ZERO, "content": "Saiu.", "published_date": "2026-12-26"}, {"url": "ftp://x"}, 5], []
        self.swap(tavily, "_ask", self.tavily)  # antes da chave: com ela, o módulo já pergunta a conta do mês
        self.on("claude", tavily_key="tvly-" + "a" * 30)
        self.replies("claude_ask", {**claude(), "content": [{"type": "text", "text": TEXT}]})

    def tavily(self, key, path, body=None, timeout=25):
        if body is None:  # a conta do mês
            return {"key": {"usage": 1, "limit": 1000}}
        self.searches.append(body)
        if isinstance(self.found, Exception):
            raise self.found
        return {"results": self.found, "usage": {"credits": 1}}

    def test_it_finds_and_the_ai_only_writes(self):
        self.assertEqual(R.who_searches(), "tavily")
        got = R.research(ask, "mods de 11 98765-0001", ["moddb.com"], SINCE)
        self.assertEqual({k: self.searches[0][k] for k in ("query", "start_date", "include_domains", "max_results")}, {"query": "mods de […]", "start_date": "2026-12-14", "include_domains": ["moddb.com"], "max_results": 20})
        self.assertEqual((got["pages"], "tools" in self.asked[0]), ([ZERO], False), "a IA que escreve não tem ferramenta")
        self.assertIn(f"Entropy (de 2026-12-26)\n{ZERO}\nSaiu.", self.asked[0]["messages"][0]["content"][0]["text"])

    def test_the_most_pages_of_one_search(self):
        self.assertFalse(R.research(ask, "mods", [], SINCE)["full"])
        self.found = [{"title": "x", "url": f"https://jogos.exemplo.com/{i}", "content": "x"} for i in range(tavily.most_pages())]
        self.assertTrue(R.research(ask, "mods", [], SINCE)["full"])

    def test_nothing_found_does_not_spend_the_ai(self):
        self.found = []
        self.assertEqual((W.read_answer(R.research(ask, "mods", [], SINCE)["text"]), self.asked), (([], True), []))

    def test_without_credit_the_usual_ai_searches(self):
        self.found = tavily.TavilyError(tavily.SPENT, spent=True)
        self.replies("claude_ask", claude())
        self.assertEqual(R.research(ask, "mods", [], SINCE)["pages"], [ZERO, CITY])
        self.assertTrue(self.asked[0]["tools"])


class TheRest(Base):
    def test_who_searches(self):
        self.on("claude")
        self.assertEqual(R.who_searches(), "claude")
        self.on("claude", ia_pesquisa="gemini", gemini_chave=KEYS["gemini"])
        self.assertEqual(R.who_searches(), "gemini")
        S.save_config({"openrouter_chave": "sk-or-" + "a" * 40, "ia_pesquisa": "", "conversa_ia": "openrouter"})
        self.assertEqual(R.who_searches(), "")
        with self.assertRaisesRegex(I.AiError, "Nenhuma IA daqui pesquisa"):
            R.research(ask, "mods", [], SINCE)
        S.save_config({"ia_on": False})
        self.assertEqual(R.who_searches(), "")

    def test_the_limit_of_the_day(self):
        self.on("claude")
        self.replies("claude_ask", claude())
        limit = central.DEFAULT_LIMITS["buscar"]
        for _ in range(limit):
            R.research(ask, "mods", [], SINCE)
        with self.assertRaises(R.DayIsOver):
            R.research(ask, "mods", [], SINCE)
        self.assertEqual((len(self.asked), [(u["nome"], u["hoje"]) for u in S.CENTRAL.used() if u["servico"] == "buscar"]), (limit, [("CorrerIA", limit)]))

    def test_items_without_any_source(self):
        self.on("claude")
        self.replies("claude_ask", claude(results=()))
        with self.assertRaisesRegex(I.AiError, "não disse de que páginas"):
            R.research(ask, "mods", [], SINCE)

    def home(self, data):
        self.swap(R.settings, "TOKEN", "x")
        self.swap(R.home_assistant, "ha_ais", lambda: [{"id": "ai_task.casa", "nome": "IA da casa"}])
        self.swap(R.home_assistant, "ha_post", mock.Mock(side_effect=data if isinstance(data, Exception) else None, return_value={"service_response": {"data": data}}))
        S.save_config({"ia_on": True, "conversa_ia": "ha"})

    def test_the_home_assistant_ai(self):
        self.home('{"paginas": ["' + ZERO + '"], ' + TEXT[1:])
        got = R.research(ask, "mods", [], SINCE)
        self.assertEqual((got["pages"], R.home_assistant.ha_post.call_args[0][1]["instructions"]), ([ZERO], "PEDIDO lista"))
        self.home('{"sem_pesquisa": true}')
        with self.assertRaisesRegex(I.AiError, "não pesquisa na internet"):
            R.research(ask, "mods", [], SINCE)
        self.home(None)
        with self.assertRaises(I.AiError):
            R.research(ask, "mods", [], SINCE)

    def test_the_address_of_a_site(self):
        self.on("claude")
        self.replies("claude_ask", {**claude(), "content": [{"type": "text", "text": '{"endereco": "https://nexusmods.com/"}'}]})
        self.assertEqual((R.site_address("moddb.com", "mods"), self.asked), ("moddb.com", []))
        self.assertEqual(R.site_address("nexus", "mods"), "nexusmods.com")
        self.assertNotIn("tools", self.asked[0])

    def test_the_example_answer_outside_the_house(self):
        S.save_config({"ia_on": True, "conversa_ia": "ha"})
        asked = lambda **how: W.ask_ai({**W.new_topic("a"), "assunto": "mods"}, SINCE, date(2026, 12, 29), sites=["moddb.com"], **how)  # noqa: E731
        got = R.research(asked, "mods", ["moddb.com"], SINCE)
        self.assertEqual((len(W.read_answer(got["text"])[0]), R.site_address("nexus", "mods")), (1, "nexusmods.com"))


if __name__ == "__main__":
    unittest.main()
