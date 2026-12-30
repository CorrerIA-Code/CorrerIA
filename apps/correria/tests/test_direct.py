"""A Conversa pelo Claude direto (direct.py com o ia.Agente): o tool use de verdade, a busca de ferramentas, o pause_turn, a recusa, o 429 com o
retry-after, a mudança que vira o pedido do sim, as fontes da busca na web, a volta para a IA do Home Assistant e o que nunca vai (temperatura,
top_p, top_k, thinking). Sem rede: uma Anthropic de mentira. Dados inventados (Ana, Beto)."""
import unittest
from datetime import datetime
import unittest.mock as mock

from tests.base import FakeApp, FakeServer, temp_folder, import_server, FAKE_TOOLS
from integrations import apps as A
from ai import direct as D
from ai import tools_correria as F
from ai import ai_correria as I
from ai import provider_apis as P

ANA = {"id": "person.ana", "nome": "Ana"}
NOW = datetime(2026, 12, 14, 9, 30)
KEY = "sk-ant-api03-chave-de-teste-" + "d" * 30
USAGE = {"input_tokens": 900, "output_tokens": 120, "cache_read_input_tokens": 700, "cache_creation_input_tokens": 50}
DO_SEARCH = {"nome": "procurar", "titulo": "Procurar", "descricao": "Procura um gasto.", "grava": False, "apaga": False,
            "entrada": {"type": "object", "properties": {"texto": {"type": "string"}}, "additionalProperties": False}}


def response(*content, stop_point="end_turn", **extra):
    return dict({"model": "claude-opus-5-6", "stop_reason": stop_point, "usage": USAGE, "content": list(content)}, **extra)


def text(t, **extra):
    return dict({"type": "text", "text": t}, **extra)


def call(name, args=None, i="toolu_1"):
    return {"type": "tool_use", "id": i, "name": name, "input": args or {}}


THOUGHT = {"type": "thinking", "thinking": "", "signature": "assinatura-de-mentira"}


class Anthropic(FakeServer):
    """A Anthropic de mentira: devolve as respostas da fila (um dict é 200; uma tupla, (status, corpo, cabeçalhos))."""

    def __init__(self, *queue):
        self.queue = list(queue)
        super().__init__({"/v1/messages": lambda h, c: (lambda x: x if isinstance(x, tuple) else (200, x))(self.queue.pop(0))})

    def bodies(self):
        return [p[3] for p in self.requests]


class Base(unittest.TestCase):
    def setUp(self):
        self.share = temp_folder(self)
        self.app = FakeApp("GerencIA", tools=FAKE_TOOLS + [DO_SEARCH])
        self.addCleanup(self.app.close)
        self.app.publish(self.share, "gerencia")
        self.tool_def = F.Tools(A.Apps(self.share, print, cache=0), print)
        self.naps, self.records, self.logs = [], [], []
        p = mock.patch.object(P, "snooze", self.naps.append)
        p.start()
        self.addCleanup(p.stop)

    def anthropic(self, *queue):
        self.srv = Anthropic(*queue)
        self.addCleanup(self.srv.close)
        p = mock.patch.object(P, "CLAUDE_API", self.srv.url)
        p.start()
        self.addCleanup(p.stop)
        return self.srv

    def engine(self, model="claude-opus-5-6"):
        return D.Claude(KEY, model, record=lambda *a: self.records.append(a), log=self.logs.append, kind="conversa:claude")

    def answer(self, text_, channel="correria", history_log=None, engine=None, **kw):
        self.m = engine or self.engine()
        ag = I.Agent(self.tool_def, lambda instr: self.fail("a IA do Home Assistant não devia ser chamada"), print, **kw)
        hist = (history_log or [{"papel": "eu", "texto": "oi"}, {"papel": "ia", "texto": "Oi, Ana!"}]) + [{"papel": "eu", "texto": text_}]
        return ag.answer(hist, ANA, channel=channel, client="CorrerIA", now=NOW, engine=self.m)


