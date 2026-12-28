"""Comparar pelo sentido."""
from shared import central_ia
import os
import secrets
import time

from ai import sentido
from ai import usage
from data import config, files as data_files, journal
from helpers import text
from integrations import correria, keys
from matching import item_name, loose, vocabulary
from services import options
import settings
import state

# ---------- Comparar pelo sentido (os vetores do Gemini, pelo CorrerIA) ----------. O transporte fica no sentido.py (igual para os apps que
# quiserem); aqui, a escolha, o cache, o Uso da IA e a regra. Sem nada ligado (ou com erro), a comparação é a das letras, como antes. Saiu a chave
# própria do Gemini (a «chave» do Comparar pelo sentido e do Esse preço está bom?): é Pelo CorrerIA ou desligado; gemini_migrar, ao iniciar, troca a
# escolha antiga.
CENTRAL_ARQ = os.path.join(settings.SHARE_CASA, "correria", "central.json")  # «Embeddings pelo CorrerIA v1»: sem segredo
SENTIDO_ARQ = os.path.join(settings.DATA, "sentido.json")  # os vetores já pedidos (600)
SENTIDO_ACEITA = 0.86  # o sentido diz «é o item»: daqui para cima, com a folga sobre o outro item da lista
SENTIDO_MARGEM = 0.04  # a folga sobre o segundo melhor (o outro item da lista que disputa a oferta)
SENTIDO_RECUSA = 0.70  # abaixo, outro produto mesmo com as letras batendo; entre os dois, a comparação pelas letras decide
_SENTIDO = {"espera_ate": 0.0, "erro": None}
_SENTIDO_CACHE = sentido.Cache(SENTIDO_ARQ)


# a central desligada no CorrerIA (sem os embeddings ou sem o buscar no central.json): o que fazer, com o caminho da tela de
# lá (o mesmo do InventarIA); a opção CorrerIA desligada aqui: ligar aqui
LIGAR_NO_CORRERIA = "No CorrerIA, ligue Dividir com os outros apps em Configurações › Integrações › Chaves para os apps."
LIGAR_CORRERIA_AQUI = "Ligue o Usar com o CorrerIA, aqui em Integrações."
MODOS_GEMINI = ("correria", "desligado")


def _motivo_central(cfg, central):
    """Sem a central do CorrerIA para o uso: o que fazer ("" quando dá)."""
    if not (correria.correria_ligada(cfg) and os.path.exists(settings.CORRERIA_ARQ)):
        return LIGAR_CORRERIA_AQUI
    return "" if central else LIGAR_NO_CORRERIA


def erro_gemini_tela(e):
    """O erro do Gemini pelo CorrerIA (sentido.ErroSentido) na tela: o que houve e o que fazer (os textos da família); o
    detalhe vai para o registro."""
    if e.codigo == 429:
        quando = central_ia.espera_texto(e.espera) if e.espera else ""
        return f"O limite do dia no CorrerIA acabou. Tente de novo {'em ' + quando if quando else 'mais tarde'}."
    if e.codigo == 401:
        return "O CorrerIA não reconheceu o EconomIA. Desligue e ligue de novo o Usar com o CorrerIA, aqui em Integrações."
    if e.codigo in (403, 503):
        return LIGAR_NO_CORRERIA
    return "O Gemini pelo CorrerIA não respondeu. Tente de novo."


def gemini_migrar():
    """Ao iniciar: a chave própria do Gemini saiu. Quem a escolheu no Comparar pelo sentido ou no Esse preço está
    bom? passa ao Pelo CorrerIA, quando a central dele oferece o uso; senão, Desligado. A chave em /data/segredos.json é
    apagada."""
    with state._cfg_trava:
        c, mudou = config.ler_config(), []
        if c.get("sentido") == "chave":  # O Esse preço está bom? não tem mais escolha (usa a IA de pesquisar)
            c["sentido"] = "desligado" if _motivo_central(c, central_sentido()) else "correria"
            mudou.append({"tipo": "cfg", "chave": "sentido", "valor": c["sentido"]})
        if mudou:
            journal._no_diario(mudou, config.gravar_config(c)["rev"])
    seg = keys.segredos()
    if "gemini" in seg:
        seg.pop("gemini")
        keys.grava_segredos(seg)
        settings.log("Gemini: a chave própria foi apagada (1.121.0)")


def central_sentido():
    """O share/correria/central.json com os embeddings (None sem o arquivo ou sem eles)."""
    j = data_files.ler_json(CENTRAL_ARQ)
    emb = j.get("embeddings") if isinstance(j, dict) else None
    return j if isinstance(emb, dict) and str(emb.get("rota") or "").startswith("/") else None


def sentido_estado(cfg):
    """Para a tela: a escolha, o que vale agora e, sem a central do CorrerIA, o que fazer (a chave fica desligada)."""
    msg = _motivo_central(cfg, central_sentido())
    return {"escolha": cfg.get("sentido") if cfg.get("sentido") in MODOS_GEMINI else "",
            "modo": sentido_modo(cfg) or "", "correria": {"ok": not msg, "msg": msg}, "erro": _SENTIDO["erro"]}


def sentido_modo(cfg):
    """«correria» ou None (as letras). Sem escolha, o CorrerIA quando ele tem a chave e a integração está ligada. É o Para reconhecer o mesmo produto
    nas lojas e ofertas do cartão da IA (antes Para achar parecidos), e vale só com o Usar IA."""
    if (cfg or {}).get("sentido") == "desligado" or not options.ia_ligada(cfg):
        return None
    return "correria" if correria.correria_ligada(cfg) and os.path.exists(settings.CORRERIA_ARQ) and central_sentido() else None


