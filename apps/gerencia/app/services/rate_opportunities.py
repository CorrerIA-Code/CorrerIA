"""Oportunidades de investimento (Mais › Invest › Oportunidades): as taxas do dia comparadas com o que a pessoa quer (Avisar quando passar
de) e com os investimentos dela.

1. Tesouro Direto: a tabela "Investir" do site oficial (um CSV separado por ponto e vírgula: título, rendimento, mínimo, preço e
vencimento); se ela não abrir, os dados abertos do Tesouro Transparente (os títulos à venda no dia mais novo).
2. Páginas de ofertas (só com a IA ligada): a IA lista os CDB, RDB, LC, LCI, LCA e as caixinhas e cofrinhos das contas que aparecem lá,
com o nome e a condição que a página escreve, e cada taxa só vale se o trecho citado estiver escrito na página, com aquele número.
3. A conta (equivalente, passes_target e compare_mine) fica no calc.py, igual à da tela."""
import hashlib
import re
import unicodedata
from datetime import date, datetime, timedelta
from urllib.parse import urlparse, urlsplit

from services import subscription_tips
from services import calc
from services import investment_tax, known_banks, offer_range

# as famílias do Tesouro que entram nas oportunidades; Renda+ e Educa+ (para a aposentadoria e a faculdade, pagos em
# parcelas) e IGP-M ficam de fora
FAMILIES = ("selic", "pre", "ipca")
INDEXER_FAMILY = {"selic": "selic_mais", "pre": "pre", "ipca": "ipca_mais", "renda": "ipca_mais", "educa": "ipca_mais"}
PRODUCTS_LIST = {"cdb": "CDB", "rdb": "RDB", "lc": "LC", "lci": "LCI", "lca": "LCA", "conta": "Caixinha"}
# quanto a taxa precisa subir para uma oportunidade já avisada ser avisada de novo, na unidade da família
ROSE = {"pos": 1.0, "pre": 0.10, "ipca": 0.10}
MAX_PAGES = 10
URL_RE = re.compile(r"^https?://[^\s/$.?#][^\s]*$", re.I)


def normal(t):
    t = unicodedata.normalize("NFKD", str(t or ""))
    return re.sub(r"\s+", " ", "".join(c for c in t if not unicodedata.combining(c)).lower()).strip()


def slug(t):
    return re.sub(r"[^a-z0-9]+", "-", normal(t).replace("+", " mais ")).strip("-")


def decode(raw):
    """O CSV do Tesouro vem em Windows-1252 (às vezes em UTF-8)."""
    if isinstance(raw, str):
        return raw
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("cp1252", "replace")


def br_date(s):
    """dd/mm/aaaa -> aaaa-mm-dd ("" se não for data)."""
    m = re.fullmatch(r"\s*(\d{1,2})/(\d{1,2})/(\d{4})\s*", str(s or ""))
    if not m:
        return ""
    try:
        return date(int(m.group(3)), int(m.group(2)), int(m.group(1))).isoformat()
    except ValueError:
        return ""


def treasury_family(name):
    n = normal(name)
    for key, fam in (("renda+", "renda"), ("educa+", "educa"), ("igpm", "igpm"), ("igp-m", "igpm"), ("ipca", "ipca"),
                       ("prefixado", "pre"), ("selic", "selic"), ("reserva", "selic")):
        if key in n:
            return fam
    return ""


_YIELD_IDX = re.compile(r"^\s*(SELIC|IPCA)\s*(?:\+\s*(-?\d[\d.,]*)\s*%?)?\s*$", re.I)
_YIELD_PRE = re.compile(r"^\s*(\d[\d.,]*)\s*%\s*$")


def yield_value(txt):
    """ "SELIC + 0,1064%" -> ("selic_mais", 0.1064); "SELIC" -> ("selic_mais", 0); "IPCA + 7,82%" -> ("ipca_mais",
    7.82); "15,10%" -> ("pre", 15.1). Outra coisa: None."""
    m = _YIELD_IDX.match(str(txt or ""))
    if m:
        return ("selic_mais" if m.group(1).upper() == "SELIC" else "ipca_mais", calc.num_br(m.group(2), 0.0) if m.group(2) else 0.0)
    m = _YIELD_PRE.match(str(txt or ""))
    if m:
        return ("pre", calc.num_br(m.group(1)))
    return None


