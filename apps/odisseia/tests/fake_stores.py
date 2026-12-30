"""As lojas de mentira: a Steam, o IsThereAnyDeal, a CheapShark e as promoções da Epic (a Epic e a GOG; O Xbox e a Amazon; A EA e a Ubisoft), com
jogos, pessoas e chaves inventados. Liga no lugar do lojas.PEDIR; guarda cada pedido (o teste confere que o desligado não pede nada).

falsas = Falsas; falsas.ligar(teste) # troca o PEDIR até o fim do teste
    falsas.falha["steam"] = 401 # a loja responde 401 (a chave ou a sessão acabou)
    falsas.mudou.add("steam") # a loja responde outra coisa (mudou o acesso)
"""
import base64
import json
from datetime import datetime, timedelta, timezone
from unittest import mock
from urllib.parse import parse_qs, unquote, urlparse

STEAM_KEY = "0F" * 16
ITAD_KEY = "itad" + "0" * 36
STEAMID = "76561190000000001"
VANITY = "ana_joga"
STEAM_GAMES = [
    {"appid": 900001, "name": "Rio de Pedra", "playtime_forever": 754, "rtime_last_played": 1795176000},  # 2026-11-20
    {"appid": 900002, "name": "Coral Runner", "playtime_forever": 95, "rtime_last_played": 1790942400},   # 2026-10-02
    {"appid": 900003, "name": "Ventos de Sal™", "playtime_forever": 0, "rtime_last_played": 0},
    {"appid": 900004, "name": "Torre do Relógio", "playtime_forever": 1200, "rtime_last_played": 1795435200},
]
WISHES = [{"appid": 900010, "priority": 1, "date_added": 1760000000}, {"appid": 900011, "priority": 2, "date_added": 1760000000}]
STEAM_STORE = {900010: {"name": "Farol Distante", "best_purchase_option": {"final_price_in_cents": 5990, "formatted_final_price": "R$ 59,90"}},
              900011: {"name": "Ilha dos Ventos", "best_purchase_option": {"final_price_in_cents": 1999, "original_price_in_cents": 7996, "discount_pct": 75}}}
ITAD_IDS = {"Farol Distante": "itad-farol", "Torre do Relógio 3": "itad-torre3", "app/900010": "itad-farol", "app/900011": "itad-ilha"}
ITAD_PRICES = {
    "itad-farol": {"current": {"shop": {"id": 61, "name": "Steam"}, "price": {"amount": 59.9, "currency": "BRL"}, "cut": 0, "url": "https://itad.example/farol"},
                   "lowest": {"shop": {"id": 61, "name": "Steam"}, "price": {"amount": 29.95, "currency": "BRL"}, "cut": 50, "timestamp": "2026-06-30T17:00:00+00:00"}},
    "itad-ilha": {"current": {"shop": {"id": 50, "name": "Loja Sol"}, "price": {"amount": 18.0, "currency": "BRL"}, "cut": 77, "url": "https://itad.example/ilha"},
                  "lowest": {"shop": {"id": 61, "name": "Steam"}, "price": {"amount": 17.0, "currency": "BRL"}, "cut": 78, "timestamp": "2026-03-01T17:00:00+00:00"}},
    "itad-torre3": {"current": None, "lowest": None},
}
CS_GAMES = {"900010": [{"gameID": "5001", "external": "Farol Distante"}], "900011": [{"gameID": "5002", "external": "Ilha dos Ventos"}],
            "Torre do Relógio 3": [{"gameID": "5003", "external": "Torre do Relogio 3"}, {"gameID": "5004", "external": "Torre do Relógio 3 Trilha"}]}
