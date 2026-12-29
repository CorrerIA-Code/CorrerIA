"""O ChatGPT ao lado do Claude e do Gemini: a chave e a lista de modelos, o gerar, a pesquisa, a fala em texto, a central dos outros apps e a
Conversa. Sem rede: uma OpenAI de mentira. Dados inventados (Ana, Beto)."""
import base64
import json
import unittest
import unittest.mock as mock

from tests.base import ServidorFalso, importar_servidor
from tests import test_direct as TD
from tests.test_central import CLAUDE, GEMINI, Base

S = importar_servidor()
from ai import direct as D  # noqa: E402
from ai import model_list as MD  # noqa: E402
from ai import provider_apis as P  # noqa: E402

CHATGPT = "sk-proj-chave-de-teste-" + "w" * 40
USO = {"input_tokens": 1000, "output_tokens": 200, "input_tokens_details": {"cached_tokens": 700, "cache_write_tokens": 100}}
SITE = "https://loja-exemplo.com.br/f"


def modelo_openai(id_, **extra):
    """Um modelo como a OpenAI manda na lista (GET /v1/models)."""
    return dict({"id": id_, "object": "model", "created": 1790000000, "owned_by": "system"}, **extra)


LISTA = [modelo_openai(i) for i in ("gpt-6.3-astra", "gpt-6.2-sol", "gpt-6.1-sol", "gpt-6.1-terra", "gpt-6-luna", "gpt-6-luna-2026-07-01", "gpt-5.5", "gpt-5.4-mini", "gpt-image-2",
                                    "gpt-6-cyber", "gpt-transcribe", "gpt-6-astra-law", "text-embedding-3-large", "whisper-1")] + [modelo_openai("gpt-6.4-sol", shutdown_date="2027-01-10")]


def mensagem(t, *anotacoes, **extra):
    return dict({"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": t, "annotations": list(anotacoes)}]}, **extra)


def citacao(url, titulo, i=0, f=0):
    return {"type": "url_citation", "url": url, "title": titulo, "start_index": i, "end_index": f}


def chamada(nome, args=None, i="call_1", **extra):
    return dict({"type": "function_call", "call_id": i, "name": nome, "arguments": json.dumps(args or {})}, **extra)


def resposta(*itens, **extra):
    return dict({"model": "gpt-6.2-sol", "status": "completed", "usage": USO, "output": list(itens)}, **extra)


PENSOU = {"type": "reasoning", "id": "rs_1", "summary": [], "encrypted_content": "cifrado-de-mentira"}
BUSCOU = {"type": "web_search_call", "id": "ws_1", "status": "completed", "action": {"type": "search", "query": "furadeira"}}


class OpenAI(ServidorFalso):
    """A OpenAI de mentira: as respostas saem da fila (um dict é 200; uma tupla, (status, corpo, cabeçalhos))."""

    def __init__(self, *fila, modelos=None):
        self.fila, self.modelos, self.por_pagina = list(fila), LISTA if modelos is None else modelos, 0

        def lista(h, c):
            if h.headers.get("Authorization") != "Bearer " + CHATGPT:
                return 401, {"error": {"type": "invalid_request_error", "code": "invalid_api_key", "message": "Incorrect API key provided"}}
            if not self.por_pagina:
                return 200, {"object": "list", "data": self.modelos}
            de = next((i + 1 for i, m in enumerate(self.modelos) if h.path.endswith("after=" + m["id"])), 0)
            pag = self.modelos[de:de + self.por_pagina]
            return 200, {"object": "list", "data": pag, "has_more": de + self.por_pagina < len(self.modelos), "last_id": pag[-1]["id"]}

        proxima = lambda h, c: (lambda x: x if isinstance(x, tuple) else (200, x))(self.fila.pop(0))  # noqa: E731
        super().__init__({"/v1/models": lista, "/v1/responses": proxima, "/v1/audio/transcriptions": proxima})

    def corpos(self):
        return [p[3] for p in self.pedidos if p[1] == "/v1/responses"]


def erro(status, codigo, **cab):
    return status, {"error": {"type": "x", "code": codigo, "message": "motivo"}}, {k.replace("_", "-"): v for k, v in cab.items()}


class ComOpenAI:
    def openai(self, *fila, **kw):
        self.oa = OpenAI(*fila, **kw)
        self.addCleanup(self.oa.fechar)
        p = mock.patch.object(P, "OPENAI_API", self.oa.url)
        p.start()
        self.addCleanup(p.stop)
        return self.oa


