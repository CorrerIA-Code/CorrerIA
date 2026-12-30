"""As palavras do estado dos aparelhos (lavadora, secadora, lava-louças, forno) nas integrações do Home Assistant: toda semana, o robô lê os textos de cada uma, na versão que ainda vai
sair, e abre uma issue com o estado que a tabela não conhece. Uma palavra nova de «terminou» faria a rotina não se marcar nas casas, sem ninguém avisar."""
import fnmatch
import json

import fetch
import open_sources

NAME, TABLE = "Estados dos aparelhos", "appliance-states"
LISTS = ("trabalhando", "terminou", "parado", "outros")
TEXT_BYTES = 2 * 1024 * 1024


def address(integration):
    return f"{open_sources.CORE}/{integration}/strings.json"


def sensors(text):
    """{o sensor: os estados dele} de uma integração."""
    try:
        found = json.loads(text)["entity"]["sensor"]
        return {name: list(row["state"]) for name, row in found.items() if isinstance(row, dict) and isinstance(row.get("state"), dict)}
    except (ValueError, LookupError, TypeError, AttributeError) as e:
        raise fetch.WrongPage(f"os textos da integração vieram de outro jeito ({type(e).__name__})") from e


def known(state, words):
    return any(fnmatch.fnmatchcase(state, word) for word in words)


def compare(data, get=fetch.download):
    """({integração: [o que há de novo]}, {integração: por que não deu para ler}, quantos estados foram conferidos)."""
    words, ends = [w for name in LISTS for w in data[name]], data["terminou"]
    news, unread, checked = {}, {}, 0
    for integration, watched in data["fontes"].items():
        try:
            there = sensors(get(address(integration), TEXT_BYTES))
        except fetch.WrongPage as e:
            news[integration] = [str(e)]
            continue
        except fetch.FetchError as e:
            if "404" in str(e):
                news[integration] = ["a integração não existe mais neste endereço"]
            else:
                unread[integration] = str(e)
            continue
        lines = [f"o sensor `{name}` não existe mais" for name in watched if name not in there]
        for name, states in there.items():
            if name in watched:
                checked += len(states)
                new = [s for s in states if not known(s, words)]
                lines += [f"`{name}`: {', '.join(f'`{s}`' for s in sorted(new))}"] if new else []
            elif any(known(s, ends) for s in states) and any(known(s, data["trabalhando"]) for s in states) and not all(known(s, words) for s in states):
                lines.append(f"um sensor novo que também diz quando termina: `{name}` ({', '.join(f'`{s}`' for s in sorted(states)[:30])})")
        if lines:
            news[integration] = lines
    return news, unread, checked


def review(table, get=fetch.download):
    """(as issues, o resumo). Nenhuma integração respondeu: FetchError."""
    news, unread, checked = compare(table["data"], get)
    if len(unread) == len(table["data"]["fontes"]):
        raise fetch.FetchError(next(iter(unread.values())))
    issues = [{"mark": f"appliance {integration} {' '.join(lines)}"[:200], "title": f"Aparelhos: a integração {integration} tem um estado que a tabela não conhece",
               "body": f"**Onde:** {address(integration)}\n\n" + "\n".join(f"- {line}" for line in lines)
                       + f"\n\n**O que fazer:** ponha cada palavra numa das listas de `tables/{TABLE}.json`: **terminou** (acabou), **trabalhando**, **parado** (acabou, se continuar assim por uns minutos) ou **outros** (pausa, erro, "
                         "espera). Na dúvida, veja o texto dela no endereço. Um sensor novo entra em `fontes`. Ponha o dia de hoje em `updated`, aqui e no repositório CorrerIA (`shared/tables`)."}
              for integration, lines in news.items()]
    said = f"{checked} estados conferidos em {len(table['data']['fontes']) - len(unread)} integrações" + "".join(f"; {name}: novidade" for name in news) + "".join(f"; {name}: {why}" for name, why in unread.items())
    return issues, said
