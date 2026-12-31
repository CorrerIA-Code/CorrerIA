"""O EconomIA: as compras de um item e a lista de compras."""
import json
import re
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

from services import merge_rules
from data import clean, files, store
from helpers import dates, text_inventaria as text
from integrations import apps as integrations_apps, gerencia, memoria
from services import devices, enabled, news
import settings
from shared.app_link import read_link
from shared.text_sizes import NAME

# As compras no EconomIA: na ficha de um consumível, o que ele sabe dele (se está na lista de compras, as últimas compras e a Reposição) e
# os botões Pôr na lista e Repor. O EconomIA grava share/economia/integracao.json (url, ip_url, chave, compras) só com Consumíveis do
# InventarIA ligado lá, e responde pelo nome. Daqui só vai o nome (e, no Repor, a duração); nada fica guardado.

def economia_info() -> dict | None:
    info = read_link(settings.ECONOMIA_FILE, "compras")
    # O EconomIA diz de quais apps aceita compras (compras_de); o que não diz só grava o arquivo com a chave dos consumíveis ligada
    src = info.get("compras_de") if info else None
    if src is not None and not (isinstance(src, list) and "InventarIA" in src):
        return None
    return info


def economia_on() -> bool:
    return store.STORE.settings.get("consumiveis") is True and economia_info() is not None


def list_on() -> bool:
    """A lista de compras do EconomIA recebe daqui. Para as peças dos itens, também com Usar consumíveis desligado."""
    return economia_info() is not None


def economia_invoice_on() -> bool:
    """O EconomIA recebe a nota fiscal para marcar a lista de compras (r_nfce_list)."""
    return economia_on() and (economia_info() or {}).get("nota") is True


# O que depende de outro app que não está compartilhando diz por quê, em vez de sumir calado: no cartão GerencIA das Integrações, no Vendido
# e na ficha de um consumível; as ferramentas e as rotas dizem o mesmo.
GERENCIA_UNDO = "/api/integracao/desfazer"
GERENCIA_WITHOUT_DEPRECIATION = "O GerencIA não está compartilhando a depreciação: ligue Somar os bens no GerencIA."
ECONOMIA_NOT_SHARED = "O EconomIA não está compartilhando: ligue em EconomIA › Opções › Reposição › Consumíveis do InventarIA."
MEMORIA_DOES_NOT_SHARE = "O MemorIA não está compartilhando: ligue em MemorIA › Integrações › InventarIA › Equipamentos do InventarIA."  # O cartão MemorIA diz por quê, como o do GerencIA


def reasons() -> dict:
    """{valor_hoje, receber, compras, memoria}: só os que faltam, cada um com o porquê."""
    out = {}
    if gerencia.gerencia_rates() is None:
        out["valor_hoje"] = GERENCIA_WITHOUT_DEPRECIATION if gerencia.gerencia_receives() else settings.GERENCIA_NOT_SHARED
    if gerencia.gerencia_receives() is None:
        out["receber"] = settings.GERENCIA_NOT_SHARED
    if enabled.consumables_enabled() and economia_info() is None:
        out["compras"] = ECONOMIA_NOT_SHARED
    if memoria.memoria_info() is None:
        out["memoria"] = MEMORIA_DOES_NOT_SHARE
    return out


def economia_request(method: str, query: str = "", body: dict | None = None, due_date: float = 8) -> dict:
    info = economia_info()
    if not info:
        raise settings.ApiError(409, ECONOMIA_NOT_SHARED)
    no_proxy = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    last = "O EconomIA não respondeu."
    for base in (info.get("url"), info.get("ip_url")):
        if not base:
            continue
        req = urllib.request.Request(str(base).rstrip("/") + info["compras"] + query, method=method,
                                     data=json.dumps(body).encode() if body is not None else None,
                                     headers={"Authorization": "Bearer " + str(info["chave"]), "Content-Type": "application/json", "X-App": "InventarIA"})
        try:
            with no_proxy.open(req, timeout=due_date) as r:
                out = json.loads(r.read(200_000))
            if isinstance(out, dict):
                return out
        except urllib.error.HTTPError as e:
            try:
                error = str((json.loads(e.read(20_000)) or {}).get("erro") or "")
            except (ValueError, AttributeError, OSError):
                error = ""
            if e.code == 400 and error:
                raise settings.ApiError(400, error[:300]) from None
            if e.code == 401:
                raise settings.ApiError(409, "O EconomIA recusou. Lá, ligue Mais › Configurações › Opções › Reposição › Consumíveis do InventarIA.") from None
            last = "O EconomIA não aceitou o pedido. Atualize o EconomIA."
        except (OSError, ValueError):
            continue
    raise settings.ApiError(502, last)


