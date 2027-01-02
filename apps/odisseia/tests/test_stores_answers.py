"""As bibliotecas das lojas quando a resposta vem pela metade: um jogo sem nome, sem as horas ou sem o número, a sessão que não veio inteira e a loja que só diz um dos sinais. Um
pedaço torto fica de fora, e o resto da biblioteca vale. As lojas respondem daqui mesmo; jogos e pessoas inventados."""
import json
import unittest
from unittest import mock

from tests import support  # noqa: F401 (a pasta do app no caminho, e nada fora dela)
from integrations import game_stores as LJ
from tests import fake_stores as F


class Base(unittest.TestCase):
    def answer(self, routes):
        """Cada pedaço do endereço e o que a loja responde ali: o JSON, ou (o status, o JSON); uma lista, uma resposta por pedido. Guarda os pedidos."""
        self.asked = []

        def ask_for(method, url, hdr, body, duration):
            self.asked.append((url, hdr, body.decode() if body else ""))
            piece = next(p for p in routes if p in url)
            r = routes[piece]
            r = r.pop(0) if isinstance(r, list) and r and isinstance(r[0], tuple) else r
            st, datum = r if isinstance(r, tuple) else (200, r)
            return st, json.dumps(datum).encode()
        p = mock.patch.object(LJ, "ASK_FOR", ask_for)
        p.start()
        self.addCleanup(p.stop)

    def refuses(self, kind, does, *args, **more):
        with self.assertRaises(LJ.StoreError) as e:
            does(*args, **more)
        self.assertEqual(e.exception.kind, kind, str(e.exception))
        return str(e.exception)

    def asked_of(self, piece):
        return [x for x in self.asked if piece in x[0]]


class Steam(Base):
    def test_o_jogo_sem_nome_e_o_que_nunca_abriu(self):
        self.answer({"GetOwnedGames": {"response": {"games": [{"appid": 1, "name": "Rio de Pedra", "playtime_forever": 60}, {"appid": 2}, {"name": "Sem número"}, None,
                                                                {"appid": 3, "name": "Coral Runner", "playtime_forever": 0, "rtime_last_played": 1795176000}]}}})
        self.assertEqual([(g["id"], g["nome"], g["min"], g["ult"]) for g in LJ.steam_games("k", "s")], [("steam:1", "Rio de Pedra", 60, ""), ("steam:3", "Coral Runner", 0, "2026-11-20")])

    def test_o_perfil_que_a_steam_nao_acha(self):
        for r in ({"success": 1}, {"success": 1, "steamid": "abc"}, {"success": 42}):
            self.answer({"ResolveVanityURL": {"response": r}})
            self.assertIn("Não achei esse perfil", self.refuses("dados", LJ.steam_resolve, "k", "ana_joga"))

    def test_os_desejos(self):
        self.answer({"GetWishlist": {"response": {"items": [{"appid": 10}, {"priority": 2}, "torto"]}}, "GetItems": {"response": {"store_items": [{"appid": 10, "name": "Farol  Distante"}]}}})
        self.assertEqual([(w["id"], w["nome"]) for w in LJ.steam_wishlist("s")], [("steam:10", "Farol Distante")])


class Tokens(Base):
    """A sessão que não veio inteira: a loja mudou o acesso, e a pessoa lê isso."""

    def test_cada_loja(self):
        both, one = {"access_token": "a" * 9, "account_id": "1", "ticket": "t"}, {"refresh_token": "r" * 9, "account_id": "1", "rememberMeTicket": "r"}
        for store, piece, does in (("epic", "epicgames.com", lambda: LJ.epic_token({})), ("gog", "gog.com", lambda: LJ.gog_token({})), ("xbox", "live.com", lambda: LJ.xbox_ms({})),
                                   ("psn", "sony.com", lambda: LJ.psn_token({})), ("ubisoft", "ubi.com", lambda: LJ.ubisoft_sync({"renovar": "x"}, {}))):
            for r in (both, one, {**both, **one, "account_id": ""} if store == "epic" else {}):
                with self.subTest(store=store, r=sorted(r)):
                    self.answer({piece: r})
                    self.refuses("mudou", does)


