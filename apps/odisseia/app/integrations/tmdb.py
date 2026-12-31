"""O TMDB (themoviedb.org): a busca e os detalhes dos filmes e das séries, em português, com onde assistir no Brasil (dados da JustWatch,
que o TMDB repassa e que pedem o crédito) e as capas. A chave é de cada casa: a da API (v3, 32 letras) vai no endereço; o token de
leitura (v4, começa com eyJ) vai no cabeçalho. Nada aqui grava."""
import http.client
import json
import re
import urllib.error
from itertools import zip_longest
import urllib.parse
import urllib.request

from services import age_rating
from shared import api_versions, home_country, key_domains

API = "https://api.themoviedb.org/{v}"  # a versão vem da tabela (shared/api_versions.py)
IMG = "https://image.tmdb.org/t/p"
LANGUAGE = "pt-BR"
CAPA_RE = re.compile(r"^/[A-Za-z0-9_-]{1,80}\.(?:jpg|jpeg|png)$")
SIZES = ("w92", "w185", "w342", "w500")
MAX_IMG = 3 * 1024 * 1024
# as listas prontas do Adicionar: o nome na tela e, por tipo, a rota do TMDB (Em alta é a mesma para os dois)
ALL_LISTS = {"alta": "Em alta", "populares": "Mais populares", "avaliados": "Mais bem avaliados", "colecoes": "Coleções", "estreias": "Estreias"}
ROUTE_LIST = {"populares": ("popular", "popular"), "avaliados": ("top_rated", "top_rated"), "estreias": ("now_playing", "on_the_air")}
MAX_PAGES = 20


PIE = "O TMDB não respondeu direito. Tente de novo daqui a pouco."


DATA_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
VIDEO_RE = re.compile(r"^[A-Za-z0-9_-]{6,20}$")  # O número de um vídeo do YouTube


class TmdbError(Exception):
    """Um erro para mostrar na tela, já em português."""


class NotFound(TmdbError):
    """O TMDB não tem esse título (ou essa temporada)."""


class RateLimited(TmdbError):
    """O TMDB pediu um tempo (429)."""


