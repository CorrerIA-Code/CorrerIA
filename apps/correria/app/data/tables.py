"""As tabelas que mudam por fora (shared/live_tables.py): os preços oficiais das IAs (só com uma chave que gasta); a cidade de cada aeroporto, os limites do ar e da terra,
os endereços dos serviços, o limite de buscas do YouTube, as listas do «É golpe?», o preço do WhatsApp, a entrada na Amazon, a consulta da nota em cada estado, os códigos de pagamento dela, para onde vai o áudio do Falar, o modelo com que uma chave nova começa, as redes do Claude e da Cloudflare, o tamanho que cada serviço aceita, os limites do OpenRouter e os sinais de que um
site barrou. O cartão Tabelas de Configurações › Dados mostra o dia e a fonte das que têm nome para a pessoa."""
import json
import math
import os
import re

import settings
from ai import official_prices, openrouter, openrouter_limits, starting_models
from board import catalog
from integrations import photo_album
from services import gov_rules, known_networks, parcel_phrases, scam_lists, scam_signs, service_errors, service_limits
from shared import ai_errors, amazon_app, api_versions, browser_agent, google_limits, model_lifecycle, payment_codes, phone_codes, receipt_portals, robot_walls as walls, site_registry, speech_privacy
from shared.live_tables import LiveTables, check_addresses
from shared.outside_pages import check_pages

AI_PRICES, AIRPORTS, LIMITS, ADDRESSES = "ai-prices", "airports", "home-limits", "service-addresses"
SCAM, WHATSAPP, AMAZON = "scam-signs", "whatsapp-price", "amazon-app"
NAMES = {"claude": "Preços do Claude", "gemini": "Preços do Gemini", "chatgpt": "Preços do ChatGPT"}  # O nome de cada uma para a pessoa
OTHER_NAMES = {AIRPORTS: "Cidades dos aeroportos", LIMITS: "Limites do ar e da terra", SCAM: "Sites oficiais, para o É golpe?", WHATSAPP: "Preço do WhatsApp",
               AMAZON: "Entrada na Amazon, para a Alexa", photo_album.TABLE: photo_album.TITLE, receipt_portals.TABLE: receipt_portals.TITLE, payment_codes.TABLE: payment_codes.TITLE, speech_privacy.TABLE: speech_privacy.TITLE,
               openrouter_limits.TABLE: openrouter_limits.TITLE, parcel_phrases.TABLE: "Frases dos e-mails de encomenda",
               google_limits.TABLE: google_limits.TITLE}  # a do Google por último: o for_screen monta a linha dela. O fim dos modelos vai à parte: só conta como novo quando um dia muda
CODE_RE = re.compile(r"[A-Z]{3}")
# O domínio de cada endereço usado aqui. O do Telegram leva o token do bot junto, e o do Tavily e o da OpenAI, a chave: nunca podem ser outros
DOMAINS = {"nasa_photo": "nasa.gov", "telegram": "telegram.org", "telegram_chat": "t.me",
           "radio_browser": "radio-browser.info", "radio_browser_site": "radio-browser.info", "cloudflare_ips": "cloudflare.com", "rdap_list": "iana.org",
           "ha_alerts": "home-assistant.io", "ha_advisories": "api.github.com", "pacotevicio": "pacotevicio.dev",
           "tavily": "tavily.com", "openai": "openai.com", "open_meteo_air": "open-meteo.com",
           "gemini_redirect": "google.com"}
PAGES = {"safe_browsing_advisory": "developers.google.com"}  # as que a tela só abre
ADVISORIES_URL = re.compile(r"https://api\.github\.com/repos/home-assistant/[\w.-]+/security-advisories")  # no GitHub, o dono é quem diz de quem é a lista
OUTSIDE_IP = ("outside_ip", "outside_ip_spare")  # o que diz o IP da casa visto de fora, e o de reserva
OUTSIDE_URL = re.compile(r"https://(?:[a-z0-9-]+\.)+[a-z0-9-]+(?:/[a-z0-9./-]*)?")


def check_airports(data):
    """{sigla: cidade}, de um aeroporto a uns milhares."""
    if not isinstance(data, dict) or not 1 <= len(data) <= 20000:
        raise ValueError("os aeroportos não valem")
    if not all(CODE_RE.fullmatch(code) and isinstance(city, str) and 1 <= len(city) <= 60 and city.isprintable() for code, city in data.items()):
        raise ValueError("um aeroporto não vale")