CS_PRICES = {"5001": {"info": {"title": "Farol Distante"}, "cheapestPriceEver": {"price": "7.49", "date": 1750000000},
                      "deals": [{"storeID": "1", "dealID": "farol1", "price": "14.99", "retailPrice": "14.99", "savings": "0.000000"}]},
             "5002": {"info": {"title": "Ilha dos Ventos"}, "cheapestPriceEver": {"price": "3.99", "date": 1740000000},
                      "deals": [{"storeID": "7", "dealID": "ilha7", "price": "3.99", "retailPrice": "19.99", "savings": "80.040020"},
                                {"storeID": "1", "dealID": "ilha1", "price": "4.99", "retailPrice": "19.99", "savings": "75.03"}]},
             "5003": {"info": {"title": "Torre do Relogio 3"}, "cheapestPriceEver": {"price": "29.99", "date": 1760000000}, "deals": []}}
CS_STORES = [{"storeID": "1", "storeName": "Steam"}, {"storeID": "7", "storeName": "GOG"}]


# A Epic e a GOG de mentira (o código colado, a biblioteca, os nomes e as horas)
EPIC_CODE = "e" + "0" * 30 + "1"
EPIC_PAGES = {
    "0": {"records": [{"namespace": "n-coral", "catalogItemId": "c-coral", "appName": "CoralApp", "sandboxName": "Live"},
                      {"namespace": "ue", "catalogItemId": "c-asset", "appName": "UmPacote"},
                      {"namespace": "n-coral", "catalogItemId": "c-coral-trajes", "appName": "CoralTrajes"}],
          "responseMetadata": {"nextCursor": "1"}},
    "1": {"records": [{"namespace": "n-farol", "catalogItemId": "c-farol", "appName": "FarolApp"}], "responseMetadata": {}},
}
EPIC_CATALOG = {
    "c-coral": {"id": "c-coral", "title": "Coral Runner", "categories": [{"path": "games"}]},
    "c-coral-trajes": {"id": "c-coral-trajes", "title": "Coral Runner: Trajes", "categories": [{"path": "addons"}], "mainGameItem": {"id": "c-coral"}},
    "c-farol": {"id": "c-farol", "title": "Farol Distante", "categories": [{"path": "games"}]},
}
GOG_CODE = "gogcodigo" + "0" * 20
GOG_PRODUCTS = {"1207000001": {"id": 1207000001, "title": "Ventos de Sal", "game_type": "game"},
                "1207000002": {"id": 1207000002, "title": "Ilha dos Ventos", "game_type": "game"},
                "1207000003": {"id": 1207000003, "title": "Ventos de Sal: Trilha", "game_type": "dlc"}}
GOG_HOURS = {"1207000001": {"time_sum": 125, "last_session_date": "2026-11-02T20:00:00+00:00"}}


# O Xbox e a Amazon de mentira
XBOX_CODE = "M.C500_BAY.2.U.falso0000000000000001"
XBOX_TITLES = [
    {"titleId": "1001", "name": "Coral Runner", "type": "Game", "titleHistory": {"lastTimePlayed": "2026-11-10T21:00:00.000Z"},
     "achievement": {"currentAchievements": 12, "totalAchievements": 40}},
    {"titleId": "1002", "name": "Filmes e TV", "type": "App", "titleHistory": {"lastTimePlayed": "2026-11-12T20:00:00.000Z"}},
    {"titleId": "1003", "name": "Lago Sereno", "type": "Game", "titleHistory": {"lastTimePlayed": "2026-09-01T10:00:00.000Z"},
     "achievement": {"currentAchievements": 0, "totalAchievements": 0}},
]
AMAZON_CODE = "amzcodigo" + "0" * 12
AMAZON_PAGES = {
    None: {"entitlements": [{"product": {"id": "amzn1.p.1", "title": "Ventos de Sal"}}, {"product": {"id": "amzn1.p.2"}}], "nextToken": "p2"},
    "p2": {"entitlements": [{"product": {"id": "amzn1.p.3", "title": "Torre do Relógio 3"}}, {"product": {"id": "amzn1.p.1", "title": "Ventos de Sal"}}],
           "nextToken": None},
}


