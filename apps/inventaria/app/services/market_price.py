"""O preço de usado, e consertar ou trocar."""
import re
import threading

from services import repair_or_replace
from services import insurance
from ai import requests_inventaria as requests, usage, web_photos
from data import clean, files, restore, store
from helpers import dates
from integrations import gerencia, image_search, resolvia, web_pages
from routes import family
from services import enabled, features, news, warranty
import settings
from services import jobs
from ai import web_answer

# O preço de mercado (usado, no Brasil): na ficha de qualquer item da casa ou bem e, em lote, em Pesquisas da IA › Preços de mercado (só as
# categorias fixas). Fica guardado até o nome ou os detalhes mudarem; nunca altera o valor do item sozinho.
MARKET_LOCK = threading.Lock()
MARKET_BATCH_MAX = 200
MOCK_MARKET = {"produto": "Produto de exemplo", "preco_medio": 450.0, "preco_min": 350.0, "preco_max": 580.0, "preco_novo": 900.0,
             "resumo": "Média de anúncios de usados em bom estado no Brasil.",
             "fontes": [{"url": "https://www.exemplo.com.br/usados", "titulo": "Anúncios de usados"}]}


def _market_num(v):
    """Lê um valor em reais devolvido pela IA (número ou texto como «R$ 1.250,50»); fora de 0..100M, None."""
    if isinstance(v, bool) or v is None:
        return None
    if isinstance(v, (int, float)):
        n = float(v)
    else:
        s = re.sub(r"[^0-9.,]", "", str(v))
        if not s:
            return None
        if "," in s and "." in s:
            s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
        elif "," in s:
            s = s.replace(",", ".") if len(s.rsplit(",", 1)[1]) <= 2 else s.replace(",", "")
        elif s.count(".") > 1:
            s = s.replace(".", "")
        try:
            n = float(s)
        except ValueError:
            return None
    return round(n, 2) if 0 < n <= 100_000_000 else None


def market_prompt(it: dict) -> str:
    details = " ".join(str(it.get("details") or "").split())[:400]
    cat = store.STORE.cat_map().get(it.get("cat")) or ""
    return "\n".join(filter(None, [
        "Você pesquisa o preço médio de mercado para venda de produtos usados no Brasil.",
        f"Produto: {it.get('name') or ''}",
        f"Detalhes: {details}" if details else "",
        f"Categoria: {cat}" if cat and cat != "Outros" else "",
        f"Hoje é {news.news_today().isoformat()}.",
        "",
        ("Use a busca na web agora: procure anúncios reais de venda deste produto USADO no Brasil (Mercado Livre, OLX, "
        "Enjoei, Webmotors para veículos, lojas de seminovos), como estão hoje. Não use só o que você lembra."),
        "Estime o preço médio de mercado para venda como usado em bom estado no Brasil, em reais (BRL):",
        '- "preco_medio": número (ex.: 450 ou 1250.5), o valor médio de venda de usados no Brasil.',
        '- "preco_min" e "preco_max": números, a faixa típica de anúncios de usados em bom estado.',
        '- "preco_novo": número, quanto custa hoje um igual NOVO numa loja do Brasil; se este modelo saiu de linha, o que ficou no lugar dele. Sem achar, 0.',
        '- "resumo": 1 ou 2 frases curtas em português do Brasil sobre os anúncios encontrados (estado considerado e se achou o modelo exato ou parecido).',
        '- "fontes": até 4 páginas usadas, cada uma com "url" e "titulo".',
        "Sem saber o modelo exato, pesquise a linha mais comum dele e diga isso no resumo. Não invente preços nem páginas.",
        "Responda somente com um objeto JSON, sem texto antes ou depois:",
        '{"produto": "o produto pesquisado", "preco_medio": 0, "preco_min": 0, "preco_max": 0, "preco_novo": 0, "resumo": "", "fontes": [{"url": "", "titulo": ""}]}',
        'Se não conseguir usar a busca na web, responda apenas {"erro": "sem_busca"}.',
    ]))


