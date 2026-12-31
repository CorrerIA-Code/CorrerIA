"""As fontes abertas que um módulo lê direto, sem tabela: toda semana, o robô faz o mesmo pedido, com um exemplo, e confere que a resposta ainda traz o que o módulo procura nela. Sem chave e sem
dado de ninguém: o CEP é o da Praça da Sé, e o livro e o carro são os da documentação. Quem guarda o endereço é a service-addresses.json ou o próprio módulo.

E o Home Assistant: os nomes das ações, dos pedidos e das partes da tela que os módulos usam, na versão que ainda vai sair (o ramo dev). Um que some ali some nas casas em um ou dois
meses: dá tempo."""
import json
import re
import urllib.parse

import fetch

SAMPLE = 400_000  # a resposta inteira de uma API; de um arquivo grande, só o começo
CORE = "https://raw.githubusercontent.com/home-assistant/core/dev/homeassistant/components"
FRONTEND = "https://raw.githubusercontent.com/home-assistant/frontend/dev/src"


def fields(*paths):
    """A resposta em JSON tem cada caminho, como «0.valor» (o primeiro da lista) ou «data.items»."""
    def check(data):
        answer = json.loads(data)
        for path in paths:
            value = answer
            for step in path.split("."):
                value = value[int(step)] if step.isdigit() else value[step]
    return check


def phrases(*texts):
    """O texto tem cada um."""
    def check(data):
        text = data.decode("utf-8", "replace")
        missing = [t for t in texts if t.lower() not in text.lower()]
        if missing:
            raise LookupError("não tem mais: " + ", ".join(missing))
    return check


def documented(wanted):
    """A documentação (OpenAPI, dentro da página) ainda tem, no começo de cada endereço, uma resposta com esses campos."""
    def check(data):
        spec = json.loads(re.search(r'id="__NEXT_DATA__"[^>]*>(.*?)</script>', data.decode("utf-8", "replace"), re.DOTALL)[1])["props"]["pageProps"]["spec"]
        for start, names in wanted.items():
            found = []
            for path, what in spec["paths"].items():
                schema = (((what.get("get") or {}).get("responses") or {}).get("200") or {}).get("content", {}).get("application/json", {}).get("schema", {}) if path.startswith(start) else {}
                schema = schema.get("items", schema)
                found.append(set(spec["components"]["schemas"].get(schema.get("$ref", "").rpartition("/")[2], schema).get("properties", {})))
            if not any(set(names) <= f for f in found):
                raise LookupError(f"nenhuma resposta de {start} tem mais: {', '.join(names)}")
    return check


def fuel_files(data):
    """A página da ANP aponta os arquivos das quatro últimas semanas."""
    page = data.decode("utf-8", "replace")
    after = page[page.lower().index("quatro últimas semanas"):]
    if not re.search(r'href="[^"]+\.csv"', after[:20_000]):
        raise LookupError("não há mais um arquivo CSV embaixo de «Quatro últimas semanas»")


MAP_SAMPLE = "?data=" + urllib.parse.quote('[out:json][timeout:25];node(around:500,-23.550,-46.633)["amenity"="pharmacy"];out tags 1;')
def civil_defense_feed(data):
    """A lista da Defesa Civil: um feed com alertas no formato CAP 1.2. Sem alerta nenhum, basta o feed."""
    text = data.decode("utf-8", "replace")
    phrases("<feed")(data)
    if "<entry>" in text:
        phrases("urn:oasis:names:tc:emergency:cap:1.2", "<identifier>", "<event>", "<severity>", "<onset>", "<expires>", "<senderName>")(data)


