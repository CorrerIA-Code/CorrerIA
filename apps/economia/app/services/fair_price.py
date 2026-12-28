"""Esse preço está bom?."""
import os
import time
import urllib.request
from datetime import datetime, timedelta

from ai import meaning, requests, usage
from data import files as data_files
from helpers import dates, money, text
from matching import size
from services import offers, options, price_history
import settings

# ---------- «Esse preço está bom?» ---------- O dono, na rodada de melhorias: o preço de uma oferta ou de um item comparado com o que o EconomIA já
# viu e com a faixa de preço no Brasil, pela web. Vão só o nome do produto e o tamanho (nada da casa, do CEP nem da cidade); a faixa de cada produto
# e tamanho fica guardada por 7 dias. A pergunta vai pela IA de pesquisar na internet (a do Home Assistant ou o Claude e o Gemini pelo CorrerIA), e
# vale com o Usar IA; o cartão e a chave do Gemini pelo CorrerIA saíram (o busca_web.py, o «buscar» do CorrerIA, também).
PRECO_BOM_ARQ = os.path.join(settings.DATA, "preco_bom.json")  # {chave: {em, min, max, tipico, resumo, fontes, modelo}} (600)
PRECO_BOM_DIAS = 7
PRECO_BOM_MAX = 300  # as faixas mais novas que ficam guardadas
PRECO_BOM_HIST_DIAS = 180  # os preços daqui que contam
PRECO_BOM_HIST_MIN = 3  # dias com preço para o histórico daqui decidir (antes da web)
PRECO_BOM_BARATO = 0.92  # até 92% da referência: bom
PRECO_BOM_CARO = 1.08  # de 108% para cima: caro; no meio, normal
PRECO_BOM_DESLIGADO = "Ligue o Usar IA em Mais › Configurações › Integrações."
PRECO_BOM_NOMES = {"bom": "Bom", "normal": "Normal", "caro": "Caro"}
_PRECO_BOM = {"espera_ate": 0.0, "erro": None}


def preco_bom_modo(cfg):
    """«ia» com o Usar IA ligado (a IA de pesquisar na internet), senão None."""
    return "ia" if options.ia_ligada(cfg) else None


def preco_bom_estado(cfg):
    """Para a tela: se o botão aparece (modo) e o último erro."""
    return {"modo": preco_bom_modo(cfg) or "", "erro": _PRECO_BOM["erro"]}


def _tam_do_produto(produto, tam=None):
    t = " ".join(str(tam or "").split())[:30]
    if t:
        return t
    tn = size.tamanho_nome(produto)
    return offers.tam_txt(tn) if tn else ""


def _hist_do_produto(produto, vet=None):
    """Os preços que o EconomIA viu deste produto (o menor do dia de cada item da lista que é ele, pela regra das ofertas,
    com o sentido quando ligado: vet), dos últimos PRECO_BOM_HIST_DIAS dias."""
    hist = data_files.ler_json(price_history.PRECOS_DIA, {}) or {}
    if not isinstance(hist, dict):
        return []
    desde = (datetime.strptime(dates.hoje_br(), "%Y-%m-%d") - timedelta(days=PRECO_BOM_HIST_DIAS)).date().isoformat()
    o, out = {"produto": produto}, []
    for k, h in hist.items():
        if not isinstance(h, dict) or not isinstance(h.get("dias"), dict) or not offers.ofertas_do_item(str(h.get("nome") or k), [o], vet)[0]:
            continue
        out += [float(v[0]) for d, v in h["dias"].items() if str(d) >= desde and isinstance(v, list) and v and money.numero(v[0])]
    return out