def _sentido_pedido(ia, lote, f):
    t0 = time.time()
    try:
        r = f()
    except sentido.ErroSentido as e:
        usage.registra_uso(usage.tarefa_ia("sentido"), ia, sum(len(x) for x in lote), 0, 0, time.time() - t0, "cota" if e.codigo == 429 else "erro")
        raise
    usage.registra_uso(usage.tarefa_ia("sentido"), ia, sum(len(x) for x in lote), 0, 0, time.time() - t0, "ok")
    return r


def sentido_vetores(cfg, textos, modo=None):
    """{texto: vetor} pelo caminho escolhido, do cache e (os que faltam) pela rede; None com tudo desligado, esperando
    depois de um 429 ou com erro (quem chama compara pelas letras)."""
    modo = modo or sentido_modo(cfg)
    if not modo or time.time() < _SENTIDO["espera_ate"]:
        return None
    c = central_sentido() or {}
    modelo = str((c.get("embeddings") or {}).get("modelo") or sentido.MODELO)
    pedir = lambda lote: _sentido_pedido("Gemini pelo CorrerIA", lote, lambda: sentido.pelo_correria(lote, c, correria.correria_chave(), "economia"))  # noqa: E731
    try:
        out = sentido.vetores(textos, pedir, _SENTIDO_CACHE, modelo)
    except sentido.ErroSentido as e:
        _SENTIDO["erro"] = erro_gemini_tela(e)
        if e.espera:
            _SENTIDO["espera_ate"] = time.time() + e.espera
        settings.log(f"comparar pelo sentido: {e}")
        return None
    _SENTIDO["erro"] = None
    return out


def _sentido_de(cfg):
    """A função textos → vetores para o ofertas_do_item (None com tudo desligado: nada roda)."""
    return (lambda textos: sentido_vetores(cfg, textos)) if sentido_modo(cfg) else None


def _pelo_sentido(item, termos, bate, vetores_de, outros):
    """Os candidatos passam primeiro pelo barato: a palavra do tipo do item inteira no nome (ou as letras já batendo). O
    sentido decide quando tem certeza: SENTIDO_ACEITA ou mais, com SENTIDO_MARGEM sobre o outro item da lista mais
    parecido, é o item; abaixo de SENTIDO_RECUSA, não é. Entre os dois, ou sem os vetores, fica o das letras.
    Também nos preços das lojas (_casa_busca), nas ofertas do CorrerIA e no histórico do Esse preço está bom?."""
    tipo = loose.palavras_tipo(item) or vocabulary.palavras_busca(item)[:1]
    cand = [i for i, (t, b) in enumerate(zip(termos, bate))
            if b is True or b == "parecido" or (tipo and all(item_name.palavra_bate(w, text.norm(t).split()) for w in tipo))]
    rivais = [x for x in dict.fromkeys(outros or ()) if text.norm(x) != text.norm(item)]
    vs = vetores_de([item] + rivais + [termos[i] for i in cand]) if cand else None
    if not vs:
        return bate
    vi = vs.get(sentido.texto_limpo(item))
    vr = [vs[k] for k in (sentido.texto_limpo(x) for x in rivais) if k in vs]
    out = list(bate)  # O que o sentido não decide fica como as letras disseram (o «parecido» da busca também)
    for i in cand:
        vo = vs.get(sentido.texto_limpo(termos[i]))
        if not vi or not vo:
            continue
        s = sentido.cosseno(vi, vo)
        rival = max((sentido.cosseno(v, vo) for v in vr), default=-1.0)
        if s >= SENTIDO_ACEITA and s - rival >= SENTIDO_MARGEM:
            out[i] = True
        elif s < SENTIDO_RECUSA:
            out[i] = False
    return out


def _melhor_pelo_sentido(cfg, nome, cands):
    """O índice do candidato que o sentido escolhe com certeza (SENTIDO_ACEITA e SENTIDO_MARGEM sobre o segundo), ou None."""
    vs = sentido_vetores(cfg, [nome] + [n for _, n in cands]) if sentido_modo(cfg) else None
    vn = (vs or {}).get(sentido.texto_limpo(nome))
    if not vn:
        return None
    nota = sorted(((sentido.cosseno(vn, vs[sentido.texto_limpo(n)]), i) for i, n in cands if sentido.texto_limpo(n) in vs), reverse=True)
    if nota and nota[0][0] >= SENTIDO_ACEITA and (len(nota) == 1 or nota[0][0] - nota[1][0] >= SENTIDO_MARGEM):
        return nota[0][1]
    return None


def testar_sentido():
    """Ao ligar a chave (pelo CorrerIA): um pedido só, de um nome."""
    st = sentido_estado(config.ler_config())
    if not st["correria"]["ok"]:
        return {"ok": False, "msg": st["correria"]["msg"]}
    _SENTIDO["espera_ate"] = 0.0
    t = f"teste {secrets.token_hex(4)} leite integral 1 L"  # um texto novo: o cache não responde no lugar da rede
    vs = sentido_vetores({}, [t], modo="correria")
    if not vs:
        return {"ok": False, "msg": _SENTIDO["erro"] or "O Gemini pelo CorrerIA não respondeu. Tente de novo."}
    return {"ok": True, "msg": "Pronto para comparar."}
