"""O IGDB (igdb.com, da Twitch): a busca e os detalhes dos jogos, as listas prontas, as coleções (as séries de jogos) e as capas. A conta é
de cada casa: um app grátis no Twitch Developers dá o Client ID e o Client Secret; com eles, o acesso (vale uns 60 dias) sai do
id.twitch.tv e fica só na memória. Os pedidos são POST com o texto da consulta (Apicalypse). Os nomes e as sinopses vêm em inglês: o IGDB
não tem português. Nada aqui grava."""
import http.client
import json
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

from integrations.igdb_popularity import QUERY, PopularityTypes
from shared import api_versions, key_domains
from shared.text import fold_symbols

API = "https://api.igdb.com/{v}"  # a versão vem da tabela (shared/api_versions.py)
TOKEN = "https://id.twitch.tv/oauth2/token"
IMG = "https://images.igdb.com/igdb/image/upload"
CAPA_RE = re.compile(r"^[a-z0-9]{2,40}$")
SIZES = ("t_cover_small", "t_cover_big")
MAX_IMG = 3 * 1024 * 1024
UA = "OdisseIA (Home Assistant)"
# as listas prontas do Adicionar, com os mesmos ids das do TMDB (a tela troca só o nome)
VIDEO_RE = re.compile(r"^[A-Za-z0-9_-]{6,20}$")  # o número de um vídeo do YouTube
ALL_LISTS = {"alta": "Em alta", "populares": "Mais jogados", "avaliados": "Mais bem avaliados", "colecoes": "Coleções", "estreias": "Lançamentos"}
POPULARITY = {"alta": "visits", "populares": "playing"}  # o nome do tipo no IGDB: as visitas à página do jogo, e quem o pôs em Jogando
PER_PAGE = 20
MAX_PAGES = 10
FIELDS = ("fields name,first_release_date,cover.image_id,game_type.type,category,version_parent,summary,genres.name,"
          "platforms.name,collections.name,url,videos.name,videos.video_id;")
# O tipo de cada jogo vem com o nome (game_type.type: «Main Game», «DLC», «Pack / Addon»), e vale a primeira palavra. Aqui, os que ficam de fora: um tipo
# novo do IGDB aparece sozinho. A busca mostra também as expansões; uma coleção, só os jogos de verdade (sem as remasterizações).
NOT_IN_SEARCH = {"dlc", "bundle", "mod", "season", "port", "fork", "pack", "update"}
NOT_IN_LISTS = NOT_IN_SEARCH | {"expansion", "episode"}
NOT_IN_COLLECTION = NOT_IN_LISTS | {"remaster", "expanded"}
# Pelo nome inteiro, pelo apelido ou pelo link, também o mod, o port e o fork (o jogo da comunidade que a pessoa pediu pelo nome: na busca solta,
# eles ficam de fora)
NOT_BY_NAME = NOT_IN_SEARCH - {"mod", "port", "fork"}
OLD_KINDS = ("main", "dlc", "expansion", "bundle", "standalone", "mod", "episode", "season", "remake", "remaster", "expanded", "port", "fork", "pack", "update")  # o category, só o número
LINK_RE = re.compile(r"igdb\.com/games/([a-z0-9][a-z0-9-]{0,120})", re.I)
PLATFORMS = {"PC (Microsoft Windows)": "PC", "Web browser": "Navegador", "Mac": "Mac", "Linux": "Linux"}
_TOKENS = {}  # (Client ID, Client Secret, endereço) → (acesso, até quando): um para o app todo
_LOCK = threading.Lock()


PIE = "O IGDB não respondeu direito. Tente de novo daqui a pouco."


_limits = {"per_page": 100}  # quantos jogos pedir de uma vez: o da service-limits, que o data/tables.py traz


def use_limits(data):
    _limits["per_page"] = data["por_pagina"]["igdb"]


class IgdbError(Exception):
    """Um erro para mostrar na tela, já em português."""


class ListGone(IgdbError):
    """O IGDB não tem mais o tipo de popularidade de uma lista."""


