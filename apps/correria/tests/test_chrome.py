"""O Chrome virtual dentro do CorrerIA (chrome.py): desligado, nada liga; ligado, liga quando a Tela cheia pede e desliga sozinho; a tela do neko
pelo ingress daqui (também o WebSocket); fora do amd64, não existe; a imagem (o Dockerfile.amd64 e o build.yaml) e o config.yaml. O neko, o
supervisord e o Supervisor são de mentira (não há Docker aqui); os nomes e os endereços, inventados."""
import http.client
import json
import os
import re
import shutil
import socket
import subprocess
import threading
import time
import unittest
from http.server import ThreadingHTTPServer
import unittest.mock as mock

from tests.base import import_server, temp_folder, FakeServer
from tests.test_server import wait
S = import_server()
from integrations import chrome  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


class FakeProc:
    """O supervisord de mentira: roda até terminate (ou kill)."""

    def __init__(self, stuck=False):
        self.alive, self.stuck, self.has_stopped = True, stuck, []

    def poll(self):
        return None if self.alive else 0

    def terminate(self):
        self.has_stopped.append("terminate")
        if not self.stuck:
            self.alive = False

    def wait(self, timeout=None):
        if self.alive:
            raise subprocess.TimeoutExpired("supervisord", timeout)
        return 0

    def kill(self):
        self.has_stopped.append("kill")
        self.alive = False


class FakeNeko:
    """O neko de mentira (só socket): /health, o login, a página, um POST e o WebSocket (devolve o que chega)."""

    def __init__(self, login=200):
        self.login, self.requests, self.health = login, [], 200
        self.screen = []  # As respostas do POST /api/room/screen, na ordem (vazio: 200)
        self.modes_list = [{"width": 1920, "height": 1080, "rate": 30}, {"width": 1280, "height": 720, "rate": 30},
                      {"width": 800, "height": 1600, "rate": 30}, {"width": 800, "height": 1600, "rate": 25}]
        self.page = b"<!doctype html><title>neko</title><p>Chrome de mentira</p>"
        self.srv = socket.socket()
        self.srv.bind(("127.0.0.1", 0))
        self.srv.listen(16)
        self.end = self.srv.getsockname()
        threading.Thread(target=self._accept, daemon=True).start()

    def close(self):
        self.srv.close()

    def _accept(self):
        while True:
            try:
                c, _ = self.srv.accept()
            except OSError:
                return
            threading.Thread(target=self._serve, args=(c,), daemon=True).start()

    def _serve(self, c):
        with c:
            data = b""
            while b"\r\n\r\n" not in data:
                d = c.recv(4096)
                if not d:
                    return
                data += d
            hdr, _, rest = data.partition(b"\r\n\r\n")
            rows = hdr.decode("latin-1").split("\r\n")
            method, full_path, _ = rows[0].split(" ", 2)
            h = {k.strip().lower(): v.strip() for k, _, v in (x.partition(":") for x in rows[1:])}
            n = int(h.get("content-length") or 0)
            while len(rest) < n:
                rest += c.recv(4096)
            self.requests.append((method, full_path, h, rest))
            if full_path.startswith("/api/ws"):
                c.sendall(b"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n\r\n")
                while True:
                    d = c.recv(4096)
                    if not d:
                        return
                    c.sendall(d)
            if full_path == "/health":
                st, body = self.health, b"true"
            elif full_path == "/api/login":
                st, body = self.login, json.dumps({"id": "x1", "token": "tok-de-mentira"}).encode() if self.login == 200 else b"{}"
            elif full_path.startswith("/?") and re.search(r"[?&]token=", full_path):
                st, body = 200, self.page
            elif full_path == "/api/room/screen" and method == "POST":
                st, body = (self.screen.pop(0) if self.screen else 200), b"{}"
            elif full_path == "/api/room/screen/configurations":
                st, body = 200, json.dumps(self.modes_list).encode()
            else:
                st, body = 200, json.dumps({"caminho": full_path, "corpo": rest.decode()}).encode()
            c.sendall(f"HTTP/1.1 {st} OK\r\nContent-Type: text/html\r\nContent-Length: {len(body)}\r\nConnection: close\r\n\r\n".encode() + body)


class Clock:
    def __init__(self):
        self.t = 1_000_000.0

    def __call__(self):
        return self.t


def fake_supervisor(test, ip="192.168.10.20/24"):
    sup = FakeServer()
    test.addCleanup(sup.close)
    sup.route_list["/network/info"] = (200, {"result": "ok", "data": {"interfaces": [
        {"interface": "eth1", "primary": False, "ipv4": {"address": ["10.9.9.9/8"]}},
        {"interface": "eth0", "primary": True, "ipv4": {"address": [ip]}}]}})
    return sup


