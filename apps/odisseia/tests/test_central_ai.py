"""O Claude e o Gemini do CorrerIA nas caixas Para conversar e Para ler fotos (central_ai.py, igual nos apps em Python, e o caminho único do
server.py), contra um CorrerIA de mentira em 127.0.0.1 (sem rede): o central.json, as caixas com e sem ele e sem a opção CorrerIA, o corpo e os
cabeçalhos, o url e depois o ip_url, cada erro, as fotos em base64, a escolhida que saiu (nunca outra no lugar), a de pesquisar (pelo CorrerIA,
não) e o Uso da IA com os tokens de verdade e o custo. Pessoas e títulos inventados."""
import ast
import glob
import base64
import json
import os
import shutil
import tempfile
import threading
import time
import unittest
from datetime import date, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import unittest.mock as mock

from tests import support
from tests.support import S
from shared import central_ai as C, speech_privacy  # noqa: E402  (o apoio põe app no caminho)

IA = S.IA
JPG = support.COVERS["/viagem.jpg"]
USAGE = {"entrada": 1200, "saida": 300, "custo_usd": 0.0042}
LEFT = "O Claude pelo CorrerIA não está mais disponível. Ligue em Mais › Configurações › Integrações › CorrerIA e confira as Chaves para os módulos no CorrerIA."


class FakeCorreria:
    """O CorrerIA de mentira: responder(corpo) -> (status, json ou bytes, cabeçalhos) ou ("dorme", segundos); guarda os
    pedidos (caminho, cabeçalhos, corpo) em .pedidos."""

    def __init__(self, answer=None):
        self.answer = answer or (lambda body: (200, {"data": {"resposta": "Oi, Ana!"}, "ia": body["ia"], "modelo": "modelo-x", "uso": USAGE}, {}))
        self.requests = []
        owner = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
                owner.requests.append((self.path, dict(self.headers), body))
                r = owner.answer(body)
                if r[0] == "dorme":
                    time.sleep(r[1])
                    r = (200, {"data": "tarde"}, {})
                status, resp, hdr = r
                data = resp if isinstance(resp, bytes) else json.dumps(resp).encode()
                try:
                    self.send_response(status)
                    for k, v in dict({"Content-Type": "application/json"}, **hdr).items():
                        self.send_header(k, v)
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                except OSError:
                    pass  # quem pediu já desistiu (o tempo esgotado)

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.srv.daemon_threads = True
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()


def central(file, url, ip_url=None, ia=("correria.claude", "correria.gemini"), route="/api/central/gerar", do_research=False):
    """O share/correria/central.json que o CorrerIA grava (inventado: as chaves ficam lá; aqui, nada). pesquisar: o CorrerIA que pesquisa na
    internet."""
    os.makedirs(os.path.dirname(file), exist_ok=True)
    names = {"correria.claude": "Claude (pelo CorrerIA)", "correria.gemini": "Gemini (pelo CorrerIA)", "correria.chatgpt": "ChatGPT (pelo CorrerIA)"}
    with open(file, "w", encoding="utf-8") as f:
        json.dump({"versao": 1, "url": url, "ip_url": ip_url, "gerar": {"rota": route, **({"pesquisar": True} if do_research else {})},
                   "ia": [{"id": i, "nome": names.get(i, i), "modelo": "modelo-" + i[9:]} for i in ia]}, f)
    return file


def folder(teste):
    """Uma pasta só do teste, apagada no fim dele (também quando falha)."""
    p = tempfile.mkdtemp(prefix="odisseia-central-")
    teste.addCleanup(shutil.rmtree, p, True)
    return p


def with_speech(file, **more):
    """O central.json do CorrerIA 1.164.0 com a chave do Gemini: ele também passa a fala para texto."""
    with open(file, encoding="utf-8") as f:
        c = json.load(f)
    c["transcrever"] = {"id": "correria.gemini", "nome": "Gemini (pelo CorrerIA)", "modelo": "gemini-transcribe-1", "rota": "/api/central/transcrever", **more}
    with open(file, "w", encoding="utf-8") as f:
        json.dump(c, f)


def with_speeches(file, *ais, route="/api/central/transcrever"):
    """O central.json do CorrerIA 1.195.0: quais IAs de lá passam a fala para texto."""
    with open(file, encoding="utf-8") as f:
        c = json.load(f)
    c["falas"] = {"rota": route, "ia": [{"id": i, "nome": i[9:].capitalize() + " (pelo CorrerIA)"} for i in ais]}
    with open(file, "w", encoding="utf-8") as f:
        json.dump(c, f)


