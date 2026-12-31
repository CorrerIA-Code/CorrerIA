"""A quantidade de um papel da bolsa ou de um fundo com cota. O valor deles é a quantidade vezes a cotação, e cada cotação nova refaz a conta: o dinheiro que entra ou sai
muda a quantidade junto, ou sumiria do investimento. A mesma conta do investment-quantity.js da tela."""
from integrations import stock_quotes
from services import calc


def follows_quote(inv):
    """O valor deste investimento acompanha uma cotação que já chegou?"""
    quote = inv.get("cotacao") if isinstance(inv.get("cotacao"), dict) else {}
    if not calc.num(quote.get("preco")) > 0:
        return False
    return bool(stock_quotes.clean_ticker(inv.get("ticker"))) if inv.get("tipo") in stock_quotes.KINDS else inv.get("tipo") == "fundo" and bool(inv.get("cnpj"))


def move(inv, diff, to=None):
    """Muda a quantidade de quem teve o valor mudado em diff reais: para to ou, sem ela, pela última cotação. Devolve quanto ela andou."""
    if not follows_quote(inv):
        return 0.0
    places = 8 if inv.get("tipo") == "fundo" else 6
    before = calc.num(inv.get("qtd"))
    inv["qtd"] = round(max(0.0, before + diff / inv["cotacao"]["preco"] if to is None else to), places)
    return round(inv["qtd"] - before, places)


def back(inv, entry):
    """Para onde a quantidade volta quando o aporte sai do investimento: o que ele somou ou, sem isso anotado, None (pela última cotação)."""
    return None if entry.get("aplicado_qtd") is None else calc.num(inv.get("qtd")) - calc.num(entry["aplicado_qtd"])


def moved_text(inv, before):
    """Para a resposta da IA: de quanto para quanto foi a quantidade, e que o número certo é o do extrato."""
    now = calc.num(inv.get("qtd"))
    if not follows_quote(inv) or now == before:
        return ""
    unit = "cotas" if inv.get("tipo") == "fundo" else "de " + inv["ticker"]
    text = lambda n: f"{n:.4f}".rstrip("0").rstrip(".").replace(".", ",")  # noqa: E731
    return (f" Pela última cotação, a quantidade foi de {text(before)} para {text(now)} {unit}. Pergunte quanto diz o extrato; se for outro número, mande gerencia_atualizar_investimento "
            f"com o id {inv.get('id')} e a quantidade.")
