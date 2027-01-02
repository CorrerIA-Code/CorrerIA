"""O folheto da semana de cada loja."""
import urllib.request
from datetime import datetime, timedelta, timezone

from ai import requests_economia as requests, usage
from data import files as data_files
from flyers import aggregators, flyer_sites, store_site
from helpers import dates, money, text_economia as text
from integrations import postal_code, web
from matching import item_name, size
from search import answers, direct as search_direct, results
from services import options, shopping_list
import settings
import state
from stores import names


ARRIVED, STALE_DAYS = "_chegou", 14
COVERS_SILENT = "A IA não respondeu na hora de olhar as capas dos folhetos. A próxima busca tenta de novo."
SITE_STOPPED = "Achei o folheto, mas o site não respondeu na hora de abrir as páginas dele. A próxima busca tenta de novo."


def cover_instructions(store, n, city, uf, cfg):
    where = f"{city} ({uf})" if city else f"o CEP {cfg.get('cep')}"
    return f"""Você recebe a primeira página de {n} encartes de "{store['nome']}", na ordem. O morador mora em {where}. Hoje é {dates.today_br()}.
Para cada encarte, diga se ele vale para as lojas de onde o morador mora: "sim" quando a página citar essa cidade, o estado ou a região dela, ou disser que vale para todas as lojas; "nao" quando citar só outras cidades, estados ou regiões; "nao_sei" quando a página não disser.
Responda somente com um objeto JSON, sem texto antes ou depois: {{"encartes": [{{"n": 1, "vale": "sim", "onde": "a região escrita no encarte, ou null"}}]}}"""


def place_of(cep, cache):
    """A cidade da casa, do jeito que fica junto das respostas sobre os folhetos; vazio sem saber."""
    city, uf = postal_code.cep_city(cep, cache)
    return text.norm(f"{city} {uf or ''}") if city else ""


def _is_from_here(kept, here):
    return not here or kept.get("cidade") in (None, here)


def choose_flyers(store, a, cands, cache, cfg):
    """Até 2 folhetos por loja. Com mais, a IA olha só a capa de cada um e diz quais valem para a cidade (fica guardado, com a cidade). Sem saber de
    nenhum, a loja leva o porquê no `_capas`."""
    cands = sorted(cands, key=lambda f: f.get("de") or "", reverse=True)
    if len(cands) <= aggregators.MAX_STORE_FLYERS:
        return cands
    here, is_valid = place_of(cfg.get("cep"), cache), cache.setdefault("_vale", {})
    is_read = lambda f: f["id"] in cache["itens"] and _is_from_here(cache["itens"][f["id"]], here)  # noqa: E731
    is_known = lambda f: is_read(f) or f["id"] in is_valid and _is_from_here(is_valid[f["id"]], here)  # noqa: E731
    missing = [f for f in cands if not is_known(f)]
    if missing and options.is_ai_enabled(cfg):
        _ask_covers(store, a, missing, cache, cfg, here)
    order = {"sim": 0, "nao_sei": 1}
    note = lambda f: 0 if is_read(f) else order.get(is_valid[f["id"]].get("v"))  # noqa: E731
    ok = [f for f in cands if is_known(f) and note(f) is not None]
    if not ok and not all(map(is_known, cands)) and options.is_ai_enabled(cfg):
        if "_capas" not in store:  # a IA respondeu, ou nem foi perguntada: as capas é que não abriram
            store["_capas"] = SITE_STOPPED
            answers.note_unanswered(a["nome"], answers.FLYERS_WAIT)
    yeses = [f for f in ok if note(f) == 0]
    return (yeses or sorted(ok, key=note))[:aggregators.MAX_STORE_FLYERS]


def _ask_covers(store, a, missing, cache, cfg, here):
    """A IA diz de cada capa se o folheto vale para a cidade. A capa que não abriu e a que a IA não olhou ficam para a próxima busca."""
    covers = []
    for f in missing:
        for u in aggregators.flyer_pages(a, f)[:1]:
            try:
                covers.append((f, *web.download(u, 6_000_000)))
            except Exception as e:  # noqa: BLE001
                settings.log(f"capa do folheto de {store['nome']}: {e}")
    city, uf = postal_code.cep_city(cfg.get("cep"), cache)
    for i in range(0, len(covers), 8):
        group = covers[i:i + 8]
        state.SEARCH["etapa"] = f"capas dos folhetos · {store['nome']}"
        try:
            r = requests.ai_with_files(usage.task_ai("encarte"), cover_instructions(store, len(group), city, uf, cfg), [(d, t) for _, d, t in group])
        except settings.SearchError as e:
            settings.log(f"capas de {store['nome']}: {e}")
            store["_capas"] = COVERS_SILENT
            answers.note_unanswered(answers.AI, answers.FLYERS_WAIT)
            break
        resp = {}
        for x in (r.get("encartes") if isinstance(r, dict) else None) or []:
            if isinstance(x, dict) and str(x.get("n", "")).isdigit():
                resp[int(x["n"])] = x.get("vale")
        for k, (f, _, _) in enumerate(group, 1):
            cache["_vale"][f["id"]] = {"v": resp.get(k) if resp.get(k) in ("sim", "nao", "nao_sei") else "nao_sei", "ate": f.get("ate"), **({"cidade": here} if here else {})}


