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
from shared import internet, robot_walls

EVENTO = "mobile_app.share"
TITULO = "Mandar do celular"
MAX_TEXTO, MAX_URL, MAX_NOME = 4000, 2000, 120
MAX_PAGINA = 1_500_000   # o título e a receita vêm no começo
PRAZO = 8                # segundos para abrir a página: a pessoa está com o celular na mão
GUARDA_DIAS = 7          # o que ninguém guardou sai
MAX_GUARDADOS = 60
POR_HORA = 30            # de cada login: um celular com defeito não enche a lista
DESFAZ_ATE = 86400       # segundos: quanto o Desfazer do aviso vale
URL_RE = re.compile(r"https?://[^\s<>\"“”«»]+", re.I)
NAVEGADOR = "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Mobile Safari/537.36"


def _limpo(t, maximo):
    """Texto de fora: sem letra invisível nem quebra de linha repetida."""
    t = unicodedata.normalize("NFC", str(t or "").replace("\r", "\n")) if isinstance(t, str) else ""
    t = "".join(c for c in t if c == "\n" or unicodedata.category(c)[0] != "C")
    return re.sub(r"\n{3,}", "\n\n", "\n".join(" ".join(x.split()) for x in t.split("\n"))).strip()[:maximo].strip()


def link(v):
    """O endereço, se é de uma página da internet; senão, ""."""
    v = _limpo(v, MAX_URL + 1)
    try:
        u = urlsplit(v)
    except ValueError:
        return ""
    return v if len(v) <= MAX_URL and u.scheme.lower() in ("http", "https") and "." in (u.hostname or "") and not u.username and not re.search(r"\s", v) else ""


def ler(evento):
    """O evento do Home Assistant: {login, url, texto, titulo}, ou None quando não traz nada que se guarde. O texto vem sem o link."""
    d, ctx = evento.get("data"), evento.get("context")
    if not isinstance(d, dict) or not isinstance(ctx, dict) or not ctx.get("user_id"):
        return None
    texto = _limpo("\n".join(x for x in (d.get("entered"), d.get("text")) if isinstance(x, str)), MAX_TEXTO)
    url = link(d.get("url"))
    if not url:
        achado = URL_RE.search(texto)
        url = link(achado.group(0).rstrip(".,;:!?)]}'")) if achado else ""
    texto = _limpo(texto.replace(url, " ") if url else texto, MAX_TEXTO)
    titulo = _limpo(d.get("subject"), 300).replace("\n", " ")
    return {"login": str(ctx["user_id"]), "url": url, "texto": texto, "titulo": titulo} if url or texto or titulo else None


# ---- o nome

def _dobra(t):
    t = unicodedata.normalize("NFD", str(t or "").lower())
    return re.sub(r"[^a-z0-9]+", "", "".join(c for c in t if unicodedata.category(c) != "Mn"))


def site(url):
    """«loja.com.br»."""
    try:
        return re.sub(r"^(www|m|pt|br)\.", "", (urlsplit(url).hostname or "").lower())
    except ValueError:
        return ""


SEPARA = re.compile(r"\s+[|–—•·:»]+\s+|\s+-\s+|\s*[|•]\s*")
ENCHE = re.compile(r"^(?:comprar?|compre|assistir(?-i: a)?|assista(?-i: a)?|veja|olha(?: s[oó])?(?: isso)?|confira|receita de|prime video:|netflix:)\s+", re.I)
SOBRA = re.compile(r"\b(?:site oficial|frete gr[aá]tis|com o melhor pre[cç]o|melhor(?:es)? pre[cç]os?|em promo[cç][aã]o|em oferta|compre (?:online|agora|j[aá])|assistir online|"
                   r"onde assistir|filme completo|trailer(?: oficial)?|official trailer)\b.*$", re.I)


