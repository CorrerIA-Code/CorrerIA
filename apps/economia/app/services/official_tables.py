"""As tabelas que mudam por decisão de fora (shared/live_tables.py): o ICMS dos remédios em cada estado, a lista da Farmácia Popular, os alimentos
das alergias, os limites do Google, os sinais de que um site barrou, o nome do clube de cada rede, as lojas da internet e o fim de cada modelo de IA, com as medidas do sentido. Aqui fica o que confere
cada uma: a que não passa inteira não entra, e a de antes continua valendo."""
import os
import re
import time

from flyers import flyer_sites
from helpers import dates
from matching import barcodes
import settings
from services import allergy_rules, dog_food, invoice_programs, keeping, season
from shared import ai_errors, api_versions, browser_agent, google_limits, holidays, key_domains, live_tables, model_lifecycle, open_facts, outside_pages, phone_codes, robot_walls, sensor_lists, suggested_names
from stores import store_list

STATES = frozenset("AC AL AM AP BA CE DF ES GO MA MG MS MT PA PB PE PI PR RJ RN RO RR RS SC SE SP TO".split())
# como a coluna da planilha da CMED: «17», «20.5»
RATE = re.compile(r"(?:\d|[12]\d|3[0-4])(?:\.[1-9])?|35")
STORES = "stores"
MAX_ROWS, MIN_MEDICINES, MAX_MEDICINES = 500, 25, 400
FIRST_CHECK, CHECK_EVERY = 60, 3600  # a cada hora o LiveTables vê se passou um dia


def _text(value, longest):
    return isinstance(value, str) and 3 <= len(value) <= longest and value == value.strip() and not re.search(r"[<>\x00-\x1f]", value)


def _check_rates(rows):
    if not isinstance(rows, list) or len(rows) > MAX_ROWS:
        raise ValueError("a lista de alíquotas")
    seen = set()
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("uf"), str) or row["uf"] not in STATES or not dates.data_ok(row.get("desde")):
            raise ValueError("o estado ou a data")
        if not isinstance(row.get("icms"), str) or not RATE.fullmatch(row["icms"]):
            raise ValueError(f"a alíquota de {row['uf']}")
        if (row["uf"], row["desde"]) in seen:
            raise ValueError(f"duas alíquotas de {row['uf']} no mesmo dia")
        seen.add((row["uf"], row["desde"]))


def check_medicine_icms(data):
    if not isinstance(data, dict):
        raise ValueError("a tabela do ICMS")
    _check_rates(data.get("geral"))
    _check_rates(data.get("generico"))
    if {row["uf"] for row in data["geral"] if row["desde"] <= dates.today_br()} != STATES:
        raise ValueError("falta um estado")


def check_popular_pharmacy(data):
    if not isinstance(data, dict) or not dates.data_ok(f"{data.get('mes')}-01") or not dates.data_ok(data.get("atualizada")):
        raise ValueError("o mês da lista")
    medicines = data.get("remedios")
    if not isinstance(medicines, list) or not MIN_MEDICINES <= len(medicines) <= MAX_MEDICINES:
        raise ValueError("quantos remédios")
    codes, names = [], []
    for item in medicines:
        # o nome começa por uma palavra: só com a dose, ele casaria com qualquer remédio da mesma dose
        if not isinstance(item, dict) or not _text(item.get("nome"), 160) or not _text(item.get("para"), 80) or not re.match(r"[^\W\d_]{4}", item["nome"]):
            raise ValueError("o nome de um remédio")
        if not isinstance(item.get("codigos"), list) or not item["codigos"] or not all(isinstance(c, str) and re.fullmatch(r"\d{13}", c) and barcodes.valid_ean(c) for c in item["codigos"]):
            raise ValueError(f"os códigos de {item['nome']}")
        codes += item["codigos"]
        names.append((item["nome"], item["para"]))
    if len(set(codes)) != len(codes) or len(set(names)) != len(names):
        raise ValueError("um código ou um remédio repetido")
    _check_others(data.get("outros", []))


def _check_others(rows):
    """A fralda geriátrica e o absorvente: quem tem direito e o que levar. A tabela de antes não os tem."""
    if not isinstance(rows, list) or len(rows) > 20:
        raise ValueError("os outros itens da Farmácia Popular")
    for item in rows:
        if not isinstance(item, dict) or not _text(item.get("id"), 40) or not _text(item.get("nome"), 80) or not _text(item.get("quem"), 200) or not live_tables.is_page(item.get("pagina"), "gov.br") \
                or not isinstance(item.get("levar"), list) or not 1 <= len(item["levar"]) <= 6 or not all(_text(t, 200) for t in item["levar"]):
            raise ValueError("um dos outros itens da Farmácia Popular")
    if len({item["id"] for item in rows}) != len(rows):
        raise ValueError("um item repetido na Farmácia Popular")