class Epic(Base):
    TOKEN = {"access_token": "a", "refresh_token": "r" * 9, "account_id": "conta-1", "displayName": "AnaJoga"}

    def test_o_nome_da_conta(self):
        self.answer({"oauth": dict(self.TOKEN)})
        self.assertEqual(LJ.epic_connect({"codigo": F.EPIC_CODE})["conta"], "AnaJoga")
        self.answer({"oauth": dict(self.TOKEN, displayName="")})
        self.assertEqual(LJ.epic_connect({"codigo": F.EPIC_CODE})["conta"], "Epic")

    def read(self, catalog, records=None, hours=(), cache=None):
        records = records or [{"namespace": "n", "catalogItemId": c, "appName": c.upper()} for c in catalog]
        self.answer({"/bulk/items": catalog, "/playtime/": list(hours), "/items?": {"records": records, "responseMetadata": {}}})
        games, _, _, cache = LJ._epic_read({"acesso": "a", "conta_id": "conta-1"}, cache or {})
        return {g["id"]: (g["nome"], g["min"]) for g in games}, cache

    def test_o_dlc_por_qualquer_dos_sinais(self):
        got, _ = self.read({"jogo": {"title": "Coral Runner", "categories": [{"path": "games"}, {}, None]}, "a": {"title": "Trajes", "categories": [{"path": "addons"}]},
                            "b": {"title": "Mapa", "categories": [{"path": "addons/durable"}]}, "c": {"title": "Passe", "categories": [{"path": "applications"}], "mainGameItem": {"id": "jogo"}}})
        self.assertEqual(got, {"epic:jogo": ("Coral Runner", None)})

    def test_o_registro_torto_e_o_jogo_sem_as_horas(self):
        rows = [{"namespace": "n", "catalogItemId": "jogo", "appName": "APP"}, {"namespace": "n"}, {"catalogItemId": "x"}, "torto"]
        got, _ = self.read({"jogo": {"title": "Coral Runner"}}, rows, [{"artifactId": "APP"}, {"totalTime": 60}, {"artifactId": "APP", "totalTime": 7200}, {"artifactId": "APP", "totalTime": 60}])
        self.assertEqual(got, {"epic:jogo": ("Coral Runner", 121)})

    def test_o_nome_que_ja_se_sabe_nao_e_perguntado(self):
        _, cache = self.read({"jogo": {"title": "Coral Runner"}})
        got, _ = self.read({"jogo": {"title": "Outro nome"}}, cache=cache)
        self.assertEqual((got, self.asked_of("/bulk/items")), ({"epic:jogo": ("Coral Runner", None)}, []))


class Gog(Base):
    def test_o_numero_da_conta(self):
        user = {"username": "ana_gog", "galaxyUserId": "222", "userId": "333"}
        for token_user, me, expected in (("111", user, "111"), (None, user, "222"), (None, {"userId": "333"}, "333"), (None, {}, "")):
            self.answer({"auth.gog.com": {"access_token": "a", "refresh_token": "r" * 9, "user_id": token_user}, "userData": me})
            self.assertEqual(LJ.gog_connect({"codigo": F.GOG_CODE})["conta_id"], expected)

    def test_as_horas_sao_as_da_conta(self):
        self.answer({"/user/data/games": {"owned": [7]}, "api.gog.com": {"title": "Ventos de Sal", "game_type": "game"}, "gameplay.gog.com": {"time_sum": 125}})
        games, _, _, cache = LJ._gog_read({"acesso": "a", "conta_id": "111"}, {})
        self.assertEqual([(g["nome"], g["min"]) for g in games], [("Ventos de Sal", 125)])
        self.assertIn("/users/111/", self.asked_of("gameplay")[0][0])
        LJ._gog_read({"acesso": "a", "conta_id": "111"}, cache)
        self.assertEqual(len(self.asked_of("api.gog.com")), 1, "o nome que já se sabe não é perguntado de novo")


