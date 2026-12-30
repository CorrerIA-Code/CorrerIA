"""Os streamings que a casa assina. O GerencIA diz os nomes das assinaturas de agora (a rota /api/integracao/assinaturas: só os nomes, nunca
valor, data, cartão ou quem paga), e daqui sai qual streaming é cada uma. O que a pessoa marca ou desmarca nas Opções manda sobre o que
veio de lá: os ajustes guardam a decisão dela (`servicos`) e, à parte, a última leitura (`servicos_gerencia`), e uma assinatura nova
entra marcada sozinha."""
import http.client
import json
import os
import re
import unicodedata
import urllib.request

# o que sobra do nome depois delas: «Max anual» e «Plano Max» são a HBO Max; «Claude Max» não é
GENERICS = {"a", "anual", "anuncios", "assinatura", "basico", "casa", "com", "da", "de", "do", "familia", "mensal", "o", "padrao", "plano", "platinum",
             "premium", "sem", "standard", "streaming", "tv", "ultimate"}
TABLE = "streamings"
MAX_SERVICES, MAX_KNOWN, FEWEST_KNOWN = 60, 24, 5
WORD, LEAVING_ID = re.compile(r"[a-z0-9]+(?: [a-z0-9]+)*\*?"), re.compile(r"[a-z0-9]{2,30}")


def words(n):
    """Minúsculas, sem acento, só letras e números; o + vira plus («Disney+» e «Disney Plus» ficam iguais)."""
    s = unicodedata.normalize("NFKD", str(n or "").lower().replace("+", " plus "))
    return " ".join(re.sub(r"[^a-z0-9]+", " ", "".join(c for c in s if not unicodedata.combining(c))).split())


def _is_name(v):
    return isinstance(v, str) and 2 <= len(v) <= 40 and v == v.strip() and v.isprintable() and "<" not in v


def check_table(data):
    """Confere a tabela ({"servicos": [{nome, palavras, exatas?, saida?}], "iguais": {o outro nome: o nome}, "lojas"?: [os de iguais que também alugam]}); levanta ValueError."""
    rows, same = (data.get("servicos"), data.get("iguais")) if isinstance(data, dict) else (None, None)
    if not isinstance(rows, list) or not FEWEST_KNOWN <= len(rows) <= MAX_KNOWN or not all(isinstance(r, dict) and _is_name(r.get("nome")) for r in rows) or len({r["nome"] for r in rows}) != len(rows):
        raise ValueError("os streamings")
    for r in rows:
        words, exact = r.get("palavras"), r.get("exatas", [])
        if not words or not all(isinstance(x, list) and len(x) <= 12 and all(isinstance(w, str) and 3 <= len(w) <= 40 and WORD.fullmatch(w) for w in x) for x in (words, exact)):
            raise ValueError(f"as palavras de {r['nome']}")
        if not isinstance(r.get("saida", "ok"), str) or not LEAVING_ID.fullmatch(r.get("saida", "ok")):
            raise ValueError(f"a saída de {r['nome']}")
    if not isinstance(same, dict) or not all(isinstance(k, str) and WORD.fullmatch(k) and v in {r["nome"] for r in rows} for k, v in same.items()):
        raise ValueError("os nomes iguais")
    if not isinstance(data.get("lojas", []), list) or not all(isinstance(w, str) and w in same for w in data.get("lojas", [])):
        raise ValueError("as lojas")


def _bundled():
    with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tables", f"{TABLE}.json"), encoding="utf-8") as f:
        return json.load(f)["data"]


_now = {"source": []}  # source: os que o TMDB tem no Brasil (services/streaming_list.py)


def use_table(data):
    """Passa a valer esta tabela: a de app/tables ou a mais nova que o data/tables.py baixou."""
    _now.update(names=[r["nome"] for r in data["servicos"]], same=data["iguais"], rents=frozenset(data.get("lojas", ())), alone={w: r["nome"] for r in data["servicos"] for w in r.get("exatas", ())},
                leaving={r["nome"]: r["saida"] for r in data["servicos"] if r.get("saida")},
                patterns=[(r["nome"], re.compile("|".join(rf"\b{re.escape(w.rstrip('*'))}" + ("" if w.endswith("*") else r"\b") for w in r["palavras"]))) for r in data["servicos"]])


use_table(_bundled())


def use_source(names):
    """Os que o TMDB tem no Brasil. Com poucos dos conhecidos, a lista veio pela metade, e vale a tabela."""
    names = list(dict.fromkeys(names))
    _now["source"] = names if len(set(names) & set(_now["names"])) >= FEWEST_KNOWN else []


