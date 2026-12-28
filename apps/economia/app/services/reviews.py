"""Avaliar um produto."""
import os
import re
import threading
import urllib.request
from datetime import datetime, timedelta, timezone

from ai import requests, usage
from data import files as data_files
from helpers import dates, money, text
from services import options
import settings
from shared import arquivos

# ----------
# A IA com a busca na web procura as avaliações de verdade do produto exato (o nome, a marca e o tamanho): a nota e quantas
# avaliações em cada fonte (as páginas das lojas, o Mercado Livre, a Amazon e o Reclame Aqui da marca), 3 prós e 3 contras,
# os problemas que se repetem e uma linha comparando com o item de agora da lista. Toda afirmação vem com o link de onde
# saiu (sem link, sai); sem nada, «Não achei avaliações desse produto». Guardada 30 dias por produto (e pelo item de
# agora, que muda a comparação); o Avaliar de novo pergunta outra vez. Conta no Uso da IA (Avaliação).
AVALIACOES = os.path.join(settings.DATA, "avaliacoes.json")
AVALIA_DIAS = 30
AVALIA_MAX = 300  # as mais novas
AVALIANDO = {}  # chave -> {"estado": "buscando" | "erro", "msg"}
_AVALIA_TRAVA = threading.Lock()
COMPARADOS = ("melhor", "igual", "pior")
NAO_ACHEI_AVALIACAO = "Não achei avaliações desse produto."


def chave_avaliacao(produto, atual=None):
    p, a = text.norm(produto), text.norm(atual or "")
    return p + ("|" + a if a and a != p else "")


def _avaliacao_valida(d):
    try:
        em = datetime.fromisoformat(str(d.get("em") or "").replace("Z", "+00:00"))
    except ValueError:
        return False
    return datetime.now(timezone.utc) - em < timedelta(days=AVALIA_DIAS)


def avaliacao_guardada(produto, atual=None):
    with arquivos.trava(AVALIACOES):
        d = (data_files.ler_json(AVALIACOES, {}) or {}).get(chave_avaliacao(produto, atual))
    return d if isinstance(d, dict) and _avaliacao_valida(d) else None


def instrucoes_avaliar(produto, atual=None):
    comp = (f"Depois, compare com o item de agora da lista, «{atual}»: pelas avaliações, «{produto}» é melhor, igual ou pior? "
            'Em "veredito", "comparado" é "melhor", "igual" ou "pior" e "texto" diz o porquê numa linha. ' if atual else
            'Em "veredito", "comparado" fica vazio e "texto" diz numa linha se vale a pena (Vale a pena, Depende ou Não vale) e por quê. ')
    return f"""Avalie o produto «{produto}» pelas avaliações de quem comprou, como estão hoje.
Use a busca na web agora. Procure o produto exato (o mesmo nome, a mesma marca e o mesmo tamanho) nas páginas das lojas (mercados, farmácias, pet shops), no Mercado Livre e na Amazon, e a marca dele no Reclame Aqui. Use só o que encontrar nas páginas: não invente notas, números nem opiniões. Toda afirmação leva o link da página de onde veio.
Em "fontes", uma por site: o nome do site, a nota média, a nota máxima da escala ("de", 5 ou 10) e quantas avaliações tem, com o link. Em "pros" e "contras", até 3 de cada, do que mais aparece nas avaliações. Em "alertas", os problemas que se repetem em várias avaliações ou reclamações (vazamento, embalagem, validade, falsificado, mudou a fórmula), até 3.
{comp}Responda só com JSON, sem texto antes nem depois:
{{"fontes": [{{"site": "Mercado Livre", "nota": 4.7, "de": 5, "avaliacoes": 1250, "link": "https://..."}}], "pros": [{{"texto": "...", "link": "https://..."}}], "contras": [{{"texto": "...", "link": "https://..."}}], "alertas": [{{"texto": "...", "link": "https://..."}}], "veredito": {{"comparado": "", "texto": "...", "link": "https://..."}}}}
Se não achar avaliações desse produto, responda apenas {{"nada": true}}. {requests.REGRA_SEM_BUSCA}"""


def _qtd_avaliacoes(v):
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return int(v) if v >= 0 else None
    d = re.sub(r"\D", "", str(v or ""))  # "1.250 avaliações"
    return int(d) if d else None


