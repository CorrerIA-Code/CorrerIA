"""A versão da API de cada serviço de fora vem da tabela api-versions: o TMDB, o IGDB, o que sai do streaming, os preços e as lojas de jogos pedem com a de agora, sem reiniciar."""
import contextlib
import importlib
import unittest
import unittest.mock as mock

importlib.import_module("tests.support")  # o caminho do app

from integrations import game_prices, game_stores, igdb, tmdb
from services import leaving_soon
from shared import api_versions

NEW = dict(tmdb="4", igdb="v5", movie_of_the_night="v6", itad_lookup="v7", itad_overview="v8", steam_vanity="v2", steam_owned_games="v3", steam_achievements="v4", steam_store_items="v5", steam_wishlist="v6",
           steam_players="v7", ubisoft_sessions="v8", ubisoft_games="v9", psn_sign_in="v2", psn_login="v4", psn_purchases="v5", psn_trophies="v6", psn_profile="v7", psn_games="v8")


class TestServiceVersions(unittest.TestCase):
    def asked(self, *calls, answer=None):
        """Os endereços pedidos, sem o que vem depois do «?». answer: o que cada pedido responde; sem ele, não há rede."""
        seen = []

        def opens(req, *_more, **_options):
            seen.append(req.full_url.split("?")[0])
            raise OSError("sem rede")

        def ask_for(_store, _method, url, *_more, **_options):
            seen.append(url.split("?")[0])
            if answer is None:
                raise OSError("sem rede")
            return answer
        with mock.patch.dict(api_versions._now, NEW), mock.patch("shared.key_domains._opener", lambda _service: mock.Mock(open=opens)), mock.patch.object(game_stores, "ask_for", ask_for):
            for call in calls:
                with contextlib.suppress(Exception):
                    call()
        return seen

    def test_the_catalogs(self):
        client = igdb.IGDB("cliente", "segredo")
        with mock.patch.object(client, "_token", lambda *_a: "token"):
            self.assertEqual(self.asked(lambda: tmdb.TMDB("0" * 32)._ask_for("/movie/1"), lambda: client._ask_for("games", ""), leaving_soon.LeavingTitles("k").testar),
                             ["https://api.themoviedb.org/4/movie/1", "https://api.igdb.com/v5/games", "https://api.movieofthenight.com/v6/changes"])

    def test_the_prices(self):
        base = "https://api.isthereanydeal.com"
        self.assertEqual(self.asked(lambda: game_prices.itad_prices("k", {"steam:1": "u"}, 0)), [f"{base}/games/overview/v8"])
        self.assertEqual(self.asked(lambda: game_prices.itad_ids("k", [{"appid": 10, "nome": "Jogo Coral"}], {}), answer={}), [f"{base}/lookup/id/shop/61/v7", f"{base}/lookup/id/title/v7"])

    def test_the_stores(self):
        key, steam = "A" * 32, "https://api.steampowered.com"
        self.assertEqual(self.asked(lambda: game_stores.steam_resolve(key, "https://steamcommunity.com/id/ana"), lambda: game_stores.steam_games(key, "7656"), lambda: game_stores.steam_achievements(key, "7656", 10),
                                    lambda: game_stores.steam_items([10]), lambda: game_stores.steam_wishlist("7656")),
                         [f"{steam}/ISteamUser/ResolveVanityURL/v2/", f"{steam}/IPlayerService/GetOwnedGames/v3/", f"{steam}/ISteamUserStats/GetPlayerAchievements/v4/", f"{steam}/IStoreBrowseService/GetItems/v5/",
                          f"{steam}/IWishlistService/GetWishlist/v6/"])
        with mock.patch.object(game_stores, "steam_games", lambda *_a: []):
            self.assertEqual(self.asked(lambda: game_stores.steam_connect({"chave": key, "perfil": "76561198000000000"})), [f"{steam}/ISteamUser/GetPlayerSummaries/v7/"])
        ubisoft = "https://public-ubiservices.ubi.com"
        self.assertEqual(self.asked(lambda: game_stores._ubi_session("Basic x")), [f"{ubisoft}/v8/profiles/sessions"])
        with mock.patch.object(game_stores, "_ubi_session", lambda *_a, **_k: {"ticket": "t", "rememberMeTicket": "r", "sessionId": "s"}):
            self.assertEqual(self.asked(lambda: game_stores.ubisoft_sync({"renovar": "r"}, {})), [f"{ubisoft}/v9/profiles/me/uplay/graphql"])

    def test_the_playstation(self):
        with mock.patch.dict(api_versions._now, NEW):
            self.assertEqual(game_stores.psn_sign_in()[0], "https://ca.account.sony.com/api/v2/ssocookie")
        self.assertEqual(self.asked(lambda: game_stores.psn_token({}), lambda: game_stores._psn_bought("acesso"), lambda: game_stores._psn_read({}, {}, "acesso"), lambda: game_stores._psn_trophies("acesso", {"CUSA1": {}}, {})),
                         ["https://ca.account.sony.com/api/authz/v4/oauth/token", "https://web.np.playstation.com/api/graphql/v5/op", "https://m.np.playstation.com/api/gamelist/v8/users/me/titles"])


if __name__ == "__main__":
    unittest.main()
