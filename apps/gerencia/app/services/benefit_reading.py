"""Os benefícios lidos pela IA (Mais › Benefícios › Ler com IA), de um print, uma foto, um PDF, um texto colado ou a página oficial do plano
ou do cartão.

1. A IA lista os benefícios (nome, quantidade ou valor, se renova, a condição e o trecho de onde tirou).
2. Do texto colado e da página, cada um só vale se o trecho citado estiver escrito lá; com quantidade ou valor, o número precisa estar no
trecho (senão vira vantagem, sem o número). Do print e da foto não há texto para conferir.
3. A pessoa confere a lista e cadastra os escolhidos. O período de cada um é o calc.ciclo_beneficio.
4. Na mesma leitura, as oportunidades: o que a pessoa ganha a mais cumprindo uma condição escrita ali (ter um valor investido, gastar um
valor no cartão por mês, um plano mais caro), conferidas do mesmo jeito. Quanto falta é o calc.progresso_meta."""
import re
from datetime import date

from services import subscription_tips
from services import calc
from shared.text_sizes import NAME, TEXT

KINDS = ("contagem", "saldo", "vantagem")
RENEWS = ("mes", "ano", "nunca")
CURRENCIES = ("BRL", "USD")

# as partes da página que falam de benefício (para mandar pouco texto à IA)
_KEY = re.compile(r"sala vip|lounge|priority pass|acesso|cashback|seguro|milha|pontos|cr[eé]dito|anuidade|frete|desconto|"
                    r"benef[ií]cio|vantage|gr[aá]tis|gratuit|assist[eê]ncia|concierge|inclu[ií]|incluso|US\$|R\$|"
                    r"por m[eê]s|por ano|credit|perk|benefit|lounge|insurance|included", re.I)
SPELLED_OUT = {"um": 1, "uma": 1, "dois": 2, "duas": 2, "tres": 3, "quatro": 4, "cinco": 5, "seis": 6, "sete": 7, "oito": 8,
           "nove": 9, "dez": 10, "onze": 11, "doze": 12, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
           "seven": 7, "eight": 8, "nine": 9, "ten": 10, "twelve": 12}


def excerpts(text, limit=14000):
    t = subscription_tips.price_excerpts(text, limit=limit, margin=300, default_value=_KEY)
    return t or str(text or "")[:limit]


def source_name(d, origin):
    """De onde vem o benefício, em palavras, para a IA saber qual plano ou cartão olhar na página."""
    o = str(origin or "")
    if o.startswith("fixo:"):
        r = next((x for x in d.get("recorrencias") or [] if isinstance(x, dict) and x.get("id") == o[5:]), None)
        return str(r.get("descricao") or "").strip() if r else ""
    if o.startswith("conta:"):
        for bc in d.get("bancos") or []:
            for c in (bc.get("contas") or []) if isinstance(bc, dict) else []:
                if isinstance(c, dict) and c.get("id") == o[6:]:
                    parts = [str(bc.get("nome") or "banco").strip()]
                    if c.get("nivel"):
                        parts.append("nível " + str(c["nivel"]).strip())
                    if c.get("cartao"):
                        parts.append(("cartão " + str(c.get("cartao_nivel") or "").strip()).strip())
                    if c.get("debito_global"):
                        parts.append(f"cartão de débito global em {c['debito_global']}")
                    if c.get("credito_global"):
                        parts.append(f"cartão de crédito global em {c['credito_global']}")
                    return ", ".join(parts)
    return ""


# Sem De onde vêm escolhido, a IA recebe as contas e os fixos da casa e diz de qual vem cada benefício; o que ela deixa vazio, o app acha pelo nome
# do banco ou do fixo escrito no benefício.


def origins(d, today=None):
    """As origens possíveis de um benefício: [(código, nome)]: cada conta de banco ("Banco · Pessoa") e cada fixo de
    gasto que vale este mês ou depois (sem os recebimentos e os aportes, como o ben_recurrings da tela)."""
    ym = (today or date.today()).isoformat()[:7]
    out = []
    for bc in d.get("bancos") or []:
        if not isinstance(bc, dict):
            continue
        for c in bc.get("contas") or []:
            if isinstance(c, dict) and c.get("id"):
                name = str(bc.get("nome") or "Banco").strip() + (" · " + str(c["pessoa"]).strip() if c.get("pessoa") else "")
                out.append(("conta:" + str(c["id"]), name))
    for r in d.get("recorrencias") or []:
        if (isinstance(r, dict) and r.get("id") and r.get("tipo") != "receita" and not r.get("aporte")
                and str(r.get("descricao") or "").strip() and not (r.get("fim") and str(r["fim"]) < ym)):
            out.append(("fixo:" + str(r["id"]), str(r["descricao"]).strip()))
    return out


