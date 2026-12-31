"""Programar (coding_queue.py), do código baixado ao Sim, com o ajudante de verdade e os programas de mentira."""
import json
import shutil
import tempfile
import threading
import time
import unittest
import urllib.error
import unittest.mock as mock

from tests.test_helper import Workshop
from tests.test_board import Base, S, request_url
from tests.test_screen_read_only_connections import Screen166
from tests.test_screen_last_backup import HomeUpToDate
from integrations import coding_helper as A
from services import coding_queue as P

ANA = {"nome": "Ana", "login": "u-ana"}
READY = {"tem": True, "versao": "1", "logado": True}


class TheQueue(unittest.TestCase):
    """O coding_queue.py sozinho: o ajudante aqui é só quem assina."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.op, self.notices, self.time = {"ia": "auto", "fora": []}, [], [1_800_000_000.0]
        self.p = self.new_item()
        self.m = self.p.enter(json.dumps({"codigo": self.code(), "nome": "PC do escritório"}).encode())
        self.n = 0

    def new_item(self):
        return P.Coding(self.tmp, lambda: self.op, lambda *a: None, lambda p, t, x: self.notices.append((t, x)), lambda: self.time[0])

    def code(self):
        t = self.p.download("http://192.168.0.10:8443/")
        self.assertIn('\nADDRESS = "http://192.168.0.10:8443"', t)
        return t.split('\nCODE = "', 1)[1].split('"', 1)[0]

    def occasion(self, events=(), i_have=(), waits=0, p=None, **k):
        self.n += 1
        n, key = int(self.time[0] * 1000) + self.n, bytes.fromhex(self.m["chave"])
        body = json.dumps(dict({"v": A.VERSION, "espera": waits, "tenho": list(i_have), "eventos": list(events), "projetos": [{"id": "b" * 12, "nome": "Loja"}, {"id": "c" * 12, "nome": "Loja nova"}],
                                 "programas": {"claude": dict(READY, limites={"5h": {"resta": 40, "volta": 1}, "semana": {"resta": 20}}), "agy": dict(READY, limites={"5h": {"resta": 90}, "semana": {"resta": 62}}), "codex": {"tem": False}}}, **k)).encode()
        st, r, sig = (p or self.p).occasion(f"{self.m['id']}.{n}.{A.sign(key, 'pedido', 'vez', n, body)}", body)
        if st == 200:
            self.assertEqual(sig, A.sign(key, "resposta", "vez", n, r))
        return json.loads(r) if st == 200 else st

    def ev(self, pid, n, t, **d):
        return dict(d, id=pid, n=n, t=t)

    def end(self, pid, n, **d):
        return self.ev(pid, n, "fim", **dict({"texto": "Pronto.", "erro": "", "parou": False, "mudou": [{"nome": "a.js", "mais": 1, "menos": 0}], "dif": "+a", "enviar": []}, **d))

    def error(self, f, *a):
        with self.assertRaises(P.CodingError) as e:
            f(*a)
        return str(e.exception)

    def ped(self, i=0):
        return self.p.screen()["pedidos"][i]

    def test_o_codigo_vale_uma_vez(self):
        self.assertEqual(self.error(self.p.download, "192.168.0.1"), "O endereço começa com http:// ou https://, sem nada depois da porta.")
        self.error(self.p.download, 'http://a"b')
        c = self.code()
        self.time[0] += P.CODE_VALID
        send = lambda c: self.p.enter(json.dumps({"codigo": c}).encode())
        self.assertIsNone(send(c), "passou de 15 minutos")
        self.assertEqual((self.p.enter(b"x"), send("nada")), (None, None))
        for _ in range(25):
            send("chute")
        c = self.code()
        self.assertTrue(send(c), "os códigos errados de um estranho não deixam a pessoa para fora")
        self.assertIsNone(send(c))
        self.assertEqual(len(self.p.machines), 2)
        self.p.enter(json.dumps({"codigo": self.code(), "nome": "PC do escritório"}).encode())
        self.assertEqual(len(self.p.machines), 2, "o mesmo computador, de novo")
        for i in range(3):
            self.p.enter(json.dumps({"codigo": self.code(), "nome": f"PC {i}"}).encode())
        self.p.download("http://a.b")  # não há um máximo que uma casa alcance
        with mock.patch.object(P, "MAX_MACHINES", 5):
            self.assertIn("Já são 5", self.error(self.p.download, "http://a.b"))

    def test_so_quem_assina(self):
        self.assertEqual((self.p.occasion("", b"{}")[0], self.p.occasion(None, b"{}")[0], self.p.occasion(f"{self.m['id']}.{int(self.time[0] * 1000)}.{'0' * 64}", b"{}")[0]), (401, 401, 401))
        self.assertEqual(self.occasion(), {})
        self.n -= 1
        self.assertEqual(self.occasion(), 409, "o mesmo pedido de novo")
        self.time[0] += 0
        key, n = bytes.fromhex(self.m["chave"]), 1_700_000_000_000
        st, r, _ = self.p.occasion(f"{self.m['id']}.{n}.{A.sign(key, 'pedido', 'vez', n, b'{}')}", b"{}")
        self.assertEqual((st, json.loads(r)["agora"] >= self.time[0] * 1000), (409, True))
        self.n += 5
        self.assertEqual(self.occasion(events=[{"id": 1}], projetos=[{}]), 400)

    def test_do_pedido_ao_envio(self):
        self.assertEqual(self.error(self.p.ask_for, "x", "b" * 12, "auto", ANA), P.NO_PC)
        self.occasion()
        self.assertEqual([self.error(self.p.ask_for, *a, ANA) for a in ((" ", "b" * 12, "auto"), ("x", "z", "auto"), ("x", "b" * 12, "codex"), ("x" * 100_001, "b" * 12, "auto"))],
                         ["Escreva o que fazer.", "Escolha um projeto.", "O Codex não está instalado nesse computador.", "O pedido passou de 100000 letras."])
        pid = self.p.ask_for("Corrige o total", "b" * 12, "auto", ANA)
        self.assertEqual((self.ped()["programa"], self.ped()["estado"], self.p.summary()), ("agy", "fila", {"tem": True, "ligado": True, "andando": 1}))
        self.assertIn("Já tem um pedido", self.error(self.p.ask_for, "x", "b" * 12, "auto", ANA))
        f = {"id": pid, "programa": "agy", "projeto": "b" * 12, "texto": "Corrige o total", "conversa": pid, "continua": False, "enviar": False}
        self.assertEqual((self.occasion(), self.occasion()), ({"fazer": [f]}, {"fazer": [f]}), "até o ajudante dizer que pegou")
        self.assertEqual(self.occasion([self.ev(pid, 1, "passo", texto="Leu a.js"), self.ev(pid, 2, "fala", texto="Achei.")], [pid]), {})
        self.assertEqual((self.ped()["estado"], [x["texto"] for x in self.ped()["passos"]]), ("fazendo", ["Leu a.js", "Achei."]))
        self.occasion([self.ev(pid, 2, "fala", texto="Achei.")], [pid])
        self.assertEqual(len(self.ped()["passos"]), 2, "o que chegou duas vezes conta uma")
        self.occasion([self.ev(pid, 3, "pede", k="k1", motivo="apagar", comando="rm x")], [pid])
        self.assertEqual((self.ped()["estado"], self.ped()["pede"]["comando"]), ("pede", "rm x"))
        self.assertEqual(self.error(self.p.answer, pid, True, ANA, "outra"), "Essa pergunta já foi respondida.")
        self.p.answer(pid, True, ANA, "k1")
        self.error(self.p.answer, pid, False, ANA, "k1")
        self.assertEqual((self.occasion((), [pid]), self.occasion((), [pid])), ({"dizer": [{"id": pid, "k": "k1", "sim": True}]}, {}))
        self.time[0] += 6
        self.assertEqual(self.occasion((), [pid]), {"dizer": [{"id": pid, "k": "k1", "sim": True}]}, "vai de novo até o ajudante confirmar")
        self.occasion([self.ev(pid, 4, "respondida", k="k1", sim=True)], [pid])
        self.assertEqual(self.ped()["estado"], "fazendo")
        self.occasion([self.end(pid, 5, enviar=[{"repo": "Loja", "n": 2}])], [pid])
        self.assertEqual((self.ped()["estado"], self.ped()["enviar"], self.ped()["tem_dif"], self.p.difference(pid)), ("pronto", [{"repo": "Loja", "n": 2}], True, "+a"))
        self.waits(lambda: len(self.notices) == 2)
        self.assertEqual({t for t, _ in self.notices}, {"Loja: posso apagar?", "Loja: pronto, posso enviar para o GitHub?"})
        new_item = self.p.answer(pid, True, ANA)
        self.assertEqual((self.occasion()["fazer"][0]["enviar"], self.occasion()["fazer"][0]["conversa"], self.occasion()["fazer"][0]["continua"], self.ped(1)["enviar"]), (True, pid, True, []))
        self.occasion([self.end(new_item, 6, dif="", mudou=[])], [new_item])
        self.assertEqual((self.p.difference(new_item), self.new_item().screen()["pedidos"][0]["texto"]), ("", "Pronto."), "guardado para depois de reiniciar")
        self.p.delete(new_item)
        self.assertEqual(self.error(self.p.delete, new_item), P.GONE)

    def waits(self, f):
        end = time.monotonic() + 10
        while not f():
            self.assertLess(time.monotonic(), end)
            time.sleep(0.01)

    def test_parar_com_o_computador_sem_sinal(self):
        """A tela já dizia «parado», mas o programa seguia mexendo no projeto quando a rede voltava."""
        self.occasion()
        a = self.p.ask_for("x", "b" * 12, "claude", ANA)
        self.occasion((), [a])
        self.time[0] += P.NO_SIGNAL
        self.p.stop(a)
        self.assertEqual(self.ped()["estado"], "parado")
        self.assertEqual((self.occasion((), [a]), self.occasion((), [a]), self.occasion()), ({"parar": [a]}, {}, {}), "ao voltar, o ajudante ainda está nele")

    def test_nao_parar_e_sumir(self):
        self.occasion()
        a = self.p.ask_for("x", "b" * 12, "claude", ANA)
        self.occasion([self.end(a, 1, enviar=[{"repo": "Loja", "n": 1}])], [a])
        self.p.answer(a, False, ANA)
        self.assertEqual((self.ped()["enviar"], self.error(self.p.answer, a, True, ANA)), ([], "Essa pergunta já foi respondida."))
        b = self.p.resume(a, "e agora", ANA)
        self.error(self.p.resume, a, " ", ANA)
        self.assertIn("Pare o pedido", self.error(self.p.delete, b))
        self.p.stop(b)
        self.assertEqual(self.ped()["estado"], "parado", "na fila, para na hora")
        self.p.stop(b)
        c = self.p.ask_for("x", "b" * 12, "claude", ANA)
        self.occasion((), [c])
        self.p.stop(c)
        self.assertEqual((self.ped()["parando"], self.occasion((), [c]), self.occasion((), [c])), (True, {"parar": [c]}, {}))
        self.occasion([self.end(c, 2, parou=True, texto="")], [c])
        self.assertEqual(self.ped()["estado"], "parado")
        d = self.p.ask_for("x", "b" * 12, "claude", ANA)
        self.occasion((), [d])
        self.occasion()
        self.assertEqual((self.ped()["estado"], self.ped()["erro"]), ("erro", P.CLOSED_EVENT))
        self.p.ask_for("x", "c" * 12, "claude", ANA)
        self.time[0] += P.NO_SIGNAL
        self.assertEqual(self.error(self.p.resume, d, "x", ANA), P.NO_PC)
        self.p.remove(self.m["id"])
        self.assertEqual((self.ped()["erro"], self.p.has()), ("O computador saiu do CorrerIA.", False))
        self.error(self.p.remove, self.m["id"])
        self.assertEqual(self.occasion(), 401)

    def test_os_liberados_e_a_ia_de_inicio(self):
        self.occasion()
        self.assertEqual((self.p.per_name("loja"), self.p.per_name("nova")), ("b" * 12, "c" * 12))
        self.assertIn("Os liberados: Loja, Loja nova", self.error(self.p.per_name, "padaria"))
        self.assertIn("Mais de um", self.error(self.p.per_name, "loj"))
        self.op["ia"] = "claude"
        self.assertEqual(self.p.choose(self.m["id"]), "claude")
        self.p.stop(self.p.ask_for("x", "c" * 12, "limite", ANA))
        self.assertEqual((self.ped()["programa"], self.p.requests.clear()), ("agy", None))
        self.op["ia"] = "codex"
        self.assertEqual(self.p.choose(self.m["id"]), "agy", "a escolhida não está pronta")
        a = self.p.ask_for("x", "b" * 12, "auto", ANA)
        self.occasion([self.end(a, 1, erro="Sem conta", texto="")], [a])
        t = self.p.for_ai()
        for x in ("PC do escritório: ligado", "- Claude Code: 5 horas: resta 40%, semana: resta 20%", "- Codex: não instalado", "liberados: Loja, Loja nova", "não deu: «x». Sem conta"):
            self.assertIn(x, t)
        self.op["fora"] = ["b" * 12, "c" * 12]
        self.assertEqual(self.error(self.p.resume, a, "x", ANA), "Esse projeto não está mais liberado.")
        self.assertIn("Nenhum projeto liberado", self.error(self.p.ask_for, "x", "b" * 12, "auto", ANA))
        self.assertEqual(self.error(self.p.per_name, "loja"), P.NO_PC)
        self.op["fora"] = []
        self.p.read_limits()
        self.assertEqual((self.occasion(), self.occasion()), ({"limites": True}, {}))
        self.occasion(programas={"claude": dict(READY, limites={}, unread=True), "agy": dict(READY, limites={})})
        self.assertIn("Claude Code: não consegui ler o limite\n- Antigravity: limite desconhecido", self.p.for_ai())
        self.occasion(programas={"claude": dict(READY, logado=False)})
        self.assertIn("claude auth login", self.error(self.p.ask_for, "x", "b" * 12, "claude", ANA))
        self.assertIn("Nenhum programa pronto", self.error(self.p.ask_for, "x", "b" * 12, "auto", ANA))

    def test_a_espera_acorda_e_a_guarda(self):
        self.occasion()
        came = []
        t = threading.Thread(target=lambda: came.append(self.occasion(waits=20)))
        t.start()
        time.sleep(0.1)
        self.p.ask_for("x", "b" * 12, "auto", ANA)
        t.join(5)
        self.assertEqual(len(came[0]["fazer"]), 1)
        self.p.stop(self.ped()["id"])
        with mock.patch.object(P, "STORES", 3):
            for i in range(5):
                self.p.stop(self.p.ask_for(f"x{i}", "b" * 12, "auto", ANA))
        self.assertEqual([p["pedido"] for p in self.p.screen()["pedidos"]], ["x4", "x3", "x2"])
        with mock.patch.object(A, "write", side_effect=OSError):
            self.p.stop(self.p.ask_for("y", "b" * 12, "auto", ANA))


class WithTheHelper(Workshop):
    """O pedido inteiro pela porta de fora do CorrerIA, com o Sim no fim."""

    def test_de_ponta_a_ponta(self):
        prog = P.Coding(self.tmp, lambda: {"ia": "auto", "fora": []}, lambda *a: None)
        self.swap(S, "PROG", prog)
        self.swap(A, "STOPPED", 1)
        self.swap(A, "WORKING", 1)
        hook = S.ThreadingHTTPServer(("127.0.0.1", 0), S.Webhook)
        threading.Thread(target=hook.serve_forever, daemon=True).start()
        self.addCleanup(hook.server_close)
        self.addCleanup(hook.shutdown)
        base = f"http://127.0.0.1:{hook.server_address[1]}"
        code = prog.download(base).split('\nCODE = "', 1)[1].split('"', 1)[0]
        conf = dict(A.enable(base, code), pastas=[self.root])
        with self.assertRaises(urllib.error.HTTPError) as e:
            A.enable(base, code)
        self.assertEqual(e.exception.code, 403)
        e.exception.close()
        self.swap(A, "find", lambda p: "faz: " + p)
        aj = A.Helper(conf, exe=lambda p: "faz: " + p)
        aj.adjustment = -3600_000  # o relógio do computador está uma hora atrasado
        t = threading.Thread(target=aj.loop, args=(lambda s: time.sleep(0.05),), daemon=True)
        t.start()
        self.addCleanup(t.join, 10)
        self.addCleanup(setattr, aj, "end", True)
        self.waits(lambda: (prog.screen()["maquinas"][0]["programas"].get("codex") or {}).get("limites"))
        self.assertLess(abs(aj.adjustment), 60_000)
        store = prog.per_name("Loja")
        pid = prog.ask_for("Corrige o total", store, "claude", ANA)
        ped = lambda: prog.screen()["pedidos"][0]
        self.waits(lambda: ped()["estado"] == "pronto")
        self.assertEqual((ped()["texto"], ped()["enviar"]), ("Pronto, os testes passaram.", [{"repo": "Loja", "n": 1}]))
        self.assertIn("+total = soma", prog.difference(pid))
        prog.resume(pid, "Envia", ANA)
        self.waits(lambda: ped()["estado"] == "pede")
        prog.answer(ped()["id"], False, ANA, ped()["pede"]["k"])
        self.waits(lambda: ped()["estado"] == "pronto")
        self.assertEqual(ped()["texto"], "Retomei s-1 deny")
        prog.ask_for("demora", store, "claude", ANA)
        self.waits(lambda: ped()["passos"])
        prog.stop(ped()["id"])
        self.waits(lambda: ped()["estado"] == "parado")
        self.assertEqual([request_url(base + r, "POST", {"a": 1})[0] for r in ("/ajudante/vez", "/ajudante/entrar", "/ajudante/outra")], [401, 403, 404])
        with mock.patch.object(P, "MAX_BODY", 3):
            self.assertEqual(request_url(base + "/ajudante/vez", "POST", {"a": 1})[0], 413)

    def waits(self, f, sec=40):
        end = time.monotonic() + sec
        while not f():
            self.assertLess(time.monotonic(), end, json.dumps(S.PROG.screen(), ensure_ascii=False)[:1500])
            time.sleep(0.05)


def home(t, clock=time.time):
    """O PROG numa pasta de mentira, com um computador ligado e dois projetos."""
    tmp = tempfile.mkdtemp()
    t.addCleanup(shutil.rmtree, tmp, True)
    p = P.Coding(tmp, S.PROG.options, lambda *a: None, clock=clock)
    for target, name, v in ((S, "PROG", p), (S.admin_only, "manages", mock.Mock(return_value=True))):
        m = mock.patch.object(target, name, v)
        m.start()
        t.addCleanup(m.stop)
    return p


def connect_pc(p, **programs):
    m = p.enter(json.dumps({"codigo": p.download("http://a.b").split('\nCODE = "', 1)[1].split('"', 1)[0], "nome": "PC do escritório"}).encode())["id"]
    p.alive[m] = {"n": 0, "visto": time.time() + 9e5, "velho": False, "foi": {}, "programas": programs, "projetos": [{"id": "b" * 12, "nome": "Loja"}, {"id": "c" * 12, "nome": "Site da padaria"}]}
    return m


class InServer(Base):
    def post(self, route, body):
        st, r = request_url(self.url + "/api/programar/" + route, "POST", body, self.HDR)
        return st, json.loads(r)

    def test_as_rotas(self):
        p = home(self)
        st, r = self.post("baixar", {"endereco": "http://192.168.0.10:8443"})
        self.assertEqual((st, 'ADDRESS = "http://192.168.0.10:8443"' in r["arquivo"]), (200, True))
        self.assertEqual(self.post("baixar", {"endereco": "x"})[0], 400)
        m = connect_pc(p, claude=dict(READY, limites={}))
        st, r = self.post("pedir", {"texto": "Corrige", "projeto": "b" * 12, "programa": "auto"})
        self.assertEqual((st, r["pedidos"][0]["estado"], r["porta"]), (200, "fila", S.WEBHOOK_PORT))
        pid = r["pedidos"][0]["id"]
        self.assertNotIn("chave", json.dumps(r))
        self.assertEqual(self.post("diferenca", {"id": pid})[1], {"texto": ""})
        self.assertEqual(self.post("responder", {"id": pid, "sim": True})[0], 400)
        self.assertEqual(self.post("parar", {"id": pid})[1]["pedidos"][0]["estado"], "parado")
        self.assertEqual(self.post("continuar", {"id": pid, "texto": "mais"})[1]["pedidos"][0]["estado"], "fila")
        self.assertEqual(self.post("limites", {})[0], 200)
        st, r = self.post("opcoes", {"ia": "claude", "fora": ["c" * 12]})
        self.assertEqual((st, r["ia"], r["fora"]), (200, "claude", ["c" * 12]))
        self.assertEqual([self.post("opcoes", c)[0] for c in ({"ia": "x"}, {"fora": "x"}, {"fora": ["x"]})], [400] * 3)
        self.assertEqual(self.post("outra", {})[0], 404)
        self.assertEqual(json.loads(request_url(self.url + "/api/estado", hdr=self.HDR)[1])["prog"], {"tem": True, "ligado": True, "andando": 1})
        self.assertEqual(self.post("tirar", {"id": m})[1]["maquinas"], [])
        self.assertEqual(self.post("apagar", {"id": pid})[0], 200)
        self.assertEqual(json.loads(request_url(self.url + "/api/programar", hdr=self.HDR)[1])["maquinas"], [])
        with mock.patch.object(S.admin_only, "manages", return_value=False):
            self.assertEqual([request_url(self.url + "/api/programar", hdr=self.HDR)[0]] + [self.post(r, {})[0] for r in ("pedir", "baixar", "responder", "diferenca")], [403] * 5)

    def test_o_aviso_no_celular(self):
        with mock.patch.object(S, "_my_phone", return_value={"celulares": ["c1"]}) as me, mock.patch.object(S, "send_notice") as m:
            S.notify_coding({"id": "p1", "pessoa": ANA}, "Loja: pronto", "Texto")
            self.assertEqual((me.call_args[0], m.call_args[0][:3], m.call_args[1]["open_"]), (("u-ana",), (["c1"], "Loja: pronto", "Texto"), "/programar"))
            me.side_effect = ValueError
            S.notify_coding({"id": "p1", "pessoa": None}, "x", "y")
            self.assertEqual(m.call_count, 1)

    def test_pela_conversa(self):
        p = home(self)
        for target, name, v in ((S.APPS, "item_list", lambda: [{"app": "economia", "nome": "EconomIA", "ferramentas": True, "assunto": "", "rota": ""}]), (S.TOOL_DEF, "_read_items", lambda: []), (S, "admin_request", mock.Mock(return_value=True))):
            m = mock.patch.object(target, name, v)
            m.start()
            self.addCleanup(m.stop)
        f = lambda n: S.TOOL_DEF.find("correria_" + n)
        self.assertIsNone(f("programar"), "sem computador, não aparece")
        connect_pc(p, claude=dict(READY, limites={}))
        self.assertTrue(f("programar")["grava"])
        self.assertEqual(S.TOOL_DEF.use(f("programar"), {"pedido": "Corrige o total", "projeto": "loja"}, {"nome": "Ana"}, "CorrerIA")[0], "Pedido enviado: Claude Code, projeto Loja.")
        self.assertIn("na fila", S.TOOL_DEF.use(f("andamento_da_programacao"), {}, {"nome": "Ana"}, "CorrerIA")[0])
        self.assertTrue(S.TOOL_DEF.use(f("programar"), {"pedido": "x", "projeto": "loja"}, {"nome": "Ana"}, "CorrerIA")[1], "já tem um andando")
        S.admin_request.return_value = False
        self.assertIsNone(f("programar"))


class OnScreen(Screen166):
    photo, fits = HomeUpToDate.photo, HomeUpToDate.fits

    def test_de_ligar_a_enviar(self):
        p = home(self)
        self.open_(width=1440, height=900)
        self.assertEqual(self.pg.locator('[data-a="tela-programar"]').count(), 0)
        self.go_to("opcoes")
        self.pg.wait_for_selector('[data-a="prog-baixar"]')
        self.pg.fill("#program-end", "")
        self.pg.click('[data-a="prog-baixar"]')
        self.pg.wait_for_selector('#program-end[aria-invalid="true"]')
        self.pg.fill("#program-end", "http://192.168.0.10:8443")
        with self.pg.expect_download() as d:
            self.pg.click('[data-a="prog-baixar"]')
        self.assertEqual(d.value.suggested_filename, "correria-ajudante.py")
        self.pg.locator("#programar").scroll_into_view_if_needed()
        self.photo("199-ligar-1440")
        back = time.time() + 3600
        connect_pc(p, claude=dict(READY, limites={"5h": {"resta": 62, "volta": int(back)}, "semana": {"resta": 24, "volta": int(back + 3 * 86400)}}),
                 agy=dict(READY, limites={"5h": {"resta": 98, "volta": 0}, "semana": {"resta": 8, "volta": int(back + 86400)}}), codex={"tem": False, "versao": "", "logado": True, "limites": {}})
        self.pg.wait_for_selector("#program-allowed", timeout=15000)
        self.pg.click('[data-a="prog-fora"]:has-text("Site da padaria")')
        self.pg.wait_for_selector('[data-a="prog-fora"]:has-text("Site da padaria")[aria-pressed="false"]')
        self.pg.click('[data-a="prog-ia"][data-v="claude"]')
        self.pg.wait_for_selector('[data-a="prog-ia"][data-v="claude"][aria-checked="true"]')
        self.pg.locator("#programar").scroll_into_view_if_needed()
        self.photo("199-config-1440")
        self.go_to("programar")
        self.pg.wait_for_selector("#prog-novo")
        self.assertEqual(self.pg.locator('[data-a="prog-projeto"]').count(), 1)
        self.assertIn("Não instalado", self.pg.inner_text(".program-ais"))
        self.assertEqual(self.pg.get_attribute('[data-a="prog-programa"][data-v="claude"]', "aria-checked"), "true", "a de início já vem marcada")
        self.pg.click('[data-a="prog-enviar"]')
        self.pg.wait_for_selector('#prog-texto[aria-invalid="true"]')
        self.pg.fill("#prog-texto", "Corrige o <total> do carrinho & roda os testes")
        self.pg.click('[data-a="prog-programa"][data-v="agy"]')
        self.pg.click('[data-a="prog-programa"][data-v="claude"]')
        self.go_to("opcoes", "aparencia")  # foi ver outra coisa e voltou: o pedido escrito continua ali
        self.go_to("programar")
        self.assertEqual(self.pg.input_value("#prog-texto"), "Corrige o <total> do carrinho & roda os testes")
        self.pg.click('[data-a="prog-enviar"]')
        self.pg.wait_for_selector(".program-request")
        self.assertEqual((self.pg.input_value("#prog-texto"), p.requests[0]["programa"]), ("", "claude"))
        x = p.requests[0]
        with p.change:
            x["estado"] = "fazendo"
            for t, text in (("passo", "Leu carrinho.js"), ("fala", "Achei o erro: a soma não conta o frete."), ("passo", "Mudou carrinho.js"), ("passo", "Rodou: npm test")):
                p._event(x, {"t": t, "texto": text})
            p._event(x, {"t": "pede", "k": "k1", "motivo": "apagar", "comando": "rm -rf dist/antigo"})
        self.pg.wait_for_selector(".program-yes", timeout=15000)
        self.pg.locator(".program-request").scroll_into_view_if_needed()
        self.photos("199-pede")
        self.pg.click('[data-a="prog-sim"]')
        self.pg.wait_for_function("() => !document.querySelector('[data-a=\"prog-sim\"]')")
        self.assertIs(x["pede"]["sim"], True)
        with p.change:
            p._event(x, {"t": "respondida", "k": "k1"})
            p._event(x, {"t": "fim", "texto": "*Feito.* O total agora soma o frete.\n\n- <b>12</b> testes passaram\n- 1 arquivo de teste novo", "mudou": [{"nome": "src/carrinho.js", "mais": 2, "menos": 1}, {"nome": "tests/carrinho.test.js", "mais": 9, "menos": 0}],
                          "dif": "diff --git a/src/carrinho.js b/src/carrinho.js\n--- a/src/carrinho.js\n+++ b/src/carrinho.js\n@@ -1,2 +1,3 @@\n-total = itens\n+total = itens + frete\n+// <b>\n fim", "enviar": [{"repo": "Loja", "n": 1}]})
        self.pg.set_viewport_size({"width": 1440, "height": 900})
        self.pg.click('#sidebar .side-link[data-a="lado-ir"][data-v=""]')
        self.pg.wait_for_selector(".program-conversation .program-yes", timeout=15000)
        self.photos("199-conversa")
        self.pg.click('.program-conversation [data-a="prog-dif"]')
        self.pg.wait_for_selector("#window .program-difference .m")
        self.assertEqual((self.pg.locator("#window .program-difference .m").count(), self.pg.locator("#window .program-difference .n").count(), self.pg.locator("#window .program-difference b").count()), (2, 1, 0))
        self.photos("199-dif")
        self.pg.keyboard.press("Escape")
        self.pg.click('.program-conversation [data-a="prog-sim"]')
        self.pg.wait_for_function("() => document.querySelectorAll('.program-conversation .program-request').length === 2")
        self.assertEqual((p.requests[1]["liberado"], p.requests[1]["continua"]), (True, True))
        self.pg.set_viewport_size({"width": 1440, "height": 900})
        self.go_to("programar")
        self.pg.click('[data-a="prog-parar"]')
        self.pg.wait_for_function("() => /Parado/.test(document.querySelector('.program-request').textContent)")
        self.pg.click('[data-a="prog-mais"] >> nth=0')
        self.pg.fill("#prog-mais", "Agora no celular")
        self.photo("199-continuar-1440")
        self.pg.click('[data-a="prog-mais-enviar"]')
        self.pg.wait_for_function("() => document.querySelectorAll('.program-request').length === 3 && !document.querySelector('#prog-mais')")
        self.pg.click('[data-a="prog-apagar"] >> nth=-1')
        self.pg.wait_for_function("() => document.querySelectorAll('.program-request').length === 2")
        self.photos("199-tela")

    def test_os_anteriores_e_os_passos(self):
        """Os que saíram da lista, com todos os passos e o que mudou."""
        p = home(self)
        connect_pc(p, claude=dict(READY, limites={}))
        with p.change:
            for n in range(45):
                pid = p._new(next(iter(p.machines)), {"id": "b" * 12, "nome": "Loja"}, "claude", f"Pedido inventado {n}", ANA)
                for k in range(8):
                    p._event(p._find(pid), {"t": "passo", "texto": f"Passo {k} do pedido {n}"})
                p._event(p._find(pid), {"t": "fim", "texto": "Feito."})
        self.open_(width=1440, height=900)
        self.go_to("programar")
        self.pg.wait_for_selector('[data-a="prog-antigos"]')
        self.assertEqual(self.pg.locator(".program-request").count(), P.STORES)
        self.pg.click('[data-a="prog-antigos"]')
        self.pg.wait_for_function(f"() => document.querySelectorAll('.program-request').length === {P.STORES + 5}")
        self.assertEqual(self.pg.locator('[data-a="prog-antigos"]').count(), 0, "não há mais nenhum")
        self.pg.locator('[data-a="prog-passos"]').last.click()
        self.pg.wait_for_function("() => document.querySelectorAll('#window .program-instructions li').length === 8")
        self.photo("199-passos-1440")
        self.pg.keyboard.press("Escape")
        self.pg.locator('[data-a="prog-apagar"]').last.click()
        self.pg.wait_for_function(f"() => document.querySelectorAll('.program-request').length === {P.STORES + 4}")

    def photos(self, name):
        for width, theme_name in ((390, "light"), (320, "dark"), (1440, "dark")):
            self.pg.set_viewport_size({"width": width, "height": 900})
            self.pg.emulate_media(color_scheme=theme_name)
            self.pg.wait_for_timeout(150)
            self.fits()
            self.photo(f"{name}-{width}")


del Base, Screen166, HomeUpToDate, Workshop
