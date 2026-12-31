"""A Conversa (a IA com as ferramentas daqui: lê na hora, muda depois do Sim), uma foto na Conversa, o Falar, a pesquisa na internet, a Memória da IA
(a de todos os apps), o Uso da IA e a IA de cada uso. A IA simulada (no computador e nos testes) e a de verdade com o Home Assistant de mentira
(ha_post). Títulos e pessoas inventados."""
import base64
import json
import os
import re
import unittest
from datetime import datetime
import unittest.mock as mock

from tests import support
from tests.support import S

IA = S.IA


class Base(unittest.TestCase):
    def setUp(self):
        support.clear()
        support.pin_today(self)
        self.base = support.Server.do_upload()
        S.store_key(support.KEY)

    def ask_for(self, method, route, body=None, hdr=None):
        return support.ask_for(self.base, method, route, body, hdr)

    def speak(self, text, **more):
        st, r = self.ask_for("POST", "/api/conversa", dict({"texto": text}, **more))
        self.assertEqual(st, 200, r)
        return r


class TestConversation(Base):
    def test_uma_pergunta_le_e_responde(self):
        S.add({"tipo": "filme", "tmdb": 101})
        r = self.speak("Quais filmes eu quero ver?")
        self.assertEqual([m["papel"] for m in r["mensagens"]], ["eu", "ia"])
        self.assertTrue(r["mensagens"][1]["texto"].startswith("Pelo que vi:"))
        self.assertIsNone(r["pendente"])
        self.assertEqual(self.ask_for("GET", "/api/conversa")[1]["mensagens"], r["mensagens"], "fica guardada")

    def test_uma_mudanca_espera_o_sim(self):
        r = self.speak("quero ver Farol Distante")
        ia = r["mensagens"][-1]
        self.assertIn("Vou fazer isto:\n- Pôr Farol Distante na lista", ia["texto"])
        self.assertTrue(ia["sim"])
        self.assertEqual(r["pendente"][0]["ferramenta"], "adicionar")
        self.assertEqual(S.read()["titulos"], [], "nada antes do Sim")
        st, r = self.ask_for("POST", "/api/conversa/sim", {"sim": True})
        self.assertEqual(st, 200, r)
        self.assertEqual([t["nome"] for t in S.read()["titulos"]], ["Farol Distante"])
        self.assertEqual(r["mensagens"][-1]["texto"], "Feito:\n- Adicionado: Farol Distante (2021) · filme · quero ver · Ana", "sem o id")
        self.assertEqual(r["mensagens"][-2].get("decidido"), "sim")
        self.assertNotIn("sim", r["mensagens"][-2])
        self.assertIsNone(r["pendente"])
        self.assertIsNone(S.CORRERIA.last, "a Conversa daqui não conta como uso do CorrerIA")
        self.assertEqual(self.ask_for("POST", "/api/conversa/sim", {"sim": True})[0], 400, "nada esperando o Sim")

    def test_a_resposta_que_se_perdeu_nao_dobra_nada(self):
        """O celular bloqueou com a IA pensando, e a resposta não chegou: a tela manda de novo, com o mesmo número."""
        r = self.speak("quero ver Farol Distante", pedido="n1")
        self.assertEqual(self.speak("quero ver Farol Distante", pedido="n1"), r)
        self.assertEqual(len(r["mensagens"]), 2)
        st, done = self.ask_for("POST", "/api/conversa/sim", {"sim": True, "pedido": "n2"})
        self.assertEqual(st, 200, done)
        self.assertEqual(self.ask_for("POST", "/api/conversa/sim", {"sim": True, "pedido": "n2"}), (200, done), "o Sim que chegou vale: não diz que não há o que fazer")
        self.assertEqual([t["nome"] for t in S.read()["titulos"]], ["Farol Distante"])
        self.assertEqual(len(self.speak("Oi", pedido="n3")["mensagens"]), 5, "outro número é outra mensagem")

    def test_o_nao_e_outra_mensagem_descartam(self):
        self.speak("quero ver Farol Distante")
        r = self.ask_for("POST", "/api/conversa/sim", {"sim": False})[1]
        self.assertEqual(r["mensagens"][-1]["texto"], "Tudo bem, não mudei nada.")
        self.assertEqual(r["mensagens"][-2]["decidido"], "nao")
        self.speak("quero ver Farol Distante")
        r = self.speak("Oi")
        self.assertIsNone(r["pendente"], "outra mensagem descarta a mudança")
        self.assertFalse(any(m.get("sim") for m in r["mensagens"]))
        self.assertEqual(S.read()["titulos"], [])

    def test_o_que_o_app_recusa_depois_do_sim_e_dito(self):
        self.speak("quero ver Um Título Que Não Existe")
        r = self.ask_for("POST", "/api/conversa/sim", {"sim": True})[1]
        self.assertTrue(r["mensagens"][-1]["texto"].startswith("Não deu:\n- Pôr Um Título Que Não Existe na lista: "))
        self.assertTrue(r["mensagens"][-1]["erro"])

    def test_uma_foto_vai_para_a_ia(self):
        photo = base64.b64encode(support.COVERS["/viagem.jpg"]).decode()
        r = self.speak("", anexo={"tipo": "image/jpeg", "b64": photo, "mini": "data:image/jpeg;base64,AAAA"})
        me = r["mensagens"][0]
        self.assertEqual((me["texto"], me["foto"], me["mini"]), ("", True, "data:image/jpeg;base64,AAAA"))
        self.assertIn("Pôr Farol Distante (filme) em Quero ver", r["mensagens"][1]["texto"])
        for attachment, part in (({"tipo": "application/pdf", "b64": photo}, "Mande uma foto"), ({"tipo": "image/png", "b64": "!!"}, "Não consegui ler"),
                             ({"tipo": "image/png", "b64": ""}, "não veio")):
            st, e = self.ask_for("POST", "/api/conversa", {"anexo": attachment})
            self.assertEqual(st, 400)
            self.assertIn(part, e["erro"])
        self.assertIn("Escreva", self.ask_for("POST", "/api/conversa", {"texto": "  "})[1]["erro"])
        # Quantas quiser, em anexos
        st, e = self.ask_for("POST", "/api/conversa", {"anexos": [{"tipo": "image/jpeg", "b64": photo}] * 7})
        self.assertEqual((st, e["mensagens"][-2]["fotos"]), (200, 7), "sem máximo de fotos")
        self.assertIn("numa lista", self.ask_for("POST", "/api/conversa", {"anexos": {"tipo": "image/jpeg"}})[1]["erro"])
        mini = "data:image/jpeg;base64,BBBB"
        r = self.speak("e estas?", anexos=[{"tipo": "image/jpeg", "b64": photo, "mini": mini}, {"tipo": "image/png", "b64": photo, "mini": mini}])
        me = r["mensagens"][-2]
        self.assertEqual((me["foto"], me["fotos"], me["mini"], me["minis"]), (True, 2, mini, [mini, mini]))

    def test_lembrar_vai_para_a_memoria_de_todos_os_apps_depois_do_sim(self):
        self.speak("lembre que a Ana não gosta de terror")
        self.assertEqual(self.ask_for("GET", "/api/memoria-ia")[1]["lista"], [])
        r = self.ask_for("POST", "/api/conversa/sim", {"sim": True})[1]
        self.assertIn("Guardei na Memória da IA: a Ana não gosta de terror", r["mensagens"][-1]["texto"])
        m = self.ask_for("GET", "/api/memoria-ia")[1]
        self.assertEqual([(x["texto"], x["app"]) for x in m["lista"]], [("a Ana não gosta de terror", "OdisseIA")])
        self.assertTrue(os.path.exists(S.MEMORY_FILE))

    def test_nova_conversa_e_a_ia_desligada(self):
        self.speak("Oi")
        self.assertEqual(self.ask_for("POST", "/api/conversa/nova", {})[1], {"mensagens": [], "pendente": None, "antes": 0})
        self.ask_for("POST", "/api/ajustes", {"ia": False})
        st, e = self.ask_for("POST", "/api/conversa", {"texto": "Oi"})
        self.assertEqual((st, e["erro"]), (409, "A IA está desligada no OdisseIA (Configurações › Integrações › IA)."))
        self.assertEqual(self.ask_for("POST", "/api/fala", b"\0" * 32000, {"Content-Type": "application/octet-stream"})[0], 409)

    def test_um_erro_da_ia_fica_na_conversa(self):
        with mock.patch.object(S, "IA_MOCK", False), mock.patch.object(S, "ha_post", side_effect=IA.AiError('{"code": 503, "status": "UNAVAILABLE"}')):
            r = self.speak("Oi")
        self.assertEqual(r["mensagens"][-1]["texto"], S.ai_errors.PHRASES[S.ai_errors.DOWN])
        self.assertTrue(r["mensagens"][-1]["erro"])


