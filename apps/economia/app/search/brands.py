"""Escolher a marca."""
import hashlib
import os
import re
import time
import urllib.request
from datetime import datetime, timezone

from ai import search_prompts
from data import config, files as data_files
from helpers import dates, text_economia as text
from integrations import inventory, web
from matching import barcodes, item_name, loose, match, sections, suggestions, vocabulary
from search import direct as search_direct, merge, queue, results, silent_stores
from services import allergy, options, restock, tastes
import settings
import state
from stores import direct as stores_direct, house_stores
from shared import browser_agent
from shared import safe_files
import contextlib

# Escolher a marca. O item sem marca (generic_item: "Leite", "Sabão em pó") abre a janela: a busca entra na mesma fila (tipo "marcas"),
# pergunta às lojas com busca no site e guarda TODOS os produtos que casam com o item, não só o mais barato de cada loja. O mesmo produto em
# várias lojas é uma linha (o código de barras ou o nome), com o menor preço, a loja, o preço por litro, quilo ou unidade e a foto da loja
# (só na memória). Os amados do InventarIA vêm primeiro, os odiados por último (só aqui eles aparecem, para a pessoa poder escolher), e o
# resto, do mais barato por unidade para o mais caro.
# Escolher uma linha põe os preços dela nas ofertas com o nome do produto (a página troca o nome do item). O amar e o odiar da linha gravam
# no InventarIA (/api/integracao/gostos).
BRANDS = os.path.join(settings.DATA, "marcas.json")
PHOTO_URLS = os.path.join(settings.DATA, "marcas_fotos.json")  # {id da foto: endereço}: à parte, para a foto de cada linha da janela não ler as buscas todas
BRANDS_PER_STORE = 40  # os produtos pedidos a cada loja
FRESH_BRANDS = 6 * 3600  # até quando a janela mostra a busca guardada sem buscar de novo
BRAND_ERRORS = {}  # norm(item) -> {"msg", "em"}
NO_BRAND_SECTIONS = ("hortifruti", "acougue", "frutas verduras")  # a granel; a Padaria, só sem linha de marca
_ready = {"arq": None}


# vêm embalados e com marca, mesmo nas seções a granel da lista pronta
PACKAGED = {"bacon", "camarao", "tilapia", "linguica", "ovo", "ovos", "milho verde", "peru", "presunto", "salsicha", "mortadela", "salame", "hamburguer", "croissant", "pao integral", "pao forma", "steak", "nuggets", "polpa"}
BULK = {"coxa", "sobrecoxa", "asa", "coxinha asa"}


def _ready_list_brands():
    """Da lista pronta (common_items.txt): `granel`, os itens das seções sem marca (Hortifrúti, Açougue e peixaria, Frutas e
    verduras); `padaria`, os da Padaria; `de_marca`, as linhas das seções «Marcas ·»; `palavras`, as palavras
    dessas linhas que nenhuma linha sem marca usa ("omo", "piracanjuba"); `comuns`, as palavras das linhas sem marca."""
    if _ready["arq"] != suggestions.ITEMS_FILE:
        bulk, bakery, common, of_brand, sec = set(), set(), set(), [], ""
        with contextlib.suppress(OSError):
            with open(suggestions.ITEMS_FILE, encoding="utf-8") as f:
                for ln in f:
                    ln = ln.strip()
                    if ln.startswith("#"):
                        sec = text.norm(ln)
                        continue
                    n = " ".join(vocabulary.search_words(ln))
                    if not n:
                        continue
                    if sec.startswith("marcas"):
                        of_brand.append(n)
                        continue
                    common.update(n.split())
                    if sec.startswith(NO_BRAND_SECTIONS):
                        bulk.add(n)
                    elif sec.startswith("padaria"):
                        bakery.add(n)
        words = {w for n in of_brand for w in n.split() if w not in common and len(w) >= 3}
        _ready.update(arq=suggestions.ITEMS_FILE, granel=bulk, padaria=bakery, de_marca=of_brand, palavras=words, comuns=common)
    return _ready


