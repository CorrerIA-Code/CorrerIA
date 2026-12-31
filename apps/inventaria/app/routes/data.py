"""Rotas: exportar, backup, importar, versões, apagados e começar do zero."""
import json
import os
import secrets
import tempfile
import zipfile
from datetime import datetime

from data import backup, files, restore, store, tables
from helpers import dates
from integrations import apps as integrations_apps, economia, resolvia
from services import attachments as services_attachments, deleted, pending_notices
import settings


def r_tables(h, query):
    h.send_json({"tables": tables.LIMITS.for_screen()})


def r_tables_refresh(h, query):
    h.send_json({**tables.LIMITS.refresh_now(), "prazos": tables.law()})


def r_export(h, kind, query):
    backup.require_data()
    day = datetime.now().strftime("%Y-%m-%d")
    if kind == "csv":
        body = backup.export_csv_bytes()
        return h.send_bytes(200, body, "text/csv; charset=utf-8",
                            {"Content-Disposition": f'attachment; filename="inventario-{day}.csv"', "Cache-Control": "no-store"})
    if kind == "db":  # Uma cópia do banco, para consultar em outro programa
        h.admins_only("/api/export.db")
        try:
            return h.send_bytes(200, store.DATABASE.download(), "application/vnd.sqlite3",
                                {"Content-Disposition": f'attachment; filename="inventaria-{day}.db"', "Cache-Control": "no-store"})
        except ValueError as e:
            raise settings.ApiError(409, str(e)) from None
    if kind == "json":
        with store.STORE.lock:
            body = json.dumps(store.STORE.data, ensure_ascii=False, indent=1).encode("utf-8")
        return h.send_bytes(200, body, "application/json; charset=utf-8",
                            {"Content-Disposition": f'attachment; filename="inventario-{day}.json"', "Cache-Control": "no-store"})
    fd, tmp = tempfile.mkstemp(dir=settings.TMP_DIR, prefix="upload-", suffix=".zip")
    try:
        with os.fdopen(fd, "wb") as f:
            backup.write_zip(f)
        h.send_disco(tmp, "application/zip", f"inventario-{day}.zip")
    finally:
        os.unlink(tmp)
    return None


def r_news(h, query):
    """Sobre › Novidades da versão: a que está rodando e as cinco de antes."""
    h.send_json({"versoes": settings.NEWS_ITEMS_VERSION})


def r_backups(h, query):
    h.send_json({"backups": backup.backups_list(notifies=True), "dir": "share/inventario", "available": backup.share_available(), **({"sem_espaco": True} if backup.without_space() else {})})


def r_backup_create(h, query):
    h.read_body()
    h.send_json({"backup": backup.create_backup(), "backups": backup.backups_list()}, 201)


def r_backup_restore(h, query):
    body = h.read_body()
    before = backup.parts_of(store.STORE.data)
    safety = restore.restore_backup(body.get("name"))
    h.send_json(backup.with_enabled({"ok": True, "safety": safety, "rev": store.STORE.data["rev"]}, before))


def r_import(h, query):
    body = h.read_body()
    data = store.STORE.check_inventory(body.get("data"))
    backup.safety_backup("antes-de-importar")
    store.STORE.replace_all(data, "import")
    h.send_json(backup.with_enabled({"ok": True, "rev": store.STORE.data["rev"]}))


def r_upload_start(h, query):
    body = h.read_body()
    try:
        size = int(body.get("size") or 0)
    except (TypeError, ValueError):
        size = 0
    if size > restore.UPLOAD_MAX:
        raise settings.ApiError(400, restore.BIG_IMPORT)
    if size <= 0:  # Um arquivo vazio
        raise settings.ApiError(400, restore.INCOMPLETE)
    restore.cleanup_uploads()
    uid = secrets.token_hex(8)
    part, meta = restore.upload_paths(uid)
    open(part, "wb").close()
    files.write_json_atomic(meta, {"name": str(body.get("name") or "")[:200], "size": size, "created": dates.now_iso()})
    h.send_json({"id": uid, "chunk": restore.UPLOAD_CHUNK}, 201)


def r_upload_chunk(h, uid, query):
    part, _, m = restore.upload_meta(uid)
    try:
        offset = int((query.get("offset") or ["0"])[0])
    except ValueError:
        raise settings.ApiError(400, "Posição inválida.") from None
    data = h.read_raw(restore.UPLOAD_CHUNK * 4)
    cur = os.path.getsize(part)
    if offset < 0 or offset > cur:
        raise settings.ApiError(409, "Parte fora de ordem.", received=cur)
    if offset + len(data) > m["size"]:
        raise settings.ApiError(400, "O arquivo passou do tamanho informado.")
    with open(part, "r+b") as f:
        f.seek(offset)
        f.write(data)
        f.truncate(offset + len(data))
    h.send_json({"received": offset + len(data), "size": m["size"]})


