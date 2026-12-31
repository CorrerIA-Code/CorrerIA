"""O aviso dos jogos (as promoções, os grátis e as novidades) que nenhum celular recebeu, como com o Home Assistant reiniciando: espera aqui e vai na próxima
volta do laço."""
import os
import threading
from datetime import datetime, timedelta

from data import store
from services import free_games
from services import news
from services import prices
from services import stores
import settings
from shared import safe_files

FILE = os.path.join(settings.DATA_DIR, "avisos_pendentes.json")  # {aviso: {desde, itens}}
KEEP = timedelta(days=3)
_lock = threading.Lock()


def _kinds():
    """{aviso: (Quem recebe, Avisar no celular, o texto do que ainda vale dos itens, a marca, a tela que o toque abre, o canal)}."""
    return {"precos": ("pre_para", "pre_aviso", prices.promotion_text, "odisseia-promocao", "/biblioteca", "Promoções dos jogos"),
            "gratis": ("gra_para", "gra_aviso", prices.free_text, "odisseia-gratis", "/", "Grátis na Epic"),
            "jogos_gratis": ("nov_para", "nov_aviso", free_games.notice_text, "odisseia-jogos-gratis", "/", "Novidades dos jogos"),
            "novidades": ("nov_para", "nov_aviso", news.notice_text, "odisseia-novidades", "/pesquisas", "Novidades dos jogos")}


def send(kind, new=()):
    """Manda o aviso com os itens novos e os que ficaram para trás; devolve quantos celulares receberam."""
    key_for, notice_key, text_of, *where = _kinds()[kind]
    with _lock:
        waiting, now = safe_files.read_dict(FILE), settings.now_iso()
        old = waiting.pop(kind, None)
        since = old["desde"] if old and datetime.fromisoformat(now) - datetime.fromisoformat(old["desde"]) < KEEP else ""
        items = [*(old["itens"] if since else []), *new]
        text = text_of(items)
        n = prices.notify_to(key_for, notice_key, text, *where)
        a = store.read()["ajustes"]
        if text and not n and a.get(notice_key) and a.get(key_for):
            waiting[kind] = {"desde": since or now, "itens": items}
        if old or kind in waiting:
            stores._write_json(FILE, waiting)
    return n


def retry():
    """No laço: o que ainda espera."""
    for kind in safe_files.read_dict(FILE):
        send(kind)


def forget():
    with _lock:
        safe_files.delete(FILE)