def _has_words(n, text):
    """O nome (normalizado) está no texto (normalizado) como palavras inteiras?"""
    return bool(n) and re.search(r"(?<![a-z0-9])" + re.escape(n) + r"(?![a-z0-9])", text) is not None


def source_by_name(d, text, today=None):
    """De onde vem pelo que está escrito no benefício ("Prêmio Banco Azul", "Créditos do Plano Sol"): o fixo cujo nome
    aparece (o mais comprido), senão o banco: a conta da pessoa citada, a única do banco ou a primeira. "" sem nenhum."""
    t = subscription_tips.normal(text)
    if not t:
        return ""
    recurrings = [(len(n), code_id) for code_id, name in origins(d, today) if code_id.startswith("fixo:")
             for n in [subscription_tips.normal(name)] if len(n) >= 4 and _has_words(n, t)]
    if recurrings:
        return max(recurrings)[1]
    findings = []
    for bc in d.get("bancos") or []:
        if not isinstance(bc, dict):
            continue
        n = re.sub(r"^banco ", "", subscription_tips.normal(bc.get("nome")))
        accounts = [c for c in bc.get("contas") or [] if isinstance(c, dict) and c.get("id")]
        if len(n) >= 3 and accounts and _has_words(n, t):
            findings.append((len(n), bc, accounts))
    if not findings:
        return ""
    _, bc, accounts = max(findings, key=lambda x: x[0])
    of_person = [c for c in accounts if c.get("pessoa") and _has_words(subscription_tips.normal(c["pessoa"]), t)]
    return "conta:" + str((of_person or accounts)[0]["id"])


def give_origins(d, items, goals, today=None):
    """Depois do limpar: o que a IA deixou sem origem ganha a do nome (source_by_name, pelo nome, a condição e o
    trecho); cada um com origem leva também "de", o nome dela, para a tela e para o CorrerIA."""
    names = dict(origins(d, today))
    for x in list(items) + list(goals):
        if not x.get("origem"):
            o = source_by_name(d, " ".join(str(x.get(k) or "") for k in ("nome", "ganha", "plano", "obs", "trecho")), today)
            if o:
                x["origem"] = o
        if x.get("origem") in names:
            x["de"] = names[x["origem"]]
        else:
            x.pop("origem", None)


SOURCES_TXT = ("\nSem a origem escolhida, cada benefício e cada oportunidade vem de um destes (o código entre colchetes): {lista}."
               " Em \"origem\", ponha o código quando o texto disser de onde vem (o nome do banco, da conta, do cartão ou da"
               " assinatura, ou a pessoa); sem certeza, \"\".")


