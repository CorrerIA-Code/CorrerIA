"""Juntar itens: a janela, o que passa para quem fica e o desfazer."""
import secrets

from services import merge_rules
from data import files, store
from integrations import economia, resolvia
from services import attachments as services_attachments, devices, enabled, features, manual_recall, market_price, news, opinion, warranty
import settings

# ---- O Juntar do Selecionar. O que o app guarda pelo id do item, fora do inventário (os recursos, o parecer,
# o preço de mercado, as novidades, os avisos já mandados), passa para o que ficou; o dos que saíram espera com eles nos Apagados
MERGED: dict = {}  # {código: o que o Desfazer precisa}; só na memória: o Desfazer aparece por segundos
MERGED_MAX = 20


def _left_out_of_merge() -> set:
    """Os campos que as Opções escondem: vêm junto, sem aparecer na frase."""
    return {*(() if enabled.zones_enabled() else ("a zona",)), *(() if store.STORE.settings.get("garantia") is not False else ("a garantia",)),
            *(() if warranty.card_on() else ("o cartão da compra",)),
            *(() if manual_recall.search_mode() != "desligado" else ("a marca", "o modelo", "o manual")),
            *(() if devices.devices_on() else ("a pilha", "o aparelho do Home Assistant"))}


def merge_sentence(came: dict, cons: bool) -> str:
    """«3 fotos, 1 anexo e as compras»: o que veio dos outros, como a janela e o CorrerIA dizem."""
    return merge_rules.sentence({**came, "anexos": came.get("anexos") if services_attachments.attachments_enabled() else 0}, purchases=cons and economia.economia_on(), outside=_left_out_of_merge())


def merge_before(ids) -> dict:
    """A janela do Juntar: {fica, opcoes: {id: {vem, qtd, valor, fora, mesmo: {qtd, valor}}}}: o que viria dos outros se ele
    ficasse; a quantidade e o valor somados e, no mesmo, os de É o mesmo item (num consumível, nenhum)."""
    p = store.STORE.join_preview(ids)
    return {"fica": p["fica"], "opcoes": {iid: {"vem": merge_sentence(v, p["cons"]), "qtd": v["qtd"], "valor": v["valor"], "fora": merge_rules.does_not_fit(v),
                                                "mesmo": None if p["cons"] else {k: m[k] for k in ("qtd", "valor")}}
                                          for iid, (v, m) in p["opcoes"].items()}}


def _merge_stored(before: dict, new_item: dict) -> list:
    """Passa para o que ficou o que está guardado pelo id dos outros (o dele, se vale, continua). Devolve como era, para o Desfazer:
    [(arquivo, trava, chave dentro do arquivo ou None, o que havia)]."""
    stays, they_leave, back = before["fica"], before["saem"], []
    iid, sig = stays["id"], news.item_sig(new_item)

    def is_valid(x, it):
        return x if isinstance(x, dict) and x.get("sig") == news.item_sig(it) else None
    for file, lock in ((settings.REC_FILE, features.REC_LOCK), (settings.PAR_FILE, opinion.PAR_LOCK), (settings.MARKET_FILE, market_price.MARKET_LOCK)):
        with lock:
            d = files.read_json_ok(file, None)
            if not isinstance(d, dict):
                continue
            x = next((v for v in (is_valid(d.get(i["id"]), i) for i in [stays, *they_leave]) if v), None)
            if x:
                back.append((file, lock, None, d.get(iid)))
                d[iid] = {**x, "sig": sig}
                files.write_json_atomic(file, d)
    with news.NEWS_LOCK:
        d = news.news_read()
        was = [(settings.NEWS_FILE, news.NEWS_LOCK, k, d[k].get(iid)) for k in ("itens", "triagem", "apagadas")]
        res = [d["itens"][i["id"]] for i in [stays, *they_leave] if isinstance(d["itens"].get(i["id"]), dict) and isinstance(d["itens"][i["id"]].get("news"), dict)]
        if res:  # a conferência mais nova, com as novidades dos outros que ninguém leu
            base = max(res, key=lambda v: str(v.get("at") or ""))
            has = list(base["news"].get("novidades") or [])
            for n in (n for v in res if v is not base for n in v["news"].get("novidades") or []):
                if n.get("nova") and not any(news.news_same(n, o) for o in has):
                    has.append(n)
            day = lambda n: news.news_day(n.get("data"), True) or (0, 0, 0)  # noqa: E731
            has = sorted(sorted(has, key=day, reverse=True), key=lambda n: not n.get("nova"))[:news.NEWS_MAX]
            d["itens"][iid] = {**base, "sig": sig, "news": {**base["news"], "novidades": sorted(has, key=day, reverse=True)}}
        tri = next((v for v in (is_valid(d["triagem"].get(i["id"]), i) for i in [stays, *they_leave]) if v), None)
        if tri:
            d["triagem"][iid] = {**tri, "sig": sig}
        deleted_rows = list(dict.fromkeys(k for i in [*they_leave, stays] for k in d["apagadas"].get(i["id"]) or [] if isinstance(k, str)))
        if deleted_rows:
            d["apagadas"][iid] = deleted_rows[-news.DELETED_NEWS_MAX:]
        if res or tri or deleted_rows:
            back += was
            files.write_json_atomic(settings.NEWS_FILE, d)
    with manual_recall.SEARCH_LOCK:  # o recall que já foi avisado não avisa de novo
        d = manual_recall.search_state()
        av = d.get("avisos_itens") if isinstance(d.get("avisos_itens"), dict) else {}
        x = max((av[i["id"]] for i in [stays, *they_leave] if isinstance(av.get(i["id"]), dict)), key=lambda v: str(v.get("em") or ""), default=None)
        if x and x != av.get(iid):
            back.append((manual_recall.SEARCH_FILE, manual_recall.SEARCH_LOCK, "avisos_itens", av.get(iid)))
            d["avisos_itens"] = {**av, iid: x}
            files.write_json_atomic(manual_recall.SEARCH_FILE, d)
    with warranty.WARRANTIES_LOCK:  # nem a garantia
        d = files.read_json_ok(warranty.WARRANTIES_FILE, {})
        av = d.get("avisadas") if isinstance(d, dict) and isinstance(d.get("avisadas"), dict) else {}
        until = warranty.warranty_until(new_item)
        if until and av.get(iid) != until and any(av.get(i["id"]) == until for i in they_leave):
            back.append((warranty.WARRANTIES_FILE, warranty.WARRANTIES_LOCK, "avisadas", av.get(iid)))
            files.write_json_atomic(warranty.WARRANTIES_FILE, {**d, "avisadas": {**av, iid: until}})
    return back