class TestRequest(Base):
    def test_le_com_tool_use_e_responde_com_o_resultado(self):
        srv = self.anthropic(response(THOUGHT, call("gerencia__resumo"), stop_point="tool_use"), response(text("Hoje são 3 contas, R$ 120,00.")))
        r = self.answer("quanto tenho de contas hoje?")
        self.assertEqual(r["resposta"], "Hoje são 3 contas, R$ 120,00.")
        self.assertEqual(r["pendente"], [])
        self.assertEqual(self.app.done[-1]["nome"], "resumo")
        c1, c2 = srv.bodies()
        # nada de temperatura, top_p, top_k nem thinking; o effort escrito; 16000 tokens; sem stream
        for k in ("temperature", "top_p", "top_k", "thinking", "stream", "tool_choice"):
            self.assertNotIn(k, c1)
        self.assertEqual(c1["output_config"], {"effort": "medium"})
        self.assertEqual(c1["max_tokens"], 16000)
        self.assertEqual(c1["fallbacks"], "default")
        hdr = {k.lower(): v for k, v in srv.requests[0][2].items()}
        self.assertEqual(hdr.get("anthropic-version"), "2026-10-21")
        self.assertEqual(hdr.get("anthropic-beta"), "server-side-fallback-2026-07-01")
        # as ferramentas: a busca de ferramentas, a busca na web (tela), uma à vista com o cache e as outras escondidas, em ordem
        tools = c1["tools"]
        self.assertEqual(tools[0], D.TOOL_SEARCH)
        self.assertEqual(tools[1], D.WEB_SEARCH)
        apps_ = tools[2:]
        names = [t["name"] for t in apps_]
        self.assertEqual(names[0], "gerencia__resumo")
        self.assertEqual(names[1:], sorted(names[1:]))
        self.assertTrue(all(len(n) <= 64 for n in names))
        self.assertNotIn("defer_loading", apps_[0])
        self.assertEqual(apps_[0]["cache_control"], {"type": "ephemeral"})
        self.assertTrue(all(t.get("defer_loading") is True and "cache_control" not in t for t in apps_[1:]))
        self.assertTrue(all("strict" not in t for t in apps_))
        post_entry = next(t for t in apps_ if t["name"] == "gerencia__lancar")
        self.assertTrue(post_entry["description"].startswith("[grava"))
        self.assertIn(D.SUMMARY, post_entry["input_schema"]["properties"])
        self.assertEqual(c1["system"][0]["cache_control"], {"type": "ephemeral"})
        self.assertNotIn('"chamar"', c1["system"][0]["text"])
        self.assertIn("tool_search_tool_bm25", c1["system"][0]["text"])
        # a conversa de antes só em texto; a nota (quem fala, a hora) junto da pergunta, com o cache no fim
        self.assertEqual([m["role"] for m in c1["messages"]], ["user", "assistant", "user"])
        last = c1["messages"][-1]["content"]
        self.assertIn("Ana", last[0]["text"])
        self.assertIn("14/12/2026 09:30", last[0]["text"])
        self.assertEqual(last[-1]["cache_control"], {"type": "ephemeral"})
        # a rodada 2: o que o Claude devolveu volta igual (com o thinking) e o resultado num tool_result
        self.assertEqual(c2["messages"][-2], {"role": "assistant", "content": [THOUGHT, call("gerencia__resumo")]})
        res = c2["messages"][-1]["content"]
        self.assertEqual(res[0]["type"], "tool_result")
        self.assertEqual(res[0]["tool_use_id"], "toolu_1")
        self.assertIn("3 contas", res[0]["content"])
        self.assertFalse(res[0]["is_error"])
        self.assertEqual(c2["tools"], c1["tools"])
        self.assertEqual(c2["system"], c1["system"])
        # o uso de verdade (com o cache) e a linha do registro
        self.assertEqual(len(self.records), 2)
        self.assertEqual(self.records[0][2]["cache_lida"], 700)
        self.assertTrue(any("700 lidos do cache" in x for x in self.logs))

    def test_whatsapp_sem_a_busca_na_web_e_o_haiku_com_o_fallback(self):
        """O fallback do servidor vale para todos os modelos, o Haiku também."""
        srv = self.anthropic(response(text("Oi, Ana.")))
        r = self.answer("oi de novo", channel="whatsapp", engine=self.engine("claude-haiku-5-5"))
        self.assertEqual(r["resposta"], "Oi, Ana.")
        c = srv.bodies()[0]
        self.assertNotIn(D.WEB_SEARCH, c["tools"])
        self.assertEqual((c["model"], c["fallbacks"]), ("claude-haiku-5-5", "default"))
        self.assertEqual({k.lower(): v for k, v in srv.requests[0][2].items()}["anthropic-beta"], P.FALLBACK_BETA)
        self.assertIn("pelo WhatsApp", c["system"][0]["text"])

    def test_varias_leituras_voltam_numa_mensagem_so_e_o_erro_com_is_error(self):
        srv = self.anthropic(response(call("gerencia__resumo", i="t1"), call("gerencia__procurar", {"texto": "padaria"}, i="t2"),
                                      call("nada__disso", i="t3"), stop_point="tool_use"),
                             response(text("Pronto.")))
        self.answer("procura a padaria e o resumo")
        res = srv.bodies()[1]["messages"][-1]["content"]
        self.assertEqual([b["tool_use_id"] for b in res], ["t1", "t2", "t3"])
        self.assertEqual([b["is_error"] for b in res], [False, True, True])
        self.assertIn("não existe", res[2]["content"])

    def test_a_busca_de_ferramentas_volta_igual(self):
        search = [{"type": "server_tool_use", "id": "srvtoolu_1", "name": "tool_search_tool_bm25", "input": {"query": "procurar gasto"}},
                 {"type": "tool_search_tool_result", "tool_use_id": "srvtoolu_1",
                  "content": {"type": "tool_search_tool_search_result", "tool_references": [{"type": "tool_reference", "tool_name": "gerencia__procurar"}]}}]
        srv = self.anthropic(response(*search, call("gerencia__procurar", {"texto": "feira"}), stop_point="tool_use"), response(text("Achei.")))
        r = self.answer("acha o gasto da feira")
        self.assertEqual(r["resposta"], "Achei.")
        self.assertEqual(self.app.done[-1]["argumentos"], {"texto": "feira"})
        self.assertEqual(srv.bodies()[1]["messages"][-2]["content"][:2], search)

    def test_pause_turn_volta_igual_sem_mensagem_nova(self):
        pause = [{"type": "server_tool_use", "id": "srvtoolu_9", "name": "web_search", "input": {"query": "preço"}}]
        srv = self.anthropic(response(*pause, stop_point="pause_turn"), response(text("Está R$ 10,00.")))
        r = self.answer("quanto custa o pão hoje?")
        self.assertEqual(r["resposta"], "Está R$ 10,00.")
        c1, c2 = srv.bodies()
        self.assertEqual(c2["messages"][:-1], c1["messages"])
        self.assertEqual(c2["messages"][-1], {"role": "assistant", "content": pause})

    def test_recusa_le_o_stop_details(self):
        self.anthropic(response(stop_point="refusal", stop_details={"type": "refusal", "category": "cyber", "explanation": "x"}))
        r = self.answer("me ensina a invadir o roteador do vizinho")
        self.assertIn("não quis responder", r["resposta"])
        self.assertIn("cyber", r["resposta"])
        self.assertTrue(any("recusou (cyber)" in x for x in self.logs))

    def test_corte_max_tokens_nao_chama_ferramenta(self):
        self.anthropic(response(text("Começo da resposta"), call("gerencia__resumo"), stop_point="max_tokens"))
        r = self.answer("conta tudo")
        self.assertIn("Começo da resposta", r["resposta"])
        self.assertIn("cortada", r["resposta"])
        self.assertEqual(self.app.done, [])

    def test_429_espera_o_retry_after_e_tenta_de_novo(self):
        error = (429, {"type": "error", "error": {"type": "rate_limit_error", "message": "limite"}}, {"retry-after": "7"})
        self.anthropic(error, response(text("Oi.")))
        r = self.answer("oi?")
        self.assertEqual(r["resposta"], "Oi.")
        self.assertEqual(self.naps, [7])

    def test_erro_depois_das_tentativas_sobe_para_quem_chamou(self):
        error = (529, {"type": "error", "error": {"type": "overloaded_error", "message": "Overloaded"}})
        self.anthropic(error, error, error, error)
        with self.assertRaises(P.ProviderError):
            self.answer("oi?")
        self.assertEqual(len(self.naps), 3)
        self.assertTrue(self.records[-1][4])  # o erro no Uso da IA

    def test_gravar_vira_o_pedido_do_sim_e_nao_roda(self):
        srv = self.anthropic(response(call("gerencia__lancar", {"descricao": "Padaria", "valor": 25, D.SUMMARY: "Lançar R$ 25,00 de Padaria hoje"}),
                                      stop_point="tool_use"))
        r = self.answer("lança 25 de padaria")
        self.assertEqual(len(srv.requests), 1)  # a vez acaba no pedido do sim
        self.assertEqual(r["pendente"], [{"ferramenta": "gerencia_lancar", "argumentos": {"descricao": "Padaria", "valor": 25},
                                          "resumo": "Lançar R$ 25,00 de Padaria hoje", "app": "GerencIA"}])
        self.assertIn("Toque em *Sim*", r["resposta"])
        self.assertEqual(self.app.done, [])

    def test_gravar_com_argumento_errado_volta_como_erro_no_tool_result(self):
        srv = self.anthropic(response(call("gerencia__lancar", {"descricao": "Padaria"}, i="w1"), call("gerencia__resumo", i="r1"), stop_point="tool_use"),
                             response(call("gerencia__lancar", {"descricao": "Padaria", "valor": 9}, i="w2"), stop_point="tool_use"))
        r = self.answer("lança a padaria de 9 reais")
        self.assertEqual(r["pendente"][0]["argumentos"], {"descricao": "Padaria", "valor": 9})
        res = srv.bodies()[1]["messages"][-1]["content"]
        self.assertEqual([(b["tool_use_id"], b["is_error"]) for b in res], [("w1", True), ("r1", True)])
        self.assertIn("falta valor", res[0]["content"])
        self.assertEqual(res[1]["content"], D.NOT_DONE)

    def test_texto_que_pede_o_sim_sem_ferramenta_volta_como_nota(self):
        srv = self.anthropic(response(text("Vou fazer isto: lançar. Toque em Sim.")), response(text("Qual o valor?")))
        r = self.answer("lança a padaria")
        self.assertEqual(r["resposta"], "Qual o valor?")
        note = srv.bodies()[1]["messages"][-1]
        self.assertEqual(note["role"], "user")
        self.assertIn("não chamou nenhuma ferramenta", note["content"][0]["text"])

    def test_fontes_da_busca_na_web_e_o_erro_da_busca(self):
        cit = [{"type": "web_search_result_location", "url": "https://padaria-exemplo.com.br/pao", "title": "Padaria Exemplo", "cited_text": "R$ 10"},
               {"type": "web_search_result_location", "url": "javascript:alert(1)", "title": "ruim"}]
        self.anthropic(response({"type": "server_tool_use", "id": "s1", "name": "web_search", "input": {"query": "pão"}},
                                {"type": "web_search_tool_result", "tool_use_id": "s1", "content": {"type": "web_search_tool_result_error", "error_code": "max_uses_exceeded"}},
                                text("O pão está "), text("R$ 10,00", citations=cit), text(".")))
        r = self.answer("quanto está o pão na padaria?")
        self.assertEqual(r["resposta"], "O pão está R$ 10,00.")
        self.assertEqual(self.m.sources, [{"titulo": "Padaria Exemplo", "url": "https://padaria-exemplo.com.br/pao"}])
        self.assertTrue(any("max_uses_exceeded" in x for x in self.logs))

    def test_a_conversa_de_antes_vai_so_em_texto_sem_o_pedido_do_sim(self):
        srv = self.anthropic(response(text("Feito.")))
        hist = [{"papel": "ia", "texto": "Bom dia!"}, {"papel": "eu", "texto": "lança 25 de padaria"},
                {"papel": "ia", "texto": "Vou fazer isto:\n- Lançar R$ 25,00\n\nToque em *Sim* para confirmar.", "usou": [{"ferramenta": "gerencia_lancar", "argumentos": {"valor": 25}}]},
                {"papel": "eu", "texto": "e o resumo?", "anexo": "Foto"}]
        self.answer("e agora?", history_log=hist)
        msgs = srv.bodies()[0]["messages"]
        self.assertEqual(msgs[0]["role"], "user")  # a IA no começo não vai
        self.assertEqual(msgs[1]["content"], [{"type": "text", "text": "(O CorrerIA mostrou esta mudança, com os botões Sim e Não:\n- Lançar R$ 25,00)"}])
        self.assertTrue(all(b["type"] == "text" for m in msgs for b in m["content"]))
        last = msgs[-1]["content"]
        self.assertIn("gerencia__lancar", last[0]["text"])  # a nota diz o que a resposta anterior usou, com o nome do Claude
        self.assertTrue(last[1]["text"].startswith("[anexou Foto]"))