PROMPT = """Você lê {fonte}{de} e lista os benefícios que a pessoa ganha: salas VIP, créditos de uso, cashback, seguros, milhas, frete grátis, descontos e serviços incluídos.
Para cada benefício, devolva:
- "nome": curto e claro, até 40 caracteres (ex.: "Sala VIP", "Créditos de API", "Seguro viagem", "Cashback").
- "tipo": "contagem" se for uma quantidade de usos (ex.: 6 acessos à sala VIP por ano); "saldo" se for um valor em dinheiro para gastar (ex.: US$ 100 de créditos por mês); "vantagem" para o resto (seguro, cashback em %, desconto, frete grátis, acesso ilimitado).
- "total": a quantidade ou o valor, como número (6; 100); 0 numa vantagem.
- "moeda": "BRL" ou "USD" no saldo; "" no resto.
- "renova": "mes" se renova todo mês, "ano" se renova todo ano, "nunca" se não renova ou não diz.
- "condicao": a condição, curta (ex.: "com 1 acompanhante", "gastando R$ 5 mil por mês"); "" se não houver.
- "trecho": o pedaço do texto onde aparece o benefício, copiado exatamente como está (até 100 caracteres).
- "descricao": o que é e para que serve, para quem nunca ouviu falar, em uma ou duas frases curtas (até 160 caracteres; ex.: "Clube de restaurantes: dois pratos pelo preço de um nos parceiros"); aqui pode usar o que você sabe.
- "site": o endereço oficial do benefício (https://…), se houver um conhecido; "" se não souber.
- "validade": "AAAA-MM-DD" se o benefício tiver prazo para acabar (ex.: vale até 31/12/2026); "" se não tiver.
- "cartoes": lista com "credito" e/ou "debito" quando o benefício valer só para um desses cartões da conta; [] no resto.
Liste também, em "oportunidades", o que a pessoa ganha a mais cumprindo uma condição escrita ali, com o valor da condição:
- "tipo": "investido" se for ter um valor investido ou aplicado (ex.: anuidade grátis com R$ 50 mil investidos; o nível Black a partir de R$ 100 mil); "gasto" se for gastar um valor no cartão (ex.: sala VIP gastando R$ 3 mil por mês); "plano" se for um plano mais caro, com o preço dele (ex.: o plano de 2 TB por R$ 34,99 por mês).
- "valor": o valor da condição ou o preço do plano, em reais, como número (50000; 3000; 34.99).
- "periodo": "mes" ou "ano", como estiver escrito (no gasto e no plano); "" no investido.
- "ganha": o que a pessoa ganha, curto, até 40 caracteres (ex.: "Sem anuidade", "Sala VIP", "Nível Black", "2 TB e mais 4 pessoas").
- "plano": o nome do plano mais caro, só no tipo "plano"; "" no resto.
- "trecho": o pedaço do texto onde aparece a condição com o valor, copiado exatamente como está (até 100 caracteres).
Use só o que estiver escrito{onde}. Não use o que você sabe de memória (só na "descricao" e no "site"). Ignore preços, tarifas, taxas de juros e propaganda sem benefício concreto.{qual} No máximo 20 benefícios e 10 oportunidades.{prox}{origens}
Responda somente com JSON válido, sem markdown e sem texto antes ou depois, neste formato:
{{"beneficios":[{{"nome":"","tipo":"vantagem","total":0,"moeda":"","renova":"nunca","condicao":"","trecho":"","validade":"","cartoes":[],"descricao":"","site":""{org_fmt}}}],"oportunidades":[{{"tipo":"investido","valor":0,"periodo":"","ganha":"","plano":"","trecho":""{org_fmt}}}]{prox_fmt}}}{texto}"""


# Só com o banco e o nível (Identificar benefícios sem print, texto nem página): o que a IA sabe dele, para conferir
OPENS = "Você lê {fonte}{de} e lista os benefícios que a pessoa ganha:"
RULE = "Use só o que estiver escrito{onde}. Não use o que você sabe de memória (só na \"descricao\" e no \"site\")."
# Pesquisando na internet, no site oficial de hoje (a IA Para pesquisar na internet): de memória, a IA trazia nomes e valores velhos, como um nível
# que o banco já trocou de nome e de valor
MEMORY_PROMPT = PROMPT.replace(OPENS, "Pesquise na internet, no site oficial do banco ou da empresa, os benefícios que a pessoa ganha com {de}:").replace(
    RULE, "Hoje é {hoje}. Use o que o site oficial de {de} diz hoje, para o nível e o cartão dela: os bancos trocam os nomes dos"
    " níveis, os valores e os benefícios, então não use o que você lembra de antes. Sem achar no site, use o que outras páginas"
    " recentes dizem; sem certeza de um número, use \"vantagem\" com total 0; se não souber, devolva as listas vazias. Em"
    " \"trecho\", escreva \"\".").replace("o nível Black a partir de R$ 100 mil", "o nível de cima a partir de R$ 100 mil").replace(
    "\"Nível Black\", ", "")


# Numa conta de banco, o nível de conta logo acima do dela e quanto ele pede investido (vai para Próximo nível e Pede investido, em Editar banco; não
# entra nas oportunidades, que já mostram o próximo nível da conta)
NEXT = ("\nEm \"proximo_nivel\", o nível de conta logo acima do da pessoa nesse banco, com o nome que o banco usa hoje: \"nivel\" (o nome), \"valor\""
        " (quanto ele pede investido, em reais, como número) e \"trecho\" (como acima); {{\"nivel\":\"\",\"valor\":0,\"trecho\":\"\"}} se não"
        " houver. Esse nível não entra em \"oportunidades\", nem o que vale para o nível que ela já tem (o que ele pede para"
        " continuar nele não é oportunidade).")
