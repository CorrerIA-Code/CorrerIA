"""As bibliotecas de jogos das lojas. Só lê: nunca compra, muda ou instala nada. Cada loja devolve os jogos no mesmo formato: {"id", "nome",
"min" (os minutos jogados), "ult" (o dia em que jogou por último), "conq" (as conquistas: [feitas, total]), "appid" (o número da Steam,
quando a loja sabe)}.

A senha nunca fica: onde dá, a pessoa entra na página da própria loja e cola de volta o código ou o endereço final; daqui só sai a sessão
(a chave de renovar), guardada em /data (600). O acesso que não é oficial pode quebrar: a loja que muda responde «mudou», e o resto
continua. Os códigos dos aplicativos das lojas vêm da tabela store-codes (tables.store), nunca daqui. Todo pedido passa por PEDIR (os testes trocam por uma loja de
mentira)."""
import contextlib
import base64
import hashlib
import http.client
import json
import re
import secrets
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

from data import tables
from integrations import steam_prices, store_codes
from shared import api_versions, home_country, internet, key_domains

UA = "OdisseIA (Home Assistant)"
TIME = 25
NAMES = {"steam": "Steam", "epic": "Epic", "gog": "GOG", "xbox": "Xbox", "amazon": "Amazon Games", "ea": "EA", "ubisoft": "Ubisoft", "battlenet": "Battle.net", "psn": "PlayStation", "itad": "IsThereAnyDeal", "cheapshark": "CheapShark", "epic_gratis": "Epic Games"}
# o artigo de cada uma («A Steam mudou o acesso»)
ARTICLE = {"steam": "A Steam", "epic": "A Epic", "gog": "A GOG", "xbox": "O Xbox", "amazon": "A Amazon", "ea": "A EA", "ubisoft": "A Ubisoft", "battlenet": "A Battle.net", "psn": "A PlayStation", "itad": "O IsThereAnyDeal", "cheapshark": "A CheapShark", "epic_gratis": "A Epic"}


class StoreError(Exception):
    """tipo: sessao (entrar de novo), mudou (a loja mudou o acesso), dados (o que foi posto não vale), privado (o perfil
    fechado), rede (a loja não respondeu; tenta de novo depois)."""

    def __init__(self, msg, kind="rede"):
        super().__init__(msg)
        self.kind = kind


def changed(store):
    return StoreError(f"{ARTICLE.get(store, 'A loja')} mudou o acesso. O resto continua funcionando.", "mudou")


def session(store):
    if store == "steam":
        return StoreError("A chave da Steam não vale mais. Ponha de novo.", "sessao")
    return StoreError(f"A sessão {'do' if ARTICLE.get(store, 'A').startswith('O') else 'da'} {NAMES.get(store, store)} acabou. Entre de novo.", "sessao")


def _urllib(service, method, url, hdr, body, duration):
    req = urllib.request.Request(url, data=body, method=method, headers=hdr)
    try:
        with key_domains.open_with_key(service, req, duration) if service else urllib.request.urlopen(req, timeout=duration) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


ASK_FOR = None  # os testes trocam o pedido por um (method, url, hdr, body, duration)
# o nome de cada loja na lista dos domínios que recebem uma chave; a CheapShark não pede nenhuma
OWNER = {**{store: store for store in ("steam", "epic", "gog", "xbox", "amazon", "ea", "ubisoft", "itad")}, "psn": "playstation"}


def _urllib_detour(url, hdr, duration):
    """(o status, o endereço para onde a página manda) de um GET, sem ir até lá."""
    try:
        with urllib.request.build_opener(internet.NoRedirect).open(urllib.request.Request(url, headers=hdr), timeout=duration) as r:
            return r.status, ""
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Location") or ""


REDIRECT = _urllib_detour  # A PlayStation (os testes trocam, como o PEDIR)


def ask_for(store, method, url, hdr=None, body=None, session_at=(401, 403), raw=False):
    """O JSON da resposta. session_at: os status que dizem que a sessão (ou a chave) não vale mais. Fora do esperado, a loja
    mudou o acesso; sem resposta, 429 ou 5xx, tente depois."""
    hdr = dict({"User-Agent": UA, "Accept": "application/json"}, **(hdr or {}))
    if isinstance(body, (dict, list)):
        body = json.dumps(body).encode("utf-8")
        hdr.setdefault("Content-Type", "application/json")
    elif isinstance(body, str):
        body = body.encode("utf-8")
    service = OWNER.get(store)
    try:
        if service:
            key_domains.to(service, url)
        st, b = ASK_FOR(method, url, hdr, body, TIME) if ASK_FOR else _urllib(service, method, url, hdr, body, TIME)
    except (urllib.error.URLError, http.client.HTTPException, TimeoutError, OSError, ValueError):
        raise StoreError(f"{ARTICLE.get(store, 'A loja')} não respondeu. Tente mais tarde.", "rede") from None
    if st in session_at:
        raise session(store)
    if st == 429:
        raise StoreError(f"{ARTICLE.get(store, 'A loja')} pediu para esperar. Tente mais tarde.", "rede")
    if st >= 500:
        raise StoreError(f"{ARTICLE.get(store, 'A loja')} não respondeu. Tente mais tarde.", "rede")
    if not 200 <= st < 300:
        raise changed(store)
    if raw:
        return b
    try:
        return json.loads(b.decode("utf-8")) if b else {}
    except ValueError:
        raise changed(store) from None


def dic(v, store):
    if not isinstance(v, dict):
        raise changed(store)
    return v


def _int(v):
    try:
        return int(v) if v is not None and not isinstance(v, bool) else None
    except (TypeError, ValueError):
        return None


def unix_day(v):
    """O dia (AAAA-MM-DD, UTC) de um tempo unix; "" sem ele."""
    n = _int(v)
    return datetime.fromtimestamp(n, timezone.utc).strftime("%Y-%m-%d") if n and n > 0 else ""


def iso_day(v):
    """O dia de uma data ISO (2026-12-03T21:10:00Z); "" se não for uma."""
    s = str(v or "")
    return s[:10] if re.match(r"^\d{4}-\d{2}-\d{2}", s) else ""


def game(id_, name, minutes_count=None, last="", conq=None, appid=None):
    name = " ".join(re.sub("[\u2122\u00ae\u00a9]", " ", str(name or "")).split())[:160]  # sem o ™, o ® e o ©
    return {"id": str(id_)[:80], "nome": name, "min": minutes_count if isinstance(minutes_count, int) and minutes_count >= 0 else None, "ult": last or "",
            "conq": conq if isinstance(conq, list) and len(conq) == 2 else None, "appid": appid}


def end(secret):
    """O fim que a tela pode ver (••••1234); nunca o resto."""
    s = str(secret or "")
    return "••••" + s[-4:] if len(s) >= 8 else ("••••" if s else "")


def with_session(s, read, cache):
    """O resto da volta depois de renovar a sessão. Se falhar, a sessão renovada vai junto no erro: a loja que troca
    o refresh a cada volta (a Epic, a GOG) não perde a sessão por causa de um pedaço que não respondeu."""
    try:
        return read(s, cache)
    except StoreError as e:
        e.new_session = s
        raise


def url_code(text, key="code"):
    """O código colado sozinho ou o do endereço final (…?code=…)."""
    t = str(text or "").strip()
    if "=" in t or t.startswith("http"):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(t).query)
        return (q.get(key) or [""])[0].strip()
    return t


# ---------------------------------------------------------------- Steam (a chave grátis da Steam Web API)

STEAM_KEY_RE = re.compile(r"^[0-9A-Fa-f]{32}$")
STEAM_ID_RE = re.compile(r"^7656119\d{10}$")
STEAM_URL_RE = re.compile(r"steamcommunity\.com/(profiles|id)/([^/?#\s]+)", re.I)
VANITY_RE = re.compile(r"^[A-Za-z0-9_-]{2,32}$")
CONQ_PER_TIME = 20  # as conquistas: um pedido por jogo, só os jogados por último