def store_bases(name, cache):
    """Começos de endereço para procurar a loja: "Riomar Vale Atacadista" → riomar, riomar-vale."""
    city = text.norm((cache.get("_cep") or {}).get("cidade") or "")
    words = [w for w in text.norm(name).split() if w not in STORE_GENERICS and w not in city.split()]
    if not words:
        words = text.norm(name).split()[:1]
    return list(dict.fromkeys(["-".join(words[:1]), "-".join(words[:2])]))


def _urls_to_try(a, memo, bases):
    """Os endereços da loja neste site; nenhum quando ele disse há menos de uma semana que não a tem. A falha de conexão guardada por uma versão antiga não conta."""
    days = lambda n: (datetime.now(timezone.utc) - timedelta(days=n)).isoformat(timespec="seconds")  # noqa: E731
    if memo.get("url") and memo.get("em", "") >= days(14):
        return [memo["url"]]
    if memo and not memo.get("url") and memo.get("em", "") >= days(7) and not answers.is_silence(memo.get("motivo")):
        return []
    # o nome inteiro primeiro ("droga-raia" antes de "droga"): o motivo mostrado é o da página certa
    return list(dict.fromkeys(aggregators.aggreg_base(a) + a["loja"].format(v.format(b)) for b in reversed(bases) for v in a["variantes"]))


def _open_store_page(u):
    html_txt, code_id, final, hdr = web.answer_page(u)
    go_to = web.redirects_to(html_txt, final) if len(html_txt) < 3000 and not web.asks_robot(html_txt, hdr) else None
    if go_to and go_to != final and urllib.parse.urlsplit(go_to).netloc == urllib.parse.urlsplit(final).netloc and aggregators.aggreg_allows(go_to):
        return web.answer_page(go_to)
    return html_txt, code_id, final, hdr


def _look_in_site(a, urls, bases):
    """(endereço, folhetos), ou None, e o motivo."""
    reason, fell = None, False
    for u in urls:
        if not aggregators.aggreg_allows(u):
            reason = aggregators._robots_agreg.get("_ultimo")
            fell = reason == answers.SITE_SILENT
            break
        try:
            html_txt, code_id, final, hdr = _open_store_page(u)
        except urllib.error.HTTPError as e:
            if e.code in (401, 403, 429):
                reason = f"o site recusou o acesso de programas (erro {e.code})"
                break
            if e.code != 404:
                reason = f"o site respondeu com erro {e.code}"
            continue
        except Exception as e:  # noqa: BLE001
            reason, again, fell = settings.with_reason(answers.SITE_SILENT, f"{u}: {getattr(e, 'reason', e)}"), fell, True
            if again:
                break
            continue
        if web.asks_robot(html_txt, hdr):
            reason = "o site pediu verificação de robô"
            break
        c_u, c_f = urllib.parse.urlsplit(u).path.rstrip("/"), urllib.parse.urlsplit(final).path.rstrip("/")
        if c_f != c_u and not any(b in c_f for b in bases):
            continue  # mandou para outra página (a do início, por exemplo): a loja não está neste site
        fs = aggregators.page_flyers(a, final, html_txt)
        if fs:
            aggregators.count_reply(a, True)
            return (final, fs), None
        if "/" + bases[-1] in u and not reason:
            if len(html_txt.strip()) < 2048:
                reason = f"a página da loja veio vazia ({web.empty_summary(html_txt, code_id, hdr)})"
                settings.log(f"{a['nome']} {u}: página vazia, {web.empty_summary(html_txt, code_id, hdr)}: {html_txt[:300]!r}")
            else:
                reason = f"abri a página da loja ({len(html_txt) // 1024} KB), mas não achei folheto nela"
    aggregators.count_reply(a, not fell)
    return None, reason


