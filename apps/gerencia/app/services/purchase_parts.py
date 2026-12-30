"""As partes de uma compra dividida em categorias: juntar de novo numa só e achar a compra que já está no caixa."""
import re

from services.number_text import _r2, num

# A compra separada por categoria (a nota do mercado, do InventarIA): um lançamento para cada uma, todos com a mesma `compra`
PURCHASE_RE = re.compile(r"[A-Za-z0-9_-]{4,40}")
_PAYMENT = ("data", "conta", "cartao", "pago", "pago_em")


def parts_of_purchase(data, l):
    """Os lançamentos do mesmo pagamento: as partes da compra (na mesma parcela), com este. O purchase_parts da tela."""
    if not l.get("compra"):
        return [l]
    return [x for x in data.get("lancamentos", []) if x.get("compra") == l["compra"] and (x.get("parcela") or "") == (l.get("parcela") or "")]


def merge_purchase(ls):
    """Os lançamentos como o banco os vê: as partes de uma compra viram um só, com a soma, o nome e a categoria da maior, pago só com
    todas pagas e elas em `_partes`. O resto fica como está. O merge_purchase da tela."""
    groups, out = {}, []
    for l in ls:
        k = l.get("compra") and (l["compra"], l.get("parcela") or "")
        if not k:
            out.append([l])
        elif k in groups:
            groups[k].append(l)
        else:
            groups[k] = [l]
            out.append(groups[k])
    return [g[0] if len(g) == 1 else dict(max(g, key=lambda x: num(x.get("valor"))), valor=_r2(sum(num(x.get("valor")) for x in g)),
                                          pago=all(x.get("pago") for x in g), _partes=g) for g in out]


def match_purchase(data, l):
    """A compra é um pagamento só: o dia, a conta, o cartão e o pago de uma parte valem para as outras. O match_purchase da tela."""
    for x in parts_of_purchase(data, l):
        if x is l:
            continue
        if any((x.get(k) or "") != (l.get(k) or "") for k in ("data", "conta", "cartao")):
            x.pop("fatura", None)
        for k in _PAYMENT:
            if k in l:
                x[k] = l[k]
            else:
                x.pop(k, None)
