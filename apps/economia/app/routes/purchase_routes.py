"""O que a tela pede das compras já feitas: ver, corrigir, apagar e desfazer a correção."""
from data import config, versions
from helpers import dates
from services import at_market, past_purchases, person_view, spending
from services.number_options import history_since
import settings
import state


def _seen(cfg, who, data):
    return person_view.without_names(data, person_view.secrets_for(cfg, who))


def purchases_read(query, who):
    """?produto=: as compras do item e o preço da última vez. Sem ele, as de cada dia e loja."""
    cfg, name = config.load_config(), (query.get("produto") or [""])[0]
    if name:
        return _seen(cfg, who, {"compras": past_purchases.of_item(cfg, name)})
    return _seen(cfg, who, {"compras": past_purchases.trips(cfg, history_since(dates.today_br()))})


def purchases_write(data, who):
    """{produto, dia, loja?, para: {dia?, loja?, preco?, quantos?} ou apagar: true} ou {desfazer: id} → {ok, id, config}.
    {produto, novo_nome}: o item mudou de nome, e os preços pagos vão com ele."""
    if not isinstance(data, dict):
        raise settings.SearchError("Não entendi o pedido.")
    if data.get("novo_nome"):
        spending.paid_follows(str(data.get("produto") or ""), str(data["novo_nome"]))
        return {"ok": True}
    with state.cfg_lock:
        cfg = config.load_config()
        if data.get("desfazer"):
            name, k = past_purchases.restore_purchase(cfg, data["desfazer"]), ""
        else:
            name, new = str(data.get("produto") or ""), data.get("para") if isinstance(data.get("para"), dict) else None
            if not new and data.get("apagar") is not True:
                raise settings.SearchError("Diga o que muda na compra.")
            store = data.get("loja")
            k = past_purchases.fix_purchase(cfg, name, str(data.get("dia") or ""), None if store is None else str(store), new)
        versions.write_keeping_last(cfg, who or "a tela", f"compra corrigida: {name}")
        cfg = config.load_config()
    return {"ok": True, "id": k, "config": person_view.hidden(cfg, who), "pago_antes": _seen(cfg, who, past_purchases.last_prices(cfg))}


def market_visit(data, who):
    """A compra aberta nesta tela: o que ela marcou, e o que os outros marcaram. rev: a lista mudou? Quem está em casa pode ter posto algo agora."""
    return {"ok": True, "ida": at_market.visit(data if isinstance(data, dict) else {}, who), "rev": int((config.raw_config() or {}).get("rev") or 0)}
