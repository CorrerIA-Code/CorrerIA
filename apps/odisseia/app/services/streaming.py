"""Os streamings da casa: o que entrou, o que vai sair e a continuação das sagas."""
import http.client
import json
import os
import threading
import time
from datetime import date, datetime, timedelta

from ai import ai_odisseia as IA
from services import title_rules as R
from services import sagas as SG
from services import leaving_soon as SD
from integrations import streaming_services as ST
from data import store
from integrations import catalogs
from services import covers
from services import news
from services import releases
from services import search
from services import stores
from services import streaming_list
import settings
from shared import safe_files

# ---------------------------------------------------------------- Os streamings da casa
STREAMINGS_TICK = max(1, int(os.environ.get("ODISSEIA_STREAMINGS_TICK") or 600))
GERENCIA_FAILURE = {"dito": False}
ENTERED_FILE = os.path.join(settings.DATA_DIR, "entrou.json")  # onde cada título do Quero ver já esteve, e o que falta avisar
ENTERED_WINDOW = 120  # minutos depois do Horário em que o aviso ainda sai: o que entra de noite espera o dia seguinte


def gerencia_return():
    """Uma leitura das assinaturas do GerencIA (só os nomes). Sem ele, ou com ele fechado, vale a última leitura. Devolve se mudou."""
    c = ST.connection(settings.GERENCIA_FILE)
    if not c:
        return False
    try:
        names = ST.read_subscriptions(c)
        GERENCIA_FAILURE["dito"] = False
    except (OSError, ValueError, http.client.HTTPException) as e:
        if not GERENCIA_FAILURE["dito"]:  # uma vez no registro, e não de 10 em 10 minutos
            settings.log("Assinaturas do GerencIA: sem resposta, vale a última leitura:", e)
        GERENCIA_FAILURE["dito"] = True
        return False
    with settings.LOCK:
        d = store.read()
        if isinstance(d, store._DidNotOpen):
            return False
        a = d["ajustes"]
        findings = ST.from_subscriptions(names, [n for n in ST.all_items(a, d["titulos"]) if n not in ST.table_names()])
        if findings == a["servicos_gerencia"]:
            return False
        a["servicos_gerencia"] = findings
        store.save_titles(d)
    return True


def entered_read():
    try:
        with open(ENTERED_FILE, encoding="utf-8") as f:
            m = json.load(f)
    except (OSError, ValueError):
        m = {}
    m = m if isinstance(m, dict) else {}
    item_list = lambda v: {k: [n for n in x if isinstance(n, str)] for k, x in (v.items() if isinstance(v, dict) else ()) if isinstance(x, list)}  # noqa: E731
    return {"casa": [n for n in m.get("casa") or [] if isinstance(n, str)] if isinstance(m.get("casa"), list) else [], "vistos": item_list(m.get("vistos")),
            "fila": item_list(m.get("fila")), "dia": str(m.get("dia") or "")}


def entered_text(items):
    """O aviso, com uma linha por título: [(nome, os streamings em que entrou)]."""
    rows = [f"{name}: {' e '.join(ns)}" for name, ns in items]
    if len(rows) > 7:
        rows = [*rows[:6], f"e mais {len(rows) - 6}"]
    return {"title": "🍿 Dá para ver agora" + ("" if len(items) == 1 else f": {len(items)} títulos"), "message": "\n".join(rows)}


def entered_back(now=None):
    """Uma passada: o que entrou num dos streamings da casa desde a passada de antes vai para a fila; no Horário, um aviso por dia, uma
    vez por título e streaming. A primeira leitura de um título, ou de um streaming que acabou de ser marcado, só anota."""
    d, now = store.read(), now or news.news_now()
    if isinstance(d, store._DidNotOpen):
        return 0
    a, home, m = d["ajustes"], ST.of_home(d["ajustes"]), entered_read()
    before = json.dumps(m, sort_keys=True)
    is_enabled = a["ser_aviso"] and bool(a["ser_para"]) and bool(home)
    known_items, has = set(m["casa"]), {}
    for t in d["titulos"]:
        if t["situacao"] == "quero" and t["tipo"] in ("filme", "serie"):
            has[t["id"]] = R.us_at_home(t, home)
            already = m["vistos"].get(t["id"])
            new_ones = [n for n in has[t["id"]] if n not in already and n in known_items] if is_enabled and already is not None else []
            if new_ones:
                m["fila"][t["id"]] = m["fila"].get(t["id"], []) + new_ones
    m["vistos"] = {i: sorted(set(m["vistos"].get(i, [])) | set(ns)) for i, ns in has.items()}
    m["casa"] = home
    # o que saiu da lista, foi visto ou deixou o streaming antes do aviso sai da fila
    m["fila"] = {i: ns for i, ns in ((i, [n for n in ns if n in has.get(i, [])]) for i, ns in m["fila"].items()) if ns} if is_enabled else {}
    n, today = 0, now.date().isoformat()
    passed = (now.hour * 60 + now.minute) - (int(a["ser_hora"][:2]) * 60 + int(a["ser_hora"][3:]))
    if m["fila"] and m["dia"] != today and 0 <= passed < ENTERED_WINDOW:
        n = entered_notify(d, m["fila"])
        if n:
            m["dia"], m["fila"] = today, {}
    if json.dumps(m, sort_keys=True) != before:
        stores._write_json(ENTERED_FILE, m)
    return n