# ---------------------------------------------------------------------------------------------------------------
class TestModule(unittest.TestCase):
    """O central_ai.py sozinho (o mesmo do GerencIA e do InventarIA, byte a byte)."""

    def setUp(self):
        self.file = os.path.join(folder(self), "correria", "central.json")
        self.cr = FakeCorreria(lambda body: (200, {"data": "lido", "ia": body["ia"], "modelo": "modelo-x", "uso": USAGE}, {}))
        self.addCleanup(self.cr.close)
        self.logs = []

    def generate(self, ia="correria.claude", request=None, files=(), timeout=5):
        return C.generate(self.file, ia, "chave-de-teste-1234", "odisseia", request or {"task_name": "t", "instructions": "i"}, files,
                       timeout=timeout, log=self.logs.append)

    def error(self, answer, **kw):
        self.cr.answer = answer
        with self.assertRaises(C.Err) as e:
            self.generate(**kw)
        return e.exception.code, str(e.exception)

    def test_falar_pelo_gemini(self):
        """CorrerIA 1.164.0: o Gemini de lá na fala para texto: o nome dele, o áudio em base64, o texto e cada erro."""
        pcm = b"\0\1" * 8000
        self.assertEqual((C.speech(None), C.speech(self.file)), ("", ""), "a opção CorrerIA desligada; sem o arquivo")
        central(self.file, self.cr.url)
        self.assertEqual(C.speech(self.file), "", "o CorrerIA antigo, ou sem a chave do Gemini")
        for file in (None, self.file):
            with self.assertRaises(C.Err) as e:
                C.transcribe(file, "k", "app-x", pcm)
            self.assertEqual((e.exception.code, str(e.exception)), ("gone", C.has_left("correria.gemini")))
        with_speech(self.file, rota="/x?y=1")
        self.assertEqual(C.speech(self.file), "", "uma rota estranha não vale")
        with_speech(self.file, nome=" ")
        self.assertEqual(C.speech(self.file), "Gemini pelo CorrerIA", "o nome de reserva")
        with_speech(self.file)
        self.assertEqual(C.speech(self.file), "Gemini (pelo CorrerIA)")
        self.cr.answer = lambda body: (200, {"texto": " Comprar leite. ", "modelo": "gemini-transcribe-1", "uso": USAGE}, {})
        self.assertEqual(C.transcribe(self.file, "chave-de-teste-1234", "app-x", pcm), {"texto": "Comprar leite.", "modelo": "gemini-transcribe-1", "uso": USAGE})
        route, hdr, body = self.cr.requests[-1]
        hdr = {k.lower(): v for k, v in hdr.items()}
        self.assertEqual((route, hdr["authorization"], hdr["x-app"], list(body)), ("/api/central/transcrever", "Bearer chave-de-teste-1234", "app-x", ["audio"]))
        self.assertEqual(base64.b64decode(body["audio"]), pcm)
        for response, code, text in (((503, {}, {}), "central_fora", "O Gemini pelo CorrerIA não respondeu. Tente de novo."),
                                        ((200, {"outro": 1}, {}), "formato", "Não deu para ler a resposta da IA. Tente de novo."),
                                        ((429, {"espera": 120}, {}), "cota", "O limite do dia no CorrerIA acabou. Tente de novo em 2 min."),
                                        ((401, {}, {}), "central_negou", C.DENIED)):
            self.cr.answer = lambda body, r=response: r
            with self.assertRaises(C.Err) as e:
                C.transcribe(self.file, "k", "app-x", pcm)
            self.assertEqual((e.exception.code, str(e.exception)), (code, text))

    def test_falar_pelo_chatgpt(self):
        """CorrerIA 1.195.0: o "falas" diz quais passam a fala para texto, e o pedido leva a escolhida; sem ele (o CorrerIA de
        antes), só o Gemini."""
        pcm = b"\0\1" * 8000
        central(self.file, self.cr.url)
        with_speech(self.file)
        self.assertEqual((C.speech(self.file), C.speech(self.file, C.CHATGPT)), ("Gemini (pelo CorrerIA)", ""), "o CorrerIA de antes")
        with_speeches(self.file, "correria.chatgpt", route="/x?y=1")
        self.assertEqual((C.speech(self.file), C.speech(self.file, C.CHATGPT)), ("Gemini (pelo CorrerIA)", ""), "uma rota estranha não vale")
        with self.assertRaises(C.Err) as e:
            C.transcribe(self.file, "k", "app-x", pcm, C.CHATGPT)
        self.assertEqual((e.exception.code, str(e.exception)), ("gone", C.has_left("correria.chatgpt")))
        with_speeches(self.file, "correria.gemini", "correria.chatgpt", "correria.claude")
        self.assertEqual([(i, f["nome"], f["escolhe"]) for i, f in C.read(self.file)["falas"].items()],
                         [("correria.gemini", "Gemini (pelo CorrerIA)", True), ("correria.chatgpt", "Chatgpt (pelo CorrerIA)", True)], "o Claude não ouve")
        self.cr.answer = lambda body: (200, {"texto": " Comprar leite. ", "modelo": "m", "uso": USAGE}, {})
        for ia in C.SPEECHES:
            self.assertEqual(C.transcribe(self.file, "k", "app-x", pcm, ia), {"texto": "Comprar leite.", "modelo": "m", "uso": USAGE})
            route, _, body = self.cr.requests[-1]
            self.assertEqual((route, body["ia"], base64.b64decode(body["audio"])), ("/api/central/transcrever", ia, pcm))
        for response, text in (((503, {}, {}), "O ChatGPT pelo CorrerIA não respondeu. Tente de novo."),
                                ((200, {"outro": 1}, {}), "Não deu para ler a resposta da IA. Tente de novo.")):
            self.cr.answer = lambda body, r=response: r
            with self.assertRaises(C.Err) as e:
                C.transcribe(self.file, "k", "app-x", pcm, C.CHATGPT)
            self.assertEqual(str(e.exception), text)
        with_speeches(self.file, "correria.chatgpt")
        self.assertEqual((C.speech(self.file), C.speech(self.file, C.CHATGPT)), ("", "Chatgpt (pelo CorrerIA)"), "só com a chave da OpenAI")

    def test_o_arquivo_fica_ao_lado_da_pasta_do_app(self):
        self.assertEqual(C.file("/share/odisseia"), os.path.join("/share", "correria", "central.json"))
        self.assertEqual(C.file("/share/odisseia/"), os.path.join("/share", "correria", "central.json"))
        self.assertEqual(S.HUB_FILE, os.path.join(os.path.dirname(S.SHARE_DIR.rstrip("/\\")), "correria", "central.json"))

    def test_ler_o_central_json(self):
        self.assertIsNone(C.read(self.file), "sem o arquivo: o CorrerIA sem chave nenhuma")
        self.assertIsNone(C.read(None))
        os.makedirs(os.path.dirname(self.file), exist_ok=True)
        for bad in ("{", "[]", "3"):
            with open(self.file, "w") as f:
                f.write(bad)
            self.assertIsNone(C.read(self.file), bad)
        central(self.file, "http://correria:8099/", "http://10.0.0.5:8099")
        self.assertEqual(C.read(self.file), {"pedido_mb": 20, "url": "http://correria:8099", "ip_url": "http://10.0.0.5:8099", "rota": "/api/central/gerar",
                                           "ia": [{"id": "correria.claude", "nome": "Claude (pelo CorrerIA)", "modelo": "modelo-claude"},
                                                  {"id": "correria.gemini", "nome": "Gemini (pelo CorrerIA)", "modelo": "modelo-gemini"}], "falas": {}})
        with open(self.file, "w") as f:  # só os dois ids, sem repetir; o nome de reserva
            json.dump({"url": "http://x:1", "gerar": {"rota": "/g"}, "ia": [{"id": "correria.gemini", "nome": "  Gemini   lá "}, {"id": "correria.gemini"},
                                                                          {"id": "ai_task.outra"}, "x", {"id": "correria.claude", "nome": " ", "modelo": 3}]}, f)
        self.assertEqual(C.read(self.file)["ia"], [{"id": "correria.gemini", "nome": "Gemini lá", "modelo": ""},
                                                 {"id": "correria.claude", "nome": "Claude pelo CorrerIA", "modelo": ""}])
        for c in ({"url": "http://x:1", "ia": [{"id": "correria.claude"}]}, {"url": "ftp://x", "gerar": {"rota": "/g"}, "ia": [{"id": "correria.claude"}]},
                  {"url": "http://x:1", "gerar": {"rota": "/g?x=1"}, "ia": [{"id": "correria.claude"}]}, {"url": "http://x:1", "gerar": {"rota": "/g"}, "ia": {}}):
            with open(self.file, "w") as f:
                json.dump(c, f)
            self.assertEqual(C.options(self.file), [], c)

    def test_opcoes_e_espera(self):
        self.assertEqual(C.options(None), [], "a opção CorrerIA desligada no app")
        central(self.file, self.cr.url, ia=("correria.gemini",))
        self.assertEqual(C.options(self.file), [{"id": "correria.gemini", "nome": "Gemini (pelo CorrerIA)", "imagens": True, "central": True, "modelo": "modelo-gemini"}])
        self.assertFalse(C.is_central("ai_task.claude") or C.is_central(None) or C.is_central(["correria.claude"]))
        for sec, txt in ((45, "45 s"), (60, "1 min"), (700, "12 min"), (3600, "1 h"), (12000, "3 h 20 min"), (0, ""), (None, ""), ("depois", ""), (float("nan"), "")):
            self.assertEqual(C.wait_text(sec), txt, sec)

    def test_o_corpo_os_cabecalhos_e_os_anexos(self):
        central(self.file, self.cr.url)
        r = self.generate("correria.gemini", {"task_name": "OdisseIA", "instructions": "Leia.", "structure": {"n": {"selector": {"number": {}}}}, "entity_id": "x"},
                       [(JPG, "image/jpeg"), ("data:image/png;base64," + base64.b64encode(JPG).decode(), "image/png", "  capa   nova.png ")])
        self.assertEqual(r, {"data": "lido", "ia": "correria.gemini", "modelo": "modelo-x", "uso": USAGE})
        full_path, hdr, body = self.cr.requests[-1]
        self.assertEqual((full_path, hdr["Authorization"], hdr["X-App"], hdr["Content-Type"]),
                         ("/api/central/gerar", "Bearer chave-de-teste-1234", "odisseia", "application/json"))
        self.assertEqual(body["anexos"], [{"nome": "arquivo-1.jpg", "tipo": "image/jpeg", "base64": base64.b64encode(JPG).decode()},
                                           {"nome": "capa nova.png", "tipo": "image/png", "base64": base64.b64encode(JPG).decode()}])
        self.assertNotIn("entity_id", body)
        self.assertEqual(C.attachments([(b"x", None)])[0]["tipo"], "image/jpeg", "sem o tipo: foto")
        self.assertEqual(len(C.attachments([(JPG, "image/jpeg")] * 60)), 60, "não há um máximo de arquivos")
        for files in ([(b"GIF", "image/bmp")], [("A" * (28 * 1024 * 1024), "image/jpeg")]):
            self.assertEqual(self.error(self.cr.answer, files=files), ("invalid_format", C.limit_text(20)))
        self.assertEqual(len(self.cr.requests), 1, "nada mais foi")
        self.cr.answer = lambda c: (200, {"data": "texto", "uso": {"entrada": "x", "saida": -3, "custo_usd": "0.5"}}, {})
        self.assertEqual(self.generate(), {"data": "texto", "ia": "correria.claude", "modelo": "", "uso": {"entrada": 0, "saida": 0, "custo_usd": 0.5}})
        # O mês da tabela de preços do CorrerIA passa quando vale
        for pd, awaited in (("2026-11", {"precos_de": "2026-11"}), ("2026-13", {}), ("novembro", {}), (202611, {})):
            self.cr.answer = lambda c, pd=pd: (200, {"data": "texto", "uso": {"custo_usd": 0.5, "precos_de": pd}}, {})
            self.assertEqual(self.generate()["uso"], dict({"entrada": 0, "saida": 0, "custo_usd": 0.5}, **awaited), pd)
        self.assertFalse(any("chave-de-teste" in x for x in self.logs), "o log nunca tem a chave")

    def test_url_ip_url_e_o_tempo(self):
        central(self.file, f"http://127.0.0.1:{support.free_port()}", self.cr.url)
        self.assertEqual(self.generate()["data"], "lido", "o url não atende: vai pelo ip_url")
        central(self.file, self.cr.url, self.cr.url)
        self.generate()
        self.assertEqual(len(self.cr.requests), 2, "os dois iguais: uma vez só")
        slow = FakeCorreria(lambda c: ("dorme", 1.5))
        self.addCleanup(slow.close)
        central(self.file, slow.url, self.cr.url)
        self.assertEqual(self.error(self.cr.answer, timeout=0.4), ("central_fora", C.OUT_MARK))
        self.assertEqual((len(slow.requests), len(self.cr.requests)), (1, 2), "o CorrerIA pode já estar gerando: não pede de novo")
        self.assertIn("a central não respondeu", self.logs[-1])
        central(self.file, f"http://127.0.0.1:{support.free_port()}", f"http://127.0.0.1:{support.free_port()}")
        self.assertEqual(self.error(self.cr.answer), ("central_fora", C.OUT_MARK), "ninguém atende")

    def test_a_resposta_cortada_nao_pede_de_novo(self):
        """A resposta que se corta no meio: o CorrerIA já gerou, e pelo outro endereço a casa pagava duas vezes. O erro cortado vale
        pelo código."""
        clipped = FakeCorreria(lambda c: (200, b'{"data": {', {"Content-Length": "5000"}))
        self.addCleanup(clipped.close)
        central(self.file, clipped.url, self.cr.url)
        with self.assertRaises(C.Err) as e:
            self.generate()
        self.assertEqual((e.exception.code, str(e.exception)), ("central_fora", "A IA pelo CorrerIA não respondeu. Tente de novo."))
        self.assertEqual((len(clipped.requests), len(self.cr.requests)), (1, 0))
        clipped.answer = lambda c: (403, b'{"erro": "a cha', {"Content-Length": "5000"})
        with self.assertRaises(C.Err) as e:
            self.generate()
        self.assertEqual(e.exception.code, "central_negou")

    def test_cada_erro_e_a_que_saiu(self):
        self.assertEqual(self.error(self.cr.answer), ("gone", LEFT), "sem o arquivo")
        central(self.file, self.cr.url)
        cases = [
            ((429, {"erro": "Limite do dia.", "espera": 12000}, {}), ("cota", "O limite do dia no CorrerIA acabou. Tente de novo em 3 h 20 min.")),
            ((429, {"erro": "Limite do dia."}, {"Retry-After": "45"}), ("cota", "O limite do dia no CorrerIA acabou. Tente de novo em 45 s.")),
            ((429, b"", {}), ("cota", "O limite do dia no CorrerIA acabou. Tente de novo mais tarde.")),
            ((401, {"erro": "A chave não confere."}, {}), ("central_negou", C.DENIED)),
            ((403, {"erro": "Os apps não podem usar as chaves."}, {}), ("central_negou", C.DENIED)),
            ((400, {"erro": "Anexo  grande demais."}, {}), ("central_recusou", "O CorrerIA recusou o pedido: Anexo grande demais.")),
            ((400, {}, {}), ("central_recusou", "O CorrerIA recusou o pedido.")),
            ((502, {"erro": "O provedor recusou."}, {}), ("central_fora", C.OUT_MARK)),
            ((500, b"<html>", {}), ("central_fora", C.OUT_MARK)),
            ((200, {"texto": "sem data"}, {}), ("formato", C.FORMAT)),
            ((200, b"nada de JSON", {}), ("formato", C.FORMAT)),
        ]
        for resp, awaited in cases:
            self.assertEqual(self.error(lambda c, r=resp: r), awaited, resp)
        # O erro passageiro termina com «Tente de novo.»
        self.assertEqual((C.OUT_MARK, C.FORMAT), ("A IA pelo CorrerIA não respondeu. Tente de novo.",
                                               "Não deu para ler a resposta da IA. Tente de novo."))
        self.assertIn("respondeu 400 (Anexo grande demais)", "\n".join(self.logs), "o log diz o status e o erro do CorrerIA")
        central(self.file, self.cr.url, ia=("correria.gemini",))
        self.assertEqual(self.error(self.cr.answer), ("gone", LEFT), "o arquivo sem ela")
        with self.assertRaises(C.Err) as e:
            C.generate(None, "correria.gemini", "k", "odisseia", {})
        self.assertEqual(str(e.exception), LEFT.replace("Claude", "Gemini"), "a opção CorrerIA desligada no app")


