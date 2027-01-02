"""A fila das buscas."""
import os
import threading
import time

from ai import search_prompts, usage
from data import config, files as data_files
from helpers import dates, text_economia as text
from matching import loose, vocabulary
from search import answers, brands, compare, focused, merge, run as search_run, silent_stores, without_ai
from services import options
import settings
import state
import contextlib

# A fila das buscas. Nenhum pedido é recusado: o Buscar ofertas e o Comparar preço entram na FILA, e os itens, cada um com o seu estado em
# SEARCH_ITEMS (fila, buscando, pronto ou erro, com a mensagem). O _advance_queue começa o próximo, na ordem em que vieram, quando nenhuma busca
# está rodando (os itens da fila vão juntos, até MAX_FOCUSED). Uma por vez, porque todas gravam as mesmas ofertas e perguntam às mesmas
# lojas.
# A busca que passa do tempo dela (TIME_SEARCH: presa num site que não responde e não cai) solta a vez (busy_search), e os itens dela
# viram erro; a que termina depois disso não mexe na vez da seguinte (BUSCA["vez"]).
QUEUE = []  # [{"tipo": "tudo" | "comparar" | "marcas", "arg", "em"}]
SEARCH_ITEMS = {}  # norm(nome) -> {"nome", "estado", "msg", "em"}
TIME_SEARCH = {"tudo": 30 * 60, "so": 15 * 60, "comparar": 6 * 60, "itens": 6 * 60, "marcas": 6 * 60}
ITEM_GUARD = 15 * 60  # o pronto e o erro ficam um tempo, para a página ler (e o card mostrar o erro)
NOT_FOUND = "Não achei preço. Tente com marca e tamanho."
DID_NOT_REPLY = "As lojas não responderam. Tente de novo."
NOT_EVEN_AI_REPLIED = "As lojas não responderam, e "  # e o que houve com a IA


def _after_and(e):
    """A frase de um erro no meio de outra: sem a maiúscula do começo, fora nos nomes (Claude, EconomIA)."""
    t = str(e)
    return t[0].lower() + t[1:] if t[:2] in ("A ", "O ", "Es", "Nã") else t


def _who_else(silent):
    """Quem ficou sem responder pelo item que ninguém achou: pode estar lá."""
    return f" {answers.did_not_reply(silent)}" if silent else ""


RESPONSES = {"ok": 0, "falhou": 0}  # os pedidos aos sites das lojas na busca de agora: os que responderam e os que não


RUNNING = os.path.join(settings.DATA, "busca_rodando.json")  # só existe com uma busca no meio
STOPPED = "O EconomIA reiniciou no meio da busca. O que já tinha vindo ficou guardado. Toque em Buscar para terminar."


def _count_source(ok):
    RESPONSES["ok" if ok else "falhou"] += 1


def busy_search():
    """Se uma busca está rodando de verdade (chame com a trava). A que passou do tempo dela sem terminar solta a vez."""
    if state.SEARCH["rodando"] and time.time() > (state.SEARCH.get("expira") or float("inf")):
        settings.log(f"a busca ({state.SEARCH.get('tipo') or 'busca'}) passou do tempo sem terminar: solta a vez")
        state.SEARCH.update({"rodando": False, "etapa": None, "erro": "A busca demorou demais e parou. Tente de novo.", "terminou_em": dates.now(),
                      "vez": (state.SEARCH.get("vez") or 0) + 1})
        for e in SEARCH_ITEMS.values():
            if e["estado"] == "buscando":
                e.update(estado="erro", msg=DID_NOT_REPLY, em=time.time())
    return state.SEARCH["rodando"]


def _is_busy():
    """busy_search com a trava."""
    with state.lock:
        return busy_search()


def _occupy(kind, offer=None):
    """Marca a busca como rodando (com a trava): o tempo dela, uma vez nova e a oferta do Comparar."""
    state.SEARCH.update({"rodando": True, "tipo": kind, "desde": time.time(), "expira": time.time() + TIME_SEARCH[kind], "vez": (state.SEARCH.get("vez") or 0) + 1,
                  "oferta": offer})
    data_files.write_json(RUNNING, {"tipo": kind, "em": dates.now()})


