"""speech_text.py (o arquivo do CorrerIA; o teste também): o áudio do WhatsApp (OGG/Opus) e o do microfone da tela (PCM de 16 kHz) em texto pela fala para texto do
Home Assistant (um Home Assistant de mentira): escolher o motor que aceita o formato (o do Home Assistant Cloud primeiro),
o cabeçalho X-Speech-Content, o texto e os erros."""
import json
import unittest

import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from tests.support import S

F = S.FALA_M


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


class FakeServer:
    """Um servidor HTTP numa porta livre; rotas = {caminho: (status, corpo)} ou {caminho: função(handler, corpo) -> (status,
    corpo)}. Guarda os pedidos em .pedidos (método, caminho com a busca, cabeçalhos, corpo em JSON quando der)."""

    def __init__(self, route_list=None):
        self.route_list = route_list if route_list is not None else {}
        self.requests = []
        owner = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _answer(self):
                n = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(n) if n else b""
                try:
                    j = json.loads(body) if body else None
                except ValueError:
                    j = body
                owner.requests.append((self.command, self.path, dict(self.headers), j))
                r = owner.route_list.get(self.path.split("?")[0])
                if callable(r):
                    r = r(self, j)
                status, resp = r if r else (404, {"error": {"message": "não achei"}})
                data = resp if isinstance(resp, (bytes, str)) else json.dumps(resp)
                data = data.encode() if isinstance(data, str) else data
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            do_GET = do_POST = do_PUT = do_DELETE = _answer

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.srv.daemon_threads = True
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()


CLOUD = {"languages": ["en-US", "pt-BR"], "formats": ["wav", "ogg"], "codecs": ["pcm", "opus"], "sample_rates": [16000], "bit_rates": [16], "channels": [1]}
WHISPER = {"languages": ["pt"], "formats": ["wav"], "codecs": ["pcm"], "sample_rates": [16000], "bit_rates": [16], "channels": [1]}


