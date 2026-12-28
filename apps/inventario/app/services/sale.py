"""Vender um item, e o que era dele nos outros apps."""

from services import juntar
from data import files, store
from helpers import text
from integrations import apps as integrations_apps, correria_browser, cronologia
import settings

# ---- IN-Q03 («Vendeu? O resto vai junto»): o que era do item vendido nos outros apps (a manutenção e o carro no CronologIA, os
# fixos no GerencIA, as tarefas no ResolvIA). Quem procura, para e traz de volta é o CorrerIA (o vendido.py de lá, 1.185.0), com as
# ferramentas de cada app; aqui, a escolha da pessoa e o soldParou do vendido, com que o Desfazer traz tudo de volta.
VENDA_ESPERA = 90  # o CorrerIA leva até uns 65 s com os três apps devagar


def venda_tem() -> bool:
    """O CorrerIA desta casa sabe procurar (o venda do chrome.json)."""
    d = files.read_json_ok(settings.CHROME_CORRERIA_ARQ)
    return isinstance(d, dict) and bool(d.get("venda"))


def venda_on() -> bool:
    return store.STORE.settings.get("venda_apps") is True and integrations_apps.correria_enabled() and venda_tem()


def _venda_corpo(it) -> dict:
    """O item como o CorrerIA pede: o nome do carro no CronologIA vai junto (o de agora ou um de antes, dos dois lados)."""
    nomes = {text.fold(it.get("name") or "")} | {text.fold(j["name"]) for j in juntar.clean_joined(it.get("joined"))}
    dela = (cronologia.cronologia_info() or {}).get("carros") if it.get("cat") != "imoveis" else None
    carros = [c["nome"] for c in map(cronologia._carro, dela if isinstance(dela, list) else []) if c and nomes & {text.fold(n) for n in (c["nome"], *c["nomes"])}]
    return {"id": it["id"], "nome": it.get("name") or "", "carro": it.get("cat") == "veiculos", "carros": carros[:5]}


def _venda_falhas(r) -> str:
    """O que não deu, em palavras: «Trocar o óleo (o CronologIA não respondeu)»."""
    fs = [f for f in (r.get("falhas") if isinstance(r.get("falhas"), list) else []) if isinstance(f, dict)]
    return ", ".join(f"{f.get('nome') or 'um do ' + str(f.get('app') or 'outro app')} ({str(f.get('erro') or 'não deu').rstrip('.')})" for f in fs)[:600]


def venda_ver(iid) -> dict:
    """O que era do item, para a pessoa escolher: {itens: [{id, app, nome, diz}], mudos}."""
    with store.STORE.lock:
        it = store.STORE.item(iid) or store.STORE.sold_item(iid)
    if not it:
        raise settings.ApiError(404, "Este item não existe mais.")
    if not venda_on():
        raise settings.ApiError(409, "Ligue Vendeu? O resto vai junto em Configurações › Integrações › CorrerIA.")
    r = correria_browser.correria_chrome_chamar("POST", "/api/central/venda/ver", _venda_corpo(it), timeout=VENDA_ESPERA)
    itens = [{k: str(x.get(k) or "")[:400] for k in ("id", "app", "nome", "diz")} for x in (r.get("itens") if isinstance(r.get("itens"), list) else []) if isinstance(x, dict) and x.get("id")]
    return {"itens": itens, "mudos": [str(m)[:40] for m in (r.get("mudos") if isinstance(r.get("mudos"), list) else [])]}


def venda_parar(iid, ids) -> dict:
    """Para o escolhido e guarda no vendido como voltar: {sold, parou, erro_parar, rev}."""
    with store.STORE.lock:
        vend = store.STORE.sold_item(iid)
        if not vend:
            raise settings.ApiError(404, "Este item não está mais nos vendidos.")
        out = {"sold": vend, "parou": 0, "erro_parar": "", "rev": store.STORE.data["rev"]}
    ids = [x for x in ids if isinstance(x, str) and x][:40] if isinstance(ids, list) else []
    if not ids:
        return out
    try:
        if not venda_on():
            raise settings.ApiError(409, "o CorrerIA não está ligado")
        r = correria_browser.correria_chrome_chamar("POST", "/api/central/venda/encerrar", {**_venda_corpo(vend), "ids": ids}, timeout=VENDA_ESPERA)
    except settings.ApiError as e:
        out["erro_parar"] = e.msg if e.status != 504 else "O CorrerIA demorou. Confira nos outros apps o que parou."
        return out
    feitos = [{k: str(x.get(k) or "")[:300] for k in ("app", "tipo", "nome", "volta")} for x in (r.get("feitos") if isinstance(r.get("feitos"), list) else []) if isinstance(x, dict)]
    out.update(parou=len(feitos), erro_parar=_venda_falhas(r))
    com_volta = [x for x in feitos if x["volta"]]
    if com_volta:
        with store.STORE.lock:
            vend = store.STORE.sold_item(iid)
            if vend:  # desfeita no meio: sem onde guardar
                vend["soldParou"] = [*(vend.get("soldParou") or []), *com_volta]
                store.STORE.save()
                out.update(sold=vend, rev=store.STORE.data["rev"])
    return out


def _venda_volta(parou) -> dict:
    """Traz de volta nos outros apps: {voltaram, erro_voltar}."""
    if not parou:
        return {"voltaram": 0, "erro_voltar": ""}
    try:
        r = correria_browser.correria_chrome_chamar("POST", "/api/central/venda/voltar", {"feitos": parou}, timeout=VENDA_ESPERA)
    except settings.ApiError as e:
        return {"voltaram": 0, "erro_voltar": e.msg if e.status != 504 else "O CorrerIA demorou. Confira nos outros apps o que voltou."}
    return {"voltaram": r["voltaram"] if isinstance(r.get("voltaram"), int) else 0, "erro_voltar": _venda_falhas(r)}


def desvender(iid) -> dict:
    """O Desfazer da venda: o item volta ao inventário e, nos outros apps, o que tinha parado: {item, voltaram, erro_voltar, rev}."""
    with store.STORE.lock:
        parou = list((store.STORE.sold_item(iid) or {}).get("soldParou") or [])
        out = {"item": store.STORE.unsell_item(iid), "rev": store.STORE.data["rev"]}
    return {**out, **_venda_volta(parou)}
