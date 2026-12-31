"""O central_ai.py sozinho (o mesmo arquivo do GerencIA; igual nos apps em Python, como o lib/correria.js dos apps em Node), contra um CorrerIA de
mentira em 127.0.0.1: o central.json, as opções, o corpo e os cabeçalhos, os anexos, o url e depois o ip_url, o tempo esgotado, cada erro e a
escolhida que saiu. 1.188.0 (o do GerencIA 1.173.0): o pesquisar. Dados inventados."""
import base64
import importlib
import json
import os
import tempfile
import time
import unittest

importlib.import_module("_boot")  # o caminho do app, também com este arquivo sozinho
from shared import central_ai as C
from test_u_central import FakeCorreria
from support import free_port

JPG = b"\xff\xd8\xff\xe0" + b"\1" * 300 + b"\xff\xd9"
B64 = "data:image/jpeg;base64," + base64.b64encode(JPG).decode()
WAS_READ = {"itens": [{"nome": "Cafeteira da Ana", "valor": 250}]}
USAGE = {"entrada": 1200, "saida": 300, "custo_usd": 0.0042}


def central(file, url, ip_url=None, ia=("correria.claude", "correria.gemini"), route="/api/central/gerar", generate=None):
    os.makedirs(os.path.dirname(file), exist_ok=True)
    names = {"correria.claude": "Claude (pelo CorrerIA)", "correria.gemini": "Gemini (pelo CorrerIA)"}
    with open(file, "w", encoding="utf-8") as f:
        json.dump({"versao": 1, "url": url, "ip_url": ip_url, "gerar": generate or {"rota": route},
                   "ia": [{"id": i, "nome": names[i], "modelo": "modelo-" + i[9:]} for i in ia]}, f)
    return file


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


class Slow(FakeCorreria):
    """Responde depois de um tempo (o tempo esgotado do lado de cá)."""

    def __init__(self, seconds):
        super().__init__()
        self.answer = self.slowly
        self.seconds = seconds
        self.srv.handle_error = lambda *a: None  # quem pediu já desistiu: escrever a resposta falha, e tudo bem

    def slowly(self, body):
        time.sleep(self.seconds)
        return 200, {"data": "tarde"}, {}


