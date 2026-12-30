"""O que apareceu no mundo e ainda não está nas tabelas: um streaming, uma loja da internet, uma rede de rua e um modelo de IA. Toda semana, o robô
compara as páginas públicas e as listas abertas com as tabelas e abre uma issue por assunto, com a linha já escrita. O que ele já contou fica em seen.json, e não volta. Também diz quando um streaming
da tabela sai da lista por duas semanas. Não muda tabela nenhuma: quem escolhe o que entra na tela é uma pessoa."""
import collections
import datetime
import html
import json
import re
import unicodedata

import fetch
import watch

NAME = "O que apareceu de novo"
STATE, TABLES = "seen", ("streamings", "subscriptions", "stores", "starting-models", "ai-prices")
STREAMING, SHOPS, CHAINS, MODELS = "streamings", "lojas", "redes", "modelos"
JUSTWATCH = "https://www.justwatch.com/br"  # a página que qualquer um abre, e o robots.txt deixa; a API deles é paga e pede contrato: não usar
COUPONS = "https://www.pelando.com.br/sitemaps/coupons_recent.xml"
BRANDS = "https://raw.githubusercontent.com/osmlab/name-suggestion-index/main/data/brands/"  # as redes de cada país, a lista aberta do OpenStreetMap
KINDS = {"shop/wholesale": "atacado", "shop/supermarket": "mercado", "shop/department_store": "departamento", "shop/electronics": "eletrônicos", "amenity/pharmacy": "farmácia", "shop/pet": "pet",
         "amenity/fuel": "posto"}
PROVIDER = re.compile(r'<a[^>]+href="/br/provedor/[\w-]+"[^>]*>(.*?)</a>', re.S)
PART_OF = re.compile(r"(?i)\b(?:channels?|with ads|store|premium)\b|cinema|justwatch")  # um canal dentro do Prime Video, um plano ou um cinema não é outro streaming
# «cupom-magalu-rdollar-100-off»: o nome vem entre «cupom» e a primeira palavra que não é de nome
COUPON = re.compile(r"/d/cupom-((?:(?!(?:de|do|da|em|no|na|com|so|para|ate|acima|oferece|exclusivo|cashback|r?dollar|economize)-|\d)[a-z]+-){1,3})")
MANY_COUPONS = 3  # com menos do que isto, costuma ser uma marca ou um erro de quem escreveu
MIN_ROWS = {STREAMING: 40, SHOPS: 200, CHAINS: 20}  # com menos, a lista veio pela metade
GONE_DAYS = 14


def plain(text):
    """Minúsculas, sem acento, com o + escrito plus: como as tabelas guardam as palavras."""
    text = unicodedata.normalize("NFD", str(text).lower().replace("+", " plus"))
    return " ".join(re.sub(r"[^a-z0-9 ]+", " ", "".join(c for c in text if unicodedata.category(c) != "Mn")).split())


def is_known(name, words, exact=()):
    """Se um nome já é de alguém da tabela: a palavra inteira, ou só o começo dela quando termina em *."""
    name = plain(name)
    return name in {plain(x) for x in exact} or any(re.search(rf"\b{re.escape(plain(w.rstrip('*')))}" + ("" if w.endswith("*") else r"\b"), name) for w in words if plain(w))


def streamings(download):
    """({nome: ""} dos serviços de filme e série do Brasil, todos os nomes da página)."""
    names = set()
    for m in PROVIDER.finditer(download(JUSTWATCH).decode("utf-8", "replace")):
        alt = re.search(r'alt="([^"]+)"', m[1])
        names.add(" ".join(html.unescape(alt[1] if alt else re.sub(r"<[^>]+>", "", m[1])).split())[:60])
    names.discard("")
    if len(names) < MIN_ROWS[STREAMING]:
        raise fetch.WrongPage("a página dos streamings veio pela metade ou mudou de forma")
    return {n: "" for n in names if not PART_OF.search(n)}, names


def shops(download):
    """{nome: quantos cupons de agora} das lojas que mais aparecem."""
    text = download(COUPONS).decode("utf-8", "replace")
    if text.count("<loc>") < MIN_ROWS[SHOPS]:
        raise fetch.WrongPage("a lista dos cupons veio pela metade ou mudou de forma")
    count = collections.Counter(m[1].strip("-").replace("-", " ") for m in COUPON.finditer(text))
    return {name: n for name, n in count.items() if n >= MANY_COUPONS}


def chains(download):
    """{nome: o tipo} das redes de rua do Brasil."""
    found = {}
    for path, kind in KINDS.items():
        items = json.loads(download(f"{BRANDS}{path}.json")).get("items") or []
        found |= {x["displayName"]: kind for x in items if "br" in [str(place).lower() for place in (x.get("locationSet") or {}).get("include", [])]}
    if len(found) < MIN_ROWS[CHAINS]:
        raise fetch.WrongPage("a lista das redes de rua veio pela metade ou mudou de forma")
    return found


def table_words(data):
    """{assunto: (as palavras, os nomes exatos)} do que as tabelas já têm. data: {tabela: o data dela}."""
    services, stores = data["streamings"]["servicos"], data["stores"]
    names = [x["nome"] for part in ("lojas", "redes", "clubes") for x in stores[part]] + [a for x in stores["lojas"] for a in x.get("apelidos", [])]
    return {STREAMING: ([w for s in services for w in s["palavras"]], [w for s in services for w in s.get("exatas", [])]),
            SHOPS: (names, ()), CHAINS: (names + stores["atacados"] + stores["postos"], ())}


