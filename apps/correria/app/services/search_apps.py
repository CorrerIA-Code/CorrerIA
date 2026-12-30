"""Procurar na casa toda: um texto só, procurado em cada app ligado pelas ferramentas de leitura que ele já tem, sem IA. A tela pede um app
por vez (procura), e cada resposta vira linhas iguais: o nome, o que dizer dela e o caminho dentro do app.

Todas as palavras têm de estar na linha: o InventarIA e o MemorIA já conferem uma por uma; os outros procuram a frase inteira, então
recebem só a palavra maior, e as outras são conferidas aqui."""
import re
import unicodedata
from datetime import date, timedelta
from urllib.parse import quote

from board import apps

MINIMUM, MAX_TEXT, MAX_LINES = 2, 80, 40
ONE_YEAR = 365


def fold(t):
    """Sem acento, em minúsculas, com um espaço só."""
    t = unicodedata.normalize("NFD", str(t or "").lower())
    return " ".join("".join(c for c in t if unicodedata.category(c) != "Mn").split())


def clean(text):
    """O que a pessoa escreveu, pronto para procurar; "" com menos de duas letras."""
    t = " ".join(text.split())[:MAX_TEXT].strip() if isinstance(text, str) else ""
    return t if len(fold(t)) >= MINIMUM else ""


def _merge(*parts):
    return " · ".join(str(p) for p in parts if p)


def _brl(v):
    return f"R$ {float(v):,.2f}".replace(",", "x").replace(".", ",").replace("x", ".") if isinstance(v, (int, float)) and not isinstance(v, bool) else ""


def _day(iso, today):
    """«hoje», «amanhã», «28/12/2026»; o que não é data, ""."""
    try:
        d = date.fromisoformat(str(iso)[:10])
    except ValueError:
        return ""
    return {0: "hoje", 1: "amanhã", -1: "ontem"}.get((d - today).days) or f"{d:%d/%m/%Y}"


def _item_list(d, field):
    v = d.get(field) if isinstance(d, dict) else None
    return [x for x in v if isinstance(x, dict)] if isinstance(v, list) else []


def _one(id_, full_path):
    return f"/{full_path}/{quote(str(id_), safe='')}" if id_ else ""


def _cronologia(use, key, today):
    """Os compromissos, os remédios, as rotinas e as contas: do que se repete, só a próxima vez (ou, sem ela, a última)."""
    coming = _item_list(use("agenda", {"busca": key, "de": today.isoformat(), "ate": (today + timedelta(days=ONE_YEAR)).isoformat(), "limite": 500}), "eventos")
    past = _item_list(use("agenda", {"busca": key, "de": (today - timedelta(days=ONE_YEAR)).isoformat(), "ate": (today - timedelta(days=1)).isoformat(), "limite": 500}), "eventos")
    seen_items, out = set(), []
    for e in coming + past[::-1]:
        series = "|".join(str(e.get("id") or "").split("|")[:2])
        if series in seen_items:
            continue
        seen_items.add(series)
        owner = e.get("quem") or (e.get("de") if e.get("de") != "casa" else "")
        out.append((e, {"nome": e.get("titulo"), "caminho": _one(e.get("id"), "evento"),
                        "diz": _merge(", ".join(x for x in (_day(e.get("data"), today), e.get("inicio")) if x), e.get("modelo"), owner)}))
    return out


def _resolvia(use, key, today):
    def when(t):
        if t.get("situacao") != "pendente":
            return "feita"
        d = _day(t.get("prazo"), today)
        return "" if not d else f"atrasada desde {d}" if t.get("atrasada") else f"vence {d}" if d in ("hoje", "amanhã") else f"vence em {d}"
    return [(t, {"nome": t.get("texto"), "caminho": _one(t.get("id"), "tarefa"), "diz": _merge(t.get("lista"), when(t))})
            for t in _item_list(use("tarefas", {"busca": key, "situacao": "todas", "limite": 100}), "tarefas")]


def _memoria_app(use, key, today):
    def excerpt(f):
        t = " ".join(str(f.get("trecho") or "").split())
        return t if len(t) <= 90 else t[:89].rstrip() + "…"
    return [(f, {"nome": re.sub("^[☐☑]\\s*", "", str(f.get("titulo") or "")) or "Sem título", "caminho": _one(f.get("id"), "folha"), "diz": _merge(f.get("bloco"), excerpt(f))})
            for f in _item_list(use("buscar", {"texto": key, "limite": 60}), "folhas")]


