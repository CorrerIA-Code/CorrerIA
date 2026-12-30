"""O quadro Foto da NASA do dia: o nasa_photo.py (o que vem, o dia de vídeo, a cópia, de quanto em quanto se pede), o board/nasa.py (a tradução pela IA) e o
quadro no servidor e na Tela cheia. A NASA é de mentira, com a forma do guia dela; as fotos, os nomes e os textos são inventados. CORRERIA_PRINTS=<pasta>
guarda as fotos da tela."""
import base64
import contextlib
import io
import json
import os
import shutil
import tempfile
import time
import unittest
import unittest.mock as mock
import urllib.error

from tests.test_photos import PANEL_UI
from tests.test_board import Base, S, request_url
from tests.test_screen_read_only_connections import Screen166
from tests.test_screen_last_backup import HomeUpToDate
from board import nasa as B
from integrations import nasa_photo as N

JPG = b"\xff\xd8\xff\xe0foto inventada"
ASSET = "https://assets.science.nasa.gov/dynamicimage/assets/exemplo"
NOON = time.mktime((2026, 11, 16, 12, 0, 0, 0, 0, -1))


def photo(day, title="Nebulosa da Ana", kind="image", **more):
    return dict({"date": day, "post_id": 1, "title": title, "permalink": "https://science.nasa.gov/image-article/x/", "media_type": kind, "explanation": "<strong>Explanation:</strong> A <a href=\"https://x\">cloud</a> of gas &amp; dust .",
                 "credit": "x", "copyright": "<b> Image Credit &amp; Copyright: </b> <a href=\"mailto:x\">Beto Exemplo</a>", "alt": "x", "url": "https://science.nasa.gov/image-article/x/",
                 "hdurl": f"{ASSET}/{day}.jpg?w=3840&h=2160&fit=clip&crop=faces%2Cfocalpoint", "basic_html": "<html>", "basic_html_url": "x"}, **more)


ADDRESS = "https://science.nasa.gov/wp-json/wp/v2/apod-basic"


class FakeNasa:
    def __init__(self, *days):
        self.list, self.asked, self.down, self.body = list(days), [], False, JPG

    def __call__(self, url, limit):
        self.asked.append(url)
        if self.down:
            raise N.NasaError(N.SILENT)
        return json.dumps(self.list).encode() if "apod-basic" in url else self.body


class Reading(unittest.TestCase):
    def test_the_newest_photo_and_the_name_of_who_made_it(self):
        found, latest = N.newest([photo("2026-11-14"), photo("2026-11-16", kind="video", hdurl=""), photo("2026-11-15", "Lua &amp; Sol")])
        self.assertEqual((found["day"], found["title"], found["credit"], found["about"], latest), ("2026-11-15", "Lua & Sol", "Beto Exemplo", "A cloud of gas & dust.", "2026-11-16"))
        self.assertEqual(N.newest(photo("2026-11-15"))[0]["day"], "2026-11-15", "uma só, sem a lista")
        for bad in ([], "x", [None, 3], [photo("ontem")], [photo("2026-11-15", hdurl="https://nasa.gov.fora.example/a.jpg")], [photo("2026-11-15", hdurl="http://nasa.gov/a.jpg")], [photo("2026-11-15", title=" ")], [photo("2026-11-15", hdurl="https://[x")]):
            self.assertIsNone(N.newest(bad)[0])
        self.assertEqual([N.credit(x) for x in ("Aldo Exemplo", "<b>Credit:</b> Ana , NASA", "Image Credit: NASA", None)], ["Aldo Exemplo", "Ana, NASA", "NASA", ""])
        self.assertTrue(N.plain("palavra " * 90, 100).endswith("palavra…"))

    def test_the_size_asked(self):
        self.assertEqual(N.smaller(f"{ASSET}/a.jpg?w=3840&h=2160&fit=clip"), f"{ASSET}/a.jpg?w=1920&h=1080&fit=clip")
        for same in (f"{ASSET}/a.jpg", f"{ASSET}/a.jpg?w=800&h=600", f"{ASSET}/a.jpg?w=9999", f"{ASSET}/a.jpg?w=x&h=9999"):
            self.assertEqual(N.smaller(same), same)

    def test_the_door(self):
        for answer, why in ((urllib.error.HTTPError("https://x", 503, "x", {}, None), "não respondeu"), (OSError("x"), "não respondeu"), (io.BytesIO(b"x" * 11), "grande demais")):
            with mock.patch.object(N.internet, "open_", side_effect=answer if isinstance(answer, Exception) else None, return_value=contextlib.nullcontext(answer)), self.assertRaisesRegex(N.NasaError, why):
                N._open("https://science.nasa.gov/x", 10)
        with self.assertRaises(N.NasaError):
            N._open("http://127.0.0.1:9/x", 10)


