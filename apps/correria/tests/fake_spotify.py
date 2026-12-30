"""O Spotify de mentira dos testes: o login (PKCE conferido de verdade), a renovação do acesso, os aparelhos, as playlists e a busca. Músicas, artistas e contas inventados."""
import base64
import hashlib
import urllib.parse

from tests.base import FakeServer

CLIENT = "0123456789abcdef0123456789abcdef"
ANA, BETO = {"X-Remote-User-Id": "u-ana", "X-Remote-User-Display-Name": "Ana Exemplo"}, {"X-Remote-User-Id": "u-beto", "X-Remote-User-Display-Name": "Beto Exemplo"}
COVER = "https://i.scdn.co/image/capa"
TV = {"id": "tv0000000001", "name": "TV da sala", "type": "TV", "is_active": True, "is_restricted": False, "volume_percent": 40, "supports_volume": True}
SPEAKER = {"id": "caixa0000001", "name": "Caixa da cozinha", "type": "Speaker", "is_active": False, "is_restricted": False, "volume_percent": 55, "supports_volume": True}


def link(kind, code):
    return {"uri": f"spotify:{kind}:{code}", "external_urls": {"spotify": f"https://open.spotify.com/{kind}/{code}"}}


def images(name):
    return [{"url": f"{COVER}-{name}-{w}", "width": w, "height": w} for w in (640, 300, 64)]


ARTIST = {"name": "Banda do Quintal", **link("artist", "artistaInv0001")}
ALBUM = {"name": "Discos da Varanda", "images": images("varanda"), "artists": [ARTIST], **link("album", "albumInv000001")}
TRACK = {"name": "Café na Janela", "duration_ms": 200000, "artists": [ARTIST, {"name": "Dona Inventada", **link("artist", "artistaInv0002")}], "album": ALBUM, **link("track", "musicaInv00001")}
EPISODE = {"name": "Conversa de domingo", "duration_ms": 1800000, "images": images("podcast"), "show": {"name": "Podcast do Beto", **link("show", "programaInv001")}, **link("episode", "episodioInv001")}
PLAYLIST = {"name": "Faxina de sábado", "images": [{"url": f"{COVER}-faxina", "width": None, "height": None}], "owner": {"display_name": "Ana", **link("user", "ana")}, **link("playlist", "playlistInv001")}
# o que nunca pode aparecer fora da tela: nem numa IA, nem no registro, nem num arquivo
CONTENT = ("Café na Janela", "Banda do Quintal", "Dona Inventada", "Discos da Varanda", "Faxina de sábado", "TV da sala", "musicaInv00001", "playlistInv001", "i.scdn.co")


class FakeSpotify(FakeServer):
    """account: quem entra; problem: {rota: (status, corpo[, cabeçalhos])} no lugar da resposta boa. Os acessos dados ficam em tokens."""

    def __init__(self):
        super().__init__()
        self.problem, self.codes, self.tokens, self.refresh, self.device, self.track, self.playing, self.count = {}, {}, set(), set(), dict(TV), TRACK, True, 0
        self.route_list = {"/api/token": self.token, "/me/player": self.player, "/me/player/devices": self.guard(lambda q, c: {"devices": [TV, SPEAKER, {"name": "Celular", "id": None}, {**TV, "id": "travada00001", "is_restricted": True}]}),
                      "/me/playlists": self.guard(lambda q, c: {"items": [PLAYLIST, None, {"uri": "estranho"}], "next": None}), "/search": self.guard(self.search)}
        for name in ("play", "pause", "next", "previous", "volume", "seek"):
            self.route_list[f"/me/player/{name}"] = self.guard(lambda q, c: None)

    def authorize(self, url, allow=True):
        """A pessoa aceita (ou não) na página do Spotify: devolve o endereço em que o navegador dela para."""
        q = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlsplit(url).query).items()}
        assert q["client_id"] == CLIENT and q["response_type"] == "code" and q["code_challenge_method"] == "S256", q
        if not allow:
            return f"{q['redirect_uri']}?error=access_denied&state={q['state']}"
        code = f"codigo-{len(self.codes)}"
        self.codes[code] = q
        return f"{q['redirect_uri']}?code={code}&state={q['state']}"

    def token(self, handler, body):
        if "token" in self.problem:
            return self.problem["token"]
        f = {k: v[0] for k, v in urllib.parse.parse_qs(body.decode()).items()}
        if f["grant_type"] == "authorization_code":
            asked = self.codes.pop(f["code"], None)
            seal = base64.urlsafe_b64encode(hashlib.sha256(f["code_verifier"].encode()).digest()).rstrip(b"=").decode()
            if not asked or asked["code_challenge"] != seal or asked["redirect_uri"] != f["redirect_uri"]:
                return 400, {"error": "invalid_grant"}
        elif f["refresh_token"] not in self.refresh:
            return 400, {"error": "invalid_grant"}
        self.count += 1
        access, again = f"acesso-{self.count}", f"duradouro-{self.count}"
        self.tokens.add(access)
        self.refresh = {again}  # o de antes para de valer, como o Spotify avisa
        return 200, {"access_token": access, "token_type": "Bearer", "expires_in": 3600, "refresh_token": again, "scope": "playlist-read-private streaming user-modify-playback-state user-read-email user-read-playback-state user-read-private"}

    def guard(self, answer):
        def route(handler, body):
            path = handler.path.split("?")[0]
            if path in self.problem:
                return self.problem[path]
            if handler.headers.get("Authorization", "").removeprefix("Bearer ") not in self.tokens:
                return 401, {"error": {"status": 401, "message": "The access token expired"}}
            data = answer(urllib.parse.parse_qs(urllib.parse.urlsplit(handler.path).query), body)
            return (200, data) if data is not None else (204, b"")
        return route

    def player(self, handler, body):
        def answer(q, c):
            if handler.command == "PUT":
                return None
            return {"is_playing": self.playing, "progress_ms": 65000, "item": self.track, "device": self.device, "actions": {"disallows": {"skipping_prev": True}}} if self.track else None
        return self.guard(answer)(handler, body)

    def search(self, q, c):
        assert q["limit"] == ["5"], q
        if q["q"] == ["nada"]:
            return {}
        return {"tracks": {"items": [TRACK]}, "albums": {"items": [ALBUM]}, "artists": {"items": [{**ARTIST, "images": images("banda")}]}, "playlists": {"items": [None, PLAYLIST]}}

    def sent(self, path, method=None):
        """[(método, a busca do endereço, o corpo)] do que chegou nesta rota."""
        return [(m, {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlsplit(p).query).items()}, c) for m, p, _, c in self.requests
                if p.split("?")[0] == path and method in (None, m)]
