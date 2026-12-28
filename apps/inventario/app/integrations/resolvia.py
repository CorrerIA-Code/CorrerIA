"""As tarefas do ResolvIA ligadas aos itens."""
import json
import os
import re
import threading
import time
import unicodedata
from datetime import date, timedelta

from services import juntar
from data import clean, files, store
from helpers import dates, text
from integrations import cronologia, home_assistant
from services import news
import settings

# ---- Tarefas no ResolvIA: com Usar equipamentos ligado no ResolvIA (Mais › Configurações › Integrações ›
# InventarIA de lá, que publica "equipamentos" em share/resolvia/integracao.json), a ficha de cada item mostra as tarefas
# abertas ligadas a ele e cria uma nova. A tarefa entra na lista do Home Assistant (todo.add_item, como o Novo › Tarefa
# do CronologIA) e o evento resolvia_comodo liga a tarefa ao item e ao cômodo no ResolvIA, pelo nome da tarefa (a
# taskKey de lá). Nada muda no ResolvIA nem aqui.
_rv = {"mtime": None, "info": None}
TODO_CREATE, TODO_DUE_DATE = 1, 16


def resolvia_info() -> dict | None:
    try:
        mt = os.path.getmtime(settings.RESOLVIA_ARQ)
    except OSError:
        return None
    if _rv["mtime"] != mt:
        try:
            with open(settings.RESOLVIA_ARQ, encoding="utf-8") as f:
                info = json.load(f)
        except (OSError, ValueError):
            info = None
        _rv.update(mtime=mt, info=info if isinstance(info, dict) else None)
    return _rv["info"]


def resolvia_on() -> bool:
    info = resolvia_info()
    return bool(info) and isinstance(info.get("equipamentos"), dict)


def resolvia_tela() -> str | None:
    """O endereço da
    tela do ResolvIA no navegador (a tela do integracao.json de lá, ResolvIA 2.139.0), para a ficha abrir a janela Novo
    item de lá (<tela>/?novo=item&janela=1&equipamento=<id>). Sem ela (um ResolvIA de antes, ou que nunca foi aberto), None."""
    if not resolvia_on():
        return None
    t = (resolvia_info() or {}).get("tela")
    return t if isinstance(t, str) and re.fullmatch(r"/api/hassio_ingress/[A-Za-z0-9_-]{8,128}", t) else None


def task_key(s) -> str:
    """O nome da tarefa como o ResolvIA guarda (taskKey): sem acentos, minúsculo, um espaço só."""
    t = "".join(ch for ch in unicodedata.normalize("NFD", str(s or "")) if not unicodedata.combining(ch))
    return " ".join(t.lower().split())[:255]


def listas_do_ha(states=None) -> list:
    """As listas de tarefas do Home Assistant que aceitam tarefa nova; prazo: se aceitam data."""
    out = []
    for st in states if states is not None else home_assistant.ha_request("GET", "/states") or []:
        eid, attrs = st.get("entity_id", ""), st.get("attributes") or {}
        f = int(attrs.get("supported_features") or 0)
        if eid.startswith("todo.") and f & TODO_CREATE:
            out.append({"id": eid, "nome": attrs.get("friendly_name") or eid, "cor": None, "prazo": bool(f & TODO_DUE_DATE)})
    return sorted(out, key=lambda x: text.fold(x["nome"]))


