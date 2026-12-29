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
MERC_LOCK = threading.Lock()
MERC_LOTE_MAX = 200
MOCK_MERC = {"produto": "Produto de exemplo", "preco_medio": 450.0, "preco_min": 350.0, "preco_max": 580.0, "preco_novo": 900.0,
             "resumo": "Média de anúncios de usados em bom estado no Brasil.",
             "fontes": [{"url": "https://www.exemplo.com.br/usados", "titulo": "Anúncios de usados"}]}


def _merc_num(v):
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


def merc_prompt(it: dict) -> str:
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


def merc_clean(data) -> dict:
    if not isinstance(data, dict):
        data = {}
    linha = lambda v, n: " ".join(str(v or "").split())[:n]  # noqa: E731
    medio = _merc_num(data.get("preco_medio") if data.get("preco_medio") is not None else (data.get("media") if data.get("media") is not None else data.get("valor_medio")))
    pmin = _merc_num(data.get("preco_min") if data.get("preco_min") is not None else data.get("minimo"))
    pmax = _merc_num(data.get("preco_max") if data.get("preco_max") is not None else data.get("maximo"))
    if pmin is not None and pmax is not None and pmin > pmax:
        pmin, pmax = pmax, pmin
    if medio is None and pmin is not None and pmax is not None:
        medio = round((pmin + pmax) / 2, 2)
    fontes = []
    for f in data.get("fontes") if isinstance(data.get("fontes"), list) else []:
        u = web_pages._fix_url(f.get("url") if isinstance(f, dict) else f)
        if u and u not in [x["url"] for x in fontes]:
            fontes.append({"url": u, "site": web_pages.site_of(u), "titulo": linha(f.get("titulo") if isinstance(f, dict) else "", 120)})
            if isinstance(f, dict) and f.get("cond") in ("usado", "novo"):  # O anúncio, com a etiqueta, o preço e a loja
                fontes[-1].update(cond=f["cond"], preco=_merc_num(f.get("preco")), loja=linha(f.get("loja"), 80))
    novo = _merc_num(data.get("preco_novo"))
    return {"produto": linha(data.get("produto"), 200), "preco_medio": medio, "preco_min": pmin, "preco_max": pmax,
            "resumo": str(data.get("resumo") or "").strip()[:500], "fontes": fontes[:4], **({"preco_novo": novo} if novo else {})}


def ai_find_merc(it: dict, entity: str) -> dict:
    found = merc_clean(web_answer.pesquisar("mercado", "preço de mercado", merc_prompt(it), entity, MOCK_MERC))
    if not found["preco_medio"]:
        raise settings.ApiError(502, "A IA não achou o preço de usado deste item. Ponha a marca e o modelo no nome ou nos detalhes e tente de novo.")
    return found


def merc_of(iid: str) -> dict:
    """O preço de mercado guardado de um item (vazio quando o item mudou depois)."""
    it = store.STORE.item(iid)
    d = files.read_json_ok(settings.MERC_FILE, None)
    m = d.get(iid) if isinstance(d, dict) else None
    if not it or not isinstance(m, dict) or m.get("sig") != news.item_sig(it) or not m.get("preco_medio"):
        return {}
    return {k: v for k, v in m.items() if k != "sig"}


def merc_save(iid: str, found: dict) -> dict:
    with MERC_LOCK:
        d = files.read_json_ok(settings.MERC_FILE, None)
        d = {k: v for k, v in (d if isinstance(d, dict) else {}).items() if features.ainda_guarda(k)}
        it = store.STORE.item(iid)
        d[iid] = {"at": dates.now_iso(), "sig": news.item_sig(it) if it else "", **found}
        files.write_json_atomic(settings.MERC_FILE, d)
        return {k: v for k, v in d[iid].items() if k != "sig"}


def merc_dismiss(iid: str) -> dict:
    """Apaga o preço de mercado guardado de um item (e dos iguais em outros cômodos)."""
    it = merc_item(iid)
    ids = set(news.news_group_ids(it["id"])) if it.get("cat") in settings.MERC_CATS else {it["id"]}
    with MERC_LOCK:
        d = files.read_json_ok(settings.MERC_FILE, None)
        if isinstance(d, dict) and any(k in d for k in ids):
            files.write_json_atomic(settings.MERC_FILE, {k: v for k, v in d.items() if k not in ids})
    return {}


def merc_clear() -> dict:
    """Apaga os preços de mercado guardados e para as pesquisas em andamento."""
    if not image_search.serpapi_mercado_on():
        requests.need_ai_on()
    for jid, job in web_pages.web_jobs():
        if job.get("kind") in ("mercado", "merc-lote"):
            job.update(cancelled=True, cleared=True)
            web_pages.WEB_JOBS.pop(jid, None)
    with MERC_LOCK:
        files.write_json_atomic(settings.MERC_FILE, {})
    return {}


