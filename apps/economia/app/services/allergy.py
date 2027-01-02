"""O alergeno de cada item."""
import os
import threading
import time
from datetime import datetime, timedelta

from services import allergy_rules, food_rules
from data import config, files as data_files
from helpers import dates
from integrations import inventory
from matching import barcodes
import settings
from shared.text import fold_words

# ---------- O que a pessoa não pode comer (CronologIA) e o que o produto tem (Open Food Facts) ----------
ALLERGENS_FILE = os.path.join(settings.DATA, "alergenos.json")  # {ean: {"em": dia, "p": a ficha do allergy_rules.py ou {} (o código não está na base)}}
ALLERG_TIME, ALLERG_MAX = 8, 600  # quantos códigos novos por pedido da página (ela pede de novo enquanto falta); quantos ficam guardados
_ALLERG = {"mudo": 0.0}
_ALLERG_LOCK = threading.Lock()


def _allerg_valid(x):
    """A ficha guardada vale 90 dias; o código que não está na base, 15."""
    if isinstance(x, dict) and x.get("p") and "altos" not in x["p"]:  # a ficha de antes de o açúcar, o sal e a gordura serem lidos
        return False
    return isinstance(x, dict) and str(x.get("em") or "") >= (datetime.strptime(dates.today_br(), "%Y-%m-%d") - timedelta(days=90 if x.get("p") else 15)).date().isoformat()


def allergens(eans, occasion=ALLERG_TIME):
    """O que a base diz de cada código: ({ean: a ficha, ou {} sem ela}, quantos faltam perguntar). Só o código vai para a internet."""
    with _ALLERG_LOCK:
        read_set = data_files.read_json(ALLERGENS_FILE)
        read_set = read_set if isinstance(read_set, dict) else {}
        new_ones = [] if time.time() - _ALLERG["mudo"] < 300 else [e for e in dict.fromkeys(eans) if not _allerg_valid(read_set.get(e))]
        they_fit = min(occasion, barcodes.FACTS.room())
        if occasion and not they_fit:  # o limite do minuto: os que faltam ficam para a próxima vez que a lista for aberta
            new_ones = []
        occasion = they_fit
        if new_ones[:occasion]:
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=4) as tp:
                for e, p in zip(new_ones, tp.map(lambda e: barcodes._open_facts_read(e, "allergens_tags,traces_tags,labels_tags,ingredients_text,ingredients_text_pt,nutrient_levels_tags,ingredients_analysis_tags"), new_ones[:occasion])):
                    if p is None:  # sem resposta: não insiste por 5 minutos
                        _ALLERG["mudo"] = time.time()
                    else:
                        read_set[e] = {"em": dates.today_br(), "p": allergy_rules.info_card(p) if p else {}}
            data_files.write_json(ALLERGENS_FILE, dict(sorted(read_set.items(), key=lambda kv: str(kv[1].get("em") if isinstance(kv[1], dict) else ""))[-ALLERG_MAX:]))
        missing = 0 if time.time() - _ALLERG["mudo"] < 300 else len(new_ones[occasion:])
    return {e: (read_set[e].get("p") or {}) if isinstance(read_set.get(e), dict) else {} for e in eans}, missing


def allergies(items=(), cfg=None, occasion=ALLERG_TIME):
    """O que a página, a foto e as ferramentas usam: {tem, ligado, aviso, pessoas, de_la, itens: {nome: {txt, curto, tipo}}, falta}. items: [(nome,
    ean, setor)]. de_la: o que vem do CronologIA, só para mostrar. Desligado, nada é pedido à base; com occasion 0, vale só o que já foi lido."""
    cfg = cfg if cfg is not None else config.load_config()
    shared = inventory._integration_of("cronologia")
    out = {"tem": shared is not None, "ligado": food_rules.switched(cfg), "aviso": "", "pessoas": [], "de_la": food_rules.from_cronologia(), "itens": {}, "falta": 0}
    if not out["ligado"]:
        return out
    who = food_rules.people(cfg)
    if not who:
        old = shared is not None and not isinstance(shared.get("alergias"), list)
        return dict(out, aviso="Atualize o CronologIA (1.247.0 ou mais novo)." if old else "Ninguém marcou nada. Diga o que cada um não pode comer.")
    items = [x for x in items if x[2] not in ("farmacias", "petshops")]
    profiles, out["falta"] = allergens([e for n, e, _ in items if e and not allergy_rules.OUT_MARK.search(fold_words(n))], occasion)
    for name, ean, _ in items:
        x = allergy_rules.notifies(name, profiles.get(ean) if ean else None, who)
        if x:
            out["itens"][name] = x
    return dict(out, pessoas=[x["nome"] or "A casa toda" for x in who])


def _allerg_items(items):
    """[(nome, ean, setor)] dos itens da lista (os da configuração)."""
    return [(config.name_of_item(i), str(i.get("ean") or "") if barcodes.valid_ean(str(i.get("ean") or "")) else "", str(i.get("setor") or "")) for i in items if isinstance(i, dict) and config.name_of_item(i)]


def _allergy_notice(item, cfg):
    x = allergies(_allerg_items([item]), cfg, 0)["itens"].get(item["produto"])
    return f" Avise a pessoa: {x['txt']}" if x else ""


def of_offers(cfg=None):
    """{produto: o aviso} das ofertas da última busca, só pelo nome: nada é perguntado à internet."""
    cfg = cfg if cfg is not None else config.load_config()
    who = food_rules.people(cfg) if food_rules.switched(cfg) else []
    if not who:
        return {}
    found = data_files.read_json(settings.OFFERS, {}) or {}
    names = {str(o.get("produto") or "") for c in found.get("categorias") or [] if isinstance(c, dict) and c.get("id") not in ("farmacias", "petshops") for o in c.get("ofertas") or [] if isinstance(o, dict)}
    return {name: notice for name in names if name and (notice := allergy_rules.notifies(name, None, who))}