class TestParts(unittest.TestCase):
    def test_nomes_e_a_volta(self):
        f = {"id": "economia_ofertas", "nome": "ofertas", "app": {"app": "economia", "nome": "EconomIA"}, "grava": False, "descricao": "As ofertas."}
        g = dict(f, id="economia_of.ertas", nome="of.ertas")
        tools, src, to = D.tools([f, g])
        self.assertEqual(to["economia_ofertas"], "economia__ofertas")
        self.assertEqual(src[to["economia_of.ertas"]], "economia_of.ertas")
        self.assertNotEqual(to["economia_of.ertas"], to["economia_ofertas"])
        self.assertEqual(len([t for t in tools if not t.get("defer_loading")]), 2)  # a busca de ferramentas e uma à vista

    def test_mensagens_sem_historico(self):
        m = D.messages([], "(nota)")
        self.assertEqual(m, [{"role": "user", "content": [{"type": "text", "text": "(nota)"}, {"type": "text", "text": "(sem texto)"}]}])

    def test_sem_nada_a_devolver_pede_texto(self):
        c = D.Claude(KEY, "claude-opus-5-6")
        self.assertEqual(c._results([], False), [{"type": "text", "text": D.NO_TEXT}])
        self.assertEqual(c.replace("x"), "x")


SEARCH = {"type": "server_tool_use", "id": "srv_1", "name": "web_search", "input": {"query": "preço do pão"}}
FOUND_IT = {"type": "web_search_tool_result", "tool_use_id": "srv_1", "content": [{"type": "web_search_result", "url": "https://padaria-exemplo.com.br", "title": "Padaria"}]}


