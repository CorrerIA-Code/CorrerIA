"""A central do CorrerIA (central.py e provider_apis.py): o central.json, a chave de cada app, a chave «Os apps podem usar estas chaves», os limites, os
vetores na ordem, as fontes da busca, a estrutura do ai_task em JSON Schema, os anexos, os erros e o que nunca sai (IMEI, série, telefone). Sem
rede: um Google e uma Anthropic de mentira. Dados inventados."""
import base64
import io
import json
import os
import tempfile
import threading
import time
import unittest
import urllib.parse
import wave
from http.server import ThreadingHTTPServer
import unittest.mock as mock

from tests.base import import_server, FakeServer, delete_folder, remove
from tests.test_server import request_url

S = import_server()
from ai import ai_files, central as C  # noqa: E402
from ai import model_list as MD  # noqa: E402
from ai import private_numbers  # noqa: E402
from ai import provider_apis as P  # noqa: E402
from shared import safe_files  # noqa: E402

GEMINI = "teste-gemini-chave-de-mentira_" + "x" * 14
CLAUDE = "sk-ant-api03-chave-de-teste-" + "y" * 30
APP_KEY = "chave-da-economia-" + "z" * 24
VECTOR_ROUTE = f"/models/{P.embedding_model()}:batchEmbedContents"
HELIUM = "/models/gemini-helium:generateContent"  # o Gemini de uma casa nova


def claude_model(id_, row, created, serve=True, **extra):
    """Um modelo como a Anthropic manda na lista (GET /v1/models)."""
    ok = {"supported": serve}
    return dict({"type": "model", "id": id_, "display_name": MD.name_from_id(id_), "created_at": created + "T00:00:00Z", "lifecycle": "active", "line": row,
                 "max_input_tokens": 1000000, "max_tokens": 64000,
                 "capabilities": {"effort": {"supported": serve, "low": ok, "medium": ok, "high": ok}, "structured_outputs": ok, "image_input": ok, "pdf_input": ok}}, **extra)


def gemini_model(id_, **extra):
    """Um modelo como o Google manda na lista (GET /v1beta/models)."""
    return dict({"name": "models/" + id_, "displayName": MD.name_from_id(id_), "supportedGenerationMethods": ["generateContent", "countTokens"], "thinking": True,
                 "inputTokenLimit": 1048576, "outputTokenLimit": 65536}, **extra)


# as listas de dezembro de 2026, do jeito que cada um manda (a do Claude, do mais novo para o mais velho)
CLAUDE_LIST = [claude_model("claude-sonnet-5-6", "sonnet", "2026-12-15"), claude_model("claude-opus-5-6", "opus", "2026-12-11"),
                claude_model("claude-fable-5-2", "fable", "2026-12-01"), claude_model("claude-haiku-5-5", "haiku", "2026-11-07"),
                claude_model("claude-opus-5-5", "opus", "2026-10-02"), claude_model("claude-sonnet-5-5", "sonnet", "2026-10-01"),
                claude_model("claude-haiku-4-5-20251001", "haiku", "2025-10-01", serve=False),
                claude_model("claude-opus-4-1", "opus", "2025-08-05", lifecycle="deprecated"), claude_model("claude-opus-3", "opus", "2024-02-29", lifecycle="retired")]
GEMINI_LIST = [gemini_model(i) for i in ("gemini-2.5-flash", "gemini-2.5-pro", "gemini-2.5-flash-lite", "gemini-3-flash-preview", "gemini-3.1-pro-preview", "gemini-3.1-flash-lite",
                                           "gemini-3.5-flash-lite", "gemini-3.6-flash", "gemini-3.8-flash", "gemini-4-argon", "gemini-4-hydrogen", "gemini-4-carbon",
                                           "gemini-4-neon", "gemini-helium", "gemini-4-neon-image", "gemini-3.8-flash-tts", "gemini-3.8-flash-001")] \
    + [gemini_model("gemini-embedding-001", supportedGenerationMethods=["embedContent"], thinking=False), gemini_model("gemma-3-27b-it", thinking=False)]


def vector(t):
    """O vetor de mentira: o 2 na posição do número do texto («texto 3» → posição 3)."""
    v = [0.0] * P.DIM
    v[int("".join(ch for ch in t if ch.isdigit()) or 0) % P.DIM] = 2.0
    return v


