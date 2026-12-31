"""As tarefas do ResolvIA ligadas aos itens."""
import json
import os
import re
import threading
import time
import unicodedata
from datetime import date, timedelta

from shared.text_sizes import NAME, TEXT
from services import merge_rules
from data import clean, files, store
from helpers import dates, text_inventaria as text
from integrations import cronologia, home_assistant
from services import news
import settings

# As tarefas no ResolvIA. Com Usar equipamentos ligado lá (que publica "equipamentos" em share/resolvia/integracao.json), a ficha de cada
# item mostra as tarefas abertas ligadas a ele e cria uma nova: ela entra na lista do Home Assistant (todo.add_item), e o evento
# resolvia_comodo liga a tarefa ao item e ao cômodo no ResolvIA, pelo nome dela (a taskKey de lá).
_rv = {"mtime": None, "info": None}
TODO_CREATE, TODO_DUE_DATE = 1, 16


def resolvia_info() -> dict | None:
    try:
        mt = os.path.getmtime(settings.RESOLVIA_FILE)
    except OSError:
        return None
    if _rv["mtime"] != mt:
        try:
            with open(settings.RESOLVIA_FILE, encoding="utf-8") as f:
                info = json.load(f)
        except (OSError, ValueError):
            info = None
        _rv.update(mtime=mt, info=info if isinstance(info, dict) else None)
    return _rv["info"]


def resolvia_on() -> bool:
    info = resolvia_info()
    return bool(info) and isinstance(info.get("equipamentos"), dict)


def resolvia_screen() -> str | None:
    """O endereço da tela do ResolvIA no navegador (a tela do integracao.json de lá), para a ficha abrir a janela Novo item dele
    (<tela>/?novo=item&janela=1&equipamento=<id>). None quando ele não diz ou nunca foi aberto."""
    if not resolvia_on():
        return None
    t = (resolvia_info() or {}).get("tela")
    return t if isinstance(t, str) and re.fullmatch(r"/api/hassio_ingress/[A-Za-z0-9_-]{8,128}", t) else None


def task_key(s) -> str:
    """O nome da tarefa como o ResolvIA guarda (taskKey): sem acentos, minúsculo, um espaço só."""
    t = "".join(ch for ch in unicodedata.normalize("NFD", str(s or "")) if not unicodedata.combining(ch))
    return " ".join(t.lower().split())[:255]


def lists_from_ha(states=None) -> list:
    """As listas de tarefas do Home Assistant que aceitam tarefa nova; prazo: se aceitam data."""
    out = []
    for st in states if states is not None else home_assistant.ha_request("GET", "/states") or []:
        eid, attrs = st.get("entity_id", ""), st.get("attributes") or {}
        f = int(attrs.get("supported_features") or 0)
        if eid.startswith("todo.") and f & TODO_CREATE:
            out.append({"id": eid, "nome": attrs.get("friendly_name") or eid, "cor": None, "prazo": bool(f & TODO_DUE_DATE)})
    return sorted(out, key=lambda x: text.fold(x["nome"]))


def resolvia_lists(states=None) -> list:
    """As listas do Nova tarefa como o ResolvIA mostra: as que ele publica em "listas" (os nomes, as cores e a ordem de lá, sem as
    desmarcadas em Mais › Listas). Prazo só com Controlar prazos ligado lá e numa lista com prazo. Sem "listas": as do Home Assistant que
    aceitam tarefa nova."""
    info = resolvia_info() or {}
    due_dates = info.get("prazos") is not False
    pub = info.get("listas")
    if isinstance(pub, list):
        out = []
        for x in pub:
            if isinstance(x, dict) and str(x.get("id") or "").startswith("todo.") and len(out) < 200:
                color = str(x.get("cor") or "")
                # prazo_app: a list without dates whose deadline the ResolvIA keeps: the date goes in resolvia_comodo, not to Home Assistant
                # (app)
                app = due_dates and x.get("prazo_app") is True
                out.append({"id": str(x["id"]), "nome": " ".join(str(x.get("nome") or x["id"]).split())[:80],
                            "cor": color if re.fullmatch(r"#[0-9a-fA-F]{6}", color) else None, "prazo": (due_dates and x.get("prazo") is True) or app,
                            **({"app": True} if app else {})})
        return out
    without = set(info.get("sem_prazo") or []) if isinstance(info.get("sem_prazo"), list) else set()
    return [{**x, "prazo": due_dates and x["prazo"] and x["id"] not in without} for x in lists_from_ha(states)]