def _release(my_own):
    """O fim de uma busca: solta a vez só se ainda é dela; depois, a próxima da fila."""
    with state.lock:
        if state.SEARCH.get("vez") == my_own:
            silent_stores.note_silent()
            state.SEARCH.update({"rodando": False, "etapa": None, "terminou_em": dates.now()})
            data_files.write_json(RUNNING, {})
    _advance_queue()


def tell_it_stopped():
    """Ao abrir o módulo: uma busca que estava no meio quando ele fechou não terminou, e a tela diz isso, no lugar de Ofertas atualizadas."""
    was = data_files.read_json(RUNNING, None)
    if not isinstance(was, dict) or not was:
        return
    data_files.write_json(RUNNING, {})
    state.SEARCH.update(tipo=str(was.get("tipo") or ""), erro=STOPPED, terminou_em=dates.now())
    settings.log("a busca parou no meio: o módulo reiniciou")


def _mark_items_msg(res):
    """{nome: msg} no item que segue buscando ("online", os sites já acharam e a IA procura no online)."""
    with state.lock:
        for n, msg in res.items():
            e = SEARCH_ITEMS.get(text.norm(n))
            if e and e["estado"] == "buscando":
                e["msg"] = msg


def _mark_items(res):
    """{nome: (estado, msg)}: o resultado de cada item que estava buscando (o pedido pelo CorrerIA não entra aqui)."""
    with state.lock:
        for n, (est, msg) in res.items():
            e = SEARCH_ITEMS.get(text.norm(n))
            if e and e["estado"] == "buscando":
                e.update(estado=est, msg=msg, em=time.time())


def request_search(kind, arg=None):
    """Põe a busca na fila e começa, se der; nunca recusa. tipo "itens": arg são os nomes (o item que já está na fila ou
    buscando fica como está). Devolve, dos itens, {nome: {estado, msg}}; das outras, "agora" ou "fila"."""
    with state.lock:
        if kind == "itens":
            for n in arg:
                e = SEARCH_ITEMS.get(text.norm(n))
                if not (e and e["estado"] in ("fila", "buscando")):
                    SEARCH_ITEMS[text.norm(n)] = {"nome": n, "estado": "fila", "msg": "", "em": time.time()}
        elif not any(j["tipo"] == kind and j["arg"] == arg for j in QUEUE):
            QUEUE.append({"tipo": kind, "arg": arg, "em": time.time()})
    _advance_queue()
    with state.lock:
        if kind == "itens":
            return {n: {"estado": SEARCH_ITEMS[text.norm(n)]["estado"], "msg": SEARCH_ITEMS[text.norm(n)]["msg"]} for n in arg}
        return "fila" if any(j["tipo"] == kind and j["arg"] == arg for j in QUEUE) else "agora"


def request_all(kinds=None):
    """O Buscar ofertas; kinds: só estes tipos de loja, os que não responderam na última. Devolve "agora" ou "fila"."""
    only = [c for c in settings.CATEGORIES if c in kinds] if isinstance(kinds, list) else []
    return request_search("so", only) if only else request_search("tudo")


def _advance_queue():
    """Começa a próxima busca da fila, se nenhuma está rodando. Devolve se começou."""
    with state.lock:
        if busy_search():
            return False
        item_queue = sorted((e for e in SEARCH_ITEMS.values() if e["estado"] == "fila"), key=lambda e: e["em"])
        nxt = min(QUEUE, key=lambda j: j["em"]) if QUEUE else None
        if nxt is None and not item_queue:
            return False
        if nxt is not None and (not item_queue or nxt["em"] <= item_queue[0]["em"]):
            QUEUE.remove(nxt)
            target, args = {"tudo": (search_run.fetch, ()), "sozinha": (search_run.fetch, (True,)), "so": (search_run.fetch, (False, nxt["arg"])), "comparar": (compare.compare_offer, (nxt["arg"],)), "marcas": (brands.search_brands, (nxt["arg"],))}[nxt["tipo"]]
            _occupy(nxt["tipo"], nxt["arg"] if nxt["tipo"] in ("comparar", "marcas") else None)  # E o item do Escolher a marca
        else:
            names = [e["nome"] for e in item_queue][:focused.MAX_FOCUSED]
            for n in names:
                SEARCH_ITEMS[text.norm(n)].update(estado="buscando", em=time.time())
            target, args = search_items, (names,)
            _occupy("itens")
    threading.Thread(target=target, args=args, daemon=True).start()
    return True