def title(name, indexer, rate, due_date, minimum=0.0, price=0.0):
    return {"id": "td:" + slug(name), "nome": name, "origem": "tesouro", "fonte": "Tesouro Direto", "produto": "tesouro",
            "familia": treasury_family(name), "indexador": indexer, "taxa": round(float(rate), 4),
            "vencimento": due_date, "liquidez": "diaria", "minimo": round(float(minimum or 0), 2), "preco": round(float(price or 0), 2)}


def read_invest(raw):
    """A tabela Investir do site do Tesouro Direto: Título;Rendimento anual do título;Investimento mínimo;Preço
    unitário de investimento;Vencimento do Título. Devolve os títulos (as linhas que não se entendem ficam fora)."""
    out = []
    for row in decode(raw).splitlines():
        cols = [c.strip().strip('"').strip() for c in row.split(";")]
        if len(cols) < 5 or not cols[0]:
            continue
        r, due_d = yield_value(cols[1]), br_date(cols[4])
        if not r or not due_d:
            continue
        out.append(title(re.sub(r"\s+", " ", cols[0]), r[0], r[1], due_d, calc.num_br(cols[2]), calc.num_br(cols[3])))
    return out


OPEN_DATA_COLUMNS = ("tipo titulo", "data vencimento", "data base", "taxa compra")  # o começo do nome de cada uma no arquivo


def open_data_file(card, domain):
    """O endereço do CSV na ficha do conjunto de dados abertos (o package_show do CKAN): o mais novo, só do domínio de sempre."""
    result = card.get("result") if isinstance(card, dict) else None
    files = [r for r in (result.get("resources") if isinstance(result, dict) else None) or [] if isinstance(r, dict) and str(r.get("format")).upper() == "CSV"]
    for r in sorted(files, key=lambda r: str(r.get("last_modified") or ""), reverse=True):
        part = urlsplit(str(r.get("url") or ""))
        if part.scheme == "https" and not part.username and (part.hostname == domain or str(part.hostname).endswith("." + domain)):
            return part.geturl()
    raise ValueError("a ficha dos dados abertos não diz onde está o arquivo")


def _open_data_order(header):
    """Em que posição está cada coluna que se lê, pelo nome; ValueError quando falta uma."""
    names = [calc._strip_accent(c).strip().lower() for c in header]
    order = [next((i for i, n in enumerate(names) if n.startswith(wanted)), None) for wanted in OPEN_DATA_COLUMNS]
    if None in order:
        raise ValueError(f"os dados abertos não têm mais a coluna «{OPEN_DATA_COLUMNS[order.index(None)]}»")
    return order


def read_transparent(rows):
    """Os dados abertos do Tesouro Transparente (Tipo Titulo;Data Vencimento;Data Base;Taxa Compra Manha;...): todas as
    datas, uma linha por título e dia. Fica o dia mais novo, só com os títulos à venda (taxa de compra maior que 0).
    Devolve (títulos, o dia das taxas)."""
    day, item_list, order = "", [], None
    for row in rows:
        cols = [c.strip().strip('"').strip() for c in decode(row).strip().split(";")]
        if len(cols) < 4:
            continue
        if order is None:
            order = _open_data_order(cols)
            continue
        if len(cols) <= max(order):
            continue
        cols = [cols[i] for i in order]
        due_d, base = br_date(cols[1]), br_date(cols[2])
        rate = calc.num_br(cols[3], 0.0)
        fam = treasury_family(cols[0])
        if not due_d or not base or rate <= 0 or fam not in INDEXER_FAMILY or base < day:
            continue
        if base > day:
            day, item_list = base, []
        name = re.sub(r"\s+", " ", cols[0])
        item_list.append(title(f"{name} {due_d[:4]}", INDEXER_FAMILY[fam], rate, due_d))
    return item_list, day