class Fakes:
    """O Google e a Anthropic de mentira; .modo troca a resposta. As listas de modelos (.modelos_google e .modelos_claude), em páginas de
    modo["pagina"]; modo["lista"]: o erro das listas; modo["quebra"]: a página que dá erro."""

    def __init__(self):
        self.mode = {}
        self.google_models, self.claude_models = list(GEMINI_LIST), list(CLAUDE_LIST)

        def page(h, item_list, brand):
            """(os modelos desta página, a marca da próxima, ou o erro)"""
            search = urllib.parse.parse_qs(urllib.parse.urlsplit(h.path).query)
            n, src = self.mode.get("pagina") or 1000, int((search.get(brand) or ["p0"])[0].split("p")[-1])
            if self.mode.get("lista") or self.mode.get("quebra") == src:
                return None, None, (self.mode.get("lista") or 500, {"error": {"message": "sem lista"}})
            return item_list[src * n:(src + 1) * n], f"p{src + 1}" if len(item_list) > (src + 1) * n or self.mode.get("sem_fim") else "", None

        def google_list(h, c):
            if h.headers.get("x-goog-api-key") != GEMINI:
                return 400, {"error": {"code": 400, "status": "INVALID_ARGUMENT", "details": [{"reason": "API_KEY_INVALID"}]}}
            ms, nxt, error = page(h, self.google_models, "pageToken")
            return error or (200, {"models": ms, **({"nextPageToken": nxt} if nxt else {})})

        def claude_list(h, c):
            if h.headers.get("x-api-key") != CLAUDE:
                return 401, {"error": {"message": "invalid"}}
            ms, nxt, error = page(h, self.claude_models, "after_id")
            return error or (200, {"data": ms, "has_more": bool(nxt), "first_id": "p0", "last_id": nxt})

        def embed(h, c):
            if h.headers.get("x-goog-api-key") != GEMINI:
                return 400, {"error": {"code": 400, "status": "INVALID_ARGUMENT", "details": [{"reason": "API_KEY_INVALID"}]}}
            if self.mode.get("gemini") == 429:
                return 429, {"error": {"status": "RESOURCE_EXHAUSTED", "details": [{"retryDelay": "37s"}]}}
            if self.mode.get("gemini") == 500:
                return 500, {"error": {"message": "interno"}}
            if self.mode.get("gemini") == "torto":
                return 200, {"embeddings": [{"values": [1.0]}]}
            return 200, {"embeddings": [{"values": vector(r["content"]["parts"][0]["text"])} for r in c["requests"]]}

        def generate(h, c):
            if self.mode.get("gemini") == 403:
                return 403, {"error": {"status": "PERMISSION_DENIED"}}
            if self.mode.get("gemini") == 404:
                return 404, {"error": {"status": "NOT_FOUND", "message": "models/x is not found"}}
            basic = "thinkingConfig" not in (c.get("generationConfig") or {}) and "documentMetadata" not in json.dumps(c["contents"])
            if self.mode.get("gemini") == 400 or (self.mode.get("gemini") == "basico" and not basic):  # um modelo que não aceita os opcionais
                return 400, {"error": {"status": "INVALID_ARGUMENT", "message": "Unknown field"}}
            if self.mode.get("gemini") == "vazio":
                return 200, {"candidates": [{"finishReason": "SAFETY"}]}
            if "tools" in c:  # a busca com fonte
                text = '{"preco": 10}' if "JSON" in json.dumps(c.get("systemInstruction") or {}) else "Achei: R$ 10,00 na Loja Exemplo."
                return 200, {"candidates": [{"content": {"parts": [{"text": text}]}, "groundingMetadata": {
                    "webSearchQueries": ["preço"], "groundingChunks": [
                        {"web": {"uri": "https://loja-exemplo.com.br/p", "title": "Loja Exemplo"}},
                        {"web": {"uri": "https://loja-exemplo.com.br/p", "title": "repetida"}},
                        {"web": {"uri": "javascript:alert(1)", "title": "ruim"}}, {"retrievedContext": {}}]}}],
                    "usageMetadata": {"promptTokenCount": 100, "candidatesTokenCount": 20, "thoughtsTokenCount": 5}}
            if "responseSchema" in (c.get("generationConfig") or {}):
                return 200, {"candidates": [{"content": {"parts": [{"text": "pensando", "thought": True},
                                                                   {"text": json.dumps({"nome": "Furadeira", "extra": "{\"cor\": \"azul\"}"})}]}}],
                             "usageMetadata": {"promptTokenCount": 50, "candidatesTokenCount": 10}}
            return 200, {"candidates": [{"content": {"parts": [{"text": "Olá, Ana."}]}}]}

        def speak(h, c):  # O Gemini Transcribe
            if self.mode.get("gemini") == 429:
                return 429, {"error": {"status": "RESOURCE_EXHAUSTED", "details": [{"retryDelay": "37s"}]}}
            if self.mode.get("gemini") == "torto":
                return 200, {"status": "failed"}
            if self.mode.get("gemini") == "vozes":  # Uma conversa, com quem falou cada trecho
                speeches = [("spk:0", "Bom dia."), ("spk:0", "Como está o Davi?"), ("spk:1", "Ainda com febre."), ("spk:0", "Volte na sexta."), ("spk:0", " ")]
                return 200, {"status": "completed", "steps": [{"type": "model_output", "content": [{"type": "text", "text": " ".join(x for _, x in speeches),
                             "annotations": [{"type": "word_info", "speaker": q, "text": x} for q, x in speeches]}]}], "usage": {"total_input_tokens": 9, "total_output_tokens": 9}}
            spoken_list = [] if self.mode.get("gemini") == "vazio" else [{"type": "text", "text": "Comprar leite "}, {"type": "text", "text": "amanhã. "}]
            return 200, {"status": "completed", "steps": [{"type": "thought"}, {"type": "model_output", "content": spoken_list}],
                         "usage": {"total_input_tokens": 2000, "total_output_tokens": 100}}

        def messages(h, c):
            if h.headers.get("x-api-key") != CLAUDE:
                return 401, {"type": "error", "error": {"type": "authentication_error", "message": "invalid x-api-key"}}
            m = self.mode.get("claude")
            if m == 529 and self.mode.setdefault("vezes", 0) < 1:
                self.mode["vezes"] += 1
                return 529, {"type": "error", "error": {"type": "overloaded_error", "message": "Overloaded"}}
            if m == 429:
                h.header_map = {"retry-after": "7"}
                return 429, {"type": "error", "error": {"type": "rate_limit_error", "message": "limite"}}
            if m == 400:
                return 400, {"type": "error", "error": {"type": "invalid_request_error", "message": "estranho"}}
            if m == 404:
                return 404, {"type": "error", "error": {"type": "not_found_error", "message": "model: " + c["model"]}}
            if m == "recusa":
                return 200, {"model": c["model"], "stop_reason": "refusal", "stop_details": {"type": "refusal", "category": "cyber"}, "content": []}
            if m == "corte":
                return 200, {"model": c["model"], "stop_reason": "max_tokens", "content": [{"type": "text", "text": "{"}]}
            usage = {"input_tokens": 1000, "output_tokens": 200, "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0}
            if self.mode.get("formato"):  # A resposta que não seguiu o formato (cobrada e sem conteúdo), tantas vezes
                self.mode["formato"] -= 1
                return 200, {"model": c["model"], "stop_reason": "schema_enforcement_failed", "usage": usage, "content": []}
            if any(t.get("name") == "web_search" for t in c.get("tools") or []):  # A IA de pesquisar
                search = {"type": "server_tool_use", "id": "s1", "name": "web_search", "input": {"query": "furadeira"}}
                if m == "pausa" and len(c["messages"]) == 1:
                    return 200, {"model": c["model"], "stop_reason": "pause_turn", "usage": usage, "content": [search]}
                asked = json.dumps([c["messages"][0]["content"], c.get("system")], ensure_ascii=False)
                in_json = "JSON" in asked
                txt = json.dumps({"nome": "Furadeira", "itens": [], "ok": True}) if in_json else "Achei a Furadeira por R$ 199."
                did_find = [{"type": "web_search_result", "url": "https://loja-exemplo.com.br/f", "title": "Loja Exemplo"},
                         {"type": "web_search_result", "url": "https://loja-exemplo.com.br/f", "title": "repetida"},
                         {"type": "web_search_result", "url": "ftp://loja-exemplo.com.br", "title": "ruim"}]
                cites = [] if in_json else [{"type": "web_search_result_location", "url": "https://fabricante-exemplo.com.br/manual",
                                            "title": "Manual da Furadeira", "cited_text": "R$ 199"}]
                return 200, {"model": c["model"], "stop_reason": "end_turn", "usage": dict(usage, server_tool_use={"web_search_requests": 1}), "content": [
                    {"type": "text", "text": "Vou pesquisar {antes}."}, search, {"type": "web_search_tool_result", "tool_use_id": "s1", "content": did_find},
                    {"type": "text", "text": txt, **({"citations": cites} if cites else {})}]}
            if (c.get("output_config") or {}).get("format"):
                return 200, {"model": self.mode.get("respondeu") or c["model"], "stop_reason": "end_turn", "usage": usage, "content": [
                    {"type": "thinking", "thinking": "", "signature": "x"},
                    {"type": "text", "text": json.dumps({"nome": "Furadeira", "itens": [{"qual": "{\"a\": 1}"}], "ok": True})}]}
            return 200, {"model": c["model"], "stop_reason": "end_turn", "usage": usage, "content": [{"type": "text", "text": "Olá, Beto."}]}

        self.google = FakeServer({VECTOR_ROUTE: embed, "/interactions": speak, "/models": google_list, **{f"/models/{i}:generateContent": generate for i in
                                     ("gemini-helium", "gemini-4-neon", "gemini-4-carbon", "gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-xenon", "gemini-2.5-flash", "gemini-sem-pensar")}})
        self.claude = FakeServer({"/v1/messages": messages, "/v1/models": claude_list})

    def close(self):
        self.google.close()
        self.claude.close()

    def requests(self, which, route):
        return [p for p in getattr(self, which).requests if p[1].split("?")[0] == route]


class Base(unittest.TestCase):
    def setUp(self):
        for file in (S.CONFIG_FILE, S.CENTRAL.file, S.COSTS.file, S.USAGE.file, S.MODELS.file):
            remove(file)  # o servidor de um teste anterior ainda pode tê-lo aberto (WinError 32)
        S.CENTRAL.minute.clear()
        S._REREAD_AT.clear()
        P.BASICS_ONLY.clear()
        delete_folder(S.SHARE_DIR)
        os.makedirs(os.path.join(S.SHARE_DIR, "economia"))
        with open(os.path.join(S.SHARE_DIR, "economia", "correria.json"), "w") as f:
            json.dump({"app": "economia", "nome": "EconomIA", "url": "http://127.0.0.1:9", "chave": APP_KEY}, f)
        self.f = Fakes()
        self.addCleanup(self.f.close)
        self.naps = []
        for target, k, v in ((P, "GEMINI_API", self.f.google.url), (P, "CLAUDE_API", self.f.claude.url), (P, "snooze", self.naps.append)):
            p = mock.patch.object(target, k, v)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.dict(os.environ, {"CORRERIA_URL_INTERNA": "http://a1b2c3d4-correria:8099"})
        p.start()
        self.addCleanup(p.stop)
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), S.Screen)
        self.srv.daemon_threads = True
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"

    def keys(self, gemini=True, claude=True):
        S.save_config({"gemini_chave": GEMINI if gemini else "", "claude_chave": CLAUDE if claude else ""})

    def central(self, route, body, app="economia", key=APP_KEY):
        hdr = {"X-App": app, "Authorization": "Bearer " + key} if app else {}
        st, r = request_url(self.url + "/api/central/" + route, "POST", body, hdr)
        return st, json.loads(r or b"{}")

    @property
    def public_item(self):
        with open(os.path.join(S.SHARE_DIR, "correria", "central.json"), encoding="utf-8") as f:
            return json.load(f)