# ---------------------------------------------------------------------------------------------------------------
class WithCorreria(unittest.TestCase):
    """O server.py de verdade com o CorrerIA de mentira (a IA simulada faz as vezes só da tarefa de IA do Home Assistant)."""

    def setUp(self):
        support.clear()
        support.pin_today(self)
        self.base = support.Server.do_upload()
        S.store_key(support.KEY)
        self.cr = FakeCorreria()
        self.addCleanup(self.cr.close)
        central(S.HUB_FILE, self.cr.url)
        self.addCleanup(lambda: os.path.exists(S.HUB_FILE) and os.remove(S.HUB_FILE))
        # a Memória da IA lida fica guardada 30 s (ai_memory.py): a frase deste teste não aparece no próximo
        self.addCleanup(S.ai_memory._STORED.clear)

    def ask_for(self, method, route, body=None):
        return support.ask_for(self.base, method, route, body)

    def adjust(self, **aj):
        st, r = self.ask_for("POST", "/api/ajustes", aj)
        self.assertEqual(st, 200, r)
        return r

    def speak(self, text, **more):
        st, r = self.ask_for("POST", "/api/conversa", dict({"texto": text}, **more))
        self.assertEqual(st, 200, r)
        return r["mensagens"][-1]["texto"]

    def ids(self, i=None):
        return [e["id"] for e in (i or self.ask_for("GET", "/api/ia")[1])["entidades"]]


