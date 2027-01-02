"""O preço dos combustíveis e do botijão de gás na cidade."""
import http.client
import math
import os
import re
import threading
import time
from datetime import datetime, timedelta, timezone

from integrations import anp
from data import config, files as data_files
from flyers import aggregators
from helpers import dates, money, text_economia as text
from integrations import overpass, postal_code
from services import numbers, official_tables, refuels
import settings
from stores import map as map_mod, names, routine, store_list
import contextlib

# O levantamento semanal de preços dos postos, dos dados abertos da ANP. Só as linhas da cidade do CEP ficam guardadas (/data/combustivel.json). O
# arquivo é do país todo (uns 4 MB), então a busca roda em segundo plano, só quando alguém pede e o guardado tem mais de COMB_DAYS dias.
FUEL = os.path.join(settings.DATA, "combustivel.json")
ANP_PAGE = os.environ.get("OFERTAS_ANP", "")  # só para testes, no lugar da página da tabela
COMB_DAYS = 3
STALE_DAYS = 15  # a pesquisa é semanal e sai com uns dias de atraso: mais que isso, a tela diz de quando é
FAILED_WAIT_H = 6  # a ANP que não respondeu: a busca sozinha tenta de novo depois disso; o Atualizar da tela, na hora
COMB = {"rodando": False, "erro": "", "erro_mapa": "", "falhou": None, "de": None}  # de: a (cidade, UF) do erro e do falhou
_comb_lock = threading.Lock()


def fuel_city(cfg=None):
    """(cidade, UF) da casa pelo CEP de agora (a guardada só vale se é a deste CEP), ou (None, None)."""
    cfg = cfg if cfg is not None else config.raw_config()
    return postal_code.cep_city(cfg["cep"], data_files.read_json(settings.FLYERS, {}) or {}) if cfg.get("cep") else (None, None)


def fuel_fetch(city, uf, radius=0, map_only=False):
    """Baixa os arquivos da ANP e guarda as linhas da cidade; o erro fica em COMB["erro"]. raio: antes, os postos do mapa no raio
    (fetch_map_gas_stations), e as cidades vizinhas que eles dizem entram na leitura. map_only: a ANP guardada está em dia; lê o mapa e só
    baixa a ANP de novo se ele trouxe uma cidade que ela não tem."""
    if COMB["de"] != (city, uf):
        COMB.update(de=(city, uf), erro="", falhou=None)
    try:
        other_ones = []
        if radius:
            m = fetch_map_gas_stations(radius, city)
            other_ones = (m or {}).get("cidades") or []
            if map_only:
                c = data_files.read_json(FUEL, {}) or {}
                if set(other_ones) <= set((c if isinstance(c, dict) else {}).get("outras") or []):
                    return
        rows, urls = [], _files()
        for url in urls[:2]:
            rows += anp.download(_allowed(url), city, uf, other_ones=other_ones)
        rows += _gas_rows(urls[2:], city, uf)
        data_files.write_json(FUEL, {"cidade": city, "uf": uf, "outras": other_ones, "buscado_em": dates.now(), "linhas": rows, "arquivos": urls, "gas": True})
        numbers.comb_month_record(city, uf, rows)
        COMB.update(falhou=None, erro="")
    except settings.SearchError as e:
        COMB.update(falhou=datetime.now(timezone.utc), erro=str(e))
    except Exception as e:  # noqa: BLE001
        settings.log(f"ANP: {e}")
        COMB.update(falhou=datetime.now(timezone.utc), erro="Não consegui abrir os preços da ANP agora.")
    finally:
        COMB["rodando"] = False


def _gas_rows(urls, city, uf):
    """As revendas de botijão da cidade. O arquivo delas que não veio não derruba os preços dos postos."""
    try:
        return [x for url in urls for x in anp.download(_allowed(url), city, uf) if x["produto"] == anp.GAS]
    except (OSError, ValueError, http.client.HTTPException, settings.SearchError) as e:
        settings.log(f"ANP, o gás de cozinha: {e}")
        return [x for x in _saved_rows(city, uf) if x.get("produto") == anp.GAS]


def _saved_rows(city, uf):
    saved = data_files.read_json(FUEL, {}) or {}
    return saved.get("linhas") or [] if isinstance(saved, dict) and (saved.get("cidade"), saved.get("uf")) == (city, uf) else []