def of_treasury(title_list):
    """Os títulos que entram nas oportunidades (Selic, Prefixado e IPCA+), do vencimento mais perto ao mais longe."""
    return sorted((t for t in title_list or [] if t.get("familia") in FAMILIES), key=lambda t: (FAMILIES.index(t["familia"]), t["vencimento"], t["nome"]))


# ---------------------------------------------------------------- páginas de ofertas (lidas pela IA)

_RATE = re.compile(r"\d[\d.,]*\s?%|\bCDI\b|\bIPCA\b|\bpr[eé][- ]?fixad", re.I)


def clean_url(u):
    u = str(u or "").strip()
    return u if URL_RE.match(u) and len(u) <= 400 else ""


def domain(url):
    return (urlparse(url).hostname or "").removeprefix("www.")


def rate_excerpts(text):
    """Só as partes da página com taxa (%, CDI, IPCA, prefixado), para mandar pouco texto à IA."""
    return subscription_tips.price_excerpts(text, limit=14000, margin=260, default_value=_RATE)


PROMPT = """Este é o texto de uma página de investimentos de um banco, corretora ou conta digital ({url}).
Liste as ofertas de CDB, RDB, LC, LCI e LCA e as caixinhas, cofrinhos e contas que rendem uma taxa (produto "conta"),
com a taxa escrita no texto. Uma oferta por taxa: "100% do CDI" e "até 120% do CDI para clientes X" são duas.

Responda só com JSON, sem texto fora dele:
{{"ofertas": [{{"emissor": "o banco ou a conta (ex.: Nubank)", "nome": "o nome do produto na página (ex.: Caixinha Turbo), ou vazio",
  "produto": "cdb | rdb | lc | lci | lca | conta", "condicao": "a condição para essa taxa, curta (ex.: clientes Ultravioleta; até R$ 10 mil), ou vazio",
  "indexador": "cdi_pct | cdi_mais | pre | ipca_mais",
  "taxa": número (110 para 110% do CDI; 1.5 para CDI + 1,5%; 14.2 para 14,2% ao ano; 7.1 para IPCA + 7,1%),
  "vencimento": "AAAA-MM-DD ou vazio", "liquidez": "diaria | vencimento | vazio", "minimo": número em reais ou 0,
  "trecho": "o pedaço do texto, copiado igual, com a taxa"}}]}}

Regras: só o que está escrito no texto (não invente nem calcule); fundos, ações, debêntures, CRI, CRA e Tesouro ficam
de fora; "rende até X% do CDI" vale X; sem nenhuma oferta, {{"ofertas": []}}.

Texto da página:
<<<
{trechos}
>>>"""


def offers_prompt(url, excerpts):
    return PROMPT.format(url=url, trechos=excerpts)


def _in_range(offer, indices, log):
    """A taxa faz sentido com a Selic de hoje? A recusada vai para o Registro: numa virada do juro, pode ser uma oferta de verdade."""
    ranges, selic = offer_range.of(indices)
    low, high = ranges[offer["indexador"]]
    if low <= offer["taxa"] <= high:
        return True
    log(f"Ofertas: fora da faixa, {rate_txt(offer)} em {offer['fonte']}. Vale de {num_txt(low)} a {num_txt(high)}"
        + (f", com a Selic em {num_txt(selic)}%." if selic is not None else ", sem a Selic do Banco Central."))
    return False