def _open_ones(eid: str) -> list:
    """As tarefas abertas de uma lista do Home Assistant (todo.get_items)."""
    r = home_assistant.ha_request("POST", "/services/todo/get_items?return_response", {"entity_id": eid, "status": ["needs_action"]}) or {}
    return [t for t in ((r.get("service_response") or {}).get(eid) or {}).get("items") or [] if isinstance(t, dict)]


# O item de uma tarefa (e o prazo dela, numa lista sem datas) vai ao ResolvIA num evento do Home Assistant, que se perde com o ResolvIA
# fechado. O que ele não confirmou no integracao.json dele fica aqui, vale na ficha e vai de novo quando ele voltar.
LINK_FILE = os.path.join(settings.DATA_DIR, "resolvia-ligar.json")
LINK_WAIT = 4  # ao criar uma tarefa, quanto esperar o ResolvIA confirmar, em segundos
LINK_EVERY, LINK_TIMES = 15, 5  # de quantos em quantos segundos mandar de novo, e quantas vezes enquanto o arquivo dele não muda
LINK_DAYS = 30
LINK_ITEMS = 10  # quantos itens o ResolvIA de antes da 2.212.0 guarda numa tarefa; dela em diante, quantos forem
_LINK_LOCK = threading.Lock()


def _task_ids(v) -> list:
    """Um id ou uma lista de ids, como o ResolvIA guarda."""
    return [str(x) for x in (v if isinstance(v, list) else [v] if v else [])]


def _link_queue() -> list:
    """O que falta o ResolvIA confirmar: [{ev, chave, em, tinha, arq, vezes, recusas}]."""
    queue = files.read_json_ok(LINK_FILE, [])
    return [x for x in queue if isinstance(x, dict) and isinstance(x.get("ev"), dict) and x["ev"].get("entity_id") and x.get("chave")] if isinstance(queue, list) else []


def _of_resolvia(eid: str, key: str) -> tuple[list, str]:
    """O que o ResolvIA publicou de uma tarefa: (os itens dela, o prazo que ele guarda, numa lista sem datas)."""
    info = resolvia_info() or {}
    links, due_dates = (info.get("equipamentos") or {}).get("tarefas") or {}, info.get("prazos_app") or {}
    one = lambda d: (d.get(eid) or {}).get(key) if isinstance(d, dict) and isinstance(d.get(eid) or {}, dict) else None  # noqa: E731
    return _task_ids(one(links)), clean.attachment_day(one(due_dates))


def _missing(x: dict) -> dict:
    """O que ainda vai ao ResolvIA de uma ligação da fila: o evento sem o que ele já tem e sem o que alguém mudou lá depois (o que não é o
    de antes, o tinha, nem o daqui), para não pôr o daqui por cima. {} quando não falta nada."""
    ev, info = x["ev"], resolvia_info() or {}
    if not isinstance(info.get("equipamentos"), dict):  # fechado, ou abrindo agora: nada a conferir
        return ev
    items, due_date = _of_resolvia(ev["entity_id"], x["chave"])
    had = x["tinha"] if isinstance(x.get("tinha"), dict) else {"itens": [items], "prazo": [due_date]}  # sem o tinha: uma ligação guardada no formato antigo
    leaves = set()
    if set(items) == set(_task_ids(ev.get("equipamento"))) or set(items) not in [set(_task_ids(v)) for v in had.get("itens") or []]:
        leaves |= {"equipamento", "comodo"}
    if not ev.get("prazo") or due_date == ev["prazo"] or due_date not in (had.get("prazo") or []) or info.get("prazos") is False:
        leaves.add("prazo")
    return {} if {"equipamento", "prazo"} <= leaves else {k: v for k, v in ev.items() if k not in leaves}