class TestProvedor(ComOpenAI, unittest.TestCase):
    def setUp(self):
        self.dormidas = []
        p = mock.patch.object(P, "dormir", self.dormidas.append)
        p.start()
        self.addCleanup(p.stop)

    def test_de_quem_e_o_modelo_e_quanto_custa(self):
        self.assertEqual([P.provedor(m) for m in ("claude-opus-5-6", "gemini-helium", "gpt-6.2-sol", "gpt-transcribe", "outro", None)],
                         ["claude", "gemini", "chatgpt", "chatgpt", "", ""])
        self.assertEqual([P.sem_data(m) for m in ("gpt-6-luna-2026-07-01", "claude-haiku-5-5-20261107")], ["gpt-6-luna", "claude-haiku-5-5"])
        for m, _ in P.CHATGPT_MODELOS:
            self.assertGreater(P.custo(m, {"entrada": 1000, "saida": 1000}), 0, m)
        base = {"entrada": 1000, "saida": 100}
        self.assertAlmostEqual(P.custo("gpt-6.2-sol", dict(base, buscas=2)) - P.custo("gpt-6.2-sol", base), 0.02)
        self.assertLess(P.custo("gpt-6.2-sol", {"cache_lida": 1000}), P.custo("gpt-6.2-sol", {"entrada": 1000}))

    def test_a_resposta_simples(self):
        srv = self.openai(resposta(PENSOU, mensagem("Vou ver.", phase="commentary"), mensagem("Olá, Beto.", phase="final_answer")))
        self.assertEqual(P.gerar_chatgpt(CHATGPT, "gpt-6.2-sol", "Diga olá"),
                         ("Olá, Beto.", {"entrada": 200, "saida": 200, "cache_lida": 700, "cache_gravada": 100, "buscas": 0, "modelo": "gpt-6.2-sol"}, "gpt-6.2-sol"))
        c = srv.corpos()[0]
        self.assertEqual((c["model"], c["store"], c["reasoning"], c["max_output_tokens"]), ("gpt-6.2-sol", False, {"effort": "medium"}, P.MAX_TOKENS))
        self.assertEqual(c["input"], [{"role": "user", "content": [{"type": "input_text", "text": "Diga olá"}]}])
        for k in ("temperature", "top_p", "tools", "text"):
            self.assertNotIn(k, c)
        self.assertEqual(srv.pedidos[0][2]["Authorization"], "Bearer " + CHATGPT)
        self.assertNotIn(CHATGPT, srv.pedidos[0][1] + json.dumps(c))

    def test_o_formato_pedido(self):
        """O formato rígido da OpenAI pede todos os campos: o opcional pode vir null, e sai da resposta."""
        estrutura = {"nome": {"required": True, "selector": {"text": {}}}, "cor": {"selector": {"select": {"options": ["azul", "verde"]}}},
                     "itens": {"selector": {"object": {"multiple": True, "fields": {"qual": {"required": True, "selector": {"text": {}}}, "qtd": {"selector": {"number": {}}}}}}}}
        srv = self.openai(resposta(mensagem(json.dumps({"nome": "Furadeira", "cor": None, "itens": [{"qual": "broca", "qtd": None}]}))), resposta(mensagem("não sei")))
        dados = P.gerar_chatgpt(CHATGPT, "gpt-6.2-sol", "Leia", estrutura)[0]
        self.assertEqual(dados, {"nome": "Furadeira", "itens": [{"qual": "broca"}]})
        fmt = srv.corpos()[0]["text"]["format"]
        self.assertEqual((fmt["type"], fmt["strict"], sorted(fmt["schema"]["required"])), ("json_schema", True, ["cor", "itens", "nome"]))
        self.assertEqual((fmt["schema"]["additionalProperties"], fmt["schema"]["properties"]["nome"]["type"]), (False, "string"))
        self.assertEqual((fmt["schema"]["properties"]["cor"]["type"], fmt["schema"]["properties"]["cor"]["enum"]), (["string", "null"], ["azul", "verde", None]))
        with self.assertRaisesRegex(P.ErroProvedor, "fora do formato") as e:
            P.gerar_chatgpt(CHATGPT, "gpt-6.2-sol", "Leia", estrutura)
        self.assertEqual(e.exception.uso["saida"], 200, "já foi cobrada")

    def test_a_foto_e_o_pdf(self):
        srv = self.openai(resposta(mensagem("Uma nota.")))
        anexos = P.conferir_anexos([{"nome": "nota.jpg", "tipo": "image/jpeg", "base64": "/9j/4AAQ"}, {"nome": "conta", "tipo": "application/pdf", "base64": "JVBERi0x"}])
        P.gerar_chatgpt(CHATGPT, "gpt-6.2-sol", "O que é?", anexos=anexos)
        self.assertEqual(srv.corpos()[0]["input"][0]["content"], [
            {"type": "input_image", "image_url": "data:image/jpeg;base64,/9j/4AAQ"},
            {"type": "input_file", "filename": "conta.pdf", "file_data": "data:application/pdf;base64,JVBERi0x"}, {"type": "input_text", "text": "O que é?"}])

    def test_a_pesquisa_com_as_fontes(self):
        t = "A Furadeira está R$ 199 ([Loja Exemplo](https://loja-exemplo.com.br/f)). Hoje."
        i, f = t.index("(["), t.index("))") + 2
        srv = self.openai(resposta(BUSCOU, dict(BUSCOU, action={"type": "open_page"}), mensagem(t, citacao(SITE, "Loja Exemplo", i, f), citacao(SITE, "repetida", i, f), citacao("javascript:1", "ruim"))),
                          resposta(BUSCOU, mensagem('{"preco": 199}')))
        r = P.buscar_chatgpt(CHATGPT, "gpt-6.2-sol", "quanto custa?", "Seja curto.")
        self.assertEqual((r["texto"], r["fontes"], r["uso"]["buscas"]), ("A Furadeira está R$ 199. Hoje.", [{"titulo": "Loja Exemplo", "url": SITE}], 1))
        c = srv.corpos()[0]
        self.assertEqual((c["tools"], c["max_tool_calls"], c["instructions"], c["input"]), ([P.BUSCA_WEB_CHATGPT], P.MAX_BUSCAS, "Seja curto.", "quanto custa?"))
        self.assertEqual(P.buscar_chatgpt(CHATGPT, "gpt-6.2-sol", "x", formato="json")["dados"], {"preco": 199})
        self.assertIn("JSON", srv.corpos()[1]["instructions"])

    def test_gerar_com_a_pesquisa(self):
        srv = self.openai(resposta(BUSCOU, mensagem('Achei: {"nome": "Furadeira"}')))
        self.assertEqual(P.gerar("chatgpt", CHATGPT, "gpt-6.2-sol", "Ache", {"nome": {"required": True, "selector": {"text": {}}}}, pesquisar=True)[0], {"nome": "Furadeira"})
        self.assertNotIn("text", srv.corpos()[0], "com a busca, o formato vai escrito no pedido")
        self.assertIn('"nome"', srv.corpos()[0]["input"][0]["content"][0]["text"])

    def test_as_que_nao_servem_ja_foram_cobradas(self):
        for r, frase in ((resposta({"type": "message", "content": [{"type": "refusal", "refusal": "não posso"}]}), "não quis responder"),
                         (resposta(status="incomplete", incomplete_details={"reason": "content_filter"}), "não quis responder"),
                         (resposta(mensagem("pela meta"), status="incomplete", incomplete_details={"reason": "max_output_tokens"}), "grande demais"),
                         (resposta(PENSOU), "não devolveu resposta"),
                         (resposta(status="failed", error={"code": "server_error", "message": "caiu"}), "não conseguiu responder")):
            self.openai(r)
            with self.assertRaisesRegex(P.ErroProvedor, frase) as e:
                P.gerar_chatgpt(CHATGPT, "gpt-6.2-sol", "x")
            self.assertEqual(e.exception.uso["saida"], 200, frase)

    def test_os_erros(self):
        certo = resposta(mensagem("ok"))
        self.openai(erro(429, "rate_limit_exceeded", retry_after="7"), erro(503, "server_is_overloaded"), certo)
        self.assertEqual(P.gerar_chatgpt(CHATGPT, "gpt-6.2-sol", "x")[0], "ok")
        self.assertEqual(self.dormidas, [7, 2])
        # o crédito e o limite de gasto não voltam em segundos: nada de tentar de novo
        for r, status, frase in ((erro(429, "credit_balance_exhausted"), 503, "em Billing"), (erro(429, "insufficient_quota"), 503, "em Billing"),
                                 (erro(429, "project_spend_limit_exceeded"), 503, "em Limits"), (erro(401, "invalid_api_key"), 503, "recusou a chave"),
                                 (erro(400, "invalid_value"), 502, "não aceitou"), (erro(503, "x", x_should_retry="false"), 503, "fora do ar"),
                                 (erro(429, "slow_down", x_should_retry="false"), 429, "pediu para esperar")):
            self.dormidas.clear()
            self.openai(r, *([r] if status == 502 else []))  # o pedido recusado vai mais uma vez, sem o que é de teste
            with self.assertRaisesRegex(P.ErroProvedor, frase) as e:
                P.gerar_chatgpt(CHATGPT, "gpt-6.2-sol", "x")
            self.assertEqual((e.exception.status, self.dormidas), (status, []), frase)
            self.assertNotIn(CHATGPT, str(e.exception) + e.exception.tecnico)
        with self.assertRaisesRegex(P.ErroProvedor, "Falta a chave do ChatGPT"):
            P.gerar_chatgpt("", "gpt-6.2-sol", "x")
        with mock.patch.object(P, "OPENAI_API", "http://127.0.0.1:9"), self.assertRaisesRegex(P.ErroProvedor, "A OpenAI não respondeu"):
            P.gerar_chatgpt(CHATGPT, "gpt-6.2-sol", "x")
        self.openai(erro(404, "model_not_found"))
        with mock.patch.object(P, "ao_sumir") as sumiu, self.assertRaises(P.ErroProvedor) as e:
            P.gerar_chatgpt(CHATGPT, "gpt-6.2-sol", "x")
        self.assertEqual((e.exception.codigo, sumiu.call_args), (404, mock.call("chatgpt")))

    def test_a_lista_em_paginas_e_sem_fim(self):
        self.openai().por_pagina = 4
        self.assertEqual([m["id"] for m in P.listar("chatgpt", CHATGPT)], [m["id"] for m in LISTA])
        with mock.patch.object(P, "PAGINAS", 2), self.assertRaisesRegex(P.ErroProvedor, "não terminou"):
            P.listar_chatgpt(CHATGPT)

    def test_a_fala_em_texto(self):
        srv = self.openai({"text": " Comprar leite amanhã. ", "usage": {"type": "duration", "seconds": 120}}, {"text": "Oi."}, {"text": "Oi."}, {"usage": {"seconds": "x"}})
        with mock.patch.object(P, "openai_pedir", wraps=P.openai_pedir) as pediu:
            self.assertEqual(P.transcrever_chatgpt(CHATGPT, b"OggS1234", "ogg"), ("Comprar leite amanhã.", {"usd": 0.009, "modelo": "gpt-transcribe"}))
            corpo, tipo = pediu.call_args.args[3], pediu.call_args.kwargs["tipo"]
        marca = tipo.split("boundary=")[1].encode()
        self.assertTrue(corpo.startswith(b"--" + marca) and corpo.endswith(b"--" + marca + b"--\r\n"))
        for x in (b'name="model"\r\n\r\ngpt-transcribe', b'name="languages[]"\r\n\r\npt', b'filename="fala.ogg"\r\nContent-Type: audio/ogg\r\n\r\nOggS1234'):
            self.assertIn(x, corpo)
        self.assertEqual(P.transcrever_chatgpt(CHATGPT, bytes(32000 * 60))[1]["usd"], 0.0045, "sem o tempo na resposta, o do áudio")
        self.assertEqual(P.transcrever_chatgpt(CHATGPT, b"OggS", "ogg")[1]["usd"], 0)
        with self.assertRaisesRegex(P.ErroProvedor, "não passou a fala"):
            P.transcrever_chatgpt(CHATGPT, bytes(3200))
        self.assertEqual(len(srv.pedidos), 4)