def steam_profile(text):
    """("id", steamid) ou ("vanity", nome) pelo que foi colado: o número, o endereço do perfil ou o nome do endereço."""
    t = str(text or "").strip()
    m = STEAM_URL_RE.search(t)
    if m:
        t = urllib.parse.unquote(m.group(2))
        if m.group(1).lower() == "profiles":
            if STEAM_ID_RE.match(t):
                return "id", t
            raise StoreError("Esse endereço não é de um perfil da Steam.", "dados")
    if STEAM_ID_RE.match(t):
        return "id", t
    if VANITY_RE.match(t):
        return "vanity", t
    raise StoreError("Cole o endereço do seu perfil da Steam ou o número do perfil, que começa com 7656119.", "dados")


def steam_resolve(key, text):
    """O SteamID de 17 números (o nome do endereço vira o número pela ResolveVanityURL)."""
    kind, v = steam_profile(text)
    if kind == "id":
        return v
    r = dic(ask_for("steam", "GET", f"{tables.address('steam')}/ISteamUser/ResolveVanityURL/{api_versions.version('steam_vanity')}/?" + urllib.parse.urlencode({"key": key, "vanityurl": v})), "steam")
    r = dic(r.get("response"), "steam")
    if r.get("success") == 1 and STEAM_ID_RE.match(str(r.get("steamid") or "")):
        return str(r["steamid"])
    raise StoreError("Não achei esse perfil na Steam. Confira o endereço.", "dados")


def steam_games(key, steamid):
    """A biblioteca: o nome, os minutos e o dia em que jogou por último (o perfil fechado não mostra)."""
    q = urllib.parse.urlencode({"key": key, "steamid": steamid, "include_appinfo": 1, "include_played_free_games": 1, "format": "json"})
    r = dic(dic(ask_for("steam", "GET", f"{tables.address('steam')}/IPlayerService/GetOwnedGames/{api_versions.version('steam_owned_games')}/?{q}"), "steam").get("response"), "steam")
    if "games" not in r:
        if r.get("game_count") == 0:
            return []
        raise StoreError("O perfil da Steam está fechado: em Privacidade, deixe os Detalhes do jogo como Público.", "privado")
    if not isinstance(r["games"], list):
        raise changed("steam")
    out = []
    for g in r["games"]:
        appid = _int((g or {}).get("appid")) if isinstance(g, dict) else None
        if appid and g.get("name"):
            out.append(game(f"steam:{appid}", g["name"], _int(g.get("playtime_forever")), unix_day(g.get("rtime_last_played")), None, appid))
    return out


def steam_achievements(key, steamid, appid):
    """[feitas, total] de um jogo; None sem conquistas (ou sem as estatísticas)."""
    q = urllib.parse.urlencode({"key": key, "steamid": steamid, "appid": appid})
    try:
        r = ask_for("steam", "GET", f"{tables.address('steam')}/ISteamUserStats/GetPlayerAchievements/{api_versions.version('steam_achievements')}/?{q}", session_at=(401,))
    except StoreError as e:
        if e.kind == "mudou":  # o jogo sem estatísticas responde 400
            return None
        raise
    ps = dic(r, "steam").get("playerstats") or {}
    item_list = ps.get("achievements") if isinstance(ps, dict) else None
    if not isinstance(item_list, list) or not item_list:
        return None
    return [sum(1 for a in item_list if isinstance(a, dict) and a.get("achieved") == 1), len(item_list)]


def steam_items(appids):
    """Os nomes e o preço de agora na Steam, na moeda do país da casa, pela IStoreBrowseService (sem a chave)."""
    out = {}
    for i in range(0, len(appids), 50):
        chunk = appids[i:i + 50]
        input_data = {"ids": [{"appid": a} for a in chunk], "context": {"language": "brazilian", "country_code": home_country.code()},
                   "data_request": {"include_basic_info": False}}
        r = dic(ask_for("steam", "GET", f"{tables.address('steam')}/IStoreBrowseService/GetItems/{api_versions.version('steam_store_items')}/?" + urllib.parse.urlencode({"input_json": json.dumps(input_data)})), "steam")
        for it in (dic(r.get("response") or {}, "steam").get("store_items") or []):
            if not isinstance(it, dict) or not _int(it.get("appid")):
                continue
            out[int(it["appid"])] = {"nome": str(it.get("name") or ""), "preco": steam_prices.price(it.get("best_purchase_option")), "gratis": it.get("is_free") is True}
    return out


def steam_wishlist(steamid):
    """A lista de desejos (sem a chave; a fechada volta vazia), com o nome e o preço da Steam."""
    r = dic(ask_for("steam", "GET", f"{tables.address('steam')}/IWishlistService/GetWishlist/{api_versions.version('steam_wishlist')}/?" + urllib.parse.urlencode({"steamid": steamid})), "steam")
    items = dic(r.get("response") or {}, "steam").get("items") or []
    appids = [int(x["appid"]) for x in items if isinstance(x, dict) and _int(x.get("appid"))]
    info = steam_items(appids) if appids else {}
    out = []
    for a in appids:
        i = info.get(a) or {}
        if i.get("nome"):
            out.append({"id": f"steam:{a}", "appid": a, "nome": " ".join(i["nome"].split())[:160], "preco": i.get("preco"), "gratis": i.get("gratis", False)})
    return out


def steam_sync(session_, cache):
    """A biblioteca, as conquistas (dos jogados por último que mudaram, até 20 por vez; as outras ficam do cache) e a lista
    de desejos. Devolve (jogos, desejos, sessao, cache)."""
    key, sid = session_["chave"], session_["steamid"]
    games = steam_games(key, sid)
    conq = cache.get("conq") if isinstance(cache.get("conq"), dict) else {}
    missing = sorted((j for j in games if j["min"] and conq.get(j["id"], {}).get("ult") != j["ult"]), key=lambda j: j["ult"], reverse=True)
    for j in missing[:CONQ_PER_TIME]:
        conq[j["id"]] = {"ult": j["ult"], "v": steam_achievements(key, sid, j["appid"])}
    for j in games:
        j["conq"] = (conq.get(j["id"]) or {}).get("v")
    wishes = steam_wishlist(sid)
    ids = {j["id"] for j in games}
    return games, wishes, session_, {"conq": {k: v for k, v in conq.items() if k in ids}}


def steam_connect(fields):
    """A chave e o perfil: confere os dois (uma volta na biblioteca) e devolve a sessão."""
    key = "".join(str(fields.get("chave") or "").split())
    if not STEAM_KEY_RE.match(key):
        raise StoreError("A chave da Steam Web API tem 32 letras e números. Copie de novo.", "dados")
    sid = steam_resolve(key, fields.get("perfil"))
    steam_games(key, sid)
    r = ask_for("steam", "GET", f"{tables.address('steam')}/ISteamUser/GetPlayerSummaries/{api_versions.version('steam_players')}/?" + urllib.parse.urlencode({"key": key, "steamids": sid}))
    ps = dic(dic(r, "steam").get("response") or {}, "steam").get("players") or [{}]
    name = str((ps[0] if isinstance(ps[0], dict) else {}).get("personaname") or "")[:60]
    return {"chave": key, "steamid": sid, "conta": name or sid, "fim": end(key)}


# ---------------------------------------------------------------- o registro das lojas


# ---------------------------------------------------------------- a Epic: entrar no site da Epic e colar o código

# entra como o launcher da Epic, o cliente público que os launchers abertos usam; só a sessão da pessoa fica guardada
EPIC_TOKEN = "https://account-public-service-prod03.ol.epicgames.com/account/api/oauth/token"
EPIC_LIBRARY = "https://library-service.live.use1a.on.epicgames.com/library/api/public"
EPIC_CAT = "https://catalog-public-service-prod06.ol.epicgames.com/catalog/api/shared/namespace"
EPIC_CODE_RE = re.compile(r'"authorizationCode"\s*:\s*"([0-9a-fA-F]{32})"')
TITLES_PER_TIME = 60   # os nomes novos por volta (os outros na próxima)
PAGES_STOP = 500     # só contra uma loja que devolvesse a mesma página para sempre: na Epic, 50 mil jogos


