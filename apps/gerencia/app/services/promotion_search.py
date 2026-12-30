"""As assinaturas em promoção (Mais › Benefícios › Oportunidades).

1. O catálogo (subscription_list.py): as assinaturas de vídeo, música e jogos usadas na TV, no celular e no videogame, cada uma com a página oficial e onde ela
funciona.
2. Os aparelhos da casa vêm do InventarIA: ficam as assinaturas que funcionam em algum deles (sem o InventarIA, todas). Todo celular roda
o que tem app no Android e no iPhone.
3. Uma vez por dia o app abre a página oficial e, só quando os preços dela mudaram, a IA lista os planos e as promoções. Cada preço só
vale se o trecho citado estiver escrito na página, com aquele número; uma promoção só vale se for por tempo limitado (escrito perto do
preço) e, quando o app sabe o preço normal, mais barata que ele."""
import hashlib
import json
import re
import urllib.parse
from datetime import date

from services import subscription_list
from services import subscription_tips
from services import calc

PHONE = subscription_list.PHONES

DEVICE_NAMES = {"tv_samsung": "TV Samsung", "tv_lg": "TV LG", "android_tv": "Google TV", "fire_tv": "Fire TV", "roku": "Roku",
                  "apple_tv": "Apple TV", "android": "Android", "ios": "iPhone", "xbox": "Xbox", "playstation": "PlayStation",
                  "switch": "Nintendo Switch"}
KINDS = subscription_list.KINDS
CATALOG, BY_ID = subscription_list.PROMOTIONS, subscription_list.PROMOTION

# ---------------------------------------------------------------- os aparelhos da casa (itens do InventarIA)

_TV = r"(?:tv|televis\w*|smart ?tv|qled|oled|crystal|the frame|nanocell|qned)"
DEVICES = [
    ("tv_samsung", rf"\b{_TV}\b.*\bsamsung\b|\bsamsung\b.*\b{_TV}\b"),
    ("tv_lg", rf"\b{_TV}\b.*\blg\b|\blg\b.*\b{_TV}\b"),
    ("android_tv", rf"\b(?:google tv|android tv|chromecast|mi box|mi stick|tv box)\b"
                   rf"|\b(?:tcl|philips|sony|bravia|xiaomi|aiwa|toshiba|semp|multilaser|hisense)\b.*\b{_TV}\b"
                   rf"|\b{_TV}\b.*\b(?:tcl|philips|sony|bravia|xiaomi|aiwa|toshiba|semp|multilaser|hisense)\b"),
    ("fire_tv", r"\bfire ?tv\b|\bfire ?stick\b"),
    ("roku", r"\broku\b"),
    ("apple_tv", r"\bapple ?tv\b"),
    ("xbox", r"\bxbox\b"),
    ("playstation", r"\bplaystation\b|\bps ?[345]\b"),
    ("switch", r"\bnintendo\b|\bswitch (?:oled|lite|2)\b"),
    ("ios", r"\biphone\b|\bipad\b"),
    ("android", r"\b(?:galaxy|motorola|moto ?[a-z]\d*|redmi|poco|pixel|realme|oneplus|zenfone|android)\b"
                r"|\b(?:celular|smartphone|tablet)\b.*\b(?:samsung|xiaomi|lg|asus|tcl|nokia)\b"),
]


def devices(items):
    """{aparelho: [nomes dos itens]}: os aparelhos que rodam assinaturas, pelos nomes dos itens do InventarIA."""
    out = {}
    for it in items or []:
        name = str((it or {}).get("nome") or "").strip() if isinstance(it, dict) else ""
        n = subscription_tips.normal(name)
        if not n:
            continue
        for k, default_value in DEVICES:
            if re.search(default_value, n) and name not in out.setdefault(k, []):
                out[k].append(name)
    return {k: v for k, v in out.items() if v}


def fits(serv, has):
    """A assinatura funciona em algum aparelho da casa? Todo celular roda o que tem app no Android e no iPhone."""
    where = set(serv["onde"])
    return bool(where & set(has)) or {"android", "ios"} <= where


def service_list(has):
    """(as que funcionam nos aparelhos, as que ficam de fora); sem aparelhos (sem o InventarIA), todas."""
    if not has:
        return list(CATALOG), []
    inside = [c for c in CATALOG if fits(c, has)]
    return inside, [c for c in CATALOG if c not in inside]


def device_names(has):
    """ "TV Samsung, Xbox e celular": os aparelhos, na ordem do catálogo, e o celular no fim (todo mundo tem)."""
    order = [DEVICE_NAMES[k] for k in DEVICE_NAMES if k in has and k not in PHONE]
    cel = [DEVICE_NAMES[k] for k in PHONE if k in has]
    order += [f"celular ({' e '.join(cel)})" if cel else "celular"]
    return order


def whose_payer(d, today=None):
    """{id do serviço: valor por mês}: as assinaturas que já estão nos fixos de despesa."""
    ym = (today or date.today()).isoformat()[:7]
    out = {}
    for r in d.get("recorrencias") or []:
        if not isinstance(r, dict) or r.get("tipo") == "receita" or not calc.active_in(dict(r, freq="mensal"), ym):
            continue
        n = subscription_tips.normal(r.get("descricao"))
        for c in CATALOG:
            if n and re.search(c["padrao"], n):
                out[c["id"]] = round(out.get(c["id"], 0) + calc.recurrence_monthly(r), 2)
                break
    return out


