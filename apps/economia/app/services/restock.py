"""A Reposição: o que volta de tempos em tempos."""
import time
from datetime import datetime, timedelta

from data import config
from helpers import dates, text_economia as text
from integrations import inventory, purchases
from services import running_out
from assistant import schema


def restock_enabled(cfg, app):
    """Mais › Configurações › Opções › Reposição: cada app com a sua chave, desligada de início."""
    r = (cfg or {}).get("repor")
    return isinstance(r, dict) and r.get(app) is True


# ---------- a Reposição pelas ferramentas: a mesma conta da página (restock_upcoming) ----------
RESTOCK_UN = {"dia": ("dia", "dias"), "semana": ("semana", "semanas"), "mes": ("mês", "meses")}
UNIT_DAYS = {"dia": 1, "semana": 7, "mes": 30}
RESTOCK_ARG = {"dias": "dia", "dia": "dia", "semanas": "semana", "semana": "semana", "meses": "mes", "mes": "mes", "mês": "mes"}


def restock_items(cfg):
    """Os itens da Reposição que valem (como o normaliza da página): nome, cada (1 a 365), unidade e desde."""
    out = []
    for r in cfg.get("reposicao") or []:
        if not isinstance(r, dict) or not str(r.get("nome") or "").strip() or not dates.data_ok(str(r.get("desde") or "")):
            continue
        try:
            n = int(round(float(r.get("cada"))))
        except (TypeError, ValueError):
            n = 30
        r["cada"], r["unidade"] = (n if 1 <= n <= 365 else 30), (r.get("unidade") if r.get("unidade") in RESTOCK_UN else "dia")
        out.append(r)
    return out


def restock_since(r):
    """De onde o item conta: o desde dele ou, no que veio do InventarIA, a compra anotada lá depois (o Dura até menos a duração)."""
    read_data = inventory._inv_read() if r.get("origem") == "inventario" else None
    if read_data is None:
        return r["desde"]
    k = text.norm(r["nome"])
    already = inventory._INV_MEM["lido"].setdefault("achados", {})  # a busca pelo nome, uma vez por leitura
    c = already[k] if k in already else already.setdefault(k, purchases.consumable_of(r["nome"], read_data["itens"]))
    if not c or not c.get("dias") or not c.get("dura_ate"):
        return r["desde"]
    account = (datetime.strptime(c["dura_ate"], "%Y-%m-%d") - timedelta(days=c["dias"])).date().isoformat()
    return max(r["desde"], account) if account <= dates.today_br() else r["desde"]


def times_of(r):
    """Por quantos intervalos a última compra dura: quem levou 3 no lugar de 1 espera 3 vezes o tempo."""
    n = r.get("vezes")
    return n if isinstance(n, (int, float)) and not isinstance(n, bool) and 0 < n <= 999 else 1


def note_times(r, n):
    if n and n != 1:
        r["vezes"] = round(n, 3)
    else:
        r.pop("vezes", None)


def restart(r, day, times=1):
    """A contagem recomeça do dia: a compra, o Já tenho e o Pôr na lista."""
    r["desde"] = day
    r.pop("adiado", None)
    note_times(r, times)


def postponed(r):
    """Até quando o Já tenho «por mais uma semana» deixa o item quieto; "" sem isso."""
    until = str(r.get("adiado") or "")
    return until if dates.data_ok(until) and until > r["desde"] else ""


