"""Ler e gravar arquivos sem deixar nada pela metade."""
from shared import database
import json
import os
import secrets

from data import store
from helpers import text_inventaria as text_mod
from shared import safe_files


def free_code(wanted, used: set) -> str:
    """Um código que ainda não é usado, nunca maior que 4: SAL, SAL2… SA10."""
    base = text_mod.room_code(wanted) or "CMD"
    if base not in used:
        return base
    for n in range(2, 1000):
        c = f"{base[:4 - len(str(n))]}{n}"
        if c not in used:
            return c
    return secrets.token_hex(2).upper()


def read_json(path, default=None):
    """O que está guardado nesse arquivo; o dos DOCS vem do banco, com os mesmos erros. Sem ele, o padrão."""
    try:
        if path in store.OF_BANK:
            return store.DATABASE.read(store.OF_BANK[path])
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def read_json_ok(path, default=None):
    """Como read_json, mas um arquivo ilegível vale o padrão (para arquivos de apoio, que se refazem sozinhos)."""
    try:
        return read_json(path, default)
    except (ValueError, OSError):
        return default


def inventory_ok(d) -> bool:
    """O mínimo de um inventário: os cômodos e os itens em listas. Um arquivo cortado, vazio ou com outra coisa não passa."""
    return isinstance(d, dict) and isinstance(d.get("rooms"), list) and isinstance(d.get("items"), list)


def write_json_atomic(path: str, obj) -> None:
    """Grava inteiro ou não grava; o dos DOCS vai para o banco."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if path in store.OF_BANK:
        try:
            store.DATABASE.write(store.OF_BANK[path], obj)
        except database.DatabaseDamaged as e:  # para quem grava, é o disco com defeito
            raise OSError(str(e)) from e
        return
    safe_files.write(path, json.dumps(obj, ensure_ascii=False, indent=1))


def write_private(path: str, text: str) -> None:
    """As chaves e os arquivos com a chave na pasta share."""
    safe_files.write(path, text, 0o600)
