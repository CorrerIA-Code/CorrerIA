"""A busca na internet do Claude e do ChatGPT (a Conversa do CorrerIA e a IA de pesquisar dos apps pela central), perto da casa: a loja, o preço e a lei são os de lá."""
from shared import home_country

WEB_SEARCH = {"type": "web_search_20260318", "name": "web_search", "max_uses": 3}
CHATGPT_WEB_SEARCH = {"type": "web_search"}


def near(tool):
    """A ferramenta com o país da casa; sem ninguém dizer qual é, vai sem ele."""
    country = home_country.told()
    return {**tool, **({"user_location": {"type": "approximate", "country": country}} if country else {})}
