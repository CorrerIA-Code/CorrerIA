"""A versão da API de cada serviço de fora, da tabela que fica no GitHub (shared/tables/api-versions.json). O domínio e o caminho continuam no código de quem usa, com {v} no lugar da
versão: a tabela só troca o número, e nunca leva uma chave a outro site."""
import re

TABLE = "api-versions"
SERVICES = ("google_calendar", "google_tasks", "google_drive", "google_sheets", "gmail", "youtube", "gemini_notebook", "safe_browsing", "microsoft_graph", "spotify", "meta_graph",
            "gemini", "google_routes", "google_places", "google_books", "vision")
VERSION = re.compile(r"v\d{1,3}(?:\.\d{1,2})?")
BETA = re.compile(r"v\d{1,3}(?:beta\d{0,2})?")  # a do Gemini: o que os módulos usam só existe na de teste
_now = {}


def check_table(data):
    """Todos os serviços de hoje, cada um com «v» e o número. Um serviço que este módulo não conhece não reprova os outros."""
    if not isinstance(data, dict) or not all(isinstance(data.get(name), str) and (BETA if name == "gemini" else VERSION).fullmatch(data[name]) for name in SERVICES):
        raise ValueError("as versões das APIs")


def use_table(data):
    _now.update({name: data[name] for name in SERVICES})


def address(service, url):
    """O endereço com a versão de agora no lugar do {v}."""
    return url.replace("{v}", _now[service])
