"""
em que ponto do livro cada pessoa parou no Kindle. A Amazon não tem caminho oficial: o app entra na conta como um aparelho dela (o
mesmo jeito da Alexa no CorrerIA: a pessoa entra no site da Amazon, a senha não passa por aqui, e fica só o código do aparelho) e lê o
que o Kindle do navegador lê: os livros mais recentes e a posição de cada um. Só lê. A posição vem em porcentagem; a página sai do
total do livro no OdisseIA. As ideias dos endereços são de silvercj/ha-kindle-reading e minholi/omakindle (MIT). Só a biblioteca
padrão; quem guarda (600), casa com os títulos e muda a página é o server.py."""
import base64
import hashlib
import http.client
import json
import re
import secrets
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

PAISES = {"br": ("amazon.com.br", "ler.amazon.com.br", "pt_BR"), "us": ("amazon.com", "read.amazon.com", "en_US")}
TIPO = "A2IVLV5VM2W81"  # o aplicativo da Alexa para iPhone, como no alexa.py do CorrerIA: a Amazon troca o código dele por cookies do site
APP, VERSAO, MAPA, IOS = "OdisseIA", "2.2.798175.0", "6.20.0", "27.3.1"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/152.0.0.0 Safari/537.36"
UA_APP = f"AmazonWebView/Amazon Alexa/{VERSAO}/iOS/{IOS}/iPhone"
CONTA = "https://api.amazon.com"
CLIENTE = "20000100"  # a versão do leitor que o endereço da posição pede
TEMPO, MAX = 20, 8 * 1024 * 1024
PEDIDO_VALE = 3600
COOKIES_VALEM = 4 * 86400
LIVROS = 10  # os mais recentes que a biblioteca devolve
# onde fica o tamanho do livro (metadataUrl): sem cookie, e só nos endereços da Amazon
DA_AMAZON = ("amazon.com", "amazon.com.br", "amazonaws.com", "media-amazon.com", "ssl-images-amazon.com")
CODIGO_RE = re.compile(r"[\x21-\x7e]{1,8000}")
COOKIE_RE = re.compile(r"[\x20-\x3a\x3c-\x7e]{0,8000}")
NOME_RE = re.compile(r"[A-Za-z0-9_.-]{1,80}")
ASIN_RE = re.compile(r"[A-Z0-9]{10}")
TOKEN_RE = re.compile(r"var\s+deviceToken\s*=\s*(\{.*?\})\s*;", re.S)
POS_RE = re.compile(r'"mostRecentPositionRead"\s*:\s*(\d+)')
FIM_RE = re.compile(r'"endReadingPosition"\s*:\s*(?:\{[^{}]*?"(?:position|value|pos)"\s*:\s*)?"?(\d+)')

DE_NOVO = "A Amazon pediu para entrar de novo."
SEM_RESPOSTA = "A Amazon não respondeu. Tente mais tarde."
MUDOU = "A Amazon mudou o Kindle do navegador, e a página não foi lida. O resto continua funcionando."
NAO_VALE = "Esse endereço da Amazon não vale mais. Toque em Entrar na Amazon de novo e cole o endereço novo."
COLE = "Cole o endereço da página do fim, que tem openid.oa2.authorization_code."


class ErroKindle(ValueError):
    """tipo: sessao (entrar de novo), dados (o que foi colado não vale), mudou (a Amazon mudou) ou rede (tenta de novo depois)."""

    def __init__(self, msg, tipo="rede"):
        super().__init__(msg)
        self.tipo = tipo


class _SemDesvio(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_a, **_k):  # os cookies da conta não vão atrás de um desvio
        return None


_abridor = urllib.request.build_opener(_SemDesvio)


def _abrir(metodo, url, cab, corpo):
    """(o status, para onde desvia, o corpo) de um pedido à Amazon."""
    try:
        r = _abridor.open(urllib.request.Request(url, data=corpo, method=metodo, headers=cab), timeout=TEMPO)
    except urllib.error.HTTPError as e:
        r = e
    with r:
        return r.status, r.headers.get("Location") or "", r.read(MAX + 1)


ABRIR = _abrir  # os testes trocam


