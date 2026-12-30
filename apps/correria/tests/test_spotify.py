"""O Spotify da Tela cheia no servidor (spotify_account.py e spotify_player.py), com um Spotify de mentira: o login de cada pessoa, a renovação do
acesso, o que toca, os erros, a CSP, e a prova de que nada do que o Spotify responde chega a uma IA, ao registro, ao Exportar ou à pasta share."""
import io
import json
import os
import re
import stat
import sys
import threading
import unittest
import unittest.mock as mock
import urllib.parse
import urllib.request
import zipfile
from http.server import ThreadingHTTPServer

from tests.base import FakeApp, delete_folder, says_who_manages, import_server, via_panel, remove
from tests.fake_spotify import ALBUM, ANA, BETO, CLIENT, CONTENT, EPISODE, PLAYLIST, TRACK, TV, FakeSpotify
from tests.test_server import FakeAI, request_url
S = import_server()
import context  # noqa: E402
from integrations import spotify_account as A, spotify_player as P  # noqa: E402

RETURN = "https://casa.exemplo/app/a1b2c3d4_correria/spotify"


class Base(unittest.TestCase):
    """O servidor de verdade com a Tela cheia, o CronologIA e o Spotify ligados."""

    def setUp(self):
        for path in (S.CONFIG_FILE, context.SPOTIFY.path):
            remove(path)
        delete_folder(S.SHARE_DIR)
        os.makedirs(os.path.join(S.SHARE_DIR, "cronologia"))
        self.panel("1.266.0")
        self.spotify = FakeSpotify()
        self.addCleanup(self.spotify.close)
        self.now = 1_800_000_000.0
        self.log = []
        for target, name, value in ((A, "LOGIN", self.spotify.url), (A, "API", self.spotify.url), (context.SPOTIFY, "now", lambda: self.now),
                                    (context.SPOTIFY, "log", lambda *a: self.log.append(" ".join(map(str, a)))), (context.SPOTIFY_PLAYER, "now", lambda: self.now)):
            p = mock.patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)
        context.SPOTIFY.pending.clear()
        context.SPOTIFY.wait_until.clear()
        context.SPOTIFY_PLAYER.last.clear()
        S.write_config({"cheia": True, "spotify_on": True})
        says_who_manages(self, S)  # a Ana administra
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), S.Screen)
        self.srv.daemon_threads = True
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"

    def panel(self, version):
        with open(os.path.join(S.SHARE_DIR, "cronologia", "integracao.json"), "w", encoding="utf-8") as f:
            json.dump({"app": "cronologia", "versao": version, "tela": "/api/hassio_ingress/AbC123_-xyz"}, f)

    def get(self, route, who=ANA):
        status, body = request_url(f"{self.url}/api/spotify/{route}", hdr=who)
        return status, json.loads(body)

    def post(self, route, body=None, who=ANA):
        status, answer = request_url(f"{self.url}/api/spotify/{route}", "POST", body or {}, who)
        return status, json.loads(answer)

    def link(self, who=ANA, address=RETURN):
        if not context.SPOTIFY.status("")["client"]:
            self.assertEqual(self.post("client", {"client_id": CLIENT})[0], 200)
        url = self.post("login", {"return": address}, who)[1]["url"]
        status, view = self.post("finish", {"address": self.spotify.authorize(url)}, who)
        self.assertEqual(status, 200, view)
        return view

    def code(self, answer):
        status, body = answer
        self.assertEqual(status, 400, body)
        return body["codigo"]

    def saved(self):
        with open(context.SPOTIFY.path, encoding="utf-8") as f:
            return json.load(f)