# ---------------------------------------------------------------- a página

_PRICE_BR = re.compile(r"R\$\s?\d")
_STR_JSON = re.compile(r'"((?:[^"\\\n]|\\.){4,400})"')
_SCRIPT = re.compile(r"<script\b[^>]*>(.*?)</script[^>]*>", re.S | re.I)
# O preço partido no HTML (R$ 14<sup>,90</sup> vira «R$ 14,90» no texto)
_SPLIT_BRL = re.compile(r"(R\$\s?\d{1,6}) ([.,]\d{2})(?!\d)")
# A página feita em JavaScript guarda o preço num objeto do JSON, sem o R$ junto do número ("currencyCode": "BRL", "amount": {"plainText": "19,90"},
# "period": "mês"); o preço mensal da HBO Max só estava ali
_J_TXT = r'(?:\{[^{}]{0,240}?"(?:plainText|text|value|formatted|display)"\s*:\s*)?'
_J_STR = r'"((?:[^"\\\n]|\\.){1,80})"'
_J_CURRENCY = re.compile(r'"(?:currency|currencyCode|currency_code|priceCurrency|moeda)"\s*:\s*' + _J_TXT + r'"(?:BRL|R\$)"', re.I)
_J_VALUE = re.compile(r'"(amount|price|value|valor|preco|priceAmount|amountValue|(?:amount|price|value)_?in_?cents|cents|centavos)"\s*:\s*'
                      + _J_TXT + r'"?(?:R\$\s?)?(\d{1,5}(?:[.,]\d{1,2})?)(?!\d|[.,]\d)', re.I)
_J_NAME = re.compile(r'"(?:productName|planName|plan_name|displayName|name|title|nome|plano)"\s*:\s*' + _J_TXT + _J_STR, re.I)
_J_PERIOD = re.compile(r'"(?:period|periodicity|interval|billingPeriod|billing_period|recurrence|periodo|periodicidade)\w*"\s*:\s*'
                        + _J_TXT + _J_STR, re.I)


def _json_text(s):
    try:
        return str(json.loads(f'"{s}"')).strip()
    except ValueError:
        return ""


def _per_json(p):
    n = subscription_tips.normal(p)
    if re.search(r"\b(?:mes|mensal|month|monthly|mo|p1m)\b", n):
        return "/mês"
    if re.search(r"\b(?:ano|anual|year|yearly|annual|annually|yr|p1y|p12m)\b", n):
        return "/ano"
    return ""


def _prices_json(block):
    """Os objetos de preço em reais do JSON de um <script>: [(nome do plano, valor, período)]. Vale o número com
    os centavos (19,90; 19.9) ou o inteiro de uma chave de centavos (priceInCents: 1990); o inteiro sem centavos fica de
    fora (não dá para saber se são reais ou centavos)."""
    b = block.replace('\\"', '"')  # o JSON escrito dentro de uma string do JavaScript
    out = []
    for m in _J_CURRENCY.finditer(b):
        near = list(_J_VALUE.finditer(b, max(0, m.start() - 300), m.end() + 300))
        if not near:
            continue
        v = min(near, key=lambda x: abs(x.start() - m.start()))
        key, tok = v.group(1).lower(), v.group(2)
        if "cent" in key:
            value = int(tok) / 100 if tok.isdigit() else 0
        else:
            value = calc.num_br(tok) if re.search(r"[.,]\d{1,2}$", tok) else 0
        if not 0.5 <= value <= 10000:
            continue
        ini = min(m.start(), v.start())
        names = list(_J_NAME.finditer(b, max(0, ini - 600), ini))
        per = _J_PERIOD.search(b, v.end(), v.end() + 200)
        out.append((_row(_json_text(names[-1].group(1)), 60) if names else "", round(value, 2),
                    _per_json(_json_text(per.group(1))) if per else ""))
    return out


def _already_written(name, value, text):
    """O preço daquele plano já está escrito na página (numa linha com o nome dele, o R$ com o valor)?"""
    n = subscription_tips.normal(name)
    return any((not n or n in subscription_tips.normal(ln)) and any(abs(x - value) < 0.006 for x in _brl_amounts(ln))
               for ln in str(text or "").splitlines())


def _brl_amounts(t):
    """Os valores escritos com R$ (também r$: o texto de comparar é minúsculo)."""
    return [n for m in re.finditer(r"r\$\s?(\d[\d.,]*\d|\d)", str(t or ""), re.I) for n in subscription_tips.numbers(m.group(1))]


def text_page(raw, max_extras=80):
    """O texto da página e, das feitas em JavaScript (o preço vem num JSON dentro de um <script>), os textos com R$ escritos lá, uma linha
    cada. O preço partido no HTML vai junto (R$ 14<sup>,90</sup>); os objetos de preço do JSON sem o R$ ("currencyCode": "BRL", "amount":
    "19,90") viram uma linha «<plano> R$ 19,90/mês», quando a página ainda não escreve esse preço daquele plano."""
    text = _SPLIT_BRL.sub(r"\1\2", subscription_tips.html_text(raw))
    seen_items, extras, objects = set(), [], []
    for block in _SCRIPT.findall(raw or ""):
        if "BRL" in block or "R$" in block:
            objects += _prices_json(block)
        for m in _STR_JSON.finditer(block):
            s = m.group(1)
            if "R$" not in s and "R\\u0024" not in s:
                continue
            try:
                s = json.loads(f'"{s}"')
            except ValueError:
                continue
            s = re.sub(r"\s+", " ", subscription_tips.html_text(s) if "<" in s else s).strip()
            if _PRICE_BR.search(s) and len(s) <= 300 and s not in seen_items and s not in text:
                seen_items.add(s)
                extras.append(s)
            if len(extras) >= max_extras:
                break
    for name, value, per in objects:
        if len(extras) >= max_extras:
            break
        ln = (name + " " if name else "") + calc.fmt_brl(value) + per
        # sem o período, o valor escrito em qualquer linha já basta (o «R$ 100,00 por ano» sem o nome do plano)
        if ln not in seen_items and not _already_written(name if per else "", value, "\n".join([text, *extras])):
            seen_items.add(ln)
            extras.append(ln)
    return "\n".join([text, *extras] if text else extras)


