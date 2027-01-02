"""O vale da casa: em quais lojas ele passa. Não há uma lista confiável de quem aceita qual vale, e por isso é a casa que marca, uma vez por loja:
lojas.vales = {id da loja: [o nome do vale]}. A irmã da tela é o web/helpers/vouchers.js."""
import re

from helpers import text_economia as text
from shared.text_sizes import NAME

MAX_VOUCHERS = 10


def accepted_at(cfg, store):
    """Os vales que passam nesta loja."""
    stores = cfg.get("lojas") if isinstance(cfg.get("lojas"), dict) else {}
    kept = stores.get("vales") if isinstance(stores.get("vales"), dict) else {}
    rows = kept.get(store) if isinstance(kept.get(store), list) else []
    return [v for v in rows if isinstance(v, str) and text.norm(v)]


def names(cfg):
    """Os vales da casa, cada um uma vez."""
    stores = cfg.get("lojas") if isinstance(cfg.get("lojas"), dict) else {}
    kept = stores.get("vales") if isinstance(stores.get("vales"), dict) else {}
    found = {}
    for store in kept:
        for v in accepted_at(cfg, store):
            found.setdefault(text.norm(v), v)
    return sorted(found.values(), key=text.norm)


def passes(cfg, store, voucher):
    return text.norm(voucher) in {text.norm(v) for v in accepted_at(cfg, store)}


def chosen(cfg):
    """O vale do Só onde passa o vale, da Preparação do Roteiro; "" sem ele, ou quando nenhuma loja o aceita mais."""
    kept = str((cfg.get("roteiro") or {}).get("vale") or "")
    return next((v for v in names(cfg) if text.norm(v) == text.norm(kept)), "")


def said(voucher):
    """«vale Alimentação»; o que já se chama vale não leva outro."""
    return voucher if re.match(r"vale\b", voucher, re.I) else f"vale {voucher}"


def keep(cfg, store, wanted):
    """Guarda os vales que passam nesta loja, no lugar dos de antes. O de mesmo nome fica escrito como a casa já o escreve."""
    known, out = {text.norm(v): v for v in names(cfg)}, []
    for s in wanted:
        name = " ".join(str(s or "").split())[:NAME]
        name = known.get(text.norm(name), name)
        if text.norm(name) and name not in out:
            out.append(name)
    stores = cfg.setdefault("lojas", {})
    kept = stores["vales"] = dict(stores.get("vales") or {})
    kept.pop(store, None)
    if out:
        kept[store] = out[:MAX_VOUCHERS]
    return kept.get(store, [])
