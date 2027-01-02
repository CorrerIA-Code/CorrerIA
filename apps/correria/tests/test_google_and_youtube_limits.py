"""Os limites da Conta do Google, do YouTube, do WhatsApp e do Spotify: a hora exata em que um acesso vence, o que sobra quando a resposta vem
incompleta, e onde um texto comprido é cortado. Contas, chaves e vídeos inventados."""
import base64
import http.client
import io
import json
import os
import unittest
import unittest.mock as mock
import urllib.error
from datetime import timedelta

from tests.base import import_server, temp_folder
import_server()
from integrations import backup_ha as B  # noqa: E402
from integrations import google_account as G  # noqa: E402
from integrations import spotify_player as P  # noqa: E402
from integrations import whatsapp as W  # noqa: E402
from integrations import youtube as Y  # noqa: E402
from tests import test_backup_ha as made  # noqa: E402

NOW = 1_800_000_000.0
CID, SECRET, OTHER = "id-inventado", "chave-inventada-1", "chave-inventada-2"
V1, V2 = "aaaaaaaaaa1", "aaaaaaaaaa2"


class TestGoogleAccount(unittest.TestCase):
    def setUp(self):
        self.lent, self.now, self.refused = ["", ""], [NOW], None
        self.a = G.Account(os.path.join(temp_folder(self), "google.json"), lambda: tuple(self.lent), log=lambda *a: None, open_=self.open,
                           now=lambda: self.now[0], snooze=lambda s: None)

    def open(self, req, timeout=0):
        code, body = self.refused
        raise urllib.error.HTTPError("https://exemplo", code, "erro", {}, io.BytesIO(json.dumps(body).encode()))

    def put(self, **k):
        self.a.write({"client_id": CID, "client_secret": SECRET, "refresh_token": "duradouro", "access_token": "de-antes", **k})

    def token(self, **answer):
        return mock.patch.object(self.a, "_token", side_effect=None, return_value=answer)

    def test_who_entered_whatever_the_size_of_the_name(self):
        for n in range(1, 21):
            who = {"email": "a" * n + "@exemplo.com"}
            code = base64.urlsafe_b64encode(json.dumps(who).encode()).rstrip(b"=").decode()
            self.assertEqual(G._inner(f"e30.{code}.x"), who, n)

    def test_the_host_alone_says_which_api(self):
        for host in ("gmail", "sheets"):
            self.assertEqual(G._api(f"https://{host}.googleapis.com/lote"), f"{host}.googleapis.com")
        self.assertEqual(G._api("https://www.googleapis.com/lote"), "drive.googleapis.com")

    def test_the_reasons_of_an_error(self):
        err = {"status": "PERMISSION_DENIED", "errors": ["solto", {"reason": "forbidden"}, {"message": "sem motivo"}], "details": [{"reason": "SCOPE"}]}
        self.assertEqual(G._reasons(err), {"PERMISSION_DENIED", "forbidden", "SCOPE"})

    def test_the_lent_client_needs_both_halves(self):
        mine = {"client_id": CID, "client_secret": SECRET, "do_notebook": True}
        for lent in (["outro-id", ""], ["", OTHER]):
            self.lent[:] = lent
            self.assertEqual(self.a.client(mine), (CID, SECRET, True), lent)
        self.assertEqual(self.a.client({**mine, "client_secret": ""}), (CID, "", False), "o ID sem a chave não serve")

    def test_until_when_the_access_lasts(self):
        for answer, seconds in (({}, 3600 - 60), ({"expires_in": 1800}, 1800 - 60)):
            self.put(expira=NOW)  # vence agora: já não vale
            with self.token(access_token="novo", **answer):
                self.assertEqual(self.a.access(), "novo")
            self.assertEqual(self.a.read()["expira"], NOW + seconds)

    def test_until_when_the_login_lasts(self):
        for answer, seconds in (({}, 3600 - 60), ({"expires_in": 1800}, 1800 - 60)):
            self.put(estado="e" * 20, verificador="v")
            with self.token(access_token="novo", refresh_token="duradouro-2", scope=G.SCOPE, **answer):
                self.a.complete_login("http://localhost/?state=" + "e" * 20 + "&code=c")
            self.assertEqual(self.a.read()["expira"], NOW + seconds)

    def test_the_site_asks_for_another_in_the_last_five_minutes(self):
        self.put(expira=NOW + 300)
        with self.token(access_token="novo") as t:
            self.assertEqual(self.a.access_until(), ("de-antes", NOW + 300))
            t.assert_not_called()
            self.now[0] += 1
            self.assertEqual(self.a.access_until(), ("novo", NOW + 1 + 3540))

    def test_a_refused_permission_leaves_the_others(self):
        self.put(escopos=["calendario", "correio", "tarefas"])
        self.a._without("correio")
        self.assertEqual(self.a.read()["escopos"], ["calendario", "tarefas"])

    def test_the_error_500_is_to_try_again(self):
        self.put()
        for code, again in ((500, True), (404, False)):
            self.refused = (code, {})
            with self.assertRaises(G.GoogleError) as e:
                self.a._token({})
            self.assertEqual(bool(e.exception.after), again, code)

    def test_what_to_do_when_the_client_is_gone(self):
        self.refused = (401, {"error": "invalid_client"})
        self.put(do_notebook=True)
        for lent, says in ((["", ""], "Toque em Apagar o ID do cliente"), ([CID, OTHER], "Confira o cartão do Gemini Notebook")):
            self.lent[:] = lent
            with self.assertRaises(G.GoogleError) as e:
                self.a._token({})
            self.assertIn(says, str(e.exception), lent)

    def test_the_lent_key_does_not_replace_the_one_written_here(self):
        self.lent[:] = [CID, OTHER]
        d = {"client_id": CID, "client_secret": SECRET, "refresh_token": "duradouro"}
        with mock.patch.object(self.a, "_token", side_effect=G.GoogleError("O Google não reconheceu o cliente.", client=True)) as t:
            with self.assertRaises(G.GoogleError):
                self.a._renew(d)
        self.assertEqual([c.args[0]["client_secret"] for c in t.call_args_list], [SECRET])


