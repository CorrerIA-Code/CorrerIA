"""O que está ligado nas opções, e o que aparece com elas."""
from datetime import date

from data import clean, store
from integrations import gerencia
import settings


def zones_enabled() -> bool:
    return store.STORE.settings.get("zones") is True


def deprec_enabled() -> bool:
    return store.STORE.settings.get("deprec") is True and gerencia.gerencia_taxas() is not None


def valor_hoje(valor, valor_em, taxa, hoje=None) -> float:
    try:
        d0 = date.fromisoformat(str(valor_em or "")[:10])
    except ValueError:
        return valor
    anos = max(0, ((hoje or date.today()) - d0).days) / 365.25
    return valor * (1 - taxa / 100) ** anos


def taxa_do_item(it: dict, taxas: dict) -> float:
    return taxas.get(it.get("cat") or "outros", 10)


def item_hoje(it: dict, taxas: dict, hoje=None) -> float:
    v = float(it.get("value") or 0)
    return valor_hoje(v, it.get("valueAt") or it.get("createdAt"), taxa_do_item(it, taxas), hoje) if v else 0.0


def bens_enabled() -> bool:
    """Bens (o que fica fora de casa): vem ligado. Desligado, os bens somem do app, dos outros apps e da IA, sem apagar."""
    return store.STORE.settings.get("bens") is not False


def itens_enabled() -> bool:
    """Os itens da casa (os cômodos e o que há neles): vem ligado. Desligado, somem os cômodos e os itens deles
    (do app, dos outros apps e da IA), sem apagar: ficam os bens e os consumíveis."""
    return store.STORE.settings.get("itens") is not False


def cons_comodo_enabled() -> bool:
    """Consumíveis por cômodo: cada consumível pode dizer em que cômodo é usado (para a Ronda da casa do CorrerIA).
    Desligado de início; só com os consumíveis e os itens da casa (os cômodos) ligados."""
    return consumiveis_enabled() and itens_enabled() and store.STORE.settings.get("cons_comodo") is True


def used_in(it):
    """Os cômodos onde o consumível é usado (com a opção ligada e os que ainda existem): uma lista, vazia sem nenhum.
    Mais de um; o que foi gravado antes (um id só) vale como uma lista de um."""
    return [store.STORE.room(r) for r in store.STORE.home_rooms((it or {}).get("usedIn"))] if cons_comodo_enabled() else []


def gosto_txt(it) -> str:
    """«amado (não resseca a pele)» ou «odiado», para a IA."""
    g = clean.clean_gosto(it.get("gosto"))
    if not g:
        return ""
    return ("amado" if g["v"] == "amei" else "odiado") + (f" ({g['por']})" if g.get("por") else "")


def used_in_text(it):
    return ", ".join(r["name"] for r in used_in(it))


def consumiveis_enabled() -> bool:
    """Os consumíveis (o que se gasta: pasta térmica, creme de massagem): vem desligado. Não contam no patrimônio."""
    return store.STORE.settings.get("consumiveis") is True


def area_enabled(kind) -> bool:
    return {"bens": bens_enabled, "consumiveis": consumiveis_enabled}.get(kind or "", itens_enabled)()


def visible_data(consumiveis: bool = True, arquivados: bool = False) -> tuple[list, list]:
    """Os cômodos e os itens que aparecem: sem a área Bens, sem a Consumíveis e sem os cômodos da casa (e o que há em cada um) quando a opção de cada
    um está desligada. consumiveis=False: só o que conta no patrimônio (os consumíveis nunca contam: os outros apps, os sensores e o relatório).
    Os consumíveis arquivados ficam de fora, menos com arquivados=True (a busca deles, no CorrerIA)."""
    rooms, items = store.STORE.data.get("rooms") or [], store.STORE.data.get("items") or []
    if not arquivados:
        items = [i for i in items if not i.get("archived")]
    hid = {r["id"] for r in rooms if not area_enabled(r.get("kind")) or (not consumiveis and r.get("kind") == "consumiveis")}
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


def mexe_em_chave(dado: dict) -> bool:
    """O pedido grava, troca ou apaga uma chave da casa? O que liga e desliga o uso do SerpApi (fotos, mercado), sozinho, não."""
    sp = dado.get("serpapi")
    return "vision" in dado or "si5" in dado or ("serpapi" in dado and (not sp or not isinstance(sp, dict) or "key" in sp))
