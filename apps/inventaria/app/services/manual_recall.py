"""O manual e o recall de um item, e o que ele usa."""
from shared import central_ai
import contextlib
import http.client
import json
import os
import threading
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

from ai import web_search
from services import spare_parts
from ai import requests_inventaria as requests, usage
from data import files, store
from helpers import text_inventaria as text
from integrations import apps as integrations_apps, economia, web_pages
from services import devices, enabled, news, news_settings
import settings
from services import jobs

# A busca com fonte (web_search.py). A chave é a do CorrerIA (a central dele, share/correria/central.json, com o Usar com o CorrerIA ligado
# aqui). O gemini.key é a chave própria de antigamente: quem a usava passa ao CorrerIA ou fica desligado (search_migrate). Daqui só saem a
# marca, o modelo e a categoria. A resposta fica 30 dias por marca e modelo em /data/busca.json, com as conferências de recall.
STALE_GEMINI_KEY = os.path.join(settings.DATA_DIR, "gemini.key")  # só para apagar a de antes
SEARCH_FILE = os.path.join(settings.DATA_DIR, "busca.json")
SEARCH_MODES = ("correria", "desligado")
RECALL_MAX = 100  # itens por mês, no máximo (a tela mostra 5, 10, 20 e 50 e o Outro)
RECALL_TICK = settings.NEWS_TICK  # de quanto em quanto tempo o app olha se está na hora de conferir
RECALL_NOTICE_DAYS = 90  # o item que já recebeu o aviso de recall das Novidades (ou daqui) não recebe outro nesse tempo
SEARCH_LOCK = threading.Lock()
NO_CORRERIA = "Ligue o Usar com o CorrerIA, aqui em Integrações."
SEARCH_WITHOUT_HUB = web_search.ENABLE_IN_CORRERIA
SEARCH_DISABLED = "A busca com fonte está desligada. Ligue em Mais › Configurações › Integrações › Manual e recall."


def hub_search() -> dict | None:
    """A central do CorrerIA oferece a busca (e o Usar com o CorrerIA está ligado aqui)?"""
    return web_search.central(settings.HUB_FILE) if integrations_apps.correria_enabled() else None


def search_reason() -> str:
    """Sem a central: o que fazer para ligar (o Usar com o CorrerIA daqui ou o Dividir com os outros apps de lá)."""
    if hub_search():
        return ""
    return NO_CORRERIA if not integrations_apps.correria_enabled() else SEARCH_WITHOUT_HUB


def search_choice() -> str:
    """A escolha (sem escolha: Pelo CorrerIA quando ele oferece; senão, Desligado)."""
    m = store.STORE.settings.get("busca")
    if m in SEARCH_MODES:
        return m
    return "correria" if hub_search() else "desligado"


def search_mode() -> str:
    """O que vale agora: correria ou desligado (sem a IA ou sem a central, desligado)."""
    m = search_choice()
    if not requests.ai_enabled() or (m == "correria" and not hub_search()):
        return "desligado"
    return m


def search_migrate():
    """Ao iniciar: a Chave própria saiu. Quem a escolheu passa ao Pelo CorrerIA, com a central; senão, Desligado; o
    /data/gemini.key é apagado. O Conferir recalls todo mês ligado (recall_mensal) vira a conferência sozinha, a cada 30
    dias às 10:00."""
    central = hub_search() is not None
    with store.STORE.lock:
        s, changed = store.STORE.settings, False
        if s.get("busca") == "propria":
            s["busca"] = "correria" if central else "desligado"
            changed = True
        if "recall_mensal" in s:
            if s.pop("recall_mensal") is True and "recall_every" not in s:
                s["recall_every"], s["recall_hora"] = 30, news_settings.NEWS_HOUR
            changed = True
        if changed:
            try:
                store.STORE.save_settings()
            except settings.ApiError:  # o disco cheio não impede o app de abrir: fica para a próxima vez
                pass
    with contextlib.suppress(OSError):
        os.unlink(STALE_GEMINI_KEY)
        settings.log.info("busca com fonte: a chave própria do Gemini foi apagada (1.186.0)")


