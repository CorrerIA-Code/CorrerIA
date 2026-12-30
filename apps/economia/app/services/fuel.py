"""O preço da gasolina na cidade."""
import http.client
import math
import os
import re
import threading
from datetime import datetime, timedelta, timezone

from integrations import anp
from data import config, files as data_files
from flyers import aggregators
from helpers import dates, text_economia as text
from integrations import overpass, postal_code
from services import numbers, official_tables
import settings
from stores import map as map_mod, names, routine
import contextlib

# O levantamento semanal de preços dos postos, dos dados abertos da ANP. Só as linhas da cidade do CEP ficam guardadas (/data/combustivel.json). O
# arquivo é do país todo (uns 4 MB), então a busca roda em segundo plano, só quando alguém pede e o guardado tem mais de COMB_DIAS dias.
COMBUSTIVEL = os.path.join(settings.DATA, "combustivel.json")
ANP_PAGE = os.environ.get("OFERTAS_ANP", "")  # só para testes, no lugar da página da tabela
COMB_DIAS = 3
STALE_DAYS = 15  # a pesquisa é semanal e sai com uns dias de atraso: mais que isso, a tela diz de quando é
COMB = {"rodando": False, "erro": "", "erro_mapa": ""}
_comb_trava = threading.Lock()


def combustivel_cidade(cfg=None):
    """(cidade, UF) da casa pelo CEP de agora (a guardada só vale se é a deste CEP), ou (None, None)."""
    cfg = cfg if cfg is not None else config.config_cru()
    return postal_code.cidade_do_cep(cfg["cep"], data_files.ler_json(settings.FOLHETOS, {}) or {}) if cfg.get("cep") else (None, None)


def combustivel_buscar(cidade, uf, raio=0, so_mapa=False):
    """Baixa os arquivos da ANP e guarda as linhas da cidade; o erro fica em COMB["erro"]. raio: antes, os postos do mapa no raio
    (postos_mapa_buscar), e as cidades vizinhas que eles dizem entram na leitura. so_mapa: a ANP guardada está em dia; lê o mapa e só
    baixa a ANP de novo se ele trouxe uma cidade que ela não tem."""
    try:
        outras = []
        if raio:
            m = postos_mapa_buscar(raio, cidade)
            outras = (m or {}).get("cidades") or []
            if so_mapa:
                c = data_files.ler_json(COMBUSTIVEL, {}) or {}
                if set(outras) <= set((c if isinstance(c, dict) else {}).get("outras") or []):
                    return
        linhas, urls = [], _files()
        for url in urls:
            linhas += anp.baixar(_allowed(url), cidade, uf, outras=outras)
        data_files.gravar_json(COMBUSTIVEL, {"cidade": cidade, "uf": uf, "outras": outras, "buscado_em": dates.agora(), "linhas": linhas, "arquivos": urls})
        numbers.comb_mes_registrar(cidade, uf, linhas)
        COMB["erro"] = "" if linhas else f"A ANP não tem postos pesquisados em {cidade} nas últimas semanas."
    except settings.ErroBusca as e:
        COMB["erro"] = str(e)
    except Exception as e:  # noqa: BLE001
        settings.log(f"ANP: {e}")
        COMB["erro"] = "Não consegui abrir os preços da ANP agora."
    finally:
        COMB["rodando"] = False


def source_page():
    return ANP_PAGE or official_tables.address("anp_prices")


def _allowed(url):
    if not aggregators.agreg_permite(url):
        raise settings.ErroBusca("A ANP não liberou o arquivo dos preços agora. Tente de novo mais tarde.")
    return url


def _files():
    """Os arquivos que a página da ANP aponta agora. Se ela não abre ou mudou de forma, os da última vez."""
    try:
        return anp.find_files(_allowed(source_page()))
    except (OSError, ValueError, http.client.HTTPException) as e:
        saved = data_files.ler_json(COMBUSTIVEL, {}) or {}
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


