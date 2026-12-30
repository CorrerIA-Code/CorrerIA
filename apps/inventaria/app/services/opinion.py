"""Avaliar um consumível com IA."""
import threading

from ai import requests_inventaria as requests, web_photos
from data import clean, files, restore, store
from helpers import dates
from integrations import web_pages
from services import enabled, features, news
import settings
from services import jobs
from ai import web_answer

# ---------- Avaliar com IA: na ficha de um consumível, a IA pesquisa na web as avaliações e diz se vale a pena (a nota, os pontos fortes e fracos,
# como render mais, outras opções e o preço de hoje). Só com a IA ligada; o parecer fica guardado até o item mudar (nome ou detalhes), como os
# Recursos.
PAR_LOCK = threading.Lock()
MOCK_PAR = {"produto": "Produto de exemplo", "nota": 4, "resumo": "Bem avaliado pelos compradores; rende bem e o preço é justo.",
            "fortes": ["Rende bastante", "Fácil de achar"], "fracos": ["A embalagem vaza se ficar deitada"],
            "dicas": ["Guarde em pé, longe do sol."], "alternativas": [{"nome": "Outra marca de exemplo", "porque": "Mais barata, rende um pouco menos."}],
            "preco": "R$ 20 a R$ 30", "fontes": [{"url": "https://www.exemplo.com.br/avaliacoes", "titulo": "Avaliações"}]}


def par_prompt(it: dict) -> str:
    details = " ".join(str(it.get("details") or "").split())[:400]
    cat = store.STORE.cons_cat_map().get(it.get("cat")) or ""
    return "\n".join(filter(None, [
        "Você avalia produtos de uso diário (consumíveis: o que se gasta e se compra de novo) para uma casa no Brasil.",
        f"Produto: {it.get('name') or ''}",
        f"Detalhes: {details}" if details else "",
        f"Categoria: {cat}" if cat and cat != "Outros" else "",
        f"Hoje é {news.news_today().isoformat()}.",
        "",
        ("Use a busca na web agora: as avaliações de quem comprou (Mercado Livre, Amazon, Magazine Luiza, Reclame Aqui), testes e "
        "comparativos e a página do fabricante deste produto, como estão hoje. Não use só o que você lembra."),
        "Dê um parecer honesto, em português do Brasil, para quem vai comprar de novo:",
        '- "nota": de 1 a 5, a qualidade pelo que os compradores e os testes dizem (pode ter meio ponto).',
        '- "resumo": 2 ou 3 frases: vale a pena? Para quem é bom e para quem não é.',
        '- "fortes" e "fracos": até 4 cada, frases curtas.',
        '- "dicas": até 3, como usar, guardar ou render mais.',
        '- "alternativas": até 3 produtos parecidos à venda no Brasil, cada um com "nome" e "porque" (uma frase: melhor, mais barato…).',
        # As marcas e os produtos odiados nunca entram
        ("Nunca sugira nas alternativas: " + "; ".join(clean.disliked_txt(o) for o in store.STORE.disliked()) + ".") if store.STORE.disliked() else "",
        '- "preco": a faixa de preço de hoje no Brasil (ex.: "R$ 20 a R$ 35").',
        '- "fontes": até 4 páginas usadas, cada uma com "url" e "titulo".',
        "Sem saber o produto exato, avalie a linha mais comum dele e diga isso no resumo. Não invente notas, preços nem páginas.",
        "Responda somente com um objeto JSON, sem texto antes ou depois:",
        ('{"produto": "o produto que você avaliou", "nota": 0, "resumo": "", "fortes": [], "fracos": [], "dicas": [], '
        '"alternativas": [{"nome": "", "porque": ""}], "preco": "", "fontes": [{"url": "", "titulo": ""}]}'),
        'Se não conseguir usar a busca na web, responda apenas {"erro": "sem_busca"}.',
    ]))