class Keeping(unittest.TestCase):
    def setUp(self):
        self.folder = os.path.join(tempfile.mkdtemp(), "nasa")
        self.addCleanup(shutil.rmtree, os.path.dirname(self.folder), True)
        self.nasa, self.on, self.said, self.log = FakeNasa(photo("2026-11-16")), True, None, []
        self.p = self.new()

    def new(self):
        return N.NasaPhoto(self.folder, lambda: self.on, lambda title, about: self.said(title, about) if self.said else None, lambda: ADDRESS, lambda *a: self.log.append(a), self.nasa)

    def test_one_request_a_day_and_one_copy(self):
        self.p.step(NOON)
        page = self.p.page()
        self.assertEqual({k: v for k, v in page.items() if k != "id"}, {"titulo": "Nebulosa da Ana", "texto": "", "credito": "Beto Exemplo", "dia": "2026-11-16"})
        self.assertEqual((len(self.nasa.asked), "per_page=5" in self.nasa.asked[0], "w=1920&h=1080" in self.nasa.asked[1]), (2, True, True))
        self.assertEqual(self.p.image(page["id"]), (JPG, "image/jpeg"))
        for bad in ("0" * 16, "", None, "photo.json"):
            self.assertIsNone(self.p.image(bad))
        for h in (1, 7, 11):
            self.p.step(NOON + h * 3600)
        self.assertEqual(len(self.nasa.asked), 2, "a de hoje já veio")
        self.nasa.list.append(photo("2026-11-17", "Lua do Beto", hdurl=f"{ASSET}/b.png"))
        self.nasa.body = b"\x89PNG\r\n\x1a\nx"
        self.p.step(NOON + 14 * 3600)
        self.assertEqual(len(self.nasa.asked), 2, "antes das 3h, espera")
        self.p.step(NOON + 16 * 3600)
        new = self.new().page()
        self.assertEqual((new["titulo"], self.p.image(new["id"])[1], sorted(os.listdir(self.folder))), ("Lua do Beto", "image/png", sorted([new["id"], "photo.json"])), "a de ontem sai")

    def test_a_video_day_keeps_the_last_photo(self):
        self.p.step(NOON)
        first = self.p.page()["id"]
        self.nasa.list.append(photo("2026-11-17", kind="video", hdurl=""))
        self.p.step(NOON + 24 * 3600)
        self.p.step(NOON + 31 * 3600)
        self.assertEqual((self.p.page()["id"], len(self.nasa.asked)), (first, 3), "um pedido só, também no dia de vídeo")

    def test_late_or_down(self):
        self.p.step(NOON + 24 * 3600)  # a do dia 17 não saiu
        self.p.step(NOON + 27 * 3600)
        self.assertEqual(len(self.nasa.asked), 2)
        self.p.step(NOON + 30 * 3600)
        self.assertEqual(len(self.nasa.asked), 3, "6 horas depois, olha de novo")
        self.nasa.down = True
        self.p.step(NOON + 48 * 3600)
        self.assertEqual((self.p.error(), self.p.page()["dia"]), (N.SILENT, "2026-11-16"), "fica a de antes")
        self.p.step(NOON + 48.5 * 3600)
        self.p.step(NOON + 49 * 3600)
        self.assertEqual(len(self.nasa.asked), 5, "sem resposta, de hora em hora")
        self.nasa.down, self.nasa.list = False, []
        self.p.step(NOON + 50 * 3600)
        self.assertIn("nenhuma foto", self.p.error())
        self.nasa.list, self.nasa.body = [photo("2026-11-18")], b"<html>"
        self.p.step(NOON + 51 * 3600)
        self.assertEqual((self.p.error(), self.p.page()["dia"]), (N.SILENT, "2026-11-16"), "o que não é foto não entra")

    def test_off_the_copy_goes_away(self):
        self.p.step(NOON)
        self.on = False
        self.p.step(NOON)
        self.assertEqual((os.path.exists(self.folder), self.p.page(), len(self.nasa.asked)), (False, None, 2))

    def test_in_portuguese_once(self):
        said = []
        self.said = lambda title, about: said.append((title, about)) or (("A nuvem", "Gás e poeira.") if len(said) > 1 else ("", ""))
        self.p.step(NOON)
        self.assertEqual(self.p.page()["titulo"], "Nebulosa da Ana", "a IA não respondeu: em inglês, só o título")
        self.p.step(NOON + 60)
        self.p.step(NOON + 120)
        self.assertEqual((self.p.page()["titulo"], self.p.page()["texto"], said), ("A nuvem", "Gás e poeira.", [("Nebulosa da Ana", "A cloud of gas & dust.")] * 2))
        self.nasa.list, self.said = [photo("2026-11-17")], lambda title, about: said.append(1) or ("", "")
        for k in range(5):
            self.p.step(NOON + 24 * 3600 + k)
        self.assertEqual(len(said), 5, "três tentativas para cada foto")