ADDRESSES = "service-addresses"
DOMAINS = key_domains.addresses("anp_prices", "cmed_prices", "rdap_list", "viacep", "brasilapi", open_facts.ADDRESS)
PAGES = {"popular_pharmacy_search": "saude.gov.br"}  # as que a tela só abre
MAP_SERVERS = ("overpass", "overpass_spare")
# quem pode receber a pergunta do mapa. O overpass-api.de fica de fora: pede para um aplicativo não usar
MAP_DOMAINS = ("dresel.systems", "private.coffee")


def check_address_table(data):
    live_tables.check_addresses(data, DOMAINS)
    outside_pages.check_pages(data, PAGES)
    if not all(any(live_tables.is_page(data.get(name), domain) for domain in MAP_DOMAINS) for name in MAP_SERVERS):
        raise ValueError("os servidores do mapa")


# quanto cabe num pedido só, e entre que valores o número faz sentido
GOOGLE_FITS = {("lojas_perto", "por_pedido"): (5, 100), ("lojas_texto", "por_pedido"): (5, 100), ("lojas_texto", "paginas"): (1, 10), ("rotas", "por_pedido"): (5, 500), ("distancias", "por_pedido"): (25, 5_000)}
BRAVE_PER_SECOND = (1, 1_000)


def _is_between(value, low, high):
    return type(value) is int and low <= value <= high


def check_google_limits(data):
    google_limits.check_table(data)
    for (service, field), span in GOOGLE_FITS.items():
        if not _is_between(data["servicos"][service].get(field), *span):
            raise ValueError(f"limites do Google: {field} de {service}")


def check_service_limits(data):
    open_facts.check_limits(data)
    sensor_lists.check_limits(data)
    if not isinstance(data.get("brave"), dict) or not _is_between(data["brave"].get("por_segundo"), *BRAVE_PER_SECOND):
        raise ValueError("o limite brave.por_segundo")


SERVICE_ERRORS = "service-errors"


def check_service_errors(data):
    for service in ("shopee", "aliexpress"):
        rows = data.get(service) if isinstance(data, dict) else None
        if not isinstance(rows, dict) or not 1 <= len(rows) <= 200 or not all(re.fullmatch(r"[A-Za-z0-9_-]{1,60}", code) and _text(said, 240) and len(said) >= 15 for code, said in rows.items()):
            raise ValueError(f"os códigos de erro: {service}")


TABLES = live_tables.LiveTables({"medicine-icms": check_medicine_icms, "popular-pharmacy": check_popular_pharmacy, "allergens": allergy_rules.check_table, google_limits.TABLE: check_google_limits, SERVICE_ERRORS: check_service_errors,
                                 robot_walls.TABLE: robot_walls.check_table, suggested_names.TABLE: suggested_names.check_table, model_lifecycle.TABLE: model_lifecycle.check_table,
                                 STORES: store_list.check_table, flyer_sites.TABLE: flyer_sites.check_table, browser_agent.TABLE: browser_agent.check_table, ai_errors.TABLE: ai_errors.check_table, api_versions.TABLE: api_versions.check_table,
                                 ADDRESSES: check_address_table, open_facts.LIMITS: check_service_limits,
                                 season.SEASON_TABLE: season.check_season, keeping.KEEPING_TABLE: keeping.check_keeping, dog_food.DOG_TABLE: dog_food.check_dog_food, holidays.TABLE: holidays.check_table, phone_codes.TABLE: phone_codes.check_table, invoice_programs.TABLE: invoice_programs.check_table},
                                os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tables"), os.path.join(settings.DATA, "tabelas"),
                                log=lambda *a: settings.log(" ".join(map(str, a))),
                                changed=lambda name: USE.get(name, lambda data: None)(TABLES.data(name)))
USE = {api_versions.TABLE: api_versions.use_table, "allergens": allergy_rules.use_table, model_lifecycle.TABLE: model_lifecycle.use_table, STORES: store_list.use_table, flyer_sites.TABLE: flyer_sites.use_table, browser_agent.TABLE: browser_agent.use_table, ai_errors.TABLE: ai_errors.use_table,
       season.SEASON_TABLE: season.use_season, keeping.KEEPING_TABLE: keeping.use_keeping, dog_food.DOG_TABLE: dog_food.use_dog_food, holidays.TABLE: holidays.use_table, phone_codes.TABLE: phone_codes.use_table, invoice_programs.TABLE: invoice_programs.use_table}
for _name, _use in USE.items():
    _use(TABLES.data(_name))
