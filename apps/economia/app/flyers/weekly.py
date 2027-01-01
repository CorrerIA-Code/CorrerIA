"""O folheto da semana de cada loja."""
import urllib.request
from datetime import datetime, timedelta, timezone

from ai import requests_economia as requests, usage
from data import files as data_files
from flyers import aggregators, flyer_sites, store_site
from helpers import dates, money, text_economia as text
from integrations import postal_code, web
from matching import item_name, size
from search import direct as search_direct, results
from services import options, shopping_list
import settings
import state
from stores import names


ARRIVED, STALE_DAYS = "_chegou", 14


def cover_instructions(store, n, city, uf, cfg):
    where = f"{city} ({uf})" if city else f"o CEP {cfg.get('cep')}"
    return f"""Você recebe a primeira página de {n} encartes de "{store['nome']}", na ordem. O morador mora em {where}. Hoje é {dates.today_br()}.
Para cada encarte, diga se ele vale para as lojas de onde o morador mora: "sim" quando a página citar essa cidade, o estado ou a região dela, ou disser que vale para todas as lojas; "nao" quando citar só outras cidades, estados ou regiões; "nao_sei" quando a página não disser.
Responda somente com um objeto JSON, sem texto antes ou depois: {{"encartes": [{{"n": 1, "vale": "sim", "onde": "a região escrita no encarte, ou null"}}]}}"""


def choose_flyers(store, a, cands, cache, cfg):
    """Até 2 folhetos por loja. Com mais, a IA olha só a capa de cada um e diz quais valem para a cidade (fica guardado)."""
    cands = sorted(cands, key=lambda f: f.get("de") or "", reverse=True)
    if len(cands) <= aggregators.MAX_STORE_FLYERS:
        return cands
    is_valid = cache.setdefault("_vale", {})
    missing = [f for f in cands if f["id"] not in is_valid and f["id"] not in cache["itens"]]
    if missing and options.is_ai_enabled(cfg):
        city, uf = postal_code.cep_city(cfg.get("cep"), cache)
        covers = []
        for f in missing:
            imgs = aggregators.flyer_pages(a, f)
            if not imgs:
                continue
            try:
                datum, t = web.download(imgs[0], 6_000_000)
            except Exception:  # noqa: BLE001
                continue
            covers.append((f, datum, t))
        for i in range(0, len(covers), 8):
            group = covers[i:i + 8]
            state.SEARCH["etapa"] = f"capas dos folhetos · {store['nome']}"
            try:
                r = requests.ai_with_files(usage.task_ai("encarte"), cover_instructions(store, len(group), city, uf, cfg),
                                    [(d, t) for _, d, t in group])
            except settings.SearchError as e:
                settings.log(f"capas de {store['nome']}: {e}")
                break
            resp = {}
            for x in (r.get("encartes") if isinstance(r, dict) else None) or []:
                if isinstance(x, dict) and str(x.get("n", "")).isdigit():
                    resp[int(x["n"])] = x.get("vale")
            for k, (f, _, _) in enumerate(group, 1):
                is_valid[f["id"]] = {"v": resp.get(k) if resp.get(k) in ("sim", "nao", "nao_sei") else "nao_sei", "ate": f.get("ate")}
    order = {"sim": 0, "nao_sei": 1}
    ok = [f for f in cands if f["id"] in cache["itens"] or (is_valid.get(f["id"]) or {}).get("v") in order]
    note = lambda f: 0 if f["id"] in cache["itens"] else order[is_valid[f["id"]]["v"]]  # noqa: E731
    yeses = [f for f in ok if note(f) == 0]
    return (yeses or sorted(ok, key=note))[:aggregators.MAX_STORE_FLYERS]


def store_bases(name, cache):
    """Começos de endereço para procurar a loja: "Riomar Vale Atacadista" → riomar, riomar-vale."""
    city = text.norm((cache.get("_cep") or {}).get("cidade") or "")
    words = [w for w in text.norm(name).split() if w not in STORE_GENERICS and w not in city.split()]
    if not words:
        words = text.norm(name).split()[:1]
    return list(dict.fromkeys(["-".join(words[:1]), "-".join(words[:2])]))


