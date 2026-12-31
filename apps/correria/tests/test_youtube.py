"""O YouTube da Tela cheia (youtube.py), com a API do YouTube e o oEmbed de mentira; e as rotas, a CSP, a opção e o youtube_tocar no server.py. O
Chrome virtual (dentro do CorrerIA) está no test_chrome.py. Vídeos e títulos inventados."""
import json
import os
import shutil
import threading
import time
import unittest
import urllib.parse
from http.server import ThreadingHTTPServer
import unittest.mock as mock

from tests.base import import_server, FakeServer, delete_folder, remove
from tests.test_server import request_url
S = import_server()
from ai import tools_correria as tools  # noqa: E402
from integrations import youtube as Y  # noqa: E402
from services import service_errors  # noqa: E402

KEY = "AIzaChaveDeTeste_" + "x" * 22
V1, V2 = "AbCdEfGhI_1", "ZyXwVuTsR-2"


def fake_youtube(key=KEY, items=None):
    """A API do YouTube (search e videos) e o oEmbed: a chave certa responde; o vídeo V2 não deixa tocar fora do YouTube."""
    items = items if items is not None else [
        {"id": {"videoId": V1}, "snippet": {"title": "Pão caseiro &amp; fácil", "channelTitle": "Cozinha da Ana",
                                            "thumbnails": {"medium": {"url": f"https://i.ytimg.com/vi/{V1}/mqdefault.jpg"}}}},
        {"id": {"videoId": V2}, "snippet": {"title": "Pão de fermentação natural", "channelTitle": "Padaria do Beto",
                                            "thumbnails": {"medium": {"url": "https://outro.site/capa.jpg"}}}},
        {"id": {"playlistId": "PLxxxxxxxxxx"}, "snippet": {"title": "uma lista"}}]

    def api(h, c):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(h.path).query)
        k = (q.get("key") or [""])[0]
        if k == "cota":
            return 403, {"error": {"errors": [{"reason": "quotaExceeded"}]}}
        if k == "desligada" + "x" * 20:
            return 403, {"error": {"errors": [{"reason": "accessNotConfigured"}]}}
        if k == "quebrada" + "x" * 20:
            return 500, b"erro"
        if k != key:
            return 400, {"error": {"errors": [{"reason": "keyInvalid"}]}}
        if h.path.startswith("/search"):
            return 200, {"items": items}
        return 200, {"items": [{"id": Y.TEST_ID}]}

    def oembed(h, c):
        u = (urllib.parse.parse_qs(urllib.parse.urlparse(h.path).query).get("url") or [""])[0]
        if V2 in u:
            return 401, b"Unauthorized"
        if "naoexiste" in u or "Q0000000000" in u:
            return 404, b"Not Found"
        return 200, {"title": "Vídeo de teste da Ana", "author_name": "Canal da Ana"}
    return FakeServer({"/search": api, "/videos": api, "/oembed": oembed})


class TestLink(unittest.TestCase):
    def test_links(self):
        cases = {
            V1: (V1, "", 0),
            f"https://www.youtube.com/watch?v={V1}": (V1, "", 0),
            f"youtube.com/watch?v={V1}&list=PL1234567890ab&t=1m30s": (V1, "PL1234567890ab", 90),
            f"https://youtu.be/{V1}?t=75": (V1, "", 75),
            f"https://m.youtube.com/shorts/{V1}": (V1, "", 0),
            f"https://www.youtube.com/embed/{V1}?start=12": (V1, "", 12),
            f"https://www.youtube.com/live/{V1}": (V1, "", 0),
            f"https://music.youtube.com/watch?v={V1}&t=1h2m3s": (V1, "", 3723),
            "https://www.youtube.com/playlist?list=PL1234567890ab": ("", "PL1234567890ab", 0),
            "https://www.youtube.com/embed/videoseries?list=PL1234567890ab": ("", "PL1234567890ab", 0),
            f"https://youtu.be/{V1}?t=xyz": (V1, "", 0),
        }
        for link, (vid, item_list, ini) in cases.items():
            v = Y.read_link(link)
            self.assertEqual((v["id"], v["lista"], v["inicio"]), (vid, item_list, ini), link)
        for bad in ("", "receita de pão", "https://vimeo.com/123", "https://www.youtube.com/watch?v=curto", "https://www.youtube.com/@canal",
                     "https://www.youtube.com/watch", "http://[::1", "https://www.youtube.com/playlist?list=x"):
            self.assertIsNone(Y.read_link(bad), bad)
        self.assertEqual(Y.address({"id": V1, "lista": "PL1234567890ab"}), f"https://www.youtube.com/watch?v={V1}&list=PL1234567890ab")
        self.assertEqual(Y.address({"id": "", "lista": "PL1234567890ab"}), "https://www.youtube.com/playlist?list=PL1234567890ab")