class TMDB:
    def __init__(self, key, api=API, img=IMG, timeout=12):
        self.key = str(key or "").strip()
        self.api = api.rstrip("/")
        self.img = img.rstrip("/")
        self.timeout = timeout

    def _ask_for(self, full_path, params=None):
        if not self.key:
            raise TmdbError("Falta a chave do TMDB. Cole a chave em Mais › Configurações › Integrações.")
        q = dict(params or {})
        hdr = {"Accept": "application/json", "User-Agent": "OdisseIA (Home Assistant)"}
        if self.key.startswith("eyJ"):
            hdr["Authorization"] = "Bearer " + self.key
        else:
            q["api_key"] = self.key
        url = api_versions.address("tmdb", self.api) + full_path + ("?" + urllib.parse.urlencode(q) if q else "")
        try:
            with key_domains.open_with_key("tmdb", urllib.request.Request(url, headers=hdr), timeout=self.timeout) as r:
                j = json.loads(r.read() or b"null")
        except urllib.error.HTTPError as e:
            if e.code == 401:
                raise TmdbError("O TMDB não aceitou a chave. Confira a chave em Mais › Configurações › Integrações.") from None
            if e.code == 404:
                raise NotFound("O TMDB não achou esse título.") from None
            if e.code == 429:
                raise RateLimited("O TMDB pediu um tempo: foram muitos pedidos. Tente de novo daqui a pouco.") from None
            raise TmdbError(f"O TMDB respondeu com erro ({e.code}).") from None
        except (http.client.HTTPException, ValueError):  # A resposta que veio pela metade ou não é JSON
            raise TmdbError(PIE) from None
        except OSError:  # o URLError também é um
            raise TmdbError("Não consegui falar com o TMDB agora. Confira a internet do Home Assistant.") from None
        if not isinstance(j, dict):
            raise TmdbError(PIE)
        return j

    def testar(self):
        """A chave vale? (o /authentication responde com sucesso para as duas formas de chave)"""
        r = self._ask_for("/authentication")
        if r.get("success") is False:
            raise TmdbError("O TMDB não aceitou a chave.")
        return True

    def provedores(self):
        """Os serviços que o TMDB (a JustWatch) conhece no Brasil: [{id, nome}], na ordem de lá, com os de filme e os de série juntos."""
        found = {}
        for route in ("/watch/providers/movie", "/watch/providers/tv"):
            for p in self._ask_for(route, {"watch_region": home_country.code(), "language": LANGUAGE}).get("results") or []:
                name = _txt(p.get("provider_name"), 60) if isinstance(p, dict) else ""
                if not name or not isinstance(p.get("provider_id"), int):
                    continue
                orders = p.get("display_priorities") if isinstance(p.get("display_priorities"), dict) else {}
                order = orders.get(home_country.code(), p.get("display_priority"))
                order = order if isinstance(order, int) else 999
                if p["provider_id"] not in found or order < found[p["provider_id"]][0]:
                    found[p["provider_id"]] = (order, name)
        return [{"id": i, "nome": name} for i, (order, name) in sorted(found.items(), key=lambda x: (x[1][0], x[0]))]

    def por_assinatura(self, provider):
        """Há no Brasil um filme ou uma série nesse serviço por assinatura? A lista de lá traz também as lojas que só alugam e vendem."""
        filter_sel = {"watch_region": home_country.code(), "with_watch_providers": provider, "with_watch_monetization_types": "flatrate", "page": 1}
        return any((self._ask_for(route, filter_sel).get("total_results") or 0) for route in ("/discover/movie", "/discover/tv"))

    def fetch(self, text, kind=""):
        """Filmes e séries pelo nome: [{tmdb, tipo, nome, original, ano, capa, sinopse}] (sem pessoas). Com Tudo ou Filme,
        as coleções de filmes (as sagas) que combinam vêm na frente (até 2), com tipo colecao."""
        text = " ".join(str(text or "").split())[:120]
        if len(text) < 2:
            return []
        if kind == "colecao":
            return self.collections(text)
        route = {"filme": "/search/movie", "serie": "/search/tv"}.get(kind, "/search/multi")
        r = self._ask_for(route, {"query": text, "language": LANGUAGE, "include_adult": "false", "page": 1})
        out = []
        for x in r.get("results") or []:
            if not isinstance(x, dict):
                continue
            mt = x.get("media_type") or {"filme": "movie", "serie": "tv"}.get(kind)
            if mt not in ("movie", "tv"):
                continue
            out.append(summary(x, "filme" if mt == "movie" else "serie"))
        cols = []
        if kind in ("", "filme") and len(text) >= 3:
            try:
                cols = self.collections(text)[:2]
            except TmdbError:  # a busca das coleções é a mais: sem ela, os filmes e as séries
                cols = []
        return cols + out[:20]

    def search_for(self, name, kind=""):
        """Um nome do Importar o que já vi: os resultados com os votos (o mais conhecido entre dois iguais), sem as coleções."""
        route = {"filme": "/search/movie", "serie": "/search/tv"}.get(kind, "/search/multi")
        r = self._ask_for(route, {"query": name, "language": LANGUAGE, "include_adult": "false", "page": 1})
        out = []
        for x in r.get("results") or []:
            mt = kind or ({"movie": "filme", "tv": "serie"}.get(x.get("media_type")) if isinstance(x, dict) else None)
            if mt and isinstance(x, dict) and isinstance(x.get("id"), int):
                v = x.get("vote_count")
                out.append(dict(summary(x, mt), votos=v if isinstance(v, (int, float)) else 0))
        return out

    def season(self, n, s):
        """Os episódios de uma temporada: [(número, nome)]."""
        r = self._ask_for(f"/tv/{int(n)}/season/{int(s)}", {"language": LANGUAGE})
        return [(e["episode_number"], _txt(e.get("name"), 160)) for e in r.get("episodes") or [] if isinstance(e, dict) and isinstance(e.get("episode_number"), int)]

    def item_list(self, name, kind="", page=1):
        """Uma lista pronta do TMDB: (resultados, tem_mais). Sem tipo, Em alta mistura os dois; Mais populares e Mais bem
        avaliados intercalam filmes e séries; Estreias são os filmes nos cinemas do Brasil (numa série, as que estão no ar)."""
        if name not in ALL_LISTS or name == "colecoes":  # as coleções saem dos filmes populares (server.lista_colecoes)
            raise TmdbError("Lista desconhecida.")
        try:
            page = max(1, min(MAX_PAGES, int(page)))
        except (TypeError, ValueError):
            page = 1
        q = {"language": LANGUAGE, "page": page}
        if name == "alta":
            r = self._ask_for(f"/trending/{ {'filme': 'movie', 'serie': 'tv'}.get(kind, 'all') }/week", q)
            sources = [(None, r)]
        else:
            kinds = [kind] if kind in ("filme", "serie") else (["filme"] if name == "estreias" else ["filme", "serie"])
            sources = []
            for tp in kinds:
                route = ROUTE_LIST[name][0 if tp == "filme" else 1]
                sources.append((tp, self._ask_for(f"/{'movie' if tp == 'filme' else 'tv'}/{route}", dict(q, region=home_country.code()) if tp == "filme" else q)))
        all_lists = []
        for tp, r in sources:
            items = []
            for x in r.get("results") or []:
                if not isinstance(x, dict) or not isinstance(x.get("id"), int):
                    continue
                mt = tp or {"movie": "filme", "tv": "serie"}.get(x.get("media_type"))
                if mt:
                    items.append(summary(x, mt))
            all_lists.append(items)
        out = [x for group in zip_longest(*all_lists) for x in group if x]
        try:
            total = min(int(r.get("total_pages") or 1) for _, r in sources)
        except (TypeError, ValueError):
            total = 1
        return out, page < min(total, MAX_PAGES)

    def collections(self, text):
        """As coleções de filmes (as sagas) pelo nome."""
        r = self._ask_for("/search/collection", {"query": " ".join(str(text or "").split())[:120], "language": LANGUAGE, "page": 1})
        out = []
        for x in r.get("results") or []:
            if isinstance(x, dict) and isinstance(x.get("id"), int):
                out.append(dict(summary(dict(x, title=x.get("name"), original_title=x.get("original_name")), "filme"), tipo="colecao", ano=None))
        return out[:10]

    def collection(self, n):
        """Uma coleção de filmes com os filmes dela, na ordem em que saíram (sem data, no fim)."""
        try:
            n = int(n)
        except (TypeError, ValueError):
            raise TmdbError("Essa coleção não tem o número do TMDB.") from None
        x = self._ask_for(f"/collection/{n}", {"language": LANGUAGE})
        movies = [dict(summary(p, "filme"), data=str(p.get("release_date") or "")[:10]) for p in x.get("parts") or [] if isinstance(p, dict) and isinstance(p.get("id"), int)]
        movies.sort(key=lambda f: (not f["data"], f["data"]))
        c = summary(dict(x, title=x.get("name"), original_title=x.get("original_name")), "filme")
        return {"tmdb": x.get("id"), "nome": c["nome"], "capa": c["capa"], "sinopse": c["sinopse"], "itens": movies}

    def details(self, kind, tmdb_id):
        """Os detalhes de um filme ou de uma série, já no formato do app (sem o que é da casa: situação, quem, categoria)."""
        try:
            n = int(tmdb_id)
        except (TypeError, ValueError):
            raise TmdbError("Esse título não tem o número do TMDB.") from None
        route = f"/movie/{n}" if kind == "filme" else f"/tv/{n}"
        x = self._ask_for(route, {"language": LANGUAGE, "append_to_response": "watch/providers,videos," + ("release_dates" if kind == "filme" else "content_ratings"),
                               "include_video_language": "pt,en,null"})
        if x.get("id") != n:  # recusa a resposta vazia (ou a de outro título): ela apagaria onde assistir e o próximo episódio
            raise TmdbError(PIE)
        return details(x, kind)

    def imdb_id(self, kind, n):
        """O código do IMDb de um filme ou de uma série, ou ""."""
        return str(self._ask_for(f"/{'movie' if kind == 'filme' else 'tv'}/{int(n)}/external_ids").get("imdb_id") or "")

    def image(self, full_path, dimension="w342"):
        """Os bytes de uma capa (JPG ou PNG), ou None."""
        if not full_path or not CAPA_RE.match(full_path) or dimension not in SIZES:
            return None
        try:
            req = urllib.request.Request(f"{self.img}/{dimension}{full_path}", headers={"User-Agent": "OdisseIA (Home Assistant)"})
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                datum = r.read(MAX_IMG + 1)
                if r.length:  # Chegou pela metade (com um limite, o read não reclama)
                    return None
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError):
            return None
        if len(datum) > MAX_IMG or not (datum[:3] == b"\xff\xd8\xff" or datum[:8] == b"\x89PNG\r\n\x1a\n"):
            return None
        return datum


