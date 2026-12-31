"""voice_input.py: Falar (fala para texto do Home Assistant) e o WebSocket feito à mão para uma pergunta."""
import time
import unittest

from fakes import FakeServer
from fakes import FakeWS, closed_port
from shared import voice_input

PIPES = {"pipelines": [
    {"id": "p1", "name": "Home Assistant", "language": "pt", "stt_engine": "stt.home_assistant_cloud", "stt_language": "pt-BR"},
    {"id": "p2", "name": "Local", "language": "pt", "stt_engine": "stt.faster_whisper"},
    {"id": "p3", "name": "Sem fala", "language": "pt", "stt_engine": None},
    {"id": "p4", "name": "", "language": "en", "stt_engine": "stt.faster_whisper", "stt_language": "en-US"},
], "preferred_pipeline": "p1"}
STATES = [
    {"entity_id": "stt.home_assistant_cloud", "attributes": {"friendly_name": "Home Assistant Cloud"}},
    {"entity_id": "stt.faster_whisper", "attributes": {}},
    {"entity_id": "stt.vosk", "attributes": {"friendly_name": "Vosk"}},
    {"entity_id": "light.sala", "attributes": {}},
]
PCM = b"\0\1" * 8000  # meio segundo


def result(cmd, res=PIPES):
    return [{"id": cmd["id"], "type": "result", "success": True, "result": res}]