def limpa_avaliacao(r, produto, atual=None):
    """O que a IA mandou, só com o que tem link: as fontes (a nota na escala de 5), a média pelas avaliações de cada uma,
    3 prós, 3 contras, 3 alertas e o veredito (sem link próprio, o da primeira fonte)."""
    def linhas(xs, n):
        out = []
        for x in xs if isinstance(xs, list) else []:
            t = text.texto(x.get("texto"), 220) if isinstance(x, dict) else None
            if t and text.url_ok(x.get("link")):
                out.append({"texto": t, "link": x["link"]})
        return out[:n]
    fontes = []
    for f in r.get("fontes") if isinstance(r.get("fontes"), list) else []:
        if not isinstance(f, dict) or not text.url_ok(f.get("link")):
            continue
        nota, de = money.numero(f.get("nota")), money.numero(f.get("de")) or 5
        nota = round(nota * 5 / de, 1) if nota and nota <= de else None
        n = _qtd_avaliacoes(f.get("avaliacoes"))
        if nota is None and not n:
            continue
        fontes.append({"site": text.texto(f.get("site"), 40) or urllib.parse.urlsplit(f["link"]).hostname or "", "nota": nota, "avaliacoes": n, "link": f["link"]})
    fontes = fontes[:6]
    com = [f for f in fontes if f["nota"] is not None]
    peso = sum(f["avaliacoes"] or 1 for f in com)
    out = {"produto": produto, "em": dates.agora(), "fontes": fontes,
           "media": round(sum(f["nota"] * (f["avaliacoes"] or 1) for f in com) / peso, 1) if com else None,
           "total": sum(f["avaliacoes"] or 0 for f in fontes),
           "pros": linhas(r.get("pros"), 3), "contras": linhas(r.get("contras"), 3), "alertas": linhas(r.get("alertas"), 3), "veredito": None}
    out["nada"] = not (fontes or out["pros"] or out["contras"] or out["alertas"])
    v = r.get("veredito") if isinstance(r.get("veredito"), dict) else {}
    vt, link = text.texto(v.get("texto"), 220), v.get("link") if text.url_ok(v.get("link")) else fontes[0]["link"] if fontes else None
    if vt and link and not out["nada"]:
        out["veredito"] = {"comparado": v.get("comparado") if atual and v.get("comparado") in COMPARADOS else "", "texto": vt, "link": link}
    if atual:
        out["atual"] = atual
    return out


def avaliar_agora(produto, atual=None):
    """Pergunta à IA (com a busca na web) e guarda. Erro: ErroBusca com o porquê."""
    if not options.ia_ligada():
        raise settings.ErroBusca(options.IA_DESLIGADA)
    r = requests.chamar_ai_task(usage.tarefa_ia("avaliar"), instrucoes_avaliar(produto, atual), uso="avaliar")
    if isinstance(r, dict) and r.get("erro") == "sem_busca":
        raise settings.ErroBusca(requests.sem_busca())
    if not isinstance(r, dict) or set(r) == {"resposta"}:
        raise settings.ErroBusca("A IA não respondeu do jeito esperado. Tente de novo.")
    d = limpa_avaliacao(r, produto, atual)
    with arquivos.trava(AVALIACOES):
        tudo = {k: v for k, v in (data_files.ler_json(AVALIACOES, {}) or {}).items() if isinstance(v, dict) and _avaliacao_valida(v)}
        tudo[chave_avaliacao(produto, atual)] = d
        data_files.gravar_json(AVALIACOES, dict(sorted(tudo.items(), key=lambda kv: kv[1].get("em") or "")[-AVALIA_MAX:]))
    return d


def _avalia(k, produto, atual):
    try:
        avaliar_agora(produto, atual)
        fim = None
    except settings.ErroBusca as e:
        fim = {"estado": "erro", "msg": str(e)}
    except Exception as e:  # noqa: BLE001  (a janela nunca fica girando para sempre)
        settings.log(f"avaliar {produto}: {e}")
        fim = {"estado": "erro", "msg": "A avaliação falhou. Tente de novo."}
    with _AVALIA_TRAVA:
        if fim:
            AVALIANDO[k] = fim
        else:
            AVALIANDO.pop(k, None)


def estado_avaliacao(produto, atual=None):
    """O que a janela Avaliação mostra: buscando, a guardada (pronto, com o erro da última tentativa, se houve), o erro ou novo."""
    k = chave_avaliacao(produto, atual)
    with _AVALIA_TRAVA:
        a = dict(AVALIANDO.get(k) or {})
    base = {"produto": produto, **({"atual": atual} if atual and text.norm(atual) != text.norm(produto) else {})}
    if a.get("estado") == "buscando":
        return dict(base, estado="buscando")
    g = avaliacao_guardada(produto, atual)
    if g:
        return dict(g, estado="pronto", **({"erro": a["msg"]} if a.get("msg") else {}))
    return dict(base, **a) if a else dict(base, estado="novo")


def pedir_avaliacao(produto, atual=None, de_novo=False):
    """POST /api/avaliar: a guardada (200) ou a busca em segundo plano (202, a página acompanha pelo GET)."""
    produto, atual = " ".join(str(produto or "").split())[:160], " ".join(str(atual or "").split())[:160] or None
    if len(text.norm(produto)) < 2:
        return 400, {"erro": "Mande o produto."}
    if not options.ia_ligada():
        return 400, {"erro": options.IA_DESLIGADA}
    if atual and text.norm(atual) == text.norm(produto):
        atual = None
    k = chave_avaliacao(produto, atual)
    if not de_novo and avaliacao_guardada(produto, atual):
        return 200, estado_avaliacao(produto, atual)
    with _AVALIA_TRAVA:
        if (AVALIANDO.get(k) or {}).get("estado") != "buscando":
            AVALIANDO[k] = {"estado": "buscando"}
            threading.Thread(target=_avalia, args=(k, produto, atual), daemon=True).start()
    return 202, estado_avaliacao(produto, atual)
