"""A parte nova de uma saga.

O app já guarda de que coleção é cada filme (TMDB) e cada jogo (IGDB). Uma vez por semana ele lê de novo as coleções do que a casa já viu; a parte
que sai depois da última vista, e que não está na lista, é a continuação. Só biblioteca padrão; quem lê e grava é o server.py."""
from datetime import date, timedelta

from services import regras as R

CADA = timedelta(days=7)
DE_NOVO = timedelta(hours=6)  # depois de uma leitura que falhou
POR_VEZ = 15  # coleções por passada
VALE = 365  # dias: a que já saiu aparece por um ano


def chave(tipo, n):
    return f"{tipo}:{n}"


def _iso(v):
    try:
        return date.fromisoformat(str(v)[:10]).isoformat()
    except ValueError:
        return ""


def limpar(m):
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


def seguidas(titulos, fora):
    """{"filme:10": [os títulos vistos dessa saga]}, sem as que a casa parou de acompanhar."""
    sem = {chave(x["tipo"], x["id"]) for x in fora}
    out = {}
    for t in titulos:
        c = t.get("colecao") if t["tipo"] in ("filme", "jogo") and t["situacao"] == "visto" else None
        if c and chave(t["tipo"], c["id"]) not in sem:
            out.setdefault(chave(t["tipo"], c["id"]), []).append(t)
    return out


def guardar(col, tipo):
    """O que fica de uma leitura: o nome e as partes que têm data."""
    n = R.fonte(tipo)
    return {"nome": col["nome"], "itens": [{"id": i[n], "nome": i["nome"], "data": i["data"], "capa": i.get("capa") or ""} for i in col["itens"] if _iso(i.get("data"))]}


def novas(titulos, fora, colecoes, hoje):
    """As continuações, a que sai antes primeiro: [{tipo, id, nome, data, capa, saga, col, viu}]. viu: as pessoas de quem viu ([]: todos).
    É continuação a parte com a data depois da última que a casa viu; uma parte que já está na lista, em qualquer situação, não conta."""
    na_lista = {chave(t["tipo"], t.get(R.fonte(t["tipo"]))) for t in titulos}
    desde = (date.fromisoformat(hoje) - timedelta(days=VALE)).isoformat()
    out = {}
    for k, vistos in seguidas(titulos, fora).items():
        c, tipo = colecoes.get(k), k.split(":")[0]
        if not c:
            continue
        ids = {t.get(R.fonte(tipo)) for t in vistos}
        ultima = max([i["data"] for i in c["itens"] if i["id"] in ids] + [t["data"] for t in vistos if _iso(t.get("data"))], default="")
        for i in c["itens"]:
            if ultima and i["data"] > ultima and i["data"] >= desde and chave(tipo, i["id"]) not in na_lista:
                quem = [] if any(not t["quem"] for t in vistos) else sorted({p for t in vistos for p in t["quem"]})
                out[chave(tipo, i["id"])] = dict(i, tipo=tipo, saga=c["nome"], col=int(k.split(":")[1]), viu=quem)
    return sorted(out.values(), key=lambda x: (x["data"], R.sem_acento(x["nome"])))


def linha(x, hoje):
    """«sai em 12/03/2027», «sai hoje» ou «saiu em 12/03/2026»."""
    return "sai hoje" if x["data"] == hoje else f"{'sai' if x['data'] > hoje else 'saiu'} em {R.data_br(x['data'])}"


def texto(xs, hoje):
    """O aviso no celular, com uma linha por parte."""
    linhas = [f"{x['nome']}: {linha(x, hoje)}" for x in xs]
    if len(linhas) > 7:
        linhas = [*linhas[:6], f"e mais {len(linhas) - 6}"]
    return {"title": "🎬 Continuação do que vocês já viram", "message": "\n".join(linhas)}