class Login(Base):
    def test_off_at_first(self):
        S.write_config({"cheia": True})
        self.assertEqual(S.app_state()["spotify"], {"on": False})
        self.assertFalse(P.spotify_ready())
        for route in ("playback", "devices", "playlists", "search?q=x"):
            self.assertEqual(self.get(route), (400, {"erro": "O Spotify da Tela cheia está desligado."}))
        for route in ("login", "finish", "share", "token", "play"):
            self.assertEqual(self.post(route)[0], 400)
        S.save_config({"spotify_on": True})
        self.assertTrue(P.spotify_ready())
        self.panel("1.96.0")
        self.assertFalse(P.spotify_ready(), "o CronologIA sem os botões no alto do painel")
        self.assertEqual(self.post("token")[0], 400)
        with self.assertRaisesRegex(ValueError, "Ligado ou desligado"):
            S.save_config({"spotify_on": "sim"})

    def test_client_id_and_login(self):
        self.assertEqual(self.code(self.post("login", {"return": RETURN})), "no_client")
        self.assertIn("32 letras", self.post("client", {"client_id": "curto"})[1]["erro"])
        view = self.post("client", {"client_id": f" {CLIENT.upper()} "})[1]
        self.assertEqual((view["client"], view["linked"]), ("••••" + CLIENT[-4:], False))
        self.assertEqual(self.code(self.get("playback")), "no_account")
        url = self.post("login", {"return": RETURN})[1]["url"]
        asked = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
        self.assertEqual((asked["redirect_uri"], asked["scope"]), ([RETURN], [A.SCOPES]))
        self.assertNotIn("code_verifier", asked)
        back = self.spotify.authorize(url)
        self.assertEqual(self.code(self.post("finish", {"address": back}, BETO)), "stale_login", "o login é de quem começou")
        view = self.post("finish", {"address": back})[1]
        self.assertEqual((view["linked"], view["house"], view["house_name"], view["playing_name"]), (True, True, "Ana", "Ana"))
        self.assertEqual(self.code(self.post("finish", {"address": back})), "stale_login", "o código vale uma vez")
        if sys.platform != "win32":
            self.assertEqual(stat.S_IMODE(os.stat(context.SPOTIFY.path).st_mode), 0o600)

    def test_logins_that_do_not_finish(self):
        self.post("client", {"client_id": CLIENT})
        for bad in ("http://192.168.0.10:8123/spotify", "https://casa.exemplo", "https://ana@casa.exemplo/app/spotify", "javascript:alert(1)"):
            self.assertIn("https", self.post("login", {"return": bad})[1]["erro"])
        self.assertEqual(self.code(self.post("finish", {"address": "https://casa.exemplo/app/x"})), "bad_return")
        url = self.post("login")[1]["url"]
        self.assertIn(urllib.parse.quote(A.LOOPBACK, safe=""), url, "sem um https, o endereço da própria máquina, para colar o final")
        self.assertEqual(self.code(self.post("finish", {"address": self.spotify.authorize(url, allow=False)})), "declined")
        old = self.spotify.authorize(self.post("login")[1]["url"])
        self.now += A.LOGIN_LASTS + 1
        self.assertEqual(self.code(self.post("finish", {"address": old})), "stale_login")
        for answer, code in (((400, {"error": "invalid_client"}), "bad_client"), ((400, {"error": "invalid_grant"}), "stale_login"), ((503, b"fora"), "offline"),
                             ((200, {"access_token": "a", "refresh_token": "r", "scope": "streaming"}), "declined"), ((200, {"access_token": "a"}), "declined")):
            self.spotify.problem = {"token": answer}
            with self.subTest(code=code, answer=answer):
                self.assertEqual(self.code(self.post("finish", {"address": self.spotify.authorize(self.post("login")[1]["url"])})), code)
        self.assertFalse(context.SPOTIFY.status("u-ana")["linked"])

    def test_client_changed_in_the_middle(self):
        self.post("client", {"client_id": CLIENT})
        back = self.spotify.authorize(self.post("login")[1]["url"])
        with mock.patch.object(context.SPOTIFY, "_ask_token", side_effect=lambda f: (context.SPOTIFY.forget(), (True, {"access_token": "a", "refresh_token": "r"}))[1]):
            self.assertEqual(self.code(self.post("finish", {"address": back})), "stale_login")

    def test_whose_account_plays(self):
        self.link()
        view = self.link(BETO)
        self.assertEqual((view["house"], view["house_name"]), (False, "Ana"), "a primeira conta já toca para a casa")
        self.assertEqual(context.SPOTIFY.active("u-beto"), "u-ana")
        self.assertEqual(context.SPOTIFY.active("u-tablet"), "u-ana", "a parede toca a conta da casa")
        self.assertEqual(self.post("share", {"on": True}, BETO)[1]["house_name"], "Beto")
        self.post("share", {"on": False}, BETO)
        self.assertEqual((context.SPOTIFY.active("u-ana"), context.SPOTIFY.active("u-tablet")), ("u-ana", ""), "sem a da casa, cada um a sua")
        self.post("share", {"on": False}, BETO)
        self.assertEqual(self.code(self.post("share", {"on": True}, {"X-Remote-User-Id": "u-tablet"})), "no_account")
        # sair apaga o acesso na hora, só o de quem saiu
        self.post("share", {"on": True})
        self.assertFalse(self.post("unlink")[1]["linked"])
        self.assertEqual((list(self.saved()["accounts"]), self.saved()["house"]), (["u-beto"], ""))
        self.post("client", {"client_id": CLIENT})
        self.assertEqual(list(self.saved()["accounts"]), ["u-beto"], "o mesmo Client ID não tira ninguém")
        self.post("client", {"client_id": "f" * 32})
        self.assertEqual(self.saved()["accounts"], {}, "com outro, o acesso de antes não vale")

    def test_only_who_administers_touches_the_key(self):
        with via_panel(S):
            for route in ("client", "forget"):
                self.assertEqual(self.post(route, {"client_id": CLIENT}, BETO)[0], 403)
        with mock.patch.multiple(S, DEV=False, ALLOWED=set()):
            self.assertEqual(request_url(f"{self.url}/api/spotify/token", "POST", {}, ANA)[0], 403, "a rota passa pela barreira do app")

    def test_start_over_and_export(self):
        self.link()
        exported = zipfile.ZipFile(io.BytesIO(S.backups.build_zip(S.DATA_DIR, "1", "2026")))
        inside = b"".join(exported.read(n) for n in exported.namelist()).decode()
        for secret in ("acesso-1", "duradouro-1", CLIENT):
            self.assertNotIn(secret, inside)
            self.assertNotIn(secret, json.dumps(S.app_state("u-ana")))
            self.assertNotIn(secret, json.dumps(self.get("account")[1]))
        S.start_from_scratch()
        self.assertFalse(os.path.exists(context.SPOTIFY.path))
        context.SPOTIFY.forget()  # sem o arquivo, também

    def test_https_address_of_the_house(self):
        view = lambda: self.get("account")[1]["https"]
        self.assertEqual(view(), "", "sem a casa por perto, nada a dizer")
        for answer, expected in (({"external_url": "https://casa.exemplo"}, "https://casa.exemplo"), ({"external_url": "http://192.168.0.10"}, ""), (None, "")):
            with mock.patch.object(P.settings, "TOKEN", "x"), mock.patch.object(P.home_assistant, "ha_get", return_value=answer):
                self.assertEqual(P._https_address(), expected)
        with mock.patch.object(P.settings, "TOKEN", "x"), mock.patch.object(P.home_assistant, "ha_get", side_effect=OSError):
            self.assertEqual(P._https_address(), "")