def resolvia_listas(states=None) -> list:
    """As listas do Nova tarefa como o ResolvIA mostra: as que ele publica em "listas" (2.57.0 ou mais novo: os nomes e as cores de lá, na ordem de
    lá, sem as desmarcadas em Mais › Listas). Prazo só com Controlar prazos ligado lá e numa lista com prazo. Um ResolvIA de antes: as listas do
    Home Assistant que aceitam tarefa nova."""
    info = resolvia_info() or {}
    prazos = info.get("prazos") is not False
    pub = info.get("listas")
    if isinstance(pub, list):
        out = []
        for x in pub:
            if isinstance(x, dict) and str(x.get("id") or "").startswith("todo.") and len(out) < 200:
                cor = str(x.get("cor") or "")
                # prazo_app (ResolvIA 2.59.0): a list without dates whose deadline the ResolvIA keeps: the date goes in
                # resolvia_comodo, not to Home Assistant (app)
                app = prazos and x.get("prazo_app") is True
                out.append({"id": str(x["id"]), "nome": " ".join(str(x.get("nome") or x["id"]).split())[:80],
                            "cor": cor if re.fullmatch(r"#[0-9a-fA-F]{6}", cor) else None, "prazo": (prazos and x.get("prazo") is True) or app,
                            **({"app": True} if app else {})})
        return out
    sem = set(info.get("sem_prazo") or []) if isinstance(info.get("sem_prazo"), list) else set()
    return [{**x, "prazo": prazos and x["prazo"] and x["id"] not in sem} for x in listas_do_ha(states)]


def _abertas(eid: str) -> list:
    """As tarefas abertas de uma lista do Home Assistant (todo.get_items)."""
    r = home_assistant.ha_request("POST", "/services/todo/get_items?return_response", {"entity_id": eid, "status": ["needs_action"]}) or {}
    return [t for t in ((r.get("service_response") or {}).get(eid) or {}).get("items") or [] if isinstance(t, dict)]


# O item de uma tarefa (e o prazo dela, numa lista sem datas) vai ao ResolvIA num evento do Home Assistant, que se perdia com o ResolvIA fechado. O
# que ele não confirmou no integracao.json dele fica aqui, vale na ficha e vai de novo quando ele voltar.
LIGAR_ARQ = os.path.join(settings.DATA_DIR, "resolvia-ligar.json")
LIGAR_ESPERA = 4  # ao criar uma tarefa, quanto esperar o ResolvIA confirmar, em segundos
LIGAR_CADA, LIGAR_VEZES = 15, 5  # de quantos em quantos segundos mandar de novo, e quantas vezes enquanto o arquivo dele não muda
LIGAR_DIAS = 30
LIGAR_ITENS = 10  # quantos itens o ResolvIA guarda numa tarefa (o MAX_LINKS de lá)
_LIGAR_TRAVA = threading.Lock()


def _ids_da_tarefa(v) -> list:
    """Um id ou uma lista de ids, como o ResolvIA guarda."""
    return [str(x) for x in (v if isinstance(v, list) else [v] if v else [])]


def _ligar_fila() -> list:
    """O que falta o ResolvIA confirmar: [{ev, chave, em, tinha, arq, vezes, recusas}]."""
    fila = files.read_json_ok(LIGAR_ARQ, [])
    return [x for x in fila if isinstance(x, dict) and isinstance(x.get("ev"), dict) and x["ev"].get("entity_id") and x.get("chave")] if isinstance(fila, list) else []


def _do_resolvia(eid: str, chave: str) -> tuple[list, str]:
    """O que o ResolvIA publicou de uma tarefa: (os itens dela, o prazo que ele guarda, numa lista sem datas)."""
    info = resolvia_info() or {}
    links, prazos = (info.get("equipamentos") or {}).get("tarefas") or {}, info.get("prazos_app") or {}
    um = lambda d: (d.get(eid) or {}).get(chave) if isinstance(d, dict) and isinstance(d.get(eid) or {}, dict) else None  # noqa: E731
    return _ids_da_tarefa(um(links)), clean.anexo_dia(um(prazos))


def _falta(x: dict) -> dict:
    """O que ainda vai ao ResolvIA de uma ligação da fila: o evento sem o que ele já tem e, 1.226.2, sem o que alguém mudou lá depois
    (nem o de antes, o tinha, nem o daqui): a volta seguinte punha o daqui de novo por cima. {} quando não falta nada."""
    ev, info = x["ev"], resolvia_info() or {}
    if not isinstance(info.get("equipamentos"), dict):  # fechado, ou abrindo agora: nada a conferir
        return ev
    itens, prazo = _do_resolvia(ev["entity_id"], x["chave"])
    tinha = x["tinha"] if isinstance(x.get("tinha"), dict) else {"itens": [itens], "prazo": [prazo]}  # sem ele: da 1.226.1
    sai = set()
    if set(itens) == set(_ids_da_tarefa(ev.get("equipamento"))) or set(itens) not in [set(_ids_da_tarefa(v)) for v in tinha.get("itens") or []]:
        sai |= {"equipamento", "comodo"}
    if not ev.get("prazo") or prazo == ev["prazo"] or prazo not in (tinha.get("prazo") or []) or info.get("prazos") is False:
        sai.add("prazo")
    return {} if {"equipamento", "prazo"} <= sai else {k: v for k, v in ev.items() if k not in sai}


