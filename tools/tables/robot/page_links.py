"""Os links de fora que uma pessoa abre: os das telas e do manual, que vêm prontos no page-links.json (o deliver.py tira do código e dos textos), e as páginas da service-addresses que a
tela só abre. Uma vez por mês, com a mesma calma do links.py. Diz só os que caíram ou mandam para outro site; os que não deixam um robô entrar, uma
pessoa abre a cada 6 meses. Nada é trocado sozinho."""
import datetime
import json
import os

import fetch
import links

NAME, HOME = "Links das telas e do manual", "https://github.com/CorrerIA-Code/CorrerIA/tree/main/docs/topics"
LIST = os.path.join(os.path.dirname(os.path.abspath(__file__)), "page-links.json")
STATE = "page-links"  # na pasta das tabelas: {mark, dead, checked}
TABLE, PAGES = "service-addresses", ("prime_history", "ms365_calendar", "inmet_page", "esocial", "health_expenses", "safe_browsing_advisory", "popular_pharmacy_search", "cvm_fund_page")
# um endereço curto da própria empresa: mandar para o site do produto é o trabalho dele
SHORT = ("https://go.microsoft.com/fwlink/",)
MAX_PLACES = 4
BY_HAND_DAYS = 180  # de quanto em quanto uma pessoa abre os que não deixam um robô entrar


def known(table, path=LIST):
    """{endereço: [onde ele está]}. table: o data da service-addresses; uma página vazia já saiu da tela."""
    if not os.path.exists(path):
        raise fetch.WrongPage("falta o robot/page-links.json: o deliver.py faz")
    with open(path, encoding="utf-8") as f:
        found = {url: list(places) for url, places in json.load(f).items()}
    for name in PAGES:
        if table.get(name):
            found.setdefault(table[name], []).append(f"`{name}` em tables/{TABLE}.json")
    return found


def is_due(state, today):
    """Já passou para outro mês?"""
    return state.get("checked", "")[:7] != today[:7]


def is_time_for_a_person(state, today):
    before = state.get("by_hand")
    return not before or (datetime.date.fromisoformat(today) - datetime.date.fromisoformat(before)).days >= BY_HAND_DAYS


class Visitor(links.Visitor):
    def look(self, url):
        state, why = super().look(url)
        return (links.OPENED, "") if state == links.DEAD and why.startswith("manda para") and url.startswith(SHORT) else (state, why)


def visit(urls):
    return links.visit(urls, visitor=Visitor)


def line(url, places, row, day):
    more = len(places) - MAX_PLACES
    return f"- {url}\n  {row['porque']}, desde {day}. Em {', '.join(places[:MAX_PLACES])}{f' e mais {more}' if more > 0 else ''}"
