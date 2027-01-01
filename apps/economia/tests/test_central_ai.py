"""O Claude e o Gemini do CorrerIA nas caixas de seleção das IAs (central_ai.py, igual ao do GerencIA, e o caminho único do server.py), contra um
CorrerIA de mentira em 127.0.0.1:0 (sem rede): o central.json, as caixas com e sem ele e sem a opção CorrerIA, o corpo e os cabeçalhos, o url e
depois o ip_url, cada erro, os anexos (a foto da lista, o encarte, a nota, a Conversa), a de pesquisar pelo CorrerIA só quando ele pesquisa, a
escolhida que saiu (nunca outra no lugar) e o Uso da IA. Dados inventados."""
import base64
import json
import os
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from support import APP, Scenario, free_port
import facade
from fake_ha import state

import sys
if APP not in sys.path:
    sys.path.insert(0, APP)
from shared import central_ai as C  # noqa: E402

JPG = b"\xff\xd8\xff\xe0" + b"\1" * 300 + b"\xff\xd9"
B64 = "data:image/jpeg;base64," + base64.b64encode(JPG).decode()
USAGE = {"entrada": 1200, "saida": 300, "custo_usd": 0.0042}
LEFT = "O Claude pelo CorrerIA não está mais disponível. Ligue em Mais › Configurações › Integrações › CorrerIA e confira as Chaves para os módulos no CorrerIA."


REFUSALS = """
import json, sys, time, types
sys.path[:0] = [sys.argv[1]]
import server  # o programa inteiro, pelos imports em círculo
from ai import central, openrouter as O, provider_apis as P
body = lambda m, **k: json.dumps({"error": {"message": m, **k}}).encode()
def gemini(reason):
    P.gemini_generate = lambda *a, **k: {"candidates": [{"finishReason": reason}]}
    try:
        P.generate_gemini("k", "m", "Oi")
    except P.ProviderError as e:
        return e
cases = [("a foto que a OpenAI não lê", P.openai_error(400, body("You uploaded an unsupported image.", code="invalid_image_format"), 0, "/responses"), True),
         ("a foto que o Google não lê", P.google_error(400, body("Unable to process input image.")), True), ("o filtro do Gemini", gemini("SAFETY"), True),
         ("a resposta cortada do Gemini", gemini("MAX_TOKENS"), False), ("a foto que o OpenRouter não aceita", O.error_from(400, body("Could not process image")), True),
         ("a IA que não lê fotos", O.error_from(404, body("No endpoints found that support image input")), True),
         ("o modelo que saiu", P.openai_error(404, body("The model does not exist"), 0, "/responses"), False),
         ("a chave errada da OpenAI", P.openai_error(401, body("bad key"), 0, "/responses"), False), ("a chave errada do Google", P.google_error(403, body("denied")), False),
         ("a IA fora do ar", P.openai_error(500, body("oops"), 0, "/responses"), False)]
hub, out = types.SimpleNamespace(_reserve_slot=lambda *a: None, now=time.time, record=lambda *a: None), []
for name, error, refused in cases:
    def make():
        raise error
    try:
        central.Central._call(hub, "economia", "gerar", "m", 1, "gerar", {}, make)
    except central.Refusal as r:
        out.append([name, r.status, r.body, refused])
print("JSON" + json.dumps(out))
"""


def correria_refusals():
    """[(o caso, o status, o corpo, a IA recusou o pedido?)]: o que a central do CorrerIA responde, com o código dele na pasta ao lado."""
    app = os.path.join(os.path.dirname(APP), "..", "correria", "app")
    with tempfile.TemporaryDirectory() as folder:
        env = {**{k: v for k, v in os.environ.items() if not k.startswith("OFERTAS_")}, "CORRERIA_DATA": folder, "PYTHONIOENCODING": "utf-8"}
        r = subprocess.run([sys.executable, "-W", "ignore", "-c", REFUSALS, app], capture_output=True, text=True, encoding="utf-8", timeout=60, env=env)
    row = next((x for x in r.stdout.splitlines() if x.startswith("JSON")), None)
    assert row, r.stdout + r.stderr
    return json.loads(row[4:])