def _linked(x: dict) -> bool:
    return not _missing(x)


def _links() -> dict:
    """Os itens daqui de cada tarefa no ResolvIA: {lista: {taskKey: [ids]}}, já com o que ele vai receber."""
    links = ((resolvia_info() or {}).get("equipamentos") or {}).get("tarefas") or {}
    out = {eid: {k: _task_ids(v) for k, v in m.items()} for eid, m in (links.items() if isinstance(links, dict) else [])
           if str(eid).startswith("todo.") and isinstance(m, dict)}
    for x in _link_queue():
        if "equipamento" in _missing(x):
            out.setdefault(x["ev"]["entity_id"], {})[x["chave"]] = _task_ids(x["ev"]["equipamento"])
    return out


def _enabled_items(eid: str, key: str) -> list:
    """Os itens daqui ligados a uma tarefa no ResolvIA (pela lista e pela taskKey)."""
    return _links().get(eid, {}).get(key, [])


def _enable(events: list, waits: float = 0, new_one: bool = False) -> bool:
    """Manda ao ResolvIA os itens de cada tarefa, [(lista, a taskKey, o evento)], e guarda até ele confirmar. espera: quantos segundos
    esperar por isso. nova: a tarefa acabou de nascer, e o que esperava por uma de mesmo nome (o prazo) não vale para ela. True:
    confirmou todas."""
    if not events:
        return True
    mine_list = []
    with _LINK_LOCK:
        queue = _link_queue()
        for eid, key, ev in events:
            before = next((x for x in queue if (x["ev"]["entity_id"], x["chave"]) == (eid, key)), {"ev": {}})
            items, due_date = _of_resolvia(eid, key)
            was = before.get("tinha") if isinstance(before.get("tinha"), dict) else {}
            # o que ele pode ter agora sem ninguém ter mexido lá: o de antes, o que já foi mandado e, numa tarefa nova, nada
            was_sent = before["ev"].get("equipamento")
            had = {"itens": [*(was.get("itens") or []), *([_task_ids(was_sent)] if was_sent else []), items, *([[]] if new_one else [])][-6:],
                     "prazo": [*(was.get("prazo") or []), before["ev"].get("prazo") or due_date, due_date, *([""] if new_one else [])][-6:]}
            mine_list.append({"ev": ev if new_one else {**before["ev"], **ev}, "chave": key, "em": dates.now_iso()[:10], "tinha": had, "arq": None, "vezes": 0})
            queue = [x for x in queue if x is not before]
        files.write_json_atomic(LINK_FILE, queue + mine_list)
    try:
        for x in mine_list:
            home_assistant.ha_request("POST", "/events/resolvia_comodo", x["ev"])
    except settings.ApiError as e:
        settings.log.info("ResolvIA: a ligação com os itens vai depois: %s", e.msg)
        return False
    end = time.monotonic() + waits
    while waits and not all(map(_linked, mine_list)) and time.monotonic() < end:
        time.sleep(0.2)
    correct = all(map(_linked, mine_list))
    _link_remove()
    return correct


def _link_remove() -> int:
    """Tira da fila o que o ResolvIA confirmou ou passou de LINK_DAYS dias. Devolve quantas ficam."""
    cutoff = (news.news_today() - timedelta(days=LINK_DAYS)).isoformat()
    with _LINK_LOCK:
        queue = _link_queue()
        stays = [x for x in queue if str(x.get("em") or "") >= cutoff and not _linked(x)]
        if len(stays) != len(queue):
            files.write_json_atomic(LINK_FILE, stays)
    return len(stays)


def _without_the_list(eid: str) -> bool:
    """A lista foi apagada no Home Assistant? Uma indisponível ainda existe."""
    try:
        home_assistant.ha_request("GET", f"/states/{eid}")
    except settings.ApiError as e:
        return str(e.technical or "").startswith("404")
    return False