def find_flyers(store, cache):
    """Acha a página da loja num dos sites de folhetos e os folhetos válidos hoje: (agregador, url, folhetos)."""
    target = text.slug(store["nome"], 40)
    bases = store_bases(store["nome"], cache)
    memo = cache.setdefault("_lojas", {})
    today = dates.today_br()
    days = lambda n: (datetime.now(timezone.utc) - timedelta(days=n)).isoformat(timespec="seconds")  # noqa: E731
    diag = store.setdefault("_diag", {})
    for a in flyer_sites.AGGREGATORS:
        key = a["id"] + ":" + target
        m = memo.get(key) or {}
        if m.get("motivo") and not m.get("url") and m.get("em", "") >= days(7):
            diag[a["nome"]] = m["motivo"]
        if m.get("url"):
            urls = [m["url"]] if m.get("em", "") >= days(14) else []
        elif m and m.get("em", "") >= days(7):
            continue  # não tem esta loja: só procura de novo daqui a uma semana
        else:
            urls = []
        # o nome inteiro primeiro ("droga-raia" antes de "droga"): o motivo mostrado é o da página certa
        urls = urls or list(dict.fromkeys(aggregators.aggreg_base(a) + a["loja"].format(v.format(b)) for b in reversed(bases) for v in a["variantes"]))
        did_find, reason = None, None
        for u in urls:
            if not aggregators.aggreg_allows(u):
                reason = aggregators._robots_agreg.get("_ultimo")
                break
            try:
                html_txt, code_id, final, hdr = web.answer_page(u)
                go_to = web.redirects_to(html_txt, final) if len(html_txt) < 3000 and not web.asks_robot(html_txt, hdr) else None
                if go_to and go_to != final and urllib.parse.urlsplit(go_to).netloc == urllib.parse.urlsplit(final).netloc and aggregators.aggreg_allows(go_to):
                    html_txt, code_id, final, hdr = web.answer_page(go_to)
            except urllib.error.HTTPError as e:
                if e.code in (401, 403, 429):
                    reason = f"o site recusou o acesso de programas (erro {e.code})"
                    break
                if e.code != 404:
                    reason = f"o site respondeu com erro {e.code}"
                continue
            except Exception as e:  # noqa: BLE001
                reason = settings.with_reason("o site não respondeu", f"{u}: {getattr(e, 'reason', e)}")
                continue
            if web.asks_robot(html_txt, hdr):
                reason = "o site pediu verificação de robô"
                break
            c_u, c_f = urllib.parse.urlsplit(u).path.rstrip("/"), urllib.parse.urlsplit(final).path.rstrip("/")
            if c_f != c_u and not any(b in c_f for b in bases):
                continue  # mandou para outra página (a do início, por exemplo): a loja não está neste site
            fs = aggregators.page_flyers(a, final, html_txt)
            if fs:
                did_find = (final, fs)
                break
            if "/" + bases[-1] in u and not reason:
                if len(html_txt.strip()) < 2048:
                    reason = f"a página da loja veio vazia ({web.empty_summary(html_txt, code_id, hdr)})"
                    settings.log(f"{a['nome']} {u}: página vazia, {web.empty_summary(html_txt, code_id, hdr)}: {html_txt[:300]!r}")
                else:
                    reason = f"abri a página da loja ({len(html_txt) // 1024} KB), mas não achei folheto nela"
        memo[key] = {"url": did_find[0] if did_find else None, "em": dates.now(), "motivo": reason}
        if reason and not did_find:
            diag[a["nome"]] = reason
            settings.log(f"folheto de {store['nome']} no {a['nome']}: {reason}")
        if did_find:
            valid_items = [f for f in did_find[1] if (not f["ate"] or f["ate"] >= today) and (not f["de"] or f["de"] <= today)]
            if valid_items:
                return a, did_find[0], valid_items
            diag[a["nome"]] = "só tem folheto vencido"
    return None, None, []


