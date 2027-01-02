"""As lojas que não respondem, e onde cada item foi procurado."""
import os
from datetime import datetime, timedelta

from data import files as data_files
from helpers import dates, text_economia as text
from integrations import keys, serpapi
from search import queue
import settings
from stores import direct as stores_direct, store_list

# Onde o Buscar item procurou cada item, para a página dizer «Procurado em: …» (as lojas que acharam, as que não acharam nada, as que não responderam
# e a IA no online)
SEARCHED_ONES = os.path.join(settings.DATA, "procurados.json")
_SEARCH = {}  # durante o Buscar item: norm(item) -> {"achou": [], "nada": [], "falhou": []}


# Quem respondeu na busca de agora. O preço de antes só sai quando a loja dele respondeu pelo item. E a que não responde não segura a busca
# (seriam 15 s em cada item): duas esperas estouradas ou três erros seguidos, e ela fica para a próxima, com os preços de antes e um aviso.
QUERY = {}  # (norm do item, norm da loja) -> se ela respondeu por ele; ("", norm da loja): a loja toda sem resposta
LATER = set()  # (norm do item, norm da loja) que ficou para a próxima busca (stores/turns.py); ("", norm da loja): a loja toda
SPARED = set()  # norm dos itens já comprados: as consultas que gastam o plano da casa não perguntam por eles
SILENT_STORES = []  # as lojas largadas ou sem nenhuma resposta, pelo nome
GIVES_UP = 3  # a conta dos erros seguidos: a espera estourada vale 2; outro erro, 1


# As lojas que não responderam nas últimas buscas, pelo nome normalizado: {"desde": o dia da primeira sem resposta, "vezes": quantas seguidas, "em":
# o dia da última}. A que responde sai. A partir da segunda, Mais › Lojas diz «Sem resposta desde 20/12»
SILENT_FILE = os.path.join(settings.DATA, "mudas.json")
SILENT_TIMES = 2
SILENT_DAYS = 30  # a que ninguém mais pergunta (a loja que saiu) sai da conta
_new_query = {"falta": False, "rede": False}  # uma busca que ainda não foi anotada; e se uma das APIs respondeu nela


def reset_query():
    queue.RESPONSES.update(ok=0, falhou=0)
    QUERY.clear()
    LATER.clear()
    SPARED.clear()
    SILENT_STORES.clear()
    _new_query.update(falta=True, rede=False)


def note_silent():
    """No fim de cada busca: conta a que não respondeu por nenhum item e tira a que respondeu. Com mais de uma loja perguntada e
    nenhum pedido de agora respondido, foi a internet da casa: não conta (a loja que «respondeu» do que estava guardado não prova nada)."""
    if not _new_query["falta"]:
        return
    _new_query["falta"] = False
    stores, spoke = {l for _, l in QUERY}, {l for (_, l), v in QUERY.items() if v}
    if len(stores) > 1 and not queue.RESPONSES["ok"] and not _new_query["rede"] and (queue.RESPONSES["falhou"] or not spoke):
        return
    before, today = data_files.read_json(SILENT_FILE, {}) or {}, dates.today_br()
    limit = (datetime.strptime(today, "%Y-%m-%d") - timedelta(days=SILENT_DAYS)).date().isoformat()
    new_list = {l: v for l, v in before.items() if l not in stores and str(v.get("em") or "") >= limit}
    for l in stores - spoke:
        v = before.get(l) or {}
        new_list[l] = {"desde": v.get("desde") or today, "vezes": int(v.get("vezes") or 0) + 1, "em": today}
    if new_list != before:
        try:
            data_files.write_json(SILENT_FILE, new_list)
        except OSError as e:
            settings.log(f"lojas sem resposta: {e}")


def responds_again(testes):
    """O teste de preço (Encontrar lojas e Testar agora: {nome: resultado}) que tirou o preço do site ou da API: a loja voltou."""
    d = data_files.read_json(SILENT_FILE, {}) or {}
    ok = {text.norm(n) for n, st in testes.items() if st.get("exemplo") and st.get("como") in ("site", "paginas", "ofertas_site", "busca_site", "api")}
    if ok & set(d):
        data_files.write_json(SILENT_FILE, {l: v for l, v in d.items() if l not in ok})