def _offer(o, today, cmp, url, seen_items, indices=None, log=lambda *a: None):
    """Uma oferta da IA, limpa: produto com FGC, indexador conhecido, o trecho escrito no texto (cmp) com aquele número e taxa
    que faz sentido. Devolve (oferta, recusada); a repetida volta (None, False)."""
    if not isinstance(o, dict):
        return None, False
    prod = str(o.get("produto") or "").strip().lower()
    idx = str(o.get("indexador") or "").strip().lower()
    rate = calc.num_br(o.get("taxa"), None)
    if prod not in PRODUCTS_LIST or idx not in ("cdi_pct", "cdi_mais", "pre", "ipca_mais") or rate is None:
        return None, True
    if not subscription_tips.checks(str(o.get("trecho") or ""), rate, cmp):
        return None, True
    if not _in_range({"indexador": idx, "taxa": rate, "fonte": domain(url)}, indices, log):
        return None, True
    issuer = re.sub(r"\s+", " ", str(o.get("emissor") or "")).strip()[:60]
    prod_name = re.sub(r"\s+", " ", str(o.get("nome") or "")).strip()[:40]
    condition = re.sub(r"\s+", " ", str(o.get("condicao") or "")).strip().rstrip(".")[:90]
    due_d = calc.parse_data(o.get("vencimento"))
    due_d = due_d.isoformat() if due_d and due_d > today else ""
    liq = o.get("liquidez") if o.get("liquidez") in ("diaria", "vencimento") else ""
    key = (prod, issuer.lower(), prod_name.lower(), idx, round(rate, 4), due_d, liq, condition.lower())
    if key in seen_items:
        return None, False
    seen_items.add(key)
    return {"id": "of:" + hashlib.sha1(repr((url, *key)).encode()).hexdigest()[:12],
            "nome": (f"{prod_name} ({issuer})" if prod_name and issuer and issuer.lower() not in prod_name.lower() else prod_name)
                    or f"{PRODUCTS_LIST[prod]} {issuer}".strip(), "origem": "pagina", "fonte": domain(url), "url": url,
            "produto": prod, "emissor": issuer, "condicao": condition, "familia": calc.GROUP_IDX[idx], "indexador": idx, "taxa": round(rate, 4),
            "vencimento": due_d, "liquidez": liq,
            "minimo": round(max(0.0, calc.num_br(o.get("minimo"), 0.0)), 2)}, False


def clear_offers(parsed, text, url, today=None, **selic):
    """Fica só com as ofertas que a página confirma: produto com FGC, indexador conhecido, o trecho escrito na página com aquele
    número e taxa que faz sentido (selic: os indices e o log do _offer). Devolve (ofertas, quantas ficaram de fora)."""
    today = today or date.today()
    item_list = parsed.get("ofertas") if isinstance(parsed, dict) else parsed if isinstance(parsed, list) else []
    cmp = subscription_tips.to_compare(text)
    out, seen_items, refused = [], set(), 0
    for o in (item_list if isinstance(item_list, list) else [])[:60]:
        item, refused_one = _offer(o, today, cmp, url, seen_items, **selic)
        refused += refused_one
        if item:
            out.append(item)
    return out, refused


# ---------------------------------------------------------------- As ofertas buscadas na internet

# O banco sem página de ofertas, ou com uma que não abre ou não mostra as taxas (pede o login), ganha a busca na internet, pela IA Para
# pesquisar na internet. Cada taxa precisa estar no trecho que a IA copiou da página; a página que abre e não tem o trecho fica de fora.
SEARCH_DAYS = 15        # a publicação mais velha que vale
MAX_SEARCH = 8          # bancos numa busca
MAX_OFFER_SEARCH = 40
PAGE_FAILED = ("sem_acesso", "sem_ofertas", "nao_confere")

PROMPT_SEARCH = """Use a busca na web agora. Hoje é {hoje}.
Procure as ofertas de renda fixa com garantia do FGC (CDB, RDB, LC, LCI e LCA, e as caixinhas e cofrinhos que rendem
uma taxa) que estes bancos e corretoras mostram hoje ao público: {bancos}.
Procure na página de investimentos de cada um e em publicações recentes, de até {dias} dias, que listam as ofertas da
vitrine dele (sites de notícias de investimentos). Uma oferta por taxa: "100% do CDI" e "até 120% do CDI para clientes X"
são duas.

Responda só com JSON, sem texto fora dele:
{{"ofertas": [{{"onde": "o banco ou a corretora da lista onde a oferta está (ex.: o nome como está na lista)",
  "emissor": "o banco que emite (ex.: Banco Sol)", "nome": "o nome do produto, ou vazio",
  "produto": "cdb | rdb | lc | lci | lca | conta", "condicao": "a condição para essa taxa, curta, ou vazio",
  "indexador": "cdi_pct | cdi_mais | pre | ipca_mais",
  "taxa": número (110 para 110% do CDI; 1.5 para CDI + 1,5%; 14.2 para 14,2% ao ano; 7.1 para IPCA + 7,1%),
  "vencimento": "AAAA-MM-DD ou vazio", "liquidez": "diaria | vencimento | vazio", "minimo": número em reais ou 0,
  "fonte": "o endereço https da página onde está a oferta", "data": "AAAA-MM-DD da publicação (hoje, na página do próprio banco)",
  "trecho": "o pedaço da página, copiado igual, com a taxa"}}]}}

Regras: só o que está escrito na página (não invente nem calcule); fundos, ações, debêntures, CRI, CRA e Tesouro ficam
de fora; no máximo {max} ofertas; sem nenhuma, {{"ofertas": []}}. Se você não consegue buscar na web, {{"erro": "sem_busca"}}."""