def source_page():
    return ANP_PAGE or official_tables.address("anp_prices")


def _allowed(url):
    if not aggregators.aggreg_allows(url):
        raise settings.SearchError("A ANP não liberou o arquivo dos preços agora. Tente de novo mais tarde.")
    return url


def _files():
    """Os arquivos que a página da ANP aponta agora. Se ela não abre ou mudou de forma, os da última vez."""
    try:
        return anp.find_files(_allowed(source_page()))
    except (OSError, ValueError, http.client.HTTPException) as e:
        saved = data_files.read_json(FUEL, {}) or {}
        urls = saved.get("arquivos") if isinstance(saved, dict) else None
        if not urls:
            raise
        settings.log(f"ANP: a página dos dados abertos: {e}")
        return urls


def _stale(lines):
    """O aviso de que a pesquisa parou, pelo dia da coleta mais nova; "" com ela em dia."""
    newest = max((x["data"] for x in lines), default="")
    if not newest or datetime.now(timezone.utc).date() - datetime.fromisoformat(newest).date() <= timedelta(days=STALE_DAYS):
        return ""
    return f"Os preços são de {newest[8:10]}/{newest[5:7]}/{newest[:4]}: não consegui outros mais novos na ANP."


def fuel_state(fetch=False, wait=False, map_data=True):
    """O que há guardado da cidade da casa: {cidade, uf, buscado_em, buscando, erro, produtos: [{produto, nome, data, media, n, postos}]}.
    buscar: se o guardado está velho (ou é de outra cidade), começa a busca em segundo plano. gas: o botijão nas revendas da cidade toda, ou None. Com a Distância (`raio_km`), só os postos
    do mapa no raio, cada um com o `km`; `aviso` sem o mapa (a cidade toda)."""
    cfg = config.load_config()
    if not gas_stations_on(cfg):
        return {"cidade": "", "produtos": [], "buscando": False, "desligado": True,
                "erro": "Os Postos de combustível estão desligados em Configurações › Casa › Onde."}
    city, uf = fuel_city(cfg)
    if not city:
        # Com o CEP salvo, o que faltou foi a resposta
        return {"cidade": "", "produtos": [], "buscando": False,
                "erro": "Não consegui achar a cidade do seu CEP. Tente de novo." if cfg.get("cep") else "Falta o CEP da casa, em Configurações › Casa."}
    radius = comb_radius(cfg)
    failure = COMB["erro"] if COMB["de"] == (city, uf) else ""
    busy = COMB["rodando"]  # antes do guardado: a busca que acabasse no meio saía como parada, com os preços de antes, e a tela não perguntava mais
    m = read_map_gas_stations(radius, sure=fetch) if radius else None
    c = data_files.read_json(FUEL, {}) or {}
    c = c if isinstance(c, dict) and c.get("cidade") == city and c.get("uf") == uf else {}
    stale = True
    with contextlib.suppress(ValueError, TypeError):
        stale = datetime.now(timezone.utc) - datetime.fromisoformat(c.get("buscado_em") or "") > timedelta(days=COMB_DAYS) or bool(c.get("arquivos") and not c.get("gas"))
    # sem o mapa desta distância (o que não abriu, só no Atualizar da tela: mapa), só o mapa, se a ANP está em dia (a distância do Onde vale para
    # todos, e o mapa fora do ar baixava os 4 MB da ANP a cada toque); uma cidade vizinha que a ANP guardada não tem, tudo de novo
    map_only = bool(radius and m is None and ((fetch and map_data) or not COMB["erro_mapa"]))
    if radius and m is not None and not set(m.get("cidades") or []) <= set(c.get("outras") or []):
        stale = True
    if fetch and (stale or map_only):
        t = _comb_start(city, uf, radius, map_only=not stale)
        if t and wait:
            t.join()
            return fuel_state()
        busy = True
    every_row, notice = c.get("linhas") or [], ""
    rows = surveyed = [x for x in every_row if x["produto"] != anp.GAS]
    error = failure or (f"A ANP não tem postos pesquisados em {city} nas últimas semanas." if c and not rows else "")
    if radius and m is None and COMB["erro_mapa"] and (m := _last_map(radius, city)):
        notice = "O mapa dos postos não respondeu: aparecem os da última leitura."
    if radius and m is not None:
        rows = gas_stations_in_radius(rows, m["postos"], radius, city)
        if surveyed and not rows and not error:
            error = f"Nenhum posto da pesquisa da ANP a até {names._km_txt(radius)} km de casa. Aumente a Distância em Configurações › Casa › Onde."
    elif radius and not busy and surveyed:
        notice = COMB["erro_mapa"] or f"Aparecem os postos da cidade toda. Toque em Atualizar para ver só os de até {names._km_txt(radius)} km."
    stale = _stale(rows)
    notice = " ".join(x for x in (notice, stale) if x)
    r = refuels.put_paid(anp.summary(rows), cfg, {(x["posto"], x["rua"]) for x in surveyed})
    order = [k for k, _ in anp.PRODUCTS_LIST]
    products = [{"produto": p, "nome": anp.product_name(p), **x} for p, x in sorted(r.items(), key=lambda kv: order.index(kv[0]) if kv[0] in order else 99)]
    gas = anp.summary([x for x in every_row if x["produto"] == anp.GAS]).get(anp.GAS)
    return {"cidade": city, "uf": uf, "buscado_em": c.get("buscado_em") or "", "buscando": busy, "erro": error, "produtos": products, "gas": gas,
            "raio_km": radius if m is not None else 0, "aviso": notice, "velho": stale, "fonte": source_page()}