class Translating(Base):
    def test_by_the_house_ai(self):
        S.save_config({"ia_on": False})
        self.assertIsNone(B.translate("a", "b"))
        S.save_config({"ia_on": True})
        with mock.patch.object(S, "TOKEN", ""), mock.patch.object(B.answer, "who_answers", return_value="ha"):
            self.assertIsNone(B.translate("a", "b"), "sem IA nenhuma")
        with mock.patch.object(S, "TOKEN", "x"), mock.patch.object(B.answer, "who_answers", return_value="ha"), mock.patch.object(B.home_assistant, "ha_post") as post:
            post.return_value = {"service_response": {"data": "**Título: A nuvem da Ana**\n\nÉ gás.\nÉ poeira.\n"}}
            self.assertEqual(B.translate("Ana's cloud", "It is gas."), ("A nuvem da Ana", "É gás. É poeira."))
            self.assertIn("It is gas.", post.call_args.args[1]["instructions"])
            for bad in ({}, {"service_response": {"data": "uma linha só"}}):
                post.return_value = bad
                self.assertEqual(B.translate("a", "b"), ("", ""))
            post.side_effect = OSError("x")
            self.assertEqual(B.translate("a", "b"), ("", ""))
        with mock.patch.object(B.answer, "who_answers", return_value="gemini"), mock.patch.object(B.provider_apis, "generate", return_value=("A nuvem\nÉ gás.", {}, "m")) as ask, mock.patch.object(B.providers, "record_direct") as used:
            self.assertEqual(B.translate("a", "b"), ("A nuvem", "É gás."))
            ask.side_effect = B.provider_apis.ProviderError(503, "fora do ar")
            self.assertEqual(B.translate("a", "b"), ("", ""))
            self.assertEqual([c.args[0] for c in used.call_args_list], ["quadro:gemini"] * 2)


