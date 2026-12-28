"""A fila das buscas."""
import threading
import time

from ai import search_prompts, usage
from data import config, files as data_files
from helpers import dates, text
from matching import loose, vocabulary
from search import brands, compare, focused, merge, run as search_run, silent_stores, without_ai
from services import options
import settings
import state

# ---------- A fila das buscas ---------- A causa: uma busca só para tudo (BUSCA["rodando"]); o segundo pedido voltava com ja_rodando e a página, com
# um buscaItem só, tirava o «Buscando» dos dois (a primeira seguia no servidor, sem ninguém olhando). Agora nenhum pedido é recusado: o Buscar
# ofertas e o Comparar preço entram na FILA e os itens, cada um com o seu estado em BUSCA_ITENS (fila, buscando, pronto ou erro, com a mensagem);
# _anda_fila começa o próximo, na ordem em que vieram, quando nenhuma busca está rodando (os itens da fila vão juntos, até MAX_FOCADA). Uma por vez,
# porque todas gravam o mesmo ofertas.json e perguntam às mesmas lojas. A busca que passa do tempo dela (BUSCA_TEMPO: presa num site que não responde
# e não cai) solta a vez (busca_ocupada) e os itens dela viram erro; a que termina depois disso não mexe na vez da seguinte (BUSCA["vez"]).
FILA = []  # [{"tipo": "tudo" | "comparar" | "marcas", "arg", "em"}]
BUSCA_ITENS = {}  # norm(nome) -> {"nome", "estado", "msg", "em"}
BUSCA_TEMPO = {"tudo": 30 * 60, "comparar": 6 * 60, "itens": 6 * 60, "marcas": 6 * 60}
ITEM_GUARDA = 15 * 60  # o pronto e o erro ficam um tempo, para a página ler (e o card mostrar o erro)
NAO_RESPONDERAM = "As lojas não responderam. Tente de novo."
NAO_RESPONDERAM_NEM_IA = "As lojas não responderam, e "  # e o que houve com a IA


def _depois_do_e(e):
    """A frase de um erro no meio de outra: sem a maiúscula do começo, fora nos nomes (Claude, EconomIA)."""
    t = str(e)
    return t[0].lower() + t[1:] if t[:2] in ("A ", "O ", "Es", "Nã") else t


RESPOSTAS = {"ok": 0, "falhou": 0}  # os pedidos aos sites das lojas na busca de agora: os que responderam e os que não


def _conta_fonte(ok):
    RESPOSTAS["ok" if ok else "falhou"] += 1


def busca_ocupada():
    """Se uma busca está rodando de verdade (chame com a _trava). A que passou do tempo dela sem terminar solta a vez."""
    if state.BUSCA["rodando"] and time.time() > (state.BUSCA.get("expira") or float("inf")):
        settings.log(f"a busca ({state.BUSCA.get('tipo') or 'busca'}) passou do tempo sem terminar: solta a vez")
        state.BUSCA.update({"rodando": False, "etapa": None, "erro": "A busca demorou demais e parou. Tente de novo.", "terminou_em": dates.agora(),
                      "vez": (state.BUSCA.get("vez") or 0) + 1})
        for e in BUSCA_ITENS.values():
            if e["estado"] == "buscando":
                e.update(estado="erro", msg=NAO_RESPONDERAM, em=time.time())
    return state.BUSCA["rodando"]


def _ocupada():
    """busca_ocupada com a _trava."""
    with state._trava:
        return busca_ocupada()


def _ocupa(tipo, oferta=None):
    """Marca a busca como rodando (com a _trava): o tempo dela, uma vez nova e a oferta do Comparar."""
    state.BUSCA.update({"rodando": True, "tipo": tipo, "desde": time.time(), "expira": time.time() + BUSCA_TEMPO[tipo], "vez": (state.BUSCA.get("vez") or 0) + 1,
                  "oferta": oferta})


def _solta(minha):
    """O fim de uma busca: solta a vez só se ainda é dela; depois, a próxima da fila."""
    with state._trava:
        if state.BUSCA.get("vez") == minha:
            silent_stores.anota_mudas()
            state.BUSCA.update({"rodando": False, "etapa": None, "terminou_em": dates.agora()})
    _anda_fila()


def _marca_itens_msg(res):
    """{nome: msg} no item que segue buscando ("online", os sites já acharam e a IA procura no online)."""
    with state._trava:
        for n, msg in res.items():
            e = BUSCA_ITENS.get(text.norm(n))
            if e and e["estado"] == "buscando":
                e["msg"] = msg


def _marca_itens(res):
    """{nome: (estado, msg)}: o resultado de cada item que estava buscando (o pedido pelo CorrerIA não entra aqui)."""
    with state._trava:
        for n, (est, msg) in res.items():
            e = BUSCA_ITENS.get(text.norm(n))
            if e and e["estado"] == "buscando":
                e.update(estado=est, msg=msg, em=time.time())