# A IA que busca com fonte: a de pesquisar na internet, pelo CorrerIA; o pedido leva o "ia" só com a escolha. A escolhida que sai da lista
# (buscar.ia do central.json) continua escolhida, o cartão diz por quê e a busca responde 409, nunca com outra no lugar. Sem a lista (um
# CorrerIA antigo), só o Gemini, sem o "ia"; a escolha guardada fica para quando ela voltar.
def ai_search() -> str:
    """A IA da busca com fonte (correria.claude ou correria.gemini); vazia, o padrão da central. É a Para pesquisar na internet (vazia, a de
    conversar); uma do Home Assistant não busca pelo CorrerIA: aí vale o padrão da central."""
    v = store.STORE.settings.get("ai_search") or store.STORE.settings.get("ai_chat") or ""
    return v if v in web_search.AIS else ""


def ai_search_request(info: dict | None) -> tuple[str | None, str]:
    """(o "ia" que vai no pedido, a IA que busca): sem a lista buscar.ia, (None, o Gemini); com ela, a escolhida (409 quando
    ela saiu da lista) ou, sem escolha, (None, o padrão da central)."""
    item_list, esc = (info or {}).get("ia"), ai_search()
    if not item_list or not esc:
        return None, web_search.default_ai(info)
    if esc not in item_list:
        raise settings.ApiError(409, central_ai.has_left(esc))
    return esc, esc


def recall_max() -> int:
    return text.integer_of(store.STORE.settings.get("recall_max"), 1, RECALL_MAX) or 10


# O componente das Novidades, com os ajustes só dele: a cada quantos dias, o horário, o Avisar no celular e quem recebe
def recall_every() -> int:  # 0 = a conferência sozinha desligada, como as Novidades
    return text.integer_of(store.STORE.settings.get("recall_every"), 0, news_settings.EVERY_LIMIT) or 0


def recall_hour() -> str:
    return news_settings.time_of("recall_hora")


def recall_notice_text() -> bool:
    return store.STORE.settings.get("recall_aviso") is True


def recall_for() -> list[str]:
    return news_settings.people_of("recall_para")


def recall_enabled() -> bool:
    """A conferência de recall sozinha vale agora (escolhida e com a busca com fonte ligada)?"""
    return recall_every() > 0 and search_mode() != "desligado"


def search_state() -> dict:
    e = files.read_json_ok(SEARCH_FILE, {})
    return e if isinstance(e, dict) else {}


def fetch_info() -> dict:
    """Para a tela: o que vale, a escolha, se a central oferece (sem ela, o que fazer) e a conferência de recall. ias: as IAs da lista
    buscar.ia (vazia num CorrerIA antigo); ia: a que busca; ia_saiu: o porquê, quando a escolhida saiu da lista."""
    month = news.news_today().isoformat()[:7]
    info = hub_search()
    item_list, esc = (info or {}).get("ia") or [], ai_search()
    return {"modo": search_mode(), "escolha": search_choice(), "central": info is not None, "motivo": search_reason(),
            "ias": [{"id": x, "nome": central_ai.AIS[x]} for x in item_list], "ia": (esc or web_search.default_ai(info)) if item_list else "",
            "ia_saiu": central_ai.has_left(esc) if esc and item_list and esc not in item_list else "",
            "recall_every": recall_every(), "recall_hora": recall_hour(), "recall_aviso": recall_notice_text(), "recall_para": recall_for(),
            "recall_max": recall_max(), "recall_mes": int(((search_state().get("meses") or {}).get(month)) or 0)}


def search_category(it: dict) -> str:
    with store.STORE.lock:
        room = store.STORE.room(it.get("room")) or {}
        if room.get("kind") == "bens":
            return {"imoveis": "Imóvel", "veiculos": "Veículo"}.get(it.get("cat"), "Bem")
        return store.STORE.cat_map().get(it.get("cat")) or ""