def market_clean(data) -> dict:
    if not isinstance(data, dict):
        data = {}
    row = lambda v, n: " ".join(str(v or "").split())[:n]  # noqa: E731
    average = _market_num(data.get("preco_medio") if data.get("preco_medio") is not None else (data.get("media") if data.get("media") is not None else data.get("valor_medio")))
    pmin = _market_num(data.get("preco_min") if data.get("preco_min") is not None else data.get("minimo"))
    pmax = _market_num(data.get("preco_max") if data.get("preco_max") is not None else data.get("maximo"))
    if pmin is not None and pmax is not None and pmin > pmax:
        pmin, pmax = pmax, pmin
    if average is None and pmin is not None and pmax is not None:
        average = round((pmin + pmax) / 2, 2)
    sources = []
    for f in data.get("fontes") if isinstance(data.get("fontes"), list) else []:
        u = web_pages._fix_url(f.get("url") if isinstance(f, dict) else f)
        if u and u not in [x["url"] for x in sources]:
            sources.append({"url": u, "site": web_pages.site_of(u), "titulo": row(f.get("titulo") if isinstance(f, dict) else "", 120)})
            if isinstance(f, dict) and f.get("cond") in ("usado", "novo"):  # O anúncio, com a etiqueta, o preço e a loja
                sources[-1].update(cond=f["cond"], preco=_market_num(f.get("preco")), loja=row(f.get("loja"), 80))
    new_item = _market_num(data.get("preco_novo"))
    return {"produto": row(data.get("produto"), 200), "preco_medio": average, "preco_min": pmin, "preco_max": pmax,
            "resumo": str(data.get("resumo") or "").strip()[:500], "fontes": sources[:4], **({"preco_novo": new_item} if new_item else {})}


def ai_find_market(it: dict, entity: str) -> dict:
    found = market_clean(web_answer.do_research("mercado", "preço de mercado", market_prompt(it), entity, MOCK_MARKET))
    if not found["preco_medio"]:
        raise settings.ApiError(502, "A IA não achou o preço de usado deste item. Ponha a marca e o modelo no nome ou nos detalhes e tente de novo.")
    return found


def market_of(iid: str) -> dict:
    """O preço de mercado guardado de um item (vazio quando o item mudou depois)."""
    it = store.STORE.item(iid)
    d = files.read_json_ok(settings.MARKET_FILE, None)
    m = d.get(iid) if isinstance(d, dict) else None
    if not it or not isinstance(m, dict) or m.get("sig") != news.item_sig(it) or not m.get("preco_medio"):
        return {}
    return {k: v for k, v in m.items() if k != "sig"}


def market_save(iid: str, found: dict) -> dict:
    with MARKET_LOCK:
        d = files.read_json_ok(settings.MARKET_FILE, None)
        d = {k: v for k, v in (d if isinstance(d, dict) else {}).items() if features.still_stores(k)}
        it = store.STORE.item(iid)
        d[iid] = {"at": dates.now_iso(), "sig": news.item_sig(it) if it else "", **found}
        files.write_json_atomic(settings.MARKET_FILE, d)
        return {k: v for k, v in d[iid].items() if k != "sig"}


def market_dismiss(iid: str) -> dict:
    """Apaga o preço de mercado guardado de um item (e dos iguais em outros cômodos)."""
    it = market_item(iid)
    ids = set(news.news_group_ids(it["id"])) if it.get("cat") in settings.MARKET_CATS else {it["id"]}
    with MARKET_LOCK:
        d = files.read_json_ok(settings.MARKET_FILE, None)
        if isinstance(d, dict) and any(k in d for k in ids):
            files.write_json_atomic(settings.MARKET_FILE, {k: v for k, v in d.items() if k not in ids})
    return {}


def market_clear() -> dict:
    """Apaga os preços de mercado guardados e para as pesquisas em andamento."""
    if not image_search.serpapi_grocery_on():
        requests.need_ai_on()
    for jid, job in web_pages.web_jobs():
        if job.get("kind") in ("mercado", "merc-lote"):
            job.update(cancelled=True, cleared=True)
            web_pages.WEB_JOBS.pop(jid, None)
    with MARKET_LOCK:
        files.write_json_atomic(settings.MARKET_FILE, {})
    return {}


def market_item(iid: str) -> dict:
    if not image_search.serpapi_grocery_on():
        requests.need_ai_on()
    it = store.STORE.item(str(iid or ""))
    if not it:
        raise settings.ApiError(404, "Item não encontrado.")
    if store.STORE.is_cons(it["room"]):
        raise settings.ApiError(400, "O Preço de mercado não vale para consumíveis.")
    return it


def research_market(iid: str) -> dict:
    it = market_item(iid)
    if image_search.serpapi_grocery_on():
        return market_save(it["id"], image_search.serpapi_find_grocery(it))
    if not settings.SUPERVISOR_TOKEN and not settings.AI_MOCK:
        raise settings.ApiError(503, restore.NO_API)
    return market_save(it["id"], ai_find_market(it, web_photos.search_entity()))


