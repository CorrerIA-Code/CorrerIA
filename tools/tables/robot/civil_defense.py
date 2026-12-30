"""Os tipos de desastre dos alertas da Defesa Civil: toda semana, o robô lê a lista inteira e abre uma issue com o nome que a tabela não reconhece e com uma gravidade fora do formato CAP.
Se a lista muda de forma, quem diz é o open_sources.py."""
import html
import re
import unicodedata

import fetch

NAME, TABLE, ADDRESS = "Tipos de alerta da Defesa Civil", "disaster-names", "civil_defense_alerts"  # a tabela dos nomes e o endereço, na service-addresses.json
SITE = "https://www.gov.br/mdr/pt-br/assuntos/protecao-e-defesa-civil"
SEVERITIES = {"Minor", "Moderate", "Severe", "Extreme", "Unknown"}  # as do CAP 1.2


def plain(text):
    return "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn").lower()


def values(text, tag):
    return {" ".join(html.unescape(v).split())[:120] for v in re.findall(rf"<{tag}>([^<]*)</{tag}>", text)} - {""}


def review(address, names, get=fetch.download):
    """(as issues, o resumo)."""
    text = get(address).decode("utf-8", "replace")
    if "<feed" not in text:
        raise fetch.WrongPage("a lista não é mais um feed de alertas")
    events = values(text, "event")
    new = sorted(e for e in events if not any(piece in plain(e) for piece, _ in names["nomes"]))
    odd = sorted(values(text, "severity") - SEVERITIES)
    lines = [f"- o desastre `{e.replace('`', ' ')}`" for e in new] + [f"- a gravidade `{s.replace('`', ' ')}`" for s in odd]
    issues = [{"mark": f"civil-defense {' '.join(new + odd)}"[:200], "title": "Defesa Civil: um tipo de alerta que a tabela não conhece",
               "body": f"**Onde:** {address}\n\n" + "\n".join(lines) + f"\n\nNas casas, o alerta já aparece, com o nome que veio.\n\n**O que fazer:** ponha em `tables/{TABLE}.json` um trecho do nome, sem acento e em minúsculas, e o nome "
                       "de todo dia, com o dia de hoje em `updated`. Uma gravidade nova pede uma linha no `civil-defense.js` do CronologIA."}] if lines else []
    return issues, f"{len(events)} tipos na lista de hoje" + (f"; fora da tabela: {', '.join(new + odd)}" if lines else "")
