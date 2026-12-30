"""A Conversa pelo Gemini direto (direto.Gemini) e as ferramentas pelo sentido (direto.Sentido): as functionDeclarations, o functionCall e o
functionResponse, o que volta igual (o thoughtSignature), a mudança que vira o pedido do sim, a recusa, o corte, a pesquisa na internet pelo
buscar (a Busca do Google numa chamada à parte) e os vetores guardados em /data. Sem rede: um Google de mentira. Dados inventados (Ana)."""
import json
import os
import unittest
from datetime import datetime
import unittest.mock as mock

from tests.base import FakeApp, FakeServer, temp_folder, import_server, FAKE_TOOLS
from integrations import apps as A
from ai import direct as D
from ai import tool_scope as E
from ai import tools_correria as F
from ai import ai_correria as I
from ai import provider_apis as P

ANA = {"id": "person.ana", "nome": "Ana"}
NOW = datetime(2026, 12, 14, 9, 30)
GEMINI = "teste-chave-do-gemini_" + "g" * 17  # 39 letras, como a do AI Studio
USAGE = {"promptTokenCount": 800, "candidatesTokenCount": 60, "thoughtsTokenCount": 40, "cachedContentTokenCount": 500}
DO_SEARCH = {"nome": "procurar", "titulo": "Procurar", "descricao": "Procura um gasto pelo nome.", "grava": False, "apaga": False,
            "entrada": {"type": "object", "properties": {"texto": {"type": "string"}}, "additionalProperties": False}}
WORDS = {"procur": 5, "padaria": 5, "resumo": 7, "contas": 7}
ROUTE = "/models/gemini-3.8-flash:generateContent"
VECTOR_ROUTE = f"/models/{P.embedding_model()}:batchEmbedContents"


def vector(t):
    """O vetor de mentira: um 1 na posição de cada palavra conhecida (e um pouco na 0, para nenhum ficar zerado)."""
    v = [0.0] * P.DIM
    v[0] = 0.1
    for p, i in WORDS.items():
        if p in t.lower():
            v[i] = 1.0
    return v


def response(*parts, stop_point="STOP", **extra):
    return dict({"candidates": [{"content": {"role": "model", "parts": list(parts)}, "finishReason": stop_point}], "usageMetadata": USAGE}, **extra)


def call(name, args=None, i="c1", **extra):
    return dict({"functionCall": dict({"name": name, "args": args or {}}, **({"id": i} if i else {}))}, **extra)


class Google(FakeServer):
    """O Google de mentira: os vetores e o generateContent (a fila; a busca com fonte responde sozinha)."""

    def __init__(self, *queue):
        self.queue, self.searches, self.vectors = list(queue), [], []

        def generate(h, c):
            if any("google_search" in t for t in c.get("tools") or []):
                self.searches.append(c)
                return 200, {"candidates": [{"content": {"parts": [{"text": "O pão está R$ 10,00 na Padaria Exemplo."}]}, "groundingMetadata": {
                    "webSearchQueries": ["preço do pão"], "groundingChunks": [{"web": {"uri": "https://padaria-exemplo.com.br/pao", "title": "Padaria Exemplo"}}]}}],
                    "usageMetadata": {"promptTokenCount": 30, "candidatesTokenCount": 10}}
            x = self.queue.pop(0)
            return x if isinstance(x, tuple) else (200, x)

        def embed(h, c):
            self.vectors.append([(r["taskType"], r["content"]["parts"][0]["text"]) for r in c["requests"]])
            return 200, {"embeddings": [{"values": vector(r["content"]["parts"][0]["text"])} for r in c["requests"]]}
        super().__init__({ROUTE: generate, VECTOR_ROUTE: embed})

    def bodies(self):
        return [p[3] for p in self.requests if p[1] == ROUTE and not any("google_search" in t for t in p[3].get("tools") or [])]