class TestOnServer(WithCorreria):
    def test_as_caixas_com_e_sem_o_central_json_e_a_opcao(self):
        self.assertEqual(self.ids(), ["ai_task.simulada"], "sem a opção CorrerIA: só as do Home Assistant")
        self.adjust(correria=True)
        i = self.ask_for("GET", "/api/ia")[1]
        self.assertEqual(i["entidades"][1:], [{"id": "correria.claude", "nome": "Claude pelo CorrerIA", "imagens": True, "central": True, "modelo": "modelo-claude"},
                                              {"id": "correria.gemini", "nome": "Gemini pelo CorrerIA", "imagens": True, "central": True, "modelo": "modelo-gemini"}],
                         "o nome é o de todos os apps, curto para a caixa do celular")
        self.assertNotIn("chave", json.dumps(i), "nenhuma chave vai para a tela")
        os.remove(S.HUB_FILE)
        self.assertEqual(self.ids(), ["ai_task.simulada"], "sem o central.json (o CorrerIA sem chave nenhuma)")

    def test_a_ia_de_cada_uso_aceita_o_correria(self):
        # A de pesquisar também (antes, só a de conversar e a de ler fotos)
        self.adjust(ia_conversa="correria.claude", ia_fotos="correria.gemini", ia_pesquisa="correria.claude")
        a = S.read()["ajustes"]
        self.assertEqual((a["ia_conversa"], a["ia_fotos"], a["ia_pesquisa"]), ("correria.claude", "correria.gemini", "correria.claude"))
        for k, v in (("ia_pesquisa", "correria.outro"), ("ia_conversa", "correria.outro"), ("ia_fotos", "correria.")):
            st, _r = self.ask_for("POST", "/api/ajustes", {k: v})
            self.assertEqual(st, 400, (k, v))
        for k in ("ia_conversa", "ia_pesquisa"):
            self.assertIn("o Claude, o Gemini ou o ChatGPT pelo CorrerIA", self.ask_for("POST", "/api/ajustes", {k: "x"})[1]["erro"])
        # o arquivo com um valor que não vale (à mão): volta para vazia; o do CorrerIA fica
        d = S.read()
        d["ajustes"].update(ia_pesquisa="correria.gemini", ia_fotos="correria.outro")
        a = S.R.clear_data(d)["ajustes"]
        self.assertEqual((a["ia_pesquisa"], a["ia_fotos"]), ("correria.gemini", ""))

    def test_a_conversa_pelo_claude(self):
        self.adjust(correria=True, ia_conversa="correria.claude")
        self.ask_for("POST", "/api/memoria-ia", {"acao": "nova", "texto": "Sexta é dia de filme"})
        with mock.patch.object(S, "ha_post", side_effect=AssertionError("nunca o Home Assistant")):
            self.assertEqual(self.speak("Oi"), "Oi, Ana!")
        full_path, hdr, body = self.cr.requests[-1]
        self.assertEqual((full_path, hdr["Authorization"], hdr["X-App"]), ("/api/central/gerar", "Bearer " + S.CORRERIA.key(), "odisseia"),
                         "a chave do correria.json daqui")
        self.assertEqual((body["ia"], body["task_name"]), ("correria.claude", "OdisseIA: Conversa por chat"), "0.68.1: o nome do Uso da IA")
        self.assertTrue(body["instructions"].startswith(S.AI_MATERIAL_ONLY + "\n\n" + S.ai_memory.to_the_ai(S.MEMORY_FILE)),
                        "a guarda na frente e logo depois a Memória da IA")
        self.assertNotIn("anexos", body)
        i = self.ask_for("GET", "/api/ia")[1]
        self.assertEqual((i["pronta"], i["saiu"]), (True, ""))
        # o Uso da IA: os tokens de verdade e o custo
        u = self.ask_for("GET", "/api/uso")[1]
        self.assertEqual((u["ultimas"][0]["ia"], u["ultimas"][0]["tokens"], u["ultimas"][0]["custo_usd"]), ("correria.claude", 1500, 0.0042))
        self.assertEqual((u["hoje"]["tokens"], u["hoje"]["custo_usd"], u["semana"]["custo_usd"], u["mes"]["custo_usd"]), (1500, 0.0042, 0.0042, 0.0042))

    def test_fotos_pelo_gemini_em_base64_sem_a_pasta_media(self):
        self.adjust(correria=True, ia_fotos="correria.gemini")
        photo = base64.b64encode(JPG).decode()
        with mock.patch.object(S, "MEDIA_ROOT", os.path.join(support.FOLDER, "sem-media")), \
                mock.patch.object(S, "ha_post", side_effect=AssertionError("nunca o Home Assistant")):
            self.assertEqual(self.speak("o que é isto?", anexos=[{"tipo": "image/jpeg", "b64": photo}, {"tipo": "image/png", "b64": photo}]), "Oi, Ana!")
            body = self.cr.requests[-1][2]
            self.assertEqual((body["ia"], [(a["nome"], a["tipo"]) for a in body["anexos"]]),
                             ("correria.gemini", [("arquivo-1.jpg", "image/jpeg"), ("arquivo-2.png", "image/png")]))
            self.assertEqual(base64.b64decode(body["anexos"][0]["base64"]), JPG)
            # as que passam do tamanho de um pedido não vão (o texto diz), e nada é pedido
            n = len(self.cr.requests)
            with mock.patch.object(C, "REQUEST_MB", 0):
                self.assertEqual(self.speak("e estas?", anexos=[{"tipo": "image/jpeg", "b64": photo}] * 2), C.limit_text(0))
            self.assertEqual(len(self.cr.requests), n)
        self.assertEqual(self.ask_for("GET", "/api/uso")[1]["hoje"]["tipos"], {"foto": 2})

    def test_a_escolhida_que_saiu_nunca_vira_outra(self):
        self.adjust(correria=True, ia_conversa="correria.claude")
        os.remove(S.HUB_FILE)  # a chave saiu do CorrerIA
        i = self.ask_for("GET", "/api/ia?novo=1")[1]
        self.assertEqual((i["pronta"], i["motivo"], i["saiu"], i["conversa"]), (False, LEFT, LEFT, "correria.claude"), "fica escolhida, sem IA")
        with mock.patch.object(S, "ha_post", side_effect=AssertionError("nunca outra no lugar")):
            self.assertEqual(self.speak("Oi"), LEFT)
        central(S.HUB_FILE, self.cr.url)
        self.adjust(correria=False)  # a opção CorrerIA desligada aqui: o mesmo
        with self.assertRaises(IA.AiError) as e:
            S.ai_call("conversa", "Oi")
        self.assertEqual((str(e.exception), e.exception.status), (LEFT, 409))
        self.assertEqual(self.cr.requests, [], "nada foi ao CorrerIA")
        # a de fotos que saiu, com a de conversar do Home Assistant: a IA segue pronta e o cartão diz qual saiu
        self.adjust(correria=True, ia_conversa="", ia_fotos="correria.gemini")
        central(S.HUB_FILE, self.cr.url, ia=("correria.claude",))
        i = self.ask_for("GET", "/api/ia")[1]
        self.assertEqual((i["pronta"], i["saiu"]), (True, LEFT.replace("Claude", "Gemini")))

    def test_fora_do_home_assistant_so_o_correria(self):
        self.adjust(correria=True)
        with mock.patch.object(S, "IA_MOCK", False), mock.patch.object(S, "TOKEN", ""):
            i = S.ia_info(True)
            self.assertEqual((self.ids(i), i["pronta"], i["motivo"]), (["correria.claude", "correria.gemini"], False, "Fora do Home Assistant não há IA."))
            self.adjust(ia_conversa="correria.gemini")
            self.assertTrue(S.ia_info()["pronta"], "o Gemini pelo CorrerIA não precisa do Home Assistant")
            with mock.patch.object(S, "ai_entities", side_effect=OSError("sem rede")):
                i = S.ia_info()
            self.assertEqual((self.ids(i), i["pronta"]), (["correria.claude", "correria.gemini"], True), "o Home Assistant que falha não tira o CorrerIA")

    def test_cada_erro_com_o_status_e_o_uso(self):
        self.adjust(correria=True, ia_conversa="correria.claude")
        for resp, status, text in (((429, {"erro": "Limite.", "espera": 12000}, {}), 429, "O limite do dia no CorrerIA acabou. Tente de novo em 3 h 20 min."),
                                    ((401, {"erro": "não"}, {}), 502, C.DENIED), ((503, {}, {}), 502, C.OUT_MARK), ((200, {"data": None}, {}), 502, S.AI_DOWN)):
            self.cr.answer = lambda c, r=resp: r
            with self.assertRaises(IA.AiError) as e:
                S.ai_call("conversa", "Oi")
            self.assertEqual((getattr(e.exception, "status", 502), str(e.exception)), (status, text))
        with self.assertRaises(IA.AiError) as e:
            S.ai_call("foto", "Veja", "fotos", [(JPG, "image/bmp")])
        self.assertEqual(e.exception.status, 400)
        u = self.ask_for("GET", "/api/uso")[1]["hoje"]
        self.assertEqual((u["chamadas"], u["cota"], u["erros"]), (5, 1, 4), "o limite do dia de lá conta como sem cota")
        self.assertEqual(self.ask_for("GET", "/api/uso")[1]["ultimas"][-1]["resultado"], "cota")
        self.assertNotIn("custo_usd", self.ask_for("GET", "/api/uso")[1]["ultimas"][0], "com erro, sem custo")

    def test_a_de_pesquisar_nunca_e_a_do_correria(self):
        self.adjust(correria=True, ia_conversa="correria.claude", tipos={"jogo": True}, novidades=True)
        text = "O Claude pelo CorrerIA não pesquisa na internet: escolha a IA Para pesquisar na internet em Configurações › Integrações › IA."
        with self.assertRaises(IA.AiError) as e:
            S.ai_entity(S.read(), "pesquisa")
        self.assertEqual((str(e.exception), e.exception.status), (text, 409))
        self.assertEqual(S.agent("person.ana").use(IA.RESEARCH, {"pesquisa": "críticas"}), ("A pesquisa na internet não deu certo: " + text, True))
        S.store_igdb(support.IGDB_ID, support.IGDB_SECRET)
        S.add({"tipo": "jogo", "igdb": 703, "situacao": "quero"}, "person.ana")
        game = next(t for t in S.read()["titulos"] if t["tipo"] == "jogo")
        with self.assertRaises(IA.AiError) as e:
            S.news_request(game)
        self.assertEqual(str(e.exception), text, "as Novidades dos jogos também param, com o texto")
        self.assertEqual(self.cr.requests, [], "nada foi ao CorrerIA")
        self.adjust(ia_pesquisa="ai_task.simulada")
        self.assertEqual(S.ai_entity(S.read(), "pesquisa"), "ai_task.simulada")

    def test_pesquisar_pelo_correria_que_pesquisa(self):
        """Com o pesquisar no central.json, a de pesquisar pelo CorrerIA vai com o pesquisar (a busca na web de lá), sem fotos."""
        central(S.HUB_FILE, self.cr.url, do_research=True)
        self.adjust(correria=True, ia_conversa="correria.claude")
        ents = self.ask_for("GET", "/api/ia")[1]["entidades"]
        self.assertTrue(all(e.get("pesquisar") for e in ents if e.get("central")), "as do CorrerIA dizem que pesquisam")
        self.assertEqual(S.ai_entity(S.read(), "pesquisa"), "correria.claude", "a vazia é a de conversar, que agora pesquisa")
        self.cr.answer = lambda c: (200, {"data": "Saiu a temporada nova.", "ia": c["ia"], "modelo": "m", "uso": USAGE}, {})
        self.assertEqual(S.research_internet("a série da Ana"), "Saiu a temporada nova.")
        _path, _hdr, body = self.cr.requests[-1]
        self.assertEqual((body["ia"], body.get("pesquisar"), body.get("arquivos", [])), ("correria.claude", True, []), "com o pesquisar, sem anexos")
        self.assertIn("Pesquisa: a série da Ana", body["instructions"])
        # a conversa não vai com o pesquisar
        self.cr.answer = lambda c: (200, {"data": {"resposta": "Oi, Ana!"}, "ia": c["ia"], "modelo": "m", "uso": USAGE}, {})
        self.speak("Oi")
        self.assertNotIn("pesquisar", self.cr.requests[-1][2])
        # a escolhida para pesquisar, o Gemini: vai a ele
        self.adjust(ia_pesquisa="correria.gemini")
        self.cr.answer = lambda c: (200, {"data": "Achei.", "ia": c["ia"], "modelo": "m", "uso": USAGE}, {})
        S.research_internet("críticas")
        self.assertEqual((self.cr.requests[-1][2]["ia"], self.cr.requests[-1][2]["pesquisar"]), ("correria.gemini", True))
        self.assertEqual(self.ask_for("GET", "/api/ia")[1]["saiu"], "")
        # o CorrerIA que deixou de pesquisar: a escolhida para pesquisar saiu, com o texto, e nada vai para lá
        central(S.HUB_FILE, self.cr.url)
        n = len(self.cr.requests)
        with self.assertRaises(IA.AiError) as e:
            S.research_internet("críticas")
        self.assertEqual(str(e.exception), C.has_left("correria.gemini"))
        self.assertEqual(len(self.cr.requests), n, "nada foi ao CorrerIA")
        self.assertEqual(self.ask_for("GET", "/api/ia")[1]["saiu"], C.has_left("correria.gemini"), "o cartão diz por quê")

    def test_0_82_0_falar_pelo_gemini(self):
        """O Gemini do CorrerIA na fala para texto: mais uma opção da lista, só para quem a escolhe; o áudio vai ao CorrerIA, e
        os tokens e o custo ficam no Uso da IA."""
        pcm = b"\0\1" * 16000
        with_speech(S.HUB_FILE)
        speech = lambda: self.ask_for("GET", "/api/ia")[1]["fala"]  # noqa: E731
        before = [o["id"] for o in speech()["opcoes"]]
        self.assertNotIn("correria.gemini", before, "a opção CorrerIA desligada")
        self.adjust(correria=True)
        self.assertEqual(speech()["opcoes"][len(before):], [{"id": "correria.gemini", "nome": "Gemini pelo CorrerIA", "aviso": speech_privacy.notice("correria.gemini")}], "no fim, com o nome das caixas das IAs")
        self.assertNotEqual(speech()["nome"], "Gemini pelo CorrerIA", "o automático nunca é o Gemini")
        self.assertEqual(self.ask_for("POST", "/api/ajustes", {"fala": "correria.claude"})[0], 400)
        self.adjust(fala="correria.gemini")
        self.assertEqual((speech()["pronta"], speech()["nome"], speech()["escolha_sumiu"]), (True, "Gemini pelo CorrerIA", False))
        self.cr.answer = lambda body: (200, {"texto": "Quais séries estão em andamento?", "uso": USAGE}, {})
        self.assertEqual(self.ask_for("POST", "/api/fala", pcm), (200, {"texto": "Quais séries estão em andamento?"}))
        route, _, body = self.cr.requests[-1]
        self.assertEqual((route, base64.b64decode(body["audio"])), ("/api/central/transcrever", pcm))
        c = self.ask_for("GET", "/api/uso")[1]["ultimas"][0]
        self.assertEqual((c["tipo"], c["ia"], c["tokens"], c["custo_usd"], c["resultado"]), ("voz", "correria.gemini", 1500, 0.0042, "ok"))
        for response, text, end in (((200, {"texto": " ", "uso": USAGE}, {}), "Não entendi o áudio.", "ok"),
                                     ((429, {"espera": 120}, {}), "O limite do dia no CorrerIA acabou. Tente de novo em 2 min.", "cota"),
                                     ((503, {}, {}), "O Gemini pelo CorrerIA não respondeu. Tente de novo.", "erro")):
            self.cr.answer = lambda body, r=response: r
            self.assertEqual(self.ask_for("POST", "/api/fala", pcm), (400, {"erro": text}))
            self.assertEqual(self.ask_for("GET", "/api/uso")[1]["ultimas"][0]["resultado"], end)
        self.adjust(correria=False)
        self.assertEqual((speech()["escolha_sumiu"], [o["id"] for o in speech()["opcoes"]]), (True, before), "a que saiu: o automático, e a tela diz")

    def test_0_104_0_o_chatgpt(self):
        """O ChatGPT do CorrerIA nas caixas das IAs e na fala para texto, com o CorrerIA 1.195.0."""
        central(S.HUB_FILE, self.cr.url, ia=("correria.claude", "correria.gemini", "correria.chatgpt"), do_research=True)
        with_speeches(S.HUB_FILE, "correria.gemini", "correria.chatgpt")
        self.adjust(correria=True, ia_conversa="correria.chatgpt", ia_fotos="correria.chatgpt", ia_pesquisa="correria.chatgpt", fala="correria.chatgpt")
        i = self.ask_for("GET", "/api/ia")[1]
        self.assertEqual([o["nome"] for o in i["entidades"] if o["id"].startswith("correria.")], ["Claude pelo CorrerIA", "Gemini pelo CorrerIA", "ChatGPT pelo CorrerIA"])
        self.assertEqual([o["id"] for o in i["fala"]["opcoes"]][-2:], ["correria.gemini", "correria.chatgpt"])
        self.assertEqual((i["fala"]["pronta"], i["fala"]["nome"], i["fala"]["escolha_sumiu"], i["saiu"]), (True, "ChatGPT pelo CorrerIA", False, ""))
        self.cr.answer = lambda c: (200, {"data": "Achei.", "ia": c["ia"], "modelo": "m", "uso": USAGE}, {})
        S.research_internet("críticas")
        self.assertEqual((self.cr.requests[-1][2]["ia"], self.cr.requests[-1][2]["pesquisar"]), ("correria.chatgpt", True))
        self.cr.answer = lambda body: (200, {"texto": "Quais séries estão em andamento?", "uso": USAGE}, {})
        self.assertEqual(self.ask_for("POST", "/api/fala", b"\0\1" * 16000), (200, {"texto": "Quais séries estão em andamento?"}))
        self.assertEqual(self.cr.requests[-1][2]["ia"], "correria.chatgpt")
        c = self.ask_for("GET", "/api/uso")[1]["ultimas"][0]
        self.assertEqual((c["tipo"], c["ia"], c["tokens"], c["custo_usd"], c["resultado"]), ("voz", "correria.chatgpt", 1500, 0.0042, "ok"))

    def test_a_simulada_e_so_a_do_home_assistant(self):
        self.assertTrue(S.simulated())
        self.adjust(correria=True, ia_fotos="correria.gemini")
        self.assertEqual((S.simulated(False), S.simulated(True)), (True, False))
        self.adjust(ia_conversa="correria.claude", ia_fotos="")
        self.assertEqual((S.simulated(False), S.simulated(True)), (False, False))
        with mock.patch.object(S, "IA_MOCK", False):
            self.assertFalse(S.simulated())