def combustivel_estado(buscar=False, esperar=False, mapa=True):
    """O que há guardado da cidade da casa: {cidade, uf, buscado_em, buscando, erro, produtos: [{produto, nome, data, media, n, postos}]}.
    buscar: se o guardado está velho (ou é de outra cidade), começa a busca em segundo plano. Com a Distância (`raio_km`), só os postos
    do mapa no raio, cada um com o `km`; `aviso` sem o mapa (a cidade toda)."""
    cfg = config.ler_config()
    if not postos_on(cfg):
        return {"cidade": "", "produtos": [], "buscando": False, "desligado": True,
                "erro": "Os Postos de combustível estão desligados em Configurações › Casa › Onde."}
    cidade, uf = combustivel_cidade(cfg)
    if not cidade:
        # Com o CEP salvo, o que faltou foi a resposta
        return {"cidade": "", "produtos": [], "buscando": False,
                "erro": "Não consegui achar a cidade do seu CEP. Tente de novo." if cfg.get("cep") else "Falta o CEP da casa, em Configurações › Casa."}
    raio = comb_raio(cfg)
    m = postos_mapa_ler(raio) if raio else None
    c = data_files.ler_json(COMBUSTIVEL, {}) or {}
    c = c if isinstance(c, dict) and c.get("cidade") == cidade and c.get("uf") == uf else {}
    velho = True
    with contextlib.suppress(ValueError, TypeError):
        velho = datetime.now(timezone.utc) - datetime.fromisoformat(c.get("buscado_em") or "") > timedelta(days=COMB_DIAS)
    # sem o mapa desta distância (o que não abriu, só no Atualizar da tela: mapa), só o mapa, se a ANP está em dia (a distância do Onde vale para
    # todos, e o mapa fora do ar baixava os 4 MB da ANP a cada toque); uma cidade vizinha que a ANP guardada não tem, tudo de novo
    so_mapa = bool(raio and m is None and ((buscar and mapa) or not COMB["erro_mapa"]))
    if raio and m is not None and not set(m.get("cidades") or []) <= set(c.get("outras") or []):
        velho = True
    if buscar and (velho or so_mapa):
        t = _comb_comecar(cidade, uf, raio, so_mapa=not velho)
        if t and esperar:
            t.join()
            return combustivel_estado()
    linhas, erro, aviso = c.get("linhas") or [], COMB["erro"], ""
    if raio and m is None and COMB["erro_mapa"] and (m := _last_map(raio, cidade)):
        aviso = "O mapa dos postos não respondeu: aparecem os da última leitura."
    if raio and m is not None:
        linhas = postos_no_raio(linhas, m["postos"], raio)
        if c.get("linhas") and not linhas and not erro:
            erro = f"Nenhum posto da pesquisa da ANP a até {names._km_txt(raio)} km de casa. Aumente a Distância em Configurações › Casa › Onde."
    elif raio and not COMB["rodando"] and c.get("linhas"):
        aviso = COMB["erro_mapa"] or f"Aparecem os postos da cidade toda. Toque em Atualizar para ver só os de até {names._km_txt(raio)} km."
    velho = _stale(linhas)
    aviso = " ".join(x for x in (aviso, velho) if x)
    r = anp.resumo(linhas)
    ordem = [k for k, _ in anp.PRODUTOS]
    produtos = [{"produto": p, "nome": anp.nome_produto(p), "data": x["data"], "media": x["media"], "n": x["n"], "postos": x["postos"][:5]}
                for p, x in sorted(r.items(), key=lambda kv: ordem.index(kv[0]) if kv[0] in ordem else 99)]
    return {"cidade": cidade, "uf": uf, "buscado_em": c.get("buscado_em") or "", "buscando": COMB["rodando"], "erro": erro, "produtos": produtos,
            "raio_km": raio if m is not None else 0, "aviso": aviso, "velho": velho, "fonte": source_page()}


def combustiveis_cfg(cfg):
    """Os combustíveis que a casa quer ver (as chaves do
    anp.PRODUTOS, na ordem dele); sem escolha, ou com uma que não vale, todos."""
    v = cfg.get("combustiveis") if isinstance(cfg, dict) else None
    sel = [k for k, _ in anp.PRODUTOS if isinstance(v, list) and k in v]
    return sel or [k for k, _ in anp.PRODUTOS]