def economia_purchases(out: dict) -> dict:
    """Só o que a tela usa, limpo (o que vem de outro app não vai direto para a página)."""
    rep = out.get("reposicao") if isinstance(out.get("reposicao"), dict) else None
    day = lambda v: v if isinstance(v, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", v) else ""  # noqa: E731
    return {"na_lista": out.get("na_lista") is True, "vezes": out.get("vezes") if isinstance(out.get("vezes"), int) and not isinstance(out.get("vezes"), bool) else 0,
            "ultima": day(out.get("ultima")), "compras": [day(c) for c in (out.get("compras") or [])[:5] if day(c)],
            "reposicao": {"texto": str(rep.get("texto") or "")[:60], "proxima": day(rep.get("proxima")), "na_hora": rep.get("na_hora") is True} if rep else None,
            # o item de lá que casou pelo nome parecido, e as listas prontas, para o Pôr na lista perguntar
            "item": " ".join(str(out.get("item") or "").split())[:200],
            "listas": [" ".join(x.split())[:60] for x in (out.get("listas") if isinstance(out.get("listas"), list) else [])[:20] if isinstance(x, str) and x.strip()],
            # a lista padrão, onde o primeiro toque do Pôr na lista já põe
            "lista_padrao": " ".join(str(out.get("lista_padrao") or "").split())[:60] if isinstance(out.get("lista_padrao"), str) else "",
            "texto": str(out.get("texto") or "")[:300]}


def economia_consumable(iid: str) -> dict:
    """O que se põe na lista de compras: um consumível ou a pilha de um aparelho ({id: "pilha:cr2032", name: "Pilha CR2032"})
     ou uma peça de um item ({id: "peca:coz-001:1a2b3c4d", name: "Filtro de água F123"})."""
    if iid.startswith("peca:"):
        spare_part = next((p for p in devices.parts_to_buy() if p["id"] == iid), None)
        if not spare_part or not list_on():
            raise settings.ApiError(404, "Esta peça não está mais no item. Atualize a página.")
        return spare_part
    battery = next((p for p in devices.batteries_to_buy() if p["id"] == iid), None) if iid.startswith("pilha:") else None
    if battery and economia_on():
        return battery
    it = store.STORE.item(iid)
    if not it or not store.STORE.is_cons(it.get("room")) or not economia_on():
        raise settings.ApiError(404, "Consumível não encontrado.")
    return it


# Quem, dos que acabaram ou acabam logo, já está na lista de compras do EconomIA. A pergunta vai fora da trava do Store, com prazo curto, e
# a resposta vale LIST_VALID_FOR segundos; o Pôr na lista e o Tirar da lista daqui mudam na hora. Sem resposta, ninguém está na lista: a tela
# mostra todos.
LIST_VALID_FOR = 180  # por quanto tempo vale a resposta de um nome, em segundos
LIST_DUE = 3  # o prazo de cada pergunta
LIST_PAUSE = 60  # sem resposta, quanto esperar para perguntar de novo
LIST_PART = 500  # quantos nomes vão em cada pergunta
_item_list = {}  # id: (o nome perguntado, está na lista de compras, quando)
_is_list_silent = [None]  # quando o EconomIA deixou de responder; None: respondeu da última vez
_LIST_LOCK = threading.Lock()
_LIST_REQUESTING = threading.Lock()  # uma volta por vez: quem chega no meio espera e usa a resposta dela


def running_out_consumables(days: int, today=None) -> list:
    """Os consumíveis em uso que já acabaram ou acabam em até `dias` dias (o Dura até ou a validade: o end_of): [{id,
     name, ate}], o que acabou há mais tempo primeiro. Os sem nenhuma das duas e os arquivados não entram."""
    if not enabled.consumables_enabled():
        return []
    until = ((today or news.news_today()) + timedelta(days=days)).isoformat()
    with store.STORE.lock:
        room = store.STORE.consumables_room()
        with_ = [{"id": it["id"], "name": it.get("name") or "", "ate": f} for it in store.STORE.data.get("items") or []
               if room and it.get("room") == room["id"] and not it.get("archived") for f in [dates.end_of(it)] if f and f <= until]
    return sorted(with_, key=lambda x: (x["ate"], text.fold(x["name"])))


def consumables_in_use() -> list:
    """Os consumíveis que não estão arquivados: [{id, name}], para o carrinho de cada um. E as pilhas dos aparelhos
    associados, também com os consumíveis desligados."""
    with store.STORE.lock:
        room = store.STORE.consumables_room() if enabled.consumables_enabled() else None
        with_ = [{"id": it["id"], "name": it.get("name") or ""} for it in store.STORE.data.get("items") or [] if room and it.get("room") == room["id"] and not it.get("archived")]
    return with_ + devices.batteries_to_buy() + devices.parts_to_buy()


def _of_list(items: list) -> list:
    """Os que a lista de compras aceita agora: as peças, com o EconomIA; os outros, também com Usar consumíveis."""
    cons, has = economia_on(), list_on()
    return [it for it in items if (has if it["id"].startswith("peca:") else cons)]


def list_remember(it: dict, na: bool, since: float | None = None):
    """Guarda o que o EconomIA disse de um consumível. desde: quando a pergunta saiu; o Pôr ou o Tirar feito depois dela vale mais."""
    with _LIST_LOCK:
        v = _item_list.get(it["id"])
        if since is None or not v or v[2] <= since:
            _item_list[it["id"]] = (it["name"], na is True, time.monotonic())


def known_list(items: list) -> set:
    """Os ids dos que estavam na lista de compras na última resposta (sem perguntar). Vazio com o EconomIA sem compartilhar."""
    items = _of_list(items)
    with _LIST_LOCK:
        return {it["id"] for it in items if _item_list.get(it["id"], ("", False))[:2] == (it["name"], True)}


def everyones_list() -> dict:
    """{na_lista: os ids que estão na lista de compras, na_lista_todos: se a última resposta vale para todos os consumíveis
     em uso (um EconomIA de antes só diz dos que estão acabando)}."""
    all_items = _of_list(consumables_in_use())
    with _LIST_LOCK:
        knows = all(_item_list.get(it["id"], ("",))[0] == it["name"] for it in all_items)
    return {"na_lista": sorted(known_list(all_items)), "na_lista_todos": bool(all_items) and knows}


def _list_missing(items: list) -> list:
    """Os que ainda não têm uma resposta nova. Nenhum com o EconomIA sem compartilhar ou na pausa depois de não responder."""
    items = _of_list(items)
    if not items or (_is_list_silent[0] is not None and time.monotonic() - _is_list_silent[0] < LIST_PAUSE):
        return []
    with _LIST_LOCK:
        return [it for it in items if (v := _item_list.get(it["id"])) is None or v[0] != it["name"] or time.monotonic() - v[2] > LIST_VALID_FOR]


def _list_ask(it: dict):
    """Pergunta por um nome e lembra a resposta. ApiError se o EconomIA não respondeu; um nome que ele não aceita está fora da lista."""
    since = time.monotonic()
    try:
        na = economia_request("GET", "?nome=" + urllib.parse.quote(it["name"]), due_date=LIST_DUE).get("na_lista") is True
    except settings.ApiError as e:
        if e.status != 400:
            raise
        na = False
    list_remember(it, na, since)


def _list_ask_all(items: list) -> bool:
    """Pergunta por todos, de 500 em 500. False no EconomIA que só responde por um nome."""
    for src in range(0, len(items), LIST_PART):
        part, since = items[src:src + LIST_PART], time.monotonic()
        try:
            na = economia_request("POST", body={"acao": "na_lista", "nomes": [it["name"] for it in part]}, due_date=LIST_DUE).get("na_lista")
        except settings.ApiError as e:
            if e.status != 400:
                raise
            return False
        if not isinstance(na, list):
            return False
        for it in part:
            name = " ".join(it["name"].split())
            list_remember(it, name[:NAME] in na or name[:120] in na, since)  # um EconomIA de antes devolve só as 120 primeiras letras
    return True


def list_check(items: list, all_items: list | None = None) -> set:
    """Pergunta ao EconomIA pelos que faltam e devolve os ids dos que estão na lista de compras. O primeiro vai sozinho: sem resposta, para
    ali, esquece as anteriores (ninguém some da tela) e só pergunta de novo depois de LIST_PAUSE segundos. todos: os outros consumíveis
    em uso, que entram quando ele responde por todos de uma vez."""
    with _LIST_REQUESTING:
        missing, more = _list_missing(items), _list_missing(all_items or items)
        if missing or more:
            try:
                if _list_ask_all(more or missing):
                    missing = []
                elif missing:
                    _list_ask(missing[0])
            except settings.ApiError as e:
                if _is_list_silent[0] is None:
                    settings.log.info("consumíveis acabando: sem saber quem está na lista de compras (%s)", e.msg)
                _is_list_silent[0] = time.monotonic()
                with _LIST_LOCK:
                    _item_list.clear()
                return set()
            _is_list_silent[0] = None

            def other(it):
                try:
                    _list_ask(it)
                except settings.ApiError:
                    with _LIST_LOCK:
                        _item_list.pop(it["id"], None)  # sem resposta para este: fica na tela
            with ThreadPoolExecutor(max_workers=4) as ex:
                list(ex.map(other, missing[1:]))
    return known_list(items)


def list_behind(items: list, waits: float = 0):
    """A mesma volta em segundo plano, esperando até `espera` segundos por ela (a ferramenta agora, que o CorrerIA pede a cada
    minuto)."""
    if _list_missing(items):
        t = threading.Thread(target=list_check, args=(items,), daemon=True)
        t.start()
        t.join(waits)


def _merged_purchases(it: dict, c: dict) -> dict:
    """Com um item que recebeu outros no Juntar, as compras que o EconomIA guarda pelos nomes de antes entram na conta (as de
    outro item de lá: o nome parecido já acha as dele). A lista de compras e a Reposição são as do nome de agora."""
    did_find = {text.fold(c["item"])}
    for j in merge_rules.clean_joined(it.get("joined"))[-5:]:
        if text.fold(j["name"]) in {"", text.fold(it["name"])}:
            continue
        try:
            o = economia_purchases(economia_request("GET", "?nome=" + urllib.parse.quote(j["name"]), due_date=LIST_DUE))
        except settings.ApiError:
            break
        if o["item"] and text.fold(o["item"]) not in did_find:
            did_find.add(text.fold(o["item"]))
            c.update(vezes=c["vezes"] + o["vezes"], ultima=max(c["ultima"], o["ultima"]), item=c["item"] or o["item"],
                     compras=sorted({*c["compras"], *o["compras"]}, reverse=True)[:5])
    return c


def _consumable_by_name(name) -> dict:
    """O consumível que o EconomIA diz pelo nome, ou pelo de quem foi juntado com ele; o que está em uso primeiro. 404 sem nenhum ou com Usar
    consumíveis desligado."""
    with store.STORE.lock:
        room = store.STORE.consumables_room() if enabled.consumables_enabled() else None
        findings = clean.by_name([i for i in store.STORE.data["items"] if room and i.get("room") == room["id"]], name)
    if not findings:
        raise settings.ApiError(404, "Consumível não encontrado.")
    return next((i for i in findings if not i.get("archived")), findings[0])
_ECO_SHOPPING_LOCK = threading.Lock()
OF_PURCHASE = ("dur", "durAt", "validade", "lote", "valAt")


def _economia_purchases() -> dict:
    d, cutoff = files.read_json_ok(integrations_apps.ECO_SHOPPING_FILE, {}), (news.news_today() - timedelta(days=integrations_apps.ECO_SHOPPING_DAYS)).isoformat()
    return {k: v for k, v in (d if isinstance(d, dict) else {}).items() if isinstance(v, dict) and str(v.get("dia") or "") >= cutoff
            and isinstance(v.get("antes"), dict) and isinstance(v.get("dela"), list)}


def _store_purchase(iid: str, purchase: dict | None = None) -> None:
    """A última compra do EconomIA neste consumível; sem ela, já desfeita."""
    with _ECO_SHOPPING_LOCK:
        d = {k: v for k, v in _economia_purchases().items() if k != iid}
        try:
            files.write_json_atomic(integrations_apps.ECO_SHOPPING_FILE, {**d, iid: purchase} if purchase else d)
        except OSError as e:
            settings.log.info("A compra do EconomIA não ficou guardada para o Desfazer: %s", e)


def _notice_day(body) -> str:
    """O dia da compra que o EconomIA manda quando ela chega depois (este app estava fechado). Hoje ou sem data, vazio."""
    at = clean.attachment_day(body.get("em"))
    return at if at and at < dates.now_iso()[:10] else ""
