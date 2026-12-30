"""O mapa aberto (OpenStreetMap, pelo Overpass): as lojas e os postos de perto da casa. São dois servidores de voluntários, da service-addresses.json: o segundo entra sozinho quando o primeiro não
responde, recusa por limite, para no meio ou diz que não há nada."""
import http.client
import json
import os
import time
import urllib.parse
import urllib.request

from integrations import web
from services import official_tables
import settings

TEST_SERVERS = tuple(filter(None, os.environ.get("OFERTAS_OVERPASS", "").split(",")))
AGENT = "EconomIA (+https://github.com/CorrerIA-Code/CorrerIA)"  # os dois pedem o nome do aplicativo e a página dele
MAX_ANSWER, TIMEOUT = 8_000_000, 40
MARGIN = 100  # metros: o que o arredondamento da casa pode tirar do círculo
REST = 600  # segundos: o que acabou de falhar fica para depois do outro
_failed = {}  # {servidor: quando}


class SilentMap(Exception):
    """Nenhum dos servidores respondeu."""


def around(lat, lon, radius):
    """O círculo do pedido, com a casa arredondada para uns 100 metros: os servidores pedem para não receber nada que diga de quem é. Quem chama corta pela distância de verdade."""
    return f"(around:{radius + MARGIN},{lat:.3f},{lon:.3f})"


def _ask(server, query):
    req = urllib.request.Request(server, data=urllib.parse.urlencode({"data": query}).encode(), method="POST", headers={"User-Agent": AGENT, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        answer = json.loads(web._read_it(r, MAX_ANSWER).decode("utf-8"))
    places = answer.get("elements") if isinstance(answer, dict) else None
    if not isinstance(places, list) or "error" in str(answer.get("remark")).lower():  # a busca que passou do tempo responde 200, com o erro no remark
        raise ValueError("a resposta veio pela metade")
    return places


def ask(query):
    """[os lugares]. Vazio só quando nenhum achou nada: fora da região que um servidor guarda, ele responde que não há nada."""
    answered, now = False, time.monotonic()
    servers = TEST_SERVERS or [official_tables.address(name) for name in official_tables.MAP_SERVERS]
    for server in sorted(servers, key=lambda s: s in _failed and now - _failed[s] < REST):
        try:
            places = _ask(server, query)
        except (OSError, ValueError, http.client.HTTPException) as e:
            _failed[server] = time.monotonic()
            settings.log(f"mapa: {urllib.parse.urlsplit(server).hostname} não respondeu ({type(e).__name__}: {e})")
            continue
        if places:
            return places
        answered = True
    if answered:
        return []
    raise SilentMap("nenhum servidor do OpenStreetMap respondeu")