def fuels_cfg(cfg):
    """Os combustíveis que a casa quer ver (as chaves do
    anp.PRODUTOS, na ordem dele); sem escolha, ou com uma que não vale, todos."""
    v = cfg.get("combustiveis") if isinstance(cfg, dict) else None
    sel = [k for k, _ in anp.PRODUCTS_LIST if isinstance(v, list) and k in v]
    return sel or [k for k, _ in anp.PRODUCTS_LIST]


# A Distância dos postos (a do Onde, `comb_radius`). A ANP não diz onde fica cada posto: o mapa (OpenStreetMap, os `amenity=fuel` no raio da
# casa) diz quais existem perto, com a distância, e cada linha da ANP casa com um deles pela rua e o número, ou pelo nome (`map_gas_station`).
# As cidades vizinhas que o mapa diz entram na leitura.
MAP_GAS_STATIONS = os.path.join(settings.DATA, "postos_mapa.json")
COMB_MAP_DAYS = 7
STREET_KIND = {"rua", "r", "avenida", "av", "rodovia", "rod", "estrada", "estr", "travessa", "tv", "alameda", "al", "praca", "servidao",
            "de", "do", "da", "dos", "das", "e"}
GAS_STATION_WORDS = {"posto", "postos", "auto", "comercio", "comercial", "combustiveis", "combustivel", "derivados", "derivado", "petroleo",
                  "ltda", "me", "epp", "eireli", "sa", "de", "do", "da", "dos", "das", "e", "servicos", "servico", "abastecimento",
                  "lubrificantes", "conveniencia", "filial", "rede", "automotivo", "comb", "com", "deriv", "petr", "cia"}


def comb_radius(cfg):
    """A distância dos postos é a do Onde (`raio_km`, a das lojas), com o mesmo máximo dela; o `comb_raio_km` de antes não vale mais."""
    try:
        v = float((cfg or {}).get("raio_km") or 2)
    except (TypeError, ValueError):
        return 2
    v = min(float(money.RADIUS_MAX), max(1.0, v)) if not math.isnan(v) else 2
    return int(v) if v == int(v) else v


def gas_stations_on(cfg):
    """Os Postos de combustível, um dos tipos do Onde
    (Configurações › Casa); de início, ligados. Desligados, somem o Combustíveis do Mais, as Opções dele e a ferramenta."""
    return (cfg or {}).get("postos") is not False


def comb_each(cfg):
    """De quantos em quantos dias o
    app busca o preço sozinho (0: Nunca, o de início; só quando alguém pede)."""
    return routine._each(cfg, "comb_cada")


