"""O lazer no quadro: os jogos grátis e em promoção, o próximo jogo do time e o que saiu de novo nos assuntos acompanhados."""

import datetime
import re

import context
from board import catalog
from board import lines
from services import topic_follow

STORES_FREE = "Jogos grátis nas lojas marcadas"
EPIC_FREE = "Grátis na Epic agora: "
STORE_GAME_RE = re.compile(r"(?:^|; )(.+?) \(([^()]*)\) https?://\S+?(?=; |$)")
EPIC_GAME_RE = re.compile(r"(?:^|; )(.+?) \((até [^()]*|)\)(?=; |$)")
PROMOTION_RE = re.compile(r"^- (.+?): ((?:R\$|US\$|[A-Z]{3}) [\d.,]+)(?: na (.+?))?(?: \(−(\d+)%\))?(?:; o menor de todos.*)? — EM PROMOÇÃO$")


def free_games(text, today=None):
    """Jogos grátis e em promoção: o odisseia_precos (em texto): os grátis primeiro, com a loja e até quando, e os que a casa quer com desconto, com o
    preço (as lojas não dizem até quando vai a promoção). O último dia de um grátis vem em destaque."""
    if not isinstance(text, str) or not text.strip():
        return []
    free, promotions, last_day = [], [], f"até {today or datetime.date.today():%d/%m}"
    for row in text.splitlines():
        row = row.strip()
        if row.startswith(EPIC_FREE):
            free += [(name, f"Epic, {until}" if until else "Epic") for name, until in EPIC_GAME_RE.findall(row[len(EPIC_FREE):])]
        elif row.startswith(STORES_FREE):
            free += STORE_GAME_RE.findall(row.split(": ", 1)[-1])
        elif m := PROMOTION_RE.match(row):
            promotions.append({"nome": m[1], "valor": m[2] + (f" na {m[3]}" if m[3] else "") + (f" · −{m[4]}%" if m[4] else ""), "cartao": {"ic": "jogo"}})
    out = [{"nome": name, "valor": f"grátis · {where}", **({"tom": "hoje"} if last_day in where else {}), "cartao": {"ic": "jogo"}} for name, where in free]
    return lines._with_more(out + promotions) or [lines._nothing("Nenhum jogo grátis nem em promoção")]


MATCH_RE = re.compile(r"^- (?:[^\d,]+, (\d{2})/(\d{2})/(\d{4}), (?:às (\d{2}:\d{2})|sem horário)|adiado): (.+?)(?: \(([^()]*)\))?(?:, jogando agora)?$")


def next_match(text, today=None):
    """Próximo jogo do time: o cronologia_jogos_do_time (em texto, com as partes Agora, Próximos jogos e Últimos placares): o de agora, o primeiro que
    vem e o último placar."""
    if not isinstance(text, str) or not text.strip():
        return []
    today, first, part = today or datetime.date.today(), {}, ""
    for row in text.splitlines():
        m = MATCH_RE.match(row.strip())
        if m and part and (part not in first or part == "next" and m[1] and not first[part][1]):  # o adiado só vale sem outro marcado
            first[part] = m
        elif not m:
            part = "now" if row.startswith("Agora") else "next" if row.startswith("Próximos jogos") else "last" if row.startswith("Últimos placares") else ""
    if not first:
        return [lines._nothing("Nenhum jogo nos próximos 90 dias")]

    def row_of(m, says, **more):
        return {"nome": m[5], "valor": " · ".join(x for x in (says, m[6]) if x), **more, "cartao": {"ic": "evento"}}
    out = [row_of(first["now"], "jogando agora", tom="hoje")] if "now" in first else []
    if m := first.get("next"):
        day = lines._short_day(f"{m[3]}-{m[2]}-{m[1]}", today) if m[1] else ""
        out.append(row_of(m, f"{day} às {m[4]}" if m[4] else f"{day}, sem horário" if day else "adiado", **({"tom": "hoje"} if day == "hoje" else {})))
    elif not out:
        out.append(lines._nothing("Nenhum jogo marcado"))
    if m := first.get("last"):
        out.append(row_of(m, f"último placar, {m[1]}/{m[2]}"))
    return out


def topics_enabled():
    return topic_follow.is_on()


def followed_topics():
    """[(o assunto, os nomes do que a última busca trouxe)], da novidade mais nova para a mais antiga, sem as que não interessaram."""
    news = sorted(context.TOPICS.news(), key=lambda n: n["em"], reverse=True)
    return [(p["assunto"], [n["nome"] for n in [x for x in news if x["assunto"] == p["id"]][:p["trouxe"]] if n["gosto"] != "dispenso"]) for p in context.TOPICS.items()]


def topic_rows(topics):
    """Assuntos acompanhados: cada novidade e o assunto dela; com mais do que cabe, todo assunto mostra pelo menos uma."""
    if not isinstance(topics, list):
        return []
    if not topics:
        return [lines._nothing("Nenhum assunto acompanhado")]
    every = sorted((place, k, name, subject) for k, (subject, names) in enumerate(topics) for place, name in enumerate(names))
    if not every:
        return [lines._nothing("Nada de novo nos assuntos")]
    fits = catalog.MAX_SENSORS if len(every) <= catalog.MAX_SENSORS else catalog.MAX_SENSORS - 1
    rows = [{"nome": name, "valor": subject, "cartao": {"ic": "novidade"}} for _, _, name, subject in sorted(every[:fits], key=lambda x: (x[1], x[0]))]
    return rows + ([{"nome": f"E mais {len(every) - fits}", "valor": ""}] if len(every) > fits else [])