def par_clean(data) -> dict:
    if not isinstance(data, dict):
        data = {}
    row = lambda v, n: " ".join(str(v or "").split())[:n]  # noqa: E731
    item_list = lambda v, n, m: [x for x in (row(s, m) for s in (v if isinstance(v, list) else [])) if x][:n]  # noqa: E731
    try:
        note = round(float(str(data.get("nota")).replace(",", ".")) * 2) / 2
        note = note if 1 <= note <= 5 else None
    except (TypeError, ValueError):
        note = None
    alts = []
    for a in data.get("alternativas") if isinstance(data.get("alternativas"), list) else []:
        a = {"nome": a} if isinstance(a, str) else a
        if isinstance(a, dict) and row(a.get("nome"), 120) and not clean.disliked_at(a.get("nome")):  # Um odiado, nunca
            alts.append({"nome": row(a.get("nome"), 120), "porque": row(a.get("porque") or a.get("motivo"), 200)})
    sources = []
    for f in data.get("fontes") if isinstance(data.get("fontes"), list) else []:
        u = web_pages._fix_url(f.get("url") if isinstance(f, dict) else f)
        if u and u not in [x["url"] for x in sources]:
            sources.append({"url": u, "site": web_pages.site_of(u), "titulo": row(f.get("titulo") if isinstance(f, dict) else "", 120)})
    return {"produto": row(data.get("produto"), 200), "nota": note, "resumo": str(data.get("resumo") or "").strip()[:700],
            "fortes": item_list(data.get("fortes") or data.get("pontos_fortes"), 4, 200), "fracos": item_list(data.get("fracos") or data.get("pontos_fracos"), 4, 200),
            "dicas": item_list(data.get("dicas"), 3, 220), "alternativas": alts[:3], "preco": row(data.get("preco"), 80), "fontes": sources[:4]}


def ai_find_pair(it: dict, entity: str) -> dict:
    found = par_clean(web_answer.do_research("parecer", "avaliar", par_prompt(it), entity, MOCK_PAR))
    if not found["resumo"] and not found["fortes"] and not found["fracos"]:
        raise settings.ApiError(502, "A IA não achou avaliações deste produto. Ponha a marca no nome ou nos detalhes e tente de novo.")
    return found


def par_of(iid: str) -> dict:
    """O parecer guardado de um item (vazio quando o item mudou depois)."""
    it = store.STORE.item(iid)
    d = files.read_json_ok(settings.PAR_FILE, None)
    p = d.get(iid) if isinstance(d, dict) else None
    if not it or not isinstance(p, dict) or p.get("sig") != news.item_sig(it):
        return {}
    return {k: v for k, v in p.items() if k != "sig"}


def par_save(iid: str, found: dict) -> dict:
    with PAR_LOCK:
        d = files.read_json_ok(settings.PAR_FILE, None)
        d = {k: v for k, v in (d if isinstance(d, dict) else {}).items() if features.still_stores(k)}  # os que saíram do inventário saem daqui
        it = store.STORE.item(iid)
        d[iid] = {"at": dates.now_iso(), "sig": news.item_sig(it) if it else "", **found}
        files.write_json_atomic(settings.PAR_FILE, d)
        return {k: v for k, v in d[iid].items() if k != "sig"}


def par_dismiss(iid: str) -> dict:
    """Apagar o parecer de um consumível."""
    it = par_item(iid)
    with PAR_LOCK:
        d = files.read_json_ok(settings.PAR_FILE, None)
        if isinstance(d, dict) and it["id"] in d:
            d.pop(it["id"])
            files.write_json_atomic(settings.PAR_FILE, d)
    return {}


def par_clear() -> dict:
    """Apaga os pareceres de todos os consumíveis e para as avaliações em andamento."""
    requests.need_ai_on()
    for jid, job in web_pages.web_jobs():
        if job.get("kind") in ("parecer", "par-lote"):
            job.update(cancelled=True, cleared=True)
            web_pages.WEB_JOBS.pop(jid, None)
    with PAR_LOCK:
        files.write_json_atomic(settings.PAR_FILE, {})
    return {}


