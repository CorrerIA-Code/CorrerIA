"""O lado do app antigo na mudança de repositório: guarda a cópia que o app novo recebe (shared/python/moved_app.py). Os apps antigos já saíram do ar; os testes
usam isto para montar uma cópia como a que eles deixaram."""
import contextlib
import json
import os
import shutil
import sqlite3
from datetime import datetime

from shared import moved_app as M

OUT_MARK = {"options.json", "mudanca-recebida.json"}  # o options.json é do Home Assistant: cada instalação tem o seu
ENDS = ("-wal", "-shm", "-journal", ".tmp", ".parte")


def _files(root):
    """Os arquivos da pasta de dados que vão, pelo caminho com barras. Nada de atalho (o Chrome virtual cria uns): poderia levar para fora dela."""
    for folder, folders, names in os.walk(root):
        rel = os.path.relpath(folder, root).replace(os.sep, "/")
        folders[:] = sorted(p for p in folders if not os.path.islink(os.path.join(folder, p)) and not (rel == "." and (p.startswith(M.STORES) or p.startswith("."))))
        for n in sorted(names):
            c = os.path.join(folder, n)
            if os.path.islink(c) or not os.path.isfile(c) or n.endswith(ENDS) or (rel == "." and n in OUT_MARK):
                continue
            yield n if rel == "." else f"{rel}/{n}"


def _database(full_path):
    with open(full_path, "rb") as f:
        return f.read(16) == b"SQLite format 3\0"


def _copy_database(src, to):
    """O banco em uso: a cópia do próprio SQLite, inteira mesmo com alguém gravando."""
    middle = to + ".parte"
    os.makedirs(os.path.dirname(to), mode=0o700, exist_ok=True)
    try:
        with contextlib.closing(sqlite3.connect(src, timeout=30)) as a, contextlib.closing(sqlite3.connect(middle)) as b:
            a.backup(b)
            b.execute("PRAGMA journal_mode=DELETE")
        return M._copy(middle, to)
    finally:
        with contextlib.suppress(OSError):
            os.remove(middle)


def prepare(data, share, app, version):
    """No app antigo: guarda a cópia completa na pasta share. Devolve {arquivos, tamanho}. ChangeError: a frase para a tela."""
    try:
        os.makedirs(share, exist_ok=True)
    except OSError as e:
        raise M.ChangeError(f"Não consegui abrir a pasta share do Home Assistant ({e}).") from e
    names = list(_files(data))
    if not names:
        raise M.ChangeError("Este módulo ainda não tem dados para levar.")
    M._fits(share, sum(os.path.getsize(os.path.join(data, *n.split("/"))) for n in names))
    part, ready = os.path.join(share, M.FOLDER + ".parte"), os.path.join(share, M.FOLDER)
    shutil.rmtree(part, ignore_errors=True)
    try:
        os.makedirs(part, mode=0o700)
        profiles = {}
        for n in names:
            src, to = os.path.join(data, *n.split("/")), os.path.join(part, "dados", *n.split("/"))
            try:
                profiles[n] = _copy_database(src, to) if _database(src) else M._copy(src, to)
            except FileNotFoundError:  # saiu no meio (uma cópia antiga apagada na hora)
                continue
        info_card = {"app": app, "versao": version, "em": datetime.now().astimezone().isoformat(timespec="seconds"), "arquivos": profiles}
        with os.fdopen(os.open(os.path.join(part, "mudanca.json"), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
            json.dump(info_card, f, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        shutil.rmtree(ready, ignore_errors=True)
        os.rename(part, ready)
    except (OSError, sqlite3.Error) as e:
        shutil.rmtree(part, ignore_errors=True)
        raise M.ChangeError(f"Não consegui guardar a cópia ({e}). Nada mudou neste módulo.") from e
    return {"arquivos": len(profiles), "tamanho": sum(x["tamanho"] for x in profiles.values())}


def give_up(share):
    """Apaga a cópia guardada na pasta share, também a que ficou pela metade: ela tem as chaves e as senhas."""
    for n in (M.FOLDER, M.FOLDER + ".parte"):
        shutil.rmtree(os.path.join(share, n), ignore_errors=True)


def stored(share):
    """A cópia que espera o app novo: {versao, em, arquivos, tamanho}, ou None."""
    try:
        with open(os.path.join(share, M.FOLDER, "mudanca.json"), encoding="utf-8") as f:
            d = json.load(f)
        return {"versao": d["versao"], "em": d["em"], "arquivos": len(d["arquivos"]), "tamanho": sum(x["tamanho"] for x in d["arquivos"].values())}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None