def generic_item(name, cfg=None):
    """O item é sem marca? A regra:
    - de 1 a 3 palavras (sem o tamanho, "de" e "em"), sem código de barras;
    - nenhuma é marca, nem as de duas ou três palavras juntas, pelas marcas que as lojas mostraram (o vocabulário; a palavra que também
    nomeia um item comum da lista pronta não conta) e pelas linhas de marca da lista pronta;
    - não é do que se compra a granel: uma linha do Hortifrúti, do Açougue ou das Frutas e verduras da lista pronta, ou o começo de duas
    ou mais ("Tomate", "Banana", mesmo com "Banana Boat" nas marcas; o "Feijão-verde" sozinho não tira o "Feijão");
    - nem da Padaria sem uma linha de marca começando por ele ("Pão francês"; o "Pão de forma" tem)."""
    pi = vocabulary.search_words(name)
    if not 1 <= len(pi) <= 3:
        return False
    if cfg is not None and text.norm(name) in barcodes.list_eans(cfg):
        return False
    pr, brands = _ready_list_brands(), vocabulary.vocab()["marcas"]
    k = " ".join(pi)
    if all(w in BULK for w in pi):
        return False
    for w in pi:
        if w in match.FOR_ANOTHER:  # «Ração para gatos»: para quem é não é marca
            continue
        if w in pr["palavras"] or (w in brands and w not in pr["comuns"] and not item_name.is_kind(w)):
            return False
    if any(" ".join(pi[i:j]) in brands for i in range(len(pi)) for j in range(i + 2, len(pi) + 1)):
        return False
    if k in PACKAGED or any(w in PACKAGED for w in pi):
        return True
    if k in pr["granel"] or sum(1 for g in pr["granel"] if g.startswith(k + " ")) >= 2:
        return False
    if any(g == k or g.startswith(k + " ") for g in pr["padaria"]):
        return any(m.startswith(k + " ") for m in pr["de_marca"])
    return True


def _zip_direct(cfg, cats, every_one):
    """As lojas com busca direta do tipo pedido que atendem o CEP: (chave, loja, categoria, região, unidade)."""
    near = {**{text.norm(l["nome"]): c for c, ls in house_stores.on_the_map().items() for l in ls}, **search_prompts.nearby_stores_cat(cfg)}
    followed = house_stores.Followed(cfg)
    can = set(cats) | ({"online"} if search_prompts.delivery_enabled(cfg) and "online" in (cfg.get("categorias") or list(settings.CATEGORIES)) else set())
    for k, store in every_one.items():
        cat_id = (store.get("categoria") or "mercados") if store.get("da_casa") else search_prompts.store_category(store["nome"], near)
        if cat_id not in can or not followed.wants_name(store["nome"], cat_id):
            continue
        try:
            reg, measure_unit = stores_direct.direct_region(k, cfg.get("cep"))
        except Exception as e:  # noqa: BLE001
            settings.log(f"busca direta {store['nome']}: não consegui saber a loja do CEP ({e})")
            silent_stores._went_mute(store["nome"], whole=True)
            continue
        if not reg:
            settings.log(f"busca direta {store['nome']}: não atende o CEP {cfg.get('cep')}")
            continue
        yield k, store, cat_id, reg, measure_unit


def _photo_id(u):
    return hashlib.sha1(u.encode("utf-8")).hexdigest()[:16]