class TestYouTube(unittest.TestCase):
    def setUp(self):
        self.kept = {}
        self.y = Y.YouTube(os.path.join(temp_folder(self), "youtube.json"), lambda *a: None, lambda *a: None, lambda used: used)
        for name, new in (("_read", lambda: self.kept), ("_write_data", self.kept.update)):
            p = mock.patch.object(self.y, name, new)
            p.start()
            self.addCleanup(p.stop)

    def test_only_an_address_of_a_video(self):
        self.assertEqual(Y.read_link(f"https://www.youtube.com/shorts/{V1}")["id"], V1)
        for path in ("shorts", "embed", f"canal/{V1}"):
            self.assertIsNone(Y.read_link("https://www.youtube.com/" + path), path)

    def test_the_answer_has_a_size_limit(self):
        asked = []

        class Answer(io.BytesIO):
            def read(self, n=-1):
                asked.append(n)
                return b"{}"
        with mock.patch.object(Y.urllib.request, "urlopen", lambda *a, **k: Answer()):
            self.assertEqual(Y._grab("https://exemplo/x"), {})
        Y._reason(mock.Mock(read=Answer().read, code=500))
        self.assertEqual(asked, [524_288, 65_536], "meio mega de resposta e 64 KB de erro")

    def test_the_cover_of_each_video(self):
        cover = "https://i.ytimg.com/vi/x/outra.jpg"
        items = [{"id": {"videoId": V1}, "snippet": {"title": "Pão", "thumbnails": {"medium": {"url": cover}}}},
                 *({"id": {"videoId": V2}, "snippet": {"title": "Bolo", **more}} for more in ({}, {"thumbnails": {}}, {"thumbnails": {"medium": {}}}))]
        with mock.patch.object(Y, "_grab", lambda *a, **k: {"items": items}):
            r = Y.fetch("chave-inventada", "pão")
        self.assertEqual([x["imagem"] for x in r], [cover] + [f"https://i.ytimg.com/vi/{V2}/mqdefault.jpg"] * 3)

    def test_the_recent_ones(self):
        self.y.remember({"id": V1, "titulo": "Pão", "canal": "Cozinha da Ana"}, "2026-12-26T10:00:00-03:00")
        self.assertEqual(self.kept["recentes"][0]["canal"], "Cozinha da Ana")
        self.assertEqual(self.y.recents(), [{"id": V1, "lista": "", "titulo": "Pão", "canal": "Cozinha da Ana", "em": "2026-12-26T10:00:00"}])
        self.kept["recentes"] = [{"id": f"bbbbbbbbb{n}"} for n in range(10, 30)]
        self.assertEqual((len(self.y.shown()["recentes"]), self.y.shown()["mais"]), (20, False), "os 20 cabem na primeira página")
        self.kept["recentes"].append({"id": V1})
        self.assertEqual((len(self.y.shown()["recentes"]), self.y.shown()["mais"]), (20, True))

    def test_the_quota_is_of_the_day(self):
        for kept, used in (({"dia": "2026-12-26", "usadas": 7}, 7), ({"dia": "2026-12-25", "usadas": 7}, 0), (["estragada"], 0)):
            self.kept["cota"] = kept
            self.assertEqual(self.y.quota_today("2026-12-26"), used)

    def test_the_name_of_what_has_no_title(self):
        for body, name in (({"id": V1}, "Vídeo do YouTube"), ({"link": "https://www.youtube.com/playlist?list=PL12345678901"}, "Lista de vídeos")):
            with mock.patch.object(Y, "title", lambda v: {"titulo": "", "canal": "", "embutivel": True}):
                self.assertEqual(self.y.open_(body, "2026-12-26T10:00:00")["titulo"], name)

    def test_how_long_a_request_waits_for_the_screen(self):
        self.y.request = {"n": 0, "video": None, "em": 1000}
        self.assertFalse(self.y.request_of(1000)["abrir"], "ninguém pediu nada")
        self.y.request = {"n": 1, "video": {"id": V1}, "em": 1000}
        self.assertEqual([self.y.request_of(t)["abrir"] for t in (1120, 1121)], [True, False], "dois minutos")
        self.assertEqual([self.y.open_screen(1121 + s) for s in (14.9, 15)], [True, False], "a tela que não pergunta há 15 segundos fechou")


