"""O cofrinho de cada criança. A mesada dos pontos do CronologIA cai aqui
quando o placar fecha; o que a criança gasta sai. O dinheiro de verdade continua com a casa: nada daqui entra no Caixa, nos
investimentos nem no patrimônio.

`cofrinhos` nos dados: [{"id", "nome", "quer": {"nome", "valor"}, "mov": [{"id", "data", "nome", "valor", "ref"?}]}]. O valor de um movimento é
positivo no que entra e negativo no que sai. O `ref` é o do CronologIA (o período e a pessoa): a mesma mesada mandada de novo não soma duas vezes. As
mesmas contas do saldoCofre e do faltaCofre do cash-flow.js."""
import re

from services import calc

MAX = 20


def _texto(x, n=60):
    return re.sub(r"\s+", " ", str(x or "")).strip()[:n]


def _reais(x):
    return round(calc.num(x), 2)


def limpar(lista):
    out, nomes = [], set()
    for c in lista[:MAX]:
        nome = _texto(c.get("nome"))
        if not nome or not c.get("id") or calc._sem_acento(nome) in nomes:
            continue
        nomes.add(calc._sem_acento(nome))
        q = c.get("quer") if isinstance(c.get("quer"), dict) else {}
        x = {"id": str(c["id"]), "nome": nome,
             "mov": [{"id": str(m.get("id") or f"cm-{k}"), "data": str(m["data"])[:10], "nome": _texto(m.get("nome")), "valor": _reais(m.get("valor")),
                      **({"ref": str(m["ref"])[:120]} if m.get("ref") else {})}
                     for k, m in enumerate(c["mov"] if isinstance(c.get("mov"), list) else []) if isinstance(m, dict) and calc.parse_data(m.get("data"))]}
        if _texto(q.get("nome")) and _reais(q.get("valor")) > 0:
            x["quer"] = {"nome": _texto(q["nome"]), "valor": _reais(q["valor"])}
        out.append(x)
    return out


def saldo(c):
    return round(sum(calc.num(m.get("valor")) for m in c.get("mov") or []), 2)


def achar(d, nome):
    k = calc._sem_acento(_texto(nome))
    return next((c for c in d.get("cofrinhos") or [] if k and calc._sem_acento(c.get("nome")) == k), None)


def resumo(d):
    """O que o CronologIA e o CorrerIA leem: [{nome, saldo, quer?, custa?, falta?}]."""
    out = []
    for c in d.get("cofrinhos") or []:
        x, q = {"nome": c["nome"], "saldo": saldo(c)}, c.get("quer")
        if q:
            x.update(quer=q["nome"], custa=q["valor"], falta=round(max(0, q["valor"] - x["saldo"]), 2))
        out.append(x)
    return out


def abrir(d, nome, uid):
    """O cofrinho da pessoa; o que não existe nasce aqui."""
    nome = _texto(nome)
    if not nome:
        raise ValueError("Diga de quem é o cofrinho.")
    c = achar(d, nome)
    if not c:
        if len(d.setdefault("cofrinhos", [])) >= MAX:
            raise ValueError(f"Já há {MAX} cofrinhos.")
        c = {"id": "co-" + uid(), "nome": nome, "mov": []}
        d["cofrinhos"].append(c)
    return c


def mexer(c, valor, nome, data, uid, ref=""):
    m = {"id": "cm-" + uid(), "data": data, "nome": _texto(nome) or ("Entrou" if valor > 0 else "Gastou"), "valor": _reais(valor)}
    if ref:
        m["ref"] = str(ref)[:120]
    c["mov"].append(m)
    return m


def receber(d, corpo, hoje, uid):
    """A mesada que o CronologIA manda: {pessoa, valor, nome, data, ref}. O valor 0 só abre o cofrinho. Devolve o cofrinho."""
    valor, ref, data = _reais(corpo.get("valor")), _texto(corpo.get("ref"), 120), calc.parse_data(corpo.get("data")) or hoje
    if valor < 0 or valor > 1e6:
        raise ValueError("Valor inválido.")
    c = abrir(d, corpo.get("pessoa"), uid)
    if valor and not (ref and any(m.get("ref") == ref for m in c["mov"])):
        mexer(c, valor, corpo.get("nome") or "Mesada", min(data, hoje).isoformat(), uid, ref)
    return c