def _ligou(x: dict) -> bool:
    return not _falta(x)


def _links() -> dict:
    """Os itens daqui de cada tarefa no ResolvIA: {lista: {taskKey: [ids]}}, já com o que ele vai receber."""
    links = ((resolvia_info() or {}).get("equipamentos") or {}).get("tarefas") or {}
    out = {eid: {k: _ids_da_tarefa(v) for k, v in m.items()} for eid, m in (links.items() if isinstance(links, dict) else [])
           if str(eid).startswith("todo.") and isinstance(m, dict)}
    for x in _ligar_fila():
        if "equipamento" in _falta(x):
            out.setdefault(x["ev"]["entity_id"], {})[x["chave"]] = _ids_da_tarefa(x["ev"]["equipamento"])
    return out


def _ligados(eid: str, chave: str) -> list:
    """Os itens daqui ligados a uma tarefa no ResolvIA (pela lista e pela taskKey)."""
    return _links().get(eid, {}).get(chave, [])


def _ligar(eventos: list, espera: float = 0, nova: bool = False) -> bool:
    """Manda ao ResolvIA os itens de cada tarefa, [(lista, a taskKey, o evento)], e guarda até ele confirmar. espera: quantos segundos esperar por
    isso. nova: a tarefa acabou de nascer, e nada da de mesmo nome que esperava vale para ela (ela herdava o prazo). True: confirmou todas."""
    if not eventos:
        return True
    meus = []
    with _LIGAR_TRAVA:
        fila = _ligar_fila()
        for eid, chave, ev in eventos:
            antes = next((x for x in fila if (x["ev"]["entity_id"], x["chave"]) == (eid, chave)), {"ev": {}})
            itens, prazo = _do_resolvia(eid, chave)
            era = antes.get("tinha") if isinstance(antes.get("tinha"), dict) else {}
            # o que ele pode ter agora sem ninguém ter mexido lá: o de antes, o que já foi mandado e, numa tarefa nova, nada
            mandado = antes["ev"].get("equipamento")
            tinha = {"itens": [*(era.get("itens") or []), *([_ids_da_tarefa(mandado)] if mandado else []), itens, *([[]] if nova else [])][-6:],
                     "prazo": [*(era.get("prazo") or []), antes["ev"].get("prazo") or prazo, prazo, *([""] if nova else [])][-6:]}
            meus.append({"ev": ev if nova else {**antes["ev"], **ev}, "chave": chave, "em": dates.now_iso()[:10], "tinha": tinha, "arq": None, "vezes": 0})
            fila = [x for x in fila if x is not antes]
        files.write_json_atomic(LIGAR_ARQ, fila + meus)
    try:
        for x in meus:
            home_assistant.ha_request("POST", "/events/resolvia_comodo", x["ev"])
    except settings.ApiError as e:
        settings.log.info("ResolvIA: a ligação com os itens vai depois: %s", e.msg)
        return False
    fim = time.monotonic() + espera
    while espera and not all(map(_ligou, meus)) and time.monotonic() < fim:
        time.sleep(0.2)
    certo = all(map(_ligou, meus))
    _ligar_tira()
    return certo


def _ligar_tira() -> int:
    """Tira da fila o que o ResolvIA confirmou ou passou de LIGAR_DIAS dias. Devolve quantas ficam."""
    corte = (news.news_today() - timedelta(days=LIGAR_DIAS)).isoformat()
    with _LIGAR_TRAVA:
        fila = _ligar_fila()
        fica = [x for x in fila if str(x.get("em") or "") >= corte and not _ligou(x)]
        if len(fica) != len(fila):
            files.write_json_atomic(LIGAR_ARQ, fica)
    return len(fica)


