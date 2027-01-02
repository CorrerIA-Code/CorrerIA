"""Quem está comprando agora: a casa é avisada, e o que um marca o outro vê.

Cada compra aberta é uma ida: a loja, a lista, quem está nela e o que já foi para o carrinho. Cada marca leva a hora dela, e vale a mais nova: dois celulares marcando ao
mesmo tempo, ou um que ficou sem sinal, chegam ao mesmo resultado. Nada disto é a compra: ela só entra no registro no Terminar, pela tela."""
import os
import re
import threading
import time

from data import config, files as data_files
from helpers import dates, text_economia as text
from services import notices, person_view
import settings
from shared import safe_files
from shared.text_sizes import NAME

TRIPS = os.path.join(settings.DATA, "no-mercado.json")  # {chave: {loja, nome, lista, quem, desde, em, marcas: {item: {sim, em, por}}, fim?}}
HOURS, MOST_TRIPS, MOST_MARKS = 12, 20, 400
TOLD_AGAIN = 2 * 3600  # a mesma pessoa na mesma loja não avisa de novo antes disto
KEY = re.compile(r"[^\s|]{0,80}\|[^\s|]{0,400}")
GROUP, CHANNEL = "economia-no-mercado", "Alguém no mercado"


def _clean(s, size=NAME):
    return " ".join(str(s or "").split())[:size]


def _kept():
    kept, now = data_files.read_json(TRIPS, {}) or {}, time.time()
    return {k: t for k, t in kept.items() if isinstance(t, dict) and now - float(t.get("em") or 0) < HOURS * 3600} if isinstance(kept, dict) else {}


def _takes_marks(trip, marks, who):
    """Junta as marcas que vieram: para cada item, a mais nova. A hora do aparelho adiantado não passa da daqui."""
    now = time.time()
    for name, m in list(marks.items())[:MOST_MARKS] if isinstance(marks, dict) else ():
        k = text.norm(name)[:NAME]
        if not k or not isinstance(m, dict) or not isinstance(m.get("sim"), bool) or not isinstance(m.get("em"), (int, float)) or isinstance(m.get("em"), bool):
            continue
        at, was = min(float(m["em"]), now), trip["marcas"].get(k)
        if was is None or at > was["em"]:
            trip["marcas"][k] = {"sim": m["sim"], "em": at, "por": who}


def visit(datum, who=""):
    """A tela da compra, ao abrir, ao marcar e de tempos em tempos: {chave, loja, nome, lista, marcas?, fim?, so_ver?}. Devolve a ida como está. so_ver: quem só acompanha
    não conta como quem está lá."""
    key = str(datum.get("chave") or "")
    if not KEY.fullmatch(key):
        raise settings.SearchError("Compra inválida.")
    started = False
    with safe_files.lock(TRIPS):
        trips, now = _kept(), time.time()
        trip = trips.get(key)
        if datum.get("fim") is True:
            if trip:
                trip.update(fim=now, acabou=who, em=now)
        elif datum.get("so_ver") is True and not trip:
            return None
        else:
            if trip is None or trip.get("fim") and datum.get("abre") is True:
                trip = trips[key] = {"loja": _clean(datum.get("loja"), 80), "nome": _clean(datum.get("nome")), "lista": _clean(datum.get("lista"), 400), "quem": who, "desde": now, "marcas": {}}
                started = True
            if not trip.get("fim"):
                _takes_marks(trip, datum.get("marcas"), who)
                if datum.get("so_ver") is not True:
                    trip["em"] = now
        for old in sorted(trips, key=lambda k: trips[k]["em"])[:-MOST_TRIPS]:
            del trips[old]
        data_files.write_json(TRIPS, trips)
    if started:
        _tells_the_house(trip)
    return shown(key, trip, who) if trip else None


_TOLD = {}


def _tells_the_house(trip):
    who, place = trip["quem"] or "Alguém", trip["nome"]
    if time.time() - _TOLD.get((who, place), 0) < TOLD_AGAIN:
        return
    _TOLD[who, place] = time.time()
    message = {"title": "EconomIA: " + (f"{who} está no {place}" if place else f"{who} foi às compras"), "message": "Falta alguma coisa? Ponha na lista agora: aparece lá."}

    def tell():
        try:
            notices.notify(config.load_config(), "mercado", message, GROUP, CHANNEL, "/agora", without=who)
        except Exception as e:  # noqa: BLE001  (o aviso nunca atrapalha a compra)
            settings.log(f"Aviso de quem está no mercado: {e}")
    threading.Thread(target=tell, daemon=True).start()


def shown(key, trip, who=""):
    """A ida como esta pessoa vê: sem o nome de uma surpresa para ela."""
    hidden = person_view.secrets_for(config.raw_config(), who)
    return {"chave": key, **{f: trip[f] for f in ("loja", "nome", "lista", "quem", "desde", "em")}, "fim": bool(trip.get("fim")), "acabou": trip.get("acabou") or "",
            "marcas": {k: m for k, m in trip["marcas"].items() if k not in hidden}}


def trips_now(who=""):
    """As idas abertas, da mais nova à mais velha."""
    return sorted((shown(k, t, who) for k, t in _kept().items() if not t.get("fim")), key=lambda t: -t["desde"])


def trips_txt(who=""):
    """Para as ferramentas: «Beto está no Mercado Sol desde 10:20, com 3 itens no carrinho: Café, Leite e Arroz.»"""
    names, rows = {text.norm(config.name_of_item(i)): config.name_of_item(i) for i in config.load_config().get("lista") or []}, []
    for t in trips_now(who):
        got = [names[k] for k, m in t["marcas"].items() if m["sim"] and k in names]
        minute = dates.house_minute(t["desde"])
        rows.append(f"{t['quem'] or 'Alguém'} está " + (f"no {t['nome']}" if t["nome"] else "fazendo compras") + f" desde {minute // 60:02d}:{minute % 60:02d}, "
                    + (f"com {len(got)} {'item' if len(got) == 1 else 'itens'} no carrinho: {', '.join(got)}." if got else "com o carrinho vazio."))
    return "\n".join(rows) or "Ninguém está comprando agora."