def check_services(data):
    """Os endereços usados aqui, cada um no domínio dele. Um que a tabela não tem não reprova os outros: vale o que veio com o módulo (o address). Os de OUTSIDE_IP não
    levam chave nem nada da casa, e podem ser de qualquer um que diga o IP de quem pede."""
    check_addresses(data, {name: domain for name, domain in DOMAINS.items() if not isinstance(data, dict) or name in data})
    check_pages(data, {name: domain for name, domain in PAGES.items() if name in data})
    if not all(OUTSIDE_URL.fullmatch(str(data[name])) for name in OUTSIDE_IP if name in data):
        raise ValueError("o endereço que diz o IP de fora")
    if "ha_advisories" in data and not ADVISORIES_URL.fullmatch(data["ha_advisories"]):
        raise ValueError("o endereço das falhas do Home Assistant")


def check_limits(data):
    """Todos os limites do catalog.LIMITES, cada um no intervalo dele."""
    if not isinstance(data, dict):
        raise ValueError("os limites não valem")
    for fields in catalog.LIMITS.values():
        catalog.check_limits({key: data.get(key) for key in fields})
    bands = data.get("ar_da_rua")
    if not isinstance(bands, list) or len(bands) != 5 or not all(type(n) is int and 1 <= n <= 2000 for n in bands) or bands != sorted(set(bands)):
        raise ValueError("as faixas do ar da rua")


def check_whatsapp_price(data):
    """Quantas respostas grátis por mês e quanto custa, em dólar, cada uma depois."""
    free, price = (data.get("gratis_por_mes"), data.get("dolar_por_resposta")) if isinstance(data, dict) else (None, None)
    if type(free) is not int or not 0 <= free <= 1_000_000 or type(price) not in (int, float) or not math.isfinite(price) or not 0 <= price <= 1:
        raise ValueError("o preço do WhatsApp não vale")


_BUNDLED, _SAVED = os.path.join(os.path.dirname(settings.WWW), "tables"), os.path.join(settings.DATA_DIR, "tabelas")
_USES = {photo_album.TABLE: photo_album.use_table, phone_codes.TABLE: phone_codes.use_table, gov_rules.TABLE: gov_rules.use_mail_table, api_versions.TABLE: api_versions.use_table, browser_agent.TABLE: browser_agent.use_table, model_lifecycle.TABLE: model_lifecycle.use_table, SCAM: scam_signs.use_table, ai_errors.TABLE: ai_errors.use_table, service_errors.TABLE: service_errors.use_table, starting_models.TABLE: starting_models.use_table,
         receipt_portals.TABLE: receipt_portals.use_table, payment_codes.TABLE: payment_codes.use_table, openrouter_limits.TABLE: openrouter.use_table, parcel_phrases.TABLE: parcel_phrases.use_table}  # quem guarda a tabela para usar
TABLES = LiveTables({AI_PRICES: official_prices.check_table}, _BUNDLED, _SAVED, settings.log, changed=lambda name: official_prices.use_table(TABLES.data(name)))
OTHERS = LiveTables({photo_album.TABLE: photo_album.check_table, phone_codes.TABLE: phone_codes.check_table, gov_rules.TABLE: gov_rules.check_mail_table, AIRPORTS: check_airports, LIMITS: check_limits, google_limits.TABLE: google_limits.check_table,
                     model_lifecycle.TABLE: model_lifecycle.check_table, ADDRESSES: check_services,
                     SCAM: scam_lists.check_table, WHATSAPP: check_whatsapp_price, AMAZON: amazon_app.check_table, receipt_portals.TABLE: receipt_portals.check_table, payment_codes.TABLE: payment_codes.check_table,
                     speech_privacy.TABLE: speech_privacy.check_table, starting_models.TABLE: starting_models.check_table, walls.TABLE: walls.check_table,
                     openrouter_limits.TABLE: openrouter_limits.check_table, known_networks.TABLE: known_networks.check_table, browser_agent.TABLE: browser_agent.check_table,
                     ai_errors.TABLE: ai_errors.check_table, service_limits.TABLE: service_limits.check_table, service_errors.TABLE: service_errors.check_table, parcel_phrases.TABLE: parcel_phrases.check_table, api_versions.TABLE: api_versions.check_table}, _BUNDLED, _SAVED, settings.log,
                    changed=lambda name: _USES[name](OTHERS.data(name)) if name in _USES else None)
official_prices.use_table(TABLES.data(AI_PRICES))
for _name, _use in _USES.items():
    _use(OTHERS.data(_name))


def airport_city(code):
    """A cidade do aeroporto, pela sigla; vazio quando ele não está na tabela."""
    return OTHERS.data(AIRPORTS).get(code, "")


def amazon():
    """O código e as versões com que a Alexa entra na conta (shared/python/amazon_app.py)."""
    return OTHERS.data(AMAZON)


def whatsapp_price():
    """{gratis, dolar}: as respostas grátis por mês e o preço de cada uma depois."""
    data = OTHERS.data(WHATSAPP)
    return {"gratis": data["gratis_por_mes"], "dolar": data["dolar_por_resposta"]}