class TestFile(Base):
    def test_central_json_escrito_e_tirado(self):
        file = os.path.join(S.SHARE_DIR, "correria", "central.json")
        self.assertIsNone(S.publish_central())  # sem chave nenhuma, nada
        self.assertFalse(os.path.exists(file))
        self.keys(gemini=True, claude=False)
        d = self.public_item
        self.assertEqual((d["versao"], d["url"], d["ip_url"]), (1, "http://a1b2c3d4-correria:8099", None))
        self.assertEqual(d["embeddings"], {"modelo": "gemini-embedding-001", "dim": 768, "rota": "/api/central/embeddings"})
        self.assertEqual(d["buscar"], {"modelo": "gemini-helium", "rota": "/api/central/buscar", "ia": ["correria.gemini"]})
        self.assertEqual(d["ia"], [{"id": "correria.gemini", "nome": "Gemini (pelo CorrerIA)", "modelo": "gemini-helium"}])
        self.assertEqual(d["transcrever"], {"id": "correria.gemini", "nome": "Gemini (pelo CorrerIA)", "modelo": "gemini-transcribe-1",
                                            "rota": "/api/central/transcrever", "vozes": 720, "aviso": S.tables.speech_notice("correria.gemini")})  # O Falar dos apps
        self.assertNotIn(GEMINI, json.dumps(d))  # nenhum segredo
        S.save_config({"claude_chave": CLAUDE, "claude_modelo": "claude-sonnet-5-6", "gemini_modelo": "gemini-4-carbon"})
        d = self.public_item
        self.assertEqual([(i["id"], i["modelo"]) for i in d["ia"]], [("correria.claude", "claude-sonnet-5-6"), ("correria.gemini", "gemini-4-carbon")])
        self.assertEqual(d["gerar"], {"rota": "/api/central/gerar", "pesquisar": True})
        S.save_config({"gemini_chave": ""})  # sem a do Gemini: sem embeddings; A busca com fonte pelo Claude
        d = self.public_item
        self.assertEqual(sorted(k for k in d if k != "gravado_em"), ["buscar", "gerar", "ia", "ip_url", "limites", "url", "versao"])
        self.assertEqual(d["buscar"], {"modelo": "claude-sonnet-5-6", "rota": "/api/central/buscar", "ia": ["correria.claude"]})
        S.save_config({"central_apps": False})  # desligada: só o endereço
        self.assertEqual(sorted(k for k in self.public_item if k != "gravado_em"), ["ip_url", "url", "versao"])
        S.save_config({"claude_chave": ""})
        self.assertFalse(os.path.exists(file))

    def test_endereco_interno(self):
        with mock.patch.dict(os.environ, {"CORRERIA_URL_INTERNA": ""}), mock.patch.object(S.socket, "gethostname", return_value="a1b2c3d4-correria"), \
                mock.patch.object(S.socket, "gethostbyname", return_value="172.30.33.5"):
            self.assertEqual(S.own_address("CORRERIA_URL_INTERNA", S.PORT), ("http://a1b2c3d4-correria:8099", "http://172.30.33.5:8099"))
        with mock.patch.dict(os.environ, {"CORRERIA_URL_INTERNA": ""}), mock.patch.object(S.socket, "gethostbyname", side_effect=OSError):
            self.assertIsNone(S.own_address("CORRERIA_URL_INTERNA", S.PORT)[1])

    def test_gravar_falha_so_avisa(self):
        self.keys()
        with mock.patch.object(C, "_write_json", side_effect=OSError("cheio")), mock.patch.object(S.CENTRAL, "log") as log:
            self.assertIsNone(S.publish_central())
            log.assert_called()


class TestRecord(unittest.TestCase):
    def test_a_gravacao_que_falha_nao_deixa_o_temporario(self):
        """Com o disco cheio (ou o arquivo preso), o .tmp ficava na pasta dos dados."""
        folder = tempfile.mkdtemp()
        self.addCleanup(delete_folder, folder)
        file = os.path.join(folder, "central.json")
        C._write_json(file, {"a": 1})
        with mock.patch.object(C.os, "replace", side_effect=OSError("cheio")), self.assertRaises(OSError):
            C._write_json(file, {"a": 2})
        self.assertEqual(os.listdir(folder), ["central.json"])
        self.assertEqual(safe_files.read_dict(file), {"a": 1}, "o de antes continua")


class TestKeys(Base):
    def post(self, route, body):
        st, r = request_url(self.url + "/api/" + route, "POST", body)
        return st, json.loads(r or b"{}")

    def test_salvar_e_testar(self):
        st, r = self.post("central/chave", {"provedor": "gemini", "chave": "curta"})
        self.assertEqual((st, r["erro"]), (400, "Cole a chave inteira, sem espaço no meio."))
        st, r = self.post("central/chave", {"provedor": "gemini", "chave": "teste-outra-chave-que-nao-vale_" + "x" * 14})
        self.assertEqual(st, 400)
        self.assertIn("recusou a chave do Gemini", r["erro"])
        st, r = self.post("central/chave", {"provedor": "gemini", "chave": GEMINI})
        self.assertEqual((st, r["central"]["gemini"]["chave"]), (200, "••••" + GEMINI[-4:]))
        self.assertNotIn(GEMINI, json.dumps(r))
        self.assertEqual(self.f.requests("google", VECTOR_ROUTE)[-1][2]["X-Goog-Api-Key"], GEMINI)  # a chave no cabeçalho
        self.assertNotIn(GEMINI, self.f.requests("google", VECTOR_ROUTE)[-1][1])  # nunca no endereço
        st, r = self.post("central/chave", {"provedor": "claude", "chave": "sk-ant-api03-errada-" + "e" * 30})
        self.assertEqual(st, 400)
        self.assertIn("recusou a chave do Claude", r["erro"])
        st, r = self.post("central/chave", {"provedor": "claude", "chave": "sem-o-comeco-" + "e" * 30})
        self.assertIn("sk-ant-", r["erro"])
        st, r = self.post("central/chave", {"provedor": "claude", "chave": CLAUDE})
        self.assertEqual(r["central"]["claude"]["chave"], "••••" + CLAUDE[-4:])
        hdr = self.f.requests("claude", "/v1/models")[-1][2]
        self.assertEqual((hdr["Anthropic-Version"], hdr["X-Api-Key"]), ("2026-10-21", CLAUDE))
        self.assertEqual(S.load_config()["claude_chave"], CLAUDE)
        st, r = self.post("central/chave", {"provedor": "claude", "chave": ""})  # vazio apaga
        self.assertEqual((st, r["central"]["claude"]["chave"], S.load_config()["claude_chave"]), (200, "", ""))
        self.assertEqual(self.post("central/chave", {"provedor": "openai", "chave": "x"})[0], 400)

    def test_modelos_e_limites(self):
        self.keys()
        e = S.app_state()["central"]
        self.assertEqual([m["id"] for m in e["claude"]["modelos"]], ["claude-fable-5-2", "claude-opus-5-6", "claude-sonnet-5-6", "claude-haiku-5-5"])
        self.assertEqual((e["claude"]["modelo"], e["gemini"]["modelo"], e["apps"]), ("claude-opus-5-6", "gemini-helium", True))
        self.assertEqual(e["limites"], {"gerar": 200, "buscar": 30, "transcrever": 100, "embeddings": 600, "pagina": 30})
        with self.assertRaisesRegex(ValueError, "Modelo"):
            S.save_config({"claude_modelo": "claude-opus-5-5-20260101"})
        with self.assertRaisesRegex(ValueError, "Limite"):
            S.save_config({"central_limites": {"gerar": 7}})
        with self.assertRaisesRegex(ValueError, "incompleta"):
            S.save_config({"gemini_chave": "x"})
        S.save_config({"central_limites": {"buscar": 10}})
        self.assertEqual(S.load_config()["central_limites"], {"gerar": 200, "buscar": 10, "transcrever": 100, "embeddings": 600, "pagina": 30})
        self.assertEqual(C.limits({"gerar": 3, "buscar": "x"}), C.DEFAULT_LIMITS)


