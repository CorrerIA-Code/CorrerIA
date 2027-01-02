"""As versões das APIs de fora: compara as da tabela api-versions, e as que vão dentro de um endereço da service-addresses, com as que cada serviço publica. Abre uma issue por versão nova
e por versão nossa com o fim marcado. Nada é trocado sozinho: a versão nova pode responder de outro jeito, e uma pessoa testa antes. Quem não deixa um robô ler a página vai no BY_HAND."""
import functools
import json
import re

import by_hand
import fetch

TABLE, ADDRESSES, NAME = "api-versions", "service-addresses", "Versões das APIs"
DIRECTORY = "https://www.googleapis.com/discovery/v1/apis?name={}"  # o catálogo do próprio Google: as versões no ar de cada API
# o Gemini Notebook, o Gemini e as Rotas não estão no catálogo, mas a descrição ou o manual de cada versão diz se ela existe
NOTEBOOK = "https://notebook.googleapis.com/$discovery/rest?version={}"
GEMINI = "https://generativelanguage.googleapis.com/$discovery/rest?version={}"
ROUTES = "https://developers.google.com/maps/documentation/routes/reference/rest/{}/TopLevel/computeRoutes?hl=en"
MICROSOFT = "https://learn.microsoft.com/en-us/graph/versioning-and-support"
SPOTIFY = "https://developer.spotify.com/reference/web-api/open-api-schema.yaml"
IBGE = "https://servicodados.ibge.gov.br/api/{}"  # a documentação dele confere se é um robô; as respostas são abertas, e dizem que versões existem
STEAM = "https://raw.githubusercontent.com/xPaw/SteamWebAPIDocumentation/master/api.json"  # o robots.txt da Steam não deixa ler a lista que ela mesma dá
RAW, TOMTOM = "https://raw.githubusercontent.com/", "https://docs.tomtom.com/"
BRASILAPI, ITAD, PSN = "https://brasilapi.com.br/docs", "https://docs.isthereanydeal.com/", f"{RAW}achievements-app/psn-api/main/"
UBISOFT, ALEXA = f"{RAW}lutris/lutris/master/lutris/util/ubisoft/client.py", f"{RAW}chemelli74/aioamazondevices/main/src/aioamazondevices/const/http.py"
OPENWEATHER = r"api\.openweathermap\.org/data/(\d{1,2}\.\d{1,2})/"
# {serviço: [(a página ou a descrição pública, como a versão aparece no endereço dela)]}. As últimas são de projetos abertos: a empresa não documenta o caminho
PAGES = {
    "google_login": [("https://accounts.google.com/.well-known/openid-configuration", r"accounts\.google\.com/o/oauth2/(v\d+)/auth\b")],
    "microsoft_login": [("https://learn.microsoft.com/en-us/entra/identity-platform/v2-oauth2-device-code", r"/oauth2/(v\d+\.\d+)/devicecode\b")],
    "anthropic": [("https://platform.claude.com/docs/en/api/overview.md", r"POST /(v\d+)/messages\b")],
    "openai": [("https://developers.openai.com/api/docs/guides/text.md", r"api\.openai\.com/(v\d+)/responses\b")],
    "openrouter": [("https://openrouter.ai/docs/api_reference/overview.md", r"openrouter\.ai/api/(v\d+)/chat/completions\b")],
    "airlabs": [("https://airlabs.co/docs/", r"Latest version of the API is (v\d+)\b")],
    "football_data": [("https://www.football-data.org/documentation/quickstart", r"api\.football-data\.org/(v\d+)/")],
    "pluggy_transactions": [("https://docs.pluggy.ai/llms.txt", r"\[GET /(v\d+)/transactions\]")],
    "tomtom_search": [(f"{TOMTOM}geocoding-api/documentation/tomtom-maps/v1/geocode", r"api\.tomtom\.com/search/(\d+)/geocode/")],
    "tomtom_routing": [(f"{TOMTOM}routing-api/documentation/tomtom-maps/v1/calculate-route", r"api\.tomtom\.com/routing/(\d+)/calculateRoute/")],
    "tomtom_orbis_geocode": [(f"{TOMTOM}geocoding-api/documentation/tomtom-orbis-maps/v2/geocode.md", r"TomTom-Api-Version: ?(\d+)\b")],
    "tomtom_orbis_routing": [(f"{TOMTOM}routing-api/documentation/tomtom-orbis-maps/v3/calculate-route.md", r"/maps/orbis/routing/routes/calculate\?apiVersion=(\d+)\b")],
    "brave_search": [("https://api-dashboard.search.brave.com/documentation/services/web-search", r"api\.search\.brave\.com/res/(v\d+)/web/search\b")],
    "tmdb": [("https://developer.themoviedb.org/docs/getting-started", r"Welcome to version (\d+) of The Movie Database\b")],
    "igdb": [("https://api-docs.igdb.com/", r"base URL is: https://api\.igdb\.com/(v\d+)\b")],
    "movie_of_the_night": [(f"{RAW}movieofthenight/streaming-availability-api/main/openapi.yaml", r"url: https://api\.movieofthenight\.com/(v\d+)\b")],
    "open_meteo": [(f"{RAW}open-meteo/open-meteo/main/openapi/forecast.yml", r"(?m)^ +/(v\d+)/forecast:")],
    "open_meteo_air": [(f"{RAW}open-meteo/open-meteo/main/openapi/air-quality.yml", r"(?m)^ +/(v\d+)/air-quality:")],
    "open_meteo_geocoding": [("https://open-meteo.com/en/docs/geocoding-api", r"geocoding-api\.open-meteo\.com/(v\d+)/search\b")],
    "openweather": [("https://openweathermap.org/api/current", OPENWEATHER + r"weather\b"), ("https://openweathermap.org/api/forecast5", OPENWEATHER + r"forecast\b")],
    "weatherapi": [("https://www.weatherapi.com/docs/", r"api\.weatherapi\.com/(v\d+)/")],
    "brasilapi_postal_code": [(BRASILAPI, r'"/cep/(v\d+)/')],
    "brasilapi_holidays": [(BRASILAPI, r'"/feriados/(v\d+)/')],
    "brasilapi_banks": [(BRASILAPI, r'"/banks/(v\d+)"')],
    "brasilapi_books": [(BRASILAPI, r'"/isbn/(v\d+)/')],
    "brasilapi_fipe_lists": [(BRASILAPI, r'"/fipe/marcas/(v\d+)/')],
    "fipe": [(BRASILAPI, r'"/fipe/preco/(v\d+)/')],
    "ckan": [("https://docs.ckan.org/en/latest/api/index.html", r"/api/(\d+)/action/")],
    "bcb_ptax": [("https://dadosabertos.bcb.gov.br/dataset/dolar-americano-usd-todos-os-boletins-diarios", r"/servico/PTAX/versao/(v\d+)/")],
    "itad_lookup": [(ITAD, r"/lookup/id/title/(v\d+)\b"), (ITAD, r"/lookup/id/shop/\{shopId\}/(v\d+)\b")],
    "itad_overview": [(ITAD, r"/games/overview/(v\d+)\b")],
    "fipe_spare": [("https://deividfortuna.github.io/fipe/", r"deividfortuna\.github\.io/fipe/(v\d+)\b")],
    "ubisoft_sessions": [(UBISOFT, r'"https://public-ubiservices\.ubi\.com/(v\d+)/profiles/sessions"')],
    "ubisoft_games": [(UBISOFT, r"public-ubiservices\.ubi\.com/(v\d+)/profiles/me/uplay/graphql")],
    "psn_sign_in": [(f"{PSN}README.md", r"ca\.account\.sony\.com/api/(v\d+)/ssocookie")],
    "psn_login": [(f"{PSN}src/authenticate/AUTH_BASE_URL.ts", r"ca\.account\.sony\.com/api/authz/(v\d+)/oauth")],
    "psn_purchases": [(f"{PSN}src/graphql/GRAPHQL_BASE_URL.ts", r"playstation\.com/api/graphql/(v\d+)/op")],
    "psn_trophies": [(f"{PSN}src/trophy/user/getUserTitles.ts", r'"/(v\d+)/users/:accountId/trophyTitles"')],
    "psn_profile": [(f"{PSN}src/user/USER_BASE_URL.ts", r"m\.np\.playstation\.com/api/userProfile/(v\d+)/internal/users")],
    "psn_games": [(f"{PSN}src/user/USER_BASE_URL.ts", r"m\.np\.playstation\.com/api/gamelist/(v\d+)/users")],
    "alexa_lists": [(ALEXA, r"alexashoppinglists/api/(v\d+)/lists")],
}
STEAM_METHODS = {"steam_vanity": ("ISteamUser", "ResolveVanityURL"), "steam_players": ("ISteamUser", "GetPlayerSummaries"), "steam_owned_games": ("IPlayerService", "GetOwnedGames"),
                 "steam_achievements": ("ISteamUserStats", "GetPlayerAchievements"), "steam_store_items": ("IStoreBrowseService", "GetItems"), "steam_wishlist": ("IWishlistService", "GetWishlist")}