class TestUsageAI(unittest.TestCase):
    """O Uso da IA (o usage_estimate.py é igual no CorrerIA: o acerto do CorrerIA fica no AiUsage do server.py)."""

    def setUp(self):
        self.u = S.AiUsage(os.path.join(folder(self), "uso_ia.json"))

    def test_0_60_2_o_mes_da_tabela_de_precos(self):
        # O mês da tabela de preços do último dia deste mês que trouxe um
        self.u.record("conversa", 0, 0, 1.0, None, datetime(2026, 11, 2, 9, 0), ia="correria.claude", usage=dict(USAGE, precos_de="2026-10"))
        self.u.record("conversa", 0, 0, 1.0, None, datetime(2026, 11, 20, 9, 0), ia="correria.claude", usage=dict(USAGE, precos_de="2026-11"))
        self.u.record("conversa", 0, 0, 1.0, None, datetime(2026, 11, 5, 9, 0), ia="correria.claude", usage=USAGE)
        self.assertEqual(self.u.summary(date(2026, 11, 24))["mes"]["precos_de"], "2026-11")
        self.assertNotIn("precos_de", self.u.summary(date(2026, 12, 1))["mes"], "o de novembro não vale em dezembro")

    def test_os_tokens_de_verdade_o_custo_e_a_cota(self):
        now = datetime(2026, 11, 24, 10, 0)
        self.u.record("conversa", 4000, 400, 1.0, None, now, ia="ai_task.x")
        self.u.record("conversa", 4000, 400, 2.0, None, now, ia="correria.claude", usage=USAGE)
        self.u.record("conversa", 400, 0, 0.5, "O limite do dia no CorrerIA acabou. Tente de novo em 3 h.", now, ia="correria.claude", quota=True)
        self.u.record("conversa", 4000, 400, 2.0, None, datetime(2026, 11, 1, 9, 0), ia="correria.gemini", usage={"entrada": 10, "saida": 5, "custo_usd": 0.5})
        self.u.record("conversa", 4000, 400, 2.0, None, datetime(2026, 10, 31, 9, 0), ia="correria.gemini", usage={"entrada": 10, "saida": 0})
        r = self.u.summary(date(2026, 11, 24))
        self.assertEqual((r["hoje"]["chamadas"], r["hoje"]["tokens"], r["hoje"]["cota"], r["hoje"]["erros"]), (3, 1100 + 1500 + 100, 1, 0))
        self.assertEqual((r["hoje"]["custo_usd"], r["semana"]["custo_usd"], r["mes"]["custo_usd"]), (0.0042, 0.0042, 0.5042))
        # O custo e os tokens de cada tipo no mês, para a lista do Uso da IA (outubro e os sem custo não entram)
        self.assertEqual(r["mes"]["custo_tipos"], {"conversa": {"usd": 0.5042, "tokens": 1515}})
        self.assertEqual(self.u.summary(date(2026, 12, 1))["mes"]["custo_tipos"], {})
        self.assertNotIn("precos_de", r["mes"], "0.60.2: sem o mês da tabela de preços, a nota fica sem ele")
        last = self.u.read()["ultimas"]
        self.assertEqual([(x["tokens"], x.get("custo_usd"), x["resultado"]) for x in last],
                         [(10, None, "ok"), (15, 0.5, "ok"), (100, None, "cota"), (1500, 0.0042, "ok"), (1100, None, "ok")])