class TestAccess(Base):
    def test_chave_do_app_e_x_app(self):
        self.keys()
        body = {"textos": ["texto 1"]}
        self.assertEqual(self.central("embeddings", body)[0], 200)
        self.assertEqual(self.central("embeddings", body, key="outra")[0], 401)
        self.assertEqual(self.central("embeddings", body, key="")[0], 401)
        self.assertEqual(self.central("embeddings", body, app="desconhecido")[0], 401)
        self.assertEqual(self.central("embeddings", body, app="gerencia")[0], 401)  # sem o correria.json dele
        self.assertEqual(self.central("embeddings", body, app=None)[0], 401)
        S.save_config({"central_apps": False})
        st, r = self.central("embeddings", body)
        self.assertEqual(st, 403)
        self.assertIn("A opção Dividir com os outros módulos está desligada no CorrerIA", r["erro"])  # o nome que a tela mostra
        self.assertEqual(S.CENTRAL.serve("/api/central/outra", {}, {}, {})[0], 404)

    def test_pedido_ruim(self):
        self.keys()
        for route, body in (("embeddings", {"textos": []}), ("embeddings", {"textos": ["a"] * 101}), ("embeddings", {"textos": ["x" * 2001]}),
                            ("embeddings", {"textos": ["a"], "tipo": "OUTRO"}), ("buscar", {"pergunta": ""}), ("buscar", {"pergunta": "a", "instrucoes": "x" * 4001}),
                            ("buscar", {"pergunta": "a", "formato": "xml"}), ("gerar", {"ia": "outra", "instructions": "a"}),
                            ("gerar", {"ia": "correria.claude", "instructions": ""}), ("gerar", {"ia": "correria.claude", "instructions": "a", "structure": {"x": 1}}),
                            ("gerar", {"ia": "correria.claude", "instructions": "a", "anexos": [{"tipo": "text/html", "base64": "YQ=="}]})):
            st, r = self.central(route, body)
            self.assertEqual(st, 400, (route, body, r))
            self.assertTrue(r["erro"])
        st, r = request_url(self.url + "/api/central/embeddings", "POST", b"{nao json", {"X-App": "economia", "Authorization": "Bearer " + APP_KEY})
        self.assertEqual(st, 400)
        hdr = {"X-App": "economia", "Authorization": "Bearer " + APP_KEY}
        self.assertEqual(S.CENTRAL.serve("/api/central/buscar", hdr, [1], {"central_apps": True})[0], 400)

    def test_sem_a_chave_do_provedor(self):
        self.keys(gemini=False, claude=False)
        for route, body in (("embeddings", {"textos": ["a"]}), ("buscar", {"pergunta": "preço do café"}),
                            ("gerar", {"ia": "correria.claude", "instructions": "Oi"}), ("gerar", {"ia": "correria.gemini", "instructions": "Oi"})):
            st, r = self.central(route, body)
            self.assertEqual(st, 503, route)
            self.assertIn("sem a chave", r["erro"])


class TestLimits(Base):
    def test_buscar_por_dia(self):
        self.keys()
        S.save_config({"central_limites": {"buscar": 10}})
        for _ in range(10):
            self.assertEqual(self.central("buscar", {"pergunta": "preço do café"})[0], 200)
        st, r = self.central("buscar", {"pergunta": "preço do café"})
        self.assertEqual(st, 429)
        self.assertGreater(r["espera"], 0)
        used = S.app_state()["central"]["usado"]
        self.assertEqual([(u["app"], u["nome"], u["servico"], u["hoje"]) for u in used], [("economia", "EconomIA", "buscar", 10)])

    def test_embeddings_por_minuto(self):
        self.keys()
        S.save_config({"central_limites": {"embeddings": 100}})
        now = [float(int(time.time()))]
        with mock.patch.object(S.CENTRAL, "now", lambda: now[0]):
            self.assertEqual(self.central("embeddings", {"textos": [f"texto {i}" for i in range(60)]})[0], 200)
            st, r = self.central("embeddings", {"textos": [f"texto {i}" for i in range(41)]})
            self.assertEqual((st, r["espera"]), (429, 60))
            now[0] += 30
            self.assertEqual(self.central("embeddings", {"textos": [f"texto {i}" for i in range(40)]})[0], 200)
            now[0] += 31  # o primeiro lote saiu da janela
            self.assertEqual(self.central("embeddings", {"textos": [f"texto {i}" for i in range(60)]})[0], 200)
            st, r = self.central("embeddings", {"textos": ["texto 1"]})
            self.assertEqual((st, r["espera"]), (429, 29))

    def test_retry_after_no_429(self):
        self.keys()
        S.save_config({"central_limites": {"gerar": 50}})
        e = S.CENTRAL._state()
        e["dia"]["contas"]["economia"] = {"gerar": 50}
        C._write_json(S.CENTRAL.file, e)
        req = S.urllib.request.Request(self.url + "/api/central/gerar", data=json.dumps({"ia": "correria.claude", "instructions": "Oi"}).encode(),
                                       method="POST", headers={"X-App": "economia", "Authorization": "Bearer " + APP_KEY, "Content-Type": "application/json"})
        with self.assertRaises(S.urllib.error.HTTPError) as x:
            S.urllib.request.urlopen(req, timeout=10)
        self.assertEqual(x.exception.code, 429)
        self.assertEqual(x.exception.headers["Retry-After"], str(json.loads(x.exception.read())["espera"]))


