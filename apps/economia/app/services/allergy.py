"""O alergeno de cada item."""
import os
import threading
import time
from datetime import datetime, timedelta

from services import allergy_rules
from data import config, files as data_files
from helpers import dates
from integrations import inventory
from matching import barcodes
from services import restock
import settings

# ---------- O que a pessoa não pode comer (CronologIA) e o que o produto tem (Open Food Facts) ----------
ALERGENOS_ARQ = os.path.join(settings.DATA, "alergenos.json")  # {ean: {"em": dia, "p": a ficha do allergy_rules.py ou {} (o código não está na base)}}
ALERG_VEZ, ALERG_MAX = 8, 600  # quantos códigos novos por pedido da página (ela pede de novo enquanto falta); quantos ficam guardados
_ALERG = {"mudo": 0.0}
_ALERG_TRAVA = threading.Lock()


def _alerg_vale(x):
    """A ficha guardada vale 90 dias; o código que não está na base, 15."""
    return isinstance(x, dict) and str(x.get("em") or "") >= (datetime.strptime(dates.hoje_br(), "%Y-%m-%d") - timedelta(days=90 if x.get("p") else 15)).date().isoformat()


def alergenos(eans, vez=ALERG_VEZ):
    """O que a base diz de cada código: ({ean: a ficha, ou {} sem ela}, quantos faltam perguntar). Só o código vai para a internet."""
    with _ALERG_TRAVA:
        lidos = data_files.ler_json(ALERGENOS_ARQ)
        lidos = lidos if isinstance(lidos, dict) else {}
        novos = [] if time.time() - _ALERG["mudo"] < 300 else [e for e in dict.fromkeys(eans) if not _alerg_vale(lidos.get(e))]
        cabem = min(vez, barcodes.FACTS.room())
        if vez and not cabem:  # o limite do minuto: os que faltam ficam para a próxima vez que a lista for aberta
            novos = []
        vez = cabem
        if novos[:vez]:
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=4) as tp:
                for e, p in zip(novos, tp.map(lambda e: barcodes._open_facts_le(e, "allergens_tags,traces_tags,labels_tags,ingredients_text,ingredients_text_pt"), novos[:vez])):
                    if p is None:  # sem resposta: não insiste por 5 minutos
                        _ALERG["mudo"] = time.time()
                    else:
                        lidos[e] = {"em": dates.hoje_br(), "p": allergy_rules.ficha(p) if p else {}}
            data_files.gravar_json(ALERGENOS_ARQ, dict(sorted(lidos.items(), key=lambda kv: str(kv[1].get("em") if isinstance(kv[1], dict) else ""))[-ALERG_MAX:]))
        falta = 0 if time.time() - _ALERG["mudo"] < 300 else len(novos[vez:])
    return {e: (lidos[e].get("p") or {}) if isinstance(lidos.get(e), dict) else {} for e in eans}, falta


def alergias(itens=(), cfg=None, vez=ALERG_VEZ):
    """O que a página, a foto e as ferramentas usam: {tem, ligado, aviso, pessoas, itens: {nome: {txt, curto, tipo}}, falta}. itens: [(nome,
    ean, setor)]. Desligado, nada é pedido à base; com vez 0, vale só o que já foi lido."""
    cfg = cfg if cfg is not None else config.ler_config()
    out = {"tem": inventory._integracao_de("cronologia") is not None, "ligado": restock.repor_ligado(cfg, "alergia"), "aviso": "", "pessoas": [], "itens": {}, "falta": 0}
    if not out["ligado"]:
        return out
    if not out["tem"]:
        return dict(out, aviso="O CronologIA não está neste Home Assistant.")
    j = inventory._integracao_de("cronologia")
    if not isinstance(j.get("alergias"), list):
        return dict(out, aviso="Atualize o CronologIA (1.247.0 ou mais novo).")
    quem = allergy_rules.pessoas(j["alergias"])
    if not quem:
        return dict(out, aviso="Marque as alergias no CronologIA: Mais › Família, na pessoa.")
    itens = [x for x in itens if x[2] not in ("farmacias", "petshops")]
    fichas, out["falta"] = alergenos([e for n, e, _ in itens if e and not allergy_rules.FORA.search(allergy_rules.simples(n))], vez)
    for nome, ean, _ in itens:
        x = allergy_rules.avisa(nome, fichas.get(ean) if ean else None, quem)
        if x:
            out["itens"][nome] = x
    return dict(out, pessoas=[x["nome"] for x in quem])


def _alerg_itens(itens):
    """[(nome, ean, setor)] dos itens da lista (os da configuração)."""
    return [(config.nome_item(i), str(i.get("ean") or "") if barcodes.ean_valido(str(i.get("ean") or "")) else "", str(i.get("setor") or "")) for i in itens if isinstance(i, dict) and config.nome_item(i)]


def _aviso_alergia(item, cfg):
    x = alergias(_alerg_itens([item]), cfg, 0)["itens"].get(item["produto"])
    return f" Avise a pessoa: {x['txt']}" if x else ""