class TestModelos(unittest.TestCase):
    ids = staticmethod(lambda lista: [m["id"] for m in lista])

    def test_o_mais_novo_de_cada_linha(self):
        lista, servidos = MD.do_chatgpt(LISTA)
        self.assertEqual(self.ids(lista), ["gpt-6.3-astra", "gpt-6.2-sol", "gpt-6.1-terra", "gpt-6-luna"])
        self.assertEqual([m["nome"] for m in lista], ["GPT-6.3 Astra", "GPT-6.2 Sol", "GPT-6.1 Terra", "GPT-6 Luna"])
        self.assertIn("gpt-6.1-sol", servidos)
        self.assertNotIn("whisper-1", servidos)
        # a geração nova entra sozinha; a linha que o app conhece fica até ganhar a dela
        nova = MD.do_chatgpt([modelo_openai("gpt-7-sol"), modelo_openai("gpt-7-vega")] + LISTA)[0]
        self.assertEqual(self.ids(nova), ["gpt-7-vega", "gpt-6.3-astra", "gpt-7-sol", "gpt-6.1-terra", "gpt-6-luna"])
        self.assertEqual(self.ids(MD.do_chatgpt([modelo_openai("gpt-5.4-orion")] + LISTA)[0]), self.ids(lista), "linha antiga que o app não conhece")

    def test_o_nome_e_a_versao(self):
        self.assertEqual(MD.nome_do_id("gpt-6-luna-2026-07-01"), "GPT-6 Luna")
        self.assertEqual([MD.versao("chatgpt", i) for i in ("gpt-6.2-sol", "gpt-5.5", "gpt-torto")], [("sol", [6, 2]), ("", [5, 5]), ("torto", [])])
        self.assertEqual([MD.vale("chatgpt", i) for i in ("gpt-6.2-sol", "claude-opus-5-6", "gpt-", None)], [True, False, False, False])


