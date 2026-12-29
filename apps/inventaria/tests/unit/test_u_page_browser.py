"""As fotos de uma página que só se monta num navegador, pelo Leitor de página do CorrerIA: só quando a leitura simples não achou foto, com o limite por hora, e a
frase que diz onde ligar. A loja e o CorrerIA são de mentira."""
import threading
import time
import unittest.mock as mock

from _boot import server as S
from test_u_internet import Base

from ai import web_photos
from integrations import page_browser as B

SHELL = '<html><body><div id="root"></div><script src="/app.js"></script></body></html>'
RENDERED = '<html><head><title>Cafeteira Exemplo 220V</title></head><body><img src="/logo.png" alt="Loja"><img src="/f1.jpg" alt="Cafeteira Exemplo preta"></body></html>'


class PageBrowser(Base):
    def setUp(self):
        super().setUp()
        self.on, self.answer, self.asked = True, RENDERED, []
        B.PACE.recent.clear()

        def read(arq, key, app, url, log=None):
            self.asked.append((app, url))
            if isinstance(self.answer, Exception):
                raise self.answer
            return {"html": self.answer}
        for name, value in (("is_on", lambda arq: self.on), ("read", read)):
            p = mock.patch.object(B.rendered_page, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.loja.pagina("/p.html", SHELL)
        self.url = self.loja.base + "p.html"

    def photos(self):
        return S.page_images(self.url, B.try_read)[1]

    def test_the_photos_that_only_the_browser_shows(self):
        self.assertEqual(self.photos(), [self.loja.base + "f1.jpg"], "a do produto, sem a logo da loja")
        self.assertEqual(self.asked, [("inventario", self.url)])
        self.answer = '<meta property="og:image" content="/og.jpg">' + RENDERED
        self.assertEqual(self.photos(), [self.loja.base + "og.jpg"], "a que a página declara vale mais")
        self.answer = '<meta property="og:image" content="http://192.168.0.1/x.jpg">'
        with self.assertRaises(S.WebError), mock.patch.object(S, "WEB_ALLOW_LOCAL", False):
            S.fetch_image(self.photos()[0])

    def test_only_when_the_simple_reading_found_nothing(self):
        for page in ('<meta property="og:image" content="/a.jpg"><script>1</script>', "<p>" + "Uma página sem foto. " * 40 + "</p><script>1</script>"):
            self.loja.pagina("/p.html", page)
            self.photos()
        self.assertEqual(self.asked, [])

    def test_what_the_reader_does_not_read(self):
        self.answer = B.Unread("O site não deixa.", "robots")
        self.assertEqual(self.photos(), [])
        with mock.patch.object(B.PACE, "per_hour", 1):
            self.photos()
        self.assertEqual(len(self.asked), 1, "o limite por hora")
        self.assertIsNone(B._file(), "com a opção CorrerIA desligada aqui, nada é pedido")

    def test_one_at_a_time(self):
        running, most = [], []

        def slow(arq, key, app, url, log=None):
            running.append(1)
            most.append(len(running))
            time.sleep(0.02)
            running.pop()
            return {"html": RENDERED}
        with mock.patch.object(B.rendered_page, "read", slow):
            threads = [threading.Thread(target=self.photos) for _ in range(4)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
        self.assertEqual(max(most), 1)

    def test_says_where_to_turn_it_on(self):
        self.on = False
        job = {"stage": "busy", "msg": "", "results": []}
        with mock.patch.dict(S.WEB_JOBS, {"a" * 16: job}), mock.patch.object(web_photos, "ai_find_pages", return_value={"product": "", "pages": [self.url], "images": []}):
            web_photos._web_job_run("a" * 16, "Cafeteira", "", "ai_task.x")
        self.assertEqual(job["stage"], "error")
        self.assertTrue(job["msg"].endswith("Uma página só aparece num navegador. No CorrerIA, ligue Mais › Configurações › Integrações › Leitor de página."), job["msg"])


del Base