class TestServices(Base):
    def test_vetores_na_ordem_e_limpos(self):
        self.keys()
        texts = ["texto 5", "texto 2 com o (11) 98765-4321", "texto 9", "texto 1 IMEI: 012345678901234"]
        st, r = self.central("embeddings", {"textos": texts, "tipo": "RETRIEVAL_DOCUMENT"})
        self.assertEqual((st, r["modelo"], r["dim"]), (200, "gemini-embedding-001", 768))
        self.assertEqual([v.index(1.0) for v in r["vetores"]], [5, 2, 9, 1])  # na ordem, e normalizados
        request = self.f.requests("google", VECTOR_ROUTE)[-1][3]["requests"]
        self.assertEqual([x["taskType"] for x in request], ["RETRIEVAL_DOCUMENT"] * 4)
        self.assertEqual({x["outputDimensionality"] for x in request}, {768})
        sent = [x["content"]["parts"][0]["text"] for x in request]
        self.assertEqual(sent[1], "texto 2 com o […]")
        self.assertEqual(sent[3], "texto 1 IMEI […]")
        self.assertEqual(S.USAGE.summary()["hoje"]["tipos"], {"sentido:economia": 1})
        self.assertEqual(S.COSTS.summary()["tipos"][0]["tipo"], "sentido:economia")

    def test_busca_com_fontes(self):
        self.keys()
        st, r = self.central("buscar", {"pergunta": "preço do café 500 g", "instrucoes": "Só lojas do Brasil."})
        self.assertEqual(st, 200)
        self.assertEqual(r["texto"], "Achei: R$ 10,00 na Loja Exemplo.")
        self.assertEqual(r["fontes"], [{"titulo": "Loja Exemplo", "url": "https://loja-exemplo.com.br/p"}])
        self.assertEqual((r["modelo"], "dados" in r, "uso" in r), ("gemini-helium", False, False))
        request = self.f.requests("google", HELIUM)[-1][3]
        self.assertEqual(request["tools"], [{"google_search": {}}])
        st, r = self.central("buscar", {"pergunta": "preço do café", "formato": "json"})
        self.assertEqual(r["dados"], {"preco": 10})
        c = S.COSTS.summary()["tipos"][0]
        self.assertEqual((c["tipo"], c["chamadas"], c["entrada"], c["saida"], c["buscas"]), ("busca:economia:gemini", 2, 200, 50, 2))
        self.assertEqual(c["ia"], "gemini", "1.151.0: a IA de cada tipo, para o Agrupar por IA")

    def test_busca_recusa_o_que_sobra(self):
        self.keys()
        for qst in ("recall do celular IMEI 01-234567-890123-4", "garantia do número de série ABC12345", "ligar para 1199 9887 7665"):
            st, r = self.central("buscar", {"pergunta": qst})
            self.assertEqual(st, 400, qst)
            self.assertIn("IMEI", r["erro"])
        self.assertEqual(self.central("buscar", {"pergunta": "feriados de 2026-12-25 a 01/01/2027 às 10:30"})[0], 200)
        self.assertEqual(len(self.f.requests("google", HELIUM)), 1)

    def test_gerar_pelo_claude(self):
        self.keys()
        structure = {"nome": {"description": "O nome.", "required": True, "selector": {"text": {}}},
                     "itens": {"selector": {"object": {"multiple": True, "fields": {"qual": {"selector": {"object": {}}}}}}},
                     "ok": {"selector": {"boolean": {}}}}
        photo = {"nome": "foto.jpg", "tipo": "image/jpeg", "base64": "data:image/jpeg;base64,/9j/4AAQ"}
        pdf = {"nome": "nota.pdf", "tipo": "application/pdf", "base64": "JVBERi0xLjQ="}
        st, r = self.central("gerar", {"ia": "correria.claude", "task_name": "Inventário", "instructions": "Leia. Fone (11) 99999-1234.",
                                       "structure": structure, "anexos": [photo, pdf]})
        self.assertEqual(st, 200, r)
        self.assertEqual(r["data"], {"nome": "Furadeira", "itens": [{"qual": {"a": 1}}], "ok": True})
        self.assertEqual((r["ia"], r["modelo"], r["uso"]["entrada"], r["uso"]["saida"]), ("correria.claude", "claude-opus-5-6", 1000, 200))
        self.assertAlmostEqual(r["uso"]["custo_usd"], (1000 * 4 + 200 * 20) / 1e6)
        self.assertEqual(r["uso"]["precos_de"], P.prices_day()[:7], "o mês da tabela de preços, para a nota do custo dos apps")
        _, _, hdr, body = self.f.requests("claude", "/v1/messages")[-1]
        self.assertEqual((hdr["Anthropic-Beta"], body["fallbacks"], body["max_tokens"]), ("server-side-fallback-2026-07-01", "default", 16000))
        for forbidden in ("temperature", "top_p", "top_k", "thinking", "tool_choice"):
            self.assertNotIn(forbidden, body)
        self.assertEqual(body["output_config"]["effort"], "medium")
        schema = body["output_config"]["format"]
        self.assertEqual(schema["type"], "json_schema")
        self.assertEqual(schema["schema"]["required"], ["nome"])
        self.assertEqual(schema["schema"]["properties"]["itens"]["items"]["properties"]["qual"]["type"], "string")
        blocks = body["messages"][0]["content"]
        self.assertEqual([b["type"] for b in blocks], ["image", "document", "text"])
        self.assertEqual(blocks[0]["source"], {"type": "base64", "media_type": "image/jpeg", "data": "/9j/4AAQ"})
        self.assertEqual(blocks[2]["text"], "Leia. Fone […].")
        S.save_config({"claude_modelo": "claude-haiku-5-5"})  # O Haiku também leva o fallback; sem estrutura, o texto
        st, r = self.central("gerar", {"ia": "correria.claude", "instructions": "Diga oi."})
        self.assertEqual(r["data"], "Olá, Beto.")
        _, _, hdr, body = self.f.requests("claude", "/v1/messages")[-1]
        self.assertEqual((hdr["Anthropic-Beta"], body["fallbacks"], body["model"]), ("server-side-fallback-2026-07-01", "default", "claude-haiku-5-5"))
        # O que o app pediu (o task_name) vai junto, para o Uso da IA dizer o que gasta; sem ele, como antes
        self.assertEqual(S.USAGE.summary()["hoje"]["tipos"], {"direta:economia:claude:inventário": 1, "direta:economia:claude": 1})

    def test_gerar_pelo_gemini(self):
        self.keys()
        structure = {"nome": {"selector": {"text": {}}}, "extra": {"selector": {"object": {}}},
                     "tipo": {"selector": {"select": {"options": ["a", {"value": "b", "label": "B"}], "multiple": True}}},
                     "n": {"selector": {"number": {"min": 0}}}}
        st, r = self.central("gerar", {"ia": "correria.gemini", "instructions": "Leia.", "structure": structure,
                                       "anexos": [{"tipo": "image/png", "base64": "iVBORw0KGgo="}]})
        self.assertEqual(st, 200, r)
        self.assertEqual(r["data"], {"nome": "Furadeira", "extra": {"cor": "azul"}})
        self.assertEqual((r["modelo"], r["uso"]["entrada"], r["uso"]["saida"]), ("gemini-helium", 50, 10))
        body = self.f.requests("google", HELIUM)[-1][3]
        g = body["generationConfig"]
        self.assertEqual(g["responseMimeType"], "application/json")
        self.assertEqual(g["responseSchema"]["properties"]["tipo"], {"type": "ARRAY", "items": {"type": "STRING", "enum": ["a", "b"]}})
        self.assertEqual(g["responseSchema"]["properties"]["n"], {"type": "NUMBER"})
        self.assertNotIn("additionalProperties", json.dumps(g))
        self.assertEqual(body["contents"][0]["parts"][0], {"inline_data": {"mime_type": "image/png", "data": "iVBORw0KGgo="}})
        st, r = self.central("gerar", {"ia": "correria.gemini", "instructions": "Diga oi."})
        self.assertEqual(r["data"], "Olá, Ana.")


    def test_1_138_busca_com_fonte_pelo_claude(self):
        """O buscar com ia correria.claude vai pela busca na web do Claude; as fontes são as citadas ou, sem citação, as que a busca achou."""
        self.keys()
        st, r = self.central("buscar", {"pergunta": "manual da furadeira Marca Exemplo 13", "instrucoes": "Só do Brasil.", "ia": "correria.claude"})
        self.assertEqual(st, 200, r)
        self.assertEqual(r["texto"], "Achei a Furadeira por R$ 199.")
        self.assertEqual(r["fontes"], [{"titulo": "Manual da Furadeira", "url": "https://fabricante-exemplo.com.br/manual"}])
        self.assertEqual((r["modelo"], "uso" in r), ("claude-opus-5-6", False))
        body = self.f.requests("claude", "/v1/messages")[-1][3]
        self.assertEqual((body["tools"], body["system"]), ([P.WEB_SEARCH], "Só do Brasil."))
        st, r = self.central("buscar", {"pergunta": "manual da furadeira", "formato": "json", "ia": "correria.claude"})
        self.assertEqual(r["dados"], {"nome": "Furadeira", "itens": [], "ok": True})
        self.assertEqual(r["fontes"], [{"titulo": "Loja Exemplo", "url": "https://loja-exemplo.com.br/f"}])
        c = [t for t in S.COSTS.summary()["tipos"] if t["tipo"] == "busca:economia:claude"][0]
        self.assertEqual(c["ia"], "claude")
        self.assertEqual((c["chamadas"], c["buscas"]), (2, 2))
        self.assertEqual(self.central("buscar", {"pergunta": "café", "ia": "outra"})[0], 400)
        self.assertEqual(len(self.f.requests("google", HELIUM)), 0, "o Gemini nem foi chamado")
        S.save_config({"gemini_chave": ""})  # só o Claude: sem ia, vai por ele
        st, r = self.central("buscar", {"pergunta": "café"})
        self.assertEqual((st, r["texto"]), (200, "Achei a Furadeira por R$ 199."))
        st, r = self.central("buscar", {"pergunta": "café", "ia": "correria.gemini"})
        self.assertEqual(st, 503)
        self.assertIn("Gemini", r["erro"])

    def test_1_138_pesquisar_na_internet(self):
        """A IA de pesquisar dos apps pela central, com a busca na web do Claude ou a Busca do Google do Gemini."""
        self.keys()
        structure = {"nome": {"selector": {"text": {}}}, "ok": {"selector": {"boolean": {}}}}
        st, r = self.central("gerar", {"ia": "correria.claude", "instructions": "Ache a furadeira.", "structure": structure, "pesquisar": True})
        self.assertEqual(st, 200, r)
        self.assertEqual(r["data"], {"nome": "Furadeira", "itens": [], "ok": True})
        body = self.f.requests("claude", "/v1/messages")[-1][3]
        self.assertEqual(body["tools"], [P.WEB_SEARCH])
        self.assertNotIn("format", body["output_config"], "com a busca, o formato vai no texto")
        self.assertIn("JSON Schema", body["messages"][0]["content"][-1]["text"])
        st, r = self.central("gerar", {"ia": "correria.claude", "instructions": "Preço da furadeira?", "pesquisar": True})
        self.assertEqual(r["data"], "Achei a Furadeira por R$ 199.", "só o texto depois da busca")
        self.f.mode["claude"] = "pausa"
        n = len(self.f.requests("claude", "/v1/messages"))
        st, r = self.central("gerar", {"ia": "correria.claude", "instructions": "Preço da furadeira?", "pesquisar": True})
        self.assertEqual((st, r["data"], r["uso"]["entrada"]), (200, "Achei a Furadeira por R$ 199.", 2000))
        second = self.f.requests("claude", "/v1/messages")[-1][3]
        self.assertEqual(len(self.f.requests("claude", "/v1/messages")) - n, 2)
        self.assertEqual([m["role"] for m in second["messages"]], ["user", "assistant"], "o pause_turn volta igual")
        self.f.mode["claude"] = None
        st, r = self.central("gerar", {"ia": "correria.gemini", "instructions": "Preço da furadeira?", "structure": {"preco": {"selector": {"number": {}}}},
                                       "pesquisar": True})
        self.assertEqual((st, r["data"]), (200, {"preco": 10}))
        body = self.f.requests("google", HELIUM)[-1][3]
        self.assertEqual(body["tools"], [{"google_search": {}}])
        st, r = self.central("gerar", {"ia": "correria.gemini", "instructions": "Preço?", "pesquisar": True})
        self.assertEqual(r["data"], "Achei: R$ 10,00 na Loja Exemplo.")
        st, r = self.central("gerar", {"ia": "correria.claude", "instructions": "Ache.", "pesquisar": True,
                                       "anexos": [{"tipo": "image/png", "base64": "iVBORw0KGgo="}]})
        self.assertEqual(st, 400)
        self.assertIn("pesquisar", r["erro"])


    def test_1_164_a_fala_em_texto_pelo_gemini(self):
        """O Falar dos apps: o som (PCM) vira um .wav para o Google, em português, sem ele guardar; o texto volta com o custo."""
        self.keys()
        pcm = bytes(range(256)) * 100
        st, r = self.central("transcrever", {"audio": base64.b64encode(pcm).decode()})
        self.assertEqual((st, r["texto"], r["modelo"]), (200, "Comprar leite amanhã.", "gemini-transcribe-1"))
        self.assertEqual(r["uso"], {"entrada": 2000, "saida": 100, "custo_usd": 0.00325, "precos_de": P.prices_day()[:7]})
        c = self.f.requests("google", "/interactions")[-1][3]
        sound = base64.b64decode(c["input"][0]["data"])
        with wave.open(io.BytesIO(sound)) as w:
            self.assertEqual((w.getnchannels(), w.getsampwidth(), w.getframerate(), w.readframes(w.getnframes())), (1, 2, 16000, pcm))
        self.assertEqual((c["model"], c["store"], c["input"][0]["mime_type"]), ("gemini-transcribe-1", False, "audio/wav"))
        self.assertEqual(c["generation_config"]["transcription_config"]["language_codes"], ["pt-BR"])
        self.assertEqual(S.COSTS.summary()["tipos"][0]["tipo"], "fala:economia:gemini")
        self.assertEqual([(u["nome"], u["servico"], u["hoje"]) for u in S.CENTRAL.used()], [("EconomIA", "transcrever", 1)])

    def test_1_180_a_conversa_com_as_vozes(self):
        """O Gravar conversa do MemorIA: uma parte de até 6 min e meio, palavra por palavra, com quem falou cada trecho."""
        self.keys()
        self.f.mode["gemini"] = "vozes"
        pcm = bytes(16000 * 2 * 360)  # 6 minutos: no Falar, não passa
        sound = {"audio": base64.b64encode(pcm).decode()}
        self.assertEqual(self.central("transcrever", sound)[0], 400)
        st, r = self.central("transcrever", dict(sound, vozes=True))
        self.assertEqual((st, r["vozes"]), (200, [{"voz": 0, "texto": "Bom dia. Como está o Davi?"}, {"voz": 1, "texto": "Ainda com febre."}, {"voz": 0, "texto": "Volte na sexta."}]))
        self.assertEqual(r["texto"], "Bom dia. Como está o Davi?\nAinda com febre.\nVolte na sexta.")
        c = self.f.requests("google", "/interactions")[-1][3]
        self.assertEqual(c["generation_config"]["transcription_config"], {"language_codes": ["pt-BR"], "mode": {"type": "verbatim", "diarization_mode": "speaker"}})
        self.assertEqual((c["store"], len(base64.b64decode(c["input"][0]["data"]))), (False, len(pcm) + 44))
        self.assertEqual(S.COSTS.summary()["tipos"][0]["tipo"], "fala:economia:gemini:escrever a conversa gravada")
        self.f.mode["gemini"] = "ok"  # sem os trechos: uma voz com tudo
        self.assertEqual(self.central("transcrever", dict(sound, vozes=True))[1]["vozes"], [{"voz": 0, "texto": "Comprar leite amanhã."}])
        self.f.mode["gemini"] = "vazio"
        self.assertEqual(self.central("transcrever", dict(sound, vozes=True))[1]["vozes"], [])
        st, r = self.central("transcrever", {"audio": base64.b64encode(bytes(16000 * 2 * 1500)).decode(), "vozes": True})
        self.assertEqual((st, r["erro"]), (400, "Pedido grande demais."))
        st, r = self.central("transcrever", {"audio": base64.b64encode(bytes(16000 * 2 * 721)).decode(), "vozes": True})
        self.assertEqual((st, r["erro"]), (400, "audio: de 0,4 segundo a 12 minutos."))

    def test_1_164_a_fala_que_nao_da(self):
        self.keys()
        sound = {"audio": base64.b64encode(bytes(32000)).decode()}
        for bad in ({}, {"audio": 7}, {"audio": "não é base64"}, {"audio": base64.b64encode(bytes(100)).decode()}):
            self.assertEqual(self.central("transcrever", bad)[0], 400, bad)
        self.f.mode["gemini"] = "vazio"  # nada entendido: o app diz para tentar de novo
        self.assertEqual(self.central("transcrever", sound)[1]["texto"], "")
        self.f.mode["gemini"] = "torto"
        self.assertEqual(self.central("transcrever", sound), (502, {"erro": "O Google não passou a fala para texto. Tente de novo.", "recusado": False}))
        self.f.mode["gemini"] = 429
        self.assertEqual(self.central("transcrever", sound)[1]["espera"], 37)
        S.save_config({"central_limites": {"transcrever": 50}})
        with mock.patch.object(S.CENTRAL, "_state", return_value={"dia": {"data": "x", "contas": {"economia": {"transcrever": 50}}}, "usado": {}}):
            self.assertEqual(self.central("transcrever", sound)[1]["erro"], "O limite de 50 pedidos por dia deste módulo acabou.")
        self.keys(gemini=False)
        self.assertEqual(self.central("transcrever", sound), (503, {"erro": "O CorrerIA está sem a chave do Gemini."}))
        self.assertNotIn("transcrever", self.public_item)

    def test_1_164_o_falar_daqui_pelo_gemini(self):
        """O microfone da Conversa e o áudio do WhatsApp com o Gemini API escolhido; sem a chave, volta o automático."""
        self.addCleanup(S.save_config, {"fala": ""})
        self.assertEqual([o["id"] for o in S.app_state()["fala_tela"]["opcoes"]], ["stt.simulada", "stt.outra_simulada"])
        self.keys(claude=False)
        S.save_config({"fala": "correria.gemini"})
        e = S.app_state()
        self.assertEqual((e["fala_tela"]["nome"], e["fala"]["nome"], e["fala_tela"]["automatico"]), ("Gemini API", "Gemini API", "Fala simulada (teste)"))
        self.assertEqual(S.SPEECH.text(bytes(32000), "wav", "correria.gemini"), "Comprar leite amanhã.")
        S.SPEECH.text(b"OggS-audio", "ogg", "correria.gemini")
        self.assertEqual(self.f.requests("google", "/interactions")[-1][3]["input"][0], {"type": "audio", "mime_type": "audio/ogg", "data": base64.b64encode(b"OggS-audio").decode()})
        self.assertEqual({t["tipo"]: t["chamadas"] for t in S.COSTS.summary()["tipos"]}, {"fala:correria:gemini": 2})
        self.f.mode["gemini"] = "torto"
        with self.assertRaisesRegex(S.speech_text.SpeechError, "não passou a fala para texto") as x:
            S.SPEECH.text(bytes(32000), "wav", "correria.gemini")
        self.assertTrue(x.exception.once_more)
        self.f.mode["gemini"] = "vazio"
        with self.assertRaisesRegex(S.speech_text.SpeechError, "Não entendi"):
            S.SPEECH.text(bytes(32000), "wav", "correria.gemini")
        self.keys(gemini=False)
        self.assertEqual((S.app_state()["fala_tela"]["nome"], S.app_state()["fala_tela"]["escolha_sumiu"]), ("Fala simulada (teste)", True))