class Access(Base):
    def setUp(self):
        super().setUp()
        self.link()

    def test_renews_before_the_end(self):
        self.assertEqual(self.post("token")[1], {"token": "acesso-1", "expires_in": 3540})
        self.now += 3300
        self.assertEqual(self.post("token")[1]["token"], "acesso-2", "perto do fim, o tocador já recebe outro")
        self.assertEqual(self.saved()["accounts"]["u-ana"]["refresh_token"], "duradouro-2", "o Spotify trocou o duradouro")
        self.now += 4000
        self.assertEqual(self.get("playback")[0], 200)
        self.spotify.problem = {"token": (200, {"access_token": "acesso-9", "expires_in": 3600})}
        self.now += 4000
        self.assertEqual(self.post("token")[1]["token"], "acesso-9")
        self.assertEqual(self.saved()["accounts"]["u-ana"]["refresh_token"], "duradouro-3", "sem outro na resposta, vale o de antes")

    def test_refused_access_is_renewed_once(self):
        self.spotify.tokens.clear()
        self.assertEqual(self.get("devices")[0], 200)
        self.assertEqual(self.saved()["accounts"]["u-ana"]["access_token"], "acesso-2")
        self.spotify.problem = {"/me/player/devices": (401, {"error": {"status": 401}})}
        self.assertEqual(self.code(self.get("devices")), "expired")
        self.assertEqual(self.saved()["accounts"]["u-ana"], {"name": "Ana", "expired": True}, "o acesso que não vale sai do disco")
        asked = len(self.spotify.requests)
        self.assertEqual(self.code(self.get("devices")), "expired")
        self.assertEqual(len(self.spotify.requests), asked, "nada mais é pedido até a pessoa entrar de novo")
        view = self.get("account")[1]
        self.assertEqual((view["linked"], view["expired"]), (True, True))
        self.spotify.problem = {}
        self.assertFalse(self.link()["expired"])

    def test_renewal_that_fails(self):
        self.now += 4000
        for answer, code, kept in (((503, b""), "offline", True), ((429, {}), "offline", True), ((400, {"error": "invalid_client"}), "bad_client", True), ((400, {"error": "invalid_grant"}), "expired", False)):
            self.spotify.problem = {"token": answer}
            with self.subTest(code=code):
                self.assertEqual(self.code(self.post("token")), code)
                self.assertEqual("refresh_token" in self.saved()["accounts"]["u-ana"], kept)

    def test_no_internet(self):
        with mock.patch.object(context.SPOTIFY, "opener", side_effect=OSError("sem rede")):
            self.assertEqual(self.code(self.get("playback")), "offline")
            self.now += 4000
            self.assertEqual(self.get("playback")[1]["erro"], "O Spotify não respondeu. Tente de novo.")
        self.assertEqual(self.get("playback")[0], 200, "a rede voltou")

    def test_what_spotify_refuses(self):
        for answer, code in (((403, {"error": {"reason": "PREMIUM_REQUIRED"}}), "free"), ((403, {"error": {"message": "User not registered in the Developer Dashboard"}}), "not_listed"),
                             ((403, b"<html>"), "restricted"), ((404, {"error": {"reason": "NO_ACTIVE_DEVICE"}}), "no_device"), ((400, {}), "restricted"), ((502, b""), "offline")):
            self.spotify.problem = {"/me/player/next": answer}
            with self.subTest(code=code):
                self.assertEqual(self.code(self.post("next")), code)
        self.assertEqual(len(self.spotify.sent("/me/player/next")), 6, "a próxima não se repete sozinha")

    def test_the_reason_comes_in_the_words_of_spotify(self):
        for reason, said, shown in (("PREMIUM_REQUIRED", "Plano novo\n required", "O Spotify não deixa esta conta tocar por aqui. Resposta do Spotify: «Plano novo required»."), ("PREMIUM_REQUIRED", "", "O Spotify não deixa esta conta tocar por aqui."),
                                    ("ANOTHER_ONE", "x" * 500, f"O Spotify não deixa fazer isso com o que está tocando. Resposta do Spotify: «{'x' * 160}».")):
            self.spotify.problem = {"/me/player/next": (403, {"error": {"reason": reason, "message": said}})}
            with self.subTest(reason=reason, said=said[:20]):
                self.assertEqual(self.post("next")[1]["erro"], shown)

    def test_wait_that_spotify_asks(self):
        self.spotify.problem = {"/search": (429, {"error": {"reason": "QUOTA_EXCEEDED"}}, {"Retry-After": "130"})}
        body = self.get("search?q=caf%C3%A9")[1]
        self.assertEqual((body["codigo"], body["wait"], body["erro"]), ("busy", 130, "O Spotify pediu para esperar um pouco. Tente de novo em 3 minutos."))
        asked = len(self.spotify.requests)
        self.now += 100
        self.assertEqual(self.get("playlists")[1]["wait"], 30)
        self.assertEqual(len(self.spotify.requests), asked, "enquanto espera, nada é pedido")
        self.now += 31
        self.assertEqual(self.get("playlists")[0], 200)
        self.spotify.problem = {"/search": (429, {})}
        self.assertIn("1 minuto", self.get("search?q=a")[1]["erro"])

    def test_broken_file(self):
        for text in ("{", "[]", '{"accounts": []}'):
            with open(context.SPOTIFY.path, "w", encoding="utf-8") as f:
                f.write(text)
            self.assertEqual(self.code(self.get("playback")), "no_client")