def _in_queue(x: dict, new_item: dict | None) -> None:
    """Troca uma ligação da fila; sem a nova, ela sai."""
    with _LINK_LOCK:
        files.write_json_atomic(LINK_FILE, [z for z in (new_item if y == x else y for y in _link_queue()) if z])


def link_again() -> int:
    """Uma volta do link_loop: o que falta vai de novo quando o arquivo do ResolvIA muda (ele voltou), até LINK_TIMES vezes; depois disso,
    a ligação que ele não aceita sai. O prazo de uma tarefa que não está mais aberta não vai. Uma lista que não responde só segura as
    ligações dela; as de uma lista apagada saem. Devolve quantas faltam."""
    if not _link_queue() or not _link_remove() or not resolvia_on():
        return len(_link_queue())
    file, open_ones = _rv["mtime"], {}
    for x in _link_queue():
        eid, times, refusals = x["ev"]["entity_id"], x.get("vezes") or 0, x.get("recusas") or 0
        if x.get("arq") != file:
            refusals, times = refusals + (x.get("arq") is not None), 0
        if refusals >= LINK_TIMES:
            settings.log.info("ResolvIA: a ligação com os itens não foi aceita: %s", eid)
            _in_queue(x, None)
            continue
        if times >= LINK_TIMES:
            continue
        ev, goes = dict(x["ev"]), _missing(x)
        if goes.get("prazo"):
            if eid not in open_ones:
                try:
                    open_ones[eid] = {task_key(t.get("summary")) for t in _open_ones(eid)}
                except settings.ApiError:
                    open_ones[eid] = "apagada" if _without_the_list(eid) else None
            if not isinstance(open_ones[eid], set):
                if open_ones[eid]:
                    _in_queue(x, None)
                continue
            if x["chave"] not in open_ones[eid]:
                ev.pop("prazo"), goes.pop("prazo")
        if goes.keys() & {"equipamento", "prazo"}:
            home_assistant.ha_request("POST", "/events/resolvia_comodo", goes)
        _in_queue(x, {**x, "ev": ev, "arq": file, "vezes": times + 1, "recusas": refusals})
    return _link_remove()


def link_loop() -> None:
    while True:
        time.sleep(LINK_EVERY)
        try:
            link_again()
        except (settings.ApiError, OSError, ValueError) as e:
            settings.log.info("ResolvIA: a ligação com os itens vai depois: %s", e)


def resolvia_tasks(item_id: str) -> list:
    """As tarefas abertas ligadas ao item no ResolvIA: {lista, nome_lista, tarefa, prazo, uid?, iguais?, cal?, ev?}, as com prazo primeiro
    (cal e ev: uma tarefa que o CronologIA leva ao ResolvIA). Lá, as tarefas de mesmo nome numa lista são uma só (a taskKey): aparecem
    uma vez, com quantas há (iguais) e o prazo mais perto."""
    links = _links()
    ids = {item_id, *(j["id"] for j in merge_rules.clean_joined((store.STORE.item(item_id) or {}).get("joined")))}  # E os de quem o Juntar pôs nele
    names, out, mirror = None, [], None
    goes = {(x["ev"]["entity_id"], x["chave"]): _missing(x).get("prazo") or "" for x in _link_queue()}
    for eid, map_data in links.items():
        keys = {k for k in map_data if ids.intersection(map_data[k])}
        if not keys:
            continue
        if names is None:  # os nomes do ResolvIA; uma lista desmarcada lá, o do Home Assistant
            names = {**{x["id"]: x["nome"] for x in lists_from_ha()}, **{x["id"]: x["nome"] for x in resolvia_lists([])}}
        sights = {}
        try:
            tasks = _open_ones(eid)
        except settings.ApiError:
            if _without_the_list(eid):  # uma lista apagada não pode derrubar a ficha inteira
                continue
            raise
        for t in tasks:
            k = task_key(t.get("summary"))
            if k not in keys:
                continue
            due_date = str(t.get("due") or "")[:10] or goes.get((eid, k)) or _of_resolvia(eid, k)[1]  # O de uma lista sem datas
            if k in sights:
                x = sights[k]
                x["iguais"] = x.get("iguais", 1) + 1
                if due_date and (not x["prazo"] or due_date < x["prazo"]):
                    x["prazo"] = due_date
                continue
            sights[k] = {"lista": eid, "nome_lista": names.get(eid, eid), "tarefa": str(t.get("summary") or ""), "prazo": due_date}
            uid = str(t.get("uid") or "")
            if uid:  # O ResolvIA abre a janela da tarefa por ele, e o Concluir a marca por ele
                sights[k]["uid"] = uid
                # Uma manutenção ou rotina do CronologIA: o calendário e o evento de lá, para abrir o Editar dela
                if mirror is None:
                    mirror = cronologia.cronologia_mirror()
                sights[k].update((mirror.get(eid) or {}).get(uid) or {})
            out.append(sights[k])
    return sorted(out, key=lambda x: (not x["prazo"], x["prazo"], text.fold(x["tarefa"])))


