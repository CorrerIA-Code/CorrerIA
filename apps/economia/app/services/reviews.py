"""Avaliar um produto."""
import os
import re
import threading
import urllib.request
from datetime import datetime, timedelta, timezone

from ai import requests_economia as requests, usage
from data import files as data_files
from helpers import dates, money, text_economia as text
from services import options
import settings
from shared import safe_files
from shared.text_sizes import NAME

# As avaliações do produto exato (o nome, a marca e o tamanho), pela IA com a busca na web: a nota e quantas avaliações em cada fonte, 3
# prós e 3 contras, os problemas que se repetem e uma linha comparando com o item de agora da lista. Toda afirmação vem com o link de onde
# saiu (sem link, sai). Guardada 30 dias por produto e pelo item de agora, que muda a comparação; o Avaliar de novo pergunta outra vez.
RATINGS = os.path.join(settings.DATA, "avaliacoes.json")
RATE_DAYS = 30
RATE_MAX = 300  # as mais novas
RATING_NOW = {}  # chave -> {"estado": "buscando" | "erro", "msg"}
_RATE_LOCK = threading.Lock()
COMPARED_ONES = ("melhor", "igual", "pior")
REVIEW_NOT_FOUND = "Não achei avaliações desse produto."


def rating_key(product, current=None):
    p, a = text.norm(product), text.norm(current or "")
    return p + ("|" + a if a and a != p else "")


def _valid_rating(d):
    try:
        at = datetime.fromisoformat(str(d.get("em") or "").replace("Z", "+00:00"))
    except ValueError:
        return False
    return datetime.now(timezone.utc) - at < timedelta(days=RATE_DAYS)


def stored_rating(product, current=None):
    with safe_files.lock(RATINGS):
        d = (data_files.read_json(RATINGS, {}) or {}).get(rating_key(product, current))
    return d if isinstance(d, dict) and _valid_rating(d) else None


def rating_instructions(product, current=None):
    comp = (f"Depois, compare com o item de agora da lista, «{current}»: pelas avaliações, «{product}» é melhor, igual ou pior? "
            'Em "veredito", "comparado" é "melhor", "igual" ou "pior" e "texto" diz o porquê numa linha. ' if current else
            'Em "veredito", "comparado" fica vazio e "texto" diz numa linha se vale a pena (Vale a pena, Depende ou Não vale) e por quê. ')
    return f"""Avalie o produto «{product}» pelas avaliações de quem comprou, como estão hoje.
Use a busca na web agora. Procure o produto exato (o mesmo nome, a mesma marca e o mesmo tamanho) nas páginas das lojas (mercados, farmácias, pet shops), no Mercado Livre e na Amazon, e a marca dele no Reclame Aqui. Use só o que encontrar nas páginas: não invente notas, números nem opiniões. Toda afirmação leva o link da página de onde veio.
Em "fontes", uma por site: o nome do site, a nota média, a nota máxima da escala ("de", 5 ou 10) e quantas avaliações tem, com o link. Em "pros" e "contras", até 3 de cada, do que mais aparece nas avaliações. Em "alertas", os problemas que se repetem em várias avaliações ou reclamações (vazamento, embalagem, validade, falsificado, mudou a fórmula), até 3.
{comp}Responda só com JSON, sem texto antes nem depois:
{{"fontes": [{{"site": "Mercado Livre", "nota": 4.7, "de": 5, "avaliacoes": 1250, "link": "https://..."}}], "pros": [{{"texto": "...", "link": "https://..."}}], "contras": [{{"texto": "...", "link": "https://..."}}], "alertas": [{{"texto": "...", "link": "https://..."}}], "veredito": {{"comparado": "", "texto": "...", "link": "https://..."}}}}
Se não achar avaliações desse produto, responda apenas {{"nada": true}}. {requests.NO_SEARCH_RULE}"""


def _qty_ratings(v):
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return int(v) if v >= 0 else None
    d = re.sub(r"\D", "", str(v or ""))  # "1.250 avaliações"
    return int(d) if d else None