class TestWhatsApp(unittest.TestCase):
    def test_where_a_long_text_is_cut(self):
        a, b = "a" * 10, "b" * 3
        self.assertEqual(W.parts("a" * 12 + " " + "b" * 7, 20), ["a" * 12 + " " + "b" * 7], "vinte letras cabem em vinte")
        for why, text, first in (
                ("o parágrafo bem na metade serve", f"{a}\n\n{b}\n{'c' * 12}", a),
                ("antes da metade, não: vale a linha", f"{a[:8]}\n\n{b}bb\n{'c' * 12}", f"{a[:8]}\n\n{b}bb"),
                ("a linha bem na metade serve", f"{a}\n{b}bb {'c' * 12}", a),
                ("antes da metade, não: vale o espaço", f"{a[:8]}\n{b}bbb {'c' * 12}", f"{a[:8]}\n{b}bbb"),
                ("o espaço bem na metade serve", f"{a} {'c' * 15}", a),
                ("antes da metade, não: corta a palavra", f"{a[:8]} {'c' * 15}", f"{a[:8]} {'c' * 11}")):
            self.assertEqual(W.parts(text, 20)[0], first, why)

    def test_the_size_of_a_message(self):
        w = W.WhatsApp("1", "token-inventado")
        self.assertEqual(w._size("letras"), W.accepted("letras") - 96)
        self.assertFalse(w._shrink("letras", W.WhatsAppError("x", None, "message too long"), 200), "duzentas já é o menor pedaço")
        self.assertTrue(w._shrink("letras", W.WhatsAppError("x", None, "message too long"), 1000))
        self.assertEqual(w._size("letras"), 500, "sem dizer quanto, a metade")

    def test_it_needs_the_number_and_the_token(self):
        with mock.patch.object(W.key_domains, "open_with_key", side_effect=AssertionError("não era para pedir")):
            for number, token in (("", "token-inventado"), ("1", "")):
                with self.assertRaisesRegex(W.WhatsAppError, "Falta configurar o WhatsApp"):
                    W.WhatsApp(number, token)._ask_for("GET", "1")

    def test_a_short_text_goes_only_with_its_buttons(self):
        w = W.WhatsApp("1", "token-inventado")
        with mock.patch.object(w, "text", side_effect=AssertionError("nada vai antes")), mock.patch.object(w, "_ask_for", lambda *a: {"messages": [{"id": "m1"}]}):
            self.assertEqual(w.buttons("5511999990001", "Confirma?", [("sim", "Sim")]), ["m1"])

    def receives(self, size, said=None, missing=0):
        class Answer(io.BytesIO):
            length, headers = missing, {"Content-Type": "image/png"}
        w, big = W.WhatsApp("1", "token-inventado"), {"file_size": said} if said else {}
        with mock.patch.object(W, "accepted", lambda field: 1), mock.patch.object(w, "_ask_for", lambda *a: {"url": "https://exemplo/foto", "mime_type": "image/png", **big}), \
                mock.patch.object(W.key_domains, "open_with_key", lambda *a, **k: Answer(b"x" * size)):
            return len(w.media("foto1")[0])

    def test_a_file_of_exactly_the_limit_fits(self):
        mega = 1024 * 1024
        self.assertEqual(self.receives(mega, mega), mega)
        self.assertEqual(self.receives(mega), mega)
        for size, said in ((10, mega + 1), (mega + 1, None)):
            with self.assertRaisesRegex(W.WhatsAppError, "passa de 1 MB"):
                self.receives(size, said)
        with self.assertRaisesRegex(W.WhatsAppError, "Mande de novo"):
            self.receives(mega, missing=5)  # a ligação caiu com o arquivo pela metade

    def test_a_broken_connection_is_said_in_plain_words(self):
        w = W.WhatsApp("1", "token-inventado")
        with mock.patch.object(w, "_ask_for", lambda *a: {"url": "https://exemplo/foto"}), mock.patch.object(W.key_domains, "open_with_key", side_effect=http.client.IncompleteRead(b"")):
            with self.assertRaisesRegex(W.WhatsAppError, "Mande de novo"):
                w.media("foto1")


