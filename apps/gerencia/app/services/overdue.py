"""As contas atrasadas: da mais velha sem pagar até ontem, por mais antiga que seja, até alguém pagar ou apagar. Para um aviso não virar uma
parede, as de mesmo nome contam juntas: doze meses de um aluguel que ninguém marcou são uma linha só."""
import re

from services import calc

OLDEST = "2000-01"  # uma data digitada errada (o ano 202) não vira milhares de meses


def first_month(d, today):
    """O mês (AAAA-MM) da conta mais velha que falta pagar; sem nenhuma, o de hoje. O first_open_month da tela."""
    now = today.isoformat()[:7]
    out = [str(l["data"])[:7] for l in d.get("lancamentos", []) if not l.get("pago") and not l.get("pulado") and calc.parse_data(l.get("data"))]
    done = {(l.get("recorrencia"), l.get("competencia")) for l in d.get("lancamentos", []) if l.get("recorrencia")}
    for r in d.get("recorrencias", []):
        ym = str(r.get("inicio") or "")
        if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", ym):
            continue
        while ym <= now and calc.active_in(r, ym):
            if (r.get("id"), ym) not in done:
                out.append(ym)
                break
            ym = calc._ym_plus(ym, calc.months_recurring(r))
    return max(OLDEST, min([*out, now]))


def total(d, today):
    """Quanto está atrasado: as contas e as faturas, sem o que sai junto com um recebimento (o desconto na fonte, a despesa ligada)."""
    from integrations import shared_data  # ele já usa o calc, que chama aqui
    month = first_month(d, today)
    late = [l for l in shared_data._instances(d, month, today.isoformat()[:7], only_open=True) if l["dc"] < today.isoformat()
            and not l.get("vinculo") and not l.get("desconto") and not l.get("ajuste") and (l.get("tipo") != "receita" or calc.reversal(l))]
    return max(0.0, round(sum(calc.num(l.get("valor")) * (-1 if calc.reversal(l) else 1) for l in late), 2))


def by_name(bills):
    """As contas atrasadas da list_items, juntas pelo nome: [{descricao, valor, desde, vezes, contas}], a de atraso mais velho primeiro."""
    out = {}
    for c in sorted(bills, key=lambda c: c["vencimento"]):
        g = out.setdefault(c["descricao"], {"descricao": c["descricao"], "valor": 0.0, "desde": c["vencimento"], "vezes": 0, "contas": []})
        g["valor"] = round(g["valor"] + c["valor"], 2)
        g["vezes"] += 1
        g["contas"].append(c)
    return list(out.values())


def since_text(day, today):
    """10/01, ou 10/01/2025 quando é de outro ano."""
    return f"{day[8:10]}/{day[5:7]}" + ("" if day[:4] == str(today.year) else f"/{day[:4]}")
