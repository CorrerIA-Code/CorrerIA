"""Comparar pelo sentido."""
from shared import central_ai, model_lifecycle
import os
import secrets
import time

from ai import embeddings
from ai import usage
from data import config, files as data_files, journal
from helpers import text_economia as text
from integrations import correria_economia as correria, keys
from matching import item_name, loose, vocabulary
from services import options
import settings
import state

# Comparar pelo sentido (os vetores do Gemini, pelo CorrerIA). O transporte fica no embeddings.py; aqui, a escolha, o cache, o Uso da IA e a
# regra. Sem nada ligado (ou com erro), a comparação é a das letras.
CENTRAL_ARQ = os.path.join(settings.SHARE_CASA, "correria", "central.json")  # «Embeddings pelo CorrerIA v1»: sem segredo
SENTIDO_ARQ = os.path.join(settings.DATA, "sentido.json")  # os vetores já pedidos (600)
# As medidas são de cada modelo e vêm da tabela (shared/tables/ai-models.json): aceita, daqui para cima o sentido diz «é o item», com a margem sobre o outro item da
# lista que disputa a oferta; recusa, abaixo é outro produto mesmo com as letras batendo; entre os dois, as letras decidem
NOT_MEASURED = "O Google trocou o modelo que compara os nomes. Até chegar a tabela do novo, a comparação é pelas letras."
_SENTIDO = {"espera_ate": 0.0, "erro": None, "medidas": None}
_SENTIDO_CACHE = embeddings.Cache(SENTIDO_ARQ)


# a central desligada no CorrerIA (sem os embeddings ou sem o buscar no central.json): o que fazer, com o caminho da tela de
# lá (o mesmo do InventarIA); a opção CorrerIA desligada aqui: ligar aqui
LIGAR_NO_CORRERIA = "No CorrerIA, ligue Dividir com os outros módulos em Configurações › Integrações › Chaves para os módulos."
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
        quando = central_ai.espera_texto(e.espera) if e.espera else ""
        return f"O limite do dia no CorrerIA acabou. Tente de novo {'em ' + quando if quando else 'mais tarde'}."
    if e.codigo == 401:
        return "O CorrerIA não reconheceu o EconomIA. Desligue e ligue de novo o Usar com o CorrerIA, aqui em Integrações."
    if e.codigo in (403, 503):
        return LIGAR_NO_CORRERIA
    return "O Gemini pelo CorrerIA não respondeu. Tente de novo."


def gemini_migrar():
    """Ao iniciar: quem escolheu a antiga chave própria do Gemini passa ao Pelo CorrerIA, quando a central dele oferece o uso; senão,
    Desligado. A chave em /data/segredos.json é apagada."""
    with state.cfg_trava:
        c, mudou = config.ler_config(), []
        if c.get("sentido") == "chave":  # o Esse preço está bom? não tem escolha: usa a IA de pesquisar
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


def measures():
    """{aceita, recusa, margem} do modelo que respondeu por último; sem nenhum, as do modelo de hoje na tabela."""
    return _SENTIDO["medidas"] or model_lifecycle.measures(model_lifecycle.model_for("gemini", "sentido")) or {"aceita": 1.1, "recusa": -1.1, "margem": 1}


def _sentido_pedido(ia, lote, f):
    t0 = time.time()
    try:
        r = f()
    except embeddings.ErroSentido as e:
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
    modelo = str((c.get("embeddings") or {}).get("modelo") or "")
    used = {"modelo": modelo}

    def pedir(lote):
        used["modelo"], vs = _sentido_pedido("Gemini pelo CorrerIA", lote, lambda: embeddings.pelo_correria(lote, c, correria.correria_chave(), "economia"))
        return used["modelo"], vs
    if modelo and not model_lifecycle.measures(modelo):
        _SENTIDO["erro"] = NOT_MEASURED
        return None
    try:
        out = embeddings.vetores(textos, pedir, _SENTIDO_CACHE, modelo)
    except embeddings.ErroSentido as e:
        _SENTIDO["erro"] = erro_gemini_tela(e)
        if e.espera:
            _SENTIDO["espera_ate"] = time.time() + e.espera
        settings.log(f"comparar pelo sentido: {e}")
        return None
    _SENTIDO["medidas"] = model_lifecycle.measures(used["modelo"])
    _SENTIDO["erro"] = None if _SENTIDO["medidas"] else NOT_MEASURED
    return out if _SENTIDO["medidas"] else None


def _sentido_de(cfg):
    """A função textos → vetores para o ofertas_do_item (None com tudo desligado: nada roda)."""
    return (lambda textos: sentido_vetores(cfg, textos)) if sentido_modo(cfg) else None


def _pelo_sentido(item, termos, bate, vetores_de, outros):
    """Os candidatos passam primeiro pelo barato: a palavra do tipo do item inteira no nome (ou as letras já batendo). O sentido decide
    quando tem certeza: a medida aceita ou mais, com a margem sobre o outro item da lista mais parecido, é o item; abaixo da
    recusa, não é. Entre os dois, ou sem os vetores, fica o das letras."""
    tipo = loose.palavras_tipo(item) or vocabulary.palavras_busca(item)[:1]
    cand = [i for i, (t, b) in enumerate(zip(termos, bate))
            if b is True or b == "parecido" or (tipo and all(item_name.palavra_bate(w, text.norm(t).split()) for w in tipo))]
    rivais = [x for x in dict.fromkeys(outros or ()) if text.norm(x) != text.norm(item)]
    vs = vetores_de([item] + rivais + [termos[i] for i in cand]) if cand else None
    if not vs:
        return bate
    vi = vs.get(embeddings.texto_limpo(item))
    vr = [vs[k] for k in (embeddings.texto_limpo(x) for x in rivais) if k in vs]
    limit = measures()
    out = list(bate)  # O que o sentido não decide fica como as letras disseram (o «parecido» da busca também)
    for i in cand:
        vo = vs.get(embeddings.texto_limpo(termos[i]))
        if not vi or not vo:
            continue
        s = embeddings.cosseno(vi, vo)
        rival = max((embeddings.cosseno(v, vo) for v in vr), default=-1.0)
        if s >= limit["aceita"] and s - rival >= limit["margem"]:
            out[i] = True
        elif s < limit["recusa"]:
            out[i] = False
    return out


def _melhor_pelo_sentido(cfg, nome, cands):
    """O índice do candidato que o sentido escolhe com certeza (a medida aceita e a margem sobre o segundo), ou None."""
    vs = sentido_vetores(cfg, [nome] + [n for _, n in cands]) if sentido_modo(cfg) else None
    vn = (vs or {}).get(embeddings.texto_limpo(nome))
    if not vn:
        return None
    nota = sorted(((embeddings.cosseno(vn, vs[embeddings.texto_limpo(n)]), i) for i, n in cands if embeddings.texto_limpo(n) in vs), reverse=True)
    limit = measures()
    if nota and nota[0][0] >= limit["aceita"] and (len(nota) == 1 or nota[0][0] - nota[1][0] >= limit["margem"]):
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