def enxuga(titulo, url="", nome_do_site=""):
    """O título de uma página sem o nome do site nem a propaganda: «Ração Lume 7,5 kg | Loja Sol» -> «Ração Lume 7,5 kg»."""
    t = _limpo(html.unescape(titulo), 400).replace("\n", " ")
    dono = [x for x in (_dobra(nome_do_site), _dobra(site(url).split(".")[0])) if len(x) > 2]
    antes, dois, depois = t.partition(": ")  # «Loja.com.br: Fone Lume»
    if dois and depois.strip() and any(_dobra(antes).startswith(x) and len(_dobra(antes)) <= len(x) + 6 for x in dono):
        t = depois
    partes = [p.strip() for p in SEPARA.split(t) if p.strip()]

    def e_do_site(p):
        d = _dobra(p)
        return not d or any(d == x or (x in d and len(d) <= len(x) + 14) for x in dono)
    fica = [SOBRA.sub("", ENCHE.sub("", p)).strip(" -–—|:,;.") for p in ([p for p in partes if not e_do_site(p)] or partes)]
    t = max([p for p in fica if p][:2], key=len, default="")
    return (t[:1].upper() + t[1:])[:MAX_NOME].strip()


def limpa_nome(t):
    """O nome que a pessoa escreveu, numa linha."""
    return _limpo(t, MAX_NOME).replace("\n", " ")


def do_endereco(url):
    """Sem título nenhum, o que o endereço diz: «/racao-lume-gatos-7-5kg/p» -> «Racao lume gatos 7 5kg»."""
    try:
        partes = [unquote(p) for p in urlsplit(url).path.split("/")]
    except ValueError:
        return ""
    partes = [re.sub(r"\.(html?|php|aspx?)$", "", p, flags=re.I) for p in partes]
    boas = [" ".join(re.split(r"[-_+\s]+", p)).strip() for p in partes if len(re.findall(r"[^\W\d_]{3,}", p)) >= 2]
    t = max(boas, key=len, default="")
    return _limpo(t[:1].upper() + t[1:], MAX_NOME)


META = re.compile(r"<meta\b[^>]*>", re.I)
ATRIB = re.compile(r"([a-z:_-]+)\s*=\s*(\"[^\"]*\"|'[^']*'|[^\s>]+)", re.I)


def da_pagina(texto):
    """O que a página diz de si: {titulo, site, receita}."""
    m = {}
    for tag in META.findall(texto):
        a = {k.lower(): v.strip("\"'") for k, v in ATRIB.findall(tag)}
        chave = (a.get("property") or a.get("name") or "").lower()
        if chave in ("og:title", "twitter:title", "og:site_name") and a.get("content"):
            m.setdefault(chave, a["content"])
    t = re.search(r"<title\b[^>]*>(.*?)</title>", texto, re.I | re.S)
    receita = any(re.search(r"\"@type\"\s*:\s*(?:\[[^\]]*)?\"Recipe\"", s) for s in re.findall(r"<script\b[^>]*application/ld\+json[^>]*>(.*?)</script>", texto, re.I | re.S))
    return {"titulo": m.get("og:title") or m.get("twitter:title") or (t.group(1) if t else ""), "site": m.get("og:site_name", ""), "receita": receita}


def abrir(url, abre=internet.abrir):
    """O que a página diz de si, ou {} quando ela não abre, não é uma página ou não deixa um programa ler."""
    req = urllib.request.Request(url, headers={"User-Agent": NAVEGADOR, "Accept": "text/html,application/xhtml+xml", "Accept-Language": "pt-BR,pt;q=0.9", "Accept-Encoding": "identity"})
    try:
        with abre(req, timeout=PRAZO) as r:
            if "html" not in (r.headers.get("Content-Type") or "").lower():
                return {}
            letras = r.headers.get_content_charset() or "utf-8"
            bruto = r.read(MAX_PAGINA)
    except Exception:  # noqa: BLE001 — o site fora do ar, a página que recusa, o endereço da rede da casa: fica o nome que veio do celular
        return {}
    try:
        return da_pagina(bruto.decode(letras, "replace"))
    except LookupError:  # um charset que não existe
        return da_pagina(bruto.decode("utf-8", "replace"))


# O título de uma página que não abriu; o de uma verificação de robô vem da tabela
BARRADO = re.compile(r"^(?:acesso negado|robot|are you|verifica|erro|error|p[aá]gina n[aã]o encontrada|404|403|login|entrar|sign in)", re.I)