def epic_sign_in():
    back = "https://www.epicgames.com/id/api/redirect?" + urllib.parse.urlencode({"clientId": tables.store("epic")["cliente"], "responseType": "code"})
    return "https://www.epicgames.com/id/login?" + urllib.parse.urlencode({"redirectUrl": back}), None


def epic_code(text):
    """O código do que foi colado: o texto todo da página (com o authorizationCode) ou só o código."""
    t = str(text or "").strip()
    m = EPIC_CODE_RE.search(t)
    if m:
        return m.group(1)
    t = t.strip('"')
    if re.fullmatch(r"[0-9a-fA-F]{32}", t):
        return t
    raise StoreError("Cole o texto inteiro que a página da Epic mostrou.", "dados")


def epic_token(form):
    codes = tables.store("epic")
    basic = base64.b64encode(f"{codes['cliente']}:{codes['segredo']}".encode()).decode()
    r = dic(ask_for("epic", "POST", EPIC_TOKEN, {"Authorization": "basic " + basic, "Content-Type": "application/x-www-form-urlencoded"},
                  urllib.parse.urlencode(dict(form, token_type="eg1")), session_at=(400, 401)), "epic")
    if not r.get("access_token") or not r.get("refresh_token") or not r.get("account_id"):
        raise changed("epic")
    return {"acesso": str(r["access_token"]), "renovar": str(r["refresh_token"]), "conta_id": str(r["account_id"]),
            "conta": str(r.get("displayName") or "")[:60], "fim": end(str(r["refresh_token"]))}


def epic_connect(fields):
    code = epic_code(fields.get("codigo"))
    try:
        s = epic_token({"grant_type": "authorization_code", "code": code})
    except StoreError as e:
        if e.kind == "sessao":
            raise StoreError("Esse código da Epic não vale mais: ele dura poucos minutos. Entre de novo e cole o texto novo.", "dados") from None
        raise
    s["conta"] = s["conta"] or "Epic"
    return s


def _bearer(s, key="acesso"):
    return {"Authorization": "bearer " + s[key]}


def epic_sync(session_, cache):
    """A biblioteca da Epic (sem os pacotes da Unreal e sem os DLCs) e as horas. A sessão é renovada a cada volta."""
    s = dict(session_, **{k: v for k, v in epic_token({"grant_type": "refresh_token", "refresh_token": session_["renovar"]}).items() if v})
    return with_session(s, _epic_read, cache)


def _epic_read(s, cache):
    items, cursor = [], None
    for _ in range(PAGES_STOP):
        q = {"includeMetadata": "true", **({"cursor": cursor} if cursor else {})}
        r = dic(ask_for("epic", "GET", f"{EPIC_LIBRARY}/items?" + urllib.parse.urlencode(q), _bearer(s)), "epic")
        recs = r.get("records")
        if not isinstance(recs, list):
            raise changed("epic")
        items += [x for x in recs if isinstance(x, dict) and x.get("catalogItemId") and x.get("namespace") and x.get("namespace") != "ue"]
        cursor = (r.get("responseMetadata") or {}).get("nextCursor") if isinstance(r.get("responseMetadata"), dict) else None
        if not cursor:
            break
    names = dict(cache.get("titulos") or {})
    new_ones = 0
    for x in items:
        cid = str(x["catalogItemId"])
        if cid in names or new_ones >= TITLES_PER_TIME:
            continue
        new_ones += 1
        q = urllib.parse.urlencode({"id": cid, "includeDLCDetails": "true", "includeMainGameDetails": "true", "country": home_country.code(), "locale": "pt-BR"})
        r = dic(ask_for("epic", "GET", f"{EPIC_CAT}/{urllib.parse.quote(str(x['namespace']))}/bulk/items?{q}", _bearer(s)), "epic")
        it = r.get(cid) if isinstance(r.get(cid), dict) else {}
        cats = {str((c or {}).get("path") or "") for c in it.get("categories") or [] if isinstance(c, dict)}
        dlc = bool(it.get("mainGameItem")) or "addons" in cats or any(c.startswith("addons/") for c in cats)
        names[cid] = "" if dlc else str(it.get("title") or "")
    hour_list = {}
    r = ask_for("epic", "GET", f"{EPIC_LIBRARY}/playtime/account/{urllib.parse.quote(s['conta_id'])}/all", _bearer(s))
    for p in r if isinstance(r, list) else []:
        if isinstance(p, dict) and p.get("artifactId") and _int(p.get("totalTime")) is not None:
            hour_list[str(p["artifactId"])] = hour_list.get(str(p["artifactId"]), 0) + _int(p["totalTime"]) // 60
    games, seen_items = [], set()
    for x in items:
        cid = str(x["catalogItemId"])
        if names.get(cid) and cid not in seen_items:
            seen_items.add(cid)
            games.append(game(f"epic:{cid}", names[cid], hour_list.get(str(x.get("appName") or "")), ""))
    return games, [], s, {"titulos": names, "faltam": len({str(x["catalogItemId"]) for x in items} - set(names))}


# ---------------------------------------------------------------- a GOG: entrar no site da GOG e colar o endereço final

GOG_RETURN = "https://embed.gog.com/on_login_success?origin=client"
GOG_EMBED = "https://embed.gog.com"
HOURS_PER_RUN = 20     # as horas de até 20 jogos da GOG por volta (os mais antigos primeiro)


def gog_sign_in():
    return "https://auth.gog.com/auth?" + urllib.parse.urlencode({"client_id": tables.store("gog")["cliente"], "redirect_uri": GOG_RETURN,
                                                                  "response_type": "code", "layout": "galaxy"}), None


def gog_token(q):
    codes = tables.store("gog")  # o do GOG Galaxy (público)
    r = dic(ask_for("gog", "GET", "https://auth.gog.com/token?" + urllib.parse.urlencode(dict(q, client_id=codes["cliente"], client_secret=codes["segredo"])),
                  session_at=(400, 401)), "gog")
    if not r.get("access_token") or not r.get("refresh_token"):
        raise changed("gog")
    return {"acesso": str(r["access_token"]), "renovar": str(r["refresh_token"]), "conta_id": str(r.get("user_id") or ""),
            "fim": end(str(r["refresh_token"]))}


def gog_connect(fields):
    t = str(fields.get("codigo") or "").strip()
    if "on_login_success" not in t and not re.fullmatch(r"[\w\-]{20,}", t):
        raise StoreError("Cole o endereço da página em branco do fim, que começa com embed.gog.com/on_login_success.", "dados")
    code = url_code(t)
    if not code:
        raise StoreError("Esse endereço não tem o código. Entre de novo e copie o endereço do fim.", "dados")
    try:
        s = gog_token({"grant_type": "authorization_code", "code": code, "redirect_uri": GOG_RETURN})
    except StoreError as e:
        if e.kind == "sessao":
            raise StoreError("Esse código da GOG não vale mais. Entre de novo e cole o endereço novo.", "dados") from None
        raise
    u = dic(ask_for("gog", "GET", f"{GOG_EMBED}/userData.json", _bearer(s)), "gog")
    s["conta"] = str(u.get("username") or "")[:60] or "GOG"
    s["conta_id"] = s["conta_id"] or str(u.get("galaxyUserId") or u.get("userId") or "")
    return s


def gog_sync(session_, cache):
    """A biblioteca da GOG (só os jogos, sem DLC nem pacote) e as horas de até 20 por volta. A sessão renova a cada volta."""
    s = dict(session_, **gog_token({"grant_type": "refresh_token", "refresh_token": session_["renovar"]}))
    return with_session(s, _gog_read, cache)