def excerpts(text):
    """Só as partes com preço em reais, para mandar pouco texto à IA (e para saber se a página mudou)."""
    return subscription_tips.price_excerpts(text, limit=12000, margin=200, default_value=_PRICE_BR)


# a regra da leitura: mudou, toda página é lida de novo uma vez (o preço de vários meses; uma página que tinha ficado em «Sem como conferir» seria
# pulada pela mesma marca; O anual parcelado em 12x e o preço do JSON)
READING = "1.164.1"


def subscription_snippets(t):
    return hashlib.sha1((READING + "\n" + subscription_tips.to_compare(t)).encode()).hexdigest()[:16]


PROMPT = """Você lê a página oficial de {nome} ({url}). Abaixo estão os trechos da página com preços em reais.
Responda só com JSON válido, sem texto antes ou depois:
{{"planos": [{{"plano": "nome do plano", "mensal": 29.9, "total": 0, "meses": 1, "trecho": "..."}}],
 "promocoes": [{{"plano": "nome do plano", "preco": 9.9, "total": 0, "meses": 3, "depois": 29.9, "ate": "AAAA-MM-DD",
   "quem": "para quem vale, curto", "trecho": "..."}}]}}
Regras:
- planos: o preço de sempre de cada plano (o número escrito; não calcule): "mensal" é o preço por mês; o plano que a
  página só vende por vários meses (R$ 90,00 / 3 meses, R$ 200,00 / ano) vem com "mensal": 0, o preço em "total" e os
  meses em "meses" (o anual, 12). Cada período é um plano. O anual parcelado (12x R$ 18,50) também tem "meses": 12, com o
  total anual escrito em "total" (sem ele, a parcela em "mensal").
- promocoes: só preços promocionais por tempo limitado: os primeiros meses mais baratos, um desconto até uma data, Black
  Friday. O plano anual ou semestral de sempre fica em planos, nem teste grátis é promoção.
- preco: o preço por mês na promoção, como está escrito; se a página só escrever o total, deixe 0 e ponha o total em "total".
- meses: por quantos meses vale o preço (0 se não disser); depois: o preço depois da promoção, se escrito (senão 0);
  ate: até quando dá para assinar, se escrito (senão ""); quem: novos assinantes, quem volta... se escrito (senão "").
- trecho: copie exatamente o pedaço da página com o preço (até 160 caracteres).
Use só números escritos nos trechos; não use preços que você conhece de memória. Sem promoção, "promocoes": [].

Trechos da página:
<<<
{trechos}
>>>"""


def prompt(serv, t):
    return PROMPT.format(nome=serv["nome"], url=serv["url"], trechos=t)


# Quando a página não abre (o site recusa o app) ou não traz o preço em reais (só aparece no navegador), a IA busca na web: primeiro o site
# oficial e, sem o preço lá, as outras páginas de hoje (notícias, lojas, operadoras). Cada preço vem com a página dele, que o app abre para
# conferir.
PROMPT_SEARCH = """Use a busca na web agora. Procure os preços em reais das assinaturas de {nome} no Brasil, como estão hoje:
primeiro no site oficial ({url} ou outra página do mesmo site); se lá o preço não aparecer, em outras páginas atuais
(notícias desta semana, lojas, operadoras, comparadores).
Responda só com JSON válido, sem texto antes ou depois:
{{"fonte": "o endereço da página oficial, se você abriu uma",
 "planos": [{{"plano": "nome do plano", "mensal": 29.9, "fonte": "o endereço da página onde você viu", "trecho": "..."}}],
 "promocoes": [{{"plano": "nome do plano", "preco": 9.9, "total": 0, "meses": 3, "depois": 29.9, "ate": "AAAA-MM-DD",
   "quem": "para quem vale, curto", "fonte": "o endereço da página onde você viu", "trecho": "..."}}]}}
Regras:
- Só preços em reais (R$) que você viu hoje numa página, nunca de memória; o site oficial vale mais que as outras.
- planos: o preço de sempre de cada plano pago mês a mês (o número escrito; não calcule).
- promocoes: só preços promocionais por tempo limitado que valem hoje: os primeiros meses mais baratos, um desconto até
  uma data, Black Friday. Uma promoção que já acabou não entra. O plano anual ou semestral de sempre não é promoção, nem
  teste grátis.
- preco: o preço por mês na promoção, como está escrito; se a página só escrever o total, deixe 0 e ponha o total em "total".
- meses, depois, ate e quem: como estão escritos (senão 0 ou "").
- fonte: o endereço completo (https) da página de cada preço, como está no navegador.
- trecho: copie exatamente o pedaço da página com o preço em reais (até 160 caracteres), com as palavras em volta
  (como "oferta por tempo limitado" ou "até 30/11").
Se não conseguir buscar na web, responda {{"erro": "sem_busca"}}. Sem preço em reais em nenhuma página, "planos": [] e
"promocoes": []."""


