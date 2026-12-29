"""A conta de luz pelo consumo e o câmbio do dia."""
from datetime import date

from services import aneel
from services import card_iof
from services import calc
from integrations import exchange_rates
from assistant import definitions_gerencia as definitions
from assistant import values_gerencia as values


def _cotacao_de(moedas, cod):
    c = (moedas or {}).get(cod) or {}
    if not c.get("valor"):
        raise definitions.ErroFerramenta(f"Sem a cotação do {exchange_rates.MOEDAS[cod][0].lower()} do Banco Central agora: diga o valor em reais.")
    return c


def _iof_txt(day=None):
    return calc.fmt_num(card_iof.rate(day or date.today().isoformat()), 2).rstrip("0").rstrip(",") + "%"


def _em_reais(a, moedas):
    """O lançamento dito em dólar, euro ou libra vira reais pela PTAX de hoje; a obs guarda o valor na moeda."""
    cod = exchange_rates.moeda(a.get("moeda"))
    if cod not in exchange_rates.MOEDAS:
        raise definitions.ErroFerramenta("moeda: USD, EUR ou GBP (em reais, não mande a moeda).")
    c = _cotacao_de(moedas, cod)
    v = values._valor(a.get("valor"))
    nota = f"{values._fmt_moeda(v, cod)} a R$ {calc.fmt_num(c['valor'], 4)} (Banco Central, {values._dm(c['data'])[:5]})"
    obs = values._texto(a.get("obs"), 400)
    return {**{k: x for k, x in a.items() if k != "moeda"}, "valor": round(v * c["valor"], 2), "obs": (obs + " · " if obs else "") + nota}


def texto_conta_de_luz(e, d):
    """A conta de luz do mês e, com a comparação ligada, se a luz por horário compensa (a ferramenta conta_de_luz)."""
    return "\n".join(x for x in (_luz_do_mes(e, d), _luz_por_hora(e.get("hora") or {})) if x)


def _luz_por_hora(h):
    c = h.get("conta")
    if not c:
        return h.get("erro") or ""
    dif, vale = abs(c["hora"] - c["hoje"]), aneel.veredito(c)
    meses = "no último mês inteiro" if c["meses"] == 1 else f"nos últimos {c['meses']} meses"
    return (f"Luz por horário (tarifa branca) na {h['nome']}: {'compensa' if vale == 'sim' else 'não compensa' if vale == 'nao' else 'dá quase na mesma'}. "
            f"Sairia por {values._brl(c['hora'])} {meses}, contra {values._brl(c['hoje'])} na tarifa de hoje: {values._brl(dif)} a {'menos' if c['hora'] < c['hoje'] else 'mais'}. A hora mais cara, das "
            f"{aneel.relogio(h['ini'])} às {aneel.relogio(h['ini'] + aneel.PONTA_MIN)} nos dias úteis, fica com {c['cara']}% do consumo.")


def _luz_do_mes(e, d):
    """O atual e o projetado da conta de luz do mês (quem lê o medidor é o server.py)."""
    if not e.get("ligado"):
        return "A conta de luz pelo consumo está desligada: liga em Mais › Configurações › Integrações › Conta de luz (o fixo, o medidor e o preço do kWh)."
    u = e.get("ultimo")
    if not u:
        return e.get("erro") or "Ainda não há consumo lido neste mês."
    fixo = next((r.get("descricao") for r in d.get("recorrencias", []) if r.get("id") == e.get("fixo")), "") or "o fixo"
    k = lambda v: calc.fmt_num(v, 1)  # noqa: E731
    out = [f"{fixo}, pelo consumo de energia deste mês:",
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


def texto_cambio(moedas, a):
    """As cotações de hoje e, com valor, a conversão (a ferramenta cambio; quem busca a PTAX é o server.py)."""
    if not moedas:
        raise definitions.ErroFerramenta("O Banco Central não respondeu agora: tente daqui a pouco.")
    linhas = [f"- {exchange_rates.MOEDAS[k][0]}: R$ {calc.fmt_num(moedas[k]['valor'], 4)} ({values._dm(moedas[k]['data'])})" for k in exchange_rates.MOEDAS if k in moedas]
    out = []
    if a.get("valor") is not None:
        v = values._valor(a.get("valor"))
        cod = exchange_rates.moeda(a.get("moeda") or "USD")
        if cod == "BRL":
            para = exchange_rates.moeda(a.get("para") or "USD")
            if para not in exchange_rates.MOEDAS:
                raise definitions.ErroFerramenta("para: USD, EUR ou GBP.")
            c = _cotacao_de(moedas, para)
            out.append(f"{values._brl(v)} são {values._fmt_moeda(v / c['valor'], para)} pela cotação de {values._dm(c['data'])}.")
        elif cod in exchange_rates.MOEDAS:
            c = _cotacao_de(moedas, cod)
            out.append(f"{values._fmt_moeda(v, cod)} são {values._brl(v * c['valor'])} pela cotação de {values._dm(c['data'])}.")
        else:
            raise definitions.ErroFerramenta("moeda: USD, EUR, GBP ou BRL.")
    out += ["Cotação de venda do Banco Central (PTAX):", *linhas]
    out.append(f"No cartão ou na conta global o valor sai um pouco diferente: o banco usa a cotação dele, e a compra com o cartão tem {_iof_txt()} de IOF.")
    return "\n".join(out)