def search_manual(it: dict, once_more: bool = False, now: datetime | None = None) -> dict:
    """O Manual e recall de um item: a resposta guardada (menos de 30 dias) ou uma busca nova. {em, r, fonte, cache}."""
    if search_mode() == "desligado":
        raise settings.ApiError(409, SEARCH_DISABLED)
    brand, model = web_search.cleaned(it.get("brand")), web_search.cleaned(it.get("model"))
    k = web_search.key_of(brand, model)
    if not brand or not k:
        raise settings.ApiError(400, "Escreva a marca e o modelo do item (no Editar) para buscar o manual e os recalls.")
    now = now or datetime.now()
    if not once_more:
        with SEARCH_LOCK:
            e = web_search.do_cache(search_state(), k, now)
        if e:
            return {**e, "cache": True}
    qst, instr = web_search.question(brand, model, search_category(it), requests.AI_MATERIAL_ONLY)
    info = hub_search()
    ia, who = ai_search_request(info)  # O Claude ou o Gemini (a escolhida que saiu: 409, nada vai)
    with usage.AiCall("manual", central_ai.AIS[who], qst + instr) as call:  # no Uso da IA, com o nome das caixas da IA
        try:
            raw = web_search.via_central(info, integrations_apps.CORRERIA.key(), qst, instr, ia=ia)
        except web_search.Err as e:
            call.result = "cota" if e.status == 429 else "erro"
            raise settings.ApiError(e.status, e.msg) from None
        call.answer(raw["texto"])
    r = web_search.response(raw["texto"], raw.get("dados"), raw.get("fontes"))
    with SEARCH_LOCK:
        est = search_state()
        e = web_search.stash(est, k, r, "correria", now, who)
        files.write_json_atomic(SEARCH_FILE, est)
    return {**e, "cache": False}


# ---- O que ele usa: a mesma busca com fonte acha as peças pela marca e pelo modelo. Nada fica no item sem o toque da pessoa em cada uma; a
# resposta vale 30 dias por marca e modelo, no pecas do /data/busca.json
PARTS_WITHOUT_MODEL = "Escreva a marca e o modelo do item (no Editar) para procurar o que ele usa."


def parts_item(iid) -> dict:
    """Uma cópia do item da casa; os bens e os consumíveis não têm O que ele usa."""
    if not devices.parts_on():
        raise settings.ApiError(409, "Ligue O que ele usa em Mais › Configurações › Opções.")
    with store.STORE.lock:
        it = store.STORE.item(str(iid or ""))
        if not it:
            raise settings.ApiError(404, "Este item não existe mais. Atualize a página.")
        if (store.STORE.room(it["room"]) or {}).get("kind"):
            raise settings.ApiError(400, "O que ele usa é só dos itens da casa.")
        return json.loads(json.dumps(it))


def web_destination(url: str, timeout: float = 6) -> str:
    """Para onde um endereço de passagem manda, sem abrir a página; sem resposta, ele mesmo."""
    try:
        u = urllib.parse.urlsplit(url)
        conn = web_pages._PinnedHTTPS(u.hostname, 443, web_pages._public_ip(u.hostname, 443), timeout)
        try:
            conn.request("GET", (u.path or "/") + (f"?{u.query}" if u.query else ""), headers={"User-Agent": web_pages.WEB_UA})
            return web_search._url(conn.getresponse().getheader("Location")) or url
        finally:
            conn.close()
    except (OSError, ValueError, http.client.HTTPException, web_pages.WebError):
        return url


def _open_sources(sources) -> list:
    """As páginas da pesquisa, com o endereço de cada uma no lugar do de passagem do Google (que vence)."""
    fs = spare_parts.sources_of(sources)
    passes = [f for f in fs if spare_parts.from_google(f["url"])]
    if passes:
        with ThreadPoolExecutor(max_workers=6) as ex:
            for f, url in zip(passes, ex.map(web_destination, [f["url"] for f in passes])):
                if not spare_parts.from_google(url):
                    f.update(url=url, site=web_search.site_of(url).lower())
    return fs


def search_parts(it: dict, once_more: bool = False, now: datetime | None = None) -> dict:
    """As peças da marca e do modelo de um item: a resposta guardada (menos de 30 dias) ou uma busca nova. {em, r: {achadas}, ia, cache}."""
    if search_mode() == "desligado":
        raise settings.ApiError(409, SEARCH_DISABLED)
    brand, model = web_search.cleaned(it.get("brand")), web_search.cleaned(it.get("model"))
    k = web_search.key_of(brand, model)
    if not brand or not k:
        raise settings.ApiError(400, PARTS_WITHOUT_MODEL)
    now = now or datetime.now()
    if not once_more:
        with SEARCH_LOCK:
            e = web_search.do_cache(search_state().get("pecas") or {}, k, now)
        if e:
            return {**e, "cache": True}
    qst, instr = spare_parts.question(brand, model, search_category(it), requests.AI_MATERIAL_ONLY)
    info = hub_search()
    ia, who = ai_search_request(info)
    with usage.AiCall("pecas", central_ai.AIS[who], qst + instr) as call:
        try:
            raw = web_search.via_central(info, integrations_apps.CORRERIA.key(), qst, instr, ia=ia)
        except web_search.Err as e:
            call.result = "cota" if e.status == 429 else "erro"
            raise settings.ApiError(e.status, e.msg) from None
        call.answer(raw["texto"])
    r = {"achadas": spare_parts.found(raw["texto"], raw.get("dados"), _open_sources(raw.get("fontes")))}
    with SEARCH_LOCK:
        est = search_state()
        if not isinstance(est.get("pecas"), dict):
            est["pecas"] = {}
        e = web_search.stash(est["pecas"], k, r, "correria", now, who)
        files.write_json_atomic(SEARCH_FILE, est)
    return {**e, "cache": False}