def par_item(iid: str) -> dict:
    requests.need_ai_on()
    it = store.STORE.item(str(iid or ""))
    if not it:
        raise settings.ApiError(404, "Item não encontrado.")
    if not store.STORE.is_cons(it["room"]):
        raise settings.ApiError(400, "O Avaliar com IA é dos consumíveis.")
    return it


def rate(iid: str) -> dict:
    """O parecer novo de um consumível, guardado (o CorrerIA espera; a tela usa o par_job_start)."""
    it = par_item(iid)
    if not settings.SUPERVISOR_TOKEN and not settings.AI_MOCK:
        raise settings.ApiError(503, restore.NO_API)
    return par_save(it["id"], ai_find_pair(it, web_photos.search_entity()))


def par_job_start(body: dict) -> dict:
    it = par_item(body.get("item"))
    if not settings.SUPERVISOR_TOKEN and not settings.AI_MOCK:
        raise settings.ApiError(503, restore.NO_API)
    return jobs.start("parecer", "Avaliando…", lambda _job: {"parecer": rate(it["id"])}, "Não consegui avaliar agora. Tente de novo em instantes.")


# ---------- Pesquisas da IA › Consumíveis: o parecer de cada consumível e Avaliar consumíveis, vários de uma vez
# (os que ainda não têm, ou os escolhidos), um por um, com o andamento e o Parar (o que já foi avaliado fica guardado).
PAR_BATCH_MAX = 200


def need_cons_on():
    if not enabled.consumables_enabled():
        raise settings.ApiError(409, "Ligue Usar consumíveis em Mais › Configurações › Opções.")


def par_overview() -> dict:
    """Os consumíveis e o parecer guardado de cada um ({id: {nota, at} ou None}) e a avaliação de vários em andamento."""
    requests.need_ai_on()
    need_cons_on()
    d = files.read_json_ok(settings.PAR_FILE, None)
    d = d if isinstance(d, dict) else {}
    items = {}
    for it in store.STORE.data["items"]:
        if store.STORE.is_cons(it["room"]):
            p = d.get(it["id"])
            ok = isinstance(p, dict) and p.get("sig") == news.item_sig(it) and (p.get("resumo") or p.get("fortes"))
            items[it["id"]] = {"nota": p.get("nota"), "at": p.get("at")} if ok else None
            if ok and it.get("archived"):  # O parecer de um arquivado fica, para quando ele voltar
                items[it["id"]]["arquivado"] = True
    job = next(({"id": j, "stage": v["stage"], "msg": v["msg"], "progress": v.get("progress")}
                for j, v in web_pages.web_jobs() if v.get("kind") == "par-lote" and v["stage"] == "busy" and not v.get("cancelled")), None)
    return {"itens": items, "job": job}


def par_batch_start(body: dict) -> dict:
    """Avaliar vários: {itens: [ids]} os escolhidos, ou sem itens os que ainda não têm parecer (ou mudaram depois)."""
    requests.need_ai_on()
    need_cons_on()
    if not settings.SUPERVISOR_TOKEN and not settings.AI_MOCK:
        raise settings.ApiError(503, restore.NO_API)
    if already := jobs.walking("par-lote"):
        return already
    cons = [it for it in store.STORE.sorted_items() if store.STORE.is_cons(it["room"])]
    request_list = body.get("itens")
    if request_list is None:
        ids = [it["id"] for it in cons if not par_of(it["id"]) and not it.get("archived")]  # Os arquivados, não
        if not ids:
            raise settings.ApiError(400, "Todos os consumíveis já têm parecer.")
    else:
        ids = [it["id"] for it in jobs.chosen(request_list, cons, lambda it, wants: it["id"] in wants, "os consumíveis", "um consumível")]

    def alive(iid):
        it = store.STORE.item(iid)
        return it if it and store.STORE.is_cons(it["room"]) else None
    return jobs.batch("par-lote", ids, PAR_BATCH_MAX, lambda iid, _it: rate(iid), "Avaliando", "avaliado", "Não consegui avaliar agora. Tente de novo em instantes.", alive)