def known():
    """Os streamings do Brasil que a tela oferece: os da tabela que o TMDB ainda tem e, depois, os que só ele conhece. Sem a lista dele, os da tabela."""
    source = _now["source"]
    return ([n for n in _now["names"] if n in source] + [n for n in source if n not in _now["names"]])[:MAX_KNOWN] if source else list(_now["names"])


def table_names():
    return _now["names"]


def leaving_ids():
    """{o nome daqui: o nome no Movie of the Night}"""
    return _now["leaving"]


def service_name(n):
    return _now["same"].get(words(n), n)


def platform_name(n):
    """O mesmo, fora das assinaturas: um nome que também é de uma loja que aluga («Apple TV») fica como veio."""
    return n if words(n) in _now["rents"] else service_name(n)


def recognize(name):
    """O nome daqui de um serviço que o TMDB chama de outro jeito («Amazon Prime Video» é o Prime Video); vazio no que a tabela não tem."""
    word_list = words(name)
    return _now["same"].get(word_list) or _now["alone"].get(word_list) or next((n for n, pattern in _now["patterns"] if pattern.search(word_list)), "")


def from_subscriptions(names, other_items=()):
    """Os serviços que essas assinaturas pagam: os conhecidos, pelo que os denuncia, e os outros (os dos títulos da casa), pelo nome
    inteiro. «Combo Disney+ e HBO Max» são dois."""
    did_find = []
    for n in names:
        p = words(n)
        did_find += [s for s, pattern in _now["patterns"] if pattern.search(p)]
        rest = " ".join(x for x in p.split() if x not in GENERICS)
        if rest in _now["alone"]:
            did_find.append(_now["alone"][rest])
        did_find += [s for s in other_items if len(words(s)) > 3 and f" {words(s)} " in f" {p} "]
    did_find = set(did_find)
    return [s for s in dict.fromkeys(known() + _now["names"] + sorted(other_items)) if s in did_find]


def clear_decisions(v):
    """{serviço: true (a pessoa marcou) ou false (desmarcou)}, só o que ela tocou."""
    out = {}
    for n, on in (v.items() if isinstance(v, dict) else ()):
        n = service_name(" ".join(str(n).split())[:60])
        if n and isinstance(on, bool):
            out[n] = on
    return dict(list(out.items())[:MAX_SERVICES])


def clean_names(v):
    names = [service_name(" ".join(x.split())[:60]) for x in (v if isinstance(v, list) else []) if isinstance(x, str) and x.strip()]
    return list(dict.fromkeys(names))[:MAX_SERVICES]


def of_home(settings):
    """Os marcados: o que a pessoa decidiu e, no que ela não tocou, o que o GerencIA diz."""
    decided, gerencia = settings.get("servicos") or {}, settings.get("servicos_gerencia") or []
    return [n for n in dict.fromkeys(known() + list(gerencia) + list(decided)) if decided.get(n, n in gerencia)]


def all_items(settings, title_list):
    """Os botões das Opções: os conhecidos do Brasil e, em ordem alfabética, os outros dos títulos da casa, do GerencIA e das decisões."""
    other_items = {n for t in title_list for k in ("assinatura", "gratis") for n in (t.get("onde") or {}).get(k) or []}
    other_items |= set(settings.get("servicos_gerencia") or []) | {n for n, on in (settings.get("servicos") or {}).items() if on}
    first = known()
    return (first + sorted(other_items - set(first), key=words))[:MAX_SERVICES]


def connection(file):
    """O integracao.json do GerencIA, ou None: sem ele, sem a chave ou de uma versão que não diz as assinaturas (antes)."""
    try:
        with open(file, encoding="utf-8") as f:
            c = json.load(f)
    except (OSError, ValueError):
        return None
    correct = isinstance(c, dict) and c.get("chave") and str(c.get("assinaturas") or "").startswith("/api/integracao/") and (c.get("url") or c.get("ip_url"))
    return c if correct else None


def read_subscriptions(c, timeout=10):
    """Os nomes das assinaturas de agora no GerencIA. Fechado, desligado ou com outra resposta, o erro (quem chama fica com a última)."""
    error = OSError("sem endereço")
    for base in [x for x in (c.get("url"), c.get("ip_url")) if x]:
        req = urllib.request.Request(str(base).rstrip("/") + str(c["assinaturas"]), headers={"Authorization": f"Bearer {c['chave']}", "X-App": "OdisseIA"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                d = json.loads(r.read(1_000_000))
            names = d.get("assinaturas") if isinstance(d, dict) else None
            if not isinstance(names, list):
                raise ValueError("resposta sem as assinaturas")
            return [n for n in names if isinstance(n, str)]
        except (OSError, ValueError, http.client.HTTPException) as e:  # tenta o outro endereço
            error = e
    raise error