def search_prompt(serv):
    return PROMPT_SEARCH.format(nome=serv["nome"], url=serv["url"])


def _domain(url):
    """O site de um endereço: www.ea.com/pt-br → ea.com; globoplay.globo.com → globo.com; loja.exemplo.com.br → exemplo.com.br."""
    host = (urllib.parse.urlparse(str(url or "")).hostname or "").lower().rstrip(".")
    parts = host.split(".")
    n = 3 if len(parts) >= 3 and parts[-1] == "br" and parts[-2] in ("com", "net", "org", "gov", "art", "tv") else 2
    return ".".join(parts[-n:]) if len(parts) >= n else ""


def official_source(serv, source):
    """A fonte que a IA deu é uma página do site do serviço (https, o mesmo site do endereço do catálogo)?"""
    u = urllib.parse.urlparse(str(source or "").strip())
    host = (u.hostname or "").lower()
    base = _domain(serv["url"])
    return u.scheme == "https" and bool(base) and (host == base or host.endswith("." + base))


def clear_search(parsed, serv, today=None, before=None, so_https=True):
    """O que a busca da IA achou: ({planos, promocoes}, recusados, fonte). Os trechos sem R$ ou sem uma página https ficam fora; o resto
    passa pelas mesmas regras da página, com os trechos fazendo as vezes dela. O que veio de fora do site do serviço fica, com "onde" (o
    site) e "fonte" (a página, que o servidor abre para conferir). fonte: a do site oficial, se houver, senão a primeira."""
    p = parsed if isinstance(parsed, dict) else {}
    top = str(p.get("fonte") or "").strip()[:300]
    by, refused_items = {}, 0
    for k in ("planos", "promocoes"):
        for x in (p.get(k) if isinstance(p.get(k), list) else [])[:16]:
            if not isinstance(x, dict):
                continue
            f = str(x.get("fonte") or top).strip()[:300]
            u = urllib.parse.urlparse(f)
            if u.scheme not in (("https",) if so_https else ("https", "http")) or not u.hostname or not _PRICE_BR.search(str(x.get("trecho") or "")):
                refused_items += 1
                continue
            by.setdefault(f, {"planos": [], "promocoes": []})[k].append(x)
    out = {"planos": [], "promocoes": []}
    sources = sorted(by, key=lambda f: not official_source(serv, f))  # o site oficial primeiro: os planos dele valem
    for f in sources:
        group = by[f]
        text = "\n\n".join(_row(x.get("trecho"), 200) for x in group["planos"] + group["promocoes"])  # uma linha cada
        read_data, rec = clear(group, text, today, usual(out["planos"], before))
        refused_items += rec
        host = urllib.parse.urlparse(f).hostname or ""
        from_outside = {} if official_source(serv, f) else {"onde": host if re.fullmatch(r"[\d.]+", host) else _domain(f) or host, "fonte": f}
        for y in read_data["planos"]:
            if all(_plan_key(y) != _plan_key(z) for z in out["planos"]):
                out["planos"].append({**y, **from_outside})
        seen_items = {(subscription_tips.normal(z["plano"]), z["preco"], z["meses"]) for z in out["promocoes"]}
        out["promocoes"] += [{**y, **from_outside} for y in read_data["promocoes"] if (subscription_tips.normal(y["plano"]), y["preco"], y["meses"]) not in seen_items]
    official = next((f for f in sources if official_source(serv, f)), sources[0] if sources else "")
    return out, refused_items, official


def check_from_outside(read_data, pages, serv):
    """O que a busca achou fora do site oficial, conferido nas páginas abertas (paginas: {fonte: (endereço final, texto) ou None, quando não
    abriu}). A página com preços em reais e sem o da IA sai; a que tem o preço e redireciona para o site do serviço vira dele (sem o
    onde); a que não abre, ou abre sem nenhum preço, não dá para conferir e fica, com o trecho que a IA copiou. Devolve (lido, quantos
    saíram)."""
    outside = 0

    def is_valid(x, *values):
        nonlocal outside
        pg = pages.get(x.get("fonte")) if x.get("onde") else None
        if not pg:
            return x
        final, text = pg
        if not _PRICE_BR.search(text or ""):
            return x
        if not any(v and _price_excerpt(v, text) for v in values):
            outside += 1
            return None
        if official_source(serv, final):
            return {k: v for k, v in x.items() if k not in ("onde", "fonte")}
        return x
    # O plano de vários meses é conferido pelo total escrito (R$ 200,00 / ano) ou pelo preço por mês
    plans = [y for y in (is_valid(x, x.get("total"), x["mensal"]) for x in read_data["planos"]) if y]
    promos = [y for y in (is_valid(x, x.get("total"), x["preco"]) for x in read_data["promocoes"]) if y]
    return {"planos": plans, "promocoes": promos}, outside


