"""O YouTube da Tela cheia. O link colado (watch, youtu.be, shorts, embed, live, playlist) vira o vídeo (read_link), e o título vem do
oEmbed, sem chave; os Recentes ficam em /data/youtube.json. A busca pelo nome usa a YouTube Data API v3 com a chave grátis da pessoa, que
fica só no config.json (600) e nunca volta para a tela. O youtube_tocar (a IA) deixa o vídeo no `pedido`, que a Tela cheia lê e abre."""
import html
import http.client
import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import contextlib
from helpers import key_shape
from services import service_errors
from shared import api_versions, home_country, key_domains, safe_files

API = os.environ.get("CORRERIA_YOUTUBE_API", "https://www.googleapis.com/youtube/{v}")
OEMBED = os.environ.get("CORRERIA_YOUTUBE_OEMBED", "https://www.youtube.com/oembed")
ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
WORD_RE = re.compile(r"^(?:[A-Za-z][a-z-]{10}|[A-Z-]{11})$")  # «gastronomia» tem as 11 letras de um vídeo; o mesmo isWord da tela
LIST_RE = re.compile(r"^[A-Za-z0-9_-]{10,64}$")
KEY_RE = re.compile(r"^[A-Za-z0-9_-]{20,80}$")
HOSTS = ("youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com", "youtube-nocookie.com", "www.youtube-nocookie.com")
RECENT_PAGE = 20  # quantos dos vistos a tela mostra antes do Mostrar mais
MAX_RESULTS = 50  # o que o YouTube manda por busca; gasta o mesmo que pedir uma
QUOTA_ENDED = "As buscas do dia da chave do YouTube acabaram. Amanhã voltam; colar o link funciona sempre."
REQUEST_VALID = 120  # o pedido da IA espera a Tela cheia abrir por até 2 minutos
TEST_ID = "M7lc1UVf-VE"  # o vídeo de exemplo da própria API do YouTube (videos.list custa 1 da cota; a busca, 100)

APP = {"app": "youtube", "nome": "YouTube", "assunto": "vídeos do YouTube na Tela cheia", "ferramentas": "/interno", "rota": None,
       "anexos": [], "versao": ""}
INSTRUCTIONS = ("para pôr um vídeo para tocar na Tela cheia, youtube_tocar com o que a pessoa quer ver (busca, como ela falou: "
              "\"receita de pão\") ou com o link que ela mandou. Diga o título do vídeo que abriu.")
TOOLS = [
    {"nome": "tocar", "titulo": "Tocar no YouTube",
     "descricao": "Abre um vídeo do YouTube na Tela cheia do CorrerIA (o painel da TV): procura pelo nome (busca) e abre o primeiro "
                  "resultado, ou abre o link (link: watch, youtu.be, shorts ou playlist). Sem a chave do YouTube, só pelo link. Sem "
                  "busca nem link, só abre o YouTube na Tela cheia (para a pessoa escolher).",
     "entrada": {"type": "object", "properties": {
         "busca": {"type": "string", "maxLength": 200, "description": "O que procurar no YouTube, como a pessoa falou."},
         "link": {"type": "string", "maxLength": 500, "description": "O endereço do vídeo ou da playlist."}},
         "additionalProperties": False},
     "grava": False, "apaga": False, "age": True},  # age: não grava, mas abre um vídeo na TV (mcp.muda)
]


class YouTubeError(Exception):
    pass


def _seconds(t):
    """O t= do link (90, 90s, 1m30s, 1h2m3s) em segundos; o que não é tempo, 0."""
    t = str(t or "").strip().lower()
    if t.isdigit():
        return int(t)
    m = re.fullmatch(r"(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?", t)
    if not m or not any(m.groups()):
        return 0
    h, mi, s = (int(x or 0) for x in m.groups())
    return h * 3600 + mi * 60 + s