def no_response():
    """{nome normalizado da loja: o dia desde quando ela não responde}, a partir da segunda busca seguida. Sem a do marketplace que não
    vem mais pela API (a chave tirada ou a opção desligada) nem tem a busca do site: quem procura nela é a IA, que não passa por
    esta conta."""
    outside = {text.norm(store_list.MARKETPLACES[m]) for m in ("shopee", "aliexpress", "amazon", "mercadolivre") if m not in serpapi.via_api()}
    outside -= {text.norm(m.get("nome") or "") for m in (data_files.read_json(stores_direct.SITE_STORES, {}) or {}).values() if isinstance(m, dict) and m.get("busca")}
    return {l: v["desde"] for l, v in (data_files.read_json(SILENT_FILE, {}) or {}).items() if v.get("vezes", 0) >= SILENT_TIMES and l not in outside}


def _queried(item, store, answered):
    QUERY[(text.norm(item), text.norm(store))] = answered


def _error_weight(e):
    return 2 if isinstance(e, TimeoutError) or isinstance(getattr(e, "reason", None), TimeoutError) else 1


def _went_mute(store, whole=False):
    """A loja não responde nesta busca. toda: nem deu para perguntar os itens a ela."""
    if whole:
        QUERY[("", text.norm(store))] = False
    if store not in SILENT_STORES:
        SILENT_STORES.append(store)
        settings.log(f"{store} não respondeu; ficam os preços de antes dela")


def leave_for_next(store, item=""):
    """O item (ou a loja toda) não coube nesta busca: o preço de antes fica, e a loja não conta como sem resposta."""
    LATER.add((text.norm(item), text.norm(store)))


def _is_muted(item, store):
    """A loja não respondeu pelo item na busca de agora, ou ele ficou para a próxima: o preço de antes dela fica."""
    if LATER & {(text.norm(item), text.norm(store)), ("", text.norm(store))}:
        return True
    v = QUERY.get((text.norm(item), text.norm(store)))
    return v is False or (v is None and ("", text.norm(store)) in QUERY)


def _nobody_replied(result):
    """As lojas foram perguntadas e nenhuma respondeu (a internet caiu, os sites fora do ar)."""
    return bool(SILENT_STORES) and not any(QUERY.values()) and not any(p or c.get("ofertas") for c, p in result)


def _silent_notice(before=True):
    """[o aviso das lojas que não responderam, o da chave do Instagram que parou de valer]. antes: havia preços de antes."""
    refused = list(keys.key_refusal("instagram").values())
    if not SILENT_STORES:
        return refused
    who = SILENT_STORES[0] if len(SILENT_STORES) == 1 else ", ".join(SILENT_STORES[:-1]) + " e " + SILENT_STORES[-1]
    return [who + (" não respondeu." if len(SILENT_STORES) == 1 else " não responderam.") + (" Os preços de antes continuam." if before else ""), *refused]


def _searched(item, source, how):
    """Anota onde o item foi procurado (só durante o Buscar item). como: achou, nada ou falhou."""
    _queried(item, source, how != "falhou")
    d = _SEARCH.get(text.norm(item))
    if d is not None and all(source not in d[k] for k in d):
        d[how].append(source)


def store_searched(ia):
    """Grava o que _SEARCH juntou, com o estado da IA no online (ok, falhou, desligada, sem_online, pela_api ou nenhuma)."""
    if not _SEARCH:
        return
    p = data_files.read_json(SEARCHED_ONES, {}) or {}
    for k, d in _SEARCH.items():
        p.pop(k, None)
        p[k] = dict(d, ia=ia, em=dates.now())
    data_files.write_json(SEARCHED_ONES, dict(list(p.items())[-60:]))
    _SEARCH.clear()