def prices_by_offer(offers, name_list, already):
    """Item da lista que bate com uma oferta do folheto vira preço da loja, sem perguntar à IA."""
    out = []
    for name in name_list:
        if name in already:
            continue
        cands = []
        for o in offers:
            if not isinstance(o, dict) or not money.number(o.get("preco")) or not item_name.combines(name, str(o.get("produto") or "")):
                continue
            t = o.get("tamanho") if isinstance(o.get("tamanho"), dict) else {}
            extent = money.measurement(t.get("quantidade"), t.get("unidade")) or size.name_size(o.get("produto") or "")
            if str(o.get("unidade") or "").lower() == "kg":
                extent = (1.0, "kg")
            cands.append({"nome": str(o.get("produto"))[:80], "preco": money.number(o["preco"]), "de": None, "tam": extent, "link": o.get("link") if text.url_ok(o.get("link")) else None})
        if cands:
            ent, _ = search_direct.build_item(name, {"_": cands})
            out.append({"produto": name, "base": ent.get("base"), "precos": [{k: v for k, v in x.items() if k != "rede"} for x in ent["precos"]],
                        "tamanhos": [{k: v for k, v in x.items() if k != "rede"} for x in ent["tamanhos"]]})
    return out


PAGES_A_REQUEST = 8  # a tela diz este número, para a pessoa saber o gasto


def read_pages(store, f, imgs, cfg, part=0):
    """Baixa estas páginas do folheto (até PAGES_A_REQUEST) e manda para a IA de fotos. part: qual pedaço do folheto é, no andamento da tela. As que não
    baixaram vão em `perdidas` (a posição de cada uma em imgs), para a próxima busca."""
    data, lost = [], []
    for n, u in enumerate(imgs):
        try:
            data.append(web.download(u, 6_000_000))
        except Exception:  # noqa: BLE001
            lost.append(n)
    if not data:
        raise settings.SearchError("não consegui baixar as páginas do folheto")
    name_list = shopping_list.list_names(cfg)
    state.SEARCH["etapa"] = f"folheto · {store['nome']}" + (f" ({part}ª parte)" if part else "")
    r = requests.ai_with_files(usage.task_ai("encarte"), store_site.flyer_instructions(dict(store, site=f["url"]), "", len(data), cfg), data)
    r = r if isinstance(r, dict) else {}
    together = {"validade": f.get("ate") or dates.data_ok(r.get("validade")), "ofertas": [o for o in r.get("ofertas") or [] if isinstance(o, dict)], "lista": []}
    for it in r.get("lista") or []:
        if isinstance(it, dict):
            original = shopping_list.match_item(it, name_list)  # guarda pelo nome: a ordem da lista pode mudar
            if original:
                together["lista"].append(dict({k: v for k, v in it.items() if k != "item"}, produto=original))
    settings.log(f"folheto de {store['nome']}: {len(data)} página(s), {len(together['ofertas'])} oferta(s)" + (f"; {len(lost)} não baixaram" if lost else ""))
    return dict(together, perdidas=lost)


def flyer_result(store, f, r, cfg):
    name_list = shopping_list.list_names(cfg)
    r = dict(r)
    already = {shopping_list.match_item(it, name_list) for it in r.get("lista") or [] if isinstance(it, dict)}
    r["lista"] = list(r.get("lista") or []) + prices_by_offer(r.get("ofertas") or [], name_list, already)
    cat, partial = results.normalize(store["categoria"], store_site.flyer_raw({"nome": store["nome"], "site": f["url"], "categoria": store["categoria"]}, r), cfg)
    for l in cat["lojas"]:
        l["fontes"] = ["Encarte"]
        l["folheto"] = f["url"]
        if f.get("ate") or r.get("validade"):
            l["folheto_ate"] = f.get("ate") or r.get("validade")
        if f.get("total") and f.get("lidas") and f["lidas"] < f["total"]:
            l["folheto_lidas"] = [f["lidas"], f["total"]]
    return cat, partial


STORE_GENERICS = {"supermercado", "supermercados", "mercado", "mercados", "hipermercado", "atacadista", "atacado", "atacarejo", "loja", "lojas",
             "unidade", "filial", "super", "comercial", "ltda", "de", "do", "da", "dos", "das", "e", "o", "a"}