class InTheServer(Base):
    def setUp(self):
        super().setUp()
        self.nasa = FakeNasa(photo("2026-11-16"))
        folder = os.path.join(tempfile.mkdtemp(), "nasa")
        self.addCleanup(shutil.rmtree, os.path.dirname(folder), True)
        p = mock.patch.object(B, "PHOTO", N.NasaPhoto(folder, B.is_on, lambda *a: ("A nuvem", "Gás."), lambda: ADDRESS, S.log, self.nasa))
        p.start()
        self.addCleanup(p.stop)
        S.save_config({"cheia": True})  # ela só aparece na Tela cheia
        self.addCleanup(S.save_config, {"cheia": False})

    def see(self, path, body=None):
        return json.loads(request_url(self.url + path, "POST" if body else "GET", body, self.HDR)[1])

    def test_from_the_new_board_to_the_full_screen(self):
        B.PHOTO.step(NOON)
        self.assertEqual((self.nasa.asked, self.see("/api/quadro/previa", {"lista": {"pronta": "nasa"}})["exemplo"]), ([], True), "sem o quadro, nada sai")
        self.assertIn("quadro pronto «Foto da NASA do dia» adicionado", S.board_change({"lista": "Foto da NASA do dia", "bloco": "dir_meio"}))
        self.assertTrue(B.PHOTO.wake.is_set())
        self.assertIn("a foto de hoje não chegou", S.board_text())
        B.PHOTO.step(NOON)
        page = next(p for p in self.see("/api/quadro")["paginas"] if p["id"] == "nasa")
        self.assertEqual((page["titulo"], page["bloco"], page["nasa"]["titulo"], page["nasa"]["texto"]), ("Foto da NASA do dia", "dir_meio", "A nuvem", "Gás."))
        self.assertNotIn("nasa", [p["id"] for p in self.see("/api/agora?novo=1")["paginas"]], "só na Tela cheia")
        self.assertIn("«A nuvem», de 16/11, só na Tela cheia. Crédito: Beto Exemplo. Gás.", S.board_text())
        with S.urllib.request.urlopen(S.urllib.request.Request(self.url + "/api/fotos/" + page["nasa"]["id"], headers=self.HDR), timeout=10) as r:
            self.assertEqual((r.read(), r.headers["Content-Type"]), (JPG, "image/jpeg"))
        self.assertEqual(self.see("/api/estado")["quadro"]["nasa"], {"dia": "2026-11-16", "erro": ""})
        self.assertEqual(self.see("/api/quadro/previa", {"lista": {"pronta": "nasa"}})["pagina"]["nasa"]["titulo"], "A nuvem")
        S.board_change({"lista": "Foto da NASA do dia", "ligada": False})
        B.PHOTO.step(NOON)
        self.assertIsNone(B.PHOTO.page(), "desligado, a cópia sai")