def _comb_start(city, uf, radius, map_only=False):
    """Começa a busca em segundo plano (uma de cada vez); devolve a thread, ou None se já havia uma rodando."""
    with _comb_lock:
        if COMB["rodando"]:
            return None
        COMB.update(rodando=True, erro="" if not map_only else COMB["erro"])
    t = threading.Thread(target=fuel_fetch, args=(city, uf, radius, map_only), daemon=True)
    t.start()
    return t


def fuel_right_away(now_=None):
    """No laço do servidor, com o Buscar o preço a cada, busca sozinho quando o guardado passou do prazo (ou é de
    outra cidade). Devolve True quando começou uma busca."""
    cfg = config.load_config()
    days = comb_each(cfg)
    if not days or not gas_stations_on(cfg):
        return False
    city, uf = fuel_city(cfg)
    if not city or COMB["falhou"] and COMB["de"] == (city, uf) and (now_ or datetime.now(timezone.utc)) - COMB["falhou"] < timedelta(hours=FAILED_WAIT_H):
        return False
    c = data_files.read_json(FUEL, {}) or {}
    c = c if isinstance(c, dict) and c.get("cidade") == city and c.get("uf") == uf else {}
    try:
        stale = (now_ or datetime.now(timezone.utc)) - datetime.fromisoformat(c.get("buscado_em") or "") >= timedelta(days=days)
    except (ValueError, TypeError):
        stale = True
    return bool(stale and _comb_start(city, uf, comb_radius(cfg)))


NO_NUMBER = re.compile(r"(?:\s+(?:s n|sn|(?:km|quilometro)(?: ?\d+(?: \d+)?)?))+$")  # o fim do endereço da ANP sem número: «S/N», «SN», «Km 3,5»


def street_key(s):
    """("rua das flores", "10") de "Rua Das Flores 10"; ("flores", "") de "R. das Flores" e de "Rua das Flores S/N"; ("br 101", "") da rodovia."""
    w = NO_NUMBER.sub("", text.norm(s)).split()
    road = len(w) > 1 and re.fullmatch("[a-z]{2}", w[-2]) and w[-2] not in STREET_KIND  # o número da BR 101 é o nome dela
    num = w.pop() if w and not road and re.fullmatch(r"\d+[a-z]?", w[-1]) and len(w) > 1 else ""
    return " ".join(x for x in w if x not in STREET_KIND), num


def station_key(name):
    return {x for x in text.norm(name).split() if len(x) >= 3 and x not in GAS_STATION_WORDS and x not in store_list.STATION_BRANDS}


def map_gas_station(row, gas_stations, city=""):
    """O posto do mapa de uma linha da ANP: na mesma rua (com o mesmo número, o mesmo nome ou o único dela) ou, sem a rua,
    o único com o mesmo nome. None sem nenhum. city: a da casa, a das linhas que não dizem a sua; o posto que o mapa diz ser de outra
    cidade fica de fora (longe de casa, a mesma rua e o mesmo nome se repetem)."""
    own = text.norm(row.get("cidade") or city)
    gas_stations = [p for p in gas_stations if not (own and p.get("cidade")) or text.norm(p["cidade"]) == own]
    street, num = street_key(row.get("rua"))
    name = station_key(row.get("posto"))
    has_name = lambda p: bool(name & station_key(" ".join(filter(None, (p.get("nome"), p.get("operador"))))))  # noqa: E731
    if street:
        on_street = [p for p in gas_stations if p.get("rua") and street_key(p["rua"])[0] == street]
        for ok in (lambda p: num and p.get("numero") and text.norm(p["numero"]) == num, has_name):
            did_find = [p for p in on_street if ok(p)]
            if len(did_find) == 1:
                return did_find[0]
        if len(on_street) == 1:
            return on_street[0]
    did_find = [p for p in gas_stations if has_name(p)]
    return did_find[0] if len(did_find) == 1 else None


def gas_stations_in_radius(rows, gas_stations, radius, city=""):
    """As linhas da ANP dos postos do mapa a até `raio` km, cada uma com o `km`. city: a da casa."""
    out, seen_items = [], {}
    for x in rows:
        k = (x.get("posto"), x.get("rua"), x.get("cidade"))
        if k not in seen_items:
            seen_items[k] = map_gas_station(x, gas_stations, city)
        p = seen_items[k]
        if p and p["km"] <= radius:
            out.append(dict(x, km=p["km"]))
    return out


