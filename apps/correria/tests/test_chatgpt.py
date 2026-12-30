"""O ChatGPT ao lado do Claude e do Gemini: a chave e a lista de modelos, o gerar, a pesquisa, a fala em texto, a central dos outros apps e a
Conversa. Sem rede: uma OpenAI de mentira. Dados inventados (Ana, Beto)."""
import base64
import json
import unittest
import unittest.mock as mock

from tests.base import FakeServer, import_server
from tests import test_direct as TD
from tests.test_central import CLAUDE, GEMINI, Base

S = import_server()
from ai import ai_files, direct as D  # noqa: E402
from ai import model_list as MD  # noqa: E402
from ai import provider_apis as P  # noqa: E402

CHATGPT = "sk-proj-chave-de-teste-" + "w" * 40
USAGE = {"input_tokens": 1000, "output_tokens": 200, "input_tokens_details": {"cached_tokens": 700, "cache_write_tokens": 100}}
SITE = "https://loja-exemplo.com.br/f"


def openai_model(id_, **extra):
    """Um modelo como a OpenAI manda na lista (GET /v1/models)."""
    return dict({"id": id_, "object": "model", "created": 1790000000, "owned_by": "system"}, **extra)


ITEM_LIST = [openai_model(i) for i in ("gpt-6.3-astra", "gpt-6.2-sol", "gpt-6.1-sol", "gpt-6.1-terra", "gpt-6-luna", "gpt-6-luna-2026-07-01", "gpt-5.5", "gpt-5.4-mini", "gpt-image-2",
                                    "gpt-6-cyber", "gpt-transcribe", "gpt-6-astra-law", "text-embedding-3-large", "whisper-1")] + [openai_model("gpt-6.4-sol", shutdown_date="2027-01-10")]


def message(t, *annotations, **extra):
    return dict({"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": t, "annotations": list(annotations)}]}, **extra)


def quotation(url, title, i=0, f=0):
    return {"type": "url_citation", "url": url, "title": title, "start_index": i, "end_index": f}


def call(name, args=None, i="call_1", **extra):
    return dict({"type": "function_call", "call_id": i, "name": name, "arguments": json.dumps(args or {})}, **extra)


def response(*items, **extra):
    return dict({"model": "gpt-6.2-sol", "status": "completed", "usage": USAGE, "output": list(items)}, **extra)


THOUGHT = {"type": "reasoning", "id": "rs_1", "summary": [], "encrypted_content": "cifrado-de-mentira"}
SEARCHED = {"type": "web_search_call", "id": "ws_1", "status": "completed", "action": {"type": "search", "query": "furadeira"}}


class OpenAI(FakeServer):
    """A OpenAI de mentira: as respostas saem da fila (um dict é 200; uma tupla, (status, corpo, cabeçalhos))."""

    def __init__(self, *queue, model_list=None):
        self.queue, self.model_list, self.per_page = list(queue), ITEM_LIST if model_list is None else model_list, 0

        def item_list(h, c):
            if h.headers.get("Authorization") != "Bearer " + CHATGPT:
                return 401, {"error": {"type": "invalid_request_error", "code": "invalid_api_key", "message": "Incorrect API key provided"}}
            if not self.per_page:
                return 200, {"object": "list", "data": self.model_list}
            src = next((i + 1 for i, m in enumerate(self.model_list) if h.path.endswith("after=" + m["id"])), 0)
            page_no = self.model_list[src:src + self.per_page]
            return 200, {"object": "list", "data": page_no, "has_more": src + self.per_page < len(self.model_list), "last_id": page_no[-1]["id"]}

        next_one = lambda h, c: (lambda x: x if isinstance(x, tuple) else (200, x))(self.queue.pop(0))  # noqa: E731
        super().__init__({"/v1/models": item_list, "/v1/responses": next_one, "/v1/audio/transcriptions": next_one})

    def bodies(self):
        return [p[3] for p in self.requests if p[1] == "/v1/responses"]


def error(status, code, **hdr):
    return status, {"error": {"type": "x", "code": code, "message": "motivo"}}, {k.replace("_", "-"): v for k, v in hdr.items()}


class WithOpenAI:
    def openai(self, *queue, **kw):
        self.oa = OpenAI(*queue, **kw)
        self.addCleanup(self.oa.close)
        p = mock.patch.object(P, "OPENAI_API", self.oa.url)
        p.start()
        self.addCleanup(p.stop)
        return self.oa


