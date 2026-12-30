"""O que está ligado nas opções, e o que aparece com elas."""
from datetime import date

from data import clean, store
from integrations import gerencia
import settings


def zones_enabled() -> bool:
    return store.STORE.settings.get("zones") is True


def deprec_enabled() -> bool:
    return store.STORE.settings.get("deprec") is True and gerencia.gerencia_rates() is not None


def today_value(value, value_at, rate, today=None) -> float:
    try:
        d0 = date.fromisoformat(str(value_at or "")[:10])
    except ValueError:
        return value
    years = max(0, ((today or date.today()) - d0).days) / 365.25
    return value * (1 - rate / 100) ** years


def item_rate(it: dict, rates: dict) -> float:
    return rates.get(it.get("cat") or "outros", 10)


def item_today(it: dict, rates: dict, today=None) -> float:
    v = float(it.get("value") or 0)
    return today_value(v, it.get("valueAt") or it.get("createdAt"), item_rate(it, rates), today) if v else 0.0


def assets_enabled() -> bool:
    """Bens (o que fica fora de casa): vem ligado. Desligado, os bens somem do app, dos outros apps e da IA, sem apagar."""
    return store.STORE.settings.get("bens") is not False


def items_enabled() -> bool:
    """Os itens da casa (os cômodos e o que há neles): vem ligado. Desligado, somem os cômodos e os itens deles
    (do app, dos outros apps e da IA), sem apagar: ficam os bens e os consumíveis."""
    return store.STORE.settings.get("itens") is not False


def cons_room_enabled() -> bool:
    """Consumíveis por cômodo: cada consumível pode dizer em que cômodo é usado (para a Ronda da casa do CorrerIA).
    Desligado de início; só com os consumíveis e os itens da casa (os cômodos) ligados."""
    return consumables_enabled() and items_enabled() and store.STORE.settings.get("cons_comodo") is True


def used_in(it):
    """Os cômodos onde o consumível é usado (com a opção ligada e os que ainda existem): uma lista, vazia sem nenhum.
    Mais de um; o que foi gravado antes (um id só) vale como uma lista de um."""
    return [store.STORE.room(r) for r in store.STORE.home_rooms((it or {}).get("usedIn"))] if cons_room_enabled() else []


def taste_txt(it) -> str:
    """«amado (não resseca a pele)» ou «odiado», para a IA."""
    g = clean.clean_taste(it.get("gosto"))
    if not g:
        return ""
    return ("amado" if g["v"] == "amei" else "odiado") + (f" ({g['por']})" if g.get("por") else "")


def used_in_text(it):
    return ", ".join(r["name"] for r in used_in(it))


def consumables_enabled() -> bool:
    """Os consumíveis (o que se gasta: sabão em pó, filtro de café): vem desligado. Não contam no patrimônio."""
    return store.STORE.settings.get("consumiveis") is True


def area_enabled(kind) -> bool:
    return {"bens": assets_enabled, "consumiveis": consumables_enabled}.get(kind or "", items_enabled)()


def visible_data(consumables: bool = True, archived: bool = False) -> tuple[list, list]:
    """Os cômodos e os itens que aparecem: sem a área Bens, a Consumíveis e os cômodos da casa quando a opção de cada um está desligada.
    consumiveis=False: só o que conta no patrimônio (os consumíveis nunca contam: os outros apps, os sensores e o relatório). Os
    arquivados ficam de fora, menos com arquivados=True."""
    rooms, items = store.STORE.data.get("rooms") or [], store.STORE.data.get("items") or []
    if not archived:
        items = [i for i in items if not i.get("archived")]
    hid = {r["id"] for r in rooms if not area_enabled(r.get("kind")) or (not consumables and r.get("kind") == "consumiveis")}
    if not hid:
        return rooms, items
    return [r for r in rooms if r["id"] not in hid], [i for i in items if i.get("room") not in hid]


def sensors_enabled() -> bool:
    """Sensores no Home Assistant: só com a opção ligada (Mais › Configurações › Integrações); vem desligada."""
    return store.STORE.settings.get("ha_sensors") is True


def app_accent():
    a = store.STORE.settings.get("accent")
    a = settings.OLD_ACCENTS.get(a, a)
    return a if a in settings.ACCENTS else None


def app_accent_daily():
    v = store.STORE.settings.get("accent_daily")
    return v if isinstance(v, bool) else None


def touches_key(datum: dict) -> bool:
    """O pedido grava, troca ou apaga uma chave da casa? O que liga e desliga o uso do SerpApi (fotos, mercado), sozinho, não."""
    sp = datum.get("serpapi")
    return "vision" in datum or "si5" in datum or ("serpapi" in datum and (not sp or not isinstance(sp, dict) or "key" in sp))