def osm_gas_stations(lat, lon, radius_m):
    """Os postos de combustível do OpenStreetMap no raio: [{nome, operador, rua, numero, cidade, km}]."""
    out = []
    for e in overpass.ask(f'[out:json][timeout:25];(nwr["amenity"="fuel"]{overpass.around(lat, lon, radius_m)};);out center tags;'):
        t = e.get("tags") or {}
        la, lo = e.get("lat") or (e.get("center") or {}).get("lat"), e.get("lon") or (e.get("center") or {}).get("lon")
        if la is None or lo is None:
            continue
        out.append({"nome": text.clipped_text(t.get("name") or t.get("brand"), 60), "operador": text.clipped_text(t.get("operator"), 60),
                    "rua": text.clipped_text(t.get("addr:street"), 80), "numero": text.clipped_text(t.get("addr:housenumber"), 12),
                    "cidade": text.clipped_text(t.get("addr:city"), 60), "km": names.km_between(lat, lon, float(la), float(lo))})
    return out


MOVED_KM = 0.2  # o pino da casa arrastado por uns metros não pede outro mapa
HOME_SECONDS = 60
_home_read = {"em": 0.0, "casa": None}


def _home():
    """[lat, lon] da casa, ou None; guardada por um minuto: o sensor e a tela perguntam a toda hora."""
    if map_mod.TEST_HOME or time.monotonic() - _home_read["em"] > HOME_SECONDS or not _home_read["em"]:
        place = None
        with contextlib.suppress(Exception):
            place = list(map_mod.home())
        _home_read.update(em=time.monotonic(), casa=place)
    return _home_read["casa"]


def _of_this_home(m, sure=False):
    """O mapa guardado é o desta casa? Sem saber onde a casa está, vale; o de antes, que não diz de que casa é, só não vale quando a pessoa pede (sure)."""
    home = _home()
    try:
        return home is None or (names.km_between(*home, *m["casa"]) <= MOVED_KM if m.get("casa") else not sure)
    except (TypeError, ValueError):
        return False


def _last_map(radius, city):
    """Os postos da última leitura desta distância, desta cidade e desta casa, de qualquer dia: valem enquanto o mapa não responde."""
    m = data_files.read_json(MAP_GAS_STATIONS, {}) or {}
    return m if isinstance(m, dict) and m.get("raio_km") == radius and m.get("cidade") == city and isinstance(m.get("postos"), list) and _of_this_home(m) else None


def read_map_gas_stations(radius, sure=False):
    """Os postos do mapa guardados para esta distância e esta casa, se têm menos de COMB_MAP_DAYS dias; senão, None."""
    m = data_files.read_json(MAP_GAS_STATIONS, {}) or {}
    try:
        new_item = datetime.now(timezone.utc) - datetime.fromisoformat(m.get("em") or "") <= timedelta(days=COMB_MAP_DAYS)
    except (ValueError, TypeError, AttributeError):
        return None
    return m if new_item and m.get("raio_km") == radius and isinstance(m.get("postos"), list) and _of_this_home(m, sure) else None


def fetch_map_gas_stations(radius, city):
    """Lê o mapa agora (a casa do Home Assistant) e guarda; as `cidades` são as outras que os postos dizem. Sem o mapa, o
    erro fica em COMB["erro_mapa"] e vale a última leitura; sem nenhuma, a tela mostra a cidade toda."""
    try:
        lat, lon = map_mod.home()
        gas_stations = osm_gas_stations(lat, lon, radius * 1000)
    except Exception as e:  # noqa: BLE001
        settings.log(f"Mapa dos postos: {e}")
        COMB["erro_mapa"] = "Não consegui abrir o mapa dos postos: aparecem os da cidade toda."
        return _last_map(radius, city)
    COMB["erro_mapa"] = ""
    cities = sorted({p["cidade"] for p in gas_stations if p.get("cidade") and text.norm(p["cidade"]) != text.norm(city)}, key=text.norm)
    m = {"em": dates.now(), "raio_km": radius, "cidade": city, "casa": [round(lat, 4), round(lon, 4)], "postos": gas_stations, "cidades": cities}
    data_files.write_json(MAP_GAS_STATIONS, m)
    return m