def flyer_stores(cfg, cats=None, categories=None, already=None):
    """As lojas físicas que o morador acompanha (e as que cadastrou) e que não têm preço pelo site: o folheto delas
    é procurado sozinho. Lojas com site de encarte próprio já têm o encarte lido por outro caminho."""
    stores_cfg = cfg.get("lojas") or {}
    ignore, keep = set(stores_cfg.get("ignorar") or []), set(stores_cfg.get("manter") or [])
    try:
        radius = float(cfg.get("raio_km") or 2)
    except (TypeError, ValueError):
        radius = 2.0
    include = [a for a in stores_cfg.get("adicionar") or [] if isinstance(a, dict) and text.clipped_text(a.get("nome"), 60)]
    skip = {text.norm(n) for v in (already or {}).values() for n in v}
    skip |= {text.norm(text.clipped_text(a["nome"], 60).split(",")[0]) for a in include if text.url_ok(a.get("site"))}
    out, seen_items = [], set()

    def add(name, cat):
        name = (text.clipped_text(name, 60) or "").split(",")[0].strip()
        k = text.norm(name)
        if k and k not in seen_items and k not in skip and cat in ("mercados", "farmacias", "petshops") and (cats is None or cat in cats) \
                and not names.ignored_store(name, cat, ignore):
            seen_items.add(k)
            out.append({"nome": name, "categoria": cat})
    for l in stores_cfg.get("folhetos") or []:  # versões antigas guardavam a lista à mão
        if isinstance(l, dict):
            add(l.get("nome"), l.get("categoria") or "mercados")
    for a in include:
        add(a["nome"], a.get("categoria") or "mercados")
    if categories is None:
        categories = (data_files.read_json(settings.OFFERS, {}) or {}).get("categorias") or []
    for c in categories:
        if not isinstance(c, dict):
            continue
        name_list = {r.get("id"): r.get("nome") for r in c.get("redes") or [] if isinstance(r, dict)}
        for l in c.get("lojas") or []:
            if not isinstance(l, dict):
                continue
            rid, d = l.get("rede"), l.get("distancia_km")
            if rid in ignore or (isinstance(d, (int, float)) and d > radius and rid not in keep):
                continue
            add(name_list.get(rid), c.get("id"))
    return out


def _joined(before, now):
    """O que se leu das primeiras páginas com o que se leu das outras."""
    if not before:
        return now
    return {"validade": before.get("validade") or now["validade"], "ofertas": [*(before.get("ofertas") or []), *now["ofertas"]], "lista": [*(before.get("lista") or []), *now["lista"]]}


def _pages_left(kept, most):
    """Se um folheto guardado ainda tem páginas para ler: a casa subiu o limite, a leitura parou no meio, ou uma página não baixou."""
    read, total = kept.get("paginas") or 0, kept.get("total") or 0
    return bool(kept.get("perdidas")) or read < min(total, most)


def _pages_read(kept):
    """Quantas páginas de um folheto guardado foram lidas de verdade: sem as que não baixaram."""
    return (kept.get("paginas") or 0) - len(kept.get("perdidas") or []) or None


def keep_searched(cache):
    """Guarda em quais sites cada loja foi procurada (o teste de preço, que demora), por cima do que está no arquivo: os folhetos que uma busca leu enquanto ele rodava
    ficam. Com uma busca lendo agora, nada: ela grava o arquivo inteiro no fim."""
    if not aggregators.flyers_lock.acquire(blocking=False):
        return
    try:
        now = data_files.read_json(settings.FLYERS, {}) or {}
        data_files.write_json(settings.FLYERS, {**now, **{k: {**(now.get(k) or {}), **cache[k]} for k in ("_lojas", "_cep") if cache.get(k)}})
    finally:
        aggregators.flyers_lock.release()


def _has_changed(a, f, today):
    """O folheto que já foi lido e venceu é outro: o endereço sem número («folheto-semanal») é o mesmo toda semana. Só com a data, a da página da loja
    ou a da página do folheto: sem ela, é o velho, que a IA não lê de novo."""
    if not f.get("ate"):
        aggregators.flyer_pages(a, f)
    return (f.get("ate") or "") >= today and (f.get("de") or "") <= today


