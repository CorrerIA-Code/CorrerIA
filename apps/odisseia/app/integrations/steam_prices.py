"""O preço de um jogo na Steam, na moeda do país da casa. A resposta dela (a IStoreBrowseService) traz o valor em centavos e o preço escrito («R$ 59,90», «59,99€»), sem o código
da moeda: quem diz é o sinal. Um sinal que não está aqui fica sem preço, para nenhum valor de fora aparecer em reais."""
import re

from shared import home_country

SIGNS = {"R$": "BRL", "€": "EUR", "£": "GBP", "$": "USD", "$USD": "USD", "CDN$": "CAD", "A$": "AUD", "Mex$": "MXN"}


def _whole(value):
    try:
        return int(value) if value is not None and not isinstance(value, bool) else None
    except (TypeError, ValueError):
        return None


def currency(written):
    """O código da moeda de um preço escrito; "" quando não se reconhece. Sem o preço escrito, só o Brasil se sabe."""
    sign = re.sub(r"[\d.,\s-]", "", str(written or ""))
    return SIGNS.get(sign, "") if sign else "BRL" if home_country.code() == "BR" else ""


def price(option):
    """{valor, moeda, corte} do best_purchase_option de um jogo, ou None."""
    option = option if isinstance(option, dict) else {}
    cents, before, coin = _whole(option.get("final_price_in_cents")), _whole(option.get("original_price_in_cents")), currency(option.get("formatted_final_price"))
    if cents is None or not coin:
        return None
    cut = _whole(option.get("discount_pct")) or (round(100 - 100 * cents / before) if before and before > cents else 0)
    return {"valor": cents / 100, "moeda": coin, "corte": max(0, min(100, cut))}