def pedir_busca(tipo, arg=None):
    """Põe a busca na fila e começa, se der; nunca recusa. tipo "itens": arg são os nomes (o item que já está na fila ou
    buscando fica como está). Devolve, dos itens, {nome: {estado, msg}}; das outras, "agora" ou "fila"."""
    with state._trava:
        if tipo == "itens":
            for n in arg:
                e = BUSCA_ITENS.get(text.norm(n))
                if not (e and e["estado"] in ("fila", "buscando")):
                    BUSCA_ITENS[text.norm(n)] = {"nome": n, "estado": "fila", "msg": "", "em": time.time()}
        elif not any(j["tipo"] == tipo and j["arg"] == arg for j in FILA):
            FILA.append({"tipo": tipo, "arg": arg, "em": time.time()})
    _anda_fila()
    with state._trava:
        if tipo == "itens":
            return {n: {"estado": BUSCA_ITENS[text.norm(n)]["estado"], "msg": BUSCA_ITENS[text.norm(n)]["msg"]} for n in arg}
        return "fila" if any(j["tipo"] == tipo and j["arg"] == arg for j in FILA) else "agora"


def _anda_fila():
    """Começa a próxima busca da fila, se nenhuma está rodando. Devolve se começou."""
    with state._trava:
        if busca_ocupada():
            return False
        fila_itens = sorted((e for e in BUSCA_ITENS.values() if e["estado"] == "fila"), key=lambda e: e["em"])
        prox = min(FILA, key=lambda j: j["em"]) if FILA else None
        if prox is None and not fila_itens:
            return False
        if prox is not None and (not fila_itens or prox["em"] <= fila_itens[0]["em"]):
            FILA.remove(prox)
            alvo, args = {"tudo": (search_run.buscar, ()), "comparar": (compare.comparar_oferta, (prox["arg"],)), "marcas": (brands.buscar_marcas, (prox["arg"],))}[prox["tipo"]]
            _ocupa(prox["tipo"], prox["arg"] if prox["tipo"] in ("comparar", "marcas") else None)  # E o item do Escolher a marca
        else:
            nomes = [e["nome"] for e in fila_itens][:focused.MAX_FOCADA]
            for n in nomes:
                BUSCA_ITENS[text.norm(n)].update(estado="buscando", em=time.time())
            alvo, args = buscar_itens, (nomes,)
            _ocupa("itens")
    threading.Thread(target=alvo, args=args, daemon=True).start()
    return True


def estado_busca():
    """O /api/busca: a busca de agora, quantas esperam e o estado de cada item pedido (anda a fila antes, se parou)."""
    _anda_fila()
    with state._trava:
        busca_ocupada()
        for k in [k for k, e in BUSCA_ITENS.items() if e["estado"] in ("pronto", "erro") and time.time() - e["em"] > ITEM_GUARDA]:
            del BUSCA_ITENS[k]
        # o Comparar de cada oferta: a que está rodando e as da fila (a página marca cada uma, e o resultado vai para a dela)
        cmp = ([state.BUSCA["oferta"]] if state.BUSCA["rodando"] and state.BUSCA.get("tipo") == "comparar" and state.BUSCA.get("oferta") else []) \
            + [j["arg"] for j in FILA if j["tipo"] == "comparar"]
        # e a de tudo (o Buscar ofertas): rodando, na fila ou nada
        tudo = "buscando" if state.BUSCA["rodando"] and state.BUSCA.get("tipo") == "tudo" else "fila" if any(j["tipo"] == "tudo" for j in FILA) else ""
        return dict({k: v for k, v in state.BUSCA.items() if k not in ("desde", "expira", "vez", "oferta")}, fila=len(FILA), comparando=cmp, tudo=tudo,
                    itens={e["nome"]: {"estado": e["estado"], "msg": e["msg"]} for e in BUSCA_ITENS.values()})