def faixa_web(cfg, produto, tam):
    """{em, min, max, tipico, resumo, fontes, modelo}: o preço do produto e do tamanho no Brasil, pela busca do Google;
    guardada por PRECO_BOM_DIAS. None com tudo desligado, esperando depois de um 429 ou sem resposta que sirva."""
    k = text.norm(produto) + "|" + text.norm(tam)
    d = data_files.ler_json(PRECO_BOM_ARQ, {}) or {}
    d = d if isinstance(d, dict) else {}
    x = d.get(k)
    if isinstance(x, dict) and dates.data_ok(str(x.get("em") or "")) and \
            (datetime.strptime(dates.hoje_br(), "%Y-%m-%d") - datetime.strptime(x["em"], "%Y-%m-%d")).days < PRECO_BOM_DIAS:
        return x
    modo = preco_bom_modo(cfg)
    if not modo or time.time() < _PRECO_BOM["espera_ate"]:
        return None
    instrucoes = (f"Qual é o preço de «{produto}»" + (f", na embalagem de {tam}," if tam else "") + " no Brasil hoje, nas lojas, "
                  "mercados e farmácias online? Use a busca na web. Só preços do Brasil, em reais, deste produto e deste tamanho: deixe "
                  "de fora kits, outros tamanhos, usados e o frete. A faixa é a do país, sem cidade.\n"
                  'Responda somente com um objeto JSON, sem texto antes ou depois: {"min": número, "max": número, "tipico": número, '
                  '"resumo": "uma frase curta", "fontes": [{"titulo": "nome do site", "url": "endereço da página"}]}, em reais e para '
                  "essa embalagem, com até 4 fontes. " + requests.REGRA_SEM_BUSCA)
    try:
        dd = requests.chamar_ai_task(usage.tarefa_ia("preco_bom"), instrucoes, uso="busca")
    except settings.ErroBusca as e:  # o que houve e o que fazer (a cota, a IA que saiu, o formato); depois de um 429, 10 minutos sem pedir
        _PRECO_BOM["erro"] = str(e)
        if isinstance(e, settings.ErroCota):
            _PRECO_BOM["espera_ate"] = time.time() + 600
        settings.log(f"esse preço está bom: {e}")
        return None
    dd = dd if isinstance(dd, dict) else {}
    if dd.get("erro") == "sem_busca":
        _PRECO_BOM["erro"] = requests.sem_busca()
        return None
    mn, mx, tp = money.numero(dd.get("min")), money.numero(dd.get("max")), money.numero(dd.get("tipico"))
    if mn and mx and mn > mx:
        mn, mx = mx, mn
    tp = tp or (round((mn + mx) / 2, 2) if mn and mx else None)
    if not tp:
        _PRECO_BOM["erro"] = "A busca não achou o preço desse produto."
        return None
    fontes, vistas = [], set()  # as páginas que serviram, sem repetir, até 4
    for f in dd.get("fontes") if isinstance(dd.get("fontes"), list) else []:
        if isinstance(f, dict) and text.url_ok(f.get("url")) and f["url"] not in vistas and len(fontes) < 4:
            vistas.add(f["url"])
            fontes.append({"titulo": text.texto(f.get("titulo"), 80) or urllib.parse.urlsplit(f["url"]).netloc, "url": f["url"]})
    x = {"em": dates.hoje_br(), "min": mn, "max": mx, "tipico": tp, "resumo": text.texto(dd.get("resumo"), 200), "fontes": fontes}
    d.pop(k, None)
    d[k] = x
    for velho in list(d)[:-PRECO_BOM_MAX]:
        del d[velho]
    data_files.gravar_json(PRECO_BOM_ARQ, d, modo=0o600)
    _PRECO_BOM["erro"] = None
    return x


def preco_bom(cfg, produto, preco, tam=None):
    """O preço está bom? Primeiro o que o EconomIA já viu (com PRECO_BOM_HIST_MIN dias ou mais), depois a faixa da web.
    → {"ok": True, "veredito": bom|normal|caro, "texto": uma linha, "fontes", "web", "hist"} ou {"ok": False, "msg"}."""
    produto, preco = " ".join(str(produto or "").split())[:120], money.numero(preco)
    if not produto or not preco:
        return {"ok": False, "msg": "Falta o produto ou o preço."}
    if not preco_bom_modo(cfg):
        return {"ok": False, "msg": PRECO_BOM_DESLIGADO}
    tam = _tam_do_produto(produto, tam)
    hs = _hist_do_produto(produto, meaning._sentido_de(cfg))
    hist = {"media": money._mediana(hs), "dias": len(hs), "menor": min(hs)} if len(hs) >= PRECO_BOM_HIST_MIN else None
    web = faixa_web(cfg, produto, tam)
    ref = (hist or {}).get("media") or (web or {}).get("tipico")
    if not ref:
        return {"ok": False, "msg": _PRECO_BOM["erro"] or "O EconomIA não viu esse produto antes, e a busca não respondeu. Tente de novo."}
    r = preco / ref
    v = "bom" if r <= PRECO_BOM_BARATO else "caro" if r >= PRECO_BOM_CARO else "normal"
    onde = {"bom": "abaixo", "normal": "perto", "caro": "acima"}[v]
    faixa = ""
    if web:
        faixa = (f"de {money.br_preco(web['min'])} a {money.br_preco(web['max'])}, em geral {money.br_preco(web['tipico'])}" if web.get("min") and web.get("max")
                 else f"em geral {money.br_preco(web['tipico'])}")
    if hist:
        t = f"{money.br_preco(preco)}: {onde} do que o EconomIA viu ({money.br_preco(hist['media'])}, a mediana de {hist['dias']} dias)" + (f"; na web, {faixa}" if web else "") + "."
    else:
        t = f"{money.br_preco(preco)}: {onde} do comum na web ({faixa})."
    return {"ok": True, "veredito": v, "texto": t, "fontes": (web or {}).get("fontes") or [], "web": web, "hist": hist,
            "produto": produto, "tamanho": tam}
