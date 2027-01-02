"""O nome para comparar mudou num caso: o apóstrofo do iPhone e os outros sinais de fora do ASCII sumiam, e hoje separam, como na tela. O que a casa guardou pelo
nome de antes passa para o de agora."""
import re
import unicodedata

from data import config, files as data_files
from helpers import text_economia as text
import settings


def _old_norm(name):
    t = unicodedata.normalize("NFD", str(name)).encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def moved(names):
    """{o nome de antes: o de agora}, só dos que mudaram."""
    return {old: text.norm(n) for n in names if (old := _old_norm(n)) and old != text.norm(n)}


def names_of(cfg):
    return [n for part in ("lista", "historico") for i in cfg.get(part) or [] if (n := config.name_of_item(i))]


def rekey(kept, keys):
    """O dicionário com as chaves de agora; o que já está na chave certa fica."""
    return {**{keys[k]: v for k, v in kept.items() if k in keys}, **{k: v for k, v in kept.items() if k not in keys}}


def move_house(paths):
    """Ao abrir o módulo. Sem nome mudado, nada é gravado; o que falhar não impede de abrir."""
    try:
        _move(paths)
    except (OSError, ValueError, settings.SearchError) as e:
        settings.log(f"nomes: {e}")


def _move(paths):
    cfg = config.load_config()
    keys = moved(names_of(cfg))
    if not keys:
        return
    for path in paths:
        kept = data_files.read_json(path, {}) or {}
        if isinstance(kept, dict) and keys.keys() & kept.keys():
            data_files.write_json(path, rekey(kept, keys))
    changed = False
    for ready in cfg.get("listas") or []:
        bought = ready.get("comprados") if isinstance(ready, dict) else None
        if isinstance(bought, list) and any(isinstance(k, str) and k in keys for k in bought):
            ready["comprados"] = list(dict.fromkeys(keys.get(k, k) if isinstance(k, str) else k for k in bought))
            changed = True
    if changed:
        config.write_config(cfg)