def entered_notify(d, queue):
    """Um aviso para cada pessoa de Quem recebe, com o que está marcado para ela e o que é de todos. Sem nenhum celular, a fila fica."""
    a = d["ajustes"]
    try:
        ps = {p["id"]: p for p in news.NOTICES.people_list()}
    except (*covers.ERRORS, IA.AiError, ValueError, TypeError) as e:
        settings.log("Avisos: sem as pessoas do Home Assistant:", e)
        return 0
    n = 0
    for pid in a["ser_para"]:
        mine_list = [(t["nome"], queue[t["id"]]) for t in d["titulos"] if t["id"] in queue and (not a["quem"] or not t["quem"] or pid in t["quem"])]
        cels = (ps.get(pid) or {}).get("celulares") or []
        if mine_list and cels:
            n += news.NOTICES.submit(cels, entered_text(mine_list), "odisseia-entrou", full_path="/", channel="Streamings da casa")
    return n


def entered_test(user_id):
    home = ST.of_home(store.read()["ajustes"]) or ST.known()[:1]
    if not news.NOTICES.submit(releases.me_with_phone(user_id)["celulares"], entered_text([("Filme de exemplo", home[:1])]), "odisseia-teste", full_path="/", channel="Streamings da casa"):
        raise ValueError("O Home Assistant não aceitou o aviso.")
    return {"celulares": 1}


# ---------------------------------------------------------------- O que vai sair dos streamings da casa
RELEASES_DATES_FILE = os.path.join(settings.DATA_DIR, "saidas.json")  # a última leitura do Movie of the Night e o dia do último aviso
EXITS_EVERY, EXITS_AGAIN, EXITS_CHANGED = timedelta(days=2), timedelta(hours=6), timedelta(minutes=30)
EXITS_LOCK = threading.Lock()


def outflows_key():
    return str(catalogs.secrets().get("movie_of_the_night") or "")


def exits_read():
    try:
        with open(RELEASES_DATES_FILE, encoding="utf-8") as f:
            return SD.clear(json.load(f))
    except (OSError, ValueError):
        return SD.clear({})


def outputs_state():
    c, m = outflows_key(), exits_read()
    return {"chave": bool(c), "fim": ("••••" + c[-4:]) if c else "", "erro": m["erro"] if c else "", "lida": bool(c and m["em"])}


def list_exits(d):
    """{id: {"dia", "onde"}} dos títulos da lista que vão sair dos streamings da casa; sem a chave, nada."""
    return SD.of_list(R.visible(d), ST.of_home(d["ajustes"]), exits_read()["itens"], settings.now_iso()[:10]) if outflows_key() else {}


def save_outputs(body):
    """A chave do Movie of the Night (testada antes de guardar); vazia, apaga a chave e o que ela trouxe."""
    key = " ".join(str(body.get("chave") or "").split())
    if key:
        if not SD.KEY_RE.match(key):
            raise ValueError("Essa chave não parece do Movie of the Night. Copie de novo no site.")
        SD.LeavingTitles(key, settings.MOTN_API).testar()
    with EXITS_LOCK:
        g = catalogs.secrets()
        g.pop("movie_of_the_night", None)
        if key:
            g["movie_of_the_night"] = key
        safe_files.write(settings.SECRETS_PATH, json.dumps(g), 0o600)
        stores._write_json(RELEASES_DATES_FILE, SD.clear({"avisado": exits_read()["avisado"]}))
    if key:
        threading.Thread(target=exits_refresh, daemon=True).start()
    return outputs_state()