# A EA e a Ubisoft de mentira (o e-mail e a senha inventados)
EA_TOKEN = "eaacesso" + "0" * 24
EA_PAGES = {
    None: {"next": "2", "items": [{"originOfferId": "o1", "product": {"name": "Rio de Pedra Edição", "gameSlug": "rio-de-pedra", "baseItem": {"title": "Rio de Pedra"}}}]},
    "2": {"next": None, "items": [{"originOfferId": "o2", "product": {"name": "Farol Distante", "gameSlug": "farol-distante", "baseItem": {}}},
                                  {"originOfferId": "o3", "product": {"name": "Sem número"}}]},
}
UBI_EMAIL = "ana@exemplo.invalid"
UBI_PASSWORD = "senha-de-teste-" + "x" * 6
UBI_CODE = "123456"


def _epic_promotions(today):
    """As promoções da Epic: Coral Runner e um jogo misterioso grátis agora; Farol Distante grátis na semana que vem."""
    ini, end = (today - timedelta(days=2)).strftime("%Y-%m-%dT16:00:00.000Z"), (today + timedelta(days=4)).strftime("%Y-%m-%dT16:00:00.000Z")
    nxt = (today + timedelta(days=4)).strftime("%Y-%m-%dT16:00:00.000Z"), (today + timedelta(days=11)).strftime("%Y-%m-%dT16:00:00.000Z")
    offer = lambda a, b, pct=0: [{"promotionalOffers": [{"startDate": a, "endDate": b, "discountSetting": {"discountType": "PERCENTAGE", "discountPercentage": pct}}]}]
    return {"data": {"Catalog": {"searchStore": {"elements": [
        {"id": "e-coral", "title": "Coral Runner", "productSlug": "coral-runner/home", "promotions": {"promotionalOffers": offer(ini, end), "upcomingPromotionalOffers": []}},
        {"id": "e-misterio", "title": "Jogo Misterioso", "productSlug": "", "urlSlug": "mysterygame-01", "catalogNs": {"mappings": []},
         "promotions": {"promotionalOffers": offer(ini, end), "upcomingPromotionalOffers": []}},
        {"id": "e-rio", "title": "Rio de Pedra", "catalogNs": {"mappings": [{"pageSlug": "rio-de-pedra", "pageType": "productHome"}]},
         "promotions": {"promotionalOffers": offer(ini, end, 50), "upcomingPromotionalOffers": []}},
        {"id": "e-farol", "title": "Farol Distante", "offerMappings": [{"pageSlug": "farol-distante", "pageType": "productHome"}],
         "promotions": {"promotionalOffers": [], "upcomingPromotionalOffers": offer(*nxt)}},
        {"id": "e-sem", "title": "Ventos de Sal", "promotions": None},
    ]}}}}


# A PlayStation de mentira (a conta, os jogos e os troféus inventados)
PSN_NPSSO = "npssofalso" + "0" * 54
PSN_TEXT = '{"npsso":"%s"}' % PSN_NPSSO
PSN_PLAYED = [
    {"titleId": "CUSA00001_00", "name": "Coral Runner\u2122", "category": "ps4_game", "playDuration": "PT10H30M5S", "lastPlayedDateTime": "2026-08-10T20:00:00Z", "concept": {"id": 501}},
    {"titleId": "PPSA00001_00", "name": "Coral Runner PS5", "category": "ps5_native_game", "playDuration": "P1DT2H", "lastPlayedDateTime": "2026-11-20T21:00:00Z", "concept": {"id": 501}},
    {"titleId": "PPSA00002_00", "name": "Farol Distante", "category": "ps5_native_game", "playDuration": "", "lastPlayedDateTime": "2026-10-01T10:00:00Z"},
    {"titleId": "", "name": "Sem número"}, "outra coisa",
]
PSN_BOUGHT = [{"conceptId": "501", "titleId": "PPSA00001_00", "name": "Coral Runner"}, {"conceptId": "502", "titleId": "CUSA00003_00", "name": "Lago Sereno (PS4 & PS5)"},
                 {"conceptId": None, "titleId": "PPSA00002_00", "name": "Farol Distante"}, {"conceptId": "503", "titleId": "PPSA00004_00", "name": "Ventos de Sal 2", "isPreOrder": True}] \
    + [{"conceptId": str(600 + i), "titleId": f"CUSA1{i:04d}_00", "name": f"Trilha {i}"} for i in range(22)]