def search_prompt(banks, today=None):
    return PROMPT_SEARCH.format(hoje=(today or date.today()).strftime("%d/%m/%Y"), bancos="; ".join(banks), dias=SEARCH_DAYS, max=MAX_OFFER_SEARCH)


def _of_database(where, banks):
    """O banco cadastrado que é este ("Banco Lua Investimentos" é o Lua; "Banco Azul" é o Azul), ou ""."""
    n = _bank_name(where)
    if not n:
        return ""
    for b in banks:
        nb = _bank_name(b)
        if nb and (n == nb or re.search(r"(?<![a-z0-9])" + re.escape(nb) + r"(?![a-z0-9])", n)
                   or re.search(r"(?<![a-z0-9])" + re.escape(n) + r"(?![a-z0-9])", nb)):
            return b
    return ""


def clear_search(parsed, banks, today=None, so_https=True, **selic):
    """As ofertas da busca na internet, limpas como as das páginas (o trecho com a taxa), de um dos bancos pedidos, com a
    página (https) e a data da publicação (até SEARCH_DAYS dias). Devolve (ofertas, recusadas)."""
    today = today or date.today()
    item_list = parsed.get("ofertas") if isinstance(parsed, dict) else []
    out, seen_items, refused = [], set(), 0
    for o in (item_list if isinstance(item_list, list) else [])[:80]:
        if not isinstance(o, dict):
            continue
        bank = _of_database(o.get("onde") or o.get("emissor"), banks)
        url = clean_url(o.get("fonte"))
        data = calc.parse_data(o.get("data"))
        # a publicação de até SEARCH_DAYS dias (amanhã vale: o fuso de quem publicou)
        recent = bool(data) and timedelta(days=-1) <= today - data <= timedelta(days=SEARCH_DAYS)
        if not bank or not url or (so_https and not url.lower().startswith("https://")) or not recent:
            refused += 1
            continue
        excerpt = str(o.get("trecho") or "")
        item, refused_one = _offer(o, today, subscription_tips.to_compare(excerpt), url, seen_items, **selic)
        refused += refused_one
        if item:
            item.update(origem="busca", banco=bank, data=data.isoformat(), trecho=re.sub(r"\s+", " ", excerpt).strip()[:200])
            if not item["emissor"]:
                item["emissor"] = bank
            out.append(item)
            if len(out) >= MAX_OFFER_SEARCH:
                break
    return out, refused


def check_on_page(item, text):
    """A página da oferta, aberta, tem o trecho com a taxa? (a que não abre, como uma que pede login, fica)"""
    return subscription_tips.checks(item.get("trecho") or "", item.get("taxa") or 0, subscription_tips.to_compare(text))


def banks_for_search(d, read_pages):
    """Os bancos que vão para a busca: os sem página e os com uma página que não abriu ou não mostrou as taxas
    (read_pages: {url: {status}}). No máximo MAX_SEARCH, na ordem de Mais › Bancos."""
    read_items = read_pages or {}
    pages, without = pages_of_banks(d)
    failed = {p["banco"] for p in pages if (read_items.get(p["url"]) or {}).get("status") in PAGE_FAILED}
    out = []
    for b in d.get("bancos") or []:
        name = str(b.get("nome") or "").strip() if isinstance(b, dict) else ""
        if name and (name in without or name in failed) and name not in out:
            out.append(name)
    return out[:MAX_SEARCH]


