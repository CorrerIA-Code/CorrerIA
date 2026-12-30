"""As contas e os cartões: de quem é cada um, em que fatura cai uma compra, o dia em que ela sai do caixa e o que já foi pago."""
import calendar
import re
from datetime import date, timedelta

from services.month_dates import _month_date, recurring_date_ym
from services.number_text import _strip_accent, num, parse_data
from services.recurring import active_in


class Accounts(dict):
    """O accounts_map, com a primeira parcela de cada compra parcelada no cartão ({grupo: (a data, o número, o dia da compra)}),
    para o data_caixa. O first_installments da tela."""
    installments = {}


def _installment_num(l):
    m = re.match(r"(\d+)/\d+$", str(l.get("parcela") or ""))
    return int(m[1]) if m else None


def _first_installments(data):
    out = {}
    for l in data.get("lancamentos", []):
        g = l.get("grupo") if l.get("cartao") else None
        k, d = (_installment_num(l), parse_data(l.get("data"))) if g else (None, None)
        if k and d:
            was = out.get(g)
            # o dia da compra é o maior do grupo: a parcela de fevereiro de uma compra do dia 30 fica no 28
            day = max(d.day, was[2]) if was else d.day
            out[g] = (d, k, day) if not was or k < was[1] else (was[0], was[1], day)
    return out


def accounts_map(data):
    """Contas de cada banco, por id. Cada conta é de uma pessoa e pode ter cartão de crédito."""
    accounts = Accounts()
    accounts.installments = _first_installments(data)
    for b in data.get("bancos", []):
        for c in b.get("contas") or []:
            if isinstance(c, dict) and c.get("id"):
                accounts[c["id"]] = dict(c, banco=b.get("id"), banco_nome=b.get("nome", ""))
    return accounts


def invest_account(inv, banks, user_id=""):
    """A conta de um investimento: a escolhida; sem escolha, num banco com várias pessoas, a do terceiro dono dele, senão a de quem usa o
    app (ou a primeira). Igual ao invest_account da tela."""
    b = next((x for x in banks or [] if isinstance(x, dict) and x.get("id") == inv.get("banco")), None)
    cs = [c for c in (b or {}).get("contas") or [] if isinstance(c, dict) and c.get("id")]
    if inv.get("conta") and any(c["id"] == inv["conta"] for c in cs):
        return inv["conta"]
    if len(cs) <= 1:
        return cs[0]["id"] if cs else ""
    who = _strip_accent(inv.get("terceiro") if inv.get("titular") == "terceiros" else (user_id or "").split(" ")[0])
    return next((c for c in cs if who and _strip_accent(c.get("pessoa")) == who), cs[0])["id"]


def bank_and_person(inv, banks, user_id=""):
    """(o banco, de quem é a conta) de um investimento; a pessoa só quando o banco tem conta de mais de uma ("" senão)."""
    b = next((x for x in banks or [] if isinstance(x, dict) and x.get("id") == inv.get("banco")), None)
    if not b:
        return "", ""
    cs = [c for c in b.get("contas") or [] if isinstance(c, dict) and c.get("id")]
    k = next((c for c in cs if c["id"] == invest_account(inv, banks, user_id)), None) if len(cs) > 1 else None
    return b.get("nome", ""), (k or {}).get("pessoa") or ""


def invest_bank(inv, banks, user_id=""):
    """O banco de um investimento no card: com a pessoa da conta quando o banco tem mais de uma (Banco Azul · Ana).
    Igual ao invest_bank da tela."""
    b, p = bank_and_person(inv, banks, user_id)
    return b + (f" · {p}" if p else "")


def account_name(c):
    if not c:
        return ""
    return c.get("banco_nome", "") + (f" · {c['pessoa']}" if c.get("pessoa") else "")


def link_date(l, data):
    """Despesa ligada a um recebimento fixo (plano de saúde descontado do salário): o dia em que o recebimento
    daquele mês entra (o lançado, se já foi lançado; senão o dia do fixo). Igual ao link_date da tela."""
    r = next((x for x in data.get("recorrencias", []) if x.get("id") == l.get("vinculo")), None)
    ym = str(l.get("competencia") or l.get("data") or "")[:7]
    if not r or not re.fullmatch(r"\d{4}-\d{2}", ym):
        return None
    m = next((x for x in data.get("lancamentos", []) if x.get("recorrencia") == r.get("id") and x.get("competencia") == ym), None)
    if m and not m.get("pulado"):
        return parse_data(m.get("data"))
    return recurring_date_ym(r, ym) if active_in(r, ym) else None


def _closing_due(c):
    return int(num(c.get("fechamento")) or 1), int(num(c.get("vencimento")) or 10)


def _due_date(c, d, passed):
    """O vencimento da fatura de uma compra do dia `d`: a que fecha no mês dela ou, se o fechamento já passou, a seguinte."""
    close_day, due_d = _closing_due(c)
    return _month_date(d.year, d.month + (1 if passed else 0) + (1 if due_d <= close_day else 0), due_d)


def _did_close(c, d):
    # Num mês mais curto que o dia do fechamento (fecha 31, compra em 30/11), o último dia do mês é o do fechamento
    return d.day >= min(_closing_due(c)[0], calendar.monthrange(d.year, d.month)[1])