class IGDB:
    def __init__(self, client, secret, api=API, token=TOKEN, img=IMG, timeout=12, popularity=None):
        self.popularity = popularity or PopularityTypes()
        self.client = str(client or "").strip()
        self.secret = str(secret or "").strip()
        self.api = api.rstrip("/")
        self.token_url = token
        self.img = img.rstrip("/")
        self.timeout = timeout

    def _token(self, new_item=False):
        k = (self.client, self.secret, self.token_url)
        with _LOCK:
            v = _TOKENS.get(k)
        if v and not new_item and v[1] > time.time() + 60:
            return v[0]
        body = urllib.parse.urlencode({"client_id": self.client, "client_secret": self.secret, "grant_type": "client_credentials"}).encode()
        req = urllib.request.Request(self.token_url, data=body, method="POST", headers={"Content-Type": "application/x-www-form-urlencoded", "User-Agent": UA})
        try:
            with key_domains.open_with_key("igdb", req, timeout=self.timeout) as r:
                j = json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            if e.code in (400, 401, 403):
                raise IgdbError("A Twitch não aceitou o Client ID e o Client Secret. Confira em Mais › Configurações › Integrações.") from None
            raise IgdbError(f"A Twitch respondeu com erro ({e.code}).") from None
        except (http.client.HTTPException, urllib.error.URLError, OSError, ValueError):
            raise IgdbError("Não consegui falar com a Twitch agora. Confira a internet do Home Assistant.") from None
        tok = j.get("access_token") if isinstance(j, dict) else None
        if not isinstance(tok, str) or not tok:
            raise IgdbError("A Twitch não mandou o acesso ao IGDB.")
        try:
            lasts = int(j.get("expires_in") or 3600)
        except (TypeError, ValueError):
            lasts = 3600
        with _LOCK:
            _TOKENS[k] = (tok, time.time() + lasts)
        return tok

    def _ask_for(self, route, query, once_more=True):
        if not self.client or not self.secret:
            raise IgdbError("Falta a conta do IGDB. Ponha a conta em Mais › Configurações › Integrações.")
        hdr = {"Client-ID": self.client, "Authorization": "Bearer " + self._token(), "Accept": "application/json",
               "Content-Type": "text/plain", "User-Agent": UA}
        req = urllib.request.Request(f"{api_versions.address('igdb', self.api)}/{route}", data=query.encode("utf-8"), method="POST", headers=hdr)
        try:
            with key_domains.open_with_key("igdb", req, timeout=self.timeout) as r:
                j = json.loads(r.read() or b"[]")
        except urllib.error.HTTPError as e:
            if e.code in (401, 403) and once_more:  # o acesso venceu: um novo, uma vez
                self._token(new_item=True)
                return self._ask_for(route, query, False)
            if e.code in (401, 403):
                raise IgdbError("O IGDB não aceitou o acesso. Confira o Client ID e o Client Secret em Mais › Configurações › Integrações.") from None
            if e.code == 429:
                raise IgdbError("O IGDB pediu um tempo: foram muitos pedidos. Tente de novo daqui a pouco.") from None
            raise IgdbError(f"O IGDB respondeu com erro ({e.code}).") from None
        except (http.client.HTTPException, ValueError):  # A resposta que veio pela metade ou não é JSON
            raise IgdbError(PIE) from None
        except OSError:  # o URLError também é um
            raise IgdbError("Não consegui falar com o IGDB agora. Confira a internet do Home Assistant.") from None
        if not isinstance(j, list):
            raise IgdbError(PIE)
        return [x for x in j if isinstance(x, dict)]

    def testar(self):
        """O Client ID e o Client Secret valem? (um acesso novo e uma consulta pequena)"""
        self._token(new_item=True)
        self._ask_for("games", "fields name; limit 1;")
        return True

    def fetch(self, text):
        """Jogos pelo nome: as coleções (as séries de jogos) que combinam vêm na frente (até 2), depois os jogos (até 20)."""
        text = " ".join(str(text or "").split())[:120]
        if len(text) < 2:
            return []
        q = text.replace('"', " ").replace("\\", " ")
        if m := LINK_RE.search(text):  # O link da página do jogo no IGDB
            rs = self._ask_for("games", f'{FIELDS} where slug = "{m[1].lower()}"; limit 1;')
            return [summary(x) for x in rs if valid(x, NOT_BY_NAME)]
        rs = self._ask_for("games", f'search "{q}"; {FIELDS} where version_parent = null; limit 40;')
        games = [summary(x) for x in rs if valid(x, NOT_IN_SEARCH)]
        target, cols, sights = fold_symbols(text), [], set()
        if len(text) >= 3 and not any(fold_symbols(j["nome"]) == target for j in games):
            # O search do IGDB põe na frente os jogos mais conhecidos da série, e o do nome pedido pode ficar fora dos 40. O nome inteiro e o apelido
            # (o alternative_names, como «WoW») vêm na frente.
            try:
                extra = self._ask_for("games", f'{FIELDS} where (name ~ "{q}" | alternative_names.name ~ "{q}") & version_parent = null; sort total_rating_count desc; limit 10;')
            except IgdbError:  # a segunda busca é a mais: sem ela, o que o search achou
                extra = []
            already = {j["igdb"] for j in games}
            games = [summary(x) for x in extra if valid(x, NOT_BY_NAME) and x["id"] not in already] + games
        if len(text) >= 3:  # as coleções pelo nome delas (uma série pode ter outro nome que os jogos)
            try:
                for c in self.collections(q):
                    sights.add(c["igdb"])
                    cols.append(c)
            except IgdbError:  # a busca das coleções é a mais: sem ela, os jogos
                pass
        for j in games:
            c = j.get("colecao")
            if c and c["id"] not in sights and target in fold_symbols(c["nome"]):
                sights.add(c["id"])
                cols.append(as_collection(c))
        return cols[:2] + games[:20]

    def collections(self, text):
        """As coleções (as séries de jogos) cujo nome contém o texto, com a capa de um jogo delas (até 5)."""
        q = " ".join(str(text or "").replace('"', " ").replace("\\", " ").split())[:120]
        cs = [c for c in self._ask_for("collections", f'fields name; where name ~ *"{q}"*; limit 5;') if isinstance(c.get("id"), int) and _txt(c.get("name"), 160)]
        if not cs:
            return []
        covers = {}
        ids = ",".join(str(c["id"]) for c in cs)
        for x in self._ask_for("games", f"fields cover.image_id,collections,game_type.type,category; where collections = ({ids}) & version_parent = null; sort total_rating_count desc; limit 50;"):
            capa = _capa(x.get("cover"))
            for c in x.get("collections") or []:
                n = c.get("id") if isinstance(c, dict) else c
                if capa and isinstance(n, int) and n not in covers:
                    covers[n] = capa
        return [as_collection({"id": c["id"], "nome": _txt(c["name"], 160), "capa": covers.get(c["id"], "")}) for c in cs]

    def by_ids(self, ids):
        """Os jogos destes números, na mesma ordem (os que o IGDB não tem ficam de fora)."""
        ids, size = [int(i) for i in ids if isinstance(i, int) and not isinstance(i, bool)], _limits["per_page"]
        rs = {}
        for i in range(0, len(ids), size):
            some = ids[i:i + size]
            rs.update((x["id"], x) for x in self._ask_for("games", f"{FIELDS} where id = ({','.join(map(str, some))}); limit {len(some)};") if isinstance(x.get("id"), int))
        return [rs[i] for i in ids if i in rs]

    def _most_popular(self, name, limit, offset):
        """As linhas da popularidade de uma lista, da maior para a menor."""
        def ask(again):
            number = self.popularity.number(POPULARITY[name], lambda: self._ask_for("popularity_types", QUERY), again)
            if number is None:
                raise ListGone(f"O IGDB não tem mais a lista {ALL_LISTS[name]}.")
            return self._ask_for("popularity_primitives", f"fields game_id,value; sort value desc; limit {limit}; offset {offset}; where popularity_type = {number};")
        # A primeira página nunca vem vazia: se veio, o número pode ter mudado hoje
        return ask(False) or (ask(True) if not offset else [])

    def item_list(self, name, page=1):
        """Uma lista pronta: (jogos, tem_mais). Em alta e Mais jogados pela popularidade do IGDB; Mais bem avaliados pela
        nota (com muitas notas); Lançamentos: os dos últimos 90 dias que a turma mais esperava."""
        if name not in ALL_LISTS or name == "colecoes":  # as coleções saem dos jogos (server.lista_colecoes)
            raise IgdbError("Lista desconhecida.")
        try:
            page = max(1, min(MAX_PAGES, int(page)))
        except (TypeError, ValueError):
            page = 1
        if name in POPULARITY:
            n = PER_PAGE + 10  # alguns saem (DLC, edições): pede um pouco mais
            pp = self._most_popular(name, n, (page - 1) * n)
            ids = list(dict.fromkeys(p["game_id"] for p in pp if isinstance(p.get("game_id"), int)))
            games = [summary(x) for x in self.by_ids(ids) if valid(x, NOT_IN_LISTS)]
            # todos os que ficaram (até n): cortar aqui perderia jogos, porque a página seguinte começa depois deles
            return games, len(pp) >= n and page < MAX_PAGES
        off = (page - 1) * PER_PAGE
        if name == "avaliados":
            rs = self._ask_for("games", f"{FIELDS} where total_rating_count > 150 & version_parent = null; sort total_rating desc; limit {PER_PAGE}; offset {off};")
        else:
            now = int(time.time())
            rs = self._ask_for("games", f"{FIELDS} where first_release_date >= {now - 90 * 86400} & first_release_date <= {now} & version_parent = null & hypes > 0; "
                                      f"sort hypes desc; limit {PER_PAGE}; offset {off};")
        return [summary(x) for x in rs if valid(x, NOT_IN_LISTS)], len(rs) >= PER_PAGE and page < MAX_PAGES

    def collection(self, n):
        """Uma coleção (uma série de jogos) com os jogos dela, na ordem em que saíram (sem data, no fim)."""
        try:
            n = int(n)
        except (TypeError, ValueError):
            raise IgdbError("Essa coleção não tem o número do IGDB.") from None
        c = self._ask_for("collections", f"fields name; where id = {n};")
        if not c:
            raise IgdbError("O IGDB não achou essa coleção.")
        rs, size = [], _limits["per_page"]
        while len(rs) % size == 0:  # a página cheia pode ter outra depois
            more = self._ask_for("games", f"{FIELDS} where collections = ({n}) & version_parent = null; sort id asc; limit {size}; offset {len(rs)};")
            if not more:
                break
            rs += more
        games = sorted((summary(x) for x in rs if valid(x, NOT_IN_COLLECTION)), key=lambda j: (not j["data"], j["data"]))
        return {"igdb": n, "nome": _txt(c[0].get("name"), 160) or "Sem nome", "capa": next((j["capa"] for j in games if j["capa"]), ""),
                "sinopse": "", "itens": games}

    def details(self, n):
        """Os detalhes de um jogo, já no formato do app (sem o que é da casa)."""
        try:
            n = int(n)
        except (TypeError, ValueError):
            raise IgdbError("Esse jogo não tem o número do IGDB.") from None
        rs = self.by_ids([n])
        if not rs:
            raise IgdbError("O IGDB não achou esse jogo.")
        return self._with_time({n: details(rs[0])})[n]

    def several(self, ids):
        """Os detalhes de vários jogos num pedido só (uma coleção inteira): {número: detalhes}."""
        out = {}
        for i in range(0, len(ids), 200):
            for x in self.by_ids(ids[i:i + 200]):
                out[x["id"]] = details(x)
        return self._with_time(out)

    def durations(self, ids):
        """O tempo médio para terminar cada jogo, em minutos: {número: {h: só a história, n: com extras, c: com tudo}}."""
        out, size = {}, _limits["per_page"]
        for i in range(0, len(ids), size):
            which_ones = ids[i:i + size]
            for x in self._ask_for("game_time_to_beats", f"fields game_id,hastily,normally,completely; where game_id = ({','.join(map(str, which_ones))}); limit {len(which_ones)};"):
                n = x.get("game_id")
                if isinstance(n, int):
                    out[n] = {k: round(x[c] / 60) for k, c in (("h", "hastily"), ("n", "normally"), ("c", "completely"))
                              if isinstance(x.get(c), int) and not isinstance(x[c], bool) and x[c] >= 60}
        return out

    def _with_time(self, dets):
        """O tempo é a mais: sem ele, os detalhes ficam sem a chave, e o app pergunta de novo depois. {}: o IGDB não diz."""
        try:
            ts = self.durations(list(dets)) if dets else {}
        except IgdbError:
            return dets
        for n, d in dets.items():
            d["tempo"] = ts.get(n) or {}
        return dets

    def image(self, capa, dimension="t_cover_big"):
        """Os bytes de uma capa (JPG), ou None."""
        if not capa or not CAPA_RE.match(capa) or dimension not in SIZES:
            return None
        try:
            req = urllib.request.Request(f"{self.img}/{dimension}/{capa}.jpg", headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                datum = r.read(MAX_IMG + 1)
                if r.length:  # Chegou pela metade (com um limite, o read não reclama)
                    return None
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError):
            return None
        if len(datum) > MAX_IMG or datum[:3] != b"\xff\xd8\xff":
            return None
        return datum


