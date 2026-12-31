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
HUB_FILE = os.path.join(settings.SHARE_HOME, "correria", "central.json")  # «Embeddings pelo CorrerIA v1»: sem segredo
SEMANTIC_PATH = os.path.join(settings.DATA, "sentido.json")  # os vetores já pedidos (600)
# As medidas são de cada modelo e vêm da tabela (shared/tables/ai-models.json): aceita, daqui para cima o sentido diz «é o item», com a margem sobre o outro item da
# lista que disputa a oferta; recusa, abaixo é outro produto mesmo com as letras batendo; entre os dois, as letras decidem
NOT_MEASURED = "O Google trocou o modelo que compara os nomes. Até chegar a tabela do novo, a comparação é pelas letras."
_SEMANTIC = {"espera_ate": 0.0, "erro": None, "medidas": None}
_SEMANTIC_CACHE = embeddings.Cache(SEMANTIC_PATH)


# a central desligada no CorrerIA (sem os embeddings ou sem o buscar no central.json): o que fazer, com o caminho da tela de
# lá (o mesmo do InventarIA); a opção CorrerIA desligada aqui: ligar aqui
ENABLE_IN_CORRERIA = "No CorrerIA, ligue Dividir com os outros módulos em Configurações › Integrações › Chaves para os módulos."
ENABLE_CORRERIA_HERE = "Ligue o Usar com o CorrerIA, aqui em Integrações."
GEMINI_MODES = ("correria", "desligado")


def _hub_reason(cfg, central):
    """Sem a central do CorrerIA para o uso: o que fazer ("" quando dá)."""
    if not (correria.correria_is_enabled(cfg) and os.path.exists(settings.CORRERIA_FILE)):
        return ENABLE_CORRERIA_HERE
    return "" if central else ENABLE_IN_CORRERIA


def screen_gemini_error(e):
    """O erro do Gemini pelo CorrerIA (sentido.ErroSentido) na tela: o que houve e o que fazer (os textos da família); o
    detalhe vai para o registro."""
    if e.code == 429:
        when = central_ai.wait_text(e.waits) if e.waits else ""
        return f"O limite do dia no CorrerIA acabou. Tente de novo {'em ' + when if when else 'mais tarde'}."
    if e.code == 401:
        return "O CorrerIA não reconheceu o EconomIA. Desligue e ligue de novo o Usar com o CorrerIA, aqui em Integrações."
    if e.code in (403, 503):
        return ENABLE_IN_CORRERIA
    return "O Gemini pelo CorrerIA não respondeu. Tente de novo."


def gemini_migrate():
    """Ao iniciar: quem escolheu a antiga chave própria do Gemini passa ao Pelo CorrerIA, quando a central dele oferece o uso; senão,
    Desligado. A chave em /data/segredos.json é apagada."""
    with state.cfg_lock:
        c, changed = config.load_config(), []
        if c.get("sentido") == "chave":  # o Esse preço está bom? não tem escolha: usa a IA de pesquisar
            c["sentido"] = "desligado" if _hub_reason(c, hub_semantic()) else "correria"
            changed.append({"tipo": "cfg", "chave": "sentido", "valor": c["sentido"]})
        if changed:
            journal._in_journal(changed, config.write_config(c)["rev"])
    sec = keys.secret_keys()
    if "gemini" in sec:
        sec.pop("gemini")
        keys.write_secrets(sec)
        settings.log("Gemini: a chave própria foi apagada (1.121.0)")


def hub_semantic():
    """O share/correria/central.json com os embeddings (None sem o arquivo ou sem eles)."""
    j = data_files.read_json(HUB_FILE)
    emb = j.get("embeddings") if isinstance(j, dict) else None
    return j if isinstance(emb, dict) and str(emb.get("rota") or "").startswith("/") else None


def semantic_status(cfg):
    """Para a tela: a escolha, o que vale agora e, sem a central do CorrerIA, o que fazer (a chave fica desligada)."""
    msg = _hub_reason(cfg, hub_semantic())
    return {"escolha": cfg.get("sentido") if cfg.get("sentido") in GEMINI_MODES else "",
            "modo": semantic_mode(cfg) or "", "correria": {"ok": not msg, "msg": msg}, "erro": _SEMANTIC["erro"]}


def semantic_mode(cfg):
    """«correria» ou None (as letras). Sem escolha, o CorrerIA quando ele tem a chave e a integração está ligada. É o Para reconhecer o mesmo produto
    nas lojas e ofertas do cartão da IA (antes Para achar parecidos), e vale só com o Usar IA."""
    if (cfg or {}).get("sentido") == "desligado" or not options.is_ai_enabled(cfg):
        return None
    return "correria" if correria.correria_is_enabled(cfg) and os.path.exists(settings.CORRERIA_FILE) and hub_semantic() else None


def measures():
    """{aceita, recusa, margem} do modelo que respondeu por último; sem nenhum, as do modelo de hoje na tabela."""
    return _SEMANTIC["medidas"] or model_lifecycle.measures(model_lifecycle.model_for("gemini", "sentido")) or {"aceita": 1.1, "recusa": -1.1, "margem": 1}