def _year(data):
    m = re.match(r"^(\d{4})", str(data or ""))
    return int(m.group(1)) if m else None


def _txt(v, n):
    return " ".join(str(v or "").split())[:n]


def summary(x, kind):
    movie = kind == "filme"
    capa = x.get("poster_path") if isinstance(x.get("poster_path"), str) and CAPA_RE.match(x.get("poster_path") or "") else ""
    return {"tmdb": x.get("id"), "tipo": kind,
            "nome": _txt(x.get("title") if movie else x.get("name"), 160) or _txt(x.get("original_title") if movie else x.get("original_name"), 160),
            "original": _txt(x.get("original_title") if movie else x.get("original_name"), 160),
            "ano": _year(x.get("release_date") if movie else x.get("first_air_date")),
            "data": str((x.get("release_date") if movie else x.get("first_air_date")) or "")[:10],
            "capa": capa, "sinopse": _txt(x.get("overview"), 1200)}


def _names(item_list):
    out = []
    for p in item_list or []:
        n = _txt((p or {}).get("provider_name"), 60) if isinstance(p, dict) else ""
        if n and n not in out:
            out.append(n)
    return out[:12]


def where(x):
    """Onde assistir no Brasil (JustWatch, pelo TMDB): {assinatura, gratis, alugar, comprar, link}."""
    br = (((x.get("watch/providers") or {}).get("results") or {}).get(home_country.code())) or {}
    if not isinstance(br, dict):
        br = {}
    link = br.get("link") if isinstance(br.get("link"), str) and br.get("link", "").startswith("https://") else ""
    return {"assinatura": _names(br.get("flatrate")), "gratis": _names((br.get("free") or []) + (br.get("ads") or [])),
            "alugar": _names(br.get("rent")), "comprar": _names(br.get("buy")), "link": link[:300]}