NEXT_FMT = ',"proximo_nivel":{{"nivel":"","valor":0,"trecho":""}}'


def prompt(origin="", url="", text="", attachment=False, price=0, memoria=False, account=False, today="", options=None):
    nxt = {"prox": NEXT.replace("{{", "{").replace("}}", "}") if account else "", "prox_fmt": NEXT_FMT.replace("{{", "{").replace("}}", "}") if account else ""}
    # Sem a origem, a lista das contas e dos fixos, e o "origem" de cada um
    opc = [] if origin or memoria else list(options or [])
    nxt["origens"] = SOURCES_TXT.format(lista="; ".join(f"[{c}] {n}" for c, n in opc)) if opc else ""
    nxt["org_fmt"] = ',"origem":""' if opc else ""
    if memoria:
        which = (" Os benefícios são só os do nível e do cartão dela; os de um nível acima entram em \"oportunidades\", com o valor que"
                " ele pede" + (", menos o logo acima, que vai em \"proximo_nivel\"." if account else "."))
        return MEMORY_PROMPT.format(de=origin, qual=which, texto="", hoje=today or date.today().strftime("%d/%m/%Y"), **nxt)
    if url:
        source, where = f"a página {url}", " na página"
    elif attachment:
        source, where = "a imagem ou o PDF anexado" + (" e o texto abaixo" if text else ""), " ali"
    else:
        source, where = "o texto abaixo", " no texto"
    # os benefícios são só os do plano ou do cartão da pessoa; os planos mais caros entram nas oportunidades
    which = (f" Se houver vários planos, níveis ou cartões, os benefícios são só os de {origin}; os outros, mais caros, entram em"
            f" \"oportunidades\"." if origin else "")
    if price > 0:
        which += f" A pessoa paga hoje {calc.fmt_brl(price)} por mês: num \"plano\", só os que custam mais que isso."
    body = f"\n\n{'Trechos da página' if url else 'Texto'}:\n<<<\n{text}\n>>>" if text else ""
    return PROMPT.format(fonte=source, de=f" (de: {origin})" if origin else "", onde=where, qual=which, texto=body, **nxt)


def has_number(excerpt, value):
    """O número (em algarismos ou por extenso, até doze) está escrito no trecho?"""
    if any(abs(n - value) < 0.006 for n in subscription_tips.numbers(excerpt)):
        return True
    return any(SPELLED_OUT.get(w) == value for w in subscription_tips.normal(excerpt).split())


def has_value(excerpt, value):
    """O valor está no trecho, em algarismos ou com «mil» e «milhão» («R$ 50 mil» é 50000; «R$ 1,5 milhão», 1500000)?"""
    if has_number(excerpt, value):
        return True
    for m in re.finditer(r"(\d[\d.,]*|\b[a-zê]+)\s*(mil|milh(?:ão|ões|ao|oes))\b", str(excerpt or ""), re.I):
        times, spelled = 1000 if m.group(2).lower() == "mil" else 1_000_000, SPELLED_OUT.get(subscription_tips.normal(m.group(1)))
        if any(abs(n * times - value) < 0.6 for n in subscription_tips.numbers(m.group(1)) or ([spelled] if spelled else [])):
            return True
    return False


GOAL_KINDS = ("investido", "gasto", "plano")


