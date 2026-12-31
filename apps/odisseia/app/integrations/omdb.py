"""As notas de um filme ou de uma série no IMDb, no Rotten Tomatoes e no Metacritic, pela OMDb (omdbapi.com), com a chave grátis da casa. O pedido leva só
o código do IMDb. A OMDb responde 200 com {"Response": "False", "Error": …} ao que não achou, e 401 à chave recusada e ao limite do dia."""
import http.client
import json
import re
import urllib.error
import urllib.parse
import urllib.request

from shared import key_domains

API = "https://www.omdbapi.com"
KEY_RE = re.compile(r"^[A-Za-z0-9]{6,40}$")
IMDB_RE = re.compile(r"^tt\d{7,10}$")
TEST_ID = "tt1285016"  # o do exemplo da documentação
MAX_BYTES = 256 * 1024
BAD_KEY = "A OMDb não aceitou a chave. Confira se ela foi copiada inteira e se você abriu o link do e-mail deles."
LIMIT = "As consultas de hoje acabaram. As notas voltam amanhã."
SILENT = "A OMDb não respondeu. Tente de novo daqui a pouco."


class OmdbError(Exception):
    """Uma frase para a tela. limit: acabou o dia."""

    def __init__(self, text, limit=False):
        super().__init__(text)
        self.limit = limit


def _error_text(e):
    try:
        with e:
            return str(json.loads(e.read(MAX_BYTES)).get("Error") or "")
    except (AttributeError, ValueError, OSError, http.client.HTTPException):
        return ""


def ask(key, imdb_id, api=API, timeout=12):
    """A resposta inteira da OMDb, ou {} se ela não conhece o código."""
    req = urllib.request.Request(f"{api}/?{urllib.parse.urlencode({'apikey': key, 'i': imdb_id})}", headers={"Accept": "application/json", "User-Agent": "OdisseIA"})
    try:
        with key_domains.open_with_key("omdb", req, timeout=timeout) as r:
            answer = json.loads(r.read(MAX_BYTES))
    except urllib.error.HTTPError as e:
        if e.code == 401:
            limit = "limit" in _error_text(e).lower()
            raise OmdbError(LIMIT if limit else BAD_KEY, limit) from None
        e.close()
        raise OmdbError(SILENT) from None
    except (OSError, ValueError, http.client.HTTPException):  # o endereço leva a chave: o erro do programa não vai para o registro
        raise OmdbError(SILENT) from None
    if not isinstance(answer, dict):
        raise OmdbError(SILENT)
    return answer if answer.get("Response") == "True" else {}


def _number(value):
    m = re.match(r"^(\d{1,3}(?:\.\d)?)\s*(?:%|/\s*100?)?$", str(value or "").strip())
    return float(m[1]) if m else None


def _whole(value):
    digits = re.sub(r"\D", "", str(value or ""))
    return int(digits) if digits else 0


def ratings(answer):
    """{imdb, imdb_votes, rotten, metacritic} do que a resposta tem: o IMDb de 0 a 10, os outros de 0 a 100. A OMDb escreve «N/A» no que falta."""
    found = {str(x.get("Source")): x.get("Value") for x in answer.get("Ratings") or [] if isinstance(x, dict)}
    values = {"imdb": _number(answer.get("imdbRating")) or _number(found.get("Internet Movie Database")),
              "rotten": _number(found.get("Rotten Tomatoes")), "metacritic": _number(answer.get("Metascore")) or _number(found.get("Metacritic"))}
    out = {k: v for k, v in values.items() if v is not None and v <= (10 if k == "imdb" else 100)}
    if "imdb" in out and _whole(answer.get("imdbVotes")):
        out["imdb_votes"] = _whole(answer.get("imdbVotes"))
    return out
