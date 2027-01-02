"""A compra vira gasto no GerencIA: o que se respondeu no Quanto pagou? entra lá, na categoria da loja, e segue o que mudar aqui.

Cada compra do registro de gastos leva o `gid`, o número dela lá. A conta é sempre a mesma: o que o registro diz agora contra o que já foi dito ao GerencIA. Assim,
corrigir, desfazer e apagar não precisam avisar ninguém, e o que não chegou (ele estava fechado) vai na volta seguinte. A nota fiscal fica de fora: quem a leu (o
InventarIA ou o CorrerIA) já a lança."""
import os
import re
import secrets
import threading
import time
from datetime import datetime, timedelta

from data import config, export, files as data_files
from helpers import dates, text_economia as text
from integrations import inventory
from services import restock, spending
import settings
from shared import safe_files

TOLD = os.path.join(settings.DATA, "gerencia-gastos.json")  # {"ditos": {gid: o que foi dito}, "erro"}
STORE_KINDS = ("mercados", "farmacias", "petshops", "online")
# sem escolha, a primeira categoria do GerencIA com este nome, nesta ordem; a loja online e o pet shop caem na do mercado
BY_NAME = {"mercados": ("mercado", "supermercado", "compras do mes", "compras da casa", "feira", "alimentacao"), "farmacias": ("farmacia", "remedio", "saude"), "petshops": ("pet", "animais"),
           "online": ("compras online", "internet")}
NOT_ANSWERING = "O GerencIA não respondeu. O que faltou vai quando ele voltar."
ABSENT = "O GerencIA não está nesta casa."
FEW, RECENT_DAYS = 5, 90  # desfazer tira uma ou outra compra recente; muitas de uma vez, ou uma antiga, não é um desfazer
_LIST = {"t": 0.0, "categorias": None}
_going, _again = threading.Lock(), threading.Event()


def is_on(cfg):
    return restock.restock_enabled(cfg, "gasto")


def new_gid(source):
    """O número da compra no GerencIA, na hora em que ela entra no registro; "" com a opção desligada ou numa nota fiscal."""
    return "ec-" + secrets.token_hex(8) if source != "nota" and is_on(config.load_config()) else ""


def categories_there():
    """[{id, nome}] das categorias de despesa do GerencIA; None sem resposta. Vale um minuto."""
    if _LIST["categorias"] is not None and time.time() - _LIST["t"] < 60:
        return _LIST["categorias"]
    today = dates.today_br()
    code, got, _ = inventory.ask_module("gerencia", f"contas?de={today}&ate={today}", limit=2_000_000)
    found = got.get("categorias") if code == 200 and isinstance(got, dict) else None
    if not isinstance(found, list):
        return None
    _LIST.update(t=time.time(), categorias=[{"id": str(c["id"]), "nome": " ".join(str(c.get("nome") or "").split())[:60]} for c in found if isinstance(c, dict) and c.get("id") and c.get("nome")])
    return _LIST["categorias"]


def category_of(kind, cfg, there):
    """O id da categoria desta loja: a escolhida nas Opções, a do nome ou a do mercado; "" sem nenhuma."""
    chosen = (cfg.get("repor") or {}).get("gasto_cats")
    chosen = chosen if isinstance(chosen, dict) else {}
    ids = {c["id"] for c in there}
    for k in dict.fromkeys((kind, "mercados")):
        if chosen.get(k) in ids:
            return chosen[k]
        for name in BY_NAME[k]:
            hit = next((c["id"] for c in there if re.search(rf"\b{name}s?\b", text.norm(c["nome"]))), "")
            if hit:
                return hit
    return ""


def _bought_here(cfg):
    """{gid: {data, valor, descricao, tipo}}: as compras do registro que têm número."""
    info = export.followed_networks(cfg, data_files.read_json(settings.OFFERS, {}) or {})[0]
    kinds, out = {text.norm(i["nome"]): i["cat"] for i in info.values()}, {}
    for day, entries in spending.expenses_read()["dias"].items():
        for e in entries if isinstance(entries, list) else []:
            if isinstance(e, dict) and e.get("gid") and e.get("total"):
                store, product = str(e.get("loja") or ""), str(e.get("produto") or "")
                out[e["gid"]] = {"data": day, "valor": round(float(e["total"]), 2), "descricao": ": ".join(x for x in (store, product) if x) or "Compras", "tipo": kinds.get(text.norm(store), "mercados")}
    return out


