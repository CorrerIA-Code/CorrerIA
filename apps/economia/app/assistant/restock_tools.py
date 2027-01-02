"""Ferramentas: a Reposição e o Agora."""
import json
import secrets
from datetime import datetime, timedelta

from assistant import common
from data import config, export
from helpers import dates, money, text_economia as text
from services import away, days_away, next_trip, popular_pharmacy, restock, restock_rhythm, running_out
from assistant import schema

NOW_MAX = 40  # as linhas do agora: cada quadro do CorrerIA mostra só um tipo, e poucas esconderiam as dele


def _tool_now(a, cfg, of):
    """O que vale agora, para o Agora do CorrerIA: {linhas: [{texto, detalhe?, tom?}], total}. O que está para repor e ainda não está na
    lista (restock_in_now) e cada item da lista, na ordem dela: quantas unidades e o mais barato da última busca. O total conta todos, e
    o CorrerIA diz «e mais N» dos que não couberam. precisam_de_atencao: o número do Agora da tela (os do Para repor e do Acabando no
    InventarIA fora de toda lista para comprar); sem nenhum, não vem."""
    today = dates.today_br()
    in_list = {text.norm(config.name_of_item(i)) for i in cfg.get("lista") or [] if config.name_of_item(i)}
    goes, they_ask = restock.names_to_buy(cfg), 0
    # «já está na lista» é na lista em que a IA põe (com as listas prontas, a padrão), como o Agora da tela faz com a lista aberta; e os consumíveis
    # do InventarIA que acabaram ou acabam em até 7 dias (o cartão Acabando no InventarIA)
    in_target = restock._names_in_list(cfg, config.default_list(cfg) if restock.enabled_lists(cfg) else None)
    items = []
    cons = restock._stored_consumables() if restock.restock_enabled(cfg, "inventario") else []  # Antes do Para repor, que conta da compra de lá
    for x in running_out.running_out(cfg, cons):  # o cartão Para repor da tela; o que acaba pelo ritmo já é um item da lista
        if x["de"] == "ritmo":
            continue
        k, elsewhere = text.norm(x["nome"]), ""
        they_ask += k not in goes
        if k not in in_target:
            elsewhere = " · já em outra lista" if k in goes else ""
            when = restock._restock_when_txt(x["quando"], today) if x["de"] == "reposicao" else restock._runs_out_txt(x["quando"], today) + " no InventarIA"
            items.append({"texto": x["nome"], "detalhe": when + elsewhere, **({"tom": "hoje"} if x["quando"] <= today else {}), "tipo": "repor" if x["de"] == "reposicao" else "inventario"})
    seen_items = set()
    missing = restock.left_to_buy(cfg)  # o já comprado não falta mais, como no Roteiro
    for i in (export.list_data(cfg, of)[0] if in_list else []):
        if text.norm(i["produto"]) in seen_items or text.norm(i["produto"]) not in missing:
            continue
        seen_items.add(text.norm(i["produto"]))
        items.append({"texto": i["produto"], **({"detalhe": d} if (d := _now_detail(i)) else {}), "tipo": "compras"})
    return json.dumps({"linhas": items[:NOW_MAX], "total": len(items), **({"precisam_de_atencao": they_ask} if they_ask else {})}, ensure_ascii=False)


def _now_detail(i):
    """A linha de baixo de um item da lista no agora: «2 unidades · R$ 9,98 ao todo · Mercado» (só o que há)."""
    parts = [f'{i["quantidade"]} unidades'] if i.get("quantidade", 1) > 1 else []
    mb = i.get("mais_barato")
    if mb:
        parts.append(f'{money.qty_price(mb)}{" ao todo" if mb.get("total") else ""} · {mb["loja"]}{" · parecido" if mb.get("parecido") else ""}{dates.watched_txt(mb, " · ")}')
    return " · ".join(parts)


def _tool_away(a, cfg, _of):
    """O Vamos viajar da Reposição."""
    if a.get("voltamos") is True:
        was = next((p for p in days_away.periods(cfg) if p["ate"] > dates.today_br() and not p.get("origem")), None)
        if was is None:
            return "A Reposição não estava esperando nenhuma volta.", None
        away.put(cfg, None, None)
        return "A Reposição voltou a contar.", common._redoes("viagem", {"voltamos": True}, "Reposição")
    start, end = str(a.get("de") or dates.today_br()), str(a.get("ate") or "")
    if not away.valid(start, end):
        raise schema.ToolError("ate: o dia da volta, AAAA-MM-DD, depois da saída (de) e em até um ano.")
    away.put(cfg, start, end)
    return f"De {dates.br_date(start)} a {dates.br_date(end)}, a Reposição espera a volta.", common._redoes("viagem", {"de": start, "ate": end}, "Reposição")