MCP_BRASIL = "o extra MCP Brasil (`outbound.py`)"
# (o nome, quem lê, o endereço na tabela ou inteiro, o resto do pedido, com {o nome na api-versions} no lugar da versão, o que tem de vir). None: pede a chave da pessoa, e a recusa sem ela prova que o pedido ainda existe
OPEN = (
    ("Avisos do INMET", "o CronologIA (`weather.js`)", "inmet", "", phrases("<rss", "<channel>")),
    ("Alertas da Defesa Civil", "o CronologIA (`civil-defense.js`)", "civil_defense_alerts", "", civil_defense_feed),
    ("Cidades do IBGE", "o CronologIA (`weather.js`)", "ibge", "/{ibge_places}/localidades/estados/SP/municipios?view=nivelado",
     fields("0.municipio-id", "0.municipio-nome", "0.mesorregiao-nome")),
    ("Mapa do IBGE", "o CronologIA (`weather.js`)", "ibge", "/{ibge_maps}/malhas/municipios/3550308/metadados", fields("0.centroide.latitude", "0.centroide.longitude")),
    ("Preços da CheapShark", "o OdisseIA (`game_prices.py`)", "cheapshark", "/games?title=portal&limit=1", fields("0.gameID", "0.external")),
    ("Jogos grátis da Epic", "o OdisseIA (`game_prices.py`)", "epic_free_games", "?locale=pt-BR&country=BR&allowCountries=BR",
     fields("data.Catalog.searchStore.elements.0.title", "data.Catalog.searchStore.elements.0.promotions")),
    ("Jogos grátis da GamerPower", "o OdisseIA (`gamerpower.py`)", "gamerpower", "/giveaways?platform=steam", fields("0.id", "0.title", "0.platforms", "0.end_date", "0.open_giveaway_url")),
    ("Combustíveis da ANP", "o EconomIA (`anp.py`)", "anp_prices", "", fuel_files),
    ("Tabela FIPE", "o InventarIA (`fipe.py`)", "fipe", "/001004-9", fields("0.valor", "0.anoModelo", "0.modelo", "0.mesReferencia")),
    ("Marcas da Tabela FIPE", "o InventarIA (`fipe.py`)", "brasilapi", "/fipe/marcas/{brasilapi_fipe_lists}/carros", fields("0.nome", "0.valor")),
    ("Tabela FIPE, a segunda fonte", "o InventarIA (`fipe.py`)", "fipe_spare", "/cars/001004-9/years", fields("0.code", "0.name")),
    ("Marcas da Tabela FIPE, a segunda fonte", "o InventarIA (`fipe.py`)", "fipe_spare", "/cars/brands", fields("0.code", "0.name")),
    ("CEP do ViaCEP", "o EconomIA (`postal_code.py`)", "viacep", "/01001000/json/", fields("localidade", "uf", "logradouro")),
    # o robots.txt da BrasilAPI não deixa um robô perguntar à API, e a documentação dela diz os campos de cada resposta
    ("CEP, livros e bancos da BrasilAPI", "o EconomIA (`postal_code.py`), o OdisseIA (`book_search.py`) e o GerencIA (`brasilapi.py`)", "https://brasilapi.com.br/docs", "",
     documented({"/cep/": ("city", "state", "street", "neighborhood", "location"), "/isbn/": ("title", "authors"), "/banks/": ("ispb", "name", "code")})),
    ("Índices do Banco Central", "o GerencIA (`central_bank.py`)", "bcb_series", "/bcdata.sgs.432/dados/ultimos/1?formato=json", fields("0.data", "0.valor")),
    ("Câmbio do Banco Central", "o GerencIA (`exchange_rates.py`)", "bcb_ptax", "/Moedas?$top=1&$format=json", fields("value.0.simbolo")),
    ("Foto do dia da NASA", "o CorrerIA (`nasa_photo.py`)", "nasa_photo", "?page=1&per_page=1", fields("0.date", "0.title")),
    ("Previsão da Open-Meteo", "o site do CorrerIA (`weather.js`)", "open_meteo", "/{open_meteo}/forecast?latitude=-23.55&longitude=-46.63&daily=temperature_2m_max&timezone=auto", fields("daily.time", "daily.temperature_2m_max")),
    ("Cidades da Open-Meteo", "o site do CorrerIA (`weather.js`)", "open_meteo_geocoding", "/{open_meteo_geocoding}/search?name=Campinas&count=1&language=pt&format=json", fields("results.0.name", "results.0.latitude", "results.0.longitude")),
    ("Qualidade do ar da Open-Meteo", "o CorrerIA (`air_quality.py`)", "open_meteo_air", "/{open_meteo_air}/air-quality?latitude=-23.55&longitude=-46.63&current=us_aqi", fields("current.us_aqi")),
    ("Tavily", "o CorrerIA (`tavily.py`)", "tavily", "/usage", None),
    ("OpenAI", "o CorrerIA (`provider_apis.py`)", "openai", "/{openai}/models", None),
    ("Registro dos sites, da IANA", "o CorrerIA e o EconomIA (`site_registry.py`)", "rdap_list", "", fields("services.0.0", "services.0.1")),
    ("Mapa das lojas", "o EconomIA (`overpass.py`)", "overpass", MAP_SAMPLE, fields("elements.0.tags")),
    ("Mapa das lojas, o segundo servidor", "o EconomIA (`overpass.py`)", "overpass_spare", MAP_SAMPLE, fields("elements.0.tags")),
    # o código é o do exemplo da documentação deles; a SI5 pede chave na API, e a descrição dela é aberta
    ("Produtos pelo código de barras", "o InventarIA e o EconomIA (`shared/python/open_facts.py`)", "open_food_facts", "/product/3017620422003?product_type=all&fields=product_type,product_name,brands,quantity,categories_tags,image_front_url,allergens_tags",
     fields("status", "product.product_type", "product.product_name", "product.brands", "product.quantity", "product.categories_tags.0", "product.image_front_url", "product.allergens_tags.0")),
    ("SI5 Global", "o InventarIA (`barcodes.py`)", "https://global.si5.com.br/openapi.json", "",
     phrases('"https://global.si5.com.br/api"', '"/produtos/{codigo}"', '"X-RateLimit-Limit"', '"X-RateLimit-Remaining"', '"produto"', '"marca"', '"ncm"', '"categoria"')),
    ("PacoteVício", "o CorrerIA (`pacotevicio.py`)", "pacotevicio", "/couriers", None),
    # o que o MCP Brasil lê: a lista fechada do outbound.py, um pedido por endereço. O do Diário Oficial fica fora: às vezes ele pede para provar que não é um robô
    ("Séries do Banco Central", MCP_BRASIL, "https://api.bcb.gov.br", "/dados/serie/bcdata.sgs.11/dados/ultimos/1?formato=json", fields("0.data", "0.valor")),
    ("Moedas do Banco Central", MCP_BRASIL, "https://olinda.bcb.gov.br", "/olinda/servico/PTAX/versao/v1/odata/Moedas?$top=1&$format=json", fields("value.0.simbolo")),
    ("Estabelecimentos de saúde", MCP_BRASIL, "https://apidadosabertos.saude.gov.br", "/cnes/estabelecimentos?limit=1", fields("estabelecimentos.0.codigo_cnes")),
    ("Alerta da dengue", MCP_BRASIL, "https://info.dengue.mat.br", "/api/alertcity?geocode=3550308&disease=dengue&format=json&ew_start=1&ew_end=2&ey_start=2026&ey_end=2026",
     fields("0.SE", "0.casos", "0.nivel")),
    ("CEP do EncontraCEP", MCP_BRASIL, "https://encontracep.com.br", "/desenvolvedores/", phrases("/api/v1/cep/")),
    ("Tábua das marés", MCP_BRASIL, "https://tabuamare.api.br", "/api/v2/states", fields("data.0")),
    ("Notícias da Agência Brasil", MCP_BRASIL, "https://agenciabrasil.ebc.com.br", "/rss/geral/feed.xml", phrases("<rss", "<item>")),
    ("Notícias da Câmara", MCP_BRASIL, "https://www.camara.leg.br", "/noticias/rss/ultimas-noticias", phrases("<rss", "<item>")),
    ("Notícias do Senado", MCP_BRASIL, "https://www12.senado.leg.br", "/noticias/rss.xml", phrases("<rss", "<item>")),
    ("Queimadas do INPE", MCP_BRASIL, "https://dataserver-coids.inpe.br", "/queimadas/queimadas/focos/csv/diario/Brasil/", phrases("focos_diario_br_")),
)
# (o arquivo do Home Assistant, o do servidor sem o começo do endereço; os nomes que os módulos usam dele)
HOME_ASSISTANT = (
    ("ai_task/services.yaml", ("generate_data",)), ("weather/services.yaml", ("get_forecasts",)), ("notify/services.yaml", ("send_message",)), ("tts/services.yaml", ("speak",)),
    ("assist_satellite/services.yaml", ("announce",)), ("media_player/services.yaml", ("play_media", "volume_set", "media_stop", "turn_off")),
    ("todo/services.yaml", ("add_item", "update_item", "remove_item", "get_items")), ("todo/__init__.py", ("todo/item/subscribe",)), ("config/auth.py", ("config/auth/list",)),
    ("config/entity_registry.py", ("config/entity_registry/list_for_display",)), ("config/device_registry.py", ("config/device_registry/list",)), ("hassio/ingress.py", ("/api/hassio_ingress",)),
    ("stt/__init__.py", ("/api/stt/",)), ("api/__init__.py", ("/api/states",)),
    # a tela em volta do módulo (connection.js, ha-theme.js e go-to-panel.js): quem ela é, como se troca de painel, a vibração, o claro e o escuro e as cores
    (f"{FRONTEND}/layouts/home-assistant.ts", ('@customElement("home-assistant")',)), (f"{FRONTEND}/common/navigate.ts", ("location-changed",)), (f"{FRONTEND}/data/haptics.ts", ("haptic",)),
    (f"{FRONTEND}/data/ws-themes.ts", ("darkMode",)), (f"{FRONTEND}/resources/theme/color/color.globals.ts", ("--primary-background-color", "--card-background-color")),
    (f"{FRONTEND}/components/ha-card.ts", ("--ha-card-background",)),
)