def brands_in_stores(cfg, name, cats):
    """Os produtos de cada loja com busca no site que casam com o item (o mesmo casamento do Buscar item; sem nenhum, a busca mais solta, e
    aí `parecido`): (linhas, parecido, lojas que responderam, fotos {id: endereço}, quantas lojas atendem o CEP)."""
    every_one = {k: v for k, v in stores_direct.all_direct().items() if (v.get("categoria") or "mercados") in cats or not v.get("da_casa")}
    findings, similar, stores, tried = [], False, [], 0
    for k, store, cat_id, reg, _ in _zip_direct(cfg, cats, every_one):
        tried += 1
        state.SEARCH["etapa"] = "as marcas no site · " + store["nome"]
        try:
            alts = vocabulary.alternatives(name)
            res = results.uniques([c for a in alts for c in stores_direct.search_vtex(k, a, reg, BRANDS_PER_STORE)])
            cand = [c for c, ok in zip(res, match.home_list(name, [c["busca_em"] for c in res], names=[c["nome"] for c in res])) if ok]
            cand, _ = sections.filter_section(name, k, cand, set())
            if not cand:  # nada pelo nome: a busca mais solta (relaxed_terms), e o que vier é parecido
                cand, _ = sections.filter_section(name, k, loose.relax_vtex(k, name, reg), set())
                similar = similar or bool(cand)
        except Exception as e:  # noqa: BLE001
            settings.log(f"marcas {store['nome']} '{name}': {e}")
            silent_stores._queried(name, store["nome"], False)
            silent_stores._went_mute(store["nome"])
            continue
        silent_stores._queried(name, store["nome"], True)
        stores.append(store["nome"])
        findings += [(store["nome"], cat_id, store.get("site") or "", c) for c in cand]
        settings.log(f"marcas {store['nome']} '{name}': {len(cand)} produto(s)")
    by, photos = {}, {}
    for store, cat_id, site, c in findings:
        k = c.get("ean") or text.norm(c["nome"])
        l = by.get(k)
        if l is None:
            l = by[k] = {"chave": c.get("ean") or hashlib.sha1(k.encode("utf-8")).hexdigest()[:12], "nome": c["nome"][:120],
                          "marca": c.get("marca") or "", "tam": c.get("tam"), "ean": c.get("ean") or "", "lojas": []}
        if not l.get("foto") and text.url_ok(c.get("foto")):
            l["foto"] = _photo_id(c["foto"])
            photos[l["foto"]] = c["foto"]
        if not any(p["loja"] == store and p["preco"] <= c["preco"] for p in l["lojas"]):
            l["lojas"] = [p for p in l["lojas"] if p["loja"] != store] + [{"loja": store, "preco": c["preco"], "link": c.get("link") or "",
                                                                         "cat": cat_id, "site": site}]
    rows = []
    for l in by.values():
        l["lojas"].sort(key=lambda p: p["preco"])
        l["preco"], l["loja"] = l["lojas"][0]["preco"], l["lojas"][0]["loja"]
        size = l.pop("tam")
        if size and size[0]:
            l.update(quantidade=size[0], unidade=size[1], por_unidade=round(l["preco"] / size[0], 2))
        rows.append(l)
    # a unidade de quase todos (litro no leite) primeiro, do mais barato por unidade; sem tamanho, pelo preço, no fim
    account = {}
    for l in rows:
        if l.get("unidade"):
            account[l["unidade"]] = account.get(l["unidade"], 0) + 1
    common = max(account, key=account.get) if account else None
    rows.sort(key=lambda l: (l.get("unidade") != common, l.get("por_unidade") or l["preco"], l["preco"]))
    return rows, similar, stores, photos, tried


def _stored_brands():
    with safe_files.lock(BRANDS):  # a tela lê enquanto a fila grava (no Windows, ler na hora da troca dá erro)
        d = data_files.read_json(BRANDS, {}) or {}
    return d if isinstance(d, dict) else {}


def _known_names(cfg):
    """Os nomes da lista, do Histórico e da Reposição."""
    return {text.norm(config.name_of_item(i) or "") for k in ("lista", "historico") for i in cfg.get(k) or []} | {text.norm(r.get("nome") or "") for r in cfg.get("reposicao") or [] if isinstance(r, dict)}


def store_brands(name, datum, cfg=None):
    """Guarda a busca deste item e tira as que não servem mais: as de mais de um mês e, depois de um dia (o nome que se escreve ainda não está na lista), as do
    que não está na lista, no Histórico nem na Reposição."""
    names, key = _known_names(config.raw_config() if cfg is None else cfg), text.norm(name)
    with safe_files.lock(BRANDS):
        every_one = {k: v for k, v in _stored_brands().items() if k != key and isinstance(v, dict) and dates.is_within(v.get("em"), 30 if k in names else 1)}
        every_one[key] = dict(datum)
        now = {fid: u for v in every_one.values() for fid, u in (v.pop("fotos", None) or {}).items()}  # a de antes guardava as fotos junto
        used = {l.get("foto") for v in every_one.values() for l in v.get("linhas") or [] if isinstance(l, dict)}
        data_files.write_json(PHOTO_URLS, {**{fid: u for fid, u in _photo_urls().items() if fid in used}, **now})
        data_files.write_json(BRANDS, every_one)


