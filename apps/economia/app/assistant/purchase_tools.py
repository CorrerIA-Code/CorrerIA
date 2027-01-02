"""As ferramentas das compras já feitas: ver, corrigir, apagar e pôr de novo na lista."""
import json

from assistant import common, list_tools, schema
from data import config
from helpers import dates, text_economia as text
from services import at_market, cheapest, item_wait, past_purchases, shopping_list
from services.number_options import history_since
import settings

MANY = 30


def _item_name(cfg, asked):
    """O nome inteiro de um item da lista ou do Histórico, pelo que a pessoa disse."""
    known = past_purchases.known_item(cfg, asked)
    if known:
        return config.name_of_item(known)
    key = text.norm(asked)
    found = [n for n in (config.name_of_item(i) for where in ("lista", "historico") for i in cfg.get(where) or []) if key in text.norm(n)]
    if len(found) != 1:
        raise schema.ToolError(f"Mais de um item com {asked}: {', '.join(found[:8])}." if found else f"Não achei {asked} na lista nem no histórico.")
    return found[0]


def _tool_purchases(a, cfg, of):
    asked = common._arg_text(a, "produto", required=False)
    if asked:
        name = _item_name(cfg, asked)
        return json.dumps({"produto": name, "compras": past_purchases.of_item(cfg, name)[:MANY]}, ensure_ascii=False)
    since = str(a.get("desde") or history_since(dates.today_br()))
    if not dates.data_ok(since):
        raise schema.ToolError("desde vale AAAA-MM-DD.")
    trips = past_purchases.trips(cfg, since)
    return json.dumps({"compras": trips[:MANY], **({"ha_mais": len(trips) - MANY} if len(trips) > MANY else {})}, ensure_ascii=False)


def _which(a, cfg):
    """(o item, o dia, a loja) da compra de que a pessoa fala: sem o dia, a última."""
    name, store = _item_name(cfg, common._arg_text(a, "produto")), a.get("loja")
    rows = [r for r in past_purchases.of_item(cfg, name) if (not a.get("data") or r["dia"] == a["data"]) and (not store or text.norm(store) in text.norm(r.get("loja")))]
    if not rows:
        raise schema.ToolError(f"Não achei essa compra de {name}. As dele estão em economia_compras.")
    return name, rows[0]["dia"], rows[0].get("loja")


def _tool_fix(a, cfg, of):
    name, day, store = _which(a, cfg)
    new = {k: a.get(field) for k, field in (("dia", "nova_data"), ("loja", "nova_loja"), ("preco", "preco_cada"), ("quantos", "quantidade")) if a.get(field) is not None}
    if not new:
        raise schema.ToolError("Diga o que muda: nova_data, nova_loja, preco_cada ou quantidade.")
    return _changed(cfg, name, day, store, new, "Corrigi a compra de {} de {}.")


def _tool_delete(a, cfg, of):
    return _changed(cfg, *_which(a, cfg), None, "Apaguei a compra de {} de {}.")


def _changed(cfg, name, day, store, new, said):
    try:
        past_purchases.fix_purchase(cfg, name, day, store, new)
    except settings.SearchError as e:
        raise schema.ToolError(str(e)) from None
    return said.format(name, dates.br_date(day)) + " O gasto e a reposição foram refeitos.", {"tipo": "compra", "produto": name}


def _day_said(a):
    day = str(a.get("data") or "")
    if not dates.data_ok(day):
        raise schema.ToolError("data: o dia da compra, AAAA-MM-DD. Os dias estão em economia_compras.")
    return day


def _tool_repeat(a, cfg, of):
    """Tudo o que veio naquela compra volta para a lista; o que já está para comprar fica como está."""
    day, store = _day_said(a), a.get("loja")
    trips = [t for t in past_purchases.trips(cfg, day, day) if not store or text.norm(store) in text.norm(t["loja"])]
    names = [i["produto"] for t in trips for i in t["itens"]]
    if not names:
        raise schema.ToolError("Não achei uma compra nesse dia. Os dias estão em economia_compras.")
    waiting, put = item_wait.all_waiting(cfg), []
    here = {text.norm(n) for n in shopping_list.list_names(cfg)}
    for name in names:
        if text.norm(name) in here and not waiting.get(text.norm(name)) and not a.get("lista"):
            continue
        _, info = list_tools._tool_put({"produto": name, **({"lista": a["lista"]} if a.get("lista") else {})}, cfg, of, asked=True)
        if info:
            put.append(name)
    if not put:
        return "Tudo daquela compra já está na lista.", None
    return f"Pus na lista: {', '.join(put)}." + (f" Já estava: {len(names) - len(put)}." if len(put) < len(names) else ""), [{"tipo": "novo", "produto": n} for n in put]


def at_market_now(a, cfg, of):
    """Quem está comprando agora; com loja, alguém chegou lá; com terminou, saiu. A ida é a mesma da tela: o que for marcado numa aparece na outra."""
    who = " ".join(str(a.get("quem") or "").split())[:60]
    if a.get("terminou") is True:
        mine = [t for t in at_market.trips_now() if not who or text.norm(t["quem"]) == text.norm(who)]
        for t in mine:
            at_market.visit({"chave": t["chave"], "fim": True}, who)
        return ("Ida encerrada. O que foi comprado se anota com economia_comprei." if mine else "Ninguém estava comprando."), None
    if not str(a.get("loja") or "").strip():
        return at_market.trips_txt(), None
    network, _ = common._network_by_name(cfg, of, a["loja"])
    name = cheapest.Prices(cfg, of).info[network]["nome"]
    ready = config.default_list(cfg) or {}
    at_market.visit({"chave": f"{network}|{ready.get('id') or ''}", "loja": network, "nome": name, "lista": ready.get("id") or "", "abre": True}, who)
    return f"{who or 'Alguém'} está no {name}, e a casa pode acompanhar. A lista na ordem da loja: economia_lista com por_corredor e loja.", None
