"""A parte nova de uma saga. O app guarda de que coleção é cada filme (TMDB) e cada jogo (IGDB). Uma vez por semana ele lê de novo as
coleções do que a casa já viu; a parte que sai depois da última vista, e que não está na lista, é a continuação."""
from datetime import date, timedelta

from services import title_rules as R
from shared.text import fold_symbols

EACH = timedelta(days=7)
AGAIN = timedelta(hours=6)  # depois de uma leitura que falhou
PER_TIME = 15  # coleções por passada
IS_VALID = 365  # dias: a que já saiu aparece por um ano


def key(kind, n):
    return f"{kind}:{n}"


def _iso(v):
    try:
        return date.fromisoformat(str(v)[:10]).isoformat()
    except ValueError:
        return ""


def clear(m):
    """O que está no arquivo: {"colecoes": {"filme:10": {em, tentativa, nome, itens}}, "avisados": {"filme:603": o dia}}."""
    m = m if isinstance(m, dict) else {}
    cols, avs = {}, {}
    for k, c in (m.get("colecoes") if isinstance(m.get("colecoes"), dict) else {}).items():
        if isinstance(c, dict) and isinstance(c.get("itens"), list):
            cols[k] = {"em": str(c.get("em") or ""), "tentativa": str(c.get("tentativa") or ""), "nome": str(c.get("nome") or "")[:160],
                       "itens": [i for i in c["itens"] if isinstance(i, dict) and isinstance(i.get("id"), int)]}
    for k, d in (m.get("avisados") if isinstance(m.get("avisados"), dict) else {}).items():
        if _iso(d):
            avs[k] = d
    return {"colecoes": cols, "avisados": avs}


def in_arow(title_list, outside):
    """{"filme:10": [os títulos vistos dessa saga]}, sem as que a casa parou de acompanhar."""
    without = {key(x["tipo"], x["id"]) for x in outside}
    out = {}
    for t in title_list:
        c = t.get("colecao") if t["tipo"] in ("filme", "jogo") and t["situacao"] == "visto" else None
        if c and key(t["tipo"], c["id"]) not in without:
            out.setdefault(key(t["tipo"], c["id"]), []).append(t)
    return out


def stash(col, kind):
    """O que fica de uma leitura: o nome e as partes que têm data."""
    n = R.source(kind)
    return {"nome": col["nome"], "itens": [{"id": i[n], "nome": i["nome"], "data": i["data"], "capa": i.get("capa") or ""} for i in col["itens"] if _iso(i.get("data"))]}


def new_list(title_list, outside, collections, today):
    """As continuações, a que sai antes primeiro: [{tipo, id, nome, data, capa, saga, col, viu}]. viu: as pessoas de quem viu ([]: todos).
    É continuação a parte com a data depois da última que a casa viu; uma parte que já está na lista, em qualquer situação, não conta."""
    in_list = {key(t["tipo"], t.get(R.source(t["tipo"]))) for t in title_list}
    since = (date.fromisoformat(today) - timedelta(days=IS_VALID)).isoformat()
    out = {}
    for k, seen_items in in_arow(title_list, outside).items():
        c, kind = collections.get(k), k.split(":")[0]
        if not c:
            continue
        ids = {t.get(R.source(kind)) for t in seen_items}
        last = max([i["data"] for i in c["itens"] if i["id"] in ids] + [t["data"] for t in seen_items if _iso(t.get("data"))], default="")
        for i in c["itens"]:
            if last and i["data"] > last and i["data"] >= since and key(kind, i["id"]) not in in_list:
                who = [] if any(not t["quem"] for t in seen_items) else sorted({p for t in seen_items for p in t["quem"]})
                out[key(kind, i["id"])] = dict(i, tipo=kind, saga=c["nome"], col=int(k.split(":")[1]), viu=who)
    return sorted(out.values(), key=lambda x: (x["data"], fold_symbols(x["nome"])))


def row(x, today):
    """«sai em 12/03/2027», «sai hoje» ou «saiu em 12/03/2026»."""
    return "sai hoje" if x["data"] == today else f"{'sai' if x['data'] > today else 'saiu'} em {R.br_date(x['data'])}"


def text(xs, today):
    """O aviso no celular, com uma linha por parte."""
    rows = [f"{x['nome']}: {row(x, today)}" for x in xs]
    if len(rows) > 7:
        rows = [*rows[:6], f"e mais {len(rows) - 6}"]
    return {"title": "🎬 Continuação do que vocês já viram", "message": "\n".join(rows)}