class Base(unittest.TestCase):
    def setUp(self):
        self.share, self.data = temp_folder(self), temp_folder(self)
        self.app = FakeApp("GerencIA", tools=FAKE_TOOLS + [DO_SEARCH])
        self.addCleanup(self.app.close)
        self.app.publish(self.share, "gerencia")
        self.tool_def = F.Tools(A.Apps(self.share, print, cache=0), print)
        self.records, self.logs = [], []
        self.file = os.path.join(self.data, "vetores_ferramentas.json")
        P.BASICS_ONLY.clear()

    def google(self, *queue):
        self.srv = Google(*queue)
        self.addCleanup(self.srv.close)
        p = mock.patch.object(P, "GEMINI_API", self.srv.url)
        p.start()
        self.addCleanup(p.stop)
        return self.srv

    def direction(self, **kw):
        return D.SemanticSearch(GEMINI, self.file, log=self.logs.append, record=lambda *a: self.records.append(a), **kw)

    def engine(self, direction=None):
        return D.Gemini(GEMINI, "gemini-3.8-flash", direction=direction, record=lambda *a: self.records.append(a), log=self.logs.append)

    def answer(self, text_, channel="correria", history_log=None, engine=None, do_research=None):
        self.m = engine or self.engine()
        ag = I.Agent(self.tool_def, lambda instr: self.fail("a IA do Home Assistant não devia ser chamada"), print, do_research=do_research)
        hist = (history_log or [{"papel": "eu", "texto": "oi"}, {"papel": "ia", "texto": "Oi, Ana!"}]) + [{"papel": "eu", "texto": text_}]
        return ag.answer(hist, ANA, channel=channel, client="CorrerIA", now=NOW, engine=self.m)