def _gog_read(s, cache):
    r = dic(ask_for("gog", "GET", f"{GOG_EMBED}/user/data/games", _bearer(s)), "gog")
    if not isinstance(r.get("owned"), list):
        raise changed("gog")
    ids = [str(i) for i in r["owned"] if _int(i)]
    names, hour_list = dict(cache.get("titulos") or {}), dict(cache.get("horas") or {})
    new_ones = 0
    for i in ids:
        if i in names or new_ones >= TITLES_PER_TIME:
            continue
        new_ones += 1
        try:
            p = dic(ask_for("gog", "GET", f"https://api.gog.com/products/{i}", session_at=()), "gog")
        except StoreError as e:
            if e.kind != "mudou":
                raise
            p = {}  # o produto que a GOG tirou do catálogo responde 404
        names[i] = str(p.get("title") or "") if p.get("game_type") in (None, "game") else ""
    which_ones = sorted((i for i in ids if names.get(i)), key=lambda i: (hour_list.get(i) or {}).get("em", ""))[:HOURS_PER_RUN]
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    for i in which_ones:
        try:
            h = dic(ask_for("gog", "GET", f"https://gameplay.gog.com/games/{i}/users/{urllib.parse.quote(s['conta_id'])}/sessions", _bearer(s), session_at=(401,)), "gog")
        except StoreError as e:
            if e.kind != "mudou":
                raise
            h = {}  # o jogo que nunca foi aberto pelo Galaxy não tem as sessões
        hour_list[i] = {"min": _int(h.get("time_sum")), "ult": iso_day(h.get("last_session_date")), "em": today}
    games = [game(f"gog:{i}", names[i], (hour_list.get(i) or {}).get("min"), (hour_list.get(i) or {}).get("ult") or "") for i in ids if names.get(i)]
    return games, [], s, {"titulos": names, "horas": {i: v for i, v in hour_list.items() if i in names}, "faltam": len(set(ids) - set(names))}


# ---------------------------------------------------------------- o Xbox: entrar na conta da Microsoft e colar o endereço final

# entra com o cliente público que o Playnite usa para o Xbox (só leitura do perfil); só a sessão da pessoa fica guardada
XBOX_SCOPE = "Xboxlive.signin Xboxlive.offline_access"
XBOX_RETURN = "https://login.live.com/oauth20_desktop.srf"


def xbox_sign_in():
    return "https://login.live.com/oauth20_authorize.srf?" + urllib.parse.urlencode(
        {"client_id": tables.store("xbox")["cliente"], "response_type": "code", "approval_prompt": "auto", "scope": XBOX_SCOPE, "redirect_uri": XBOX_RETURN}), None


def xbox_ms(form):
    """O token da conta da Microsoft (o código colado ou o refresh guardado). 400 e 401: o código ou a sessão não vale mais."""
    r = dic(ask_for("xbox", "POST", "https://login.live.com/oauth20_token.srf", {"Content-Type": "application/x-www-form-urlencoded"},
                  urllib.parse.urlencode(dict(form, client_id=tables.store("xbox")["cliente"], scope=XBOX_SCOPE, redirect_uri=XBOX_RETURN)),
                  session_at=(400, 401)), "xbox")
    if not r.get("access_token") or not r.get("refresh_token"):
        raise changed("xbox")
    return str(r["access_token"]), str(r["refresh_token"])


def xbox_xsts(access):
    """O token do Xbox Live (o do usuário e depois o XSTS): (uhs, xsts, xuid, gamertag)."""
    hdr = {"x-xbl-contract-version": "1"}
    u = dic(ask_for("xbox", "POST", "https://user.auth.xboxlive.com/user/authenticate", hdr,
                  {"RelyingParty": "http://auth.xboxlive.com", "TokenType": "JWT",
                   "Properties": {"AuthMethod": "RPS", "SiteName": "user.auth.xboxlive.com", "RpsTicket": "d=" + access}}), "xbox")
    if not u.get("Token"):
        raise changed("xbox")
    try:
        x = dic(ask_for("xbox", "POST", "https://xsts.auth.xboxlive.com/xsts/authorize", hdr,
                      {"RelyingParty": "http://xboxlive.com", "TokenType": "JWT", "Properties": {"UserTokens": [u["Token"]], "SandboxId": "RETAIL"}},
                      session_at=(401, 403)), "xbox")
    except StoreError as e:
        if e.kind == "sessao":  # o 401 do XSTS (o XErr): a conta sem perfil do Xbox (ou de criança, sem permissão)
            raise StoreError("Essa conta da Microsoft não tem um perfil do Xbox que dê para ler.", "dados") from None
        raise
    xui = ((x.get("DisplayClaims") or {}).get("xui") or [{}]) if isinstance(x.get("DisplayClaims"), dict) else [{}]
    c = xui[0] if xui and isinstance(xui[0], dict) else {}
    if not x.get("Token") or not c.get("uhs") or not c.get("xid"):
        raise changed("xbox")
    return str(c["uhs"]), str(x["Token"]), str(c["xid"]), str(c.get("gtg") or "")[:60]


def xbox_connect(fields):
    t = str(fields.get("codigo") or "").strip()
    if "oauth20_desktop.srf" not in t and not re.fullmatch(r"M\.[\w.\-!*$]{10,}", t):
        raise StoreError("Cole o endereço da página do fim, que começa com login.live.com/oauth20_desktop.srf.", "dados")
    code = url_code(t)
    if not code:
        raise StoreError("Esse endereço não tem o código. Entre de novo e copie o endereço do fim.", "dados")
    try:
        access, renew = xbox_ms({"grant_type": "authorization_code", "code": code})
    except StoreError as e:
        if e.kind == "sessao":
            raise StoreError("Esse código da Microsoft não vale mais: ele dura poucos minutos. Entre de novo e cole o endereço novo.", "dados") from None
        raise
    _uhs, _x, xid, gtg = xbox_xsts(access)
    return {"renovar": renew, "conta_id": xid, "conta": gtg or "Xbox", "fim": end(renew)}


def xbox_sync(session_, cache):
    """Os jogos que a pessoa jogou no Xbox (o histórico do titlehub; sem os apps), quando jogou, as conquistas e os minutos."""
    access, renew = xbox_ms({"grant_type": "refresh_token", "refresh_token": session_["renovar"]})
    return with_session(dict(session_, renovar=renew, fim=end(renew)), lambda s, c: _xbox_read(s, c, access), cache)


def _xbox_read(s, cache, access):
    uhs, xsts, xid, gtg = xbox_xsts(access)
    s = dict(s, conta_id=xid, conta=gtg or s.get("conta") or "Xbox")
    auth = {"Authorization": f"XBL3.0 x={uhs};{xsts}", "x-xbl-contract-version": "2", "Accept-Language": "pt-BR"}
    most, of_hours = tables.limit("xbox", "jogos_por_pedido"), tables.limit("xbox", "horas_por_pedido")
    r = dic(ask_for("xbox", "GET", f"https://titlehub.xboxlive.com/users/xuid({xid})/titles/titlehistory/decoration/achievement?maxItems={most}", auth), "xbox")
    if not isinstance(r.get("titles"), list):
        raise changed("xbox")
    ts = [x for x in r["titles"] if isinstance(x, dict) and x.get("titleId") and x.get("name") and x.get("type", "Game") == "Game"]
    ts.sort(key=lambda x: str((x.get("titleHistory") or {}).get("lastTimePlayed") or ""), reverse=True)
    minutes_count = dict(cache.get("min") or {})
    # as horas de quem foi jogado depois da última leitura, e de quem nunca foi lido; os outros ficam com as de antes
    last_of, asked = {str(x["titleId"]): str((x.get("titleHistory") or {}).get("lastTimePlayed") or "") for x in ts}, dict(cache.get("lidos") or {})
    waiting = [i for i in last_of if asked.get(i) != last_of[i]]
    ids = waiting[:of_hours]
    if ids:
        try:
            st = dic(ask_for("xbox", "POST", "https://userstats.xboxlive.com/batch", auth,
                           {"arrangebyfield": "xuid", "stats": [{"name": "MinutesPlayed", "titleid": i} for i in ids], "xuids": [xid]}, session_at=()), "xbox")
            for c in st.get("statlistscollection") or []:
                vs = c.get("stats") if isinstance(c, dict) else None
                for v in vs if isinstance(vs, list) else []:
                    if isinstance(v, dict) and str(v.get("titleid")) in ids and _int(v.get("value")) is not None:
                        minutes_count[str(v["titleid"])] = _int(v["value"])
            asked.update({i: last_of[i] for i in ids})
        except StoreError as e:
            if e.kind != "mudou":  # os minutos que o Xbox não deu ficam sem, e a próxima leitura pede de novo (o resto vale)
                raise
    games, ids_j = [], {str(x["titleId"]) for x in ts}
    for x in ts:
        a = x.get("achievement") if isinstance(x.get("achievement"), dict) else {}
        done_list, total = _int(a.get("currentAchievements")), _int(a.get("totalAchievements"))
        games.append(game(f"xbox:{x['titleId']}", x["name"], minutes_count.get(str(x["titleId"])),
                          iso_day((x.get("titleHistory") or {}).get("lastTimePlayed")), [done_list, total] if total else None))
    return games, [], s, {"min": {k: v for k, v in minutes_count.items() if k in ids_j}, "lidos": {k: asked[k] for k in ids_j & set(asked)}, "faltam": len(waiting) - len(ids), "so": most if len(r["titles"]) >= most else 0}


