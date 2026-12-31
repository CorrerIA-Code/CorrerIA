"""Em que ponto do livro cada pessoa parou no Kindle. A Amazon não tem caminho oficial: o app entra na conta como um aparelho dela (o mesmo
jeito da Alexa no CorrerIA: a pessoa entra no site da Amazon, a senha não passa por aqui, e fica só o código do aparelho) e lê o que o
Kindle do navegador lê: os livros mais recentes e a posição de cada um. Só lê. A posição vem em porcentagem; a página sai do total do
livro no OdisseIA. As ideias dos endereços são de silvercj/ha-kindle-reading e minholi/omakindle (MIT)."""
import base64
import hashlib
import http.client
import json
import re
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

from data import tables
from shared import amazon_app, internet, key_domains
from shared.text import fold_symbols_words
from shared.text_sizes import NAME

COUNTRIES = {"br": ("amazon.com.br", "ler.amazon.com.br"), "us": ("amazon.com", "read.amazon.com")}  # o idioma vem da tabela amazon-app
APP = "OdisseIA"  # o nome do aparelho na conta da Amazon
ACCOUNT = "https://api.amazon.com"
TIME, MAX = 20, 8 * 1024 * 1024
REQUEST_VALID = 3600
COOKIES_VALID = 4 * 86400
PER_PAGE, PAGES_STOP = 50, 500  # quantos livros por página da biblioteca; e a trava contra uma página que se repete para sempre
WHOLE_EVERY = 86400  # a biblioteca inteira, uma vez por dia: o que foi lido agora está sempre na primeira página
# onde fica o tamanho do livro (metadataUrl): sem cookie, e só nos endereços da Amazon
FROM_AMAZON = ("amazon.com", "amazon.com.br", "amazonaws.com", "media-amazon.com", "ssl-images-amazon.com")
CODE_RE = re.compile(r"[\x21-\x7e]{1,8000}")
COOKIE_RE = re.compile(r"[\x20-\x3a\x3c-\x7e]{0,8000}")
NAME_RE = re.compile(r"[A-Za-z0-9_.-]{1,80}")
ASIN_RE = re.compile(r"[A-Z0-9]{10}")
TOKEN_RE = re.compile(r"var\s+deviceToken\s*=\s*(\{.*?\})\s*;", re.S)
POS_RE = re.compile(r'"mostRecentPositionRead"\s*:\s*(\d+)')
END_RE = re.compile(r'"endReadingPosition"\s*:\s*(?:\{[^{}]*?"(?:position|value|pos)"\s*:\s*)?"?(\d+)')

AGAIN = "A Amazon pediu para entrar de novo."
NO_ANSWER = "A Amazon não respondeu. Tente mais tarde."
CHANGED = "A Amazon mudou o Kindle do navegador, e a página não foi lida. O resto continua funcionando."
NOT_VALID = "Esse endereço da Amazon não vale mais. Toque em Entrar na Amazon de novo e cole o endereço novo."
PASTE_IT = "Cole o endereço da página do fim, que tem openid.oa2.authorization_code."


class KindleError(ValueError):
    """tipo: sessao (entrar de novo), dados (o que foi colado não vale), mudou (a Amazon mudou) ou rede (tenta de novo depois)."""

    def __init__(self, msg, kind="rede"):
        super().__init__(msg)
        self.kind = kind


_opener = urllib.request.build_opener(internet.NoRedirect)


def _open(method, url, hdr, body):
    """(o status, para onde desvia, o corpo) de um pedido à Amazon."""
    try:
        r = _opener.open(urllib.request.Request(url, data=body, method=method, headers=hdr), timeout=TIME)
    except urllib.error.HTTPError as e:
        r = e
    with r:
        return r.status, r.headers.get("Location") or "", r.read(MAX + 1)


OPEN = _open  # os testes trocam


def _ask_for(method, url, hdr=None, body=None):
    if isinstance(body, dict):
        body, hdr = json.dumps(body).encode(), {**(hdr or {}), "Content-Type": "application/json"}
    elif isinstance(body, str):
        body, hdr = body.encode(), {**(hdr or {}), "Content-Type": "application/x-www-form-urlencoded"}
    try:
        if hdr or body:  # o tamanho do livro mora noutro endereço da Amazon, e o pedido dele vai sem nada da conta
            key_domains.to("amazon", url)
        st, goes, b = OPEN(method, url, {"User-Agent": amazon_app.browser_agent(tables.amazon()), "Accept": "application/json, text/plain, */*", **(hdr or {})}, body)
    except (OSError, http.client.HTTPException, ValueError):
        raise KindleError(NO_ANSWER) from None
    if st == 429 or st >= 500:
        raise KindleError(NO_ANSWER)
    if len(b) > MAX:
        raise KindleError(CHANGED, "mudou")
    return st, goes, b.decode("utf-8", "replace")