class Xbox(Base):
    XSTS = {"Token": "x", "DisplayClaims": {"xui": [{"uhs": "7", "xid": "25", "gtg": "AnaJoga"}]}}

    def read(self, titles, stats=(), **more):
        self.answer({"oauth20": {"access_token": "a", "refresh_token": "r" * 9}, "user.auth": {"Token": "u"}, "xsts": {**self.XSTS, **more}, "titlehub": {"titles": titles},
                       "userstats": {"statlistscollection": [{"stats": list(stats)}, "torto"]}})
        return LJ.xbox_sync({"renovar": "r", "conta": "Antigo"}, {})

    def test_o_perfil_pela_metade(self):
        for claims in ([], ["torto"], [{"xid": "25"}], [{"uhs": "7"}]):
            with self.subTest(claims=claims):
                self.refuses("mudou", self.read, [], DisplayClaims={"xui": claims})
        self.refuses("mudou", self.read, [], Token="")

    def test_o_nome_da_conta(self):
        self.assertEqual(self.read([])[2]["conta"], "AnaJoga")
        self.assertEqual(LJ.xbox_connect({"codigo": F.XBOX_CODE})["conta"], "AnaJoga")
        nameless = {"DisplayClaims": {"xui": [{"uhs": "7", "xid": "25"}]}}
        self.assertEqual(self.read([], (), **nameless)[2]["conta"], "Antigo", "sem o nome, fica o de antes")
        self.assertEqual(LJ.xbox_connect({"codigo": F.XBOX_CODE})["conta"], "Xbox")

    def test_os_ultimos_jogados_primeiro(self):
        games, _, _, _ = self.read([{"titleId": "1", "name": "Nunca jogado"}, {"titleId": "2", "name": "Lago", "titleHistory": {"lastTimePlayed": "2026-09-01T10:00:00Z"}},
                                    {"titleId": "3", "name": "Coral", "titleHistory": {"lastTimePlayed": "2026-11-10T10:00:00Z"}}], [{"titleid": "3", "value": "90"}, {"titleid": "2"}, None])
        self.assertEqual([(g["nome"], g["min"], g["ult"]) for g in games], [("Coral", 90, "2026-11-10"), ("Lago", None, "2026-09-01"), ("Nunca jogado", None, "")])


class EaUbisoftAmazon(Base):
    def test_a_ea_pede_as_horas_de_cada_jogo(self):
        item = lambda k: {"product": {"name": f"Jogo {k}", "gameSlug": f"jogo-{k}"}}  # noqa: E731
        pages = [(200, {"data": {"me": {"ownedGameProducts": {"items": [item(k) for k in range(60)] + [{"product": None}, "torto"]}}}}),
                 *[(200, {"data": {"me": {"recentGames": {"items": [{"gameSlug": slug, "totalPlayTimeSeconds": 600}, {"totalPlayTimeSeconds": 5}, None]}}}}) for slug in ("jogo-0", "jogo-59")]]
        self.answer({"graphql": pages})
        games = LJ.ea_sync({"acesso": "a", "vale_ate": "9999-01-01T00:00:00Z"}, {})[0]
        self.assertEqual((len(games), games[0]["min"], games[59]["min"], games[5]["min"]), (60, 10, 10, None))
        asked = [json.loads(b)["variables"]["s"] for _, _, b in self.asked[1:]]
        self.assertEqual(sorted({s for group in asked for s in group}), sorted(f"jogo-{k}" for k in range(60)), "todos, de 50 em 50")
        self.assertEqual([len(group) for group in asked], [50, 10])

    def test_a_ubisoft_lembra_da_pessoa(self):
        session = {"ticket": "t", "sessionId": "s-1", "rememberMeTicket": "r" * 9, "nameOnPlatform": "AnaUbi"}
        self.answer({"/sessions": dict(session), "graphql": {"data": {"viewer": {"ownedGames": {"nodes": [{"id": "g1", "name": "Coral Runner"}, {"id": "g2"}, {"name": "Sem número"}]}}}}})
        games = LJ.ubisoft_sync({"renovar": "r"}, {})[0]
        self.assertEqual([(g["id"], g["nome"]) for g in games], [("ubisoft:g1", "Coral Runner")])
        self.assertEqual((json.loads(self.asked[0][2]), self.asked[1][1]["Ubi-SessionId"]), ({"rememberMe": True}, "s-1"))

    def test_a_ubisoft_com_a_senha_de_novo_no_lugar_do_codigo(self):
        self.answer({"/sessions": {"ticket": "t", "rememberMeTicket": "r" * 9}})
        LJ.ubisoft_connect({"email": F.UBI_EMAIL, "senha": F.UBI_PASSWORD, "codigo2": "", "_pendente": {"t2fa": "velho"}})
        self.assertTrue(self.asked[0][1]["Authorization"].startswith("Basic "), "sem o código, vale o e-mail e a senha")

    def test_a_amazon_com_um_item_sem_o_jogo(self):
        self.answer({"/auth/token": {"access_token": "a"}, "entitlements": {"entitlements": [{"product": None}, {}, "torto", {"product": {"id": "p1", "title": "Ventos de Sal"}}]}})
        self.assertEqual([g["nome"] for g in LJ.amazon_sync({"renovar": "r", "serial": "s"}, {})[0]], ["Ventos de Sal"])


