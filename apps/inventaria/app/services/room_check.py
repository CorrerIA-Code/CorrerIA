"""A conferência de um cômodo: em cada item, Está aqui ou Não achei. Fica no próprio cômodo, em room["conf"], para parar e continuar depois,
também noutro aparelho ou com duas pessoas ao mesmo tempo:

andando: {"desde": quando começou, "aqui": [ids], "nao": [ids], "antes": o fim da última}
terminada: {"fim": quando terminou, "n": quantos estavam aqui, "nao": [ids dos que não achou]}

As contas olham só os itens que estão no cômodo agora: o que mudou de lugar, foi vendido, apagado ou emprestado no meio não conta, e o
que voltou conta de novo, com a marca que tinha."""
import re

BRANDS = ("aqui", "nao")
ISO = re.compile(r"\d{4}-\d{2}-\d{2}(?:T[0-9:.+-]{0,30})?")


def of_room(items, rid):
    """Os ids dos itens que se conferem num cômodo: os que estão nele, sem os emprestados (estão com outra pessoa)."""
    return [i["id"] for i in items if i.get("room") == rid and not i.get("lentTo") and not i.get("archived")]


def _ids(v):
    return list(dict.fromkeys(x for x in v if isinstance(x, str) and x)) if isinstance(v, list) else []


def clean(conf):
    """A conferência que vem de um arquivo (um backup, um .json): só o que o app grava, ou None."""
    if not isinstance(conf, dict):
        return None
    q = {k: conf[k] if isinstance(conf.get(k), str) and ISO.fullmatch(conf[k]) else "" for k in ("desde", "antes", "fim")}
    here, n = _ids(conf.get("aqui")), conf.get("n")
    no = [i for i in _ids(conf.get("nao")) if i not in here]
    if q["fim"]:
        return {"fim": q["fim"], "n": n if isinstance(n, int) and not isinstance(n, bool) and n >= 0 else 0, "nao": no}
    if q["desde"]:
        return {"desde": q["desde"], "aqui": here, "nao": no, **({"antes": q["antes"]} if q["antes"] else {})}
    return None


def state(conf, ids):
    """{andando, conferido_em, total, aqui, nao, falta}, com os itens de agora (ids, na ordem da lista). Sem marca nenhuma, a
    conferência ainda não andou: vale a data da última."""
    conf = conf or {}
    here, no = set(conf.get("aqui") or ()), set(conf.get("nao") or ())
    e = {"total": len(ids), "aqui": [i for i in ids if i in here], "nao": [i for i in ids if i in no],
         "falta": [] if conf.get("fim") else [i for i in ids if i not in here and i not in no]}
    return {"andando": not conf.get("fim") and bool(e["aqui"] or e["nao"]), "conferido_em": conf.get("fim") or conf.get("antes") or "", **e}


def new_one(conf, now):
    """Uma conferência do começo; a data da última continua até esta terminar."""
    before = (conf or {}).get("fim") or (conf or {}).get("antes")
    return {"desde": now, "aqui": [], "nao": [], **({"antes": before} if before else {})}


def brand(conf, ids, brands, now):
    """marcas: {id: "aqui", "nao" ou "" (nenhum dos dois)}. A primeira marca começa a conferência. O que saiu do cômodo no meio não
    conta. Depois de terminada, a marca corrige o que ficou: o Achei de um que não tinha achado, ou o contrário."""
    if not isinstance(brands, dict) or not brands or not all(v in (*BRANDS, "") for v in brands.values()):
        raise ValueError("Marque os itens com Está aqui ou Não achei.")
    brands = {i: v for i, v in brands.items() if i in ids}
    if not brands:
        raise ValueError("Este item não está mais neste cômodo.")
    if conf and conf.get("fim"):
        brands = {i: v for i, v in brands.items() if v}  # tirar uma marca não muda uma que terminou; as outras da fila valem
        if not brands:
            raise ValueError("Esta conferência já terminou. Toque em Conferir de novo para começar outra.")
        found = [i for i in conf["nao"] if brands.get(i) == "aqui"]
        missing = [i for i, v in brands.items() if v == "nao" and i not in conf["nao"]]
        return {**conf, "n": max(0, conf["n"] + len(found) - len(missing)), "nao": [i for i in conf["nao"] if i not in found] + missing}
    conf = conf or new_one(None, now)
    return {**conf, **{k: [i for i in conf[k] if i not in brands] + [i for i, v in brands.items() if v == k] for k in BRANDS}}


def ends(conf, ids, now, rest=""):
    """Fecha a conferência. resto: o que vale para os que ficaram sem marca, "aqui" ou "nao"; sem ele, precisa estar tudo marcado.
    A que outro aparelho já terminou fica como está."""
    conf = conf or new_one(None, now)
    if conf.get("fim"):
        return conf
    here, no = ([i for i in ids if i in conf[k]] for k in BRANDS)
    missing = [i for i in ids if i not in here and i not in no]
    if missing and rest not in BRANDS:
        n = len(missing)
        raise ValueError(f"{'Falta' if n == 1 else 'Faltam'} {n} {'item' if n == 1 else 'itens'} para conferir.")
    return {"fim": now, "n": len(here) + (len(missing) if rest == "aqui" else 0), "nao": no + (missing if rest == "nao" else [])}