def r_upload_restore(h, uid, query):
    h.read_body()
    part, _, m = restore.upload_meta(uid)
    if os.path.getsize(part) != m["size"]:
        raise settings.ApiError(400, "O envio do arquivo não terminou. Tente de novo.")
    added, replaced = 0, True
    try:
        if zipfile.is_zipfile(part):
            safety, added, replaced = restore.restore_zip(part, "antes-de-importar")
        else:
            data = restore._json_inventory(part)
            safety = backup.safety_backup("antes-de-importar")
            store.STORE.replace_all(data, "import")
    finally:
        restore.drop_upload(uid)
    with store.STORE.lock:
        out = {"ok": True, "rev": store.STORE.data["rev"], "items": len(store.STORE.data["items"]), "rooms": len(store.STORE.data["rooms"]),
               "safety": safety, "photosAdded": added, "replaced": replaced}
    h.send_json(backup.with_enabled(out) if replaced else out)


def r_upload_info(h, uid, query):
    part, _, m = restore.upload_meta(uid)
    if os.path.getsize(part) != m["size"]:
        raise settings.ApiError(400, "O envio do arquivo não terminou. Tente de novo.")
    h.send_json(restore.inspect_file(part))


def r_upload_cancel(h, uid, query):
    h.read_body()
    restore.upload_paths(uid)
    restore.drop_upload(uid)
    h.send_json({"ok": True})


def r_history(h, query):
    h.send_json({"history": store.STORE.history_list()})


def r_erase(h, query):
    """Configurações > Dados > Começar do zero: apaga os cômodos (com a área Bens) e os itens, só com a confirmação da tela e
    depois de guardar uma versão (Versões anteriores, "antes de apagar tudo"). As categorias, as opções e as fotos no disco
    ficam: restaurar a versão traz tudo de volta."""
    body = h.read_body()
    if not isinstance(body, dict) or body.get("confirm") is not True:
        raise settings.ApiError(400, "Confirme para apagar tudo.")
    with store.STORE.lock:
        store.STORE.snapshot_if_due(force=True, reason="erase")
        usage = store.STORE.attachments_in_use()
        store.STORE._mark_all()  # os números de agora não voltam (o ResolvIA e as novidades ligam pelo id do item)
        store.STORE.data["rooms"] = []
        store.STORE.data["items"] = []
        store.STORE.data.pop("sold", None)
        store.STORE.data.pop("odiados", None)
        store.STORE.data.pop("amados", None)
        store.STORE.data.pop("lentNames", None)
        store.STORE.save(new_item=True)
        store.STORE.deleted.reset()
        with economia._ECO_SHOPPING_LOCK:
            files.write_json_atomic(integrations_apps.ECO_SHOPPING_FILE, {})
        with resolvia._LINK_LOCK:  # A ligação que esperava o ResolvIA era com um item que não existe mais
            files.write_json_atomic(resolvia.LINK_FILE, [])
        pending_notices.forget_waiting()
        services_attachments.loose_attachments(None, usage)  # Contam 30 dias de hoje: a versão de antes pode voltar
        rev = store.STORE.data["rev"]
    settings.log.info("Começar do zero: cômodos e itens apagados (a versão de antes ficou em Versões anteriores)")
    h.send_json({"ok": True, "rev": rev})


def r_deleted(h, query):
    h.send_json({"apagados": deleted.deleted_list()})


def r_deleted_restore(h, query):
    h.send_json(deleted.bring_back(h.read_body().get("id")))


def r_history_restore(h, query):
    name = h.read_body().get("name") or ""
    if not settings.HISTORY_NAME.fullmatch(name):
        raise settings.ApiError(400, "Versão inválida.")
    try:
        data = files.read_json(os.path.join(settings.HISTORY_DIR, name))
    except (ValueError, OSError):
        raise settings.ApiError(400, "Esta versão está corrompida. Escolha outra.") from None
    if data is None:
        raise settings.ApiError(404, "Versão não encontrada.")
    before = backup.parts_of(store.STORE.data)
    store.STORE.replace_all(data)
    h.send_json(backup.with_enabled({"ok": True, "rev": store.STORE.data["rev"]}, before))