def row(kind, name, facts):
    """Uma linha da issue; no streaming, com o que colar nas duas tabelas."""
    if kind == STREAMING:
        return json.dumps({"nome": name, "palavras": [plain(name)]}, ensure_ascii=False)
    if kind == MODELS:
        return f"{name}: entrada {facts['entrada']:g}, saída {facts['saida']:g} dólares por milhão"
    return f"{name}: {facts} cupons agora" if kind == SHOPS else f"{name}: {facts}"


TITLES = {STREAMING: "Streaming novo no Brasil", SHOPS: "Loja nova nos cupons", CHAINS: "Rede de rua nova no Brasil", MODELS: "Modelo de IA novo"}
WHAT = {STREAMING: ("a página do JustWatch do Brasil", "veja se é por assinatura e se muita gente usa. Se sim, cole a linha em `tables/streamings.json` e ponha o serviço, com a página de preços, em `tables/subscriptions.json`."),
        SHOPS: ("os cupons do Pelando", "se a loja vende de tudo ou muita gente usa, ponha em `lojas` da `tables/stores.json`, com o endereço da busca."),
        CHAINS: ("as redes do OpenStreetMap", "se a rede tem site com preço, ponha em `redes` da `tables/stores.json`; um atacadista, em `atacados`; uma bandeira de posto, em `postos`."),
        MODELS: ("as páginas de preço da Anthropic, do Google e da OpenAI", "compare a nota e o preço com os de `tables/starting-models.json` e veja se muda o modelo de uma chave nova (`padrao`) ou o melhor custo-benefício (`indicados`).")}


def issue(kind, new, today):
    names, (where, todo) = sorted(new, key=str.lower), WHAT[kind]
    return {"mark": f"newcomers {kind} {watch.fingerprint(' '.join(names))[:16]}", "follows": f"newcomers {kind} ", "title": f"{TITLES[kind]}: {', '.join(names[:4])}" + (f" e mais {len(names) - 4}" if len(names) > 4 else ""),
            "body": f"**De onde:** {where}, em {today}.\n\n```text\n" + "\n".join(row(kind, n, new[n]) for n in names).replace("```", "'''") + f"\n```\n\n**O que fazer:** {todo} Se não serve, feche esta issue: o robô não conta o mesmo nome de novo."}


def gone(services, names, before, today):
    """({nome: desde quando não está na página, "" se está}, as issues) dos streamings da tabela que já estiveram nela."""
    here = {s["nome"] for s in services if any(is_known(n, s["palavras"], s.get("exatas", ())) for n in names)}
    now = {s["nome"]: "" if s["nome"] in here else before[s["nome"]] or today for s in services if s["nome"] in here or s["nome"] in before}
    out = {n: since for n, since in now.items() if since}
    late = sorted(n for n, since in out.items() if _days(since, today) >= GONE_DAYS)
    return now, [{"mark": f"newcomers gone {watch.fingerprint(' '.join(late))[:16]}", "follows": "newcomers gone ", "title": f"Streaming que saiu da página do Brasil: {', '.join(late)}",
                  "body": "Não aparece mais no JustWatch: " + ", ".join(f"{n} (desde {out[n]})" for n in late) + ".\n\n**O que fazer:** veja se o serviço acabou ou mudou de nome e corrija `tables/streamings.json` e "
                          "`tables/subscriptions.json`. Quem já escolheu o serviço continua com ele."}] if late else []


def _days(since, today):
    return (datetime.date.fromisoformat(today) - datetime.date.fromisoformat(since)).days


def review(data, state, today, download=fetch.download):
    """(o que já foi visto, as issues, o que não deu para ler). data: {tabela: o data dela}. A primeira vez de um assunto só anota o que existe."""
    known, issues, failed = table_words(data), [], []
    state = {**state, "presenca": state.get("presenca", {})}

    def compare(kind, found):
        new = {n: facts for n, facts in found.items() if kind == MODELS or not is_known(n, *known[kind])}
        fresh = {n: facts for n, facts in new.items() if n not in state.get(kind, [])}
        if fresh and kind in state:
            issues.append(issue(kind, fresh, today))
        state[kind] = sorted({*state.get(kind, []), *new})
    for kind, read in ((STREAMING, streamings), (SHOPS, shops), (CHAINS, chains)):
        try:
            found = read(download)
        except fetch.WrongPage as e:
            issues.append({"mark": f"newcomers {kind} form", "title": f"{NAME}: não entendi a lista ({kind})", "body": f"**O que houve:** {e}.\n\n**O que fazer:** o `robot/newcomers.py` precisa aprender a forma nova."})
        except (fetch.FetchError, ValueError) as e:
            failed.append(f"{NAME}: {kind}, {e}")
        else:
            if kind == STREAMING:
                found, names = found
                state["presenca"], late = gone(data["streamings"]["servicos"], names, state["presenca"], today)
                issues += late
            compare(kind, found)
    compare(MODELS, {name: prices[-1] for name, prices in data["ai-prices"]["modelos"].items()})
    return state, issues, failed
