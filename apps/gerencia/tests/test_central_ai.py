"""O Claude e o Gemini do CorrerIA nas caixas de seleção das IAs (central_ai.py e o caminho único do server.py), contra um CorrerIA de mentira (sem
rede): o central.json, as opções com e sem ele e sem a opção CorrerIA, o corpo e os cabeçalhos, o url e depois o ip_url, cada erro, os anexos
(fotos, PDFs, o PDF do e-mail) e o Uso da IA. O pesquisar (a IA de pesquisar na internet pelo CorrerIA) e o mês da tabela de preços. Dados
inventados."""
import base64
import json
import os
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import unittest.mock as mock

from tests import facade
from tests.base import FakeServer, import_server, temp_folder
from tests.fakes import closed_port
S = import_server()
from shared import central_ai as C  # noqa: E402  (o import_server põe app no caminho)
from tests.test_emails import file, event, response_fetch_part  # noqa: E402

JPG = b"\xff\xd8\xff\xe0" + b"\1" * 300 + b"\xff\xd9"
B64 = "data:image/jpeg;base64," + base64.b64encode(JPG).decode()
WAS_READ = {"lancamentos": [{"tipo": "despesa", "descricao": "Farmácia", "valor": 32.5, "data": "2026-11-01"}], "investimentos": []}
USAGE = {"entrada": 1200, "saida": 300, "custo_usd": 0.0042}


class FakeCorreria:
    """O CorrerIA de mentira: responder(corpo) -> (status, json ou bytes, cabeçalhos) ou ("dorme", segundos); guarda os
    pedidos (caminho, cabeçalhos, corpo) em .pedidos."""

    def __init__(self, answer=None):
        self.answer = answer or (lambda body: (200, {"data": WAS_READ, "ia": body["ia"], "modelo": "modelo-x", "uso": USAGE}, {}))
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
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()


def central(file_, url, ip_url=None, ia=("correria.claude", "correria.gemini"), route="/api/central/gerar", **extra):
    os.makedirs(os.path.dirname(file_), exist_ok=True)
    names = {"correria.claude": "Claude (pelo CorrerIA)", "correria.gemini": "Gemini (pelo CorrerIA)"}
    c = {"versao": 1, "url": url, "ip_url": ip_url, "gerar": {"rota": route},
         "ia": [{"id": i, "nome": names.get(i, i), "modelo": "modelo-" + i[9:]} for i in ia], **extra}
    with open(file_, "w", encoding="utf-8") as f:
        json.dump(c, f)
    return file_


# ---------------------------------------------------------------------------------------------------------------
def with_speech(document, **more):
    """O central.json do CorrerIA 1.164.0 com a chave do Gemini: ele também passa a fala para texto."""
    with open(document, encoding="utf-8") as f:
        c = json.load(f)
    c["transcrever"] = {"id": "correria.gemini", "nome": "Gemini (pelo CorrerIA)", "modelo": "gemini-transcribe-1", "rota": "/api/central/transcrever", **more}
    with open(document, "w", encoding="utf-8") as f:
        json.dump(c, f)


def with_speeches(document, *ais, route="/api/central/transcrever"):
    """O central.json do CorrerIA 1.195.0: quais IAs de lá passam a fala para texto."""
    with open(document, encoding="utf-8") as f:
        c = json.load(f)
    c["falas"] = {"rota": route, "ia": [{"id": i, "nome": i[9:].capitalize() + " (pelo CorrerIA)"} for i in ais]}
    with open(document, "w", encoding="utf-8") as f:
        json.dump(c, f)


