"""A conferência semanal do jeito de ler um álbum do Google Fotos, com o código do projeto aberto de mentira."""
import contextlib
import io
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools", "tables", "robot"))
import fetch  # noqa: E402
import google_album  # noqa: E402
import update  # noqa: E402

CODE = r'''_REQUEST_RE = re.compile(r"snAcKc[^}]*?request:\s*\[\s*\"([A-Za-z0-9_-]+)\"", re.DOTALL)
_VIDEO_DURATION_KEY = 76647426
    inner = json.dumps([keys.album_key, pid, None, keys.auth_key])
    envelope = json.dumps([[["snAcKc", inner, None, "generic"]]])
    endpoint = "https://photos.google.com/u/0/_/PhotosUi/data/batchexecute"
'''


TABLES = os.path.join(ROOT, "shared", "tables")
DATA = update.load(TABLES, google_album.TABLE)["data"]


class GoogleAlbumTest(unittest.TestCase):
    def run_it(self, code):
        def get(url, limit):
            self.assertTrue(url.startswith("https://raw.githubusercontent.com/"), "nunca a página do Google")
            if isinstance(code, Exception):
                raise code
            return code.encode()
        with contextlib.redirect_stdout(io.StringIO()):
            return update.run_google_album(TABLES, "2026-12-30", True, lambda data: google_album.review(data, get))[:2]

    def test_the_same_way(self):
        self.assertEqual(self.run_it(CODE), ([], []))

    def test_what_changed_becomes_one_issue(self):
        for old, new, said in (('"snAcKc", inner', '"outroId", inner', "o nome do pedido"), ("pid, None, keys", "pid, keys", "o que vai no pedido"), ("76647426", "123", "a marca de um vídeo"), ("/u/0/_/PhotosUi", "/novo", "o endereço"), ("[^}]*?request", "x", "como achar o álbum na página")):
            with self.subTest(said):
                found, failed = self.run_it(CODE.replace(old, new))
                self.assertEqual((len(found), found[0]["title"], failed), (1, "Álbum do Google Fotos: o jeito de ler mudou", []))
                self.assertIn(said, found[0]["body"])
                self.assertEqual(self.run_it(CODE.replace(old, new))[0][0]["mark"], found[0]["mark"], "o mesmo problema, a mesma issue")

    def test_a_new_code_says_what_is_in_the_table(self):
        """O código novo em todo o projeto: a issue diz os dois, e o resto continua igual."""
        for old, new, said in (("snAcKc", "xYzAbC", "o nome do pedido (`rota`) agora é `xYzAbC`, e a tabela diz `snAcKc`"), ("76647426", "76640000", "a marca de um vídeo (`video`) agora é `76640000`, e a tabela diz `76647426`")):
            body = self.run_it(CODE.replace(old, new))[0][0]["body"]
            self.assertIn(f"o projeto não faz mais igual: {said}\n", body)
            self.assertIn("troque em `tables/google-photos.json`", body)

    def test_a_site_that_did_not_answer(self):
        self.assertEqual(self.run_it(fetch.FetchError("sem resposta (TimeoutError)")), ([], ["Álbum do Google Fotos: sem resposta (TimeoutError)"]))

    def test_the_module_reads_the_album_the_same_way(self):
        with open(os.path.join(ROOT, "apps", "correria", "app", "integrations", "photo_album.py"), encoding="utf-8") as f:
            module = f.read()
        for same in ("/u/0/_/PhotosUi/data/batchexecute", "json.dumps([album, nxt, None, key])"):
            self.assertIn(same, module)
        self.assertFalse([code for code in (DATA["rota"], DATA["video"]) if code in module], "os códigos são da tabela")


if __name__ == "__main__":
    unittest.main()