def _sem_a_lista(eid: str) -> bool:
    """A lista foi apagada no Home Assistant? Uma indisponível ainda existe."""
    try:
        home_assistant.ha_request("GET", f"/states/{eid}")
    except settings.ApiError as e:
        return str(e.tecnico or "").startswith("404")
    return False


def _na_fila(x: dict, novo: dict | None) -> None:
    """Troca uma ligação da fila; sem a nova, ela sai."""
    with _LIGAR_TRAVA:
        files.write_json_atomic(LIGAR_ARQ, [z for z in (novo if y == x else y for y in _ligar_fila()) if z])


def ligar_de_novo() -> int:
    """Uma volta do ligar_loop: o que falta vai de novo quando o arquivo do ResolvIA muda (ele voltou), até LIGAR_VEZES vezes. O prazo de uma tarefa
    que não está mais aberta não vai. Devolve quantas faltam. A ligação que ele não aceita (o arquivo dele mudou LIGAR_VEZES vezes depois do
    envio, sem ela) sai, em vez de ir a cada volta por 30 dias; e uma lista que não responde só segura as ligações dela (as de uma lista apagada
    saem)."""
    if not _ligar_fila() or not _ligar_tira() or not resolvia_on():
        return len(_ligar_fila())
    arq, abertas = _rv["mtime"], {}
    for x in _ligar_fila():
        eid, vezes, recusas = x["ev"]["entity_id"], x.get("vezes") or 0, x.get("recusas") or 0
        if x.get("arq") != arq:
            recusas, vezes = recusas + (x.get("arq") is not None), 0
        if recusas >= LIGAR_VEZES:
            settings.log.info("ResolvIA: a ligação com os itens não foi aceita: %s", eid)
            _na_fila(x, None)
            continue
        if vezes >= LIGAR_VEZES:
            continue
        ev, vai = dict(x["ev"]), _falta(x)
        if vai.get("prazo"):
            if eid not in abertas:
                try:
                    abertas[eid] = {task_key(t.get("summary")) for t in _abertas(eid)}
                except settings.ApiError:
                    abertas[eid] = "apagada" if _sem_a_lista(eid) else None
            if not isinstance(abertas[eid], set):
                if abertas[eid]:
                    _na_fila(x, None)
                continue
            if x["chave"] not in abertas[eid]:
                ev.pop("prazo"), vai.pop("prazo")
        if vai.keys() & {"equipamento", "prazo"}:
            home_assistant.ha_request("POST", "/events/resolvia_comodo", vai)
        _na_fila(x, {**x, "ev": ev, "arq": arq, "vezes": vezes + 1, "recusas": recusas})
    return _ligar_tira()


def ligar_loop() -> None:
    while True:
        time.sleep(LIGAR_CADA)
        try:
            ligar_de_novo()
        except (settings.ApiError, OSError, ValueError) as e:
            settings.log.info("ResolvIA: a ligação com os itens vai depois: %s", e)