def _pedir(metodo, url, cab=None, corpo=None):
    if isinstance(corpo, dict):
        corpo, cab = json.dumps(corpo).encode(), {**(cab or {}), "Content-Type": "application/json"}
    elif isinstance(corpo, str):
        corpo, cab = corpo.encode(), {**(cab or {}), "Content-Type": "application/x-www-form-urlencoded"}
    try:
        st, vai, b = ABRIR(metodo, url, {"User-Agent": UA, "Accept": "application/json, text/plain, */*", **(cab or {})}, corpo)
    except (OSError, http.client.HTTPException, ValueError):
        raise ErroKindle(SEM_RESPOSTA) from None
    if st == 429 or st >= 500:
        raise ErroKindle(SEM_RESPOSTA)
    if len(b) > MAX:
        raise ErroKindle(MUDOU, "mudou")
    return st, vai, b.decode("utf-8", "replace")


def _json(texto):
    """O objeto da resposta ({} quando não é um); o que vem embrulhado em «body» sai do embrulho."""
    for _ in range(2):
        try:
            v = json.loads(texto) if isinstance(texto, str) else texto
        except ValueError:
            return {}
        if not isinstance(v, dict):
            return {}
        if "body" in v and len(v) <= 3 and isinstance(v["body"], (str, dict)):
            texto = v["body"]
            continue
        return v
    return {}


def _dentro(v, *caminho):
    for k in caminho:
        v = v.get(k) if isinstance(v, dict) else None
    return v


def _num(v):
    try:
        return None if v is None or isinstance(v, bool) else float(v)
    except (TypeError, ValueError):
        return None


