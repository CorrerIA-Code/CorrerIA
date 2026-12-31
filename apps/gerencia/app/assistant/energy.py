"""A conta de luz pelo consumo e o câmbio do dia."""
from datetime import date

from services import aneel, peak_hours
from services import card_iof
from services import calc
from integrations import exchange_rates
from assistant import definitions_gerencia as definitions
from assistant import values_gerencia as values
from shared.text_sizes import TEXT


def _quote_of(currencies, code_id):
    c = (currencies or {}).get(code_id) or {}
    if not c.get("valor"):
        raise definitions.ToolError(f"Sem a cotação do {exchange_rates.CURRENCIES[code_id][0].lower()} do Banco Central agora: diga o valor em reais.")
    return c


def _iof_txt(day=None):
    return calc.fmt_num(card_iof.rate(day or date.today().isoformat()), 2).rstrip("0").rstrip(",") + "%"


def _in_brl(a, currencies):
    """O lançamento dito em dólar, euro ou libra vira reais pela PTAX de hoje, também o total de uma compra em parcelas; a obs guarda o valor na moeda."""
    code_id = exchange_rates.currency(a.get("moeda"))
    if code_id not in exchange_rates.CURRENCIES:
        raise definitions.ToolError("moeda: USD, EUR ou GBP (em reais, não mande a moeda).")
    c = _quote_of(currencies, code_id)
    v = values._value(a.get("valor"))
    note = f"{values._fmt_currency(v, code_id)} a R$ {calc.fmt_num(c['valor'], 4)} (Banco Central, {values._dm(c['data'])[:5]})"
    obs = values._text(a.get("obs"), TEXT)
    total = {} if a.get("valor_total") is None else {"valor_total": round(values._value(a["valor_total"], "valor_total") * c["valor"], 2)}
    return {**{k: x for k, x in a.items() if k != "moeda"}, "valor": round(v * c["valor"], 2), **total, "obs": (obs + " · " if obs else "") + note}


def electricity_bill_text(e, d):
    """A conta de luz do mês e, com a comparação ligada, se a luz por horário compensa (a ferramenta conta_de_luz)."""
    return "\n".join(x for x in (_month_electricity(e, d), _electricity_per_hour(e.get("hora") or {})) if x)


def _electricity_per_hour(h):
    c = h.get("conta")
    if not c:
        return h.get("erro") or ""
    diff, is_valid = abs(c["hora"] - c["hoje"]), aneel.verdict(c)
    months = "no último mês inteiro" if c["meses"] == 1 else f"nos últimos {c['meses']} meses"
    return (f"Luz por horário (tarifa branca) na {h['nome']}: {'compensa' if is_valid == 'sim' else 'não compensa' if is_valid == 'nao' else 'dá quase na mesma'}. "
            f"Sairia por {values._brl(c['hora'])} {months}, contra {values._brl(c['hoje'])} na tarifa de hoje: {values._brl(diff)} a {'menos' if c['hora'] < c['hoje'] else 'mais'}. A hora mais cara, das "
            f"{aneel.clock(h['ini'])} às {aneel.clock(h['ini'] + peak_hours.length())} nos dias úteis, fica com {c['cara']}% do consumo.")


def _month_electricity(e, d):
    """O atual e o projetado da conta de luz do mês (quem lê o medidor é o server.py)."""
    if not e.get("ligado"):
        return "A conta de luz pelo consumo está desligada: liga em Mais › Configurações › Integrações › Conta de luz (o fixo, o medidor e o preço do kWh)."
    u = e.get("ultimo")
    if not u:
        return e.get("erro") or "Ainda não há consumo lido neste mês."
    recurring = next((r.get("descricao") for r in d.get("recorrencias", []) if r.get("id") == e.get("fixo")), "") or "o fixo"
    k = lambda v: calc.fmt_num(v, 1)  # noqa: E731
    out = [f"{recurring}, pelo consumo de energia deste mês:",
           f"- Até hoje (dia {u['dia']} de {u['dias']}): {k(u['kwh'])} kWh, {values._brl(u['atual'])}",
           f"- Projeção do mês: {k(u['kwh_projetado'])} kWh, {values._brl(u['projetado'])}",
           f"Conta: kWh × R$ {calc.fmt_num(e.get('preco') or 0, 4)}" + (f" + {calc.fmt_num(e.get('extra') or 0, 0)}%" if e.get("extra") else "") + "."]
    out.append("O fixo deste mês já está pago: o valor dele não muda." if u.get("pago") else "O fixo deste mês fica com a projeção até ser pago.")
    b = e.get("bandeira")
    if b:
        out.append(f"Bandeira deste mês: {b['nome']}" + (f", {values._brl(round(b['valor'] * 100, 4))} a mais a cada 100 kWh." if b.get("valor") else ", sem custo a mais."))
    if e.get("erro"):
        out.append(e["erro"])
    return "\n".join(out)


def exchange_text(currencies, a):
    """As cotações de hoje e, com valor, a conversão (a ferramenta cambio; quem busca a PTAX é o server.py)."""
    if not currencies:
        raise definitions.ToolError("O Banco Central não respondeu agora: tente daqui a pouco.")
    rows = [f"- {exchange_rates.CURRENCIES[k][0]}: R$ {calc.fmt_num(currencies[k]['valor'], 4)} ({values._dm(currencies[k]['data'])})" for k in exchange_rates.CURRENCIES if k in currencies]
    out = []
    if a.get("valor") is not None:
        v = values._value(a.get("valor"))
        code_id = exchange_rates.currency(a.get("moeda") or "USD")
        if code_id == "BRL":
            to = exchange_rates.currency(a.get("para") or "USD")
            if to not in exchange_rates.CURRENCIES:
                raise definitions.ToolError("para: USD, EUR ou GBP.")
            c = _quote_of(currencies, to)
            out.append(f"{values._brl(v)} são {values._fmt_currency(v / c['valor'], to)} pela cotação de {values._dm(c['data'])}.")
        elif code_id in exchange_rates.CURRENCIES:
            c = _quote_of(currencies, code_id)
            out.append(f"{values._fmt_currency(v, code_id)} são {values._brl(v * c['valor'])} pela cotação de {values._dm(c['data'])}.")
        else:
            raise definitions.ToolError("moeda: USD, EUR, GBP ou BRL.")
    out += ["Cotação de venda do Banco Central (PTAX):", *rows]
    out.append(f"No cartão ou na conta global o valor sai um pouco diferente: o banco usa a cotação dele, e a compra com o cartão tem {_iof_txt()} de IOF.")
    return "\n".join(out)