def nome(item, pagina=None):
    """Como chamar o que chegou, em poucas palavras."""
    p, url = pagina or {}, item["url"]
    for t in (p.get("titulo"), item["titulo"], (item["texto"].split("\n") or [""])[0]):
        if t and not BARRADO.match(html.unescape(t).strip()) and not robot_walls.is_wall_title(tables.robot_walls(), t):
            t = enxuga(t, url, p.get("site", ""))
            if len(_dobra(t)) > 1:
                return t
    return do_endereco(url) or site(url) or "O que veio do celular"


ANO = re.compile(r"\s*[(\[](?:(?:filme|s[eé]rie(?: de tv)?|tv series|movie)\s*,?\s*)?((?:18|19|20)\d\d)(?:\s*[–-]\s*(?:(?:19|20)\d\d)?)?[)\]].*$", re.I)


def titulo_e_ano(t):
    """Para o OdisseIA: «Mar Alto: Parte Dois (2024)» -> («Mar Alto: Parte Dois», 2024)."""
    m = ANO.search(t)
    return (t[:m.start()].strip() or t, int(m.group(1))) if m else (t, None)


def folha(item):
    """O texto da folha do MemorIA: o nome, o link e o que mais veio."""
    resto = "" if _dobra(item["texto"]) in ("", _dobra(item["nome"])) else item["texto"]
    return "\n".join(x for x in (item["nome"], item["url"], resto) if x)


# ---- o que chegou: {id, login, em, nome, url, texto, receita, feito?: {onde, nome, em, desfaz?: [app, ferramenta, argumentos]}}; o que o X tirou, com o onde vazio

class Mandados:
    """O que as pessoas mandaram e ainda não guardaram. Cada login só vê o dele. ler -> a lista; gravar(lista)."""

    def __init__(self, ler, gravar, agora=time.time):
        self.ler, self.gravar, self.agora = ler, gravar, agora
        self.trava, self.indo = threading.RLock(), set()

    def _todos(self):
        """Os que valem, do mais novo para o mais velho; o guardado fica um dia, para o Desfazer."""
        agora, L = self.agora(), self.ler()
        vale = [x for x in (L if isinstance(L, list) else []) if isinstance(x, dict) and all(isinstance(x.get(k), str) for k in ("id", "login", "nome", "url", "texto"))
                and isinstance(x.get("em"), (int, float)) and agora - x["em"] < GUARDA_DIAS * 86400
                and not (x.get("feito") and agora - x["feito"]["em"] > DESFAZ_ATE)]
        return sorted(vale, key=lambda x: -x["em"])[:MAX_GUARDADOS]

    def por(self, item):
        """Guarda o que chegou e devolve com o id; None quando é o mesmo de agora há pouco, ou quando o login já mandou demais."""
        with self.trava:
            L, agora = self._todos(), self.agora()
            meus = [x for x in L if x["login"] == item["login"]]
            if any((x["url"], x["texto"]) == (item["url"], item["texto"]) and agora - x["em"] < 60 for x in meus) or sum(agora - x["em"] < 3600 for x in meus) >= POR_HORA:
                return None
            x = {"id": secrets.token_hex(6), "login": item["login"], "em": agora, "nome": item.get("nome") or "", "url": item["url"], "texto": item["texto"], "receita": False}
            self.gravar([x, *L])
            return x

    def mudar(self, mid, **campos):
        """Muda o item (None num campo tira) e devolve como ficou; None se ele já saiu."""
        with self.trava:
            L = self._todos()
            x = next((x for x in L if x["id"] == mid), None)
            if x:
                for k, v in campos.items():
                    if v is None:
                        x.pop(k, None)
                    else:
                        x[k] = v
                self.gravar(L)
            return x

    def item(self, mid, login):
        return next((x for x in self._todos() if x["id"] == mid and x["login"] == login), None)

    def esperando(self, login):
        """O que esse login mandou e não guardou."""
        return [x for x in self._todos() if x["login"] == login and not x.get("feito")]

    @contextlib.contextmanager
    def so_um(self, mid):
        """O botão do celular e a tela ao mesmo tempo: só o primeiro guarda."""
        with self.trava:
            if mid in self.indo:
                raise ValueError("Já estou guardando.")
            self.indo.add(mid)
        try:
            yield
        finally:
            with self.trava:
                self.indo.discard(mid)
