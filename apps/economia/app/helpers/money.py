"""Preços, quantidades e descontos."""
import math
import re

from helpers import text_economia as text


def qty_ok(v):
    """A quantidade de uma medida (sem arredondar: 3,5 g são 0,0035 kg), ou None."""
    try:
        q = float(v)
    except (TypeError, ValueError):
        return None
    return q if q > 0 else None


# Abaixo disto não é preço, é o R$ 0,01 que a loja põe no produto que não está à venda
MIN_PRICE = 0.10


THOUSANDS = re.compile(r"[1-9]\d{0,2}(?:\.\d{3})+")  # «R$ 1.299» é mil duzentos e noventa e nove
ONE_NUMBER = re.compile(r"[.,]?\d[\d.,]*")
# O que não é o preço num texto com mais de um número: a parcela («em 3x de R$ 10,00»), a porcentagem e o preço de antes («de R$ 12,90»)
NOT_THE_PRICE = (re.compile(r"\b\d+\s*x\s*(?:de\s*)?(?:R\$\s*)?\d[\d.,]*", re.I), re.compile(r"\d[\d.,]*\s*%"), re.compile(r"\b(?:de|era|antes)\b:?\s*(?:R\$\s*)?\d[\d.,]*", re.I))
THE_PRICE = tuple(re.compile(r, re.I) for r in (r"\bpor\s*(?:R\$\s*)?(\d[\d.]*,\d\d|\d+\.\d\d)(?!\d)", r"(?<![\d.,])(\d[\d.]*,\d\d|\d+\.\d\d)(?!\d)", r"R\$\s*(\d[\d.,]*)", r"\bpor\s*(\d[\d.,]*)"))


def _written_number(v, price):
    """O número de um texto: o primeiro ou, num preço com mais de um («Leve 3 por 9,99», «de R$ 12,90 por R$ 9,99»), o que é o preço."""
    if price:
        v = " ".join(v.split())
        v = re.sub(r"(?<=\d)\s+(?=\d{3}\b)", ".", re.sub(r"(?<=\d)\s+,(?=\d)", ",", v))  # «1 299,90»
        if len(ONE_NUMBER.findall(v)) > 1:
            v = NOT_THE_PRICE[0].sub(" ", v)
            for other in NOT_THE_PRICE[1:]:
                v = other.sub(" ", v) if ONE_NUMBER.search(other.sub(" ", v)) else v
            v = next((m[1] for m in (shape.search(v) for shape in THE_PRICE) if m), v)
    found = ONE_NUMBER.search(v)
    return found[0].rstrip(".,") if found else ""


def number(v, price=True):
    """price: num preço, os três números depois do ponto são o milhar; numa nota ou numa distância, não."""
    if isinstance(v, str):  # "R$ 12,90", "1.299,90", "R$ 1.299"
        v = _written_number(v, price)
        if "," in v or price and THOUSANDS.fullmatch(v):
            v = v.replace(".", "").replace(",", ".")
    try:
        n = round(float(v), 2)
    except (TypeError, ValueError):
        return None
    return n if n > 0 else None


def shipping_ok(v):
    if isinstance(v, str):  # "R$ 9,90", "9,90", "Grátis"
        if text.norm(v) in ("gratis", "frete gratis", "gratuito", "frete gratuito"):
            return 0.0
        if v.strip().startswith("-"):
            return None
        v = re.sub(r"[^\d,.]", "", v)
        if "," in v or THOUSANDS.fullmatch(v):
            v = v.replace(".", "").replace(",", ".")
    try:
        n = round(float(v), 2)
    except (TypeError, ValueError):
        return None
    return n if n >= 0 else None


def item_shipping(v):
    """Frete de um preço online: número, ou "carrinho" quando a loja só mostra a taxa no carrinho. None: sem frete."""
    if isinstance(v, str) and text.norm(v) in ("carrinho", "no carrinho", "a ver", "a confirmar", "frete no carrinho"):
        return "carrinho"
    return shipping_ok(v)


def integer(v):
    try:
        n = int(round(float(v)))
    except (TypeError, ValueError):
        return None
    return n if n >= 0 else None


def total_value(v, partner=False):
    """Preço de um item da lista: número (loja), {preco, clube} (loja com clube) ou {preco, frete} (online)."""
    if isinstance(v, dict):
        price = number(v.get("preco"))
        club = number(v.get("clube"))
        if partner and club and (not price or club < price):
            price = club
        return round(price + (shipping_ok(v.get("frete")) or 0), 2) if price else None
    return number(v)


def desc_key(name):
    """A chave
    do desconto pelo nome, para a loja que ainda não tem a rede (o marketplace que a busca não trouxe, a loja posta à mão)."""
    return "nome:" + text.norm(name)