def found_part(it: dict, pid) -> dict:
    """Uma das que a busca deste item trouxe (com a página), para guardar."""
    with SEARCH_LOCK:
        e = ((search_state().get("pecas") or {}).get("cache") or {}).get(web_search.key_of(it.get("brand"), it.get("model")) or "-") or {}
    p = next((p for p in (e.get("r") or {}).get("achadas") or [] if p.get("id") == str(pid)), None)
    if not p:
        raise settings.ApiError(400, "Esta peça não veio da pesquisa deste item. Procure de novo.")
    return {k: v for k, v in p.items() if k != "id"}


def store_part(iid, body: dict, user) -> dict:
    """Guarda uma peça no item: a da pesquisa (achada) ou a escrita ({nome, codigo, cada}); com id, corrige a que está lá. {item, rev, peca}."""
    if not isinstance(body, dict):
        raise settings.ApiError(400, "Pedido inválido.")
    with store.STORE.lock:
        it = parts_item(iid)
        try:
            new_one = found_part(it, body["achada"]) if body.get("achada") else spare_parts.writing(body)
            item_list, spare_part = spare_parts.by(it.get("pecas"), new_one, str(body.get("id") or ""), news.news_today().isoformat())
        except spare_parts.Err as e:
            raise settings.ApiError(400, str(e)) from None
        item = store.STORE.update_item(it["id"], {"pecas": item_list}, user)
        return {"item": item, "rev": store.STORE.data["rev"], "peca": spare_part}


def remove_part(iid, pid, user) -> dict:
    with store.STORE.lock:
        it = parts_item(iid)
        stays = [p for p in it.get("pecas") or [] if p["id"] != pid]
        if len(stays) == len(it.get("pecas") or []):
            raise settings.ApiError(404, "Esta peça não está mais no item. Atualize a página.")
        return {"item": store.STORE.update_item(it["id"], {"pecas": stays}, user), "rev": store.STORE.data["rev"]}


def part_on_list(iid, pid, by: bool) -> str:
    """Põe a peça na lista de compras do EconomIA, ou tira; a frase de lá."""
    it = economia.economia_consumable(f"peca:{iid}:{pid}")
    c = economia.economia_purchases(economia.economia_request("POST", "", {"nome": it["name"], "acao": "lista" if by else "tirar_lista"}))
    economia.list_remember(it, c["na_lista"])
    return c["texto"] or f"{it['name']} {'está na' if by else 'saiu da'} lista de compras."


def search_item(iid) -> dict:
    with store.STORE.lock:
        it = store.STORE.item(str(iid or ""))
        if not it:
            raise settings.ApiError(404, "Este item não existe mais. Atualize a página.")
        if store.STORE.is_cons(it["room"]):
            raise settings.ApiError(400, "O Manual e recall é dos itens da casa e dos bens.")
        return json.loads(json.dumps(it))


# Pesquisas da IA › Recalls e Manuais: os itens da casa e os bens com marca e modelo, um por marca e modelo. A mesma busca acha o manual e o
# recall: as duas abas mostram a mesma lista, o mesmo lote (manual-lote) e o mesmo Limpar. Limpar e Apagar tiram só as respostas guardadas
# (o cache do busca.json): o link guardado na ficha e os recalls já avisados ficam.
MAN_BATCH_MAX = 200