def read_link(text):
    """O vídeo de um link do YouTube (ou do id sozinho): {"id", "lista", "inicio"}; None se não é do YouTube."""
    t = str(text or "").strip()
    if ID_RE.match(t):
        return {"id": t, "lista": "", "inicio": 0}
    if not re.match(r"^[a-z]+://", t, re.I):
        t = "https://" + t
    try:
        u = urllib.parse.urlsplit(t)
    except ValueError:
        return None
    host, q = (u.hostname or "").lower(), urllib.parse.parse_qs(u.query)
    parts = [p for p in u.path.split("/") if p]
    vid = ""
    if host in ("youtu.be", "www.youtu.be"):
        vid = parts[0] if parts else ""
    elif host in HOSTS:
        if parts[:1] == ["watch"]:
            vid = (q.get("v") or [""])[0]
        elif len(parts) >= 2 and parts[0] in ("shorts", "embed", "live", "v", "e"):
            vid = parts[1]
        elif parts[:1] != ["playlist"]:
            return None
    else:
        return None
    item_list = (q.get("list") or [""])[0]
    item_list = item_list if LIST_RE.match(item_list) else ""
    if vid == "videoseries":
        vid = ""
    if vid and not ID_RE.match(vid):
        return None
    if not vid and not item_list:
        return None
    return {"id": vid, "lista": item_list, "inicio": _seconds((q.get("t") or q.get("start") or [""])[0])}


def address(v):
    """O endereço de assistir no próprio YouTube (o Assistir no YouTube)."""
    if v.get("id"):
        return "https://www.youtube.com/watch?v=" + v["id"] + (("&list=" + v["lista"]) if v.get("lista") else "")
    return "https://www.youtube.com/playlist?list=" + v.get("lista", "")


def _grab(url, timeout=8, with_key=False):
    req = urllib.request.Request(url, headers={"User-Agent": "CorrerIA", "Accept": "application/json"})
    with key_domains.open_with_key("google", req, timeout) if with_key else urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read(512 * 1024))


def _reason(e):
    """O erro da API do YouTube em palavras de gente."""
    body = {}
    with contextlib.suppress(ValueError, http.client.HTTPException, OSError):
        body = json.loads(e.read(64 * 1024) or b"{}")
    errors = ((body.get("error") or {}).get("errors") or [{}]) if isinstance(body, dict) else [{}]
    ratio = str((errors[0] or {}).get("reason") or "")
    # o quotaExceeded é só do YouTube: na tabela, a Conta do Google repetiria o pedido com a cota do dia esgotada
    if ratio == "quotaExceeded" or ratio in service_errors.GOOGLE["limite"]:
        return QUOTA_ENDED
    if ratio in service_errors.GOOGLE["desligada"] or "has not been used" in json.dumps(body):
        return "A YouTube Data API v3 não está ativada no projeto da chave. Ative no Google Cloud e tente de novo."
    if e.code in (400, 401, 403):
        return "A chave do YouTube não vale. Confira em Configurações › Integrações › YouTube."
    return f"O YouTube não respondeu (erro {e.code})."