_SIMULATED = re.compile(r"\b(CDB|RDB|LCI|LCA|LC|Caixinha|Cofrinho)\s+(.+?)\s+(?:(\d+(?:,\d+)?)%\s+do\s+CDI|CDI\s*\+\s*(\d+(?:,\d+)?)%|"
                       r"IPCA\s*\+\s*(\d+(?:,\d+)?)%|(\d+(?:,\d+)?)%\s+ao\s+ano)", re.I)


def simulated(text):
    """A IA de mentira (GERENCIA_IA_MOCK, nos testes e na prévia do servidor): "CDB Banco Sol 130% do CDI",
    "LCA Banco Lua IPCA + 6,5%"… cada linha assim vira uma oferta."""
    out = []
    for row in str(text or "").splitlines():
        m = _SIMULATED.search(row)
        if not m:
            continue
        idx, rate = next((k, v) for k, v in zip(("cdi_pct", "cdi_mais", "ipca_mais", "pre"), m.groups()[2:]) if v)
        due_d = re.search(r"vence em (\d{1,2}/\d{1,2}/\d{4})", row)
        cond = re.search(r"\(([^)]{3,90})\)", row)
        account = m.group(1).lower() in ("caixinha", "cofrinho")
        out.append({"emissor": m.group(2).strip(), "produto": "conta" if account else m.group(1).lower(), "indexador": idx, "taxa": calc.num_br(rate),
                    "nome": m.group(1) if account else "", "condicao": cond.group(1) if cond else "",
                    "vencimento": br_date(due_d.group(1)) if due_d else "", "liquidez": "diaria" if "diária" in row.lower() else "",
                    "minimo": 0, "trecho": row.strip()})
    return {"ofertas": out}


# ---------------------------------------------------------------- avaliar e avisar

def num_txt(v, homes=2):
    """> "15,10"; 130 -> "130"; > "113,9" (casas=0: inteiro quando dá, senão uma casa)."""
    if homes == 0:
        return str(int(round(v))) if abs(v - round(v)) < 0.05 else f"{v:.1f}".replace(".", ",")
    return f"{v:.{homes}f}".replace(".", ",")


def rate_txt(x):
    """Como o banco escreve: "Selic + 0,11%", "15,10% ao ano", "IPCA + 7,82%", "130% do CDI", "CDI + 1,50%"."""
    t, k = float(x.get("taxa") or 0), x.get("indexador")
    if k == "selic_mais":
        return f"Selic + {num_txt(t)}%" if t > 0.004 else "Selic"
    if k == "pre":
        return f"{num_txt(t)}% ao ano"
    if k == "ipca_mais":
        return f"IPCA + {num_txt(t)}%"
    if k == "cdi_pct":
        return f"{num_txt(t, 0)}% do CDI"
    if k == "cdi_mais":
        return f"CDI + {num_txt(t)}%"
    return ""


def value_txt(group, v):
    """O valor na unidade da família: "112% do CDI", "13,20% ao ano", "IPCA + 6,10%"."""
    return {"pos": f"{num_txt(v, 0)}% do CDI", "pre": f"{num_txt(v)}% ao ano", "ipca": f"IPCA + {num_txt(v)}%"}.get(group, "")


def _bank_name(name):
    """O nome do banco para achar a página pronta: sem acento, sem pontuação e sem o "banco" do começo."""
    n = re.sub(r"[^a-z0-9]+", " ", normal(name)).strip()
    return re.sub(r"^banco ", "", n)


def ready_page(name):
    """A página pronta do banco com este nome ("Nubank", "Banco Inter", "Nubank Ultravioleta"), ou "". Vem da tabela dos bancos: a página pública em que a taxa está escrita."""
    return known_banks.offers_page(_bank_name(name))


def pages_of_banks(d):
    """As páginas de ofertas dos bancos cadastrados: [{banco, url}] (a do banco ou a pronta, sem repetir, até 10) e os
    nomes dos bancos sem página."""
    pages, without, sights = [], [], set()
    for b in d.get("bancos") or []:
        if not isinstance(b, dict) or not str(b.get("nome") or "").strip():
            continue
        url = clean_url(b.get("ofertas")) or ready_page(b.get("nome"))
        if not url:
            without.append(str(b["nome"]).strip())
        elif url not in sights and len(pages) < MAX_PAGES:
            sights.add(url)
            pages.append({"banco": str(b["nome"]).strip(), "url": url})
    return pages, without