def _photo_urls():
    d = data_files.read_json(PHOTO_URLS, {}) or {}
    return d if isinstance(d, dict) else {}


def search_brands(name):
    """A busca do Escolher a marca (na fila, como as outras): guarda o que as lojas têm para o item em marcas.json."""
    cfg = config.raw_config()
    my_own = state.SEARCH.get("vez")
    state.SEARCH.update({"rodando": True, "erro": None, "avisos": [], "atual": 1, "total": 1, "chamadas_ia": None, "etapa": "as marcas de " + name.lower()})
    silent_stores.reset_query()
    BRAND_ERRORS.pop(text.norm(name), None)
    try:
        if not cfg.get("cep"):
            raise settings.SearchError("Salve o CEP em Configurações › Casa antes de buscar.")
        cats = [c for c in (cfg.get("categorias") or list(settings.CATEGORIES)) if c in ("mercados", "farmacias", "petshops")]
        if not cats or not options.option("lojas_diretas", cfg):
            raise settings.SearchError("Ligue as lojas com busca no site (mercados, farmácias ou pet shops) em Mais › Lojas.")
        stores_direct.refreshes_direct(cfg)
        rows, similar, stores, photos, tried = brands_in_stores(cfg, name, cats)
        if not tried:
            raise settings.SearchError("Nenhuma loja com busca no site atende o seu CEP. Veja em Mais › Lojas.")
        if not stores:  # «não achei» só quando alguma loja respondeu
            raise settings.SearchError(queue.DID_NOT_REPLY)
        store_brands(name, {"item": name, "em": dates.now(), "linhas": rows, "parecido": similar, "lojas": stores, "fotos": photos, "sem_resposta": list(silent_stores.SILENT_STORES)}, cfg)
        settings.log(f"marcas de {name}: {len(rows)} produto(s) em {len(stores)} loja(s)")
    except settings.SearchError as e:
        BRAND_ERRORS[text.norm(name)] = {"msg": str(e), "em": time.time()}
        settings.log(f"marcas de {name}: {e}")
    except Exception as e:  # noqa: BLE001
        BRAND_ERRORS[text.norm(name)] = {"msg": settings.SEARCH_FAILED, "em": time.time()}
        settings.log(f"marcas de {name}: {e}")
    finally:
        with contextlib.suppress(OSError):
            vocabulary.write_vocab()
        queue._release(my_own)


def _brands_state(name):
    """(estado, mensagem) da busca das marcas do item: buscando, fila, erro, pronto (guardada) ou ""."""
    k = text.norm(name)
    with state.lock:
        queue.busy_search()
        if state.SEARCH["rodando"] and state.SEARCH.get("tipo") == "marcas" and text.norm(state.SEARCH.get("oferta") or "") == k:
            return "buscando", ""
        if any(j["tipo"] == "marcas" and text.norm(j["arg"]) == k for j in queue.QUEUE):
            return "fila", ""
    e = BRAND_ERRORS.get(k)
    if e and time.time() - e["em"] < queue.ITEM_GUARD:
        return "erro", e["msg"]
    return ("pronto", "") if k in _stored_brands() else ("", "")