def market_job_start(body: dict) -> dict:
    it = market_item(body.get("item"))
    if not image_search.serpapi_grocery_on() and not settings.SUPERVISOR_TOKEN and not settings.AI_MOCK:
        raise settings.ApiError(503, restore.NO_API)
    return jobs.start("mercado", "Pesquisando preço de mercado…", lambda _job: {"mercado": research_market(it["id"])}, "Não consegui pesquisar o preço agora. Tente de novo em instantes.",
                        serpapi=image_search.serpapi_grocery_on())  # pelo SerpApi, o andamento responde também com a IA desligada


def market_overview() -> dict:
    """Os itens das categorias fixas (Eletrônicos, Utilidades e Veículos) com o preço de mercado guardado de cada um."""
    if not image_search.serpapi_grocery_on():
        requests.need_ai_on()
    d = files.read_json_ok(settings.MARKET_FILE, None)
    d = d if isinstance(d, dict) else {}
    vis = enabled.visible_data(consumables=False)[1]
    items, groups = {}, {}
    for it in vis:
        if it.get("cat") in settings.MARKET_CATS:
            m = d.get(it["id"])
            ok = isinstance(m, dict) and m.get("sig") == news.item_sig(it) and m.get("preco_medio")
            items[it["id"]] = {"preco_medio": m["preco_medio"], "preco_min": m.get("preco_min"), "preco_max": m.get("preco_max"), "at": m.get("at")} if ok else None
            groups[it["id"]] = news.news_group_key(it)
    job = next(({"id": j, "stage": v["stage"], "msg": v["msg"], "progress": v.get("progress")}
                for j, v in web_pages.web_jobs() if v.get("kind") == "merc-lote" and v["stage"] == "busy" and not v.get("cancelled")), None)
    return {"itens": items, "grupos": groups, "job": job}


def market_batch_start(body: dict) -> dict:
    """Pesquisar vários: {itens: [ids]} os escolhidos, ou sem itens os das categorias fixas que ainda não têm preço."""
    if not image_search.serpapi_grocery_on():
        requests.need_ai_on()
        if not settings.SUPERVISOR_TOKEN and not settings.AI_MOCK:
            raise settings.ApiError(503, restore.NO_API)
    if already := jobs.walking("merc-lote"):
        return already
    vis_ids = {it["id"] for it in enabled.visible_data(consumables=False)[1]}
    eligible = [it for it in store.STORE.sorted_items() if it["id"] in vis_ids and it.get("cat") in settings.MARKET_CATS]
    groups_map = {}
    for it in eligible:
        groups_map.setdefault(news.news_group_key(it), []).append(it)
    request_list = body.get("itens")
    if request_list is None:
        todo = []
        for ms in groups_map.values():
            has = next((m for m in (market_of(x["id"]) for x in ms) if m), None)
            if not has:
                todo.append(ms)
                continue
            backup = {k: has[k] for k in ("produto", "preco_medio", "preco_min", "preco_max", "preco_novo", "resumo", "fontes") if k in has}
            for x in ms:
                if not market_of(x["id"]):
                    market_save(x["id"], backup)
        if not todo:
            raise settings.ApiError(400, "Todos os itens já têm preço de mercado.")
    else:
        todo = jobs.chosen(request_list, groups_map.values(), lambda ms, wants: any(x["id"] in wants for x in ms))
    is_muted = {"ultimo": False}  # o último ficou sem resposta (ou o SerpApi está fora do ar)

    def alive(ms):
        return next((it for it in map(store.STORE.item, (m["id"] for m in ms)) if it and not store.STORE.is_cons(it["room"])), None)

    def make(ms, it):
        market_item(it["id"])  # o SerpApi ou a IA desligados no meio param o lote: os outros itens não vão para quem ficou
        found = image_search.serpapi_find_grocery(it) if image_search.serpapi_grocery_on() else ai_find_market(it, web_photos.search_entity())
        for m in map(store.STORE.item, (m["id"] for m in ms)):
            if m and not store.STORE.is_cons(m["room"]):
                market_save(m["id"], found)
        is_muted["ultimo"] = False

    def has_stopped(e):
        went_silent = any(x in e.msg for x in ("não respondeu", "SerpApi falhou", "A IA recusou o pedido"))
        if usage.ai_stopped(e) or went_silent and (is_muted["ultimo"] or len(todo) == 1):  # dois em seguida: não é um item, é a internet ou o serviço
            return True
        is_muted["ultimo"] = went_silent
        return False
    return jobs.batch("merc-lote", todo, MARKET_BATCH_MAX, make, "Pesquisando", "pesquisado", "Não consegui pesquisar agora. Tente de novo em instantes.", alive, has_stopped,
                     serpapi=image_search.serpapi_grocery_on())


