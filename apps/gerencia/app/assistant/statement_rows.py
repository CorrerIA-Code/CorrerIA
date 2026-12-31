"""As linhas do extrato de um banco diante do que já está no caixa: qual lançamento daqui é cada uma, e qual é o pagamento da fatura do cartão.
As mesmas regras da conferência na tela (o findInApp e o paidStatement do web/screens/ai-reader.js)."""
import re
from datetime import date
from datetime import timedelta

from integrations import shared_data
from services import calc
from services import yearly_bills

# Pelo nome (a fatura do celular não é essa) ou pelo total de uma fatura daqui
RE_PAID_STATEMENT = re.compile(r"^(pag\w*|pgto) (da |de )?fatura$|\b(pag\w*|pgto|gastos|deb\w*)\b.*\bcartao (de )?cred|\bfatura\b.*\bcartao\b")
COMMON_NAME = {"conta", "boleto", "fatura", "mensal", "pagamento", "parcela", "cartao"}


def _day(l):
    return calc.parse_data(l.get("data"))


def _drawing(number):
    """O jeito do número que o banco dá: dois com o mesmo jeito e diferentes são dois lançamentos."""
    return re.sub(r"[0-9a-f]", "0", str(number), flags=re.I)


def _far(l, it):
    return abs(((_day(l) or date.today()) - _day(it)).days)


def _same_id(l, it):
    return bool(it["id_banco"]) and l.get("id_banco") == it["id_banco"]


def _other_id(l, it):
    return bool(it["id_banco"] and l.get("id_banco")) and not _same_id(l, it) and _drawing(l["id_banco"]) == _drawing(it["id_banco"])


def _same_entry(l, it, until):
    missing = abs(calc.num(l.get("valor")) - it["valor"])
    if l.get("tipo") != it["tipo"]:
        return False
    if _same_id(l, it):
        return missing < 0.01 or _far(l, it) <= 5
    occasion = bool(it["parcelas_total"]) and l.get("parcela") == f"{it['parcela_atual']}/{it['parcelas_total']}"
    names = [calc._strip_accent(x.get("descricao"))[:4] for x in (l, it)]
    return missing < (0.105 if occasion else 0.01) and names[0] == names[1] and not _other_id(l, it) and _far(l, it) <= (20 if occasion else until)


def _inner_name(l, it):
    """O nome da casa dentro do que o banco escreveu: «Energia do sítio» em «DEB AUT ENERGIA ELETRICA»."""
    row = calc.description_key(it["descricao"])
    return any(len(p) > 3 and p not in COMMON_NAME and p in row for p in calc.description_key(l.get("descricao")).split())


def _waits(l):
    return not l.get("pago") and not l.get("cartao")


def _entries(d, its):
    """O que há no caixa em volta destas linhas: os lançamentos, com a compra separada numa linha só, e os fixos ainda não lançados."""
    posted, days = [l for l in d.get("lancamentos", []) if not l.get("pulado")], [_day(i) for i in its]
    real = {id(l) for l in posted}
    virtual = [l for l in calc.period_instances(d, min(days) - timedelta(days=100), max(days) + timedelta(days=45)) if id(l) not in real and not l.get("desconto")]
    return calc.merge_purchase(posted) + virtual


def paid_statements(d, its, accounts):
    """As linhas do extrato da conta que pagam a fatura do cartão ({_k}): com o cartão aqui, as compras já contam."""
    if not its or not any(c.get("cartao") for c in accounts.values()):
        return set()
    totals = {}
    for l in _entries(d, its):
        due = calc.cash_date(l, accounts, d) if l.get("cartao") and (accounts.get(l.get("conta")) or {}).get("cartao") else None
        if due:
            k = (l["conta"], due)
            totals[k] = totals.get(k, 0) + (-1 if l.get("tipo") == "receita" else 1) * calc.num(l.get("valor"))
    return {i["_k"] for i in its if i["tipo"] == "despesa" and (
        RE_PAID_STATEMENT.search(calc._strip_accent(i["descricao"]))
        or any(abs(t - i["valor"]) < 0.01 and abs((due - _day(i)).days) <= 10 for (_, due), t in totals.items()))}


def find_here(d, its, on_card, account):
    """{_k: (o lançamento daqui, se ele ainda espera a baixa)}. Cada linha procura o dela, e cada lançamento explica uma linha só (duas compras iguais
    no mesmo dia são duas). Na ordem: o id do banco; o nome e o valor, no dia e até 2 dias; só o valor, com outro nome (o banco escreve «PAG
    BOLETO NET», a casa, «Internet»), até 3 dias, ou até 10 no fixo e no que está a pagar; e o fixo que muda de valor (a luz), pelo nome."""
    if not its:
        return {}
    ls, used, out = _entries(d, its), set(), {}

    def serve(l, it):
        return l.get("tipo") == it["tipo"] and bool(l.get("cartao")) == on_card and not (account and l.get("conta") and l["conta"] != account) and not _other_id(l, it)

    def almost(l, it):
        v = calc.num(l.get("valor"))
        return v <= 0 or v * 0.6 < it["valor"] < v * 1.7
    rules = (
        lambda l, it: _same_id(l, it) and _same_entry(l, it, 5),
        lambda l, it: _same_entry(l, it, 0),
        lambda l, it: _same_entry(l, it, 2),
        lambda l, it: serve(l, it) and abs(yearly_bills._net_pay(l) - it["valor"]) < 0.01 and _far(l, it) <= (10 if l.get("recorrencia") or _waits(l) else 3),
        lambda l, it: (bool(l.get("recorrencia")) and l.get("tipo") == "despesa" and _waits(l) and almost(l, it) and serve(l, it) and _inner_name(l, it) and _far(l, it) <= 10),
    )
    for rule in rules:
        for it in its:
            if it["_k"] in out:
                continue
            l = min((x for x in ls if id(x) not in used and rule(x, it)), key=lambda x, it=it: _far(x, it), default=None)
            if l is None:
                continue
            used.add(id(l))
            out[it["_k"]] = (l, _waits(l) and not shared_data.is_contribution(d, l) and it["situacao"] != "pendente")
    return out