def _old_day():
    return (datetime.strptime(dates.today_br(), "%Y-%m-%d") - timedelta(days=RECENT_DAYS)).strftime("%Y-%m-%d")


def _told():
    kept = data_files.read_json(TOLD, {}) or {}
    return {"ditos": kept["ditos"] if isinstance(kept.get("ditos"), dict) else {}, "erro": str(kept.get("erro") or "")} if isinstance(kept, dict) else {"ditos": {}, "erro": ""}


def _tells(gid, entry, cfg, there):
    """Lança uma compra. Devolve "" quando entrou, ou por que não."""
    body = {"compra": gid, "descricao": entry["descricao"], "data": entry["data"], "partes": [{"categoria": category_of(entry["tipo"], cfg, there), "valor": entry["valor"]}], "obs": "Pelo EconomIA"}
    code, got, _ = inventory.ask_module("gerencia", "nova", body)
    return "" if code == 200 else NOT_ANSWERING if not code else str((got or {}).get("erro") or f"O GerencIA respondeu {code}.")[:200]


def settle_expenses():
    """Leva ao GerencIA o que falta, e tira de lá o que não vale mais. Devolve quantas compras mudaram lá."""
    cfg, changed = config.load_config(), 0
    if not is_on(cfg):
        return 0
    with safe_files.lock(TOLD):
        told = _told()
        wanted = _bought_here(cfg)
        gone = [g for g in told["ditos"] if g not in wanted]
        if len(gone) > FEW or any(told["ditos"][g].get("data", "") < _old_day() for g in gone):  # um backup de antes, o Começar do zero ou o registro velho que saiu: lá, tudo fica
            told["ditos"] = {g: v for g, v in told["ditos"].items() if g in wanted}
            data_files.write_json(TOLD, told)
        todo = {g for g in {*wanted, *told["ditos"]} if wanted.get(g) != told["ditos"].get(g)}
        if not todo or inventory._integration_of("gerencia") is None:
            return 0
        there = categories_there()
        if there is None:
            data_files.write_json(TOLD, dict(told, erro=NOT_ANSWERING))
            return 0
        error = ""
        for gid in sorted(todo):
            if gid in told["ditos"]:
                code, _, _ = inventory.ask_module("gerencia", "desfazer", {"id": "compra:" + gid})
                if not code:
                    error = NOT_ANSWERING
                    break
                del told["ditos"][gid]
                changed += 1
            if gid in wanted:
                error = _tells(gid, wanted[gid], cfg, there)
                if error == NOT_ANSWERING:
                    break
                if not error:
                    told["ditos"][gid] = wanted[gid]
                    changed += 1
        data_files.write_json(TOLD, {"ditos": told["ditos"], "erro": error})
    return changed


def settle_soon():
    """Sem prender quem gravou a compra; a que chega enquanto outra vai espera a vez."""
    _again.set()

    def goes():
        with _going:
            while _again.is_set():
                _again.clear()
                try:
                    settle_expenses()
                except Exception as e:  # noqa: BLE001  (o relógio tenta de novo)
                    settings.log(f"gasto no GerencIA: {e}")
    if not _going.locked():
        threading.Thread(target=goes, daemon=True).start()


def expense_option(cfg=None):
    """O que a opção mostra: {tem, ligado, aviso, categorias, escolhidas, quantos}."""
    cfg = config.load_config() if cfg is None else cfg
    out = {"tem": inventory._integration_of("gerencia") is not None, "ligado": is_on(cfg), "aviso": "", "categorias": [], "escolhidas": {}, "quantos": 0}
    if not out["ligado"]:
        return out
    if not out["tem"]:
        return dict(out, aviso=ABSENT)
    there, told = categories_there(), _told()
    if there is None:
        return dict(out, aviso=NOT_ANSWERING)
    return dict(out, aviso=told["erro"], categorias=there, escolhidas={k: category_of(k, cfg, there) for k in STORE_KINDS}, quantos=len(told["ditos"]))


spending.FOLLOWERS.update(gid=new_gid, wrote=lambda: is_on(config.load_config()) and settle_soon())
