"""Abrir uma página da internet, só em endereço conferido."""
import html as html_mod
import http.cookiejar
import json
import re
import urllib.request

from search import queue
import settings
from shared import internet

NAVEGADOR = "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0 Mobile Safari/537.36"


ACEITA = "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8"


internet.REDE_LOCAL_TESTE = settings.REDE_LOCAL_TESTE
_abridor_dados = internet.abridor()


def _le(r, limite=None):
    """O corpo de uma resposta da rede. A que chega cortada no meio (o http.client.IncompleteRead, que não é um OSError) conta como a conexão que
    caiu. Uma do SerpApi, assim, parava a busca inteira e tirava os preços de antes."""
    try:
        dado = r.read() if limite is None else r.read(limite)
    except http.client.HTTPException as e:
        raise OSError(f"resposta cortada: {e}") from e
    if limite is not None and len(dado) < limite and getattr(r, "length", None):  # Com um limite, o read não reclama do que falta
        raise OSError(f"resposta cortada: faltaram {r.length} bytes")
    return dado


def baixar(url, limite, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": NAVEGADOR, "Accept": ACEITA, "Accept-Language": "pt-BR,pt;q=0.9"})
    try:
        with _abridor_dados.open(req, timeout=timeout) as r:
            tipo = (r.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            dado = _le(r, limite + 1)
    except OSError:
        queue._conta_fonte(False)
        raise
    queue._conta_fonte(True)
    if len(dado) > limite:
        raise ValueError("arquivo grande demais")
    return dado, tipo


def robots_regras(txt):
    """As regras do robots.txt que valem para qualquer programa (User-agent: *)."""
    grupos, atual, ua_antes = [], None, False
    for linha in str(txt or "").splitlines():
        lin = linha.split("#", 1)[0].strip()
        if ":" not in lin:
            continue
        k, v = (x.strip() for x in lin.split(":", 1))
        k = k.lower()
        if k == "user-agent":
            if not ua_antes:
                atual = {"ua": [], "regras": []}
                grupos.append(atual)
            atual["ua"].append(v.lower())
            ua_antes = True
            continue
        ua_antes = False
        if k in ("allow", "disallow") and atual is not None:
            atual["regras"].append((k, v))
    return [r for g in grupos if "*" in g["ua"] for r in g["regras"]]


def robots_permite(regras, caminho):
    melhor = None
    for k, v in regras:
        if not v:
            continue
        padrao = "^" + re.escape(v).replace(r"\*", ".*").replace(r"\$", "$")
        if re.match(padrao, caminho) and (melhor is None or len(v) > melhor[0] or (len(v) == melhor[0] and k == "allow")):
            melhor = (len(v), k)
    return melhor is None or melhor[1] == "allow"


def http_json(url, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": NAVEGADOR, "Accept": "application/json", "Accept-Language": "pt-BR,pt;q=0.9"})
    try:
        with _abridor_dados.open(req, timeout=timeout) as r:  # o site da loja: só a internet
            d = _le(r, 4_000_000)
    except OSError:
        queue._conta_fonte(False)  # A loja que não respondeu não vira «não achei»
        raise
    queue._conta_fonte(True)
    return json.loads(d.decode("utf-8") or "null")


def http_post_json(url, corpo, timeout=20):
    req = urllib.request.Request(url, data=json.dumps(corpo).encode("utf-8"), method="POST", headers={
        "User-Agent": NAVEGADOR, "Accept": "application/json", "Content-Type": "application/json", "Accept-Language": "pt-BR,pt;q=0.9"})
    try:
        with _abridor_dados.open(req, timeout=timeout) as r:  # o site da loja: só a internet
            d = _le(r, 4_000_000)
    except OSError:
        queue._conta_fonte(False)
        raise
    queue._conta_fonte(True)
    return json.loads(d.decode("utf-8") or "null")


# páginas guardam os cookies que o próprio site manda (como um navegador comum faz entre um redirecionamento e outro)
_abridor = internet.abridor(http.cookiejar.CookieJar())


def pagina_resp(url, timeout=20):
    """(texto, código HTTP, endereço final depois dos redirecionamentos, cabeçalhos)."""
    req = urllib.request.Request(url, headers={"User-Agent": NAVEGADOR, "Accept": ACEITA, "Accept-Language": "pt-BR,pt;q=0.9"})
    with _abridor.open(req, timeout=timeout) as r:
        dado = _le(r, 4 * 1024 * 1024 + 1)
        return dado.decode("utf-8", "ignore"), getattr(r, "status", 200), r.geturl(), r.headers


def pagina_txt(url):
    return pagina_resp(url)[0]


ROBO_FORTE = re.compile(r"(?i)<title>\s*just a moment|cf_chl_opt|attention required! \| cloudflare|captcha-delivery\.com|px-captcha")
ROBO_FRACO = re.compile(r"(?i)cf-chl|challenge-platform|awswaf|_incapsula_resource|captcha|turnstile|document\.cookie\s*=|verify you are human"
                        r"|verifique se (?:você|voce) é humano|are you a robot")


def pede_robo(txt, cab=None):
    """A página é uma verificação de robô (Cloudflare, AWS WAF, Imperva, DataDome…)? O add-on não tenta passar por ela."""
    h = {k.lower(): str(v).lower() for k, v in (cab.items() if cab else [])}
    if h.get("x-amzn-waf-action") or h.get("cf-mitigated") == "challenge":
        return True
    return bool(ROBO_FORTE.search(txt[:60000])) or (len(txt) < 20000 and bool(ROBO_FRACO.search(txt)))


def redireciona_para(txt, base):
    """Página quase vazia que só manda para outro endereço (meta refresh ou location em JS): o endereço."""
    m = re.search(r"""(?i)<meta[^>]+http-equiv=["']?refresh["']?[^>]*content=["']?\s*\d*\s*;?\s*url\s*=\s*['"]?([^"'>\s]+)""", txt) \
        or re.search(r"""(?:window|document|top|self)\.location(?:\.href)?\s*=\s*["']([^"']+)["']|location\.(?:replace|assign)\(\s*["']([^"']+)["']""", txt)
    if not m:
        return None
    alvo = next(g for g in m.groups() if g)
    return urllib.parse.urljoin(base, html_mod.unescape(alvo))


def resumo_vazia(txt, cod, cab):
    """"código 202, 0 bytes, servidor CloudFront": o que dá para saber de uma página que veio vazia."""
    srv = str((cab.get("Server") if cab else "") or "").strip()[:20]
    return f"código {cod}, {len(txt.encode())} bytes" + (f", servidor {srv}" if srv else "")