class TestErrors(Base):
    def test_erros_do_google(self):
        self.keys()
        self.f.mode["gemini"] = 429
        st, r = self.central("embeddings", {"textos": ["a"]})
        self.assertEqual((st, r["espera"]), (429, 37))
        self.f.mode["gemini"] = 500
        self.assertEqual(self.central("embeddings", {"textos": ["a"]})[0], 503)
        self.f.mode["gemini"] = "torto"
        self.assertEqual(self.central("embeddings", {"textos": ["a"]})[0], 502)
        self.f.mode["gemini"] = 403
        st, r = self.central("gerar", {"ia": "correria.gemini", "instructions": "Oi"})
        self.assertEqual(st, 503)
        self.assertEqual(("recusou a chave" in r["erro"], r["recusado"]), (True, False))
        self.f.mode["gemini"] = "vazio"
        st, r = self.central("gerar", {"ia": "correria.gemini", "instructions": "Oi"})
        self.assertEqual(st, 502)
        self.assertEqual(self.central("buscar", {"pergunta": "café"})[0], 502)
        self.assertEqual((S.USAGE.summary()["hoje"]["erros"], S.USAGE.summary()["hoje"]["cota"]), (5, 1))
        with mock.patch.object(P, "GEMINI_API", "http://127.0.0.1:9"):
            self.assertEqual(self.central("embeddings", {"textos": ["a"]})[0], 503)
        self.assertEqual(P.google_error(400, b'{"error": {"message": "x"}}').status, 502)
        self.assertEqual(P.google_error(429, b"nada").waits, 60)

    def test_erros_do_claude(self):
        self.keys()
        generate = {"ia": "correria.claude", "instructions": "Oi"}
        self.f.mode["claude"] = 529  # sobrecarregado uma vez: tenta de novo
        self.assertEqual(self.central("gerar", generate)[0], 200)
        self.assertEqual(len(self.naps), 1)
        self.f.mode["claude"] = 429  # o retry-after, até 3 vezes; depois, 429 para o app
        st, r = self.central("gerar", generate)
        self.assertEqual((st, r["espera"]), (429, 7))
        self.assertEqual(self.naps[1:], [7, 7, 7])  # 3 vezes de novo; depois, o app
        self.f.mode["claude"] = 400
        st, r = self.central("gerar", generate)
        self.assertEqual(st, 502)
        self.assertRegex(r["erro"], "^A Anthropic não aceitou o pedido. Resposta dela: «.*estranho", "sem uma frase nossa, vai a da empresa")
        self.assertIs(r["recusado"], True, "o módulo não manda o mesmo de novo")
        self.assertIn("estranho", S.USAGE.summary()["ultimas"][0]["erro"], "ele fica no Uso da IA")
        self.f.mode["claude"] = "recusa"
        st, r = self.central("gerar", generate)
        self.assertEqual(st, 502)
        self.assertEqual(("cyber" in r["erro"], r["recusado"]), (True, True))
        self.f.mode["claude"] = "corte"
        self.assertEqual(self.central("gerar", generate)[0], 502)
        self.f.mode["claude"] = None
        S.save_config({"claude_chave": "sk-ant-api03-outra-chave-" + "w" * 30})
        self.assertEqual(self.central("gerar", generate)[0], 503)
        with mock.patch.object(P, "CLAUDE_API", "http://127.0.0.1:9"):
            self.assertEqual(self.central("gerar", generate)[0], 503)

    def test_o_disco_cheio_nao_tira_a_resposta(self):
        """Sem lugar para guardar o uso ou o custo, a resposta, que já foi paga, chega ao app; o registro diz por quê."""
        self.keys()
        for where, counted in ((S.USAGE, 0), (S.COSTS, 1)):
            says = []
            with mock.patch.object(where, "record", side_effect=OSError(28, "No space left on device")), \
                    mock.patch.object(S, "log", lambda *a: says.append(" ".join(map(str, a)))):
                st, r = self.central("buscar", {"pergunta": "preço do café 500 g"})
            self.assertEqual((st, r.get("texto")), (200, "Achei: R$ 10,00 na Loja Exemplo."))
            self.assertEqual(says, ["Uso da IA: não consegui guardar as contas: [Errno 28] No space left on device"])
            self.assertEqual((S.USAGE.summary()["hoje"]["chamadas"], S.COSTS.summary()["tipos"]), (counted, []))
        spoken = []

        def says(*a):
            spoken.append(str(a[0]).split(":")[0])
        with mock.patch.object(os, "replace", side_effect=OSError(28, "No space left on device")), mock.patch.object(S, "log", says), \
                mock.patch.object(S.DATABASE, "_by", side_effect=OSError(28, "No space left on device")), \
                mock.patch.object(S.CENTRAL, "log", says):  # nenhum arquivo do app grava
            st, r = self.central("buscar", {"pergunta": "preço do café 500 g"})
        self.assertEqual((st, r.get("texto"), sorted(spoken)), (200, "Achei: R$ 10,00 na Loja Exemplo.", ["Central", "Uso da IA"]))

    def test_sem_chave_nos_provedores(self):
        for f in (lambda: P.claude_ask("", "GET", "/models"), lambda: P.gemini_request("", "GET", "models")):
            with self.assertRaises(P.ProviderError) as x:
                f()
            self.assertEqual(x.exception.status, 503)