class TestChrome(unittest.TestCase):
    def setUp(self):
        self.d = os.path.join(S.DATA_DIR, "chrome-teste")
        shutil.rmtree(self.d, ignore_errors=True)
        os.makedirs(self.d)
        self.logs = []
        self.neko = FakeNeko()
        self.addCleanup(self.neko.close)
        self.sup = fake_supervisor(self)
        self.open_items = []
        self.is_enabled = True
        self.clock = Clock()
        self.profiles = []

    def create(self, **k):
        def open_(cmd, env):
            self.open_items.append((cmd, env))
            self.proc = FakeProc()
            return self.proc
        base = dict(supervisor=self.sup.url, token="tok", is_enabled=lambda: self.is_enabled, is_available=True, open_=open_,
                    vaapi=lambda: "/dev/dri/renderD128", now=self.clock, neko=self.neko.end,
                    chrome_conf=os.path.join(self.d, "google-chrome.conf"), verify=0.02,
                    prepare_profile=lambda p, v: self.profiles.append((p, v)))
        base.update(k)
        c = chrome.Chrome(self.d, lambda *a: self.logs.append(" ".join(str(x) for x in a)), **base)
        self.addCleanup(c.end.set)
        self.addCleanup(c.stop)
        return c

    def test_1_136_tamanho_da_tela(self):
        """O tamanho da tela virtual: o formato do lugar, o lado maior até 1920, os lados em múltiplos de 8."""
        T = chrome.screen_size
        self.assertEqual(T(696, 846), (696, 840))
        self.assertEqual(T("700.6", 850), (696, 848))
        self.assertEqual(T(3840, 2160), (1920, 1080), "a TV 4K: a metade")
        self.assertEqual(T(1000, 4000), (480, 1920), "em pé e alto: o lado maior até 1920")
        self.assertEqual(T(120, 110), (320, 240), "o mínimo")
        for l, a in ((50, 500), (500, 99), (None, 500), ("x", 500), (float("nan"), 500), (500, 30000), ([1], 2)):
            with self.assertRaisesRegex(ValueError, "O tamanho da tela não vale."):
                T(l, a)

    def test_1_136_perfil_sem_o_restaurar_paginas(self):
        """O Chrome desligado sem avisar não pergunta «Restaurar páginas?»: o perfil diz que ele fechou direito."""
        profile = os.path.join(self.d, "perfil")
        self.assertFalse(chrome.clean_profile(profile), "sem o perfil: nada")
        os.makedirs(os.path.join(profile, "Default"))
        file = os.path.join(profile, "Default", "Preferences")
        for content in ("{x", "[1]"):
            with open(file, "w", encoding="utf-8") as f:
                f.write(content)
            self.assertFalse(chrome.clean_profile(profile), content)
        with open(file, "w", encoding="utf-8") as f:
            json.dump({"profile": {"exit_type": "Crashed", "exited_cleanly": False, "name": "Ana"}, "outra": 1}, f)
        self.assertTrue(chrome.clean_profile(profile))
        with open(file, encoding="utf-8") as f:
            self.assertEqual(json.load(f), {"profile": {"exit_type": "Normal", "exited_cleanly": True, "name": "Ana"}, "outra": 1})
        self.assertFalse(chrome.clean_profile(profile), "já está limpo: não grava de novo")

    def test_1_136_a_tela_no_formato_do_lugar(self):
        """A tela virtual no formato do lugar: o CorrerIA entra no neko como admin e pede o tamanho; o mesmo tamanho não pede
        de novo; o login vencido entra de novo; o neko que recusa o tamanho: o modo pronto de formato mais parecido."""
        c = self.create()
        self.assertEqual(c.screen(696, 846), {"ok": False}, "desligado: nada")
        self.assertEqual(self.neko.requests, [])
        c.proc, c.is_ready = FakeProc(), True
        self.assertEqual(c.screen(696, 846), {"ok": True, "largura": 696, "altura": 840})
        login, screen = self.neko.requests[-2:]
        self.assertEqual((login[1], json.loads(login[3])["password"]), ("/api/login", c.password("admin")), "o admin muda a tela")
        self.assertTrue(json.loads(login[3])["username"].startswith("correria-"))
        self.assertEqual((screen[0], screen[1], screen[2]["authorization"], json.loads(screen[3])),
                         ("POST", "/api/room/screen", "Bearer tok-de-mentira", {"width": 696, "height": 840, "rate": 30}))
        n = len(self.neko.requests)
        self.assertEqual(c.screen(699, 847), {"ok": True, "largura": 696, "altura": 840})
        self.assertEqual(len(self.neko.requests), n, "o mesmo tamanho: não pede de novo")
        # o login vencido (401): entra de novo e pede de novo
        self.neko.screen = [401]
        self.assertEqual(c.screen(1280, 720), {"ok": True, "largura": 1280, "altura": 720})
        self.assertEqual([p[1] for p in self.neko.requests[n:]], ["/api/room/screen", "/api/login", "/api/room/screen"])
        # o neko que não cria o modo: o pronto de formato mais parecido (em pé: o 800 x 1600)
        self.neko.screen = [422]
        n = len(self.neko.requests)
        self.assertEqual(c.screen(700, 1300), {"ok": True, "largura": 800, "altura": 1600})
        self.assertEqual([p[1] for p in self.neko.requests[n:]], ["/api/room/screen", "/api/room/screen/configurations", "/api/room/screen"])
        self.assertEqual(json.loads(self.neko.requests[-1][3]), {"width": 800, "height": 1600, "rate": 30})
        # sem modo nenhum, ou recusando tudo: fica como está, com o motivo no log
        for modes_list, screen in (([], [422]), ([{"width": "x"}], [422]), ({"a": 1}, [422]), (self.neko.modes_list, [422, 500])):
            self.neko.modes_list, self.neko.screen = modes_list, list(screen)
            self.assertEqual(c.screen(500, 500), {"ok": False})
            c._screen = None
        self.neko.screen = [403]
        self.neko.modes_list = []
        self.assertEqual(c.screen(600, 600), {"ok": False})
        self.assertIn("Chrome virtual: o neko não mudou a tela: o neko não tem outro tamanho", "\n".join(self.logs))
        # a lista que o neko recusa e o login recusado
        c._screen = None
        self.neko.screen = [422]
        with mock.patch.object(c, "_as_admin", side_effect=[(422, b""), (500, b"")]):
            self.assertEqual(c.screen(640, 640), {"ok": False})
        self.assertIn("o neko respondeu 500", self.logs[-1])
        c._token_admin = ""
        self.neko.login = 500
        self.assertEqual(c.screen(512, 512), {"ok": False})
        self.assertIn("o neko respondeu 500 ao login", self.logs[-1])
        self.neko.login = 200
        with mock.patch.object(c, "_neko", return_value=(200, b'{"token": ""}')):
            self.assertEqual(c.screen(520, 520), {"ok": False})
        self.assertIn("o neko não mandou o token", self.logs[-1])
        # desligou: esquece o tamanho e o login (o neko volta à tela de sempre)
        c._screen, c._token_admin = ((1, 1), (1, 1)), "x"
        c.stop()
        self.assertEqual((c._screen, c._token_admin), (None, ""))

    def test_desligado_nada_liga(self):
        c = self.create()
        self.is_enabled = False
        with self.assertRaisesRegex(ValueError, "Configurações › Opções › Tela cheia"):
            c.enable()
        self.assertEqual(self.open_items, [], "a opção desligada não liga nada")
        self.assertEqual(c.state(), {"disponivel": True, "ligado": False, "rodando": False, "pronto": False, "ligando": False,
                                      "erro": "", "motivo": "", "minutos": 20})
        self.assertFalse(c.check(), "nada rodando, nada a desligar")
        self.assertFalse(c.stop())

    def test_fora_do_amd64(self):
        c = self.create(is_available=lambda: False)
        self.assertEqual(c.state()["motivo"], "O Chrome virtual só existe em computadores Intel/AMD.")
        self.assertFalse(c.state()["ligado"], "a opção ligada não vale sem o neko")
        with self.assertRaisesRegex(ValueError, "Intel/AMD"):
            c.enable()
        self.assertEqual(self.open_items, [])
        # sem o disponivel: o neko e o supervisord na imagem (aqui, não há)
        with mock.patch.object(chrome.os.path, "exists", lambda p: p in (chrome.NEKO_BIN, chrome.SUPERVISORD)):
            self.assertTrue(chrome.Chrome(self.d, print).is_available())
        self.assertFalse(chrome.Chrome(self.d, print).is_available())

    def test_liga_quando_pede_e_desliga_parado(self):
        c = self.create()
        e = c.enable()
        self.assertTrue(e["ligando"])
        self.assertTrue(wait(lambda: c.state()["pronto"]), self.logs)
        self.assertEqual(c.enable()["pronto"], True, "ligado: não liga de novo")
        self.assertEqual(len(self.open_items), 1)
        cmd, env = self.open_items[0]
        self.assertEqual(cmd, [chrome.SUPERVISORD, "-c", chrome.CONF])
        self.assertEqual((env["NEKO_SERVER_BIND"], env["NEKO_WEBRTC_UDPMUX"], env["NEKO_WEBRTC_TCPMUX"], env["NEKO_WEBRTC_NAT1TO1"],
                          env["NEKO_HWENC"], env["CORRERIA_VAAPI"]),
                         (f"127.0.0.1:{self.neko.end[1]}", "52000", "52000", "192.168.10.20", "vaapi", "/dev/dri/renderD128"))
        self.assertEqual(self.profiles, [(os.path.join(self.d, "chrome"), "/dev/dri/renderD128")])
        with open(os.path.join(self.d, "google-chrome.conf"), encoding="utf-8") as f:
            conf = f.read()
        self.assertIn(f"--user-data-dir={os.path.join(self.d, 'chrome')}", conf)
        self.assertIn("[program:openbox]", conf)
        log = "\n".join(self.logs)
        self.assertIn("codificação: Intel (VAAPI, /dev/dri/renderD128)", log)
        self.assertIn("WebRTC na porta 52000 (192.168.10.20)", log)
        for name in ("admin", "usuario"):
            self.assertNotIn(c.password(name), log + json.dumps(c.state()), "a senha do neko nunca aparece")
        # alguém vendo (um WebSocket aberto): não desliga
        self.clock.t += 25 * 60
        c.actives = 1
        self.assertFalse(c.check())
        c.play()
        c.actives = 0
        self.clock.t += 19 * 60
        self.assertFalse(c.check(), "19 minutos: ainda não")
        self.clock.t += 60
        self.assertTrue(wait(lambda: not c.is_running()), "20 minutos sem ninguém: a vigia desliga")
        self.assertEqual(self.proc.has_stopped, ["terminate"])
        self.assertIn("20 minutos sem ninguém: desligando", "\n".join(self.logs))
        self.assertEqual(c.state()["pronto"], False)
        # pede de novo: liga de novo
        c.enable()
        self.assertTrue(wait(lambda: c.state()["pronto"]))
        self.assertEqual(len(self.open_items), 2)
        # a opção desligada: a vigia desliga
        self.is_enabled = False
        self.assertTrue(wait(lambda: not c.is_running()))
        self.assertIn("a opção foi desligada: desligando", "\n".join(self.logs))

    def test_sem_a_placa_e_sem_o_endereco(self):
        self.sup.route_list["/network/info"] = (500, {})
        c = self.create(vaapi=lambda: "")
        c.enable()
        self.assertTrue(wait(lambda: c.state()["pronto"]))
        env = self.open_items[0][1]
        self.assertEqual(env["NEKO_HWENC"], "none")
        self.assertNotIn("NEKO_WEBRTC_NAT1TO1", env)
        log = "\n".join(self.logs)
        self.assertIn("codificação: processador", log)
        self.assertIn("(sem o endereço da casa)", log)
        self.assertIn("não consegui o endereço da casa no Supervisor", log)

    def test_o_neko_que_nao_responde(self):
        self.neko.health = 503
        c = self.create(snooze=lambda s: setattr(self.clock, "t", self.clock.t + s))
        c.enable()
        self.assertTrue(wait(lambda: not c.state()["ligando"]))
        self.assertGreaterEqual(len([p for p in self.neko.requests if p[1] == "/health"]), 100, "perguntou por 2 minutos")
        self.assertEqual(c.state()["erro"], "O Chrome virtual não respondeu.")
        self.assertEqual(self.proc.has_stopped, ["terminate"])
        # o supervisord que não para no terminate: kill
        c2 = self.create()
        c2.proc = FakeProc(stuck=True)
        self.assertTrue(c2.stop("teste"))
        self.assertEqual(c2.proc, None)

    def test_o_supervisord_que_nao_liga(self):
        def open_(cmd, env):
            raise OSError("sem o supervisord")
        c = self.create(open_=open_)
        c.enable()
        self.assertTrue(wait(lambda: not c.state()["ligando"]))
        self.assertEqual(c.state()["erro"], "O Chrome virtual não ligou.")
        self.assertIn("não ligou: sem o supervisord", "\n".join(self.logs))
        # o supervisord que cai logo: não ligou
        c2 = self.create(open_=lambda cmd, env: mock.Mock(poll=lambda: 1))
        c2.enable()
        self.assertTrue(wait(lambda: not c2.state()["ligando"]))
        self.assertEqual(c2.state()["erro"], "O Chrome virtual não ligou.")

    def test_senhas(self):
        c = self.create()
        a = c.password("admin")
        self.assertGreaterEqual(len(a), 24)
        self.assertEqual(c.password("admin"), a, "criada uma vez")
        self.assertNotEqual(c.password("usuario"), a)
        if os.name != "nt":
            self.assertEqual(os.stat(os.path.join(self.d, "neko-admin")).st_mode & 0o777, 0o600)
        with open(os.path.join(self.d, "neko-admin"), "w") as f:
            f.write("curta")
        self.assertNotEqual(c.password("admin"), "curta", "a curta demais é trocada")

    def test_vaapi_e_ip(self):
        class R:
            def __init__(self, out):
                self.stdout, self.stderr = out, ""

        def run_it(cmd, **k):
            if cmd[-1].endswith("128"):
                raise OSError("sem acesso")
            return R("VAProfileH264Main            :\tVAEntrypointEncSlice" if cmd[-1].endswith("130") else "VAProfileH264Main : VAEntrypointVLD")
        find = lambda p: ["/dev/dri/renderD130", "/dev/dri/renderD129", "/dev/dri/renderD128"]  # noqa: E731
        self.assertEqual(chrome.has_vaapi(run_it, find), "/dev/dri/renderD130")
        self.assertEqual(chrome.has_vaapi(run_it, lambda p: ["/dev/dri/renderD129"]), "")
        self.assertTrue(chrome.valid_ip("192.168.10.20"))
        self.assertFalse(chrome.valid_ip("192.168.10.300"))
        self.assertFalse(chrome.valid_ip("casa"))
        self.assertEqual(self.create().home_ip(), "192.168.10.20")
        self.sup.route_list["/network/info"] = (200, {"data": {"interfaces": [{"primary": True, "ipv4": {"address": ["fe80::1/64"]}}]}})
        self.assertEqual(self.create().home_ip(), "")

    def test_preparar_o_perfil(self):
        c = chrome.Chrome(self.d, print)
        profile = os.path.join(self.d, "chrome")
        os.makedirs(profile)
        open(os.path.join(profile, "SingletonLock"), "w").close()
        has_run = []
        sign = os.path.join(self.d, "renderD128")  # a placa de mentira: o grupo dela vai para o neko
        open(sign, "w").close()
        with mock.patch.object(chrome.subprocess, "run", lambda cmd, **k: has_run.append((cmd, k.get("env", {}).get("RENDER_GID")))):
            c._profile(profile, sign)
            c._profile(profile, "")
        self.assertFalse(os.path.exists(os.path.join(profile, "SingletonLock")), "a trava de outro contêiner sai")
        self.assertEqual(has_run, [(["chown", "-R", "neko:neko", profile], None), (["/usr/bin/add-render-group.sh"], str(os.stat(sign).st_gid)),
                                 (["chown", "-R", "neko:neko", profile], None)])