class TestGemini(Base):
    def test_1_159_o_esforco_vai_escrito_e_sai_no_modelo_que_nao_aceita(self):
        """Sem o thinkingLevel, cada modelo do Gemini tem o seu (os novos, o máximo). O que não aceita responde 400: vai de novo sem
        ele, e as mensagens seguintes já vão sem."""
        refused = (400, {"error": {"status": "INVALID_ARGUMENT", "message": "Unknown field: thinkingLevel"}})
        srv = self.google(response({"text": "Oi, Ana."}), refused, response({"text": "Tudo bem."}), response({"text": "Até mais."}))
        awaited = {"maxOutputTokens": 16000, "thinkingConfig": {"thinkingLevel": "medium"}}
        self.assertEqual(self.answer("oi de novo")["resposta"], "Oi, Ana.")
        self.assertEqual(self.answer("tudo bem?")["resposta"], "Tudo bem.")
        self.assertEqual(self.answer("tchau")["resposta"], "Até mais.")
        self.assertEqual([c["generationConfig"] for c in srv.bodies()], [awaited, awaited, {"maxOutputTokens": 16000}, {"maxOutputTokens": 16000}])
        self.assertEqual(len(self.records), 3, "a recusa que se resolveu não conta como um pedido com erro")

    def test_o_pedido_leva_so_as_que_o_gemini_aceita(self):
        """Passando do número da tabela, o núcleo e as mais perto da pergunta entram primeiro, e o pedido não é recusado."""
        app = {"app": "gerencia", "nome": "GerencIA"}
        items = [{"id": f"gerencia_f{i:02}", "nome": f"f{i:02}", "titulo": "T", "descricao": "x", "grava": False, "apaga": False, "app": app, "entrada": {"type": "object", "properties": {}}} for i in range(20)]
        said = []
        g = D.Gemini("k", "m", log=said.append)
        g.near = {"gerencia_f19", "gerencia_f07"}
        with mock.patch.object(D.tables, "service_limit", return_value=5):
            g.refresh([*items, I.more_tools(["memoria"], {"memoria": "MemorIA"})])
        self.assertEqual({d["name"] for d in g.decl}, {"gerencia__f19", "gerencia__f07", "correria__mais_ferramentas", "gerencia__f00", "gerencia__f01"})
        self.assertIn("aceita 5 por pedido", said[0])
        g.refresh(items)
        self.assertEqual(len(g.decl), 20, "cabendo, vão todas")

    def test_chama_a_funcao_e_devolve_o_resultado(self):
        thought = {"text": "", "thought": True, "thoughtSignature": "assinatura-de-mentira"}
        srv = self.google(response(thought, call("gerencia__resumo", thoughtSignature="sig-2")), response({"text": "Hoje são 3 contas."}))
        r = self.answer("quanto tenho de contas hoje?")
        self.assertEqual(r["resposta"], "Hoje são 3 contas.")
        self.assertEqual(self.app.done[-1]["nome"], "resumo")
        c1, c2 = srv.bodies()
        for k in ("temperature", "topP", "topK"):
            self.assertNotIn(k, c1["generationConfig"])
        decl = c1["tools"][0]["functionDeclarations"]
        names = [d["name"] for d in decl]
        self.assertEqual(names, sorted(names))
        self.assertIn("gerencia__procurar", names)
        post_entry = next(d for d in decl if d["name"] == "gerencia__lancar")
        self.assertEqual(post_entry["parameters"]["type"], "OBJECT")
        self.assertIn(D.SUMMARY, post_entry["parameters"]["properties"])
        self.assertTrue(post_entry["description"].startswith("[grava"))
        system = c1["systemInstruction"]["parts"][0]["text"]
        self.assertNotIn("tool_search_tool_bm25", system)
        self.assertIn("mais ferramentas", system)
        self.assertEqual([m["role"] for m in c1["contents"]], ["user", "model", "user"])
        self.assertIn("Ana", c1["contents"][-1]["parts"][0]["text"])
        # o que o Gemini devolveu volta igual (as assinaturas) e o resultado no functionResponse, com o id
        self.assertEqual(c2["contents"][-2], {"role": "model", "parts": [thought, call("gerencia__resumo", thoughtSignature="sig-2")]})
        fr = c2["contents"][-1]["parts"][0]["functionResponse"]
        self.assertEqual((fr["name"], fr["id"]), ("gerencia__resumo", "c1"))
        self.assertIn("3 contas", fr["response"]["resultado"])
        self.assertEqual(self.records[0][0], "conversa:gemini")
        self.assertEqual(self.records[0][2], {"entrada": 800, "saida": 100})
        self.assertTrue(any("500 do cache" in x for x in self.logs))

    def test_erro_do_app_e_chamada_sem_id(self):
        srv = self.google(response(call("gerencia__resumo", i=None), call("nada__disso", i=None)),
                          response({"text": "Pronto."}))
        self.answer("procura a feira")
        parts = srv.bodies()[1]["contents"][-1]["parts"]
        self.assertEqual([("id" in p["functionResponse"], list(p["functionResponse"]["response"])) for p in parts[:2]],
                         [(False, ["resultado"]), (False, ["erro"])])

    def test_gravar_vira_o_pedido_do_sim(self):
        srv = self.google(response(call("gerencia__lancar", {"descricao": "Padaria", "valor": 25, D.SUMMARY: "Lançar R$ 25,00 de Padaria"})))
        r = self.answer("lança 25 de padaria")
        self.assertEqual(len(srv.bodies()), 1)
        self.assertEqual(r["pendente"][0]["resumo"], "Lançar R$ 25,00 de Padaria")
        self.assertEqual(r["pendente"][0]["argumentos"], {"descricao": "Padaria", "valor": 25})
        self.assertEqual(self.app.done, [])

    def test_recusa_e_corte(self):
        self.google({"promptFeedback": {"blockReason": "SAFETY"}, "usageMetadata": USAGE})
        self.assertIn("não quis responder", self.answer("algo proibido")["resposta"])
        self.assertTrue(any("recusou (SAFETY)" in x for x in self.logs))
        self.google(response({"text": "Começo"}, call("gerencia__resumo"), stop_point="MAX_TOKENS"))
        r = self.answer("conta tudo")
        self.assertIn("cortada", r["resposta"])
        self.assertEqual(self.app.done, [])

    def test_pesquisa_na_internet_pelo_buscar(self):
        name = D.claude_name(I.RESEARCH)
        srv = self.google(response(call(name, {"pesquisa": "preço do pão hoje"})), response({"text": "Está R$ 10,00."}))
        r = self.answer("quanto está o pão?")
        self.assertEqual(r["resposta"], "Está R$ 10,00.")
        self.assertEqual(len(srv.searches), 1)
        self.assertEqual(srv.searches[0]["tools"], [{"google_search": {}}])
        self.assertEqual(self.m.sources, [{"titulo": "Padaria Exemplo", "url": "https://padaria-exemplo.com.br/pao"}])
        self.assertIn("R$ 10,00", srv.bodies()[1]["contents"][-1]["parts"][0]["functionResponse"]["response"]["resultado"])
        self.assertIn(("pesquisa:gemini"), [x[0] for x in self.records])

    def test_whatsapp_sem_pesquisa(self):
        srv = self.google(response({"text": "Oi."}))
        self.answer("oi", channel="whatsapp")
        self.assertNotIn(D.claude_name(I.RESEARCH), [d["name"] for d in srv.bodies()[0]["tools"][0]["functionDeclarations"]])

    def test_erro_do_google_sobe_e_a_pesquisa_que_falha_vira_erro(self):
        self.google((500, {"error": {"message": "interno"}}))
        with self.assertRaises(P.ProviderError):
            self.answer("oi?")
        self.assertTrue(self.records[-1][4])
        m = self.engine()
        with mock.patch.object(P, "fetch", side_effect=P.ProviderError(503, "O Google não respondeu agora.")), self.assertRaises(I.AiError):
            m.do_research("pão")


