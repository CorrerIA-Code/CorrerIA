"""Procurar na casa toda. Um texto só, procurado em cada app ligado pelas ferramentas de leitura que ele já tem, sem IA.

A tela pede um app por vez (procura), e cada resposta vira linhas iguais: o nome, o que dizer dela e o caminho dentro do app, para o toque abrir no
lugar certo. Todas as palavras têm de estar na linha: o InventarIA e o MemorIA já conferem uma por uma; os outros procuram a frase inteira, então
recebem só a palavra maior, e as outras são conferidas aqui."""
import re
import unicodedata
from datetime import date, timedelta
from urllib.parse import quote

from board import apps

MINIMO, MAX_TEXTO, MAX_LINHAS = 2, 80, 40
UM_ANO = 365


def dobra(t):
    """Sem acento, em minúsculas, com um espaço só."""
    t = unicodedata.normalize("NFD", str(t or "").lower())
    return " ".join("".join(c for c in t if unicodedata.category(c) != "Mn").split())


def limpa(texto):
    """O que a pessoa escreveu, pronto para procurar; "" com menos de duas letras."""
    t = " ".join(texto.split())[:MAX_TEXTO].strip() if isinstance(texto, str) else ""
    return t if len(dobra(t)) >= MINIMO else ""


def _junta(*partes):
    return " · ".join(str(p) for p in partes if p)


def _reais(v):
    return f"R$ {float(v):,.2f}".replace(",", "x").replace(".", ",").replace("x", ".") if isinstance(v, (int, float)) and not isinstance(v, bool) else ""


def _dia(iso, hoje):
    """«hoje», «amanhã», «28/12/2026»; o que não é data, ""."""
    try:
        d = date.fromisoformat(str(iso)[:10])
    except ValueError:
        return ""
    return {0: "hoje", 1: "amanhã", -1: "ontem"}.get((d - hoje).days) or f"{d:%d/%m/%Y}"


def _lista(d, campo):
    v = d.get(campo) if isinstance(d, dict) else None
    return [x for x in v if isinstance(x, dict)] if isinstance(v, list) else []


def _um(id_, caminho):
    return f"/{caminho}/{quote(str(id_), safe='')}" if id_ else ""


def _cronologia(usar, chave, hoje):
    """Os compromissos, os remédios, as rotinas e as contas: do que se repete, só a próxima vez (ou, sem ela, a última)."""
    vindo = _lista(usar("agenda", {"busca": chave, "de": hoje.isoformat(), "ate": (hoje + timedelta(days=UM_ANO)).isoformat(), "limite": 500}), "eventos")
    ido = _lista(usar("agenda", {"busca": chave, "de": (hoje - timedelta(days=UM_ANO)).isoformat(), "ate": (hoje - timedelta(days=1)).isoformat(), "limite": 500}), "eventos")
    vistos, out = set(), []
    for e in vindo + ido[::-1]:
        serie = "|".join(str(e.get("id") or "").split("|")[:2])
        if serie in vistos:
            continue
        vistos.add(serie)
        dono = e.get("quem") or (e.get("de") if e.get("de") != "casa" else "")
        out.append((e, {"nome": e.get("titulo"), "caminho": _um(e.get("id"), "evento"),
                        "diz": _junta(", ".join(x for x in (_dia(e.get("data"), hoje), e.get("inicio")) if x), e.get("modelo"), dono)}))
    return out


def _resolvia(usar, chave, hoje):
    def quando(t):
        if t.get("situacao") != "pendente":
            return "feita"
        d = _dia(t.get("prazo"), hoje)
        return "" if not d else f"atrasada desde {d}" if t.get("atrasada") else f"vence {d}" if d in ("hoje", "amanhã") else f"vence em {d}"
    return [(t, {"nome": t.get("texto"), "caminho": _um(t.get("id"), "tarefa"), "diz": _junta(t.get("lista"), quando(t))})
            for t in _lista(usar("tarefas", {"busca": chave, "situacao": "todas", "limite": 100}), "tarefas")]


def _memoria(usar, chave, hoje):
    def trecho(f):
        t = " ".join(str(f.get("trecho") or "").split())
        return t if len(t) <= 90 else t[:89].rstrip() + "…"
    return [(f, {"nome": re.sub("^[☐☑]\\s*", "", str(f.get("titulo") or "")) or "Sem título", "caminho": _um(f.get("id"), "folha"), "diz": _junta(f.get("bloco"), trecho(f))})
            for f in _lista(usar("buscar", {"texto": chave, "limite": 60}), "folhas")]


