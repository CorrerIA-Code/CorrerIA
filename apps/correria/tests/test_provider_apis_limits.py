"""As três IAs, no limite: quantas vezes tenta e quanto espera, o que cada erro diz, as buscas e os segundos que se pagam, e a estrutura funda. Nada de rede."""
import io
import json
import struct
import unittest
import unittest.mock as mock
import urllib.error
import wave

from tests.base import import_server
import_server()
from ai import provider_apis as P  # noqa: E402


class Base(unittest.TestCase):
    def swap(self, where, name, new):
        p = mock.patch.object(where, name, new)
        p.start()
        self.addCleanup(p.stop)
        return new

    def error(self, f, *a, **k):
        with self.assertRaises(P.ProviderError) as e:
            f(*a, **k)
        return e.exception


class TheTries(Base):
    """A mesma resposta de erro, sempre: quantos pedidos saem e quanto se espera entre eles."""

    def setUp(self):
        self.slept, self.asked, self.status, self.headers, self.body = [], [], 500, {}, {}
        self.swap(P, "snooze", self.slept.append)
        self.swap(P.key_domains, "open_with_key", self.open)

    def open(self, company, req, timeout):
        self.asked.append(req.full_url)
        raise urllib.error.HTTPError(req.full_url, self.status, "x", self.headers, io.BytesIO(json.dumps(self.body).encode()))

    def tries(self, ask, status, headers=None, body=None, path="/outro", attempts=2):
        self.slept.clear()
        self.asked.clear()
        self.status, self.headers, self.body = status, headers or {}, body or {}
        e = self.error(ask, "inventada", "GET", path, attempts=attempts)
        return len(self.asked), list(self.slept), e

    def test_how_many_and_how_long(self):
        """Do 500 em diante e nos que pedem para esperar: mais duas vezes, com 1 e 2 segundos ou o que a IA pedir; num 499, não adianta."""
        for ask, busy in ((P.claude_ask, (429, 500, 529)), (P.openai_request, (429, 500, 503))):
            for status in busy:
                n, slept, e = self.tries(ask, status)
                self.assertEqual((n, slept, e.code), (3, [1, 2], status))
            n, slept, e = self.tries(ask, 499)
            self.assertEqual((n, slept, e.code, e.status), (1, [], 499, 502))
            self.assertEqual(self.tries(ask, 500)[2].status, 503)
            self.assertEqual([self.tries(ask, 500, {"retry-after": a})[1] for a in ("7", "99", "0.2", "amanhã")], [[7, 7], [30, 30], [1, 1], [1, 2]])

    def test_when_they_say_not_to_try(self):
        self.assertEqual(self.tries(P.openai_request, 500, {"x-should-retry": "false"})[0], 1)

    def test_a_model_that_left(self):
        """Só o 404 de uma conversa diz que o modelo saiu do ar."""
        gone = []
        self.swap(P, "on_disappear", gone.append)
        for ask, path in ((P.claude_ask, "/messages"), (P.openai_request, "/responses")):
            for status, where in ((404, path), (400, path), (404, "/models")):
                self.tries(ask, status, path=where)
        self.assertEqual(gone, ["claude", "chatgpt"])


