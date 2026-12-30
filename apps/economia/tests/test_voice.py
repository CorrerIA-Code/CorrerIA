"""Falar: as falas para texto do Home Assistant (os assistentes de voz pelo WebSocket e as entidades stt.*), a escolha
em Mais, a que sumiu, o áudio mandado para /api/stt/<motor> com o X-Speech-Content e os erros; IA desligada, fora do
Home Assistant e o modo simulado (OFERTAS_VOZ_SIMULADA)."""
import os
import sys
from pathlib import Path

from support import Scenario, clean, server
from fake_ha import state

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "economia" / "app"))


class _VoicePt:
    """O voice_input.py, importado só quando um teste usa: assim a medição de cobertura (que começa depois de carregar os
    testes) vê o módulo inteiro."""

    def __getattr__(self, name):
        from shared import voice_input as m
        return getattr(m, name)


speech_voice = _VoicePt()

ONE_SECOND = b"\0\1" * 16000


class Speak(Scenario):
    def setUp(self):
        super().setUp()
        ha = self.ha
        ha.states["stt.home_assistant_cloud"] = state("stt.home_assistant_cloud", "unknown", friendly_name="Home Assistant Cloud")
        ha.states["stt.faster_whisper"] = state("stt.faster_whisper", "unknown", friendly_name="Faster Whisper")
        ha.pipelines = {"pipelines": [{"id": "p1", "name": "Casa", "stt_engine": "stt.home_assistant_cloud", "stt_language": "pt-BR"},
                                      {"id": "p2", "name": "Só texto", "stt_engine": None}], "preferred_pipeline": "p1"}

    def test_opcoes_e_escolha(self):
        S, ha = self.S, self.ha
        self.config()
        st = S.spoken_status()
        self.assertEqual(st["opcoes"], [{"id": "stt.home_assistant_cloud", "nome": "Home Assistant Cloud", "preferido": True},
                                        {"id": "stt.faster_whisper", "nome": "Faster Whisper", "preferido": False}],
                         "uma linha por motor (como no GerencIA): o assistente sem fala para texto fica de fora")
        self.assertEqual({k: st[k] for k in ("pronta", "motor", "idioma", "usando", "escolha", "escolha_sumiu")},
                         {"pronta": True, "motor": "stt.home_assistant_cloud", "idioma": "pt-BR", "usando": "stt.home_assistant_cloud", "escolha": "",
                          "escolha_sumiu": False})
        self.assertEqual(ha.ws_commands, [{"id": 1, "type": "assist_pipeline/pipeline/list"}])
        self.assertTrue(ha.requests_of("/api/websocket", "WS"))
        self.config(ia={"voz": "stt.faster_whisper"})
        st = S.spoken_status()
        self.assertEqual((st["usando"], st["motor"], st["escolha"]), ("stt.faster_whisper", "stt.faster_whisper", "stt.faster_whisper"))
        self.config(ia={"voz": "stt.sumiu"})
        st = S.spoken_status()
        self.assertEqual((st["usando"], st["escolha_sumiu"]), ("stt.home_assistant_cloud", True), "a escolhida sumiu: vale a preferida")
        self.config(ia={"voz": "pipeline:p1"})
        st = S.spoken_status()
        self.assertEqual((st["usando"], st["escolha_sumiu"]), ("stt.home_assistant_cloud", False), "a escolha de antes (um assistente) vale o motor dele")

    def test_audio_para_texto(self):
        S, ha = self.S, self.ha
        self.config(ia={"voz": "stt.faster_whisper"})
        r = S.spoken_text(ONE_SECOND)
        self.assertEqual(r, {"texto": "leite integral e café", "nome": "Faster Whisper"})
        p = ha.requests_of("/api/stt/")[-1]
        self.assertEqual(p[1], "/api/stt/stt.faster_whisper")
        self.assertEqual(p[2]["X-Speech-Content"], "format=wav; codec=pcm; sample_rate=16000; bit_rate=16; channel=1; language=pt-BR")
        self.assertEqual(p[2]["Authorization"], "Bearer " + ha.token)
        self.assertEqual(p[3], ONE_SECOND, "o áudio vai cru")
        # A tela só com a frase inteira; o código e o texto do Home Assistant ficam no Registro
        for status, body, msg in ((415, {"message": "unsupported"}, r"^A fala para texto não aceitou o áudio\. Tente de novo\.$"),
                                   (400, {"message": "bad format"}, r"^A fala para texto não aceitou o áudio\. Tente de novo\.$"),
                                   (500, "Internal Server Error", r"^A fala para texto do Home Assistant falhou\. Tente de novo\.$"),
                                   (404, "", r"^A fala para texto do Home Assistant falhou\. Tente de novo\.$"),
                                   (200, {"result": "error", "text": ""}, "Não entendi. Tente de novo")):
            ha.stt = (status, body)
            self.log.clear()
            with self.subTest(status=status), self.assertRaisesRegex(S.SearchError, msg):
                S.spoken_text(ONE_SECOND)
            if status != 200:
                self.assertTrue(any("Fala para texto (stt.faster_whisper)" in str(m) and str(status) in str(m) for m in self.log), f"{status}: o código no Registro {self.log}")
        with self.assertRaisesRegex(S.SearchError, "Não ouvi nada"):
            S.spoken_text(b"\0" * 1000)
        with self.assertRaisesRegex(S.SearchError, "Fale até 2 minutos"):
            S.spoken_text(b"\0" * (S.voice_input.MAX_BYTES + 2))

    def test_sem_fala_para_texto(self):
        S, ha = self.S, self.ha
        self.config()
        for e in [e for e in ha.states if e.startswith("stt.")]:
            ha.states.pop(e)
        ha.pipelines = {"pipelines": [], "preferred_pipeline": None}
        st = S.spoken_status()
        self.assertFalse(st["pronta"])
        self.assertEqual(st["motivo"], "Para falar em vez de digitar, o Home Assistant precisa de um assistente de voz com fala para "
                         "texto. Crie um no Home Assistant, em Configurações › Assistentes de voz. Com o Home Assistant Cloud, ele já vem pronto.")
        with self.assertRaisesRegex(S.SearchError, "^Para falar em vez de digitar, o Home Assistant precisa de um assistente de voz"):
            S.spoken_text(ONE_SECOND)

    def test_sem_resposta_nao_diz_que_falta_a_fala(self):
        """O Home Assistant reiniciando: a tela dizia que faltava um assistente de voz."""
        S, ha = self.S, self.ha
        self.config()
        owner, ha.token = ha.token, "reiniciando"  # nem o WebSocket nem os estados respondem
        st = S.spoken_status()
        self.assertEqual((st["pronta"], st["fora"], st["opcoes"], st["motivo"]),
                         (False, True, [], "O Home Assistant não respondeu. Espere um pouco e tente de novo."))
        with self.assertRaisesRegex(S.SearchError, "^O Home Assistant não respondeu"):
            S.spoken_text(ONE_SECOND)
        n = len(ha.requests_of("/api/states"))
        S.spoken_status()
        self.assertEqual(len(ha.requests_of("/api/states")), n, "guardado por 30 s: não espera de novo a cada toque")
        ha.token = owner
        S.VOICE_PT.cache = (S.VOICE_PT.cache[0] - 31, S.VOICE_PT.cache[1])
        st = S.spoken_status()
        self.assertTrue(st["pronta"], "voltou: pronta sozinha")
        self.assertNotIn("fora", st)

    def test_websocket_recusado_ainda_usa_as_entidades(self):
        S, ha = self.S, self.ha
        self.config()
        ha.ws_accept = False
        st = S.spoken_status()
        self.assertEqual([o["id"] for o in st["opcoes"]], ["stt.faster_whisper", "stt.home_assistant_cloud"])
        self.assertTrue(any("Assistentes de voz" in str(m) for m in self.log))

    def test_ia_desligada_e_fora_do_home_assistant(self):
        S = self.S
        self.config(usar_ia=False)
        self.assertEqual(S.spoken_status(), {"pronta": False, "motivo": "A IA está desligada em Mais › Configurações › Integrações."})
        with self.assertRaisesRegex(S.SearchError, "A IA está desligada"):
            S.spoken_text(ONE_SECOND)
        self.config()
        os.environ.pop("SUPERVISOR_TOKEN")
        self.assertEqual(S.spoken_status(), {"pronta": False, "motivo": "Fora do Home Assistant não dá para falar."})