def item_brands(name, cfg=None, taste_list=None):
    """O que a janela Escolher a marca (e a ferramenta escolher_marca) mostra: {item, estado, msg, gostos (o amar e o odiar ligados), em?,
    parecido?, lojas?, linhas: [{chave, nome, marca, preco, loja, lojas (quantas), quantidade?, unidade?, por_unidade?, foto?, amado?,
    odiado?}]}."""
    cfg = config.load_config() if cfg is None else cfg
    g = tastes.home_tastes(cfg) if taste_list is None else taste_list
    est, msg = _brands_state(name)
    out = {"item": name, "estado": est, "msg": msg, "gostos": tastes.tastes_enabled(cfg)}
    if restock.restock_enabled(cfg, "inventario") and not out["gostos"]:  # Ligado aqui, sem o InventarIA compartilhando: diz por quê
        out["aviso_gostos"] = inventory.INVENTARIA_NAO_COMPARTILHA
    was_saved = _stored_brands().get(text.norm(name))
    if not isinstance(was_saved, dict):
        return out
    rows = []
    known = [(l["nome"], str(l.get("ean") or ""), "") for l in was_saved.get("linhas") or []]
    cannot_eat = allergy.allergies(known, cfg)["itens"]
    for l in was_saved.get("linhas") or []:
        x = {k: v for k, v in l.items() if k not in ("lojas", "ean")}
        if notice := cannot_eat.get(l["nome"]):
            x["alergia"] = notice
        x["lojas"] = len(l.get("lojas") or [])
        txt = f'{l["nome"]} {l.get("marca") or ""}'
        a = tastes._loved_in(txt, g.get("amados"), name)
        o = None if a else tastes.disliked_at(txt, g.get("odiados"), name)
        if a:
            x["amado"] = {"nome": a["nome"], "tipo": a.get("tipo") or "produto", **({"porque": a["porque"]} if a.get("porque") else {})}
        if o:
            x["odiado"] = {"nome": o["nome"], "tipo": o["tipo"], **({"porque": o["porque"]} if o.get("porque") else {})}
        rows.append(x)
    # Quanto cada um sai a mais por litro (ou quilo) que o menor da mesma medida
    smaller = {}
    for x in rows:
        if x.get("por_unidade"):
            smaller[x["unidade"]] = min(smaller.get(x["unidade"], x["por_unidade"]), x["por_unidade"])
    for x in rows:
        if x.get("por_unidade") and smaller.get(x["unidade"]):
            x["contra"] = round((x["por_unidade"] / smaller[x["unidade"]] - 1) * 100)
    rows.sort(key=lambda x: 0 if x.get("amado") else 2 if x.get("odiado") else 1)  # a ordem do preço fica dentro de cada grupo
    middle = [x for x in rows if not x.get("amado") and not x.get("odiado")]
    out.update(em=was_saved.get("em"), parecido=bool(was_saved.get("parecido")), lojas=list(was_saved.get("lojas") or []), sem_resposta=list(was_saved.get("sem_resposta") or []),
               linhas=[x for x in rows if x.get("amado")] + middle + [x for x in rows if x.get("odiado")])
    return out


def fresh_brands(name):
    """A busca guardada das marcas do item, se é de menos de FRESH_BRANDS."""
    s = _stored_brands().get(text.norm(name))
    try:
        return isinstance(s, dict) and (datetime.now(timezone.utc) - datetime.fromisoformat(s["em"])).total_seconds() < FRESH_BRANDS
    except (KeyError, TypeError, ValueError):
        return False


def request_brands(name, once_more=False):
    """Começa a busca das marcas (na fila), a não ser que haja uma guardada fresca (e não seja de novo) ou já esteja na fila."""
    if once_more or not fresh_brands(name):
        if _brands_state(name)[0] not in ("fila", "buscando"):
            BRAND_ERRORS.pop(text.norm(name), None)
            queue.request_search("marcas", name)
    return item_brands(name)