class TestOpenSearch(Base):
    """O Claude pede uma ferramenta daqui com uma busca dele ainda sem o resultado (o Opus 5.6 faz isso mais vezes). Até o resultado chegar, a
    mensagem da pessoa só pode ter resultados de ferramentas: com um texto junto, a Anthropic recusa."""

    def start(self, *queue):
        srv = self.anthropic(*queue)
        self.m = self.engine()
        self.m.start(self.tool_def.every_one(), [{"papel": "eu", "texto": "quanto está o pão?"}], "sistema", "(nota)")
        return srv

    def test_na_conversa_inteira(self):
        srv = self.anthropic(response(THOUGHT, SEARCH, call("gerencia__resumo"), stop_point="tool_use"), response(FOUND_IT, text("São 3 contas, e o pão está R$ 10,00.")))
        r = self.answer("as contas de hoje e o preço do pão")
        self.assertEqual(r["resposta"], "São 3 contas, e o pão está R$ 10,00.")
        self.assertEqual([b["type"] for b in srv.bodies()[1]["messages"][-1]["content"]], ["tool_result"])

    def test_o_texto_espera_a_busca_e_vai_na_rodada_seguinte(self):
        srv = self.start(response(SEARCH, call("gerencia__resumo"), stop_point="tool_use"), response(FOUND_IT, call("gerencia__resumo", i="t2"), stop_point="tool_use"),
                           response(text("O pão está R$ 10,00.")))
        c = self.m.iteration([], False)["chamar"][0]
        r = self.m.iteration([(c, "3 contas", False), (None, "ERRO: confira o gerencia_resumo.", True)], False)
        last = srv.bodies()[1]["messages"][-1]
        self.assertEqual((last["role"], [b["type"] for b in last["content"]]), ("user", ["tool_result"]))
        self.assertEqual(last["content"][0]["content"], "3 contas")
        self.m.iteration([(r["chamar"][0], "3 contas de novo", False)], False)
        last = srv.bodies()[2]["messages"][-1]["content"]
        self.assertEqual([b["type"] for b in last], ["tool_result", "text"], "a busca respondeu: a nota vai junto do resultado")
        self.assertEqual(last[1]["text"], "ERRO: confira o gerencia__resumo.")

    def test_na_ultima_rodada_o_pedido_de_fechar_ainda_chega(self):
        srv = self.start(response(SEARCH, call("gerencia__resumo"), stop_point="tool_use"), response(FOUND_IT, text("Vou ver mais."), call("gerencia__resumo", i="t2"), stop_point="tool_use"),
                           response(text("O pão está R$ 10,00.")))
        c = self.m.iteration([], False)["chamar"][0]
        r = self.m.iteration([(c, "3 contas", False)], True)
        self.assertEqual(r, {"chamar": [], "resposta": "O pão está R$ 10,00."})
        last = srv.bodies()[2]["messages"][-1]["content"]
        self.assertEqual([b["type"] for b in last], ["tool_result", "text"])
        self.assertEqual((last[0]["tool_use_id"], last[0]["content"], last[1]["text"]), ("t2", D.NOT_DONE, D.LAST))

    def test_na_ultima_rodada_uma_gravacao_nao_se_perde(self):
        srv = self.start(response(SEARCH, call("gerencia__resumo"), stop_point="tool_use"),
                           response(FOUND_IT, call("gerencia__lancar", {"descricao": "Pão", "valor": 10}, i="t2"), stop_point="tool_use"))
        c = self.m.iteration([], False)["chamar"][0]
        r = self.m.iteration([(c, "3 contas", False)], True)
        self.assertEqual([x["ferramenta"] for x in r["chamar"]], ["gerencia_lancar"], "a gravação segue para o pedido do sim")
        self.assertEqual(len(srv.bodies()), 2)

    def test_so_a_busca_aberta_vai_sem_mensagem_nova(self):
        srv = self.start(*[response(text("Procurando."), SEARCH, stop_point="pause_turn")] * (D.MAX_PAUSES + 1), response(FOUND_IT, text("Está R$ 10,00.")))
        self.assertEqual(self.m.iteration([], False)["chamar"], [])
        r = self.m.iteration([(None, "ERRO: diga o preço.", True)], False)
        self.assertEqual(r["resposta"], "Está R$ 10,00.")
        self.assertEqual(srv.bodies()[-1]["messages"][-1]["role"], "assistant", "volta como estava, sem mensagem da pessoa")

    def test_cortada_no_meio_da_busca_fica_fora_da_conversa(self):
        srv = self.start(response(text("O pão"), SEARCH, stop_point="max_tokens"), response(text("Está R$ 10,00.")))
        self.assertIn("cortada", self.m.iteration([], False)["resposta"])
        self.m.iteration([(None, "ERRO: responda de novo.", True)], False)
        self.assertEqual([m["role"] for m in srv.bodies()[1]["messages"]], ["user", "user"], "a resposta pela metade não volta")