def clear_goals(parsed, text=None, valid=None):
    """As oportunidades que a IA devolveu, limpas: com texto, só as que estão escritas lá, com o valor no trecho (a IA não inventa o número).
    validas: os códigos de origem que a IA podia dar. Devolve (oportunidades, recusadas)."""
    item_list = parsed.get("oportunidades") if isinstance(parsed, dict) else None
    cmp = subscription_tips.to_compare(text) if text else None
    exit_, refused, seen_items = [], 0, set()
    for o in item_list if isinstance(item_list, list) else []:
        if not isinstance(o, dict) or o.get("tipo") not in GOAL_KINDS:
            continue
        wins = re.sub(r"\s+", " ", str(o.get("ganha") or "")).strip()[:NAME]
        value = round(calc.num_br(o.get("valor")), 2)
        excerpt = re.sub(r"\s+", " ", str(o.get("trecho") or "")).strip()[:160]
        if not wins or value <= 0:
            continue
        if cmp is not None:
            tc = subscription_tips.to_compare(excerpt)
            if len(tc) < 3 or tc not in cmp:
                refused += 1
                continue
        if excerpt and not has_value(excerpt, value):
            refused += 1
            continue
        key = (o["tipo"], value, subscription_tips.normal(wins))
        if key in seen_items:
            continue
        seen_items.add(key)
        item = {"tipo": o["tipo"], "valor": value, "ganha": wins, "trecho": excerpt}
        if o["tipo"] != "investido":
            item["periodo"] = "ano" if o.get("periodo") == "ano" else "mes"
        plan_data = re.sub(r"\s+", " ", str(o.get("plano") or "")).strip()[:NAME]
        if o["tipo"] == "plano" and plan_data:
            item["plano"] = plan_data
        if valid and str(o.get("origem") or "") in valid:
            item["origem"] = str(o["origem"])
        exit_.append(item)
    return exit_, refused


def account_levels(d, origin, only_counts=False):
    """Os níveis que a pessoa já tem na conta (o da conta e o do cartão; only_counts: só o da conta), para não virarem oportunidade nem próximo nível."""
    o = str(origin or "")
    if not o.startswith("conta:"):
        return []
    for bc in d.get("bancos") or []:
        for c in (bc.get("contas") or []) if isinstance(bc, dict) else []:
            if isinstance(c, dict) and c.get("id") == o[6:]:
                return [str(c[k]).strip() for k in (("nivel",) if only_counts else ("nivel", "cartao_nivel")) if str(c.get(k) or "").strip()]
    return []


def of_current_level(wins, levels_list):
    """A oportunidade é só o nível que a pessoa já tem ("Banco Azul Prime" sendo Prime)?"""
    g = f" {subscription_tips.normal(wins)} "
    return any(f" {subscription_tips.normal(n)} " in g for n in levels_list if subscription_tips.normal(n))


SITE_RE = re.compile(r"https://[A-Za-z0-9.-]+\.[A-Za-z]{2,}(/\S*)?")


def about(b):
    """O que é o benefício e o site oficial, limpos: {descricao?, url?}."""
    out = {}
    d = re.sub(r"\s+", " ", str((b or {}).get("descricao") or "")).strip()[:TEXT] if isinstance(b, dict) else ""
    if d:
        out["descricao"] = d
    u = str((b or {}).get("site") or (b or {}).get("url") or "").strip() if isinstance(b, dict) else ""
    if SITE_RE.fullmatch(u) and len(u) <= 300:
        out["url"] = u
    return out


# Pesquisando na internet, como está hoje (a IA Para pesquisar na internet), e não de memória
EXPLAIN_PROMPT = """Pesquise na internet e explique, para quem nunca ouviu falar, o benefício "{nome}"{de}, como ele é hoje ({hoje}): o que é e para que serve, em uma ou duas frases curtas (até 200 caracteres), e o endereço oficial dele (https://…), de preferência a página do próprio banco ou da empresa.
Use o que os sites oficiais dizem hoje, não o que você lembra de antes. Não invente: sem achar o que é, devolva "descricao" vazia; sem achar o site, "site" vazio.
Responda somente com JSON válido, sem markdown e sem texto antes ou depois, neste formato:
{{"descricao":"","site":""}}"""


# Sem achar na internet (ou com uma IA de pesquisar que não busca), uma segunda vez pelo que a IA de conversar sabe; um nome conhecido, como o saldo
# de uma loja, ela explica
EXPLAIN_KNOWS_PROMPT = """Explique, para quem nunca ouviu falar, o benefício "{nome}"{de}: o que é, para que serve e como usar, em uma ou duas frases curtas (até 200 caracteres), e o endereço oficial dele (https://…), se tiver certeza.
Use o que você sabe dele. Sem saber o que é, devolva "descricao" vazia; sem certeza do site, "site" vazio.
Responda somente com JSON válido, sem markdown e sem texto antes ou depois, neste formato:
{{"descricao":"","site":""}}"""


