"""Os sites oficiais das marcas e os encurtadores de link, para o «É golpe?» do CorrerIA (scam-signs.json). Um site só entra sozinho quando duas fontes confirmam: o
Wikidata ou o Banco Central dizem que ele é da empresa, e o registro.br diz que o dono dele é o CNPJ dela. Um encurtador, quando está em duas listas abertas. O resto
vira issue, e nada sai da tabela sozinho."""
import copy
import json
import re
import time
import urllib.parse

import central_bank
import fetch

WIKIDATA = "https://www.wikidata.org/w/api.php"
OWNERS = "https://rdap.registro.br/domain/"
MISP = "https://raw.githubusercontent.com/MISP/misp-warninglists/main/lists/url-shortener/list.json"
URL_SHORTENERS = "https://raw.githubusercontent.com/PeterDaveHello/url-shorteners/master/list"
# Cada fonte: o nome no registro da rodada e a página que uma pessoa abre
NAMES = {"Wikidata": "Sites oficiais no Wikidata", "Banco Central": "Sites oficiais no Banco Central", "registro.br": "Donos dos sites no registro.br", "GitHub": "Encurtadores de link"}
PAGES = {"Wikidata": "https://www.wikidata.org/wiki/Property:P856", "Banco Central": central_bank.SOURCE, "registro.br": "https://registro.br/tecnologia/ferramentas/whois/",
         "GitHub": "https://github.com/MISP/misp-warninglists/tree/main/lists/url-shortener"}
ANSWER_BYTES, OWNER_BYTES = 12 * 1024 * 1024, 512 * 1024
PAUSE = 1.5  # segundos entre um pedido e outro ao mesmo site
IDS_AT_ONCE = 50  # o que a API do Wikidata aceita num pedido
MOST_NEW = 100  # encurtadores numa rodada: mais do que isso, alguma lista mudou de assunto
HOST = re.compile(r"(?=.{4,80}$)[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+")
LISTS = ("encurtadores", "iscas", "finais", "finais_com_barra")


def site_of(address):
    """«https://www.exemplo.com.br/x» → exemplo.com.br; "" quando não é um endereço."""
    text = str(address or "").strip()
    try:
        host = (urllib.parse.urlsplit(text if "//" in text else "//" + text).hostname or "").lower().removeprefix("www.")
    except ValueError:
        return ""
    return host if HOST.fullmatch(host) else ""


def registered(site):
    """O domínio que tem dono: conta.exemplo.com.br → exemplo.com.br."""
    return ".".join(site.split(".")[-3 if site.endswith(".br") else -2:])


def is_foreign(site):
    """O da empresa em outro país (exemplo.it): não é o que a pessoa daqui usa."""
    return len(site.rsplit(".", 1)[-1]) == 2 and not site.endswith(".br")


def is_known(site, brand):
    return any(site == known or site.endswith("." + known) for known in (brand["site"], *brand["outros"]))


def wikidata_sites(ids, get):
    """{o código do Wikidata: {site}}: os sites oficiais (P856) que valem hoje."""
    found = {}
    for start in range(0, len(ids), IDS_AT_ONCE):
        if start:
            time.sleep(PAUSE)
        query = urllib.parse.urlencode({"action": "wbgetentities", "props": "claims", "format": "json", "ids": "|".join(ids[start:start + IDS_AT_ONCE])})
        try:
            for code, item in json.loads(get(f"{WIKIDATA}?{query}", ANSWER_BYTES))["entities"].items():
                claims = [c for c in item.get("claims", {}).get("P856", []) if c["rank"] != "deprecated" and "P582" not in c.get("qualifiers", {})]
                found[code] = {site_of(c["mainsnak"].get("datavalue", {}).get("value")) for c in claims} - {""}
        except (ValueError, LookupError, TypeError, AttributeError) as e:
            raise fetch.WrongPage("a resposta mudou de forma") from e
    return found


def read_owner(site, get):
    """O começo do CNPJ do dono de um .br; "": o registro não diz; None: o domínio não existe."""
    try:
        answer = json.loads(get(OWNERS + registered(site), OWNER_BYTES))
        numbers = [p["identifier"] for e in answer["entities"] if "registrant" in e.get("roles", []) for p in e.get("publicIds", []) if p.get("type") == "cnpj"]
    except fetch.FetchError as e:
        if str(e).endswith(" 404"):
            return None
        raise
    except (ValueError, LookupError, TypeError, AttributeError) as e:
        raise fetch.WrongPage("a resposta mudou de forma") from e
    return re.sub(r"\W", "", str(numbers[0]))[:8] if numbers else ""