class Player(Base):
    def setUp(self):
        super().setUp()
        self.link()

    def test_what_is_playing(self):
        now = self.get("playback")[1]
        self.assertEqual((now["playing"], now["progress"], now["blocked"]), (True, 65000, {"next": False, "previous": True, "seek": False}))
        self.assertEqual(now["track"], {"uri": TRACK["uri"], "kind": "track", "name": "Café na Janela", "by": [{"name": "Banda do Quintal", "link": "https://open.spotify.com/artist/artistaInv0001"},
                         {"name": "Dona Inventada", "link": "https://open.spotify.com/artist/artistaInv0002"}], "cover": "https://i.scdn.co/image/capa-varanda-300",
                         "link": "https://open.spotify.com/track/musicaInv00001", "duration": 200000, "context": ALBUM["uri"]})
        self.assertEqual(now["device"], {"id": TV["id"], "name": "TV da sala", "kind": "tv", "active": True, "volume": 40})
        self.get("playback", BETO)
        self.assertEqual(len(self.spotify.sent("/me/player", "GET")), 1, "duas telas em seguida, uma pergunta só")
        self.now += P.STATE_LASTS
        self.spotify.track, self.spotify.device = EPISODE, {**TV, "supports_volume": False}
        now = self.get("playback")[1]
        self.assertEqual((now["track"]["kind"], now["track"]["by"][0]["name"], now["track"]["cover"][-3:], now["device"]["volume"]), ("episode", "Podcast do Beto", "300", None))
        self.now += P.STATE_LASTS
        self.spotify.track = None
        self.assertEqual(self.get("playback")[1], {"playing": False, "progress": 0, "track": None, "device": None, "blocked": {"next": False, "previous": False, "seek": False}})

    def test_nothing_strange_reaches_the_screen(self):
        self.assertEqual(P._cover([{"url": "https://outro.exemplo/capa.jpg"}, {"url": "https://i.scdn.co/a\"onerror="}, None]), "")
        self.assertEqual(P._cover([{"url": "https://i.scdn.co/image/a", "width": 64}]), "https://i.scdn.co/image/a")
        self.assertEqual(P._link({"external_urls": {"spotify": "javascript:alert(1)"}}), "")
        self.assertIsNone(P._item({"uri": "spotify:track:../me"}))

    def test_lists(self):
        self.assertEqual([d["name"] for d in self.get("devices")[1]["devices"]], ["TV da sala", "Caixa da cozinha"], "sem os que não aceitam ordem")
        lists = self.get("playlists")[1]
        self.assertEqual(([x["name"] for x in lists["items"]], lists["items"][0]["by"][0]["name"]), (["Faxina de sábado"], "Ana"))
        self.assertEqual(self.spotify.sent("/me/playlists")[0][1], {"limit": "20"}, "o máximo que o Spotify deixa numa lista")
        found = self.get("search?q=caf%C3%A9%20%20na%20janela")[1]
        self.assertEqual([g["kind"] for g in found["groups"]], ["track", "artist", "album", "playlist"])
        self.assertEqual((found["more"], self.spotify.sent("/search")[0][1]["q"]), ("https://open.spotify.com/search/caf%C3%A9%20na%20janela", "café na janela"))
        self.assertEqual(self.get("search?q=nada")[1]["groups"], [])
        self.assertEqual(self.get("search?q=")[1], {"groups": [], "more": ""})
        self.assertEqual(self.get("estranho")[0], 400)

    def test_buttons(self):
        cases = (("play", {}, "/me/player/play", {}, {}), ("play", {"device": TV["id"]}, "/me/player/play", {"device_id": TV["id"]}, {}),
                 ("play", {"uri": PLAYLIST["uri"]}, "/me/player/play", {}, {"context_uri": PLAYLIST["uri"]}), ("play", {"uri": TRACK["uri"]}, "/me/player/play", {}, {"uris": [TRACK["uri"]]}),
                 ("play", {"uri": TRACK["uri"], "context": ALBUM["uri"]}, "/me/player/play", {}, {"context_uri": ALBUM["uri"], "offset": {"uri": TRACK["uri"]}}),
                 ("pause", {}, "/me/player/pause", {}, {}), ("next", {}, "/me/player/next", {}, {}), ("previous", {}, "/me/player/previous", {}, {}),
                 ("volume", {"value": 30}, "/me/player/volume", {"volume_percent": "30"}, {}), ("seek", {"value": 80000}, "/me/player/seek", {"position_ms": "80000"}, {}),
                 ("transfer", {"device": TV["id"]}, "/me/player", {}, {"device_ids": [TV["id"]], "play": True}))
        for action, body, path, query, sent in cases:
            with self.subTest(action=action, body=body):
                self.assertEqual(self.post(action, body), (200, {"ok": True}))
                self.assertEqual(self.spotify.sent(path)[-1][1:], (query, sent))
        for action, body in (("play", {"uri": "spotify:track:../../me"}), ("play", {"uri": TRACK["uri"], "context": "x"}), ("play", {"device": "a/b c"}), ("volume", {"value": 101}), ("volume", {"value": True}),
                             ("volume", {}), ("seek", {"value": -1}), ("transfer", {}), ("estranho", {})):
            with self.subTest(action=action, body=body):
                self.assertEqual(self.post(action, body)[0], 400)

    def test_a_command_forgets_what_was_playing(self):
        self.get("playback")
        self.post("pause")
        self.spotify.playing = False
        self.assertFalse(self.get("playback")[1]["playing"])

    def test_page_policy(self):
        def policy():
            with urllib.request.urlopen(self.url + "/") as r:
                return {d.split()[0]: d.split()[1:] for d in r.headers["Content-Security-Policy"].split(";")}
        on = policy()
        self.assertIn(P.SDK, on["script-src"])
        self.assertIn(P.SDK, on["frame-src"])
        self.assertIn("https://*.scdn.co", on["img-src"])
        self.assertEqual(on["connect-src"], ["'self'", "blob:", "data:"], "o tocador fala de dentro do quadro dele")
        S.save_config({"spotify_on": False})
        off = policy()
        self.assertNotIn("scdn.co", json.dumps(off))
        self.assertIn("https://www.youtube.com", off["frame-src"])


