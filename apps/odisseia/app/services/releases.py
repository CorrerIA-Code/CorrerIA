"""O aviso no dia em que sai algo da lista."""
import json
import os

from ai import ai_odisseia as IA
from services import title_rules as R
from data import store
from integrations import sensors
from services import covers
from services import news
from services import stores
import settings

# ---------------------------------------------------------------- O aviso no dia em que sai algo da lista
EXITS_FILE = os.path.join(settings.DATA_DIR, "sai.json")  # o dia do último aviso: um por dia, também depois de reiniciar
LEAVES_ROW = {"filme": "estreia do filme", "jogo": "lançamento do jogo"}


def leaves_text(items):
    """O aviso, com uma linha por título: [(nome, tipo, o episódio)]."""
    rows = [f"{name}: {ep or LEAVES_ROW[kind]}" for name, kind, ep in items]
    more = [f"e mais {len(rows) - 6}"] if len(rows) > 7 else []
    return {"title": "🎬 Sai hoje" if len(rows) == 1 else f"🎬 Saem hoje {len(rows)} títulos", "message": "\n".join(rows[:6] + more if more else rows)}


def leave_return(now=None):
    """Uma passada: ligado, a partir do Horário, com algo que sai hoje, um aviso por pessoa de Quem recebe, com o que está marcado
    para ela e o que é de todos. Se nenhum celular recebeu (o Home Assistant reiniciando), a próxima passada tenta de novo."""
    d, now = store.read(), now or news.news_now()
    a, today = d["ajustes"], now.date().isoformat()
    if not a["sai_aviso"] or not a["sai_para"] or now.strftime("%H:%M") < a["sai_hora"] or leaves_day() == today:
        return 0
    items = [t for _, t in R.they_leave(d, today)]
    if not items:
        return 0
    try:
        ps = {p["id"]: p for p in news.NOTICES.people_list()}
    except (*covers.ERRORS, IA.AiError, ValueError, TypeError) as e:
        settings.log("Avisos: sem as pessoas do Home Assistant:", e)
        return 0
    n = 0
    for pid in a["sai_para"]:
        mine_list = [(t["nome"], t["tipo"], sensors.ep_of(t, today)) for t in items if not a["quem"] or not t["quem"] or pid in t["quem"]]
        cels = (ps.get(pid) or {}).get("celulares") or []
        if mine_list and cels:
            n += news.NOTICES.submit(cels, leaves_text(mine_list), "odisseia-sai", full_path="/", channel="O que sai hoje")
    if n:
        stores._write_json(EXITS_FILE, {"dia": today})
    return n


def leaves_day():
    try:
        with open(EXITS_FILE, encoding="utf-8") as f:
            return str(json.load(f).get("dia") or "")
    except (OSError, ValueError, AttributeError):
        return ""


def me_with_phone(user_id):
    """Testar no meu celular: a pessoa que está na tela, com o celular dela; sem um dos dois, o erro diz o que fazer."""
    me_ = next((p for p in news.NOTICES.people_list() if user_id and p["user_id"] == user_id), None)
    if not me_:
        raise ValueError("Sua conta não está ligada a uma pessoa no Home Assistant (Configurações › Pessoas).")
    if not me_["celulares"]:
        raise ValueError("Nenhum celular ligado a você.")
    return me_


def leave_test(user_id):
    n = news.NOTICES.submit(me_with_phone(user_id)["celulares"], leaves_text([("Série de exemplo", "serie", "T1 E2"), ("Filme de exemplo", "filme", "")]), "odisseia-teste", full_path="/", channel="O que sai hoje")
    if not n:
        raise ValueError("O Home Assistant não aceitou o aviso.")
    return {"celulares": n}