class TestProvider(WithOpenAI, unittest.TestCase):
    def setUp(self):
        self.naps = []
        p = mock.patch.object(P, "snooze", self.naps.append)
        p.start()
        self.addCleanup(p.stop)

    def test_de_quem_e_o_modelo_e_quanto_custa(self):
        self.assertEqual([P.provider(m) for m in ("claude-opus-5-6", "gemini-helium", "gpt-6.2-sol", "gpt-transcribe", "outro", None)],
                         ["claude", "gemini", "chatgpt", "chatgpt", "", ""])
        self.assertEqual([P.without_date(m) for m in ("gpt-6-luna-2026-07-01", "claude-haiku-5-5-20261107")], ["gpt-6-luna", "claude-haiku-5-5"])
        for m, _ in P.CHATGPT_MODELS:
            self.assertGreater(P.cost(m, {"entrada": 1000, "saida": 1000}), 0, m)
        base = {"entrada": 1000, "saida": 100}
        self.assertAlmostEqual(P.cost("gpt-6.2-sol", dict(base, buscas=2)) - P.cost("gpt-6.2-sol", base), 0.02)
        self.assertLess(P.cost("gpt-6.2-sol", {"cache_lida": 1000}), P.cost("gpt-6.2-sol", {"entrada": 1000}))

    def test_a_resposta_simples(self):
        srv = self.openai(response(THOUGHT, message("Vou ver.", phase="commentary"), message("Olá, Beto.", phase="final_answer")))
        self.assertEqual(P.generate_chatgpt(CHATGPT, "gpt-6.2-sol", "Diga olá"),
                         ("Olá, Beto.", {"entrada": 200, "saida": 200, "cache_lida": 700, "cache_gravada": 100, "buscas": 0, "modelo": "gpt-6.2-sol"}, "gpt-6.2-sol"))
        c = srv.bodies()[0]
        self.assertEqual((c["model"], c["store"], c["reasoning"], c["max_output_tokens"]), ("gpt-6.2-sol", False, {"effort": "medium"}, P.max_tokens()))
        self.assertEqual(c["input"], [{"role": "user", "content": [{"type": "input_text", "text": "Diga olá"}]}])
        for k in ("temperature", "top_p", "tools", "text"):
            self.assertNotIn(k, c)
        self.assertEqual(srv.requests[0][2]["Authorization"], "Bearer " + CHATGPT)
        self.assertNotIn(CHATGPT, srv.requests[0][1] + json.dumps(c))

    def test_o_formato_pedido(self):
        """O formato rígido da OpenAI pede todos os campos: o opcional pode vir null, e sai da resposta."""
        structure = {"nome": {"required": True, "selector": {"text": {}}}, "cor": {"selector": {"select": {"options": ["azul", "verde"]}}},
                     "itens": {"selector": {"object": {"multiple": True, "fields": {"qual": {"required": True, "selector": {"text": {}}}, "qtd": {"selector": {"number": {}}}}}}}}
        srv = self.openai(response(message(json.dumps({"nome": "Furadeira", "cor": None, "itens": [{"qual": "broca", "qtd": None}]}))), response(message("não sei")))
        data = P.generate_chatgpt(CHATGPT, "gpt-6.2-sol", "Leia", structure)[0]
        self.assertEqual(data, {"nome": "Furadeira", "itens": [{"qual": "broca"}]})
        fmt = srv.bodies()[0]["text"]["format"]
        self.assertEqual((fmt["type"], fmt["strict"], sorted(fmt["schema"]["required"])), ("json_schema", True, ["cor", "itens", "nome"]))
        self.assertEqual((fmt["schema"]["additionalProperties"], fmt["schema"]["properties"]["nome"]["type"]), (False, "string"))
        self.assertEqual((fmt["schema"]["properties"]["cor"]["type"], fmt["schema"]["properties"]["cor"]["enum"]), (["string", "null"], ["azul", "verde", None]))
        with self.assertRaisesRegex(P.ProviderError, "fora do formato") as e:
            P.generate_chatgpt(CHATGPT, "gpt-6.2-sol", "Leia", structure)
        self.assertEqual(e.exception.usage["saida"], 200, "já foi cobrada")

    def test_a_foto_e_o_pdf(self):
        srv = self.openai(response(message("Uma nota.")))
        attachments = ai_files.check_attachments([{"nome": "nota.jpg", "tipo": "image/jpeg", "base64": "/9j/4AAQ"}, {"nome": "conta", "tipo": "application/pdf", "base64": "JVBERi0x"}])
        P.generate_chatgpt(CHATGPT, "gpt-6.2-sol", "O que é?", attachments=attachments)
        self.assertEqual(srv.bodies()[0]["input"][0]["content"], [
            {"type": "input_image", "image_url": "data:image/jpeg;base64,/9j/4AAQ"},
            {"type": "input_file", "filename": "conta.pdf", "file_data": "data:application/pdf;base64,JVBERi0x"}, {"type": "input_text", "text": "O que é?"}])

    def test_a_pesquisa_com_as_fontes(self):
        t = "A Furadeira está R$ 199 ([Loja Exemplo](https://loja-exemplo.com.br/f)). Hoje."
        i, f = t.index("(["), t.index("))") + 2
        srv = self.openai(response(SEARCHED, dict(SEARCHED, action={"type": "open_page"}), message(t, quotation(SITE, "Loja Exemplo", i, f), quotation(SITE, "repetida", i, f), quotation("javascript:1", "ruim"))),
                          response(SEARCHED, message('{"preco": 199}')))
        r = P.search_chatgpt(CHATGPT, "gpt-6.2-sol", "quanto custa?", "Seja curto.")
        self.assertEqual((r["texto"], r["fontes"], r["uso"]["buscas"]), ("A Furadeira está R$ 199. Hoje.", [{"titulo": "Loja Exemplo", "url": SITE}], 1))
        c = srv.bodies()[0]
        self.assertEqual((c["tools"], c["max_tool_calls"], c["instructions"], c["input"]), ([P.CHATGPT_WEB_SEARCH], P.MAX_SEARCHES, "Seja curto.", "quanto custa?"))
        self.assertEqual(P.search_chatgpt(CHATGPT, "gpt-6.2-sol", "x", fmt_kind="json")["dados"], {"preco": 199})
        self.assertIn("JSON", srv.bodies()[1]["instructions"])

    def test_gerar_com_a_pesquisa(self):
        srv = self.openai(response(SEARCHED, message('Achei: {"nome": "Furadeira"}')))
        self.assertEqual(P.generate("chatgpt", CHATGPT, "gpt-6.2-sol", "Ache", {"nome": {"required": True, "selector": {"text": {}}}}, do_research=True)[0], {"nome": "Furadeira"})
        self.assertNotIn("text", srv.bodies()[0], "com a busca, o formato vai escrito no pedido")
        self.assertIn('"nome"', srv.bodies()[0]["input"][0]["content"][0]["text"])

    def test_as_que_nao_servem_ja_foram_cobradas(self):
        for r, sentence in ((response({"type": "message", "content": [{"type": "refusal", "refusal": "não posso"}]}), "não quis responder"),
                         (response(status="incomplete", incomplete_details={"reason": "content_filter"}), "não quis responder"),
                         (response(message("pela meta"), status="incomplete", incomplete_details={"reason": "max_output_tokens"}), "grande demais"),
                         (response(THOUGHT), "não devolveu resposta"),
                         (response(status="failed", error={"code": "server_error", "message": "caiu"}), "não conseguiu responder")):
            self.openai(r)
            with self.assertRaisesRegex(P.ProviderError, sentence) as e:
                P.generate_chatgpt(CHATGPT, "gpt-6.2-sol", "x")
            self.assertEqual(e.exception.usage["saida"], 200, sentence)

    def test_os_erros(self):
        correct = response(message("ok"))
        self.openai(error(429, "rate_limit_exceeded", retry_after="7"), error(503, "server_is_overloaded"), correct)
        self.assertEqual(P.generate_chatgpt(CHATGPT, "gpt-6.2-sol", "x")[0], "ok")
        self.assertEqual(self.naps, [7, 2])
        # o crédito e o limite de gasto não voltam em segundos: nada de tentar de novo
        for r, status, sentence in ((error(429, "credit_balance_exhausted"), 503, "em Billing"), (error(429, "insufficient_quota"), 503, "em Billing"),
                                 (error(429, "project_spend_limit_exceeded"), 503, "em Limits"), (error(401, "invalid_api_key"), 503, "recusou a chave"),
                                 (error(400, "invalid_value"), 502, "não aceitou"), (error(503, "x", x_should_retry="false"), 503, "fora do ar"),
                                 (error(429, "slow_down", x_should_retry="false"), 429, "pediu para esperar")):
            self.naps.clear()
            self.openai(r, *([r] if status == 502 else []))  # o pedido recusado vai mais uma vez, sem o que é de teste
            with self.assertRaisesRegex(P.ProviderError, sentence) as e:
                P.generate_chatgpt(CHATGPT, "gpt-6.2-sol", "x")
            self.assertEqual((e.exception.status, self.naps), (status, []), sentence)
            self.assertNotIn(CHATGPT, str(e.exception) + e.exception.technical)
        with self.assertRaisesRegex(P.ProviderError, "Falta a chave do ChatGPT"):
            P.generate_chatgpt("", "gpt-6.2-sol", "x")
        with mock.patch.object(P, "OPENAI_API", "http://127.0.0.1:9"), self.assertRaisesRegex(P.ProviderError, "A OpenAI não respondeu"):
            P.generate_chatgpt(CHATGPT, "gpt-6.2-sol", "x")
        self.openai(error(404, "model_not_found"))
        with mock.patch.object(P, "on_disappear") as disappeared, self.assertRaises(P.ProviderError) as e:
            P.generate_chatgpt(CHATGPT, "gpt-6.2-sol", "x")
        self.assertEqual((e.exception.code, disappeared.call_args), (404, mock.call("chatgpt")))

    def test_a_lista_em_paginas_e_sem_fim(self):
        self.openai().per_page = 4
        self.assertEqual([m["id"] for m in P.list_items("chatgpt", CHATGPT)], [m["id"] for m in ITEM_LIST])
        with mock.patch.object(P, "PAGES", 2), self.assertRaisesRegex(P.ProviderError, "não terminou"):
            P.list_chatgpt(CHATGPT)

    def test_a_fala_em_texto(self):
        srv = self.openai({"text": " Comprar leite amanhã. ", "usage": {"type": "duration", "seconds": 120}}, {"text": "Oi."}, {"text": "Oi."}, {"usage": {"seconds": "x"}})
        with mock.patch.object(P, "openai_request", wraps=P.openai_request) as asked:
            self.assertEqual(P.transcribe_chatgpt(CHATGPT, b"OggS1234", "ogg"), ("Comprar leite amanhã.", {"usd": 0.009, "modelo": "gpt-transcribe"}))
            body, kind = asked.call_args.args[3], asked.call_args.kwargs["kind"]
        brand = kind.split("boundary=")[1].encode()
        self.assertTrue(body.startswith(b"--" + brand) and body.endswith(b"--" + brand + b"--\r\n"))
        for x in (b'name="model"\r\n\r\ngpt-transcribe', b'name="languages[]"\r\n\r\npt', b'filename="fala.ogg"\r\nContent-Type: audio/ogg\r\n\r\nOggS1234'):
            self.assertIn(x, body)
        self.assertEqual(P.transcribe_chatgpt(CHATGPT, bytes(32000 * 60))[1]["usd"], 0.0045, "sem o tempo na resposta, o do áudio")
        self.assertEqual(P.transcribe_chatgpt(CHATGPT, b"OggS", "ogg")[1]["usd"], 0)
        with self.assertRaisesRegex(P.ProviderError, "não passou a fala"):
            P.transcribe_chatgpt(CHATGPT, bytes(3200))
        self.assertEqual(len(srv.requests), 4)


