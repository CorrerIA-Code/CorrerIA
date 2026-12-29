"""Os recursos de um equipamento."""
import re
import threading

from ai import requests_inventaria as requests, web_photos
from data import files, restore, store
from helpers import dates, text_inventaria as text
from integrations import web_pages
from services import news
import settings
from services import jobs
from ai import web_answer

# ---------- Recursos: a IA diz o que um equipamento tem (funções, conexões, modos), para quem usa no dia a dia.
# Só em Eletrônicos, Utilidades e Veículos, só com a IA ligada; o resultado fica guardado até o item mudar (nome ou detalhes).
REC_MAX = 12
REC_LOCK = threading.Lock()
MOCK_REC = {"produto": "Produto de exemplo", "recursos": [
    {"nome": "Wi-Fi", "detalhe": "Liga na rede de casa e aceita comandos pelo aplicativo do fabricante."},
    {"nome": "Modo econômico", "detalhe": "Gasta menos energia quando não precisa da potência toda."},
    {"nome": "Timer", "detalhe": "Programa a hora de ligar e desligar."}], "fonte": "https://www.exemplo.com.br/manual"}


def rec_prompt(name: str, details: str) -> str:
    links = re.findall(r"https?://[^\s<>\"']+", details or "")
    return "\n".join(filter(None, [
        "Você ajuda a usar os equipamentos e os veículos de uma casa no Brasil.",
        f"Produto: {name}",
        f"Detalhes: {details}" if details else "",
        f"Hoje é {news.news_today().isoformat()}.",
        "",
        # Pela busca na web, como as novidades (de memória, a IA trazia o que lembrava, às vezes de outro modelo)
        "Use a busca na web agora: a página do fabricante, o manual ou a ficha técnica deste modelo"
        + (f" (comece por {', '.join(links[:2])})" if links else "") + ", como estão hoje. Não use o que você lembra de antes.",
        (f"Liste os recursos que este modelo tem e que a pessoa pode usar no dia a dia (funções, modos, conexões, ajustes, "
        f"atalhos, o que ele faz sozinho), do mais útil para o menos: no máximo {REC_MAX}, cada um com um nome curto e uma "
        "frase em português que diz para que serve ou como usar."),
        ("Não invente: só o que este modelo tem. Sem saber o modelo exato, liste os recursos comuns dessa linha e diga isso no "
        "primeiro detalhe."),
        "Responda somente com um objeto JSON, sem texto antes ou depois:",
        ('{"produto": "nome do produto que você identificou", "recursos": [{"nome": "nome curto", "detalhe": "uma frase"}], '
        '"fonte": "endereço da página usada"}'),
        'Se não conseguir usar a busca na web, responda apenas {"erro": "sem_busca"}.',
    ]))


def rec_clean(data) -> dict:
    if not isinstance(data, dict):
        data = {}
    raw = data.get("recursos") or data.get("features") or []
    out, seen = [], set()
    for r in raw if isinstance(raw, list) else []:
        if isinstance(r, str):
            r = {"nome": r}
        if not isinstance(r, dict):
            continue
        nome = " ".join(str(r.get("nome") or r.get("name") or "").split())[:60]
        if not nome or text.fold(nome) in seen:
            continue
        seen.add(text.fold(nome))
        out.append({"nome": nome, "detalhe": " ".join(str(r.get("detalhe") or r.get("detail") or "").split())[:240]})
    fonte = web_pages._fix_url(data.get("fonte") or data.get("source") or "")
    return {"produto": " ".join(str(data.get("produto") or "").split())[:200], "recursos": out[:REC_MAX],
            "fonte": fonte or "", "site": web_pages.site_of(fonte) if fonte else ""}


def ai_find_rec(name: str, details: str, entity: str) -> dict:
    found = rec_clean(web_answer.pesquisar("recursos", "recursos", rec_prompt(name, details), entity, MOCK_REC))
    if not found["recursos"]:
        raise settings.ApiError(502, "A IA não achou os recursos deste item. Ponha a marca e o modelo no nome ou nos detalhes e tente de novo.")
    return found


def rec_read() -> dict:
    d = files.read_json_ok(settings.REC_FILE, None)
    return d if isinstance(d, dict) else {}


def rec_of(iid: str) -> dict:
    """Os recursos guardados de um item (vazio quando o item mudou depois)."""
    it = store.STORE.item(iid)
    r = rec_read().get(iid)
    if not it or not isinstance(r, dict) or r.get("sig") != news.item_sig(it):
        return {}
    return {"recursos": r.get("recursos") or [], "fonte": r.get("fonte") or "", "site": r.get("site") or "", "at": r.get("at")}


def ainda_guarda(iid: str) -> bool:
    """O item está no inventário ou nos Apagados (o Trazer de volta traz também os recursos, o parecer e o preço)."""
    return bool(store.STORE.item(iid)) or store.STORE.apagados.tem(iid)