class TestSemantic(Base):
    def setUp(self):
        super().setUp()
        p = mock.patch.object(E, "ALL_FITS", 0)  # o catálogo de teste é pequeno: faz o escopo filtrar («padaria» não é de app nenhum)
        p.start()
        self.addCleanup(p.stop)

    def test_soma_as_mais_perto_e_guarda_os_vetores(self):
        srv = self.google(response({"text": "Achei."}), response({"text": "De novo."}))
        s = self.direction(k=1)
        self.answer("acha a padaria", engine=self.engine(direction=s))
        names = [d["name"] for d in srv.bodies()[0]["tools"][0]["functionDeclarations"]]
        self.assertIn("gerencia__procurar", names)
        kinds = [t for batch in srv.vectors for t, _ in batch]
        self.assertEqual(kinds.count("RETRIEVAL_QUERY"), 1)
        self.assertGreater(kinds.count("RETRIEVAL_DOCUMENT"), 1)
        with open(self.file, encoding="utf-8") as f:
            kept = json.load(f)
        self.assertTrue(all(len(k) == 64 and len(v) == P.DIM for k, v in kept.items()))
        self.assertTrue(any("ferramentas pelo sentido" in x for x in self.logs))
        # a segunda vez, só a pergunta vai ao Google
        srv.vectors.clear()
        self.answer("acha a padaria", engine=self.engine(direction=s))
        self.assertEqual([t for batch in srv.vectors for t, _ in batch], ["RETRIEVAL_QUERY"])

    def test_sem_esperar_os_vetores_vem_em_segundo_plano(self):
        srv = self.google()
        s = self.direction(wait=False)
        every_one = self.tool_def.every_one()
        hist = [{"papel": "eu", "texto": "acha a padaria"}]
        base = E.choose(every_one, hist)
        self.assertEqual(s.choose(every_one, hist), base)  # desta vez, o escopo sozinho
        s.thread.join(5)
        self.assertTrue(os.path.exists(self.file))
        self.assertTrue(any("as ferramentas pelo sentido não vieram" in x for x in self.logs))
        self.assertNotEqual(s.choose(every_one, hist)["ids"], set())
        self.assertIsNotNone(s.sizes)
        self.assertTrue(srv.vectors)

    def test_erro_do_google_fica_o_escopo(self):
        self.google()
        s = D.SemanticSearch(GEMINI, self.file, log=self.logs.append)
        every_one = self.tool_def.every_one()
        hist = [{"papel": "eu", "texto": "acha a padaria"}]
        with mock.patch.object(P, "vectors", side_effect=P.ProviderError(503, "O Google não respondeu agora.")):
            self.assertEqual(s.choose(every_one, hist), E.choose(every_one, hist))
        self.assertEqual(s.best(every_one, [{"papel": "eu", "texto": ""}]), [])

    def test_tudo_cabe_nada_vai_ao_google(self):
        srv = self.google()
        every_one = self.tool_def.every_one()
        with mock.patch.object(E, "ALL_FITS", 10 ** 9):
            self.assertFalse(self.direction().choose(every_one, [{"papel": "eu", "texto": "oi"}])["filtrou"])
        self.assertEqual(srv.requests, [])


class TestParts(unittest.TestCase):
    def test_esquema_gemini(self):
        s = {"type": "object", "required": ["a", "z"], "properties": {
            "a": {"type": ["string", "null"], "enum": ["x", "y"], "description": "um"},
            "b": {"anyOf": [{"type": "null"}, {"type": "integer"}]},
            "c": {"type": "array", "items": {"type": "object", "properties": {"d": {"type": "number"}}}},
            "e": {"type": "integer", "enum": [1, 2]}, "f": "torto"}}
        g = D.gemini_schema(s)
        self.assertEqual(g["required"], ["a"])
        self.assertEqual(g["properties"]["a"], {"type": "STRING", "description": "um", "nullable": True, "enum": ["x", "y"]})
        self.assertEqual(g["properties"]["b"], {"type": "INTEGER", "nullable": True})
        self.assertEqual(g["properties"]["c"]["items"]["properties"]["d"], {"type": "NUMBER"})
        self.assertEqual(g["properties"]["e"], {"type": "INTEGER"})
        self.assertEqual(g["properties"]["f"], {"type": "STRING"})
        f = {"id": "x_y", "nome": "y", "app": {"app": "x", "nome": "X"}, "grava": False, "descricao": "Lê."}
        self.assertNotIn("parameters", D.declarations([f], {"x_y": "x__y"})[0])

    def test_pergunta_e_resposta_anterior(self):
        hist = [{"papel": "eu", "texto": "antes"}, {"papel": "ia", "texto": "ok", "usou": [{"ferramenta": "a_b"}, {"ferramenta": "nao_existe"}]},
                {"papel": "eu", "texto": "IMEI 356938035643809 do celular"}]
        self.assertNotIn("356938035643809", D.question_from(hist))
        self.assertEqual(D.from_previous_answer(hist, [{"id": "a_b"}]), {"a_b"})