# ---------- Consertar ou trocar? Junta o que o app já sabe do item; as contas são do repair_or_replace.py, e a
# ferramenta do CorrerIA usa a mesma resposta. O preço de um novo vem da mesma busca do Preço de mercado, e só quando a pessoa pede.
def is_market_enabled() -> bool:
    return requests.ai_enabled() or image_search.serpapi_grocery_on()


def repair_worth(it) -> bool:
    """Um consumível não se conserta, e um imóvel não se troca."""
    return not store.STORE.is_cons(it.get("room")) and it.get("cat") != "imoveis"


def repair_day(it) -> str:
    """O dia da compra (AAAA-MM-DD), quando o app sabe: o que chegou, a nota lida ou o anexo lido. Senão, vazio."""
    return clean.attachment_day(it.get("arrived")) or clean.attachment_day(insurance.purchase(it)[1])


def repair_of(iid: str, price=None) -> dict:
    """{usado, novo, idade, garantia, prazo, servico, gasto, palpite…}; o que o app não sabe vem None. Os preços são de uma unidade."""
    it = store.STORE.item(str(iid or ""))
    if not it:
        raise settings.ApiError(404, "Item não encontrado.")
    if not repair_worth(it):
        raise settings.ApiError(400, "O Consertar ou trocar não vale para consumíveis nem para imóveis.")
    today, vehicle = news.news_today(), it.get("cat") == "veiculos"
    m = market_of(it["id"]) if is_market_enabled() else {}
    m = m if repair_or_replace.recent(m.get("at"), today) else {}
    is_valid = enabled.item_today(it, gerencia.gerencia_rates() if enabled.deprec_enabled() else {}) / family.how_many(it.get("qty"))
    days, due_date = warranty.warranty_days(it, today), warranty.return_due_date(it, today)
    done = resolvia.resolvia_repairs(it["id"])
    paid_items = [c["valor"] for c in done if c["valor"]]
    serv = next((c for c in done if c["garantia"] >= today.isoformat()), None)
    date_list = [d for d in (clean.attachment_day(it.get("createdAt")), clean.attachment_day(it.get("valueAt"))) if d]
    out = {
        "usado": {"valor": m["preco_medio"], "de": "mercado", "em": m["at"][:10]} if m.get("preco_medio") else {"valor": round(is_valid, 2), "de": "item", "em": ""} if is_valid else None,
        "novo": {"valor": m["preco_novo"], "em": m["at"][:10]} if m.get("preco_novo") and not vehicle else None,
        "idade": repair_or_replace.age(repair_day(it), min(date_list, default=""), today),
        # Cartao: a do fabricante acabou, e vale a do cartão, com o bilhete
        "garantia": {"ate": warranty.warranty_until(it), "dias": days, **({"cartao": True} if warranty.warranty_until(it) != it.get("warranty") and it["warranty"] < today.isoformat() else {})}
        if days is not None else None,
        "prazo": {"tipo": due_date[0], "ate": due_date[1]} if due_date else None,
        "servico": {"quem": serv["nome"] or "quem consertou", "ate": serv["garantia"]} if serv else None,
        "gasto": {"valor": round(sum(paid_items), 2), "vezes": len(paid_items)} if paid_items else None,
        "vida": repair_or_replace.lasts(it.get("cat"), store.STORE.cats()),
        "pesquisar": is_market_enabled() and not vehicle and not m.get("preco_novo"),  # o botão que procura o preço de um novo
    }
    out["palpite"] = repair_or_replace.guess(price, out) if price else None
    return out


def r_repair(h, query):
    v = (query.get("preco") or [""])[0]
    try:
        price = round(float(v), 2) if v else None
    except ValueError:
        price = -1
    if price is not None and not 0 < price <= 100_000_000:
        raise settings.ApiError(400, "Escreva o preço do conserto em reais.")
    h.send_json(repair_of((query.get("item") or [""])[0], price))