IBGE_SAMPLES = {"ibge_places": "/localidades/estados/33", "ibge_maps": "/malhas/municipios/3550308/metadados"}
REPLACED = ("tomtom_search", "tomtom_routing")  # a página diz que há uma mais nova, e o módulo já usa: estas são a reserva
IN_ADDRESSES = ("bcb_ptax", "fipe", "fipe_spare")  # a versão vai dentro do endereço, na service-addresses
BY_HAND = ("meta_graph", "alexa_alarms")
# As que dá para provar sem chave: {serviço: (o endereço com a versão e a amostra, as amostras, o que a resposta tem de trazer)}. A versão nova só vira issue quando responde a todas:
# a v3 do CEP saiu e, em 30/12/2026, falhava em 4 de 5
PROOFS = {"brasilapi_postal_code": ("https://brasilapi.com.br/api/cep/{}/{}", ("01001000", "01310100", "80010000", "69005010", "89010025"), ("state", "city", "street"))}
DOCS = "https://developers.google.com/{}?hl=en"  # em português, a frase do fim seria outra
# {serviço: (o nome no catálogo, o nome nas páginas, onde o Google conta o que mudou)}
GOOGLE = {"google_calendar": ("calendar", "Calendar", DOCS.format("workspace/calendar/release-notes")), "google_tasks": ("tasks", "Tasks", DOCS.format("workspace/tasks/reference/rest")),
          "google_drive": ("drive", "Drive", DOCS.format("workspace/drive/release-notes")), "google_sheets": ("sheets", "Sheets", DOCS.format("workspace/sheets/release-notes")),
          "gmail": ("gmail", "Gmail", DOCS.format("workspace/gmail/release-notes")), "youtube": ("youtube", "YouTube Data", DOCS.format("youtube/v3/revision_history")),
          "safe_browsing": ("safebrowsing", "Safe Browsing", DOCS.format("safe-browsing/reference")),
          "google_places": ("places", "Places", DOCS.format("maps/documentation/places/web-service/release-notes")), "google_books": ("books", "Books", DOCS.format("books/docs/v1/reference")),
          "vision": ("vision", "Vision", "https://docs.cloud.google.com/vision/docs/release-notes?hl=en")}
