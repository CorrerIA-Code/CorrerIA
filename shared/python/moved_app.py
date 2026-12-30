"""A mudança de um app para o repositório novo. No Home Assistant, o app de outro repositório é outro app, com a pasta de dados vazia. O
antigo guarda uma cópia completa da pasta dele (os dados, as fotos, as chaves, as senhas e as contas ligadas) na pasta share; o novo a
recebe ao ligar, confere cada arquivo e só então apaga a cópia. Nada do que já estava no app novo se perde: vai para uma pasta ao lado.

share/<app>/mudanca/dados/…: os arquivos, como estavam na pasta de dados
share/<app>/mudanca/mudanca.json: o app, a versão, quando e, de cada arquivo, o tamanho e o sha256

O mesmo formato no shared/node/moved-app.js."""
import contextlib
import hashlib
import json
import os
import shutil
import sqlite3
import threading
import urllib.request
from datetime import datetime

FOLDER = "mudanca"
OUT_MARK = {"options.json", "mudanca-recebida.json"}  # o options.json é do Home Assistant: cada instalação tem o seu
ENDS = ("-wal", "-shm", "-journal", ".tmp", ".parte")
STORES = "antes-da-mudanca"
SLACK = 200 * 1024 * 1024


class ChangeError(Exception):
    """A frase para a tela."""


def _files(root):
    """Os arquivos da pasta de dados que vão, pelo caminho com barras. Nada de atalho (o Chrome virtual cria uns): poderia levar para fora dela."""
    for folder, folders, names in os.walk(root):
        rel = os.path.relpath(folder, root).replace(os.sep, "/")
        folders[:] = sorted(p for p in folders if not os.path.islink(os.path.join(folder, p)) and not (rel == "." and (p.startswith(STORES) or p.startswith("."))))
        for n in sorted(names):
            c = os.path.join(folder, n)
            if os.path.islink(c) or not os.path.isfile(c) or n.endswith(ENDS) or (rel == "." and n in OUT_MARK):
                continue
            yield n if rel == "." else f"{rel}/{n}"