S = import_server()


class TestServer(unittest.TestCase):
    def setUp(self):
        self.before = S.load_config()
        self.addCleanup(lambda: S.write_config(self.before))

    def test_quem_responde_so_com_a_chave(self):
        S.save_config({"claude_chave": "", "gemini_chave": "", "chatgpt_chave": "", "openrouter_chave": ""})
        with self.assertRaises(ValueError):
            S.save_config({"conversa_ia": "claude"})
        with self.assertRaises(ValueError):
            S.save_config({"conversa_ia": "outra"})
        self.assertEqual([o["id"] for o in S.app_state()["conversa_ia"]["opcoes"]], ["ha"])
        S.save_config({"claude_chave": KEY, "conversa_ia": "claude"})
        e = S.app_state()["conversa_ia"]
        self.assertEqual(e["escolhida"], "claude")
        self.assertEqual(e["opcoes"][1], {"id": "claude", "nome": "Claude API", "modelo": "Claude Opus 5.6"})
        self.assertIsInstance(S.conversation_engine("whatsapp"), D.Claude)
        self.assertEqual(S.conversation_engine("whatsapp").kind, "whatsapp:claude")
        S.save_config({"claude_chave": ""})  # sem a chave, volta para a IA do Home Assistant
        self.assertEqual(S.who_answers(), "ha")
        self.assertIsNone(S.conversation_engine("correria"))

    def test_o_claude_fora_do_ar_diz_o_erro_sem_a_ia_do_home_assistant(self):
        S.save_config({"claude_chave": KEY, "conversa_ia": "claude"})
        seen_items = []

        class Agent:
            def answer(self, hist, person, channel, client, info=None, engine=None, **kw):
                seen_items.append(engine)
                if engine:
                    raise P.ProviderError(503, "A Anthropic não respondeu agora.", technical="A Anthropic respondeu 529: Overloaded")
                return {"resposta": "pela IA do Home Assistant", "pendente": [], "apps": []}
        with mock.patch.object(S, "AGENT", Agent()), mock.patch.object(S, "log") as log:
            with self.assertRaises(S.DirectError) as cm:
                S.agent_answer([{"papel": "eu", "texto": "oi"}], ANA, "correria", "CorrerIA", {})
            self.assertEqual(str(cm.exception), "A IA não respondeu. Tente de novo.", "1.158.0: a frase da família")
            self.assertEqual(cm.exception.technical, "o Claude API não respondeu: A Anthropic respondeu 529: Overloaded")
            self.assertEqual(len(seen_items), 1, "a IA do Home Assistant não é chamada")
            self.assertIsInstance(seen_items[0], D.Claude)
            with mock.patch.object(S.TOOL_DEF, "has", return_value=True), mock.patch.object(S, "photos_of", return_value=[]):
                r = S.answer_ai("tela:x", "oi", [], ANA, "correria", "CorrerIA")
        self.assertEqual(r[0], "A IA não respondeu. Tente de novo.")
        self.assertIn("Overloaded", " ".join(str(x) for x in log.call_args.args), "o que o provedor disse, só no registro")

    def test_1_158_a_frase_de_cada_erro_do_provedor(self):
        """O limite e o que passa, com as frases da família; o que a pessoa arruma (a chave, o arquivo) vai como está."""
        for e, sentence in ((P.ProviderError(429, "A Anthropic pediu para esperar (o limite da chave do Claude)."), "A IA chegou ao limite de uso por agora. Tente de novo mais tarde."),
                         (P.ProviderError(502, "O Google não aceitou o pedido.", technical="O Google recusou o pedido (400): Invalid JSON payload"), "A IA não respondeu. Tente de novo."),
                         (P.ProviderError(503, "A Anthropic recusou a chave do Claude: confira em Configurações › Integrações › Claude."),
                          "A Anthropic recusou a chave do Claude: confira em Configurações › Integrações › Claude."),
                         (P.ProviderError(400, "O arquivo é grande demais."), "O arquivo é grande demais."),
                         (P.ProviderError(502, P.refusal({"stop_reason": "refusal"})), "O Claude não quis responder a este pedido.")):
            self.assertEqual(D.sentence(e), sentence)

    def test_o_resumo_vai_pelo_direto(self):
        S.save_config({"claude_chave": KEY, "conversa_ia": "claude"})
        seen_items = []

        class Agent:
            def answer(self, hist, person, channel, client, info=None, engine=None, **kw):
                seen_items.append(engine)
                return {"resposta": "Hoje: nada atrasado.", "pendente": [], "apps": []}
        with mock.patch.object(S, "AGENT", Agent()), mock.patch.object(S.TOOL_DEF, "has", return_value=True):
            S.generate_summary(next(iter(S.SUMMARY_REQUESTS)))
            self.assertIsInstance(seen_items[0], D.Claude)
            self.assertEqual(seen_items[0].kind, "resumo:claude", "o Uso da IA: Resumo (Claude API)")
            S.save_config({"conversa_ia": "ha"})
            S.generate_summary(next(iter(S.SUMMARY_REQUESTS)))
            self.assertIsNone(seen_items[1], "com a IA do Home Assistant, sem motor")

            class Falls(Agent):
                def answer(self, *a, **kw):
                    raise P.ProviderError(503, "fora")
            S.save_config({"conversa_ia": "claude"})
            with mock.patch.object(S, "AGENT", Falls()), mock.patch.object(S, "log"):
                self.assertIsNone(S.generate_summary(next(iter(S.SUMMARY_REQUESTS))), "o direto fora do ar: sem resumo, sem erro")

    def test_as_fontes_ficam_no_canal(self):
        S.save_config({"claude_chave": KEY, "conversa_ia": "claude"})

        class Agent:
            def answer(self, hist, person, channel, client, info=None, engine=None, **kw):
                engine.sources.append({"titulo": "Loja Exemplo", "url": "https://loja-exemplo.com.br"})
                return {"resposta": "ok", "pendente": [], "apps": []}
        with mock.patch.object(S, "AGENT", Agent()):
            S.agent_answer([{"papel": "eu", "texto": "oi"}], ANA, "correria", "CorrerIA", {})
        self.assertEqual(S.CHANNEL.sources, [{"titulo": "Loja Exemplo", "url": "https://loja-exemplo.com.br"}])


if __name__ == "__main__":
    unittest.main()
