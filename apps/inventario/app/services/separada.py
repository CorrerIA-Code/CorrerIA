"""Cada produto da nota numa categoria do GerencIA, e o total de
cada uma. Só contas, sem rede e sem IA. A categoria de um produto sai, nesta ordem: do que a pessoa escolheu antes para ele, do NCM (o
código fiscal que vem na nota) e, no resto, da categoria de sempre. A soma das partes é sempre o total pago."""

import math
import re

from shared import nfce

LEMBRA_MAX = 2000  # produtos com a categoria escolhida; passou disso, sai o mais antigo

# o começo do NCM e o tipo do produto: vale o começo mais comprido. Comida, bebida comum e o que não está aqui: a categoria de sempre
NCM = {k: tipo for tipo, codigos in {
    "pets": "2309 4201",
    "limpeza": "2828 3401 3402 3405 3808 330741 330749 4818 6307 6805 9603",
    "higiene": "3303 3304 3305 3306 3307 340111 3401201 340130 8212 851010 960321 9615 9619",
    "saude": "2936 3002 3003 3004 3005 3006 4014 9018 9019 902511 902519",
    "casa": "3406 3605 3924 4419 4602 57 6301 6302 6303 6304 6911 6912 6913 7013 7321 7323 7418 7615 8211 8215 8506 8513 8539 91 94",
    "eletro": "8414 8415 8418 8421 8422 8443 8450 8471 8508 8509 8510 8516 8517 8518 8519 8521 8523 8525 8527 8528 8544",
    "obra": "2523 3208 3209 3210 3214 3506 3917 3925 68 69 7317 7318 7324 8201 8202 8203 8204 8205 8206 8207 8301 8302 8467 8481 8536",
    "roupa": "4202 4203 61 62 64 65 6601 7117",
    "escola": "3213 4820 8214 9608 9609 9610",
    "livro": "4901 4902 4903 4904",
    "brinquedo": "9503 9504 9505",
    "carro": "2710 3403 3819 3820 4011 4013 8507 8511 8512 8708 8714",
    "bebida": "2203 2204 2205 2206 2208",
    "jardim": "0601 0602 1209 3101 3102 3103 3104 3105",
}.items() for k in codigos.split()}

# os nomes de categoria que servem para cada tipo, do melhor ao que ainda serve; nenhum: a categoria de sempre
_CASA = r"\bcasa\b|\blar\b|utilidade|utensilio|moveis|decoracao"
_COMPRAS = r"^compras?$"
NAO_E = re.compile(r"(contas?|faxina|diarista|aluguel|financiamento|prestacao)\b")  # «Contas da casa» é a luz e a água
NOMES = {
    "pets": (r"\bpets?\b|\banima(l|is)\b|\bbichos?\b|cachorro|\bcao\b|\bcaes\b|\bgat[oa]s?\b|veterinari",),
    "limpeza": (r"limpeza", r"higiene", _CASA),
    "higiene": (r"higiene|beleza|perfumaria|cosmetico|cuidados? pessoa",),
    "saude": (r"farmacia|remedio|medicamento", r"\bsaude\b"),
    "casa": (_CASA, _COMPRAS),
    "eletro": (r"\beletro|informatica|tecnologia", _CASA, _COMPRAS),
    "obra": (r"reforma|\bobras?\b|manutencao|construcao", _CASA, _COMPRAS),
    "roupa": (r"roupa|vestuario|calcado", _COMPRAS),
    "escola": (r"papelaria|escola|escritorio", r"educacao", _COMPRAS),
    "livro": (r"livro|leitura", r"cultura|educacao|escola", r"\blazer\b", _COMPRAS),
    "brinquedo": (r"brinquedo", r"crianca|filh[oa]", r"\blazer\b", _COMPRAS),
    "carro": (r"\bcarro|veiculo|automovel", r"transporte"),
    "bebida": (r"bebida|\balcool",),
    "jardim": (r"\bjardi(m|nagem)\b|\bplantas?\b", _CASA),
}


def tipo(ncm) -> str:
    """O tipo do produto pelo NCM; vazio: a categoria de sempre."""
    so = re.sub(r"\D", "", str(ncm or ""))
    return next((NCM[so[:n]] for n in range(min(8, len(so)), 1, -1) if so[:n] in NCM), "")


def categoria_do_tipo(t: str, categorias) -> str:
    """O id da categoria do GerencIA que serve para o tipo, pelo nome; vazio se nenhuma serve."""
    for rx in NOMES.get(t, ()):
        for c in categorias:
            n = nfce._sa(c.get("nome"))
            if re.search(rx, n) and not NAO_E.match(n):
                return c["id"]
    return ""


def chaves(it) -> list:
    """Por onde um produto é lembrado: o código de barras e o nome como está na nota."""
    ean = nfce.ean_valido(it.get("ean")).lstrip("0")
    nome = nfce._sa(it.get("nome_original") or it.get("nome"))[:80]
    return ([f"e:{ean}"] if ean else []) + ([f"n:{nome}"] if nome else [])


def sugerir(itens, categorias, base: str, lembra) -> list:
    """O id da categoria de cada produto da nota, na ordem dela."""
    categorias = [c for c in categorias if isinstance(c, dict) and isinstance(c.get("id"), str) and c["id"]]
    ids, do_tipo, out = {c["id"] for c in categorias}, {}, []
    for it in itens:
        antes = next((lembra[k] for k in chaves(it) if lembra.get(k) in ids), "")
        t = "" if antes else tipo(it.get("ncm"))
        if t and t not in do_tipo:
            do_tipo[t] = categoria_do_tipo(t, categorias)
        out.append(antes or do_tipo.get(t) or base)
    return out


def lembrar(lembra, escolhas) -> dict:
    """Junta o que a pessoa escolheu agora ([(produto, categoria)]); o mais novo fica no fim."""
    out = dict(lembra)
    for it, cat in escolhas:
        for k in chaves(it) if cat else ():
            out.pop(k, None)
            out[k] = cat
    return dict(list(out.items())[-LEMBRA_MAX:])


def _centavos(v) -> int:
    try:
        v = float(v)
    except (TypeError, ValueError):
        return 0
    return max(0, math.floor(v * 100 + 0.5)) if math.isfinite(v) else 0


def somar(linhas, total) -> list:
    """[(categoria, valor do produto)] e o total pago: [{categoria, valor}], da maior à menor. O desconto, o acréscimo e os centavos
    vão para a maior; um desconto maior do que ela é dividido entre todas. A mesma conta do gruposSep do fiscal-receipt-parts.js."""
    soma = {}
    for cat, valor in linhas:
        soma[cat] = soma.get(cat, 0) + _centavos(valor)
    pago = _centavos(total)
    if not soma or not pago:
        return []
    maior, junto = max(soma, key=soma.get), sum(soma.values())
    if soma[maior] + pago - junto <= 0:
        soma = {c: v * pago // junto for c, v in soma.items()}
        junto = sum(soma.values())
    soma[maior] += pago - junto
    return [{"categoria": c, "valor": v / 100} for c, v in sorted(soma.items(), key=lambda x: -x[1]) if v > 0]