PSN_SETS = [
    {"npCommunicationId": "NPWR001_00", "trophyTitleName": "Coral Runner", "trophyTitlePlatform": "PS4", "earnedTrophies": {"bronze": 3, "silver": 1, "gold": 0, "platinum": 0},
     "definedTrophies": {"bronze": 20, "silver": 8, "gold": 3, "platinum": 1}, "lastUpdatedDateTime": "2026-08-10T20:30:00Z"},
    {"npCommunicationId": "NPWR002_00", "trophyTitleName": "Coral Runner", "trophyTitlePlatform": "PS5", "earnedTrophies": {"bronze": 14, "silver": 2, "gold": 0, "platinum": 0},
     "definedTrophies": {"bronze": 20, "silver": 8, "gold": 3, "platinum": 1}, "lastUpdatedDateTime": "2026-11-20T21:30:00Z"},
    {"npCommunicationId": "NPWR003_00", "trophyTitleName": "Rio de Pedra Trophies", "trophyTitlePlatform": "PS3,PSVITA", "earnedTrophies": {"bronze": 5}, "definedTrophies": {"bronze": 10},
     "lastUpdatedDateTime": "2015-03-02T10:00:00Z"},
]
PSN_FROM_TITLE = {"CUSA00001_00": ["NPWR001_00"], "PPSA00001_00": ["NPWR002_00"], "PPSA00002_00": []}


