"""O Spotify da Tela cheia: o que está tocando, os aparelhos, as playlists, a busca e os botões, pela Web API, e as rotas /api/spotify/….

O som sai de dois lugares: da própria Tela cheia (o Web Playback SDK, no navegador, que pede o acesso em /api/spotify/token) ou de outro
aparelho que já tem o Spotify. As regras do Spotify (https://developer.spotify.com/policy) mandam aqui:
- nada do que ele responde vai para uma IA, nem é guardado: passa por aqui e vai só para a tela. Por isso não há ferramenta da IA para a
  música, nada daqui entra no estado da tela (/api/estado) e nenhum outro módulo importa este;
- a música, a capa e a playlist levam o endereço de volta para o Spotify; uma lista tem no máximo 20 itens."""
import re
import threading
import time
import urllib.parse

import context
import settings
from ai import screen_chat
from integrations import home_assistant, youtube_player
from integrations.spotify_account import NO_ANSWER, SpotifyError
from services import config, state

SDK = "https://sdk.scdn.co"
COVERS = "https://*.scdn.co https://*.spotifycdn.com"
COVER_RE = re.compile(r"https://(?:[a-z0-9-]+\.)+(?:scdn\.co|spotifycdn\.com)/[^\s\"'<>\\]+")
LINK_RE = re.compile(r"https://open\.spotify\.com/[^\s\"'<>\\]+")
URI_RE = re.compile(r"spotify:(track|episode|album|artist|playlist|show):[A-Za-z0-9]{10,40}")
DEVICE_RE = re.compile(r"[A-Za-z0-9_-]{8,80}")
PLAYLISTS_LIMIT = 20  # regra deles: nunca mais de 20 itens numa lista, e no fim dela o link para o Spotify (developer.spotify.com/documentation/design)
SEARCH_LIMIT = 5  # de cada tipo: com os quatro, os 20 de uma lista
STATE_LASTS = 2  # segundos: as várias telas da casa perguntam uma vez só
TOKEN_LEFT = 300
SEARCH_TYPES = ("track", "artist", "album", "playlist")


def page_csp(body):
    """A CSP da página: a do YouTube e, só com o Spotify ligado, o tocador (o script e o quadro dele) e as capas."""
    csp = youtube_player.page_csp(body)
    if not config.load_config()["spotify_on"]:
        return csp
    # o shared/security.py é igual em todos os apps e não soma nada no script-src
    return csp.replace("script-src 'self'", f"script-src 'self' {SDK}", 1).replace("img-src 'self'", f"img-src 'self' {COVERS}", 1) + f" {SDK}"


def spotify_ready(c=None):
    """O Spotify vale com a chave dele e a Tela cheia ligadas e o painel do CronologIA com os botões no alto, como o YouTube."""
    c = c or config.load_config()
    panel = state.dashboard() if c["spotify_on"] and c["cheia"] else None
    return bool(panel and panel.endswith("&conversa=1"))


# ---- o que o Spotify responde, no formato da tela
def _link(item):
    url = str(((item or {}).get("external_urls") or {}).get("spotify") or "")
    return url if LINK_RE.fullmatch(url) else ""


def _cover(images, width=300):
    """A menor capa que ainda enche o lugar dela; o Spotify manda da maior para a menor, e a de uma playlist, sem o tamanho."""
    urls = [(int(i.get("width") or width), str(i.get("url") or "")) for i in images or [] if isinstance(i, dict)]
    urls = [(w, u) for w, u in urls if COVER_RE.fullmatch(u)]
    big = [x for x in urls if x[0] >= width]
    return min(big)[1] if big else max(urls)[1] if urls else ""


def _people(item):
    return [{"name": str(a.get("name") or ""), "link": _link(a)} for a in item.get("artists") or [] if isinstance(a, dict)]


def _item(raw):
    """Uma música, um episódio, um álbum, um artista ou uma playlist: {uri, kind, name, by, cover, link, duration, context}; None sem ele."""
    raw = raw if isinstance(raw, dict) else {}
    uri = str(raw.get("uri") or "")
    match = URI_RE.fullmatch(uri)
    if not match:
        return None
    kind, album = match[1], raw.get("album") if isinstance(raw.get("album"), dict) else {}
    by = _people(raw)
    if kind == "playlist":
        by = [{"name": str((raw.get("owner") or {}).get("display_name") or ""), "link": _link(raw.get("owner"))}]
    elif kind == "episode":
        by = [{"name": str((raw.get("show") or {}).get("name") or ""), "link": _link(raw.get("show"))}]
    return {"uri": uri, "kind": kind, "name": str(raw.get("name") or ""), "by": [x for x in by if x["name"]], "cover": _cover(raw.get("images") or album.get("images")),
            "link": _link(raw), "duration": int(raw.get("duration_ms") or 0), "context": str(album.get("uri") or "") if URI_RE.fullmatch(str(album.get("uri") or "")) else ""}


