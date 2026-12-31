"""Uma chave ou um login só sai para o domínio do dono dele (shared/keys/key-domains.json): com um endereço trocado, nada sai, e a tela diz o de sempre."""
import unittest
import unittest.mock as mock

from tests import support  # noqa: F401  (põe o app no caminho)
from integrations import book_search, game_stores, igdb, kindle, omdb, tmdb
from services import leaving_soon
from shared import key_domains

AWAY, KEY = "https://exemplo.com", "segredo-inventado"


class TestKeysGoingOut(unittest.TestCase):
    def setUp(self):
        opened = mock.patch("urllib.request.OpenerDirector.open", side_effect=AssertionError("a chave saiu"))
        opened.start()
        self.addCleanup(opened.stop)

    def refuses(self, call, error, said):
        with self.subTest(said), self.assertRaises(error) as e:
            call()
        self.assertIn(said, str(e.exception))
        self.assertNotIn(KEY, str(e.exception))

    def test_the_catalogs(self):
        games = igdb.IGDB("cliente", KEY, api=AWAY, token=f"{AWAY}/token")
        self.refuses(lambda: games._token(new_item=True), igdb.IgdbError, "Não consegui falar com a Twitch agora.")
        with mock.patch.object(games, "_token", return_value=KEY):
            self.refuses(lambda: games._ask_for("games", ""), igdb.IgdbError, "O IGDB não respondeu direito.")
        self.refuses(lambda: tmdb.TMDB(KEY, api=AWAY).testar(), tmdb.TmdbError, "O TMDB não respondeu direito.")
        self.refuses(lambda: omdb.ask(KEY, "tt0000001", api=AWAY), omdb.OmdbError, omdb.SILENT)
        self.refuses(lambda: leaving_soon.LeavingTitles(KEY, api=AWAY).testar(), leaving_soon.LeavingError, "O Movie of the Night não respondeu.")
        self.refuses(lambda: book_search.GoogleBooks(KEY, api=AWAY).testar(), book_search.BooksError, "Sem resposta do Google Books")

    def test_the_stores(self):
        for store in game_stores.OWNER:
            self.refuses(lambda store=store: game_stores.ask_for(store, "GET", AWAY, {"Authorization": KEY}), game_stores.StoreError, "não respondeu. Tente mais tarde.")
        self.assertLessEqual(set(game_stores.OWNER.values()), set(key_domains.LIST["keys"]))
        with mock.patch.object(game_stores, "PSN_ACCOUNT", AWAY), mock.patch.object(game_stores, "REDIRECT") as went:
            self.refuses(lambda: game_stores._psn_code(KEY), game_stores.StoreError, "A PlayStation não respondeu.")
            went.assert_not_called()

    def test_the_kindle(self):
        self.refuses(lambda: kindle._ask_for("GET", AWAY, {"Cookie": KEY}), kindle.KindleError, kindle.NO_ANSWER)
        with mock.patch.object(kindle, "OPEN", return_value=(200, "", b"{}")) as opened:  # o tamanho do livro, noutro endereço da Amazon, vai sem nada da conta
            kindle._ask_for("GET", "https://m.media-amazon.com/livro.jsonp")
        self.assertFalse(set(opened.call_args[0][2]) & {"Cookie", "Authorization"})


if __name__ == "__main__":
    unittest.main()