class TestApi(unittest.TestCase):
    def setUp(self):
        self.yt = fake_youtube()
        self.addCleanup(self.yt.close)
        for k, v in (("API", self.yt.url), ("OEMBED", self.yt.url + "/oembed")):
            p = mock.patch.object(Y, k, v)
            p.start()
            self.addCleanup(p.stop)

    def test_buscar(self):
        r = Y.fetch(KEY, "  pão   caseiro ")
        self.assertEqual([(x["id"], x["titulo"], x["canal"]) for x in r], [(V1, "Pão caseiro & fácil", "Cozinha da Ana"), (V2, "Pão de fermentação natural", "Padaria do Beto")],
                         "só os vídeos, com o texto limpo")
        self.assertEqual(r[1]["imagem"], f"https://i.ytimg.com/vi/{V2}/mqdefault.jpg", "a capa só do i.ytimg.com (a CSP)")
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.yt.requests[-1][1]).query)
        self.assertEqual((q["q"], q["type"], "regionCode" in q), (["pão caseiro"], ["video"], False), "ninguém disse o país da casa (com ele, o test_whole_lists)")
        self.assertEqual(Y.fetch(KEY, "   "), [])
        with self.assertRaisesRegex(Y.YouTubeError, "Integrações › YouTube"):
            Y.fetch("", "pão")
        for key, reason in (("errada" + "x" * 20, "não vale"), ("cota", "buscas do dia"), ("desligada" + "x" * 20, "não está ativada"),
                              ("quebrada" + "x" * 20, "erro 500")):
            with self.assertRaisesRegex(Y.YouTubeError, reason):
                Y.fetch(key, "pão")
        with mock.patch.object(Y, "API", "http://127.0.0.1:9"), self.assertRaisesRegex(Y.YouTubeError, "não respondeu"):
            Y.fetch(KEY, "pão")
        # um motivo novo na tabela service-errors vale aqui também
        with mock.patch.dict(service_errors.GOOGLE, {"limite": frozenset({"keyInvalid"})}), self.assertRaisesRegex(Y.YouTubeError, "buscas do dia"):
            Y.fetch("errada" + "x" * 20, "pão")

    def test_testar_chave(self):
        self.assertEqual(Y.testar_chave(f"  {KEY} "), KEY)
        self.assertIn(f"id={Y.TEST_ID}", self.yt.requests[-1][1], "o videos.list (1 da cota), não a busca (100)")
        for bad, reason in (("curta", "inteira"), ("errada" + "x" * 20, "não vale")):
            with self.assertRaisesRegex(ValueError, reason):
                Y.testar_chave(bad)
        with mock.patch.object(Y, "API", "http://127.0.0.1:9"), self.assertRaisesRegex(ValueError, "não respondeu"):
            Y.testar_chave(KEY)

    def test_titulo_pelo_oembed(self):
        self.assertEqual(Y.title({"id": V1, "lista": ""}), {"titulo": "Vídeo de teste da Ana", "canal": "Canal da Ana", "embutivel": True})
        self.assertFalse(Y.title({"id": V2, "lista": ""})["embutivel"], "401: não deixa tocar fora do YouTube")
        self.assertTrue(Y.title({"id": "Q0000000000", "lista": ""})["embutivel"], "404: deixa o player dizer")
        with mock.patch.object(Y, "OEMBED", "http://127.0.0.1:9"):
            self.assertEqual(Y.title({"id": V1, "lista": ""}), {"titulo": "", "canal": "", "embutivel": True})

    def test_recentes_abrir_e_a_ia(self):
        d = os.path.join(S.DATA_DIR, "yt-teste")
        shutil.rmtree(d, ignore_errors=True)
        os.makedirs(d)
        yt = Y.YouTube(os.path.join(d, "youtube.json"), S.write_file, S.log, lambda used: {"usadas": used, "limite": 100, "restam": max(0, 100 - used)})
        self.assertEqual(yt.recents(), [])
        v = yt.open_({"link": f"https://youtu.be/{V1}"}, "2026-12-01T10:00:00")
        self.assertEqual((v["titulo"], v["canal"], v["embutivel"], v["link"]), ("Vídeo de teste da Ana", "Canal da Ana", True, f"https://www.youtube.com/watch?v={V1}"))
        for word in ("gastronomia", "Carpintaria", "PORTUGUESES"):  # as 11 letras de um vídeo, e é uma palavra
            with self.assertRaisesRegex(ValueError, "Esse link não é de um vídeo"):
                yt.open_({"link": word}, "2026-12-01T10:00:00")
        v2 = yt.open_({"id": V2, "titulo": "Pão <b>natural</b>", "canal": "Padaria"}, "2026-12-01T11:00:00")
        self.assertTrue(v2["embutivel"], "com o título da busca, sem perguntar ao oEmbed")
        yt.open_({"id": "", "link": "https://www.youtube.com/playlist?list=PL1234567890ab"}, "2026-12-01T12:00:00")
        yt.open_({"id": V1, "lista": "PL1234567890ab", "titulo": "Com a lista"}, "2026-12-01T12:30:00")
        yt.open_({"link": f"https://youtu.be/{V1}"}, "2026-12-01T13:00:00")
        self.assertEqual([(x["id"], x["lista"]) for x in yt.recents()], [(V1, ""), (V1, "PL1234567890ab"), ("", "PL1234567890ab"), (V2, "")],
                         "o último no alto, sem repetir")
        self.assertEqual(yt.recents()[2]["titulo"], "Vídeo de teste da Ana")
        if os.name != "nt":
            self.assertEqual(os.stat(os.path.join(d, "youtube.json")).st_mode & 0o777, 0o600)
        self.assertEqual(len(yt.forget(V2)), 3)
        for i in range(25):
            yt.remember({"id": f"Q{i:010d}", "lista": ""}, "2026-12-02T10:00:00")
        self.assertEqual(len(yt.recents()), 28, "nada some")
        self.assertEqual([(len(s["recentes"]), s["mais"]) for s in (yt.shown(), yt.shown(20), yt.shown(40))], [(20, True), (20, True), (28, False)])
        with open(yt.file, "w") as f:
            f.write("[1, 2]")
        self.assertEqual(yt.recents(), [], "o arquivo estragado não derruba")
        with open(yt.file, "w") as f:
            json.dump({"recentes": [{"id": "curto"}, "x", {"id": V1, "titulo": "Ok"}]}, f)
        self.assertEqual([x["id"] for x in yt.recents()], [V1])
        with self.assertRaisesRegex(ValueError, "não é de um vídeo"):
            yt.open_({"link": "https://vimeo.com/1"}, "2026-12-01T10:00:00")
        # o youtube_tocar: o link, a busca (o primeiro), nada (só abre) e os erros; o pedido vale 2 minutos
        self.assertEqual(yt.request_of(), {"n": 0, "abrir": False, "video": None})
        text = yt.use({"busca": "pão caseiro"}, KEY, "2026-12-03T10:00:00")
        self.assertEqual(text, "Abri «Pão caseiro & fácil», de Cozinha da Ana no YouTube da Tela cheia.", "a Tela cheia acabou de perguntar")
        p = yt.request_of()
        self.assertEqual((p["n"], p["abrir"], p["video"]["id"]), (1, True, V1))
        self.assertEqual(yt.request_of(time.time() + Y.REQUEST_VALID + 1)["video"], None, "depois de 2 minutos, não abre mais")
        yt.screen_at = 0
        self.assertIn("A Tela cheia não está aberta agora", yt.use({"link": f"https://youtu.be/{V2}"}, "", "2026-12-03T10:00:00"))
        self.assertEqual(yt.request["video"]["embutivel"], False)
        self.assertIn("A Tela cheia não está aberta agora", yt.use({}, "", "2026-12-03T10:00:00"))
        yt.request_of()
        self.assertEqual(yt.use(None, "", "2026-12-03T10:00:00"), "Abri o YouTube na Tela cheia.")
        self.assertEqual(yt.request_of()["video"], None, "só abre a escolha")
        for args, key, reason in (({"link": "https://vimeo.com/1"}, KEY, "não é de um vídeo"), ({"busca": "pão"}, "", "chave do YouTube"),
                                    ({"busca": "nada"}, KEY, "Não achei nada")):
            if reason == "Não achei nada":
                self.yt.route_list["/search"] = lambda h, c: (200, {"items": []})
            with self.assertRaisesRegex(Y.YouTubeError, reason):
                yt.use(args, key, "2026-12-03T10:00:00")