# Dados › Tabelas: o nome de cada uma para a pessoa; a dos modelos de IA aparece no CorrerIA, que é quem os usa
TITLES = {"medicine-icms": "ICMS dos remédios por estado", "popular-pharmacy": "Lista da Farmácia Popular", "allergens": "Alimentos das alergias", google_limits.TABLE: google_limits.TITLE, STORES: "Lojas da internet", flyer_sites.TABLE: "Sites de folhetos", suggested_names.TABLE: "Clubes das lojas", SERVICE_ERRORS: "Códigos de erro das lojas",
          season.SEASON_TABLE: "Fruta e verdura da época", keeping.KEEPING_TABLE: "Quanto dura o que estraga", dog_food.DOG_TABLE: "Quanto come um cachorro", holidays.TABLE: "Feriados nacionais", invoice_programs.TABLE: invoice_programs.TITLE}
GOOGLE = ("lojas_perto", "lojas_texto", "lugares", "rotas", "distancias")  # os do cartão do Google Places
# a tabela dos códigos de erro serve a vários módulos, e a página dela é a da Microsoft: os das lojas, a pessoa vê na própria tabela
ERRORS_SOURCE = f"https://github.com/CorrerIA-Code/.github/blob/main/tables/{SERVICE_ERRORS}.json"
TOMTOM, TOMTOM_TITLE = ("tomtom_rotas", "tomtom_lugares"), "Limites do TomTom"


def for_screen():
    rows = [google_limits.row_for_screen(TABLES.table(name), *GOOGLE) if name == google_limits.TABLE else row for name, row in zip(TITLES, TABLES.list(TITLES), strict=True)]
    rows = [dict(row, falhou=True) if TABLES.did_not_come(name) else row for name, row in zip(TITLES, rows, strict=True)]
    rows = [dict(row, fonte=ERRORS_SOURCE) if row["nome"] == TITLES[SERVICE_ERRORS] else row for row in rows]
    return [*rows, google_limits.row_for_screen(TABLES.table(google_limits.TABLE), *TOMTOM, title=TOMTOM_TITLE)]


def address(name):
    """O endereço de um serviço de fora que a pessoa não escolhe."""
    return TABLES.data(ADDRESSES)[name]


def barcode_limit():
    """As leituras por minuto que as bases abertas de código de barras dão a cada casa."""
    return TABLES.data(open_facts.LIMITS)["open_facts"]["por_minuto"]


def google_fits(service, field="por_pedido"):
    """Quantos lugares, paradas ou lojas o Google aceita num pedido deste serviço (ou quantas páginas ele dá)."""
    return TABLES.data(google_limits.TABLE)["servicos"][service][field]


def brave_pause():
    """Quantos segundos esperar entre duas buscas no Brave."""
    return 1 / TABLES.data(open_facts.LIMITS)["brave"]["por_segundo"]


def store_error(service, code):
    """A frase para um código de erro da Shopee ou do AliExpress; "" no que a tabela não conhece."""
    return TABLES.data(SERVICE_ERRORS)[service].get(str(code), "")


def club_names():
    """[{redes, nome}]: o clube de cada rede, para o «Sou do …» da tela."""
    return TABLES.data(suggested_names.TABLE)["clubes"]


def _caps(services):
    return google_limits.free_caps(TABLES.data(google_limits.TABLE), *services)


def refresh_now():
    """Dados › Tabelas › Atualizar agora: {changed: os nomes das que mudaram, failed: quantas não vieram, de: quantas são, tables}."""
    google, tomtom = _caps(GOOGLE), _caps(TOMTOM)
    done = TABLES.refresh(force=True)
    changed = [name for name in done["changed"] if name in TITLES and (name != google_limits.TABLE or _caps(GOOGLE) != google)]  # o robô relê toda semana: com os mesmos números, não é nova
    return {"changed": [TITLES[name] for name in changed] + ([TOMTOM_TITLE] if _caps(TOMTOM) != tomtom else []), "failed": len(done["failed"]), "de": len(TABLES.valid), "tables": for_screen()}


def loop():
    time.sleep(FIRST_CHECK)
    while True:
        try:
            TABLES.refresh()
        except Exception as e:  # noqa: BLE001
            settings.log(f"as tabelas: {type(e).__name__}: {e}")
        time.sleep(CHECK_EVERY)


def medicine_icms(state, day):
    """O ICMS dos remédios no estado neste dia: (o geral, o dos genéricos); "" no que não há. De cada estado vale a linha mais nova que já começou."""
    def rate(rows):
        started = [row for row in rows if row["uf"] == state and row["desde"] <= day]
        return max(started, key=lambda row: row["desde"])["icms"] if started else ""
    data = TABLES.data("medicine-icms")
    return rate(data["geral"]), rate(data["generico"])