def fetch(key, q, limit=MAX_RESULTS):
    """search.list: [{"id", "titulo", "canal", "imagem"}]. YouTubeError com o motivo."""
    q = " ".join(str(q or "").split())[:200]
    if not q:
        return []
    if not key:
        raise YouTubeError("Para procurar pelo nome, ponha a chave do YouTube em Configurações › Integrações › YouTube. Colar o link funciona sem ela.")
    url = api_versions.address("youtube", API) + "/search?" + urllib.parse.urlencode({"part": "snippet", "type": "video", "maxResults": limit, "q": q,
                                                     "relevanceLanguage": "pt", "key": key, **({"regionCode": here} if (here := home_country.told()) else {})})
    try:
        d = _grab(url, with_key=True)
    except urllib.error.HTTPError as e:
        raise YouTubeError(_reason(e)) from None
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError):
        raise YouTubeError("O YouTube não respondeu. Tente de novo.") from None
    out = []
    for it in d.get("items") or []:
        vid = str(((it.get("id") or {}).get("videoId")) or "")
        sn = it.get("snippet") or {}
        if not ID_RE.match(vid):
            continue
        img = ((sn.get("thumbnails") or {}).get("medium") or {}).get("url") or f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg"
        out.append({"id": vid, "titulo": _text(sn.get("title")), "canal": _text(sn.get("channelTitle")),
                    "imagem": img if str(img).startswith("https://i.ytimg.com/") else f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg"})
    return out


def _text(t, n=160):
    return " ".join(html.unescape(str(t or "")).split())[:n]


def testar_chave(key):
    """Confere a chave com o videos.list (1 da cota). ValueError com o motivo."""
    key = str(key or "").strip()
    with key_shape.tested(key, "YouTube", KEY_RE, "AIza"):
        url = api_versions.address("youtube", API) + "/videos?" + urllib.parse.urlencode({"part": "id", "id": TEST_ID, "key": key})
        try:
            _grab(url, with_key=True)
        except urllib.error.HTTPError as e:
            raise ValueError(_reason(e)) from None
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError):
            raise ValueError("O YouTube não respondeu. Tente de novo.") from None
        return key


def title(v):
    """O título e o canal pelo oEmbed (sem chave); o vídeo que não deixa tocar fora do YouTube volta com embutivel False."""
    url = OEMBED + "?" + urllib.parse.urlencode({"url": address(v), "format": "json"})
    try:
        d = _grab(url, timeout=5)
        return {"titulo": _text(d.get("title")), "canal": _text(d.get("author_name")), "embutivel": True}
    except urllib.error.HTTPError as e:
        return {"titulo": "", "canal": "", "embutivel": e.code != 401}
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError):
        return {"titulo": "", "canal": "", "embutivel": True}