def search_state():
    """O /api/busca: a busca de agora, quantas esperam e o estado de cada item pedido (anda a fila antes, se parou)."""
    _advance_queue()
    with state.lock:
        busy_search()
        for k in [k for k, e in SEARCH_ITEMS.items() if e["estado"] in ("pronto", "erro") and time.time() - e["em"] > ITEM_GUARD]:
            del SEARCH_ITEMS[k]
        # o Comparar de cada oferta: a que está rodando e as da fila (a página marca cada uma, e o resultado vai para a dela)
        cmp = ([state.SEARCH["oferta"]] if state.SEARCH["rodando"] and state.SEARCH.get("tipo") == "comparar" and state.SEARCH.get("oferta") else []) \
            + [j["arg"] for j in QUEUE if j["tipo"] == "comparar"]
        # e a de tudo (o Buscar ofertas): rodando, na fila ou nada
        everything = "buscando" if state.SEARCH["rodando"] and state.SEARCH.get("tipo") in ("tudo", "so") else "fila" if any(j["tipo"] in ("tudo", "so") for j in QUEUE) else ""
        return dict({k: v for k, v in state.SEARCH.items() if k not in ("desde", "expira", "vez", "oferta")}, fila=len(QUEUE), comparando=cmp, tudo=everything,
                    itens={e["nome"]: {"estado": e["estado"], "msg": e["msg"]} for e in SEARCH_ITEMS.values()})


