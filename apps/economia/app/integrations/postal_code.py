"""O endereço de um CEP."""
import contextlib
import json
import os
import re
import threading
import urllib.request
from datetime import datetime, timedelta, timezone

from data import files as data_files
from helpers import dates, text_economia as text
from integrations import web
from services import official_tables
import settings
from shared import api_versions


def _home_cep(cfg):
    """« (rua, bairro, cidade - UF)» do CEP da casa, se já foi procurado (a busca não espera a BrasilAPI)."""
    g = cep_address(cfg.get("cep"), network=False)
    return f" ({address_txt(g)})" if g and not g.get("nada") else ""


def cep_city(cep, cache):
    """(cidade, UF) do CEP: a da última leitura dos encartes, só se é a deste CEP; senão a do endereço que o app já guardou dele (cep.json) e, por
    último, a do ViaCEP, que fica guardada lá também. (None, None) sem resposta."""
    cep = re.sub(r"\D", "", str(cep or ""))
    c = cache.get("_cep") or {}
    if c.get("cep") == cep and c.get("cidade") and c.get("uf"):
        return c["cidade"], c["uf"]
    g = cep_address(cep, network=False) or {}
    if g.get("cidade") and g.get("uf"):
        city, uf = g["cidade"], g["uf"]
    else:
        try:
            d = {"localidade": "Exemplópolis", "uf": "ES"} if settings.TEST_FLYERS else web.http_json(f"{official_tables.address('viacep')}/{cep}/json/", timeout=10)
        except Exception:  # noqa: BLE001
            return None, None
        d = d if isinstance(d, dict) else {}
        city, uf = text.clipped_text(d.get("localidade"), 80), text.clipped_text(d.get("uf"), 2)
        if city and uf and cep_digits(cep) and not settings.TEST_FLYERS:
            _store_cep(cep, {"cep": f"{cep[:5]}-{cep[5:]}", "rua": text.clipped_text(d.get("logradouro"), 120) or "", "bairro": text.clipped_text(d.get("bairro"), 80) or "",
                              "cidade": city, "uf": uf})
    if city:
        cache["_cep"] = {"cep": cep, "cidade": city, "uf": uf}
    return city, uf


def home_city(cfg):
    """A cidade do CEP que está salvo agora, ou «» (sem CEP, ou sem resposta). O nome guardado na última leitura dos
    encartes valia mesmo depois de a casa mudar de CEP."""
    return (cep_city(cfg["cep"], data_files.read_as_is(settings.FLYERS, {}) or {})[0] or "") if cfg.get("cep") else ""


# O CEP vira rua, bairro, cidade e UF (a BrasilAPI). A resposta fica guardada 180 dias (o CEP que não existe, 1 dia); sem internet, None, e
# o campo fica como está. As coordenadas da BrasilAPI são as do centro da cidade: ficam guardadas, mas a distância das lojas é da zona Casa
# do Home Assistant e do mapa.
BRASILAPI = os.environ.get("OFERTAS_BRASILAPI", "")  # só para testes: a BrasilAPI falsa, no lugar da da tabela
CEPS = os.path.join(settings.DATA, "cep.json")
CEP_DAYS, CEP_NOTHING_DAYS = 180, 1
_cep_lock = threading.Lock()


def cep_digits(cep):
    d = re.sub(r"\D", "", str(cep or ""))
    return d if len(d) == 8 else None


def cep_address(cep, network=True):
    """{"cep", "rua", "bairro", "cidade", "uf"[, "lat", "lon"]}; {"cep", "nada": True} se o CEP não existe; None sem
    resposta (sem internet, CEP incompleto, ou só o guardado com rede=False)."""
    d = cep_digits(cep)
    if not d:
        return None
    with _cep_lock:
        g = (data_files.read_json(CEPS, {}) or {}).get(d)
    if isinstance(g, dict):
        days = CEP_NOTHING_DAYS if g.get("nada") else CEP_DAYS
        if g.get("em", "") >= (datetime.now(timezone.utc) - timedelta(days=days)).isoformat(timespec="seconds"):
            return {k: v for k, v in g.items() if k != "em"}
    if not network:
        return None
    req = urllib.request.Request(f"{BRASILAPI or official_tables.address('brasilapi')}/cep/{api_versions.version('brasilapi_postal_code')}/{d}", headers={"User-Agent": f"EconomIA/{settings.VERSION} (Home Assistant)", "Accept": "application/json"})
    j = None
    try:
        with web._data_opener.open(req, timeout=10) as r:
            j = json.loads(web._read_it(r, 200_000).decode("utf-8") or "null")
    except urllib.error.HTTPError as e:
        e.close()
        if e.code not in (400, 404):
            settings.log(f"CEP {d}: a BrasilAPI respondeu {e.code}")
            return None
    except Exception as e:  # noqa: BLE001  (sem internet: o campo fica à mão)
        settings.log(f"CEP {d}: {e}")
        return None
    g = {"cep": f"{d[:5]}-{d[5:]}"}
    if isinstance(j, dict) and text.clipped_text(j.get("city"), 80):
        g.update(rua=text.clipped_text(j.get("street"), 120) or "", bairro=text.clipped_text(j.get("neighborhood"), 80) or "", cidade=text.clipped_text(j.get("city"), 80),
                 uf=text.clipped_text(j.get("state"), 2) or "")
        co = (j.get("location") or {}).get("coordinates") if isinstance(j.get("location"), dict) else None
        with contextlib.suppress(TypeError, KeyError, ValueError):
            la, lo = float(co["latitude"]), float(co["longitude"])
            if -35 <= la <= 6 and -75 <= lo <= -28:
                g.update(lat=round(la, 6), lon=round(lo, 6))
    else:
        g["nada"] = True
    _store_cep(d, g)
    return g


def _store_cep(d, g):
    with _cep_lock:
        cache = data_files.read_json(CEPS, {}) or {}
        cache[d] = dict(g, em=dates.now())
        data_files.write_json(CEPS, cache)


def address_txt(g):
    """«Rua, Bairro, Cidade - UF», só com o que veio."""
    cid = " - ".join(x for x in ((g or {}).get("cidade"), (g or {}).get("uf")) if x)
    return ", ".join(x for x in ((g or {}).get("rua"), (g or {}).get("bairro"), cid) if x)
