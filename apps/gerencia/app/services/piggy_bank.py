"""O cofrinho de cada criança. A mesada dos pontos do CronologIA cai aqui quando o placar fecha; o que a criança gasta sai. O dinheiro de
verdade continua com a casa: nada daqui entra no Caixa, nos investimentos nem no patrimônio.

`cofrinhos` nos dados: [{"id", "nome", "quer": {"nome", "valor"}, "mov": [{"id", "data", "nome", "valor", "ref"?}]}]. O valor de um
movimento é positivo no que entra e negativo no que sai. O `ref` é o do CronologIA (o período e a pessoa): a mesma mesada mandada de novo
não soma duas vezes. As mesmas contas do vault_balance e do missing_vault da tela."""
import re

from services import calc

MAX = 20


def _text(x, n=60):
    return re.sub(r"\s+", " ", str(x or "")).strip()[:n]


def _brl(x):
    return round(calc.num(x), 2)


def clear(item_list):
    out, names = [], set()
    for c in item_list[:MAX]:
        name = _text(c.get("nome"))
        if not name or not c.get("id") or calc._strip_accent(name) in names:
            continue
        names.add(calc._strip_accent(name))
        q = c.get("quer") if isinstance(c.get("quer"), dict) else {}
        x = {"id": str(c["id"]), "nome": name,
             "mov": [{"id": str(m.get("id") or f"cm-{k}"), "data": str(m["data"])[:10], "nome": _text(m.get("nome")), "valor": _brl(m.get("valor")),
                      **({"ref": str(m["ref"])[:120]} if m.get("ref") else {})}
                     for k, m in enumerate(c["mov"] if isinstance(c.get("mov"), list) else []) if isinstance(m, dict) and calc.parse_data(m.get("data"))]}
        if _text(q.get("nome")) and _brl(q.get("valor")) > 0:
            x["quer"] = {"nome": _text(q["nome"]), "valor": _brl(q["valor"])}
        out.append(x)
    return out


def balance(c):
    return round(sum(calc.num(m.get("valor")) for m in c.get("mov") or []), 2)


def find(d, name):
    k = calc._strip_accent(_text(name))
    return next((c for c in d.get("cofrinhos") or [] if k and calc._strip_accent(c.get("nome")) == k), None)


def summary(d):
    """O que o CronologIA e o CorrerIA leem: [{nome, saldo, quer?, custa?, falta?}]."""
    out = []
    for c in d.get("cofrinhos") or []:
        x, q = {"nome": c["nome"], "saldo": balance(c)}, c.get("quer")
        if q:
            x.update(quer=q["nome"], custa=q["valor"], falta=round(max(0, q["valor"] - x["saldo"]), 2))
        out.append(x)
    return out


def open_(d, name, uid):
    """O cofrinho da pessoa; o que não existe nasce aqui."""
    name = _text(name)
    if not name:
        raise ValueError("Diga de quem é o cofrinho.")
    c = find(d, name)
    if not c:
        if len(d.setdefault("cofrinhos", [])) >= MAX:
            raise ValueError(f"Já há {MAX} cofrinhos.")
        c = {"id": "co-" + uid(), "nome": name, "mov": []}
        d["cofrinhos"].append(c)
    return c


def touch(c, value, name, data, uid, ref=""):
    m = {"id": "cm-" + uid(), "data": data, "nome": _text(name) or ("Entrou" if value > 0 else "Gastou"), "valor": _brl(value)}
    if ref:
        m["ref"] = str(ref)[:120]
    c["mov"].append(m)
    return m


def receive(d, body, today, uid):
    """A mesada que o CronologIA manda: {pessoa, valor, nome, data, ref}. O valor 0 só abre o cofrinho. Devolve o cofrinho."""
    value, ref, data = _brl(body.get("valor")), _text(body.get("ref"), 120), calc.parse_data(body.get("data")) or today
    if value < 0 or value > 1e6:
        raise ValueError("Valor inválido.")
    c = open_(d, body.get("pessoa"), uid)
    if value and not (ref and any(m.get("ref") == ref for m in c["mov"])):
        touch(c, value, body.get("nome") or "Mesada", min(data, today).isoformat(), uid, ref)
    return c