# ---------------------------------------------------------------- a Amazon Games: entrar na Amazon e colar o endereço final

AMAZON_NOME = "AGSLauncher for Windows"  # entra como o Amazon Games para Windows, o mesmo do nile


def _b64url(b):
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


def amazon_enter():
    """A página da Amazon com um aparelho novo deste app (um número ao acaso) e o PKCE; os dois ficam guardados até colar."""
    serial = secrets.token_hex(16).upper()
    cid = (serial + "#" + tables.store("amazon")["aparelho"]).encode().hex()
    verifier = _b64url(secrets.token_bytes(32))
    challenge = _b64url(hashlib.sha256(verifier.encode()).digest())
    oid = "http://specs.openid.net/auth/2.0"
    q = {"openid.ns": oid, "openid.claimed_id": oid + "/identifier_select", "openid.identity": oid + "/identifier_select",
         "openid.mode": "checkid_setup", "openid.oa2.scope": "device_auth_access", "openid.ns.oa2": "http://www.amazon.com/ap/ext/oauth/2",
         "openid.oa2.response_type": "code", "openid.oa2.code_challenge_method": "S256", "openid.oa2.client_id": "device:" + cid,
         "language": "en_US", "marketPlaceId": "ATVPDKIKX0DER", "openid.return_to": "https://www.amazon.com", "openid.pape.max_auth_age": "0",
         "openid.assoc_handle": "amzn_sonic_games_launcher", "pageId": "amzn_sonic_games_launcher", "openid.oa2.code_challenge": challenge}
    return "https://www.amazon.com/ap/signin?" + urllib.parse.urlencode(q), {"serial": serial, "cid": cid, "verificador": verifier}


def amazon_connect(fields):
    t = str(fields.get("codigo") or "").strip()
    pend = fields.get("_pendente") or {}
    if not pend.get("serial") or not pend.get("verificador"):
        raise StoreError("Toque em Entrar na Amazon, entre e depois cole o endereço do fim.", "dados")
    if "openid.oa2.authorization_code" not in t:
        raise StoreError("Cole o endereço da página do fim, que tem openid.oa2.authorization_code.", "dados")
    code, codes = url_code(t, "openid.oa2.authorization_code"), tables.store("amazon")
    body = {"auth_data": {"authorization_code": code, "client_domain": "DeviceLegacy", "client_id": pend["cid"], "code_algorithm": "SHA-256",
                           "code_verifier": pend["verificador"], "use_global_authentication": False},
             "registration_data": dict(app_name=AMAZON_NOME, app_version=codes["versao"], device_model="Windows", device_name=None, device_serial=pend["serial"], device_type=codes["aparelho"],
                                       domain="Device", os_version=codes["sistema"]),
             "requested_extensions": ["customer_info", "device_info"], "requested_token_type": ["bearer", "mac_dms"], "user_context_map": {}}
    try:
        r = dic(ask_for("amazon", "POST", "https://api.amazon.com/auth/register", None, body, session_at=(400, 401)), "amazon")
    except StoreError as e:
        if e.kind == "sessao":
            raise StoreError("Esse código da Amazon não vale mais. Toque em Entrar na Amazon de novo e cole o endereço novo.", "dados") from None
        raise
    ok = ((r.get("response") or {}).get("success") or {}) if isinstance(r.get("response"), dict) else {}
    b = ((ok.get("tokens") or {}).get("bearer") or {}) if isinstance(ok, dict) else {}
    if not isinstance(b, dict) or not b.get("refresh_token"):
        raise changed("amazon")
    name = ((ok.get("extensions") or {}).get("customer_info") or {}).get("given_name") if isinstance(ok.get("extensions"), dict) else ""
    return {"renovar": str(b["refresh_token"]), "serial": pend["serial"], "conta": str(name or "")[:60] or "Amazon", "fim": end(str(b["refresh_token"]))}


def amazon_sync(session_, cache):
    """A biblioteca do Amazon Games (também os do Prime Gaming). A Amazon não dá as horas."""
    codes = tables.store("amazon")
    r = dic(ask_for("amazon", "POST", "https://api.amazon.com/auth/token", None,
                  dict(app_name=AMAZON_NOME, app_version=codes["versao"], source_token=session_["renovar"], source_token_type="refresh_token", requested_token_type="access_token"),
                  session_at=(400, 401)), "amazon")
    if not r.get("access_token"):
        raise changed("amazon")
    hdr = {"X-Amz-Target": "com.amazon.animusdistributionservice.entitlement.AnimusEntitlementsService.GetEntitlements",
           "x-amzn-token": str(r["access_token"]), "User-Agent": f"com.amazon.agslauncher.win/{codes['programa']}", "Content-Encoding": "amz-1.0"}
    hw = hashlib.sha256(session_["serial"].encode()).hexdigest().upper()
    names, nxt = {}, None
    for _ in range(PAGES_STOP):
        e = dic(ask_for("amazon", "POST", "https://gaming.amazon.com/api/distribution/entitlements", hdr,
                      {"Operation": "GetEntitlements", "clientId": "Sonic", "syncPoint": None, "nextToken": nxt, "maxResults": 50,
                       "productIdFilter": None, "keyId": codes["chave"], "hardwareHash": hw}), "amazon")
        if not isinstance(e.get("entitlements"), list):
            raise changed("amazon")
        for x in e["entitlements"]:
            p = x.get("product") if isinstance(x, dict) and isinstance(x.get("product"), dict) else {}
            if p.get("id") and p.get("title"):
                names.setdefault(str(p["id"]), str(p["title"]))
        nxt = e.get("nextToken")
        if not nxt:
            break
    return [game(f"amazon:{i}", n) for i, n in names.items()], [], dict(session_), {}


# ---------------------------------------------------------------- a EA: entrar no site da EA e colar o texto do acesso

# a página que dá o acesso de quem já entrou no site da EA (o cliente do site da EA); o acesso vale poucas horas e não renova
EA_SIGN_IN = "https://accounts.ea.com/connect/auth?client_id={}&response_type=token&redirect_uri=nucleus:rest&prompt=none"
EA_GQL = "https://service-aggregation-layer.juno.ea.com/graphql"
EA_TOKEN_RE = re.compile(r'"access_token"\s*:\s*"([^"\s]{20,})"')
EA_VALID_H = 4
EA_ACCOUNT = "query { me { player { displayName } } }"
EA_GAMES = ("query($n: String) { me { ownedGameProducts(locale: \"DEFAULT\", entitlementEnabled: true, storefronts: [EA], "
            "type: [DIGITAL_FULL_GAME, PACKAGED_FULL_GAME], platforms: [PC], paging: {limit: PAGE, next: $n}) "
            "{ next items { originOfferId product { name gameSlug baseItem { title } } } } } }")
EA_HOURS = "query($s: [String!]) { me { recentGames(gameSlugs: $s) { items { gameSlug lastSessionEndDate totalPlayTimeSeconds } } } }"


def ea_sign_in():
    return EA_SIGN_IN.format(tables.store("ea")["cliente"]), None