def restock_next(r, since=None):
    """Quando o item volta: de onde ele conta (ou do desde pedido) mais o intervalo, tantas vezes quantas a compra trouxe; os meses pelo calendário (o
    mesmo dia, ou o último do mês)."""
    if since is None and postponed(r):
        return r["adiado"]
    d = datetime.strptime(since or restock_since(r), "%Y-%m-%d").date()
    every = r["cada"] * times_of(r)
    if r["unidade"] != "mes" or every != int(every):  # um mês e meio não tem dia no calendário: 45 dias
        return (d + timedelta(days=int(every * UNIT_DAYS[r["unidade"]] + 0.5))).isoformat()
    m = d.month - 1 + int(every)
    year, month = d.year + m // 12, m % 12 + 1
    end = (datetime(year + month // 12, month % 12 + 1, 1) - timedelta(days=1)).day
    return f"{year:04d}-{month:02d}-{min(d.day, end):02d}"


def every_txt(r):
    """«a cada 19 dias, pelas últimas compras» quando o intervalo segue o ritmo da casa."""
    return _restock_every(r) + (", pelas últimas compras" if r.get("ritmo") is True and r.get("medido") is True else "")


def _restock_every(r):
    return f'a cada {r["cada"]} {RESTOCK_UN[r["unidade"]][1 if r["cada"] > 1 else 0]}'


def _restock_one(cfg, name):
    """O item da Reposição pelo nome: igual, ou o único que contém (ou está contido em) o nome dado."""
    items, k = restock_items(cfg), text.norm(name)
    findings = [r for r in items if text.norm(r["nome"]) == k] or [r for r in items if k in text.norm(r["nome"]) or text.norm(r["nome"]) in k]
    if len(findings) != 1:
        raise schema.ToolError((f'"{name}" não está na Reposição.' if not findings else f'"{name}" bate com mais de um item: ' + ", ".join(r["nome"] for r in findings) + ".")
                             + " Veja os nomes em economia_reposicao.")
    return findings[0]


# ---------- Os consumíveis do InventarIA que acabaram ou acabam em até RUNNING_OUT_DAYS dias, para o agora e o por_acabando (na página, o cartão
# Acabando no InventarIA: inv_running_out) ----------
RUNNING_OUT_DAYS = 7
_STORED_CONS = {"t": 0.0, "itens": None}


def restock_in_now(r, today):
    """O item da Reposição está acabando: vencido (de qualquer data), no dia ou até RUNNING_OUT_DAYS dias antes (running_out.is_ending)."""
    return running_out.is_ending(running_out.of_restock(r), today)


def _restock_when_txt(nxt, today):
    """«venceu em 12/12», «hora de repor», «repor amanhã» ou «repor em 19/12» (a mesma conta da página: restock_now_txt)."""
    if nxt < today:
        return f"venceu em {dates.br_date(nxt)[:5]}"
    tomorrow = (datetime.strptime(today, "%Y-%m-%d") + timedelta(days=1)).date().isoformat()
    return "hora de repor" if nxt == today else "repor amanhã" if nxt == tomorrow else f"repor em {dates.br_date(nxt)[:5]}"


def enabled_lists(cfg):
    return (cfg.get("opcoes") or {}).get("listas") is True


def _bought_from(l):
    """Os nomes já comprados nesta rodada da lista pronta `l` (até o Começar de novo)."""
    return {text.norm(k) for k in l.get("comprados") or [] if isinstance(k, str)}


def _names_in_list(cfg, target):
    """Os nomes (sem acento) do que está na lista: na lista pronta `alvo` ou, sem ela, na lista toda. O comprado nesta rodada da lista pronta não
    conta, como na página (in_sel_list)."""
    return {text.norm(config.name_of_item(i)) for i in cfg.get("lista") or []
            if config.name_of_item(i) and (not target or (isinstance(i, dict) and target["id"] in (i.get("listas") or [])))} - (_bought_from(target) if target else set())


def names_to_buy(cfg):
    """Os nomes do que está em alguma
    lista para comprar; o comprado nesta rodada em todas as dele, não (o will_buy da página)."""
    done = {l.get("id"): _bought_from(l) for l in cfg.get("listas") or [] if isinstance(l, dict)} if enabled_lists(cfg) else {}
    out = set()
    for i in cfg.get("lista") or []:
        k, ls = text.norm(config.name_of_item(i)), (i.get("listas") or [] if isinstance(i, dict) else [])
        if k and not (done and ls and all(k in done.get(l, ()) for l in ls)):
            out.add(k)
    return out


def left_to_buy(cfg):
    """Os nomes do que falta comprar, como no Roteiro da tela (left_to_buy): numa lista pronta, o que não está marcado
    nela, mesmo comprado hoje (o Começar de novo pede tudo outra vez); sem lista, o que não foi comprado hoje."""
    missing, today = names_to_buy(cfg), dates.today_br()
    ready = {l.get("id") for l in cfg.get("listas") or [] if isinstance(l, dict)} if enabled_lists(cfg) else set()
    return missing - {text.norm(config.name_of_item(i)) for i in cfg.get("lista") or []
                    if isinstance(i, dict) and today in (i.get("compras") or []) and not ready & set(i.get("listas") or [])}


def _stored_consumables():
    """Os consumíveis do InventarIA para o agora, que o CorrerIA relê a cada minuto: lidos de novo depois de 60 s."""
    if _STORED_CONS["itens"] is None or time.monotonic() - _STORED_CONS["t"] > 60:
        r = inventory.consumiveis_inventaria()
        _STORED_CONS.update(t=time.monotonic(), itens=r["itens"], aviso=r["aviso"])
    return _STORED_CONS["itens"]


def _turn_names(occasion):
    """Os nomes do que está no Para repor, também o do consumível do InventarIA que é cada um: com outro nome lá, o mesmo item apareceria
    nos dois cartões."""
    cons = (inventory._inv_read() or {}).get("itens") or []
    their_ones = [purchases.consumable_of(r["nome"], cons) for r in occasion if r.get("origem") == "inventario"]
    return {text.norm(r["nome"]) for r in occasion} | {text.norm(c["nome"]) for c in their_ones if c}


def running_out_consumables(cfg, items):
    """Dos consumíveis do InventarIA já lidos, os que acabaram ou acabam em até RUNNING_OUT_DAYS dias (o dura_ate), o mais perto
    primeiro; só com Consumíveis do InventarIA ligado."""
    if not restock_enabled(cfg, "inventario"):
        return []
    until = (datetime.strptime(dates.today_br(), "%Y-%m-%d") + timedelta(days=RUNNING_OUT_DAYS)).date().isoformat()
    return sorted((c for c in items or [] if isinstance(c, dict) and c.get("nome") and dates.data_ok(str(c.get("dura_ate") or "")) and c["dura_ate"] <= until),
                  key=lambda c: (c["dura_ate"], text.norm(c["nome"])))


def _runs_out_txt(until, today):
    """«acabou em 12/12», «acaba hoje», «acaba amanhã» ou «acaba em 19/12» (a mesma conta da página: inv_runs_out_txt)."""
    if until < today:
        return f"acabou em {dates.br_date(until)[:5]}"
    tomorrow = (datetime.strptime(today, "%Y-%m-%d") + timedelta(days=1)).date().isoformat()
    return "acaba hoje" if until == today else "acaba amanhã" if until == tomorrow else f"acaba em {dates.br_date(until)[:5]}"