class Fake:
    def __init__(self):
        self.calls = []
        self.failure = {}       # loja → status
        self.changed = set()    # lojas que respondem outra coisa
        self.private_item = False  # o perfil da Steam fechado
        self.today = datetime(2026, 11, 24, 10, tzinfo=timezone.utc)
        self.free_of_charge = None    # troca a lista do Grátis na Epic (os elementos)
        self.epic_return = self.gog_return = 1  # o refresh que vale agora (a Epic e a GOG dão um novo a cada volta)
        self.host_failure = {}  # Um endereço só que falha (host → status)
        self.changed_host = set()  # e um que responde outra coisa
        self.xbox_return = 1
        self.xbox_without_profile = False  # a conta da Microsoft sem perfil do Xbox
        self.amazon_registration = None   # o que o app mandou para registrar o aparelho
        self.ubi_2fa = False          # a conta Ubisoft com a verificação em 2 etapas
        self.ubi_games_changed = False  # os jogos da Ubisoft em outro formato
        self.ea_hours = None          # as horas da EA: "mudou" ou um status
        self.psn_return = 1
        self.psn_without_purchases = False  # a página dos comprados da PlayStation em outro formato

    def enable(self, teste):
        from integrations import game_stores
        for name, fake in (("ASK_FOR", self.ask_for), ("REDIRECT", self.redirect)):
            p = mock.patch.object(game_stores, name, fake)
            p.start()
            teste.addCleanup(p.stop)
        return self

    def called_stores(self):
        return {self.store(u) for _, u in self.calls}

    @staticmethod
    def store(url):
        h = urlparse(url).netloc
        h = {"api.steampowered.com": "steam", "api.isthereanydeal.com": "itad", "www.cheapshark.com": "cheapshark",
             "store-site-backend-static-ipv4.ak.epicgames.com": "epic_gratis"}.get(h, h)
        end = {"epicgames.com": "epic", "gog.com": "gog", "xboxlive.com": "xbox", "login.live.com": "xbox", "amazon.com": "amazon",
               "ea.com": "ea", "ubi.com": "ubisoft", "sony.com": "psn", "playstation.com": "psn"}
        return next((v for k, v in end.items() if h.endswith(k)), h)

    def ask_for(self, method, url, hdr, body, duration):
        self.calls.append((method, url))
        store, h = self.store(url), urlparse(url).netloc
        if h in self.host_failure:
            return self.host_failure[h], b"{}"
        if h in self.changed_host:
            return 200, b'{"outra": "coisa"}'
        if store in self.failure:
            return self.failure[store], b'{"erro": "falso"}'
        if store in self.changed:
            return 200, b'{"outra": "coisa"}' if store != "cheapshark" else b'"outra coisa"'
        r = getattr(self, "_" + store.replace(".", "_"), None)
        if not r:
            return 404, b""
        st, datum = r(method, urlparse(url), parse_qs(urlparse(url).query), self.body(body), hdr)
        return st, json.dumps(datum).encode("utf-8")

    def redirect(self, url, hdr, duration):
        """O entrar da PlayStation: com o npsso certo, o endereço do app do celular com o código."""
        self.calls.append(("GET", url))
        if refused := self.host_failure.get("ca.account.sony.com"):
            return refused, ""
        if hdr.get("Cookie") != f"npsso={PSN_NPSSO}":
            return 302, "com.scee.psxandroid.scecompcall://redirect?error=login_required&error_code=4165"
        return 302, "com.scee.psxandroid.scecompcall://redirect/?code=v3.psncodigo&cid=falso"

    @staticmethod
    def body(c):
        """O corpo do pedido: o JSON ou, no formulário (a Epic), o texto."""
        if not c:
            return None
        try:
            return json.loads(c)
        except ValueError:
            return c.decode("utf-8")

    # a Steam
    def _steam(self, method, u, q, body, hdr):
        p = u.path
        if "key" in q and q["key"][0] != STEAM_KEY:
            return 403, {}
        if p.startswith("/ISteamUser/ResolveVanityURL"):
            return 200, {"response": {"steamid": STEAMID, "success": 1} if q["vanityurl"][0] == VANITY else {"success": 42, "message": "No match"}}
        if p.startswith("/ISteamUser/GetPlayerSummaries"):
            return 200, {"response": {"players": [{"steamid": STEAMID, "personaname": "Ana"}]}}
        if p.startswith("/IPlayerService/GetOwnedGames"):
            if self.private_item:
                return 200, {"response": {}}
            return 200, {"response": {"game_count": len(STEAM_GAMES), "games": STEAM_GAMES}}
        if p.startswith("/ISteamUserStats/GetPlayerAchievements"):
            if q["appid"][0] == "900001":
                return 200, {"playerstats": {"success": True, "achievements": [{"apiname": f"a{i}", "achieved": 1 if i < 10 else 0} for i in range(40)]}}
            return 400, {"playerstats": {"error": "Requested app has no stats", "success": False}}
        if p.startswith("/IWishlistService/GetWishlist"):
            return 200, {"response": {"items": WISHES}}
        if p.startswith("/IStoreBrowseService/GetItems"):
            ids = [x["appid"] for x in json.loads(q["input_json"][0])["ids"]]
            return 200, {"response": {"store_items": [dict(STEAM_STORE[a], appid=a) for a in ids if a in STEAM_STORE]}}
        return 404, {}

    # o IsThereAnyDeal
    def _itad(self, method, u, q, body, hdr):
        if u.path.startswith("/lookup/id/"):
            return 200, {x: ITAD_IDS.get(x) for x in body}
        if u.path.startswith("/games/overview/v2"):
            if q.get("key", [""])[0] != ITAD_KEY:
                return 403, {}
            return 200, {"prices": [dict(ITAD_PRICES[x], id=x, urls={"game": f"https://isthereanydeal.com/game/{x}/"}) for x in body if x in ITAD_PRICES], "bundles": []}
        return 404, {}

    # a CheapShark
    def _cheapshark(self, method, u, q, body, hdr):
        if u.path.endswith("/stores"):
            return 200, CS_STORES
        if "steamAppID" in q:
            return 200, CS_GAMES.get(q["steamAppID"][0], [])
        if "title" in q:
            return 200, CS_GAMES.get(unquote(q["title"][0]), [])
        if "ids" in q:
            return 200, {g: CS_PRICES[g] for g in q["ids"][0].split(",") if g in CS_PRICES}
        return 404, {}

    # as promoções da Epic
    def _epic_gratis(self, method, u, q, body, hdr):
        r = _epic_promotions(self.today)
        if self.free_of_charge is not None:
            r["data"]["Catalog"]["searchStore"]["elements"] = self.free_of_charge
        return 200, r


    # a Epic: a sessão, a biblioteca (com um pacote da Unreal e um DLC, que ficam de fora), os nomes e as horas
    def _epic(self, method, u, q, body, hdr):
        h, p = u.netloc, u.path
        if h.startswith("account-public-service"):
            f = parse_qs(body if isinstance(body, str) else "")
            if f.get("grant_type") == ["authorization_code"] and f.get("code") != [EPIC_CODE]:
                return 400, {"errorCode": "errors.com.epicgames.account.oauth.authorization_code_not_found"}
            if f.get("grant_type") == ["refresh_token"] and f.get("refresh_token") != ["epic-renovar-" + str(self.epic_return)]:
                return 400, {"errorCode": "errors.com.epicgames.account.auth_token.invalid_refresh_token"}
            self.epic_return += 1
            return 200, {"access_token": "epic-acesso", "refresh_token": "epic-renovar-" + str(self.epic_return), "account_id": "conta-epic-1",
                         "displayName": "AnaJoga", "token_type": "bearer"}
        if hdr.get("Authorization") != "bearer epic-acesso":
            return 401, {}
        if "/bulk/items" in p:
            cid = q["id"][0]
            return 200, {cid: EPIC_CATALOG[cid]} if cid in EPIC_CATALOG else {}
        if p.endswith("/items"):
            page_no = q.get("cursor", ["0"])[0]
            return 200, EPIC_PAGES[page_no]
        if "/playtime/" in p:
            return 200, [{"accountId": "conta-epic-1", "artifactId": "CoralApp", "totalTime": 10800}, {"artifactId": "RioApp", "totalTime": 600}]
        return 404, {}

    # a GOG: a sessão (um refresh novo a cada volta), os jogos, os nomes e as horas
    def _gog(self, method, u, q, body, hdr):
        h, p = u.netloc, u.path
        if h == "auth.gog.com":
            if q.get("grant_type") == ["authorization_code"] and q.get("code") != [GOG_CODE]:
                return 400, {"error": "invalid_grant"}
            if q.get("grant_type") == ["refresh_token"] and q.get("refresh_token") != ["gog-renovar-" + str(self.gog_return)]:
                return 400, {"error": "invalid_grant"}
            self.gog_return += 1
            return 200, {"access_token": "gog-acesso", "refresh_token": "gog-renovar-" + str(self.gog_return), "user_id": "4800000001", "expires_in": 3600}
        if h == "api.gog.com":
            i = p.rsplit("/", 1)[1]
            return (200, GOG_PRODUCTS[i]) if i in GOG_PRODUCTS else (404, {})
        if hdr.get("Authorization") != "bearer gog-acesso":
            return 401, {}
        if p == "/userData.json":
            return 200, {"username": "ana_gog", "galaxyUserId": "4800000001"}
        if p == "/user/data/games":
            return 200, {"owned": [int(i) for i in GOG_PRODUCTS] + [1207000009]}
        if h == "gameplay.gog.com":
            i = p.split("/")[2]
            return (200, GOG_HOURS[i]) if i in GOG_HOURS else (404, {})
        return 404, {}

    # o Xbox: o token da Microsoft, o do Xbox Live, o histórico de jogos e os minutos
    def _xbox(self, method, u, q, body, hdr):
        h, _p = u.netloc, u.path
        if h == "login.live.com":
            f = parse_qs(body if isinstance(body, str) else "")
            ok = (f.get("grant_type") == ["authorization_code"] and f.get("code") == [XBOX_CODE]) or \
                 (f.get("grant_type") == ["refresh_token"] and f.get("refresh_token") == ["xbox-renovar-" + str(self.xbox_return)])
            if not ok:
                return 400, {"error": "invalid_grant"}
            self.xbox_return += 1
            return 200, {"access_token": "xbox-acesso", "refresh_token": "xbox-renovar-" + str(self.xbox_return), "expires_in": 3600}
        if h == "user.auth.xboxlive.com":
            ok = (body or {}).get("Properties", {}).get("RpsTicket") == "d=xbox-acesso"
            return (200, {"Token": "xbl-usuario"}) if ok else (401, {})
        if h == "xsts.auth.xboxlive.com":
            if self.xbox_without_profile:
                return 401, {"XErr": 2148916233}
            return 200, {"Token": "xsts-tok", "DisplayClaims": {"xui": [{"uhs": "777", "xid": "2535400000000001", "gtg": "AnaJogaXbox"}]}}
        if hdr.get("Authorization") != "XBL3.0 x=777;xsts-tok":
            return 401, {}
        if h == "titlehub.xboxlive.com":
            return 200, {"xuid": "2535400000000001", "titles": XBOX_TITLES}
        if h == "userstats.xboxlive.com":
            ids = [s["titleid"] for s in body["stats"]]
            return 200, {"statlistscollection": [{"stats": [{"titleid": "1001", "value": "300"}] if "1001" in ids else []}]}
        return 404, {}

    # a PlayStation: a sessão renovada, os jogados e os troféus em páginas de 2, os comprados em páginas de 24
    def _psn(self, method, u, q, body, hdr):
        p = u.path
        if p.endswith("/oauth/token"):
            f = parse_qs(body if isinstance(body, str) else "")
            ok = f.get("code") == ["v3.psncodigo"] or (f.get("grant_type") == ["refresh_token"] and f.get("refresh_token") == ["psn-renovar-" + str(self.psn_return)])
            if not ok or not hdr.get("Authorization", "").startswith("Basic "):
                return 400, {"error": "invalid_grant"}
            self.psn_return += 1
            return 200, {"access_token": "psn-acesso", "refresh_token": "psn-renovar-" + str(self.psn_return), "expires_in": 3600}
        if hdr.get("Authorization") != "Bearer psn-acesso":
            return 401, {}
        if p.endswith("/users/me/trophySummary"):
            return 200, {"accountId": "1000000000000000001"}
        if p.endswith("/users/1000000000000000001/profiles"):
            return 200, {"onlineId": "AnaJogaPSN"}
        for route, field, everything in (("/gamelist/v2/users/me/titles", "titles", PSN_PLAYED), ("/trophy/v1/users/me/trophyTitles", "trophyTitles", PSN_SETS)):
            if p.endswith(route):
                ini = int(q["offset"][0])
                return 200, {field: everything[ini:ini + 2], "totalItemCount": len(everything)}
        if p.endswith("/users/me/titles/trophyTitles"):
            return 200, {"titles": [{"npTitleId": t, "trophyTitles": [{"npCommunicationId": n} for n in PSN_FROM_TITLE.get(t, [])]} for t in q["npTitleIds"][0].split(",")]}
        if p.endswith("/graphql/v1/op") and hdr.get("apollo-require-preflight") == "true":
            if self.psn_without_purchases:
                return 200, {"errors": [{"message": "PersistedQueryNotFound"}], "data": None}
            ini = json.loads(q["variables"][0])["start"]
            return 200, {"data": {"purchasedTitlesRetrieve": {"games": PSN_BOUGHT[ini:ini + 24]}}}
        return 404, {}

    # a Amazon Games: o aparelho registrado (com o PKCE), o token renovado e a biblioteca em páginas
    def _amazon(self, method, u, q, body, hdr):
        h, p = u.netloc, u.path
        if p == "/auth/register":
            a = body["auth_data"]
            if a["authorization_code"] != AMAZON_CODE or not a.get("code_verifier"):
                return 400, {"response": {"error": {"code": "InvalidValue"}}}
            self.amazon_registration = body
            return 200, {"response": {"success": {"tokens": {"bearer": {"access_token": "amz-acesso", "refresh_token": "amz-renovar" + "0" * 8}},
                                                  "extensions": {"customer_info": {"given_name": "Ana"}}}}}
        if p == "/auth/token":
            if body.get("source_token") != "amz-renovar" + "0" * 8:
                return 400, {"error": "invalid_grant"}
            return 200, {"access_token": "amz-acesso", "expires_in": 3600}
        if h == "gaming.amazon.com":
            if hdr.get("x-amzn-token") != "amz-acesso":
                return 401, {}
            return 200, AMAZON_PAGES[body.get("nextToken")]
        return 404, {}

    # a EA: o GraphQL do app da EA
    def _ea(self, method, u, q, body, hdr):
        if hdr.get("Authorization") != "Bearer " + EA_TOKEN:
            return 200, {"errors": [{"message": "Unauthorized: invalid token"}]}
        qq = body["query"]
        if "player" in qq:
            return 200, {"data": {"me": {"player": {"displayName": "AnaEA"}}}}
        if "ownedGameProducts" in qq:
            return 200, {"data": {"me": {"ownedGameProducts": EA_PAGES[body["variables"].get("n")]}}}
        if "recentGames" in qq:
            if self.ea_hours == "mudou":
                return 200, {"errors": [{"message": "Cannot query field recentGames"}]}
            if self.ea_hours:
                return self.ea_hours, {}
            return 200, {"data": {"me": {"recentGames": {"items": [{"gameSlug": "rio-de-pedra", "lastSessionEndDate": "2026-10-05T19:00:00Z",
                                                                    "totalPlayTimeSeconds": 7200}]}}}}
        return 200, {"errors": [{"message": "Cannot query field"}]}

    # a Ubisoft: o e-mail e a senha (ou o código de 2 etapas), o «lembrar de mim» e os jogos
    def _ubisoft(self, method, u, q, body, hdr):
        a = hdr.get("Authorization", "")
        if u.path == "/v3/profiles/sessions":
            session_ = {"ticket": "ubi-ticket", "sessionId": "s-1", "userId": "u-1", "nameOnPlatform": "AnaUbi", "rememberMeTicket": "ubi-lembrar-1"}
            if a == "Basic " + base64.b64encode(f"{UBI_EMAIL}:{UBI_PASSWORD}".encode()).decode():
                return 200, ({"ticket": None, "twoFactorAuthenticationTicket": "t2fa-1"} if self.ubi_2fa else session_)
            if a == "ubi_2fa_v1 t=t2fa-1":
                return (200, session_) if hdr.get("Ubi-2FACode") == UBI_CODE else (400, {"errorCode": 1})
            if a == "rm_v1 t=ubi-lembrar-1":
                return 200, session_
            return 401, {"errorCode": 1}
        if a != "Ubi_v1 t=ubi-ticket":
            return 401, {}
        if self.ubi_games_changed:
            return 200, {"data": {"viewer": {"ownedGames": None}}}
        return 200, {"data": {"viewer": {"id": "u-1", "ownedGames": {"totalCount": 2, "nodes": [{"id": "g1", "spaceId": "s1", "name": "Coral Runner"},
                                                                                                 {"id": "g2", "spaceId": "s2", "name": "Cidade de Vidro"}]}}}}
