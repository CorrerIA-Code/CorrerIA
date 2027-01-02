"""Limpar os preços de um item (o X ao lado do preço), e o Desfazer: o que saiu fica guardado até o módulo reiniciar."""
import secrets
import threading

from data import files as data_files
from helpers import text_economia as text
from matching import loose
from search import brands, silent_stores
import settings
from shared.text_sizes import NAME
import state

CLEARED, MAX_CLEARED = {}, 30  # {id: {"item", "ofertas": {...}, "arquivos": {arquivo: {chave: valor}}}}
_lock = threading.Lock()


def _take(table, key):
    """Tira de um {nome: …} o que é do item, e devolve o que saiu."""
    gone = {k: v for k, v in table.items() if text.norm(k) == key} if isinstance(table, dict) else {}
    for k in gone:
        del table[k]
    return gone


def _take_from_list(rows, key, name_of):
    gone = [x for x in rows if text.norm(name_of(x)) == key] if isinstance(rows, list) else []
    for x in gone:
        rows.remove(x)
    return gone


def clear_item_price(product):
    """O item volta a ficar Sem preço: sai da última busca, dos Parecidos, das marcas e dos similares. Devolve o id do Desfazer."""
    name = " ".join(str(product or "").split())[:NAME]
    key = text.norm(name)
    if not key:
        raise ValueError("Mande o produto.")
    gone, files = {}, {}
    found = data_files.read_json(settings.OFFERS, {}) or {}
    if isinstance(found, dict):
        report = found.get("relatorio") if isinstance(found.get("relatorio"), dict) else {}
        gone = {"lista": _take_from_list(found.get("lista"), key, lambda x: (x or {}).get("produto") or ""), "sem_preco": _take_from_list(report.get("sem_preco"), key, str),
                "sugestoes": _take(report.get("sugestoes"), key)}
        if any(gone.values()):
            data_files.write_json(settings.OFFERS, found)
    for file in (loose.SIMILAR, silent_stores.SEARCHED_ONES, brands.BRANDS, state.SIMILAR_FILE):
        table = data_files.read_json(file, {}) or {}
        files[file] = _take(table, key)
        if files[file]:
            data_files.write_json(file, table)
    k = secrets.token_hex(8)
    with _lock:
        CLEARED[k] = {"item": key, "ofertas": gone, "arquivos": files}
        for stale in list(CLEARED)[:-MAX_CLEARED]:
            del CLEARED[stale]
    return {"ok": True, "produto": name, "id": k}


def restore(k):
    """O Desfazer: volta o que saiu. Uma busca que já trouxe o item de novo fica como está."""
    with _lock:
        was = CLEARED.pop(str(k), None)
    if not was:
        raise ValueError("Estes preços não dão mais para trazer de volta. Toque em Buscar preço.")
    found = data_files.read_json(settings.OFFERS, {}) or {}
    rows = found.setdefault("lista", []) if isinstance(found, dict) else []
    if was["ofertas"] and isinstance(rows, list) and not any(text.norm((x or {}).get("produto") or "") == was["item"] for x in rows):
        rows += was["ofertas"]["lista"]
        report = found.setdefault("relatorio", {})
        report["sem_preco"] = [*(report.get("sem_preco") or []), *was["ofertas"]["sem_preco"]]
        report["sugestoes"] = {**was["ofertas"]["sugestoes"], **(report.get("sugestoes") or {})}
        data_files.write_json(settings.OFFERS, found)
    for file, gone in was["arquivos"].items():
        if gone:
            data_files.write_json(file, {**gone, **(data_files.read_json(file, {}) or {})})
    return {"ok": True}


def answer(datum):
    """POST /api/limpar-preco: {produto} limpa, e {desfazer: id} traz de volta."""
    return restore(datum["desfazer"]) if datum.get("desfazer") else clear_item_price(datum.get("produto"))
