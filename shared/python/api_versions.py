"""A versão da API de cada serviço de fora, da tabela que fica no GitHub (shared/tables/api-versions.json). O domínio e o caminho continuam no código de quem usa, com {v} no lugar da
versão: a tabela só troca o número, e nunca leva uma chave a outro site."""
import re

from shared.live_tables import bundled

TABLE = "api-versions"
STABLE = r"v\d{1,3}(?:\.\d{1,2})?"
NUMBER = r"\d{1,3}(?:\.\d{1,2})?"  # sem o «v», como o serviço escreve
SHAPES = {**dict.fromkeys((
    "google_calendar", "google_tasks", "google_drive", "google_sheets", "gmail", "youtube", "gemini_notebook", "safe_browsing", "google_routes", "google_places", "google_books", "vision",
    "google_login", "microsoft_graph", "microsoft_login", "spotify", "meta_graph", "anthropic", "openai", "openrouter", "airlabs", "football_data", "pluggy_transactions", "brave_search",
    "igdb", "movie_of_the_night", "open_meteo", "open_meteo_air", "open_meteo_geocoding", "weatherapi", "ibge_places", "ibge_maps", "brasilapi_postal_code", "brasilapi_holidays",
    "brasilapi_banks", "brasilapi_books", "brasilapi_fipe_lists", "itad_lookup", "itad_overview", "steam_vanity", "steam_players", "steam_owned_games", "steam_achievements", "steam_store_items", "steam_wishlist",
    "ubisoft_sessions", "ubisoft_games", "psn_sign_in", "psn_login", "psn_purchases", "psn_trophies", "psn_profile", "psn_games", "alexa_lists", "alexa_alarms"), STABLE),
    **dict.fromkeys(("tomtom_search", "tomtom_routing", "tomtom_orbis_geocode", "tomtom_orbis_routing", "tmdb", "openweather", "ckan"), NUMBER),
    "gemini": r"v\d{1,3}(?:beta\d{0,2})?"}  # o que os módulos usam só existe na de teste
_now = {}


def check_table(data):
    """Todos os serviços de hoje, cada um no formato dele. Um serviço que este módulo não conhece não reprova os outros."""
    if not isinstance(data, dict) or not all(isinstance(data.get(name), str) and re.fullmatch(shape, data[name], re.ASCII) for name, shape in SHAPES.items()):
        raise ValueError("as versões das APIs")


def use_table(data):
    _now.update({name: data[name] for name in SHAPES})


use_table(bundled(TABLE))


def version(service):
    """A de agora."""
    return _now[service]


def address(service, url):
    """O endereço com a versão de agora no lugar do {v}."""
    return url.replace("{v}", version(service))