def resolvia_tarefas(item_id: str) -> list:
    """As tarefas abertas ligadas ao item no ResolvIA: {lista, nome_lista, tarefa, prazo, uid?, iguais?, cal?, ev?}, as com
    prazo primeiro (cal e ev: uma tarefa que o CronologIA leva ao ResolvIA, 1.174.0).
    No ResolvIA, as tarefas de mesmo nome numa lista são uma só (a taskKey guarda os pontos, o cômodo e os equipamentos):
    aparecem uma vez, com quantas há (iguais) quando há mais de uma, e o prazo mais perto."""
    links = _links()
    ids = {item_id, *(j["id"] for j in juntar.clean_joined((store.STORE.item(item_id) or {}).get("joined")))}  # E os de quem o Juntar pôs nele
    nomes, out, espelho = None, [], None
    vai = {(x["ev"]["entity_id"], x["chave"]): _falta(x).get("prazo") or "" for x in _ligar_fila()}
    for eid, mapa in links.items():
        chaves = {k for k in mapa if ids.intersection(mapa[k])}
        if not chaves:
            continue
        if nomes is None:  # os nomes do ResolvIA; uma lista desmarcada lá, o do Home Assistant
            nomes = {**{x["id"]: x["nome"] for x in listas_do_ha()}, **{x["id"]: x["nome"] for x in resolvia_listas([])}}
        vistas = {}
        try:
            tarefas = _abertas(eid)
        except settings.ApiError:
            if _sem_a_lista(eid):  # A ficha inteira dava erro com uma lista apagada
                continue
            raise
        for t in tarefas:
            k = task_key(t.get("summary"))
            if k not in chaves:
                continue
            prazo = str(t.get("due") or "")[:10] or vai.get((eid, k)) or _do_resolvia(eid, k)[1]  # O de uma lista sem datas
            if k in vistas:
                x = vistas[k]
                x["iguais"] = x.get("iguais", 1) + 1
                if prazo and (not x["prazo"] or prazo < x["prazo"]):
                    x["prazo"] = prazo
                continue
            vistas[k] = {"lista": eid, "nome_lista": nomes.get(eid, eid), "tarefa": str(t.get("summary") or ""), "prazo": prazo}
            uid = str(t.get("uid") or "")
            if uid:  # O ResolvIA abre a janela da tarefa por ele, e o Concluir a marca por ele
                vistas[k]["uid"] = uid
                # Uma manutenção ou rotina do CronologIA: o calendário e o evento de lá, para abrir o Editar dela
                if espelho is None:
                    espelho = cronologia.cronologia_espelho()
                vistas[k].update((espelho.get(eid) or {}).get(uid) or {})
            out.append(vistas[k])
    return sorted(out, key=lambda x: (not x["prazo"], x["prazo"], text.fold(x["tarefa"])))


