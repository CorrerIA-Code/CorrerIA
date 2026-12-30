"""Quanto se gastou em cada conta, no débito ou no crédito, e quanto há investido nela: serve às metas e aos benefícios."""
from datetime import date

from services.accounts import accounts_map, cash_date
from services.cash_box import _watched_items
from services.investment_value import fix_values, today_value
from services.month_dates import _ym_plus
from services.number_text import _strip_accent, num
from services.recurring import close_cfg, comp_ym, end_comp, period_start
from services.statement_payment import _STATEMENT_PAY, is_statement_payment


def invested_in_account(c, bank_id, data, today=None):
    """Quanto a pessoa da conta tem investido no banco: os investimentos ligados à conta e, dos sem conta, os de um terceiro com o nome
    dela, senão os seus. Igual ao invested_in_account da tela."""
    invs = data.get("investimentos") or []
    trd = {_strip_accent(i.get("terceiro")) for i in invs if i.get("titular") == "terceiros"}
    p = _strip_accent(c.get("pessoa"))
    third_party = bool(p) and p in trd
    bank = next((b for b in data.get("bancos") or [] if b.get("id") == bank_id), {}) or {}
    of_bank = {k.get("id") for k in bank.get("contas") or [] if isinstance(k, dict)}
    ind, fix_up = data.get("indices", {}), fix_values(data)
    total = 0.0
    for i in invs:
        if i.get("banco") != bank_id:
            continue
        if i.get("conta") and i["conta"] in of_bank:
            ok = i["conta"] == c.get("id")
        elif third_party:
            ok = i.get("titular") == "terceiros" and _strip_accent(i.get("terceiro")) == p
        else:
            ok = i.get("titular") != "terceiros"
        if ok:
            total += today_value(i, ind, fix_up, today)
    return total


def card_expense(data, account_id, today=None, months=3):
    """O gasto médio por mês no cartão de crédito da conta (gastoCartao na tela); sem o cartão, None."""
    c = accounts_map(data).get(account_id)
    if not c or not c.get("cartao"):
        return None
    return account_expense(data, account_id, ["credito"], today, months)


GOAL_CARDS = ("debito", "credito")


def account_cards(c):
    """Os cartões que a conta tem: o débito (sem o «debito: false») e o crédito (com o cartão)."""
    if not c:
        return []
    return [x for x in GOAL_CARDS if (bool(c.get("cartao")) if x == "credito" else c.get("debito") is not False)]


def card_list(m):
    """A lista dos cartões de uma oportunidade. A de gasto guardada sem a lista é o crédito; a lista vazia é o Nenhum. Igual ao card_list
    da tela."""
    q = m.get("cartoes")
    return q if isinstance(q, list) else ["credito"] if m.get("tipo") == "gasto" else []


def goal_cards(m, c):
    """Os cartões de uma oportunidade, só os que a conta tem (goal_cards na tela)."""
    q = card_list(m)
    has = account_cards(c)
    return [x for x in GOAL_CARDS if x in q and x in has]


def on_cards(q):
    """«no débito», «no crédito», «no débito e no crédito» ou, sem cartão, «na conta» (on_cards na tela)."""
    q = ["credito"] if q is None else q
    if not q:
        return "na conta"
    return "no débito e no crédito" if "debito" in q and "credito" in q else "no débito" if "debito" in q else "no crédito"


def card_names(q):
    """Os cartões de uma oportunidade de investido (card_names na tela)."""
    q = q or []
    return "" if not q else "cartões de débito e crédito" if len(q) > 1 else "cartão de débito" if q[0] == "debito" else "cartão de crédito"


def _not_in_debit(l):
    return bool(l.get("ajuste") or l.get("aporte") or l.get("recorrencia") or l.get("vinculo") or l.get("desconto")
                or l.get("pagamento_fatura") is True or _STATEMENT_PAY.search(_strip_accent(l.get("descricao"))))


def account_expense(data, account_id, card_list, today=None, months=3):
    """O gasto médio por mês nos cartões escolhidos da conta, nos `meses` meses do caixa antes deste. Crédito: as compras (pelo vencimento
    da fatura), sem o pagamento da própria fatura; um estorno desconta. Débito: as despesas da conta fora do cartão, sem os fixos, os
    aportes, os ajustes, os descontos e o pagamento da fatura. Só os meses com algum gasto entram na média; sem nenhum, None. Igual ao
    expense_in_account da tela."""
    today = today or date.today()
    accounts = accounts_map(data)
    cred, deb = "credito" in card_list, "debito" in card_list
    cfg = close_cfg(data)
    ym = comp_ym(data, today, cfg)
    ini, end = period_start(data, _ym_plus(ym, -months), cfg), end_comp(data, _ym_plus(ym, -1), cfg)
    by_month = {}
    for l in _watched_items(data, ini, end):  # a compra de um mês cai na fatura até dois meses depois
        if l.get("conta") != account_id:
            continue
        if l.get("cartao"):
            if not cred or is_statement_payment(l, True):
                continue
            signal = -1 if l.get("tipo") == "receita" else 1
        else:
            if not deb or l.get("tipo") == "receita" or _not_in_debit(l):
                continue
            signal = 1
        dc = cash_date(l, accounts, data)
        if dc and ini <= dc <= end:
            m = comp_ym(data, dc, cfg)
            by_month[m] = by_month.get(m, 0.0) + signal * num(l.get("valor"))
    return round(sum(by_month.values()) / len(by_month), 2) if by_month else None
