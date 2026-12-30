"""O leitor de página por dentro (page_reader.py, page_gate.py e devtools.py), com um Chrome de mentira: o endereço que não é da internet, a saída que só vai a
um site, o processo sem poder nenhum que sempre morre, a pasta que sempre sai e o que a página não consegue. O de verdade: test_page_reader_chrome.py."""
import contextlib
import os
import re
import socket
import tempfile
import time
import types
import unittest
import unittest.mock as mock

from tests.base import ROOT, read_data, temp_folder
from tests.fake_devtools import FakeChrome
from tests.fake_sites import HOME_IP, OTHER_IP, SHOP_IP, Site, internet_of
from integrations import page_gate as G
from integrations import page_reader as R
from shared import internet

SHOP = "http://loja.exemplo.com/"


class TheAddress(unittest.TestCase):
    def refused(self, url, text=None):
        with self.assertRaises(R.Refused, msg=url) as e:
            R.check_address(url)
        self.assertEqual(e.exception.reason, "link", url)
        if text:
            self.assertEqual(str(e.exception), text, url)

    def test_only_pages_of_the_internet(self):
        with internet_of({}):
            self.assertEqual(R.check_address(" https://loja.exemplo.com/p?x=1#cor "), "https://loja.exemplo.com/p?x=1#cor")
            for url in ("", None, "loja", "file:///etc/passwd", "file:///C:/Windows/win.ini", "chrome://settings", "javascript:alert(1)", "data:text/html,oi", "ftp://loja.exemplo.com/",
                        "view-source:http://loja.exemplo.com/", "about:blank", "blob:http://loja.exemplo.com/x", "http://", "http://ana:senha@loja.exemplo.com/", "http://loja.exemplo.com@roteador.exemplo.com/",
                        "http://loja.exemplo.com\\@192.168.0.1/", "http://loja.exemplo.com/a b", "http://loja.exemplo.com/\r\nHost: x", "http://[::1", "http://loja.exemplo.com:porta/",
                        "http://loja.exemplo.com:8123/", "http://loja.exemplo.com:22/", "https://loja.exemplo.com/" + "a" * 2000):
                self.refused(url, R.LINK)

    def test_the_house_is_not_the_internet(self):
        with internet_of({}):
            for host in ("127.0.0.1", "localhost", "[::1]", "0.0.0.0", "10.0.0.1", "192.168.0.1", "172.30.32.2", "169.254.169.254", "100.64.0.1", "[fe80::1]", "[fd00::1]", "[::ffff:192.168.0.1]",
                         "[64:ff9b::c0a8:1]", "224.0.0.1", "roteador.exemplo.com", "misto.exemplo.com", "nat64.exemplo.com", "nao-existe.exemplo.com"):
                self.refused(f"http://{host}/", R.NOT_FOUND)

    def test_an_ipv4_inside_an_ipv6_is_checked(self):
        for ip, public in (("9.9.9.9", True), ("2606:4700:4700::1111", True), ("64:ff9b::808:808", True), ("64:ff9b::c0a8:101", False), ("::ffff:10.0.0.1", False), ("2002:c0a8:101::1", False),
                           ("239.255.255.250", False), ("fe80::1%eth0", False)):
            self.assertEqual(internet.is_public(ip), public, ip)