def _restock_status(r, today, na=(), window=None):
    """«na hora de repor, desde 30/10/2026», «volta em 08/11/2026, já no Para repor» ou «volta em 19/11/2026», e se já está na lista. O
    quadro Compras da semana do CorrerIA lê o começo daqui (o RESTOCK_RE, em board/ de lá): mudou aqui, mude lá."""
    nxt = restock.restock_next(r)
    t = "na hora de repor" + (f", desde {dates.br_date(nxt)}" if nxt < today else "") if nxt <= today else \
        f"volta em {dates.br_date(nxt)}" + (", já no Para repor" if restock.restock_in_now(r, today, window) else "")
    return t + ("; já está na lista" if text.norm(r["nome"]) in na else "")


def _tool_restocking(a, cfg, of):
    """A Reposição para a IA. O para repor é o do Agora e do por_acabando (restock_in_now: o vencido, o do dia e o que vence em até 7 dias,
    fora da lista), e no fim vem o cartão Acabando no InventarIA: a pessoa ouve o mesmo número que o Pôr todos põe."""
    today = dates.today_br()
    cons = restock._stored_consumables() if restock.restock_enabled(cfg, "inventario") else []
    items = sorted(restock.restock_items(cfg), key=lambda r: (restock.restock_next(r), text.norm(r["nome"])))
    na = restock._names_in_list(cfg, config.default_list(cfg) if restock.enabled_lists(cfg) else None)
    ending = running_out.running_out(cfg, cons)
    missing = sum(1 for x in ending if x["de"] == "reposicao" and text.norm(x["nome"]) not in na)
    rows = [f"Reposição ({len(items)} {'item' if len(items) == 1 else 'itens'}; {missing} para repor)."] if items else ["A Reposição está vazia."]
    free_of_charge = popular_pharmacy.home_free_stuff(cfg)
    for r in items:
        src = {"cronologia": " (remédio do CronologIA)", "inventario": " (consumível do InventarIA)"}.get(r.get("origem"), "")
        g = popular_pharmacy.free_txt(free_of_charge.get(text.norm(r["nome"])))
        rows.append(f'- {r["nome"]}{src}: {restock.every_txt(r)}; ' + _restock_status(r, today, na, next_trip.window(cfg, today)) + (f"; {g}" if g else ""))
    for source, title in (("inventario", "Acabando no InventarIA"), ("ritmo", "Acabando pelo ritmo das compras, já na lista")):
        found = [x for x in ending if x["de"] == source and (source == "ritmo" or text.norm(x["nome"]) not in na)]
        if found:
            rows.append(f"{title} ({len(found)}): " + ", ".join(f'{x["nome"]} ({restock._runs_out_txt(x["quando"], today)})' for x in found) + ".")
    return "\n".join(rows)


def _tool_restock(a, cfg, of):
    """A janela da Reposição. Um item novo segue o ritmo da casa, como na tela, a não ser um remédio ou o que a pessoa pediu com prazo certo."""
    name, last = common._arg_text(a, "item"), a.get("ultima_vez")
    every = read_every(a.get("a_cada"), a.get("unidade"))
    if last is not None and not (dates.data_ok(str(last)) and last <= dates.today_br()):
        raise schema.ToolError("ultima_vez vale AAAA-MM-DD, até hoje.")
    items = restock.restock_items(cfg)
    r = next((x for x in items if text.norm(x["nome"]) == text.norm(name)), None)
    before, is_new = dict(r or {}), r is None
    if is_new:
        if len(items) >= 200:
            raise schema.ToolError("A Reposição chegou a 200 itens.")
        r = {"id": "r" + secrets.token_hex(4), "nome": name, "desde": dates.today_br(), "ritmo": a.get("no_ritmo_da_casa") is not False}
        cfg["reposicao"] = [*items, r]
    if (r.get("cada"), r.get("unidade")) != every:
        r["cada"], r["unidade"] = every
        r.pop("medido", None)
    for field, key in (("ritmo", "no_ritmo_da_casa"), ("entra", "entra_sozinho")):
        if a.get(key) is not None:
            r[field] = a[key] is True
    if last is not None:
        restock.restart(r, last)
    restock_rhythm.settle(cfg, r)
    if r == before:
        return f'{r["nome"]} já está na Reposição, {restock.every_txt(r)}.', None
    start = f"Pus {name} na Reposição, {restock.every_txt(r)}: volta" if is_new else f'{r["nome"]} agora volta {restock.every_txt(r)}: a próxima'
    return start + f" em {dates.br_date(restock.restock_next(r))}." + (" Entra na lista sozinho no dia." if r.get("entra") is True else ""), {"tipo": "repor", "produto": r["nome"], "item": dict(r)}