class Servidor(ComOpenAI, Base):
    def post(self, rota, corpo):
        from tests.test_server import pedir_url
        st, r = pedir_url(self.url + "/api/" + rota, "POST", corpo)
        return st, json.loads(r or b"{}")


class TestServidor(Servidor):
    def test_a_chave(self):
        self.openai()
        for chave, frase in (("curta", "Essa chave parece incompleta. A chave do ChatGPT começa com sk-."),
                             (CLAUDE, "Essa chave é do Claude. A do ChatGPT vem de platform.openai.com.")):
            self.assertEqual(self.post("central/chave", {"provedor": "chatgpt", "chave": chave})[1]["erro"], frase)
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
        self.assertEqual(S.quem_responde(), "ha", "só a chave não muda quem responde")
        self.assertEqual(self.post("central/chave", {"provedor": "chatgpt", "chave": ""})[1]["central"]["chatgpt"]["chave"], "")

    def test_trocar_o_modelo_passa_pelo_teste(self):
        srv = self.openai(resposta(mensagem('{"ok": true}'), model="gpt-6.1-terra"), erro(400, "invalid_value"))
        self.post("central/chave", {"provedor": "chatgpt", "chave": CHATGPT})
        st, r = self.post("central/modelo", {"provedor": "chatgpt", "modelo": "gpt-6.1-terra"})
        self.assertEqual((st, r["central"]["chatgpt"]["modelo"], srv.corpos()[0]["model"]), (200, "gpt-6.1-terra", "gpt-6.1-terra"))
        self.assertEqual(S.USO.resumo()["ultimas"][0]["tipo"], "teste:chatgpt")
        self.assertEqual(self.post("central/modelo", {"provedor": "chatgpt", "modelo": "gpt-6.3-astra"})[0], 400)
        self.assertEqual(S.ler_config()["chatgpt_modelo"], "gpt-6.1-terra")

    def test_as_escolhas_pedem_a_chave(self):
        for corpo in ({"conversa_ia": "chatgpt"}, {"ia_fotos": "chatgpt"}, {"ia_pesquisa": "chatgpt"}):
            with self.assertRaisesRegex(ValueError, "Falta a chave do ChatGPT em Configurações › Integrações › ChatGPT"):
                S.salvar_config(corpo)
        S.salvar_config({"chatgpt_chave": CHATGPT})
        S.salvar_config({"conversa_ia": "chatgpt", "ia_fotos": "chatgpt", "ia_pesquisa": "chatgpt", "fala": "correria.chatgpt"})
        c = S.ler_config()
        self.assertEqual((S.quem_responde(c), S.ia_de(c, "fotos"), S.ia_de(c, "pesquisa"), c["fala"]), ("chatgpt", ("chatgpt", ""), ("chatgpt", ""), "correria.chatgpt"))
        m = S.motor_conversa("correria")
        self.assertEqual((type(m), m.chave, m.modelo, m.tipo, m.busca_web("correria"), m.busca_web("whatsapp")), (D.ChatGPT, CHATGPT, "gpt-6.2-sol", "conversa:chatgpt", True, False))
        S.salvar_config({"claude_chave": CLAUDE})
        S.salvar_config({"ia_pesquisa": "claude"})
        self.assertFalse(S.motor_conversa("correria").busca_web("correria"), "outra IA pesquisa")
        S.salvar_config({"chatgpt_chave": ""})
        self.assertEqual(S.quem_responde(), "ha")

    def test_pesquisar_ler_foto_e_a_fala(self):
        self.openai(resposta(BUSCOU, mensagem("Está R$ 10.", citacao(SITE, "Loja Exemplo"))), resposta(mensagem("Um convite.")), {"text": "Olá.", "usage": {"seconds": 60}}, erro(401, "invalid_api_key"))
        S.salvar_config({"chatgpt_chave": CHATGPT})
        S.salvar_config({"ia_pesquisa": "chatgpt", "ia_fotos": "chatgpt", "fala": "correria.chatgpt"})
        self.assertEqual(S.pesquisar_internet("preço do pão"), f"Está R$ 10.\n\nFontes:\n- Loja Exemplo: {SITE}")
        self.assertEqual(S.ler_arquivo_ia({"nome": "a.jpg", "tipo": "image/jpeg", "b64": "/9j/4AAQ"}, "o que é?"), "Um convite.")
        self.assertEqual(S.FALA.texto(bytes(32000), "wav", "correria.chatgpt"), "Olá.")
        self.assertEqual([u["tipo"] for u in S.USO.resumo()["ultimas"][:3]], ["fala:correria:chatgpt", "arquivo:chatgpt", "pesquisa:chatgpt"])
        custo = S.custo_estado()
        self.assertEqual((custo["sem_preco"], {t["ia"] for t in custo["tipos"]}), ([], {"chatgpt"}))
        with self.assertRaisesRegex(S.speech_text.ErroFala, "recusou a chave do ChatGPT"):
            S.FALA.texto(bytes(32000), "wav", "correria.chatgpt")

    def test_a_central_dos_apps(self):
        srv = self.openai(resposta(mensagem("Olá.")), resposta(BUSCOU, mensagem("Achei.", citacao(SITE, "Loja"))), {"text": "Oi, Ana.", "usage": {"seconds": 1}})
        S.salvar_config({"chatgpt_chave": CHATGPT})
        d = self.publico
        eu = {"id": "correria.chatgpt", "nome": "ChatGPT (pelo CorrerIA)"}
        self.assertEqual((d["ia"], d["buscar"]["ia"], d["falas"]), ([dict(eu, modelo="gpt-6.2-sol")], ["correria.chatgpt"], {"rota": "/api/central/transcrever", "ia": [dict(eu, aviso="O áudio vai para a OpenAI.")]}))
        self.assertNotIn("transcrever", d, "o de antes, sem dizer a IA, é só do Gemini")
        self.assertNotIn("embeddings", d)
        st, r = self.central("gerar", {"ia": "correria.chatgpt", "task_name": "Ler nota", "instructions": "Diga olá"})
        self.assertEqual((st, r["data"]), (200, "Olá."))
        st, r = self.central("buscar", {"pergunta": "furadeira"})
        self.assertEqual((st, r["texto"], r["fontes"], r["modelo"]), (200, "Achei.", [{"titulo": "Loja", "url": SITE}], "gpt-6.2-sol"))
        audio = base64.b64encode(bytes(32000)).decode()
        st, r = self.central("transcrever", {"audio": audio, "ia": "correria.chatgpt"})
        self.assertEqual((st, r["texto"], r["modelo"]), (200, "Oi, Ana.", "gpt-transcribe"))
        self.assertEqual([u["tipo"] for u in S.USO.resumo()["ultimas"][:3]], ["fala:economia:chatgpt", "busca:economia:chatgpt", "direta:economia:chatgpt:ler nota"])
        self.assertEqual(self.central("transcrever", {"audio": audio})[0], 503, "sem a ia, o Gemini, que está sem chave")
        self.assertEqual(self.central("transcrever", {"audio": audio, "ia": "correria.claude"})[0], 400)
        self.assertEqual(self.central("transcrever", {"audio": audio, "ia": "correria.chatgpt", "vozes": True})[0], 400)
        self.assertEqual(len(srv.pedidos), 3)
        S.salvar_config({"gemini_chave": GEMINI})
        self.assertEqual([i["id"] for i in self.publico["falas"]["ia"]], ["correria.gemini", "correria.chatgpt"])

    def test_a_renovacao_da_lista_e_o_que_saiu_do_ar(self):
        S.salvar_config({"chatgpt_chave": CHATGPT})
        self.openai(modelos=[modelo_openai("gpt-7-sol")] + [m for m in LISTA if "sol" not in m["id"]])
        S.renovar_modelos("chatgpt")
        C = S.estado()["central"]["chatgpt"]
        self.assertEqual((C["modelo"], C["saiu"]["de"], C["saiu"]["para"]), ("gpt-7-sol", "GPT-6.2 Sol", "GPT-7 Sol"))

    def test_o_mais_novo_troca_sozinho(self):
        srv = self.openai(resposta(mensagem('{"ok": true}')), resposta(mensagem('{"ok": true}')))
        self.post("central/chave", {"provedor": "chatgpt", "chave": CHATGPT})
        with self.assertRaisesRegex(ValueError, "Falta a chave do Claude"):
            S.mudar_opcoes({"claude_mais_novo": True})
        self.assertIn("O mais novo do ChatGPT ligado", S.mudar_opcoes({"chatgpt_mais_novo": True}))
        srv.modelos = [modelo_openai("gpt-7-sol")] + LISTA
        S.renovar_modelos("chatgpt")
        self.assertEqual((S.ler_config()["chatgpt_modelo"], srv.corpos()[-1]["model"]), ("gpt-7-sol", "gpt-7-sol"))