class TestServer(unittest.TestCase):
    def setUp(self):
        for file in (S.CONFIG_FILE, S.YT.file):
            remove(file)  # o servidor de um teste anterior ainda pode tê-lo aberto (WinError 32)
        delete_folder(S.SHARE_DIR)
        os.makedirs(os.path.join(S.SHARE_DIR, "cronologia"))
        with open(os.path.join(S.SHARE_DIR, "cronologia", "integracao.json"), "w") as f:
            json.dump({"app": "cronologia", "versao": "1.190.0", "tela": "/api/hassio_ingress/AbC123_-xyz"}, f)
        self.yt = fake_youtube()
        self.addCleanup(self.yt.close)
        for target, k, v in ((Y, "API", self.yt.url), (Y, "OEMBED", self.yt.url + "/oembed")):
            p = mock.patch.object(target, k, v)
            p.start()
            self.addCleanup(p.stop)
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), S.Screen)
        self.srv.daemon_threads = True
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"
        S.YT.request = {"n": 0, "video": None, "em": 0.0}

    def get(self, route):
        st, body = request_url(self.url + route)
        return st, json.loads(body)

    def post(self, route, body):
        st, r = request_url(self.url + route, "POST", body)
        return st, json.loads(r)

    def test_desligado_de_inicio(self):
        S.write_config({"cheia": True})
        e = S.app_state()
        self.assertEqual(e["youtube"], {"ligado": False, "chave": ""})
        self.assertFalse(S.youtube_enabled())
        st, r = self.get("/api/youtube")
        self.assertEqual((st, r["erro"]), (400, "O YouTube da Tela cheia está desligado."))
        self.assertEqual(self.post("/api/youtube/abrir", {"link": V1})[0], 400)
        self.assertNotIn("youtube_tocar", [f["id"] for f in S.TOOL_DEF.every_one()], "opção desligada some de tudo")
        S.save_config({"youtube_on": True})
        self.assertTrue(S.youtube_enabled())
        S.save_config({"cheia": False})
        self.assertFalse(S.youtube_enabled(), "sem a Tela cheia, não há onde tocar")
        S.save_config({"cheia": True})
        with open(os.path.join(S.SHARE_DIR, "cronologia", "integracao.json"), "w") as f:
            json.dump({"app": "cronologia", "versao": "1.96.0", "tela": "/api/hassio_ingress/AbC123_-xyz"}, f)
        self.assertFalse(S.youtube_enabled(), "a CronologIA sem os botões no alto do painel")
        with self.assertRaisesRegex(ValueError, "Ligado ou desligado"):
            S.save_config({"youtube_on": "sim"})

    def test_rotas_e_a_chave(self):
        S.write_config({"cheia": True, "youtube_on": True})
        st, r = self.get("/api/youtube")
        self.assertEqual((st, r["recentes"], r["chave"], r["chrome"]["ligado"]), (200, [], False, False))
        st, r = self.get("/api/youtube/buscar?q=p%C3%A3o")
        self.assertEqual(st, 400)
        self.assertIn("Integrações › YouTube", r["erro"])
        # a chave: confere com o YouTube e só o fim volta
        st, r = self.post("/api/youtube/chave", {"chave": "errada" + "x" * 20})
        self.assertEqual((st, r["erro"]), (400, "A chave do YouTube não vale. Confira em Configurações › Integrações › YouTube."))
        st, e = self.post("/api/youtube/chave", {"chave": KEY})
        self.assertEqual((st, e["youtube"]["chave"]), (200, "••••" + KEY[-4:]))
        st, body = request_url(self.url + "/api/estado")
        self.assertNotIn(KEY, body.decode(), "a chave nunca volta para a tela")
        self.assertEqual(S.load_config()["youtube_chave"], KEY)
        with self.assertRaisesRegex(ValueError, "inteira"):
            S.save_config({"youtube_chave": "curta"})
        st, r = self.get("/api/youtube/buscar?q=p%C3%A3o")
        self.assertEqual([x["id"] for x in r["resultados"]], [V1, V2])
        st, r = self.post("/api/youtube/abrir", {"link": f"https://youtu.be/{V2}"})
        self.assertEqual((st, r["video"]["embutivel"], r["video"]["link"]), (200, False, f"https://www.youtube.com/watch?v={V2}"))
        st, r = self.post("/api/youtube/abrir", {"id": V1, "titulo": "Pão caseiro", "canal": "Cozinha da Ana"})
        self.assertEqual([x["id"] for x in r["recentes"]], [V1, V2])
        st, r = self.post("/api/youtube/esquecer", {"id": V2})
        self.assertEqual([x["id"] for x in r["recentes"]], [V1])
        self.assertEqual(self.post("/api/youtube/abrir", {"link": "pão"})[1]["erro"], "Esse link não é de um vídeo do YouTube.")
        self.assertEqual(self.post("/api/youtube/nada", {})[0], 400)
        self.assertEqual(self.get("/api/youtube/nada")[0], 400)
        self.assertEqual(self.get("/api/youtube/pedido")[1], {"n": 0, "abrir": False, "video": None})
        self.assertEqual(self.get("/api/chrome")[1]["ligado"], False, "1.122.0: o Chrome virtual começa desligado")
        st, e = self.post("/api/youtube/chave", {"chave": ""})
        self.assertEqual((e["youtube"]["chave"], S.load_config()["youtube_chave"]), ("", ""), "vazio apaga")
        self.assertIn("youtube.json", S.backups.FILES, "os Recentes vão no backup")

    def csp(self):
        import urllib.request
        with urllib.request.urlopen(self.url + "/") as r:
            return r.headers["Content-Security-Policy"]

    def test_o_script_do_tocador_so_com_o_youtube_ligado(self):
        S.save_config({"youtube_on": True})
        self.assertIn("script-src 'self' https://www.youtube.com", self.csp())
        S.save_config({"youtube_on": False})
        self.assertNotIn("youtube.com", self.csp().split("script-src", 1)[1].split(";", 1)[0])

    def test_o_titulo_do_video_da_vez(self):
        S.save_config({"youtube_on": True})
        with mock.patch.object(S.youtube_player, "youtube_enabled", return_value=True), mock.patch.object(Y, "title", return_value={"titulo": "Pão caseiro"}) as asked:
            self.assertEqual(self.get(f"/api/youtube/titulo?id={V1}")[1], {"titulo": "Pão caseiro"})
            self.assertEqual(self.get("/api/youtube/titulo?id=https://outro.site/x")[1], {"titulo": ""})
        self.assertEqual(asked.call_count, 1, "só um vídeo do YouTube é perguntado")

    def test_csp_deixa_o_player(self):
        csp = self.csp()
        self.assertIn("frame-src 'self' https://www.youtube.com", csp)
        self.assertIn("img-src 'self' blob: data: https://i.ytimg.com", csp)
        self.assertIn("default-src 'self'", csp)

    def test_a_ferramenta_e_as_opcoes(self):
        S.write_config({"cheia": True, "youtube_on": True, "youtube_chave": KEY})
        f = S.TOOL_DEF.find("youtube_tocar")
        self.assertEqual((f["app"]["nome"], f["grava"]), ("YouTube", False))
        self.assertIn("youtube_tocar", S.TOOL_DEF.instructions())
        self.assertTrue(S.TOOL_DEF.has())
        S.YT.screen_at = time.time()
        text, error = S.TOOL_DEF.use(f, {"busca": "receita de pão"}, {"id": "person.ana", "nome": "Ana"}, "CorrerIA")
        self.assertEqual((text, error), ("Abri «Pão caseiro & fácil», de Cozinha da Ana no YouTube da Tela cheia.", False))
        _st, p = self.get("/api/youtube/pedido")
        self.assertEqual((p["n"], p["video"]["id"]), (1, V1))
        text, error = S.TOOL_DEF.use(f, {"link": "https://vimeo.com/1"}, None, "CorrerIA")
        self.assertEqual((text, error), ("Esse link não é de um vídeo do YouTube.", True))
        with mock.patch.object(S, "youtube_enabled", return_value=False):
            self.assertEqual(S.TOOL_DEF.use(f, {"busca": "x"}, None, "CorrerIA"), ("O YouTube da Tela cheia está desligado no CorrerIA.", True))
        self.assertTrue(json.loads(S.options_text())["youtube"])
        self.assertEqual(S.change_options({"youtube": False}), "Opções mudadas: o YouTube da Tela cheia desligado.")
        self.assertFalse(S.load_config()["youtube_on"])
        self.assertIn("youtube", S.CHANGE_OPTIONS_F["entrada"]["properties"])


