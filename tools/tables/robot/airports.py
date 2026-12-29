"""A cidade de cada aeroporto com voo comercial, da lista aberta do OurAirports (domínio público). Daqui sai só {sigla: cidade}: o nome em português, quando há
um, e sem o bairro nem a região entre parênteses."""
import csv
import io
import json
import re

import fetch

SOURCE = "https://ourairports.com/data/"
FILE = "https://davidmegginson.github.io/ourairports-data/airports.csv"
FILE_BYTES = 40 * 1024 * 1024
FEWEST, MOST_LOST = 3000, 0.05  # menos do que isso, a lista veio pela metade
CODE_RE = re.compile(r"[A-Z]{3}")
SMALL = {"De", "Do", "Da", "Dos", "Das", "E"}

# A cidade que tem outro nome em português, pelo país: há uma London no Canadá e uma Florence nos Estados Unidos
PORTUGUESE = {
    "AT": {"Salzburg": "Salzburgo", "Vienna": "Viena"},
    "CH": {"Bern": "Berna", "Geneva": "Genebra", "Zurich": "Zurique"},
    "CN": {"Beijing": "Pequim"},
    "CO": {"Bogota": "Bogotá"},
    "CZ": {"Prague": "Praga"},
    "DE": {"Berlin": "Berlim", "Frankfurt am Main": "Frankfurt", "Hamburg": "Hamburgo", "Köln": "Colônia", "Munich": "Munique"},
    "DK": {"Copenhagen": "Copenhague"},
    "DO": {"Santo Domingo": "São Domingos"},
    "ES": {"Madrid": "Madri", "Seville": "Sevilha", "Zaragoza": "Saragoça"},
    "FI": {"Helsinki": "Helsinque"},
    "FR": {"Strasbourg": "Estrasburgo"},
    "GB": {"London": "Londres"},
    "GT": {"Guatemala City": "Cidade da Guatemala"},
    "HU": {"Budapest": "Budapeste"},
    "IN": {"New Delhi": "Nova Délhi"},
    "IR": {"Tehran": "Teerã"},
    "IT": {"Florence": "Florença", "Genova": "Gênova", "Naples": "Nápoles", "Rome": "Roma", "Venezia": "Veneza"},
    "JP": {"Tokyo": "Tóquio"},
    "KR": {"Seoul": "Seul"},
    "LB": {"Beirut": "Beirute"},
    "LU": {"Luxembourg": "Luxemburgo"},
    "MX": {"Mexico City": "Cidade do México"},
    "NL": {"Amsterdam": "Amsterdã"},
    "PL": {"Warsaw": "Varsóvia"},
    "PT": {"Lisbon": "Lisboa"},
    "PY": {"Asunción": "Assunção", "Ciudad del Este": "Cidade do Leste"},
    "RO": {"Bucharest": "Bucareste"},
    "RS": {"Belgrade": "Belgrado"},
    "RU": {"Moscow": "Moscou"},
    "SE": {"Stockholm": "Estocolmo"},
    "SG": {"Singapore": "Singapura"},
    "TN": {"Tunis": "Túnis"},
    "TR": {"Istanbul": "Istambul"},
    "US": {"New Orleans": "Nova Orleans", "New York": "Nova York", "Philadelphia": "Filadélfia", "San Francisco": "São Francisco"},
    "ZA": {"Cape Town": "Cidade do Cabo", "Johannesburg": "Joanesburgo"},
}
# A cidade que o aeroporto atende, quando a lista traz o bairro, a cidade do lado ou outro nome
SERVES = {
    "ACE": "Lanzarote", "ADB": "Izmir", "ADD": "Adis Abeba", "AEP": "Buenos Aires", "ALG": "Argel", "ANU": "Antígua", "ARN": "Estocolmo", "ATH": "Atenas",
    "BGW": "Bagdá", "BGY": "Milão", "BJX": "León", "BOM": "Mumbai", "BON": "Bonaire", "BRU": "Bruxelas", "BSL": "Basileia", "BVA": "Paris", "BVC": "Boa Vista",
    "CAN": "Cantão", "CAY": "Caiena", "CCP": "Concepción", "CCS": "Caracas", "CDG": "Paris", "CEB": "Cebu", "CFU": "Corfu", "CHQ": "Chania", "CIA": "Roma",
    "CNF": "Belo Horizonte", "COR": "Córdoba", "CTU": "Chengdu", "DAM": "Damasco", "DCA": "Washington", "DEL": "Nova Délhi", "DFW": "Dallas", "DME": "Moscou",
    "DPS": "Bali", "EDI": "Edimburgo", "EWR": "Nova York", "EZE": "Buenos Aires", "FEZ": "Fez", "FLR": "Florença", "FUE": "Fuerteventura", "GIG": "Rio de Janeiro",
    "GMP": "Seul", "GOT": "Gotemburgo", "GRZ": "Graz", "HAN": "Hanói", "HEL": "Helsinque", "HHN": "Frankfurt", "IAD": "Washington", "ICN": "Seul", "IKA": "Teerã",
    "IPC": "Ilha de Páscoa", "JTR": "Santorini", "KBL": "Cabul", "KIX": "Osaka", "KLU": "Klagenfurt", "KOA": "Kona", "KOS": "Sihanoukville", "KRK": "Cracóvia",
    "KUL": "Kuala Lumpur", "LCA": "Lárnaca", "LED": "São Petersburgo", "LEJ": "Leipzig", "LGW": "Londres", "LIH": "Kauai", "LIL": "Lille", "LIN": "Milão",
    "LJU": "Liubliana", "LPA": "Gran Canaria", "LTN": "Londres", "LUN": "Lusaca", "LYS": "Lyon", "MAH": "Menorca", "MFM": "Macau", "MLA": "Malta", "MRS": "Marselha",
    "MRU": "Maurício", "MVD": "Montevidéu", "MXP": "Milão", "NAP": "Nápoles", "NBJ": "Luanda", "NGO": "Nagoya", "NLU": "Cidade do México", "NRT": "Tóquio",
    "NTL": "Newcastle", "NYO": "Estocolmo", "OGG": "Maui", "ORY": "Paris", "OSL": "Oslo", "OTP": "Bucareste", "OVD": "Astúrias", "PEK": "Pequim", "PKX": "Pequim",
    "PTY": "Cidade do Panamá", "PVG": "Xangai", "RAK": "Marrakech", "RMU": "Múrcia", "RTB": "Roatán", "RUN": "Reunião", "RZE": "Rzeszów", "SAT": "San Antonio",
    "SAW": "Istambul", "SDJ": "Sendai", "SDU": "Rio de Janeiro", "SGN": "Ho Chi Minh", "SHA": "Xangai", "SID": "Ilha do Sal", "SJD": "Los Cabos", "SKP": "Escópia",
    "SPX": "Cairo", "STN": "Londres", "SVO": "Moscou", "SXM": "Saint Martin", "SZB": "Kuala Lumpur", "TFU": "Chengdu", "THR": "Teerã", "TIA": "Tirana",
    "TPE": "Taipei", "TRN": "Turim", "TRS": "Trieste", "USM": "Koh Samui", "UVF": "Santa Lúcia", "VCP": "Campinas", "VKO": "Moscou", "VRA": "Varadero",
    "VRN": "Verona", "VST": "Estocolmo", "WMI": "Varsóvia", "YUL": "Montreal", "ZAG": "Zagreb",
}