def _inventaria(use, key, today):
    def end(i):
        d = _day(i.get("garantia_ate"), today)
        if d:
            return f"garantia {'até' if (i.get('garantia_dias') or 0) >= 0 else 'acabou'} {d if d[0].isalpha() or (i.get('garantia_dias') or 0) >= 0 else 'em ' + d}"
        d = _day(i.get("dura_ate") or i.get("validade"), today)
        return f"dura até {d}" if d and i.get("dura_ate") else f"validade {d}" if d else ""
    return [(i, {"nome": i.get("nome"), "caminho": _one(i.get("id"), "i"), "diz": _merge(i.get("comodo"), i.get("zona"), _brl(i.get("valor")), end(i))})
            for i in _item_list(use("buscar_itens", {"texto": key, "limite": 100}), "itens")]


def _gerencia(use, key, today):
    """O que se gastou e se recebeu em um ano; de um fixo ou de um parcelado, só o mais perto de hoje."""
    findings = _item_list(use("lancamentos", {"busca": key, "de": (today - timedelta(days=ONE_YEAR)).isoformat(), "ate": (today + timedelta(days=31)).isoformat(), "limite": 500}), "lancamentos")
    already = [x for x in findings if str(x.get("data") or "") <= today.isoformat()]
    seen_items, out = set(), []
    for x in already + [y for y in findings if y not in already][::-1]:
        if x.get("fixo") or x.get("parcela"):
            series = (fold(x.get("descricao")), x.get("conta"), bool(x.get("fixo")))
            if series in seen_items:
                continue
            seen_items.add(series)
        out.append((x, {"nome": x.get("descricao"), "caminho": _one(x.get("id"), "lancamento"),
                        "diz": _merge(_brl(x.get("valor")), _day(x.get("data"), today), x.get("parcela") and f"parcela {x['parcela']}", x.get("categoria"), x.get("situacao"))}))
    return out


TITLE_RE = re.compile(r"^- (\S+) \| (.+)$")


def _odisseia(use, key, today):
    """Em texto: «- t12 | Nome (2010) · filme · visto em 03/12/2026 · Ana»."""
    out = []
    for row in str(use("buscar", {"texto": key, "limite": 50})).splitlines():
        m = TITLE_RE.match(row.strip())
        if m:
            name, _, rest = m.group(2).partition(" · ")
            out.append(({"nome": name, "resto": rest}, {"nome": name, "caminho": _one(m.group(1), "titulo"), "diz": rest}))
    return out


def _economia(use, key, today):
    """A lista de compras, em texto (o quadro.LISTA_RE): o app não procura, e as palavras são conferidas aqui."""
    out = []
    for row in str(use("lista", {})).splitlines():
        m = apps.LIST_RE.match(row.strip())
        if m:
            name, b = (m.group(2) or m.group(3)).strip(), apps.CHEAP_RE.search(m.group(4))
            out.append(({"nome": name}, {"nome": name, "caminho": _one(name, "item"),
                                         "diz": _merge("Na lista de compras", m.group(1) and f"{m.group(1)} unidades", b and f"{b.group(2)} no {b.group(1).strip()}")}))
    return out


APPS = {"cronologia": _cronologia, "resolvia": _resolvia, "memoria": _memoria_app, "gerencia": _gerencia, "inventario": _inventaria, "economia": _economia,
        "odisseia": _odisseia}
ORDER = ("inventario", "gerencia", "cronologia", "resolvia", "memoria", "economia", "odisseia")  # a da tela
WORD_BY_WORD = ("inventario", "memoria")


def search(app, text, use, today=None):
    """O que um app tem com o texto: {itens: [{nome, diz, caminho}], total}. usar(ferramenta, argumentos) devolve a resposta dela, já lida
    quando é JSON."""
    text = clean(text)
    words = fold(text).split()
    if not words:
        return {"itens": [], "total": 0}
    already = app in WORD_BY_WORD
    key = text if already else max(text.split(), key=len)  # com o acento, como a pessoa escreveu

    def has(everything):
        return already or all(p in fold(" ".join(str(v) for k, v in everything.items() if k != "id")) for p in words)

    def order(x):  # o nome com uma palavra que começa assim, o nome que tem, e o resto; dentro de cada um, a ordem do app
        name = " " + fold(x["nome"])
        return 0 if all(" " + p in name for p in words) else 1 if all(p in name for p in words) else 2
    findings = sorted((row for everything, row in APPS[app](use, key, today or date.today()) if row["nome"] and has(everything)), key=order)
    return {"itens": [{"nome": str(x["nome"])[:160], "diz": x["diz"], "caminho": x["caminho"]} for x in findings[:MAX_LINES]], "total": len(findings)}
