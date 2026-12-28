"""Os carros e as tarefas do CronologIA."""
import contextlib
import json
import os
import re

from services import juntar
from data import clean, store
from helpers import text
from services import enabled
import settings

_cr = {"mtime": None, "info": None}


def cronologia_info() -> dict | None:
    """O share/cronologia/integracao.json (lido de novo quando o arquivo muda), ou None."""
    try:
        mt = os.path.getmtime(settings.CRONOLOGIA_ARQ)
    except OSError:
        return None
    if _cr["mtime"] != mt:
        try:
            with open(settings.CRONOLOGIA_ARQ, encoding="utf-8") as f:
                info = json.load(f)
        except (OSError, ValueError):
            info = None
        # o id ("cronologia") ou o nome, como ela ainda grava
        ok = isinstance(info, dict) and info.get("app") in ("cronologia", "CronologIA")
        _cr.update(mtime=mt, info=info if ok else None)
    return _cr["info"]


def cronologia_tela() -> str | None:
    """O endereço da tela do CronologIA no navegador (a tela do integracao.json de lá, 1.95.0), para a ficha abrir
    o Editar de lá (<tela>/?editar=<cal>|<ev>&janela=1). Sem ela, None."""
    t = (cronologia_info() or {}).get("tela")
    return t if isinstance(t, str) and re.fullmatch(r"/api/hassio_ingress/[A-Za-z0-9_-]{8,128}", t) else None


def cronologia_painel() -> str | None:
    """O painel do CronologIA no Home Assistant (/app/<slug>), para o Abrir no CronologIA. O integracao.json de lá não o traz:
    sai do endereço do correria.json (http://a1b2c3d4-cronologia:8099), como o CorrerIA faz. Dele, só o endereço é lido."""
    outro = {}
    with contextlib.suppress(OSError, ValueError):
        with open(os.path.join(os.path.dirname(settings.CRONOLOGIA_ARQ), "correria.json"), encoding="utf-8") as f:
            outro = json.load(f)
    outro = outro if isinstance(outro, dict) else {}
    m = re.fullmatch(r"https?://([a-z0-9]+-[a-z0-9-]+)(?::\d+)?/?", str(outro.get("url") or ""))
    for p in ((cronologia_info() or {}).get("painel"), outro.get("painel"), m and "/app/" + m[1].replace("-", "_")):
        if isinstance(p, str) and re.fullmatch(r"/app/[a-z0-9_]{1,64}", p):
            return p
    return None


def _carro(c) -> dict | None:
    """Um carro do CronologIA como a ficha usa, conferido campo a campo: {nome, nomes, km, em, por_mes, manutencoes: [{nome, data, por,
    limite_km, cada}]}, com o que vence primeiro no alto."""
    if not isinstance(c, dict) or not str(c.get("nome") or "").strip():
        return None
    dia = lambda v: clean.anexo_dia(v) if isinstance(v, str) else ""  # noqa: E731
    km = lambda v: int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and 0 < v < 10_000_000 else None  # noqa: E731
    linha = lambda v, n: " ".join(str(v or "").split())[:n]  # noqa: E731
    man = [{"nome": linha(m.get("nome"), 120), "data": dia(m.get("data")), "por": "km" if m.get("por") == "km" else "tempo",
            "limite_km": km(m.get("limite_km")), "cada": linha(m.get("cada"), 60)}
           for m in (c.get("manutencoes") if isinstance(c.get("manutencoes"), list) else []) if isinstance(m, dict) and linha(m.get("nome"), 120)]
    return {"nome": linha(c["nome"], 120), "nomes": [linha(n, 120) for n in (c.get("nomes") if isinstance(c.get("nomes"), list) else []) if isinstance(n, str)],
            "km": km(c.get("km")), "em": dia(c.get("em")), "por_mes": km(c.get("por_mes")),
            "manutencoes": sorted((m for m in man if m["data"] or m["limite_km"]), key=lambda m: m["data"] or "9999")[:20]}


def cronologia_carros() -> dict:
    """1.234.0 (com o CronologIA 1.251.0): {id do item: o carro}, dos carros de lá (Mais › Carros) com o mesmo nome aqui. O nome de agora
    vale mais que um de antes, e um veículo, mais que outro item de mesmo nome."""
    dela = (cronologia_info() or {}).get("carros")
    carros = [x for x in map(_carro, dela) if x] if isinstance(dela, list) else []
    if not carros:
        return {}
    with store.STORE.lock:
        itens = [(it["id"], it.get("cat") == "veiculos", {text.fold(it.get("name") or "")}, {text.fold(j["name"]) for j in juntar.clean_joined(it.get("joined"))})
                 for it in enabled.visible_data(consumiveis=False)[1] if it.get("cat") != "imoveis"]
    out = {}
    for antes in (False, True):  # primeiro o nome de agora dos dois lados; depois, os de antes
        for c in carros:
            nomes = {text.fold(c["nome"])} | ({text.fold(n) for n in c["nomes"]} if antes else set())
            if any(x is c for x in out.values()):
                continue
            iguais = [(iid, vei) for iid, vei, agora, eram in itens if iid not in out and nomes & (agora | (eram if antes else set()))]
            for iid, vei in iguais:
                if vei or not any(v for _, v in iguais):
                    out[iid] = c
    return out


def carro_de(iid: str) -> dict | None:
    """O carro deste item, sem os nomes de antes; None quando não é um."""
    c = cronologia_carros().get(iid)
    return {k: v for k, v in c.items() if k != "nomes"} if c else None


def cronologia_espelho() -> dict:
    """As tarefas que o CronologIA leva às listas do ResolvIA e o evento de cada uma lá:
    {todo.x: {uid: {cal, ev}}} (o espelho, CronologIA 1.183.0). Com as Tarefas do ResolvIA desligadas lá, ou sem a tela, nada."""
    info = cronologia_info() or {}
    esp = info.get("espelho")
    if info.get("resolvia") is False or not isinstance(esp, dict) or not cronologia_tela():
        return {}
    out = {}
    for lista, mapa in esp.items():
        if not re.fullmatch(r"todo\.[a-z0-9_]+", str(lista)) or not isinstance(mapa, dict):
            continue
        for uid, v in mapa.items():
            cal = v.get("cal") if isinstance(v, dict) else None
            ev = v.get("ev").strip()[:300] if isinstance(v, dict) and isinstance(v.get("ev"), str) else ""
            if isinstance(cal, str) and re.fullmatch(r"calendar\.[a-z0-9_]+", cal) and ev:
                out.setdefault(lista, {})[str(uid)[:300]] = {"cal": cal, "ev": ev}
    return out