def statement_of(c, d, l=None, first=None):
    """O vencimento da fatura que pega a compra do dia `d` no cartão da conta `c`: do dia do fechamento em diante, a seguinte. As parcelas
    caem uma em cada fatura, e quem diz se é a do mês ou a seguinte é a primeira: o dia 30 vira 28 em fevereiro, e o fechamento do dia 31
    vira 30 em novembro. A parcela que mudou de dia à mão segue a data dela. Igual ao statement_of da tela."""
    k = _installment_num(l) if first else None
    if k:
        d0, k0, day = first
        if _month_date(d0.year, d0.month + k - k0, day) == d:
            return _due_date(c, d, _did_close(c, d0) if d0.day == day else day >= _closing_due(c)[0])
    return _due_date(c, d, _did_close(c, d))


def day_in_statement(c, dc, today):
    """O último dia, até hoje, que cai na fatura do cartão `c` que vence em `dc` (o day_in_statement da tela)."""
    for src in (min(dc, today), dc):
        for n in range(75):
            if statement_of(c, src - timedelta(days=n)) == dc:
                return src - timedelta(days=n)
    return dc


def cash_date(l, accounts, data=None):
    """Dia em que o dinheiro sai ou entra: no cartão, o vencimento da fatura que pega a compra (na paga, o da fatura em que foi
    paga); uma despesa ligada a um recebimento fixo, o dia em que ele entra (precisa dos dados em `data`)."""
    if data is not None and l.get("vinculo") and l.get("tipo") != "receita":
        dv = link_date(l, data)
        if dv:
            return dv
    d = parse_data(l.get("data"))
    if not l.get("cartao"):
        return d
    pays = parse_data(l.get("fatura")) if l.get("pago") else None
    if pays:
        return pays
    c = accounts.get(l.get("conta"))
    if not d or not c or not c.get("cartao"):
        return d
    return statement_of(c, d, l, getattr(accounts, "installments", {}).get(l.get("grupo")))


def paid_day(l, dc):
    """O dia em que um lançamento pago mexeu no saldo: o do caixa (`dc`) ou, pago antes do vencimento, o em que foi
    pago (pago_em). O mês, as categorias e a fatura seguem a data do caixa. O paid_day da tela."""
    p = parse_data(l.get("pago_em"))
    return min(dc, p) if dc and p else dc


def reversal(l):
    """Um recebimento no cartão: a compra devolvida, que desconta da fatura e não entra na conta. No que entrou e saiu do mês, é uma saída a menos. O
    is_reversal da tela."""
    return l.get("tipo") == "receita" and bool(l.get("cartao"))


def without_negative(ent, leaves):
    """(entrou, saiu): a saída que o estorno deixou negativa (ele maior que as compras) conta como entrada."""
    return (ent - leaves, 0.0) if leaves < 0 else (ent, leaves)


# Mudar o Fecha dia do cartão não mexe no que já foi pago: a compra paga guarda o vencimento da fatura em que ficou (fatura), e o que é pago
# antes de vencer guarda o dia (pago_em), para sair do saldo já. O salvar compara com o que estava gravado: só o que passou a pago, ou o
# pago que mudou de data, de conta ou de cartão, ganha a fatura de agora. Se ele chega com outra fatura que não a gravada, é o Desfazer, e
# vale ela.
def _paid_key(l):
    return str(l.get("data") or "")[:10], l.get("conta") or "", bool(l.get("cartao"))


def paid_for(data):
    """{id: (a data, a conta e o cartão; a fatura)} do que está pago."""
    return {l["id"]: (_paid_key(l), l.get("fatura") or "") for l in data.get("lancamentos", [])
            if l.get("pago") and isinstance(l.get("id"), str)}


def old_statements(data):
    """As compras pagas antes não diziam a fatura: ganham a da conta de então (sem olhar o fim do mês nem as
     parcelas), e nenhuma muda de mês."""
    accounts = accounts_map(data)
    for l in data.get("lancamentos", []):
        if l.get("pago") and l.get("cartao") and not l.get("fatura") and not l.get("pulado"):
            c, d = accounts.get(l.get("conta")), parse_data(l.get("data"))
            if d and c and c.get("cartao"):
                l["fatura"] = _due_date(c, d, d.day >= _closing_due(c)[0]).isoformat()


def stamp_paid(data, before, today=None):
    """Ao gravar: a fatura e o pago_em do que mudou desde `antes` (o paid_for do que estava gravado). O stamp_paid da tela."""
    today, accounts = today or date.today(), accounts_map(data)
    for l in data.get("lancamentos", []):
        if not l.get("pago") or l.get("pulado"):
            l.pop("fatura", None)
            l.pop("pago_em", None)
            continue
        was = before.get(l.get("id")) if isinstance(l.get("id"), str) else None
        if was and was[0] == _paid_key(l):
            if was[1] and not l.get("fatura"):  # a página aberta antes da atualização grava sem ela
                l["fatura"] = was[1]
            continue
        if not l.get("fatura") or (was and l["fatura"] == was[1]):
            l.pop("fatura", None)
            if l.get("cartao") and (accounts.get(l.get("conta")) or {}).get("cartao") and parse_data(l.get("data")):
                l["fatura"] = cash_date(l, accounts, data).isoformat()
        dc = cash_date(l, accounts, data)
        if dc and dc > today and not l.get("pago_em"):
            l["pago_em"] = today.isoformat()