class BattleNet(Base):
    def test_o_numero_de_cada_jogo(self):
        text = 'página copiada {"gameAccounts": [{"titleId": 5272175, "localizedGameName": "Torre do Relógio"}, {"localizedGameName": "Mar Alto"}]}, fim'
        self.assertEqual(LJ.battlenet_list(text), [["5272175", "Torre do Relógio"], ["mar alto", "Mar Alto"]])


class PlayStation(Base):
    def read(self, played=(), sets=(), bought=(), of_title=None):
        self.answer({"/gamelist/": {"titles": list(played), "totalItemCount": len(played)}, "/titles/trophyTitles": {"titles": of_title or []},
                       "/trophyTitles?": {"trophyTitles": list(sets), "totalItemCount": len(sets)}, "/graphql/": {"data": {"purchasedTitlesRetrieve": {"games": list(bought)}}}})
        return {g["id"]: g for g in LJ._psn_read({}, {}, "a")[0]}

    def test_o_desvio_com_a_sony_fora_do_ar(self):
        for st in (429, 500, 503):
            with mock.patch.object(LJ, "REDIRECT", lambda *a, st=st: (st, "")):
                self.assertIn("não respondeu", self.refuses("rede", LJ._psn_code, "x"), st)
        with mock.patch.object(LJ, "REDIRECT", lambda *a: (302, "https://outro/")):
            self.assertIn("não vale mais", self.refuses("dados", LJ._psn_code, "x"))

    def test_o_comprado_e_o_jogado_sao_um_so(self):
        got = self.read(played=[{"titleId": "PS5_1", "name": "Coral Runner", "playDuration": "PT1H"}],
                        bought=[{"conceptId": None, "titleId": "PS5_1", "name": "Coral Runner"}, {"conceptId": 502, "titleId": "PS4_2", "name": "Lago Sereno"}, {"conceptId": 502, "titleId": "PS5_2", "name": "Lago Sereno"},
                                {"conceptId": 503, "titleId": "PS5_3", "name": ""}, {"name": "Sem número"}])
        self.assertEqual({k: (g["nome"], g["min"]) for k, g in got.items()}, {"psn:PS5_1": ("Coral Runner", 60), "psn:502": ("Lago Sereno", None)})

    def test_os_trofeus_do_conjunto_mais_adiantado(self):
        sets = [{"npCommunicationId": "A", "trophyTitlePlatform": "PS4", "trophyTitleName": "Coral", "earnedTrophies": {"gold": 12}, "definedTrophies": {"gold": 100}},
                {"npCommunicationId": "B", "trophyTitlePlatform": "PS5", "trophyTitleName": "Coral", "earnedTrophies": {"gold": 5}, "definedTrophies": {"gold": 10}}]
        got = self.read([{"titleId": "T", "name": "Coral"}], sets, of_title=[{"npTitleId": "T", "trophyTitles": [{"npCommunicationId": "A"}, {"npCommunicationId": "B"}, {}, None]}])
        self.assertEqual({k: g["conq"] for k, g in got.items()}, {"psn:T": [5, 10]}, "metade vale mais que 12%")

    def test_os_de_ps3_e_vita_vem_pelos_trofeus(self):
        one = lambda n, where, name="Rio": {"npCommunicationId": n, "trophyTitlePlatform": where, "trophyTitleName": name, "definedTrophies": {"gold": 1}}  # noqa: E731
        self.assertEqual(sorted(self.read(sets=[one("A", "PS3"), one("B", "PSVITA"), one("C", "PS3,PS4"), one("D", "PSPC"), one("E", "PS3", "")])), ["psn:A", "psn:B"], "o de PS4 já vem pela lista dos jogos")


if __name__ == "__main__":
    unittest.main()