NAMES = {"google_calendar": "Google Agenda", "google_tasks": "Google Tasks", "google_drive": "Google Drive", "google_sheets": "Google Planilhas", "gmail": "Gmail", "youtube": "YouTube",
         "safe_browsing": "Google Safe Browsing", "gemini_notebook": "Gemini Notebook", "microsoft_graph": "Microsoft Graph", "spotify": "Spotify",
         "google_places": "Google Places", "google_books": "Google Books", "vision": "Google Cloud Vision", "gemini": "Gemini", "google_routes": "Google Routes",
         "google_login": "Login do Google", "microsoft_login": "Login da Microsoft", "anthropic": "Claude", "openai": "OpenAI", "openrouter": "OpenRouter", "airlabs": "AirLabs",
         "football_data": "football-data", "pluggy_transactions": "Pluggy (o extrato)", "tomtom_search": "TomTom (o endereço)", "tomtom_routing": "TomTom (o caminho)", "tomtom_orbis_geocode": "TomTom Orbis (o endereço)", "tomtom_orbis_routing": "TomTom Orbis (o caminho)", "brave_search": "Brave",
         "tmdb": "TMDB", "igdb": "IGDB", "movie_of_the_night": "Movie of the Night", "open_meteo": "Open-Meteo (a previsão)", "open_meteo_air": "Open-Meteo (o ar)",
         "open_meteo_geocoding": "Open-Meteo (as cidades)", "openweather": "OpenWeather", "weatherapi": "WeatherAPI", "ibge_places": "IBGE (as cidades)", "ibge_maps": "IBGE (o mapa)",
         "brasilapi_postal_code": "BrasilAPI (o CEP)", "brasilapi_holidays": "BrasilAPI (os feriados)", "brasilapi_banks": "BrasilAPI (os bancos)", "brasilapi_books": "BrasilAPI (os livros)", "brasilapi_fipe_lists": "BrasilAPI (as marcas e os modelos da Tabela FIPE)",
         "fipe": "BrasilAPI (a Tabela FIPE)", "fipe_spare": "Tabela FIPE, a segunda fonte", "bcb_ptax": "Banco Central (o dólar)", "ckan": "Dados abertos (CKAN)",
         "itad_lookup": "IsThereAnyDeal (achar o jogo)", "itad_overview": "IsThereAnyDeal (os preços)", "steam_vanity": "Steam (o nome da conta)", "steam_players": "Steam (o perfil)",
         "steam_owned_games": "Steam (os jogos)", "steam_achievements": "Steam (as conquistas)", "steam_store_items": "Steam (a loja)", "steam_wishlist": "Steam (a lista de desejos)",
         "ubisoft_sessions": "Ubisoft (o login)", "ubisoft_games": "Ubisoft (os jogos)", "psn_sign_in": "PlayStation (a página do login)", "psn_login": "PlayStation (o login)",
         "psn_purchases": "PlayStation (as compras)", "psn_trophies": "PlayStation (os troféus)", "psn_profile": "PlayStation (o perfil)", "psn_games": "PlayStation (os jogos)",
         "alexa_lists": "Alexa (as listas)"}