# Uma busca na web só, para todas as assinaturas dos aparelhos, das promoções vendidas por parceiros (lojas, operadoras, bancos). Fica o que tem o
# preço em reais no trecho, por tempo limitado e mais barato que o preço de sempre (as mesmas regras do limpar, com o trecho como página).
PARTNERS_PROMPT = """Use a busca na web agora. Procure as promoções que valem hoje no Brasil destas assinaturas, também as
vendidas por parceiros (lojas, operadoras de celular e internet, bancos, cartões, clubes de vantagens):
{nomes}.
Responda só com JSON válido, sem texto antes ou depois:
{{"promocoes": [{{"servico": "o nome da assinatura, como na lista", "onde": "quem vende (a loja, a operadora...)",
   "fonte": "o endereço da página onde você viu", "plano": "nome do plano", "preco": 9.9, "total": 0, "meses": 3,
   "depois": 29.9, "ate": "AAAA-MM-DD", "quem": "para quem vale, curto", "trecho": "..."}}]}}
Regras:
- Só o que você viu hoje numa página, com o preço em reais (R$); nunca preços de memória.
- Só preços promocionais por tempo limitado e mais baratos que o de sempre: os primeiros meses mais baratos, um
  desconto até uma data, Black Friday. O plano anual de sempre não é promoção, nem teste grátis, sorteio ou cashback.
- preco: o preço por mês na promoção, como está escrito; se a página só escrever o total, deixe 0 e ponha o total em "total".
- meses, depois, ate e quem: como estão escritos (senão 0 ou "").
- trecho: copie o pedaço da página com o preço em reais (até 160 caracteres), com as palavras em volta (como "oferta por
  tempo limitado" ou "até 30/11").
Se não conseguir buscar na web, responda {{"erro": "sem_busca"}}. Sem promoção, "promocoes": []."""
MAX_PARTNERS = 20


def partners_prompt(servs):
    return PARTNERS_PROMPT.format(nomes=", ".join(s["nome"] for s in servs))


def clear_partners(parsed, servs, today=None, refs=None):
    """As promoções de parceiros que a busca achou: a assinatura pelo nome (das que funcionam nos aparelhos), a fonte em https e o trecho
    com o preço conferido como uma página (limpar). refs: {id: {plano normalizado: preço normal}} das páginas oficiais. Cada uma com
    servico, fonte e onde (quem vende; vazio no site oficial)."""
    p = parsed if isinstance(parsed, dict) else {}
    out, seen_items = [], set()
    for x in (p.get("promocoes") if isinstance(p.get("promocoes"), list) else [])[:40]:
        if not isinstance(x, dict):
            continue
        n = subscription_tips.normal(x.get("servico"))
        serv = next((s for s in servs if n and re.search(s["padrao"], n)), None)
        source = str(x.get("fonte") or "").strip()[:300]
        u = urllib.parse.urlparse(source)
        excerpt = _row(x.get("trecho"), 200)
        if not serv or u.scheme != "https" or not u.hostname or not _PRICE_BR.search(excerpt):
            continue
        read_data, _ = clear({"promocoes": [x]}, excerpt, today, (refs or {}).get(serv["id"]))
        for y in read_data["promocoes"]:
            key = (serv["id"], subscription_tips.normal(y["plano"]), y["preco"], y["meses"])
            if key in seen_items:
                continue
            seen_items.add(key)
            where = "" if official_source(serv, source) else (_row(x.get("onde"), 40) or _domain(source))
            out.append({**y, "servico": serv["id"], "fonte": source, "onde": where})
    return sorted(out, key=lambda y: y["preco"])[:MAX_PARTNERS]


# ---------------------------------------------------------------- o que a IA leu, conferido

# o que diz que é por tempo limitado (perto do preço, na página)
_LIMITED = re.compile(r"promo|oferta|black ?friday|cyber|desconto|\d+ ?% off|\boff\b|tempo limitado|so ate|somente ate|"
                       r"valid[oa] ate|ate o dia|primeiro mes|primeiros \d+ meses|\d+ primeiros meses|nos primeiros|metade do preco|"
                       r"primeiros meses|primeiros (?:dois|duas|tres|quatro|cinco|seis) meses|limited time|first (?:\w+ )?months?")