def find_flyers(store, cache):
    """Acha a página da loja num dos sites de folhetos e os folhetos válidos hoje: (agregador, url, folhetos). A loja leva em `_diag` o motivo de cada site
    e, em `_sem_resposta`, os que não responderam: com eles, a falta de folheto não é «não tem»."""
    target, bases = text.slug(store["nome"], 40), store_bases(store["nome"], cache)
    memo, today = cache.setdefault("_lojas", {}), dates.today_br()
    diag, silent = store.setdefault("_diag", {}), store.setdefault("_sem_resposta", [])
    for a in flyer_sites.AGGREGATORS:
        key = a["id"] + ":" + target
        urls = _urls_to_try(a, memo.get(key) or {}, bases)
        if not urls:
            if memo[key].get("motivo"):
                diag[a["nome"]] = memo[key]["motivo"]
            continue
        did_find, reason = (None, answers.SITE_SILENT) if aggregators.is_silent(a) else _look_in_site(a, urls, bases)
        if did_find or not answers.is_silence(reason):  # só o que o site disse: a queda de um minuto tirava o folheto por sete dias
            memo[key] = {"url": did_find[0] if did_find else None, "em": dates.now(), "motivo": reason}
        else:
            silent.append(a["nome"])
        if reason:
            diag[a["nome"]] = reason
            settings.log(f"folheto de {store['nome']} no {a['nome']}: {reason}")
        if did_find:
            valid_items = [f for f in did_find[1] if (not f["ate"] or f["ate"] >= today) and (not f["de"] or f["de"] <= today) and not _is_expired_one(a, f, cache, today)]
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


NOT_DOWNLOADED = "não consegui baixar as páginas do folheto"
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
        raise settings.SearchError(NOT_DOWNLOADED)
    name_list = shopping_list.list_names(cfg)
    state.SEARCH["etapa"] = f"folheto · {store['nome']}" + (f" ({part}ª parte)" if part else "")
    try:
        r = requests.ai_with_files(usage.task_ai("encarte"), store_site.flyer_instructions(dict(store, site=f["url"]), "", len(data), cfg), data)
    except settings.SearchError:
        answers.note_unanswered(answers.AI, answers.FLYERS_WAIT)
        raise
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
    r = dict(r, validade=f.get("ate") or r.get("validade"))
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


def _cover_of(pages):
    """O endereço da primeira página, sem o que muda a cada visita."""
    return pages[0].split("?")[0] if pages else ""


def _has_changed(a, f, today, cover=""):
    """O folheto que já foi lido e venceu é outro: o endereço sem número («folheto-semanal») é o mesmo toda semana. Pela data, a da página da loja ou a da
    página do folheto; sem nenhuma, pela capa: a mesma é o velho, que a IA não lê de novo."""
    pages = [] if f.get("ate") else aggregators.flyer_pages(a, f)
    if not f.get("ate"):
        return bool(cover and pages and _cover_of(pages) != cover)
    return f["ate"] >= today and (f.get("de") or "") <= today


def _is_expired_one(a, f, cache, today):
    """O folheto do site é um que já foi lido e venceu. Enquanto ele estiver lá, continua anotado."""
    expired, covers = cache.get("_vencidos") or {}, cache.setdefault("_capas_vencidas", {})
    if f["id"] not in expired:
        return False
    if _has_changed(a, f, today, covers.get(f["id"])):
        expired.pop(f["id"])
        covers.pop(f["id"], None)
        return False
    expired[f["id"]] = today
    if f.get("paginas"):
        covers.setdefault(f["id"], _cover_of(f["paginas"]))
    return True