def migrate_pages(d, old):
    """As páginas que a pessoa tinha posto à mão (antes) vão para o banco do mesmo endereço, se ele não tiver
     uma página e a pronta não for a mesma: bancocoral.com.br vai para o Banco Coral."""
    for url in (old if isinstance(old, list) else []):
        url = clean_url(url)
        if not url:
            continue
        dom = re.sub(r"[^a-z0-9]", "", domain(url))
        for b in d.get("bancos") or []:
            if not isinstance(b, dict) or b.get("ofertas") or _same_ready(b, url):
                continue
            n = _bank_name(b.get("nome")).replace(" ", "")
            if len(n) >= 3 and n in dom:
                b["ofertas"] = url
                break


def _same_ready(b, url):
    """A página é a pronta do banco (já vale sem pôr nada)?"""
    p = ready_page(b.get("nome"))
    return bool(p) and domain(p) == domain(url)


def every_one(cache, pages, banks=None):
    """As oportunidades de agora: os títulos do Tesouro, as ofertas das páginas que a pessoa ainda tem na lista e as da busca na internet dos bancos
    que ainda vão para a busca (bancos)."""
    ops = of_treasury((cache.get("tesouro") or {}).get("titulos"))
    for url in pages or []:
        ops += [o for o in ((cache.get("paginas") or {}).get(url) or {}).get("ofertas") or [] if isinstance(o, dict)]
    if banks:
        ops += [o for o in (cache.get("busca") or {}).get("ofertas") or [] if isinstance(o, dict) and o.get("banco") in banks]
    return ops


def rate(ops, d, today=None):
    """Cada oportunidade com o equivalente em CDB, se passa do que a pessoa quer e como fica perto dos investimentos
    dela; da melhor para a pior dentro de cada família."""
    ind, aj, invs = d.get("indices") or {}, d.get("ajustes") or {}, d.get("investimentos") or []
    out = []
    for x in ops:
        eq = calc.equivalent(x, ind, today)
        if not eq:
            continue
        out.append({**x, "eq": eq, "passa": calc.passes_target(x, aj, ind, today, invs), "meus": calc.compare_mine(x, invs, ind, today)})
    order = list(calc.GROUP_TARGET)
    return sorted(out, key=lambda x: (order.index(x["eq"]["grupo"]), -x["eq"]["valor"], x["nome"]))


def to_notify(rated, notified):
    """As que passam do que a pessoa quer e ainda não foram avisadas (ou subiram desde o aviso). Devolve (novas, o
    registro novo dos avisos: {id: valor avisado}); a que deixou de passar é esquecida (volta a avisar se passar de novo)."""
    they_pass = [x for x in rated if x["passa"]]
    new_list = [x for x in they_pass if x["id"] not in notified
             or x["eq"]["valor"] >= float(notified[x["id"]]) + ROSE[x["eq"]["grupo"]] - 1e-9]
    ids = {x["id"] for x in new_list}
    return new_list, {x["id"]: (x["eq"]["valor"] if x["id"] in ids else notified[x["id"]]) for x in they_pass}


def notice_row(x):
    """ "Tesouro IPCA+ 2032: IPCA + 7,82%"; com o imposto de LCI ou LCA: ", como CDB de 112% do CDI"; acima de todos os seus: "(o seu
    melhor: IPCA + 6,10%)"."""
    t = f"{x['nome']}: {rate_txt(x)}"
    if x.get("condicao"):
        t += f" ({x['condicao']})"
    if investment_tax.is_special(x):
        t += f", como CDB de {value_txt(x['eq']['grupo'], x['eq']['valor'])}"
    m = x.get("meus")
    if m and m["abaixo"] == m["n"]:
        t += f" (o seu melhor: {value_txt(x['eq']['grupo'], m['melhor']['valor'])})"
    return t


def now_text(dt=None):
    return (dt or datetime.now()).strftime("%d/%m às %H:%M")