class WrongList(Exception):
    """A lista não veio inteira ou mudou de forma."""


def city(text, country=""):
    """«Paris (Roissy-en-France, Val-d'Oise)» → Paris; «Rio De Janeiro» → Rio de Janeiro; «London», no GB → Londres."""
    name = re.split(r"\s*[(/,]", str(text or ""))[0]
    name = " ".join("".join(c for c in name if c.isprintable()).split())[:40].strip(" ,;-")
    words = name.split(" ")
    name = " ".join([words[0], *(w.lower() if w in SMALL else w for w in words[1:])])
    return PORTUGUESE.get(country, {}).get(name, name)


def read(raw):
    """{sigla: cidade}, do CSV inteiro."""
    rows = csv.DictReader(io.StringIO(raw.decode("utf-8")))
    if not {"iata_code", "municipality", "scheduled_service", "iso_country"} <= set(rows.fieldnames or ()):
        raise WrongList("as colunas da lista mudaram")
    found = {}
    for row in rows:
        code = (row["iata_code"] or "").strip()
        name = SERVES.get(code) or city(row["municipality"], row["iso_country"])
        if row["scheduled_service"] == "yes" and CODE_RE.fullmatch(code) and name:
            found[code] = name
    if len(found) < FEWEST:
        raise WrongList(f"só {len(found)} aeroportos")
    return dict(sorted(found.items()))


def dump(table):
    head = {k: table[k] for k in ("name", "updated", "source", "about")}
    rows = ",\n".join(f"{json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}" for k, v in table["data"].items())
    return json.dumps(head, ensure_ascii=False, indent=0)[:-2] + ',\n"data": {\n' + rows + "\n}\n}\n"


def update(table, today, download=fetch.download):
    """(a tabela nova ou None, o que dizer)."""
    data = read(download(FILE, FILE_BYTES))
    old = table["data"]
    lost = [code for code in old if code not in data]
    if len(lost) > len(old) * MOST_LOST:
        raise WrongList(f"{len(lost)} aeroportos sumiram de uma vez")
    new = [code for code in data if code not in old]
    said = f"{len(data)} aeroportos, {len(new)} novos, {len(lost)} a menos"
    return ({**table, "updated": today, "data": data} if data != old else None), said
