"""Os amados e os odiados da casa."""
import copy
import json
import re
import threading
import time
import urllib.request

from data import config
from helpers import text_economia as text
from integrations import inventory, web
from matching import same_item
from search import flyer_prices
from services import restock
import settings
from shared.text_sizes import NAME
from stores import site_age


def tastes_enabled(cfg):
    """O amar e o odiar do Escolher a marca: só com os Consumíveis do InventarIA ligados e o InventarIA na casa."""
    return restock.restock_enabled(cfg, "inventario") and inventory._integration_of("inventario") is not None


def _loved_in(text_, loved, item=""):
    """O amado cujas palavras (sem tamanho nem plural) estão todas no nome: o produto ou a marca; o que é só o nome do
    item ("Leite", amado no InventarIA) não marca todas as linhas."""
    t = set(same_item.words(text_))
    return next((a for a in loved or [] if same_item.words(a["nome"]) and set(same_item.words(a["nome"])) <= t
                 and not _no_item(same_item.words(a["nome"]), item)), None)


def _apply_taste(name, kind, taste):
    """O que o InventarIA acabou de gravar, já nos gostos guardados aqui (a dica do Novo item e a janela usam na hora);
    sem nada lido ainda, lidos agora."""
    if TASTES["dados"] is None:
        return _read_tastes()
    with _TASTES_LOCK:
        g = copy.deepcopy(TASTES["dados"])
        same = lambda o: text.norm(o["nome"]) == text.norm(name) and (o.get("tipo") or "produto") == kind  # noqa: E731
        g["amados"] = [o for o in g["amados"] if not same(o)]
        g["odiados"] = [o for o in g["odiados"] if not same(o)]
        if taste:
            g["amados" if taste == "amei" else "odiados"].append({"nome": name, "tipo": kind})
        TASTES.update(dados=g, em=time.time())
        return g


def mark_taste(body, cfg=None):
    """O Amar e o Odiar do Escolher a marca: manda ao InventarIA (POST /api/integracao/gostos) só o nome, o tipo e a
     marcação (o Desfazer manda de volta o porquê, o quando e o quem de antes). Devolve (status, {ok, antes, gostos} ou {erro})."""
    cfg = config.load_config() if cfg is None else cfg
    if not tastes_enabled(cfg):
        return 409, {"erro": "Ligue os Consumíveis do InventarIA em Mais › Configurações › Opções › Reposição."}
    name = " ".join(str(body.get("nome") or "").split())[:NAME] if isinstance(body, dict) else ""
    kind, taste = (body.get("tipo") or "produto", body.get("gosto")) if isinstance(body, dict) else ("", None)
    if not name or kind not in ("produto", "marca") or taste not in ("amei", "odiei", ""):
        return 400, {"erro": 'Mande o nome, o tipo (produto ou marca) e o gosto ("amei", "odiei" ou "").'}
    content = {"nome": name, "tipo": kind, "gosto": taste, **{k: str(body[k])[:300] for k in ("porque", "at", "by") if isinstance(body.get(k), str)}}
    j = inventory._integration_of("inventario") or {}
    for base in (j.get("url"), j.get("ip_url")):
        if not j.get("chave") or not re.match(r"https?://[^\s/]+", str(base or "")):
            continue
        req = urllib.request.Request(str(base).rstrip("/") + "/api/integracao/gostos", data=json.dumps(content).encode("utf-8"), method="POST",
                                     headers={"Authorization": "Bearer " + str(j["chave"]), "X-App": "EconomIA", "Accept": "application/json",
                                              "Content-Type": "application/json"})
        try:
            with inventory._NO_PROXY.open(req, timeout=6) as r:
                d = json.loads(web._read_it(r, 100_000).decode("utf-8") or "null")
        except urllib.error.HTTPError as e:
            try:
                d = json.loads(web._read_it(e, 10_000).decode("utf-8") or "null")
            except (OSError, ValueError):
                d = None
            e.close()
            if e.code == 404:
                return 409, {"erro": "Atualize o InventarIA (1.179.3 ou mais novo) para marcar daqui."}
            if e.code in (400, 409):
                return e.code, {"erro": str((d or {}).get("error") or (d or {}).get("erro") or "O InventarIA recusou.")[:200]}
            continue
        except (OSError, ValueError):
            continue
        before = d.get("antes") if isinstance(d, dict) and isinstance(d.get("antes"), dict) else {"gosto": ""}
        settings.log(f"gosto no InventarIA: {kind} {name} → {taste or 'tirado'}")
        return 200, {"ok": True, "antes": before, "gostos": _apply_taste(name, kind, taste)}
    return 502, {"erro": "O InventarIA não respondeu. Tente de novo."}


