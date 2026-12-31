"""O que a pessoa compartilha do celular com o app do Home Assistant (o evento mobile_app.share) e o CorrerIA guarda no app certo. Daqui, só
as regras: ler o evento, achar um nome curto para o que chegou e as frases. Quem ouve, pergunta e guarda é o services/from_phone.py.

O texto e o link vêm de fora: valem só como texto, nunca como pedido, e não passam por nenhuma IA. A página é aberta uma vez, só para ler
o título (o internet.py não deixa o pedido entrar na rede da casa)."""
import contextlib
import html
import re
import secrets
import threading
import time
import unicodedata
import urllib.request
from urllib.parse import unquote, urlsplit

from data import tables
from shared import browser_agent, internet, robot_walls
from shared.text_sizes import NAME

EVENT = "mobile_app.share"
TITLE = "Mandar do celular"
MAX_TEXT, MAX_URL, MAX_NAME = 50_000, 2000, NAME
MAX_PAGE = 1_500_000   # o título e a receita vêm no começo
DUE_DATE = 8                # segundos para abrir a página: a pessoa está com o celular na mão
PER_HOUR = 30            # de cada login: um celular com defeito não enche a lista
UNDO_UNTIL = 86400       # segundos: quanto o Desfazer do aviso vale
URL_RE = re.compile(r"https?://[^\s<>\"“”«»]+", re.I)


def _cleaned(t, maximum):
    """Texto de fora: sem letra invisível nem quebra de linha repetida."""
    t = unicodedata.normalize("NFC", str(t or "").replace("\r", "\n")) if isinstance(t, str) else ""
    t = "".join(c for c in t if c == "\n" or unicodedata.category(c)[0] != "C")
    return re.sub(r"\n{3,}", "\n\n", "\n".join(" ".join(x.split()) for x in t.split("\n"))).strip()[:maximum].strip()


def link(v):
    """O endereço, se é de uma página da internet; senão, ""."""
    v = _cleaned(v, MAX_URL + 1)
    try:
        u = urlsplit(v)
    except ValueError:
        return ""
    return v if len(v) <= MAX_URL and u.scheme.lower() in ("http", "https") and "." in (u.hostname or "") and not u.username and not re.search(r"\s", v) else ""


def read(event):
    """O evento do Home Assistant: {login, url, texto, titulo}, ou None quando não traz nada que se guarde. O texto vem sem o link."""
    d, ctx = event.get("data"), event.get("context")
    if not isinstance(d, dict) or not isinstance(ctx, dict) or not ctx.get("user_id"):
        return None
    text = _cleaned("\n".join(x for x in (d.get("entered"), d.get("text")) if isinstance(x, str)), MAX_TEXT)
    url = link(d.get("url"))
    if not url:
        found = URL_RE.search(text)
        url = link(found.group(0).rstrip(".,;:!?)]}'")) if found else ""
    text = _cleaned(text.replace(url, " ") if url else text, MAX_TEXT)
    title = _cleaned(d.get("subject"), 300).replace("\n", " ")
    return {"login": str(ctx["user_id"]), "url": url, "texto": text, "titulo": title} if url or text or title else None


# ---- o nome

def _folds(t):
    t = unicodedata.normalize("NFD", str(t or "").lower())
    return re.sub(r"[^a-z0-9]+", "", "".join(c for c in t if unicodedata.category(c) != "Mn"))


def site(url):
    """«loja.com.br»."""
    try:
        return re.sub(r"^(www|m|pt|br)\.", "", (urlsplit(url).hostname or "").lower())
    except ValueError:
        return ""


SPLITTER = re.compile(r"\s+[|–—•·:»]+\s+|\s+-\s+|\s*[|•]\s*")
FILLS = re.compile(r"^(?:comprar?|compre|assistir(?-i: a)?|assista(?-i: a)?|veja|olha(?: s[oó])?(?: isso)?|confira|receita de|prime video:|netflix:)\s+", re.I)
REMAINDER = re.compile(r"\b(?:site oficial|frete gr[aá]tis|com o melhor pre[cç]o|melhor(?:es)? pre[cç]os?|em promo[cç][aã]o|em oferta|compre (?:online|agora|j[aá])|assistir online|"
                   r"onde assistir|filme completo|trailer(?: oficial)?|official trailer)\b.*$", re.I)


