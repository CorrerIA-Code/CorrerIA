"""Preços, quantidades e descontos."""
import re

from helpers import text


def qtd_ok(v):
    """A quantidade de uma medida (sem arredondar: 3,5 g são 0,0035 kg), ou None."""
    try:
        q = float(v)
    except (TypeError, ValueError):
        return None
    return q if q > 0 else None


# Abaixo disto não é preço, é o R$ 0,01 que a loja põe no produto que não está à venda
PRECO_MINIMO = 0.10


def numero(v):
    if isinstance(v, str):  # "R$ 12,90", "1.299,90"
        v = re.sub(r"[^\d,.]", "", v)
        if "," in v:
            v = v.replace(".", "").replace(",", ".")
    try:
        n = round(float(v), 2)
    except (TypeError, ValueError):
        return None
    return n if n > 0 else None


def frete_ok(v):
    if isinstance(v, str):  # "R$ 9,90", "9,90", "Grátis"
        if text.norm(v) in ("gratis", "frete gratis", "gratuito", "frete gratuito"):
            return 0.0
        if v.strip().startswith("-"):
            return None
        v = re.sub(r"[^\d,.]", "", v)
        if "," in v:
            v = v.replace(".", "").replace(",", ".")
    try:
        n = round(float(v), 2)
    except (TypeError, ValueError):
        return None
    return n if n >= 0 else None


def frete_item(v):
    """Frete de um preço online: número, ou "carrinho" quando a loja só mostra a taxa no carrinho. None: sem frete."""
    if isinstance(v, str) and text.norm(v) in ("carrinho", "no carrinho", "a ver", "a confirmar", "frete no carrinho"):
        return "carrinho"
    return frete_ok(v)


def inteiro(v):
    try:
        n = int(round(float(v)))
    except (TypeError, ValueError):
        return None
    return n if n >= 0 else None


def valor_total(v, socio=False):
    """Preço de um item da lista: número (loja), {preco, clube} (loja com clube) ou {preco, frete} (online)."""
    if isinstance(v, dict):
        preco = numero(v.get("preco"))
        clube = numero(v.get("clube"))
        if socio and clube and (not preco or clube < preco):
            preco = clube
        return round(preco + (frete_ok(v.get("frete")) or 0), 2) if preco else None
    return numero(v)


def desc_chave(nome):
    """A chave
    do desconto pelo nome, para a loja que ainda não tem a rede (o marketplace que a busca não trouxe, a loja posta à mão)."""
    return "nome:" + text.norm(nome)


def desconto_pct(cfg, rede, nome=None):
    """O desconto de
    Mais › Lojas › Desconto, em %, de 0,5 a 50; 0 sem desconto. Sem um pela rede, o do nome (`desc_chave`)."""
    ds = cfg.get("descontos") if isinstance(cfg.get("descontos"), dict) else {}
    for k in (rede, desc_chave(nome) if nome else None):
        d = ds.get(k) if k and isinstance(ds.get(k), dict) else {}
        pct = numero(d.get("pct"))
        if pct and 0.5 <= pct <= 50:
            return pct
    return 0


def valor_loja(cfg, rede, v, socio=False, nome=None):
    """O valor_total com o desconto fixo da loja: sai do preço, o frete fica."""
    total = valor_total(v, socio)
    pct = desconto_pct(cfg, rede, nome)
    if not total or not pct:
        return total
    frete = (frete_ok(v.get("frete")) or 0) if isinstance(v, dict) else 0
    return round((total - frete) * (1 - pct / 100) + frete, 2)


# O carro do Roteiro (o combustível da ida e volta) saiu da conta, da tela e do CorrerIA. O guardado (roteiro.carro: {ligado, km_l, combustivel,
# litro}) fica no config.json, para voltar; o código está no 1.108.0 (carro_cfg, preco_litro, RUAS). O Buscar o preço a cada, o Encontrar lojas a
# cada e o Procurar os benefícios a cada (comb_cada, lojas_cada e ben_cada), em dias; 0 é Nunca. Qualquer número até este; as opções prontas ficam na
# tela
CADA_MAX = 365


UNIDADES = {"l": ("L", 1), "lt": ("L", 1), "litro": ("L", 1), "litros": ("L", 1), "ml": ("L", 0.001),
            "kg": ("kg", 1), "g": ("kg", 0.001), "gr": ("kg", 0.001),
            "un": ("un", 1), "und": ("un", 1), "unid": ("un", 1), "unidade": ("un", 1), "unidades": ("un", 1),
            "m": ("m", 1), "metro": ("m", 1), "metros": ("m", 1)}


def medida(q, u):
    """Quantidade numa unidade comum: litro, quilo, unidade ou metro."""
    try:
        q = float(q)
    except (TypeError, ValueError):
        return None
    f = UNIDADES.get(str(u or "").strip().lower().rstrip("."))
    if not f or not (0 < q < 100000):
        return None
    return round(q * f[1], 4), f[0]


def mesmo_tamanho(qa, qb):
    return abs(qa - qb) <= qb * 0.01


def _centavos(v):
    n = numero(v)
    return round(n / 100, 2) if n is not None else None


def br_preco(v):
    return "R$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _pct(o):
    de, por = numero(o.get("preco_normal")), numero(o.get("preco_oferta"))
    return round(100 * (de - por) / de) if de and por and de > por else 0


def _mediana(xs):
    s = sorted(xs)
    n = len(s)
    return round(s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2, 2)


def _reais3(v):
    return "R$ " + f"{v:.2f}".replace(".", ",")
