"""O preço que veio de um encarte só vale até ele vencer: o que sai da lista junto com a oferta."""
import copy

from helpers import dates, money
from search import results

UNTIL = ("folheto_ate", "instagram_ate")


def store_until(categories):
    """{loja: até quando vale o encarte dela}, para o preço guardado por uma versão antiga, sem o dia junto."""
    return {l["rede"]: max(filter(None, map(l.get, UNTIL))) for c in categories or [] if isinstance(c, dict)
            for l in c.get("lojas") or [] if isinstance(l, dict) and l.get("rede") and any(map(l.get, UNTIL))}


def _expired(ent, until, today):
    """(as lojas com o preço vencido, os outros tamanhos que ficam)."""
    seen = ent.get("vistos") or {}
    last = lambda rid: (seen.get(rid) or {}).get("ate") or (until.get(rid) if (seen.get(rid) or {}).get("via") == "encarte" else None)  # noqa: E731
    gone = {rid for rid in ent.get("precos") or {} if (last(rid) or today) < today}
    size_end = lambda t: t.get("ate") or last(t.get("rede"))  # noqa: E731
    return gone, [t for t in ent.get("tamanhos") or [] if not isinstance(t, dict) or (size_end(t) or today) >= today]


def drop_expired(ent, until, today):
    """Tira do item o que venceu. Devolve se saiu algo."""
    gone, sizes = _expired(ent, until, today)
    if not gone and len(sizes) == len(ent.get("tamanhos") or []):
        return False
    left = {rid: v for rid, v in (ent.get("precos") or {}).items() if rid not in gone}
    if gone and not left:  # era o único: a lista diz «Encarte vencido», sem contar com ele
        rid = min(gone, key=lambda r: money.total_value(ent["precos"][r]) or 1e9)
        ent["encarte_vencido"] = {"rede": rid, "preco": money.total_value(ent["precos"][rid])}
    for k in ("precos", "links", "a_parte"):
        if isinstance(ent.get(k), dict):
            ent[k] = {rid: v for rid, v in ent[k].items() if rid not in gone}
    if "tamanhos" in ent:
        ent["tamanhos"] = sizes
    return True


def without_expired(of, today=None):
    """As ofertas sem os preços dos encartes vencidos, com os outros comparados de novo. É uma cópia, só quando há o que tirar: as guardadas não mudam."""
    if not isinstance(of, dict):
        return of
    today, until = today or dates.today_br(), store_until(of.get("categorias"))
    items = [i for i in of.get("lista") or [] if isinstance(i, dict)]
    if not any(gone or len(sizes) < len(i.get("tamanhos") or []) for i in items for gone, sizes in [_expired(i, until, today)]):
        return of
    of, usual = copy.deepcopy(of), results.usual_prices()
    for i in of["lista"]:
        if isinstance(i, dict) and drop_expired(i, until, today):
            results.compare_again(i, usual)
    return of