def _semantic_request(ia, batch, f):
    t0 = time.time()
    try:
        r = f()
    except embeddings.SemanticError as e:
        usage.records_usage(usage.task_ai("sentido"), ia, sum(len(x) for x in batch), 0, 0, time.time() - t0, "cota" if e.code == 429 else "erro")
        raise
    usage.records_usage(usage.task_ai("sentido"), ia, sum(len(x) for x in batch), 0, 0, time.time() - t0, "ok")
    return r


def semantic_vectors(cfg, texts, mode=None):
    """{texto: vetor} pelo caminho escolhido, do cache e (os que faltam) pela rede; None com tudo desligado, esperando
    depois de um 429 ou com erro (quem chama compara pelas letras)."""
    mode = mode or semantic_mode(cfg)
    if not mode or time.time() < _SEMANTIC["espera_ate"]:
        return None
    c = hub_semantic() or {}
    model = str((c.get("embeddings") or {}).get("modelo") or "")
    used = {"modelo": model}

    def ask_for(batch):
        used["modelo"], vs = _semantic_request("Gemini pelo CorrerIA", batch, lambda: embeddings.via_correria(batch, c, correria.correria_key(), "economia"))
        return used["modelo"], vs
    if model and not model_lifecycle.measures(model):
        _SEMANTIC["erro"] = NOT_MEASURED
        return None
    try:
        out = embeddings.vectors(texts, ask_for, _SEMANTIC_CACHE, model, size=embeddings.batch_of(c))
    except embeddings.SemanticError as e:
        _SEMANTIC["erro"] = screen_gemini_error(e)
        if e.waits:
            _SEMANTIC["espera_ate"] = time.time() + e.waits
        settings.log(f"comparar pelo sentido: {e}")
        return None
    _SEMANTIC["medidas"] = model_lifecycle.measures(used["modelo"])
    _SEMANTIC["erro"] = None if _SEMANTIC["medidas"] else NOT_MEASURED
    return out if _SEMANTIC["medidas"] else None


def _meaning_of(cfg):
    """A função textos → vetores para o item_offers (None com tudo desligado: nada roda)."""
    return (lambda texts: semantic_vectors(cfg, texts)) if semantic_mode(cfg) else None


def _by_meaning(item, term_list, matches, vectors_of, other_items):
    """Os candidatos passam primeiro pelo barato: a palavra do tipo do item inteira no nome (ou as letras já batendo). O sentido decide
    quando tem certeza: a medida aceita ou mais, com a margem sobre o outro item da lista mais parecido, é o item; abaixo da
    recusa, não é. Entre os dois, ou sem os vetores, fica o das letras."""
    kind = loose.kind_words(item) or vocabulary.search_words(item)[:1]
    cand = [i for i, (t, b) in enumerate(zip(term_list, matches))
            if b is True or b == "parecido" or (kind and all(item_name.word_matches(w, text.norm(t).split()) for w in kind))]
    rivals = [x for x in dict.fromkeys(other_items or ()) if text.norm(x) != text.norm(item)]
    vs = vectors_of([item] + rivals + [term_list[i] for i in cand]) if cand else None
    if not vs:
        return matches
    vi = vs.get(embeddings.clean_text(item))
    vr = [vs[k] for k in (embeddings.clean_text(x) for x in rivals) if k in vs]
    limit = measures()
    out = list(matches)  # O que o sentido não decide fica como as letras disseram (o «parecido» da busca também)
    for i in cand:
        vo = vs.get(embeddings.clean_text(term_list[i]))
        if not vi or not vo:
            continue
        s = embeddings.cosine(vi, vo)
        rival = max((embeddings.cosine(v, vo) for v in vr), default=-1.0)
        if s >= limit["aceita"] and s - rival >= limit["margem"]:
            out[i] = True
        elif s < limit["recusa"]:
            out[i] = False
    return out


def _best_by_meaning(cfg, name, cands):
    """O índice do candidato que o sentido escolhe com certeza (a medida aceita e a margem sobre o segundo), ou None."""
    vs = semantic_vectors(cfg, [name] + [n for _, n in cands]) if semantic_mode(cfg) else None
    vn = (vs or {}).get(embeddings.clean_text(name))
    if not vn:
        return None
    note = sorted(((embeddings.cosine(vn, vs[embeddings.clean_text(n)]), i) for i, n in cands if embeddings.clean_text(n) in vs), reverse=True)
    limit = measures()
    if note and note[0][0] >= limit["aceita"] and (len(note) == 1 or note[0][0] - note[1][0] >= limit["margem"]):
        return note[0][1]
    return None


def testar_sentido():
    """Ao ligar a chave (pelo CorrerIA): um pedido só, de um nome."""
    st = semantic_status(config.load_config())
    if not st["correria"]["ok"]:
        return {"ok": False, "msg": st["correria"]["msg"]}
    _SEMANTIC["espera_ate"] = 0.0
    t = f"teste {secrets.token_hex(4)} leite integral 1 L"  # um texto novo: o cache não responde no lugar da rede
    vs = semantic_vectors({}, [t], mode="correria")
    if not vs:
        return {"ok": False, "msg": _SEMANTIC["erro"] or "O Gemini pelo CorrerIA não respondeu. Tente de novo."}
    return {"ok": True, "msg": "Pronto para comparar."}
