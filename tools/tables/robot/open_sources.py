"""As fontes abertas que um módulo lê direto, sem tabela: toda semana, o robô faz o mesmo pedido, com um exemplo, e confere que a resposta ainda traz o que o módulo procura nela. Sem chave e sem
dado de ninguém: o CEP é o da Praça da Sé, e o livro e o carro são os da documentação. Quem guarda o endereço é a service-addresses.json ou o próprio módulo.

E o Home Assistant: os nomes das ações e dos pedidos que os módulos usam, na versão que ainda vai sair (o ramo dev). Um que some ali some nas casas em um ou dois meses: dá tempo."""
import json
import re

import fetch

SAMPLE = 400_000  # a resposta inteira de uma API; de um arquivo grande, só o começo
CORE = "https://raw.githubusercontent.com/home-assistant/core/dev/homeassistant/components"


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


def fuel_files(data):
    """A página da ANP aponta os arquivos das quatro últimas semanas."""
    page = data.decode("utf-8", "replace")
    after = page[page.lower().index("quatro últimas semanas"):]
    if not re.search(r'href="[^"]+\.csv"', after[:20_000]):
        raise LookupError("não há mais um arquivo CSV embaixo de «Quatro últimas semanas»")


# (o nome, quem lê, o endereço na tabela ou inteiro, o resto do pedido, o que tem de vir). None: pede a chave da pessoa, e a recusa sem ela prova que o pedido ainda existe
OPEN = (
    ("Avisos do INMET", "o CronologIA (`weather.js`)", "https://apiprevmet3.inmet.gov.br/avisos/rss", "", phrases("<rss", "<channel>")),
    ("Cidades do IBGE", "o CronologIA (`weather.js`)", "https://servicodados.ibge.gov.br/api", "/v1/localidades/estados/SP/municipios?view=nivelado",
     fields("0.municipio-id", "0.municipio-nome", "0.mesorregiao-nome")),
    ("Mapa do IBGE", "o CronologIA (`weather.js`)", "https://servicodados.ibge.gov.br/api", "/v3/malhas/municipios/3550308/metadados", fields("0.centroide.latitude", "0.centroide.longitude")),
    ("Preços da CheapShark", "o OdisseIA (`game_prices.py`)", "cheapshark", "/games?title=portal&limit=1", fields("0.gameID", "0.external")),
    ("Jogos grátis da Epic", "o OdisseIA (`game_prices.py`)", "epic_free_games", "?locale=pt-BR&country=BR&allowCountries=BR",
     fields("data.Catalog.searchStore.elements.0.title", "data.Catalog.searchStore.elements.0.promotions")),
    ("Jogos grátis da GamerPower", "o OdisseIA (`gamerpower.py`)", "gamerpower", "/giveaways?platform=steam", fields("0.id", "0.title", "0.platforms", "0.end_date", "0.open_giveaway_url")),
    ("Steam", "o OdisseIA (`game_stores.py`)", "steam", "/ISteamUser/ResolveVanityURL/v1/", None),
    ("Combustíveis da ANP", "o EconomIA (`anp.py`)", "anp_prices", "", fuel_files),
    ("Tabela FIPE", "o InventarIA (`fipe.py`)", "fipe", "/001004-9", fields("0.valor", "0.anoModelo", "0.modelo", "0.mesReferencia")),
    ("Tabela FIPE, a segunda fonte", "o InventarIA (`fipe.py`)", "fipe_spare", "/cars/001004-9/years", fields("0.code", "0.name")),
    ("CEP do ViaCEP", "o EconomIA (`postal_code.py`)", "https://viacep.com.br/ws", "/01001000/json/", fields("localidade", "uf", "logradouro")),
    ("CEP da BrasilAPI", "o EconomIA (`postal_code.py`)", "https://brasilapi.com.br/api", "/cep/v2/01001000", fields("city", "state", "street", "neighborhood")),
    ("Livros da BrasilAPI", "o OdisseIA (`book_search.py`)", "https://brasilapi.com.br/api", "/isbn/v1/9788545702870", fields("title", "authors")),
    ("Foto do dia da NASA", "o CorrerIA (`nasa_photo.py`)", "nasa_photo", "?page=1&per_page=1", fields("0.date", "0.title")),
    ("Previsão da Open-Meteo", "o site do CorrerIA (`weather.js`)", "open_meteo", "/v1/forecast?latitude=-23.55&longitude=-46.63&daily=temperature_2m_max&timezone=auto", fields("daily.time", "daily.temperature_2m_max")),
    ("Registro dos sites, da IANA", "o CorrerIA e o EconomIA (`site_registry.py`)", "rdap_list", "", fields("services.0.0", "services.0.1")),
)
# (o arquivo do Home Assistant, os nomes que os módulos usam dele)
HOME_ASSISTANT = (
    ("ai_task/services.yaml", ("generate_data",)), ("weather/services.yaml", ("get_forecasts",)), ("notify/services.yaml", ("send_message",)), ("tts/services.yaml", ("speak",)),
    ("assist_satellite/services.yaml", ("announce",)), ("media_player/services.yaml", ("play_media", "volume_set", "media_stop", "turn_off")),
    ("todo/services.yaml", ("add_item", "update_item", "remove_item", "get_items")), ("todo/__init__.py", ("todo/item/subscribe",)), ("config/auth.py", ("config/auth/list",)),
    ("config/entity_registry.py", ("config/entity_registry/list_for_display",)), ("config/device_registry.py", ("config/device_registry/list",)), ("hassio/ingress.py", ("/api/hassio_ingress",)),
    ("stt/__init__.py", ("/api/stt/",)), ("api/__init__.py", ("/api/states",)),
)


def ask(address, check, get):
    """WrongPage: a resposta veio, e não é mais a de antes."""
    data = get(address, SAMPLE, True)
    try:
        if check:
            check(data)
    except (ValueError, LookupError, TypeError) as e:
        raise fetch.WrongPage(f"{type(e).__name__}: {e}. O começo da resposta: {data[:200].decode('utf-8', 'replace')}") from e


def review(addresses, get=fetch.download, sources=OPEN):
    """({nome: (quem lê, o endereço, o que mudou)}, {nome: por que não deu para ler}, quantas estão certas)."""
    changed, unread, right = {}, {}, 0
    for name, reader, place, rest, check in sources:
        address = (place if place.startswith("https://") else addresses[place]) + rest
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
            text = get(f"{CORE}/{file}", SAMPLE, True).decode("utf-8", "replace")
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
