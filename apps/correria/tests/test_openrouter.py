"""O OpenRouter ao lado do Claude, do Gemini e do ChatGPT: a chave, o uso do dia, a lista de modelos, o gerar, os erros (402, 429, 404), a outra IA
do limite do dia, a central dos outros apps e a Conversa. Sem rede: um OpenRouter de mentira, montado pela documentação (openrouter.ai/docs, dezembro
de 2026). Dados inventados (Ana, Beto)."""
import json
import time
import unittest
import unittest.mock as mock
from datetime import date, datetime

from tests.base import FakeServer, import_server
from tests import test_direct as TD
from tests.test_central import CLAUDE, GEMINI, Base

S = import_server()
from ai import direct as D  # noqa: E402
from ai import model_list as MD  # noqa: E402
from ai import openrouter_limits as L  # noqa: E402
from ai import openrouter as O  # noqa: E402
from ai import openrouter_chat as OC  # noqa: E402
from ai import provider_apis as P  # noqa: E402
from shared.live_tables import bundled  # noqa: E402

KEY = "sk-or-v1-" + "0a" * 32
GLM, NEMOTRON, PAID = "z-ai/glm-5.3:free", "nvidia/nemotron-3.5-super-vl:free", "openai/gpt-6.2-sol"


def model(id_, name, images=False, tools=True, **extra):
    """Um modelo como o OpenRouter manda na lista (GET /models/user)."""
    return dict({"id": id_, "name": name, "architecture": {"input_modalities": ["text", *(["image"] if images else [])], "output_modalities": ["text"]},
                 "supported_parameters": ["max_tokens", "reasoning", *(["tools", "tool_choice"] if tools else [])], "expiration_date": None,
                 "pricing": {"prompt": "0", "completion": "0"}}, **extra)


MODELS = [model(PAID, "OpenAI: GPT-6.2 Sol", images=True, pricing={"prompt": "0.000002", "completion": "0.00001"}), model(PAID + ":batch", "OpenAI: GPT-6.2 Sol (batch)"),
          model(GLM, "Z.ai: GLM 5.3 (free)"), model("~z-ai/glm-latest:free", "Z.ai: GLM Latest (free)"), model(NEMOTRON, "NVIDIA: Nemotron 3.5 Super VL (free)", images=True),
          model("google/gemma-4-26b-a4b-it:free", "Google: Gemma 4 26B A4B  (free)", images=True), model("ana/old-1:free", "Ana: Old (free)", expiration_date="2026-01-31"),
          model("ana/talk-1:free", "Ana: Talk (free)", tools=False), model("openrouter/auto", "Auto Router", images=True), model(O.FREE, "Free Models Router", images=True)]


def answer(text=None, *calls, stop=None, who=GLM, cost=0, **message):
    usage = {"prompt_tokens": 1000, "completion_tokens": 200, "total_tokens": 1200, "cost": cost, "prompt_tokens_details": {"cached_tokens": 300}}
    return {"id": "gen-1", "object": "chat.completion", "model": who, "usage": usage, "choices": [
        {"index": 0, "finish_reason": stop or ("tool_calls" if calls else "stop"),
         "message": dict({"role": "assistant", "content": text}, **({"tool_calls": list(calls)} if calls else {}), **message)}]}


def call(name, args=None, i="call_1", raw=None):
    return {"id": i, "type": "function", "function": {"name": name, "arguments": raw if raw is not None else json.dumps(args or {})}}


def error(status, message="motivo", headers=None, **metadata):
    return status, {"error": {"code": status, "message": message, **({"metadata": metadata} if metadata else {})}}, headers or {}


def day_limit(hours=5):
    return error(429, "Rate limit exceeded", {"X-RateLimit-Limit": "50", "X-RateLimit-Remaining": "0", "X-RateLimit-Reset": str(int((time.time() + hours * 3600) * 1000))})


class FakeOpenRouter(FakeServer):
    """As respostas da conversa saem da fila (um dict é 200; uma tupla, (status, corpo, cabeçalhos))."""

    def __init__(self, *queue):
        self.queue, self.models = list(queue), MODELS
        self.key_info = {"label": "sk-or-v1-0a0...a0a", "is_free_tier": True, "is_management_key": False, "free_model_daily_requests": {"used": 12, "limit": 50, "remaining": 38}}

        def only_with_key(give):
            return lambda h, c: (200, {"data": give()}) if h.headers.get("Authorization") == "Bearer " + KEY else (401, {"error": {"message": "User not found.", "code": 401}})
        super().__init__({"/key": only_with_key(lambda: self.key_info), "/models/user": only_with_key(lambda: self.models),
                          "/chat/completions": lambda h, c: (lambda x: x if isinstance(x, tuple) else (200, x))(self.queue.pop(0))})

    def bodies(self):
        return [p[3] for p in self.requests if p[1] == "/chat/completions"]