def clean_rating(r, product, current=None):
    """O que a IA mandou, só com o que tem link: as fontes (a nota na escala de 5), a média pelas avaliações de cada uma,
    3 prós, 3 contras, 3 alertas e o veredito (sem link próprio, o da primeira fonte)."""
    def rows(xs, n):
        out = []
        for x in xs if isinstance(xs, list) else []:
            t = text.clipped_text(x.get("texto"), 220) if isinstance(x, dict) else None
            if t and text.url_ok(x.get("link")):
                out.append({"texto": t, "link": x["link"]})
        return out[:n]
    sources = []
    for f in r.get("fontes") if isinstance(r.get("fontes"), list) else []:
        if not isinstance(f, dict) or not text.url_ok(f.get("link")):
            continue
        note, src = money.number(f.get("nota"), price=False), money.number(f.get("de"), price=False) or 5
        note = round(note * 5 / src, 1) if note and note <= src else None
        n = _qty_ratings(f.get("avaliacoes"))
        if note is None and not n:
            continue
        sources.append({"site": text.clipped_text(f.get("site"), 40) or urllib.parse.urlsplit(f["link"]).hostname or "", "nota": note, "avaliacoes": n, "link": f["link"]})
    with_ = [f for f in sources if f["nota"] is not None]
    weight = sum(f["avaliacoes"] or 1 for f in with_)
    out = {"produto": product, "em": dates.now(), "fontes": sources,
           "media": round(sum(f["nota"] * (f["avaliacoes"] or 1) for f in with_) / weight, 1) if with_ else None,
           "total": sum(f["avaliacoes"] or 0 for f in sources),
           "pros": rows(r.get("pros"), 3), "contras": rows(r.get("contras"), 3), "alertas": rows(r.get("alertas"), 3), "veredito": None}
    out["nada"] = not (sources or out["pros"] or out["contras"] or out["alertas"])
    v = r.get("veredito") if isinstance(r.get("veredito"), dict) else {}
    vt, link = text.clipped_text(v.get("texto"), 220), v.get("link") if text.url_ok(v.get("link")) else sources[0]["link"] if sources else None
    if vt and link and not out["nada"]:
        out["veredito"] = {"comparado": v.get("comparado") if current and v.get("comparado") in COMPARED_ONES else "", "texto": vt, "link": link}
    if current:
        out["atual"] = current
    return out


def rate_now(product, current=None):
    """Pergunta à IA (com a busca na web) e guarda. Erro: SearchError com o porquê."""
    if not options.is_ai_enabled():
        raise settings.SearchError(options.AI_DISABLED)
    r = requests.call_ai_task(usage.task_ai("avaliar"), rating_instructions(product, current), usage_info="avaliar")
    if isinstance(r, dict) and r.get("erro") == "sem_busca":
        raise settings.SearchError(requests.without_search())
    if not isinstance(r, dict) or set(r) == {"resposta"}:
        raise settings.SearchError("A IA não respondeu do jeito esperado. Tente de novo.")
    d = clean_rating(r, product, current)
    with safe_files.lock(RATINGS):
        everything = {k: v for k, v in (data_files.read_json(RATINGS, {}) or {}).items() if isinstance(v, dict) and _valid_rating(v)}
        everything[rating_key(product, current)] = d
        data_files.write_json(RATINGS, dict(sorted(everything.items(), key=lambda kv: kv[1].get("em") or "")[-RATE_MAX:]))
    return d


def _rates(k, product, current):
    try:
        rate_now(product, current)
        end = None
    except settings.SearchError as e:
        end = {"estado": "erro", "msg": str(e)}
    except Exception as e:  # noqa: BLE001  (a janela nunca fica girando para sempre)
        settings.log(f"avaliar {product}: {e}")
        end = {"estado": "erro", "msg": "A avaliação falhou. Tente de novo."}
    with _RATE_LOCK:
        if end:
            RATING_NOW[k] = end
        else:
            RATING_NOW.pop(k, None)


def rating_state(product, current=None):
    """O que a janela Avaliação mostra: buscando, a guardada (pronto, com o erro da última tentativa, se houve), o erro ou novo."""
    k = rating_key(product, current)
    with _RATE_LOCK:
        a = dict(RATING_NOW.get(k) or {})
    base = {"produto": product, **({"atual": current} if current and text.norm(current) != text.norm(product) else {})}
    if a.get("estado") == "buscando":
        return dict(base, estado="buscando")
    g = stored_rating(product, current)
    if g:
        return dict(g, estado="pronto", **({"erro": a["msg"]} if a.get("msg") else {}))
    return dict(base, **a) if a else dict(base, estado="novo")


def request_rating(product, current=None, once_more=False):
    """POST /api/avaliar: a guardada (200) ou a busca em segundo plano (202, a página acompanha pelo GET)."""
    product, current = " ".join(str(product or "").split())[:NAME], " ".join(str(current or "").split())[:NAME] or None
    if len(text.norm(product)) < 2:
        return 400, {"erro": "Mande o produto."}
    if not options.is_ai_enabled():
        return 400, {"erro": options.AI_DISABLED}
    if current and text.norm(current) == text.norm(product):
        current = None
    k = rating_key(product, current)
    if not once_more and stored_rating(product, current):
        return 200, rating_state(product, current)
    with _RATE_LOCK:
        if (RATING_NOW.get(k) or {}).get("estado") != "buscando":
            RATING_NOW[k] = {"estado": "buscando"}
            threading.Thread(target=_rates, args=(k, product, current), daemon=True).start()
    return 202, rating_state(product, current)
