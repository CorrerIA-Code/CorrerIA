"""O IGDB (igdb.com, da Twitch): a busca e os detalhes dos jogos, as listas prontas, as coleções (as séries de jogos) e as capas. A conta é
de cada casa: um app grátis no Twitch Developers dá o Client ID e o Client Secret; com eles, o acesso (vale uns 60 dias) sai do
id.twitch.tv e fica só na memória. Os pedidos são POST com o texto da consulta (Apicalypse). Os nomes e as sinopses vêm em inglês: o IGDB
não tem português. Nada aqui grava."""
import http.client
import json
import re
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

from integrations.igdb_popularity import QUERY, PopularityTypes

API = "https://api.igdb.com/v4"
TOKEN = "https://id.twitch.tv/oauth2/token"
IMG = "https://images.igdb.com/igdb/image/upload"
CAPA_RE = re.compile(r"^[a-z0-9]{2,40}$")
TAMANHOS = ("t_cover_small", "t_cover_big")
MAX_IMG = 3 * 1024 * 1024
UA = "OdisseIA (Home Assistant)"
# as listas prontas do Adicionar, com os mesmos ids das do TMDB (a tela troca só o nome)
VIDEO_RE = re.compile(r"^[A-Za-z0-9_-]{6,20}$")  # o número de um vídeo do YouTube
LISTAS = {"alta": "Em alta", "populares": "Mais jogados", "avaliados": "Mais bem avaliados", "colecoes": "Coleções", "estreias": "Lançamentos"}
POPULARITY = {"alta": "visits", "populares": "playing"}  # o nome do tipo no IGDB: as visitas à página do jogo, e quem o pôs em Jogando
POR_PAGINA = 20
MAX_PAGINAS = 10
CAMPOS = ("fields name,first_release_date,cover.image_id,game_type.type,category,version_parent,summary,genres.name,"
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
PLATAFORMAS = {"PC (Microsoft Windows)": "PC", "Web browser": "Navegador", "Mac": "Mac", "Linux": "Linux"}
_TOKENS = {}  # (Client ID, Client Secret, endereço) → (acesso, até quando): um para o app todo
_TRAVA = threading.Lock()


TORTA = "O IGDB não respondeu direito. Tente de novo daqui a pouco."


class ErroIGDB(Exception):
    """Um erro para mostrar na tela, já em português."""


class ListGone(ErroIGDB):
    """O IGDB não tem mais o tipo de popularidade de uma lista."""


class IGDB:
    def __init__(self, cliente, segredo, api=API, token=TOKEN, img=IMG, timeout=12, popularity=None):
        self.popularity = popularity or PopularityTypes()
        self.cliente = str(cliente or "").strip()
        self.segredo = str(segredo or "").strip()
        self.api = api.rstrip("/")
        self.token_url = token
        self.img = img.rstrip("/")
        self.timeout = timeout

    def _token(self, novo=False):
        k = (self.cliente, self.segredo, self.token_url)
        with _TRAVA:
            v = _TOKENS.get(k)
        if v and not novo and v[1] > time.time() + 60:
            return v[0]
        corpo = urllib.parse.urlencode({"client_id": self.cliente, "client_secret": self.segredo, "grant_type": "client_credentials"}).encode()
        req = urllib.request.Request(self.token_url, data=corpo, method="POST", headers={"Content-Type": "application/x-www-form-urlencoded", "User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                j = json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            if e.code in (400, 401, 403):
                raise ErroIGDB("A Twitch não aceitou o Client ID e o Client Secret. Confira em Mais › Configurações › Integrações.") from None
            raise ErroIGDB(f"A Twitch respondeu com erro ({e.code}).") from None
        except (http.client.HTTPException, urllib.error.URLError, OSError, ValueError):
            raise ErroIGDB("Não consegui falar com a Twitch agora. Confira a internet do Home Assistant.") from None
        tok = j.get("access_token") if isinstance(j, dict) else None
        if not isinstance(tok, str) or not tok:
            raise ErroIGDB("A Twitch não mandou o acesso ao IGDB.")
        try:
            dura = int(j.get("expires_in") or 3600)
        except (TypeError, ValueError):
            dura = 3600
        with _TRAVA:
            _TOKENS[k] = (tok, time.time() + dura)
        return tok

    def _pedir(self, rota, consulta, de_novo=True):
        if not self.cliente or not self.segredo:
            raise ErroIGDB("Falta a conta do IGDB. Ponha a conta em Mais › Configurações › Integrações.")
        cab = {"Client-ID": self.cliente, "Authorization": "Bearer " + self._token(), "Accept": "application/json",
               "Content-Type": "text/plain", "User-Agent": UA}
        req = urllib.request.Request(f"{self.api}/{rota}", data=consulta.encode("utf-8"), method="POST", headers=cab)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                j = json.loads(r.read() or b"[]")
        except urllib.error.HTTPError as e:
            if e.code in (401, 403) and de_novo:  # o acesso venceu: um novo, uma vez
                self._token(novo=True)
                return self._pedir(rota, consulta, False)
            if e.code in (401, 403):
                raise ErroIGDB("O IGDB não aceitou o acesso. Confira o Client ID e o Client Secret em Mais › Configurações › Integrações.") from None
            if e.code == 429:
                raise ErroIGDB("O IGDB pediu um tempo: foram muitos pedidos. Tente de novo daqui a pouco.") from None
            raise ErroIGDB(f"O IGDB respondeu com erro ({e.code}).") from None
        except (http.client.HTTPException, ValueError):  # A resposta que veio pela metade ou não é JSON
            raise ErroIGDB(TORTA) from None
        except OSError:  # o URLError também é um
            raise ErroIGDB("Não consegui falar com o IGDB agora. Confira a internet do Home Assistant.") from None
        if not isinstance(j, list):
            raise ErroIGDB(TORTA)
        return [x for x in j if isinstance(x, dict)]

    def testar(self):
        """O Client ID e o Client Secret valem? (um acesso novo e uma consulta pequena)"""
        self._token(novo=True)
        self._pedir("games", "fields name; limit 1;")
        return True

    def buscar(self, texto):
        """Jogos pelo nome: as coleções (as séries de jogos) que combinam vêm na frente (até 2), depois os jogos (até 20)."""
        texto = " ".join(str(texto or "").split())[:120]
        if len(texto) < 2:
            return []
        q = texto.replace('"', " ").replace("\\", " ")
        if m := LINK_RE.search(texto):  # O link da página do jogo no IGDB
            rs = self._pedir("games", f'{CAMPOS} where slug = "{m[1].lower()}"; limit 1;')
            return [resumo(x) for x in rs if valido(x, NOT_BY_NAME)]
        rs = self._pedir("games", f'search "{q}"; {CAMPOS} where version_parent = null; limit 40;')
        jogos = [resumo(x) for x in rs if valido(x, NOT_IN_SEARCH)]
        alvo, cols, vistas = _sa(texto), [], set()
        if len(texto) >= 3 and not any(_sa(j["nome"]) == alvo for j in jogos):
            # O search do IGDB põe na frente os jogos mais conhecidos da série, e o do nome pedido pode ficar fora dos 40. O nome inteiro e o apelido
            # (o alternative_names, como «WoW») vêm na frente.
            try:
                extra = self._pedir("games", f'{CAMPOS} where (name ~ "{q}" | alternative_names.name ~ "{q}") & version_parent = null; sort total_rating_count desc; limit 10;')
            except ErroIGDB:  # a segunda busca é a mais: sem ela, o que o search achou
                extra = []
            ja = {j["igdb"] for j in jogos}
            jogos = [resumo(x) for x in extra if valido(x, NOT_BY_NAME) and x["id"] not in ja] + jogos
        if len(texto) >= 3:  # as coleções pelo nome delas (uma série pode ter outro nome que os jogos)
            try:
                for c in self.colecoes(q):
                    vistas.add(c["igdb"])
                    cols.append(c)
            except ErroIGDB:  # a busca das coleções é a mais: sem ela, os jogos
                pass
        for j in jogos:
            c = j.get("colecao")
            if c and c["id"] not in vistas and alvo in _sa(c["nome"]):
                vistas.add(c["id"])
                cols.append(como_colecao(c))
        return cols[:2] + jogos[:20]

    def colecoes(self, texto):
        """As coleções (as séries de jogos) cujo nome contém o texto, com a capa de um jogo delas (até 5)."""
        q = " ".join(str(texto or "").replace('"', " ").replace("\\", " ").split())[:120]
        cs = [c for c in self._pedir("collections", f'fields name; where name ~ *"{q}"*; limit 5;') if isinstance(c.get("id"), int) and _txt(c.get("name"), 160)]
        if not cs:
            return []
        capas = {}
        ids = ",".join(str(c["id"]) for c in cs)
        for x in self._pedir("games", f"fields cover.image_id,collections,game_type.type,category; where collections = ({ids}) & version_parent = null; sort total_rating_count desc; limit 50;"):
            capa = _capa(x.get("cover"))
            for c in x.get("collections") or []:
                n = c.get("id") if isinstance(c, dict) else c
                if capa and isinstance(n, int) and n not in capas:
                    capas[n] = capa
        return [como_colecao({"id": c["id"], "nome": _txt(c["name"], 160), "capa": capas.get(c["id"], "")}) for c in cs]

    def por_ids(self, ids):
        """Os jogos destes números, na mesma ordem (os que o IGDB não tem ficam de fora)."""
        ids = [int(i) for i in ids if isinstance(i, int) and not isinstance(i, bool)][:500]
        if not ids:
            return []
        rs = {x["id"]: x for x in self._pedir("games", f"{CAMPOS} where id = ({','.join(map(str, ids))}); limit {len(ids)};") if isinstance(x.get("id"), int)}
        return [rs[i] for i in ids if i in rs]

    def _most_popular(self, nome, limit, offset):
        """As linhas da popularidade de uma lista, da maior para a menor."""
        def ask(again):
            number = self.popularity.number(POPULARITY[nome], lambda: self._pedir("popularity_types", QUERY), again)
            if number is None:
                raise ListGone(f"O IGDB não tem mais a lista {LISTAS[nome]}.")
            return self._pedir("popularity_primitives", f"fields game_id,value; sort value desc; limit {limit}; offset {offset}; where popularity_type = {number};")
        # A primeira página nunca vem vazia: se veio, o número pode ter mudado hoje
        return ask(False) or (ask(True) if not offset else [])

    def lista(self, nome, pagina=1):
        """Uma lista pronta: (jogos, tem_mais). Em alta e Mais jogados pela popularidade do IGDB; Mais bem avaliados pela
        nota (com muitas notas); Lançamentos: os dos últimos 90 dias que a turma mais esperava."""
        if nome not in LISTAS or nome == "colecoes":  # as coleções saem dos jogos (server.lista_colecoes)
            raise ErroIGDB("Lista desconhecida.")
        try:
            pagina = max(1, min(MAX_PAGINAS, int(pagina)))
        except (TypeError, ValueError):
            pagina = 1
        if nome in POPULARITY:
            n = POR_PAGINA + 10  # alguns saem (DLC, edições): pede um pouco mais
            pp = self._most_popular(nome, n, (pagina - 1) * n)
            ids = list(dict.fromkeys(p["game_id"] for p in pp if isinstance(p.get("game_id"), int)))
            jogos = [resumo(x) for x in self.por_ids(ids) if valido(x, NOT_IN_LISTS)]
            # todos os que ficaram (até n): cortar aqui perderia jogos, porque a página seguinte começa depois deles
            return jogos, len(pp) >= n and pagina < MAX_PAGINAS
        off = (pagina - 1) * POR_PAGINA
        if nome == "avaliados":
            rs = self._pedir("games", f"{CAMPOS} where total_rating_count > 150 & version_parent = null; sort total_rating desc; limit {POR_PAGINA}; offset {off};")
        else:
            agora = int(time.time())
            rs = self._pedir("games", f"{CAMPOS} where first_release_date >= {agora - 90 * 86400} & first_release_date <= {agora} & version_parent = null & hypes > 0; "
                                      f"sort hypes desc; limit {POR_PAGINA}; offset {off};")
        return [resumo(x) for x in rs if valido(x, NOT_IN_LISTS)], len(rs) >= POR_PAGINA and pagina < MAX_PAGINAS

    def colecao(self, n):
        """Uma coleção (uma série de jogos) com os jogos dela, na ordem em que saíram (sem data, no fim)."""
        try:
            n = int(n)
        except (TypeError, ValueError):
            raise ErroIGDB("Essa coleção não tem o número do IGDB.") from None
        c = self._pedir("collections", f"fields name; where id = {n};")
        if not c:
            raise ErroIGDB("O IGDB não achou essa coleção.")
        rs = self._pedir("games", f"{CAMPOS} where collections = ({n}) & version_parent = null; limit 200;")
        jogos = sorted((resumo(x) for x in rs if valido(x, NOT_IN_COLLECTION)), key=lambda j: (not j["data"], j["data"]))[:100]
        return {"igdb": n, "nome": _txt(c[0].get("name"), 160) or "Sem nome", "capa": next((j["capa"] for j in jogos if j["capa"]), ""),
                "sinopse": "", "itens": jogos}

    def detalhes(self, n):
        """Os detalhes de um jogo, já no formato do app (sem o que é da casa)."""
        try:
            n = int(n)
        except (TypeError, ValueError):
            raise ErroIGDB("Esse jogo não tem o número do IGDB.") from None
        rs = self.por_ids([n])
        if not rs:
            raise ErroIGDB("O IGDB não achou esse jogo.")
        return self._com_tempo({n: detalhes(rs[0])})[n]

    def varios(self, ids):
        """Os detalhes de vários jogos num pedido só (uma coleção inteira): {número: detalhes}."""
        out = {}
        for i in range(0, len(ids), 200):
            for x in self.por_ids(ids[i:i + 200]):
                out[x["id"]] = detalhes(x)
        return self._com_tempo(out)

    def tempos(self, ids):
        """O tempo médio para terminar cada jogo, em minutos: {número: {h: só a história, n: com extras, c: com tudo}}."""
        out = {}
        for i in range(0, len(ids), 500):
            quais = ids[i:i + 500]
            for x in self._pedir("game_time_to_beats", f"fields game_id,hastily,normally,completely; where game_id = ({','.join(map(str, quais))}); limit {len(quais)};"):
                n = x.get("game_id")
                if isinstance(n, int):
                    out[n] = {k: round(x[c] / 60) for k, c in (("h", "hastily"), ("n", "normally"), ("c", "completely"))
                              if isinstance(x.get(c), int) and not isinstance(x[c], bool) and x[c] >= 60}
        return out

    def _com_tempo(self, dets):
        """O tempo é a mais: sem ele, os detalhes ficam sem a chave, e o app pergunta de novo depois. {}: o IGDB não diz."""
        try:
            ts = self.tempos(list(dets)) if dets else {}
        except ErroIGDB:
            return dets
        for n, d in dets.items():
            d["tempo"] = ts.get(n) or {}
        return dets

    def imagem(self, capa, tamanho="t_cover_big"):
        """Os bytes de uma capa (JPG), ou None."""
        if not capa or not CAPA_RE.match(capa) or tamanho not in TAMANHOS:
            return None
        try:
            req = urllib.request.Request(f"{self.img}/{tamanho}/{capa}.jpg", headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                dado = r.read(MAX_IMG + 1)
                if r.length:  # Chegou pela metade (com um limite, o read não reclama)
                    return None
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError):
            return None
        if len(dado) > MAX_IMG or dado[:3] != b"\xff\xd8\xff":
            return None
        return dado


def _sa(s):
    s = unicodedata.normalize("NFKD", str(s or "").lower())
    return " ".join("".join(c for c in s if not unicodedata.combining(c)).split())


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


def valido(x, hidden):
    return isinstance(x.get("id"), int) and bool(_txt(x.get("name"), 160)) and not x.get("version_parent") and kind(x) not in hidden


def _data(x):
    try:
        return datetime.fromtimestamp(int(x.get("first_release_date")), timezone.utc).strftime("%Y-%m-%d")
    except (TypeError, ValueError, OverflowError, OSError):
        return ""


def _capa(c):
    v = c.get("image_id") if isinstance(c, dict) else None
    return v if isinstance(v, str) and CAPA_RE.match(v) else ""


def resumo(x):
    data = _data(x)
    cols = [c for c in x.get("collections") or [] if isinstance(c, dict) and isinstance(c.get("id"), int) and _txt(c.get("name"), 160)]
    capa = _capa(x.get("cover"))
    return {"igdb": x["id"], "tipo": "jogo", "nome": _txt(x.get("name"), 160), "original": "", "ano": int(data[:4]) if data else None,
            "data": data, "capa": capa, "sinopse": _txt(x.get("summary"), 1200),
            "colecao": {"id": cols[0]["id"], "nome": _txt(cols[0]["name"], 160), "capa": capa} if cols else None}


def como_colecao(c):
    """Uma coleção como um resultado da busca (a capa é a do jogo em que ela apareceu)."""
    return {"igdb": c["id"], "tipo": "colecao_jogos", "nome": c["nome"], "original": "", "ano": None, "data": "", "capa": c.get("capa") or "", "sinopse": ""}


def plataformas(x):
    out = []
    for p in x.get("platforms") or []:
        n = _txt(p.get("name"), 60) if isinstance(p, dict) else ""
        n = PLATAFORMAS.get(n, n)
        if n and n not in out:
            out.append(n)
    return out[:12]


def trailer(x):
    """O número do vídeo no YouTube: o que se chama trailer antes dos outros. "": o IGDB não tem nenhum."""
    vs = [v for v in x.get("videos") or [] if isinstance(v, dict) and VIDEO_RE.match(str(v.get("video_id") or ""))]
    vs.sort(key=lambda v: "trailer" not in str(v.get("name") or "").lower())
    return vs[0]["video_id"] if vs else ""


def detalhes(x):
    d = resumo(x)
    d["generos"] = [_txt(g.get("name"), 40) for g in x.get("genres") or [] if isinstance(g, dict) and g.get("name")][:6]
    d["plataformas"] = plataformas(x)
    url = x.get("url") if isinstance(x.get("url"), str) and x["url"].startswith("https://www.igdb.com/") else ""
    d["link"] = url[:300]
    d["trailer"] = trailer(x)
    return d