class TestEngines(unittest.TestCase):
    def setUp(self):
        self.logs = []
        self.ws = FakeWS(result)
        self.rest = FakeServer({"/api/states": (200, STATES)})

    def tearDown(self):
        self.ws.close()
        self.rest.close()

    def v(self, token="token-teste", ws=None):
        return voice_input.VoiceInput(self.rest.url + "/api", ws or self.ws.url, token, lambda *a: self.logs.append(a))

    def test_opcoes_juntam_assistentes_e_entidades(self):
        ops = self.v().options()
        self.assertEqual([o["id"] for o in ops], ["stt.home_assistant_cloud", "stt.faster_whisper", "stt.vosk"])
        self.assertEqual(ops[0], {"id": "stt.home_assistant_cloud", "nome": "Home Assistant Cloud", "idioma": "pt-BR", "assistentes": ["Home Assistant"], "preferido": True})
        self.assertEqual((ops[1]["nome"], ops[1]["idioma"], ops[1]["assistentes"]), ("Local", "pt", ["Local"]), "sem nome: o do assistente; vazio sai da lista")
        self.assertEqual((ops[2]["nome"], ops[2]["idioma"], ops[2]["assistentes"]), ("Vosk", "pt-BR", []))

    def test_guarda_por_um_minuto(self):
        v = self.v()
        v.options()
        v.options()
        self.assertEqual(len(self.rest.requests), 1)
        v.cache = (0, v.cache[1])
        v.options()
        self.assertEqual(len(self.rest.requests), 2)

    def test_sem_token_nao_pergunta(self):
        self.assertEqual(self.v(token="").options(), [])
        self.assertEqual(self.rest.requests, [])

    def test_assistentes_falhando_ainda_lista_as_entidades(self):
        ops = self.v(ws=f"ws://127.0.0.1:{closed_port()}/api/websocket").options()
        self.assertEqual([o["id"] for o in ops], ["stt.home_assistant_cloud", "stt.faster_whisper", "stt.vosk"], "sem preferido: pelo nome (Home…, stt.faster…, Vosk)")
        self.assertFalse(any(o["preferido"] for o in ops))
        self.assertTrue(any("Assistentes de voz:" in l[0] for l in self.logs))

    def test_motor_e_status(self):
        v = self.v()
        self.assertEqual(v.engine(), {"engine": "stt.home_assistant_cloud", "language": "pt-BR", "name": "Home Assistant Cloud"})
        self.assertEqual(v.engine("stt.vosk")["engine"], "stt.vosk")
        self.assertEqual(v.engine("stt.sumiu")["engine"], "stt.home_assistant_cloud", "a escolhida sumiu: a preferida")
        st = v.status("stt.vosk")
        self.assertEqual((st["pronta"], st["motor"], st["selecionada"], len(st["opcoes"])), (True, "stt.vosk", "stt.vosk", 3))
        self.assertEqual(v.status("stt.sumiu")["selecionada"], "")
        self.assertEqual((st["usando"], st["escolha_sumiu"]), ("stt.vosk", False))
        self.assertEqual((v.status("stt.sumiu")["usando"], v.status("stt.sumiu")["escolha_sumiu"]), ("stt.home_assistant_cloud", True),
                         "a escolhida sumiu: o app avisa que usa outra")
        self.assertFalse(v.status()["escolha_sumiu"], "sem escolha, nada sumiu")

    def test_escolha_de_antes_por_assistente(self):
        """O EconomIA guardava o assistente ("pipeline:<id>"): vale o motor dele (o mesmo voice_input.py nos dois apps)."""
        v = self.v()
        self.assertEqual(v.engine("pipeline:p2")["engine"], "stt.faster_whisper")
        st = v.status("pipeline:p2")
        self.assertEqual((st["selecionada"], st["escolha_sumiu"]), ("stt.faster_whisper", False))
        st = v.status("pipeline:p9")
        self.assertEqual((st["motor"], st["selecionada"], st["escolha_sumiu"]), ("stt.home_assistant_cloud", "", True), "o assistente sumiu")

    def test_sem_motor(self):
        self.rest.route_list["/api/states"] = (200, [])
        ws = FakeWS(lambda cmd: result(cmd, {"pipelines": [], "preferred_pipeline": None}))
        self.addCleanup(ws.close)
        v = self.v(ws=ws.url)
        self.assertIsNone(v.engine())
        st = v.status()
        self.assertEqual((st["pronta"], st["opcoes"]), (False, []))
        self.assertIn("assistente de voz", st["motivo"])
        with self.assertRaisesRegex(voice_input.ErroVoz, "assistente de voz"):
            v.text(PCM)

    def test_sem_resposta_nao_diz_que_falta_a_fala(self):
        """O Home Assistant reiniciando (o Supervisor responde 502): a tela dizia que faltava um assistente de voz."""
        self.rest.route_list["/api/states"] = (502, {"erro": 1})
        v = self.v(ws=f"ws://127.0.0.1:{closed_port()}/api/websocket")
        self.assertEqual(v.status(), {"pronta": False, "fora": True, "opcoes": [], "motivo": voice_input.NO_ANSWER})
        with self.assertRaisesRegex(voice_input.ErroVoz, "^O Home Assistant não respondeu. Espere um pouco e tente de novo.$"):
            v.text(PCM)
        self.assertEqual(len(self.rest.requests), 1, "guardado por 30 s: não espera de novo a cada toque")
        self.rest.route_list["/api/states"] = (200, STATES)
        v.ws, v.cache = self.ws.url, (time.time() - 31, v.cache[1])
        st = v.status()
        self.assertEqual((st["pronta"], st["motor"], v.outside), (True, "stt.home_assistant_cloud", False), "voltou: pronta sozinha")
        v.cache = (time.time() - 31, v.cache[1])
        v.status()
        self.assertEqual(len(self.rest.requests), 2, "com a resposta, guardado por um minuto")

    def test_sem_os_assistentes_no_home_assistant(self):
        """Um Home Assistant que não conhece o pedido dos assistentes respondeu: sem fala para texto, diz como ligar."""
        ws = FakeWS(lambda cmd: [{"id": cmd["id"], "type": "result", "success": False, "error": {"message": "Unknown command."}}])
        self.addCleanup(ws.close)
        self.rest.route_list["/api/states"] = (200, [])
        st = self.v(ws=ws.url).status()
        self.assertNotIn("fora", st)
        self.assertIn("assistente de voz", st["motivo"])

    def test_states_com_erro(self):
        self.rest.route_list["/api/states"] = (500, {"erro": 1})
        self.assertEqual([o["id"] for o in self.v().options()], ["stt.home_assistant_cloud", "stt.faster_whisper"])