def merc_item(iid: str) -> dict:
    if not image_search.serpapi_mercado_on():
        requests.need_ai_on()
    it = store.STORE.item(str(iid or ""))
    if not it:
        raise settings.ApiError(404, "Item não encontrado.")
    if store.STORE.is_cons(it["room"]):
        raise settings.ApiError(400, "O Preço de mercado não vale para consumíveis.")
    return it


def pesquisar_mercado(iid: str) -> dict:
    it = merc_item(iid)
    if image_search.serpapi_mercado_on():
        return merc_save(it["id"], image_search.serpapi_find_merc(it))
    if not settings.SUPERVISOR_TOKEN and not settings.AI_MOCK:
        raise settings.ApiError(503, restore.NO_API)
    return merc_save(it["id"], ai_find_merc(it, web_photos.search_entity()))


def merc_job_start(body: dict) -> dict:
    it = merc_item(body.get("item"))
    if not image_search.serpapi_mercado_on() and not settings.SUPERVISOR_TOKEN and not settings.AI_MOCK:
        raise settings.ApiError(503, restore.NO_API)
    return jobs.comecar("mercado", "Pesquisando preço de mercado…", lambda _job: {"mercado": pesquisar_mercado(it["id"])}, "Não consegui pesquisar o preço agora. Tente de novo em instantes.",
                        serpapi=image_search.serpapi_mercado_on())  # pelo SerpApi, o andamento responde também com a IA desligada


def merc_overview() -> dict:
    """Os itens das categorias fixas (Eletrônicos, Utilidades e Veículos) com o preço de mercado guardado de cada um."""
    if not image_search.serpapi_mercado_on():
        requests.need_ai_on()
    d = files.read_json_ok(settings.MERC_FILE, None)
    d = d if isinstance(d, dict) else {}
    vis = enabled.visible_data(consumiveis=False)[1]
    itens, grupos = {}, {}
    for it in vis:
        if it.get("cat") in settings.MERC_CATS:
            m = d.get(it["id"])
            ok = isinstance(m, dict) and m.get("sig") == news.item_sig(it) and m.get("preco_medio")
            itens[it["id"]] = {"preco_medio": m["preco_medio"], "preco_min": m.get("preco_min"), "preco_max": m.get("preco_max"), "at": m.get("at")} if ok else None
            grupos[it["id"]] = news.news_group_key(it)
    job = next(({"id": j, "stage": v["stage"], "msg": v["msg"], "progress": v.get("progress")}
                for j, v in web_pages.web_jobs() if v.get("kind") == "merc-lote" and v["stage"] == "busy" and not v.get("cancelled")), None)
    return {"itens": itens, "grupos": grupos, "job": job}


def merc_lote_start(body: dict) -> dict:
    """Pesquisar vários: {itens: [ids]} os escolhidos, ou sem itens os das categorias fixas que ainda não têm preço."""
    if not image_search.serpapi_mercado_on():
        requests.need_ai_on()
        if not settings.SUPERVISOR_TOKEN and not settings.AI_MOCK:
            raise settings.ApiError(503, restore.NO_API)
    if ja := jobs.andando("merc-lote"):
        return ja
    vis_ids = {it["id"] for it in enabled.visible_data(consumiveis=False)[1]}
    elegiveis = [it for it in store.STORE.sorted_items() if it["id"] in vis_ids and it.get("cat") in settings.MERC_CATS]
    grupos_map = {}
    for it in elegiveis:
        grupos_map.setdefault(news.news_group_key(it), []).append(it)
    pedidos = body.get("itens")
    if pedidos is None:
        todo = []
        for ms in grupos_map.values():
            tem = next((m for m in (merc_of(x["id"]) for x in ms) if m), None)
            if not tem:
                todo.append(ms)
                continue
            copia = {k: tem[k] for k in ("produto", "preco_medio", "preco_min", "preco_max", "preco_novo", "resumo", "fontes") if k in tem}
            for x in ms:
                if not merc_of(x["id"]):
                    merc_save(x["id"], copia)
        if not todo:
            raise settings.ApiError(400, "Todos os itens já têm preço de mercado.")
    else:
        todo = jobs.escolhidos(pedidos, grupos_map.values(), lambda ms, quer: any(x["id"] in quer for x in ms))
    mudo = {"ultimo": False}  # o último ficou sem resposta (ou o SerpApi está fora do ar)

    def vivo(ms):
        return next((it for it in map(store.STORE.item, (m["id"] for m in ms)) if it and not store.STORE.is_cons(it["room"])), None)

    def fazer(ms, it):
        merc_item(it["id"])  # o SerpApi ou a IA desligados no meio param o lote: os outros itens não vão para quem ficou
        found = image_search.serpapi_find_merc(it) if image_search.serpapi_mercado_on() else ai_find_merc(it, web_photos.search_entity())
        for m in map(store.STORE.item, (m["id"] for m in ms)):
            if m and not store.STORE.is_cons(m["room"]):
                merc_save(m["id"], found)
        mudo["ultimo"] = False

    def parou(e):
        calou = "não respondeu" in e.msg or "SerpApi falhou" in e.msg
        if usage.ia_parou(e) or calou and (mudo["ultimo"] or len(todo) == 1):  # dois em seguida: não é um item, é a internet ou o serviço
            return True
        mudo["ultimo"] = calou
        return False
    return jobs.lote("merc-lote", todo, MERC_LOTE_MAX, fazer, "Pesquisando", "pesquisado", "Não consegui pesquisar agora. Tente de novo em instantes.", vivo, parou,
                     serpapi=image_search.serpapi_mercado_on())