def ea_token(text):
    """O acesso do que foi colado: o texto todo da página (com o access_token) ou só ele."""
    t = str(text or "").strip()
    m = EA_TOKEN_RE.search(t)
    if m:
        return m.group(1)
    if "login_required" in t:
        raise StoreError("Entre primeiro no site da EA, ea.com, neste navegador. Depois, toque em Pegar o acesso da EA de novo.", "dados")
    if re.fullmatch(r"[\w\-.~+/=]{20,}", t):
        return t
    raise StoreError("Cole o texto inteiro que a página da EA mostrou.", "dados")


def _ea(access, query, variables=None):
    r = dic(ask_for("ea", "POST", EA_GQL, {"Authorization": "Bearer " + access, "x-client-id": tables.store("ea")["consulta"], "Referer": "https://pc.ea.com/"},
                  {"query": query, "variables": variables or {}}), "ea")
    d = r.get("data")
    if r.get("errors") and not d:
        raise session("ea") if re.search(r"auth|token|login", json.dumps(r["errors"]), re.I) else changed("ea")
    if not isinstance(d, dict) or not isinstance(d.get("me"), dict):
        raise changed("ea")
    return d["me"]


def ea_connect(fields):
    access = ea_token(fields.get("codigo"))
    try:
        me = _ea(access, EA_ACCOUNT)
    except StoreError as e:
        if e.kind == "sessao":
            raise StoreError("Esse acesso da EA não vale mais. Toque em Pegar o acesso da EA de novo e cole o texto novo.", "dados") from None
        raise
    p = me.get("player") if isinstance(me.get("player"), dict) else {}
    is_valid = (datetime.now(timezone.utc) + timedelta(hours=EA_VALID_H)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {"acesso": access, "conta": str(p.get("displayName") or "")[:60] or "EA", "fim": end(access), "vale_ate": is_valid}


def ea_sync(session_, cache):
    """A biblioteca da EA (os jogos completos de PC) e as horas. O acesso da EA vale poucas horas e não renova: depois
    disso, entrar de novo (os jogos lidos ficam)."""
    if str(session_.get("vale_ate") or "") < datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"):
        raise StoreError("O acesso da EA vale poucas horas. Para ler de novo, toque em Pegar o acesso da EA. Os jogos lidos ficam.", "sessao")
    by, nxt = {}, None
    for _ in range(PAGES_STOP):
        o = _ea(session_["acesso"], EA_GAMES.replace("PAGE", str(tables.per_page("ea"))), {"n": nxt}).get("ownedGameProducts")
        if not isinstance(o, dict) or not isinstance(o.get("items"), list):
            raise changed("ea")
        for x in o["items"]:
            p = x.get("product") if isinstance(x, dict) and isinstance(x.get("product"), dict) else {}
            b = p.get("baseItem") if isinstance(p.get("baseItem"), dict) else {}
            if p.get("gameSlug") and (b.get("title") or p.get("name")):
                by.setdefault(str(p["gameSlug"]), str(b.get("title") or p["name"]))
        nxt = o.get("next")
        if not nxt:
            break
    hour_list, slugs = {}, list(by)
    for i in range(0, len(slugs), 50):
        try:
            r = _ea(session_["acesso"], EA_HOURS, {"s": slugs[i:i + 50]}).get("recentGames")
        except StoreError as e:
            if e.kind != "mudou":
                raise
            break  # as horas que a EA não deu ficam sem (o resto vale)
        for h in (r.get("items") if isinstance(r, dict) else None) or []:
            if isinstance(h, dict) and h.get("gameSlug") in by:
                sec = _int(h.get("totalPlayTimeSeconds"))
                hour_list[h["gameSlug"]] = (sec // 60 if sec is not None else None, iso_day(h.get("lastSessionEndDate")))
    games = [game(f"ea:{s}", n, *(hour_list.get(s) or (None, ""))) for s, n in by.items()]
    return games, [], dict(session_), {}


# ---------------------------------------------------------------- a Ubisoft: o e-mail e a senha só neste pedido

# a Ubisoft não tem página que devolva um código: o e-mail e a senha vão direto para a Ubisoft neste pedido e não ficam
# em lugar nenhum; fica só o rememberMeTicket (o «lembrar de mim»), como no Ubisoft Connect
UBI_API = "https://public-ubiservices.ubi.com"
UBI_GAMES = "query { viewer { id ownedGames: games(filterBy: {isOwned: true}) { totalCount nodes { id spaceId name } } } }"
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _ubi_session(authorization, extra=None, body=None):
    hdr = dict({"Authorization": authorization, "Ubi-AppId": tables.store("ubisoft")["aplicativo"]}, **(extra or {}))
    r = dic(ask_for("ubisoft", "POST", f"{UBI_API}/{api_versions.version('ubisoft_sessions')}/profiles/sessions", hdr, body or {"rememberMe": True}, session_at=(400, 401)), "ubisoft")
    return r


def _ubi_end(r):
    if not r.get("ticket") or not r.get("rememberMeTicket"):
        raise changed("ubisoft")
    return {"renovar": str(r["rememberMeTicket"]), "conta": str(r.get("nameOnPlatform") or "")[:60] or "Ubisoft",
            "conta_id": str(r.get("userId") or ""), "fim": end(str(r["rememberMeTicket"]))}


def ubisoft_connect(fields):
    """Primeiro o e-mail e a senha (só neste pedido); com a verificação em 2 etapas, a Ubisoft pede o código, e o segundo
    Conectar manda só o código (com o bilhete de 2 etapas guardado até lá)."""
    pend = fields.get("_pendente") or {}
    code = re.sub(r"\D", "", str(fields.get("codigo2") or ""))
    if pend.get("t2fa") and code:
        try:
            r = _ubi_session("ubi_2fa_v1 t=" + str(pend["t2fa"]), {"Ubi-2FACode": code})
        except StoreError as e:
            if e.kind == "sessao":
                raise StoreError("O código não confere ou demorou demais. Confira o código e toque em Conectar de novo.", "dados") from None
            raise
        return _ubi_end(r)
    email, password = str(fields.get("email") or "").strip(), str(fields.get("senha") or "")
    if not EMAIL_RE.match(email) or not password:
        raise StoreError("Ponha o e-mail e a senha da conta Ubisoft.", "dados")
    basic = base64.b64encode(f"{email}:{password}".encode()).decode()
    try:
        r = _ubi_session("Basic " + basic)
    except StoreError as e:
        if e.kind == "sessao":
            raise StoreError("A Ubisoft não aceitou o e-mail e a senha.", "dados") from None
        raise
    if not r.get("ticket") and r.get("twoFactorAuthenticationTicket"):
        e = StoreError("A conta pede o código de 2 etapas. Ponha o código do app autenticador ou do e-mail e toque em Conectar.", "dois")
        e.pending = {"t2fa": str(r["twoFactorAuthenticationTicket"])}
        raise e
    return _ubi_end(r)


def ubisoft_sync(session_, cache):
    """Os jogos da conta Ubisoft (os que ela tem). O «lembrar de mim» renova a sessão a cada volta. A Ubisoft não dá as horas."""
    r = _ubi_session("rm_v1 t=" + session_["renovar"])
    return with_session(dict(session_, **_ubi_end(r)), lambda s, c: _ubi_read(s, r), cache)


def _ubi_read(s, r):
    hdr = {"Authorization": "Ubi_v1 t=" + str(r["ticket"]), "Ubi-SessionId": str(r.get("sessionId") or ""), "Ubi-AppId": tables.store("ubisoft")["aplicativo"]}
    g = dic(ask_for("ubisoft", "POST", f"{UBI_API}/{api_versions.version('ubisoft_games')}/profiles/me/uplay/graphql", hdr, {"query": UBI_GAMES}), "ubisoft")
    v = ((g.get("data") or {}).get("viewer") or {}) if isinstance(g.get("data"), dict) else {}
    o = v.get("ownedGames") if isinstance(v, dict) else None
    if not isinstance(o, dict) or not isinstance(o.get("nodes"), list):
        raise changed("ubisoft")
    names = {}
    for x in o["nodes"]:
        if isinstance(x, dict) and x.get("id") and x.get("name"):
            names.setdefault(str(x["id"]), str(x["name"]))
    return [game(f"ubisoft:{i}", n) for i, n in names.items()], [], s, {}


# ---------------------------------------------------------------- a Battle.net: a lista que a pessoa copia da conta dela

# a API oficial da Blizzard só mostra os personagens de cada jogo, não os jogos da conta. A lista está numa página da própria
# conta, que só abre para quem entrou no navegador: a pessoa copia o texto dela. Daqui não sai pedido nenhum para a Battle.net, e
# só ficam o número e o nome de cada jogo
BNET_ENTER = "https://account.battle.net/api/games-and-subs"
BNET_NAME_RE = re.compile(r'localizedGameName"?\s*:?\s*("(?:[^"\\\n]|\\.)+")')  # a página enfeitada pelo navegador, sem o JSON inteiro


def battlenet_enter():
    return BNET_ENTER, None


def battlenet_list(text):
    """Os jogos do texto colado: [[número, nome]], um de cada (duas contas do mesmo jogo são um só)."""
    t = str(text or "")
    try:
        d = json.loads(t[t.index("{"):t.rindex("}") + 1])
    except ValueError:
        d = {"gameAccounts": [{"localizedGameName": _json_text(n)} for n in BNET_NAME_RE.findall(t)]}
    accounts = d.get("gameAccounts") if isinstance(d, dict) else None
    by = {}
    for x in accounts if isinstance(accounts, list) else []:
        name = game("", x.get("localizedGameName"))["nome"] if isinstance(x, dict) and isinstance(x.get("localizedGameName"), str) else ""
        if name:
            by.setdefault(name.lower(), [str(_int(x.get("titleId")) or name.lower())[:60], name])
    return list(by.values())


def _json_text(v):
    try:
        return json.loads(v)
    except ValueError:
        return ""


def battlenet_connect(fields):
    item_list = battlenet_list(fields.get("codigo"))
    if not item_list:
        raise StoreError("Não achei nenhum jogo nesse texto. Entre na sua conta da Battle.net, abra a lista de novo e copie a página inteira.", "dados")
    return {"lista": item_list, "conta": "Battle.net", "fim": ""}


def battlenet_sync(session_, cache):
    """Os jogos da lista colada. A Battle.net não mostra as horas nem quando jogou."""
    return [game(f"battlenet:{i}", n) for i, n in session_["lista"]], [], dict(session_), {}



# A Sony não tem acesso oficial para isto. É o caminho do app PlayStation do celular, o mesmo do psn-api, do psnawp e da integração do Home
# Assistant: o texto que a pessoa copia (o npsso, que vale como a senha) vira a sessão na hora e não fica guardado. A sessão dura uns 2
# meses; depois, a pessoa conecta de novo.
PSN_SIGN_IN = "https://ca.account.sony.com/api/{v}/ssocookie"  # a versão vem da tabela (shared/api_versions.py)
PSN_ACCOUNT = "https://ca.account.sony.com/api/authz/{v}/oauth"
PSN_API = "https://m.np.playstation.com/api"
PSN_PURCHASES = "https://web.np.playstation.com/api/graphql/{v}/op"
PSN_RETURN = "com.scee.psxandroid.scecompcall://redirect"
PSN_SCOPE = "psn:mobile.v2.core psn:clientapp"
PSN_NPSSO_RE = re.compile(r'npsso"?\s*:?\s*"?([A-Za-z0-9_-]{64})(?![A-Za-z0-9_-])')
PSN_TIME_RE = re.compile(r"^P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:[\d.]+S)?)?$")
PSN_NAME_END_RE = re.compile(r"[\s\-–(]*\bPS[45]\b(?:\s*(?:&|e|and|/|\|)\s*PS[45]\b)?\s*\)?$|\s+(?:Trophies|Trophy Set|Troféus)$", re.I)
PSN_TROPHIES_PER_TIME = 60  # de quais jogos descobrir o conjunto de troféus por volta (5 por pedido)


def psn_sign_in():
    return api_versions.address("psn_sign_in", PSN_SIGN_IN), None


def psn_token(form):
    r = dic(ask_for("psn", "POST", f"{api_versions.address('psn_login', PSN_ACCOUNT)}/token", {"Authorization": "Basic " + tables.store("psn")["acesso"], "Content-Type": "application/x-www-form-urlencoded"},
                  urllib.parse.urlencode(dict(form, token_format="jwt")), session_at=(400, 401)), "psn")
    if not r.get("access_token") or not r.get("refresh_token"):
        raise changed("psn")
    return str(r["access_token"]), str(r["refresh_token"])


def _psn_code(npsso):
    """O código de entrar, a partir do npsso: a Sony manda de volta para o app do celular, com o código no endereço."""
    q = urllib.parse.urlencode({"access_type": "offline", "client_id": store_codes.psn_client(tables.store("psn")["acesso"]), "redirect_uri": PSN_RETURN, "response_type": "code", "scope": PSN_SCOPE})
    try:
        st, back = REDIRECT(key_domains.to("playstation", f"{api_versions.address('psn_login', PSN_ACCOUNT)}/authorize?{q}"), {"User-Agent": UA, "Cookie": f"npsso={npsso}"}, TIME)
    except (urllib.error.URLError, http.client.HTTPException, TimeoutError, OSError, ValueError):
        st, back = 503, ""
    if st == 429 or st >= 500:
        raise StoreError("A PlayStation não respondeu. Tente mais tarde.", "rede")
    code = url_code(back) if back.startswith(PSN_RETURN) else ""
    if not code:
        raise StoreError("Esse texto da PlayStation não vale mais. Entre na sua conta de novo e copie o texto novo.", "dados")
    return code


def psn_connect(fields):
    t = str(fields.get("codigo") or "").strip()
    m = PSN_NPSSO_RE.search(t) or re.fullmatch(r'"?([A-Za-z0-9_-]{64})"?', t)
    if not m:
        raise StoreError("Não achei o acesso nesse texto. Entre na sua conta em playstation.com, abra a página de novo e copie tudo.", "dados")
    try:
        access, renew = psn_token({"grant_type": "authorization_code", "code": _psn_code(m[1]), "redirect_uri": PSN_RETURN})
    except StoreError as e:
        if e.kind == "sessao":
            raise StoreError("Esse texto da PlayStation não vale mais. Entre na sua conta de novo e copie o texto novo.", "dados") from None
        raise
    s = {"renovar": renew, "fim": end(renew), "conta": "PlayStation"}
    with contextlib.suppress(StoreError):  # o nome da conta, só para a tela
        me = dic(_psn_request(access, f"{PSN_API}/trophy/{api_versions.version('psn_trophies')}/users/me/trophySummary"), "psn")
        p = dic(_psn_request(access, f"{PSN_API}/userProfile/{api_versions.version('psn_profile')}/internal/users/{_int(me.get('accountId')) or 'me'}/profiles"), "psn")
        s["conta"] = str(p.get("onlineId") or "")[:60] or s["conta"]
    return s


def _psn_request(access, url, hdr=None, session_at=(401,)):
    return ask_for("psn", "GET", url, dict({"Authorization": f"Bearer {access}", "Accept-Language": "en-US"}, **(hdr or {})), session_at=session_at)


def psn_sync(session_, cache):
    """Os jogos comprados e os jogados (PS4 e PS5, com as horas e quando jogou), os de PS3 e PS Vita que têm troféu, e os troféus."""
    access, renew = psn_token({"grant_type": "refresh_token", "refresh_token": session_["renovar"], "scope": PSN_SCOPE})
    return with_session(dict(session_, renovar=renew, fim=end(renew)), lambda s, c: _psn_read(s, c, access), cache)


def _psn_pages(access, route, field):
    together_list = []
    for _ in range(PAGES_STOP):
        r = dic(_psn_request(access, f"{PSN_API}/{route}limit={tables.per_page('playstation_jogos')}&offset={len(together_list)}"), "psn")
        if not isinstance(r.get(field), list):
            raise changed("psn")
        together_list += r[field]
        if not r[field] or len(together_list) >= (_int(r.get("totalItemCount")) or 0):
            break
    return [x for x in together_list if isinstance(x, dict)]


def _psn_bought(access):
    """[[o conceito, o título, o nome]] do que a conta comprou ou resgatou (PS4 e PS5), pela página da biblioteca do site."""
    together_list, start, size = [], 0, tables.per_page("playstation_compras")
    for _ in range(PAGES_STOP):
        q = urllib.parse.urlencode({
            "operationName": "getPurchasedGameList",
            "variables": json.dumps({"isActive": True, "platform": ["ps4", "ps5"], "size": size, "start": start, "sortBy": "ACTIVE_DATE", "sortDirection": "desc"}, separators=(",", ":")),
            "extensions": json.dumps({"persistedQuery": {"version": 1, "sha256Hash": tables.store("psn")["compras"]}}, separators=(",", ":"))})
        r = dic(_psn_request(access, f"{api_versions.address('psn_purchases', PSN_PURCHASES)}?{q}", {"Content-Type": "application/json", "apollo-require-preflight": "true"}, session_at=()), "psn")
        item_list = r.get("data")
        for k in ("purchasedTitlesRetrieve", "games"):
            item_list = item_list.get(k) if isinstance(item_list, dict) else None
        if not isinstance(item_list, list):
            raise changed("psn")
        together_list += [[str(_int(x.get("conceptId")) or ""), str(x.get("titleId") or ""), str(x.get("name") or "")] for x in item_list if isinstance(x, dict) and not x.get("isPreOrder")]
        start += len(item_list)
        if len(item_list) < size:
            break
    return together_list


def _psn_minutes(v):
    """Os minutos de PT228H56M33S; None se não for um tempo."""
    m = PSN_TIME_RE.match(str(v or ""))
    return sum(int(n or 0) * k for n, k in zip(m.groups(), (1440, 60, 1))) if m else None


def _psn_name(name):
    """O nome sem o «PS4 & PS5» nem o «Trophies» do fim."""
    cleaned = game("", name)["nome"]
    return PSN_NAME_END_RE.sub("", cleaned).strip() or cleaned


def _psn_conq(x):
    """[os troféus ganhos, o total] de um conjunto."""
    grand_total = lambda c: sum(_int(v) or 0 for v in c.values()) if isinstance(c, dict) else 0  # noqa: E731
    total = grand_total(x.get("definedTrophies"))
    return [grand_total(x.get("earnedTrophies")), total] if total else None


def _psn_read(s, cache, access):
    played_list = _psn_pages(access, f"gamelist/{api_versions.version('psn_games')}/users/me/titles?categories=ps4_game,ps5_native_game&", "titles")
    sets_of = {str(x.get("npCommunicationId")): x for x in _psn_pages(access, f"trophy/{api_versions.version('psn_trophies')}/users/me/trophyTitles?", "trophyTitles")}
    bought = cache.get("comprados") or []
    try:
        bought = _psn_bought(access)
    except StoreError:  # sem a página da biblioteca, ficam os comprados da última vez e os jogados
        pass
    by, of_title = {}, {}
    for x in played_list:
        title, concept = str(x.get("titleId") or ""), x.get("concept") if isinstance(x.get("concept"), dict) else {}
        name = _psn_name(x.get("name") or x.get("localizedName"))
        if not title or not name:
            continue
        k = of_title[title] = str(_int(concept.get("id")) or title)
        j = by.setdefault(k, {"nome": name, "min": None, "ult": "", "titulos": []})  # a versão de PS4 e a de PS5 são um jogo só
        minutes_count = _psn_minutes(x.get("playDuration"))
        j["min"] = j["min"] if minutes_count is None else (j["min"] or 0) + minutes_count
        j["ult"] = max(j["ult"], iso_day(x.get("lastPlayedDateTime")))
        j["titulos"].append(title)
    for concept, title, name in bought:
        k = of_title.get(title) or concept or title
        if k and _psn_name(name):
            by.setdefault(k, {"nome": _psn_name(name), "min": None, "ult": "", "titulos": []})
    trophies = _psn_trophies(access, by, {t: v for t, v in (cache.get("trofeus") or {}).items() if t in of_title})
    games = []
    for k, j in by.items():
        done = [c for c in (_psn_conq(sets_of[n]) for t in j["titulos"] for n in (trophies.get(t) or {}).get("np", []) if n in sets_of) if c]
        games.append(game(f"psn:{k}", j["nome"], j["min"], j["ult"], max(done, key=lambda c: c[0] / c[1]) if done else None))
    for n, x in sets_of.items():  # o PS3 e o PS Vita não têm a lista de jogos: vêm pelos troféus
        where = str(x.get("trophyTitlePlatform") or "")
        if re.search(r"PS3|VITA", where) and not re.search(r"PS[45]", where) and _psn_name(x.get("trophyTitleName")):
            games.append(game(f"psn:{n}", _psn_name(x["trophyTitleName"]), None, iso_day(x.get("lastUpdatedDateTime")), _psn_conq(x)))
    return games, [], s, {"comprados": bought, "trofeus": trophies}


def _psn_trophies(access, by, known):
    """{título: {"np": [os conjuntos de troféus dele], "ult"}}: pergunta só dos jogos novos e dos que não tinham e foram jogados
    de novo, os jogados por último primeiro."""
    still_missing = [(j["ult"], t) for j in by.values() for t in j["titulos"] if t not in known or (not known[t]["np"] and known[t]["ult"] != j["ult"])]
    still_missing.sort(reverse=True)
    still_missing = still_missing[:PSN_TROPHIES_PER_TIME]
    for i in range(0, len(still_missing), 5):
        group = dict((t, last) for last, t in still_missing[i:i + 5])
        try:
            r = dic(_psn_request(access, f"{PSN_API}/trophy/{api_versions.version('psn_trophies')}/users/me/titles/trophyTitles?npTitleIds={urllib.parse.quote(','.join(group))}", session_at=()), "psn")
        except StoreError as e:
            if e.kind != "mudou":
                raise
            continue  # um título que a PlayStation não conhece derruba só o grupo dele
        for x in r.get("titles") if isinstance(r.get("titles"), list) else []:
            t = str(x.get("npTitleId") or "") if isinstance(x, dict) else ""
            if t in group:
                known[t] = {"np": [str(c["npCommunicationId"]) for c in x.get("trophyTitles") or [] if isinstance(c, dict) and c.get("npCommunicationId")], "ult": group[t]}
    return known


# conectar(campos) -> sessao (com "conta" e "fim", para a tela); sinc(sessao, cache) -> (jogos, desejos, sessao, cache); entrar -> (o endereço da
# página da loja, o que fica guardado até colar a volta)
STORES = {
    "steam": {"conectar": steam_connect, "sinc": steam_sync},
    "epic": {"conectar": epic_connect, "sinc": epic_sync, "entrar": epic_sign_in},
    "gog": {"conectar": gog_connect, "sinc": gog_sync, "entrar": gog_sign_in},
    "xbox": {"conectar": xbox_connect, "sinc": xbox_sync, "entrar": xbox_sign_in},
    "amazon": {"conectar": amazon_connect, "sinc": amazon_sync, "entrar": amazon_enter},
    "ea": {"conectar": ea_connect, "sinc": ea_sync, "entrar": ea_sign_in},
    "ubisoft": {"conectar": ubisoft_connect, "sinc": ubisoft_sync},
    "battlenet": {"conectar": battlenet_connect, "sinc": battlenet_sync, "entrar": battlenet_enter, "colada": True},  # colada: só muda quando a pessoa cola de novo
    "psn": {"conectar": psn_connect, "sinc": psn_sync, "entrar": psn_sign_in},
}


def login_url(store):
    f = STORES[store].get("entrar")
    if not f:
        raise StoreError("Essa loja não tem página para entrar: ponha a chave.", "dados")
    return f()