def _copy(src, to):
    """Copia e devolve {tamanho, sha256}. Só este app lê a cópia."""
    os.makedirs(os.path.dirname(to), mode=0o700, exist_ok=True)
    h, size = hashlib.sha256(), 0
    with open(src, "rb") as f, os.fdopen(os.open(to, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_BINARY", 0), 0o600), "wb") as g:
        while chunk := f.read(1024 * 1024):
            h.update(chunk)
            size += len(chunk)
            g.write(chunk)
        g.flush()
        os.fsync(g.fileno())
    return {"tamanho": size, "sha256": h.hexdigest()}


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
        return _copy(middle, to)
    finally:
        with contextlib.suppress(OSError):
            os.remove(middle)


def _fits(folder, dimension):
    free = shutil.disk_usage(folder).free
    if free < dimension + SLACK:
        raise ChangeError(f"Falta espaço no Home Assistant: a cópia precisa de {round((dimension + SLACK) / 1048576)} MB, e há {round(free / 1048576)} MB livres.")


def prepare(data, share, app, version):
    """No app antigo: guarda a cópia completa na pasta share. Devolve {arquivos, tamanho}. ChangeError: a frase para a tela."""
    try:
        os.makedirs(share, exist_ok=True)
    except OSError as e:
        raise ChangeError(f"Não consegui abrir a pasta share do Home Assistant ({e}).") from e
    names = list(_files(data))
    if not names:
        raise ChangeError("Este módulo ainda não tem dados para levar.")
    _fits(share, sum(os.path.getsize(os.path.join(data, *n.split("/"))) for n in names))
    part, ready = os.path.join(share, FOLDER + ".parte"), os.path.join(share, FOLDER)
    shutil.rmtree(part, ignore_errors=True)
    try:
        os.makedirs(part, mode=0o700)
        profiles = {}
        for n in names:
            src, to = os.path.join(data, *n.split("/")), os.path.join(part, "dados", *n.split("/"))
            try:
                profiles[n] = _copy_database(src, to) if _database(src) else _copy(src, to)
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
        raise ChangeError(f"Não consegui guardar a cópia ({e}). Nada mudou neste módulo.") from e
    return {"arquivos": len(profiles), "tamanho": sum(x["tamanho"] for x in profiles.values())}


def give_up(share):
    """Apaga a cópia guardada na pasta share, também a que ficou pela metade: ela tem as chaves e as senhas."""
    for n in (FOLDER, FOLDER + ".parte"):
        shutil.rmtree(os.path.join(share, n), ignore_errors=True)


def stored(share):
    """A cópia que espera o app novo: {versao, em, arquivos, tamanho}, ou None."""
    try:
        with open(os.path.join(share, FOLDER, "mudanca.json"), encoding="utf-8") as f:
            d = json.load(f)
        return {"versao": d["versao"], "em": d["em"], "arquivos": len(d["arquivos"]), "tamanho": sum(x["tamanho"] for x in d["arquivos"].values())}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def _right_name(n):
    parts = n.split("/")
    return bool(n) and "\\" not in n and "\0" not in n and ":" not in n and not any(p in ("", ".", "..") for p in parts)


def _on_bell(app, service, text=""):
    """O aviso no sino do Home Assistant: quem reinstalou não olha o Registro. Sem o Home Assistant, nada."""
    key = os.environ.get("SUPERVISOR_TOKEN")
    if not key:
        return

    def do_send():
        body = {"notification_id": f"mudanca-{app}", **({"title": "Os dados do módulo antigo não chegaram", "message": text} if text else {})}
        request = urllib.request.Request(f"http://supervisor/core/api/services/persistent_notification/{service}", json.dumps(body).encode(),
                                        {"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
        with contextlib.suppress(OSError, ValueError):
            urllib.request.urlopen(request, timeout=15).close()
    threading.Thread(target=do_send, daemon=True).start()


def receive(data, share, app, log=print):
    """No app novo, antes de abrir os dados: recebe a cópia que o antigo deixou. Devolve a ficha dela, ou None. Nunca derruba o app: se algo não
    confere, a cópia fica onde está e o app abre com o que tem."""
    origin, arriving, checked = os.path.join(share, FOLDER), os.path.join(data, ".chegando"), os.path.join(data, ".conferida")
    try:
        if not os.path.isdir(checked):  # senão, faltou luz no meio da troca: segue dela
            if not os.path.isfile(os.path.join(origin, "mudanca.json")):
                return None
            with open(os.path.join(origin, "mudanca.json"), encoding="utf-8") as f:
                info_card = json.load(f)
            if info_card.get("app") != app:
                raise ChangeError(f"a cópia é do {info_card.get('app')}")
            shutil.rmtree(arriving, ignore_errors=True)
            _fits(data, sum(x["tamanho"] for x in info_card["arquivos"].values()))
            for n, x in info_card["arquivos"].items():
                if not _right_name(n):
                    raise ChangeError(f"nome de arquivo estranho: {n[:80]}")
                src = os.path.join(origin, "dados", *n.split("/"))
                if os.path.islink(src) or _copy(src, os.path.join(arriving, *n.split("/"))) != x:
                    raise ChangeError(f"o arquivo {n} não confere")
            with open(os.path.join(arriving, "mudanca-recebida.json"), "w", encoding="utf-8") as f:
                json.dump({"versao": info_card["versao"], "em": info_card["em"], "arquivos": len(info_card["arquivos"])}, f)
            os.rename(arriving, checked)
        stale_list = [n for n in os.listdir(data) if n not in ("options.json", ".conferida") and not n.startswith(STORES)]
        new_ones = os.listdir(checked)
        if stale_list and not os.path.exists(os.path.join(checked, ".trocando")):  # o que o app novo já tinha fica ao lado
            base = side = os.path.join(data, f"{STORES}-{datetime.now():%Y%m%d-%H%M%S}")
            k = 1
            while os.path.exists(side):  # a troca que recomeçou no mesmo segundo
                k += 1
                side = f"{base}-{k}"
            os.makedirs(side, mode=0o700)
            for n in stale_list:
                os.rename(os.path.join(data, n), os.path.join(side, n))
        open(os.path.join(checked, ".trocando"), "w").close()
        for n in new_ones:
            if n != ".trocando":
                os.rename(os.path.join(checked, n), os.path.join(data, n))
        shutil.rmtree(checked)
        with open(os.path.join(data, "mudanca-recebida.json"), encoding="utf-8") as f:
            received = json.load(f)
        shutil.rmtree(origin, ignore_errors=True)
        _on_bell(app, "dismiss")
        log(f"Mudança: {received['arquivos']} arquivos do módulo antigo ({received['versao']}) recebidos e conferidos. A cópia da pasta share foi apagada.")
        return received
    except (OSError, ValueError, KeyError, TypeError, AttributeError, ChangeError) as e:
        shutil.rmtree(arriving, ignore_errors=True)
        log(f"Mudança: não recebi os dados do módulo antigo ({e}). A cópia continua em {origin}.")
        _on_bell(app, "create", f"Não recebi os dados do módulo antigo ({app}): {e}. **Nada se perdeu**: a cópia continua guardada. Resolva isso e reinicie o módulo, que ele tenta de novo. "
                                "Até lá, não desinstale o módulo antigo.")
        return None
