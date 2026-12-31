"""As dicas de economia em assinaturas. Só entra o que dá para conferir na origem:

1. a assinatura é reconhecida pelo nome (o subscription_list.py, cada uma com a página oficial de preços);
2. o app abre a página oficial, e a IA lista os planos que aparecem lá;
3. cada preço só vale se o trecho citado pela IA estiver escrito na página, com aquele número;
4. o valor que a pessoa paga precisa bater com o preço mensal de um único plano."""
import html
import re
import unicodedata
import contextlib
from datetime import date

from services import card_iof

from services import subscription_list

CATALOG, BY_ID = subscription_list.PRICES, subscription_list.PRICE

CURRENCIES = ("BRL", "USD", "EUR", "GBP")

# Quanto o valor pago pode diferir do preço do plano para dizer que é aquele plano.
# Em reais: arredondamento. Em dólar, já com o IOF: o câmbio do cartão e o spread em cima do dólar do Banco Central.
TOLERANCE = {"BRL": (0.95, 1.06), "USD": (0.935, 1.21)}
TARGET = {"BRL": 1.0, "USD": 1.045}
YEAR_MINIMUM = 10.0     # economia mínima (R$ por ano) para virar dica
MINIMUM_PCT = 0.03     # e pelo menos 3%


def normal(t):
    # pontuação fora do ASCII ("Spotify—Família") vira espaço antes de tirar os acentos (senão as palavras grudam)
    t = unicodedata.normalize("NFKD", str(t or ""))
    t = "".join(c if c.isalnum() or unicodedata.combining(c) else " " for c in t)
    t = t.encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", t)).strip()


def identify(description):
    n = normal(description)
    if not n:
        return None
    for c in CATALOG:
        if re.search(c["padrao"], n):
            return c
    return None


# ---------------------------------------------------------------- página -> texto

_EXCLUDED_BLOCKS = re.compile(r"<(script|style|noscript|svg|template|head|iframe)\b.*?</\1\s*>", re.S | re.I)
_BREAK = re.compile(r"<\s*(br|/p|/div|/li|/h[1-6]|/tr|/section|/article|/header|/footer|/ul|/ol|/table|/button|/a)\b[^>]*>", re.I)


def html_text(raw):
    t = _EXCLUDED_BLOCKS.sub(" ", raw or "")
    t = re.sub(r"<!--.*?-->", " ", t, flags=re.S)
    t = _BREAK.sub("\n", t)
    t = re.sub(r"<[^>]+>", " ", t)
    t = html.unescape(t).replace("\xa0", " ").replace(" ", " ")
    rows = (re.sub(r"[ \t\r\f\v]+", " ", ln).strip() for ln in t.split("\n"))
    return "\n".join(ln for ln in rows if ln)


_PRICE = re.compile(r"(?:R\$|US\$|\$|€|£)\s?\d|\d[\d.,]*\s?(?:USD|BRL|EUR|reais|d[oó]lares)\b", re.I)


def price_excerpts(text, limit=14000, margin=220, default_value=None):
    """Só as partes da página que têm preço (ou o que padrao procura), para mandar pouco texto à IA. A parte que passa do limite (uma tabela com um
    preço embaixo do outro é uma parte só) vai cortada numa palavra inteira."""
    bands = []
    for m in (default_value or _PRICE).finditer(text):
        a, b = max(0, m.start() - margin), min(len(text), m.end() + margin)
        if bands and a <= bands[-1][1]:
            bands[-1][1] = b
        else:
            bands.append([a, b])
    exit_, total = [], 0
    for a, b in bands:
        chunk = text[a:b].strip()
        if total + len(chunk) > limit:
            whole = re.match(r"(?s).*\s", chunk[:max(0, limit - total)])
            if whole and (default_value or _PRICE).search(whole[0]):
                exit_.append(whole[0].strip())
            break
        exit_.append(chunk)
        total += len(chunk) + 5
    return "\n[...]\n".join(exit_)


def to_compare(t):
    return re.sub(r"\s+", " ", str(t or "").replace("\xa0", " ").lower()).strip()


def numbers(t):
    """Números escritos num trecho, entendendo 1.299,00 / 1,299.00 / 6.50 / 6,50 / 65."""
    out = set()
    for tok in re.findall(r"\d[\d.,]*\d|\d", str(t or "")):
        if "." in tok and "," in tok:
            dec = "," if tok.rfind(",") > tok.rfind(".") else "."
            thousand = "." if dec == "," else ","
            v = tok.replace(thousand, "").replace(dec, ".")
        elif "," in tok:
            v = tok.replace(",", ".") if len(tok) - tok.rfind(",") - 1 in (1, 2) and tok.count(",") == 1 else tok.replace(",", "")
        elif "." in tok:
            v = tok if len(tok) - tok.rfind(".") - 1 in (1, 2) and tok.count(".") == 1 else tok.replace(".", "")
        else:
            v = tok
        with contextlib.suppress(ValueError):
            out.add(round(float(v), 2))
    return out