# A Distância dos postos (a do Onde, `comb_raio`). A ANP não diz onde fica cada posto: o mapa (OpenStreetMap, os `amenity=fuel` no raio da
# casa) diz quais existem perto, com a distância, e cada linha da ANP casa com um deles pela rua e o número, ou pelo nome (`posto_do_mapa`).
# As cidades vizinhas que o mapa diz entram na leitura.
POSTOS_MAPA = os.path.join(settings.DATA, "postos_mapa.json")
COMB_MAPA_DIAS = 7
TIPO_RUA = {"rua", "r", "avenida", "av", "rodovia", "rod", "estrada", "estr", "travessa", "tv", "alameda", "al", "praca", "servidao",
            "de", "do", "da", "dos", "das", "e"}
PALAVRAS_POSTO = {"posto", "postos", "auto", "comercio", "comercial", "combustiveis", "combustivel", "derivados", "derivado", "petroleo",
                  "ltda", "me", "epp", "eireli", "sa", "de", "do", "da", "dos", "das", "e", "servicos", "servico", "abastecimento",
                  "lubrificantes", "conveniencia", "filial", "rede", "automotivo", "comb", "com", "deriv", "petr", "cia"}
MARCAS_POSTO = {"ipiranga", "shell", "petrobras", "br", "ale", "raizen", "texaco", "esso", "branca", "bandeira", "vibra", "sim", "atem"}


def comb_raio(cfg):
    """A distância
    dos postos é a do Onde (`raio_km`, a das lojas); o `comb_raio_km` de antes não vale mais."""
    try:
        v = float((cfg or {}).get("raio_km") or 2)
    except (TypeError, ValueError):
        return 2
    v = min(30.0, max(1.0, v)) if not math.isnan(v) else 2
    return int(v) if v == int(v) else v


def postos_on(cfg):
    """Os Postos de combustível, um dos tipos do Onde
    (Configurações › Casa); de início, ligados. Desligados, somem o Combustíveis do Mais, as Opções dele e a ferramenta."""
    return (cfg or {}).get("postos") is not False


def comb_cada(cfg):
    """De quantos em quantos dias o
    app busca o preço sozinho (0: Nunca, o de início; só quando alguém pede)."""
    return routine._cada(cfg, "comb_cada")


def _comb_comecar(cidade, uf, raio, so_mapa=False):
    """Começa a busca em segundo plano (uma de cada vez); devolve a thread, ou None se já havia uma rodando."""
    with _comb_trava:
        if COMB["rodando"]:
            return None
        COMB.update(rodando=True, erro="" if not so_mapa else COMB["erro"])
    t = threading.Thread(target=combustivel_buscar, args=(cidade, uf, raio, so_mapa), daemon=True)
    t.start()
    return t


def combustivel_na_hora(agora_=None):
    """No laço do servidor, com o Buscar o preço a cada, busca sozinho quando o guardado passou do prazo (ou é de
    outra cidade). Devolve True quando começou uma busca."""
    cfg = config.ler_config()
    dias = comb_cada(cfg)
    if not dias or not postos_on(cfg):
        return False
    cidade, uf = combustivel_cidade(cfg)
    if not cidade:
        return False
    c = data_files.ler_json(COMBUSTIVEL, {}) or {}
    c = c if isinstance(c, dict) and c.get("cidade") == cidade and c.get("uf") == uf else {}
    try:
        velho = (agora_ or datetime.now(timezone.utc)) - datetime.fromisoformat(c.get("buscado_em") or "") >= timedelta(days=dias)
    except (ValueError, TypeError):
        velho = True
    return bool(velho and _comb_comecar(cidade, uf, comb_raio(cfg)))


def chave_rua(s):
    """("rua das flores", "10") de "Rua Das Flores 10"; ("flores", "") de "R. das Flores"."""
    w = text.norm(s).split()
    num = w.pop() if w and re.fullmatch(r"\d+[a-z]?", w[-1]) and len(w) > 1 else ""
    return " ".join(x for x in w if x not in TIPO_RUA), num


def chave_posto(nome):
    return {x for x in text.norm(nome).split() if len(x) >= 3 and x not in PALAVRAS_POSTO and x not in MARCAS_POSTO}