class Module(unittest.TestCase):
    def setUp(self):
        self.file = os.path.join(tempfile.mkdtemp(prefix="inv-central-"), "correria", "central.json")
        self.cr = FakeCorreria()
        self.addCleanup(self.cr.close)
        self.cr.answer = lambda body: (200, {"data": WAS_READ, "ia": body["ia"], "modelo": "modelo-x", "uso": USAGE}, {})
        self.logs = []

    def generate(self, ia="correria.claude", request=None, files=(), timeout=5):
        return C.generate(self.file, ia, "chave-de-teste-1234", "inventario", request or {"task_name": "t", "instructions": "i"}, files,
                       timeout=timeout, log=self.logs.append)

    def error(self, response, **kw):
        self.cr.answer = response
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
        self.assertEqual(C.file("/share/inventario"), os.path.join("/share", "correria", "central.json"))
        self.assertEqual(C.file("/share/inventario/"), os.path.join("/share", "correria", "central.json"))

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
        central(self.file, self.cr.url, ia=("correria.gemini",))
        self.assertEqual(C.options(self.file), [{"id": "correria.gemini", "nome": "Gemini (pelo CorrerIA)", "imagens": True, "central": True,
                                               "modelo": "modelo-gemini"}])
        self.assertFalse(C.is_central("ai_task.claude") or C.is_central(None) or C.is_central(["correria.claude"]))

    def test_espera_texto(self):
        for sec, txt in ((45, "45 s"), (44.2, "45 s"), (60, "1 min"), (700, "12 min"), (3600, "1 h"), (12000, "3 h 20 min"), ("90", "2 min"),
                         (0, ""), (-5, ""), (None, ""), ("depois", ""), (float("inf"), ""), (float("nan"), "")):
            self.assertEqual(C.wait_text(sec), txt, sec)

    def test_o_corpo_e_os_cabecalhos(self):
        central(self.file, self.cr.url)
        structure = {"itens": {"selector": {"object": {}}}}
        r = self.generate("correria.gemini", {"task_name": "InventarIA: ler foto", "instructions": "Leia.", "structure": structure, "entity_id": "ignorado"})
        self.assertEqual(r, {"data": WAS_READ, "ia": "correria.gemini", "modelo": "modelo-x", "uso": USAGE})
        full_path, hdr, body = self.cr.requests[-1][:3]
        self.assertEqual(full_path, "/api/central/gerar")
        self.assertEqual((hdr["Authorization"], hdr["X-App"]), ("Bearer chave-de-teste-1234", "inventario"))
        self.assertEqual(body, {"ia": "correria.gemini", "task_name": "InventarIA: ler foto", "instructions": "Leia.", "structure": structure},
                         "o mesmo pedido do ai_task.generate_data, sem o entity_id e sem anexos")
        self.assertFalse(any("chave-de-teste" in x for x in self.logs), "o log nunca tem a chave")
        self.cr.answer = lambda c: (200, {"data": "texto", "uso": {"entrada": "x", "saida": -3, "custo_usd": "0.5"}}, {})
        self.assertEqual(self.generate(), {"data": "texto", "ia": "correria.claude", "modelo": "", "uso": {"entrada": 0, "saida": 0, "custo_usd": 0.5}})

    def test_1_188_0_pesquisar(self):
        """O pesquisar só com o gerar.pesquisar true do central.json; o pedido leva "pesquisar": true e nenhum anexo (com eles, a central devolve
        400); sem o pesquisar no central.json (o CorrerIA antigo), é a escolhida que saiu e nada vai."""
        central(self.file, self.cr.url)
        self.assertNotIn("pesquisar", C.read(self.file), "o CorrerIA antigo")
        self.assertEqual([x.get("pesquisar") for x in C.options(self.file)], [None, None])
        for p, awaited in ((True, {"pesquisar": True}), ("sim", {}), (1, {}), (False, {})):
            central(self.file, self.cr.url, generate={"rota": "/api/central/gerar", "pesquisar": p})
            self.assertEqual({k: v for k, v in C.read(self.file).items() if k == "pesquisar"}, awaited, p)
        central(self.file, self.cr.url, generate={"rota": "/api/central/gerar", "pesquisar": True})
        self.assertEqual([(x["id"], x.get("pesquisar")) for x in C.options(self.file)], [("correria.claude", True), ("correria.gemini", True)])
        structure = {"preco": {"selector": {"number": {}}}}
        r = C.generate(self.file, "correria.gemini", "chave-de-teste-1234", "inventario", {"task_name": "InventarIA: preço de mercado", "instructions": "Busque.",
                    "structure": structure}, [(JPG, "image/jpeg")], timeout=5, log=self.logs.append, do_research=True)
        self.assertEqual(r["data"], WAS_READ)
        self.assertEqual(self.cr.requests[-1][2], {"ia": "correria.gemini", "task_name": "InventarIA: preço de mercado", "instructions": "Busque.",
                                                  "structure": structure, "pesquisar": True}, "sem os anexos")
        self.generate(files=[(JPG, "image/jpeg")])
        self.assertEqual(("pesquisar" in self.cr.requests[-1][2], len(self.cr.requests[-1][2]["anexos"])), (False, 1), "sem pesquisar: como antes")
        central(self.file, self.cr.url)
        n = len(self.cr.requests)
        with self.assertRaises(C.Err) as e:
            C.generate(self.file, "correria.claude", "k", "inventario", {"instructions": "Busque."}, do_research=True)
        self.assertEqual((e.exception.code, str(e.exception)), ("gone", C.has_left("correria.claude")))
        self.assertEqual(len(self.cr.requests), n, "nada foi pedido")
        self.generate()
        self.assertNotIn("pesquisar", self.cr.requests[-1][2], "o CorrerIA antigo, sem pesquisar: como antes")

    def test_o_mes_da_tabela_de_precos(self):
        # o precos_de do CorrerIA 1.141.0 passa quando é um mês
        central(self.file, self.cr.url)
        for pd, awaited in (("2026-11", {"precos_de": "2026-11"}), ("2026-13", {}), ("novembro", {}), (202611, {}), (None, {})):
            self.cr.answer = lambda c, pd=pd: (200, {"data": "texto", "uso": {"custo_usd": 0.5, "precos_de": pd}}, {})
            self.assertEqual(self.generate()["uso"], dict({"entrada": 0, "saida": 0, "custo_usd": 0.5}, **awaited), pd)

    def test_os_anexos_em_base64(self):
        central(self.file, self.cr.url)
        pdf = b"%PDF-1.4 nota inventada"
        self.generate(files=[(JPG, "image/jpeg"), (pdf, "application/pdf", "  nota   da tv.pdf "), (B64, "image/png")])
        self.assertEqual(self.cr.requests[-1][2]["anexos"], [
            {"nome": "arquivo-1.jpg", "tipo": "image/jpeg", "base64": base64.b64encode(JPG).decode()},
            {"nome": "nota da tv.pdf", "tipo": "application/pdf", "base64": base64.b64encode(pdf).decode()},
            {"nome": "arquivo-3.png", "tipo": "image/png", "base64": base64.b64encode(JPG).decode()}])
        n = len(self.cr.requests)
        self.assertEqual(len(C.attachments([(JPG, "image/jpeg")] * 60)), 60, "não há um máximo de arquivos")
        for files in ([(b"GIF", "image/bmp")], [("A" * (28 * 1024 * 1024), "image/jpeg")]):
            with self.assertRaises(C.Err) as e:
                self.generate(files=files)
            self.assertEqual((e.exception.code, str(e.exception)), ("invalid_format", C.limit_text(20)))
        self.assertEqual(len(self.cr.requests), n, "nada vai")
        self.assertEqual(C.attachments([(b"x", None)])[0]["tipo"], "image/jpeg", "sem o tipo: foto")

    def test_url_e_depois_o_ip_url(self):
        central(self.file, f"http://127.0.0.1:{free_port()}", self.cr.url)
        self.assertEqual(self.generate()["data"], WAS_READ, "o url não atende: vai pelo ip_url")
        central(self.file, self.cr.url, self.cr.url)
        self.generate()
        self.assertEqual(len(self.cr.requests), 2, "os dois iguais: uma vez só")

    def test_tempo_esgotado_nao_tenta_o_ip_url(self):
        slow = Slow(1.5)
        self.addCleanup(slow.close)
        central(self.file, slow.url, self.cr.url)
        with self.assertRaises(C.Err) as e:
            self.generate(timeout=0.4)
        self.assertEqual((e.exception.code, str(e.exception)), ("central_fora", C.OUT_MARK))
        self.assertEqual(len(self.cr.requests), 0, "o CorrerIA pode já estar gerando: não pede de novo")
        self.assertIn("a central não respondeu", self.logs[-1])

    def test_a_resposta_cortada_nao_pede_de_novo(self):
        """A resposta que se corta no meio: o CorrerIA já gerou, e pelo outro endereço a casa pagava duas vezes. O erro cortado vale pelo código."""
        clipped = FakeCorreria()
        self.addCleanup(clipped.close)
        clipped.answer = lambda c: (200, b'{"data": {', {"Content-Length": "5000"})
        central(self.file, clipped.url, self.cr.url)
        with self.assertRaises(C.Err) as e:
            self.generate()
        self.assertEqual((e.exception.code, str(e.exception)), ("central_fora", C.OUT_MARK))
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
            ((403, {"erro": "Os apps não podem usar as chaves."}, {}), ("central_negou", C.DENIED)),
            ((400, {"erro": "Anexo  grande demais."}, {}), ("central_recusou", "O CorrerIA recusou o pedido: Anexo grande demais.")),
            ((400, {}, {}), ("central_recusou", "O CorrerIA recusou o pedido.")),
            ((500, b"<html>", {}), ("central_fora", C.OUT_MARK)),
            ((200, b"nada de JSON", {}), ("formato", C.FORMAT)),
        ]
        for resp, awaited in cases:
            self.assertEqual(self.error(lambda c, r=resp: r), awaited, resp)
        self.assertIn("respondeu 400 (Anexo grande demais)", "\n".join(self.logs), "o log diz o status e o erro do CorrerIA")

    def test_a_escolhida_saiu(self):
        msg = C.has_left("correria.claude")
        self.assertEqual(self.error(lambda c: (200, {"data": 1}, {})), ("gone", msg), "sem o arquivo")
        with self.assertRaises(C.Err) as e:
            C.generate(None, "correria.gemini", "k", "inventario", {})
        self.assertEqual(str(e.exception), msg.replace("Claude", "Gemini"), "a opção CorrerIA desligada no app")
        self.assertEqual(self.cr.requests, [], "nada foi pedido")
        self.assertIn("O CorrerIA não está mais", C.has_left("outra"))


if __name__ == "__main__":
    unittest.main()