# O que a casa ama e o que odeia, do InventarIA (`gostos` e `odiados` do /api/integracao/consumiveis). Os amados ganham o coração e a conta
# do preço na lista; os odiados nunca são sugeridos: saem dos preços, dos similares e das sugestões, e vão no «Não traga» da busca. Com o
# InventarIA fechado, valem os da última leitura (INV_READ).
NO_TASTES = {"amados": [], "odiados": []}
TASTES = {"em": 0.0, "dados": None, "lendo": False}
TASTES_SEC = 60
_TASTES_LOCK = threading.Lock()


def _clean_tastes(d):
    """{amados: [{nome, porque?, categoria?, tipo?}], odiados: [{tipo: marca | produto, nome, porque?}]} do que o InventarIA
     mandou: os consumíveis com o Amei e o Odiei (os arquivados juntos: continuam amados ou odiados) e as marcas e os produtos
     (os amados, com o tipo, desde o InventarIA)."""
    short = lambda v, n: " ".join(str(v or "").split())[:n]
    loved, disliked, seen_items = [], [], set()
    for g in (d.get("gostos") if isinstance(d.get("gostos"), list) else []):
        name = short(g.get("nome"), NAME) if isinstance(g, dict) else ""
        if not name or g.get("gosto") not in ("amei", "odiei") or (g["gosto"], text.norm(name)) in seen_items:
            continue
        seen_items.add((g["gosto"], text.norm(name)))
        x = {"nome": name, **({"porque": short(g.get("porque"), 300)} if short(g.get("porque"), 300) else {})}
        if g["gosto"] == "amei":
            loved.append({**x, **({"categoria": short(g.get("categoria"), 60)} if short(g.get("categoria"), 60) else {})})
        else:
            disliked.append({"tipo": "produto", **x})
    # As marcas e os produtos amados fora do inventário (do Escolher a marca; InventarIA), como os odiados
    for taste, item_list, source in (("odiei", disliked, "odiados"), ("amei", loved, "amados")):
        for o in d.get(source) if isinstance(d.get(source), list) else []:
            name = short(o.get("nome"), NAME) if isinstance(o, dict) else ""
            if not name or o.get("tipo") not in ("marca", "produto") or (taste, text.norm(name)) in seen_items:
                continue
            seen_items.add((taste, text.norm(name)))
            item_list.append({"tipo": o["tipo"], "nome": name, **({"porque": short(o.get("porque"), 300)} if short(o.get("porque"), 300) else {})})
    return {"amados": loved, "odiados": disliked}


def _read_tastes():
    f = {}
    try:
        f = inventory.consumiveis_inventaria()
    finally:
        with _TASTES_LOCK:
            TASTES.update(em=time.time(), dados=f.get("gostos") or NO_TASTES, lendo=False)
    return TASTES["dados"]


def home_tastes(cfg=None, wait=False, already=False):
    """Os amados e os odiados da casa, só com os Consumíveis do InventarIA ligados. Lidos de novo depois de TASTES_SEC: com `esperar` (a
    rota da página) ou na primeira vez, na hora; senão, vale o que já veio, e a leitura nova fica em segundo plano. Com `ja` (o
    api/estado), nem na primeira vez: devolve None, para a página abrir sem esperar o InventarIA, que pode levar até 12 segundos."""
    cfg = config.load_config() if cfg is None else cfg
    if not restock.restock_enabled(cfg, "inventario") or inventory._integration_of("inventario") is None:
        return NO_TASTES
    with _TASTES_LOCK:
        data, stale, is_reading = TASTES["dados"], time.time() - TASTES["em"] >= TASTES_SEC, TASTES["lendo"]
        behind = not is_reading and (stale and not wait if data is not None else already)
        if behind:
            TASTES["lendo"] = True
    if (data is None and not already) or (stale and wait):
        return _read_tastes()
    if behind:
        threading.Thread(target=_read_tastes, daemon=True).start()
    return data


def _no_item(key, item):
    """A marca ou o produto que a pessoa escreveu no próprio item da lista ("Sabão Rex") vale: ela pediu."""
    return bool(key) and set(key) <= set(same_item.words(item or ""))


def disliked_at(message, disliked, item=""):
    """O odiado (a marca ou o produto) que está no nome de uma oferta: todas as palavras dele, inteiras, sem o plural;
    None se nenhum, ou se ele está no nome do item."""
    t = set(same_item.words(message or ""))
    for o in disliked or []:
        k = same_item.words(o["nome"])
        if k and set(k) <= t and not _no_item(k, item):
            return o
    return None


def hated_price(value, disliked, item, field="obs"):
    """O odiado de um preço, ou None. O preço traz a marca e o tamanho (`field`) e, se ele diz mais, o `nome` inteiro do produto; sem o
    nome, o do item completa ("Detergente" com "Beta 500 ml" é o Detergente Beta). O preço que não diz o produto fica."""
    if not isinstance(value, dict) or not (value.get("nome") or value.get(field)):
        return None
    return disliked_at(f'{value.get("nome") or item} {value.get(field) or ""}', disliked, item)