def explain_prompt(name, origin="", today="", do_research=True):
    src = f" (de {origin})" if origin else ""
    if not do_research:
        return EXPLAIN_KNOWS_PROMPT.format(nome=str(name or "").strip()[:60], de=src)
    return EXPLAIN_PROMPT.format(nome=str(name or "").strip()[:60], de=src, hoje=today or date.today().strftime("%d/%m/%Y"))


def simulated_explanation(name):
    """A IA simulada (testes e prévia): um texto inventado, sem site."""
    return {"descricao": f"{str(name).strip()}: benefício de exemplo, explicado pela IA simulada.", "site": ""}


def clear_next(parsed, text=None):
    """O próximo nível da conta que a IA devolveu: {nivel, valor, trecho} ou None. Com texto, só se estiver escrito lá, com o valor no trecho (como
    as oportunidades)."""
    p = parsed.get("proximo_nivel") if isinstance(parsed, dict) else None
    if not isinstance(p, dict):
        return None
    level = re.sub(r"\s+", " ", str(p.get("nivel") or "")).strip()[:NAME]
    value = round(calc.num_br(p.get("valor")), 2)
    excerpt = re.sub(r"\s+", " ", str(p.get("trecho") or "")).strip()[:160]
    if not level or value <= 0:
        return None
    if text:
        tc = subscription_tips.to_compare(excerpt)
        if len(tc) < 3 or tc not in subscription_tips.to_compare(text) or not has_value(excerpt, value):
            return None
    elif excerpt and not has_value(excerpt, value):
        return None
    return {"nivel": level, "valor": value, "trecho": excerpt}


def _currency(m, excerpt):
    m = str(m or "").upper()
    if m in CURRENCIES:
        return m
    if "R$" in excerpt:
        return "BRL"
    return "USD" if re.search(r"US\$|USD|d[oó]lar|\$", excerpt, re.I) else "BRL"


def clear(parsed, text=None, valid=None):
    """Os benefícios que a IA devolveu, limpos. Com texto (a página ou o que foi colado), só fica o que está escrito lá. validas: os códigos de
    origem que a IA podia dar. Devolve (beneficios, recusados)."""
    item_list = parsed.get("beneficios") if isinstance(parsed, dict) else parsed
    cmp = subscription_tips.to_compare(text) if text else None
    exit_, refused_items, seen_items = [], 0, set()
    for b in (item_list if isinstance(item_list, list) else []):
        if not isinstance(b, dict):
            continue
        name = re.sub(r"\s+", " ", str(b.get("nome") or "")).strip()[:NAME]
        if not name:
            continue
        excerpt = re.sub(r"\s+", " ", str(b.get("trecho") or "")).strip()[:160]
        if cmp is not None:
            tc = subscription_tips.to_compare(excerpt)
            if len(tc) < 3 or tc not in cmp:
                refused_items += 1
                continue
        kind = b.get("tipo") if b.get("tipo") in KINDS else "vantagem"
        total = round(calc.num_br(b.get("total")), 2) if kind != "vantagem" else 0
        # a quantidade ou o valor precisa estar no trecho (a IA não inventa o número)
        if kind != "vantagem" and (total <= 0 or (excerpt and not has_number(excerpt, total))):
            kind, total = "vantagem", 0
        renews = b.get("renova") if b.get("renova") in RENEWS and kind != "vantagem" else "nunca"
        obs = re.sub(r"\s+", " ", str(b.get("condicao") or b.get("obs") or "")).strip()[:TEXT]
        key = (subscription_tips.normal(name), kind, total)
        if key in seen_items:
            continue
        seen_items.add(key)
        item = {"nome": name, "tipo": kind, "renova": renews, "trecho": excerpt}
        item.update(about(b))
        if kind != "vantagem":
            item["total"] = total
        if kind == "saldo":
            item["moeda"] = _currency(b.get("moeda"), excerpt)
        if obs:
            item["obs"] = obs
        validity = calc.parse_data(b.get("validade"))
        if validity:
            item["validade"] = validity.isoformat()
        cards = [c for c in ("debito", "credito") if c in (b.get("cartoes") if isinstance(b.get("cartoes"), list) else [])]
        if cards:
            item["cartoes"] = cards
        if valid and str(b.get("origem") or "") in valid:
            item["origem"] = str(b["origem"])
        exit_.append(item)
    return exit_, refused_items


# ---------------------------------------------------------------- a IA simulada (testes e desenvolvimento)