def _ep(e):
    if not isinstance(e, dict):
        return None
    try:
        d = {"data": str(e.get("air_date") or "")[:10], "temp": int(e.get("season_number") or 0), "ep": int(e.get("episode_number") or 0),
             "nome": _txt(e.get("name"), 120)}
        m = e.get("runtime")
        return dict(d, min=m) if isinstance(m, int) and 0 < m <= 600 else d  # Quanto dura, para O que ver hoje
    except (TypeError, ValueError):
        return None


CINEMA, AT_HOME_MARK = (2, 3), (4, 6)  # os tipos de estreia do TMDB: nos cinemas; no streaming e na TV


def _countries(x, field, country):
    """Os de um país numa resposta por país (o release_dates do filme, o content_ratings da série)."""
    r = x.get(field)
    ps = r.get("results") if isinstance(r, dict) else None
    return [p for p in ps if isinstance(p, dict) and p.get("iso_3166_1") == country] if isinstance(ps, list) else []


def _released(x, country):
    """As estreias do filme no país, cada uma com a data e a idade indicada."""
    return [e for p in _countries(x, "release_dates", country) for e in (p.get("release_dates") or []) if isinstance(e, dict)]


def age(x, kind):
    """A idade indicada no Brasil (L ou os anos), da mesma resposta dos detalhes. Com mais de uma (o
    cinema e o streaming às vezes diferem), a maior. "": ninguém disse."""
    notes_list = [e.get("certification") for e in _released(x, "BR")] if kind == "filme" else [p.get("rating") for p in _countries(x, "content_ratings", "BR")]
    did_find = [i for i in map(age_rating.read, notes_list) if i]
    return max(did_find, key=age_rating.order) if did_find else ""