class TheGate(unittest.TestCase):
    def setUp(self):
        self.gate = G.Gate()
        self.addCleanup(self.gate.close)
        self.site = Site({"/": "da loja", "/grande": "a" * 300_000})
        self.addCleanup(self.site.close)

    def ask(self, raw):
        with socket.socket() as s:
            s.settimeout(10)
            s.connect(self.gate.server_address)
            s.sendall(raw)
            data = b""
            with contextlib.suppress(OSError):
                while piece := s.recv(65536):
                    data += piece
            return data

    def get(self, url, headers=b""):
        return self.ask(f"GET {url} HTTP/1.1\r\nHost: x\r\n".encode() + headers + b"\r\n")

    def test_a_site_opens_by_the_checked_address(self):
        with internet_of({SHOP_IP: self.site}) as tried:
            answer = self.get(SHOP, b"Proxy-Authorization: Basic x\r\nProxy-Connection: keep-alive\r\n")
            self.assertTrue(answer.endswith(b"da loja"), answer)
            self.assertEqual(tried, [(SHOP_IP, 80)])
            tunnel = self.ask(b"CONNECT loja.exemplo.com:443 HTTP/1.1\r\n\r\nGET / HTTP/1.0\r\n\r\n")
            self.assertTrue(tunnel.startswith(b"HTTP/1.1 200 OK\r\n\r\nHTTP/1.0 200"), tunnel)

    def test_what_is_not_a_site_is_refused(self):
        with internet_of({SHOP_IP: self.site, HOME_IP: self.site, "127.0.0.1": self.site}) as tried:
            for line in ("GET http://127.0.0.1/ HTTP/1.1", "GET http://localhost:8099/ HTTP/1.1", "GET http://roteador.exemplo.com/ HTTP/1.1", "GET http://misto.exemplo.com/ HTTP/1.1",
                         "GET http://loja.exemplo.com:8123/ HTTP/1.1", "GET ftp://loja.exemplo.com/ HTTP/1.1", "GET file:///etc/passwd HTTP/1.1", "GET / HTTP/1.1", "CONNECT 127.0.0.1:443 HTTP/1.1",
                         "CONNECT loja.exemplo.com:22 HTTP/1.1", "CONNECT [::1]:443 HTTP/1.1", "CONNECT seis.exemplo.com:443 HTTP/1.1", "CONNECT :443 HTTP/1.1", "lixo", "GET http://[::1 HTTP/1.1"):
                self.assertTrue(self.ask(line.encode() + b"\r\n\r\n").startswith(b"HTTP/1.1 403"), line)
            self.assertEqual((tried, self.site.hits), ([], []))

    def test_a_name_that_changes_in_the_middle_keeps_going_to_the_site(self):
        answers = [[SHOP_IP], [HOME_IP], [OTHER_IP]]
        with internet_of({SHOP_IP: self.site}, {"muda.exemplo.com": lambda: answers.pop(0)}) as tried:
            for _ in range(3):
                self.assertTrue(self.get("http://muda.exemplo.com/").endswith(b"da loja"))
        self.assertEqual((tried, len(answers)), ([(SHOP_IP, 80)] * 3, 2), "o nome só foi perguntado uma vez")

    def test_a_name_with_two_addresses_stays_in_the_first_that_answers(self):
        with internet_of({SHOP_IP: self.site, OTHER_IP: None}, {"dois.exemplo.com": [OTHER_IP, SHOP_IP]}) as tried:
            self.assertTrue(self.get("http://dois.exemplo.com/").endswith(b"da loja"))
            self.assertTrue(self.get("http://dois.exemplo.com/").endswith(b"da loja"))
        self.assertEqual(tried, [(OTHER_IP, 80), (SHOP_IP, 80), (SHOP_IP, 80)])
        with internet_of({SHOP_IP: None}), self.assertRaises(OSError):
            self.gate.connect("loja.exemplo.com", 80)

    def test_two_at_once_agree_on_one_address(self):
        with internet_of({SHOP_IP: self.site, OTHER_IP: self.site}) as tried:
            class Taken(dict):
                def get(self, key):
                    return None  # a outra ligação ainda não tinha dito qual
            self.gate.pinned = Taken({"loja.exemplo.com": OTHER_IP})
            self.gate.connect("loja.exemplo.com", 80).close()
        self.assertEqual(tried, [(SHOP_IP, 80), (OTHER_IP, 80)])

    def test_a_page_that_never_ends_stops(self):
        with internet_of({SHOP_IP: self.site}), mock.patch.object(G, "MAX_BYTES", 100_000):
            self.assertLess(len(self.get(SHOP + "grande")), 200_000)
            self.assertEqual(self.get(SHOP), b"", "depois do limite, nada mais passa")

    def test_too_many_connections_and_headers(self):
        self.assertTrue(self.get(SHOP, b"X: y\r\n" * 300).startswith(b"HTTP/1.1 403"))
        for _ in range(G.MAX_OPEN):
            self.assertTrue(self.gate.slots.acquire(timeout=5))  # a ligação de cima pode ainda estar saindo
        self.assertEqual(self.get(SHOP), b"")
        for _ in range(G.MAX_OPEN):
            self.gate.slots.release()

    def test_an_idle_connection_ends(self):
        quiet = Site({"/": lambda handler: time.sleep(1)})
        self.addCleanup(quiet.close)
        with internet_of({SHOP_IP: quiet}), mock.patch.object(G, "IDLE", 0.1):
            self.assertEqual(self.get(SHOP), b"")

    def test_the_test_mode_opens_this_computer(self):
        with mock.patch.object(internet, "LOCAL_TEST_NETWORK", True):
            self.assertTrue(self.get(f"http://127.0.0.1:{self.site.port}/").endswith(b"da loja"))
            self.assertEqual(R.check_address("http://127.0.0.1:1234/"), "http://127.0.0.1:1234/")


