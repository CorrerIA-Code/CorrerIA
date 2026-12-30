"""As novidades dos jogos: conferir, guardar e avisar."""
import json
import os
import threading
import time
from datetime import datetime

from integrations import notify_odisseia as notices
from ai import ai_odisseia as IA
from services import game_news as NV
from services import title_rules as R
from shared import ws_ha
from ai import requests_odisseia as requests
from data import store
from integrations import home_assistant
from services import covers
from services import releases
import settings
from shared import safe_files

# As Novidades dos jogos (as regras no game_news.py): o arquivo (/data/novidades.json, 600), a IA de pesquisar na internet, a
# conferência de todos (numa thread, com o limite por vez), a sozinha (Conferir a cada) e o aviso no celular (phone_notices.py).

NEWS_ITEMS_FILE = os.path.join(settings.DATA_DIR, "novidades.json")
NEWS_LOCK = threading.Lock()
NEWS_TICK = max(1, int(os.environ.get("ODISSEIA_NOV_TICK") or 1800))  # de quanto em quanto tempo olha se está na hora (s)
NEWS_JOB = {"ativo": False, "feitos": 0, "total": 0, "com": 0, "erro": "", "fim": ""}
NOTICES = notices.Notices(lambda method, full_path, body=None: home_assistant.ha_get(full_path, timeout=15) if method == "GET" else home_assistant.ha_post(full_path, body, timeout=15),
                       lambda command: ws_ha.ask(settings.HA_WS, settings.TOKEN, command), settings.log, mocked=None if settings.TOKEN else notices.SAMPLE)


def news_now():
    return datetime.fromisoformat(settings.now_iso())