def search_items(items):
    """Busca só esses itens da lista e junta ao resultado."""
    cfg = config.raw_config()
    cats = [c for c in (cfg.get("categorias") or list(settings.CATEGORIES)) if c in settings.CATEGORIES]
    usage._local_usage.calls = 0
    my_own = state.SEARCH.get("vez")
    state.SEARCH.update({"rodando": True, "erro": None, "avisos": [], "atual": 1, "total": 1, "chamadas_ia": None,
                  "etapa": (items[0] if len(items) == 1 else f"{len(items)} itens").lower()})
    silent_stores.reset_query()
    try:
        if not cfg.get("cep"):
            raise settings.SearchError("Salve o CEP em Configurações › Casa antes de buscar.")
        if not cats:
            raise settings.SearchError("Ligue mercados, farmácias, pet shops ou lojas online em Mais › Lojas.")
        if search_prompts.no_place_to_fetch(cfg):
            raise settings.SearchError(search_prompts.NO_ONLINE_STORE)
        silent_stores._SEARCH.clear()
        silent_stores._SEARCH.update({text.norm(n): {"achou": [], "nada": [], "falhou": []} for n in items})
        result, rel, _ = without_ai.search_scripts(cfg, cats, items, read_flyers=False, relax=True)
        account = {n: sum(len(p[n]["precos"]) for _, p in result if n in p) for n in items}
        pair = data_files.read_json(loose.SIMILAR, {}) or {}
        # O parecido (a busca solta) não conta como achado: a IA ainda procura nas outras lojas
        still_missing = [n for n in items if account[n] - len(pair.get(text.norm(n)) or []) < 2]
        # Os sites das lojas físicas costumam bastar (2 preços), mas o online (Mercado Livre, Amazon, iFood…) só a IA procura. A Shopee e o
        # AliExpress pela API não cobrem o online; com a aba Online e a IA ligadas, a IA procura sempre nos marketplaces de Mais › Lojas › Online
        mkts = search_prompts.online_mkts(cfg) if "online" in cats else []
        no_online = [n for n in items if mkts and n not in still_missing]
        ai_error = None
        if (still_missing or no_online) and options.is_ai_enabled(cfg):
            if result:  # o que os sites acharam aparece já; o online da IA vem depois, na mesma vez da fila
                merge.blend_result(result, cfg, rel)
                _mark_items_msg({n: "online" for n in items})
            try:
                ask_for = still_missing + no_online
                result = focused.focused_search(cfg, ask_for, cats if still_missing else ["online"]) + result  # o site da loja por último: vale mais
            except settings.SearchError as e:
                if not result and not RESPONSES["ok"] and RESPONSES["falhou"]:  # Nem os sites nem a IA
                    raise settings.SearchError(NOT_EVEN_AI_REPLIED + _after_and(e)) from e
                if not result:
                    raise
                ai_error = _after_and(e)  # os sites responderam: a busca segue com eles, e o aviso diz que a IA falhou
                settings.log(f"busca de itens: a IA falhou ({e}); ficam os preços dos sites")
        silent = {k: d["falhou"] + [answers.AI] * bool(ai_error) for k, d in silent_stores._SEARCH.items()}
        # Sem nada para a IA no Online, o porquê: o tipo desligado, nenhuma loja marcada ou todas pela API, que se veem à parte
        silent_stores.store_searched({"mkts": mkts, "estado": ("desligada" if not options.is_ai_enabled(cfg) else "falhou" if ai_error else "ok") if mkts
                           else "sem_online" if "online" not in cats else "pela_api" if search_prompts.marked_mkts(cfg) else "nenhuma"})
        item_list = merge.blend_result(result, cfg, rel)
        findings = [n for n in items if n in item_list and any(n in p for _, p in result)]
        # «não achei» só quando alguma loja respondeu; sem nenhuma resposta (os sites fora, a IA falhou ou sem nenhuma loja para perguntar e a IA
        # falhou), é erro: tente de novo
        muted_list = not findings and not RESPONSES["ok"] and (RESPONSES["falhou"] or ai_error)
        if muted_list:
            raise settings.SearchError(NOT_EVEN_AI_REPLIED + ai_error if ai_error else DID_NOT_REPLY)
        if not findings:
            state.SEARCH["avisos"] = [f"Não achei preço para {', '.join(items)} nos sites das lojas, e {ai_error}" if ai_error else
                               "Não achei preço para " + ", ".join(items) + ". Tente com marca e tamanho, por exemplo \"Detergente Ypê 500 ml\"."]
        elif ai_error:
            without = still_missing + no_online
            state.SEARCH["avisos"] = [f"{', '.join(without)} {'ficou' if len(without) == 1 else 'ficaram'} só com os preços dos sites das lojas: {ai_error}"]
        state.SEARCH["chamadas_ia"] = usage._local_usage.calls
        _mark_items({n: ("pronto", "" if n in findings else NOT_FOUND + _who_else(silent.get(text.norm(n)))) for n in items})
        settings.log(f"busca de itens: {len(findings)} de {len(items)} com preço, {usage._local_usage.calls} chamada(s) de IA "
            f"({RESPONSES['ok']} resposta(s) das lojas, {RESPONSES['falhou']} sem resposta)")
    except settings.SearchError as e:
        state.SEARCH["erro"] = str(e)
        _mark_items({n: ("erro", str(e)) for n in items})
        settings.log(f"busca de itens falhou: {e}")
    except Exception as e:  # noqa: BLE001
        state.SEARCH["erro"] = settings.with_reason(settings.SEARCH_FAILED, e)
        _mark_items({n: ("erro", state.SEARCH["erro"]) for n in items})
    finally:
        with contextlib.suppress(OSError):
            vocabulary.write_vocab()
        if not state.SEARCH["erro"]:
            search_run._search_sites(items)
        _release(my_own)