class TestConversa(ComOpenAI, TD.Base):
    def motor(self, modelo="gpt-6.2-sol"):
        return D.ChatGPT(CHATGPT, modelo, registrar=lambda *a: self.registros.append(a), log=self.logs.append)

    def test_le_com_a_ferramenta_e_responde(self):
        srv = self.openai(resposta(PENSOU, chamada("gerencia__resumo")), resposta(mensagem("Hoje são 3 contas, R$ 120,00.")))
        r = self.responder("quanto tenho de contas hoje?")
        self.assertEqual((r["resposta"], self.app.feitos[-1]["nome"]), ("Hoje são 3 contas, R$ 120,00.", "resumo"))
        c1, c2 = srv.corpos()
        self.assertEqual((c1["store"], c1["reasoning"], c1["max_output_tokens"]), (False, {"effort": "medium"}, P.MAX_TOKENS))
        for k in ("temperature", "top_p", "tool_choice", "stream", "previous_response_id", "max_tool_calls"):
            self.assertNotIn(k, c1)
        # a busca de ferramentas, a web (tela), uma à vista e as outras escondidas no grupo do app
        t = c1["tools"]
        self.assertEqual((t[0], t[1], t[2]["name"]), ({"type": "tool_search"}, P.BUSCA_WEB_CHATGPT, "gerencia__resumo"))
        self.assertNotIn("defer_loading", t[2])
        self.assertEqual([(g["type"], g["name"]) for g in t[3:]], [("namespace", "gerencia")])
        self.assertTrue(t[3]["description"].startswith("GerencIA: "))
        self.assertIn("Procurar", t[3]["description"])
        nomes = [f["name"] for f in t[3]["tools"]]
        self.assertEqual(nomes, sorted(nomes))
        self.assertTrue(all(f["defer_loading"] is True and f["strict"] is False and f["type"] == "function" for f in t[3]["tools"]))
        lancar = next(f for f in t[3]["tools"] if f["name"] == "gerencia__lancar")
        self.assertIn(D.RESUMO, lancar["parameters"]["properties"])
        self.assertIn("busca de ferramentas", c1["instructions"])
        self.assertNotIn("bm25", c1["instructions"])
        self.assertNotIn('"chamar"', c1["instructions"])
        self.assertEqual([m["role"] for m in c1["input"]], ["user", "assistant", "user"])
        self.assertIn("14/12/2026 09:30", c1["input"][-1]["content"])
        # a rodada 2: tudo o que ele devolveu volta igual, com o raciocínio cifrado, e o resultado pelo call_id
        self.assertEqual(c2["input"][:len(c1["input"])], c1["input"])
        novo = c2["input"][len(c1["input"]):]
        self.assertEqual(novo[:2], [PENSOU, chamada("gerencia__resumo")])
        self.assertEqual((novo[2]["type"], novo[2]["call_id"]), ("function_call_output", "call_1"))
        self.assertIn("3 contas", novo[2]["output"])
        self.assertEqual((c2["tools"], c2["instructions"]), (c1["tools"], c1["instructions"]))
        self.assertEqual((len(self.registros), self.registros[0][0], self.registros[0][2]["cache_lida"]), (2, "conversa:chatgpt", 700))
        self.assertTrue(any("700 lidos do cache" in x for x in self.logs))

    def test_no_whatsapp_sem_a_web(self):
        srv = self.openai(resposta(mensagem("Oi, Ana.")))
        self.responder("oi", canal="whatsapp")
        self.assertNotIn("web_search", json.dumps(srv.corpos()[0]["tools"]))

    def test_varias_de_uma_vez_e_a_que_nao_existe(self):
        srv = self.openai(resposta(chamada("gerencia__resumo", i="c1"), chamada("nada__disso", i="c2"), dict(chamada("gerencia__resumo", i="c3"), arguments="{torto")), resposta(mensagem("Pronto.")))
        self.responder("o resumo")
        res = [x for x in srv.corpos()[1]["input"] if x.get("type") == "function_call_output"]
        self.assertEqual([x["call_id"] for x in res], ["c1", "c2", "c3"])
        self.assertTrue(res[1]["output"].startswith("Erro: "))
        self.assertIn("não existe", res[1]["output"])

    def test_gravar_vira_o_pedido_do_sim(self):
        self.openai(resposta(chamada("gerencia__lancar", {"descricao": "Mercado", "valor": 50, D.RESUMO: "Lançar R$ 50,00 no mercado"})), resposta(mensagem("Posso lançar?")))
        antes = len(self.app.feitos)
        r = self.responder("lança 50 no mercado")
        self.assertEqual((len(r["pendente"]), len(self.app.feitos)), (1, antes), "nada foi gravado")
        self.assertIn("R$ 50,00", json.dumps(r["pendente"], ensure_ascii=False))

    def test_as_fontes_a_recusa_e_o_corte(self):
        self.openai(resposta(BUSCOU, mensagem("Está R$ 10.", citacao(SITE, ""), citacao(SITE, "outra"))))
        self.assertEqual((self.responder("preço do pão")["resposta"], self.m.fontes), ("Está R$ 10.", [{"titulo": SITE, "url": SITE}]))
        self.openai(resposta(dict(BUSCOU, status="failed"), mensagem("Não achei.")))
        self.responder("preço")
        self.assertTrue(any("a busca na web não deu certo" in x for x in self.logs))
        self.openai(resposta({"type": "message", "content": [{"type": "refusal", "refusal": "não"}]}))
        self.assertEqual(self.responder("x")["resposta"], D.RECUSA_CHATGPT)
        corte = {"status": "incomplete", "incomplete_details": {"reason": "max_output_tokens"}}
        self.openai(resposta(mensagem("Metade"), chamada("gerencia__resumo"), **corte))
        self.assertTrue(self.responder("x")["resposta"].startswith("Metade\n\n(A resposta foi cortada"))
        self.openai(resposta(**corte))
        self.assertEqual(self.responder("x")["resposta"], D.CORTADA)

    def test_o_erro_sobe_com_o_que_foi_cobrado(self):
        self.openai(erro(429, "credit_balance_exhausted"))
        with self.assertRaises(P.ErroProvedor):
            self.responder("oi")
        self.assertEqual(self.registros[0][0], "conversa:chatgpt")
        self.assertIn("credit_balance_exhausted", self.registros[0][4])

    def test_a_ultima_rodada_pede_para_fechar(self):
        m = self.motor()
        self.openai(resposta(mensagem("Fim.")), resposta(mensagem("Fim.")))
        m.comecar([], [{"papel": "eu", "texto": "oi"}], "sistema", "nota")
        self.assertEqual(m.rodada([], True)["resposta"], "Fim.")
        self.assertEqual(self.oa.corpos()[0]["input"][-1], {"role": "user", "content": D.ULTIMA})
        m.rodada([], False)
        self.assertEqual(self.oa.corpos()[1]["input"][-1], {"role": "user", "content": D.SEM_TEXTO})
        self.assertEqual(self.oa.corpos()[0]["tools"], [{"type": "tool_search"}, P.BUSCA_WEB_CHATGPT])

    def test_os_grupos_de_ate_dez(self):
        app = {"app": "gerencia", "nome": "GerencIA"}
        lista = [{"id": f"gerencia_f{i:02}", "nome": f"f{i:02}", "titulo": f"Título {i}", "descricao": "x", "grava": False, "apaga": False, "app": app, "entrada": {"type": "object", "properties": {}}} for i in range(24)]
        t = D.ferramentas_chatgpt(lista)[0]
        grupos = [x for x in t if x["type"] == "namespace"]
        self.assertEqual([(g["name"], len(g["tools"])) for g in grupos], [("gerencia", 10), ("gerencia_2", 10), ("gerencia_3", 3)])
        self.assertEqual(t, D.ferramentas_chatgpt(list(reversed(lista)))[0], "a mesma ordem sempre: o cache é pelo começo do pedido")


if __name__ == "__main__":
    unittest.main()