def choose_brand(item, key, cfg=None):
    """A linha escolhida vira os preços do produto (o nome dele) no ofertas.json, em cada loja onde a busca o achou, como
    se o Buscar item tivesse achado; a página troca o nome do item da lista. Devolve {produto, ean?}; ValueError sem ela."""
    cfg = config.load_config() if cfg is None else cfg
    was_saved = _stored_brands().get(text.norm(item))
    l = next((x for x in (was_saved or {}).get("linhas") or [] if x.get("chave") == key), None)
    if not l:
        raise ValueError("Essa marca não está mais na busca. Toque em Buscar de novo.")
    new_item, size = l["nome"], ((l["quantidade"], l["unidade"]) if l.get("quantidade") else None)
    cfg_items = dict(cfg, lista=[{"produto": new_item}])
    by_cat = {}
    for p in l.get("lojas") or []:
        c = {"nome": new_item, "curto": new_item[:60], "preco": p["preco"], "de": None, "tam": size, "link": p.get("link") or "", "ean": l.get("ean") or ""}
        by_cat.setdefault(p.get("cat") or "mercados", {})[p["loja"]] = ([c], p.get("site") or "")
    result = []
    for cat_id, by_store in by_cat.items():
        ent, _ = search_direct.build_item(new_item, {store: cs for store, (cs, _) in by_store.items()})
        stores = [{"rede": store, "endereco": None, "distancia_km": None, "site": site, "fontes": ["Site"]} for store, (_, site) in by_store.items()]
        result.append(results.normalize(cat_id, {"lojas": stores, "cupons": [], "ofertas": [], "lista": [ent], "_via": "site"}, cfg_items))
    merge.blend_result(result, cfg)
    ean = l.get("ean") if barcodes.valid_ean(str(l.get("ean") or "")) else ""
    if ean:
        barcodes.store_matched(new_item, [ean])
    settings.log(f"marcas de {item}: escolhido {new_item}")
    return {"produto": new_item, **({"ean": ean} if ean else {})}


BRAND_PHOTOS = {}  # (id, grande) -> (bytes, tipo): só na memória (o EconomIA não guarda foto de produto no disco)
BRAND_PHOTOS_MAX, BRAND_PHOTO_BYTES = 120, 1_500_000


def _photo_bytes_type(d):
    """Identifica o tipo real da imagem pelos bytes (CDNs VTEX costumam enviar WebP com Content-Type image/jpeg)."""
    if d.startswith(b"\xff\xd8"):
        return "image/jpeg"
    if d.startswith(b"\x89PNG"):
        return "image/png"
    if len(d) >= 12 and d[:4] == b"RIFF" and d[8:12] == b"WEBP":
        return "image/webp"
    if d.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    return None


def brand_photo(fid, big=False):
    """(bytes, tipo) da foto de um produto do Escolher a marca: o endereço que a loja deu na busca guardada (nunca um que a
    página manda), pequena (120 px) ou maior (600 px com grande=True), guardada só na memória; None sem ela."""
    if not re.fullmatch(r"[0-9a-f]{16}", str(fid or "")):
        return None
    key = f"{fid}:g" if big else fid
    if key in BRAND_PHOTOS:
        return BRAND_PHOTOS[key]
    u = _photo_urls().get(fid) or next((s["fotos"][fid] for s in _stored_brands().values() if isinstance(s, dict) and isinstance(s.get("fotos"), dict)
                                       and fid in s["fotos"]), None)  # a busca guardada por uma versão antiga
    if not text.url_ok(u):
        return None
    size = "600-600" if big else "120-120"
    u_red = re.sub(r"(/arquivos/ids/\d+)(?:-\d+-\d+)?/", rf"\1-{size}/", u)
    attempts = [u_red, u] if u_red != u else [u]
    did_find = None
    for url in attempts:
        req = urllib.request.Request(url, headers={"User-Agent": browser_agent.phone(), "Accept": "image/webp,image/png,image/jpeg,*/*;q=0.8"})
        try:
            with web._data_opener.open(req, timeout=10) as r:  # fora da conta das lojas que responderam (não é a busca)
                d = web._read_it(r, BRAND_PHOTO_BYTES + 1)
        except (OSError, ValueError) as e:
            settings.log(f"foto da marca: {e}")
            continue
        if len(d) > BRAND_PHOTO_BYTES:
            continue
        kind = _photo_bytes_type(d)
        if kind:
            did_find = (d, kind)
            break
    if not did_find:
        return None
    if len(BRAND_PHOTOS) >= BRAND_PHOTOS_MAX:
        BRAND_PHOTOS.pop(next(iter(BRAND_PHOTOS)))
    BRAND_PHOTOS[key] = did_find
    return did_find
