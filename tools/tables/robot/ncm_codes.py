"""Os códigos fiscais (NCM) com que o InventarIA separa a nota: na lista oficial do Portal Único Siscomex, que a Receita aponta, cada código da product-codes.json ainda existe, com o mesmo nome?
E saiu uma posição nova depois da última conferência? Só diz: em que tipo um código entra, quem decide é uma pessoa.

A lista não vem da BrasilAPI: com o Siscomex fora do ar, ela responde uma cópia de 2022 sem avisar."""
import json
import os
import re
import unicodedata

import fetch
import watch

TABLE, NAME = "product-codes", "Códigos fiscais dos produtos"
SOURCE = "https://portalunico.siscomex.gov.br/classif/api/publico/nomenclatura/download/json"
LEAST = 10_000  # a lista tem uns 15 mil
HEADING = 4  # a posição: os 4 primeiros números, o nível da maioria dos códigos da tabela


def _plain(text):
    return fetch.plain(str(text)).lstrip("- ").rstrip(":. ")


def _fold(text):
    return " ".join(re.sub(r"[^a-z0-9]+", " ", unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()).split())


def read_list(get=fetch.download):
    """{o código, só com os números: (o nome, o dia em que começou a valer)}."""
    data = get(SOURCE)
    if b"manuten" in data[:4000].lower() and data.lstrip()[:1] == b"<":
        raise fetch.FetchError("o Portal Siscomex está em manutenção")
    try:
        rows = {re.sub(r"\D", "", row["Codigo"]): (_plain(row["Descricao"]), "-".join(reversed(row["Data_Inicio"].split("/")))) for row in json.loads(data)["Nomenclaturas"]}
    except (ValueError, KeyError, TypeError, AttributeError) as e:
        raise fetch.WrongPage(f"a lista do NCM mudou de forma ({type(e).__name__}: {e})") from e
    if len(rows) < LEAST:
        raise fetch.WrongPage(f"a lista do NCM veio com {len(rows)} códigos")
    return rows


def find(code, rows):
    """A linha de um código: a dele, a que a lista escreve com zeros no fim (o 4201 é o 4201.00) ou, sem uma dele, a primeira que começa por ele; "" quando ninguém começa."""
    padded = next((c for c in (code.ljust(n, "0") for n in range(len(code), 9)) if c in rows), "")
    return padded or min((c for c in rows if c.startswith(code)), key=lambda c: (len(c), c), default="")


def full_name(code, rows):
    """O nome com os de cima, da posição para baixo: «Outras» sozinho não diz de quê."""
    names = []
    for size in range(min(HEADING, len(code)), len(code) + 1):
        row = code[:size] if code[:size] in rows else next((c for c in (code[:size].ljust(n, "0") for n in range(size, 9)) if c in rows), "")
        name = rows[row or find(code, rows)][0] if row or size == len(code) else ""
        if name and name not in names[-1:]:
            names.append(name)
    return " › ".join(names)


def compare(table, rows):
    """As frases do que mudou, para a issue."""
    news, mine = [], {code: name for codes in table["data"]["tipos"].values() for code, name in codes.items()}
    for code, name in mine.items():
        if not find(code, rows):
            news.append(f"saiu: {code} ({name[:120]})")
        elif _fold(now := full_name(code, rows)) != _fold(name):
            news.append(f"mudou de nome: {code}, de «{name}» para «{now}»")
    starts = {}
    for code, (_, day) in rows.items():
        if len(code) >= HEADING:
            starts.setdefault(code[:HEADING], []).append(day)
    news += [f"posição nova, desde {min(days)}: {code} ({full_name(code, rows)[:160]})" for code, days in sorted(starts.items()) if min(days) > table["updated"] and not any(m.startswith(code) for m in mine)]
    return news


def review(folder, _today, get=fetch.download):
    with open(os.path.join(folder, f"{TABLE}.json"), encoding="utf-8") as f:
        news = compare(json.load(f), read_list(get))
    if not news:
        return [], "todos no lugar"
    said = "\n".join(news[:60]) + (f"\n… e mais {len(news) - 60}" if len(news) > 60 else "")
    return [{"mark": f"ncm {watch.fingerprint(' '.join(news))[:16]}", "title": f"{NAME}: a lista oficial do NCM mudou",
             "body": f"**Onde:** {SOURCE}\n\n```\n{re.sub(r'[`\x00-\x08\x0b-\x1f\x7f]', '', said)}\n```\n\n**O que fazer:** em `tables/product-codes.json`, troque o código que saiu pelo que ficou no lugar, ponha o nome novo ou o código novo no tipo certo, e o dia de hoje em "
                     "`updated`. Se nada disso é um produto que uma casa compra, basta o dia. Até lá, o produto fica na categoria de sempre, e o que a pessoa escolheu continua valendo."}], f"{len(news)} mudanças"