class TestReadWithAI(Base):
    """O Colar mensagem e o Ler com IA do Adicionar: a IA diz os nomes, a busca de sempre acha cada um, nada grava."""
    def test_mensagem_colada(self):
        st, r = self.ask_for("POST", "/api/ia/ler", {"texto": "Farol Distante\n- Nada Que Exista Aqui\n• farol distante"})
        self.assertEqual(st, 200, r)
        self.assertEqual([x["nome"] for x in r["resultados"]], ["Farol Distante"], "achado uma vez só")
        self.assertEqual(r["nao_achei"], ["Nada Que Exista Aqui"])
        self.assertFalse(r["resultados"][0].get("ja"), "nada foi posto na lista")
        self.assertEqual(self.ask_for("GET", "/api/estado")[1]["titulos"] if self.ask_for("GET", "/api/estado")[0] == 200 else [], [])

    def test_erros_e_ia_desligada(self):
        st, e = self.ask_for("POST", "/api/ia/ler", {"texto": "  "})
        self.assertEqual((st, e["erro"]), (400, "Cole a mensagem ou escolha uma foto."))
        st, e = self.ask_for("POST", "/api/ia/ler", {"anexos": [{"tipo": "application/pdf", "b64": "AAAA"}]})
        self.assertIn("Mande uma foto", e["erro"])
        self.assertIn("numa lista", self.ask_for("POST", "/api/ia/ler", {"anexos": {"tipo": "image/jpeg"}})[1]["erro"])
        photo = base64.b64encode(support.COVERS["/viagem.jpg"]).decode()
        self.assertEqual(self.ask_for("POST", "/api/ia/ler", {"anexos": [{"tipo": "image/jpeg", "b64": photo}] * 7})[0], 200)
        self.ask_for("POST", "/api/ajustes", {"ia": False})
        self.assertEqual(self.ask_for("POST", "/api/ia/ler", {"texto": "Farol Distante"})[0], 409)

    def test_pela_ia_de_verdade(self):
        photo = base64.b64encode(support.COVERS["/viagem.jpg"]).decode()
        resp = '```json\n{"titulos": [{"tipo": "filme", "nome": "Farol Distante", "ano": 2026}, {"tipo": "carro", "nome": "x"}, "nada", {"nome": "Farol distante"}]}\n```'
        with mock.patch.object(S, "IA_MOCK", False), mock.patch.object(S, "ai_call", return_value=resp) as ia:
            st, r = self.ask_for("POST", "/api/ia/ler", {"anexos": [{"tipo": "image/jpeg", "b64": photo}]})
        self.assertEqual(st, 200, r)
        self.assertEqual([x["nome"] for x in r["resultados"]], ["Farol Distante"])
        self.assertEqual(r["nao_achei"], [])
        task, instr, usage, photos = ia.call_args[0]
        self.assertEqual((task, usage, len(photos)), ("foto_titulos", "fotos", 1))
        self.assertIn("na foto", instr)
        self.assertEqual(S.AI_TASKS["foto_titulos"], "Títulos da foto")
        with mock.patch.object(S, "IA_MOCK", False), mock.patch.object(S, "ai_call", return_value="sem json nenhum") as ia:
            st, r = self.ask_for("POST", "/api/ia/ler", {"texto": "um texto qualquer"})
        self.assertEqual((st, r), (200, {"resultados": [], "nao_achei": []}))
        self.assertEqual(ia.call_args[0][0], "mensagem")
        self.assertIn("um texto qualquer", ia.call_args[0][1])