def manual_groups() -> dict:
    """{marca e modelo: [itens]} dos itens da casa e dos bens que aparecem, com marca e modelo (cópias)."""
    with store.STORE.lock:
        vis = [it for it in enabled.visible_data(consumables=False)[1] if not store.STORE.is_cons(it.get("room"))]
        vis = json.loads(json.dumps(vis))
    groups = {}
    for it in vis:
        brand, model = web_search.cleaned(it.get("brand")), web_search.cleaned(it.get("model"))
        k = web_search.key_of(brand, model) if brand else ""
        if k:
            groups.setdefault(k, []).append(it)
    return groups


def manual_overview(now: datetime | None = None) -> dict:
    """{itens: {id: {em, ia, manual, recall} ou None (sem resposta guardada)}, grupos: {id: marca e modelo}, job}."""
    if search_mode() == "desligado":
        raise settings.ApiError(409, SEARCH_DISABLED)
    now = now or datetime.now()
    with SEARCH_LOCK:
        est = search_state()
    items, groups = {}, {}
    for k, ms in manual_groups().items():
        e = web_search.do_cache(est, k, now)
        r = (e or {}).get("r") or {}
        for it in ms:
            items[it["id"]] = {"em": e.get("em"), "ia": e.get("ia") or "", "manual": r.get("manual"), "recall": r.get("recall") or {},
                               "limpo": e.get("limpo") or []} if e else None  # limpo: a parte apagada pelo Limpar da aba
            groups[it["id"]] = k
    job = next(({"id": j, "stage": v["stage"], "msg": v["msg"], "progress": v.get("progress")}
                for j, v in web_pages.web_jobs() if v.get("kind") == "manual-lote" and v["stage"] == "busy" and not v.get("cancelled")), None)
    return {"itens": items, "grupos": groups, "job": job}


def manual_batch_start(body: dict, now: datetime | None = None) -> dict:
    """Buscar vários: {itens: [ids]} os escolhidos, ou sem itens os que faltam (sem resposta guardada da marca e do modelo)."""
    if search_mode() == "desligado":
        raise settings.ApiError(409, SEARCH_DISABLED)
    if already := jobs.walking("manual-lote"):
        return already
    groups = manual_groups()
    request_list = body.get("itens")
    if request_list is None:
        with SEARCH_LOCK:
            est = search_state()
        now = now or datetime.now()
        todo = [ms for k, ms in groups.items() if web_search.missing(est, k, now)]  # Também o que um Limpar apagou
        if not todo:
            raise settings.ApiError(400, "Todos os itens com marca e modelo já foram buscados." if groups else
                           "Nenhum item com marca e modelo. Escreva os dois no Editar do item.")
    else:
        todo = jobs.chosen(request_list, groups.values(), lambda ms, wants: any(x["id"] in wants for x in ms))

    def alive(ms):
        with store.STORE.lock:
            it = next((it for it in map(store.STORE.item, (m["id"] for m in ms)) if it and not store.STORE.is_cons(it["room"])), None)
            return json.loads(json.dumps(it)) if it else None
    return jobs.batch("manual-lote", todo, MAN_BATCH_MAX, lambda _ms, it: search_manual(it, once_more=True), "Buscando", "buscado", "Não consegui buscar agora. Tente de novo em instantes.", alive)


def manual_delete(iid) -> dict:
    """Apaga a resposta guardada da marca e do modelo de um item (vale para os iguais); o link guardado na ficha fica."""
    it = search_item(iid)
    k = web_search.key_of(web_search.cleaned(it.get("brand")), web_search.cleaned(it.get("model")))
    with SEARCH_LOCK:
        est = search_state()
        if k and k in (est.get("cache") or {}):
            del est["cache"][k]
            files.write_json_atomic(SEARCH_FILE, est)
    return {}


def manual_clear(so: str = "") -> dict:
    """Apaga as respostas guardadas e para o lote. Os recalls já vistos e avisados ficam: nenhum aviso volta. So ("manual" ou "recall") apaga só essa
    parte de cada resposta (busca.limpar_parte); o item volta para os que faltam."""
    for jid, job in web_pages.web_jobs():
        if job.get("kind") == "manual-lote":
            job.update(cancelled=True, cleared=True)
            web_pages.WEB_JOBS.pop(jid, None)
    with SEARCH_LOCK:
        est = search_state()
        if est.get("cache"):
            if so:
                for e in est["cache"].values():
                    web_search.clean_part(e, so)
            else:
                est["cache"] = {}
            files.write_json_atomic(SEARCH_FILE, est)
    return {}