class TheReading(unittest.TestCase):
    def setUp(self):
        self.folder, self.logs = temp_folder(self), []
        for target, name, value in ((tempfile, "tempdir", self.folder), (R, "QUIET", 0), (R, "SETTLED", 0.3)):
            p = mock.patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.reader = R.PageReader(lambda *a: self.logs.append(" ".join(map(str, a))), program=__file__)

    def read(self, chrome, url=SHOP, **limits):
        self.addCleanup(chrome.close)
        with internet_of({}), mock.patch.object(R.subprocess, "Popen", chrome), mock.patch.object(R.os, "killpg", lambda pid, signal: chrome.kill(), create=True), \
                mock.patch.multiple(R, **limits) if limits else contextlib.nullcontext():
            try:
                return self.reader.read(url)
            finally:
                self.assertTrue(chrome.dead or not chrome.args, "o processo ficou")
                self.assertEqual(os.listdir(self.folder), [], "a pasta ficou")

    def refused(self, chrome, reason="nao_abriu", text=None, **k):
        with self.assertRaises(R.Refused) as e:
            self.read(chrome, **k)
        self.assertEqual(e.exception.reason, reason)
        if text:
            self.assertEqual(str(e.exception), text)

    def test_the_page_after_it_settles(self):
        loading = {"ready": "loading", "size": 1, "status": 200, "url": SHOP}
        chrome = FakeChrome({"title": "Café", "text": "R$ 10"}, states=[loading, dict(loading, ready="complete", size=5)])
        self.assertEqual(self.read(chrome), {"url": SHOP, "status": 200, "title": "Café", "text": "R$ 10", "html": "<html><body>oi</body></html>"})
        methods = [m for m, _, _ in chrome.calls]
        self.assertLess(methods.index("Browser.setDownloadBehavior"), methods.index("Page.navigate"), "o download fecha antes de abrir o endereço")
        self.assertIn(("Browser.setDownloadBehavior", {"behavior": "deny", "browserContextId": "c1"}, None), chrome.calls)
        self.assertTrue(all(p.get("contextId") == 7 for m, p, _ in chrome.calls if m == "Runtime.evaluate"), "a medida sai do mundo à parte")
        self.assertNotIn("origin:", chrome.head.lower())
        self.assertEqual(self.logs, [])

    def test_a_page_that_keeps_asking_the_internet(self):
        self.assertEqual(self.read(FakeChrome(idle=False))["text"], "oi")

    def test_the_process_has_no_power(self):
        chrome = FakeChrome()
        with mock.patch.dict(os.environ, {"SUPERVISOR_TOKEN": "segredo-da-casa", "CORRERIA_DATA": "/data", "HTTP_PROXY": "http://x"}):
            self.read(chrome)
        env, args = chrome.options["env"], chrome.args
        self.assertEqual(set(env) - {"PATH", "LANG", "TZ", "SYSTEMROOT"}, {"HOME", "TMPDIR", "TEMP", "TMP", "XDG_RUNTIME_DIR"})
        self.assertEqual({env["HOME"], env["TMPDIR"], env["TMP"]}, {chrome.options["cwd"]})
        self.assertNotIn("segredo-da-casa", str((args, env)))
        self.assertFalse([a for a in args if "remote-allow-origins" in a], "outro site não conversa com o DevTools")
        for flag in ("--headless=new", "--js-flags=--jitless", "--disable-extensions", "--proxy-bypass-list=<-loopback>", "--remote-debugging-address=127.0.0.1",
                     "--force-webrtc-ip-handling-policy=disable_non_proxied_udp", "--disable-quic", f"--user-data-dir={env['HOME']}"):
            self.assertIn(flag, args)
        self.assertRegex(" ".join(args), r"--proxy-server=http://127\.0\.0\.1:\d+ about:blank$")
        self.assertIs(chrome.options["start_new_session"], os.name != "nt")

    def test_in_the_container_it_runs_as_its_own_user(self):
        chrome, killed = FakeChrome(), []
        users = types.SimpleNamespace(getpwnam=lambda name: {"reader": types.SimpleNamespace(pw_uid=901, pw_gid=902)}[name])
        processes = [(4242, 4242, 100), (77, 77, 10), (1, 1, 10)]
        with mock.patch.dict("sys.modules", pwd=users), mock.patch.object(R.os, "geteuid", lambda: 0, create=True), mock.patch.object(R.shutil, "chown") as owner, \
                mock.patch.object(R, "_processes", lambda: [p for p in processes if (p[0], 9) not in killed]), mock.patch.object(R.os, "kill", lambda pid, signal: killed.append((pid, signal))), \
                mock.patch.object(R.os, "stat", self.stat_of({"/proc/4242": 901, "/proc/77": 901, "/proc/1": 0})):
            self.read(chrome)
        self.assertEqual((chrome.options["user"], chrome.options["group"], chrome.options["extra_groups"]), (901, 902, []))
        owner.assert_called_once_with(chrome.options["cwd"], 901, 902)
        self.assertEqual(killed, [(4242, 9), (77, 9)], "morre também o que saiu do grupo, e só o que é do leitor")
        self.reader.user = "ninguem"
        with mock.patch.dict("sys.modules", pwd=users), mock.patch.object(R.os, "geteuid", lambda: 0, create=True):
            self.refused(FakeChrome(), text=R.FAILED)  # como root, nunca
        self.assertIn("falta o usuário do leitor", self.logs[-1])

    @staticmethod
    def stat_of(owners):
        real = os.stat
        return lambda path, *a, **k: types.SimpleNamespace(st_uid=owners[path]) if path in owners else real(path, *a, **k)

    def test_what_is_not_a_page(self):
        self.refused(FakeChrome(went={"errorText": "net::ERR_ABORTED"}), "arquivo", R.IS_FILE)
        self.refused(FakeChrome(went={"isDownload": True}), "arquivo", R.IS_FILE)
        self.refused(FakeChrome(went={"errorText": "net::ERR_TUNNEL_CONNECTION_FAILED"}), text=R.NOT_OPEN)
        self.refused(FakeChrome({"html": ""}), text=R.NOT_OPEN)
        for url in ("chrome-error://chromewebdata/", "file:///etc/passwd", "about:blank"):
            self.refused(FakeChrome({"url": url}), text=R.NOT_OPEN)
        self.refused(FakeChrome({"url": "http://roteador.exemplo.com/"}), "link", R.NOT_FOUND)
        self.refused(FakeChrome({"html": {"a": 1}, "url": "http://outro.exemplo.com:81/"}), "link")

    def test_an_alert_is_closed_and_a_refusal_is_not_the_end(self):
        chrome = FakeChrome(events=[{"method": "Page.javascriptDialogOpening", "params": {}, "sessionId": "s1"}, {"method": "Outro.aviso"}])
        self.read(chrome)
        self.assertIn(("Page.handleJavaScriptDialog", {"accept": False}, "s1"), chrome.calls)

    def test_it_always_ends(self):
        self.refused(FakeChrome(answers={"Page.navigate": None}), text=R.SLOW, patience=lambda: 1)
        self.refused(FakeChrome(answers={"Runtime.evaluate": {"error": {"message": "sem contexto"}}}), text=R.FAILED, patience=lambda: 1.5, LAST_CALL=1)
        self.refused(FakeChrome(opens=False), text=R.FAILED)
        growing = FakeChrome(states=[{"ready": "complete", "size": n, "status": 200, "url": SHOP} for n in range(400)])
        self.assertEqual(self.read(growing, patience=lambda: 2, LAST_CALL=1)["text"], "oi")
        self.refused(FakeChrome({"html": "x" * 90_000}), text=R.FAILED, patience=lambda: 5) if self.small_messages() else None

    def small_messages(self):
        from integrations import devtools
        p = mock.patch.object(devtools, "MAX_MESSAGE", 50_000)
        p.start()
        self.addCleanup(p.stop)
        return True

    def test_a_page_that_eats_the_computer_stops(self):
        with mock.patch.object(R, "_processes", lambda: [(4242, 4242, 2000), (4243, 4242, 1500), (9, 9, 9000)]):
            self.refused(FakeChrome(idle=False), text=R.TOO_BIG)
        with mock.patch.object(R, "_folder_size", lambda folder: 301):
            self.refused(FakeChrome(idle=False), text=R.TOO_BIG)

    def test_the_memory_and_the_disk_are_measured(self):
        proc = os.path.join(self.folder, "proc", "12")
        os.makedirs(proc)
        with open(os.path.join(proc, "stat"), "w", encoding="utf-8") as f:
            f.write("12 (chrome (x) y) S 1 4242 4242 " + " ".join(["0"] * 17) + " 25000 0")
        self.assertEqual(R._processes(os.path.join(self.folder, "proc")), [(12, 4242, 102)])
        with open(os.path.join(proc, "grande"), "wb") as f:
            f.write(b"x" * 2_000_000)
        self.assertEqual(R._folder_size(proc), 2)

    def test_the_folder_of_a_crash_leaves_on_the_next_page(self):
        old, new = (os.path.join(self.folder, R.PREFIX + n) for n in ("velha", "nova"))
        os.mkdir(old)
        os.mkdir(new)
        os.utime(old, (1, 1))
        profile = self.reader._new_profile()
        self.assertEqual(sorted(os.listdir(self.folder)), sorted([R.PREFIX + "nova", os.path.basename(profile)]))
        with mock.patch.object(R.shutil, "rmtree"), mock.patch.object(R.time, "sleep"):
            self.reader._erase(profile)
        self.assertIn("não saiu inteira", self.logs[-1])

    def test_a_process_that_does_not_die_is_said(self):
        chrome = FakeChrome()
        self.addCleanup(chrome.close)
        with mock.patch.object(chrome, "wait", side_effect=R.subprocess.TimeoutExpired("chrome", 5)), mock.patch.object(R.os, "killpg", side_effect=ProcessLookupError, create=True):
            self.reader._stop(chrome, None)
        self.assertIn("não fechou", self.logs[-1])

    def test_without_the_program(self):
        self.reader.program = os.path.join(self.folder, "sem-chrome")
        self.assertFalse(self.reader.available())
        self.refused(FakeChrome(), "sem_leitor")


