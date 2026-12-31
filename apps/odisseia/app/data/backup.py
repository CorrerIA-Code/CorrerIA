"""Exportar, backup, importar, restaurar e começar do zero."""
import io
import json
import os
import re
import shutil
import threading
import time
import zipfile
import zlib
from datetime import datetime, timedelta

from helpers import spreadsheet
from services import title_rules as R
from services import sagas as SG
from integrations import tmdb as T
from ai import conversation
from ai import tools
from data import progress
from data import store
from integrations import correria_odisseia as correria
from integrations import home_assistant
from integrations import sensors
from services import covers
from services import pending_notices
from services import stores
from services import streaming
from services import titles
from services import watched
import settings
from shared import kept_copies, safe_files, upload_parts
from shared.dates import day_or_none
from shared.text import fold_symbols
import contextlib

# ---------------------------------------------------------------- Dados: exportar, backup, importar, versões, começar do zero

def build_zip():
    with settings.LOCK:
        d, days = store.read(), progress.progress_copy()
    if isinstance(d, store._DidNotOpen):  # A casa vazia de quem não abriu: guardada dez vezes, tirava o último backup bom
        raise store.DataError(store.DID_NOT_OPEN)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("odisseia.json", json.dumps({**d, **({"andamento": days} if days else {})}, ensure_ascii=False, indent=1))
        z.writestr("manifesto.json", json.dumps({"app": "odisseia", "nome": "OdisseIA", "versao": settings.VERSION, "gravado_em": datetime.now().astimezone().isoformat(timespec="seconds")}))
        for t in d["titulos"]:
            if t.get("capa") and os.path.exists(covers.cover_path(t["capa"])):
                z.write(covers.cover_path(t["capa"]), "capas/" + t["capa"], compress_type=zipfile.ZIP_STORED)
    return buf.getvalue()


def export_spreadsheet():
    """Dados › Exportar › Planilha (Excel): a lista à vista (sem os tipos desligados), pelo tipo e pelo nome."""
    with settings.LOCK:
        d = store.read()
    if isinstance(d, store._DidNotOpen):
        raise store.DataError(store.DID_NOT_OPEN)
    names, order = {p["id"]: p["nome"] for p in home_assistant.people_list()}, list(R.KINDS)
    columns = [("Nome", 44, lambda t: t["nome"]), ("Tipo", 10, lambda t: R.KINDS[t["tipo"]]), ("Situação", 16, R.situation_name),
               *([("Quem", 26, lambda t: ", ".join(names.get(p, p[7:]) for p in t["quem"]))] if d["ajustes"]["quem"] else []),
               ("Categoria", 20, lambda t: R.category_name(d, t)),
               *([("Concluído em", 14, lambda t: day_or_none(t.get("visto_em")))] if R.store_completed(d) else [])]
    ts = sorted(R.visible(d), key=lambda t: (order.index(t["tipo"]), fold_symbols(t["nome"])))
    return spreadsheet.xlsx("Lista", [c[0] for c in columns], [[c[2](t) for c in columns] for t in ts], [c[1] for c in columns])


def download_database():
    """Dados › Exportar › Banco de dados (SQLite): uma cópia do odisseia.db, sem as chaves (que nunca ficam nele)."""
    if isinstance(store.read(), store._DidNotOpen):
        raise store.DataError(store.DID_NOT_OPEN)
    return store.DATABASE.download()


def zip_name():
    return f"odisseia-{datetime.now().strftime('%Y-%m-%d-%H%M%S')}.zip"


def backups():
    try:
        names = sorted((n for n in os.listdir(settings.BACKUPS) if re.match(r"^odisseia-[\d-]+\.zip$", n)), reverse=True)
    except OSError:
        return []
    out = []
    for n in names:
        p = os.path.join(settings.BACKUPS, n)
        out.append({"nome": n, "em": datetime.fromtimestamp(os.path.getmtime(p)).isoformat(timespec="seconds"), "tamanho": os.path.getsize(p), "motivo": ""})
    return out


BACKUP_LOCK = threading.RLock()  # Um backup de cada vez, o da pessoa e o sozinho


def make_backup():
    with BACKUP_LOCK:
        datum = build_zip()
        name = zip_name()
        try:
            safe_files.write(os.path.join(settings.BACKUPS, name), datum, 0o600)
        except OSError as e:  # A pasta share cheia ou fora
            settings.log("Backup: não gravou na pasta share", e)
            raise ValueError(settings.NO_SHARE) from e
        for stale in kept_copies.surplus([b["nome"] for b in backups()], kept_copies.how_many(store._choices(), "backup_guardar", settings.BACKUPS), made=name):
            with contextlib.suppress(OSError):
                os.remove(os.path.join(settings.BACKUPS, stale))
        return name


# Dados › Criar backup sozinho, ligado de início
BACKUP_TICK = 3600


def free_space():
    """Os bytes livres onde ficam os backups (os testes trocam: tests/support.py)."""
    return shutil.disk_usage(settings.BACKUPS).free


