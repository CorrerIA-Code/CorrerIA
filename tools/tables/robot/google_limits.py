"""Os limites grátis do Google, do TomTom e da OMDb, lidos das páginas públicas deles: o Maps (por SKU), o Vision, o YouTube, os preços do TomTom e a chave da OMDb. O do Google Books não está em página nenhuma: fica o que
uma pessoa pôs. Uma página que não foi entendida não muda nada dela, e um limite não muda mais de 20 vezes de uma vez."""
import re

import ai_prices
import fetch

MAPS, VISION, YOUTUBE, TOMTOM, OMDB = "maps", "vision", "youtube", "tomtom", "omdb"
PAGES = {MAPS: "https://developers.google.com/maps/billing-and-pricing/pricing.md.txt", VISION: "https://cloud.google.com/vision/pricing?hl=en",
         YOUTUBE: "https://developers.google.com/youtube/v3/determine_quota_cost.md.txt", TOMTOM: "https://docs.tomtom.com/pricing.md", OMDB: "https://www.omdbapi.com/apikey.aspx"}
READABLE = {MAPS: "https://developers.google.com/maps/billing-and-pricing/pricing", VISION: "https://cloud.google.com/vision/pricing", YOUTUBE: "https://developers.google.com/youtube/v3/determine_quota_cost",
            TOMTOM: "https://docs.tomtom.com/pricing", OMDB: PAGES[OMDB]}
NAMES = {MAPS: "Google Maps", VISION: "Google Vision", YOUTUBE: "YouTube", TOMTOM: "TomTom", OMDB: "OMDb"}
# de cada serviço da tabela, o SKU em que as chamadas dos módulos caem, pelos campos que elas pedem (o websiteUri é Enterprise; o trânsito e a melhor ordem, Pro)
SKUS = {"lojas_perto": "Places API Nearby Search Enterprise", "lojas_texto": "Places API Text Search Enterprise", "lugares": "Places API Text Search Pro",
        "rotas": "Routes: Compute Routes Pro", "distancias": "Routes: Compute Route Matrix Essentials"}
TOMTOM_APIS = {"tomtom_lugares": "Geocoding API", "tomtom_rotas": "Routing API"}  # as que o EconomIA chama
THOUSANDS = {"": 1, "K": 1000, "M": 1_000_000}
MAX_CAP, MAX_JUMP = 10_000_000, 20


class WrongPage(Exception):
    """A página não foi entendida ou não passou numa conferência."""


def _number(text, what):
    value = int(text.replace(",", ""))
    if not 0 < value <= MAX_CAP:
        raise WrongPage(f"limite estranho em {what}: {value}")
    return value


def read_maps(text):
    """{serviço: o limite grátis do mês} pela coluna Free Usage Cap."""
    caps = {}
    for line in text.splitlines():
        m = re.match(r"\| \*\*\[([^\]]{1,120})\]\([^)]*\)\*\*[^|]*\|[^|]*\| ([\d,]{1,12}|Unlimited) \|", line)
        if m:
            caps.setdefault(m.group(1), set()).add(m.group(2))
    out = {}
    if "Free Usage Cap" not in text:
        raise WrongPage("não achei a coluna Free Usage Cap")
    for service, sku in SKUS.items():
        found = caps.get(sku) or set()
        if len(found) != 1 or found == {"Unlimited"}:
            raise WrongPage(f"não achei o limite de «{sku}»")
        out[service] = _number(found.pop(), sku)
    return out


def _one(text, pattern, what):
    found = set(re.findall(pattern, text))
    if len(found) != 1:
        raise WrongPage(f"não achei o limite do {what}")
    return _number(found.pop(), what)


def read_vision(text):
    return {"fotos": _one(fetch.plain(text), r"the first ([\d,]{1,12}) units used each month are free", "Vision")}


def read_youtube(text):
    return {"videos": _one(text, r"default quota allocation of ([\d,]{1,12}) `search\.list` calls", "YouTube")}


def read_tomtom(text):
    """{serviço: o limite grátis do mês} pela coluna Free per month de cada tabela da página."""
    caps, column = {}, None
    for line in text.splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")] if line.lstrip().startswith("|") else []
        if not cells:
            column = None
        elif "Free per month" in cells:
            column = cells.index("Free per month")
        elif column is not None and column < len(cells) and (m := re.match(r"\[([^\]]{1,80})\]\(", cells[0])):
            caps.setdefault(m[1], set()).add(cells[column])
    out = {}
    for service, name in TOMTOM_APIS.items():
        found = caps.get(name) or set()
        m = re.fullmatch(r"(\d{1,4}(?:\.\d)?)([KM]?)", found.pop()) if len(found) == 1 else None
        if not m:
            raise WrongPage(f"não achei o limite de «{name}»")
        out[service] = _number(str(round(float(m[1]) * THOUSANDS[m[2]])), name)
    return out


def read_omdb(text):
    return {"omdb": _one(fetch.plain(text), r"FREE! \(([\d,]{1,12}) daily limit\)", "OMDb")}


READERS = {MAPS: read_maps, VISION: read_vision, YOUTUBE: read_youtube, TOMTOM: read_tomtom, OMDB: read_omdb}


def update(table, today, get=fetch.page, pages=tuple(PAGES)):
    """(a tabela nova, {página: não entendida}, {página: por que não abriu})."""
    services, wrong, failed = dict(table["data"]["servicos"]), {}, {}
    for page in pages:
        url = PAGES[page]
        try:
            found = READERS[page](get(url))
            for service, cap in found.items():
                before = services[service]["gratis"]
                if not before / MAX_JUMP <= cap <= before * MAX_JUMP:
                    raise WrongPage(f"salto grande demais em {service}: de {before} para {cap}")
            services.update({service: {**services[service], "gratis": cap, "lido": today, "fonte": READABLE[page]} for service, cap in found.items()})
        except WrongPage as e:
            wrong[page] = str(e)
        except fetch.FetchError as e:
            failed[page] = str(e)
        except (ValueError, LookupError, TypeError) as e:
            wrong[page] = f"não entendi a página ({type(e).__name__})"
    return {**table, "updated": max(table["updated"], *(s["lido"] for s in services.values() if s["lido"])), "data": {"servicos": services}}, wrong, failed


def changes(before, now):
    return [f"{s}: {before['servicos'][s]['gratis']} → {x['gratis']}" for s, x in now["servicos"].items() if before["servicos"][s]["gratis"] != x["gratis"]]


def dump(table):
    """Um serviço por linha."""
    line = ai_prices.compact
    head = "".join(f'"{k}": {line(table[k])},\n' for k in ("name", "updated", "source", "about"))
    body = ",\n".join(f"{line(k)}: {line(v)}" for k, v in table["data"]["servicos"].items())
    return f'{{\n{head}"data": {{"servicos": {{\n{body}\n}}}}\n}}\n'