# o que a IA simulada "sabe" de um banco (só o nome e o nível, sem fonte): um exemplo inventado
SAMPLE_MEMORY = "Cashback de 1% nas compras no cartão\n2 acessos à sala VIP por ano\nSeguro viagem internacional\nPróximo nível: Ouro, a partir de R$ 250 mil investidos"

SAMPLE_ATTACHMENT = ("6 acessos à sala VIP por ano, com 1 acompanhante\nUS$ 100 em créditos de uso por mês\nSeguro viagem internacional\n"
                 "Anuidade grátis com R$ 50 mil investidos")


def mocked(text):
    """O que a IA simulada acha: uma linha por benefício (sala VIP, créditos em R$ ou US$, seguro, cashback, frete)."""
    exit_, goals, nxt = [], [], None
    for ln in re.split(r"[\n;•]+", str(text or "")):
        ln = ln.strip()
        n = subscription_tips.normal(ln)
        din = re.search(r"R\$\s?([\d.,]+)(\s*mil\b)?", ln)
        # o próximo nível da conta: "Próximo nível: Ouro, a partir de R$ 250 mil investidos"
        pn = re.match(r"(?i)pr[oó]ximo n[ií]vel:\s*([^,]+)", ln)
        if pn and din:
            nxt = {"nivel": pn.group(1).strip(), "valor": calc.num_br(din.group(1)) * (1000 if din.group(2) else 1), "trecho": ln[:100]}
            continue
        # a condição para ganhar mais: investindo, gastando no cartão ou um plano mais caro ("Plano X por R$ 120 por mês")
        if din and re.search(r"\binvestid|\baplicad|\bgastando\b|\bgastar\b|^plano\b", n):
            v = calc.num_br(din.group(1)) * (1000 if din.group(2) else 1)
            kind = "investido" if re.search(r"\binvestid|\baplicad", n) else "gasto" if re.search(r"\bgast", n) else "plano"
            wins = ("Sem anuidade" if "anuidade" in n else "Sala VIP" if "sala vip" in n else
                     re.sub(r"(?i)\s*(por|com|gastando|gastar|a partir de)\s+R\$.*$", "", ln).strip() or "Benefício")
            goals.append({"tipo": kind, "valor": v, "periodo": "ano" if re.search(r"\bpor ano\b|\bao ano\b", n) else "mes" if kind != "investido" else "",
                          "ganha": wins[:40], "plano": re.sub(r"(?i)\s+por\s+R\$.*$", "", ln).strip() if kind == "plano" else "", "trecho": ln[:100]})
            continue
        if not n or re.search(r"\b(anuidade|tarifa|mensalidade|preco)\b", n):  # preço não é benefício
            continue
        renews = "ano" if re.search(r"\bpor ano\b|\bao ano\b|\banua", n) else "mes" if re.search(r"\bpor mes\b|\bao mes\b|\bmensa", n) else "nunca"
        cond = re.search(r"com \d+ acompanhantes?", ln)
        b = {"trecho": ln[:100], "renova": renews, "condicao": cond.group(0) if cond else "", "moeda": "", "total": 0}
        qty_count = re.search(r"\b(\d+)\s+(acessos?|entradas?|usos?|visitas?)\b", n)
        din = re.search(r"(US\$|R\$)\s?([\d.,]+)", ln)
        if "sala vip" in n or "lounge" in n:
            b.update(nome="Sala VIP", tipo="contagem" if qty_count else "vantagem", total=int(qty_count.group(1)) if qty_count else 0)
        elif din:
            b.update(nome="Créditos de uso" if "credito" in n else "Saldo", tipo="saldo", total=calc.num_br(din.group(2)),
                     moeda="USD" if din.group(1) == "US$" else "BRL")
        elif "seguro" in n:
            b.update(nome="Seguro viagem" if "viagem" in n else "Seguro", tipo="vantagem", renova="nunca")
        elif "cashback" in n:
            b.update(nome="Cashback", tipo="vantagem", renova="nunca")
        elif "frete" in n:
            b.update(nome="Frete grátis", tipo="vantagem", renova="nunca")
        else:
            continue
        exit_.append(b)
    r = {"beneficios": exit_, "oportunidades": goals}
    if nxt:
        r["proximo_nivel"] = nxt
    return r