def without_space():
    """Menos espaço livre do que a casa quer deixar. Sem a resposta (a pasta que não existe), há espaço."""
    try:
        return free_space() < kept_copies.spare(store._choices())
    except OSError:
        return False


def missing_backup():
    """A pasta share deixa gravar e não há nenhum backup dos últimos 7 dias."""
    try:
        os.makedirs(settings.BACKUPS, exist_ok=True)
    except OSError:
        return False
    now, lasts = datetime.now(), timedelta(days=kept_copies.days(store._choices()))
    # Um com a data no futuro (o relógio estava errado) não conta
    return os.access(settings.BACKUPS, os.W_OK) and not any(abs(now - datetime.fromisoformat(b["em"])) < lasts for b in backups())


def auto_backup():
    """O mesmo arquivo do Criar backup, um por semana, sem ninguém tocar. Desligado, com os dados sem abrir, sem nenhum título, com
    outro backup no meio ou com pouco espaço livre, nada. Devolve o nome do que criou, ou ""."""
    if not BACKUP_LOCK.acquire(blocking=False):
        return ""
    try:
        d = store.read()
        if isinstance(d, store._DidNotOpen) or not d["ajustes"]["backup_auto"] or not d["titulos"] or not missing_backup():
            return ""
        if without_space():
            settings.log("Backup sozinho: parado, falta espaço livre na pasta share.")
            return ""
        name = make_backup()
        settings.log("Backup sozinho:", name)
        return name
    except ValueError as e:  # a pasta cheia (o NO_SHARE, já no Registro) ou os dados que pararam de abrir
        settings.log("Backup sozinho:", e)
        return ""
    finally:
        BACKUP_LOCK.release()


def backup_loop():
    time.sleep(60)
    while True:
        try:
            auto_backup()
        except Exception as e:  # noqa: BLE001 (o laço nunca para)
            settings.log("Backup sozinho:", e)
        try:
            store.DATABASE.daily_backup()
        except Exception as e:  # noqa: BLE001
            settings.log("Banco: sem a cópia do dia:", e)
        time.sleep(BACKUP_TICK)


class Covers:
    """As capas de um .zip, lidas uma a uma na hora de gravar: as de uma casa grande não cabem juntas na memória."""

    def __init__(self, package=None, names=()):
        self.package, self.names = package, {os.path.basename(n): n for n in names}

    def __contains__(self, name):
        return name in self.names

    def __iter__(self):
        return iter(self.names)

    def __getitem__(self, name):
        return self.package.read(self.names[name])

    def check(self):
        """Lê cada uma até o fim, sem guardar: uma estragada é dita antes de trocar os dados da casa."""
        for n in self.names.values():
            with self.package.open(n) as f:
                while f.read(1 << 20):
                    pass


def _grew_too_much(opened, size):
    """Um .zip pequeno que abre em gigas enchia a memória ou o disco."""
    if opened > max(settings.GROWS * size, settings.MAX_OPEN):
        raise ValueError(settings.DAMAGED)
    if shutil.disk_usage(settings.DATA_DIR).free < opened:
        raise ValueError("Falta espaço livre para importar as capas. Libere espaço e tente de novo.")


def read_package(source):
    """O que vem num arquivo do Exportar (um .zip com o odisseia.json e as capas) ou só o odisseia.json: (dados, capas). source: os bytes ou o arquivo
    aberto, que fica aberto até as capas serem gravadas. Os erros são os da família: sem o fim do .zip, INCOMPLETO; o que abre e não lê (o CRC, o deflate, o JSON),
    DANIFICADO; sem o odisseia.json ou sem os títulos, NOT_A_BACKUP; a senha e a compressão que o zipfile não lê, os delas."""
    f, cover_list = io.BytesIO(source) if isinstance(source, bytes) else source, Covers()
    first, size = f.read(2), f.seek(0, os.SEEK_END)
    f.seek(0)
    if first == b"PK":
        try:
            z = zipfile.ZipFile(f)
        except (zipfile.BadZipFile, OSError) as e:
            raise ValueError(settings.INCOMPLETE) from e
        try:
            names = set(z.namelist())
            if "odisseia.json" not in names:
                raise ValueError(settings.NOT_A_BACKUP)
            pictures = sorted(n for n in names if re.fullmatch(r"capas/t[0-9a-f]{8}\.(?:jpg|png)", n) and z.getinfo(n).file_size <= T.MAX_IMG)
            _grew_too_much(sum(z.getinfo(n).file_size for n in ["odisseia.json", *pictures]), size)
            raw = json.loads(z.read("odisseia.json").decode("utf-8"))
            cover_list = Covers(z, pictures)
            cover_list.check()
        except NotImplementedError as e:
            raise ValueError(settings.COMPRESSED) from e
        except RuntimeError as e:  # o zipfile pede a senha
            raise ValueError(settings.WITH_PASSWORD) from e
        except (zipfile.BadZipFile, zlib.error, EOFError, KeyError, UnicodeDecodeError, json.JSONDecodeError) as e:
            raise ValueError(settings.DAMAGED) from e
    else:
        try:
            raw = json.loads(f.read().decode("utf-8"))
        except (UnicodeDecodeError, ValueError) as e:
            raise ValueError(settings.NOT_A_BACKUP) from e
    if not isinstance(raw, dict) or not isinstance(raw.get("titulos"), list):
        raise ValueError(settings.NOT_A_BACKUP)
    return {**R.clear_data(raw), "andamento": progress.progress_of_copy(raw.get("andamento"))}, cover_list