class VoiceInput(Scenario):
    """A classe Voz direto, com o Home Assistant falso: estados com erro, fala para texto que não responde ou não manda JSON."""

    def speech_voice(self, rest=None):
        return speech_voice.VoiceInput(rest or self.ha.base + "/api", self.ha.base.replace("http", "ws") + "/api/websocket", self.ha.token,
                       lambda *a: self.log.append(" ".join(map(str, a))))

    def test_estados_com_erro_ou_sem_resposta(self):
        ha = self.ha
        ha.states["stt.faster_whisper"] = state("stt.faster_whisper", "unknown", friendly_name="Faster Whisper")
        ha.pipelines = {"pipelines": [{"id": "p1", "name": "", "stt_engine": "stt.faster_whisper", "language": "en-US"}], "preferred_pipeline": None}
        ops = self.speech_voice().options()
        self.assertEqual(ops, [{"id": "stt.faster_whisper", "nome": "Faster Whisper", "idioma": "en-US", "assistentes": [], "preferido": False}],
                         "sem stt_language: o idioma do assistente; assistente sem nome não aparece")
        v = self.speech_voice()
        v.token = "outro"
        self.assertEqual(v.options(), [], "token recusado: nada, sem quebrar")
        self.assertTrue(any("Assistentes de voz:" in str(m) for m in self.log))
        self.log.clear()
        v = speech_voice.VoiceInput("http://127.0.0.1:9/api", "ws://127.0.0.1:9/api/websocket", "t", lambda *a: self.log.append(" ".join(map(str, a))))
        self.assertEqual(v.options(), [])
        self.assertTrue(any(m.startswith("Fala para texto:") for m in self.log), self.log)
        self.assertIsNone(v.engine())

    def test_guardado_por_um_minuto(self):
        ha = self.ha
        ha.states["stt.a"] = state("stt.a", "unknown")
        v = self.speech_voice()
        self.assertEqual([o["nome"] for o in v.options()], ["stt.a"], "sem nome: o id")
        ha.states.pop("stt.a")
        self.assertEqual(len(v.options()), 1, "guardado")
        v.cache = (v.cache[0] - 61, v.cache[1])
        self.assertEqual(v.options(), [])

    def test_fala_para_texto_sem_resposta_ou_sem_json(self):
        ha = self.ha
        ha.states["stt.a"] = state("stt.a", "unknown", friendly_name="A")
        v = self.speech_voice()
        v.options()
        ha.stt = (200, "isto não é JSON")
        with self.assertRaisesRegex(speech_voice.ErroVoz, "Não entendi"):
            v.text(ONE_SECOND)
        ha.stt = (200, {"result": "success", "text": "   "})
        with self.assertRaisesRegex(speech_voice.ErroVoz, "Não entendi"):
            v.text(ONE_SECOND)
        ha.stt = (400, "")
        with self.assertRaisesRegex(speech_voice.ErroVoz, r"^A fala para texto não aceitou o áudio\. Tente de novo\.$"):
            v.text(ONE_SECOND)
        self.assertIsNone(v.cache, "erro: as opções são lidas de novo")
        v.cache = (9e18, ([], None, [{"entity_id": "stt.a", "attributes": {"friendly_name": "A"}}]))
        v.rest = "http://127.0.0.1:9/api"
        self.log.clear()
        with self.assertRaisesRegex(speech_voice.ErroVoz, r"^O Home Assistant não respondeu\. Espere um pouco e tente de novo\.$"):
            v.text(ONE_SECOND)
        self.assertTrue(any(m.startswith("Fala para texto (stt.a): sem resposta: ") for m in self.log), f"o erro da rede só no Registro {self.log}")


class SimulatedSpeech(Scenario):
    def test_modo_simulado(self):
        S, folder, _ = server({"OFERTAS_VOZ_SIMULADA": "1"})
        try:
            S.write_config({"cep": "1"})
            st = S.spoken_status()
            self.assertTrue(st["pronta"])
            self.assertEqual([o["id"] for o in st["opcoes"]], ["stt.simulada", "stt.outra_simulada"])
            self.assertIn("leite integral", S.spoken_text(ONE_SECOND)["texto"])
        finally:
            clean(folder)