class TestRealAI(Base):
    """O caminho com o Home Assistant: o pedido (a Memória da IA na frente, a guarda no fim, a IA de cada uso, a foto como
    anexo pela pasta media) e o Uso da IA."""

    def setUp(self):
        super().setUp()
        self.requests = []
        self.media = os.path.join(support.FOLDER, "media")
        os.makedirs(self.media, exist_ok=True)
        for p in (mock.patch.object(S, "IA_MOCK", False), mock.patch.object(S, "MEDIA_ROOT", self.media)):
            p.start()
            self.addCleanup(p.stop)

    def ha(self, responses):
        def post(full_path, body, timeout=180):
            self.requests.append((full_path, json.loads(json.dumps(body))))
            if body.get("attachments"):
                name = body["attachments"][0]["media_content_id"].rsplit("/", 1)[1]
                self.assertTrue(os.path.exists(os.path.join(self.media, "odisseia", "ia-temp", name)), "a foto está na pasta media durante o pedido")
            r = responses.pop(0)
            if isinstance(r, Exception):
                raise r
            return {"service_response": {"data": r}}
        return mock.patch.object(S, "ha_post", side_effect=post)

    def test_le_responde_e_registra_o_uso(self):
        S.add({"tipo": "filme", "tmdb": 101})
        self.ask_for("POST", "/api/memoria-ia", {"acao": "nova", "texto": "Sexta é dia de filme"})
        self.ask_for("POST", "/api/ajustes", {"ia_conversa": "ai_task.conversa", "ia_pesquisa": "ai_task.busca"})
        with self.ha([{"chamar": [{"ferramenta": "odisseia_buscar", "argumentos": "{\"situacao\": \"quero\"}"}, {"ferramenta": "nao_existe"}], "resposta": ""},
                      {"chamar": [{"ferramenta": "pesquisar", "argumentos": {"json": "{\"pesquisa\": \"críticas de A Grande Viagem\"}"}}]},
                      "A crítica gostou.",
                      '```json\n{"resposta": "Você quer ver *A Grande Viagem*; a crítica gostou."}\n```']):
            r = self.speak("O que eu quero ver?")
        self.assertEqual(r["mensagens"][-1]["texto"], "Você quer ver *A Grande Viagem*; a crítica gostou.")
        full_path, p1 = self.requests[0]
        self.assertEqual(full_path, "/services/ai_task/generate_data?return_response")
        self.assertEqual((p1["task_name"], p1["entity_id"]), ("OdisseIA: Conversa por chat", "ai_task.conversa"))
        # O nome de cada tipo é o do Uso da IA
        screen = dict(re.findall(r"(\w+): '([^']+)'", re.search(r"const USAGE_TYPE = \{([^}]*)\}", support.fonte_da_tela()).group(1)))
        self.assertEqual(screen, S.AI_TASKS)
        self.assertTrue(all(len(n) <= 40 for n in S.AI_TASKS.values()), "o CorrerIA corta depois de 40 letras")
        # A guarda na frente de tudo e logo depois a Memória da IA
        self.assertTrue(p1["instructions"].startswith(S.AI_MATERIAL_ONLY + "\n\n" + S.ai_memory.to_the_ai(S.MEMORY_FILE)))
        self.assertIn("Pessoa: O que eu quero ver?", p1["instructions"])
        p2 = self.requests[1][1]["instructions"]
        self.assertIn('buscar({"situacao": "quero"}) → 1 títulos:', p2)
        self.assertIn("A Grande Viagem (2019)", p2)
        self.assertIn("nao_existe → ERRO: essa ferramenta não existe", p2)
        self.assertEqual(self.requests[2][1]["entity_id"], "ai_task.busca", "a pesquisa vai pela IA de pesquisar")
        self.assertIn("críticas de A Grande Viagem", self.requests[2][1]["instructions"])
        self.assertIn("pesquisar({\"pesquisa\": \"críticas de A Grande Viagem\"}) → A crítica gostou.", self.requests[3][1]["instructions"])
        u = self.ask_for("GET", "/api/uso")[1]
        self.assertEqual((u["hoje"]["chamadas"], u["hoje"]["tipos"]), (4, {"conversa": 3, "pesquisa": 1}))
        self.assertEqual(u["ultimas"][0]["ia"], "ai_task.conversa")

    def test_a_foto_vai_como_anexo_pela_ia_de_fotos(self):
        self.ask_for("POST", "/api/ajustes", {"ia_fotos": "ai_task.fotos"})
        photo = base64.b64encode(support.COVERS["/viagem.jpg"]).decode()
        with self.ha([{"resposta": "É um pôster do Farol Distante. Quer pôr na lista?"}]):
            r = self.speak("o que é isto?", anexo={"tipo": "image/jpeg", "b64": photo})
        p = self.requests[0][1]
        self.assertEqual(p["entity_id"], "ai_task.fotos")
        self.assertEqual(p["attachments"][0]["media_content_type"], "image/jpeg")
        self.assertIn("você vê a foto", p["instructions"])
        self.assertEqual(os.listdir(os.path.join(self.media, "odisseia", "ia-temp")), [], "a foto sai depois")
        self.assertTrue(r["mensagens"][-1]["texto"].startswith("É um pôster"))
        self.assertEqual(self.ask_for("GET", "/api/uso")[1]["hoje"]["tipos"], {"foto": 1})
        # Várias fotos vão juntas, e a IA sabe quantas
        self.requests.clear()
        with self.ha([{"resposta": "São dois pôsteres."}]):
            self.speak("e estas?", anexos=[{"tipo": "image/jpeg", "b64": photo}, {"tipo": "image/png", "b64": photo}])
        p = self.requests[0][1]
        self.assertEqual([a["media_content_type"] for a in p["attachments"]], ["image/jpeg", "image/png"])
        self.assertIn("A pessoa mandou 2 fotos com a última mensagem: você vê as fotos.", p["instructions"])
        self.assertEqual(os.listdir(os.path.join(self.media, "odisseia", "ia-temp")), [], "as fotos saem depois")
        # Sem a pasta de mídia, o erro diz o que houve e o que fazer; nada vai à IA
        self.requests.clear()
        with mock.patch.object(S, "MEDIA_ROOT", os.path.join(support.FOLDER, "sem-media")), self.ha([]):
            r = self.speak("e esta?", anexo={"tipo": "image/jpeg", "b64": photo})
        self.assertEqual(r["mensagens"][-1]["texto"], "Não consegui preparar o arquivo para a IA. Confira se há espaço livre e reinicie o OdisseIA em "
                         "Configurações › Aplicativos do Home Assistant.")
        self.assertEqual(self.requests, [])

    def test_as_guardas_antes_do_sim(self):
        """A mudança com argumento errado volta para a IA; dizer que fez sem chamar volta; apagar de uma foto sem pedir volta."""
        S.add({"tipo": "filme", "tmdb": 101})
        t = S.read()["titulos"][0]["id"]
        with self.ha([{"chamar": [{"ferramenta": "marcar", "argumentos": {"titulo": t, "situacao": "vista"}}]},
                      {"resposta": "Pronto, marquei como visto!"},
                      {"chamar": [{"ferramenta": "marcar", "argumentos": {"titulo": t, "situacao": "visto"}, "resumo": "Marcar A Grande Viagem como Visto"}],
                       "resposta": "Já marquei. Pode confirmar?"}]):
            r = self.speak("já vi A Grande Viagem")
        p2 = self.requests[1][1]["instructions"]
        self.assertIn("situacao: «vista» não vale; vale: quero, visto", p2)
        self.assertIn("ERRO: você escreveu que fez ou vai fazer uma mudança", self.requests[2][1]["instructions"])
        self.assertEqual(r["mensagens"][-1]["texto"], "Vou fazer isto:\n- Marcar A Grande Viagem como Visto\n\nToque em *Sim* para confirmar.")
        self.requests.clear()
        photo = base64.b64encode(support.COVERS["/viagem.jpg"]).decode()
        with self.ha([{"chamar": [{"ferramenta": "apagar", "argumentos": {"titulo": t}}]}, {"resposta": "Vi o pôster."}]):
            r = self.speak("o que é isto?", anexo={"tipo": "image/jpeg", "b64": photo})
        self.assertIn("a pessoa não falou em apagar", self.requests[1][1]["instructions"])
        self.assertIsNone(r["pendente"])

    def test_a_cota_e_sem_resposta(self):
        with self.ha([IA.AiError("429 RESOURCE_EXHAUSTED")]):
            self.assertEqual(self.speak("Oi")["mensagens"][-1]["texto"], "A IA chegou ao limite de uso por agora. Tente de novo mais tarde.")
        with self.ha([None]):
            self.assertEqual(self.speak("Oi")["mensagens"][-1]["texto"], "A IA não respondeu. Tente de novo.")
        u = self.ask_for("GET", "/api/uso")[1]["hoje"]
        self.assertEqual((u["chamadas"], u["cota"], u["erros"]), (2, 1, 1))