class TestModule(unittest.TestCase):
    """central_ai.py sozinho: igual nos apps em Python (como o lib/correria.js dos apps em Node)."""

    def setUp(self):
        self.file = os.path.join(temp_folder(), "correria", "central.json")
        self.cr = FakeCorreria()
        self.addCleanup(self.cr.close)
        self.logs = []

    def generate(self, ia="correria.claude", request=None, files=(), timeout=5):
        return C.generate(self.file, ia, "chave-de-teste-1234", "gerencia", request or {"task_name": "t", "instructions": "i"}, files,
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
        for where in (None, self.file):
            with self.assertRaises(C.Err) as e:
                C.transcribe(where, "k", "app-x", pcm)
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
        self.assertEqual(C.file("/share/gerencia"), os.path.join("/share", "correria", "central.json"))
        self.assertEqual(C.file("/share/gerencia/"), os.path.join("/share", "correria", "central.json"))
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
        # só os dois ids, sem repetir; o nome de reserva; sem gerar, sem endereço ou com a rota estranha, nenhuma
        with open(self.file, "w") as f:
            json.dump({"url": "http://x:1", "gerar": {"rota": "/g"}, "ia": [{"id": "correria.gemini", "nome": "  Gemini   lá "}, {"id": "correria.gemini"},
                                                                          {"id": "ai_task.outra"}, "x", {"id": "correria.claude", "nome": " ", "modelo": 3}]}, f)
        self.assertEqual(C.read(self.file)["ia"], [{"id": "correria.gemini", "nome": "Gemini lá", "modelo": ""},
                                                 {"id": "correria.claude", "nome": "Claude pelo CorrerIA", "modelo": ""}])
        # O pesquisar só quando o central.json diz true (o CorrerIA antigo: nenhum, como antes)
        self.assertNotIn("pesquisar", C.read(self.file))
        for p, awaited in ((True, {"pesquisar": True}), ("sim", {}), (1, {}), (False, {})):
            central(self.file, "http://x:1", gerar={"rota": "/g", "pesquisar": p})
            self.assertEqual({k: v for k, v in C.read(self.file).items() if k == "pesquisar"}, awaited, p)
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
        # Com o CorrerIA que pesquisa, cada uma diz pesquisar (a caixa de pesquisar do app também as mostra)
        central(self.file, self.cr.url, gerar={"rota": "/api/central/gerar", "pesquisar": True})
        self.assertEqual([(x["id"], x.get("pesquisar")) for x in C.options(self.file)], [("correria.claude", True), ("correria.gemini", True)])
        self.assertTrue(C.is_central("correria.claude"))
        self.assertFalse(C.is_central("ai_task.claude") or C.is_central(None) or C.is_central(["correria.claude"]))

    def test_espera_texto(self):
        for sec, txt in ((45, "45 s"), (44.2, "45 s"), (60, "1 min"), (700, "12 min"), (3600, "1 h"), (12000, "3 h 20 min"), ("90", "2 min"),
                         (0, ""), (-5, ""), (None, ""), ("depois", ""), (float("inf"), ""), (float("nan"), "")):
            self.assertEqual(C.wait_text(sec), txt, sec)

    def test_o_corpo_e_os_cabecalhos(self):
        central(self.file, self.cr.url)
        structure = {"total": {"selector": {"number": {}}}}
        r = self.generate("correria.gemini", {"task_name": "GerencIA: ler", "instructions": "Leia.", "structure": structure, "entity_id": "ignorado"})
        self.assertEqual(r, {"data": WAS_READ, "ia": "correria.gemini", "modelo": "modelo-x", "uso": USAGE})
        full_path, hdr, body = self.cr.requests[-1]
        self.assertEqual(full_path, "/api/central/gerar")
        self.assertEqual((hdr["Authorization"], hdr["X-App"], hdr["Content-Type"]), ("Bearer chave-de-teste-1234", "gerencia", "application/json"))
        self.assertEqual(body, {"ia": "correria.gemini", "task_name": "GerencIA: ler", "instructions": "Leia.", "structure": structure},
                         "o mesmo pedido do ai_task.generate_data, sem o entity_id e sem anexos")
        self.assertFalse(any("chave-de-teste" in x for x in self.logs), "o log nunca tem a chave")
        # a resposta sem ia, modelo e uso: os de reserva
        self.cr.answer = lambda c: (200, {"data": "texto", "uso": {"entrada": "x", "saida": -3, "custo_usd": "0.5"}}, {})
        self.assertEqual(self.generate(), {"data": "texto", "ia": "correria.claude", "modelo": "", "uso": {"entrada": 0, "saida": 0, "custo_usd": 0.5}})

    def test_1_173_0_o_mes_da_tabela_de_precos(self):
        # o central_ai.py do OdisseIA 0.60.2: o precos_de do CorrerIA 1.141.0 passa quando é um mês
        central(self.file, self.cr.url)
        for pd, awaited in (("2026-11", {"precos_de": "2026-11"}), ("2026-13", {}), ("novembro", {}), (202611, {}), (None, {})):
            self.cr.answer = lambda c, pd=pd: (200, {"data": "texto", "uso": {"custo_usd": 0.5, "precos_de": pd}}, {})
            self.assertEqual(self.generate()["uso"], dict({"entrada": 0, "saida": 0, "custo_usd": 0.5}, **awaited), pd)

    def test_1_173_0_pesquisar(self):
        """O pedido de pesquisar leva "pesquisar": true e nenhum anexo (com eles, a central devolve 400); sem o pesquisar no central.json (o CorrerIA
        antigo), é a escolhida que saiu: nada vai."""
        central(self.file, self.cr.url, gerar={"rota": "/api/central/gerar", "pesquisar": True})
        structure = {"preco": {"selector": {"number": {}}}}
        r = C.generate(self.file, "correria.gemini", "chave-de-teste-1234", "gerencia", {"task_name": "GerencIA: preço", "instructions": "Busque.", "structure": structure},
                    [(JPG, "image/jpeg")], timeout=5, log=self.logs.append, do_research=True)
        self.assertEqual(r["data"], WAS_READ)
        self.assertEqual(self.cr.requests[-1][2], {"ia": "correria.gemini", "task_name": "GerencIA: preço", "instructions": "Busque.", "structure": structure, "pesquisar": True})
        self.generate(files=[(JPG, "image/jpeg")])
        self.assertEqual(("pesquisar" in self.cr.requests[-1][2], len(self.cr.requests[-1][2]["anexos"])), (False, 1), "sem pesquisar: como antes")
        central(self.file, self.cr.url)
        n = len(self.cr.requests)
        with self.assertRaises(C.Err) as e:
            C.generate(self.file, "correria.claude", "k", "gerencia", {"instructions": "Busque."}, do_research=True)
        self.assertEqual((e.exception.code, str(e.exception)), ("gone", C.has_left("correria.claude")))
        self.assertEqual(len(self.cr.requests), n, "nada foi pedido")
        self.generate()
        self.assertNotIn("pesquisar", self.cr.requests[-1][2], "o CorrerIA antigo, sem pesquisar: como antes")

    def test_os_anexos_em_base64(self):
        central(self.file, self.cr.url)
        pdf = b"%PDF-1.4 fatura"
        self.generate(files=[(JPG, "image/jpeg"), (pdf, "application/pdf", "  fatura   nov.pdf "), (B64, "image/png")])
        self.assertEqual(self.cr.requests[-1][2]["anexos"], [
            {"nome": "arquivo-1.jpg", "tipo": "image/jpeg", "base64": base64.b64encode(JPG).decode()},
            {"nome": "fatura nov.pdf", "tipo": "application/pdf", "base64": base64.b64encode(pdf).decode()},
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
        central(self.file, f"http://127.0.0.1:{closed_port()}", self.cr.url)
        self.assertEqual(self.generate()["data"], WAS_READ, "o url não atende: vai pelo ip_url")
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
        central(self.file, f"http://127.0.0.1:{closed_port()}", f"http://127.0.0.1:{closed_port()}")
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
        msg = "O Claude pelo CorrerIA não está mais disponível. Ligue em Mais › Configurações › Integrações › CorrerIA e confira as Chaves para os módulos no CorrerIA."
        self.assertEqual(self.error(lambda c: (200, {"data": 1}, {})), ("gone", msg), "sem o arquivo")
        central(self.file, self.cr.url, ia=("correria.gemini",))
        self.assertEqual(self.error(lambda c: (200, {"data": 1}, {})), ("gone", msg), "o arquivo sem ela")
        with self.assertRaises(C.Err) as e:
            C.generate(None, "correria.gemini", "k", "gerencia", {})
        self.assertEqual(str(e.exception), msg.replace("Claude", "Gemini"), "a opção CorrerIA desligada no app")
        self.assertEqual(self.cr.requests, [], "nada foi pedido")
        self.assertIn("O CorrerIA não está mais", C.has_left("outra"))


# ---------------------------------------------------------------------------------------------------------------
class TestAIOfDay(unittest.TestCase):
    """Os dias de antes da 1.184.0 não anotavam a IA de cada pedido. O dia guarda as entidades que usou: se só usou uma IA do CorrerIA (as únicas com
    custo), o custo que ficou sem a IA é dela; com as duas, ou nenhuma, fica «IA não anotada»; o que já tinha a IA não conta duas vezes."""

    def summary(self, days):
        S.DATABASE.write("uso_ia", {"days": days})
        self.addCleanup(S.DATABASE.delete, "uso_ia")
        return S.usage_summary()["month"]["custo_tipos"]

    def another_day(self):
        today = S.day_usage()
        return today, (f"{today[:7]}-28" if today.endswith("-01") else f"{today[:7]}-01")

    def test_um_dia_so_com_o_gemini_fica_do_gemini(self):
        _today, other = self.another_day()
        t = self.summary({other: {"calls": 5, "custo_usd": 0.3, "entities": {"correria.gemini": 3, "ai_task.claude_da_casa": 2},
                                 "custo_tipos": {"caixa": {"usd": 0.3, "tokens": 9000}}}})
        self.assertEqual(t, {"caixa": {"usd": 0.3, "tokens": 9000, "chamadas": 0, "ias": {"gemini": {"usd": 0.3, "tokens": 9000, "chamadas": 0}}}},
                         "o custo do dia vai para o Gemini; a tarefa do Home Assistant (sem custo) não conta, mesmo com claude no nome")
        self.assertEqual(S.USAGE.ai_of_day({"entities": {"Claude pelo CorrerIA": 1, "correria.gemini": 0}}), "claude", "pelo nome também; a de zero não conta")
        self.assertEqual([S.USAGE.ai_of_day(x) for x in (None, {}, "x", {"entities": None}, {"entities": {"ai_task.google_ai_task": 3}})], ["", "", "", "", ""])

    def test_um_dia_com_as_duas_fica_sem_a_ia(self):
        today, other = self.another_day()
        t = self.summary({today: {"calls": 2, "custo_usd": 0.2, "entities": {"correria.gemini": 1, "correria.claude": 1}, "custo_tipos": {"chat": {"usd": 0.2, "tokens": 2000}}},
                         other: {"calls": 1, "custo_usd": 0.1, "custo_tipos": {"chat": {"usd": 0.1, "tokens": 1000}}}})
        self.assertEqual(t, {"chat": {"usd": 0.3, "tokens": 3000, "chamadas": 0, "ias": {}}}, "as duas, ou dia sem as entidades: «IA não anotada»")

    def test_o_que_ja_tem_a_ia_nao_conta_duas_vezes(self):
        t = self.summary({S.day_usage(): {"calls": 4, "custo_usd": 0.7, "entities": {"correria.claude": 4},
                                       "custo_tipos": {"ler": {"usd": 0.5, "tokens": 5000, "chamadas": 3, "ias": {"claude": {"usd": 0.4, "tokens": 4000, "chamadas": 3}}},
                                                       "caixa": {"usd": 0.2, "tokens": 800, "chamadas": 1, "ias": {"claude": {"usd": 0.2, "tokens": 800, "chamadas": 1}}}}}})
        self.assertEqual(t["ler"]["ias"], {"claude": {"usd": 0.5, "tokens": 5000, "chamadas": 3}}, "só o que faltava vai para o Claude")
        self.assertEqual(t["caixa"]["ias"], {"claude": {"usd": 0.2, "tokens": 800, "chamadas": 1}}, "o que já tinha a IA fica como está")


class WithCorreria(unittest.TestCase):
    """O server.py de verdade, sem a IA simulada: um Home Assistant de mentira (com uma tarefa de IA) e o CorrerIA de mentira."""

    def setUp(self):
        self.ha = FakeServer({"/services/ai_task/generate_data": (200, {"service_response": {"data": WAS_READ}}),
                                 "/states": (200, [{"entity_id": "ai_task.ia_da_casa", "attributes": {"friendly_name": "IA da casa", "supported_features": 2}}])})
        self.addCleanup(self.ha.close)
        self.cr = FakeCorreria()
        self.addCleanup(self.cr.close)
        self.file = central(os.path.join(temp_folder(), "correria", "central.json"), self.cr.url)
        for target, v in (("IA_MOCK", False), ("TOKEN", "token-teste"), ("HA_API", self.ha.url), ("HUB_FILE", self.file)):
            p = mock.patch.object(S, target, v)
            p.start()
            self.addCleanup(p.stop)
        self.adjust(correria=True)

    def adjust(self, **aj):
        d = S.empty()
        d["ajustes"].update(aj)
        S.save(d, version=False)

    def ha_requests(self):
        return [p for p in self.ha.requests if p[1].startswith("/services/ai_task/")]


class TestOnServer(WithCorreria):
    def test_as_caixas_com_e_sem_o_central_json_e_a_opcao(self):
        names = lambda: [(e["id"], e["nome"]) for e in S.ia_status(S.load())["entidades"]]
        self.assertEqual(names(), [("ai_task.ia_da_casa", "IA da casa"), ("correria.claude", "Claude (pelo CorrerIA)"), ("correria.gemini", "Gemini (pelo CorrerIA)")],
                         "as do Home Assistant e, no fim, as do CorrerIA pelo nome do central.json")
        self.assertTrue(S.ia_status(S.load())["pronta"])
        os.remove(self.file)
        self.assertEqual(names(), [("ai_task.ia_da_casa", "IA da casa")], "sem o central.json")
        central(self.file, self.cr.url, ia=("correria.gemini",))
        self.assertEqual(names()[1:], [("correria.gemini", "Gemini (pelo CorrerIA)")], "só o que o central.json lista")
        self.adjust(correria=False)
        self.assertEqual(names(), [("ai_task.ia_da_casa", "IA da casa")], "a opção CorrerIA desligada")
        with mock.patch.object(S, "IA_MOCK", True):
            self.adjust(correria=True)
            self.assertEqual([e["id"] for e in S.ia_status(S.load())["entidades"]], ["ai_task.simulada", "correria.gemini"], "com a IA simulada (os visuais)")

    def test_fora_do_home_assistant_so_o_correria(self):
        with mock.patch.object(S, "TOKEN", None):
            self.adjust(correria=True, ia_entidade="correria.claude")
            st = S.ia_status(S.load())
            self.assertEqual(([e["id"] for e in st["entidades"]], st["pronta"]), (["correria.claude", "correria.gemini"], True))
            self.assertTrue(S.is_ai_available(S.load()))
            self.adjust(correria=True)
            st = S.ia_status(S.load())
            self.assertEqual((st["pronta"], st["motivo"]), (False, "Nenhuma IA configurada no Home Assistant."),
                             "sem escolher, vale a padrão do Home Assistant, que não há")
            self.assertTrue(st["sem_ia"], "1.171.0: o cartão IA mostra o Como configurar")
            self.assertFalse(S.is_ai_available(S.load()))
            self.adjust(correria=False)
            self.assertEqual(S.ia_status(S.load())["motivo"], "Fora do Home Assistant a leitura por IA não funciona.")
        with mock.patch.object(S, "ha_request", side_effect=S.HaError("Sem resposta do Home Assistant.")):
            self.adjust(correria=True)
            st = S.ia_status(S.load())
            self.assertEqual((st["motivo"], len(st["entidades"])), ("Sem resposta do Home Assistant.", 2), "o Home Assistant fora: as do CorrerIA continuam na caixa")

    def test_a_escolhida_que_saiu_nunca_vira_outra(self):
        self.adjust(correria=True, ia_entidade="correria.claude")
        self.assertTrue(S.is_ai_available(S.load()))
        os.remove(self.file)
        st = S.ia_status(S.load())
        msg = "O Claude pelo CorrerIA não está mais disponível. Ligue em Mais › Configurações › Integrações › CorrerIA e confira as Chaves para os módulos no CorrerIA."
        self.assertEqual((st["pronta"], st["motivo"], st["selecionada"]), (False, msg, "correria.claude"))
        self.assertFalse(S.is_ai_available(S.load()))
        with self.assertRaises(ValueError) as e:
            S.ai_read({"modo": "auto", "texto": "farmácia 32,50"})
        self.assertEqual(str(e.exception), msg)
        self.assertEqual((self.ha_requests(), self.cr.requests), ([], []), "nem o Home Assistant nem o CorrerIA")
        # a opção desligada: o mesmo
        central(self.file, self.cr.url)
        self.adjust(correria=False, ia_entidade="correria.claude")
        self.assertEqual(S.ia_status(S.load())["motivo"], msg)
        with self.assertRaises(ValueError):
            S.ai_read({"modo": "auto", "texto": "x"})
        self.assertEqual((self.ha_requests(), self.cr.requests), ([], []))
        # a do Home Assistant que saiu: o texto de antes
        self.adjust(correria=True, ia_fotos="ai_task.que_saiu")
        self.assertEqual(S.ia_status(S.load())["motivo"], "A IA escolhida não está mais no Home Assistant.")

    def test_1_173_0_a_caixa_de_pesquisar_so_com_o_correria_que_pesquisa(self):
        """As entidades dizem pesquisar só com o gerar.pesquisar do central.json; a escolhida para pesquisar pelo CorrerIA, sem ele, é a escolhida
        que saiu."""
        research = lambda: [(e["id"], e.get("pesquisar")) for e in S.ia_status(S.load())["entidades"]]
        self.assertEqual(research(), [("ai_task.ia_da_casa", None), ("correria.claude", None), ("correria.gemini", None)], "o CorrerIA antigo")
        central(self.file, self.cr.url, gerar={"rota": "/api/central/gerar", "pesquisar": True})
        self.assertEqual(research(), [("ai_task.ia_da_casa", None), ("correria.claude", True), ("correria.gemini", True)])
        self.adjust(correria=True, ia_pesquisa="correria.gemini")
        st = S.ia_status(S.load())
        self.assertEqual((st["pronta"], st["motivo"]), (True, None))
        central(self.file, self.cr.url)  # o CorrerIA voltou a ser o antigo
        st = S.ia_status(S.load())
        self.assertEqual((st["pronta"], st["motivo"], "sem_ia" in st), (False, C.has_left("correria.gemini"), False))
        self.adjust(correria=True, ia_entidade="correria.gemini")
        self.assertTrue(S.ia_status(S.load())["pronta"], "para conversar, o mesmo Gemini continua valendo")
        self.adjust(correria=True, ia_pesquisa="ai_task.ia_da_casa")
        self.assertTrue(S.ia_status(S.load())["pronta"], "a do Home Assistant, como antes")

    def test_1_173_0_a_pesquisa_pelo_correria(self):
        """O pedido de pesquisar pelo CorrerIA leva "pesquisar": true e nenhum anexo; a vazia é a de conversar, que pelo CorrerIA pesquisa só quando
        o CorrerIA pesquisa; com o antigo, a escolhida para pesquisar saiu e nada vai."""
        central(self.file, self.cr.url, gerar={"rota": "/api/central/gerar", "pesquisar": True})
        self.adjust(correria=True, ia_entidade="ai_task.ia_da_casa", ia_pesquisa="correria.claude")
        S.ai_task(S.load(), "beneficios", "GerencIA: ler benefícios", "Pesquise.", [(JPG, "image/jpeg")], usage_info="pesquisa")
        body = self.cr.requests[-1][2]
        self.assertEqual((body["ia"], body.get("pesquisar"), "anexos" in body), ("correria.claude", True, False))
        # o preço do kWh (uma das buscas na web), pela de pesquisar
        self.cr.answer = lambda c: (200, {"data": {"preco_kwh": 0.98, "fonte": "https://exemplo.invalid/t"}, "uso": USAGE}, {})
        with mock.patch.object(S, "_energy_write", lambda c: None):
            S.energy_fetch_price("Campinas, SP")
        self.assertEqual((self.cr.requests[-1][2]["task_name"], self.cr.requests[-1][2].get("pesquisar")), ("GerencIA: Preço da energia (kWh)", True))
        self.assertEqual(self.ha_requests(), [], "nada pelo Home Assistant")
        # a de conversar e sem ler fotos: sem o pesquisar
        self.cr.answer = lambda c: (200, {"data": {"resposta": "ok"}, "uso": USAGE}, {})
        self.adjust(correria=True, ia_entidade="correria.gemini")
        S.ai_task(S.load(), "chat", "GerencIA: conversa", "Oi")
        self.assertNotIn("pesquisar", self.cr.requests[-1][2])
        # a de pesquisar vazia é a de conversar: pelo CorrerIA que pesquisa, com o pesquisar
        p = {}
        self.assertEqual((S.ai_research(S.load(), p), p), (True, {"entity_id": "correria.gemini"}))
        S.ai_task(S.load(), "beneficios", "GerencIA: explicar benefício", "Pesquise.", usage_info="pesquisa")
        self.assertEqual((self.cr.requests[-1][2]["ia"], self.cr.requests[-1][2].get("pesquisar")), ("correria.gemini", True))
        # o CorrerIA antigo: a de conversar pesquisa como antes (sem o pesquisar); a escolhida para pesquisar saiu
        central(self.file, self.cr.url)
        self.assertIs(S.ai_research(S.load(), {}), False)
        S.ai_task(S.load(), "beneficios", "GerencIA: explicar benefício", "Pesquise.", usage_info="pesquisa")
        self.assertNotIn("pesquisar", self.cr.requests[-1][2])
        self.adjust(correria=True, ia_pesquisa="correria.claude")
        n = len(self.cr.requests)
        with self.assertRaises(S.CentralError) as e:
            S.ai_task(S.load(), "beneficios", "GerencIA: explicar benefício", "Pesquise.", usage_info="pesquisa")
        self.assertEqual((e.exception.code, str(e.exception)), ("gone", C.has_left("correria.claude")))
        self.assertEqual(len(self.cr.requests), n, "nada foi pedido, nem outra IA no lugar")
        # pelo Home Assistant, nada muda
        self.adjust(correria=True, ia_pesquisa="ai_task.ia_da_casa")
        p = {}
        self.assertEqual((S.ai_research(S.load(), p), p), (False, {"entity_id": "ai_task.ia_da_casa"}))

    def test_1_173_0_o_mes_da_tabela_de_precos_no_uso(self):
        """O record_usage guarda o precos_de no dia; o usage_summary põe o do último dia deste mês que trouxe um em month.precos_de; o de outro mês
        fica fora; sem nenhum, nada."""
        S.DATABASE.delete("uso_ia")
        self.addCleanup(S.DATABASE.delete, "uso_ia")
        day = {"v": "2026-11-02"}
        with mock.patch.object(S, "publish_usage_of_sensor", lambda: None), \
                mock.patch.object(S, "day_usage", lambda ts=None: day["v"]):
            S.record_usage("ler", "correria.claude", 0, 0, 0, 1.0, "ok", usage=dict(USAGE))
            self.assertNotIn("precos_de", S.usage_summary()["month"], "sem ele, nada")
            S.record_usage("ler", "correria.claude", 0, 0, 0, 1.0, "ok", usage=dict(USAGE, precos_de="2026-10"))
            self.assertEqual(S.DATABASE.read("uso_ia")["days"]["2026-11-02"]["precos_de"], "2026-10", "guardado no dia")
            day["v"] = "2026-11-20"
            S.record_usage("chat", "correria.gemini", 0, 0, 0, 1.0, "ok", usage=dict(USAGE, precos_de="2026-11"))
            day["v"] = "2026-11-05"
            S.record_usage("chat", "correria.gemini", 0, 0, 0, 1.0, "ok", usage=dict(USAGE))
            S.record_usage("chat", "ai_task.x", 400, 40, 0, 1.0, "ok")
            day["v"] = "2026-11-24"
            self.assertEqual(S.usage_summary()["month"]["precos_de"], "2026-11", "o do último dia do mês que trouxe um")
            day["v"] = "2026-12-01"
            self.assertNotIn("precos_de", S.usage_summary()["month"], "o de novembro não vale em dezembro")

    def test_texto_pelo_claude(self):
        self.adjust(correria=True, ia_entidade="correria.claude")
        r = S.ai_read({"modo": "auto", "dica": "caixa", "texto": "farmácia 32,50"})
        self.assertEqual(([(l["descricao"], l["valor"]) for l in r["lancamentos"]], r["entidade"]), ([("Farmácia", 32.5)], "correria.claude"))
        _, hdr, body = self.cr.requests[-1]
        self.assertEqual((hdr["Authorization"], hdr["X-App"]), ("Bearer " + S.CORRERIA.key(), "gerencia"), "a chave do correria.json daqui")
        self.assertEqual((body["ia"], body["task_name"], "anexos" in body), ("correria.claude", "GerencIA: ler lançamentos e investimentos", False))
        self.assertIn("farmácia 32,50", body["instructions"])
        self.assertTrue(body["instructions"].endswith(S.AI_MATERIAL_ONLY), "a guarda vale igual")
        self.assertEqual(self.ha_requests(), [], "o Home Assistant não é chamado")

    def test_foto_pelo_gemini_vai_em_base64(self):
        self.adjust(correria=True, ia_entidade="ai_task.ia_da_casa", ia_fotos="correria.gemini")
        r = S.ai_read({"modo": "auto", "anexos": [{"b64": B64}] * 2})
        self.assertEqual(r["entidade"], "correria.gemini")
        body = self.cr.requests[-1][2]
        self.assertEqual(body["anexos"], [{"nome": f"arquivo-{i}.jpg", "tipo": "image/jpeg", "base64": base64.b64encode(JPG).decode()} for i in (1, 2)])
        self.assertNotIn("attachments", body)
        folder = os.path.join(S.MEDIA_ROOT, S.AI_TMP_REPORT)
        self.assertEqual(os.listdir(folder) if os.path.isdir(folder) else [], [], "nada na pasta media")
        S.ai_read({"modo": "auto", "texto": "x"})
        self.assertEqual(len(self.ha_requests()), 1, "o texto, pela IA de conversar do Home Assistant")

    def test_pdf_de_erro_no_correria_nao_tenta_o_texto(self):
        self.adjust(correria=True, ia_fotos="correria.claude")
        self.cr.answer = lambda c: (503, {"erro": "Fora do ar."}, {})
        pdf = "data:application/pdf;base64," + base64.b64encode(file("fatura-azul.pdf")).decode()
        with self.assertRaises(ValueError) as e:
            S.ai_read({"modo": "auto", "anexo": {"b64": pdf}})
        self.assertEqual(str(e.exception), "A IA pelo CorrerIA não respondeu. Tente de novo.")
        self.assertEqual(len(self.cr.requests), 1, "o Claude e o Gemini leem PDF: não tenta o texto do PDF")
        self.assertEqual(self.cr.requests[0][2]["anexos"][0]["tipo"], "application/pdf")

    def test_a_fatura_do_email_vai_pelo_correria(self):
        self.adjust(correria=True, ia=True, email=True, email_de=["bancoazul.com.br"], email_aviso=False, ia_fotos="correria.gemini")
        S.DATABASE.delete("faturas")
        real = S.ha_request

        def ha(method, full_path, body=None, timeout=20):
            if full_path.startswith("/services/imap/fetch_part"):
                return response_fetch_part(file("fatura-azul.pdf"))
            return real(method, full_path, body, timeout)
        with mock.patch.object(S, "ha_request", ha):
            eid = S.email_arrived(event(uid="777"))
        it = [x for x in S.read_emails()["itens"] if x["id"] == eid][0]
        self.assertEqual((it["estado"], it["resultado"]["lancamentos"][0]["descricao"]), ("conferir", "Farmácia"))
        a = self.cr.requests[-1][2]["anexos"]
        self.assertEqual((len(a), a[0]["tipo"], base64.b64decode(a[0]["base64"])), (1, "application/pdf", file("fatura-azul.pdf")))
        self.assertEqual(self.ha_requests(), [])

    def test_conversa_e_dicas_pelo_correria(self):
        self.adjust(correria=True, ia_entidade="correria.claude")
        self.cr.answer = lambda c: (200, {"data": {"resposta": "Oi, Ana.", "lancamentos": []}, "uso": USAGE}, {})
        S.ai_task(S.load(), "chat", "GerencIA: conversa", "Oi", [(JPG, "image/jpeg")])
        self.assertEqual((self.cr.requests[-1][2]["ia"], len(self.cr.requests[-1][2]["anexos"])), ("correria.claude", 1), "a Conversa com foto")
        self.cr.answer = lambda c: (200, {"data": {"planos": []}}, {})
        self.assertEqual(S.ai_generate(S.load(), "GerencIA: preços", "Leia os preços."), {"planos": []}, "as dicas")
        self.assertEqual(self.ha_requests(), [])

    def test_o_custo_de_cada_tipo_no_mes(self):
        """O custo e os tokens de cada tipo no mês, para a lista do Uso da IA; o que vai pelo Home Assistant (sem custo) e o mês passado ficam fora."""
        import unittest.mock as mock
        self.addCleanup(S.DATABASE.delete, "uso_ia")
        S.DATABASE.write("uso_ia", {"days": {"2000-01-01": {"calls": 1, "custo_usd": 9, "custo_tipos": {"ler": {"usd": 9, "tokens": 9}}}}})
        with mock.patch.object(S, "publish_usage_of_sensor", lambda: None):
            self.assertEqual(S.usage_summary()["month"]["custo_tipos"], {}, "vazio")
            S.record_usage("ler", "correria.claude", 0, 0, 0, 1.0, "ok", usage={"entrada": 100, "saida": 20, "custo_usd": 0.01})
            self.assertEqual(S.usage_summary()["month"]["custo_tipos"], {"ler": {"usd": 0.01, "tokens": 120, "chamadas": 1, "ias": {"claude": {"usd": 0.01, "tokens": 120, "chamadas": 1}}}}, "um")
            S.record_usage("ler", "correria.claude", 0, 0, 0, 1.0, "ok", usage={"entrada": 50, "saida": 30, "custo_usd": 0.02})
            S.record_usage("chat", "correria.gemini", 0, 0, 0, 1.0, "ok", usage={"entrada": 10, "saida": 5, "custo_usd": 0.001})
            S.record_usage("chat", "ai_task.x", 400, 40, 0, 1.0, "ok")
            # Com quantos pedidos e de qual IA (o Agrupar por do custo)
            self.assertEqual(S.usage_summary()["month"]["custo_tipos"], {
                "ler": {"usd": 0.03, "tokens": 200, "chamadas": 2, "ias": {"claude": {"usd": 0.03, "tokens": 200, "chamadas": 2}}},
                "chat": {"usd": 0.001, "tokens": 15, "chamadas": 1, "ias": {"gemini": {"usd": 0.001, "tokens": 15, "chamadas": 1}}}}, "vários")
            self.assertEqual([S.request_ai(x) for x in ("correria.claude", "ai_task.google_ai_task", "", None, "ai_task.openai", "correria.chatgpt", "ai_task.outra")],
                             ["claude", "gemini", "", "", "chatgpt", "chatgpt", ""])

    def test_uso_da_ia_com_os_tokens_e_o_custo(self):
        self.adjust(correria=True, ia_entidade="correria.claude")
        u0 = S.usage_summary()["today"]
        S.ai_read({"modo": "auto", "texto": "x"})
        c = S.usage_summary()["recent"][0]
        self.assertEqual((c["entity"], c["tokens"], c["custo_usd"], c["result"]), ("correria.claude", 1500, 0.0042, "ok"), "os tokens de verdade e o custo")
        u = S.usage_summary()
        self.assertAlmostEqual(u["today"]["custo_usd"] - u0.get("custo_usd", 0), 0.0042, 6)
        self.assertGreaterEqual(u["month"]["custo_usd"], 0.0042)
        self.assertEqual(u["today"]["entities"].get("correria.claude", 0) - u0["entities"].get("correria.claude", 0), 1)
        # o limite do dia conta como sem cota; o erro fica com o texto
        self.cr.answer = lambda c: (429, {"erro": "Limite.", "espera": 700}, {})
        with self.assertRaises(ValueError) as e:
            S.ai_read({"modo": "auto", "texto": "x"})
        self.assertEqual(str(e.exception), "O limite do dia no CorrerIA acabou. Tente de novo em 12 min.")
        c = S.usage_summary()["recent"][0]
        self.assertEqual((c["result"], c["error"], "custo_usd" in c), ("cota", "O limite do dia no CorrerIA acabou. Tente de novo em 12 min.", False))
        self.assertGreaterEqual(S.usage_summary()["today"]["quota"], 1)
        # pelo Home Assistant, os tokens continuam estimados e sem custo
        self.adjust(correria=True)
        S.ai_read({"modo": "auto", "texto": "x"})
        self.assertNotIn("custo_usd", S.usage_summary()["recent"][0])

    def test_1_227_0_o_chatgpt(self):
        """O ChatGPT do CorrerIA nas caixas das IAs e na fala para texto, com o custo dele no Uso da IA."""
        pcm, home = b"\0\1" * 8000, [{"id": "stt.casa", "nome": "Voz da casa", "idioma": "pt-BR", "assistentes": ["Casa"], "preferido": True}]
        central(self.file, self.cr.url, ia=("correria.claude", "correria.gemini", "correria.chatgpt"))
        with_speeches(self.file, "correria.gemini", "correria.chatgpt")
        with mock.patch.object(S.VOICE_PT, "options", lambda: list(home)):
            self.adjust(correria=True, ia_entidade="correria.chatgpt", voz_motor="correria.chatgpt")
            st = S.spoken_status()
            self.assertEqual([o["id"] for o in st["opcoes"]], ["stt.casa", "correria.gemini", "correria.chatgpt"])
            self.assertEqual((st["pronta"], st["motor"], st["escolha_sumiu"]), (True, "correria.chatgpt", False))
            self.cr.answer = lambda body: (200, {"texto": "Gastei 45 reais no mercado.", "uso": USAGE}, {})
            self.assertEqual(S.spoken_text(pcm)["texto"], "Gastei 45 reais no mercado.")
            self.assertEqual((self.cr.requests[-1][0], self.cr.requests[-1][2]["ia"]), ("/api/central/transcrever", "correria.chatgpt"))
        self.cr.answer = lambda c: (200, {"data": {"planos": []}, "uso": USAGE}, {})
        self.assertEqual(S.ai_generate(S.load(), "GerencIA: preços", "Leia os preços."), {"planos": []})
        self.assertEqual(self.cr.requests[-1][2]["ia"], "correria.chatgpt")
        self.assertEqual([c["entity"] for c in S.usage_summary()["recent"][:2]], ["correria.chatgpt", "correria.chatgpt"])
        self.assertIn("chatgpt", S.usage_summary()["month"]["custo_tipos"]["voz"]["ias"])

    def test_1_197_0_falar_pelo_gemini(self):
        """O Gemini do CorrerIA na fala para texto: mais uma opção da lista, só para quem a escolhe; o áudio vai ao CorrerIA, e
        os tokens e o custo ficam no Uso da IA."""
        pcm, home = b"\0\1" * 8000, [{"id": "stt.casa", "nome": "Voz da casa", "idioma": "pt-BR", "assistentes": ["Casa"], "preferido": True}]
        with mock.patch.object(S.VOICE_PT, "options", lambda: list(home)):
            ids = lambda: [(o["id"], o["nome"]) for o in S.spoken_status()["opcoes"]]  # noqa: E731
            self.assertEqual(ids(), [("stt.casa", "Voz da casa")], "o CorrerIA sem a chave do Gemini")
            with_speech(self.file)
            self.assertEqual(ids()[1:], [("correria.gemini", "Gemini (pelo CorrerIA)")])
            self.assertEqual(S.spoken_status()["motor"], "stt.casa", "o automático nunca é o Gemini")
            self.adjust(correria=True, voz_motor="correria.gemini")
            st = S.spoken_status()
            self.assertEqual((st["pronta"], st["motor"], st["nome"], st["selecionada"], st["escolha_sumiu"]),
                             (True, "correria.gemini", "Gemini (pelo CorrerIA)", "correria.gemini", False))
            self.cr.answer = lambda body: (200, {"texto": "Gastei 45 reais no mercado.", "uso": USAGE}, {})
            self.assertEqual(S.spoken_text(pcm), {"texto": "Gastei 45 reais no mercado.", "nome": "Gemini (pelo CorrerIA)"})
            route, _, body = self.cr.requests[-1]
            self.assertEqual((route, base64.b64decode(body["audio"])), ("/api/central/transcrever", pcm))
            c = S.usage_summary()["recent"][0]
            self.assertEqual((c["kind"], c["entity"], c["tokens"], c["custo_usd"], c["result"]), ("voz", "correria.gemini", 1500, 0.0042, "ok"))
            for response, text, end in (((200, {"texto": " ", "uso": USAGE}, {}), "Não entendi. Tente de novo, mais perto do microfone.", "ok"),
                                           ((429, {"espera": 120}, {}), "O limite do dia no CorrerIA acabou. Tente de novo em 2 min.", "cota"),
                                           ((503, {}, {}), "O Gemini pelo CorrerIA não respondeu. Tente de novo.", "erro")):
                self.cr.answer = lambda body, r=response: r
                with self.assertRaises(ValueError) as e:
                    S.spoken_text(pcm)
                self.assertEqual((str(e.exception), S.usage_summary()["recent"][0]["result"]), (text, end))
            self.adjust(correria=False, voz_motor="correria.gemini")
            st = S.spoken_status()
            self.assertEqual((st["motor"], st["selecionada"], st["escolha_sumiu"], [o["id"] for o in st["opcoes"]]), ("stt.casa", "", True, ["stt.casa"]),
                             "a escolhida que saiu: o automático, e a tela diz")
        with mock.patch.object(S.VOICE_PT, "options", lambda: []):  # sem fala para texto no Home Assistant
            self.adjust(correria=True)
            st = S.spoken_status()
            self.assertEqual((st["pronta"], [o["id"] for o in st["opcoes"]]), (False, ["correria.gemini"]), "dá para escolher o Gemini")
            self.adjust(correria=True, voz_motor="correria.gemini")
            self.assertTrue(S.spoken_status()["pronta"])

    def test_o_caminho_unico(self):
        """Toda chamada à IA passa pelo ia_chamar: um lugar só chama o ai_task.generate_data e monta os anexos da pasta media."""
        source = facade.source(os.path.dirname(S.__file__))
        self.assertEqual(source.count("/services/ai_task/generate_data"), 1)
        self.assertEqual(source.count("media-source://media_source/local/"), 1)
        self.assertEqual(source.count("central_ai.generate("), 1)


class Patience(unittest.TestCase):
    def test_the_house_waits_as_long_as_it_wants(self):
        """O Esperar a IA por até, do CorrerIA, vale aqui: na central e na IA do Home Assistant."""
        folder = temp_folder(self) if temp_folder.__code__.co_argcount else temp_folder()
        central, house = os.path.join(folder, "central.json"), os.path.join(folder, "casa.json")
        self.assertEqual(C.patience(central, 240), 240, "sem o CorrerIA")
        for minutes, expected in ((10, 630), (0, 240), (1, 240), (99, 240), ("10", 240), (True, 240)):
            with open(house, "w", encoding="utf-8") as f:
                json.dump({"ia_espera": minutes}, f)
            self.assertEqual(C.patience(central, 240), expected, minutes)


if __name__ == "__main__":
    unittest.main()