def _inventario(usar, chave, hoje):
    def fim(i):
        d = _dia(i.get("garantia_ate"), hoje)
        if d:
            return f"garantia {'até' if (i.get('garantia_dias') or 0) >= 0 else 'acabou'} {d if d[0].isalpha() or (i.get('garantia_dias') or 0) >= 0 else 'em ' + d}"
        d = _dia(i.get("dura_ate") or i.get("validade"), hoje)
        return f"dura até {d}" if d and i.get("dura_ate") else f"validade {d}" if d else ""
    return [(i, {"nome": i.get("nome"), "caminho": _um(i.get("id"), "i"), "diz": _junta(i.get("comodo"), i.get("zona"), _reais(i.get("valor")), fim(i))})
            for i in _lista(usar("buscar_itens", {"texto": chave, "limite": 100}), "itens")]


def _gerencia(usar, chave, hoje):
    """O que se gastou e se recebeu em um ano; de um fixo ou de um parcelado, só o mais perto de hoje."""
    achados = _lista(usar("lancamentos", {"busca": chave, "de": (hoje - timedelta(days=UM_ANO)).isoformat(), "ate": (hoje + timedelta(days=31)).isoformat(), "limite": 500}), "lancamentos")
    ja = [x for x in achados if str(x.get("data") or "") <= hoje.isoformat()]
    vistos, out = set(), []
    for x in ja + [y for y in achados if y not in ja][::-1]:
        if x.get("fixo") or x.get("parcela"):
            serie = (dobra(x.get("descricao")), x.get("conta"), bool(x.get("fixo")))
            if serie in vistos:
                continue
            vistos.add(serie)
        out.append((x, {"nome": x.get("descricao"), "caminho": _um(x.get("id"), "lancamento"),
                        "diz": _junta(_reais(x.get("valor")), _dia(x.get("data"), hoje), x.get("parcela") and f"parcela {x['parcela']}", x.get("categoria"), x.get("situacao"))}))
    return out


TITULO_RE = re.compile(r"^- (\S+) \| (.+)$")


def _odisseia(usar, chave, hoje):
    """Em texto: «- t12 | Nome (2010) · filme · visto em 03/12/2026 · Ana»."""
    out = []
    for linha in str(usar("buscar", {"texto": chave, "limite": 50})).splitlines():
        m = TITULO_RE.match(linha.strip())
        if m:
            nome, _, resto = m.group(2).partition(" · ")
            out.append(({"nome": nome, "resto": resto}, {"nome": nome, "caminho": _um(m.group(1), "titulo"), "diz": resto}))
    return out


def _economia(usar, chave, hoje):
    """A lista de compras, em texto (o quadro.LISTA_RE): o app não procura, e as palavras são conferidas aqui."""
    out = []
    for linha in str(usar("lista", {})).splitlines():
        m = apps.LISTA_RE.match(linha.strip())
        if m:
            nome, b = (m.group(2) or m.group(3)).strip(), apps.BARATO_RE.search(m.group(4))
            out.append(({"nome": nome}, {"nome": nome, "caminho": _um(nome, "item"),
                                         "diz": _junta("Na lista de compras", m.group(1) and f"{m.group(1)} unidades", b and f"{b.group(2)} no {b.group(1).strip()}")}))
    return out


APPS = {"cronologia": _cronologia, "resolvia": _resolvia, "memoria": _memoria, "gerencia": _gerencia, "inventario": _inventario, "economia": _economia,
        "odisseia": _odisseia}
ORDEM = ("inventario", "gerencia", "cronologia", "resolvia", "memoria", "economia", "odisseia")  # a da tela
PALAVRA_POR_PALAVRA = ("inventario", "memoria")


def procura(app, texto, usar, hoje=None):
    """O que um app tem com o texto: {itens: [{nome, diz, caminho}], total}. usar(ferramenta, argumentos) devolve a resposta dela, já lida
    quando é JSON."""
    texto = limpa(texto)
    palavras = dobra(texto).split()
    if not palavras:
        return {"itens": [], "total": 0}
    ja = app in PALAVRA_POR_PALAVRA
    chave = texto if ja else max(texto.split(), key=len)  # com o acento, como a pessoa escreveu

    def tem(tudo):
        return ja or all(p in dobra(" ".join(str(v) for k, v in tudo.items() if k != "id")) for p in palavras)

    def ordem(x):  # o nome com uma palavra que começa assim, o nome que tem, e o resto; dentro de cada um, a ordem do app
        nome = " " + dobra(x["nome"])
        return 0 if all(" " + p in nome for p in palavras) else 1 if all(p in nome for p in palavras) else 2
    achados = sorted((linha for tudo, linha in APPS[app](usar, chave, hoje or date.today()) if linha["nome"] and tem(tudo)), key=ordem)
    return {"itens": [{"nome": str(x["nome"])[:160], "diz": x["diz"], "caminho": x["caminho"]} for x in achados[:MAX_LINHAS]], "total": len(achados)}
