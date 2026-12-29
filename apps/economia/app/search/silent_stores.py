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
PROCURADOS = os.path.join(settings.DATA, "procurados.json")
_PROCURA = {}  # durante o Buscar item: norm(item) -> {"achou": [], "nada": [], "falhou": []}


# Quem respondeu na busca de agora. O preço de antes só sai quando a loja dele respondeu pelo item. E a que não responde não segura a busca
# (seriam 15 s em cada item): duas esperas estouradas ou três erros seguidos, e ela fica para a próxima, com os preços de antes e um aviso.
CONSULTA = {}  # (norm do item, norm da loja) -> se ela respondeu por ele; ("", norm da loja): a loja toda sem resposta
MUDAS = []  # as lojas largadas ou sem nenhuma resposta, pelo nome
DESISTE = 3  # a conta dos erros seguidos: a espera estourada vale 2; outro erro, 1


# As lojas que não responderam nas últimas buscas, pelo nome normalizado: {"desde": o dia da primeira sem resposta, "vezes": quantas seguidas, "em":
# o dia da última}. A que responde sai. A partir da segunda, Mais › Lojas diz «Sem resposta desde 20/12»
MUDAS_FILE = os.path.join(settings.DATA, "mudas.json")
MUDAS_VEZES = 2
MUDAS_DIAS = 30  # a que ninguém mais pergunta (a loja que saiu) sai da conta
_nova_consulta = {"falta": False, "rede": False}  # uma busca que ainda não foi anotada; e se uma das APIs respondeu nela


def zera_consulta():
    queue.RESPOSTAS.update(ok=0, falhou=0)
    CONSULTA.clear()
    MUDAS.clear()
    _nova_consulta.update(falta=True, rede=False)


def anota_mudas():
    """No fim de cada busca: conta a que não respondeu por nenhum item e tira a que respondeu. Com mais de uma loja perguntada e
    nenhum pedido de agora respondido, foi a internet da casa: não conta (a loja que «respondeu» do que estava guardado não prova nada)."""
    if not _nova_consulta["falta"]:
        return
    _nova_consulta["falta"] = False
    lojas, falou = {l for _, l in CONSULTA}, {l for (_, l), v in CONSULTA.items() if v}
    if len(lojas) > 1 and not queue.RESPOSTAS["ok"] and not _nova_consulta["rede"] and (queue.RESPOSTAS["falhou"] or not falou):
        return
    antes, hoje = data_files.ler_json(MUDAS_FILE, {}) or {}, dates.hoje_br()
    limite = (datetime.strptime(hoje, "%Y-%m-%d") - timedelta(days=MUDAS_DIAS)).date().isoformat()
    novas = {l: v for l, v in antes.items() if l not in lojas and str(v.get("em") or "") >= limite}
    for l in lojas - falou:
        v = antes.get(l) or {}
        novas[l] = {"desde": v.get("desde") or hoje, "vezes": int(v.get("vezes") or 0) + 1, "em": hoje}
    if novas != antes:
        try:
            data_files.gravar_json(MUDAS_FILE, novas)
        except OSError as e:
            settings.log(f"lojas sem resposta: {e}")


def voltou_a_responder(testes):
    """O teste de preço (Encontrar lojas e Testar agora: {nome: resultado}) que tirou o preço do site ou da API: a loja voltou."""
    d = data_files.ler_json(MUDAS_FILE, {}) or {}
    ok = {text.norm(n) for n, st in testes.items() if st.get("exemplo") and st.get("como") in ("site", "paginas", "ofertas_site", "busca_site", "api")}
    if ok & set(d):
        data_files.gravar_json(MUDAS_FILE, {l: v for l, v in d.items() if l not in ok})


def sem_resposta():
    """{nome normalizado da loja: o dia desde quando ela não responde}, a partir da segunda busca seguida. Sem a do marketplace que não
    vem mais pela API (a chave tirada ou a opção desligada) nem tem a busca do site: quem procura nela é a IA, que não passa por
    esta conta."""
    fora = {text.norm(store_list.MARKETPLACES[m]) for m in ("shopee", "aliexpress", "amazon", "mercadolivre") if m not in serpapi.pela_api()}
    fora -= {text.norm(m.get("nome") or "") for m in (data_files.ler_json(stores_direct.LOJAS_SITE, {}) or {}).values() if isinstance(m, dict) and m.get("busca")}
    return {l: v["desde"] for l, v in (data_files.ler_json(MUDAS_FILE, {}) or {}).items() if v.get("vezes", 0) >= MUDAS_VEZES and l not in fora}


def _consultou(item, loja, respondeu):
    CONSULTA[(text.norm(item), text.norm(loja))] = respondeu


def _peso_erro(e):
    return 2 if isinstance(e, TimeoutError) or isinstance(getattr(e, "reason", None), TimeoutError) else 1


def _emudeceu(loja, toda=False):
    """A loja não responde nesta busca. toda: nem deu para perguntar os itens a ela."""
    if toda:
        CONSULTA[("", text.norm(loja))] = False
    if loja not in MUDAS:
        MUDAS.append(loja)
        settings.log(f"{loja} não respondeu; ficam os preços de antes dela")


def _mudo(item, loja):
    """A loja não respondeu pelo item na busca de agora: o preço de antes dela fica."""
    v = CONSULTA.get((text.norm(item), text.norm(loja)))
    return v is False or (v is None and ("", text.norm(loja)) in CONSULTA)


def _ninguem_respondeu(resultado):
    """As lojas foram perguntadas e nenhuma respondeu (a internet caiu, os sites fora do ar)."""
    return bool(MUDAS) and not any(CONSULTA.values()) and not any(p or c.get("ofertas") for c, p in resultado)


def _aviso_mudas(antes=True):
    """[o aviso das lojas que não responderam, o da chave do Instagram que parou de valer]. antes: havia preços de antes."""
    refused = list(keys.recusa_da_chave("instagram").values())
    if not MUDAS:
        return refused
    quem = MUDAS[0] if len(MUDAS) == 1 else ", ".join(MUDAS[:-1]) + " e " + MUDAS[-1]
    return [quem + (" não respondeu." if len(MUDAS) == 1 else " não responderam.") + (" Os preços de antes continuam." if antes else ""), *refused]


def _procurou(item, fonte, como):
    """Anota onde o item foi procurado (só durante o Buscar item). como: achou, nada ou falhou."""
    _consultou(item, fonte, como != "falhou")
    d = _PROCURA.get(text.norm(item))
    if d is not None and all(fonte not in d[k] for k in d):
        d[como].append(fonte)


def guarda_procurados(ia):
    """Grava o que _PROCURA juntou, com o estado da IA no online (ok, falhou, desligada, sem_online, pela_api ou nenhuma)."""
    if not _PROCURA:
        return
    p = data_files.ler_json(PROCURADOS, {}) or {}
    for k, d in _PROCURA.items():
        p.pop(k, None)
        p[k] = dict(d, ia=ia, em=dates.agora())
    data_files.gravar_json(PROCURADOS, dict(list(p.items())[-60:]))
    _PROCURA.clear()