def resolvia_consertos(item_id: str) -> list:
    """Quem consertou este item, quanto cobrou e até quando vai a garantia do
    serviço, do mais novo para o mais antigo. Vem do integracao.json de lá (`consertos`, só com o Quem consertou ligado)."""
    if not resolvia_on() or not item_id:
        return []
    dia = lambda v: v if isinstance(v, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", v) else ""
    todos = (resolvia_info() or {}).get("consertos")
    out = []
    for c in todos if isinstance(todos, list) else []:
        if not isinstance(c, dict) or item_id not in (c.get("itens") or []) or not dia(c.get("data")):
            continue
        fone = c.get("fone") if isinstance(c.get("fone"), str) and re.fullmatch(r"\d{10,15}", c["fone"]) else ""
        valor = c.get("valor")
        out.append({"nome": str(c.get("nome") or "")[:60], "oque": str(c.get("oque") or "")[:200], "data": c["data"], "garantia": dia(c.get("garantia")),
                    "valor": valor if isinstance(valor, (int, float)) and not isinstance(valor, bool) and valor > 0 else None, "fone": fone})
    return sorted(out, key=lambda c: c["data"], reverse=True)


def resolvia_nova(body: dict, user=None) -> dict:
    if not resolvia_on():
        raise settings.ApiError(409, "Ligue Usar equipamentos no ResolvIA para criar tarefas daqui.")
    with store.STORE.lock:
        it = next((i for i in store.STORE.data["items"] if i.get("id") == body.get("item")), None)
        it = dict(it) if it else None
    if not it:
        raise settings.ApiError(404, "Item não encontrado.")
    tarefa = " ".join(str(body.get("tarefa") or "").split())[:255]
    if not tarefa:
        raise settings.ApiError(400, "Dê um nome à tarefa.")
    lista = next((x for x in resolvia_listas() if x["id"] == body.get("lista")), None)
    if not lista:
        raise settings.ApiError(400, "Escolha uma lista do ResolvIA.")
    prazo = str(body.get("prazo") or "")
    if prazo:
        try:
            date.fromisoformat(prazo)
        except ValueError:
            raise settings.ApiError(400, "Prazo inválido.") from None
        if (resolvia_info() or {}).get("prazos") is False:
            raise settings.ApiError(400, "Controlar prazos está desligado no ResolvIA.")
        if not lista["prazo"]:
            raise settings.ApiError(400, "Essa lista não aceita prazo.")
    # já há uma aberta com esse nome na lista: no ResolvIA é a mesma tarefa (a taskKey), então não cria outra igual e
    # este item entra junto dos que já estavam ligados a ela (antes, a nova trocava os equipamentos da que existia)
    chave = task_key(tarefa)
    existe = next((t for t in _abertas(lista["id"]) if task_key(t.get("summary")) == chave), None)
    equips = [it["id"]]
    if existe:
        tarefa = str(existe.get("summary") or tarefa)
        antes = _ligados(lista["id"], chave)
        if it["id"] not in antes and len(antes) >= LIGAR_ITENS:
            raise settings.ApiError(409, f"Essa tarefa já tem {LIGAR_ITENS} itens, o limite do ResolvIA. Dê outro nome à tarefa nova.")
        equips = antes + ([] if it["id"] in antes else [it["id"]])
    else:
        no_ha = prazo and not lista.get("app")
        home_assistant.ha_request("POST", "/services/todo/add_item", {"entity_id": lista["id"], "item": tarefa, **({"due_date": prazo} if no_ha else {})})
    ev = {"entity_id": lista["id"], "tarefa": tarefa, "equipamento": equips if len(equips) > 1 else equips[0], "origem": "InventarIA"}
    if prazo and lista.get("app") and not existe:  # o ResolvIA guarda o prazo dessa lista
        ev["prazo"] = prazo
    with store.STORE.lock:
        sala = {i.get("id"): i.get("room") for i in store.STORE.data["items"] if i.get("id") in equips}
    comodos = list(dict.fromkeys(sala[e] for e in equips if sala.get(e)))
    if comodos:
        ev["comodo"] = comodos if len(comodos) > 1 else comodos[0]
    ligada = _ligar([(lista["id"], chave, ev)], LIGAR_ESPERA, not existe)  # sem a confirmação, a tarefa já está na lista e a ligação vai depois
    settings.log.info("tarefa no ResolvIA: %s em %s (%s)%s%s", tarefa, lista["id"], it["id"], " (já existia)" if existe else "", f" por {user}" if user else "")
    return {"ok": True, "tarefa": tarefa, "lista": lista["id"], "nome_lista": lista["nome"], "ligada": ligada, "ja_existia": bool(existe),
            **({"prazo_depois": True} if ev.get("prazo") and not ligada else {})}


def resolvia_concluir(body: dict, user=None) -> dict:
    """Marca como concluída uma das tarefas
    abertas ligadas ao item (todo.update_item, status completed), pelo uid ou, sem ele, pelo nome. Só uma tarefa que o
    resolvia_tarefas mostra: a lista e a tarefa vêm dele. A repetição e os pontos são do ResolvIA, que vê a mudança."""
    if not resolvia_on():
        raise settings.ApiError(409, "Ligue Usar equipamentos no ResolvIA para ver as tarefas daqui.")
    item = str(body.get("item") or "")
    lista, uid, nome = str(body.get("lista") or ""), str(body.get("uid") or ""), str(body.get("tarefa") or "")
    t = next((x for x in resolvia_tarefas(item) if x["lista"] == lista and ((uid and x.get("uid") == uid) or (not uid and x["tarefa"] == nome))), None)
    if not t:
        raise settings.ApiError(404, "Essa tarefa não está mais aberta.")
    home_assistant.ha_request("POST", "/services/todo/update_item", {"entity_id": lista, "item": t.get("uid") or t["tarefa"], "status": "completed"})
    settings.log.info("tarefa concluída no ResolvIA: %s em %s (%s)%s", t["tarefa"], lista, item, f" por {user}" if user else "")
    return {"ok": True, "tarefa": t["tarefa"], "nome_lista": t["nome_lista"]}