class TestSpeakAndSettings(Base):
    def test_falar(self):
        hdr = {"Content-Type": "application/octet-stream"}
        st, r = self.ask_for("POST", "/api/fala", b"\0" * 100, hdr)
        self.assertEqual((st, r["erro"]), (400, "Não ouvi nada. Toque no microfone e fale."))
        st, r = self.ask_for("POST", "/api/fala", b"\0" * 32000, hdr)
        self.assertEqual((st, r["texto"]), (200, "Quais séries estão em andamento?"))

    def test_ia_info_e_a_ia_de_cada_uso(self):
        i = self.ask_for("GET", "/api/ia?novo=1")[1]
        self.assertEqual((i["ligada"], i["pronta"], i["entidades"][0]["id"], i["fala"]["pronta"]), (True, True, "ai_task.simulada", True))
        st, e = self.ask_for("POST", "/api/ajustes", {"ia_fotos": "camera.sala"})
        self.assertEqual(st, 400)
        self.assertIn("ai_task", e["erro"])
        self.ask_for("POST", "/api/ajustes", {"ia_conversa": "ai_task.x", "ia_fotos": ""})
        a = S.read()["ajustes"]
        self.assertEqual((a["ia_conversa"], a["ia_fotos"], S.ai_entity(S.read(), "fotos"), S.ai_entity(S.read(), "pesquisa")), ("ai_task.x", "", "ai_task.x", "ai_task.x"))
        with mock.patch.object(S, "IA_MOCK", False):
            i = S.ia_info(True)
        self.assertEqual((i["pronta"], i["motivo"]), (False, "Fora do Home Assistant não há IA."))

    def test_memoria(self):
        st, r = self.ask_for("POST", "/api/memoria-ia", {"acao": "nova", "texto": "Beto prefere jogos de corrida"})
        self.assertEqual((st, r["max"], r["lista"][0]["texto"]), (200, 1000, "Beto prefere jogos de corrida"))
        st, r = self.ask_for("POST", "/api/memoria-ia", {"acao": "apagar", "id": r["lista"][0]["id"]})
        self.assertEqual(r["lista"], [])
        self.assertEqual(self.ask_for("POST", "/api/memoria-ia", {"acao": "nova", "texto": ""})[0], 400)