def read_every(number, unit):
    """(cada, unidade) do pedido; levanta ToolError."""
    try:
        n = int(number)
    except (TypeError, ValueError):
        n = 0
    kind = restock.RESTOCK_ARG.get(text.norm(str(unit or "dias")).replace(" ", ""))
    if not 1 <= n <= 365 or isinstance(number, bool) or not kind:
        raise schema.ToolError("a_cada vale de 1 a 365, e unidade, dias, semanas ou meses.")
    return n, kind


def _tool_restock_days(a, cfg, of):
    """O − e o + da linha (a página: restock_step). Em dias, de 1 a 365; a contagem continua do desde."""
    r = restock._restock_one(cfg, common._arg_text(a, "item"))
    n = a.get("dias")
    if isinstance(n, bool) or not isinstance(n, int) or not n or not -365 <= n <= 365:
        raise schema.ToolError("dias vale de -365 a 365 (sem o zero): os dias a mais, ou a menos com o sinal de menos.")
    current = (datetime.strptime(restock.restock_next(r), "%Y-%m-%d") - datetime.strptime(restock.restock_since(r), "%Y-%m-%d")).days
    if current + n > 365:
        raise schema.ToolError(f'{r["nome"]} volta {restock._restock_every(r)}: em dias, o intervalo vai até 365. Para mais, use economia_repor com semanas ou meses.')
    new_item = max(1, current + n)
    if new_item == current:
        return f'{r["nome"]} já volta a cada 1 dia: não fica abaixo disso.', None
    r["cada"], r["unidade"] = new_item, "dia"
    r.pop("medido", None)
    r["ritmo"] = False  # a pessoa disse o número
    return f'{r["nome"]} agora volta {restock._restock_every(r)}: a próxima em {dates.br_date(restock.restock_next(r))}.', {"tipo": "repor", "produto": r["nome"], "item": dict(r)}


def _tool_restocked(a, cfg, of):
    """O Já tenho da tela. por_mais_dias: o que há dura mais esses dias, e a contagem só volta a falar no dia; sem ele, está cheio, e ela recomeça."""
    r = restock._restock_one(cfg, common._arg_text(a, "item"))
    today, more = dates.today_br(), a.get("por_mais_dias")
    if more is not None:
        if isinstance(more, bool) or not isinstance(more, int) or not 1 <= more <= 365:
            raise schema.ToolError("por_mais_dias vale de 1 a 365.")
        r["adiado"] = (datetime.strptime(today, "%Y-%m-%d") + timedelta(days=more)).date().isoformat()
        return f'{r["nome"]}: dura mais {more} {"dia" if more == 1 else "dias"}; volta em {dates.br_date(r["adiado"])}.', {"tipo": "repor", "produto": r["nome"], "item": dict(r)}
    if r["desde"] == today and restock.times_of(r) == 1 and not restock.postponed(r):
        return f'A contagem de {r["nome"]} já começou hoje: volta em {dates.br_date(restock.restock_next(r))}.', None
    restock.restart(r, today)
    return f'{r["nome"]}: a contagem recomeçou hoje; volta em {dates.br_date(restock.restock_next(r))}.', {"tipo": "repor", "produto": r["nome"], "item": dict(r)}


def _tool_remove_restock(a, cfg, of):
    r = restock._restock_one(cfg, common._arg_text(a, "item"))
    cfg["reposicao"] = [x for x in cfg.get("reposicao") or [] if not (isinstance(x, dict) and (x.get("id") == r.get("id") or text.norm(x.get("nome")) == text.norm(r["nome"])))]
    return f"Tirado da Reposição: {r['nome']}.", common._redoes("tirar_da_reposicao", {"item": r["nome"]}, r["nome"])