class FakeCorreria:
    """O CorrerIA de mentira: responder(corpo) -> (status, json ou bytes, cabeçalhos) ou ("dorme", segundos); guarda os
    pedidos (caminho, cabeçalhos, corpo) em .pedidos."""

    def __init__(self, answer=None):
        self.answer = answer or (lambda body: (200, {"data": '{"itens": []}', "ia": body["ia"], "modelo": "modelo-x", "uso": USAGE}, {}))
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
        threading.Thread(target=self.srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()


def central(file, url, ip_url=None, ia=("correria.claude", "correria.gemini"), route="/api/central/gerar", do_research=False, **extra):
    os.makedirs(os.path.dirname(file), exist_ok=True)
    names = {"correria.claude": "Claude (pelo CorrerIA)", "correria.gemini": "Gemini (pelo CorrerIA)"}
    c = {"versao": 1, "url": url, "ip_url": ip_url, "gerar": dict({"rota": route}, **({"pesquisar": True} if do_research else {})),
         "ia": [{"id": i, "nome": names.get(i, i), "modelo": "modelo-" + i[9:]} for i in ia], **extra}
    with open(file, "w", encoding="utf-8") as f:
        json.dump(c, f)
    return file


# ---------------------------------------------------------------------------------------------------------------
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


class Module(unittest.TestCase):
    """central_ai.py sozinho: igual nos apps em Python (como o lib/correria.js dos apps em Node)."""

    def setUp(self):
        folder = tempfile.mkdtemp(prefix="economia-teste-")
        self.addCleanup(shutil.rmtree, folder, True)
        self.file = os.path.join(folder, "correria", "central.json")
        self.cr = FakeCorreria()
        self.addCleanup(self.cr.close)
        self.logs = []

    def generate(self, ia="correria.claude", request=None, files=(), timeout=5):
        return C.generate(self.file, ia, "chave-de-teste-1234", "economia", request or {"task_name": "t", "instructions": "i"}, files,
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
        self.assertEqual(C.file("/share/economia"), os.path.join("/share", "correria", "central.json"))
        self.assertEqual(C.file("/share/economia/"), os.path.join("/share", "correria", "central.json"))

    def test_ler_o_central_json(self):
        self.assertIsNone(C.read(self.file), "sem o arquivo: o CorrerIA sem chave nenhuma")
        os.makedirs(os.path.dirname(self.file), exist_ok=True)
        for bad in ("{", "[]", "3"):
            with open(self.file, "w") as f:
                f.write(bad)
            self.assertIsNone(C.read(self.file), bad)
        central(self.file, "http://correria:8099/", "http://10.0.0.5:8099")
        self.assertEqual(C.read(self.file), {"pedido_mb": 20, "url": "http://correria:8099", "ip_url": "http://10.0.0.5:8099", "rota": "/api/central/gerar",
                                           "ia": [{"id": "correria.claude", "nome": "Claude (pelo CorrerIA)", "modelo": "modelo-claude"},
                                                  {"id": "correria.gemini", "nome": "Gemini (pelo CorrerIA)", "modelo": "modelo-gemini"}], "falas": {}})
        # só os dois ids, sem repetir; o nome de reserva; sem gerar, sem endereço ou com a rota estranha, nenhuma
        with open(self.file, "w") as f:
            json.dump({"url": "http://x:1", "gerar": {"rota": "/g"}, "ia": [{"id": "correria.gemini", "nome": "  Gemini   lá "}, {"id": "correria.gemini"},
                                                                          {"id": "ai_task.outra"}, "x", {"id": "correria.claude", "nome": " ", "modelo": 3}]}, f)
        self.assertEqual(C.read(self.file)["ia"], [{"id": "correria.gemini", "nome": "Gemini lá", "modelo": ""},
                                                 {"id": "correria.claude", "nome": "Claude pelo CorrerIA", "modelo": ""}])
        for c in ({"url": "http://x:1", "ia": [{"id": "correria.claude"}]}, {"url": "ftp://x", "gerar": {"rota": "/g"}, "ia": [{"id": "correria.claude"}]},
                  {"url": "http://x:1", "gerar": {"rota": "/g?x=1"}, "ia": [{"id": "correria.claude"}]}, {"url": "http://x:1", "gerar": {"rota": "/g"}, "ia": {}}):
            with open(self.file, "w") as f:
                json.dump(c, f)
            self.assertEqual(C.read(self.file)["ia"], [], c)
            self.assertEqual(C.options(self.file), [], c)

    def test_opcoes(self):
        self.assertEqual(C.options(None), [], "a opção CorrerIA desligada no app")
        self.assertEqual(C.options(self.file), [], "sem o arquivo")
        central(self.file, self.cr.url, ia=("correria.gemini",))
        self.assertEqual(C.options(self.file), [{"id": "correria.gemini", "nome": "Gemini (pelo CorrerIA)", "imagens": True, "central": True, "modelo": "modelo-gemini"}])
        d = {"url": "http://x:1", "gerar": {"rota": "/g", "pesquisar": True}, "ia": [{"id": "correria.claude"}, {"id": "correria.openrouter", "imagens": False, "pesquisar": False}]}
        with open(self.file, "w") as f:
            json.dump(d, f)
        self.assertEqual([(x["nome"], x["imagens"], x.get("pesquisar", False)) for x in C.options(self.file)],
                         [("Claude pelo CorrerIA", True, True), ("OpenRouter pelo CorrerIA", False, False)], "o que o CorrerIA diz que aquela não faz")
        self.assertTrue(C.is_central("correria.claude"))
        self.assertFalse(C.is_central("ai_task.claude") or C.is_central(None) or C.is_central(["correria.claude"]))

    def test_espera_texto(self):
        for sec, txt in ((45, "45 s"), (44.2, "45 s"), (60, "1 min"), (700, "12 min"), (3600, "1 h"), (12000, "3 h 20 min"), ("90", "2 min"),
                         (0, ""), (-5, ""), (None, ""), ("depois", ""), (float("inf"), ""), (float("nan"), "")):
            self.assertEqual(C.wait_text(sec), txt, sec)

    def test_o_corpo_e_os_cabecalhos(self):
        central(self.file, self.cr.url)
        structure = {"total": {"selector": {"number": {}}}}
        r = self.generate("correria.gemini", {"task_name": "EconomIA: ler", "instructions": "Leia.", "structure": structure, "entity_id": "ignorado"})
        self.assertEqual(r, {"data": '{"itens": []}', "ia": "correria.gemini", "modelo": "modelo-x", "uso": USAGE})
        full_path, hdr, body = self.cr.requests[-1]
        self.assertEqual(full_path, "/api/central/gerar")
        self.assertEqual((hdr["Authorization"], hdr["X-App"], hdr["Content-Type"]), ("Bearer chave-de-teste-1234", "economia", "application/json"))
        self.assertEqual(body, {"ia": "correria.gemini", "task_name": "EconomIA: ler", "instructions": "Leia.", "structure": structure},
                         "o mesmo pedido do ai_task.generate_data, sem o entity_id e sem anexos")
        self.assertFalse(any("chave-de-teste" in x for x in self.logs), "o log nunca tem a chave")
        self.cr.answer = lambda c: (200, {"data": "texto", "uso": {"entrada": "x", "saida": -3, "custo_usd": "0.5"}}, {})
        self.assertEqual(self.generate(), {"data": "texto", "ia": "correria.claude", "modelo": "", "uso": {"entrada": 0, "saida": 0, "custo_usd": 0.5}})
        # O mês da tabela de preços do CorrerIA 1.141.0 passa quando vale
        for pd, awaited in (("2026-11", {"precos_de": "2026-11"}), ("2026-13", {}), ("novembro", {}), (202611, {})):
            self.cr.answer = lambda c, pd=pd: (200, {"data": "texto", "uso": {"custo_usd": 0.5, "precos_de": pd}}, {})
            self.assertEqual(self.generate()["uso"], dict({"entrada": 0, "saida": 0, "custo_usd": 0.5}, **awaited), pd)

    def test_os_anexos_em_base64(self):
        central(self.file, self.cr.url)
        pdf = b"%PDF-1.4 encarte"
        self.generate(files=[(JPG, "image/jpeg"), (pdf, "application/pdf", "  encarte   dez.pdf "), (B64, "image/png")])
        self.assertEqual(self.cr.requests[-1][2]["anexos"], [
            {"nome": "arquivo-1.jpg", "tipo": "image/jpeg", "base64": base64.b64encode(JPG).decode()},
            {"nome": "encarte dez.pdf", "tipo": "application/pdf", "base64": base64.b64encode(pdf).decode()},
            {"nome": "arquivo-3.png", "tipo": "image/png", "base64": base64.b64encode(JPG).decode()}])
        n = len(self.cr.requests)
        self.assertEqual(len(C.attachments([(JPG, "image/jpeg")] * 60)), 60)
        self.assertEqual(len(C.attachments([("A" * (28 * 1024 * 1024), "image/jpeg")], 100)), 1, "o tamanho é o que o CorrerIA diz")
        for files in ([(b"GIF", "image/bmp")], [("A" * (28 * 1024 * 1024), "image/jpeg")]):
            with self.assertRaises(C.Err) as e:
                self.generate(files=files)
            self.assertEqual((e.exception.code, str(e.exception)), ("invalid_format", "Pelo CorrerIA vão fotos e PDFs, até 20 MB ao todo de cada vez."))
        self.assertEqual(len(self.cr.requests), n, "nada vai")
        self.assertEqual(C.attachments([(b"x", None)])[0]["tipo"], "image/jpeg", "sem o tipo: foto")

    def test_url_e_depois_o_ip_url(self):
        central(self.file, f"http://127.0.0.1:{free_port()}", self.cr.url)
        self.assertEqual(self.generate()["data"], '{"itens": []}', "o url não atende: vai pelo ip_url")
        self.assertEqual(len(self.cr.requests), 1)
        central(self.file, self.cr.url, self.cr.url)
        self.generate()
        self.assertEqual(len(self.cr.requests), 2, "os dois iguais: uma vez só")
        central(self.file, "", self.cr.url)
        self.generate()
        self.assertEqual(len(self.cr.requests), 3, "só o ip_url")

    def test_tempo_esgotado_nao_tenta_o_ip_url(self):
        slow = FakeCorreria(lambda c: ("dorme", 1.5))
        self.addCleanup(slow.close)
        central(self.file, slow.url, self.cr.url)
        with self.assertRaises(C.Err) as e:
            self.generate(timeout=0.4)
        self.assertEqual((e.exception.code, str(e.exception)), ("central_fora", "A IA pelo CorrerIA não respondeu. Tente de novo."))
        self.assertEqual((len(slow.requests), len(self.cr.requests)), (1, 0), "o CorrerIA pode já estar gerando: não pede de novo")
        self.assertIn("a central não respondeu", self.logs[-1])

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

    def test_ninguem_atende(self):
        central(self.file, f"http://127.0.0.1:{free_port()}", f"http://127.0.0.1:{free_port()}")
        with self.assertRaises(C.Err) as e:
            self.generate()
        self.assertEqual(e.exception.code, "central_fora")

    def test_cada_erro(self):
        central(self.file, self.cr.url)
        cases = [
            ((429, {"erro": "Limite do dia.", "espera": 12000}, {}), ("cota", "O limite do dia no CorrerIA acabou. Tente de novo em 3 h 20 min.")),
            ((429, {"erro": "Limite do dia."}, {"Retry-After": "45"}), ("cota", "O limite do dia no CorrerIA acabou. Tente de novo em 45 s.")),
            ((429, b"", {}), ("cota", "O limite do dia no CorrerIA acabou. Tente de novo mais tarde.")),
            ((401, {"erro": "A chave não confere."}, {}), ("central_negou", "O CorrerIA não deixou: confira Chaves para os módulos no CorrerIA.")),
            ((403, {"erro": "Os apps não podem usar as chaves."}, {}), ("central_negou", "O CorrerIA não deixou: confira Chaves para os módulos no CorrerIA.")),
            ((400, {"erro": "Anexo  grande demais."}, {}), ("central_recusou", "O CorrerIA recusou o pedido: Anexo grande demais.")),
            ((400, {}, {}), ("central_recusou", "O CorrerIA recusou o pedido.")),
            ((502, {"erro": "O provedor recusou."}, {}), ("central_fora", "A IA pelo CorrerIA não respondeu. Tente de novo.")),
            ((503, {"erro": "Sem a chave do provedor."}, {}), ("central_fora", "A IA pelo CorrerIA não respondeu. Tente de novo.")),
            ((500, b"<html>", {}), ("central_fora", "A IA pelo CorrerIA não respondeu. Tente de novo.")),
            ((200, {"texto": "sem data"}, {}), ("formato", "Não deu para ler a resposta da IA. Tente de novo.")),
            ((200, b"nada de JSON", {}), ("formato", "Não deu para ler a resposta da IA. Tente de novo.")),
        ]
        for resp, awaited in cases:
            self.assertEqual(self.error(lambda c, r=resp: r), awaited, resp)
        self.assertIn("respondeu 400 (Anexo grande demais)", "\n".join(self.logs), "o log diz o status e o erro do CorrerIA")

    def test_a_escolhida_saiu(self):
        self.assertEqual(self.error(lambda c: (200, {"data": 1}, {})), ("gone", LEFT), "sem o arquivo")
        central(self.file, self.cr.url, ia=("correria.gemini",))
        self.assertEqual(self.error(lambda c: (200, {"data": 1}, {})), ("gone", LEFT), "o arquivo sem ela")
        with self.assertRaises(C.Err) as e:
            C.generate(None, "correria.gemini", "k", "economia", {})
        self.assertEqual(str(e.exception), LEFT.replace("Claude", "Gemini"), "a opção CorrerIA desligada no app")
        self.assertEqual(self.cr.requests, [], "nada foi pedido")
        self.assertIn("O CorrerIA não está mais", C.has_left("outra"))


# ---------------------------------------------------------------------------------------------------------------
class WithCorreria(Scenario):
    """O server.py de verdade: o Home Assistant de mentira (com uma tarefa de IA) e o CorrerIA de mentira, com a opção
    CorrerIA ligada (o correria.json gravado) e o central.json ao lado da pasta share do app."""

    def setUp(self):
        super().setUp()
        self.cr = FakeCorreria()
        self.addCleanup(self.cr.close)
        self.ha.task_ai("ai_task.da_casa", "IA da casa")
        self.file = central(self.S.HUB_FILE, self.cr.url)
        self.config(correria=True)

    def adjusts(self, **ia):
        return self.config(correria=True, ia=ia)

    def ids(self):
        return [x["id"] for x in self.S.available_ais().get("centrais", [])]


class Speakers(WithCorreria):
    def test_com_e_sem_o_central_json_e_a_opcao(self):
        S = self.S
        r = S.available_ais()
        self.assertEqual([x["id"] for x in r["tarefas"]], ["ai_task.da_casa"])
        self.assertEqual([(x["id"], x["nome"], x["imagens"]) for x in r["centrais"]],
                         [("correria.claude", "Claude (pelo CorrerIA)", True), ("correria.gemini", "Gemini (pelo CorrerIA)", True)],
                         "as do Home Assistant e, à parte, as do CorrerIA pelo nome do central.json")
        self.assertEqual(S.HUB_FILE, C.file(S.SHARE), "o arquivo ao lado da pasta share do app")
        os.remove(self.file)
        self.assertNotIn("centrais", S.available_ais(), "sem o central.json: nenhuma (e a resposta de antes)")
        central(self.file, self.cr.url, ia=("correria.gemini",))
        self.assertEqual(self.ids(), ["correria.gemini"], "só o que o central.json lista")
        self.config(correria=False)
        self.assertEqual(self.ids(), [], "a opção CorrerIA desligada")
        self.assertFalse(os.path.exists(S.CORRERIA_FILE))
        self.config(correria=True)
        os.remove(S.CORRERIA_FILE)
        self.assertEqual(self.ids(), [], "sem o correria.json (a chave que a central confere), nenhuma")
        self.assertEqual(self.cr.requests, [], "listar não pede nada ao CorrerIA")

    def test_a_foto_que_a_ia_do_correria_recusou(self):
        """A Conversa não leva na pergunta seguinte a foto recusada. A de uma IA fora do ar volta: ela não chegou a ver."""
        self.adjusts(conversa="correria.claude")
        for status, said, files, refused in ((502, "A Anthropic recusou o pedido.", [(JPG, "image/jpeg")], True), (400, "Pedido inválido.", [(JPG, "image/jpeg")], True),
                                             (502, "A Anthropic recusou o pedido.", [], False), (502, "O Claude não devolveu resposta.", [(JPG, "image/jpeg")], False),
                                             (503, "A Anthropic não respondeu agora.", [(JPG, "image/jpeg")], False), (200, "", [(b"BM", "image/bmp")], True)):
            self.cr.answer = lambda c, status=status, said=said: (status, {"erro": said}, {})
            with self.subTest((status, said, len(files))), self.assertRaises(self.S.CentralError) as e:
                self.S.call_ai_task("EconomIA: conversa", "Oi", usage_info="conversa-fotos", files=files)
            self.assertEqual(e.exception.refused_file, refused, (status, said))

    def test_a_recusa_com_a_resposta_de_verdade_do_correria(self):
        """O corpo que o CorrerIA escreve, tirado das funções dele: a foto que a IA não quis não volta, e a boa volta depois da chave errada ou da IA fora do ar. Com um
        CorrerIA de antes, sem o `recusado`, vale a frase."""
        self.adjusts(conversa="correria.claude")
        for name, status, body, refused in correria_refusals():
            for old in (False, True):
                said = {k: v for k, v in body.items() if not old or k != "recusado"}
                self.cr.answer = lambda c, status=status, said=said: (status, said, {})
                with self.subTest((name, "de antes" if old else "de agora", said)), self.assertRaises(self.S.SearchError) as e:
                    self.S.call_ai_task("EconomIA: conversa", "Oi", usage_info="conversa-fotos", files=[(JPG, "image/jpeg")])
                if not (old and name in ("o modelo que saiu", "a IA que não lê fotos")):  # a frase de antes é a mesma para a foto e para o modelo
                    self.assertEqual(e.exception.refused_file, refused, (name, old, said))

    def test_a_de_pesquisar_pelo_correria_so_quando_ele_pesquisa(self):
        S = self.S
        self.adjusts(conversa="correria.claude")
        self.assertEqual((S.ai_conversation(), S.chosen_ai("fotos"), S.chosen_ai("conversa-fotos")), ("correria.claude",) * 3,
                         "conversar e ler fotos (vazia: a de conversar)")
        self.assertEqual((S.chosen_ai("busca"), S.conversation_ai(web=True), S.chosen_ai("avaliar")), ("", "", ""),
                         "o CorrerIA que não pesquisa: em branco, a padrão do Home Assistant")
        self.assertFalse(any(x.get("pesquisar") for x in S.available_ais()["centrais"]))
        central(self.file, self.cr.url, do_research=True)
        self.assertEqual([x.get("pesquisar") for x in S.available_ais()["centrais"]], [True, True], "a caixa de pesquisar também as mostra")
        self.assertEqual((S.chosen_ai("busca"), S.conversation_ai(web=True), S.chosen_ai("avaliar")), ("correria.claude",) * 3,
                         "o CorrerIA que pesquisa: em branco, a de conversar")
        self.adjusts(conversa="correria.claude", busca="correria.gemini", fotos="correria.gemini")
        self.assertEqual((S.chosen_ai("busca"), S.chosen_ai("avaliar"), S.chosen_ai("fotos")), ("correria.gemini",) * 3)
        central(self.file, self.cr.url)
        self.assertEqual(S.chosen_ai("busca"), "correria.gemini", "a escolhida vale sempre: o pedido diz que ela saiu")
        self.adjusts(conversa="ai_task.da_casa", fotos="correria.gemini", busca="ai_task.da_casa")
        self.assertEqual((S.chosen_ai("busca"), S.conversation_ai(web=True), S.chosen_ai("fotos")), ("ai_task.da_casa", "ai_task.da_casa", "correria.gemini"))

    def test_a_pesquisa_vai_com_o_pesquisar(self):
        S = self.S
        central(self.file, self.cr.url, do_research=True)
        self.adjusts(busca="correria.claude")
        self.cr.answer = lambda c: (200, {"data": '{"busca": true, "exemplo": "Mercado Aurora R$ 19,90", "fonte": "https://aurora.example/cafe"}', "uso": USAGE}, {})
        self.assertEqual(S.testar_ia("busca"), {"ok": True, "msg": "Pronta para buscar ofertas. Exemplo: Mercado Aurora R$ 19,90"})
        _, _, body = self.cr.requests[-1]
        self.assertEqual((body["ia"], body.get("pesquisar"), "anexos" in body), ("correria.claude", True, False))
        self.assertEqual(self.ha.ai_calls, [], "o Home Assistant não é chamado")
        self.cr.answer = lambda c: (200, {"data": '{"erro": "sem_busca"}', "uso": USAGE}, {})
        self.assertEqual(S.testar_ia("busca"), {"ok": False, "msg": "A IA escolhida não usou a busca na web. Tente de novo."},
                         "pelo CorrerIA não há o que ligar")
        self.adjusts(conversa="correria.claude", fotos="correria.gemini")
        self.cr.answer = lambda c: (200, {"data": '{"itens": []}', "uso": USAGE}, {})
        S.call_ai_task("EconomIA: Ler a lista de uma foto ou mensagem", "x", usage_info="fotos", files=[(b"img", "image/jpeg")])
        self.assertNotIn("pesquisar", self.cr.requests[-1][2], "ler fotos não pesquisa (e leva os anexos)")
        central(self.file, self.cr.url)
        self.adjusts(busca="correria.claude")
        n = len(self.cr.requests)
        r = S.testar_ia("busca")
        self.assertEqual((r["ok"], len(self.cr.requests)), (False, n), "o CorrerIA deixou de pesquisar: a escolhida saiu, sem pedido")
        self.assertIn("Claude", r["msg"])

    def test_verificar_a_de_fotos(self):
        S = self.S
        self.adjusts(fotos="correria.gemini")
        self.assertEqual(S.testar_ia("fotos"), {"ok": True, "msg": "Pronta para ler fotos."})
        central(self.file, self.cr.url, ia=("correria.claude",))
        self.assertEqual(S.testar_ia("fotos"), {"ok": False, "msg": LEFT.replace("Claude", "Gemini")})
        with open(self.file, encoding="utf-8") as f:
            d = json.load(f)
        with open(self.file, "w", encoding="utf-8") as f:
            json.dump(dict(d, ia=[{"id": "correria.openrouter", "modelo": "ana/texto:free", "imagens": False, "pesquisar": False}]), f)
        self.adjusts(fotos="correria.openrouter")
        self.assertEqual(S.testar_ia("fotos"), {"ok": False, "msg": "Essa IA não lê imagens."}, "o modelo do OpenRouter escolhido lá só lê texto")
        self.assertEqual(self.cr.requests, [], "verificar não gasta: só confere o central.json")


class ViaCorreria(WithCorreria):
    def test_a_conversa_pelo_claude(self):
        S = self.S
        self.adjusts(conversa="correria.claude")
        self.cr.answer = lambda c: (200, {"data": '{"resposta": "Oi, Ana.", "acoes": []}', "uso": USAGE}, {})
        r = S.talk({"mensagens": [{"de": "eu", "texto": "oi"}], "tela": "lista"})
        self.assertEqual(r["resposta"], "Oi, Ana.")
        _, hdr, body = self.cr.requests[-1]
        self.assertEqual((hdr["Authorization"], hdr["X-App"]), ("Bearer " + S.correria_key(), "economia"), "a chave do correria.json daqui")
        self.assertEqual((body["ia"], body["task_name"], "anexos" in body, "structure" in body), ("correria.claude", "EconomIA: Conversa por chat", False, False))
        self.assertTrue(body["instructions"].startswith(S.AI_MATERIAL_ONLY), "a guarda vale igual, na frente")
        self.assertEqual(self.ha.ai_calls, [], "o Home Assistant não é chamado")
        self.cr.answer = lambda c: (200, {"data": "Texto solto."}, {})
        self.assertEqual(S.talk({"mensagens": [{"de": "eu", "texto": "e?"}], "tela": "lista"})["resposta"], "Texto solto.")

    def test_a_foto_da_lista_pelo_gemini_vai_em_base64(self):
        S = self.S
        self.adjusts(conversa="ai_task.da_casa", fotos="correria.gemini")
        self.cr.answer = lambda c: (200, {"data": {"itens": [{"produto": "Arroz"}]}, "uso": USAGE}, {})
        job = S._new_reading()
        S.read_list(job, [(JPG, "image/jpeg"), (JPG, "image/png")], "")
        self.assertEqual([i["produto"] for i in S.READINGS[job]["itens"]], ["Arroz"])
        body = self.cr.requests[-1][2]
        self.assertEqual(body["anexos"], [{"nome": "arquivo-1.jpg", "tipo": "image/jpeg", "base64": base64.b64encode(JPG).decode()},
                                           {"nome": "arquivo-2.png", "tipo": "image/png", "base64": base64.b64encode(JPG).decode()}])
        folder = os.path.join(S.MEDIA, "economia")
        self.assertFalse(os.path.isdir(folder) and os.listdir(folder), "nada na pasta de mídia")
        self.assertEqual(self.ha.ai_calls, [])
        # o encarte por foto e a nota (a ferramenta do CorrerIA) também
        S.read_flyer_photos(S._new_reading(), [(JPG, "image/jpeg")], {"nome": "Mercado Solaris", "categoria": "mercados", "rede": "solaris"})
        self.assertEqual(self.cr.requests[-1][2]["task_name"], "EconomIA: Ler os encartes das lojas")
        self.cr.answer = lambda c: (200, {"data": {"itens": [{"produto": "Feijão", "preco": 8}]}}, {})
        self.assertIn("Feijão", S.read_correria_invoice([(JPG, "image/jpeg")]))
        self.assertEqual(len(self.cr.requests[-1][2]["anexos"]), 1)
        # na Conversa, o arquivo vai para a de ler fotos e PDFs
        self.cr.answer = lambda c: (200, {"data": '{"resposta": "Uma nota."}'}, {})
        S.talk({"mensagens": [{"de": "eu", "texto": "e isto?"}], "tela": "lista", "anexos": [{"nome": "nota.jpg", "b64": B64}]})
        self.assertEqual((self.cr.requests[-1][2]["ia"], self.cr.requests[-1][2]["anexos"][0]["tipo"]), ("correria.gemini", "image/jpeg"))
        self.assertEqual(self.ha.ai_calls, [], "nada pelo Home Assistant")
        self.ha.ai_answers("Conversa", {"resposta": "Oi."})
        S.talk({"mensagens": [{"de": "eu", "texto": "sem foto"}], "tela": "lista"})
        self.assertEqual(self.ha.ai_calls[-1]["entity_id"], "ai_task.da_casa", "o texto, pela de conversar do Home Assistant")

    def test_a_escolhida_que_saiu_nunca_vira_outra(self):
        S = self.S
        self.adjusts(conversa="correria.claude")
        os.remove(self.file)
        with self.assertRaises(S.CentralError) as e:
            S.call_ai_task("EconomIA: Conversa por chat", "oi", usage_info="conversa")
        self.assertEqual((str(e.exception), e.exception.code), (LEFT, "gone"))
        job = S._new_reading()
        S.read_list(job, [(JPG, "image/jpeg")], "")
        self.assertEqual(S.READINGS[job]["erro"], LEFT, "a foto também (a de fotos vazia é a de conversar)")
        self.assertEqual((self.ha.ai_calls, self.cr.requests), ([], []), "nem o Home Assistant nem o CorrerIA")
        # a opção desligada: o mesmo
        central(self.file, self.cr.url)
        self.config(correria=False, ia={"conversa": "correria.claude"})
        with self.assertRaisesRegex(S.CentralError, "não está mais disponível"):
            S.call_ai_task("EconomIA: Conversa por chat", "oi", usage_info="conversa")
        self.assertEqual((self.ha.ai_calls, self.cr.requests), ([], []))
        self.assertEqual(S.usage_summary()["hoje"]["erros"], 3, "conta como erro no Uso da IA")

    def test_os_erros_dizem_o_que_houve(self):
        S = self.S
        self.adjusts(conversa="correria.claude")
        self.cr.answer = lambda c: (401, {"erro": "A chave não confere."}, {})
        with self.assertRaisesRegex(S.CentralError, "^O CorrerIA não deixou: confira Chaves para os módulos no CorrerIA.$"):
            S.call_ai_task("EconomIA: Conversa por chat", "oi", usage_info="conversa")
        self.cr.answer = lambda c: (429, {"erro": "Limite.", "espera": 700}, {})
        with self.assertRaises(S.QuotaError) as e:
            S.call_ai_task("EconomIA: Conversa por chat", "oi", usage_info="conversa")
        self.assertEqual(str(e.exception), "O limite do dia no CorrerIA acabou. Tente de novo em 12 min.", "o limite do dia é uma cota (a busca para)")
        u = S.usage_summary()["hoje"]
        self.assertEqual((u["chamadas"], u["erros"], u["cota"]), (2, 1, 1), "o limite conta como sem cota")
        self.cr.answer = lambda c: (200, {"data": "sem JSON nenhum"}, {})
        with self.assertRaises(S.FormatError):
            S.call_ai_task("EconomIA: Ler a lista de uma foto ou mensagem", "i", usage_info="fotos")
        with self.assertRaisesRegex(S.CentralError, "até 20 MB ao todo"):
            S.call_ai_task("EconomIA: Ler a lista de uma foto ou mensagem", "i", usage_info="fotos", files=[("A" * (28 << 20), "image/jpeg")])
        r = self.asks_invoice()
        self.assertIn("não conseguiu ler a foto: Pelo CorrerIA vão fotos e PDFs, até 20 MB", r)

    def asks_invoice(self):
        try:
            self.S.read_correria_invoice([("A" * (28 << 20), "image/jpeg")])
        except self.S.ToolError as e:
            return str(e)
        return ""

    def test_uso_da_ia_com_os_tokens_e_o_custo(self):
        S = self.S
        self.adjusts(conversa="correria.claude")
        self.cr.answer = lambda c: (200, {"data": '{"resposta": "Oi."}', "uso": USAGE}, {})
        S.call_ai_task("EconomIA: Conversa por chat", "oi", usage_info="conversa")
        S.call_ai_task("EconomIA: Conversa por chat", "oi", usage_info="conversa")
        c = S.usage_summary()["ultimas"][0]
        self.assertEqual((c["ia"], c["tokens"], c["custo_usd"], c["resultado"], c["tipo"]), ("correria.claude", 1500, 0.0042, "ok", "conversa"),
                         "os tokens de verdade e o custo")
        u = S.usage_summary()
        self.assertEqual((u["hoje"]["custo_usd"], u["semana"]["custo_usd"], u["mes"]["custo_usd"]), (0.0084, 0.0084, 0.0084))
        self.assertEqual(u["hoje"]["ias"], {"correria.claude": 2})
        self.assertEqual(u["hoje"]["tokens"], 3000)
        # pelo Home Assistant, os tokens continuam estimados e sem custo
        self.adjusts(conversa="ai_task.da_casa")
        self.ha.ai_answers("Conversa", {"resposta": "Oi."})
        S.call_ai_task("EconomIA: Conversa por chat", "oi", usage_info="conversa")
        self.assertNotIn("custo_usd", S.usage_summary()["ultimas"][0])
        self.assertEqual(S.usage_summary()["hoje"]["custo_usd"], 0.0084)
        self.assertEqual(S.usage_summary()["mes"]["custo_tipos"], {"conversa": {"usd": 0.0084, "tokens": 3000}}, "o pedido sem custo fica fora da lista")

    def test_o_custo_por_tipo(self):
        """O custo e os tokens de cada tipo, por dia (custo_tipos), e a soma do mês, para a lista do Custo pelo CorrerIA; o dia do mês anterior fica
        fora. No hoje e na semana não vai: nenhuma tela mostra (shared/python/usage_days.py)."""
        S = self.S
        S.today_br = lambda: "2026-12-02"
        u = S.usage_summary()
        self.assertEqual((u["mes"]["custo_tipos"], [k for k in ("hoje", "semana") if "custo_tipos" in u[k]]), ({}, []), "vazio")
        S.records_usage("EconomIA: Conversa por chat", "correria.claude", 0, 0, 0, 1, "ok", {"entrada": 1000, "saida": 200, "custo_usd": 0.004})
        self.assertEqual(S.usage_summary()["mes"]["custo_tipos"], {"conversa": {"usd": 0.004, "tokens": 1200}}, "um")
        S.records_usage("EconomIA: Conversa por chat", "correria.claude", 0, 0, 0, 1, "ok", {"entrada": 500, "saida": 100, "custo_usd": 0.002})
        S.records_usage("EconomIA: Ler a lista de uma foto ou mensagem", "correria.gemini", 0, 0, 1, 1, "ok", {"entrada": 3000, "saida": 0, "custo_usd": 0.01})
        S.records_usage("EconomIA: Conversa por chat", "ai_task.da_casa", 400, 0, 0, 1, "ok")  # pelo Home Assistant: sem custo
        day = S.read_json(S.USAGE_FILE)["dias"]["2026-12-02"]["custo_tipos"]
        self.assertEqual(day, {"conversa": {"usd": 0.006, "tokens": 1800}, "fotos": {"usd": 0.01, "tokens": 3000}}, "vários, no dia")
        S.today_br = lambda: "2026-11-30"  # o mês anterior, dentro dos 7 dias
        S.records_usage("EconomIA: Conversa por chat", "correria.claude", 0, 0, 0, 1, "ok", {"entrada": 100, "saida": 0, "custo_usd": 0.5})
        S.today_br = lambda: "2026-12-02"
        u = S.usage_summary()
        self.assertEqual(u["mes"]["custo_tipos"], {"conversa": {"usd": 0.006, "tokens": 1800}, "fotos": {"usd": 0.01, "tokens": 3000}}, "o mês anterior fora")
        self.assertEqual((u["semana"]["custo_usd"], u["hoje"]["custo_usd"]), (0.516, 0.016), "na semana, junto")
        u2 = S.read_json(S.USAGE_FILE)
        u2["dias"]["2026-12-01"] = {"chamadas": 1, "custo_tipos": {"conversa": "x", "fotos": {"usd": None, "tokens": None}}}
        S.write_json(S.USAGE_FILE, u2)
        self.assertEqual(S.usage_summary()["mes"]["custo_tipos"]["fotos"], {"usd": 0.01, "tokens": 3000}, "o que não é número não quebra")

    def test_o_mes_da_tabela_de_precos(self):
        """O precos_de que o CorrerIA 1.141.0 manda no uso fica no dia, e o resumo põe no mês o do último dia deste mês que trouxe um; o de outro mês
        fica fora; sem nenhum, o mês fica sem ele."""
        S = self.S
        S.today_br = lambda: "2026-12-10"
        S.records_usage("EconomIA: Conversa por chat", "correria.claude", 0, 0, 0, 1, "ok", {"entrada": 10, "saida": 0, "custo_usd": 0.01})
        self.assertNotIn("precos_de", S.usage_summary()["mes"], "sem o mês da tabela, nada")
        S.today_br = lambda: "2026-11-28"  # o mês anterior
        S.records_usage("EconomIA: Conversa por chat", "correria.claude", 0, 0, 0, 1, "ok", {"entrada": 10, "saida": 0, "custo_usd": 0.01, "precos_de": "2026-10"})
        S.today_br = lambda: "2026-12-10"
        self.assertNotIn("precos_de", S.usage_summary()["mes"], "o de novembro não vale em dezembro")
        S.today_br = lambda: "2026-12-02"
        S.records_usage("EconomIA: Conversa por chat", "correria.claude", 0, 0, 0, 1, "ok", {"entrada": 10, "saida": 0, "custo_usd": 0.01, "precos_de": "2026-10"})
        S.today_br = lambda: "2026-12-08"
        S.records_usage("EconomIA: Ler a lista de uma foto ou mensagem", "correria.gemini", 0, 0, 1, 1, "ok", {"entrada": 10, "saida": 0, "custo_usd": 0.01, "precos_de": "2026-11"})
        S.today_br = lambda: "2026-12-09"
        S.records_usage("EconomIA: Conversa por chat", "ai_task.da_casa", 400, 0, 0, 1, "ok")  # pelo Home Assistant: sem o mês
        S.today_br = lambda: "2026-12-10"
        S.records_usage("EconomIA: Conversa por chat", "correria.claude", 0, 0, 0, 1, "ok", {"entrada": 10, "saida": 0, "custo_usd": 0.01})
        days = S.read_json(S.USAGE_FILE)["dias"]
        self.assertEqual({k: v.get("precos_de") for k, v in days.items()},
                         {"2026-11-28": "2026-10", "2026-12-02": "2026-10", "2026-12-08": "2026-11", "2026-12-09": None, "2026-12-10": None},
                         "guardado no dia")
        u = S.usage_summary()
        self.assertEqual(u["mes"]["precos_de"], "2026-11", "o do último dia deste mês que trouxe um")
        self.assertNotIn("precos_de", u["hoje"])
        # pela central de verdade: o precos_de da resposta chega ao dia
        self.adjusts(conversa="correria.claude")
        self.cr.answer = lambda c: (200, {"data": '{"resposta": "Oi."}', "uso": dict(USAGE, precos_de="2026-12")}, {})
        S.call_ai_task("EconomIA: Conversa por chat", "oi", usage_info="conversa")
        self.assertEqual(S.usage_summary()["mes"]["precos_de"], "2026-12")

    def test_sem_o_home_assistant_o_correria_continua(self):
        S = self.S
        self.adjusts(conversa="correria.claude")
        S.ha_token = lambda: ""
        self.cr.answer = lambda c: (200, {"data": '{"resposta": "Oi."}'}, {})
        self.assertEqual(S.call_ai_task("EconomIA: Conversa por chat", "oi", usage_info="conversa"), {"resposta": "Oi."})
        self.adjusts(conversa="ai_task.da_casa")
        with self.assertRaisesRegex(S.SearchError, "não tem acesso ao Home Assistant"):
            S.call_ai_task("EconomIA: Conversa por chat", "oi", usage_info="conversa")


class SpeakViaGemini(WithCorreria):
    def test_1_149_0_a_opcao_o_texto_e_os_erros(self):
        """O Gemini do CorrerIA na fala para texto: mais uma opção da lista, só para quem a escolhe; o áudio vai ao CorrerIA, e
        os tokens e o custo ficam no Uso da IA."""
        S, pcm = self.S, b"\0\1" * 8000
        self.ha.states["stt.casa"] = state("stt.casa", "unknown", friendly_name="Voz da casa")
        ids = lambda: [(o["id"], o["nome"]) for o in S.spoken_status()["opcoes"]]  # noqa: E731
        self.assertEqual(ids(), [("stt.casa", "Voz da casa")], "o CorrerIA sem a chave do Gemini")
        with_speech(self.file)
        self.assertEqual(ids()[1:], [("correria.gemini", "Gemini pelo CorrerIA")], "o nome das caixas das IAs")
        self.assertEqual(S.spoken_status()["motor"], "stt.casa", "o automático nunca é o Gemini")
        self.adjusts(voz="correria.gemini")
        st = S.spoken_status()
        self.assertEqual((st["pronta"], st["motor"], st["nome"], st["selecionada"], st["escolha_sumiu"]),
                         (True, "correria.gemini", "Gemini pelo CorrerIA", "correria.gemini", False))
        self.cr.answer = lambda body: (200, {"texto": "Compra leite.", "uso": USAGE}, {})
        self.assertEqual(S.spoken_text(pcm), {"texto": "Compra leite.", "nome": "Gemini pelo CorrerIA"})
        route, _, body = self.cr.requests[-1]
        self.assertEqual((route, base64.b64decode(body["audio"])), ("/api/central/transcrever", pcm))
        c = S.usage_summary()["ultimas"][0]
        self.assertEqual((c["tipo"], c["ia"], c["tokens"], c["custo_usd"], c["resultado"]), ("voz", "correria.gemini", 1500, 0.0042, "ok"))
        for response, text, end in (((200, {"texto": " ", "uso": USAGE}, {}), "Não entendi. Tente de novo, mais perto do microfone.", "ok"),
                                     ((429, {"espera": 120}, {}), "O limite do dia no CorrerIA acabou. Tente de novo em 2 min.", "cota"),
                                     ((503, {}, {}), "O Gemini pelo CorrerIA não respondeu. Tente de novo.", "erro")):
            self.cr.answer = lambda body, r=response: r
            with self.assertRaises(S.SearchError) as e:
                S.spoken_text(pcm)
            self.assertEqual((str(e.exception), S.usage_summary()["ultimas"][0]["resultado"]), (text, end))
        os.remove(self.file)
        st = S.spoken_status()
        self.assertEqual((st["motor"], st["selecionada"], st["escolha_sumiu"], len(st["opcoes"])), ("stt.casa", "", True, 1), "a que saiu: o automático, e a tela diz")
        with self.assertRaisesRegex(S.voice_input.ErroVoz, "não está mais disponível"):
            S.hub_text(S.central_ai.GEMINI, pcm)

    def test_1_172_0_o_chatgpt(self):
        """O ChatGPT do CorrerIA 1.195.0 na fala para texto e nas caixas das IAs, com os tokens e o custo no Uso da IA."""
        S = self.S
        self.ha.states["stt.casa"] = state("stt.casa", "unknown", friendly_name="Voz da casa")
        central(self.file, self.cr.url, ia=("correria.claude", "correria.gemini", "correria.chatgpt"))
        with_speeches(self.file, "correria.gemini", "correria.chatgpt")
        self.adjusts(voz="correria.chatgpt", conversa="correria.chatgpt")
        st = S.spoken_status()
        self.assertEqual(([o["id"] for o in st["opcoes"]], st["nome"], st["escolha_sumiu"]), (["stt.casa", "correria.gemini", "correria.chatgpt"], "ChatGPT pelo CorrerIA", False))
        self.cr.answer = lambda body: (200, {"texto": "Compra leite.", "uso": USAGE}, {})
        self.assertEqual(S.spoken_text(b"\0\1" * 8000), {"texto": "Compra leite.", "nome": "ChatGPT pelo CorrerIA"})
        self.assertEqual((self.cr.requests[-1][0], self.cr.requests[-1][2]["ia"]), ("/api/central/transcrever", "correria.chatgpt"))
        self.cr.answer = lambda body: (200, {"data": "Oi, Ana.", "ia": body["ia"], "modelo": "m", "uso": USAGE}, {})
        S.call_ai_task("EconomIA: Conversa por chat", "oi", usage_info="conversa")
        self.assertEqual(self.cr.requests[-1][2]["ia"], "correria.chatgpt")
        self.assertEqual([c["ia"] for c in S.usage_summary()["ultimas"][:2]], ["correria.chatgpt", "correria.chatgpt"])

    def test_sem_fala_para_texto_no_home_assistant(self):
        S = self.S
        with_speech(self.file)
        st = S.spoken_status()
        self.assertEqual((st["pronta"], [o["id"] for o in st["opcoes"]]), (False, ["correria.gemini"]), "dá para escolher o Gemini")
        self.adjusts(voz="correria.gemini")
        self.assertTrue(S.spoken_status()["pronta"])


class Route(WithCorreria):
    def test_api_ias_com_o_home_assistant_fora(self):
        S = self.S
        srv = S.ThreadingHTTPServer(("127.0.0.1", 0), S.Panel)
        srv.daemon_threads = True
        threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)

        def asks():
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{srv.server_address[1]}/api/ias", timeout=20) as r:
                    return r.status, json.loads(r.read())
            except urllib.error.HTTPError as e:
                return e.code, json.loads(e.read())
        st, d = asks()
        self.assertEqual((st, [x["id"] for x in d["tarefas"]], [x["id"] for x in d["centrais"]]), (200, ["ai_task.da_casa"], ["correria.claude", "correria.gemini"]))
        S.ha_token = lambda: ""
        st, d = asks()
        self.assertEqual((st, d["tarefas"], [x["id"] for x in d["centrais"]]), (502, [], ["correria.claude", "correria.gemini"]),
                         "o Home Assistant fora: as do CorrerIA continuam na caixa")


class SinglePath(unittest.TestCase):
    def test_um_lugar_so_chama_a_ia(self):
        """Toda chamada à IA passa pelo call_ai_task: um lugar só chama o ai_task.generate_data, monta os anexos da pasta
        de mídia e pede à central do CorrerIA; nenhum outro lugar grava arquivo para a IA."""
        source = facade.source(APP)
        self.assertEqual(source.count("ai_task/generate_data"), 1)
        self.assertEqual(source.count("media_content_id"), 1)
        self.assertEqual(source.count("central_ai.generate("), 1)
        self.assertEqual(source.count("_call_ai_task("), 2, "a definição e a chamada do chamar_ai_task")
        with open(os.path.join(APP, "shared", "central_ai.py"), "rb") as f:
            self.assertNotIn(b"economia", f.read().lower(), "nada do app no arquivo igual")


if __name__ == "__main__":
    unittest.main()