class TestLimit(TestServer):
    def limit(self):
        return S.app_state()["youtube"]["cota"]

    def test_the_limit_of_the_table_and_of_the_person(self):
        S.save_config({"cheia": True, "quadros_on": True, "youtube_on": True, "youtube_chave": KEY})
        self.assertEqual(self.limit(), {"usadas": 0, "limite": 100, "restam": 100, "padrao": 100, "gratis": 100})
        S.save_config({"youtube_limite": 2})
        self.assertEqual((self.limit()["limite"], self.limit()["proprio"]), (2, 2))
        for _ in range(2):
            self.assertEqual(self.get("/api/youtube/buscar?q=pao")[0], 200)
        asked = len(self.yt.requests)
        st, r = self.get("/api/youtube/buscar?q=pao")
        self.assertEqual((st, r["erro"], len(self.yt.requests)), (400, Y.QUOTA_ENDED, asked), "no limite, nem pergunta")
        with self.assertRaisesRegex(Y.YouTubeError, "colar o link funciona"):
            S.YT.use({"busca": "pão"}, KEY, S.now_iso())
        for wrong in (0, -1, "muito", True, 10**9):
            with self.assertRaises(ValueError):
                S.save_config({"youtube_limite": wrong})
        S.save_config({"youtube_limite": None})
        self.assertEqual(self.limit()["restam"], 98, "vazio, o da tabela")
        self.assertTrue(S.touches_key({"youtube_limite": 5}), "só quem administra")


class TestToolsWithoutServer(unittest.TestCase):
    def test_sem_youtube(self):
        fr = tools.Tools(lambda: S.APPS, S.log)
        self.assertIsNone(fr.youtube)
        self.assertNotIn("youtube_tocar", [f["id"] for f in fr.every_one()])


if __name__ == "__main__":
    unittest.main()