class TestSinglePath(unittest.TestCase):
    def test_o_caminho_unico(self):
        """Toda chamada à IA passa pelo ia_chamar: um lugar só (o _ia_pedir, que só ele chama) pede o ai_task.generate_data,
        monta os anexos da pasta media e pede à central do CorrerIA."""
        app = os.path.dirname(S.__file__)
        for name in sorted(os.path.relpath(a, app).replace(os.sep, "/") for a in glob.glob(os.path.join(app, "**", "*.py"), recursive=True)):
            if name not in ("ai/requests_odisseia.py", "shared/central_ai.py"):
                with open(os.path.join(app, name), encoding="utf-8") as f:
                    tree = ast.parse(f.read())
                texts = [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str) and "/services/ai_task/" in n.value]
                self.assertEqual(texts, [], name)
        with open(os.path.join(app, "ai", "requests_odisseia.py"), encoding="utf-8") as f:
            tree = ast.parse(f.read())
        where = {}
        docs = {id(f.body[0].value) for f in ast.walk(tree) if isinstance(f, ast.FunctionDef) and ast.get_docstring(f)}
        for fn in (n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)):
            for n in ast.walk(fn):
                if isinstance(n, ast.Constant) and id(n) not in docs and isinstance(n.value, str) and ("generate_data" in n.value or "media-source://" in n.value):
                    where.setdefault(fn.name, []).append(n.value[:30])
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in ("generate", "_ai_ask") or \
                        isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "_ai_ask":
                    where.setdefault(fn.name, []).append(ast.unparse(n.func))
        self.assertEqual({k: sorted(v) for k, v in where.items()},
                         {"_ai_ask": ["/services/ai_task/generate_dat", "central_ai.generate", "media-source://media_source/lo"], "ai_call": ["_ai_ask"]},
                         "um lugar só")


if __name__ == "__main__":
    unittest.main()