def exits_refresh():
    """Uma leitura do que sai no próximo mês. Sem resposta, vale a de antes. Mudou o que a lista mostra: as telas abertas ficam sabendo."""
    with EXITS_LOCK:
        d, m, key = store.read(), exits_read(), outflows_key()
        home = SD.what_says(ST.of_home(d["ajustes"]))
        if not key or not home:
            return False
        before = list_exits(d), m["erro"], bool(m["em"])
        m["tentativa"] = settings.now_iso()
        try:
            m.update(itens=SD.LeavingTitles(key, settings.MOTN_API).from_brazil(home), em=settings.now_iso(), erro="", casa=home)
        except SD.LeavingError as e:
            m["erro"] = str(e)
            settings.log("O que sai dos streamings:", e)
        stores._write_json(RELEASES_DATES_FILE, m)
    with settings.LOCK:
        d = store.read()
        if (list_exits(d), m["erro"], bool(m["em"])) == before or isinstance(d, store._DidNotOpen):
            return False
        store.save_titles(d)
    return True


def exits_return(now=None):
    """De 2 em 2 dias, ou quando a casa marca outro streaming, uma leitura; uma vez por semana, o aviso do que sai."""
    d, now = store.read(), now or news.news_now()
    if isinstance(d, store._DidNotOpen) or not outflows_key():
        return 0
    m, home = exits_read(), SD.what_says(ST.of_home(d["ajustes"]))
    ha = lambda q, how_much: not m[q] or now - (stores._when_iso(m[q]) or datetime.min) >= how_much  # noqa: E731
    other = home != m["casa"]
    if home and (other or ha("em", EXITS_EVERY)) and ha("tentativa", EXITS_CHANGED if other and not m["erro"] else EXITS_AGAIN):
        exits_refresh()
    return exits_notify(store.read(), now)


def exits_notify(d, now):
    """Uma vez por semana, no Horário dos Streamings da casa: a cada pessoa de Quem recebe, o que é dela (ou de todos) e sai em 7 dias."""
    a, m, today = d["ajustes"], exits_read(), now.date().isoformat()
    passed = (now.hour * 60 + now.minute) - (int(a["ser_hora"][:2]) * 60 + int(a["ser_hora"][3:]))
    if not a["ser_saida"] or not a["ser_para"] or not 0 <= passed < ENTERED_WINDOW or (m["avisado"] and (now.date() - date.fromisoformat(m["avisado"])).days < SD.WEEK):
        return 0
    leaves = SD.of_week(R.visible(d), list_exits(d), today)
    if not leaves:
        return 0
    try:
        ps = {p["id"]: p for p in news.NOTICES.people_list()}
    except (*covers.ERRORS, IA.AiError, ValueError, TypeError) as e:
        settings.log("Avisos: sem as pessoas do Home Assistant:", e)
        return 0
    n = 0
    for pid in a["ser_para"]:
        mine_list = [(t["nome"], s) for t, s in leaves if not a["quem"] or not t["quem"] or pid in t["quem"]]
        cels = (ps.get(pid) or {}).get("celulares") or []
        if mine_list and cels:
            n += news.NOTICES.submit(cels, SD.text(mine_list), "odisseia-saidas", full_path="/", channel="Streamings da casa")
    if n:
        stores._write_json(RELEASES_DATES_FILE, dict(m, avisado=today))
    return n


# ---------------------------------------------------------------- A continuação de uma saga
SAGAS_FILE = os.path.join(settings.DATA_DIR, "sagas.json")  # a última leitura de cada coleção e o que já foi avisado
SAGAS_LOCK = threading.Lock()


def sagas_read():
    try:
        with open(SAGAS_FILE, encoding="utf-8") as f:
            return SG.clear(json.load(f))
    except (OSError, ValueError):
        return SG.clear({})


def new_sagas(d, m=None):
    """As partes novas das sagas que a casa já viu; com a chave desligada, nenhuma."""
    a = d["ajustes"]
    return SG.new_list(R.visible(d), a["sagas_fora"], (m or sagas_read())["colecoes"], settings.now_iso()[:10]) if a["sagas"] else []