# ---------- Consertar ou trocar? Junta o que o app já sabe do item; as contas são do repair_or_replace.py, e a
# ferramenta do CorrerIA usa a mesma resposta. O preço de um novo vem da mesma busca do Preço de mercado, e só quando a pessoa pede.
def mercado_ligado() -> bool:
    return requests.ai_enabled() or image_search.serpapi_mercado_on()


def conserto_vale(it) -> bool:
    """Um consumível não se conserta, e um imóvel não se troca."""
    return not store.STORE.is_cons(it.get("room")) and it.get("cat") != "imoveis"


def conserto_dia(it) -> str:
    """O dia da compra (AAAA-MM-DD), quando o app sabe: o que chegou, a nota lida ou o anexo lido. Senão, vazio."""
    return clean.anexo_dia(it.get("arrived")) or clean.anexo_dia(insurance.compra(it)[1])


def conserto_de(iid: str, preco=None) -> dict:
    """{usado, novo, idade, garantia, prazo, servico, gasto, palpite…}; o que o app não sabe vem None. Os preços são de uma unidade."""
    it = store.STORE.item(str(iid or ""))
    if not it:
        raise settings.ApiError(404, "Item não encontrado.")
    if not conserto_vale(it):
        raise settings.ApiError(400, "O Consertar ou trocar não vale para consumíveis nem para imóveis.")
    hoje, veiculo = news.news_today(), it.get("cat") == "veiculos"
    m = merc_of(it["id"]) if mercado_ligado() else {}
    m = m if repair_or_replace.recente(m.get("at"), hoje) else {}
    vale = enabled.item_hoje(it, gerencia.gerencia_taxas() if enabled.deprec_enabled() else {}) / family.quantos(it.get("qty"))
    dias, prazo = warranty.warranty_days(it, hoje), warranty.prazo_devolver(it, hoje)
    feitos = resolvia.resolvia_consertos(it["id"])
    pagos = [c["valor"] for c in feitos if c["valor"]]
    serv = next((c for c in feitos if c["garantia"] >= hoje.isoformat()), None)
    datas = [d for d in (clean.anexo_dia(it.get("createdAt")), clean.anexo_dia(it.get("valueAt"))) if d]
    out = {
        "usado": {"valor": m["preco_medio"], "de": "mercado", "em": m["at"][:10]} if m.get("preco_medio") else {"valor": round(vale, 2), "de": "item", "em": ""} if vale else None,
        "novo": {"valor": m["preco_novo"], "em": m["at"][:10]} if m.get("preco_novo") and not veiculo else None,
        "idade": repair_or_replace.idade(conserto_dia(it), min(datas, default=""), hoje),
        # Cartao: a do fabricante acabou, e vale a do cartão, com o bilhete
        "garantia": {"ate": warranty.garantia_ate(it), "dias": dias, **({"cartao": True} if warranty.garantia_ate(it) != it.get("warranty") and it["warranty"] < hoje.isoformat() else {})}
        if dias is not None else None,
        "prazo": {"tipo": prazo[0], "ate": prazo[1]} if prazo else None,
        "servico": {"quem": serv["nome"] or "quem consertou", "ate": serv["garantia"]} if serv else None,
        "gasto": {"valor": round(sum(pagos), 2), "vezes": len(pagos)} if pagos else None,
        "vida": repair_or_replace.dura(it.get("cat"), store.STORE.cats()),
        "pesquisar": mercado_ligado() and not veiculo and not m.get("preco_novo"),  # o botão que procura o preço de um novo
    }
    out["palpite"] = repair_or_replace.palpite(preco, out) if preco else None
    return out


def r_conserto(h, query):
    v = (query.get("preco") or [""])[0]
    try:
        preco = round(float(v), 2) if v else None
    except ValueError:
        preco = -1
    if preco is not None and not 0 < preco <= 100_000_000:
        raise settings.ApiError(400, "Escreva o preço do conserto em reais.")
    h.send_json(conserto_de((query.get("item") or [""])[0], preco))