def _txt(v, n):
    return " ".join(str(v or "").split())[:n]


def kind(x):
    """O tipo do jogo, em minúsculas e só a primeira palavra: main, dlc, expansion… Sem o nome, pelo número de antes."""
    for v in (x.get("game_type"), x.get("category")):
        if isinstance(v, dict):
            name = re.match(r"[a-z]+", _txt(v.get("type"), 40).lower())
            if name:
                return name.group()
            v = v.get("id")
        if isinstance(v, int) and not isinstance(v, bool):
            return OLD_KINDS[v] if 0 <= v < len(OLD_KINDS) else ""
    return "main"


def valid(x, hidden):
    return isinstance(x.get("id"), int) and bool(_txt(x.get("name"), 160)) and not x.get("version_parent") and kind(x) not in hidden


def _data(x):
    try:
        return datetime.fromtimestamp(int(x.get("first_release_date")), timezone.utc).strftime("%Y-%m-%d")
    except (TypeError, ValueError, OverflowError, OSError):
        return ""


def _capa(c):
    v = c.get("image_id") if isinstance(c, dict) else None
    return v if isinstance(v, str) and CAPA_RE.match(v) else ""


def summary(x):
    data = _data(x)
    cols = [c for c in x.get("collections") or [] if isinstance(c, dict) and isinstance(c.get("id"), int) and _txt(c.get("name"), 160)]
    capa = _capa(x.get("cover"))
    return {"igdb": x["id"], "tipo": "jogo", "nome": _txt(x.get("name"), 160), "original": "", "ano": int(data[:4]) if data else None,
            "data": data, "capa": capa, "sinopse": _txt(x.get("summary"), 1200),
            "colecao": {"id": cols[0]["id"], "nome": _txt(cols[0]["name"], 160), "capa": capa} if cols else None}