class YouTube:
    """Os Recentes (/data/youtube.json), a chave (no config.json, pelo server.py) e o pedido da IA para a Tela cheia."""

    def __init__(self, file, write, log, quota):
        """quota(usadas): o que a tela mostra das buscas do dia, com o limite que vale."""
        self.file, self._write, self.log, self.quota = file, write, log, quota
        self.lock = threading.Lock()
        self.request = {"n": 0, "video": None, "em": 0.0}  # n: 0 até a IA pedir a primeira vez
        self.screen_at = 0.0  # a última vez que uma Tela cheia perguntou pelo pedido

    def _read(self):
        return safe_files.read_dict(self.file)

    def recents(self):
        out = []
        for x in self._read().get("recentes") or []:
            if isinstance(x, dict) and (ID_RE.match(str(x.get("id") or "")) or LIST_RE.match(str(x.get("lista") or ""))):
                out.append({"id": str(x.get("id") or ""), "lista": str(x.get("lista") or ""), "titulo": _text(x.get("titulo")),
                            "canal": _text(x.get("canal")), "em": str(x.get("em") or "")[:19]})
        return out

    def shown(self, how_many=None):
        """{recentes, mais}: os últimos vistos para a tela, e se há outros antes deles."""
        every, n = self.recents(), max(how_many or 0, RECENT_PAGE)
        return {"recentes": every[:n], "mais": len(every) > n}

    def _write_data(self, d):
        self._write(self.file, json.dumps(d, ensure_ascii=False, indent=1))

    def quota_today(self, day):
        c = (self._read().get("cota") or {})
        used = int(c.get("usadas") or 0) if isinstance(c, dict) and c.get("dia") == day else 0
        return self.quota(used)

    def search(self, key, q, day, **more):
        """A busca que conta no dia; no limite, YouTubeError antes de pedir."""
        if not self.quota_today(day)["restam"]:
            raise YouTubeError(QUOTA_ENDED)
        found = fetch(key, q, **more)
        self.count_search(day)
        return found

    def count_search(self, day):
        with self.lock:
            d = self._read()
            c = d.get("cota") if isinstance(d.get("cota"), dict) and d["cota"].get("dia") == day else {"dia": day, "usadas": 0}
            c["usadas"] = int(c.get("usadas") or 0) + 1
            d["cota"] = c
            self._write_data(d)
            return self.quota(c["usadas"])

    def remember(self, v, now_iso):
        """Põe o vídeo no alto dos Recentes (sem repetir). Todos ficam guardados."""
        with self.lock:
            d = self._read()
            item_list = [x for x in self.recents() if (x["id"], x["lista"]) != (v["id"], v.get("lista", ""))]
            item_list.insert(0, {"id": v["id"], "lista": v.get("lista", ""), "titulo": v.get("titulo") or "", "canal": v.get("canal") or "", "em": now_iso})
            d["recentes"] = item_list
            self._write_data(d)

    def forget(self, vid, item_list=""):
        with self.lock:
            d = self._read()
            they_stay = [x for x in self.recents() if (x["id"], x["lista"]) != (str(vid or ""), str(item_list or ""))]
            d["recentes"] = they_stay
            self._write_data(d)
        return they_stay

    def open_(self, body, now_iso):
        """O que a tela abre (o link colado, um da busca ou dos Recentes): o vídeo com o título, já nos Recentes."""
        written = str(body.get("link") or "").strip()
        v = None if WORD_RE.match(written) else read_link(written or body.get("id") or "")
        if not v:
            raise ValueError("Esse link não é de um vídeo do YouTube.")
        if body.get("lista") and LIST_RE.match(str(body["lista"])) and not v["lista"]:
            v["lista"] = str(body["lista"])
        t = {"titulo": _text(body.get("titulo")), "canal": _text(body.get("canal")), "embutivel": True}
        if not t["titulo"]:
            t = title(v)
        v.update(titulo=t["titulo"] or ("Lista de vídeos" if not v["id"] else "Vídeo do YouTube"), canal=t["canal"],
                 embutivel=t["embutivel"], link=address(v))
        self.remember(v, now_iso)
        return v

    def play(self, v):
        """O pedido da IA: a Tela cheia aberta lê (request_of) e abre o YouTube (com o vídeo v, ou só a escolha com None)."""
        with self.lock:
            self.request = {"n": self.request["n"] + 1, "video": v, "em": time.time()}
        return self.request["n"]

    def request_of(self, now=None):
        now = time.time() if now is None else now
        self.screen_at = now
        p = self.request
        is_valid = p["n"] > 0 and now - p["em"] <= REQUEST_VALID
        return {"n": p["n"], "abrir": is_valid, "video": p["video"] if is_valid else None}

    def open_screen(self, now=None):
        """Uma Tela cheia perguntou há pouco (ela pergunta a cada 3 segundos)."""
        return ((time.time() if now is None else now) - self.screen_at) < 15

    def use(self, args, key, now_iso):
        """O youtube_tocar: o link ou a busca (o primeiro resultado). YouTubeError com o que dizer."""
        args = args if isinstance(args, dict) else {}
        link, search = str(args.get("link") or "").strip(), str(args.get("busca") or "").strip()
        if link:
            try:
                v = self.open_({"link": link}, now_iso)
            except ValueError as e:
                raise YouTubeError(str(e)) from None
        elif search:
            findings = self.search(key, search, str(now_iso or "")[:10], limit=3)
            if not findings:
                raise YouTubeError(f"Não achei nada no YouTube com «{search[:80]}».")
            a = findings[0]
            v = self.open_({"id": a["id"], "titulo": a["titulo"], "canal": a["canal"]}, now_iso)
        else:  # sem busca nem link: só abre o YouTube na Tela cheia («abre o YouTube»)
            self.play(None)
            return "Abri o YouTube na Tela cheia." if self.open_screen() else "A Tela cheia não está aberta agora: o YouTube abre se ela abrir nos próximos 2 minutos."
        self.play(v)
        name = f"«{v['titulo']}»" + (f", de {v['canal']}" if v.get("canal") else "")
        if not self.open_screen():
            return f"Pus {name} para tocar no YouTube da Tela cheia. A Tela cheia não está aberta agora: o vídeo abre se ela abrir nos próximos 2 minutos."
        return f"Abri {name} no YouTube da Tela cheia."
