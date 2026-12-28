"""O endereço de um CEP."""
import json
import os
import re
import threading
import urllib.request
from datetime import datetime, timedelta, timezone

from data import files as data_files
from helpers import dates, text
from integrations import web
import settings


def _cep_casa(cfg):
    """« (rua, bairro, cidade - UF)» do CEP da casa, se já foi procurado (a busca não espera a BrasilAPI)."""
    g = cep_endereco(cfg.get("cep"), rede=False)
    return f" ({endereco_txt(g)})" if g and not g.get("nada") else ""


def cidade_do_cep(cep, cache):
    """(cidade, UF) do CEP: a da última leitura dos encartes, só se é a deste CEP; senão a do endereço que o app já guardou dele (cep.json) e, por
    último, a do ViaCEP, que fica guardada lá também. (None, None) sem resposta."""
    cep = re.sub(r"\D", "", str(cep or ""))
    c = cache.get("_cep") or {}
    if c.get("cep") == cep and c.get("cidade") and c.get("uf"):
        return c["cidade"], c["uf"]
    g = cep_endereco(cep, rede=False) or {}
    if g.get("cidade") and g.get("uf"):
        cidade, uf = g["cidade"], g["uf"]
    else:
        try:
            d = {"localidade": "Exemplópolis", "uf": "SC"} if settings.FOLHETOS_TESTE else web.http_json(f"https://viacep.com.br/ws/{cep}/json/", timeout=10)
        except Exception:  # noqa: BLE001
            return None, None
        d = d if isinstance(d, dict) else {}
        cidade, uf = text.texto(d.get("localidade"), 80), text.texto(d.get("uf"), 2)
        if cidade and uf and cep_digitos(cep) and not settings.FOLHETOS_TESTE:
            _guarda_cep(cep, {"cep": f"{cep[:5]}-{cep[5:]}", "rua": text.texto(d.get("logradouro"), 120) or "", "bairro": text.texto(d.get("bairro"), 80) or "",
                              "cidade": cidade, "uf": uf})
    if cidade:
        cache["_cep"] = {"cep": cep, "cidade": cidade, "uf": uf}
    return cidade, uf


def cidade_da_casa(cfg):
    """A cidade do CEP que está salvo agora, ou «» (sem CEP, ou sem resposta). O nome guardado na última leitura dos
    encartes valia mesmo depois de a casa mudar de CEP."""
    return (cidade_do_cep(cfg["cep"], data_files.ler_json(settings.FOLHETOS, {}) or {})[0] or "") if cfg.get("cep") else ""


# O CEP vira rua, bairro, cidade e UF (GET /cep/v2/{cep}). A resposta fica guardada em /data/cep.json (180 dias; o CEP que não existe, 1 dia); sem
# internet, None, e o campo fica como está, escrito à mão. As coordenadas da BrasilAPI, quando vêm, são as do centro da cidade (o mesmo ponto para
# CEPs de bairros diferentes): ficam guardadas, mas a distância das lojas continua da zona Casa do Home Assistant e do mapa.
BRASILAPI = os.environ.get("OFERTAS_BRASILAPI", "https://brasilapi.com.br/api")  # só para testes: a BrasilAPI falsa
CEPS = os.path.join(settings.DATA, "cep.json")
CEP_DIAS, CEP_NADA_DIAS = 180, 1
_cep_trava = threading.Lock()


def cep_digitos(cep):
    d = re.sub(r"\D", "", str(cep or ""))
    return d if len(d) == 8 else None


def cep_endereco(cep, rede=True):
    """{"cep", "rua", "bairro", "cidade", "uf"[, "lat", "lon"]}; {"cep", "nada": True} se o CEP não existe; None sem
    resposta (sem internet, CEP incompleto, ou só o guardado com rede=False)."""
    d = cep_digitos(cep)
    if not d:
        return None
    with _cep_trava:
        g = (data_files.ler_json(CEPS, {}) or {}).get(d)
    if isinstance(g, dict):
        dias = CEP_NADA_DIAS if g.get("nada") else CEP_DIAS
        if g.get("em", "") >= (datetime.now(timezone.utc) - timedelta(days=dias)).isoformat(timespec="seconds"):
            return {k: v for k, v in g.items() if k != "em"}
    if not rede:
        return None
    req = urllib.request.Request(f"{BRASILAPI}/cep/v2/{d}", headers={"User-Agent": f"EconomIA/{settings.VERSAO} (Home Assistant)", "Accept": "application/json"})
    j = None
    try:
        with web._abridor_dados.open(req, timeout=10) as r:
            j = json.loads(web._le(r, 200_000).decode("utf-8") or "null")
    except urllib.error.HTTPError as e:
        e.close()
        if e.code not in (400, 404):
            settings.log(f"CEP {d}: a BrasilAPI respondeu {e.code}")
            return None
    except Exception as e:  # noqa: BLE001  (sem internet: o campo fica à mão)
        settings.log(f"CEP {d}: {e}")
        return None
    g = {"cep": f"{d[:5]}-{d[5:]}"}
    if isinstance(j, dict) and text.texto(j.get("city"), 80):
        g.update(rua=text.texto(j.get("street"), 120) or "", bairro=text.texto(j.get("neighborhood"), 80) or "", cidade=text.texto(j.get("city"), 80),
                 uf=text.texto(j.get("state"), 2) or "")
        co = (j.get("location") or {}).get("coordinates") if isinstance(j.get("location"), dict) else None
        try:
            la, lo = float(co["latitude"]), float(co["longitude"])
            if -35 <= la <= 6 and -75 <= lo <= -28:
                g.update(lat=round(la, 6), lon=round(lo, 6))
        except (TypeError, KeyError, ValueError):
            pass
    else:
        g["nada"] = True
    _guarda_cep(d, g)
    return g


def _guarda_cep(d, g):
    with _cep_trava:
        cache = data_files.ler_json(CEPS, {}) or {}
        cache[d] = dict(g, em=dates.agora())
        data_files.gravar_json(CEPS, cache)


def endereco_txt(g):
    """«Rua, Bairro, Cidade - UF», só com o que veio."""
    cid = " - ".join(x for x in ((g or {}).get("cidade"), (g or {}).get("uf")) if x)
    return ", ".join(x for x in ((g or {}).get("rua"), (g or {}).get("bairro"), cid) if x)