def _restore_stored(iid: str, back: list) -> None:
    for file, lock, key, was in back:
        with lock:
            d = files.read_json_ok(file, None)
            where = d if key is None else d.get(key) if isinstance(d, dict) else None
            if not isinstance(where, dict):
                continue
            if was is None:
                where.pop(iid, None)
            else:
                where[iid] = was
            files.write_json_atomic(file, d)


def _tasks_of(ids: set) -> list:
    """As ligações do ResolvIA com esses itens: [(lista, a taskKey da tarefa, os itens dela)]."""
    return [(eid, key, items) for eid, map_data in resolvia._links().items() for key, items in map_data.items() if ids.intersection(items)]


def _link_tasks(connections: list) -> bool:
    """Diz ao ResolvIA os itens de cada tarefa, pelo evento que liga uma tarefa nova (o _enable: com ele fechado, vai depois)."""
    return resolvia._enable([(eid, key, {"entity_id": eid, "tarefa": key, "equipamento": items if len(items) > 1 else items[0], "origem": "InventarIA"})
                   for eid, key, items in connections[:300]])


def merge_items(stays, ids, user=None, total=True) -> dict:
    """O Juntar da tela e do CorrerIA: {item, saem: [os itens], vem: a frase, codigo: o do Desfazer}."""
    out = store.STORE.join_items(stays, ids, user, total)
    new_item, before = out["item"], out["antes"]
    they_leave = {i["id"] for i in out["saem"]}
    tasks = _tasks_of(they_leave)
    try:
        back = _merge_stored(before, new_item)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:  # os itens já estão juntos: o que faltou se busca de novo
        settings.log.warning("Juntar: o que estava guardado dos outros não passou para %s: %s", new_item["id"], e)
        back = []
    _link_tasks([(eid, key, list(dict.fromkeys(new_item["id"] if x in they_leave else x for x in items))) for eid, key, items in tasks])
    code = secrets.token_hex(6)
    with store.STORE.lock:
        MERGED[code] = {"antes": before, "volta": back, "tarefas": tasks}
        for stale in list(MERGED)[:-MERGED_MAX]:
            del MERGED[stale]
    settings.log.info("Juntar: %s ficou com %s%s", new_item["id"], ", ".join(sorted(they_leave)), f" por {user}" if user else "")
    return {"item": new_item, "saem": out["saem"], "cons": out["cons"], "veio": out["veio"], "vem": merge_sentence(out["veio"], out["cons"]), "codigo": code}


def merge_undo(code) -> list:
    """Tudo como era: os itens, o que estava guardado deles e as tarefas do ResolvIA. Devolve os itens."""
    with store.STORE.lock:
        j = MERGED.get(str(code or ""))
        if not j:
            raise settings.ApiError(404, "Não dá mais para desfazer. O que saiu está em Mais › Configurações › Dados › Apagados.")
        items = store.STORE.unjoin(j["antes"])
        del MERGED[str(code)]
    try:
        _restore_stored(j["antes"]["fica"]["id"], j["volta"])
    except (OSError, ValueError) as e:
        settings.log.warning("Juntar: o Desfazer não devolveu o que estava guardado: %s", e)
    _link_tasks(j["tarefas"])
    return items