class TheErrors(Base):
    def test_what_openai_says(self):
        body = json.dumps({"error": {"code": "c1", "type": "t1", "message": "texto longo"}}).encode()
        self.assertEqual(P.openai_error(418, body, 0, "/x").technical, "A OpenAI recusou o pedido (418, c1 t1): texto longo")
        self.assertEqual(P.openai_error(418, b'{"error": {"code": "c1"}}', 0, "/x").technical, "A OpenAI recusou o pedido (418, c1)")
        self.assertEqual(P.openai_error(500, body, 0, "/x").status, 503)

    def test_what_google_says(self):
        """O «acabou a cota» vale pelo nome, com qualquer número."""
        says = lambda code, **err: P.google_error(code, json.dumps({"error": err}).encode()).status  # noqa: E731
        self.assertEqual([says(400, status="RESOURCE_EXHAUSTED"), says(400, status="PERMISSION_DENIED"), says(400), says(500)], [429, 503, 502, 503])

    def test_how_long_to_wait(self):
        self.assertEqual([P.ProviderError(429, "x", w).waits for w in (7, None, 0)], [7, 0, 0])

    def test_the_answer_that_failed(self):
        self.swap(P, "without_test_parts", lambda company, body, ask, *a: {"status": "failed", "error": error})
        for error, says in (({"code": "c1", "message": "caiu"}, "A resposta do ChatGPT falhou: c1 caiu"), ({}, "A resposta do ChatGPT falhou:")):
            self.assertEqual(self.error(P.openai_answer, "k", {}).technical, says)

    def test_a_refusal(self):
        answer = lambda **k: {"model": "gpt-x", "output": [{"type": "message", "content": [k]}]}  # noqa: E731
        says = lambda r: self.error(P._check_chatgpt, r, "gpt-y").technical.rsplit("(", 1)[1]  # noqa: E731
        self.assertEqual([says(answer(type="refusal", refusal="não posso")), says(answer(type="refusal"))], ["não posso)", "sem motivo)"])
        filtered = {"status": "incomplete", "incomplete_details": {"reason": "content_filter"}, "output": []}
        self.assertEqual(says(filtered), "content_filter)")
        ok = answer(type="output_text", text="Oi")
        self.assertEqual([P._check_chatgpt(r, "gpt-y")[3] for r in (ok, {**ok, "model": None})], ["gpt-x", "gpt-y"])

    def test_why_gemini_said_nothing(self):
        for r, says in (({"candidates": [{"finishReason": "SAFETY"}], "promptFeedback": {"blockReason": "OTHER"}}, "(SAFETY)."), ({"promptFeedback": {"blockReason": "OTHER"}}, "(OTHER)."), ({}, "resposta.")):
            self.swap(P, "gemini_generate", lambda *a, r=r: r)
            self.assertTrue(str(self.error(P.generate_gemini, "k", "m", "oi")).endswith(says))


