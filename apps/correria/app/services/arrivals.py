"""Quem chegou em casa."""
import http.client
import os
import threading
import urllib.request
from datetime import datetime

from services import arrival_rules
import context
from data import store
from integrations import home_assistant
from services import config, home_alerts, notices
import settings
from shared.late_call import after
from shared.text import fold_keep_spaces


def _send_arrival(ids, x, title, text):
    """Aos celulares dessas pessoas; o aviso novo da mesma chegada entra no lugar do de antes."""
    cels = [cel for p in notices.people_with_phone(True) if p["id"] in ids for cel in p["celulares"]]
    return notices.send_notice(cels, title, text, f"{arrival_rules.TAG}-{x['id']}", group=arrival_rules.TAG, channel=arrival_rules.CHANNEL)


ARRIVALS = arrival_rules.Arrivals(os.path.join(settings.DATA_DIR, "chegada.json"), item_list=lambda: config.load_config()["chegadas"], read=after(store, "read_json"), write=after(store, "write_file"),
                            model=lambda: home_assistant.by_model(arrival_rules.MODEL, arrival_rules.of_states), states=lambda: [s for s in home_assistant.ha_get("/states") or [] if isinstance(s, dict)],
                            do_send=lambda x, title, text: _send_arrival(x["para"], x, title, text), rests=after(home_alerts, "_rests_today"), log=settings.log)
SAMPLE_ARRIVAL = {"gente": [["person.ana", "Ana", "home", 0, ["device_tracker.celular_da_ana"]], ["person.beto", "Beto", "not_home", 0, ["device_tracker.celular_do_beto"]],
                             ["person.davi", "Davi", "Escola", 0, ["device_tracker.celular_do_davi"]]],
                   "lugares": [["zone.home", "Casa", ["person.ana"]], ["zone.escola", "Escola", ["person.davi"]]]}


def _home_folks():
    g = arrival_rules.folks(home_assistant.by_model(arrival_rules.MODEL, arrival_rules.of_states) if settings.TOKEN else SAMPLE_ARRIVAL if settings.DEV else {"gente": [], "lugares": []})
    if not g:
        raise ValueError("O Home Assistant não respondeu. Espere um pouco e tente de novo.")
    return g


def arrivals_screen(requires=True):
    """GET /api/chegadas: as pessoas, os lugares e cada chegada, com onde a pessoa está agora. Quem é acompanhado também vê. exige False
    (depois de gravar): sem a resposta do Home Assistant, a lista vem sem os nomes dele, em vez de dar erro no que deu certo."""
    c, now = config.load_config(), datetime.now().astimezone()
    try:
        g = _home_folks()
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
        settings.log("Chegou em casa:", e)
        if requires:
            raise ValueError("O Home Assistant não respondeu. Espere um pouco e tente de novo.") from e
        g = {"pessoas": {}, "lugares": {}}
    name = lambda pid: (g["pessoas"].get(pid) or {}).get("nome") or pid.split(".", 1)[-1].replace("_", " ").capitalize()  # noqa: E731
    place = lambda z: "Em casa" if z == arrival_rules.HOME else (g["lugares"].get(z) or {}).get("nome") or z.split(".", 1)[-1].replace("_", " ").capitalize()  # noqa: E731
    return {"on": c["chegada_on"], "agenda": any(a["app"] == "cronologia" for a in context.APPS.item_list()),
            "pessoas": [{"id": i, "nome": p["nome"], "tem": bool(p["celulares"])} for i, p in sorted(g["pessoas"].items(), key=lambda t: fold_keep_spaces(t[1]["nome"]))],
            "lugares": [{"id": i, "nome": z["nome"]} for i, z in sorted(g["lugares"].items(), key=lambda t: (t[0] != arrival_rules.HOME, fold_keep_spaces(t[1]["nome"])))],
            "lista": [{**x, "nome": name(x["pessoa"]), "onde": place(x["lugar"]), "quando": f"Até {x['ate']}, {arrival_rules.days(x['dias'])}", "recebe": [name(p) for p in x["para"]],
                       "agora": arrival_rules.situation(x, g, now)} for x in c["chegadas"]]}


def _tell_watched_person(xs):
    """Quem é acompanhado sabe: um aviso no celular dele, ao criar, ao mudar e ao ligar a chave."""
    try:
        g = _home_folks()
        for x in xs:
            who = [g["pessoas"][p]["nome"] for p in x["para"] if p in g["pessoas"]]
            if who and x["lugar"] in g["lugares"]:
                _send_arrival([x["pessoa"]], dict(x, id=x["id"] + "-sabe"), *arrival_rules.followed(x, g["lugares"][x["lugar"]]["nome"], " e ".join([", ".join(who[:-1]), who[-1]] if len(who) > 1 else who)))
    except Exception as e:  # noqa: BLE001 - o Salvar não falha por causa do aviso
        settings.log("Chegou em casa: não consegui avisar quem é acompanhado:", repr(e))


def arrivals_post(p, c):
    """Ligar, salvar (também o Desfazer do apagar) e apagar; só quem administra (LOCAL_ADMIN_ONLY)."""
    account = []
    with settings.LOCK:
        cfg = config.load_config()
        xs = cfg["chegadas"]
        if p == "/api/chegadas/ligar":
            cfg["chegada_on"] = c.get("on") is True
            account = xs if cfg["chegada_on"] else []
        elif p == "/api/chegadas/salvar":
            x = arrival_rules.single(c)
            i = next((n for n, y in enumerate(xs) if y["id"] == x["id"]), None)
            if i is None and len(xs) >= arrival_rules.HOW_MANY_LIST:
                raise ValueError(f"São até {arrival_rules.HOW_MANY_LIST} chegadas. Apague uma para pôr outra.")
            account = [x] if i is None or xs[i] != x else []
            cfg["chegadas"] = [*xs, x] if i is None else [*xs[:i], x, *xs[i + 1:]]
        elif p == "/api/chegadas/apagar":
            cfg["chegadas"] = [x for x in xs if x["id"] != str(c.get("id") or "")]
        else:
            return None
        config.write_config(cfg)
    if settings.TOKEN and cfg["chegada_on"] and account:
        threading.Thread(target=_tell_watched_person, args=(account,), daemon=True).start()
    return arrivals_screen(requires=False)


def testar_chegadas(user_id):
    """O Testar no meu celular: onde está agora cada pessoa acompanhada."""
    me, v = notices._my_phone(user_id), arrivals_screen()["lista"]
    text = "\n".join(dict.fromkeys(f"{x['nome']}: {x['agora']['texto'][0].lower()}{x['agora']['texto'][1:]}." for x in v)) or "Nenhuma chegada para avisar."
    if not notices.send_notice(me["celulares"], "🏠 Chegou em casa", text, arrival_rules.TAG + "-teste", group=arrival_rules.TAG, channel=arrival_rules.CHANNEL):
        raise ValueError("O Home Assistant não aceitou o aviso.")
    return {"ok": True, "celulares": len(me["celulares"])}
