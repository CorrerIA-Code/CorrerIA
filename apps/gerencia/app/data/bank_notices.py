"""Os avisos do banco que esperam a pessoa dizer se é compra, e as formas que a casa aprendeu com as respostas.

Ficam fora do banco de dados de propósito: o Exportar, o backup da pasta share, as Versões e a cópia do dia levam o banco. O texto do aviso sai em
7 dias, ou quando a pessoa responde, e fica fora também do backup do Home Assistant (o backup_exclude do config.yaml)."""
import json
import os
from datetime import datetime, timedelta

import settings
from shared import safe_files

PENDING_FILE = os.path.join(settings.DATA_DIR, "avisos_banco.json")
LEARNED_FILE = os.path.join(settings.DATA_DIR, "avisos_aprendidos.json")
KEEP = timedelta(days=7)
MAX_PENDING, MAX_LEARNED = 30, 60
TEXTS = ("id", "app", "banco", "pessoa", "quando", "texto", "loja")
FORM = ("id", "app", "banco", "forma")


def _items(path, key, valid, when_broken):
    try:
        found = safe_files.ler_json(path).get(key)
    except OSError:  # não existe, ou o cartão não leu desta vez
        return []
    except (ValueError, AttributeError):
        when_broken(path)
        return []
    return [x for x in found if isinstance(x, dict) and valid(x)] if isinstance(found, list) else []


def _save(path, key, items):
    if items:
        safe_files.gravar(path, json.dumps({key: items}, ensure_ascii=False, indent=1), 0o600)
    else:
        safe_files.apagar(path)


def _is_text(item):
    try:
        datetime.fromisoformat(item["quando"])
        return all(isinstance(item.get(k), str) for k in TEXTS) and item["valor"] > 0 and item["total"] > 0 and isinstance(item["vezes"], int)
    except (KeyError, TypeError, ValueError):
        return False


def _is_form(item):
    return all(isinstance(item.get(k), str) for k in FORM) and bool(item["id"] and item["forma"]) and isinstance(item.get("compra"), bool)


def pending(now=None):
    """Os que ainda valem, do mais novo para o mais velho; os de mais de 7 dias não saem daqui nem para a tela."""
    since = (now or datetime.now()) - KEEP
    found = _items(PENDING_FILE, "avisos", _is_text, safe_files.apagar)  # o arquivo estragado sai: o texto não pode passar dos 7 dias
    return sorted((x for x in found if datetime.fromisoformat(x["quando"]) > since), key=lambda x: x["quando"], reverse=True)


def drop_expired(now=None):
    """Tira do disco o que passou de 7 dias."""
    left = pending(now)
    if len(left) != len(_items(PENDING_FILE, "avisos", lambda x: True, safe_files.apagar)):
        save_pending(left)


def save_pending(items):
    _save(PENDING_FILE, "avisos", sorted(items, key=lambda x: x["quando"], reverse=True)[:MAX_PENDING])


def has_pending_file():
    return os.path.exists(PENDING_FILE)


def learned():
    """As formas aprendidas, da mais nova para a mais velha: {id, app, banco, forma, compra, cartao}."""
    return _items(LEARNED_FILE, "formas", _is_form, lambda path: safe_files.guardar_ruim(path, log=settings.log))


def save_learned(items):
    _save(LEARNED_FILE, "formas", items[:MAX_LEARNED])


def forget_pending():
    """O Começar do zero e a chave desligada."""
    safe_files.apagar(PENDING_FILE)