def checks(excerpt, value, cmp_text):
    """O trecho está escrito na página e tem esse número?"""
    if not excerpt or not value or value <= 0:
        return False
    tc = to_compare(excerpt)
    if len(tc) < 3 or tc not in cmp_text:
        return False
    return any(abs(n - value) < 0.006 for n in numbers(excerpt))


def _num(v):
    from services import calc  # noqa: PLC0415 (mesmo diretório do servidor)
    return calc.num_br(v)


def clear_plans(parsed, text):
    """Fica só com os preços que a página confirma."""
    item_list = parsed.get("planos") if isinstance(parsed, dict) else parsed
    cmp_text = to_compare(text)
    plans, yearly_only, refused_items = [], [], 0
    for p in (item_list or [])[:16]:
        if not isinstance(p, dict):
            continue
        currency = str(p.get("moeda") or "").upper()
        if currency not in CURRENCIES:
            tm = str(p.get("trecho_mensal") or "") + str(p.get("trecho_anual") or "")
            currency = "BRL" if "R$" in tm else "USD" if "$" in tm else ""
        if not currency:
            refused_items += 1
            continue
        monthly = round(_num(p.get("mensal")), 2)
        at, apm = round(_num(p.get("anual_total")), 2), round(_num(p.get("anual_por_mes")), 2)
        ok_m = checks(p.get("trecho_mensal"), monthly, cmp_text)
        yearly, by_month = 0.0, False
        if at > 0 and checks(p.get("trecho_anual"), at, cmp_text):
            yearly = at
        elif apm > 0 and checks(p.get("trecho_anual"), apm, cmp_text):
            yearly, by_month = round(apm * 12, 2), True
        if (monthly > 0 and not ok_m) or ((at > 0 or apm > 0) and not yearly):
            refused_items += 1
        if not ok_m:
            if yearly and monthly <= 0:
                yearly_only.append({"moeda": currency, "anual": yearly, "anual_por_mes": by_month,
                                 "trecho_anual": str(p.get("trecho_anual") or "").strip()[:140]})
            continue
        plans.append({
            "plano": str(p.get("plano") or "").strip()[:60] or "Plano",
            "moeda": currency, "mensal": monthly, "anual": yearly, "anual_por_mes": by_month,
            "trecho_mensal": str(p.get("trecho_mensal") or "").strip()[:140],
            "trecho_anual": str(p.get("trecho_anual") or "").strip()[:140] if yearly else "",
            "anual_recusado": bool((at > 0 or apm > 0) and not yearly),
        })
    # página com um cartão "mensal" e outro "anual" do mesmo serviço: junta os dois
    without_yearly = [p for p in plans if not p["anual"]]
    if len(without_yearly) == 1 and len(yearly_only) == 1 and without_yearly[0]["moeda"] == yearly_only[0]["moeda"]:
        without_yearly[0].update(yearly_only[0], anual_recusado=False)
    return plans, refused_items


PROMPT = """Você lê a página oficial de preços de {nome} ({url}). Abaixo estão os trechos da página que têm preços.
Liste cada plano pago para pessoa física que aparece, com o preço cobrado mês a mês e o preço do plano anual, quando houver.
Para cada plano, devolva:
- "plano": o nome do plano como está na página.
- "moeda": "BRL", "USD", "EUR" ou "GBP".
- "mensal": preço do plano pago mês a mês, como número (6.5 para $6.50; 23.9 para R$ 23,90); 0 se a página não mostrar.
- "trecho_mensal": o pedaço do texto, copiado exatamente como está abaixo (até 80 caracteres), onde aparece o preço mensal.
- "anual_total": preço total de 1 ano pago de uma vez, como número; 0 se não houver.
- "anual_por_mes": se a página só mostrar o anual como valor por mês (ex.: "$17 por mês no plano anual"), esse valor; senão 0.
- "trecho_anual": o pedaço do texto, copiado exatamente como está abaixo, onde aparece o preço anual; "" se não houver.
Se a página mostrar o mesmo serviço em dois cartões, um mensal e outro anual, junte os dois num plano só.
Use só números escritos nos trechos. Não use preços que você conhece de memória. Ignore teste grátis, promoções por tempo limitado, planos de empresa ou equipe, planos de 3 ou 6 meses e complementos.
Responda somente com JSON válido, sem markdown e sem texto antes ou depois, neste formato:
{{"planos":[{{"plano":"","moeda":"BRL","mensal":0,"trecho_mensal":"","anual_total":0,"anual_por_mes":0,"trecho_anual":""}}]}}

Trechos da página:
<<<
{trechos}
>>>"""


