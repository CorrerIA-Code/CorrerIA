"""O EconomIA: as compras de um item e a lista de compras."""
import json
import re
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

from services import juntar
from data import clean, files, store
from helpers import dates, text
from integrations import apps as integrations_apps, gerencia, memoria
from services import devices, enabled, news
import settings

# ---------------------------------------------------------------------------
# Compras no EconomIA (1.85.0): na ficha de um consumível, o que o EconomIA sabe dele (se está na lista de compras, as
# últimas compras e a Reposição) e os botões Pôr na lista e Repor. O EconomIA 1.47.0 grava share/economia/integracao.json
# (url, ip_url, chave, compras) só com Consumíveis do InventarIA ligado em Opções › Reposição de lá, e responde pelo nome
# do consumível. Daqui só vai o nome (e, no Repor, a duração); nada fica guardado aqui.

def economia_info() -> dict | None:
    try:
        with open(settings.ECONOMIA_ARQ, encoding="utf-8") as f:
            info = json.load(f)
    except (OSError, ValueError):
        return None
    ok = isinstance(info, dict) and info.get("chave") and (info.get("url") or info.get("ip_url")) and str(info.get("compras") or "").startswith("/api/")
    # O EconomIA 1.151.0 diz de quais apps aceita compras (compras_de); um mais velho não diz, e só gravava o arquivo com a chave dos consumíveis
    # ligada
    de = info.get("compras_de") if ok else None
    if de is not None and not (isinstance(de, list) and "InventarIA" in de):
        return None
    return info if ok else None


def economia_on() -> bool:
    return store.STORE.settings.get("consumiveis") is True and economia_info() is not None


def lista_on() -> bool:
    """A lista de compras do EconomIA recebe daqui. Para as peças dos itens, também com Usar consumíveis desligado."""
    return economia_info() is not None


def economia_nota_on() -> bool:
    """O EconomIA (1.158.0 ou mais novo) recebe a nota fiscal para marcar a lista de compras (r_nfce_lista)."""
    return economia_on() and (economia_info() or {}).get("nota") is True


# O que depende de outro app que não está compartilhando diz por quê, no lugar de sumir calado, como o EconomIA faz. A tela mostra no cartão GerencIA
# das Integrações (o Valor de hoje), no Vendido (o recebimento) e na ficha de um consumível (as Compras no EconomIA); as ferramentas e as rotas dizem
# o mesmo.
GERENCIA_DESFAZER = "/api/integracao/desfazer"
GERENCIA_SEM_DEPRECIACAO = "O GerencIA não está compartilhando a depreciação: ligue Somar os bens no GerencIA."
ECONOMIA_NAO_COMPARTILHA = "O EconomIA não está compartilhando: ligue em EconomIA › Opções › Reposição › Consumíveis do InventarIA."
MEMORIA_NAO_COMPARTILHA = "O MemorIA não está compartilhando: ligue em MemorIA › Integrações › InventarIA › Equipamentos do InventarIA."  # O cartão MemorIA diz por quê, como o do GerencIA


def motivos() -> dict:
    """{valor_hoje, receber, compras, memoria}: só os que faltam, cada um com o porquê."""
    out = {}
    if gerencia.gerencia_taxas() is None:
        out["valor_hoje"] = GERENCIA_SEM_DEPRECIACAO if gerencia.gerencia_recebe() else settings.GERENCIA_NAO_COMPARTILHA
    if gerencia.gerencia_recebe() is None:
        out["receber"] = settings.GERENCIA_NAO_COMPARTILHA
    if enabled.consumiveis_enabled() and economia_info() is None:
        out["compras"] = ECONOMIA_NAO_COMPARTILHA
    if memoria.memoria_info() is None:
        out["memoria"] = MEMORIA_NAO_COMPARTILHA
    return out


def economia_pedir(method: str, query: str = "", body: dict | None = None, prazo: float = 8) -> dict:
    info = economia_info()
    if not info:
        raise settings.ApiError(409, ECONOMIA_NAO_COMPARTILHA)
    sem_proxy = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    ultimo = "O EconomIA não respondeu."
    for base in (info.get("url"), info.get("ip_url")):
        if not base:
            continue
        req = urllib.request.Request(str(base).rstrip("/") + info["compras"] + query, method=method,
                                     data=json.dumps(body).encode() if body is not None else None,
                                     headers={"Authorization": "Bearer " + str(info["chave"]), "Content-Type": "application/json", "X-App": "InventarIA"})
        try:
            with sem_proxy.open(req, timeout=prazo) as r:
                out = json.loads(r.read(200_000))
            if isinstance(out, dict):
                return out
        except urllib.error.HTTPError as e:
            try:
                erro = str((json.loads(e.read(20_000)) or {}).get("erro") or "")
            except (ValueError, AttributeError, OSError):
                erro = ""
            if e.code == 400 and erro:
                raise settings.ApiError(400, erro[:300]) from None
            if e.code == 401:
                raise settings.ApiError(409, "O EconomIA recusou. Lá, ligue Mais › Configurações › Opções › Reposição › Consumíveis do InventarIA.") from None
            ultimo = "O EconomIA não aceitou o pedido. Atualize o EconomIA."
        except (OSError, ValueError):
            continue
    raise settings.ApiError(502, ultimo)


