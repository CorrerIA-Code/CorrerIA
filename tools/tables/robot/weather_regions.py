"""As regiões dos avisos de tempestade do INMET: toda semana, o robô lê a lista de avisos e abre uma issue com a região que a tabela não conhece: a casa que mora nela deixou de receber."""
import html
import re

import fetch

NAME, TABLE, ADDRESS = "Regiões dos avisos do INMET", "weather-regions", "inmet"  # a tabela dos nomes e o endereço, na service-addresses.json
SITE = "https://avisos.inmet.gov.br"


def areas(text):
    """As regiões de todos os avisos: a linha Área traz «Aviso para as Áreas: Sul Goiano, Leste Goiano»."""
    found = re.findall(r"<th[^>]*>\s*Área\s*</th>\s*<td[^>]*>([\s\S]*?)</td>", html.unescape(text))
    names = (name for cell in found for name in re.sub(r"^[^:]*:", "", re.sub(r"<[^>]*>", "", cell)).split(","))
    return {" ".join(n.split())[:80] for n in names} - {""}


def review(address, names, get=fetch.download):
    """(as issues, o resumo)."""
    text = get(address).decode("utf-8", "replace")
    if "<rss" not in text and "<channel" not in text:
        raise fetch.WrongPage("a lista de avisos não é mais um RSS")
    known = {name for state in names["regioes"].values() for name in state[1:]}
    today = areas(text)
    new = sorted(today - known)
    issues = [{"mark": f"weather-regions {' '.join(new)}"[:200], "title": "INMET: uma região dos avisos que a tabela não conhece",
               "body": f"**Onde:** {address}\n\n" + "\n".join(f"- `{n.replace('`', ' ')}`" for n in new) + "\n\nA casa que escolheu a região com o nome antigo deixou de receber o aviso de tempestade.\n\n"
                       f"**O que fazer:** confira os nomes na lista do INMET, ponha em `tables/{TABLE}.json` e escreva o dia de hoje em `updated`. A tela pede para a casa escolher de novo."}] if new else []
    return issues, f"{len(today)} regiões nos avisos de hoje" + (f"; fora da tabela: {', '.join(new)}" if new else "")