class TheAnswers(Base):
    def test_the_audio(self):
        """O cabeçalho do .wav, conferido por quem lê .wav: 16 mil por segundo, 16 bits, uma voz."""
        pcm = b"\1\2" * 800
        data = P.wav(pcm)
        with wave.open(io.BytesIO(data)) as w:
            self.assertEqual((w.getframerate(), w.getsampwidth(), w.getnchannels(), w.readframes(9999)), (16000, 2, 1, pcm))
        self.assertEqual((struct.unpack("<I", data[4:8])[0], struct.unpack("<I", data[28:32])[0]), (len(data) - 8, 32000))

    def test_what_is_not_a_part(self):
        """Uma linha torta no meio não leva a resposta."""
        word = lambda voice, text: {"type": "word_info", "speaker": voice, "text": text}  # noqa: E731
        self.assertEqual(P._voices([{"annotations": [5, {"type": "outra", "text": "x"}, word("spk:0", "oi"), word("spk:1", "olá"), word("spk:1", "Ana")]}, {"text": "fim"}]),
                         [{"voz": 0, "texto": "oi"}, {"voz": 1, "texto": "olá Ana"}, {"voz": 0, "texto": "fim"}])
        self.swap(P, "gemini_request", lambda *a, **k: {"status": "completed", "steps": [5, {"type": "outro", "content": [{"type": "text", "text": "x"}]}, {"type": "model_output", "content": [7, {"type": "som", "text": "y"}, {"type": "text", "text": "oi"}]}]})
        self.swap(P, "_with_current", lambda company, kind, ask: ask("m"))
        self.assertEqual(P.transcribe("k", b"ab")[0], "oi")
        self.assertEqual(P._candidate({"candidates": [3, {"content": {"parts": [5, {"text": "pensando", "thought": True}, {"text": "oi"}]}}]})[1], "oi")
        block = lambda kind, content: {"type": kind, "content": content}  # noqa: E731
        found = {"type": "web_search_result", "url": "https://a.exemplo.com", "title": "A"}
        got = P._claude_sources([block("web_search_tool_result", [5, found]), block("web_search_tool_result", {"type": "web_search_tool_result_error"}), block("outro", [{**found, "url": "https://b.exemplo.com"}]), {"type": "text", "citations": [5]}])
        self.assertEqual([s["url"] for s in got], ["https://a.exemplo.com"])

    def test_the_searches_that_are_paid(self):
        """Cada pergunta que o Gemini fez ao Google; no ChatGPT, só a busca, e não a página aberta."""
        web = {"groundingChunks": [{"web": {"uri": "https://a.exemplo.com"}}]}
        for meta, n in (({**web, "webSearchQueries": ["a", "b", "c"]}, 3), (web, 1), ({}, 0)):
            self.swap(P, "gemini_generate", lambda *a, meta=meta: {"candidates": [{"content": {"parts": [{"text": "oi"}]}, "groundingMetadata": meta}]})
            self.assertEqual(P.fetch("k", "m", "?")["uso"]["buscas"], n)
        call = lambda kind: {"type": "web_search_call", "action": {"type": kind}}  # noqa: E731
        self.assertEqual(P.usage_chatgpt({"output": [call("search"), call("open_page"), call("search")]})["buscas"], 2)

    def test_the_model_that_answered(self):
        for said, model in (("claude-x", "claude-x"), (None, "claude-y")):
            self.swap(P, "claude_ask", lambda *a, **k: {"model": said, "stop_reason": "end_turn", "content": [{"type": "text", "text": "oi"}]})
            self.assertEqual(P.search_claude("k", "claude-y", "?")["modelo"], model)

    def test_the_links_in_the_middle(self):
        """A citação sai do texto, também a do começo; a que não é um link, ou que aponta para fora do texto, fica."""
        text = "[x](https://a.exemplo.com) Chove hoje [y](https://b.exemplo.com) em casa"
        start, end = text.index(" [y]") + 1, text.index(" em casa")
        cites = [{"start_index": 0, "end_index": 26}, {"start_index": start, "end_index": end}, {"start_index": 27, "end_index": 32}, {"start_index": 0, "end_index": 999}, {"start_index": None, "end_index": 5}, {"start_index": 3}]
        self.assertEqual(P._strip_citation(text, cites), " Chove hoje em casa")

    def test_the_minutes_of_a_speech(self):
        """Sem o tempo na resposta, a conta é pelo tamanho: 32 mil bytes por segundo."""
        self.swap(P.official_prices, "extra_price", lambda *a: .6)
        self.swap(P, "speech_model", lambda c: "m")
        self.swap(P, "openai_request", lambda *a, **k: {"text": "oi"})
        self.assertEqual(P.transcribe_chatgpt("k", b"a" * 1_920_000)[1]["usd"], .6)


class TheShape(Base):
    def test_how_many_fields(self):
        field = {"selector": {"text": {}}}
        self.assertEqual(len(P.schema({f"c{n}": field for n in range(60)})[0]["properties"]), 60)
        for bad in ({f"c{n}": field for n in range(61)}, {}, [1], None):
            with self.assertRaises(ValueError):
                P.schema(bad)

    def test_how_deep(self):
        """Um objeto dentro do outro, até cinco."""
        def nest(n):
            return {"c": {"selector": {"object": {"fields": nest(n - 1)}}}} if n else {"c": {"selector": {"text": {}}}}
        P.schema(nest(5))
        with self.assertRaisesRegex(ValueError, "fundo demais"):
            P.schema(nest(6))

    def test_what_the_person_wrote_of_a_field(self):
        """A explicação do campo vem antes da que o objeto livre já tem."""
        said = P.schema({"c": {"selector": {"object": {}}, "description": "As notas"}})[0]["properties"]["c"]["description"]
        plain = P.schema({"c": {"selector": {"object": {}}}})[0]["properties"]["c"]["description"]
        self.assertEqual(said, "As notas " + plain)


class ThePrices(Base):
    def test_which_prices(self):
        """Os preços do models.dev só passam na frente da tabela quando ela está velha e eles são de um dia depois."""
        self.swap(P.official_prices, "read_on", lambda company: "2026-11-08")
        for stale, day, first in ((True, "2026-11-09", True), (True, "2026-11-08", False), (False, "2026-11-09", False)):
            self.swap(P.official_prices, "is_stale", lambda *a, stale=stale: stale)
            with mock.patch.dict(P.LATEST_DAY, day=day):
                self.assertIs(P._use_latest("claude", None), first)