class TestModels(unittest.TestCase):
    ids = staticmethod(lambda item_list: [m["id"] for m in item_list])

    def test_o_mais_novo_de_cada_linha(self):
        item_list, served = MD.from_chatgpt(ITEM_LIST)
        self.assertEqual(self.ids(item_list), ["gpt-6.3-astra", "gpt-6.2-sol", "gpt-6.1-terra", "gpt-6-luna"])
        self.assertEqual([m["nome"] for m in item_list], ["GPT-6.3 Astra", "GPT-6.2 Sol", "GPT-6.1 Terra", "GPT-6 Luna"])
        self.assertIn("gpt-6.1-sol", served)
        self.assertNotIn("whisper-1", served)
        # a geração nova entra sozinha; a linha que o app conhece fica até ganhar a dela
        new_one = MD.from_chatgpt([openai_model("gpt-7-sol"), openai_model("gpt-7-vega")] + ITEM_LIST)[0]
        self.assertEqual(self.ids(new_one), ["gpt-7-vega", "gpt-6.3-astra", "gpt-7-sol", "gpt-6.1-terra", "gpt-6-luna"])
        self.assertEqual(self.ids(MD.from_chatgpt([openai_model("gpt-5.4-orion")] + ITEM_LIST)[0]), self.ids(item_list), "linha antiga que o app não conhece")

    def test_o_nome_e_a_versao(self):
        self.assertEqual(MD.name_from_id("gpt-6-luna-2026-07-01"), "GPT-6 Luna")
        self.assertEqual([MD.version("chatgpt", i) for i in ("gpt-6.2-sol", "gpt-5.5", "gpt-torto")], [("sol", [6, 2]), ("", [5, 5]), ("torto", [])])
        self.assertEqual([MD.is_valid("chatgpt", i) for i in ("gpt-6.2-sol", "claude-opus-5-6", "gpt-", None)], [True, False, False, False])