def _json(text):
    """O objeto da resposta ({} quando não é um); o que vem embrulhado em «body» sai do embrulho."""
    for _ in range(2):
        try:
            v = json.loads(text) if isinstance(text, str) else text
        except ValueError:
            return {}
        if not isinstance(v, dict):
            return {}
        if "body" in v and len(v) <= 3 and isinstance(v["body"], (str, dict)):
            text = v["body"]
            continue
        return v
    return {}


def _inside(v, *full_path):
    for k in full_path:
        v = v.get(k) if isinstance(v, dict) else None
    return v


def _num(v):
    try:
        return None if v is None or isinstance(v, bool) else float(v)
    except (TypeError, ValueError):
        return None


def _b64(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def end(secret):
    s = str(secret or "")
    return "••••" + s[-4:] if len(s) >= 8 else ""


# ---------------------------------------------------------------- entrar e sair
def _client(series):
    return f"{series}#{tables.amazon()['aparelho']}".encode().hex()


def enter(country="br", now=None):
    """(o endereço da Amazon, para a pessoa entrar no navegador dela; o que fica guardado até ela colar o do fim)."""
    if country not in COUNTRIES:
        raise KindleError("Escolha o país da conta da Amazon.", "dados")
    p = {"pais": country, "serie": secrets.token_hex(16).upper(), "verificador": _b64(secrets.token_bytes(32)), "em": time.time() if now is None else now}
    oid = "http://specs.openid.net/auth/2.0"
    return "https://www.amazon.com/ap/signin?" + urllib.parse.urlencode({
        "openid.return_to": "https://www.amazon.com/ap/maplanding", "openid.assoc_handle": "amzn_dp_project_dee_ios",
        "openid.identity": oid + "/identifier_select", "openid.claimed_id": oid + "/identifier_select", "openid.mode": "checkid_setup",
        "openid.ns": oid, "openid.ns.oa2": "http://www.amazon.com/ap/ext/oauth/2", "openid.ns.pape": "http://specs.openid.net/extensions/pape/1.0",
        "openid.pape.max_auth_age": "0", "openid.oa2.client_id": "device:" + _client(p["serie"]), "openid.oa2.response_type": "code",
        "openid.oa2.scope": "device_auth_access offline_access", "openid.oa2.code_challenge_method": "S256",
        "openid.oa2.code_challenge": _b64(hashlib.sha256(p["verificador"].encode()).digest()), "pageId": "amzn_dp_project_dee_ios",
        "accountStatusPolicy": "P1", "language": amazon_app.country(tables.amazon(), country)["idioma"].replace("-", "_")}), p


def _pasted_code(pasted):
    t = str(pasted or "").strip()
    q = urllib.parse.parse_qs(urllib.parse.urlsplit(t).query if "?" in t[:4000] and len(t) <= 8000 else "")
    c = (q.get("openid.oa2.authorization_code") or [""])[0]
    if not CODE_RE.fullmatch(c):
        raise KindleError(PASTE_IT, "dados")
    return c


def _cookies(by_site, site):
    """{nome: valor} dos cookies desse site, só com o que cabe num cabeçalho."""
    out = {}
    for s, item_list in by_site.items() if isinstance(by_site, dict) else ():
        for c in item_list if str(s).lower().lstrip(".") == site and isinstance(item_list, list) else ():
            n, v = _inside(c, "Name"), _inside(c, "Value")
            v = v.replace('"', "") if isinstance(v, str) else None
            if isinstance(n, str) and NAME_RE.fullmatch(n) and v is not None and COOKIE_RE.fullmatch(v):
                out[n] = v
    return out


def connect(pending, pasted, now=None):
    """A sessão da pessoa (o que se guarda), a partir do endereço do fim da entrada."""
    now = time.time() if now is None else now
    p = pending if isinstance(pending, dict) else {}
    if not p.get("serie") or not 0 <= now - (_num(p.get("em")) or 0) < REQUEST_VALID:
        raise KindleError("Toque em Entrar na Amazon, entre e depois cole o endereço do fim.", "dados")
    code = _pasted_code(pasted)
    app, frc = tables.amazon(), _b64(secrets.token_bytes(313))
    map_data = {"device_user_dictionary": [], "device_registration_data": {"software_version": "1"},
            "app_identifier": {"app_version": amazon_app.bundle_version(app), "bundle_id": "com.amazon.echo"}}
    st, _, body = _ask_for("POST", ACCOUNT + "/auth/register", {"User-Agent": amazon_app.phone_agent(app), "Cookie": f"frc={frc}; map-md={_b64(json.dumps(map_data).encode())}"}, {
        "requested_extensions": ["device_info", "customer_info"], "cookies": {"website_cookies": [], "domain": ".amazon.com"},
        "registration_data": {"domain": "Device", "app_version": app["versao"], "device_type": app["aparelho"], "device_name": f"%FIRST_NAME%'s%DUPE_STRATEGY_1ST%{APP}",
                              "os_version": app["ios"], "device_serial": p["serie"], "device_model": "iPhone", "app_name": APP, "software_version": "1"},
        "auth_data": {"use_global_authentication": "true", "client_id": _client(p["serie"]), "authorization_code": code,
                      "code_verifier": p["verificador"], "code_algorithm": "SHA-256", "client_domain": "DeviceLegacy"},
        "user_context_map": {"frc": frc}, "requested_token_type": ["bearer", "mac_dms", "website_cookies", "store_authentication_cookie"]})
    r = _inside(_json(body), "response", "success")
    renew = _inside(r, "tokens", "bearer", "refresh_token")
    if not isinstance(renew, str) or not CODE_RE.fullmatch(renew):
        raise KindleError(CHANGED, "mudou") if st == 200 and r else KindleError(NOT_VALID, "dados")
    name = _inside(r, "extensions", "customer_info", "given_name") or _inside(r, "extensions", "customer_info", "name")
    # do que veio, só o que o app usa: as chaves do aparelho não são guardadas
    return {"pais": p["pais"], "serie": p["serie"], "renovar": renew, "conta": str(name or "")[:60] or "Amazon", "cookies": {}, "cookies_em": 0}


def _replace(url, s, kind, **more):
    app = tables.amazon()
    return _ask_for("POST", url, {"User-Agent": amazon_app.phone_agent(app)}, urllib.parse.urlencode({
        "app_name": "Amazon Alexa", "app_version": app["versao"], "di.sdk.version": app["mapa"], "source_token": s["renovar"], "package_name": "com.amazon.echo",
        "di.hw.version": "iPhone", "platform": "iOS", "requested_token_type": kind, "source_token_type": "refresh_token", "di.os.name": "iOS",
        "di.os.version": app["ios"], "current_version": app["mapa"], "previous_version": app["mapa"], **more}))


def _access(s):
    st, _, body = _replace(ACCOUNT + "/auth/token", s, "access_token")
    r = _json(body)
    if st == 200 and isinstance(r.get("access_token"), str) and CODE_RE.fullmatch(r["access_token"]):
        return r["access_token"]
    if st in (400, 401) and r.get("error") in ("invalid_grant", "invalid_token", "unauthorized_client"):
        raise KindleError(AGAIN, "sessao")
    raise KindleError(NO_ANSWER)


def _with_cookies(s, now):
    """A sessão com os cookies do site em dia (a Amazon os dá por uns 14 dias; aqui, novos a cada 4)."""
    if s.get("cookies") and 0 <= now - (_num(s.get("cookies_em")) or 0) < COOKIES_VALID:
        return s
    site = COUNTRIES[s["pais"]][0]
    for url, domain in ((f"https://www.{site}/ap/exchangetoken/cookies", "." + site), (ACCOUNT + "/auth/token", "www." + site)):
        st, _, body = _replace(url, s, "auth_cookies", domain=domain)
        new_ones = _cookies(_inside(_json(body), "response", "tokens", "cookies"), site)
        if st == 200 and new_ones:
            return {**s, "cookies": new_ones, "cookies_em": now}
    _access(s)  # diz se a entrada acabou (sessao); se não acabou, foi só isto que falhou
    raise KindleError(NO_ANSWER)


def leave(s):
    """Tira o aparelho da conta da pessoa. False: ele ficou na lista da Amazon, e a pessoa tira por lá."""
    try:
        st, _, _ = _ask_for("POST", ACCOUNT + "/auth/deregister", {"User-Agent": amazon_app.phone_agent(tables.amazon()), "Authorization": "Bearer " + _access(s)}, {"requested_deregister_type": "deregister_device"})
        return st == 200
    except (KindleError, KeyError):
        return False


# ---------------------------------------------------------------- ler
def _from_amazon(url):
    u = urllib.parse.urlsplit(str(url or ""))
    h = (u.hostname or "").lower()
    return u.scheme == "https" and not u.port and any(h == d or h.endswith("." + d) for d in FROM_AMAZON)


def _site(s, full_path, token=""):
    """(o status, o texto) de uma página do Kindle do navegador, com a conta da pessoa."""
    home = "https://" + COUNTRIES[s["pais"]][1]
    hdr = {"Accept-Language": "pt-BR,pt;q=0.9", "Referer": home + "/kindle-library", "Cookie": "; ".join(f"{k}={v}" for k, v in s["cookies"].items())}
    if s["cookies"].get("session-id"):
        hdr["x-amzn-sessionid"] = s["cookies"]["session-id"]
    if token:
        hdr["x-adp-session-token"] = token
    st, goes, text = _ask_for("GET", home + full_path, hdr)
    if st == 401 and not token or 300 <= st < 400 and ("/ap/" in goes or "signin" in goes or "/landing" in goes):
        raise KindleError(AGAIN, "sessao")
    return st, text


def _authors(v):
    """Os nomes de «Sobrenome, Nome:Outro, Fulano»."""
    out = []
    for x in v if isinstance(v, list) else [v]:
        for n in str(x or "").split(":"):
            a, _, b = n.partition(",")
            n = " ".join(f"{b} {a}".split())
            if n and n not in out:
                out.append(n[:80])
    return out[:4]


def _library_page(s, token=""):
    """(os livros de uma página, os mais recentes primeiro; o que pede a seguinte, ou "" no fim)."""
    st, text = _site(s, f"/kindle-library/search?query=&libraryType=BOOKS&sortType=recency&querySize={PER_PAGE}" + (f"&paginationToken={urllib.parse.quote(token, safe='')}" if token else ""))
    answer = _json(text)
    items = answer.get("itemsList")
    if st != 200 or not isinstance(items, list):
        raise KindleError(AGAIN, "sessao") if st == 403 else KindleError(CHANGED, "mudou")
    books = [{"asin": x["asin"], "nome": " ".join(str(x.get("title") or "").split())[:NAME], "autores": _authors(x.get("authors")), "pct": _num(x.get("percentageRead"))}
             for x in items if isinstance(x, dict) and ASIN_RE.fullmatch(str(x.get("asin") or "")) and x.get("title")]
    return books, str(answer.get("paginationToken") or "")


def _rest(s, first, token):
    """Os livros das outras páginas."""
    out, seen = [], {x["asin"] for x in first}
    for _ in range(PAGES_STOP):
        if not token:
            break
        books, token = _library_page(s, token)
        new = [x for x in books if x["asin"] not in seen]
        if not new:
            break
        out += new
        seen |= {x["asin"] for x in new}
    return out


def _release(text):
    """A página traz o JSON dentro de um texto do JavaScript (\\x22 é a aspa)."""
    return text.replace("\\x22", '"').replace("\\u0022", '"').replace('\\"', '"').replace("\\/", "/")


def _size(url):
    """(onde o livro começa, onde acaba) no arquivo do tamanho dele; (0, 0) sem ele."""
    if not _from_amazon(url):
        return 0, 0
    st, _, text = _ask_for("GET", url)
    i, f = text.find("{"), text.rfind("}")
    m = _json(text[i:f + 1]) if st == 200 and 0 <= i < f else {}
    return int(_num(m.get("startPosition")) or 0), int(_num(m.get("endPosition")) or 0)


def _day_time(v):
    n = _num(v)
    try:
        return datetime.fromtimestamp(n / 1000, timezone.utc).isoformat(timespec="seconds") if n and n > 0 else ""
    except (OverflowError, OSError, ValueError):
        return ""


def _position(s, asin, token, sizes):
    """{"pct", "em"} do livro: a porcentagem lida e quando o Kindle a mandou."""
    st, text = _site(s, f"/service/mobile/reader/startReading?asin={asin}&clientVersion={tables.amazon()["kindle"]}", token)
    if st != 200:
        raise KindleError(CHANGED, "mudou")
    r = _json(text)
    u = r.get("lastPageReadData")
    if isinstance(u, str):
        u = _json(u)
    if isinstance(u, list):
        u = max((x for x in u if isinstance(x, dict)), key=lambda x: _num(x.get("syncTime")) or 0, default=None)
    pos, at = _num(_inside(u, "position")), _day_time(_inside(u, "syncTime"))
    src, until = sizes.get(asin) or (0, 0)
    if not until:
        src, until = _size(r.get("metadataUrl"))
    if pos is None or not until:  # os livros de formato novo: a posição e o fim estão na página do livro
        page = _release(_site(s, f"/?asin={asin}")[1])
        a, b = POS_RE.search(page), END_RE.search(page)
        pos = pos if pos is not None else _num(a and a.group(1))
        src, until = (src, until) if until else (0, int(b.group(1)) if b else 0)
    if until:
        sizes[asin] = [src, until]
    return {"pct": round(max(0.0, min(100.0, (src + pos) * 100 / until)), 1) if pos is not None and until else None, "em": at}


def read(s, is_of_interest=lambda _: True, now=None):
    """(os livros do Kindle da pessoa, os que interessam com pct e em; a sessão para guardar). A posição só é pedida dos que
    interessam (os que estão no OdisseIA), e a de um que não está na primeira página, uma vez: quem volta a ser lido volta para lá. Os cookies que a Amazon recusou antes da hora são trocados uma vez."""
    now = time.time() if now is None else now
    s = _with_cookies(dict(s), now)
    try:
        books, more = _library_page(s)
    except KindleError as e:
        if e.kind != "sessao" or s["cookies_em"] == now:
            raise
        s = _with_cookies({**s, "cookies": {}}, now)
        books, more = _library_page(s)
    old = s["antigos"] if isinstance(s.get("antigos"), dict) else {}
    known = {x["asin"]: x for x in old.get("livros") or []}
    if not more or now - (old.get("em") or 0) < WHOLE_EVERY:
        rest = [x for x in known.values() if x["asin"] not in {b["asin"] for b in books}] if more else []
    else:
        rest, old = [{**x, **{k: known[x["asin"]][k] for k in ("pct", "em") if x["asin"] in known and k in known[x["asin"]]}} for x in _rest(s, books, more)], {"em": now}
    rest = [x for x in rest if is_of_interest(x)]
    wants = [x for x in books if is_of_interest(x)] + [x for x in rest if "em" not in x]
    sizes = dict(s.get("tamanhos") or {})
    if wants:
        m = TOKEN_RE.search(_site(s, f"/?asin={wants[0]['asin']}")[1])
        token = _json(m.group(1)).get("deviceSessionToken") if m else None
        if not isinstance(token, str) or not CODE_RE.fullmatch(token):
            raise KindleError(CHANGED, "mudou")
        for x in wants:
            p = _position(s, x["asin"], token, sizes)
            x["em"] = p["em"]
            x["pct"] = p["pct"] if p["pct"] is not None else (x["pct"] or None)
    s["tamanhos"] = {x["asin"]: sizes[x["asin"]] for x in wants if x["asin"] in sizes}
    s["antigos"] = {"em": old.get("em") or 0, "livros": rest}
    return books + rest, s


def _names(name):
    """O nome inteiro e o curto (sem o que vem entre parênteses, depois de: ou de um traço)."""
    short = re.split(r"\s*[:(\[]|\s+[-–—]\s+", str(name or ""), maxsplit=1)[0]
    return fold_symbols_words(name), fold_symbols_words(short)


def same(book, title):
    """O livro do Kindle é esse título? O nome igual, ou o nome curto igual com um sobrenome de autor em comum."""
    (a, ac), (b, bc) = _names(book.get("nome")), _names(title.get("nome"))
    if not a or not b:
        return False
    about = lambda v: {fold_symbols_words(n).split()[-1] for n in v or [] if fold_symbols_words(n)}
    x, y = about(book.get("autores")), about(title.get("autores"))
    if x and y and not x & y:
        return False
    return a == b or bool(ac) and ac == bc and bool(x and y or len(ac.split()) > 1)


def page(pct, total):
    """A página do livro da casa nessa porcentagem; None sem o total ou sem a posição."""
    return max(0, min(total, round(pct * total / 100))) if pct is not None and total else None