def read_shorteners(get):
    """Os que estão nas duas listas."""
    try:
        first = {str(x).strip().lower() for x in json.loads(get(MISP, OWNER_BYTES))["list"]}
    except (ValueError, LookupError, TypeError) as e:
        raise fetch.WrongPage("a lista do MISP mudou de forma") from e
    second = {x.strip().lower() for x in get(URL_SHORTENERS, OWNER_BYTES).decode("utf-8", "replace").splitlines()}
    return {x for x in first & second if HOST.fullmatch(x) and x == registered(x)}


def _doubt(kind, site, brand, text):
    return {"mark": f"scam-signs {kind} {site}", "title": f"É golpe?: conferir o site {site}, {brand['nome']}", "body": text}


def _check_brand(brand, suggested, owner):
    """(os sites que entram, as dúvidas) de uma marca. suggested: {site: quem diz que é dela}; owner(site): o read_owner."""
    new, doubts = [], []
    if not brand["cnpj"]:
        return new, [_doubt("suggested", site, brand, f"{who} diz que é o site oficial {brand['nome']}, e nenhuma outra fonte confirma.") for site, who in suggested.items()]
    for site in (brand["site"], *brand["outros"]):
        if site.endswith(".br") and site == registered(site) and (now := owner(site)) not in (*brand["cnpj"], ""):
            doubts.append(_doubt(f"owner {now}", site, brand, "A tabela diz que é oficial, mas " + ("o registro.br não conhece mais esse domínio." if now is None else "no registro.br o dono é outro CNPJ.")))
    for site, who in suggested.items():
        if site.endswith(".br") and owner(site) is None:
            continue  # o domínio não existe mais, e qualquer um pode registrar: nunca entra, e não há o que conferir
        if site.endswith(".br") and owner(site) in brand["cnpj"]:
            new.append(site)
        else:
            why = "no registro.br o dono não é o CNPJ da marca" if site.endswith(".br") else "o registro desse final não diz de quem é"
            doubts.append(_doubt("suggested", site, brand, f"{who} diz que é o site oficial {brand['nome']}, mas {why}."))
    return new, doubts


def update(table, today, get=fetch.download):
    """(a tabela nova ou None, [o que entrou], [as dúvidas, cada uma uma issue], {fonte: por que não respondeu}, {fonte: o que não foi entendido})."""
    data, added, doubts, failed, wrong, owners = copy.deepcopy(table["data"]), [], [], {}, {}, {}

    def read(name, action, otherwise):
        try:
            return action()
        except fetch.FetchError as e:
            failed[name] = str(e)
        except fetch.WrongPage as e:
            wrong[name] = str(e)
        return otherwise

    def owner(site):
        name = registered(site)
        if name not in owners:
            if owners:
                time.sleep(PAUSE)
            owners[name] = read_owner(name, get)
        return owners[name]

    def check_brands():
        for brand in data["marcas"]:
            suggested = {site: "O Wikidata" for site in sorted(encyclopedia.get(brand["wikidata"], ()))}
            suggested |= {site_of(site): "O Banco Central" for cnpj in brand["cnpj"] for site in sorted(verified.get(cnpj, ()))}
            new, unsure = _check_brand(brand, {s: who for s, who in suggested.items() if s and not is_foreign(s) and not is_known(s, brand)}, owner)
            brand["outros"] += new
            added.extend(f"{site} ({brand['nome']})" for site in new)
            doubts.extend(unsure)

    encyclopedia = read("Wikidata", lambda: wikidata_sites([b["wikidata"] for b in data["marcas"] if b["wikidata"]], get), {})
    verified = read("Banco Central", lambda: central_bank.verified_domains(get), {})
    read("registro.br", check_brands, None)
    own = {site for brand in data["marcas"] for site in (brand["site"], *brand["outros"])} | set(data["servicos"]) | set(data["conversas"]) | set(data["abre"])
    short = sorted(read("GitHub", lambda: read_shorteners(get), set()) - own - set(data["encurtadores"]))
    if len(short) > MOST_NEW:
        doubts.append({"mark": f"scam-signs shorteners {today[:7]}", "title": "É golpe?: encurtadores demais de uma vez", "body": f"As duas listas trazem {len(short)} encurtadores novos. Nenhum entrou."})
    elif short:
        data["encurtadores"] += short
        added.append(f"{len(short)} encurtadores")
    return ({**table, "updated": today, "data": data} if data != table["data"] else None), added, doubts, failed, wrong


def dump(table):
    """Uma marca por linha e uma lista por linha, para a diferença de um commit dizer o que mudou."""
    line = lambda value: json.dumps(value, ensure_ascii=False)  # noqa: E731
    head = line({k: table[k] for k in ("name", "updated", "source", "about")})[1:-1].replace('", "', '",\n"')
    data = table["data"]
    parts = ['"marcas": [\n' + ",\n".join(line(brand) for brand in data["marcas"]) + "\n]"] + [f'"{k}": {line(data[k])}' for k in data if k != "marcas"]
    return "{\n" + head + ',\n"data": {\n' + ",\n".join(parts) + "\n}\n}\n"