class TheContainer(unittest.TestCase):
    """O que o AppArmor e a imagem prometem. A prova com o perfil ligado é o tests/running.sh, na ação Publicar."""

    def test_the_profile_sees_nothing_of_the_house(self):
        text = read_data(os.path.join(ROOT, "apparmor.txt"))
        block = text.split("  profile reader ", 1)[1].split("\n  }", 1)[0]
        rules = [line.strip() for line in block.splitlines()[1:] if line.strip() and not line.strip().startswith("#")]
        allowed, denied = [r for r in rules if not r.startswith("deny ")], " ".join(r for r in rules if r.startswith("deny "))
        first = {name for r in allowed for path in re.findall(r"(?:^|\s)/(\{[^}]*\}|[^/{\s]*)", r) for name in path.strip("{}").split(",")}
        self.assertEqual(first, {"", "opt", "etc", "lib", "lib64", "usr", "sys", "dev", "tmp"}, "só o Chrome, o sistema e a pasta de passagem")
        self.assertIn(f"owner /tmp/{R.PREFIX}*/{{,**}} mrwlk,", allowed)
        self.assertFalse([r for r in allowed if r.startswith("/tmp/") and r != "/tmp/ r,"])
        for folder in ("data", "share", "ssl", "media", "config"):
            self.assertIn(folder, denied)
        self.assertEqual([r for r in allowed if r.startswith("capability")], [])
        self.assertIn("deny capability,", denied)
        self.assertEqual([r for r in allowed if r[0] == "/" and re.search(r" [a-z]*[iupc]x\b", r)], ["/opt/google/chrome/{chrome,chrome_crashpad_handler} rix,"], "nenhum outro programa")
        self.assertIn(f"  {R.PROGRAM} cx -> reader,\n", text)

    def test_the_image_has_the_user(self):
        docker = read_data(os.path.join(ROOT, "Dockerfile.amd64"))
        self.assertRegex(docker, rf"useradd --system [^\n]*--shell /usr/sbin/nologin {R.USER};")
        self.assertIn(f"test -x {R.PROGRAM}", docker)