STABLE = re.compile(r"v?(\d{1,3}(?:\.\d{1,2})?)")
TEST = re.compile(r"v(\d{1,3})beta\d{0,2}")  # só o Gemini: o que os módulos usam só existe na de teste
ENDING = r"(?:deprecated|turned down|shut ?down|shut off|sunset|discontinued|retired|removed)"
WHAT_TO_DO = ("**O que fazer:** leia o que muda e teste com o módulo ligado ao serviço. Se a resposta tem a mesma forma, troque só o número em `tables/{}.json` e ponha o dia de hoje em "
              "`updated`: as casas recebem em até um dia. Se mudou de forma, o código muda primeiro. ")
WAITS = "Nada muda nas casas até uma pessoa trocar este número."


def number(version):
    m = STABLE.fullmatch(str(version))
    return tuple(int(n) for n in m[1].split(".")) if m else ()


def rank(version):
    """A ordem entre a nossa e a que saiu: o número e, no mesmo número, a de teste antes da estável."""
    m = TEST.fullmatch(str(version))
    return ((int(m[1]),), 0) if m else (number(version), 1)


def says_the_end(text, name, version):
    """A frase da página que marca o fim da versão: «Sheets API v3 is turned down», «Safe Browsing APIs (v4) are deprecated». Só com o nome da API colado na versão: o fim de um
    campo, ou de outra API do mesmo produto, não conta."""
    m = re.search(rf"[^.]{{0,60}}\b{re.escape(name)} APIs? \(?{re.escape(version)}\)?(?![\w.]*\d)[^.]{{0,80}}?\b{ENDING}\b[^.]{{0,120}}", text, re.I)
    return m[0].strip() if m else ""


SUBJECT = r"(?:this (?:version|API|endpoint)|(?:(?:API|version) ){1}{0}|/{0}/[\w/-]*)"  # quem acaba: a versão, com ou sem o caminho, ou a página inteira. Só o número, sem «version» antes, pode ser de qualquer coisa
plain = functools.lru_cache(maxsize=8)(fetch.plain)  # a mesma página serve a vários serviços, e algumas têm mais de 1 MB
NEWER = r"\b(?:An? )?newer version of this (?:API|endpoint)\b[^.]{0,200}(?:\.[^.]{0,200})?"


def the_page_says_the_end(text, version):
    """Numa página de um serviço só: a frase que acaba com a nossa versão («Version 4 will be discontinued on…»). O fim de um campo ou de outra versão não conta."""
    m = re.search(rf"[^.]{{0,60}}(?<![\w./]){SUBJECT.format(re.escape(version), "?" if version.startswith("v") else "")}(?![\w.]*\d) (?:is|are|was|has been|have been|will be)(?: \w+){{0,3}} {ENDING}\b[^.]{{0,120}}", text, re.I)
    return m[0].strip() if m else ""