class TestOnScreen(unittest.TestCase):
    """O CorrerIA no meio: /chrome/ vai para o neko (com o login), o WebSocket fica aberto; as rotas e a opção."""

    def setUp(self):
        if os.path.exists(S.CONFIG_FILE):
            os.remove(S.CONFIG_FILE)
        self.neko = FakeNeko()
        self.addCleanup(self.neko.close)
        self.d = os.path.join(S.DATA_DIR, "chrome-tela")
        shutil.rmtree(self.d, ignore_errors=True)
        os.makedirs(self.d)
        self.disp = True
        self.c = chrome.Chrome(self.d, S.log, "http://127.0.0.1:9", "", is_enabled=lambda: S.load_config()["chrome_on"],
                               is_available=lambda: self.disp, neko=self.neko.end, open_=lambda cmd, env: FakeProc(),
                               vaapi=lambda: "", chrome_conf=os.path.join(self.d, "g.conf"), prepare_profile=lambda p, v: None)
        self.addCleanup(self.c.end.set)
        p = mock.patch.object(S, "CHROME", self.c)
        p.start()
        self.addCleanup(p.stop)
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), S.Screen)
        self.srv.daemon_threads = True
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)
        self.port = self.srv.server_address[1]

    def ask_for(self, method, full_path, body=None, hdr=None):
        h = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        h.request(method, full_path, body=body, headers=hdr or {})
        r = h.getresponse()
        out = (r.status, dict(r.getheaders()), r.read())
        h.close()
        return out

    def j(self, method, full_path, body=None):
        st, _, r = self.ask_for(method, full_path, json.dumps(body).encode() if body is not None else None,
                              {"Content-Type": "application/json"})
        return st, json.loads(r)

    def test_desligado_nao_existe(self):
        self.assertEqual(self.ask_for("GET", "/chrome/")[0], 404, "a opção desligada: a tela do neko não existe")
        _st, e = self.j("GET", "/api/estado")
        self.assertEqual((e["chrome"]["disponivel"], e["chrome"]["ligado"]), (True, False))
        self.assertEqual(self.j("POST", "/api/chrome/ligar", {}),
                         (400, {"erro": "Ligue o Chrome virtual em Mais › Configurações › Opções › Tela cheia."}))
        self.assertFalse(self.j("GET", "/api/chrome")[1]["rodando"])
        self.assertEqual(self.neko.requests, [], "nada chegou no neko")
        # fora do amd64: a opção ligada também não existe
        S.save_config({"chrome_on": True})
        self.disp = False
        self.assertEqual(self.ask_for("GET", "/chrome/")[0], 404)
        e = self.j("GET", "/api/estado")[1]["chrome"]
        self.assertEqual((e["ligado"], e["motivo"]), (False, "O Chrome virtual só existe em computadores Intel/AMD."))
        with self.assertRaisesRegex(ValueError, "Ligado ou desligado"):
            S.save_config({"chrome_on": "sim"})

    def test_a_tela_do_neko_pelo_correria(self):
        S.save_config({"chrome_on": True})
        self.assertEqual(self.ask_for("GET", "/chrome/")[0], 503, "sem o neko rodando: a espera")
        self.assertIn("está abrindo", self.ask_for("GET", "/chrome/")[2].decode())
        st, r = self.j("POST", "/api/chrome/ligar", {})
        self.assertEqual(st, 200)
        self.assertTrue(wait(lambda: self.j("GET", "/api/chrome")[1]["pronto"]))
        st, hdr, _ = self.ask_for("GET", "/chrome")
        self.assertEqual((st, hdr["Location"]), (302, "chrome/"))
        st, hdr, _ = self.ask_for("GET", "/chrome/")
        self.assertEqual((st, hdr["Location"]), (302, "./?token=tok-de-mentira"), "o login no neko")
        login = [p for p in self.neko.requests if p[1] == "/api/login"][-1]
        data = json.loads(login[3])
        self.assertEqual(data["password"], self.c.password("usuario"))
        self.assertTrue(data["username"].startswith("casa-"))
        # O embed (o neko sem a barra dele) passa pelo login; o resto do endereço não
        st, hdr, _ = self.ask_for("GET", "/chrome/?embed=1&x=%0d")
        self.assertEqual((st, hdr["Location"]), (302, "./?embed=1&token=tok-de-mentira"))
        st, r = self.j("POST", "/api/chrome/tela", {"largura": 696, "altura": 846})
        self.assertEqual((st, r), (200, {"ok": True, "largura": 696, "altura": 840}))
        self.assertEqual(json.loads(self.neko.requests[-1][3]), {"width": 696, "height": 840, "rate": 30})
        self.assertEqual(self.j("POST", "/api/chrome/tela", {"largura": "x"}), (400, {"erro": "O tamanho da tela não vale."}))
        st, hdr, body = self.ask_for("GET", "/chrome/?token=tok-de-mentira")
        self.assertEqual((st, body), (200, b"<!doctype html><title>neko</title><p>Chrome de mentira</p>"))
        st, _, body = self.ask_for("POST", "/chrome/api/room/clipboard", b'{"text":"Ana"}', {"Content-Type": "application/json", "Connection": "keep-alive"})
        self.assertEqual(json.loads(body), {"caminho": "/api/room/clipboard", "corpo": '{"text":"Ana"}'})
        method, _path, h, _ = self.neko.requests[-1]
        self.assertEqual((method, h["connection"]), ("POST", "close"))
        # o WebSocket: fica aberto nos dois sentidos e conta quem está vendo
        s = socket.create_connection(("127.0.0.1", self.port), timeout=10)
        s.sendall(b"GET /chrome/api/ws?token=tok-de-mentira HTTP/1.1\r\nHost: casa\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                  b"Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\nSec-WebSocket-Version: 13\r\n\r\n")
        resp = b""
        while b"\r\n\r\n" not in resp:
            resp += s.recv(4096)
        self.assertTrue(resp.startswith(b"HTTP/1.1 101"), resp)
        self.assertTrue(wait(lambda: self.c.actives == 1))
        time.sleep(0.2)
        s.sendall(b"ola do Beto")
        echo = b""
        while len(echo) < 11:
            echo += s.recv(4096)
        self.assertEqual(echo, b"ola do Beto")
        h = self.neko.requests[-1][2]
        self.assertEqual((h["upgrade"], h["connection"]), ("websocket", "Upgrade"))
        s.close()
        self.assertTrue(wait(lambda: self.c.actives == 0), "fechou: ninguém vendo")
        # Antes de fechar, a tela pergunta se um vídeo toca (as abas pelo CDP); sem uso, o api/chrome/parar desliga na hora
        self.assertEqual(self.j("GET", "/api/chrome")[1]["minutos"], 20)
        self.assertNotIn("tocando", self.j("GET", "/api/chrome")[1], "só quando a tela pergunta")
        tabs = [{"type": "page", "webSocketDebuggerUrl": "ws://127.0.0.1:9222/devtools/page/a"}, {"type": "page", "webSocketDebuggerUrl": "ws://127.0.0.1:9222/devtools/page/b"}]
        playing = {"a": False, "b": False}
        def cdp(ws, method, params=None, timeout=12):
            self.assertEqual((method, params["returnByValue"]), ("Runtime.evaluate", True))
            self.assertIn("!m.paused", params["expression"])
            if ws.endswith("/b") and playing["b"] is None:
                raise OSError("fechou")
            return {"result": {"type": "boolean", "value": playing[ws[-1]]}}
        with mock.patch.object(self.c, "tabs", return_value=tabs), mock.patch.object(chrome, "_cdp_command", cdp):
            self.assertFalse(self.j("GET", "/api/chrome?tocando=1")[1]["tocando"])
            playing["b"] = True
            self.assertTrue(self.j("GET", "/api/chrome?tocando=1")[1]["tocando"], "um vídeo numa aba qualquer conta como uso")
            playing["b"] = None
            self.assertFalse(self.j("GET", "/api/chrome?tocando=1")[1]["tocando"], "a aba que não responde: não toca")
        with mock.patch.object(self.c, "tabs", side_effect=ValueError("O Chrome virtual ainda não está pronto.")):
            self.assertFalse(self.c.playing())
        logs = []
        with mock.patch.object(self.c, "log", lambda *a: logs.append(" ".join(map(str, a)))):
            st, r = self.j("POST", "/api/chrome/parar", {})
        self.assertEqual((st, r["rodando"], r["pronto"]), (200, False, False))
        self.assertIn("Chrome virtual: 20 minutos sem uso na tela: desligando", logs)
        self.j("POST", "/api/chrome/ligar", {})
        self.assertTrue(wait(lambda: self.j("GET", "/api/chrome")[1]["pronto"]), "de novo, liga de novo")
        # desligar a opção desliga o Chrome virtual na hora
        S.save_config({"chrome_on": False})
        self.assertFalse(self.c.is_running())
        self.assertEqual(self.ask_for("GET", "/chrome/")[0], 404)

    def test_o_neko_que_recusa(self):
        S.save_config({"chrome_on": True})
        self.c.proc = FakeProc()
        self.neko.login = 500
        logs = []
        self.c.log = lambda *a: logs.append(" ".join(str(x) for x in a))
        self.assertEqual(self.ask_for("GET", "/chrome/")[0], 503, "o login recusado: a espera (a página tenta de novo)")
        self.assertIn("o neko ainda não aceitou o login: o neko respondeu 500", "\n".join(logs))
        self.neko.close()
        self.c.neko = ("127.0.0.1", 9)
        self.assertEqual(self.ask_for("GET", "/chrome/assets/x.js")[0], 503, "sem o neko: a espera")

    def test_youtube_e_o_chrome(self):
        """O /api/youtube diz o Chrome virtual; o embutido continua igual (as rotas do NavegIA saíram)."""
        os.makedirs(os.path.join(S.SHARE_DIR, "cronologia"), exist_ok=True)
        with open(os.path.join(S.SHARE_DIR, "cronologia", "integracao.json"), "w") as f:
            json.dump({"app": "cronologia", "versao": "1.190.0", "tela": "/api/hassio_ingress/AbC123_-xyz"}, f)
        S.save_config({"cheia": True, "youtube_on": True, "chrome_on": True})
        st, r = self.j("GET", "/api/youtube")
        self.assertEqual((st, r["chrome"]["ligado"], "navegia" in r), (200, True, False))
        self.assertEqual(self.j("GET", "/api/navegia")[0], 404)
        self.assertEqual(self.j("POST", "/api/navegia/ligar", {})[0], 404)


class TestScreenAddress(unittest.TestCase):
    """O endereço da tela no navegador, que o ingress manda a cada pedido e vai para o chrome.json."""

    def test_o_cabecalho_novo_do_home_assistant(self):
        """O X-Forwarded-Prefix (só ele no Home Assistant 2027.12) vale quando o X-Ingress-Path não vem."""
        ana, other = "/api/hassio_ingress/CasaDaAna_123", "/api/hassio_ingress/OutroToken_456"
        file = os.path.join(temp_folder(), "tela.txt")
        with mock.patch.object(S, "SCREEN_PATH", file), mock.patch.object(S, "_SCREEN_SELF", ""), mock.patch.object(S, "publish_chrome") as pub:
            S.note_screen({"X-Forwarded-Prefix": ana + "/"})
            self.assertEqual(S.correria_screen(), ana)
            with open(file, encoding="utf-8") as f:
                self.assertEqual(f.read(), ana)
            S.note_screen({"X-Ingress-Path": ana, "X-Forwarded-Prefix": other})
            S.note_screen({"X-Forwarded-Prefix": "/outro/lugar"})
            S.note_screen(None)
            self.assertEqual((S.correria_screen(), pub.call_count), (ana, 1), "com os dois, o de sempre; o resto não vale")

    def test_antes_do_primeiro_pedido_o_endereco_vem_do_supervisor(self):
        """Ninguém abriu a tela ainda (sem o tela.txt): o Supervisor diz o endereço, e ele fica guardado."""
        ana = "/api/hassio_ingress/CasaDaAna_123"
        file = os.path.join(temp_folder(), "tela.txt")
        with mock.patch.object(S, "SCREEN_PATH", file), mock.patch.object(S, "_SCREEN_SELF", None), mock.patch.object(S, "TOKEN", "t"), \
                mock.patch.object(S, "supervisor_get", return_value={"ingress_url": ana + "/"}) as get:
            self.assertEqual((S.correria_screen(), S.correria_screen()), (ana, ana))
            get.assert_called_once_with("/addons/self/info")
            with open(file, encoding="utf-8") as f:
                self.assertEqual(f.read(), ana)
        with mock.patch.object(S, "SCREEN_PATH", file + "2"), mock.patch.object(S, "_SCREEN_SELF", None), mock.patch.object(S, "TOKEN", "t"), \
                mock.patch.object(S, "supervisor_get", side_effect=OSError("fora")):
            self.assertEqual(S.correria_screen(), "", "sem resposta, fica sem o endereço")


class TestImage(unittest.TestCase):
    """Sem o Docker aqui: o que dá para conferir da imagem, lendo."""

    def test_dockerfile_amd64(self):
        d = read("Dockerfile.amd64")
        self.assertRegex(d, r"\nFROM ghcr\.io/m1k1o/neko/intel-google-chrome:3\.2\.0\n")
        self.assertEqual(len(re.findall(r"^FROM ", d, re.M)), 1, "o Python do próprio Debian da imagem (o trixie: o 3.13)")
        self.assertIn("apt-get install -y --no-install-recommends python3 tzdata ca-certificates", d)
        self.assertIn("assert sys.version_info >= (3, 12)", d)
        # Com o HEALTHCHECK NONE, o Supervisor deixava o app em «The app is starting» para sempre
        self.assertNotRegex(d, r"(?m)^HEALTHCHECK NONE")
        self.assertIn("HEALTHCHECK --interval=15s --timeout=5s --start-period=60s --retries=3", d)
        self.assertIn("CMD python3 -c \"import socket; socket.create_connection(('127.0.0.1', 8099), 4).close()\"", d,
                      "o teste pergunta ao CorrerIA, na porta da tela (não ao neko, na 8080)")
        self.assertNotIn("HEALTHCHECK", read("Dockerfile"), "nos outros computadores, sem teste: «started» na hora")
        self.assertIn("rm -f /etc/neko/supervisord/supervisord.rendergroup.conf", d)
        # O Chrome da imagem do neko é o do dia em que ela saiu; o número da versão de hoje, no ADD, refaz a camada que o põe em dia
        up_to_date = d.index("ADD https://googlechromelabs.github.io/chrome-for-testing/LATEST_RELEASE_STABLE ")
        # E os outros programas do Debian, na mesma camada
        self.assertLess(up_to_date, d.index("apt-get -y --no-install-recommends -o Dpkg::Options::=--force-confold upgrade"))
        self.assertLess(up_to_date, d.index("COPY app/ /app/"), "antes do app: com o mesmo Chrome, a camada não baixa de novo")
        self.assertIn("COPY chrome/ /etc/correria/chrome/", d)
        self.assertIn("COPY chrome/policies.json /etc/opt/chrome/policies/managed/policies.json", d)
        self.assertIn("COPY config.yaml /app/config.yaml", d)
        self.assertTrue(d.rstrip().endswith('CMD ["python3", "/app/server.py"]'), "o CorrerIA é o processo principal, não o neko")
        self.assertRegex(read("Dockerfile"), r"(?m)^FROM python:3\.\d+-alpine$", "nos outros computadores, como antes")
        for n in ("supervisord.conf", "neko.sh", "policies.json"):
            self.assertTrue(os.path.exists(os.path.join(ROOT, "chrome", n)), n)
        conf = read("chrome", "supervisord.conf")
        self.assertIn("command=/etc/correria/chrome/neko.sh", conf)
        self.assertIn("files=/etc/neko/supervisord/*.conf", conf)
        self.assertIn("exec /usr/bin/neko serve --server.static /var/www", read("chrome", "neko.sh"))
        pol = json.loads(read("chrome", "policies.json"))
        self.assertFalse(pol["PasswordManagerEnabled"])
        self.assertFalse(os.path.exists(os.path.join(ROOT, "navegia")), "o NavegIA saiu do repositório")

    def test_como_o_supervisor_escolhe_a_imagem(self):
        """O Supervisor (supervisor/apps/build.py) recusa um build.yaml com uma imagem sem o «dono/» (RE_DOCKER_IMAGE_BUILD), passa a base dele
        (ghcr.io/home-assistant/base, o Alpine) no BUILD_FROM e o apt-get do Dockerfile.amd64 não existe lá. Sem o build.yaml ele não passa o
        BUILD_FROM: vale o FROM escrito em cada Dockerfile, o Dockerfile.<arq> antes do Dockerfile."""
        for n in ("build.yaml", "build.yml", "build.json"):
            self.assertFalse(os.path.exists(os.path.join(ROOT, n)), f"sem o {n}: o Supervisor o chama de obsoleto")
        awaited = {"amd64": "ghcr.io/m1k1o/neko/intel-google-chrome:3.2.0", "aarch64": "python:3.*-alpine"}
        file_list = re.findall(r"- (\w+)", re.search(r"^arch:\n((?:  - \w+\n)+)", read("config.yaml"), re.M).group(1))
        self.assertEqual(sorted(file_list), sorted(awaited), "as arquiteturas do config.yaml")
        for file in file_list:
            name = f"Dockerfile.{file}" if os.path.exists(os.path.join(ROOT, f"Dockerfile.{file}")) else "Dockerfile"
            froms = re.findall(r"^FROM\s+(\S+)", read(name), re.M)
            self.assertEqual([re.sub(r"^(python:3)\.\d+-", r"\1.*-", x) for x in froms], [awaited[file]], f"{file}: {name} com a imagem escrita, sem variável")
            code = "\n".join(x for x in read(name).splitlines() if not x.lstrip().startswith("#"))
            self.assertNotIn("BUILD_FROM", code, f"{file}: {name} sem o BUILD_FROM")

    def test_config_yaml(self):
        c = read("config.yaml")
        self.assertNotIn("hassio_role", c, "sem o NavegIA, o papel padrão basta (o /network/info e o /addons/<app>/info)")
        self.assertRegex(c, r"\nvideo: true\n")
        self.assertIn("  52000/udp: 52000\n  52000/tcp: 52000\n", c)
        self.assertEqual(re.findall(r"^  52000/(udp|tcp): O vídeo do Chrome virtual", c, re.M), ["udp", "tcp"])
        self.assertIn('  - "**/chrome/**/Cache/**"', c)
        self.assertEqual(str(chrome.WEBRTC_PORT), "52000")