S = import_server()


class TestServer(unittest.TestCase):
    def setUp(self):
        self.before = S.load_config()
        self.addCleanup(lambda: S.write_config(self.before))

    def test_gemini_direto_so_com_a_chave(self):
        S.save_config({"gemini_chave": ""})
        with self.assertRaises(ValueError):
            S.save_config({"conversa_ia": "gemini"})
        S.save_config({"gemini_chave": GEMINI, "conversa_ia": "gemini"})
        e = S.app_state()["conversa_ia"]
        self.assertEqual(e["escolhida"], "gemini")
        self.assertIn({"id": "gemini", "nome": "Gemini API", "modelo": "Gemini Helium"}, e["opcoes"])
        m = S.conversation_engine("whatsapp")
        self.assertIsInstance(m, D.Gemini)
        self.assertEqual(m.kind, "whatsapp:gemini")
        self.assertIsInstance(m.direction, D.SemanticSearch)
        self.assertTrue(m.direction.wait)


class TestSemanticOnHomeAssistantAI(Base):
    """Na IA do Home Assistant, com a chave do Gemini e a chave «Escolher as ferramentas pelo sentido» ligada, as ferramentas do sentido se juntam às
    do escopo; sem os vetores, o escopo sozinho (e eles vêm em segundo plano)."""

    def setUp(self):
        super().setUp()
        p = mock.patch.object(E, "ALL_FITS", 0)
        p.start()
        self.addCleanup(p.stop)

    def requests(self, direction=None):
        seen_items = []
        ag = I.Agent(self.tool_def, lambda instr: seen_items.append(instr) or {"chamar": [], "resposta": "Ok."}, print)
        ag.answer([{"papel": "eu", "texto": "acha a padaria"}], ANA, channel="correria", client="CorrerIA", now=NOW, direction=direction)
        return seen_items

    def test_a_ia_do_home_assistant_recebe_as_do_sentido(self):
        srv = self.google()
        self.direction().documents(self.tool_def.every_one())  # os vetores já guardados
        s = self.direction(timeout=3, wait=False)
        self.assertIn("gerencia_procurar", self.requests(s)[0])
        self.assertNotIn("gerencia_procurar", self.requests()[0])
        self.assertTrue(any("ferramentas pelo sentido: " in x and "letras" in x for x in self.logs))
        self.assertEqual(srv.vectors[-1][0][0], "RETRIEVAL_QUERY")


class TestSemanticServer(unittest.TestCase):
    def setUp(self):
        self.before = S.load_config()
        self.addCleanup(lambda: S.write_config(self.before))

    def test_o_padrao_segue_o_google_da_conversa(self):
        S.save_config({"gemini_chave": "", "conversa_ia": "ha"})
        self.assertEqual(S.app_state()["conversa_ia"]["sentido"], {"pode": False, "ligado": False})
        self.assertIsNone(S.semantic_ha(S.load_config()))
        S.save_config({"gemini_chave": GEMINI})
        self.assertIsNone(S.load_config()["sentido"])
        with mock.patch.object(S, "ai_name", return_value="Google AI Task"):
            self.assertTrue(S.semantic_enabled(S.load_config()))
            s = S.semantic_ha(S.load_config())
            self.assertEqual((type(s), s.timeout, s.wait), (D.SemanticSearch, 3, False))
        with mock.patch.object(S, "ai_name", return_value="Outra IA"):
            self.assertFalse(S.semantic_enabled(S.load_config()))
            S.save_config({"sentido": True})
            self.assertTrue(S.semantic_enabled(S.load_config()))
        S.save_config({"sentido": False})
        with mock.patch.object(S, "ai_name", return_value="Google AI Task"):
            self.assertFalse(S.semantic_enabled(S.load_config()))

    def test_agente_responder_passa_o_sentido_para_a_ia_do_home_assistant(self):
        S.save_config({"gemini_chave": GEMINI, "sentido": True, "conversa_ia": "ha"})
        seen_items = []

        class Agent:
            def answer(self, hist, person, channel, client, info=None, engine=None, direction=None, **kw):
                seen_items.append((engine, direction))
                return {"resposta": "ok", "pendente": [], "apps": []}
        with mock.patch.object(S, "AGENT", Agent()):
            S.agent_answer([{"papel": "eu", "texto": "oi"}], ANA, "correria", "CorrerIA", {})
        self.assertIsNone(seen_items[0][0])
        self.assertIsInstance(seen_items[0][1], D.SemanticSearch)


if __name__ == "__main__":
    unittest.main()