def _device(raw):
    return {"id": str(raw.get("id") or ""), "name": str(raw.get("name") or ""), "kind": str(raw.get("type") or "").lower(), "active": raw.get("is_active") is True,
            "volume": raw.get("volume_percent") if isinstance(raw.get("volume_percent"), int) and raw.get("supports_volume") is not False else None}


def _playback(raw):
    """O que está tocando; track None: nada, ou o que o Spotify não diz (um anúncio)."""
    off = ((raw.get("actions") or {}).get("disallows")) or {}
    return {"playing": raw.get("is_playing") is True, "progress": int(raw.get("progress_ms") or 0), "track": _item(raw.get("item")),
            "device": _device(raw["device"]) if isinstance(raw.get("device"), dict) else None,
            "blocked": {name: off.get(key) is True for name, key in (("next", "skipping_next"), ("previous", "skipping_prev"), ("seek", "seeking"))}}


class SpotifyPlayer:
    """O que a Tela cheia pede ao Spotify, com a conta de quem ligou para a casa. O que está tocando fica 2 segundos na memória, e só isso."""

    def __init__(self, accounts, now=time.monotonic):
        self.accounts, self.now = accounts, now
        self.lock = threading.Lock()
        self.last = {}  # login: (quando, o que está tocando)

    def _who(self, login):
        return self.accounts.active(login) or login

    def playback(self, login):
        who = self._who(login)
        with self.lock:
            at, value = self.last.get(who, (0, None))
            if value is None or self.now() - at >= STATE_LASTS:
                value = _playback(self.accounts.call(who, "GET", "/me/player", {"additional_types": "track,episode"}))
                self.last = {who: (self.now(), value)}
        return value

    def devices(self, login):
        """Os que dá para mandar tocar: o Spotify mostra também uns que não aceitam ordem de fora, ou sem o código."""
        raw = self.accounts.call(self._who(login), "GET", "/me/player/devices").get("devices") or []
        return {"devices": [_device(d) for d in raw if isinstance(d, dict) and d.get("id") and d.get("is_restricted") is not True]}

    def playlists(self, login):
        raw = self.accounts.call(self._who(login), "GET", "/me/playlists", {"limit": PLAYLISTS_LIMIT})
        return {"items": [x for x in map(_item, raw.get("items") or []) if x], "more": "https://open.spotify.com/collection/playlists"}

    def search(self, login, text):
        text = " ".join(str(text or "").split())[:200]
        if not text:
            return {"groups": [], "more": ""}
        raw = self.accounts.call(self._who(login), "GET", "/search", {"q": text, "type": ",".join(SEARCH_TYPES), "limit": SEARCH_LIMIT})
        found = [(kind, [x for x in map(_item, (raw.get(kind + "s") or {}).get("items") or []) if x]) for kind in SEARCH_TYPES]
        return {"groups": [{"kind": kind, "items": items} for kind, items in found if items], "more": "https://open.spotify.com/search/" + urllib.parse.quote(text, safe="")}

    def command(self, login, action, c):
        """Um botão. A próxima e a anterior não se repetem sozinhas: o primeiro pedido pode ter chegado, e a música pularia duas vezes."""
        who, device = self._who(login), str(c.get("device") or "")
        if device and not DEVICE_RE.fullmatch(device):
            raise ValueError("Escolha um aparelho da lista.")
        target = {"device_id": device} if device else {}
        if action == "play":
            self._play(who, target, c)
        elif action == "pause":
            self.accounts.call(who, "PUT", "/me/player/pause", target)
        elif action in ("next", "previous"):
            self.accounts.call(who, "POST", f"/me/player/{action}", target)
        elif action == "volume":
            self.accounts.call(who, "PUT", "/me/player/volume", {"volume_percent": _whole(c.get("value"), 100), **target})
        elif action == "seek":
            self.accounts.call(who, "PUT", "/me/player/seek", {"position_ms": _whole(c.get("value"), 24 * 3600 * 1000), **target})
        elif action == "transfer":
            if not device:
                raise ValueError("Escolha um aparelho da lista.")
            self.accounts.call(who, "PUT", "/me/player", body={"device_ids": [device], "play": True})
        else:
            raise LookupError("Não achei.")
        with self.lock:
            self.last.clear()
        return {"ok": True}

    def _play(self, who, target, c):
        uri, album = str(c.get("uri") or ""), str(c.get("context") or "")
        if not uri:
            return self.accounts.call(who, "PUT", "/me/player/play", target)
        match = URI_RE.fullmatch(uri)
        if not match or (album and not URI_RE.fullmatch(album)):
            raise ValueError("Isso não toca no Spotify.")
        if match[1] not in ("track", "episode"):
            body = {"context_uri": uri}
        elif album:  # com o álbum junto, a música seguinte vem depois dela
            body = {"context_uri": album, "offset": {"uri": uri}}
        else:
            body = {"uris": [uri]}
        return self.accounts.call(who, "PUT", "/me/player/play", target, body)

    def token(self, login):
        """O acesso que o tocador do navegador pede: vence em até uma hora. O duradouro nunca sai do servidor. Perto do fim, já vai outro: o
        tocador pediria de novo logo em seguida."""
        who = self._who(login)
        value, seconds = self.accounts.access(who)
        if seconds < TOKEN_LEFT:
            value, seconds = self.accounts.access(who, renew=True)
        return {"token": value, "expires_in": seconds}


