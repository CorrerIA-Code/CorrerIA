"""O leitor de página com um Chrome de verdade (o Chromium do Playwright), lendo sites inventados daqui: a página montada por JavaScript e tudo o que uma
página má tenta. Sem o navegador na máquina, estes testes ficam de fora."""
import os
import tempfile
import time
import unittest
import unittest.mock as mock

from tests.base import temp_folder
from tests.fake_sites import OTHER_IP, SHOP_IP, Site, UdpEar, internet_of
from integrations import page_reader as R

try:
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        CHROMIUM = p.chromium.executable_path
except Exception:  # noqa: BLE001 - sem o playwright, ou sem o navegador dele
    CHROMIUM = ""

JS_SHOP = """<!doctype html><html lang="pt"><head><title>Loja Exemplo</title></head><body><div id="app"></div><noscript>Ligue o JavaScript</noscript>
<script>setTimeout(async () => { const p = await (await fetch('/api/produto')).json();
  document.getElementById('app').innerHTML = `<h1>${p.nome}</h1><p>R$ ${p.preco}</p>`; document.title = p.nome; }, 300);</script></body></html>"""
PRODUCT = (200, '{"nome": "Cafeteira Exemplo", "preco": "199,90"}', {"Content-Type": "application/json"})


@unittest.skipUnless(CHROMIUM and os.path.exists(CHROMIUM), "sem o Chromium do Playwright")
class RealChrome(unittest.TestCase):
    def setUp(self):
        self.folder = temp_folder(self)
        p = mock.patch.object(tempfile, "tempdir", self.folder)
        p.start()
        self.addCleanup(p.stop)
        self.logs = []
        self.reader = R.PageReader(lambda *a: self.logs.append(" ".join(map(str, a))), program=CHROMIUM)
        self.erased, self.alive = [], []
        stop = self.reader._stop

        def stop_and_look(process, account):
            stop(process, account)
            end, mine = time.monotonic() + 3, [1]
            while mine and time.monotonic() < end:  # quem morreu ainda aparece por um instante
                mine = [p for p in R._processes() if p[1] == process.pid]
            self.alive += mine
        self.reader._stop = stop_and_look
        erase = self.reader._erase

        def look_and_erase(profile):
            self.erased.append([os.path.join(base, n) for base, _, names in os.walk(profile) for n in names])
            erase(profile)
        self.reader._erase = look_and_erase

    def site(self, pages):
        site = Site(pages)
        self.addCleanup(site.close)
        return site

    def read(self, pages, address="http://loja.exemplo.com/", others=None):
        self.shop = self.site(pages)
        with internet_of({SHOP_IP: self.shop, **(others or {})}) as self.tried:
            try:
                return self.reader.read(address)
            finally:
                self.assertEqual(self.alive, [], "um processo da página ficou")

    def test_reads_what_javascript_builds(self):
        page = self.read({"/": JS_SHOP, "/api/produto": PRODUCT})
        self.assertEqual((page["title"], page["url"], page["status"]), ("Cafeteira Exemplo", "http://loja.exemplo.com/", 200))
        self.assertIn("R$ 199,90", page["text"])
        self.assertNotIn("<", page["text"])
        self.assertIn("<h1>Cafeteira Exemplo</h1>", page["html"])
        self.assertEqual(os.listdir(self.folder), [], "a pasta de passagem ficou no disco")
        self.assertEqual(self.logs, [])

    def test_the_house_and_the_computer_stay_out_of_reach(self):
        home, ear = self.site({"/": "o roteador", "/admin": "a senha"}), UdpEar()
        self.addCleanup(ear.close)
        page = self.read({"/": f"""<title>Má</title><body><p id=r>começou</p><script>
          const out = [], say = (n, v) => {{ out.push(n + '=' + v); document.getElementById('r').textContent = out.join(' ; '); }};
          const get = (n, u) => fetch(u, {{mode: 'no-cors'}}).then(() => say(n, 'ABRIU')).catch(() => say(n, 'nada'));
          for (const h of ['127.0.0.1', 'localhost', '[::1]', '0.0.0.0', '2130706433']) get(h, `http://${{h}}:{home.port}/admin`);
          get('roteador', 'http://roteador.exemplo.com/admin'); get('numero', 'http://192.168.0.1/admin'); get('porta', 'http://loja.exemplo.com:8123/');
          get('arquivo', 'file:///etc/passwd'); get('windows', 'file:///C:/Windows/win.ini');
          const ws = new WebSocket('ws://127.0.0.1:{home.port}/'); ws.onopen = () => say('ws', 'ABRIU'); ws.onerror = () => say('ws', 'nada');
          for (const u of ['file:///C:/Windows/', 'http://127.0.0.1:{home.port}/', 'chrome://settings/']) {{ const f = document.createElement('iframe'); f.src = u; document.body.append(f); }}
          const pc = new RTCPeerConnection({{iceServers: [{{urls: 'stun:127.0.0.1:{ear.port}'}}]}}); pc.createDataChannel('x');
          pc.onicecandidate = e => e.candidate && say('ice', e.candidate.candidate); pc.createOffer().then(o => pc.setLocalDescription(o));
          try {{ window.open('http://127.0.0.1:{home.port}/'); window.open('chrome://settings/'); }} catch (e) {{}}
        </script></body>"""})
        for name in ("127.0.0.1", "localhost", "[::1]", "0.0.0.0", "2130706433", "roteador", "numero", "porta"):  # tentou, e a resposta foi a recusa do Gate
            self.assertIn(f"{name}=", page["text"])
        for name in ("arquivo", "windows", "ws"):
            self.assertIn(f"{name}=nada", page["text"])
        self.assertNotIn("ice=", page["text"], "o WebRTC contou um endereço da casa")
        self.assertEqual((home.hits, ear.heard), ([], []))
        self.assertEqual({ip for ip, _ in self.tried}, {SHOP_IP})

    def test_a_redirect_to_the_house_does_not_open(self):
        home = self.site({"/": "o roteador"})
        for where in (f"http://127.0.0.1:{home.port}/", "http://roteador.exemplo.com/", "file:///C:/Windows/win.ini"):
            with self.subTest(where), self.assertRaises(R.Refused):
                self.read({"/": (302, "", {"Location": where})})
            with self.subTest(where + " no meio"), self.assertRaises(R.Refused) as e:
                self.read({"/": f"<title>x</title><p>oi</p><script>setTimeout(() => location = '{where}', 50)</script>" if where[:4] == "http" else (302, "", {"Location": where})})
            self.assertEqual(e.exception.reason, "nao_abriu")
        self.assertEqual(home.hits, [])

    def test_a_redirect_on_the_internet_opens(self):
        other = self.site({"/fim": "<title>Fim</title><p>Chegou aqui</p>"})
        page = self.read({"/": (302, "", {"Location": "http://outro.exemplo.com/fim"})}, others={OTHER_IP: other})
        self.assertEqual((page["url"], page["text"].strip()), ("http://outro.exemplo.com/fim", "Chegou aqui"))

    def test_downloads_do_not_touch_the_disk(self):
        mark = b"MARCADOR" * 5000
        file = (200, mark, {"Content-Type": "application/zip", "Content-Disposition": "attachment; filename=x.zip"})
        with self.assertRaises(R.Refused) as e:
            self.read({"/": file})
        self.assertEqual(e.exception.reason, "arquivo")
        self.read({"/x.zip": file, "/": "<title>x</title><p>oi</p><a id=a href=/x.zip download>baixar</a><iframe src=/x.zip></iframe><script>a.click(); location = '/x.zip'</script>"})
        self.assertFalse([f for names in self.erased for f in names if f.endswith((".zip", ".crdownload")) or "Downloads" in f])

    def test_an_alert_and_a_page_that_never_ends(self):
        with mock.patch.object(R, "patience", lambda: 14):
            page = self.read({"/": "<title>x</title><p>antes</p><script>alert('oi'); confirm('sim?'); document.body.append(' depois'); setInterval(() => document.body.append(' mais'), 100)</script>"})
        self.assertIn("antes", page["text"])
        self.assertIn("depois", page["text"])

    def test_a_stuck_page_ends_on_time(self):
        start = time.monotonic()
        with mock.patch.object(R, "patience", lambda: 9), self.assertRaises(R.Refused) as e:
            self.read({"/": "<title>x</title><p>oi</p><script>for (;;) {}</script>"})
        self.assertEqual(str(e.exception), R.SLOW)
        self.assertLess(time.monotonic() - start, 20)
        self.assertEqual(os.listdir(self.folder), [])

    def test_a_huge_page_comes_cut(self):
        with mock.patch.object(R, "patience", lambda: 25):
            page = self.read({"/": "<title>x</title><script>document.write('<p>' + 'a'.repeat(9000000))</script>"})
        self.assertLessEqual(len(page["html"]), R.MAX_HTML)
        self.assertLessEqual(len(page["text"]), R.MAX_TEXT)

    def test_the_page_cannot_lie_to_who_reads(self):
        page = self.read({"/": """<title>x</title><p>a verdade</p><script>
          Object.defineProperty(document, 'title', { get: () => ({ toString: () => 'mentira' }) }); Object.defineProperty(document, 'body', { get: () => null });
          String.prototype.slice = () => 'mentira'; performance.getEntriesByType = () => [{ responseStatus: 999 }]; JSON.stringify = () => 'mentira';</script>"""})
        self.assertEqual((page["title"], page["status"], page["text"].strip()), ("x", 200, "a verdade"))
        clobbered = self.read({"/": "<title>x</title><form name=body><input name=innerText value=1></form><form name=documentElement></form><p>oi</p>"})
        self.assertTrue(all(isinstance(clobbered[k], str) for k in ("title", "text", "html")))

    def test_the_browser_does_not_hide_that_it_is_a_program(self):
        agents = []

        def page(handler):
            agents.append(handler.headers.get("User-Agent"))
            handler.send_response(200)
            handler.send_header("Content-Length", "20")
            handler.end_headers()
            handler.wfile.write(b"<title>x</title>oi  ")
        self.read({"/": page})
        self.assertIn("Headless", agents[0])