def ask(address, check, get):
    """WrongPage: a resposta veio, e não é mais a de antes."""
    data = get(address, SAMPLE, True)
    try:
        if check:
            check(data)
    except (ValueError, LookupError, TypeError) as e:
        raise fetch.WrongPage(f"{type(e).__name__}: {e}. O começo da resposta: {data[:200].decode('utf-8', 'replace')}") from e


def full_address(place, rest, addresses, versions):
    """O endereço do pedido, como o módulo o monta: o da service-addresses, ou o inteiro, com as versões de agora."""
    return (place if place.startswith("https://") else addresses[place]) + re.sub(r"\{(\w+)\}", lambda m: versions[m[1]], rest)


def review(addresses, versions, get=fetch.download, sources=OPEN):
    """({nome: (quem lê, o endereço, o que mudou)}, {nome: por que não deu para ler}, quantas estão certas)."""
    changed, unread, right = {}, {}, 0
    for name, reader, place, rest, check in sources:
        address = full_address(place, rest, addresses, versions)
        try:
            ask(address, check, get)
            right += 1
        except fetch.WrongPage as e:
            changed[name] = (reader, address, str(e))
        except fetch.FetchError as e:
            if check is None and re.search(r"respondeu 40[013]", str(e)):
                right += 1
            elif re.search(r"respondeu 4(?:04|10)", str(e)):
                changed[name] = (reader, address, "o endereço não existe mais")
            else:
                unread[name] = str(e)
    return changed, unread, right


def review_home_assistant(get=fetch.download, files=HOME_ASSISTANT):
    """(os nomes que sumiram, com o arquivo; os arquivos que não deu para ler; quantos nomes continuam lá)."""
    gone, unread, there = [], {}, 0
    for file, names in files:
        try:
            text = get(file if file.startswith("https://") else f"{CORE}/{file}", SAMPLE, True).decode("utf-8", "replace")
        except fetch.FetchError as e:
            if "404" in str(e):
                gone.append(f"`{file}` não existe mais ({', '.join(names)})")
            else:
                unread[file] = str(e)
            continue
        missing = [n for n in names if n not in text]
        there += len(names) - len(missing)
        gone += [f"`{n}`, em `{file}`" for n in missing]
    return gone, unread, there