class Server(WithOpenAI, Base):
    def post(self, route, body):
        from tests.test_server import request_url
        st, r = request_url(self.url + "/api/" + route, "POST", body)
        return st, json.loads(r or b"{}")


class TestServer(Server):
    def test_a_chave(self):
        self.openai()
        for key, sentence in (("curta", "Essa chave parece incompleta. A chave do ChatGPT começa com sk-."),
                             (CLAUDE, "Essa chave é do Claude. A do ChatGPT vem de platform.openai.com.")):
            self.assertEqual(self.post("central/chave", {"provedor": "chatgpt", "chave": key})[1]["erro"], sentence)
        st, r = self.post("central/chave", {"provedor": "chatgpt", "chave": "sk-proj-errada-" + "e" * 30})
        self.assertEqual(st, 400)
        self.assertIn("recusou a chave do ChatGPT", r["erro"])
        st, r = self.post("central/chave", {"provedor": "chatgpt", "chave": CHATGPT})
        C = r["central"]["chatgpt"]
        self.assertEqual((st, C["chave"], C["modelo"], C["mais_novo"]), (200, "••••" + CHATGPT[-4:], "gpt-6.2-sol", "gpt-6.2-sol"))
        self.assertEqual([(m["id"], m.get("compara"), bool(m.get("indicado"))) for m in C["modelos"]],
                         [("gpt-6.3-astra", "o mais capaz", False), ("gpt-6.2-sol", None, False), ("gpt-6.1-terra", None, True), ("gpt-6-luna", "o mais barato", False)])
        self.assertNotIn(CHATGPT, json.dumps(r))
        self.assertIn({"id": "chatgpt", "nome": "ChatGPT API", "modelo": "GPT-6.2 Sol"}, r["conversa_ia"]["opcoes"])
        self.assertEqual(S.who_answers(), "ha", "só a chave não muda quem responde")
        self.assertEqual(self.post("central/chave", {"provedor": "chatgpt", "chave": ""})[1]["central"]["chatgpt"]["chave"], "")

    def test_trocar_o_modelo_passa_pelo_teste(self):
        srv = self.openai(response(message('{"ok": true}'), model="gpt-6.1-terra"), error(400, "invalid_value"))
        self.post("central/chave", {"provedor": "chatgpt", "chave": CHATGPT})
        st, r = self.post("central/modelo", {"provedor": "chatgpt", "modelo": "gpt-6.1-terra"})
        self.assertEqual((st, r["central"]["chatgpt"]["modelo"], srv.bodies()[0]["model"]), (200, "gpt-6.1-terra", "gpt-6.1-terra"))
        self.assertEqual(S.USAGE.summary()["ultimas"][0]["tipo"], "teste:chatgpt")
        self.assertEqual(self.post("central/modelo", {"provedor": "chatgpt", "modelo": "gpt-6.3-astra"})[0], 400)
        self.assertEqual(S.load_config()["chatgpt_modelo"], "gpt-6.1-terra")

    def test_as_escolhas_pedem_a_chave(self):
        for body in ({"conversa_ia": "chatgpt"}, {"ia_fotos": "chatgpt"}, {"ia_pesquisa": "chatgpt"}):
            with self.assertRaisesRegex(ValueError, "Falta a chave do ChatGPT em Configurações › Integrações › ChatGPT"):
                S.save_config(body)
        S.save_config({"chatgpt_chave": CHATGPT})
        S.save_config({"conversa_ia": "chatgpt", "ia_fotos": "chatgpt", "ia_pesquisa": "chatgpt", "fala": "correria.chatgpt"})
        c = S.load_config()
        self.assertEqual((S.who_answers(c), S.ai_of(c, "fotos"), S.ai_of(c, "pesquisa"), c["fala"]), ("chatgpt", ("chatgpt", ""), ("chatgpt", ""), "correria.chatgpt"))
        m = S.conversation_engine("correria")
        self.assertEqual((type(m), m.key, m.model, m.kind, m.web_search("correria"), m.web_search("whatsapp")), (D.ChatGPT, CHATGPT, "gpt-6.2-sol", "conversa:chatgpt", True, False))
        S.save_config({"claude_chave": CLAUDE})
        S.save_config({"ia_pesquisa": "claude"})
        self.assertFalse(S.conversation_engine("correria").web_search("correria"), "outra IA pesquisa")
        S.save_config({"chatgpt_chave": ""})
        self.assertEqual(S.who_answers(), "ha")

    def test_pesquisar_ler_foto_e_a_fala(self):
        self.openai(response(SEARCHED, message("Está R$ 10.", quotation(SITE, "Loja Exemplo"))), response(message("Um convite.")), {"text": "Olá.", "usage": {"seconds": 60}}, error(401, "invalid_api_key"))
        S.save_config({"chatgpt_chave": CHATGPT})
        S.save_config({"ia_pesquisa": "chatgpt", "ia_fotos": "chatgpt", "fala": "correria.chatgpt"})
        self.assertEqual(S.research_internet("preço do pão"), f"Está R$ 10.\n\nFontes:\n- Loja Exemplo: {SITE}")
        self.assertEqual(S.read_ai_file({"nome": "a.jpg", "tipo": "image/jpeg", "b64": "/9j/4AAQ"}, "o que é?"), "Um convite.")
        self.assertEqual(S.SPEECH.text(bytes(32000), "wav", "correria.chatgpt"), "Olá.")
        self.assertEqual([u["tipo"] for u in S.USAGE.summary()["ultimas"][:3]], ["fala:correria:chatgpt", "arquivo:chatgpt", "pesquisa:chatgpt"])
        cost = S.state_cost()
        self.assertEqual((cost["sem_preco"], {t["ia"] for t in cost["tipos"]}), ([], {"chatgpt"}))
        with self.assertRaisesRegex(S.speech_text.SpeechError, "recusou a chave do ChatGPT"):
            S.SPEECH.text(bytes(32000), "wav", "correria.chatgpt")

    def test_a_central_dos_apps(self):
        srv = self.openai(response(message("Olá.")), response(SEARCHED, message("Achei.", quotation(SITE, "Loja"))), {"text": "Oi, Ana.", "usage": {"seconds": 1}})
        S.save_config({"chatgpt_chave": CHATGPT})
        d = self.public_item
        me = {"id": "correria.chatgpt", "nome": "ChatGPT (pelo CorrerIA)"}
        self.assertEqual((d["ia"], d["buscar"]["ia"], d["falas"]), ([dict(me, modelo="gpt-6.2-sol")], ["correria.chatgpt"], {"rota": "/api/central/transcrever", "ia": [dict(me, aviso="O áudio vai para a OpenAI.")]}))
        self.assertNotIn("transcrever", d, "o de antes, sem dizer a IA, é só do Gemini")
        self.assertNotIn("embeddings", d)
        st, r = self.central("gerar", {"ia": "correria.chatgpt", "task_name": "Ler nota", "instructions": "Diga olá"})
        self.assertEqual((st, r["data"]), (200, "Olá."))
        st, r = self.central("buscar", {"pergunta": "furadeira"})
        self.assertEqual((st, r["texto"], r["fontes"], r["modelo"]), (200, "Achei.", [{"titulo": "Loja", "url": SITE}], "gpt-6.2-sol"))
        audio = base64.b64encode(bytes(32000)).decode()
        st, r = self.central("transcrever", {"audio": audio, "ia": "correria.chatgpt"})
        self.assertEqual((st, r["texto"], r["modelo"]), (200, "Oi, Ana.", "gpt-transcribe"))
        self.assertEqual([u["tipo"] for u in S.USAGE.summary()["ultimas"][:3]], ["fala:economia:chatgpt", "busca:economia:chatgpt", "direta:economia:chatgpt:ler nota"])
        self.assertEqual(self.central("transcrever", {"audio": audio})[0], 503, "sem a ia, o Gemini, que está sem chave")
        self.assertEqual(self.central("transcrever", {"audio": audio, "ia": "correria.claude"})[0], 400)
        self.assertEqual(self.central("transcrever", {"audio": audio, "ia": "correria.chatgpt", "vozes": True})[0], 400)
        self.assertEqual(len(srv.requests), 3)
        S.save_config({"gemini_chave": GEMINI})
        self.assertEqual([i["id"] for i in self.public_item["falas"]["ia"]], ["correria.gemini", "correria.chatgpt"])

    def test_a_renovacao_da_lista_e_o_que_saiu_do_ar(self):
        S.save_config({"chatgpt_chave": CHATGPT})
        self.openai(model_list=[openai_model("gpt-7-sol")] + [m for m in ITEM_LIST if "sol" not in m["id"]])
        S.renew_models("chatgpt")
        C = S.app_state()["central"]["chatgpt"]
        self.assertEqual((C["modelo"], C["saiu"]["de"], C["saiu"]["para"]), ("gpt-7-sol", "GPT-6.2 Sol", "GPT-7 Sol"))

    def test_o_mais_novo_troca_sozinho(self):
        srv = self.openai(response(message('{"ok": true}')), response(message('{"ok": true}')))
        self.post("central/chave", {"provedor": "chatgpt", "chave": CHATGPT})
        with self.assertRaisesRegex(ValueError, "Falta a chave do Claude"):
            S.change_options({"claude_mais_novo": True})
        self.assertIn("O mais novo do ChatGPT ligado", S.change_options({"chatgpt_mais_novo": True}))
        srv.model_list = [openai_model("gpt-7-sol")] + ITEM_LIST
        S.renew_models("chatgpt")
        self.assertEqual((S.load_config()["chatgpt_modelo"], srv.bodies()[-1]["model"]), ("gpt-7-sol", "gpt-7-sol"))