class TestParts(unittest.TestCase):
    def test_tarefa_do_app(self):
        """O nome do pedido de cada app, do task_name, sem o nome do app nem o site ou o serviço do fim."""
        cases = {"GerencIA: ler holerite": "ler holerite", "GerencIA: conversa": "conversa", "GerencIA: preço do kWh": "preço do kwh",
                 "GerencIA: ofertas de banco.exemplo.com": "ofertas", "GerencIA: promoções de Ana Serviços": "promoções",
                 "GerencIA: promoções de parceiros": "promoções de parceiros", "CorrerIA · ler o arquivo": "ler o arquivo",
                 "Inventário": "inventário", "GerencIA": "", "": "", None: "", "x: Achar_o-item!!": "achar o item",
                 "App: " + "palavra " * 20: ("palavra " * 6).strip()[:40].strip()}
        for name, awaited in cases.items():
            self.assertEqual(C.task("gerencia", name), awaited, name)
        self.assertEqual(C.task("economia", "EconomIA"), "")

    def test_custo_guarda_a_ia(self):
        """Cada tipo do custo guarda a IA (Claude ou Gemini), pelo modelo; Sem o custo de cada dia."""
        from datetime import date, datetime
        folder = os.path.join(os.environ.get("TMPDIR") or os.environ.get("TEMP") or "/tmp", "correria-custo-dias")
        os.makedirs(folder, exist_ok=True)
        file = os.path.join(folder, "custo.json")
        if os.path.exists(file):
            os.remove(file)
        self.addCleanup(lambda: os.path.exists(file) and os.remove(file))
        c = C.Costs(file)
        c.record("conversa:claude", "claude-opus-5-5", {"entrada": 1000, "saida": 100}, now=datetime(2026, 12, 2, 10))
        c.record("direta:gerencia:gemini:ler holerite", "gemini-3.8-flash", {"entrada": 1000}, now=datetime(2026, 12, 4, 10))
        c.record("resumo", "claude-opus-5-5", {"entrada": 1000}, now=datetime(2026, 11, 30, 10))
        r = c.summary(today=date(2026, 12, 5))
        self.assertNotIn("dias", r)
        self.assertEqual({t["tipo"]: t.get("ia") for t in r["tipos"]}, {"conversa:claude": "claude", "direta:gerencia:gemini:ler holerite": "gemini"})

    def test_limpar_e_sobra(self):
        cases = {"Ligue (11) 99999-1234 amanhã": "Ligue […] amanhã", "+55 11 98765-4321": "[…]", "IMEI 012345678901234": "IMEI […]",
                 "R$ 1.234,56 em 20/11": "R$ 1.234,56 em 20/11", "Série 2024 nova": "Série 2024 nova"}
        for t, awaited in cases.items():
            self.assertEqual(private_numbers.clean(t), awaited, t)
        self.assertTrue(private_numbers.looks_private("123 456 789 012"))
        self.assertFalse(private_numbers.looks_private("de 2026-12-25 a 01/01/2027, às 10:30, R$ 1.299,90"))

    def test_esquema_de_cada_seletor(self):
        s, free_list = P.schema({"t": {"selector": {"text": {"multiline": True}}, "required": True},
                               "n": {"selector": {"number": {}}, "description": "Quantos."},
                               "b": {"selector": {"boolean": {}}},
                               "s": {"selector": {"select": {"options": ["x", "y"]}}},
                               "m": {"selector": {"select": {"options": [{"value": "a"}], "multiple": True}}},
                               "o": {"selector": {"object": {"fields": {"k": {"selector": {"text": {}}, "required": True}}}}},
                               "l": {"selector": {"object": {"multiple": True}}},
                               "x": {"selector": {"outro": {}}}})
        p = s["properties"]
        self.assertEqual((s["required"], s["additionalProperties"]), (["t"], False))
        self.assertEqual(p["t"]["type"], "string")
        self.assertEqual((p["n"]["type"], p["n"]["description"]), ("number", "Quantos."))
        self.assertEqual(p["b"]["type"], "boolean")
        self.assertEqual(p["s"]["enum"], ["x", "y"])
        self.assertEqual((p["m"]["type"], p["m"]["items"]["enum"]), ("array", ["a"]))
        self.assertEqual((p["o"]["type"], p["o"]["required"], p["o"]["additionalProperties"]), ("object", ["k"], False))
        self.assertEqual((p["l"]["type"], p["l"]["items"]["type"]), ("array", "string"))
        self.assertEqual(p["x"]["type"], "string")
        self.assertIn(["l", "[]"], free_list)
        self.assertEqual(P.restore({"l": ['{"a": 1}', "nada", "", 3]}, [["l", "[]"]]), {"l": [{"a": 1}, {}, {}, {}]})
        self.assertEqual(P.restore({"z": 1}, [["l"]]), {"z": 1})
        g = P.to_gemini(p["o"])
        self.assertEqual((g["type"], g["propertyOrdering"], "additionalProperties" in g), ("OBJECT", ["k"], False))
        for bad in ({"a b": {}}, {"a": 1}):
            with self.assertRaises(ValueError):
                P.schema(bad)

    def test_anexos(self):
        self.assertEqual(ai_files.check_attachments(None), [])
        for bad in ("x", [{"tipo": "image/png", "base64": "@@"}], [{"tipo": "image/png", "base64": ""}]):
            with self.assertRaises(ValueError):
                ai_files.check_attachments(bad)
        two = [{"tipo": "image/gif", "base64": "YWJj"}, {"tipo": "image/gif", "base64": "YQ=="}]
        with self.assertRaisesRegex(ValueError, "ao todo"):
            ai_files.check_attachments(two, 3)
        self.assertEqual(len(ai_files.check_attachments(two * 20)), 40, "quantos couberem no tamanho")
        self.assertEqual([ai_files.attachments_fit(p) // 1024 // 1024 for p in ("claude", "chatgpt", "gemini", "openrouter", "ha")], [96, 37, 37, 15, 15])

    def test_o_limite_novo_do_google_vale_em_tudo(self):
        """O tamanho de um pedido e os textos de cada um vêm da tabela service-limits, e o central.json os leva aos módulos."""
        from ai import central
        self.assertEqual((central.voices_seconds(), central.Central.info({"central_apps": True}, "u", "i")["limites"]), (720, {"pedido_mb": 37, "textos_por_pedido": 100}))
        with mock.patch.object(S.tables, "service_limit", lambda service, field: {"pedido_mb": 100, "textos_por_pedido": 250}[field]):
            self.assertEqual((central.voices_seconds(), central.Central.info({"central_apps": True}, "u", "i")["limites"]), (1440, {"pedido_mb": 75, "textos_por_pedido": 250}))
            self.assertEqual(len(ai_files.check_attachments([{"tipo": "image/gif", "base64": "YWJj" * (8 << 20)}])), 1)

    def test_precos_e_json(self):
        from datetime import date
        self.assertEqual(P.price("gemini-3.8-flash", date(2026, 12, 31))[:2], (0.75, 3.75))
        self.assertEqual(P.price("gemini-3.8-flash", date(2027, 1, 1))[:2], (1.50, 7.50))
        self.assertAlmostEqual(P.cost("claude-opus-5-5", {"entrada": 1e6, "saida": 1e6, "cache_lida": 1e6, "cache_gravada": 1e6, "buscas": 100}),
                               4 + 20 + 0.2 + 5 + 1)
        self.assertEqual(P.json_from_text('```json\n{"a": 1}\n```'), {"a": 1})
        self.assertIsNone(P.json_from_text("nada"))


if __name__ == "__main__":
    unittest.main()