def of_google(service, ours, get):
    api, name, notes = GOOGLE[service]
    try:
        versions = [str(x["version"]) for x in json.loads(get(DIRECTORY.format(api)))["items"] if number(x["version"])]
    except (ValueError, LookupError, TypeError) as e:
        raise fetch.WrongPage(f"o catálogo do Google não diz mais as versões do {NAMES[service]}") from e
    return max(versions, key=number), "o catálogo do Google não tem mais esta versão" if ours not in versions else says_the_end(fetch.plain(get(notes)), name, ours), notes


def exists(place, version, get):
    try:
        page = get(place.format(version))
        return place == ROUTES or page.lstrip().startswith(("{", "["))
    except fetch.FetchError as e:
        if "404" in str(e):
            return False
        raise


def of_notebook(_service, ours, get):
    return described(NOTEBOOK, ours, (f"v{number(ours)[0] + 1}",), get)


def of_gemini(_service, ours, get):
    following = f"v{rank(ours)[0][0] + 1}"
    return described(GEMINI, ours, (following, f"{following}beta"), get)


def of_routes(_service, ours, get):
    return described(ROUTES, ours, (f"v{number(ours)[0] + 1}",), get)


def of_ibge(service, ours, get):
    return described(IBGE + IBGE_SAMPLES[service], ours, (f"v{number(ours)[0] + 1}",), get)


def described(place, ours, following, get):
    """O que só se sabe perguntando por uma versão: a primeira das seguintes que já existe, e se a nossa continua lá."""
    newest = next((v for v in following if exists(place, v, get)), ours)
    return newest, "" if exists(place, ours, get) else "o serviço não descreve mais esta versão", place.format(newest)


def of_steam(service, _ours, get):
    interface, method = STEAM_METHODS[service]
    try:
        return f"v{int(json.loads(get(STEAM))[interface][method]['version'])}", "", STEAM
    except (ValueError, LookupError, TypeError) as e:
        raise fetch.WrongPage(f"o projeto que documenta a Steam não tem mais o {interface}/{method}") from e


def of_pages(service, ours, get):
    """A maior versão das páginas do serviço, e o que elas dizem do fim da nossa. A que só mostra a nova já é o aviso da nova."""
    newest, end = ours, ""
    for url, pattern in PAGES[service]:
        page = get(url)
        text = plain(page)
        found = re.findall(pattern, page) or re.findall(pattern, text)
        if not found:
            raise fetch.WrongPage(f"a versão não está mais onde ficava em {url}")
        newest = max(newest, *found, key=number)
        end = end or the_page_says_the_end(text, ours) or ("a página não mostra mais esta versão" if ours not in found and newest == ours else "")
    return newest, end, PAGES[service][0][0]


def successor(service, get):
    """O que a página diz de uma versão nova em outro endereço, quando o número do nosso não muda: a TomTom faz assim."""
    m = None if service in REPLACED else next((m for url, _ in PAGES.get(service, ()) if (m := re.search(NEWER, plain(get(url)), re.I))), None)
    return m[0].strip() if m else ""


def of_microsoft(_service, _ours, get):
    m = re.search(r"current version of Microsoft Graph is (v\d+\.\d+)", fetch.plain(get(MICROSOFT)))
    if not m:
        raise fetch.WrongPage("a página da Microsoft não diz mais qual é a versão de hoje")
    return m[1], "", MICROSOFT


def of_spotify(_service, _ours, get):
    found = re.findall(r"(?m)^\s*-?\s*url:\s*['\"]?https://api\.spotify\.com/(v\d+)\b", get(SPOTIFY))
    if not found:
        raise fetch.WrongPage("o arquivo do Spotify não diz mais o endereço da API")
    return max(found, key=number), "", SPOTIFY


READ = {**dict.fromkeys(GOOGLE, of_google), "gemini_notebook": of_notebook, "gemini": of_gemini, "google_routes": of_routes, "microsoft_graph": of_microsoft, "spotify": of_spotify,
        **dict.fromkeys(PAGES, of_pages), **dict.fromkeys(IBGE_SAMPLES, of_ibge), **dict.fromkeys(STEAM_METHODS, of_steam)}


def reading(service):
    """O nome da leitura no registro: cada serviço é tentado à parte."""
    return f"{NAME}, {NAMES[service]}"