def sagas_return(now=None):
    """Uma passada: lê as coleções que não foram lidas nesta semana (até 15 por vez) e, no Horário, avisa das partes novas."""
    d, now = store.read(), now or news.news_now()
    if isinstance(d, store._DidNotOpen) or not d["ajustes"]["sagas"]:
        return 0
    with SAGAS_LOCK:
        m, follows = sagas_read(), SG.in_arow(R.visible(d), d["ajustes"]["sagas_fora"])
        before = new_sagas(d, m)
        m["colecoes"] = {k: c for k, c in m["colecoes"].items() if k in follows}
        ha = lambda c, q, how_much: not c.get(q) or now - (stores._when_iso(c[q]) or datetime.min) >= how_much  # noqa: E731
        asks = [k for k in follows if ha(m["colecoes"].get(k, {}), "em", SG.EACH) and ha(m["colecoes"].get(k, {}), "tentativa", SG.AGAIN)]
        for k in sorted(asks, key=lambda k: m["colecoes"].get(k, {}).get("em", ""))[:SG.PER_TIME]:
            kind, n = k.split(":")
            c = m["colecoes"].setdefault(k, {"em": "", "nome": "", "itens": []})
            first, c["tentativa"] = not c["em"], now.isoformat(timespec="seconds")
            try:
                c.update(SG.stash(search.collection_of(kind, int(n)), kind), em=c["tentativa"])
            except Exception as e:  # noqa: BLE001 (sem a chave, sem internet: vale a última leitura, e a próxima passada tenta)
                settings.log("A continuação de uma saga:", e)
                continue
            if first:  # o que já existia quando a casa ligou a chave aparece no Agora, sem um aviso para cada saga
                m["avisados"].update({SG.key(x["tipo"], x["id"]): x["data"] for x in new_sagas(d, m) if SG.key(x["tipo"], x["col"]) == k})
        n = sagas_notify(d, m, now)
        stale = (now.date() - timedelta(days=SG.IS_VALID)).isoformat()
        m["avisados"] = {k: day for k, day in m["avisados"].items() if day >= stale}
        if asks or n:
            stores._write_json(SAGAS_FILE, m)
    with settings.LOCK:
        d = store.read()
        if new_sagas(d, m) != before and not isinstance(d, store._DidNotOpen):
            store.save_titles(d)  # as telas abertas ficam sabendo
    return n


def sagas_already():
    """Ligou a chave: a primeira leitura na hora, sem esperar o laço (as coleções que sobram, ele lê)."""
    try:
        sagas_return()
    except Exception as e:  # noqa: BLE001 (o laço tenta de novo)
        settings.log("A continuação de uma saga:", e)


def sagas_notify(d, m, now):
    """No Horário do que sai: a cada pessoa de Quem recebe, as partes novas das sagas que ela viu (ou que são de todos), uma vez cada."""
    a, today = d["ajustes"], now.date().isoformat()
    passed = (now.hour * 60 + now.minute) - (int(a["sai_hora"][:2]) * 60 + int(a["sai_hora"][3:]))
    xs = [x for x in new_sagas(d, m) if x["data"] >= today and SG.key(x["tipo"], x["id"]) not in m["avisados"]]
    if not xs or not a["sai_aviso"] or not a["sai_para"] or not 0 <= passed < ENTERED_WINDOW:
        return 0
    try:
        ps = {p["id"]: p for p in news.NOTICES.people_list()}
    except (*covers.ERRORS, IA.AiError, ValueError, TypeError) as e:
        settings.log("Avisos: sem as pessoas do Home Assistant:", e)
        return 0
    n = 0
    for pid in a["sai_para"]:
        mine_list = [x for x in xs if not a["quem"] or not x["viu"] or pid in x["viu"]]
        cels = (ps.get(pid) or {}).get("celulares") or []
        if mine_list and cels:
            n += news.NOTICES.submit(cels, SG.text(mine_list, today), "odisseia-sagas", full_path="/", channel="O que sai hoje")
    if n:
        m["avisados"].update({SG.key(x["tipo"], x["id"]): x["data"] for x in xs})
    return n


def sagas_change(body):
    """{acao: parar | voltar, tipo, id}: a casa para de acompanhar uma saga, ou volta."""
    action, kind, n = body.get("acao"), body.get("tipo"), body.get("id")
    if action not in ("parar", "voltar") or kind not in ("filme", "jogo") or not isinstance(n, int) or isinstance(n, bool):
        raise ValueError("Escolha uma saga da lista.")
    with settings.LOCK:
        d = store.read()
        a = d["ajustes"]
        outside = [x for x in a["sagas_fora"] if (x["tipo"], x["id"]) != (kind, n)]
        if action == "parar":
            name = next((t["colecao"]["nome"] for t in d["titulos"] if t["tipo"] == kind and (t.get("colecao") or {}).get("id") == n), "")
            if not name:
                raise ValueError("Essa saga não é de nenhum título da lista.")
            outside.append({"tipo": kind, "id": n, "nome": name})
        a["sagas_fora"] = R.clear_excluded_sagas(outside)
        store.save_titles(d)
    return {"ajustes": a, "sagas": new_sagas(d)}


def streamings_loop():
    time.sleep(20)
    while True:
        for name, back in (("Streamings do Brasil:", streaming_list.refresh), ("Assinaturas do GerencIA:", gerencia_return), ("Aviso dos streamings:", entered_back), ("O que sai dos streamings:", exits_return), ("A continuação de uma saga:", sagas_return)):
            try:
                back()
            except Exception as e:  # noqa: BLE001 (o laço nunca para)
                settings.log(name, e)
        time.sleep(STREAMINGS_TICK)