class OnTheScreen(Screen166):
    photo, fits = HomeUpToDate.photo, HomeUpToDate.fits

    def setUp(self):
        super().setUp()
        self.publish_app()
        os.makedirs(os.path.join(S.SHARE_DIR, "cronologia"), exist_ok=True)
        with open(os.path.join(S.SHARE_DIR, "cronologia", "integracao.json"), "w", encoding="utf-8") as f:
            json.dump({"app": "cronologia", "nome": "CronologIA", "versao": "1.261.0", "tela": "/api/hassio_ingress/AbC123_-xyz"}, f)
        self.nasa = FakeNasa(photo("2026-11-16"))
        folder = os.path.join(tempfile.mkdtemp(), "nasa")
        self.addCleanup(shutil.rmtree, os.path.dirname(folder), True)
        p = mock.patch.object(B, "PHOTO", N.NasaPhoto(folder, B.is_on, lambda *a: ("A nuvem da Ana", "Gás e poeira a 4 mil anos-luz."), lambda: ADDRESS, S.log, self.nasa))
        p.start()
        self.addCleanup(p.stop)
        S.save_config({"cheia": True, "quadros_on": True, "quadro": {"ligado": True, "listas": []}})

    def panel(self, tells):
        self.pg.unroute("**/api/hassio_ingress/**")
        self.pg.route("**/api/hassio_ingress/**", lambda r: r.fulfill(body=PANEL_UI % tells, content_type="text/html"))
        self.reload()
        self.pg.click('[data-a="cheia"]')
        self.pg.wait_for_function("() => { const p = document.querySelector('#wall-panel'); return p && p.contentWindow.__b && p.contentWindow.__b.length; }")
        return next(f for f in self.pg.frames if "painel=1" in f.url)

    def test_new_board_preview_and_full_screen(self):
        self.open_(width=1440, height=900)
        self.pg.add_init_script("Element.prototype.requestFullscreen = function () { return Promise.resolve(); };")
        self.nasa.body = base64.b64decode(self.pg.evaluate("""() => { const c = document.createElement('canvas'); c.width = 320; c.height = 200; const x = c.getContext('2d');
          x.fillStyle = '#101a3a'; x.fillRect(0, 0, 320, 200); x.fillStyle = '#e0709a'; x.beginPath(); x.arc(160, 100, 60, 0, 7); x.fill(); return c.toDataURL('image/jpeg').split(',')[1]; }"""))
        self.go_to("quadros")
        self.pg.click('[data-aqui="qd-nova"]')
        self.pg.click('#qd-pronto [data-a="qd-modelo"][data-v="nasa"]')
        self.pg.click('#qd-onde [data-v="dir_meio"]')
        self.pg.click('[data-a="qd-salvar"]')
        row = '.board-list[data-qd="nasa"]'
        self.pg.wait_for_selector(row)
        self.assertIn("A foto de astronomia que a NASA escolhe a cada dia", self.pg.inner_text(row))
        B.PHOTO.step(NOON)
        self.pg.evaluate("CORRERIA_TESTE.carregar()")
        self.pg.click(f'{row} [data-a="qd-editar"]')
        self.pg.click('[data-a="qd-ver"]')
        self.pg.wait_for_function("() => { const i = document.querySelector('#qd-previa-corpo img.board-preview-photo'); return i && i.naturalWidth === 320; }")
        self.assertIn("Crédito: Beto Exemplo", self.pg.inner_text("#qd-previa-corpo .board-preview-legend"))
        self.photo("nasa-previa-1440")
        self.pg.keyboard.press("Escape")
        self.pg.keyboard.press("Escape")
        self.pg.click('#sidebar [data-a="lado-ir"] >> nth=0')
        fr = self.panel(", fotos: true")
        self.pg.wait_for_timeout(600)
        self.assertIsNone(fr.evaluate("__b.at(-1).dir_meio"), "um painel que não mostra o nome de quem fez fica sem a foto")
        self.pg.keyboard.press("Escape")
        self.pg.wait_for_selector("body:not(.full-screen)")
        fr = self.panel(", fotos: true, legenda: true")
        fr.wait_for_function("() => __b.at(-1).dir_meio && __b.at(-1).dir_meio.foto")
        shown = fr.evaluate("__b.at(-1).dir_meio")
        self.assertRegex(shown["foto"], r"^/api/fotos/[0-9a-f]{16}$")
        self.assertEqual((shown["titulo"], shown["legenda"]), ("Foto da NASA do dia", {"titulo": "A nuvem da Ana", "texto": "Gás e poeira a 4 mil anos-luz.", "credito": "Beto Exemplo"}))
        self.assertEqual(len(self.nasa.asked), 2, "a tela só lê a cópia: nada vai à NASA")


for _kind, _base in ((Translating, Base), (InTheServer, Base), (OnTheScreen, Screen166)):  # os testes da base já rodam no arquivo deles
    for _name in [n for n in dir(_base) if n.startswith("test_")]:
        setattr(_kind, _name, None)
del Base, HomeUpToDate, Screen166, _kind, _base


if __name__ == "__main__":
    unittest.main()
