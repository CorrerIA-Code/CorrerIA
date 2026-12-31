"""Os Jogos grátis das Novidades dos jogos (integrations/gamerpower.py): de 6 em 6 horas, só as lojas marcadas, sem os que o Grátis na Epic já mostra. O
aviso no celular segue o das Novidades."""
import os
import threading
from datetime import datetime, timedelta

from data import store
from data import tables
from integrations import gamerpower
from integrations import game_prices
from services import pending_notices
from services import title_rules as R
from services import stores
import settings
from shared import safe_files

STATE_FILE = os.path.join(settings.DATA_DIR, "free_games.json")
EVERY = timedelta(hours=6)
AFTER_ERROR = timedelta(hours=1)
KEEP_SEEN = 2_000  # os que já saíram e ainda se lembra, para não avisar de novo um que voltou; os de agora ficam todos
_lock = threading.Lock()


def _shown(d, games):
    """Os das lojas marcadas que valem hoje; o que o Grátis na Epic mostra fica só lá."""
    chosen, today = set(d["ajustes"]["free_stores"]), settings.now_iso()[:10]
    epic = {game_prices.norm(g["nome"]) for g in stores.prices_read()["gratis"].get("itens") or []} if R.free_enabled(d) else set()
    return [g for g in games if chosen & set(g["lojas"]) and (not g["ate"] or g["ate"] >= today) and not ("epic" in g["lojas"] and game_prices.norm(g["nome"]) in epic)]


def state(d):
    """Para a tela: os jogos de agora, com as lojas e o prazo, as lojas que a GamerPower trouxe além das de sempre e o erro da última olhada."""
    s = safe_files.read_dict(STATE_FILE)
    others = gamerpower.chosen_stores([*(s.get("outras") or []), *(k for k in d["ajustes"]["free_stores"] if k not in gamerpower.STORES)])
    shown = [[k, name] for k, (name, _back) in gamerpower.STORES.items()]
    if not gamerpower.is_on(d["ajustes"]):
        return {"itens": [], "erro": "", "lojas": shown, "outras": others}
    return {"lojas": shown, "outras": others, "itens": [dict(g, onde=gamerpower.label(g, d["ajustes"]["free_stores"])) for g in _shown(d, s.get("itens") or [])], "erro": s.get("erro") or ""}


def refresh():
    """Olha os grátis de agora; os que apareceram desde a última olhada, nas mesmas lojas, vão no aviso."""
    with _lock:
        d = store.read()
        if not gamerpower.is_on(d["ajustes"]):
            return
        chosen, s = d["ajustes"]["free_stores"], safe_files.read_dict(STATE_FILE)
        s["tentou"] = settings.now_iso()
        try:
            games, others = gamerpower.fetch(chosen, settings.GAMERPOWER_API or tables.address("gamerpower"))
        except gamerpower.GamerPowerError as e:
            s["erro"] = str(e)
            stores._write_json(STATE_FILE, s)
            settings.log("Jogos grátis:", e)
            return
        seen, quiet = s.get("vistos") or [], s.get("lojas") != chosen  # outra escolha de lojas: tudo é novo, nada é novidade
        now_ids = [g["id"] for g in games]
        s.update(itens=games, outras=others, lojas=chosen, erro="", em=s["tentou"], vistos=[*[i for i in seen if i not in now_ids][-KEEP_SEEN:], *now_ids])
        stores._write_json(STATE_FILE, s)
    if not quiet and d["ajustes"]["novidades"]:
        pending_notices.send("jogos_gratis", [g for g in _shown(d, games) if g["id"] not in seen])


def notice_text(games):
    """O aviso dos que apareceram, sem o que já não vale nem o de uma loja desmarcada."""
    d = store.read()
    return gamerpower.notice(_shown(d, games), d["ajustes"]["free_stores"]) if gamerpower.is_on(d["ajustes"]) and d["ajustes"]["novidades"] else None


def is_due(now, d):
    s = safe_files.read_dict(STATE_FILE)
    try:
        tried = datetime.fromisoformat(str(s.get("tentou") or "")).replace(tzinfo=None)
    except ValueError:
        return gamerpower.is_on(d["ajustes"])
    return gamerpower.is_on(d["ajustes"]) and (s.get("lojas") != d["ajustes"]["free_stores"] and not s.get("erro") or now - tried >= (AFTER_ERROR if s.get("erro") else EVERY))


def text(d):
    """As linhas da ferramenta precos."""
    if not gamerpower.is_on(d["ajustes"]):
        return []
    st = state(d)
    return ["Jogos grátis nas lojas marcadas (GamerPower.com): " + ("; ".join(f"{g['nome']} ({g['onde']}) {g['link']}" for g in st["itens"]) or "nenhum no momento.")] + ([f"Erro na última olhada: {st['erro']}"] if st["erro"] else [])