class WithOpenRouter:
    def openrouter(self, *queue):
        self.fake = FakeOpenRouter(*queue)
        self.addCleanup(self.fake.close)
        self.addCleanup(O.DAY.clear)
        O.DAY.clear()
        p = mock.patch.object(O, "API", self.fake.url)
        p.start()
        self.addCleanup(p.stop)
        return self.fake


class TestRequests(WithOpenRouter, unittest.TestCase):
    def setUp(self):
        self.slept = []
        p = mock.patch.object(P, "snooze", self.slept.append)
        p.start()
        self.addCleanup(p.stop)

    def test_every_request_asks_for_privacy_and_nothing_paid(self):
        fake = self.openrouter(answer("Olá, Beto."))
        data, used, who = P.generate("openrouter", KEY, O.FREE, "Diga olá")
        self.assertEqual((data, who), ("Olá, Beto.", GLM))
        self.assertEqual(used, {"entrada": 700, "saida": 200, "cache_lida": 300, "modelo": GLM, "usd": 0.0})
        body = fake.bodies()[0]
        self.assertEqual((body["model"], body["provider"], body["messages"]), (O.FREE, {"data_collection": "deny"}, [{"role": "user", "content": "Diga olá"}]))
        self.assertEqual(set(body), {"model", "messages", "max_tokens", "reasoning", "provider"}, "nem busca na web, nem plugin, nem outro modelo de reserva")
        self.assertEqual(fake.requests[0][2]["Authorization"], "Bearer " + KEY)
        self.assertNotIn(KEY, fake.requests[0][1] + json.dumps(body))

    def test_the_cost_is_what_openrouter_charged(self):
        self.assertEqual([P.provider(m) for m in (GLM, O.FREE, PAID, "google/gemini-helium", "gpt-6.2-sol")], ["openrouter"] * 4 + ["chatgpt"])
        self.openrouter(answer("Oi.", who=PAID, cost=0.0031))
        used = P.generate("openrouter", KEY, PAID, "x")[1]
        self.assertEqual(P.account(PAID, used), (0.0031, []))
        no_cost = answer("Oi.", who=PAID)
        del no_cost["usage"]["cost"]
        self.assertEqual(P.account(PAID, O.usage(no_cost, PAID)), (0.0, [PAID]), "sem o custo, o Uso da IA diz que falta")

    def test_a_photo_goes_and_pdf_and_search_do_not(self):
        fake = self.openrouter(answer("Uma nota."))
        photo = {"nome": "nota.jpg", "tipo": "image/jpeg", "base64": "/9j/4AAQ"}
        self.assertEqual(P.generate("openrouter", KEY, O.FREE, "O que é?", attachments=[photo])[0], "Uma nota.")
        self.assertEqual(fake.bodies()[0]["messages"][0]["content"], [{"type": "text", "text": "O que é?"}, {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,/9j/4AAQ"}}])
        for make, phrase in ((lambda: P.generate("openrouter", KEY, O.FREE, "x", attachments=[dict(photo, tipo="application/pdf")]), "não lê PDF"),
                             (lambda: P.generate("openrouter", KEY, O.FREE, "x", do_research=True), "não pesquisa na internet"), (lambda: P.do_research("openrouter", KEY, O.FREE, "x"), "não pesquisa na internet")):
            with self.assertRaisesRegex(P.ProviderError, phrase) as e:
                make()
            self.assertEqual(e.exception.status, 400)
        self.assertEqual(len(fake.requests), 1, "nada disso sai daqui: os dois gastam crédito")

    def test_the_format_and_the_second_chance(self):
        structure = {"nome": {"required": True, "selector": {"text": {}}}, "extra": {"selector": {"object": {}}}}
        fake = self.openrouter(answer("Claro! Aqui está."), answer('```json\n{"nome": "Furadeira", "extra": "{\\"cor\\": \\"azul\\"}"}\n```'), answer('{"outro": 1}'), answer("não sei"))
        data, used, _ = P.generate("openrouter", KEY, O.FREE, "Leia", structure)
        self.assertEqual((data, used["saida"]), ({"nome": "Furadeira", "extra": {"cor": "azul"}}, 400), "os tokens das duas")
        self.assertIn('"nome"', fake.bodies()[0]["messages"][0]["content"])
        with self.assertRaisesRegex(P.ProviderError, "fora do formato") as e:
            P.generate("openrouter", KEY, O.FREE, "Leia", structure)
        self.assertEqual((e.exception.usage["saida"], len(fake.bodies())), (400, 4))

    def test_refused_and_cut(self):
        for a, phrase in ((answer(stop="content_filter"), "não quis responder"), (answer(refusal="não posso"), "não quis responder"), (answer("pela meta", stop="length"), "grande demais")):
            self.openrouter(a)
            with self.assertRaisesRegex(P.ProviderError, phrase) as e:
                P.generate("openrouter", KEY, O.FREE, "x")
            self.assertEqual(e.exception.usage["saida"], 200)

    def errors(self, queue, model_=O.FREE):
        self.slept.clear()
        self.openrouter(*queue)
        with self.assertRaises(O.OpenRouterError) as e:
            P.generate("openrouter", KEY, model_, "x")
        self.assertNotIn(KEY, str(e.exception) + e.exception.technical)
        self.assertEqual(D.sentence(e.exception), str(e.exception), "a frase vai para a pessoa como está")
        return e.exception

    def test_429_day_minute_and_busy_model(self):
        e = self.errors([day_limit()])
        end = datetime.fromtimestamp(time.time() + 5 * 3600)
        self.assertEqual((e.status, e.limit, self.slept), (429, "day", []))
        self.assertRegex(str(e), r"^O limite de pedidos grátis do OpenRouter acabou\. Recomeça (hoje|amanhã) às \d\d:\d\d\.$")
        self.assertIn(f"{end:%H:}", str(e))
        self.assertAlmostEqual(e.waits, 5 * 3600, delta=5)
        e = self.errors([error(429, "Rate limit exceeded", {"X-RateLimit-Reset": str(int((time.time() + 40) * 1000))})])
        self.assertEqual((e.limit, self.slept), ("minute", []), "esperar aqui prenderia a conversa")
        self.assertIn(f"{O.LIMITS['por_minuto']} pedidos grátis por minuto", str(e), "sem o número, o da tabela")
        e = self.errors([error(429, "Rate limit exceeded: free-models-per-min", {"X-RateLimit-Limit": "35", "X-RateLimit-Reset": str(int((time.time() + 40) * 1000))})])
        self.assertIn("35 pedidos grátis por minuto", str(e), "o que ele disse na recusa")
        self.assertEqual(O.DAY.per_minute, 35)
        e = self.errors([error(429, "Rate limit reached: new accounts are limited to", {"X-RateLimit-Reset": str(int((time.time() + 40) * 1000))})], PAID)
        self.assertEqual((e.limit, str(e)), ("minute", "O OpenRouter recebeu pedidos demais de uma vez. Espere um minuto e tente de novo."), "o pago não tem o limite dos grátis")
        busy = error(429, "Provider returned error", {"Retry-After": "7"}, provider_code="rate_limited")
        e = self.errors([busy, busy])
        self.assertEqual((e.limit, self.slept), ("model", [7]), "uma nova tentativa, que no automático vai para outro modelo")
        self.assertIn("cheio agora", str(e))
        self.openrouter(busy, answer("Agora foi."))
        self.assertEqual(P.generate("openrouter", KEY, O.FREE, "x")[0], "Agora foi.")
        # o limite do dia contado dentro da resposta, sem os cabeçalhos
        e = self.errors([(200, {"error": {"code": 429, "message": "Rate limit exceeded: free-models-per-day"}})])
        self.assertEqual((e.limit, e.waits <= 86400), ("day", True))

    def test_402_free_and_paid(self):
        e = self.errors([error(402, "Insufficient credits")])
        self.assertEqual((e.status, e.limit, self.slept), (503, "credit", []))
        self.assertIn("negativo", str(e))
        self.assertIn("Acabou o crédito", str(self.errors([error(402, "Insufficient credits")], PAID)))

    def test_the_other_errors(self):
        for queue, phrase, slept in (([error(401, "User not found.")], "recusou a chave", []), ([error(403, "x", limit_source="openrouter_key_limit")], "limite de gasto da chave", []),
                                     ([error(403, "x", reasons=["violence"])], "não quis responder", []), ([error(403, "blocked")], "As regras da sua conta", []),
                                     ([error(400, "x", error_type="context_length_exceeded")], "grande demais para esse modelo", []), ([error(400)], "não aceitou o pedido", []),
                                     ([error(503), error(503)], "fora do ar", [2]), ([(200, {"error": {"code": 502, "message": "caiu"}})] * 2, "fora do ar", [2]),
                                     ([{"choices": [{"finish_reason": "error", "error": {"code": 502, "message": "caiu"}, "message": {"content": "meta"}}]}] * 2, "fora do ar", [2])):
            self.assertIn(phrase, str(self.errors(queue)))
            self.assertEqual(self.slept, slept, phrase)
        with self.assertRaisesRegex(P.ProviderError, "Falta a chave do OpenRouter"):
            P.generate("openrouter", "", O.FREE, "x")
        with mock.patch.object(O, "API", "http://127.0.0.1:9"), self.assertRaisesRegex(P.ProviderError, "O OpenRouter não respondeu"):
            P.generate("openrouter", KEY, O.FREE, "x")

    def test_a_model_that_is_gone_or_trains_with_the_data(self):
        with mock.patch.object(P, "on_disappear") as gone:
            for e in (self.errors([error(404, "No endpoints found")], GLM), self.errors([error(400, "x/y is not a valid model ID")], GLM)):
                self.assertEqual((e.code, self.slept), (404, []))
                self.assertIn("sem guardar ou treinar", str(e))
            self.assertEqual(gone.call_args_list, [mock.call("openrouter")] * 2)
            gone.reset_mock()
            self.openrouter(error(404), answer("Outro modelo."))
            self.assertEqual(P.generate("openrouter", KEY, O.FREE, "x")[0], "Outro modelo.", "no automático, a segunda tentativa vai para outro")
            gone.assert_not_called()

    def test_the_cap_of_the_answer_wins(self):
        self.openrouter(error(429, "Rate limit exceeded", {"X-RateLimit-Limit": "80", "X-RateLimit-Reset": str(int((time.time() + 5 * 3600) * 1000))}))
        O.check_key(KEY)
        with self.assertRaises(O.OpenRouterError):
            P.generate("openrouter", KEY, O.FREE, "x")
        self.assertEqual({k: O.DAY.show()[k] for k in ("usados", "limite")}, {"usados": 80, "limite": 80})

    def test_the_table(self):
        good = bundled(L.TABLE)
        self.addCleanup(O.use_table, good)
        L.check_table(good)
        for change in ({"por_minuto": 0}, {"por_dia": True}, {"por_dia": 2000}, {"creditos": "10"}, {"automatico": "gemini-helium"}, {"automatico": "openrouter/../x"}):
            with self.subTest(change), self.assertRaises(ValueError):
                L.check_table({**good, **change})
        with self.assertRaises(ValueError):
            L.check_table([])
        O.use_table({**good, "automatico": "openrouter/novo-gratis", "por_minuto": 40})
        self.assertEqual((O.FREE, O.is_free("openrouter/novo-gratis"), O.is_free("openrouter/free"), O.name_from_id("openrouter/novo-gratis"), O.LIMITS["por_minuto"]), ("openrouter/novo-gratis", True, False, "Grátis automático", 40))

    def test_the_day_usage(self):
        fake = self.openrouter(answer("a"), answer("b", who=PAID), day_limit())
        self.assertIsNone(O.DAY.show())
        O.check_key(KEY)
        self.assertEqual({k: O.DAY.show()[k] for k in ("usados", "limite")}, {"usados": 12, "limite": 50})
        self.assertRegex(O.DAY.show()["vira"], r"^\d\d:00$|^\d\d:30$")
        P.generate("openrouter", KEY, O.FREE, "x")
        P.generate("openrouter", KEY, PAID, "x")
        self.assertEqual(O.DAY.show()["usados"], 13, "o pago não conta no limite dos grátis")
        with self.assertRaises(O.OpenRouterError):
            P.generate("openrouter", KEY, O.FREE, "x")
        self.assertEqual(O.DAY.show()["usados"], 50, "o OpenRouter disse que acabou")
        with mock.patch.object(O.DAY, "now", lambda: time.time() + 86400):
            self.assertEqual(O.DAY.show()["usados"], 0, "o dia de Londres virou")
        fake.key_info = {"is_free_tier": True}
        O.check_key(KEY)
        self.assertEqual(O.DAY.show()["limite"], O.LIMITS["por_dia"], "sem o número, quem nunca comprou crédito fica com o da tabela")
        fake.key_info = {"is_free_tier": False}
        O.check_key(KEY)
        self.assertIsNone(O.DAY.show(), "a conta sem esse limite não tem o que mostrar")
        fake.key_info = {"is_management_key": True}
        with self.assertRaisesRegex(P.ProviderError, "só administra a conta"):
            O.check_key(KEY)

    def test_today_or_tomorrow(self):
        now = datetime(2026, 12, 29, 20, 30).timestamp()
        self.assertEqual((O.reset_text(now + 1800, now), O.reset_text(now + 12 * 3600, now)), ("hoje às 21:00", "amanhã às 08:30"))


class TestModels(unittest.TestCase):
    def test_only_the_ones_that_work_here(self):
        items, served = O.read_models(MODELS, date(2026, 12, 29))
        self.assertEqual([(x["id"], x["nome"], x.get("fotos", False), x.get("pago", False)) for x in items], [
            (O.FREE, "Grátis automático", True, False), ("google/gemma-4-26b-a4b-it:free", "Google: Gemma 4 26B A4B", True, False),
            (NEMOTRON, "NVIDIA: Nemotron 3.5 Super VL", True, False), (GLM, "Z.ai: GLM 5.3", False, False), (PAID, "OpenAI: GPT-6.2 Sol", True, True)])
        self.assertIn("ana/talk-1:free", served, "responde, mesmo sem servir aqui")

    def test_the_ids(self):
        self.assertEqual([MD.is_valid("openrouter", i) for i in (GLM, O.FREE, PAID, "~z-ai/glm-latest:free", "gpt-6.2-sol", "a/b c", "../x", None)], [True] * 3 + [False] * 5)
        self.assertEqual([MD.name_from_id(i) for i in (GLM, O.FREE, PAID)], ["glm-5.3", "Grátis automático", "gpt-6.2-sol"])


class Server(WithOpenRouter, Base):
    def post(self, route, body):
        from tests.test_server import request_url
        st, r = request_url(self.url + "/api/" + route, "POST", body)
        return st, json.loads(r or b"{}")

    def with_key(self, *queue, **config):
        fake = self.openrouter(*queue)
        self.assertEqual(self.post("central/chave", {"provedor": "openrouter", "chave": KEY})[0], 200)
        if config:
            S.save_config(config)
        return fake


class TestServer(Server):
    def test_the_key(self):
        self.openrouter()
        self.assertEqual(self.post("central/chave", {"provedor": "openrouter", "chave": "sk-proj-" + "a" * 40})[1]["erro"], "Essa chave parece incompleta. A chave do OpenRouter começa com sk-or-.")
        self.assertEqual(self.post("central/chave", {"provedor": "chatgpt", "chave": KEY})[1]["erro"], "Essa chave é do OpenRouter. A do ChatGPT vem de platform.openai.com.")
        st, r = self.post("central/chave", {"provedor": "openrouter", "chave": "sk-or-v1-" + "e" * 64})
        self.assertEqual((st, r["erro"]), (400, "O OpenRouter recusou a chave: confira em Configurações › Integrações › OpenRouter."))
        st, r = self.post("central/chave", {"provedor": "openrouter", "chave": KEY})
        card = r["central"]["openrouter"]
        self.assertEqual((st, card["chave"], card["modelo"], card["pagos"], card["reserva"]), (200, "••••" + KEY[-4:], O.FREE, False, ""))
        self.assertEqual((card["hoje"]["usados"], card["hoje"]["limite"]), (12, 50))
        self.assertEqual([(m["nome"], m.get("compara")) for m in card["modelos"]], [("Grátis automático", "lê fotos"), ("Google: Gemma 4 26B A4B", "lê fotos"),
                                                                                    ("NVIDIA: Nemotron 3.5 Super VL", "lê fotos"), ("Z.ai: GLM 5.3", None)])
        self.assertNotIn(KEY, json.dumps(r))
        self.assertEqual(self.fake.bodies(), [], "o Salvar e testar não gasta nenhum pedido do dia")
        self.assertIn({"id": "openrouter", "nome": "OpenRouter API", "modelo": "Grátis automático", "pesquisa": False, "imagens": True}, r["conversa_ia"]["opcoes"])
        self.assertEqual(S.who_answers(), "ha", "só a chave não muda quem responde")
        card = self.post("central/chave", {"provedor": "openrouter", "chave": ""})[1]["central"]["openrouter"]
        self.assertEqual((card["chave"], card["hoje"]), ("", None))

    def test_only_who_manages_changes_the_key(self):
        self.assertTrue(S.touches_key({"openrouter_chave": ""}))

    def test_choosing_a_model(self):
        fake = self.with_key(answer('{"ok": true}'), error(404, "No endpoints found matching your data policy"))
        st, r = self.post("central/modelo", {"provedor": "openrouter", "modelo": GLM})
        self.assertEqual((st, r["central"]["openrouter"]["modelo"], fake.bodies()[0]["model"]), (200, GLM, GLM))
        self.assertEqual((S.USAGE.summary()["ultimas"][0]["tipo"], S.state_cost()["tipos"][0]["usd"], S.state_cost()["tipos"][0]["ia"]), ("teste:openrouter", 0.0, "openrouter"))
        st, r = self.post("central/modelo", {"provedor": "openrouter", "modelo": NEMOTRON})
        self.assertEqual((st, r["erro"]), (400, "Nenhuma empresa oferece esse modelo agora sem guardar ou treinar com o que você escreve. Continua o Z.ai: GLM 5.3."))
        self.assertEqual(S.load_config()["openrouter_modelo"], GLM)
        for other in (PAID, "novo"):
            self.assertEqual(self.post("central/modelo", {"provedor": "openrouter", "modelo": other}), (400, {"erro": "Modelo desconhecido."}), other)

    def test_the_paid_ones_only_with_the_option(self):
        self.with_key(answer('{"ok": true}', who=PAID, cost=0.002), openrouter_pagos=True)
        self.assertEqual(S.app_state()["central"]["openrouter"]["modelos"][-1], {"id": PAID, "nome": "OpenAI: GPT-6.2 Sol", "fotos": True, "pago": True, "preco": [2.0, 10.0], "compara": "pago · lê fotos"})
        self.assertEqual(self.post("central/modelo", {"provedor": "openrouter", "modelo": PAID})[0], 200)
        self.assertEqual(S.state_cost()["mes"], 0.002)
        S.save_config({"openrouter_pagos": False})
        self.assertEqual(S.load_config()["openrouter_modelo"], O.FREE, "desligou os pagos: nada mais gasta")
        self.assertEqual(self.public_item["ia"][0]["modelo"], O.FREE)

    def test_a_model_gone_goes_back_to_the_automatic(self):
        fake = self.with_key(answer('{"ok": true}'))
        self.post("central/modelo", {"provedor": "openrouter", "modelo": GLM})
        fake.models = [m for m in MODELS if m["id"] != GLM] + [model("ana/new-1:free", "Ana: New (free)")]
        S.renew_models("openrouter")
        card = S.app_state()["central"]["openrouter"]
        self.assertEqual((card["modelo"], card["saiu"]), (O.FREE, {"de": "glm-5.3", "para": "Grátis automático"}))
        self.assertNotIn("linhas", card, "a lista dele muda toda semana: nenhum é novidade")

    def test_the_choices(self):
        self.with_key()
        S.save_config({"conversa_ia": "openrouter", "ia_fotos": "openrouter"})
        c = S.load_config()
        self.assertEqual((S.who_answers(c), S.ai_of(c, "fotos"), S.ai_of(c, "pesquisa")), ("openrouter", ("openrouter", ""), ("openrouter", "")))
        m = S.conversation_engine("whatsapp")
        self.assertEqual((type(m), m.key, m.model, m.kind), (OC.OpenRouter, KEY, O.FREE, "whatsapp:openrouter"))
        for body, phrase in (({"ia_pesquisa": "openrouter"}, "não pesquisa na internet"), ({"openrouter_reserva": "claude"}, "Falta a chave do Claude"),
                             ({"openrouter_reserva": "openrouter"}, "Escolha quem responde"), ({"openrouter_reserva": ["x"]}, "Escolha quem responde")):
            with self.assertRaisesRegex(ValueError, phrase):
                S.save_config(body)
        with self.assertRaisesRegex(S.ia.AiError, "Escolha outra IA em Configurações › Integrações › IA › Para pesquisar na internet"):
            S.research_internet("preço do pão")
        self.assertIn('"openrouter_modelo": "Grátis automático"', S.options_text())
        self.assertNotIn("openrouter_mais_novo", S.options_text())
        self.assertIn('"nome":"OpenRouter grátis","periodo":"dia","usadas":12,"limite":50,"restam":38', S.quotas_text())

    def test_the_day_usage_is_read_again_when_old(self):
        fake = self.with_key()
        reads = lambda: sum(p[1] == "/key" for p in fake.requests)  # noqa: E731
        c = S.load_config()
        O.DAY.clear()
        S.refresh_day_usage(c, wait=True)
        S.refresh_day_usage(c, wait=True)
        self.assertEqual((reads(), O.DAY.show()["usados"]), (2, 12), "a do Salvar e testar e uma só depois")
        with mock.patch.object(O, "API", "http://127.0.0.1:9"), mock.patch.object(O.DAY, "now", lambda: time.time() + 600), mock.patch.object(S, "log") as log:
            S.refresh_day_usage(c, wait=True)
        self.assertIn("não consegui ler o uso do dia", str(log.call_args_list[0]))

    def test_the_other_ai_after_the_day_limit(self):
        """O limite do dia passa para a outra IA só com a escolha da pessoa, e a resposta diz quem respondeu."""
        self.with_key(claude_chave=CLAUDE)
        S.save_config({"conversa_ia": "openrouter"})
        seen = []

        class Agent:
            def answer(self, hist, person, channel, client, info=None, engine=None, **kw):
                seen.append(engine)
                if isinstance(engine, OC.OpenRouter):
                    info["usou"] = [{"ferramenta": x} for x in self.did]
                    raise O.OpenRouterError(429, "O limite de pedidos grátis do OpenRouter acabou.", self.limit)
                return {"resposta": "Hoje são 3 contas.", "pendente": [], "apps": []}
        ask = lambda: S.agent_answer([{"papel": "eu", "texto": "e hoje?"}], {"nome": "Ana"}, "correria", "CorrerIA", {})  # noqa: E731
        agent = Agent()
        agent.did, agent.limit = [], "day"
        with mock.patch.object(S, "AGENT", agent), mock.patch.object(S.TOOL_DEF, "every_one", return_value=[{"id": "gerencia_resumo", "grava": False}, {"id": "casa_comando", "grava": True}]):
            with self.assertRaisesRegex(S.DirectError, "O limite de pedidos grátis do OpenRouter acabou"):
                ask()
            self.assertEqual(len(seen), 1, "sem a escolha, nenhuma outra responde")
            S.save_config({"openrouter_reserva": "claude"})
            agent.did = ["gerencia_resumo"]
            self.assertEqual(ask()["resposta"], "O limite de hoje do OpenRouter acabou. Quem respondeu foi o Claude API.\n\nHoje são 3 contas.")
            self.assertIsInstance(seen[-1], D.Claude)
            S.save_config({"openrouter_reserva": "ha"})
            self.assertTrue(ask()["resposta"].startswith("O limite de hoje do OpenRouter acabou. Quem respondeu foi a IA do Home Assistant."))
            self.assertIsNone(seen[-1])
            agent.did = ["casa_comando"]
            with self.assertRaises(S.DirectError):
                ask()  # a luz já acendeu: outra IA não faz de novo
            agent.did, agent.limit = [], "minute"
            with self.assertRaises(S.DirectError):
                ask()  # o do minuto passa logo
        self.assertEqual(S.ia.without_yes_request("O limite de hoje do OpenRouter acabou. Quem respondeu foi o Claude API.\n\nHoje são 3 contas."), "Hoje são 3 contas.")

    def test_the_photo_and_the_email_after_the_day_limit(self):
        self.with_key(day_limit(), day_limit(), claude_chave=CLAUDE)
        S.save_config({"conversa_ia": "openrouter", "openrouter_reserva": "claude"})
        photo = {"nome": "a.jpg", "tipo": "image/jpeg", "b64": "/9j/4AAQ"}
        self.assertEqual(S.read_ai_file(photo, "o que é?"), "Olá, Beto.\n\n(O limite de hoje do OpenRouter acabou. Quem respondeu foi o Claude API.)")
        self.assertEqual(S.emails_ai("Resuma", {"nome": {"required": True, "selector": {"text": {}}}})["nome"], "Furadeira")
        self.assertEqual([(u["tipo"], u["resultado"]) for u in S.USAGE.summary()["ultimas"][:4]],
                         [("email:claude", "ok"), ("email:openrouter", "cota"), ("arquivo:claude", "ok"), ("arquivo:openrouter", "cota")])

    def test_the_other_apps(self):
        self.with_key(answer("Olá."), day_limit(), day_limit())
        entry = {"id": "correria.openrouter", "nome": "OpenRouter (pelo CorrerIA)", "modelo": O.FREE, "imagens": True, "pesquisar": False}
        d = self.public_item
        self.assertEqual(d["ia"], [entry])
        for k in ("buscar", "falas", "transcrever", "embeddings"):
            self.assertNotIn(k, d, "o OpenRouter não faz")
        ask = {"ia": "correria.openrouter", "task_name": "Ler nota", "instructions": "Diga olá"}
        st, r = self.central("gerar", ask)
        self.assertEqual((st, r["data"], r["ia"], r["modelo"], r["uso"]["custo_usd"], r["uso"]["entrada"]), (200, "Olá.", "correria.openrouter", GLM, 0.0, 1000))
        self.assertEqual(S.USAGE.summary()["ultimas"][0]["tipo"], "direta:economia:openrouter:ler nota")
        self.assertEqual(self.central("gerar", dict(ask, pesquisar=True)), (400, {"erro": "O OpenRouter não pesquisa na internet: escolha outra IA."}))
        self.assertEqual(self.central("buscar", {"pergunta": "furadeira", "ia": "correria.openrouter"})[0], 400)
        self.assertEqual(self.central("buscar", {"pergunta": "furadeira"})[0], 503, "sem uma IA que pesquise")
        st, r = self.central("gerar", ask)
        self.assertEqual((st, r["espera"] > 3600), (429, True))
        S.save_config({"claude_chave": CLAUDE, "openrouter_reserva": "claude"})
        st, r = self.central("gerar", ask)
        self.assertEqual((st, r["data"], r["ia"], r["modelo"]), (200, "Olá, Beto.", "correria.claude", "claude-opus-5-6"), "a resposta diz quem respondeu")

    def test_a_model_without_photos(self):
        self.with_key(answer('{"ok": true}'))
        self.post("central/modelo", {"provedor": "openrouter", "modelo": GLM})
        self.assertIs(self.public_item["ia"][0]["imagens"], False)
        self.assertIs(next(o for o in S.app_state()["conversa_ia"]["opcoes"] if o["id"] == "openrouter")["imagens"], False)

    def test_the_search_still_has_the_others(self):
        self.with_key(gemini_chave=GEMINI)
        self.assertEqual((self.public_item["buscar"]["ia"], [i["id"] for i in self.public_item["ia"]]), (["correria.gemini"], ["correria.gemini", "correria.openrouter"]))


class TestChat(WithOpenRouter, TD.Base):
    def engine(self, model=O.FREE):
        return OC.OpenRouter(KEY, model, record=lambda *a: self.records.append(a), log=self.logs.append)

    def test_reads_with_the_tool_and_answers(self):
        fake = self.openrouter(answer(None, call("gerencia__resumo")), answer("Hoje são 3 contas, R$ 120,00.", who=NEMOTRON))
        r = self.answer("quanto tenho de contas hoje?")
        self.assertEqual((r["resposta"], self.app.done[-1]["nome"]), ("Hoje são 3 contas, R$ 120,00.", "resumo"))
        first, second = fake.bodies()
        self.assertEqual([m["role"] for m in first["messages"]], ["system", "user", "assistant", "user"])
        self.assertEqual({t["type"] for t in first["tools"]}, {"function"})
        names = [t["function"]["name"] for t in first["tools"]]
        self.assertEqual(names, sorted(names))
        entry = next(t["function"] for t in first["tools"] if t["function"]["name"] == "gerencia__lancar")
        self.assertIn(D.SUMMARY, entry["parameters"]["properties"])
        self.assertEqual(second["tools"], first["tools"], "as ferramentas vão em toda rodada")
        new = second["messages"][len(first["messages"]):]
        self.assertEqual(new[0], {"role": "assistant", "content": None, "tool_calls": [call("gerencia__resumo")]})
        self.assertEqual((new[1]["role"], new[1]["tool_call_id"]), ("tool", "call_1"))
        self.assertIn("3 contas", new[1]["content"])
        self.assertEqual([(x[0], x[1], x[2]["usd"]) for x in self.records], [("conversa:openrouter", GLM, 0.0), ("conversa:openrouter", NEMOTRON, 0.0)], "o modelo que respondeu")

    def test_saving_waits_for_the_yes(self):
        self.openrouter(answer(None, call("gerencia__lancar", {"descricao": "Mercado", "valor": 50, D.SUMMARY: "Lançar R$ 50,00 no mercado"})))
        before = len(self.app.done)
        r = self.answer("lança 50 no mercado")
        self.assertEqual((len(r["pendente"]), len(self.app.done)), (1, before))
        self.assertIn("Lançar R$ 50,00 no mercado", r["resposta"])

    def test_a_crooked_answer_gets_one_more_chance(self):
        for bad, why in ((answer(None, call("gerencia__resumo", raw="{torto")), "não abrem"), (answer(None, call("gerencia__resumo", raw="[1]")), "não abrem"), (answer(None, call("", {})), "não abrem"),
                         (answer('<tool_call>{"name": "gerencia__resumo"}</tool_call>'), "escrita no texto"), (answer('{"name": "gerencia__resumo", "arguments": {}}'), "escrita no texto"), (answer(""), "vazia")):
            fake = self.openrouter(bad, answer(None, call("gerencia__resumo")), answer("São 3 contas."))
            self.assertEqual(self.answer("as contas")["resposta"], "São 3 contas.")
            note = fake.bodies()[1]["messages"][-1]
            self.assertEqual(note["role"], "user")
            self.assertIn(why, note["content"])
            self.assertEqual([m["role"] for m in fake.bodies()[1]["messages"]].count("assistant"), 1, "a resposta torta fica de fora")

    def test_twice_crooked_says_so_and_stops(self):
        fake = self.openrouter(answer(""), answer(None, call("gerencia__resumo", raw="{")))
        self.assertEqual(self.answer("as contas")["resposta"], OC.GAVE_UP)
        self.assertEqual(len(fake.bodies()), 2)
        # uma chance por pergunta, não por rodada
        fake = self.openrouter(answer(""), answer(None, call("gerencia__resumo")), answer(""))
        self.assertEqual((self.answer("as contas")["resposta"], len(fake.bodies())), (OC.GAVE_UP, 3))

    def test_a_tool_that_does_not_exist(self):
        fake = self.openrouter(answer(None, dict(call("nada__disso"), id=None)), answer("Não achei."))
        self.assertEqual(self.answer("x")["resposta"], "Não achei.")
        last = fake.bodies()[1]["messages"][-1]
        self.assertEqual((last["role"], last["tool_call_id"]), ("tool", "call_1_0"))
        self.assertIn("não existe", last["content"])

    def test_refused_cut_and_the_last_round(self):
        self.openrouter(answer(stop="content_filter"))
        self.assertIn("não quis responder", self.answer("x")["resposta"])
        self.openrouter(answer("Metade", call("gerencia__resumo"), stop="length"))
        self.assertTrue(self.answer("x")["resposta"].startswith("Metade\n\n(A resposta foi cortada"))
        self.openrouter(answer(None, stop="length"))
        self.assertEqual(self.answer("x")["resposta"], D.TRUNCATED)
        m, fake = self.engine(), self.openrouter(answer("Fim."), answer([{"type": "text", "text": "Fim."}]))
        m.start([], [{"papel": "eu", "texto": "oi"}], "sistema", "nota")
        self.assertEqual((m.iteration([], True)["resposta"], m.iteration([], False)["resposta"]), ("Fim.", "Fim."))
        self.assertEqual([b["messages"][-1]["content"] for b in fake.bodies()], [D.LAST, D.NO_TEXT])
        self.assertNotIn("tools", fake.bodies()[0])

    def test_the_error_goes_up(self):
        self.openrouter(day_limit())
        with self.assertRaises(O.OpenRouterError):
            self.answer("oi")
        self.assertEqual((self.records[0][0], self.records[0][1]), ("conversa:openrouter", O.FREE))
        self.assertIn("429", self.records[0][4])


if __name__ == "__main__":
    unittest.main()