def search_flyers(cfg, stores, only_stored=False, max_novas=None):
    """O folheto da semana das lojas. Devolve ([(categoria, parcial)], status por loja). max_novas: de quantas lojas a IA lê um folheto novo nesta busca (as
    outras ficam para a próxima); sem dizer, o das Opções."""
    most, max_novas = options.at_most("folheto_paginas", cfg), options.at_most("folhetos_busca", cfg) if max_novas is None else max_novas
    if not stores or not options.option("folhetos", cfg):
        return [], {}
    new_list = 0
    result, status = [], {}
    with aggregators.flyers_lock:
        cache = data_files.read_json(settings.FLYERS, {}) or {}
        items = cache.setdefault("itens", {})
        expired = cache.setdefault("_vencidos", {})  # {id do folheto: o dia em que saiu}
        today = dates.today_br()
        stale = (datetime.now(timezone.utc) - timedelta(days=8)).isoformat(timespec="seconds")
        for k in [k for k, v in items.items() if (v.get("ate") or "9999") < today or (not v.get("ate") and v.get("lido_em", "") < stale)]:
            if (items.pop(k).get("ate") or "9999") < today:
                expired[k] = today  # Ainda no site: não é lido de novo a cada busca (o _has_changed vê se é outro)
        for k in [k for k, day in expired.items() if day < dates.day_of((datetime.now(timezone.utc) - timedelta(days=60)).isoformat())]:
            expired.pop(k)
        is_valid = cache.setdefault("_vale", {})
        for k in [k for k, v in is_valid.items() if (v.get("ate") or "9999") < today]:
            is_valid.pop(k, None)
        discoveries = 0
        for store in stores:
            stored = [dict(v, id=k, lidas=_pages_read(v)) for k, v in items.items() if text.norm(v.get("loja", "")) == text.norm(store["nome"]) and v.get("r")]
            known = any(k.endswith(":" + text.slug(store["nome"], 40)) for k in cache.get("_lojas") or {})
            if not only_stored and not known:
                discoveries += 1
                if discoveries > 8:  # loja nova nos sites de encartes: até 8 por busca, as outras na próxima
                    continue
            if not only_stored and new_list >= max_novas and not stored:
                continue  # folheto novo só para algumas lojas por busca: as outras ficam para a próxima
            if only_stored or new_list >= max_novas:  # só o que já foi lido, sem abrir os sites
                for f in stored:
                    result.append(flyer_result(store, f, f["r"], cfg))
                continue
            st = {"loja": store["nome"], "fonte": None, "folhetos": 0, "lidos": 0, "guardados": 0, "ofertas": 0, "ate": None, "erro": None, "em": dates.now()}
            try:
                state.SEARCH["etapa"] = "folheto · " + store["nome"]
                a, _, cands = find_flyers(store, cache)
                cands = [f for f in cands if f["id"] not in expired or _has_changed(a, f, today)]
                for f in cands:
                    expired.pop(f["id"], None)
                if not cands:
                    st["erro"] = "Não achei folheto desta semana nos sites de encartes."
                else:
                    st["fonte"], st["folhetos"] = a["nome"], len(cands)
                    chosen = choose_flyers(store, a, cands, cache, cfg)
                    if not chosen:
                        st["erro"] = "Os folhetos desta semana não valem para a sua cidade."
                    for f in chosen:
                        kept = items.get(f["id"])
                        if kept and kept.get("r") and not (options.is_ai_enabled(cfg) and _pages_left(kept, most)):
                            r = kept["r"]
                            f = dict(f, lidas=_pages_read(kept), total=kept.get("total"))
                            st["guardados"] += 1
                        elif not options.is_ai_enabled(cfg):
                            continue
                        else:
                            before = kept if kept and kept.get("r") else {}
                            imgs = aggregators.flyer_pages(a, f)
                            if not imgs and not before:
                                st["erro"] = (f"Achei o folheto no {a['nome']}, mas só em miniatura, pequena demais para ler." if f.get("pequeno")
                                              else "Achei o folheto, mas não as páginas dele.")
                                continue
                            r, read, upto = before.get("r"), before.get("paginas") or 0, min(most, len(imgs))
                            lost = [n for n in before.get("perdidas") or [] if n < len(imgs)]  # As que não baixaram vão primeiro
                            pending, got = [*lost, *range(read, int(upto))], False
                            for start in range(0, len(pending), PAGES_A_REQUEST):
                                part = pending[start:start + PAGES_A_REQUEST]
                                try:
                                    now_read = read_pages(store, f, [imgs[n] for n in part], cfg, part[0] // PAGES_A_REQUEST + 1 if upto > PAGES_A_REQUEST else 0)
                                except settings.SearchError as e:
                                    if not r:
                                        raise
                                    st["erro"] = str(e)  # as páginas já lidas valem; as outras vão na próxima busca
                                    break
                                lost = [n for n in lost if n not in part] + [part[i] for i in now_read.pop("perdidas", [])]
                                r, read, got = _joined(r, now_read), max(read, part[-1] + 1), True
                                items[f["id"]] = {"loja": store["nome"], "url": f["url"], "de": f.get("de"), "ate": f.get("ate") or r.get("validade"),
                                                  "paginas": read, "total": len(imgs), "lido_em": dates.now(), "r": r, **({"perdidas": lost} if lost else {})}
                                data_files.write_json(settings.FLYERS, cache)
                            f = dict(f, lidas=_pages_read(items.get(f["id"]) or {}), total=len(imgs) or before.get("total"))
                            new_list += got and st["lidos"] == 0
                            st["lidos" if got else "guardados"] += 1
                        cat, partial = flyer_result(store, f, r, cfg)
                        result.append((cat, partial))
                        st["ofertas"] += len(cat["ofertas"])
                        st["ate"] = max(st["ate"] or "", f.get("ate") or (items.get(f["id"]) or {}).get("ate") or "") or None
            except settings.SearchError as e:
                st["erro"] = str(e)
            except Exception as e:  # noqa: BLE001
                st["erro"] = "Não consegui ler o folheto."
                settings.log(f"folheto de {store['nome']}: {e}")
            if st["erro"] and not st["fonte"] and not st["ofertas"]:
                st["erro"] = None  # não está em nenhum dos sites: é o normal para muita loja
                st["sem_folheto"] = True
            status[text.norm(store["nome"])] = st
            settings.log(f"folheto de {store['nome']}: " + ("não está nos sites de encartes" if st.get("sem_folheto") else st["erro"] or f"{st['fonte']}, {st['lidos']} lido(s) agora, {st['guardados']} guardado(s), {st['ofertas']} oferta(s)"))
        if status:
            cache["_status"] = dict(cache.get("_status") or {}, **status)
            if any(st["lidos"] or st["guardados"] for st in status.values()):
                cache[ARRIVED] = dates.now()
            else:  # antes deste campo, o dia do último lido; sem nenhum, a conta começa agora
                cache.setdefault(ARRIVED, max((v.get("lido_em") or "" for v in items.values()), default="") or dates.now())
        data_files.write_json(settings.FLYERS, cache)
    return result, status


def none_since(cfg):
    """O dia (AAAA-MM-DD) do último folheto, quando faz STALE_DAYS dias que se procura e nenhum chega; vazio nos outros casos."""
    cache = data_files.read_json(settings.FLYERS, {}) or {}
    if not cache.get(ARRIVED) or not options.option("folhetos", cfg) or not options.is_ai_enabled(cfg) or not flyer_stores(cfg):
        return ""
    try:
        looked = max(datetime.fromisoformat(st["em"]) for st in (cache.get("_status") or {}).values() if st.get("em"))
        arrived = datetime.fromisoformat(cache[ARRIVED])
    except (ValueError, TypeError, KeyError):
        return ""
    return dates.day_of(cache[ARRIVED]) if looked - arrived >= timedelta(days=STALE_DAYS) else ""


def flyers_panel(cfg):
    st = (data_files.read_json(settings.FLYERS, {}) or {}).get("_status") or {}
    return [dict(l, status=st.get(text.norm(l["nome"]))) for l in flyer_stores(cfg)]


def merge_flyer_status(rel, st):
    if st:
        current = {text.norm(x["loja"]): x for x in rel.get("folhetos") or []}
        current.update(st)
        rel["folhetos"] = list(current.values())