class TestText(unittest.TestCase):
    def setUp(self):
        self.ws = FakeWS(result)
        self.rest = FakeServer({"/api/states": (200, STATES)})
        self.logs = []
        self.v = voice_input.VoiceInput(self.rest.url + "/api", self.ws.url, "token-teste", lambda *a: self.logs.append(a))

    def tearDown(self):
        self.ws.close()
        self.rest.close()

    def stt(self, status, body):
        self.rest.route_list["/api/stt/stt.home_assistant_cloud"] = (status, body)

    def test_tamanho(self):
        with self.assertRaisesRegex(voice_input.ErroVoz, "Não ouvi nada"):
            self.v.text(b"\0" * (voice_input.MIN_BYTES - 1))
        with self.assertRaisesRegex(voice_input.ErroVoz, "Não ouvi nada"):
            self.v.text(None)
        with self.assertRaisesRegex(voice_input.ErroVoz, "até 5 minutos"):
            self.v.text(b"\0" * (voice_input.MAX_BYTES + 1))

    def test_manda_o_audio_com_os_cabecalhos_certos(self):
        self.stt(200, {"result": "success", "text": "  gastei 45 no mercado  "})
        self.assertEqual(self.v.text(PCM), {"texto": "gastei 45 no mercado", "nome": "Home Assistant Cloud"})
        method, full_path, hdr, body = self.rest.requests[-1]
        self.assertEqual((method, full_path, body), ("POST", "/api/stt/stt.home_assistant_cloud", PCM))
        self.assertIn("X-Speech-Content", hdr, "escrito assim: o proxy do Supervisor só repassa desse jeito")
        self.assertEqual(hdr["X-Speech-Content"], "format=wav; codec=pcm; sample_rate=16000; bit_rate=16; channel=1; language=pt-BR")
        self.assertEqual(hdr["Authorization"], "Bearer token-teste")

    def test_erros_da_fala(self):
        did_not_accept, failed = "^A fala para texto não aceitou o áudio\\. Tente de novo\\.$", "^A fala para texto do Home Assistant falhou\\. Tente de novo\\.$"
        for status, body, msg in ((400, "formato ruim", did_not_accept), (415, "", did_not_accept), (500, "quebrou", failed), (502, "", failed),
                                   (200, {"result": "error"}, "Não entendi"), (200, {"result": "success", "text": " "}, "Não entendi"), (200, "não é json", "Não entendi")):
            with self.subTest(status=status, corpo=body):
                self.stt(status, body)
                with self.assertRaisesRegex(voice_input.ErroVoz, msg):
                    self.v.text(PCM)
        self.stt(503, "fora do ar")
        with self.assertRaises(voice_input.ErroVoz):
            self.v.text(PCM)
        self.assertIsNone(self.v.cache, "depois de um erro do Home Assistant, lê os motores de novo")
        self.assertTrue(any("503" in l[0] for l in self.logs))
        log = " | ".join(l[0] for l in self.logs)
        for technical in ("400 formato ruim", "415", "500 quebrou", "502", "503 fora do ar"):
            self.assertIn(technical, log, "o motivo técnico fica no Registro, não na tela")

    def test_sem_resposta(self):
        v = voice_input.VoiceInput(f"http://127.0.0.1:{closed_port()}/api", self.ws.url, "token-teste", lambda *a: self.logs.append(a))
        v.cache = (9e18, ([], None, [{"entity_id": "stt.x", "attributes": {}}]))
        with self.assertRaises(voice_input.ErroVoz) as cm:
            v.text(PCM)
        self.assertEqual(str(cm.exception), "O Home Assistant não respondeu. Espere um pouco e tente de novo.")
        self.assertRegex(self.logs[-1][0], r"^Fala para texto \(stt\.x\): sem resposta: .+", "o motivo técnico fica no Registro")


class TestSimulated(unittest.TestCase):
    def test_simulada(self):
        v = voice_input.VoiceInput("", "", "", print, simulated=True, simulated_text="Gastei 45 reais no mercado")
        self.assertEqual([o["id"] for o in v.options()], ["stt.simulada", "stt.outra_simulada"])
        self.assertEqual(v.status("stt.outra_simulada")["selecionada"], "stt.outra_simulada")
        self.assertEqual(v.status("pipeline:simulado")["selecionada"], "stt.simulada")
        self.assertEqual(v.text(PCM)["texto"], "Gastei 45 reais no mercado", "cada app diz o que a fala simulada ouve")
        self.assertEqual(voice_input.VoiceInput("", "", "", print, simulated=True).text(PCM)["texto"], "Um texto de teste")