def prompt(service, excerpts):
    return PROMPT.format(nome=service["nome"], url=service["url"], trechos=excerpts)


# ---------------------------------------------------------------- casar com o que a pessoa paga

def match(value, plans, dollar, day=None):
    """Qual plano da página é o que a pessoa paga? Devolve (plano, motivo). dia: o da cobrança (AAAA-MM-DD), que diz o IOF; sem ele, hoje."""
    iof = 1 + card_iof.rate(day or date.today().isoformat()) / 100
    candidates = []
    for p in plans:
        if p["mensal"] <= 0:
            continue
        if p["moeda"] == "BRL":
            price = p["mensal"]
        elif p["moeda"] == "USD" and dollar:
            price = p["mensal"] * dollar * iof
        else:
            continue
        lo, hi = TOLERANCE[p["moeda"]]
        ratio = value / price
        if lo <= ratio <= hi:
            candidates.append((abs(ratio - TARGET[p["moeda"]]), p))
    if not candidates:
        return None, "plano_nao_bate"
    candidates.sort(key=lambda x: x[0])
    best = candidates[0][1]
    # dois planos com o mesmo preço mensal e anuais diferentes: não dá para saber qual é
    equal = [p for _, p in candidates if abs(p["mensal"] - best["mensal"]) < 0.01 and p["moeda"] == best["moeda"]]
    if len({p["anual"] for p in equal}) > 1:
        return None, "ambiguo"
    return best, None


def rate(value, source, dollar):
    """Uma assinatura (valor mensal em reais) contra a fonte conferida. Devolve status e, se valer, a economia."""
    if not source:
        return {"status": "pendente"}
    if source.get("status") != "ok":
        return {"status": source.get("status") or "erro"}
    uses_dollar = any(p["moeda"] == "USD" for p in source.get("planos", []))
    if uses_dollar and not dollar and not any(p["moeda"] == "BRL" for p in source["planos"]):
        return {"status": "sem_dolar"}
    plan_data, reason = match(value, source.get("planos", []), dollar)
    if not plan_data:
        return {"status": reason}
    base = {"plano": plan_data["plano"], "moeda": plan_data["moeda"], "mensal": plan_data["mensal"], "anual": plan_data["anual"],
            "anual_por_mes": plan_data["anual_por_mes"], "trecho_mensal": plan_data["trecho_mensal"], "trecho_anual": plan_data["trecho_anual"]}
    if not plan_data["anual"]:
        return {"status": "nao_confere" if plan_data.get("anual_recusado") else "sem_anual", **base}
    pct = 1 - plan_data["anual"] / (12 * plan_data["mensal"])
    economia = round(12 * value * pct, 2)
    if pct < MINIMUM_PCT or economia < YEAR_MINIMUM:
        return {"status": "sem_vantagem", "pct": round(pct * 100, 1), **base}
    yearly_price = round(plan_data["anual"], 2) if plan_data["moeda"] == "BRL" else round(12 * value * (1 - pct), 2)
    return {"status": "ok", "pct": round(pct * 100, 1), "economia_ano": economia, "preco_anual": yearly_price,
            "estimado": plan_data["moeda"] != "BRL", **base}


TEXTS = {
    "pendente": "Falta conferir.",
    "conferindo": "Conferindo na página oficial…",
    "sem_ia": "Para ler a página oficial, o GerencIA precisa da IA do Home Assistant.",
    "ia_desligada": "A IA está desligada em Mais › Configurações › Integrações, então o GerencIA não confere preços.",
    "sem_acesso": "Não consegui abrir a página oficial. O GerencIA tenta de novo amanhã.",
    "sem_precos": "A página oficial não mostrou preços para o GerencIA.",
    "sem_navegador": "A página oficial só mostra os preços num navegador. Ligue o Leitor de página no CorrerIA, em Mais › Configurações › Integrações.",
    "erro_ia": "A IA não conseguiu ler a página. O GerencIA tenta de novo amanhã.",
    "nao_confere": "A IA citou preços que não estão escritos na página, então o GerencIA ignorou.",
    "sem_dolar": "Faltou a cotação do dólar do Banco Central para comparar.",
    "plano_nao_bate": "O valor que você paga não bate com nenhum plano da página.",
    "ambiguo": "Há mais de um plano com esse preço; não dá para saber qual é o seu.",
    "sem_anual": "A página não mostra plano anual para o seu plano.",
    "sem_vantagem": "O plano anual custa quase o mesmo que pagar por mês.",
    "ja_anual": "Já está no plano anual.",
    "ok": "Dá para economizar no plano anual.",
    "erro": "Não consegui conferir.",
}