def news_read_state():
    try:
        with open(NEWS_ITEMS_FILE, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    d = d if isinstance(d, dict) else {}
    for k in ("jogos", "acompanhar"):
        if not isinstance(d.get(k), dict):
            d[k] = {}
    if d.get("versao") == 1:
        NV.reread(d["jogos"], news_now())
    return d


def news_write(d):
    d["versao"] = 2  # A 1 é a de antes do lida só quando aparece (NV.reler)
    safe_files.write(NEWS_ITEMS_FILE, json.dumps(d, ensure_ascii=False), 0o600)


def news_needs(d):
    if not d["ajustes"]["ia"]:
        raise requests.ai_error("A IA está desligada no OdisseIA (Configurações › Integrações › IA).", 409)
    if not R.is_news_enabled(d):
        raise requests.ai_error("As Novidades dos jogos estão desligadas (Configurações › Opções › Novidades dos jogos).", 409)


def news_games(d, data=None):
    """Os jogos acompanhados (à vista: os tipos ligados e, sem guardar o que foi concluído, sem os jogados)."""
    esc = (data or news_read_state())["acompanhar"]
    stashes = R.store_completed(d)
    return [t for t in R.visible(d) if NV.followed(t, esc.get(t["id"]), stashes)]


def news_unread(d, data=None):
    """As novidades por ler, {id do jogo: quantas}, dos jogos acompanhados: o cartão Novidades para ler do Agora e o
    número ao lado dele (vão no estado, no /api/rev e nas rotas das novidades) e a ferramenta agora. Desligadas: nada."""
    if not R.is_news_enabled(d):
        return {}
    data = data or news_read_state()
    account = ((t["id"], NV.new_list(data["jogos"].get(t["id"]))) for t in news_games(d, data))
    return {i: n for i, n in account if n}


def news_request(t):
    """O que a IA (com a busca na web) acha das novidades do jogo, conferido. Simulada: as novidades de exemplo."""
    today = news_now().date()
    instr = NV.prompt(t, today)
    requests.ai_entity(store.read(), "pesquisa")  # A de conversar pelo CorrerIA não pesquisa na internet: para aqui, com o texto
    if requests.IA_MOCK:
        data = NV.mock(today)
        requests.USAGE.record("novidades", len(instr), len(json.dumps(data)), 0.0, None, ia="ai_task.simulada")
    else:
        data = IA.extract_json(requests.ai_call("novidades", instr, "pesquisa"))
    try:
        return NV.clear(data, today)
    except NV.NoSearch:
        raise requests.ai_error("A IA respondeu sem usar a busca na web. Escolha em Integrações › IA, «Para pesquisar na internet», uma IA que pesquisa (como o Google Gemini).") from None


def news_fetch(tid, force=False):
    """As novidades de um jogo: as guardadas, se conferidas há menos de 3 dias (sem forcar), ou as da IA agora."""
    d = store.read()
    news_needs(d)
    t = next((x for x in R.visible(d) if x["id"] == tid and x["tipo"] == "jogo"), None)
    if not t:
        raise ValueError("Esse jogo não está na lista.")
    g = news_read_state()["jogos"].get(tid)
    if g and not force and NV.recent_item(g, news_now()):
        return g
    did_find = news_request(t)
    now = settings.now_iso()
    with NEWS_LOCK:
        data = news_read_state()
        g = NV.mark(data["jogos"].get(tid), did_find, now)
        g.update(at=now, nome=t["nome"])
        data["jogos"][tid] = g
        news_write(data)
    return g


def news_change(body):
    """Acompanhar ou Deixar de fora um jogo (sim: true ou false), apagar novidades encontradas e marcar visto."""
    d = store.read()
    news_needs(d)
    tid, action = str(body.get("id") or ""), body.get("acao")
    if not any(t["id"] == tid and t["tipo"] == "jogo" for t in R.visible(d)):
        raise ValueError("Esse jogo não está na lista.")
    with NEWS_LOCK:
        data = news_read_state()
        if action == "acompanhar":
            if not isinstance(body.get("sim"), bool):
                raise ValueError("sim: true (Acompanhar) ou false (Deixar de fora).")
            data["acompanhar"][tid] = body["sim"]
        elif action == "apagar":
            data["jogos"].pop(tid, None)
        elif tid in data["jogos"]:
            NV.seen(data["jogos"][tid])
        news_write(data)
    return news_state()


def news_state():
    """A tela (Pesquisas da IA › Novidades e a ficha do jogo): cada jogo à vista, se é acompanhado e o que foi achado."""
    d = store.read()
    data = news_read_state()
    stashes = R.store_completed(d)
    games = [{"id": t["id"], "acompanhado": NV.followed(t, data["acompanhar"].get(t["id"]), stashes),
              "escolha": data["acompanhar"].get(t["id"]), "res": data["jogos"].get(t["id"])}
             for t in R.visible(d) if t["tipo"] == "jogo"]
    return {"ligada": R.is_news_enabled(d), "jogos": games, "novas": news_unread(d, data), "job": dict(NEWS_JOB), "ultima": data.get("ultima"),
            "limite": NV.LIMIT, "cache_dias": NV.CACHE_DAYS}


def news_check(auto=False, all_items=False):
    """A conferência dos acompanhados (Os que faltam, ou a sozinha): os que não foram conferidos há 3 dias, até o limite, os mais antigos primeiro. O
    Todos (todos=True) confere de novo também os de há pouco, ainda até o limite. No fim, a sozinha avisa no celular quem recebe (com o Avisar
    ligado)."""
    d = store.read()
    news_needs(d)
    data = news_read_state()
    item_list = NV.queue(news_games(d, data), data["jogos"], news_now(), force=all_items)
    NEWS_JOB.update(ativo=True, feitos=0, total=len(item_list), com=0, erro="", fim="")
    findings = []
    try:
        for t in item_list:
            try:
                g = news_fetch(t["id"], force=True)
            except IA.AiError as e:
                NEWS_JOB["erro"] = str(e)
                if getattr(e, "has_stopped", False) or getattr(e, "status", 0) == 409:
                    break  # sem a IA agora: os outros ficam para a próxima
                continue
            finally:
                NEWS_JOB["feitos"] += 1
            new_list = [n for n in g["novidades"] if n.get("nova") and n["desde"] == g["at"]]
            if new_list:
                NEWS_JOB["com"] += 1
                findings.append((t["nome"], new_list))
        with NEWS_LOCK:
            data = news_read_state()
            data["ultima"] = {"at": settings.now_iso(), "jogos": NEWS_JOB["feitos"], "com": NEWS_JOB["com"], "auto": auto}
            news_write(data)
        if auto:
            news_notify(findings)
    finally:
        NEWS_JOB.update(ativo=False, fim=settings.now_iso())
    return dict(NEWS_JOB)


def news_start(all_items=False):
    """O Todos e o Os que faltam da tela: a conferência numa thread (a tela pergunta como vai)."""
    news_needs(store.read())
    with NEWS_LOCK:
        if NEWS_JOB["ativo"]:
            raise ValueError("Já estou conferindo: espere terminar.")
        NEWS_JOB.update(ativo=True, feitos=0, total=0, com=0, erro="", fim="")
    threading.Thread(target=news_check_safe, kwargs={"all_items": all_items}, daemon=True).start()
    return news_state()


def news_clear_all():
    """O Limpar das Pesquisas da IA apaga as novidades achadas de todos os jogos. O Acompanhar e o Deixar de fora ficam, e a última conferência
    também (a sozinha segue no mesmo dia)."""
    news_needs(store.read())
    with NEWS_LOCK:
        if NEWS_JOB["ativo"]:
            raise ValueError("Estou conferindo agora: espere terminar para limpar.")
        data = news_read_state()
        data["jogos"] = {}
        news_write(data)
    return news_state()


def news_check_safe(auto=False, all_items=False):
    try:
        news_check(auto, all_items)
    except Exception as e:  # noqa: BLE001 (a thread nunca cai sem dizer)
        NEWS_JOB.update(ativo=False, erro=str(e), fim=settings.now_iso())
        settings.log("Novidades:", e)


def news_notify(findings, to=None, teste=False):
    """Um aviso por conferência, para quem recebe (Quem recebe), com os jogos que tiveram novidade nova (com o Só as grandes,
    só temporada, expansão e fim dos servidores). Ninguém escolhido ou o Avisar desligado: nada. Devolve quantos celulares."""
    a = store.read()["ajustes"]
    if not teste and not a["nov_aviso"]:
        return 0
    text = NV.notice(findings, a["nov_grandes"] and not teste)
    to = to if to is not None else a["nov_para"]
    if not text or not to:
        return 0
    try:
        ps = {p["id"]: p for p in NOTICES.people_list()}
    except (*covers.ERRORS, IA.AiError, ValueError, TypeError) as e:
        settings.log("Avisos: sem as pessoas do Home Assistant:", e)
        return 0
    targets = list(dict.fromkeys(c for pid in to for c in (ps.get(pid) or {}).get("celulares", [])))
    return NOTICES.submit(targets, text, "odisseia-novidades", full_path="/pesquisas") if targets else 0


def news_people(user_id):
    """Quem recebe: as pessoas da casa, quem tem celular e quem está na tela (o Testar no meu celular)."""
    return {"pessoas": [{"id": p["id"], "nome": p["nome"], "celular": bool(p["celulares"]), "eu": bool(user_id) and p["user_id"] == user_id}
                        for p in NOTICES.people_list()]}


def news_test(user_id):
    """Testar no meu celular: o aviso de exemplo para quem está na tela."""
    news_needs(store.read())
    me_ = releases.me_with_phone(user_id)
    n = news_notify([("Jogo de exemplo", [{"tipo": "temporada", "titulo": "Temporada nova (teste)"}])], [me_["id"]], teste=True)
    if not n:
        raise ValueError("O Home Assistant não aceitou o aviso.")
    return {"celulares": n}


def news_return(now=None):
    """Conferir sozinho: na hora (Conferir a cada, a partir do Horário), confere os acompanhados e avisa."""
    d = store.read()
    if not R.is_news_enabled(d) or NEWS_JOB["ativo"]:
        return False
    now = now or news_now()
    with NEWS_LOCK:
        data = news_read_state()
        if not NV.is_due(d["ajustes"], data, now):
            return False
        data["tentativa"] = now.isoformat(timespec="seconds")
        news_write(data)
    news_check_safe(auto=True)
    return True


def news_loop():
    while True:
        time.sleep(NEWS_TICK)
        for name, back in (("Novidades:", news_return), ("Aviso do que sai:", releases.leave_return)):  # E o aviso do que sai hoje
            try:
                back()
            except Exception as e:  # noqa: BLE001 (o laço nunca para)
                settings.log(name, e)


def news_text(a):
    """A ferramenta novidades (o CorrerIA e a Conversa): as opções e o que foi achado; com jogo, só o dele, e com buscar,
    procura agora (o conferido nos últimos 3 dias vale)."""
    d = store.read()
    news_needs(d)
    data = news_read_state()
    if a.get("jogo"):
        t = R.find({"titulos": [x for x in R.visible(d) if x["tipo"] == "jogo"]}, a["jogo"])
        games = [(t, news_fetch(t["id"], force=False) if a.get("buscar") else data["jogos"].get(t["id"]))]
    elif a.get("buscar"):
        raise ValueError("Diga qual jogo buscar (o id ou o nome).")
    else:
        games = [(t, data["jogos"].get(t["id"])) for t in news_games(d, data)]
    names = {p["id"]: p["nome"] for p in home_assistant.people_list()}
    return NV.text(games, d["ajustes"], [names.get(p, p[7:]) for p in d["ajustes"]["nov_para"]])