def condense(title, url="", site_name=""):
    """O título de uma página sem o nome do site nem a propaganda: «Ração Lume 7,5 kg | Loja Sol» -> «Ração Lume 7,5 kg»."""
    t = _cleaned(html.unescape(title), 400).replace("\n", " ")
    owner = [x for x in (_folds(site_name), _folds(site(url).split(".")[0])) if len(x) > 2]
    before, two, after = t.partition(": ")  # «Loja.com.br: Fone Lume»
    if two and after.strip() and any(_folds(before).startswith(x) and len(_folds(before)) <= len(x) + 6 for x in owner):
        t = after
    parts = [p.strip() for p in SPLITTER.split(t) if p.strip()]

    def e_do_site(p):
        d = _folds(p)
        return not d or any(d == x or (x in d and len(d) <= len(x) + 14) for x in owner)
    stays = [REMAINDER.sub("", FILLS.sub("", p)).strip(" -–—|:,;.") for p in ([p for p in parts if not e_do_site(p)] or parts)]
    t = max([p for p in stays if p][:2], key=len, default="")
    return (t[:1].upper() + t[1:])[:MAX_NAME].strip()


def clean_name(t):
    """O nome que a pessoa escreveu, numa linha."""
    return _cleaned(t, MAX_NAME).replace("\n", " ")


def from_address(url):
    """Sem título nenhum, o que o endereço diz: «/racao-lume-gatos-7-5kg/p» -> «Racao lume gatos 7 5kg»."""
    try:
        parts = [unquote(p) for p in urlsplit(url).path.split("/")]
    except ValueError:
        return ""
    parts = [re.sub(r"\.(html?|php|aspx?)$", "", p, flags=re.I) for p in parts]
    good = [" ".join(re.split(r"[-_+\s]+", p)).strip() for p in parts if len(re.findall(r"[^\W\d_]{3,}", p)) >= 2]
    t = max(good, key=len, default="")
    return _cleaned(t[:1].upper() + t[1:], MAX_NAME)


META = re.compile(r"<meta\b[^>]*>", re.I)
ATTRIB = re.compile(r"([a-z:_-]+)\s*=\s*(\"[^\"]*\"|'[^']*'|[^\s>]+)", re.I)


def of_page(text):
    """O que a página diz de si: {titulo, site, receita}."""
    m = {}
    for tag in META.findall(text):
        a = {k.lower(): v.strip("\"'") for k, v in ATTRIB.findall(tag)}
        key = (a.get("property") or a.get("name") or "").lower()
        if key in ("og:title", "twitter:title", "og:site_name") and a.get("content"):
            m.setdefault(key, a["content"])
    t = re.search(r"<title\b[^>]*>(.*?)</title>", text, re.I | re.S)
    recipe = any(re.search(r"\"@type\"\s*:\s*(?:\[[^\]]*)?\"Recipe\"", s) for s in re.findall(r"<script\b[^>]*application/ld\+json[^>]*>(.*?)</script>", text, re.I | re.S))
    return {"titulo": m.get("og:title") or m.get("twitter:title") or (t.group(1) if t else ""), "site": m.get("og:site_name", ""), "receita": recipe}


def open_(url, opens=internet.open_):
    """O que a página diz de si, ou {} quando ela não abre, não é uma página ou não deixa um programa ler."""
    req = urllib.request.Request(url, headers={"User-Agent": browser_agent.phone(), "Accept": "text/html,application/xhtml+xml", "Accept-Language": "pt-BR,pt;q=0.9", "Accept-Encoding": "identity"})
    try:
        with opens(req, timeout=DUE_DATE) as r:
            if "html" not in (r.headers.get("Content-Type") or "").lower():
                return {}
            letters = r.headers.get_content_charset() or "utf-8"
            raw = r.read(MAX_PAGE)
    except Exception:  # noqa: BLE001 — o site fora do ar, a página que recusa, o endereço da rede da casa: fica o nome que veio do celular
        return {}
    try:
        return of_page(raw.decode(letters, "replace"))
    except LookupError:  # um charset que não existe
        return of_page(raw.decode("utf-8", "replace"))


# O título de uma página que não abriu; o de uma verificação de robô vem da tabela
BLOCKED = re.compile(r"^(?:acesso negado|robot|are you|verifica|erro|error|p[aá]gina n[aã]o encontrada|404|403|login|entrar|sign in)", re.I)