def economia_compras(out: dict) -> dict:
    """Só o que a tela usa, limpo (o que vem de outro app não vai direto para a página)."""
    rep = out.get("reposicao") if isinstance(out.get("reposicao"), dict) else None
    dia = lambda v: v if isinstance(v, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", v) else ""  # noqa: E731
    return {"na_lista": out.get("na_lista") is True, "vezes": out.get("vezes") if isinstance(out.get("vezes"), int) and not isinstance(out.get("vezes"), bool) else 0,
            "ultima": dia(out.get("ultima")), "compras": [dia(c) for c in (out.get("compras") or [])[:5] if dia(c)],
            "reposicao": {"texto": str(rep.get("texto") or "")[:60], "proxima": dia(rep.get("proxima")), "na_hora": rep.get("na_hora") is True} if rep else None,
            # 1.86.0 (EconomIA 1.48.0): o item de lá que casou pelo nome parecido, e as listas prontas, para o Pôr na lista perguntar
            "item": " ".join(str(out.get("item") or "").split())[:200],
            "listas": [" ".join(x.split())[:60] for x in (out.get("listas") if isinstance(out.get("listas"), list) else [])[:20] if isinstance(x, str) and x.strip()],
            # 1.203.0 (EconomIA 1.132.0): a lista padrão, onde o primeiro toque do Pôr na lista já põe
            "lista_padrao": " ".join(str(out.get("lista_padrao") or "").split())[:60] if isinstance(out.get("lista_padrao"), str) else "",
            "texto": str(out.get("texto") or "")[:300]}


def economia_consumivel(iid: str) -> dict:
    """O que se põe na lista de compras: um consumível ou, 1.227.0, a pilha de um aparelho ({id: "pilha:cr2032", name: "Pilha CR2032"})
    ou, 1.239.0, uma peça de um item ({id: "peca:coz-001:1a2b3c4d", name: "Filtro de água F123"})."""
    if iid.startswith("peca:"):
        peca = next((p for p in devices.pecas_de_comprar() if p["id"] == iid), None)
        if not peca or not lista_on():
            raise settings.ApiError(404, "Esta peça não está mais no item. Atualize a página.")
        return peca
    pilha = next((p for p in devices.pilhas_de_comprar() if p["id"] == iid), None) if iid.startswith("pilha:") else None
    if pilha and economia_on():
        return pilha
    it = store.STORE.item(iid)
    if not it or not store.STORE.is_cons(it.get("room")) or not economia_on():
        raise settings.ApiError(404, "Consumível não encontrado.")
    return it


# Quem, dos que acabaram ou acabam logo, já está na lista de compras de lá. A pergunta é a de sempre (as compras de um nome), fora da trava do Store,
# com prazo curto, e a resposta vale LISTA_VALE segundos; o Pôr na lista e o Tirar da lista daqui mudam na hora. Sem resposta (o EconomIA fora do ar
# ou sem compartilhar), ninguém está na lista: a tela mostra todos.
LISTA_VALE = 180  # por quanto tempo vale a resposta de um nome, em segundos
LISTA_PRAZO = 3  # o prazo de cada pergunta
LISTA_PAUSA = 60  # sem resposta, quanto esperar para perguntar de novo
_lista = {}  # id: (o nome perguntado, está na lista de compras, quando)
_lista_calado = [None]  # quando o EconomIA deixou de responder; None: respondeu da última vez
_LISTA_LOCK = threading.Lock()
_LISTA_PEDINDO = threading.Lock()  # uma volta por vez: quem chega no meio espera e usa a resposta dela


def consumiveis_acabando(dias: int, hoje=None) -> list:
    """Os consumíveis em uso que já acabaram ou acabam em até `dias` dias (o Dura até ou, 1.226.0, a validade: o fim_de): [{id,
    name, ate}], o que acabou há mais tempo primeiro. Os sem nenhuma das duas e os arquivados não entram."""
    if not enabled.consumiveis_enabled():
        return []
    ate = ((hoje or news.news_today()) + timedelta(days=dias)).isoformat()
    with store.STORE.lock:
        room = store.STORE.consumiveis_room()
        com = [{"id": it["id"], "name": it.get("name") or "", "ate": f} for it in store.STORE.data.get("items") or []
               if room and it.get("room") == room["id"] and not it.get("archived") for f in [dates.fim_de(it)] if f and f <= ate]
    return sorted(com, key=lambda x: (x["ate"], text.fold(x["name"])))


def consumiveis_em_uso() -> list:
    """Os consumíveis que não estão arquivados: [{id, name}], para o carrinho de cada um. E as pilhas dos aparelhos
    associados, também com os consumíveis desligados."""
    with store.STORE.lock:
        room = store.STORE.consumiveis_room() if enabled.consumiveis_enabled() else None
        com = [{"id": it["id"], "name": it.get("name") or ""} for it in store.STORE.data.get("items") or [] if room and it.get("room") == room["id"] and not it.get("archived")]
    return com + devices.pilhas_de_comprar() + devices.pecas_de_comprar()


def _da_lista(itens: list) -> list:
    """Os que a lista de compras aceita agora: as peças, com o EconomIA; os outros, também com Usar consumíveis."""
    cons, tem = economia_on(), lista_on()
    return [it for it in itens if (tem if it["id"].startswith("peca:") else cons)]


def lista_lembrar(it: dict, na: bool, desde: float | None = None):
    """Guarda o que o EconomIA disse de um consumível. desde: quando a pergunta saiu; o Pôr ou o Tirar feito depois dela vale mais."""
    with _LISTA_LOCK:
        v = _lista.get(it["id"])
        if desde is None or not v or v[2] <= desde:
            _lista[it["id"]] = (it["name"], na is True, time.monotonic())


def lista_sabida(itens: list) -> set:
    """Os ids dos que estavam na lista de compras na última resposta (sem perguntar). Vazio com o EconomIA sem compartilhar."""
    itens = _da_lista(itens)
    with _LISTA_LOCK:
        return {it["id"] for it in itens if _lista.get(it["id"], ("", False))[:2] == (it["name"], True)}


def lista_de_todos() -> dict:
    """{na_lista: os ids que estão na lista de compras, na_lista_todos: se a última resposta vale para todos os consumíveis
    em uso (um EconomIA de antes da 1.153.6 só diz dos que estão acabando)}."""
    todos = _da_lista(consumiveis_em_uso())
    with _LISTA_LOCK:
        sabe = all(_lista.get(it["id"], ("",))[0] == it["name"] for it in todos)
    return {"na_lista": sorted(lista_sabida(todos)), "na_lista_todos": bool(todos) and sabe}


def _lista_falta(itens: list) -> list:
    """Os que ainda não têm uma resposta nova. Nenhum com o EconomIA sem compartilhar ou na pausa depois de não responder."""
    itens = _da_lista(itens)
    if not itens or (_lista_calado[0] is not None and time.monotonic() - _lista_calado[0] < LISTA_PAUSA):
        return []
    with _LISTA_LOCK:
        return [it for it in itens if (v := _lista.get(it["id"])) is None or v[0] != it["name"] or time.monotonic() - v[2] > LISTA_VALE]


def _lista_perguntar(it: dict):
    """Pergunta por um nome e lembra a resposta. ApiError se o EconomIA não respondeu; um nome que ele não aceita está fora da lista."""
    desde = time.monotonic()
    try:
        na = economia_pedir("GET", "?nome=" + urllib.parse.quote(it["name"]), prazo=LISTA_PRAZO).get("na_lista") is True
    except settings.ApiError as e:
        if e.status != 400:
            raise
        na = False
    lista_lembrar(it, na, desde)


def _lista_perguntar_todos(itens: list) -> bool:
    """Pergunta por todos de uma vez (o EconomIA 1.153.6). False num de antes, que só responde por um nome."""
    desde = time.monotonic()
    try:
        na = economia_pedir("POST", body={"acao": "na_lista", "nomes": [it["name"] for it in itens[:500]]}, prazo=LISTA_PRAZO).get("na_lista")
    except settings.ApiError as e:
        if e.status != 400:
            raise
        return False
    if not isinstance(na, list):
        return False
    for it in itens[:500]:
        lista_lembrar(it, " ".join(it["name"].split())[:120] in na, desde)
    return True


def lista_conferir(itens: list, todos: list | None = None) -> set:
    """Pergunta ao EconomIA pelos que faltam e devolve os ids dos que estão na lista de compras. O primeiro vai sozinho: sem
    resposta, para ali, esquece as de antes (ninguém some da tela) e só pergunta de novo depois de LISTA_PAUSA segundos.
    Todos, os outros consumíveis em uso, entram quando ele responde por todos de uma vez."""
    with _LISTA_PEDINDO:
        falta, mais = _lista_falta(itens), _lista_falta(todos or itens)
        if falta or mais:
            try:
                if _lista_perguntar_todos(mais or falta):
                    falta = []
                elif falta:
                    _lista_perguntar(falta[0])
            except settings.ApiError as e:
                if _lista_calado[0] is None:
                    settings.log.info("consumíveis acabando: sem saber quem está na lista de compras (%s)", e.msg)
                _lista_calado[0] = time.monotonic()
                with _LISTA_LOCK:
                    _lista.clear()
                return set()
            _lista_calado[0] = None

            def outro(it):
                try:
                    _lista_perguntar(it)
                except settings.ApiError:
                    with _LISTA_LOCK:
                        _lista.pop(it["id"], None)  # sem resposta para este: fica na tela
            with ThreadPoolExecutor(max_workers=4) as ex:
                list(ex.map(outro, falta[1:]))
    return lista_sabida(itens)


def lista_por_tras(itens: list, espera: float = 0):
    """A mesma volta em segundo plano, esperando até `espera` segundos por ela (a ferramenta agora, que o CorrerIA pede a cada
    minuto)."""
    if _lista_falta(itens):
        t = threading.Thread(target=lista_conferir, args=(itens,), daemon=True)
        t.start()
        t.join(espera)


def _compras_juntadas(it: dict, c: dict) -> dict:
    """Com um item que recebeu outros no Juntar, as compras que o EconomIA guarda pelos nomes de antes entram na conta (as de
    outro item de lá: o nome parecido já acha as dele). A lista de compras e a Reposição são as do nome de agora."""
    achou = {text.fold(c["item"])}
    for j in juntar.clean_joined(it.get("joined"))[-5:]:
        if text.fold(j["name"]) in {"", text.fold(it["name"])}:
            continue
        try:
            o = economia_compras(economia_pedir("GET", "?nome=" + urllib.parse.quote(j["name"]), prazo=LISTA_PRAZO))
        except settings.ApiError:
            break
        if o["item"] and text.fold(o["item"]) not in achou:
            achou.add(text.fold(o["item"]))
            c.update(vezes=c["vezes"] + o["vezes"], ultima=max(c["ultima"], o["ultima"]), item=c["item"] or o["item"],
                     compras=sorted({*c["compras"], *o["compras"]}, reverse=True)[:5])
    return c


def _consumivel_pelo_nome(nome) -> dict:
    """O consumível que o EconomIA diz pelo nome, ou pelo de quem foi juntado com ele; o que está em uso primeiro. 404 sem nenhum ou com Usar
    consumíveis desligado."""
    with store.STORE.lock:
        room = store.STORE.consumiveis_room() if enabled.consumiveis_enabled() else None
        achados = clean.pelo_nome([i for i in store.STORE.data["items"] if room and i.get("room") == room["id"]], nome)
    if not achados:
        raise settings.ApiError(404, "Consumível não encontrado.")
    return next((i for i in achados if not i.get("archived")), achados[0])
_COMPRAS_ECO_TRAVA = threading.Lock()
DA_COMPRA = ("dur", "durAt", "validade", "lote", "valAt")


def _compras_do_economia() -> dict:
    d, corte = files.read_json_ok(integrations_apps.COMPRAS_ECO_ARQ, {}), (news.news_today() - timedelta(days=integrations_apps.COMPRAS_ECO_DIAS)).isoformat()
    return {k: v for k, v in (d if isinstance(d, dict) else {}).items() if isinstance(v, dict) and str(v.get("dia") or "") >= corte
            and isinstance(v.get("antes"), dict) and isinstance(v.get("dela"), list)}


def _guarda_compra(iid: str, compra: dict | None = None) -> None:
    """A última compra do EconomIA neste consumível; sem ela, já desfeita."""
    with _COMPRAS_ECO_TRAVA:
        d = {k: v for k, v in _compras_do_economia().items() if k != iid}
        try:
            files.write_json_atomic(integrations_apps.COMPRAS_ECO_ARQ, {**d, iid: compra} if compra else d)
        except OSError as e:
            settings.log.info("A compra do EconomIA não ficou guardada para o Desfazer: %s", e)


def _dia_do_aviso(body) -> str:
    """O dia da compra que o EconomIA manda quando ela chega depois (este app estava fechado). Hoje ou sem data, vazio."""
    em = clean.anexo_dia(body.get("em"))
    return em if em and em < dates.now_iso()[:10] else ""
