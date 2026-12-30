"""As conversas da tela, guardadas sem limite: o cabeçalho de cada uma numa linha do banco e cada mensagem na dela. Abrir uma lê só o fim dela, e a
lista, só os cabeçalhos."""
import re
import secrets
from datetime import datetime

import settings
from data import store

FILE = settings.SCREEN_CHATS_FILE
SEQUENCE = 7  # os algarismos do número da mensagem, no fim do id dela


def _login(key):
    return key.replace("/", "%2F") + "/"


def _id(key, cid):
    return _login(key) + cid.replace("/", "%2F")


def _now():
    return datetime.now().isoformat(timespec="microseconds")  # duas conversas no mesmo segundo ficam na ordem certa


def title_of(msgs):
    """O nome da conversa: a primeira pergunta (a primeira linha, até 60 letras), ou o arquivo mandado."""
    m = next((x for x in msgs if x.get("papel") == "eu"), None) or {}
    t = re.sub(r"\s+", " ", str(m.get("texto") or "").split("\n")[0]).strip()
    t = t or str(m.get("anexo") or "").strip() or "Conversa"
    return t if len(t) <= 60 else t[:59].rstrip() + "…"


def has_any():
    return bool(store.read_rows(FILE, "conversas", "", last=1))


def opened(key):
    """O id da conversa aberta; None numa nova."""
    rows = store.read_rows(FILE, "abertas", _login(key))
    return rows[0][1].get("atual") if rows else None


_HEADS = {}  # {login: (o banco como estava, os cabeçalhos)}: a tela pergunta por eles a cada poucos segundos


def heads(key, since=""):
    """Os cabeçalhos das conversas do login, a mais recente primeiro, só para olhar: {id, titulo, criada, atualizada, quantas, novas?, gov?, agenda?}. since:
    só as que mudaram dali para cá."""
    stamp = store.DATABASE.stamp()
    kept = _HEADS.get(key)
    if not stamp or not kept or kept[0] != stamp:
        found = sorted((h for _, h in store.read_rows(FILE, "conversas", _login(key))), key=lambda h: str(h.get("atualizada") or ""), reverse=True)
        kept = _HEADS[key] = (stamp, found)
    return [h for h in kept[1] if str(h.get("atualizada") or "") >= since] if since else list(kept[1])


def head(key, cid):
    rows = store.read_rows(FILE, "conversas", _id(key, cid) + "/") if cid else []
    return rows[0][1] if rows else None


def messages(key, cid, last=0, until=None):
    """As mensagens da conversa, da mais velha para a mais nova. last: só as últimas; until: só as de antes desta posição."""
    if not cid or until == 0:
        return []
    start = _id(key, cid) + "/"
    return [m for _, m in store.read_rows(FILE, "mensagens", start, last, f"{start}{until:0{SEQUENCE}d}" if until else "")]


def texts(key, ids):
    """(id, os textos das mensagens) de cada conversa, uma de cada vez, para a busca parar quando achou o bastante."""
    return store.read_fields(FILE, "mensagens", [_id(key, cid) + "/" for cid in ids], "$.texto")


def field(key, cid, name):
    """Só um campo de cada mensagem da conversa, sem abrir as fotos."""
    return [v for _, v in store.read_rows(FILE, "mensagens", _id(key, cid) + "/", path="$." + name)]


def _rows_of(key, cid, message_list, first=0):
    return {f"{_id(key, cid)}/{first + i:0{SEQUENCE}d}": m for i, m in enumerate(message_list)}


def add(key, h, message_list, opens=False):
    """Põe as mensagens no fim da conversa deste cabeçalho (novo ou não) e grava o cabeçalho com elas; opens: ela vira a aberta."""
    count, news = h.get("quantas") or 0, [*(h.get("novas") or []), *(m["nova"] for m in message_list if m.get("nova"))]
    h = {**h, "quem": key, "quantas": count + len(message_list), "atualizada": _now()}
    h.pop("novas", None)
    if news:
        h["novas"] = news
    store.change_rows(FILE, {"conversas": {_id(key, h["id"]) + "/": h}, "mensagens": _rows_of(key, h["id"], message_list, count),
                             **({"abertas": {_login(key): {"atual": h["id"]}}} if opens else {})})
    return h


def new_head(title="", **extra):
    return {"id": secrets.token_hex(4), "titulo": title, "criada": settings.now_iso(), **extra}


