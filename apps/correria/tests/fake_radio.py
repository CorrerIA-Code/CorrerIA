"""O Radio Browser e as estações de mentira dos testes. Os nomes têm um IP da internet no DNS inventado (o internet_of do fake_sites.py), e a conferência de
endereço roda como na casa: a estação que aponta para a rede da casa é recusada de verdade."""
import json
import urllib.parse

from tests.fake_sites import HOME_IP, Site

LIST_IP, SECOND_IP, STREAM_IP = "9.9.9.10", "9.9.9.11", "9.9.9.12"
NAMES = {"all.api.radio-browser.info": [LIST_IP], "de9.api.radio-browser.info": [LIST_IP], "fi9.api.radio-browser.info": [SECOND_IP], "som.exemplo.com": [STREAM_IP], "casa.exemplo.com": [HOME_IP]}


def uuid(n):
    return f"00000000-0000-4000-8000-{n:012d}"


def raw(n, name, url="http://som.exemplo.com/ao-vivo", country="BR", state="Paraná", tags="jazz,noite", **more):
    return {"stationuuid": uuid(n), "name": name, "url": url, "url_resolved": url, "countrycode": country, "state": state, "tags": tags, "codec": "MP3", "bitrate": 128, "hls": 0, "lastcheckok": 1, **more}


STATIONS = [raw(1, "Rádio Farol"), raw(2, "Farol do Sul FM", tags="mpb"), raw(3, "Rádio da Rede de Casa", "http://casa.exemplo.com/som", tags="casa"), raw(4, "Rádio Parada", "http://som.exemplo.com/fora"),
            raw(5, "Lisbon Lighthouse", country="PT", state="Lisboa", tags="farol"), raw(6, "Rádio Segura", "https://som.exemplo.com/ao-vivo", tags="seguro"), raw(7, "Rádio que Sumiu", "http://sumiu.exemplo.com/")]


class FakeRadioBrowser(Site):
    """down: não responde. queries: [(caminho, {campo: valor})]; agents: quem disse que pedia."""

    def __init__(self, stations=None):
        super().__init__()
        self.stations, self.queries, self.agents, self.down = list(STATIONS if stations is None else stations), [], [], False
        for path in ("/json/servers", "/json/stations/search", "/json/stations/byuuid"):
            self.pages[path] = self.answer
        self.pages.update({f"/json/url/{s['stationuuid']}": self.answer for s in self.stations})

    def answer(self, handler):
        path, _, query = handler.path.partition("?")
        q = {k: v[0] for k, v in urllib.parse.parse_qs(query).items()}
        self.queries.append((path, q))
        self.agents.append(handler.headers.get("User-Agent"))
        found = [{"ip": "1.1.1.1", "name": n} for n in ("de9.api.radio-browser.info", "fi9.api.radio-browser.info", "de9.api.radio-browser.info.exemplo.com", "")]
        if path.endswith("byuuid"):
            found = [s for s in self.stations if s["stationuuid"] == q["uuids"]]
        elif path.endswith("search"):
            field = {"tag": "tags"}.get(f := next(k for k in ("name", "state", "tag") if k in q), f)
            found = [s for s in self.stations if q[f].lower() in s[field].lower() and q.get("countrycode", s["countrycode"]) == s["countrycode"]]
        data = json.dumps(found).encode()
        handler.send_response(503 if self.down else 200)
        handler.send_header("Content-Length", str(len(data)))
        handler.end_headers()
        handler.wfile.write(data)


def stream_site():
    """As estações: uma no ar, uma parada, uma que manda para dentro da casa e uma página no lugar do som."""
    return Site({"/ao-vivo": (200, b"som", {"Content-Type": "audio/mpeg"}), "/fora": (404, "não há", {}), "/pagina": (200, "<h1>oi</h1>", {}),
                 "/desvio": (302, "", {"Location": "http://casa.exemplo.com/som"}), "/antiga": old_server})


def old_server(handler):
    """Um servidor antigo, que responde «ICY 200 OK» no lugar do HTTP."""
    handler.wfile.write(b"ICY 200 OK\r\nicy-name:Antiga\r\n\r\nsom")
    handler.close_connection = True