class TestConversation(WithOpenAI, TD.Base):
    def engine(self, model="gpt-6.2-sol"):
        return D.ChatGPT(CHATGPT, model, record=lambda *a: self.records.append(a), log=self.logs.append)

    def test_le_com_a_ferramenta_e_responde(self):
        srv = self.openai(response(THOUGHT, call("gerencia__resumo")), response(message("Hoje são 3 contas, R$ 120,00.")))
        r = self.answer("quanto tenho de contas hoje?")
        self.assertEqual((r["resposta"], self.app.done[-1]["nome"]), ("Hoje são 3 contas, R$ 120,00.", "resumo"))
        c1, c2 = srv.bodies()
        self.assertEqual((c1["store"], c1["reasoning"], c1["max_output_tokens"]), (False, {"effort": "medium"}, P.max_tokens()))
        for k in ("temperature", "top_p", "tool_choice", "stream", "previous_response_id", "max_tool_calls"):
            self.assertNotIn(k, c1)
        # a busca de ferramentas, a web (tela), uma à vista e as outras escondidas no grupo do app
        t = c1["tools"]
        self.assertEqual((t[0], t[1], t[2]["name"]), ({"type": "tool_search"}, P.CHATGPT_WEB_SEARCH, "gerencia__resumo"))
        self.assertNotIn("defer_loading", t[2])
        self.assertEqual([(g["type"], g["name"]) for g in t[3:]], [("namespace", "gerencia")])
        self.assertTrue(t[3]["description"].startswith("GerencIA: "))
        self.assertIn("Procurar", t[3]["description"])
        names = [f["name"] for f in t[3]["tools"]]
        self.assertEqual(names, sorted(names))
        self.assertTrue(all(f["defer_loading"] is True and f["strict"] is False and f["type"] == "function" for f in t[3]["tools"]))
        post_entry = next(f for f in t[3]["tools"] if f["name"] == "gerencia__lancar")
        self.assertIn(D.SUMMARY, post_entry["parameters"]["properties"])
        self.assertIn("busca de ferramentas", c1["instructions"])
        self.assertNotIn("bm25", c1["instructions"])
        self.assertNotIn('"chamar"', c1["instructions"])
        self.assertEqual([m["role"] for m in c1["input"]], ["user", "assistant", "user"])
        self.assertIn("14/12/2026 09:30", c1["input"][-1]["content"])
        # a rodada 2: tudo o que ele devolveu volta igual, com o raciocínio cifrado, e o resultado pelo call_id
        self.assertEqual(c2["input"][:len(c1["input"])], c1["input"])
        new_item = c2["input"][len(c1["input"]):]
        self.assertEqual(new_item[:2], [THOUGHT, call("gerencia__resumo")])
        self.assertEqual((new_item[2]["type"], new_item[2]["call_id"]), ("function_call_output", "call_1"))
        self.assertIn("3 contas", new_item[2]["output"])
        self.assertEqual((c2["tools"], c2["instructions"]), (c1["tools"], c1["instructions"]))
        self.assertEqual((len(self.records), self.records[0][0], self.records[0][2]["cache_lida"]), (2, "conversa:chatgpt", 700))
        self.assertTrue(any("700 lidos do cache" in x for x in self.logs))

    def test_no_whatsapp_sem_a_web(self):
        srv = self.openai(response(message("Oi, Ana.")))
        self.answer("oi", channel="whatsapp")
        self.assertNotIn("web_search", json.dumps(srv.bodies()[0]["tools"]))

    def test_varias_de_uma_vez_e_a_que_nao_existe(self):
        srv = self.openai(response(call("gerencia__resumo", i="c1"), call("nada__disso", i="c2"), dict(call("gerencia__resumo", i="c3"), arguments="{torto")), response(message("Pronto.")))
        self.answer("o resumo")
        res = [x for x in srv.bodies()[1]["input"] if x.get("type") == "function_call_output"]
        self.assertEqual([x["call_id"] for x in res], ["c1", "c2", "c3"])
        self.assertTrue(res[1]["output"].startswith("Erro: "))
        self.assertIn("não existe", res[1]["output"])

    def test_gravar_vira_o_pedido_do_sim(self):
        self.openai(response(call("gerencia__lancar", {"descricao": "Mercado", "valor": 50, D.SUMMARY: "Lançar R$ 50,00 no mercado"})), response(message("Posso lançar?")))
        before = len(self.app.done)
        r = self.answer("lança 50 no mercado")
        self.assertEqual((len(r["pendente"]), len(self.app.done)), (1, before), "nada foi gravado")
        self.assertIn("R$ 50,00", json.dumps(r["pendente"], ensure_ascii=False))

    def test_as_fontes_a_recusa_e_o_corte(self):
        self.openai(response(SEARCHED, message("Está R$ 10.", quotation(SITE, ""), quotation(SITE, "outra"))))
        self.assertEqual((self.answer("preço do pão")["resposta"], self.m.sources), ("Está R$ 10.", [{"titulo": SITE, "url": SITE}]))
        self.openai(response(dict(SEARCHED, status="failed"), message("Não achei.")))
        self.answer("preço")
        self.assertTrue(any("a busca na web não deu certo" in x for x in self.logs))
        self.openai(response({"type": "message", "content": [{"type": "refusal", "refusal": "não"}]}))
        self.assertEqual(self.answer("x")["resposta"], D.CHATGPT_REFUSAL)
        cutoff = {"status": "incomplete", "incomplete_details": {"reason": "max_output_tokens"}}
        self.openai(response(message("Metade"), call("gerencia__resumo"), **cutoff))
        self.assertTrue(self.answer("x")["resposta"].startswith("Metade\n\n(A resposta foi cortada"))
        self.openai(response(**cutoff))
        self.assertEqual(self.answer("x")["resposta"], D.TRUNCATED)

    def test_o_erro_sobe_com_o_que_foi_cobrado(self):
        self.openai(error(429, "credit_balance_exhausted"))
        with self.assertRaises(P.ProviderError):
            self.answer("oi")
        self.assertEqual(self.records[0][0], "conversa:chatgpt")
        self.assertIn("credit_balance_exhausted", self.records[0][4])

    def test_a_ultima_rodada_pede_para_fechar(self):
        m = self.engine()
        self.openai(response(message("Fim.")), response(message("Fim.")))
        m.start([], [{"papel": "eu", "texto": "oi"}], "sistema", "nota")
        self.assertEqual(m.iteration([], True)["resposta"], "Fim.")
        self.assertEqual(self.oa.bodies()[0]["input"][-1], {"role": "user", "content": D.LAST})
        m.iteration([], False)
        self.assertEqual(self.oa.bodies()[1]["input"][-1], {"role": "user", "content": D.NO_TEXT})
        self.assertEqual(self.oa.bodies()[0]["tools"], [{"type": "tool_search"}, P.CHATGPT_WEB_SEARCH])

    def test_os_grupos_do_tamanho_que_a_tabela_diz(self):
        """A OpenAI recomenda menos de 10 ferramentas em cada grupo; o número vem da service-limits, e o novo vale na hora."""
        app = {"app": "gerencia", "nome": "GerencIA"}
        item_list = [{"id": f"gerencia_f{i:02}", "nome": f"f{i:02}", "titulo": f"Título {i}", "descricao": "x", "grava": False, "apaga": False, "app": app, "entrada": {"type": "object", "properties": {}}} for i in range(24)]
        t = D.chatgpt_tools(item_list)[0]
        groups = [x for x in t if x["type"] == "namespace"]
        self.assertEqual([(g["name"], len(g["tools"])) for g in groups], [("gerencia", 9), ("gerencia_2", 9), ("gerencia_3", 5)])
        with mock.patch.object(D.tables, "service_limit", return_value=20):
            self.assertEqual([len(g["tools"]) for g in D.chatgpt_tools(item_list)[0] if g["type"] == "namespace"], [20, 3])
        self.assertEqual(t, D.chatgpt_tools(list(reversed(item_list)))[0], "a mesma ordem sempre: o cache é pelo começo do pedido")


if __name__ == "__main__":
    unittest.main()