def posto_do_mapa(linha, postos):
    """O posto do mapa de uma linha da ANP: na mesma rua (com o mesmo número, o mesmo nome ou o único dela) ou, sem a rua,
    o único com o mesmo nome. None sem nenhum."""
    rua, num = chave_rua(linha.get("rua"))
    nome = chave_posto(linha.get("posto"))
    tem_nome = lambda p: bool(nome & chave_posto(" ".join(filter(None, (p.get("nome"), p.get("operador"))))))  # noqa: E731
    if rua:
        na_rua = [p for p in postos if p.get("rua") and chave_rua(p["rua"])[0] == rua]
        for ok in (lambda p: num and p.get("numero") and text.norm(p["numero"]) == num, tem_nome):
            achou = [p for p in na_rua if ok(p)]
            if len(achou) == 1:
                return achou[0]
        if len(na_rua) == 1:
            return na_rua[0]
    achou = [p for p in postos if tem_nome(p)]
    return achou[0] if len(achou) == 1 else None


def postos_no_raio(linhas, postos, raio):
    """As linhas da ANP dos postos do mapa a até `raio` km, cada uma com o `km`."""
    out, vistos = [], {}
    for x in linhas:
        k = (x.get("posto"), x.get("rua"))
        if k not in vistos:
            vistos[k] = posto_do_mapa(x, postos)
        p = vistos[k]
        if p and p["km"] <= raio:
            out.append(dict(x, km=p["km"]))
    return out


def osm_postos(lat, lon, raio_m):
    """Os postos de combustível do OpenStreetMap no raio: [{nome, operador, rua, numero, cidade, km}]."""
    out = []
    for e in overpass.ask(f'[out:json][timeout:25];(nwr["amenity"="fuel"]{overpass.around(lat, lon, raio_m)};);out center tags;'):
        t = e.get("tags") or {}
        la, lo = e.get("lat") or (e.get("center") or {}).get("lat"), e.get("lon") or (e.get("center") or {}).get("lon")
        if la is None or lo is None:
            continue
        out.append({"nome": text.texto(t.get("name") or t.get("brand"), 60), "operador": text.texto(t.get("operator"), 60),
                    "rua": text.texto(t.get("addr:street"), 80), "numero": text.texto(t.get("addr:housenumber"), 12),
                    "cidade": text.texto(t.get("addr:city"), 60), "km": names.km_entre(lat, lon, float(la), float(lo))})
    return out


def _last_map(raio, cidade):
    """Os postos da última leitura desta distância e desta cidade, de qualquer dia: valem enquanto o mapa não responde."""
    m = data_files.ler_json(POSTOS_MAPA, {}) or {}
    return m if isinstance(m, dict) and m.get("raio_km") == raio and m.get("cidade") == cidade and isinstance(m.get("postos"), list) else None


def postos_mapa_ler(raio):
    """Os postos do mapa guardados para esta distância, se têm menos de COMB_MAPA_DIAS dias; senão, None."""
    m = data_files.ler_json(POSTOS_MAPA, {}) or {}
    try:
        novo = datetime.now(timezone.utc) - datetime.fromisoformat(m.get("em") or "") <= timedelta(days=COMB_MAPA_DIAS)
    except (ValueError, TypeError, AttributeError):
        return None
    return m if novo and m.get("raio_km") == raio and isinstance(m.get("postos"), list) else None


def postos_mapa_buscar(raio, cidade):
    """Lê o mapa agora (a casa do Home Assistant) e guarda; as `cidades` são as outras que os postos dizem. Sem o mapa, o
    erro fica em COMB["erro_mapa"] e vale a última leitura; sem nenhuma, a tela mostra a cidade toda."""
    try:
        lat, lon = map_mod.casa()
        postos = osm_postos(lat, lon, raio * 1000)
    except Exception as e:  # noqa: BLE001
        settings.log(f"Mapa dos postos: {e}")
        COMB["erro_mapa"] = "Não consegui abrir o mapa dos postos: aparecem os da cidade toda."
        return _last_map(raio, cidade)
    COMB["erro_mapa"] = ""
    cidades = sorted({p["cidade"] for p in postos if p.get("cidade") and text.norm(p["cidade"]) != text.norm(cidade)}, key=text.norm)
    m = {"em": dates.agora(), "raio_km": raio, "cidade": cidade, "postos": postos, "cidades": cidades}
    data_files.gravar_json(POSTOS_MAPA, m)
    return m