class FlyerSearch:
    """Os folhetos da semana numa busca: o que já foi lido, o que os sites têm de novo e o que a IA lê agora."""

    def __init__(self, cfg, most, max_new, cache):
        self.cfg, self.most, self.max_new, self.cache = cfg, most, max_new, cache
        self.items, self.today, self.new_read, self.discoveries = cache.setdefault("itens", {}), dates.today_br(), 0, 0
        self.ai, self.result, self.status = options.is_ai_enabled(cfg), [], {}
        is_valid = cache.setdefault("_vale", {})
        was = text.norm(" ".join(filter(None, ((cache.get("_cep") or {}).get(k) for k in ("cidade", "uf")))))
        for kept in (*self.items.values(), *is_valid.values()) if was else ():  # antes deste campo, a cidade era a da última leitura
            kept.setdefault("cidade", was)
        self.here = place_of(cfg.get("cep"), cache)

    def expires(self, fid, kept):
        self.cache["_vencidos"][fid] = self.today
        if kept.get("capa"):
            self.cache["_capas_vencidas"][fid] = kept["capa"]

    def cleans(self):
        """Sai o que venceu e, sem a data, o que foi lido há mais de uma semana. Os dois ficam anotados: ainda no site, a IA os leria de novo toda semana."""
        ago = lambda n: (datetime.now(timezone.utc) - timedelta(days=n)).isoformat(timespec="seconds")  # noqa: E731
        expired, covers = self.cache.setdefault("_vencidos", {}), self.cache.setdefault("_capas_vencidas", {})
        for k in [k for k, v in self.items.items() if (v.get("ate") or "9999") < self.today or (not v.get("ate") and v.get("lido_em", "") < ago(8))]:
            self.expires(k, self.items.pop(k))
        for k in [k for k, day in expired.items() if day < dates.day_of(ago(60))]:
            expired.pop(k)
        for k in set(covers) - set(expired):
            covers.pop(k)
        is_valid = self.cache["_vale"]
        for k in [k for k, v in is_valid.items() if (v.get("ate") or "9999") < self.today]:
            is_valid.pop(k)

    def stored_of(self, store):
        return [dict(v, id=k, lidas=_pages_read(v)) for k, v in self.items.items()
                if text.norm(v.get("loja", "")) == text.norm(store["nome"]) and v.get("r") and _is_from_here(v, self.here)]

    def takes_store(self, store, only_stored):
        stored = self.stored_of(store)
        if not only_stored and not any(k.endswith(":" + text.slug(store["nome"], 40)) for k in self.cache.get("_lojas") or {}):
            self.discoveries += 1
            if self.discoveries > 8:  # loja nova nos sites de encartes: até 8 por busca, as outras na próxima
                return
        if only_stored or self.new_read >= self.max_new:  # só o que já foi lido, sem abrir os sites: as outras lojas ficam para a próxima
            self.result += [flyer_result(store, f, f["r"], self.cfg) for f in stored]
            return
        st = {"loja": store["nome"], "fonte": None, "folhetos": 0, "lidos": 0, "guardados": 0, "ofertas": 0, "ate": None, "erro": None, "em": dates.now()}
        store = dict(store)
        try:
            state.SEARCH["etapa"] = "folheto · " + store["nome"]
            self.looks(store, st)
        except settings.SearchError as e:
            st["erro"] = str(e)
        except Exception as e:  # noqa: BLE001
            st["erro"] = "Não consegui ler o folheto."
            settings.log(f"folheto de {store['nome']}: {e}")
        if store.get("_sem_resposta") and not st["fonte"]:  # o que ela já tinha guardado continua valendo
            st["sem_resposta"] = store["_sem_resposta"]
            self.result += [flyer_result(store, f, f["r"], self.cfg) for f in stored]
            st["guardados"] = len(stored)
        if st["erro"] and not st["fonte"] and not st["ofertas"]:
            st["erro"] = None  # não está em nenhum dos sites: é o normal para muita loja
            if not st.get("sem_resposta"):
                st["sem_folheto"] = True
        self.status[text.norm(store["nome"])] = st
        settings.log(f"folheto de {store['nome']}: " + ("não está nos sites de encartes" if st.get("sem_folheto") else st["erro"] or answers.did_not_reply(st["sem_resposta"]) if st.get("sem_resposta")
                                                         else st["erro"] or f"{st['fonte']}, {st['lidos']} lido(s) agora, {st['guardados']} guardado(s), {st['ofertas']} oferta(s)"))

    def looks(self, store, st):
        a, _, cands = find_flyers(store, self.cache)
        if not cands:
            st["erro"] = "Não achei folheto desta semana nos sites de encartes."
            return
        st["fonte"], st["folhetos"] = a["nome"], len(cands)
        chosen = choose_flyers(store, a, cands, self.cache, self.cfg)
        if not chosen:
            st["erro"] = store.get("_capas") or "Os folhetos desta semana não valem para a sua cidade."
        for f in chosen:
            self.uses(store, a, f, st)

    def uses(self, store, a, f, st):
        """O que já se leu deste folheto, e o que falta ler, vira preço e oferta."""
        kept = self.items.get(f["id"]) or {}
        if kept.get("r") and not (self.ai and _pages_left(kept, self.most)):
            st["guardados"] += 1
        elif not self.ai or not self.reads(store, a, f, st, kept):
            return
        kept = self.items.get(f["id"]) or kept
        if self.here:
            kept["cidade"] = self.here
        cat, partial = flyer_result(store, dict(f, lidas=_pages_read(kept), total=kept.get("total")), kept["r"], self.cfg)
        self.result.append((cat, partial))
        st["ofertas"] += len(cat["ofertas"])
        st["ate"] = max(st["ate"] or "", f.get("ate") or kept.get("ate") or "") or None

    def reads(self, store, a, f, st, before):
        """A IA lê as páginas que faltam, e cada parte lida é gravada. Devolve se há o que mostrar."""
        before = before if before.get("r") else {}
        imgs = aggregators.flyer_pages(a, f)
        if not imgs and not before:
            st["erro"] = SITE_STOPPED if f.get("mudo") else f"Achei o folheto no {a['nome']}, mas só em miniatura, pequena demais para ler." if f.get("pequeno") \
                else "Achei o folheto, mas não as páginas dele."
            if f.get("mudo"):
                answers.note_unanswered(a["nome"], answers.FLYERS_WAIT)
            return False
        r, read, upto = before.get("r"), before.get("paginas") or 0, min(self.most, len(imgs))
        lost = [n for n in before.get("perdidas") or [] if n < len(imgs)]  # As que não baixaram vão primeiro
        pending, got = [*lost, *range(read, int(upto))], False
        for start in range(0, len(pending), PAGES_A_REQUEST):
            part = pending[start:start + PAGES_A_REQUEST]
            try:
                now_read = read_pages(store, f, [imgs[n] for n in part], self.cfg, part[0] // PAGES_A_REQUEST + 1 if upto > PAGES_A_REQUEST else 0)
            except settings.SearchError as e:
                if str(e) == NOT_DOWNLOADED:
                    answers.note_unanswered(a["nome"], answers.FLYERS_WAIT)
                if not r:
                    raise
                st["erro"] = str(e)  # as páginas já lidas valem; as outras vão na próxima busca
                break
            lost = [n for n in lost if n not in part] + [part[i] for i in now_read.pop("perdidas", [])]
            r, read, got = _joined(r, now_read), max(read, part[-1] + 1), True
            kept = self.items[f["id"]] = {"loja": store["nome"], "url": f["url"], "de": f.get("de"), "ate": f.get("ate") or r.get("validade"), "capa": _cover_of(imgs),
                                          "paginas": read, "total": len(imgs), "lido_em": dates.now(), "r": r, **({"perdidas": lost} if lost else {})}
            if (kept["ate"] or "9999") < self.today:  # a data só estava na página: o preço dele não vale nem nesta busca
                self.expires(f["id"], self.items.pop(f["id"]))
                st["erro"] = f"O folheto do {a['nome']} venceu em {dates.br_date(kept['ate'])}."
                break
            data_files.write_json(settings.FLYERS, self.cache)
        self.new_read += got and st["lidos"] == 0
        st["lidos" if got else "guardados"] += 1
        return f["id"] in self.items


def search_flyers(cfg, stores, only_stored=False, max_novas=None):
    """O folheto da semana das lojas. Devolve ([(categoria, parcial)], status por loja). max_novas: de quantas lojas a IA lê um folheto novo nesta busca (as
    outras ficam para a próxima); sem dizer, o das Opções."""
    most, max_novas = options.at_most("folheto_paginas", cfg), options.at_most("folhetos_busca", cfg) if max_novas is None else max_novas
    if not stores or not options.option("folhetos", cfg):
        return [], {}
    with aggregators.flyers_lock:
        cache = data_files.read_json(settings.FLYERS, {}) or {}
        aggregators.forget_silence()
        search = FlyerSearch(cfg, most, max_novas, cache)
        search.cleans()
        for store in stores:
            search.takes_store(store, only_stored)
        for a in flyer_sites.AGGREGATORS:
            if aggregators.never_replied(a):
                answers.note_unanswered(a["nome"], answers.FLYERS_WAIT)
        status = search.status
        if status:
            cache["_status"] = dict(cache.get("_status") or {}, **status)
            if any(st["lidos"] or st["guardados"] for st in status.values()):
                cache[ARRIVED] = dates.now()
            else:  # antes deste campo, o dia do último lido; sem nenhum, a conta começa agora
                cache.setdefault(ARRIVED, max((v.get("lido_em") or "" for v in search.items.values()), default="") or dates.now())
        data_files.write_json(settings.FLYERS, cache)
    return search.result, status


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