_MONTHS = ("janeiro", "fevereiro", "marco", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro")
CHEAP_F = 0.92  # a promoção custa no máximo 92% do preço de sempre


def _row(v, n=60):
    return re.sub(r"\s+", " ", str(v or "")).strip()[:n]


def _near(excerpt_cmp, text, margin=120):
    """A linha da página com o trecho e a de cima (o "Black Friday" escrito acima do preço); o trecho que passa de uma
    linha, com um pedaço em volta."""
    rows = [subscription_tips.to_compare(x) for x in str(text or "").splitlines()]
    for i, ln in enumerate(rows):
        if excerpt_cmp in ln:
            return " ".join(rows[max(0, i - 1):i + 1])
    cmp = " ".join(rows)
    i = cmp.find(excerpt_cmp)
    return cmp[max(0, i - margin):i + len(excerpt_cmp) + margin] if i >= 0 else excerpt_cmp


def _written_date(d, near):
    """A data está escrita perto do preço (30/11, 30/11/2026 ou 30 de novembro)?"""
    n = subscription_tips.normal(near)
    return bool(re.search(rf"\b0?{d.day}/0?{d.month}\b", near) or re.search(rf"\b0?{d.day} de {_MONTHS[d.month - 1]}\b", n))


_BRL_AMOUNT = re.compile(r"R\$\s?(\d[\d.,]*\d|\d)")
# O preço de vários meses (R$ 200,00 / ano, R$ 90,00 por 3 meses) e o desconto que a página escreve junto (economize 44%, -44%, 44% off).
# Também em inglês (R$18.50/month, per year), como na página da HBO Max para quem já entrou
_DATE_RANGE = re.compile(r"^\s*(?:/|por|a cada|no|ao|cada|per|every|a)?\s*(?:(\d{1,2})\s*(?:mes(?:es)?|months?)\b|(ano|anual|year\b|yr\b|yearly|annually)|"
                      r"(semestre|semestral)|(trimestre|trimestral)|(mes|mensal|month|monthly|mo)\b)")
_PCT = re.compile(r"(?:econom\w*|desconto|poupe|salve|save|ganhe)\D{0,25}?(\d{1,2}) ?%|(?:^|[\s(])-\s?(\d{1,2}) ?%|(\d{1,2}) ?% ?(?:off|de desconto|a menos|mais barato)")
# O parcelado (12x R$ X: 12 meses) e o período escrito logo antes do preço
_INSTALLMENTS = re.compile(r"\b(\d{1,2}) ?x(?: de)?$")
_BEFORE = re.compile(r"\b(?:(anual|ano|annual|yearly|year)|(semestral|semestre)|(trimestral|trimestre))(?: total)?(?: de| por| of)?$")
_PER_WORDS = {12: r"anual|anualmente|ano|12 meses|annual|annually|yearly|year", 6: r"semestral|semestre|6 meses",
                 3: r"trimestral|trimestre|3 meses"}


def _price_excerpt(value, text):
    """O pedaço da página com esse valor em reais (até 160 caracteres em volta do R$), de preferência o que diz que é por tempo limitado perto dele;
    sem o valor na página, ""."""
    findings = []
    for ln in str(text or "").splitlines():
        for m in _BRL_AMOUNT.finditer(ln):
            if any(abs(n - value) < 0.006 for n in subscription_tips.numbers(m.group(1))):
                a = max(0, min(m.start() - 70, len(ln) - 160))  # a linha que cabe, inteira
                if a:  # começa e termina numa palavra inteira
                    sp = ln.find(" ", a, m.start())
                    a = sp + 1 if sp >= 0 else m.start()
                t = ln[a:a + 160]
                if a + 160 < len(ln) and t.rfind(" ") > m.end() - a:
                    t = t[:t.rfind(" ")]
                findings.append(_row(t, 160))
                break
    for t in findings:
        if _LIMITED.search(subscription_tips.normal(_near(subscription_tips.to_compare(t), text))):
            return t
    return findings[0] if findings else ""


def date_ranges(text):
    """Os preços em reais da página escritos com o período logo depois: [(valor, meses, linha)]. Também o parcelado (12x R$ 18,50: R$ 222,00 em 12
    meses) e o período escrito logo antes (preço anual total: R$ 222,00)."""
    out = []
    for ln in str(text or "").splitlines():
        for m in _BRL_AMOUNT.finditer(ln):
            nums = sorted(subscription_tips.numbers(m.group(1)))
            if not nums:
                continue
            before = subscription_tips.normal(ln[max(0, m.start() - 40):m.start()])
            x = _INSTALLMENTS.search(before)
            if x and 2 <= int(x.group(1)) <= 36:
                out.append((round(nums[-1] * int(x.group(1)), 2), int(x.group(1)), _row(ln, 200)))
            p = _DATE_RANGE.match(subscription_tips.normal(ln[m.end():m.end() + 30]))
            a = None if p else _BEFORE.search(before)
            if p:
                months = int(p.group(1)) if p.group(1) else 12 if p.group(2) else 6 if p.group(3) else 3 if p.group(4) else 1
            elif a:
                months = 12 if a.group(1) else 6 if a.group(2) else 3
            else:
                continue
            if 1 <= months <= 36:
                out.append((nums[-1], months, _row(ln, 200)))
    return out


def _pct_near(row, text, months=0):
    """O desconto escrito na linha do preço ou na de cima (economize 44%): o número, ou 0. Sem ele, o do período do plano escrito numa linha curta,
    sem preço (a aba «Anual parcelado · Economize 25%» em cima dos planos)."""
    m = _PCT.search(calc._strip_accent(_near(subscription_tips.to_compare(row), text)).lower())
    if m:
        return int(next(g for g in m.groups() if g))
    pal = _PER_WORDS.get(months) or rf"{months} meses"
    for ln in str(text or "").splitlines() if months >= 2 else []:
        n = calc._strip_accent(ln).lower()
        if len(n) <= 80 and "r$" not in n and re.search(rf"\b(?:{pal})\b", n) and (m := _PCT.search(n)):
            return int(next(g for g in m.groups() if g))
    return 0


def _plan_key(y):
    """Cada período é um plano: o Standard mensal e o Standard anual, com o mesmo nome, são dois."""
    return subscription_tips.normal(y.get("plano")), int(y.get("meses") or 1)


def _without_period(name):
    """O nome do plano sem o período: «Standard anual» e «Standard» são o mesmo plano em períodos diferentes."""
    n = re.sub(r"\b(?:\d+ meses|\d+ ?x|plano|anual|anuais|mensal|semestral|trimestral|parcelado|ano|mes|meses|annual|yearly|"
               r"monthly|installments?)\b", " ", subscription_tips.normal(name))
    return re.sub(r"\s+", " ", n).strip()


def _shortest(y, plans):
    """O plano para comparar o de vários meses: o mais curto do mesmo nome (o Standard mensal para o Standard anual);
    sem ele, o mais curto da página, se for um só. Nenhum: None."""
    smaller = [z for z in plans if (z.get("meses") or 1) < y["meses"]]
    same = [z for z in smaller if _without_period(z["plano"]) == _without_period(y["plano"])]
    for group in (same, smaller):
        if group:
            short = min(z.get("meses") or 1 for z in group)
            c = [z for z in group if (z.get("meses") or 1) == short]
            if len(c) == 1 or group is same:
                return c[0]
    return None


def usual(plans, before=None):
    """{plano normalizado: o preço por mês de sempre} dos planos lidos, sobre os de antes; com o mesmo nome, o do plano mensal vale mais que o preço
    por mês do plano de vários meses."""
    ref = dict(before or {})
    ps = [y for y in plans or [] if isinstance(y, dict) and y.get("mensal")]
    for y in sorted(ps, key=lambda y: -int(y.get("meses") or 1)):
        ref[subscription_tips.normal(y.get("plano"))] = y["mensal"]
    return ref


def _period_plan(monthly, total, months, pers):
    """O plano de vários meses que a página confirma: o total escrito com o período (os meses da IA, se ela disse), ou o
    preço por mês que a IA calculou vezes os meses de um preço da página. Devolve (total, meses, linha) ou None."""
    for v, m, ln in pers:
        if m < 2:
            continue
        if total > 0 and abs(v - total) < 0.006 and (not months or months == m):
            return v, m, ln
        if total <= 0 and monthly > 0 and abs(v - monthly * m) <= 0.01 * m:
            return v, m, ln
    return None


def clear(parsed, text, today=None, before=None):
    """Fica só com o que a página confirma: ({planos, promocoes}, recusados). antes: {plano normalizado: preço normal} de uma leitura
    anterior (a página da promoção às vezes não mostra o preço normal)."""
    today = today or date.today()
    p = parsed if isinstance(parsed, dict) else {}
    cmp = subscription_tips.to_compare(text)
    refused_items = 0
    plans, pers = [], date_ranges(text)
    for x in (p.get("planos") if isinstance(p.get("planos"), list) else [])[:16]:
        if not isinstance(x, dict):
            continue
        v = round(calc.num_br(x.get("mensal")), 2)
        total, months = round(calc.num_br(x.get("total")), 2), int(calc.num_br(x.get("meses")))
        if v <= 0 and total <= 0:
            continue
        extra = {}
        if v <= 0 or months >= 2 or (not subscription_tips.checks(str(x.get("trecho") or ""), v, cmp) and not _price_excerpt(v, text)):
            did_find = _period_plan(v, total, months, pers)
            if not did_find:
                refused_items += 1
                continue
            total, months, ln = did_find
            v = round(total / months, 2)
            extra = {"total": total, "meses": months, "pct": _pct_near(ln, text, months), "trecho": ln[:160]}
        name = _row(x.get("plano"), 50) or "Plano"
        if all(_plan_key({"plano": name, **extra}) != _plan_key(y) for y in plans):
            plans.append({"plano": name, "mensal": v, **extra})
    ref = usual(plans, before)
    promos, seen_items = [], set()
    for x in (p.get("promocoes") if isinstance(p.get("promocoes"), list) else [])[:16]:
        if not isinstance(x, dict):
            continue
        excerpt = _row(x.get("trecho"), 200)
        tc = subscription_tips.to_compare(excerpt)
        price, total = round(calc.num_br(x.get("preco")), 2), round(calc.num_br(x.get("total")), 2)
        if (len(tc) < 3 or tc not in cmp) and (price > 0 or total > 0):
            # A IA não copiou o trecho igual à página: vale o pedaço da página com o preço em reais
            excerpt = _price_excerpt(price if price > 0 else total, text) or excerpt
            tc = subscription_tips.to_compare(excerpt)
        months = int(calc.num_br(x.get("meses")))
        nums = subscription_tips.numbers(excerpt)
        if not (1 <= months <= 36 and any(abs(n - months) < 0.01 for n in nums)):
            months = 0
        if price <= 0 and total > 0 and months:
            price, by_total = round(total / months, 2), total
        else:
            by_total = 0
        if price <= 0 or len(tc) < 3 or tc not in cmp or not any(abs(n - (by_total or price)) < 0.006 for n in nums):
            refused_items += 1
            continue
        near = _near(tc, text)
        until = calc.parse_data(str(x.get("ate") or "")[:10])
        if until and until < today:
            continue  # já acabou
        until = until if until and _written_date(until, near) else None
        plan_data = _row(x.get("plano"), 50)
        after = round(calc.num_br(x.get("depois")), 2)
        if after and not any(abs(n - after) < 0.006 for n in subscription_tips.numbers(near)):
            after = 0
        # O preço dos primeiros meses com o de depois escrito em reais («R$ 9,90/mês nos dois primeiros meses, depois R$ 19,90») também diz que é por
        # tempo limitado
        intro = after > price and any(abs(n - after) < 0.006 for n in _brl_amounts(near))
        if not until and not intro and not _LIMITED.search(subscription_tips.normal(near)):
            continue  # não diz que é por tempo limitado: o plano de sempre
        normal = after or ref.get(subscription_tips.normal(plan_data)) or (min(ref.values()) if len(ref) == 1 else 0)
        if normal and price > normal * CHEAP_F:
            continue  # não é mais barato que o de sempre
        who = _row(x.get("quem"), 60)
        if who and subscription_tips.to_compare(who) not in cmp:
            who = ""
        key = (subscription_tips.normal(plan_data), price, months)
        if key in seen_items:
            continue
        seen_items.add(key)
        promos.append({"plano": plan_data, "preco": price, "meses": months, "normal": round(normal, 2), "ate": until.isoformat() if until else "",
                       "quem": who, "trecho": excerpt[:160], **({"total": by_total} if by_total else {})})
    # O plano de vários meses com o desconto escrito na página (economize 44%) também entra, com o preço por mês, o total e o desconto; sem
    # o desconto escrito, fica só nos planos. O preço normal dele é o do plano mais curto do mesmo nome (o Standard mensal para o Standard
    # anual em 12x); sem um para comparar, vale o desconto escrito (de pelo menos 8%)
    for y in plans:
        if not y.get("pct") or (y.get("meses") or 1) < 2:
            continue
        short = _shortest(y, plans)
        normal = short["mensal"] if short else 0
        key = (subscription_tips.normal(y["plano"]), y["mensal"], y["meses"])
        if (y["mensal"] > normal * CHEAP_F if normal else y["pct"] < round((1 - CHEAP_F) * 100)) or key in seen_items:
            continue
        seen_items.add(key)
        promos.append({"plano": y["plano"], "preco": y["mensal"], "meses": y["meses"], "normal": normal, "ate": "", "quem": "",
                       "trecho": y["trecho"], "total": y["total"], "pct": y["pct"], "periodo": True})
    return {"planos": plans, "promocoes": sorted(promos, key=lambda y: y["preco"])}, refused_items


def promo_id(sid, x):
    return "promo:" + sid + ":" + hashlib.sha1(repr((subscription_tips.normal(x.get("plano")), x["preco"], x.get("meses") or 0)).encode()).hexdigest()[:10]


def counting(read, today=None):
    """As promoções de uma leitura que ainda valem (a data de até quando não passou)."""
    today = (today or date.today()).isoformat()
    return [x for x in (read or {}).get("promocoes") or [] if not x.get("ate") or x["ate"] >= today]


def row(name, x):
    """ "HBO Max: R$ 9,90 por mês por 3 meses (depois R$ 29,90)"; o plano de vários meses com o desconto: "Nuvem Jogos:
    R$ 11,67 por mês no plano de 12 meses (R$ 140,00), 30% a menos"."""
    if x.get("periodo"):
        t = f"{name}: {calc.fmt_brl(x['preco'])} por mês no plano de {x['meses']} meses ({calc.fmt_brl(x.get('total') or 0)})"
        return t + (f", {x['pct']}% a menos" if x.get("pct") else "") + (f", em {x['onde']}" if x.get("onde") else "")
    t = f"{name}: {calc.fmt_brl(x['preco'])} por mês"
    if x.get("meses"):
        t += f" por {x['meses']} {'mês' if x['meses'] == 1 else 'meses'}"
    if x.get("normal"):
        t += f" (depois {calc.fmt_brl(x['normal'])})"
    if x.get("onde"):
        t += f", em {x['onde']}"  # A de um parceiro diz onde
    return t


TEXTS = {
    "pendente": "ainda não conferida",
    "sem_acesso": "o site não deixa o GerencIA abrir a página",
    "sem_precos": "o preço em reais só aparece no navegador",
    "erro_ia": "a IA não conseguiu ler",
    "nao_confere": "a IA citou preços que não estão na página",
    "ia_desligada": "a IA está desligada",
    "sem_ia": "sem IA no Home Assistant",
    "busca_vazia": "nem a busca da IA achou o preço por mês",
}

# ---------------------------------------------------------------- a IA simulada (testes e desenvolvimento)

_YES_PLAN = re.compile(r"^(?:Plano )?(.+?): R\$ ?(\d+,\d{2}) por m[eê]s$", re.I)
_YES_PROMO = re.compile(r"^(?:Oferta|Promoção|Black Friday)[^:]*: (.+?) por R\$ ?(\d+,\d{2}) por m[eê]s(?: nos (\d+) primeiros meses)?"
                        r"(?:, depois R\$ ?(\d+,\d{2}))?(?:, até (\d{2})/(\d{2})/(\d{4}))?(?:, para (.+?))?\.?$", re.I)


def mocked(text):
    """A IA de mentira: "Plano Básico: R$ 29,90 por mês" é um plano; "Oferta: Básico por R$ 9,90 por mês nos 3
    primeiros meses, depois R$ 29,90, até 30/11/2026, para novos assinantes" é uma promoção."""
    out = {"planos": [], "promocoes": []}
    for ln in str(text or "").splitlines():
        ln = ln.strip()
        m = _YES_PROMO.match(ln)
        if m:
            out["promocoes"].append({"plano": m.group(1), "preco": calc.num_br(m.group(2)), "meses": int(m.group(3) or 0),
                                     "depois": calc.num_br(m.group(4)) if m.group(4) else 0,
                                     "ate": f"{m.group(7)}-{m.group(6)}-{m.group(5)}" if m.group(5) else "",
                                     "quem": m.group(8) or "", "trecho": ln[:160]})
            continue
        m = _YES_PLAN.match(ln)
        if m:
            out["planos"].append({"plano": m.group(1), "mensal": calc.num_br(m.group(2)), "trecho": ln[:120]})
    return out