def _field(table, name):
    """Um campo da tabela; se a baixada é de antes dele, o que veio com o módulo."""
    data = OTHERS.data(table)
    if name not in data:
        with open(os.path.join(_BUNDLED, f"{table}.json"), encoding="utf-8") as f:
            data = json.load(f)["data"]
    return data[name]


def address(name):
    """O endereço de um serviço de fora que a pessoa não escolhe."""
    return _field(ADDRESSES, name)


scam_signs.REGISTRY = site_registry.Registry(os.path.join(settings.DATA_DIR, "rdap_servers.json"), lambda: address("rdap_list"), "CorrerIA", 3600)


def networks(company):
    """As redes do Claude ou da Cloudflare, como a tabela traz (services/known_networks.py)."""
    return OTHERS.data(known_networks.TABLE)[company]


def claude_hosts():
    """Os sites para onde o Claude volta depois do login no conector."""
    return _field(known_networks.TABLE, known_networks.CLAUDE_HOSTS)


def service_limit(service, field):
    """O tamanho que um serviço de fora aceita (services/service_limits.py)."""
    return OTHERS.data(service_limits.TABLE)[service][field]


def service_sizes():
    """A service-limits inteira, para quem corta pelo tamanho (shared/sensor_lists.py)."""
    return OTHERS.data(service_limits.TABLE)


def per_page(service):
    """Quantos itens pedir em cada página de um serviço de fora."""
    return service_limit("por_pagina", service)


def robot_walls():
    """Os sinais de uma página de verificação de robô (shared/robot_walls.py)."""
    return OTHERS.data(walls.TABLE)


def speech_notice(ia):
    """Para onde vai o áudio de quem escolhe a ia (correria.gemini, correria.chatgpt) no Falar."""
    return OTHERS.data(speech_privacy.TABLE)[ia.removeprefix("correria.")]


def with_speech_notices(status):
    """O estado do Falar, com a frase em cada fala que sai da casa."""
    return {**status, "opcoes": [{**o, "aviso": speech_notice(o["id"])} if o["id"].startswith("correria.") else o for o in status.get("opcoes") or []]}


def limits(own=None):
    """Os limites que valem num quadro: os da tabela, com os da pessoa por cima."""
    return {**OTHERS.data(LIMITS), **(own or {})}


def for_boards():
    """Para a janela do quadro: {quadro: [{k, nome, valor}]}, com o número da tabela."""
    values = limits()
    return {board: [{"k": k, "nome": f[0], "valor": values[k]} for k, f in fields.items()] for board, fields in catalog.LIMITS.items()}


OF_THE_AI = {OTHER_NAMES[WHATSAPP], model_lifecycle.TITLE}  # com a IA daqui desligada, não há o WhatsApp nem um modelo escolhido para sair do ar


def for_screen(ai=True):
    """As linhas do cartão Tabelas. ai: o Usar IA."""
    companies = TABLES.data(AI_PRICES)["empresas"]
    companies_rows = [{"nome": name, "conferida": companies[company]["lido"], "fonte": companies[company]["fonte"]} for company, name in NAMES.items()]
    rows = [*companies_rows, *OTHERS.list(OTHER_NAMES)[:-1], google_limits.row_for_screen(OTHERS.table(google_limits.TABLE), "videos"),
            model_lifecycle.row_for_screen(OTHERS.table(model_lifecycle.TABLE))]
    return [row for row in rows if ai or row["nome"] not in OF_THE_AI]


def searches(used, own):
    """As buscas do dia no YouTube: {usadas, limite, restam, padrao, gratis, proprio?}."""
    return google_limits.quota(OTHERS.data(google_limits.TABLE), used, own, "videos")


def _prices():
    """Só os preços: o dia da leitura anda todo dia, e isso não é tabela nova."""
    data = TABLES.data(AI_PRICES)
    return data["modelos"], {company: {k: v for k, v in info.items() if k != "lido"} for company, info in data["empresas"].items()}


def refresh_now(ai=True):
    """O Atualizar agora: {changed: os nomes do que mudou, failed: quantas não vieram, tables}."""
    before, searches_before, leaving = _prices(), searches(0, None), OTHERS.data(model_lifecycle.TABLE)["saem"]
    failed, others = TABLES.refresh(force=True)["failed"], OTHERS.refresh(force=True)
    # o robô relê o limite do Google toda semana: com o mesmo número, não é tabela nova
    changed = [OTHER_NAMES[name] for name in others["changed"] if name in OTHER_NAMES and (name != google_limits.TABLE or searches(0, None) != searches_before)]
    changed += [model_lifecycle.TITLE] if OTHERS.data(model_lifecycle.TABLE)["saem"] != leaving else []
    changed = [name for name in changed if ai or name not in OF_THE_AI]
    return {"changed": (["Preços das IAs"] if _prices() != before else []) + changed, "failed": len(failed) + len(others["failed"]), "tables": for_screen(ai)}