def trailer(x):
    """O número do trailer no YouTube, da mesma resposta dos detalhes: o trailer antes da chamada (teaser) e, em cada
    um, o em português, o oficial e o mais novo. "": o TMDB não tem nenhum."""
    r = x.get("videos")
    vs = [v for v in (r.get("results") if isinstance(r, dict) else None) or [] if isinstance(v, dict) and v.get("site") == "YouTube"
          and v.get("type") in ("Trailer", "Teaser") and VIDEO_RE.match(str(v.get("key") or ""))]
    vs.sort(key=lambda v: str(v.get("published_at") or ""), reverse=True)
    vs.sort(key=lambda v: (v["type"] != "Trailer", v.get("iso_639_1") != "pt", v.get("official") is not True))
    return vs[0]["key"] if vs else ""


def release(x):
    """O dia em que o filme estreia no país da casa: nos cinemas; sem cinema, no streaming ou na TV. Sem a
    data daqui, a principal do TMDB. "": ninguém sabe."""
    from_here = _released(x, home_country.code())
    for kinds in (CINEMA, AT_HOME_MARK):
        dates = sorted(d for e in from_here if e.get("type") in kinds for d in [str(e.get("release_date") or "")[:10]] if DATA_RE.match(d))
        if dates:
            return dates[0]
    d = str(x.get("release_date") or "")[:10]
    return d if DATA_RE.match(d) else ""


def details(x, kind):
    d = summary(x, kind)
    d["generos"] = [_txt(g.get("name"), 40) for g in x.get("genres") or [] if isinstance(g, dict) and g.get("name")][:6]
    d["onde"] = where(x)
    d["idade"] = age(x, kind)
    d["trailer"] = trailer(x)
    if kind == "filme":
        d["data"] = release(x)
        try:
            d["duracao"] = int(x.get("runtime") or 0) or None
        except (TypeError, ValueError):
            d["duracao"] = None
        c = x.get("belongs_to_collection")
        capa = c.get("poster_path") if isinstance(c, dict) and isinstance(c.get("poster_path"), str) and CAPA_RE.match(c.get("poster_path")) else ""
        d["colecao"] = {"id": c["id"], "nome": _txt(c.get("name"), 160), "capa": capa} if isinstance(c, dict) and isinstance(c.get("id"), int) else None
        return d
    temps = []
    for s in x.get("seasons") or []:
        try:
            n, eps = int(s.get("season_number")), int(s.get("episode_count") or 0)
        except (TypeError, ValueError, AttributeError):
            continue
        if n >= 1 and eps >= 1:  # a temporada 0 são os especiais: fora da conta
            temps.append({"n": n, "episodios": eps})
    d["temporadas"] = sorted(temps, key=lambda t: t["n"])
    d["fim"] = str(x.get("status") or "") in ("Ended", "Canceled")
    nxt = _ep(x.get("next_episode_to_air"))
    d["proximo"] = nxt if nxt and nxt["temp"] >= 1 and nxt["ep"] >= 1 and DATA_RE.match(nxt["data"]) else None
    last = _ep(x.get("last_episode_to_air"))
    d["ultimo"] = last if last and last["temp"] >= 1 and last["ep"] >= 1 else None
    return d