def rec_save(iid: str, found: dict):
    with REC_LOCK:
        d = rec_read()
        it = store.STORE.item(iid)
        d = {k: v for k, v in d.items() if ainda_guarda(k)}  # itens que saíram do inventário saem daqui também
        d[iid] = {"at": dates.now_iso(), "sig": news.item_sig(it) if it else "", **found}
        files.write_json_atomic(settings.REC_FILE, d)


def rec_dismiss(iid: str) -> dict:
    """Apagar os recursos de um equipamento (e dos outros cômodos com o mesmo, que os copiariam de volta)."""
    requests.need_ai_on()
    if not store.STORE.item(iid):
        raise settings.ApiError(404, "Item não encontrado.")
    ids = set(news.news_group_ids(iid))
    with REC_LOCK:
        d = rec_read()
        if any(k in d for k in ids):
            files.write_json_atomic(settings.REC_FILE, {k: v for k, v in d.items() if k not in ids})
    return {}


def rec_clear() -> dict:
    """Apaga os recursos de todos os
    eletrônicos e para as buscas de recursos em andamento (as que acharem depois não gravam)."""
    requests.need_ai_on()
    for jid, job in web_pages.web_jobs():
        if job.get("kind") == "recursos" or (job.get("kind") == "lote" and job.get("so") == "recursos"):
            job.update(cancelled=True, cleared=True)
            web_pages.WEB_JOBS.pop(jid, None)
    with REC_LOCK:
        files.write_json_atomic(settings.REC_FILE, {})
    return {}


def rec_job_start(body: dict) -> dict:
    requests.need_ai_on()
    it = store.STORE.item(str(body.get("item") or ""))
    if not it:
        raise settings.ApiError(404, "Item não encontrado.")
    if it.get("cat") not in settings.REC_CATS:
        raise settings.ApiError(400, "Os recursos são dos eletrônicos, das utilidades e dos veículos.")
    if not settings.SUPERVISOR_TOKEN and not settings.AI_MOCK:
        raise settings.ApiError(503, restore.NO_API)
    details, entity = " ".join(str(it.get("details") or "").split())[:300], web_photos.search_entity()

    def fazer(job):
        found = ai_find_rec(it["name"], details, entity)
        if not job.get("cancelled"):
            rec_save(it["id"], found)
        return {"rec": {**found, "at": dates.now_iso()}}
    return jobs.comecar("recursos", "Procurando os recursos…", fazer, "Não consegui ver os recursos agora. Tente de novo em instantes.")


# ---------- Novidades › Eletrônicos: os recursos de todos os eletrônicos. Conferir novidades › Só eletrônicos (na conferência das
# novidades) busca os que ainda não têm (ou que mudaram depois); o mesmo equipamento em vários cômodos é uma busca só, guardada em todos.
REC_LOTE_CAT = "eletronicos"


def rec_overview() -> dict:
    """Os eletrônicos e os recursos guardados de cada um ({id: {n, at}}), e o grupo de cada um."""
    requests.need_ai_on()
    itens = {}
    for it in store.STORE.data["items"]:
        if it.get("cat") == REC_LOTE_CAT:
            r = rec_of(it["id"])
            itens[it["id"]] = {"n": len(r.get("recursos") or []), "at": r.get("at")} if r else None
    job = next(({"id": j, "stage": v["stage"], "msg": v["msg"], "progress": v.get("progress"), "so": v.get("so") or ""}
                for j, v in web_pages.web_jobs() if v.get("kind") == "lote" and v["stage"] == "busy" and not v.get("cancelled")), None)
    return {"itens": itens, "grupos": {i: news.news_group_key(store.STORE.item(i)) for i in itens}, "job": job}


def rec_pending() -> list[list[dict]]:
    """Os eletrônicos que ainda não têm os recursos, por grupo (o mesmo equipamento em vários cômodos é uma busca só). Um
    grupo em que algum já tem: os outros ganham os mesmos, sem perguntar à IA de novo."""
    groups = {}
    for it in store.STORE.sorted_items():
        if it.get("cat") == REC_LOTE_CAT:
            groups.setdefault(news.news_group_key(it), []).append(it)
    todo = []
    for ms in groups.values():
        tem = next((r for r in (rec_of(m["id"]) for m in ms) if r), None)
        if not tem:
            todo.append(ms)
            continue
        for m in ms:
            if not rec_of(m["id"]):
                rec_save(m["id"], {k: tem[k] for k in ("recursos", "fonte", "site")})
    return todo


def rec_escolhidos(ids) -> list[list[dict]]:
    """Os eletrônicos escolhidos, por grupo
    (o mesmo equipamento em vários cômodos é uma busca só, e o grupo inteiro recebe o resultado); também os que já têm os
    recursos, que são buscados de novo."""
    ids = set(ids)
    itens = [it for it in store.STORE.sorted_items() if it.get("cat") == REC_LOTE_CAT]
    chaves = {news.news_group_key(it) for it in itens if it["id"] in ids}
    groups = {}
    for it in itens:
        if news.news_group_key(it) in chaves:
            groups.setdefault(news.news_group_key(it), []).append(it)
    return list(groups.values())