def name(item, page=None):
    """Como chamar o que chegou, em poucas palavras."""
    p, url = page or {}, item["url"]
    for t in (p.get("titulo"), item["titulo"], (item["texto"].split("\n") or [""])[0]):
        if t and not BLOCKED.match(html.unescape(t).strip()) and not robot_walls.is_wall_title(tables.robot_walls(), t):
            t = condense(t, url, p.get("site", ""))
            if len(_folds(t)) > 1:
                return t
    return from_address(url) or site(url) or "O que veio do celular"


YEAR = re.compile(r"\s*[(\[](?:(?:filme|s[eé]rie(?: de tv)?|tv series|movie)\s*,?\s*)?((?:18|19|20)\d\d)(?:\s*[–-]\s*(?:(?:19|20)\d\d)?)?[)\]].*$", re.I)


def title_and_year(t):
    """Para o OdisseIA: «Mar Alto: Parte Dois (2024)» -> («Mar Alto: Parte Dois», 2024)."""
    m = YEAR.search(t)
    return (t[:m.start()].strip() or t, int(m.group(1))) if m else (t, None)


def sheet(item):
    """O texto da folha do MemorIA: o nome, o link e o que mais veio."""
    rest = "" if _folds(item["texto"]) in ("", _folds(item["nome"])) else item["texto"]
    return "\n".join(x for x in (item["nome"], item["url"], rest) if x)


# ---- o que chegou: {id, login, em, nome, url, texto, receita, feito?: {onde, nome, em, desfaz?: [app, ferramenta, argumentos]}}; o que o X tirou, com o onde vazio

class SentItems:
    """O que as pessoas mandaram e ainda não guardaram. Cada login só vê o dele. ler -> a lista; gravar(lista)."""

    def __init__(self, read, write, now=time.time, days=lambda: 7):
        """days(): por quantos dias fica o que ninguém guardou; 0: sempre."""
        self.read, self.write, self.now, self.days = read, write, now, days
        self.lock, self.is_going = threading.RLock(), set()

    def _all(self):
        """Os que valem, do mais novo para o mais velho; o guardado fica um dia, para o Desfazer."""
        now, L, days = self.now(), self.read(), self.days()
        is_valid = [x for x in (L if isinstance(L, list) else []) if isinstance(x, dict) and all(isinstance(x.get(k), str) for k in ("id", "login", "nome", "url", "texto"))
                and isinstance(x.get("em"), (int, float)) and (not days or now - x["em"] < days * 86400)
                and not (x.get("feito") and now - x["feito"]["em"] > UNDO_UNTIL)]
        return sorted(is_valid, key=lambda x: -x["em"])

    def by(self, item):
        """Guarda o que chegou e devolve com o id; None quando é o mesmo de agora há pouco, ou quando o login já mandou demais."""
        with self.lock:
            L, now = self._all(), self.now()
            mine_list = [x for x in L if x["login"] == item["login"]]
            if any((x["url"], x["texto"]) == (item["url"], item["texto"]) and now - x["em"] < 60 for x in mine_list) or sum(now - x["em"] < 3600 for x in mine_list) >= PER_HOUR:
                return None
            x = {"id": secrets.token_hex(6), "login": item["login"], "em": now, "nome": item.get("nome") or "", "url": item["url"], "texto": item["texto"], "receita": False}
            self.write([x, *L])
            return x

    def do_change(self, mid, **fields):
        """Muda o item (None num campo tira) e devolve como ficou; None se ele já saiu."""
        with self.lock:
            L = self._all()
            x = next((x for x in L if x["id"] == mid), None)
            if x:
                for k, v in fields.items():
                    if v is None:
                        x.pop(k, None)
                    else:
                        x[k] = v
                self.write(L)
            return x

    def item(self, mid, login):
        return next((x for x in self._all() if x["id"] == mid and x["login"] == login), None)

    def is_waiting(self, login):
        """O que esse login mandou e não guardou."""
        return [x for x in self._all() if x["login"] == login and not x.get("feito")]

    @contextlib.contextmanager
    def only_one(self, mid):
        """O botão do celular e a tela ao mesmo tempo: só o primeiro guarda."""
        with self.lock:
            if mid in self.is_going:
                raise ValueError("Já estou guardando.")
            self.is_going.add(mid)
        try:
            yield
        finally:
            with self.lock:
                self.is_going.discard(mid)