class TestSpeech(unittest.TestCase):
    def setUp(self):
        self.ha = FakeServer({
            "/api/states": (200, [{"entity_id": "stt.faster_whisper", "attributes": {"friendly_name": "faster-whisper"}},
                                  {"entity_id": "stt.home_assistant_cloud", "attributes": {"friendly_name": "Home Assistant Cloud"}},
                                  {"entity_id": "light.sala", "attributes": {}}]),
            "/api/stt/stt.home_assistant_cloud": lambda h, c: (200, CLOUD) if h.command == "GET" else (200, {"result": "success", "text": "Quanto gastei este mês?"}),
            "/api/stt/stt.faster_whisper": (200, WHISPER),
        })
        self.addCleanup(self.ha.close)
        self.reg = []
        self.f = F.Speech(self.ha.url + "/api", "token-ha", lambda *a: self.reg.append(a))

    def test_escolhe_o_motor_que_aceita_ogg(self):
        self.assertEqual(self.f.engine(), {"id": "stt.home_assistant_cloud", "nome": "Home Assistant Cloud", "idioma": "pt-BR", "taxa": 16000})
        self.assertEqual({k: v for k, v in self.f.status().items() if k in ("pronta", "nome")}, {"pronta": True, "nome": "Home Assistant Cloud"})
        n = len(self.ha.requests)
        self.f.engine()
        self.assertEqual(len(self.ha.requests), n, "guardado por 5 minutos")

    def test_escolher_a_fala_para_texto(self):
        """A lista para escolher, o automático e a escolhida; a que sumiu do Home Assistant volta para o automático e avisa."""
        CLOUD_WAV = dict(CLOUD, formats=["ogg", "wav"], codecs=["opus", "pcm"], sample_rates=[16000])
        self.ha.route_list["/api/stt/stt.home_assistant_cloud"] = lambda h, c: (200, CLOUD_WAV) if h.command == "GET" else (200, {"result": "success", "text": "oi"})
        self.ha.route_list["/api/stt/stt.faster_whisper"] = lambda h, c: (200, WHISPER) if h.command == "GET" else (200, {"result": "success", "text": "olá"})
        st = self.f.status("wav")
        self.assertEqual((st["nome"], st["automatico"], st["opcoes"], st["escolha_sumiu"]),
                         ("Home Assistant Cloud", "Home Assistant Cloud", [{"id": "stt.home_assistant_cloud", "nome": "Home Assistant Cloud"},
                                                                          {"id": "stt.faster_whisper", "nome": "faster-whisper"}], False))
        st = self.f.status("wav", "stt.faster_whisper")
        self.assertEqual((st["nome"], st["automatico"], st["escolha_sumiu"]), ("faster-whisper", "Home Assistant Cloud", False))
        self.assertEqual(self.f.status("wav", "stt.sumiu")["escolha_sumiu"], True)
        self.f.text(b"\0" * 32000, "wav", "stt.faster_whisper")
        self.assertEqual(self.ha.requests[-1][1], "/api/stt/stt.faster_whisper", "transcreve com a escolhida")
        self.f.text(b"\0" * 32000, "wav")
        self.assertEqual(self.ha.requests[-1][1], "/api/stt/stt.home_assistant_cloud")
        self.assertEqual(self.f.status("wav", "")["opcoes"][0]["id"], "stt.home_assistant_cloud")
        self.assertEqual(F.Speech("http://x/api", None, print, simulated=True).status("wav", "stt.outra_simulada")["nome"], "Outra fala simulada")

    def test_audio_para_texto(self):
        self.assertEqual(self.f.text(b"OggS-audio"), "Quanto gastei este mês?")
        m, p, h, _c = self.ha.requests[-1]
        self.assertEqual((m, p), ("POST", "/api/stt/stt.home_assistant_cloud"))
        self.assertEqual(h["X-Speech-Content"], "format=ogg; codec=opus; sample_rate=16000; bit_rate=16; channel=1; language=pt-BR")
        self.assertEqual(h["Authorization"], "Bearer token-ha")

    def test_nenhum_aceita_ogg(self):
        self.ha.route_list["/api/stt/stt.home_assistant_cloud"] = (200, WHISPER)
        st = self.f.status()
        self.assertFalse(st["pronta"])
        self.assertEqual(st["motivo"], "A fala para texto do Home Assistant (Home Assistant Cloud, faster-whisper) não aceita o áudio do WhatsApp (OGG).")
        with self.assertRaisesRegex(F.SpeechError, "não aceita o áudio do WhatsApp"):
            self.f.text(b"OggS")

    def test_idioma_e_taxa(self):
        self.ha.route_list["/api/stt/stt.home_assistant_cloud"] = (200, dict(CLOUD, languages=["en", "pt-PT"], sample_rates=[48000, 8000]))
        m = self.f.engine()
        self.assertEqual((m["idioma"], m["taxa"]), ("pt-PT", 48000))

    def test_sem_fala_para_texto(self):
        self.ha.route_list["/api/states"] = (200, [{"entity_id": "light.sala"}])
        self.assertEqual(self.f.status()["motivo"], "O Home Assistant não tem fala para texto (Configurações › Assistentes de voz).")
        # sem o motor, a tela diz «Veja abaixo como ligar.»; fora do Home Assistant ou sem resposta, o motivo
        self.assertEqual((self.f.status()["sem_motor"], self.f.status()["fora"]), (True, False))
        self.assertFalse(F.Speech("http://x/api", None, print).status()["sem_motor"])
        self.assertIn("Fora do Home Assistant", F.Speech("http://x/api", None, print).status()["motivo"])
        self.assertIn("Não consegui falar com o Home Assistant", F.Speech(f"http://127.0.0.1:{free_port()}/api", "t", print).status()["motivo"])

    def test_o_home_assistant_reiniciando(self):
        """Um 502 (ou uma resposta que não é a lista) não é uma casa sem fala para texto: a tela diz que o Home Assistant não respondeu, sem o Como
        configurar (fora), e o app olha de novo em 30 segundos, e não em 5 minutos."""
        normal = self.ha.route_list["/api/states"]
        for bad in ((502, "Bad Gateway"), (200, "quebrado"), (200, {"message": "x"})):
            with self.subTest(ruim=bad):
                self.f.cache.clear()
                self.ha.route_list["/api/states"] = bad
                st = self.f.status()
                self.assertEqual((st["pronta"], st["sem_motor"], st["fora"], st["motivo"]),
                                 (False, False, True, "Não consegui falar com o Home Assistant. Toque em Verificar de novo."))
        self.ha.route_list["/api/states"] = normal
        self.assertTrue(self.f.status()["fora"], "guardado por um instante")
        when, r = self.f.cache["ogg"]
        self.f.cache["ogg"] = (when - 31, r)
        self.assertTrue(self.f.status()["pronta"], "o Home Assistant voltou")
        when, r = self.f.cache["ogg"]
        self.f.cache["ogg"] = (when - 31, r)
        n = len(self.ha.requests)
        self.f.status()
        self.assertEqual(len(self.ha.requests), n, "com a resposta, 5 minutos")

    def test_erros_ao_ouvir(self):
        self.f.engine()
        self.ha.route_list["/api/stt/stt.home_assistant_cloud"] = lambda h, c: (415, "formato") if h.command == "POST" else (200, CLOUD)
        with self.assertRaisesRegex(F.SpeechError, r"^A fala para texto não aceitou o áudio\. Tente de novo\.$") as c:
            self.f.text(b"OggS")
        self.assertTrue(c.exception.once_more)
        self.assertNotIn("ogg", self.f.cache, "esquece o motor para olhar de novo")
        self.ha.route_list["/api/stt/stt.home_assistant_cloud"] = lambda h, c: (500, "pane") if h.command == "POST" else (200, CLOUD)
        with self.assertRaisesRegex(F.SpeechError, r"^A fala para texto do Home Assistant falhou\. Tente de novo\.$"):
            self.f.text(b"OggS")
        self.assertIn("500", str(self.reg[-1]), "o número, só no registro")
        self.ha.route_list["/api/stt/stt.home_assistant_cloud"] = lambda h, c: (200, {"result": "error", "text": ""}) if h.command == "POST" else (200, CLOUD)
        with self.assertRaisesRegex(F.SpeechError, "Não entendi o áudio.") as c:
            self.f.text(b"OggS")
        self.assertFalse(c.exception.once_more, "o mesmo áudio daria no mesmo")

    def test_microfone_da_tela(self):
        """O microfone da conversa: PCM de 16 kHz, 16 bits, mono, como o Assist; qualquer motor com wav/pcm em 16 kHz."""
        self.ha.route_list["/api/stt/stt.home_assistant_cloud"] = (200, dict(CLOUD, formats=["ogg"], codecs=["opus"]))
        self.ha.route_list["/api/stt/stt.faster_whisper"] = lambda h, c: (200, WHISPER) if h.command == "GET" else (200, {"result": "success", "text": "O que vence esta semana?"})
        self.assertEqual({k: v for k, v in self.f.status("wav").items() if k in ("pronta", "nome")}, {"pronta": True, "nome": "faster-whisper"})
        self.assertEqual(self.f.status()["nome"], "Home Assistant Cloud", "o do WhatsApp continua no Cloud: cada formato tem o seu")
        pcm = bytes(16000 * 2)
        self.assertEqual(self.f.text(pcm, "wav"), "O que vence esta semana?")
        m, p, h, c = self.ha.requests[-1]
        self.assertEqual((m, p, len(c)), ("POST", "/api/stt/stt.faster_whisper", len(pcm)))
        self.assertEqual(h["X-Speech-Content"], "format=wav; codec=pcm; sample_rate=16000; bit_rate=16; channel=1; language=pt")
        with self.assertRaisesRegex(F.SpeechError, "Não ouvi nada"):
            self.f.text(bytes(1000), "wav")
        with self.assertRaisesRegex(F.SpeechError, "até 2 minutos"):
            self.f.text(bytes(F.PCM_MAX + 2), "wav")
        self.ha.route_list["/api/stt/stt.faster_whisper"] = (200, dict(WHISPER, sample_rates=[8000]))
        self.f.cache.clear()
        self.assertEqual(self.f.status("wav")["motivo"], "A fala para texto do Home Assistant (Home Assistant Cloud, faster-whisper) não aceita o áudio do microfone.")

    def test_motor_que_nao_responde_e_respostas_quebradas(self):
        """Um motor que responde algo que não é JSON fica de fora; o áudio que não chega ou volta quebrado vira um erro claro."""
        self.ha.route_list["/api/stt/stt.home_assistant_cloud"] = lambda h, c: (200, "isto não é JSON") if h.command == "GET" else (200, "")
        self.ha.route_list["/api/stt/stt.faster_whisper"] = lambda h, c: (200, WHISPER) if h.command == "GET" else (200, "quebrado")
        self.assertEqual({k: v for k, v in self.f.status("wav").items() if k in ("pronta", "nome")}, {"pronta": True, "nome": "faster-whisper"}, "o Cloud quebrado fica de fora")
        with self.assertRaisesRegex(F.SpeechError, "Não entendi o áudio."):
            self.f.text(bytes(32000), "wav")
        before = self.f._ask_for

        def fell(method, *a, **k):
            if method == "POST":
                raise OSError("a conexão caiu")
            return before(method, *a, **k)
        self.f._ask_for = fell
        with self.assertRaisesRegex(F.SpeechError, r"^O Home Assistant não respondeu\. Espere um pouco e tente de novo\.$") as c:
            self.f.text(bytes(32000), "wav")
        self.assertTrue(c.exception.once_more)
        self.assertIn("a conexão caiu", str(self.reg[-1]), "o erro da rede, só no registro")

    def test_simulada(self):
        f = F.Speech("http://x/api", None, print, simulated=True, example="Quais séries estão em andamento?")  # O exemplo do app (o speech_text.py é o do CorrerIA)
        self.assertTrue(f.status()["pronta"])
        self.assertEqual(f.text(b"x"), "Quais séries estão em andamento?")
        self.assertTrue(f.status("wav")["pronta"])
        self.assertEqual(f.text(bytes(32000), "wav"), "Quais séries estão em andamento?")
        self.assertEqual(F.Speech("http://x/api", None, print, simulated=True).text(bytes(32000), "wav"), "O que tem na agenda amanhã?", "sem o exemplo, o do CorrerIA")


if __name__ == "__main__":
    unittest.main()