def as_collection(c):
    """Uma coleção como um resultado da busca (a capa é a do jogo em que ela apareceu)."""
    return {"igdb": c["id"], "tipo": "colecao_jogos", "nome": c["nome"], "original": "", "ano": None, "data": "", "capa": c.get("capa") or "", "sinopse": ""}


def platforms(x):
    out = []
    for p in x.get("platforms") or []:
        n = _txt(p.get("name"), 60) if isinstance(p, dict) else ""
        n = PLATFORMS.get(n, n)
        if n and n not in out:
            out.append(n)
    return out[:12]


def trailer(x):
    """O número do vídeo no YouTube: o que se chama trailer antes dos outros. "": o IGDB não tem nenhum."""
    vs = [v for v in x.get("videos") or [] if isinstance(v, dict) and VIDEO_RE.match(str(v.get("video_id") or ""))]
    vs.sort(key=lambda v: "trailer" not in str(v.get("name") or "").lower())
    return vs[0]["video_id"] if vs else ""


def details(x):
    d = summary(x)
    d["generos"] = [_txt(g.get("name"), 40) for g in x.get("genres") or [] if isinstance(g, dict) and g.get("name")][:6]
    d["plataformas"] = platforms(x)
    url = x.get("url") if isinstance(x.get("url"), str) and x["url"].startswith("https://www.igdb.com/") else ""
    d["link"] = url[:300]
    d["trailer"] = trailer(x)
    return d