class NothingGoesToAnAI(Base):
    """https://developer.spotify.com/policy, III: nada do Spotify entra numa IA, e nenhum assistente manda nele."""

    def setUp(self):
        super().setUp()
        self.link()
        for route in ("playback", "devices", "playlists", "search?q=caf%C3%A9"):
            self.assertIn(CONTENT[0] if route[0] in "ps" and route != "playlists" else "a", json.dumps(self.get(route)[1], ensure_ascii=False))
        self.post("play", {"uri": TRACK["uri"]})

    def clean(self, text, where):
        for word in (*CONTENT, "acesso-1", "duradouro-1", CLIENT):
            self.assertNotIn(word, text, where)

    def test_no_tool_knows_the_music(self):
        tools = json.dumps([{k: v for k, v in f.items() if k != "app"} for f in S.TOOL_DEF.every_one()], ensure_ascii=False, default=str)
        self.assertNotIn("spotify", tools.lower())
        self.assertNotIn("spotify", S.TOOL_DEF.instructions().lower())
        self.clean(S.options_text(), "as opções que a IA lê")
        self.assertNotIn("spotify", S.options_text().lower())

    def test_the_question_carries_nothing(self):
        app = FakeApp("GerencIA")
        self.addCleanup(app.close)
        app.publish(S.SHARE_DIR, "gerencia")
        ai = FakeAI(*[{"responder": "Não sei."}] * 6)
        with mock.patch.object(S, "APPS", S.apps.Apps(S.SHARE_DIR, S.log, cache=0)), mock.patch.object(S, "AGENT", S.ia.Agent(S.TOOL_DEF, ai, S.log)):
            status, body = request_url(self.url + "/api/conversa", "POST", {"texto": "que música está tocando no Spotify?"}, ANA)
        self.assertEqual(status, 200, body)
        self.assertTrue(ai.requests, body.decode())
        self.clean(json.dumps(ai.requests, ensure_ascii=False, default=str), "o que foi para a IA")
        self.clean(body.decode(), "a resposta")

    def test_only_the_routes_use_it(self):
        """O módulo só é usado pela rota, pela página e pelo Começar do zero: nenhuma ferramenta, resumo ou memória chega a ele."""
        root, users = os.path.dirname(os.path.abspath(S.__file__)), set()
        for folder, _, names in os.walk(root):
            for name in names:
                if name.endswith(".py"):
                    with open(os.path.join(folder, name), encoding="utf-8") as f:
                        if re.search(r"spotify_(account|player|on)|SPOTIFY|/api/spotify", f.read()):
                            users.add(os.path.relpath(os.path.join(folder, name), root).replace(os.sep, "/"))
        self.assertEqual(users, {"integrations/spotify_account.py", "integrations/spotify_player.py", "context.py", "server.py", "services/access.py", "services/config.py", "services/state.py", "data/backup.py"})

    def test_nothing_is_kept(self):
        self.clean("\n".join(self.log), "o registro")
        for folder in (S.DATA_DIR, S.SHARE_DIR):
            for path, _, names in os.walk(folder):
                for name in names:
                    with open(os.path.join(path, name), "rb") as f:
                        data = f.read().decode("utf-8", "ignore")
                    for word in CONTENT:
                        self.assertNotIn(word, data, name)
                    if name != "spotify.json":
                        self.assertNotIn("duradouro-1", data, name)


if __name__ == "__main__":
    unittest.main()