def not_hated(found, disliked, item):
    """Os produtos achados numa loja sem os odiados, para o preço do item ser o do próximo mais barato. Só com odiados, ficam todos: o
    without_disliked tira o preço e diz qual era."""
    return [c for c in found if not hated_price(c, disliked, item, "curto")] or found


def no_price_txt(item):
    """Por que um item da lista está sem preço: a última busca não achou, ou só achou o que a casa odeia."""
    if item.get("so_odiado"):
        return f"só achei {item['so_odiado']}, que está nos odiados"
    return "sem preço: o encarte com ele venceu" if item.get("encarte_vencido") else "sem preço na última busca"


def search_disliked(cfg, tastes=None):
    """O «Não traga» das buscas: as marcas e os produtos odiados, menos os que estão no nome de um item da lista."""
    g = home_tastes(cfg) if tastes is None else tastes
    items = [config.name_of_item(i) for i in cfg.get("lista") or [] if config.name_of_item(i)]
    return [("a marca " if o["tipo"] == "marca" else "o produto ") + o["nome"] for o in g["odiados"]
            if not any(_no_item(same_item.words(o["nome"]), n) for n in items)]


def loved_of(product, loved):
    """O amado que é deste item da lista: o igual ou o parecido (o same_item.closest: "Sabonete" acha "Sabonete Rex Aveia")."""
    n = same_item.closest(product, [a["nome"] for a in loved or []])
    return next((a for a in loved if a["nome"] == n), None) if n else None


def loved_offer(loved, obs, product):
    """Esta oferta é o que vocês amam? As palavras do amado que não estão no item (a marca, a variante) no nome dela."""
    rest = set(same_item.words(loved["nome"])) - set(same_item.words(product))
    return bool(rest) and rest <= set(same_item.words(obs or ""))


def without_disliked(of, cfg=None, tastes=None):
    """As ofertas sem o que a casa odeia: os preços, os outros tamanhos, os similares e as promoções com uma marca ou um produto odiado no
    nome; fica o que a pessoa escreveu no próprio item. O item que só tinha odiados leva o `so_odiado`, com o nome deles. É uma cópia: as
    ofertas guardadas não mudam (tirado o Odiei lá, tudo volta). Já com as de um site novo marcadas, e sem os preços
    dos encartes vencidos."""
    of = site_age.mark_new_sites(flyer_prices.without_expired(of))
    g = home_tastes(cfg) if tastes is None else tastes
    od = g.get("odiados") or []
    if not od or not isinstance(of, dict):
        return of
    of = copy.deepcopy(of)
    for i in of.get("lista") or []:
        if not isinstance(i, dict):
            continue
        prod = str(i.get("produto") or "")
        hated = {}
        if isinstance(i.get("precos"), dict):
            hated = {r: o["nome"] for r, v in i["precos"].items() if (o := hated_price(v, od, prod))}
            i["precos"] = {r: v for r, v in i["precos"].items() if r not in hated}
        if isinstance(i.get("tamanhos"), list):
            i["tamanhos"] = [t for t in i["tamanhos"] if not hated_price(t, od, prod, "embalagem")]
        if isinstance(i.get("similares"), list):
            i["similares"] = [x for x in i["similares"] if not (isinstance(x, dict) and disliked_at(x.get("nome"), od, prod))]
        if hated and not i["precos"] and not i.get("tamanhos"):
            i["so_odiado"] = ", ".join(sorted(set(hated.values())))
    for c in of.get("categorias") or []:
        if isinstance(c, dict) and isinstance(c.get("ofertas"), list):
            c["ofertas"] = [o for o in c["ofertas"] if not (isinstance(o, dict) and disliked_at(o.get("produto"), od))]
    return of


def list_loved(cfg, of, tastes=None):
    """{produto: {nome, porque?, redes}} dos itens da lista que têm um amado (o coração e o porquê na tela); `redes`, as
    lojas cujo preço é o amado (a marca ou a variante dele no nome da oferta), para a conta contra o mais barato."""
    g = home_tastes(cfg) if tastes is None else tastes
    am = g.get("amados") or []
    if not am:
        return {}
    price_values = {i.get("produto"): i.get("precos") for i in (of or {}).get("lista") or [] if isinstance(i, dict)}
    out = {}
    for i in cfg.get("lista") or []:
        p = config.name_of_item(i)
        a = loved_of(p, am) if p else None
        if not a:
            continue
        pr = price_values.get(p) if isinstance(price_values.get(p), dict) else {}
        out[p] = {"nome": a["nome"], **({"porque": a["porque"]} if a.get("porque") else {}),
                  "redes": [r for r, v in pr.items() if isinstance(v, dict) and loved_offer(a, v.get("obs"), p)]}
    return out