def replace_all(new_ones, cover_list, reason):
    """Troca os dados (e as capas) pelos de um arquivo: antes, a versão de agora vai para as Versões anteriores."""
    with settings.LOCK:
        current = store.read()
        if not isinstance(current, store._DidNotOpen):  # a cópia do que não abriu já ficou ao lado
            store.store_version(reason)
        store.forget_return()
        days = new_ones.pop("andamento", None)
        new_ones["rev"] = current["rev"]
        new_ones["ajustes"]["correria"] = correria.correria_is_enabled()  # a ligação com o CorrerIA é desta casa
        used_items = set()
        for t in new_ones["titulos"]:
            if t.get("capa") in cover_list:
                safe_files.write(covers.cover_path(t["capa"]), cover_list[t["capa"]])
            elif titles.no_cover_on_disk(t):  # Uma versão não traz as capas: a do lixo de um dia, ou o laço baixa de novo
                titles.trash_cover(t["capa"])
            if t.get("capa"):
                used_items.add(t["capa"])
        titles.covers_to_trash([t for t in current["titulos"] if t.get("capa") not in used_items], {"titulos": []})
        with contextlib.suppress(OSError):
            for n in os.listdir(settings.COVERS):
                if n not in used_items:
                    covers.delete_cover(n)
        store.save_titles(new_ones, advanced=False, on_top=isinstance(current, store._DidNotOpen))
        if days:
            progress.progress_restore(days)
        watched.forget_import()
        tools.DELETED_ONES.update(em=0.0, titulos=[])  # os apagados pela conversa eram dos dados de antes
    if any(map(titles.no_cover_on_disk, new_ones["titulos"])):
        titles.fetch_covers()
    correria.publish_to_correria()
    if current["ajustes"]["sensores"] and not new_ones["ajustes"]["sensores"]:  # Desligados no arquivo, saem do Home Assistant, como na tela
        threading.Thread(target=sensors.remove_app_sensors, daemon=True).start()
    return new_ones


def restore(origin, name):
    if origin == "backup" and re.match(r"^odisseia-[\d-]+\.zip$", str(name)):
        file = os.path.join(settings.BACKUPS, name)
    elif origin == "versao" and re.match(r"^odisseia-\d{8}-\d{6}-[a-z-]+\.json$", str(name)):
        file = os.path.join(settings.VERSIONS, name)
    else:
        raise ValueError("Escolha um backup ou uma versão da lista.")
    try:
        f = open(file, "rb")
    except OSError as e:
        raise ValueError("Esse arquivo não existe mais.") from e
    with f:
        return replace_all(*read_package(f), "antes de restaurar")


UPLOADS = upload_parts.Uploads(os.path.join(settings.DATA_DIR, "importando"), settings.INCOMPLETE)


def in_parts(action, c, data=b""):
    """O arquivo do Importar, em partes: comecar {tamanho}; parte {id, de} e os bytes; fim {id, tamanho}, que importa; desistir {id}."""
    uid = str(c.get("id") or "")
    if action == "comecar":
        return UPLOADS.start(c.get("tamanho"))
    if action == "parte":
        return UPLOADS.add(uid, c["de"], data)
    try:
        if action == "desistir":
            return {"ok": True}
        with open(UPLOADS.finished(uid, c.get("tamanho")), "rb") as f:
            return {"rev": replace_all(*read_package(f), "antes de importar")["rev"]}
    finally:
        UPLOADS.drop(uid)


def reset():
    """Começar do zero: saem os títulos, as capas, o andamento de cada dia e a Conversa; ficam as categorias, as chaves e os ajustes."""
    with settings.LOCK:
        d = store.read()
        if not isinstance(d, store._DidNotOpen):
            store.store_version("antes de comecar do zero")
        store.forget_return()
        d["ajustes"]["correria"] = correria.correria_is_enabled()
        bad = isinstance(d, store._DidNotOpen)
        d = dict(d)  # o dict: um banco que não abre também sai (a cópia dele ficou ao lado), ou nada gravaria mais
        titles.covers_to_trash(d["titulos"], {"titulos": []})  # Ficam um dia: restaurar a versão traz as capas junto
        d["titulos"], d["ajustes"]["sagas_fora"] = [], []
        store.save_titles(d, on_top=bad)
        progress.progress_forget()
        watched.forget_import()
    with streaming.SAGAS_LOCK:
        stores._write_json(streaming.SAGAS_FILE, SG.clear({}))
    pending_notices.forget()
    conversation.new_conversation()
    tools.DELETED_ONES.update(em=0.0, titulos=[])
    return d