def page_of(service):
    """A página de onde sai a versão de cada um."""
    return {**{x: pages[0][0] for x, pages in PAGES.items()}, **{x: notes for x, (_, _, notes) in GOOGLE.items()}, **{x: IBGE.format("docs") for x in IBGE_SAMPLES}, **dict.fromkeys(STEAM_METHODS, STEAM),
            "microsoft_graph": MICROSOFT, "spotify": SPOTIFY, "gemini_notebook": NOTEBOOK.format("v1"), "gemini": GEMINI.format("v1beta"), "google_routes": ROUTES.format("v2")}[service]


def ours_of(service, data, addresses):
    """(a nossa versão, a tabela onde ela está)."""
    if service not in IN_ADDRESSES:
        return data[service], TABLE
    return re.search(r"/(v\d{1,3})(?=/|$)", addresses[service])[1], ADDRESSES


def once(get):
    """Cada página, uma vez só na rodada, também a que não respondeu: a da BrasilAPI diz a versão de cinco serviços."""
    kept = {}

    def read(url):
        if url not in kept:
            try:
                kept[url] = get(url)
            except fetch.FetchError as e:
                kept[url] = e
        if isinstance(kept[url], Exception):
            raise kept[url]
        return kept[url]
    return read


def answers(service, version, get):
    """Quantas das amostras a versão responde por inteiro, e quantas são."""
    address, samples, wants = PROOFS[service]
    good = 0
    for sample in samples:
        try:
            answer = json.loads(get(address.format(version, sample)))
        except (fetch.FetchError, fetch.WrongPage, ValueError):
            continue
        good += isinstance(answer, dict) and all(answer.get(field) for field in wants)
    return good, len(samples)


def review(data, addresses, services=tuple(READ), get=fetch.page):
    """(as issues, o que foi lido, {serviço: por que não respondeu}). Uma issue por versão nova e uma por fim marcado: fechada, não volta."""
    issues, read, silent, get = [], [], {}, once(get)
    for service in services:
        (ours, table), name = ours_of(service, data, addresses), NAMES[service]
        where_it_is, what_to_do = f"Os módulos usam a {ours} (`{service}` em `tables/{table}.json`).", WHAT_TO_DO.format(table)
        try:
            newest, end, where = READ[service](service, ours, get)
            other = successor(service, get)
        except fetch.WrongPage as e:
            issues.append({"mark": f"api-versions page {service}", "title": f"{NAME}: não entendi a página do {name}",
                           "body": f"{e}.\n\n**O que fazer:** abra a página que o `robot/api_versions.py` lê e ensine a nova forma a ele."})
            continue
        except fetch.FetchError as e:
            silent[service] = str(e)
            continue
        is_new = rank(newest) > rank(ours)
        good, asked = answers(service, newest, get) if is_new and service in PROOFS else (0, 0)
        read.append(f"{name} {ours}" + (f", e já há a {newest}" if is_new else "") + (f", que respondeu {good} de {asked} pedidos de prova" if asked else "") + (", com o fim marcado" if end else "") + (", e a página indica outra API" if other else ""))
        if asked and good == asked:
            issues.append({"mark": f"api-versions works {service} {newest}", "follows": f"api-versions new {service} ", "title": f"{name}: a versão {newest} da API já responde bem",
                           "body": f"**Onde:** {where}\n\nO robô pediu {asked} exemplos à {newest}, e ela respondeu a todos. {where_it_is} {WAITS}\n\n{by_hand.new_version(name, service, ours, newest, where, table)}"})
        elif is_new and not asked:
            issues.append({"mark": f"api-versions new {service} {newest}", "follows": f"api-versions new {service} ", "title": f"{name}: saiu a versão {newest} da API",
                           "body": f"**Onde:** {where}\n\n{where_it_is} {WAITS}\n\n{by_hand.new_version(name, service, ours, newest, where, table)}"})
        if other:
            issues.append({"mark": f"api-versions other {service}", "title": f"{name}: a página indica uma API mais nova, em outro endereço",
                           "body": f"**Onde:** {where}\n\n```\n{other.replace('```', '')}\n```\n\n{where_it_is}\n\n**O que fazer:** leia a página da nova. O endereço muda, e isso é código, não tabela: antes de o "
                                   "fim da nossa ter dia, dá para esperar. Fechada, esta issue não volta."})
        if end:
            issues.append({"mark": f"api-versions end {service} {ours}", "title": f"{name}: a versão {ours} da API vai sair do ar",
                           "body": f"**Onde:** {where}\n\n```\n{end.replace('```', '')}\n```\n\n{where_it_is}\n\n{what_to_do}"})
    return issues, read, silent