class TestAgent(unittest.TestCase):
    """O agente sozinho: o JSON de volta, os argumentos, a validação e o que passa do limite."""

    def test_extrair_e_argumentos(self):
        self.assertEqual(IA.extract_json('texto {"resposta": "oi"} mais'), {"resposta": "oi"})
        self.assertEqual(IA.extract_json('{"resposta": "linha \\n quebrada'), {"resposta": "linha \n quebrada"}, "um JSON sem fechar: a resposta, limpa")
        self.assertEqual(IA.extract_json("só texto"), {"resposta": "só texto"})
        self.assertEqual(IA.arguments_of('{"a": 1}'), {"a": 1})
        self.assertEqual(IA.arguments_of({"json": '{"json": "{\\"b\\": 2}"}'}), {"b": 2})
        self.assertEqual(IA.arguments_of("não é json"), {})
        self.assertEqual(IA.arguments_of([1]), {})

    def test_validar(self):
        e = {"properties": {"n": {"type": "integer"}, "s": {"type": "string", "enum": ["a", "b"]}}, "required": ["n"]}
        self.assertEqual(IA.validate(e, {"n": True, "s": "c", "x": 1}), ["n tem de ser integer", "s: «c» não vale; vale: a, b", "x não existe nesta ferramenta (os campos: n, s)"])
        self.assertEqual(IA.validate(e, {}), ["falta n"])
        self.assertEqual(IA.validate(e, "x"), ["mande os argumentos como um objeto"])

    def test_mais_mudancas_que_o_limite_e_leituras_demais(self):
        read_items = []
        responses = [{"chamar": [{"ferramenta": "ver", "argumentos": {"titulo": str(i)}} for i in range(6)]},
                     {"chamar": [{"ferramenta": "apagar", "argumentos": {"titulo": str(i)}} for i in range(14)]}]
        ag = IA.Agent(S.tool_list.item_list(), lambda n, a: (read_items.append(a) or "ok", False), lambda i, f: responses.pop(0))
        r = ag.answer([{"papel": "eu", "texto": "apague tudo"}], {}, datetime(2026, 11, 24, 10))
        self.assertEqual(len(read_items), 4, "no máximo 4 leituras por vez")
        self.assertEqual(len(r["pendente"]), IA.MAX_ACTIONS)
        self.assertIn("(Mais 2 ficam para depois", r["resposta"])
        self.assertTrue(r["pendente"][0]["resumo"].startswith("Apagar (titulo: 0)"))

    def test_sem_resposta_nas_rodadas(self):
        ag = IA.Agent(S.tool_list.item_list(), lambda n, a: ("ok", False), lambda i, f: {"resposta": ""})
        self.assertEqual(ag.answer([{"papel": "eu", "texto": "oi"}], {})["resposta"], IA.NO_ANSWER)
        ag = IA.Agent(S.tool_list.item_list(), lambda n, a: ("ok", False), lambda i, f: {"resposta": "Adicionei!"})
        self.assertEqual(ag.answer([{"papel": "eu", "texto": "oi"}], {})["resposta"], IA.NO_CHANGE)

    def test_a_resposta_comprida_sai_inteira(self):
        """Uma lista comprida parava no meio de uma palavra, sem dizer que havia mais."""
        whole = "\n".join(f"- Filme de exemplo número {i}, que a Ana quer ver com o Beto num sábado de chuva" for i in range(1, 101))
        ag = IA.Agent(S.tool_list.item_list(), lambda n, a: ("ok", False), lambda i, f: {"resposta": whole})
        self.assertEqual(ag.answer([{"papel": "eu", "texto": "liste tudo o que falta ver"}], {})["resposta"], whole)

    def test_o_pedido_do_sim_no_historico_vira_nota(self):
        t = "Ok.\n\nVou fazer isto:\n- Pôr X\n\nToque em *Sim* para confirmar."
        self.assertEqual(IA.without_yes_request(t), "Ok.\n\n(O OdisseIA mostrou esta mudança, com os botões Sim e Não:\n- Pôr X)")


if __name__ == "__main__":
    unittest.main()