class TestSpotify(unittest.TestCase):
    def setUp(self):
        self.calls, self.seconds, active = [], 300, {"u-ana": "conta-da-ana"}
        accounts = mock.Mock(active=lambda login: active.get(login, ""), call=lambda *a: self.calls.append(a),
                             access=lambda who, renew=False: ("novo", 3600) if renew else ("de-antes", self.seconds))
        self.p = P.SpotifyPlayer(accounts)

    def test_whose_account_plays(self):
        for login, who in (("u-ana", "conta-da-ana"), ("u-beto", "u-beto")):
            self.assertEqual(self.p._who(login), who)

    def test_from_the_start_to_a_whole_day(self):
        for ms in (0, 86_400_000):
            self.p.command("u-ana", "seek", {"value": ms})
            self.assertEqual(self.calls[-1][3], {"position_ms": ms})
        with self.assertRaisesRegex(ValueError, "não vale"):
            self.p.command("u-ana", "seek", {"value": 86_400_001})

    def test_the_access_with_less_than_five_minutes_is_changed(self):
        self.assertEqual(self.p.token("u-ana"), {"token": "de-antes", "expires_in": 300})
        self.seconds = 299
        self.assertEqual(self.p.token("u-ana"), {"token": "novo", "expires_in": 3600})


class TestLastBackup(unittest.TestCase):
    def test_a_try_ten_minutes_later_is_the_same_backup(self):
        done = made.NOW - timedelta(hours=3)
        for minutes, failed in ((10, False), (11, True)):
            tried = done + timedelta(minutes=minutes)
            r = B.summary(made.info(made.backup(3), last_attempted_automatic_backup=tried.isoformat()), lambda: [made.HOME])
            self.assertEqual(r["tentou"], tried if failed else None, minutes)

    def test_a_reading_six_hours_older_still_counts(self):
        for hours, where in ((9, "só em casa"), (10, "")):  # o sensor diz há 3 horas
            self.assertEqual(made.row(made.info(made.backup(hours)), states=[made.sensor(3)])["onde"], where, hours)


if __name__ == "__main__":
    unittest.main()
