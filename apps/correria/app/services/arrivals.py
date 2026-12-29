"""Quem chegou em casa."""
import http.client
import os
import threading
import urllib.request
from datetime import datetime

from integrations import house_assist
from services import arrival_rules
import context
from data import store
from integrations import home_assistant
from services import config, home_alerts, notices
import settings
from shared.late_call import depois


def _mandar_chegada(ids, x, titulo, texto):
    """Aos celulares dessas pessoas; o aviso novo da mesma chegada entra no lugar do de antes."""
    cels = [cel for p in notices.pessoas_com_celular(True) if p["id"] in ids for cel in p["celulares"]]
    return notices.mandar_aviso(cels, titulo, texto, f"{arrival_rules.TAG}-{x['id']}", grupo=arrival_rules.TAG, canal=arrival_rules.CANAL)


CHEGADAS = arrival_rules.Chegadas(os.path.join(settings.DATA_DIR, "chegada.json"), lista=lambda: config.ler_config()["chegadas"], ler=depois(store, "ler_json"), gravar=depois(store, "gravar_arquivo"),
                            modelo=lambda: home_assistant.pelo_modelo(arrival_rules.MODELO, arrival_rules.dos_estados), estados=lambda: [s for s in home_assistant.ha_get("/states") or [] if isinstance(s, dict)],
                            mandar=lambda x, titulo, texto: _mandar_chegada(x["para"], x, titulo, texto), descansa=depois(home_alerts, "_descansa_hoje"), log=settings.log)
CHEGADA_EXEMPLO = {"gente": [["person.ana", "Ana", "home", 0, ["device_tracker.celular_da_ana"]], ["person.beto", "Beto", "not_home", 0, ["device_tracker.celular_do_beto"]],
                             ["person.davi", "Davi", "Escola", 0, ["device_tracker.celular_do_davi"]]],
                   "lugares": [["zone.home", "Casa", ["person.ana"]], ["zone.escola", "Escola", ["person.davi"]]]}


def _gente_da_casa():
    g = arrival_rules.gente(home_assistant.pelo_modelo(arrival_rules.MODELO, arrival_rules.dos_estados) if settings.TOKEN else CHEGADA_EXEMPLO if settings.DEV else {"gente": [], "lugares": []})
    if not g:
        raise ValueError("O Home Assistant não respondeu. Espere um pouco e tente de novo.")
    return g


def chegadas_tela(exige=True):
    """GET /api/chegadas: as pessoas, os lugares e cada chegada, com onde a pessoa está agora. Quem é acompanhado também vê. exige False
    (depois de gravar): sem a resposta do Home Assistant, a lista vem sem os nomes dele, em vez de dar erro no que deu certo."""
    c, agora = config.ler_config(), datetime.now().astimezone()
    try:
        g = _gente_da_casa()
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
        settings.log("Chegou em casa:", e)
        if exige:
            raise ValueError("O Home Assistant não respondeu. Espere um pouco e tente de novo.") from e
        g = {"pessoas": {}, "lugares": {}}
    nome = lambda pid: (g["pessoas"].get(pid) or {}).get("nome") or pid.split(".", 1)[-1].replace("_", " ").capitalize()  # noqa: E731
    lugar = lambda z: "Em casa" if z == arrival_rules.CASA else (g["lugares"].get(z) or {}).get("nome") or z.split(".", 1)[-1].replace("_", " ").capitalize()  # noqa: E731
    return {"on": c["chegada_on"], "agenda": any(a["app"] == "cronologia" for a in context.APPS.lista()),
            "pessoas": [{"id": i, "nome": p["nome"], "tem": bool(p["celulares"])} for i, p in sorted(g["pessoas"].items(), key=lambda t: house_assist.dobrar(t[1]["nome"]))],
            "lugares": [{"id": i, "nome": z["nome"]} for i, z in sorted(g["lugares"].items(), key=lambda t: (t[0] != arrival_rules.CASA, house_assist.dobrar(t[1]["nome"])))],
            "lista": [{**x, "nome": nome(x["pessoa"]), "onde": lugar(x["lugar"]), "quando": f"Até {x['ate']}, {arrival_rules.dias(x['dias'])}", "recebe": [nome(p) for p in x["para"]],
                       "agora": arrival_rules.situacao(x, g, agora)} for x in c["chegadas"]]}


def _contar_a_quem_e_acompanhado(xs):
    """Quem é acompanhado sabe: um aviso no celular dele, ao criar, ao mudar e ao ligar a chave."""
    try:
        g = _gente_da_casa()
        for x in xs:
            quem = [g["pessoas"][p]["nome"] for p in x["para"] if p in g["pessoas"]]
            if quem and x["lugar"] in g["lugares"]:
                _mandar_chegada([x["pessoa"]], dict(x, id=x["id"] + "-sabe"), *arrival_rules.acompanhada(x, g["lugares"][x["lugar"]]["nome"], " e ".join([", ".join(quem[:-1]), quem[-1]] if len(quem) > 1 else quem)))
    except Exception as e:  # noqa: BLE001 - o Salvar não falha por causa do aviso
        settings.log("Chegou em casa: não consegui avisar quem é acompanhado:", repr(e))


def chegadas_post(p, c):
    """Ligar, salvar (também o Desfazer do apagar) e apagar; só quem administra (SO_ADMIN_DAQUI)."""
    conta = []
    with settings.TRAVA:
        cfg = config.ler_config()
        xs = cfg["chegadas"]
        if p == "/api/chegadas/ligar":
            cfg["chegada_on"] = c.get("on") is True
            conta = xs if cfg["chegada_on"] else []
        elif p == "/api/chegadas/salvar":
            x = arrival_rules.uma(c)
            i = next((n for n, y in enumerate(xs) if y["id"] == x["id"]), None)
            if i is None and len(xs) >= arrival_rules.QUANTAS:
                raise ValueError(f"São até {arrival_rules.QUANTAS} chegadas. Apague uma para pôr outra.")
            conta = [x] if i is None or xs[i] != x else []
            cfg["chegadas"] = [*xs, x] if i is None else [*xs[:i], x, *xs[i + 1:]]
        elif p == "/api/chegadas/apagar":
            cfg["chegadas"] = [x for x in xs if x["id"] != str(c.get("id") or "")]
        else:
            return None
        config.gravar_config(cfg)
    if settings.TOKEN and cfg["chegada_on"] and conta:
        threading.Thread(target=_contar_a_quem_e_acompanhado, args=(conta,), daemon=True).start()
    return chegadas_tela(exige=False)


def testar_chegadas(usuario):
    """O Testar no meu celular: onde está agora cada pessoa acompanhada."""
    eu, v = notices._meu_celular(usuario), chegadas_tela()["lista"]
    texto = "\n".join(dict.fromkeys(f"{x['nome']}: {x['agora']['texto'][0].lower()}{x['agora']['texto'][1:]}." for x in v)) or "Nenhuma chegada para avisar."
    if not notices.mandar_aviso(eu["celulares"], "🏠 Chegou em casa", texto, arrival_rules.TAG + "-teste", grupo=arrival_rules.TAG, canal=arrival_rules.CANAL):
        raise ValueError("O Home Assistant não aceitou o aviso.")
    return {"ok": True, "celulares": len(eu["celulares"])}