def put(key, conversations, current=None):
    """Grava conversas inteiras, {cabeçalho…, mensagens}, com a data que elas têm; current: a aberta (None deixa como está)."""
    heads_, message_rows = {}, {}
    for x in conversations:
        message_list = [m for m in x.get("mensagens") or [] if isinstance(m, dict)]
        h = {**{k: v for k, v in x.items() if k != "mensagens"}, "quem": key, "quantas": len(message_list)}
        news = [m["nova"] for m in message_list if m.get("nova")]
        heads_[_id(key, h["id"]) + "/"] = {**h, **({"novas": news} if news else {})}
        message_rows.update(_rows_of(key, h["id"], message_list))
    store.change_rows(FILE, {"conversas": heads_, "mensagens": message_rows, **({"abertas": {_login(key): {"atual": current}}} if current else {})})


def open_one(key, cid):
    """A conversa aberta passa a ser esta; None: uma nova."""
    if opened(key) != cid:
        store.change_rows(FILE, {"abertas": {_login(key): {"atual": cid}}})


def mark_read(key, cid, marks):
    """As mensagens com estas marcas foram lidas. Diz se mudou alguma coisa."""
    h = head(key, cid)
    if not h or not set(h.get("novas") or ()) & set(marks):
        return False
    left = [m for m in h["novas"] if m not in marks]
    h = {k: v for k, v in h.items() if k != "novas"} | ({"novas": left} if left else {})
    recent = store.read_rows(FILE, "mensagens", _id(key, cid) + "/", last=200)
    store.change_rows(FILE, {"conversas": {_id(key, cid) + "/": h}, "mensagens": {k: {f: v for f, v in m.items() if f != "nova"} for k, m in recent if m.get("nova") in marks}})
    return True


def remove(key, ids):
    """Tira as conversas e as mensagens delas; sem a aberta, começa outra."""
    drop = [_id(key, cid) + "/" for cid in ids]
    if drop:
        store.change_rows(FILE, {"abertas": {_login(key): {"atual": None}}} if opened(key) in ids else None, {"conversas": drop, "mensagens": drop})


def remove_all(key):
    store.change_rows(FILE, None, {"abertas": [_login(key)], "conversas": [_login(key)], "mensagens": [_login(key)]})


def stale(since):
    """{login: [ids]} das conversas de todos paradas desde antes de since."""
    out = {}
    for _, h in store.read_rows(FILE, "conversas", ""):
        if str(h.get("atualizada") or "") < since:
            out.setdefault(h["quem"], []).append(h["id"])
    return out


def _from_before(v):
    """As conversas de um login como ficavam no conversas.json: {atual, lista: [{id, titulo, criada, atualizada, mensagens}]} ou, mais antigo ainda, só as
    mensagens de uma conversa."""
    if isinstance(v, list):
        message_list = [m for m in v if isinstance(m, dict)]
        at = str((message_list or [{}])[-1].get("em") or settings.now_iso())
        return [{"id": "c0", "titulo": title_of(message_list), "criada": str(message_list[0].get("em") or at), "atualizada": at, "mensagens": message_list}] if message_list else [], "c0"
    if not isinstance(v, dict):
        return [], None
    item_list = [x for x in v.get("lista") or [] if isinstance(x, dict) and x.get("id") and isinstance(x.get("mensagens"), list)]
    return [{**x, "id": str(x["id"])} for x in item_list], v.get("atual") if any(x["id"] == v.get("atual") for x in item_list) else None


def migrate():
    """As conversas da tela que ainda estão no conversas.json (de uma versão de antes, ou de um backup dela) passam para cá; as que já estão aqui ficam."""
    with settings.LOCK:
        before = store.read_json(settings.CONVERSATIONS_FILE)
        if not before.get("tela"):
            return 0
        n = 0
        for key, v in before["tela"].items() if isinstance(before["tela"], dict) else ():
            conversations, current = _from_before(v)
            here = {h["id"] for h in heads(key)}
            new_ones = [x for x in conversations if x["id"] not in here]
            if new_ones:
                put(key, new_ones, current)
            n += len(new_ones)
        store.write_file(settings.CONVERSATIONS_FILE, {**before, "tela": {}})
    settings.log(f"Dados: {n} conversas da tela passaram para o lugar novo.")
    return n