def resolvia_repairs(item_id: str) -> list:
    """Quem consertou este item, quanto cobrou e até quando vai a garantia do
    serviço, do mais novo para o mais antigo. Vem do integracao.json de lá (`consertos`, só com o Quem consertou ligado)."""
    if not resolvia_on() or not item_id:
        return []
    day = lambda v: v if isinstance(v, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", v) else ""
    all_items = (resolvia_info() or {}).get("consertos")
    out = []
    for c in all_items if isinstance(all_items, list) else []:
        if not isinstance(c, dict) or item_id not in (c.get("itens") or []) or not day(c.get("data")):
            continue
        phone_num = c.get("fone") if isinstance(c.get("fone"), str) and re.fullmatch(r"\d{10,15}", c["fone"]) else ""
        whole = c["zap"] if isinstance(c.get("zap"), str) and re.fullmatch(r"\d{8,15}", c["zap"]) else ""  # com o código do país, do ResolvIA 2.212.0 em diante
        if phone_num and not whole and len(phone_num) <= 11:
            whole = "55" + phone_num  # um ResolvIA de antes, que só guardava o do Brasil assim
        value = c.get("valor")
        out.append({"nome": str(c.get("nome") or "")[:NAME], "oque": str(c.get("oque") or "")[:TEXT], "data": c["data"], "garantia": day(c.get("garantia")),
                    "valor": value if isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0 else None, "fone": phone_num, "zap": whole or phone_num})
    return sorted(out, key=lambda c: c["data"], reverse=True)


def _keeps_only_ten() -> bool:
    """O ResolvIA instalado é de antes da 2.212.0, que cortava do 11º item em diante? Sem a versão no arquivo, também."""
    return tuple(int(n) for n in re.findall(r"\d+", str((resolvia_info() or {}).get("versao") or ""))[:2]) < (2, 212)


def resolvia_new(body: dict, user=None) -> dict:
    if not resolvia_on():
        raise settings.ApiError(409, "Ligue Usar equipamentos no ResolvIA para criar tarefas daqui.")
    with store.STORE.lock:
        it = next((i for i in store.STORE.data["items"] if i.get("id") == body.get("item")), None)
        it = dict(it) if it else None
    if not it:
        raise settings.ApiError(404, "Item não encontrado.")
    task = " ".join(str(body.get("tarefa") or "").split())[:255]
    if not task:
        raise settings.ApiError(400, "Dê um nome à tarefa.")
    item_list = next((x for x in resolvia_lists() if x["id"] == body.get("lista")), None)
    if not item_list:
        raise settings.ApiError(400, "Escolha uma lista do ResolvIA.")
    due_date = str(body.get("prazo") or "")
    if due_date:
        try:
            date.fromisoformat(due_date)
        except ValueError:
            raise settings.ApiError(400, "Prazo inválido.") from None
        if (resolvia_info() or {}).get("prazos") is False:
            raise settings.ApiError(400, "Controlar prazos está desligado no ResolvIA.")
        if not item_list["prazo"]:
            raise settings.ApiError(400, "Essa lista não aceita prazo.")
    # já há uma aberta com esse nome na lista: no ResolvIA é a mesma tarefa (a taskKey), então não cria outra igual e este item entra junto
    # dos que já estavam ligados a ela
    key = task_key(task)
    exists = next((t for t in _open_ones(item_list["id"]) if task_key(t.get("summary")) == key), None)
    equips = [it["id"]]
    if exists:
        task = str(exists.get("summary") or task)
        before = _enabled_items(item_list["id"], key)
        if it["id"] not in before and len(before) >= LINK_ITEMS and _keeps_only_ten():
            raise settings.ApiError(409, f"Essa tarefa já tem {LINK_ITEMS} itens, o limite do ResolvIA que está instalado. Atualize o ResolvIA ou dê outro nome à tarefa nova.")
        equips = before + ([] if it["id"] in before else [it["id"]])
    else:
        in_ha = due_date and not item_list.get("app")
        home_assistant.ha_request("POST", "/services/todo/add_item", {"entity_id": item_list["id"], "item": task, **({"due_date": due_date} if in_ha else {})})
    ev = {"entity_id": item_list["id"], "tarefa": task, "equipamento": equips if len(equips) > 1 else equips[0], "origem": "InventarIA"}
    if due_date and item_list.get("app") and not exists:  # o ResolvIA guarda o prazo dessa lista
        ev["prazo"] = due_date
    with store.STORE.lock:
        living_room = {i.get("id"): i.get("room") for i in store.STORE.data["items"] if i.get("id") in equips}
    rooms = list(dict.fromkeys(living_room[e] for e in equips if living_room.get(e)))
    if rooms:
        ev["comodo"] = rooms if len(rooms) > 1 else rooms[0]
    is_enabled = _enable([(item_list["id"], key, ev)], LINK_WAIT, not exists)  # sem a confirmação, a tarefa já está na lista e a ligação vai depois
    settings.log.info("tarefa no ResolvIA: %s em %s (%s)%s%s", task, item_list["id"], it["id"], " (já existia)" if exists else "", f" por {user}" if user else "")
    return {"ok": True, "tarefa": task, "lista": item_list["id"], "nome_lista": item_list["nome"], "ligada": is_enabled, "ja_existia": bool(exists),
            **({"prazo_depois": True} if ev.get("prazo") and not is_enabled else {})}


def resolvia_complete(body: dict, user=None) -> dict:
    """Marca como concluída uma das tarefas
    abertas ligadas ao item (todo.update_item, status completed), pelo uid ou, sem ele, pelo nome. Só uma tarefa que o
    resolvia_tarefas mostra: a lista e a tarefa vêm dele. A repetição e os pontos são do ResolvIA, que vê a mudança."""
    if not resolvia_on():
        raise settings.ApiError(409, "Ligue Usar equipamentos no ResolvIA para ver as tarefas daqui.")
    item = str(body.get("item") or "")
    item_list, uid, name = str(body.get("lista") or ""), str(body.get("uid") or ""), str(body.get("tarefa") or "")
    t = next((x for x in resolvia_tasks(item) if x["lista"] == item_list and ((uid and x.get("uid") == uid) or (not uid and x["tarefa"] == name))), None)
    if not t:
        raise settings.ApiError(404, "Essa tarefa não está mais aberta.")
    home_assistant.ha_request("POST", "/services/todo/update_item", {"entity_id": item_list, "item": t.get("uid") or t["tarefa"], "status": "completed"})
    settings.log.info("tarefa concluída no ResolvIA: %s em %s (%s)%s", t["tarefa"], item_list, item, f" por {user}" if user else "")
    return {"ok": True, "tarefa": t["tarefa"], "nome_lista": t["nome_lista"]}