def buscar_itens(itens):
    """Busca só esses itens da lista e junta ao resultado."""
    cfg = config.config_cru()
    cats = [c for c in (cfg.get("categorias") or list(settings.CATEGORIAS)) if c in settings.CATEGORIAS]
    usage._uso_local.chamadas = 0
    minha = state.BUSCA.get("vez")
    state.BUSCA.update({"rodando": True, "erro": None, "avisos": [], "atual": 1, "total": 1, "chamadas_ia": None,
                  "etapa": (itens[0] if len(itens) == 1 else f"{len(itens)} itens").lower()})
    silent_stores.zera_consulta()
    try:
        if not cfg.get("cep"):
            raise settings.ErroBusca("Salve o CEP em Configurações › Casa antes de buscar.")
        if not cats:
            raise settings.ErroBusca("Ligue mercados, farmácias, pet shops ou lojas online em Mais › Lojas.")
        if search_prompts.sem_onde_buscar(cfg):
            raise settings.ErroBusca(search_prompts.SEM_LOJA_ONLINE)
        silent_stores._PROCURA.clear()
        silent_stores._PROCURA.update({text.norm(n): {"achou": [], "nada": [], "falhou": []} for n in itens})
        resultado, rel, _ = without_ai.busca_scripts(cfg, cats, itens, ler_folhetos=False, relaxar=True)
        conta = {n: sum(len(p[n]["precos"]) for _, p in resultado if n in p) for n in itens}
        par = data_files.ler_json(loose.PARECIDOS, {}) or {}
        # O parecido (a busca solta) não conta como achado: a IA ainda procura nas outras lojas
        faltam = [n for n in itens if conta[n] - len(par.get(text.norm(n)) or []) < 2]
        # Os sites das lojas físicas costumam bastar (2 preços), mas o online (Mercado Livre, Amazon, iFood…) só a IA procura. A Shopee e o
        # AliExpress pela API não cobrem o online; com a aba Online e a IA ligadas, a IA procura sempre nos marketplaces de Mais › Lojas › Online
        mkts = search_prompts.mkts_online(cfg) if "online" in cats else []
        sem_online = [n for n in itens if mkts and n not in faltam]
        erro_ia = None
        if (faltam or sem_online) and options.ia_ligada(cfg):
            if resultado:  # o que os sites acharam aparece já; o online da IA vem depois, na mesma vez da fila
                merge.mesclar_resultado(resultado, cfg, rel)
                _marca_itens_msg({n: "online" for n in itens})
            try:
                pedir = faltam + sem_online
                resultado = focused.busca_focada(cfg, pedir, cats if faltam else ["online"]) + resultado  # o site da loja por último: vale mais
            except settings.ErroBusca as e:
                if not resultado and not RESPOSTAS["ok"] and RESPOSTAS["falhou"]:  # Nem os sites nem a IA
                    raise settings.ErroBusca(NAO_RESPONDERAM_NEM_IA + _depois_do_e(e)) from e
                if not resultado:
                    raise
                erro_ia = _depois_do_e(e)  # os sites responderam: a busca segue com eles, e o aviso diz que a IA falhou
                settings.log(f"busca de itens: a IA falhou ({e}); ficam os preços dos sites")
        # Sem nada para a IA no Online, o porquê: o tipo desligado, nenhuma loja marcada ou todas pela API, que se veem à parte
        silent_stores.guarda_procurados({"mkts": mkts, "estado": ("desligada" if not options.ia_ligada(cfg) else "falhou" if erro_ia else "ok") if mkts
                           else "sem_online" if "online" not in cats else "pela_api" if search_prompts.mkts_marcados(cfg) else "nenhuma"})
        lista = merge.mesclar_resultado(resultado, cfg, rel)
        achados = [n for n in itens if n in lista and any(n in p for _, p in resultado)]
        # «não achei» só quando alguma loja respondeu; sem nenhuma resposta (os sites fora, a IA falhou ou sem nenhuma loja para perguntar e a IA
        # falhou), é erro: tente de novo
        mudos = not achados and not RESPOSTAS["ok"] and (RESPOSTAS["falhou"] or erro_ia)
        if mudos:
            raise settings.ErroBusca(NAO_RESPONDERAM_NEM_IA + erro_ia if erro_ia else NAO_RESPONDERAM)
        if not achados:
            state.BUSCA["avisos"] = [f"Não achei preço para {', '.join(itens)} nos sites das lojas, e {erro_ia}" if erro_ia else
                               "Não achei preço para " + ", ".join(itens) + ". Tente com marca e tamanho, por exemplo \"Detergente Ypê 500 ml\"."]
        elif erro_ia:
            sem = faltam + sem_online
            state.BUSCA["avisos"] = [f"{', '.join(sem)} {'ficou' if len(sem) == 1 else 'ficaram'} só com os preços dos sites das lojas: {erro_ia}"]
        state.BUSCA["chamadas_ia"] = usage._uso_local.chamadas
        _marca_itens({n: ("pronto", "" if n in achados else "Não achei preço. Tente com marca e tamanho.") for n in itens})
        settings.log(f"busca de itens: {len(achados)} de {len(itens)} com preço, {usage._uso_local.chamadas} chamada(s) de IA "
            f"({RESPOSTAS['ok']} resposta(s) das lojas, {RESPOSTAS['falhou']} sem resposta)")
    except settings.ErroBusca as e:
        state.BUSCA["erro"] = str(e)
        _marca_itens({n: ("erro", str(e)) for n in itens})
        settings.log(f"busca de itens falhou: {e}")
    except Exception as e:  # noqa: BLE001
        state.BUSCA["erro"] = settings.com_motivo(settings.BUSCA_FALHOU, e)
        _marca_itens({n: ("erro", state.BUSCA["erro"]) for n in itens})
    finally:
        try:
            vocabulary.grava_vocab()
        except OSError:
            pass
        if not state.BUSCA["erro"]:
            search_run._sites_da_busca(itens)
        _solta(minha)