def _b64(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def fim(segredo):
    s = str(segredo or "")
    return "••••" + s[-4:] if len(s) >= 8 else ""


# ---------------------------------------------------------------- entrar e sair
def _cliente(serie):
    return f"{serie}#{TIPO}".encode().hex()


def entrar(pais="br", agora=None):
    """(o endereço da Amazon, para a pessoa entrar no navegador dela; o que fica guardado até ela colar o do fim)."""
    if pais not in PAISES:
        raise ErroKindle("Escolha o país da conta da Amazon.", "dados")
    p = {"pais": pais, "serie": secrets.token_hex(16).upper(), "verificador": _b64(secrets.token_bytes(32)), "em": time.time() if agora is None else agora}
    oid = "http://specs.openid.net/auth/2.0"
    return "https://www.amazon.com/ap/signin?" + urllib.parse.urlencode({
        "openid.return_to": "https://www.amazon.com/ap/maplanding", "openid.assoc_handle": "amzn_dp_project_dee_ios",
        "openid.identity": oid + "/identifier_select", "openid.claimed_id": oid + "/identifier_select", "openid.mode": "checkid_setup",
        "openid.ns": oid, "openid.ns.oa2": "http://www.amazon.com/ap/ext/oauth/2", "openid.ns.pape": "http://specs.openid.net/extensions/pape/1.0",
        "openid.pape.max_auth_age": "0", "openid.oa2.client_id": "device:" + _cliente(p["serie"]), "openid.oa2.response_type": "code",
        "openid.oa2.scope": "device_auth_access offline_access", "openid.oa2.code_challenge_method": "S256",
        "openid.oa2.code_challenge": _b64(hashlib.sha256(p["verificador"].encode()).digest()), "pageId": "amzn_dp_project_dee_ios",
        "accountStatusPolicy": "P1", "language": PAISES[pais][2]}), p


def _codigo_colado(colado):
    t = str(colado or "").strip()
    q = urllib.parse.parse_qs(urllib.parse.urlsplit(t).query if "?" in t[:4000] and len(t) <= 8000 else "")
    c = (q.get("openid.oa2.authorization_code") or [""])[0]
    if not CODIGO_RE.fullmatch(c):
        raise ErroKindle(COLE, "dados")
    return c


def _cookies(por_site, site):
    """{nome: valor} dos cookies desse site, só com o que cabe num cabeçalho."""
    out = {}
    for s, lista in por_site.items() if isinstance(por_site, dict) else ():
        for c in lista if str(s).lower().lstrip(".") == site and isinstance(lista, list) else ():
            n, v = _dentro(c, "Name"), _dentro(c, "Value")
            v = v.replace('"', "") if isinstance(v, str) else None
            if isinstance(n, str) and NOME_RE.fullmatch(n) and v is not None and COOKIE_RE.fullmatch(v):
                out[n] = v
    return out


def conectar(pendente, colado, agora=None):
    """A sessão da pessoa (o que se guarda), a partir do endereço do fim da entrada."""
    agora = time.time() if agora is None else agora
    p = pendente if isinstance(pendente, dict) else {}
    if not p.get("serie") or not 0 <= agora - (_num(p.get("em")) or 0) < PEDIDO_VALE:
        raise ErroKindle("Toque em Entrar na Amazon, entre e depois cole o endereço do fim.", "dados")
    codigo = _codigo_colado(colado)
    frc = _b64(secrets.token_bytes(313))
    mapa = {"device_user_dictionary": [], "device_registration_data": {"software_version": "1"},
            "app_identifier": {"app_version": VERSAO.rsplit(".", 1)[0], "bundle_id": "com.amazon.echo"}}
    st, _, corpo = _pedir("POST", CONTA + "/auth/register", {"User-Agent": UA_APP, "Cookie": f"frc={frc}; map-md={_b64(json.dumps(mapa).encode())}"}, {
        "requested_extensions": ["device_info", "customer_info"], "cookies": {"website_cookies": [], "domain": ".amazon.com"},
        "registration_data": {"domain": "Device", "app_version": VERSAO, "device_type": TIPO, "device_name": f"%FIRST_NAME%'s%DUPE_STRATEGY_1ST%{APP}",
                              "os_version": IOS, "device_serial": p["serie"], "device_model": "iPhone", "app_name": APP, "software_version": "1"},
        "auth_data": {"use_global_authentication": "true", "client_id": _cliente(p["serie"]), "authorization_code": codigo,
                      "code_verifier": p["verificador"], "code_algorithm": "SHA-256", "client_domain": "DeviceLegacy"},
        "user_context_map": {"frc": frc}, "requested_token_type": ["bearer", "mac_dms", "website_cookies", "store_authentication_cookie"]})
    r = _dentro(_json(corpo), "response", "success")
    renovar = _dentro(r, "tokens", "bearer", "refresh_token")
    if not isinstance(renovar, str) or not CODIGO_RE.fullmatch(renovar):
        raise ErroKindle(MUDOU, "mudou") if st == 200 and r else ErroKindle(NAO_VALE, "dados")
    nome = _dentro(r, "extensions", "customer_info", "given_name") or _dentro(r, "extensions", "customer_info", "name")
    # do que veio, só o que o app usa: as chaves do aparelho não são guardadas
    return {"pais": p["pais"], "serie": p["serie"], "renovar": renovar, "conta": str(nome or "")[:60] or "Amazon", "cookies": {}, "cookies_em": 0}


def _trocar(url, s, tipo, **mais):
    return _pedir("POST", url, {"User-Agent": UA_APP}, urllib.parse.urlencode({
        "app_name": "Amazon Alexa", "app_version": VERSAO, "di.sdk.version": MAPA, "source_token": s["renovar"], "package_name": "com.amazon.echo",
        "di.hw.version": "iPhone", "platform": "iOS", "requested_token_type": tipo, "source_token_type": "refresh_token", "di.os.name": "iOS",
        "di.os.version": IOS, "current_version": MAPA, "previous_version": MAPA, **mais}))


def _acesso(s):
    st, _, corpo = _trocar(CONTA + "/auth/token", s, "access_token")
    r = _json(corpo)
    if st == 200 and isinstance(r.get("access_token"), str) and CODIGO_RE.fullmatch(r["access_token"]):
        return r["access_token"]
    if st in (400, 401) and r.get("error") in ("invalid_grant", "invalid_token", "unauthorized_client"):
        raise ErroKindle(DE_NOVO, "sessao")
    raise ErroKindle(SEM_RESPOSTA)


def _com_cookies(s, agora):
    """A sessão com os cookies do site em dia (a Amazon os dá por uns 14 dias; aqui, novos a cada 4)."""
    if s.get("cookies") and 0 <= agora - (_num(s.get("cookies_em")) or 0) < COOKIES_VALEM:
        return s
    site = PAISES[s["pais"]][0]
    for url, dominio in ((f"https://www.{site}/ap/exchangetoken/cookies", "." + site), (CONTA + "/auth/token", "www." + site)):
        st, _, corpo = _trocar(url, s, "auth_cookies", domain=dominio)
        novos = _cookies(_dentro(_json(corpo), "response", "tokens", "cookies"), site)
        if st == 200 and novos:
            return {**s, "cookies": novos, "cookies_em": agora}
    _acesso(s)  # diz se a entrada acabou (sessao); se não acabou, foi só isto que falhou
    raise ErroKindle(SEM_RESPOSTA)


def sair(s):
    """Tira o aparelho da conta da pessoa. False: ele ficou na lista da Amazon, e a pessoa tira por lá."""
    try:
        st, _, _ = _pedir("POST", CONTA + "/auth/deregister", {"User-Agent": UA_APP, "Authorization": "Bearer " + _acesso(s)}, {"requested_deregister_type": "deregister_device"})
        return st == 200
    except (ErroKindle, KeyError):
        return False


# ---------------------------------------------------------------- ler
def _da_amazon(url):
    u = urllib.parse.urlsplit(str(url or ""))
    h = (u.hostname or "").lower()
    return u.scheme == "https" and not u.port and any(h == d or h.endswith("." + d) for d in DA_AMAZON)


def _site(s, caminho, token=""):
    """(o status, o texto) de uma página do Kindle do navegador, com a conta da pessoa."""
    casa = "https://" + PAISES[s["pais"]][1]
    cab = {"Accept-Language": "pt-BR,pt;q=0.9", "Referer": casa + "/kindle-library", "Cookie": "; ".join(f"{k}={v}" for k, v in s["cookies"].items())}
    if s["cookies"].get("session-id"):
        cab["x-amzn-sessionid"] = s["cookies"]["session-id"]
    if token:
        cab["x-adp-session-token"] = token
    st, vai, texto = _pedir("GET", casa + caminho, cab)
    if st == 401 and not token or 300 <= st < 400 and ("/ap/" in vai or "signin" in vai or "/landing" in vai):
        raise ErroKindle(DE_NOVO, "sessao")
    return st, texto


def _autores(v):
    """Os nomes de «Sobrenome, Nome:Outro, Fulano»."""
    out = []
    for x in v if isinstance(v, list) else [v]:
        for n in str(x or "").split(":"):
            a, _, b = n.partition(",")
            n = " ".join(f"{b} {a}".split())
            if n and n not in out:
                out.append(n[:80])
    return out[:4]


def _livros(s):
    st, texto = _site(s, f"/kindle-library/search?query=&libraryType=BOOKS&sortType=recency&querySize={LIVROS}")
    itens = _json(texto).get("itemsList")
    if st != 200 or not isinstance(itens, list):
        raise ErroKindle(DE_NOVO, "sessao") if st == 403 else ErroKindle(MUDOU, "mudou")
    return [{"asin": x["asin"], "nome": " ".join(str(x.get("title") or "").split())[:200], "autores": _autores(x.get("authors")), "pct": _num(x.get("percentageRead"))}
            for x in itens[:LIVROS] if isinstance(x, dict) and ASIN_RE.fullmatch(str(x.get("asin") or "")) and x.get("title")]


def _solta(texto):
    """A página traz o JSON dentro de um texto do JavaScript (\\x22 é a aspa)."""
    return texto.replace("\\x22", '"').replace("\\u0022", '"').replace('\\"', '"').replace("\\/", "/")


def _tamanho(url):
    """(onde o livro começa, onde acaba) no arquivo do tamanho dele; (0, 0) sem ele."""
    if not _da_amazon(url):
        return 0, 0
    st, _, texto = _pedir("GET", url)
    i, f = texto.find("{"), texto.rfind("}")
    m = _json(texto[i:f + 1]) if st == 200 and 0 <= i < f else {}
    return int(_num(m.get("startPosition")) or 0), int(_num(m.get("endPosition")) or 0)


def _dia_hora(v):
    n = _num(v)
    try:
        return datetime.fromtimestamp(n / 1000, timezone.utc).isoformat(timespec="seconds") if n and n > 0 else ""
    except (OverflowError, OSError, ValueError):
        return ""


def _posicao(s, asin, token, tamanhos):
    """{"pct", "em"} do livro: a porcentagem lida e quando o Kindle a mandou."""
    st, texto = _site(s, f"/service/mobile/reader/startReading?asin={asin}&clientVersion={CLIENTE}", token)
    if st != 200:
        raise ErroKindle(MUDOU, "mudou")
    r = _json(texto)
    u = r.get("lastPageReadData")
    if isinstance(u, str):
        u = _json(u)
    if isinstance(u, list):
        u = max((x for x in u if isinstance(x, dict)), key=lambda x: _num(x.get("syncTime")) or 0, default=None)
    pos, em = _num(_dentro(u, "position")), _dia_hora(_dentro(u, "syncTime"))
    de, ate = tamanhos.get(asin) or (0, 0)
    if not ate:
        de, ate = _tamanho(r.get("metadataUrl"))
    if pos is None or not ate:  # os livros de formato novo: a posição e o fim estão na página do livro
        pagina = _solta(_site(s, f"/?asin={asin}")[1])
        a, b = POS_RE.search(pagina), FIM_RE.search(pagina)
        pos = pos if pos is not None else _num(a and a.group(1))
        de, ate = (de, ate) if ate else (0, int(b.group(1)) if b else 0)
    if ate:
        tamanhos[asin] = [de, ate]
    return {"pct": round(max(0.0, min(100.0, (de + pos) * 100 / ate)), 1) if pos is not None and ate else None, "em": em}


def ler(s, interessa=lambda _: True, agora=None):
    """(os livros recentes do Kindle da pessoa, cada um com pct e em; a sessão para guardar). A posição só é pedida dos que
    interessam (os que estão no OdisseIA). Os cookies que a Amazon recusou antes da hora são trocados uma vez."""
    agora = time.time() if agora is None else agora
    s = _com_cookies(dict(s), agora)
    try:
        livros = _livros(s)
    except ErroKindle as e:
        if e.tipo != "sessao" or s["cookies_em"] == agora:
            raise
        s = _com_cookies({**s, "cookies": {}}, agora)
        livros = _livros(s)
    quer = [x for x in livros if interessa(x)]
    tamanhos = dict(s.get("tamanhos") or {})
    if quer:
        m = TOKEN_RE.search(_site(s, f"/?asin={quer[0]['asin']}")[1])
        token = _json(m.group(1)).get("deviceSessionToken") if m else None
        if not isinstance(token, str) or not CODIGO_RE.fullmatch(token):
            raise ErroKindle(MUDOU, "mudou")
        for x in quer:
            p = _posicao(s, x["asin"], token, tamanhos)
            x["em"] = p["em"]
            x["pct"] = p["pct"] if p["pct"] is not None else (x["pct"] or None)
    s["tamanhos"] = {x["asin"]: tamanhos[x["asin"]] for x in quer if x["asin"] in tamanhos}
    return livros, s


# ---------------------------------------------------------------- casar com os títulos da casa
def _norma(t):
    t = unicodedata.normalize("NFKD", str(t or "").lower())
    return " ".join(re.findall(r"[a-z0-9]+", "".join(c for c in t if not unicodedata.combining(c))))


def _nomes(nome):
    """O nome inteiro e o curto (sem o que vem entre parênteses, depois de: ou de um traço)."""
    curto = re.split(r"\s*[:(\[]|\s+[-–—]\s+", str(nome or ""), maxsplit=1)[0]
    return _norma(nome), _norma(curto)


def mesmo(livro, titulo):
    """O livro do Kindle é esse título? O nome igual, ou o nome curto igual com um sobrenome de autor em comum."""
    (a, ac), (b, bc) = _nomes(livro.get("nome")), _nomes(titulo.get("nome"))
    if not a or not b:
        return False
    sobre = lambda v: {_norma(n).split()[-1] for n in v or [] if _norma(n)}
    x, y = sobre(livro.get("autores")), sobre(titulo.get("autores"))
    if x and y and not x & y:
        return False
    return a == b or bool(ac) and ac == bc and bool(x and y or len(ac.split()) > 1)


def pagina(pct, total):
    """A página do livro da casa nessa porcentagem; None sem o total ou sem a posição."""
    return max(0, min(total, round(pct * total / 100))) if pct is not None and total else None