def _whole(value, top):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= top:
        raise ValueError("Esse número não vale.")
    return int(value)


# ---- as rotas (server.py), sempre depois do permitido()
def _https_address():
    """O endereço https da casa, para quem abriu pelo da rede: o Spotify só volta para ele. "" sem um."""
    if not settings.TOKEN:
        return ""
    try:
        url = str((home_assistant.ha_get("/config", timeout=5) or {}).get("external_url") or "")
    except NO_ANSWER:
        return ""  # sem resposta, a tela só não diz qual é o endereço
    return url if url.startswith("https://") else ""


def _settings_view(login):
    return {**context.SPOTIFY.status(login), "https": _https_address()}


def spotify_get(path, query, login):
    if path == "/api/spotify/account":
        return _settings_view(login)
    if not spotify_ready():
        raise ValueError("O Spotify da Tela cheia está desligado.")
    player = context.SPOTIFY_PLAYER
    if path == "/api/spotify/playback":
        return player.playback(login)
    if path == "/api/spotify/devices":
        return player.devices(login)
    if path == "/api/spotify/playlists":
        return player.playlists(login)
    if path == "/api/spotify/search":
        return player.search(login, (query.get("q") or [""])[0])
    raise LookupError("Não achei.")


def spotify_post(path, c, headers):
    person, login = screen_chat.screen_person(headers)
    accounts, action = context.SPOTIFY, path.removeprefix("/api/spotify/")
    if action == "client":  # só de quem administra, como o forget (access.SO_ADMIN)
        accounts.set_client(c.get("client_id"))
    elif action == "forget":
        accounts.forget()
    elif action == "unlink":
        accounts.unlink(login)
    elif not config.load_config()["spotify_on"]:
        raise ValueError("O Spotify da Tela cheia está desligado.")
    elif action == "login":
        return {"url": accounts.login_url(login, person["nome"], c.get("return"))}
    elif action == "finish":
        accounts.finish(login, c.get("address"))
    elif action == "share":
        accounts.share(login, c.get("on") is True)
    elif not spotify_ready():
        raise ValueError("O Spotify da Tela cheia está desligado.")
    elif action == "token":
        return context.SPOTIFY_PLAYER.token(login)
    else:
        return context.SPOTIFY_PLAYER.command(login, action, c)
    return _settings_view(login)


def answer(request, body=None):
    """(o status, a resposta) de um pedido a /api/spotify/…; body None é uma leitura. O código do erro diz à tela o que mostrar no lugar."""
    url = urllib.parse.urlparse(request.path)
    try:
        if body is None:
            return 200, spotify_get(url.path, urllib.parse.parse_qs(url.query), screen_chat.screen_person(request.headers)[1])
        return 200, spotify_post(url.path, body, request.headers)
    except SpotifyError as e:
        return 400, {"erro": str(e), "codigo": e.code, "wait": e.wait}
    except (ValueError, LookupError) as e:
        return 400, {"erro": str(e)}