def discount_pct(cfg, network, name=None):
    """O desconto de
    Mais › Lojas › Desconto, em %, de 0,5 a 50; 0 sem desconto. Sem um pela rede, o do nome (`desc_key`)."""
    ds = cfg.get("descontos") if isinstance(cfg.get("descontos"), dict) else {}
    for k in (network, desc_key(name) if name else None):
        d = ds.get(k) if k and isinstance(ds.get(k), dict) else {}
        pct = number(d.get("pct"))
        if pct and 0.5 <= pct <= 50:
            return pct
    return 0


def half_up(cents):
    """Centavos inteiros: o meio sobe, como na tela (o round do Python vai para o par, e 7,275 virava 7,27)."""
    return math.floor(cents + 0.5)


def discounted(price, pct):
    """O preço com o desconto fixo da loja, a conta do withDiscount da tela: em centavos inteiros, para o meio centavo ser meio mesmo."""
    return half_up(half_up(price * 100) * (10000 - half_up(pct * 100)) / 10000) / 100


def store_value(cfg, network, v, partner=False, name=None):
    """O valor_total com o desconto fixo da loja: sai do preço, o frete fica."""
    total = total_value(v, partner)
    pct = discount_pct(cfg, network, name)
    if not total or not pct:
        return total
    shipping = (shipping_ok(v.get("frete")) or 0) if isinstance(v, dict) else 0
    return round(discounted(round(total - shipping, 2), pct) + shipping, 2)


def cost_of(total, v, n=1):
    """Quanto dão n unidades nesta loja, a conta do costOf da tela: online, o frete é um só por pedido, e não um por unidade (o total é o de uma,
    com o frete dela)."""
    return round(total * n - ((shipping_ok(v.get("frete")) or 0) if isinstance(v, dict) else 0) * (n - 1), 2)


def qty_price(p, n=0):
    """O preço de uma loja na lista: o das unidades todas (o total do list_data), ou o de uma, quando é uma só. Com n, diz de quantas."""
    return br_price(p.get("total") or p["preco"]) + (f" as {n} unidades" if n and p.get("total") else "")


def unit_price(p, n=1):
    """O preço de cada uma, com a parte dela do frete, que é um só no pedido (o eachOf da tela)."""
    return half_up(half_up(p["total"] * 100) / n) / 100 if p.get("total") else p["preco"]


def similar_txt(p):
    """Num Parecido, diz que é um: a loja não tem o produto certo."""
    return " de um parecido" if p.get("parecido") else ""


# O Buscar o preço a cada, o Encontrar lojas a cada e o Procurar os benefícios a cada (comb_cada, lojas_cada e ben_cada), em dias; 0 é
# Nunca. Qualquer número até este; as opções prontas ficam na tela
EVERY_LIMIT = 365
RADIUS_MAX = 100  # km da casa até as lojas de perto: quem mora no sítio compra longe


def home_radius(cfg):
    """Até quantos km da casa vão as lojas de perto."""
    try:
        radius = float((cfg or {}).get("raio_km") or 2)
    except (TypeError, ValueError):
        return 2.0
    return radius if radius == radius else 2.0


COUNT_LIMIT = 200  # o maior número num campo de quantos por vez (services/options.py); mais que isso é Sem limite


UNITS = {**dict.fromkeys(("l", "lt", "lts", "litro", "litros"), ("L", 1)), **dict.fromkeys(("ml", "mls"), ("L", 0.001)),
         **dict.fromkeys(("kg", "kgs", "quilo", "quilos", "kilo", "kilos"), ("kg", 1)), **dict.fromkeys(("g", "gr", "grs", "grama", "gramas"), ("kg", 0.001)),
         **dict.fromkeys(("un", "und", "unid", "unidade", "unidades"), ("un", 1)), **dict.fromkeys(("m", "mt", "mts", "metro", "metros"), ("m", 1))}


def measurement(q, u):
    """Quantidade numa unidade comum: litro, quilo, unidade ou metro."""
    try:
        q = float(q)
    except (TypeError, ValueError):
        return None
    f = UNITS.get(str(u or "").strip().lower().rstrip("."))
    if not f or not (0 < q < 100000):
        return None
    return round(q * f[1], 4), f[0]


def same_size(qa, qb):
    return abs(qa - qb) <= qb * 0.01


def _cents(v):
    n = number(v)
    return round(n / 100, 2) if n is not None else None


def br_price(v):
    return "R$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _pct(o):
    src, by = number(o.get("preco_normal")), number(o.get("preco_oferta"))
    return round(100 * (src - by) / src) if src and by and src > by else 0


def _median(xs):
    s = sorted(xs)
    n = len(s)
    return round(s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2, 2)


def _brl3(v):
    return "R$ " + f"{v:.2f}".replace(".", ",")
