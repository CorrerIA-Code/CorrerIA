"""Importar: o .zip ou o .json do Exportar, e as fotos dos investimentos."""
import base64
import io
import json
import os
import secrets
import shutil
import time
import zipfile
import zlib
from datetime import datetime

from data import house, store
from integrations import apps
import settings
from shared import security, upload_parts
import contextlib

UPLOADS = upload_parts.Uploads(os.path.join(settings.DATA_DIR, "importando"), settings.INCOMPLETE)

# ---------------------------------------------------------------- importar

def _read_zip(source, size):
    """source: o arquivo, no disco ou na memória. O gerencia.json de um .zip do Exportar ou de um backup, com as fotos gravadas em /data/fotos. Os erros são os da família: sem o fim
    do .zip, INCOMPLETO; o que abre e não lê (o CRC, o deflate, o JSON), DANIFICADO; sem o .json, NOT_A_BACKUP; a senha e a compressão
    que o zipfile não lê, os delas."""
    try:
        z = zipfile.ZipFile(source)
    except (zipfile.BadZipFile, OSError) as e:
        raise ValueError(settings.INCOMPLETE) from e
    try:
        with z:
            target = next((n for n in z.namelist() if n.endswith("gerencia.json")), None)
            target = target or next((n for n in z.namelist() if n.endswith(".json")), None)
            if not target:
                raise ValueError(settings.NOT_A_BACKUP)
            photos = [n for n in dict.fromkeys(z.namelist()) if n.startswith("fotos/") and settings.RE_PHOTO.fullmatch(os.path.basename(n))]
            # o tamanho de tudo aberto, antes de ler: o zipfile nunca lê além do que o arquivo diz, e o que diz menos falha no CRC
            opened = sum(z.getinfo(n).file_size for n in [target, *photos])
            if opened > max(settings.GROWS * size, settings.MAX_OPEN):
                raise ValueError(settings.DAMAGED)
            if shutil.disk_usage(settings.DATA_DIR).free < opened:
                raise ValueError("Falta espaço livre para importar as fotos. Libere espaço e tente de novo.")
            new_item = security.external_json(z.read(target).decode("utf-8-sig"))
            os.makedirs(settings.PHOTOS, exist_ok=True)
            for n in photos:
                with open(os.path.join(settings.PHOTOS, os.path.basename(n)), "wb") as f, z.open(n) as photo:
                    shutil.copyfileobj(photo, f)
    except NotImplementedError as e:  # antes do RuntimeError, que é a classe dele
        raise ValueError(settings.COMPRESSED) from e
    except RuntimeError as e:  # o zipfile pede a senha
        raise ValueError(settings.WITH_PASSWORD) from e
    except (zipfile.BadZipFile, zlib.error, EOFError, KeyError, UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ValueError(settings.DAMAGED) from e
    return new_item


def do_import(source, name):
    """source: os bytes de um pedido só ou o caminho do arquivo que chegou em partes."""
    name = (name or "").lower()
    with (io.BytesIO(source) if isinstance(source, bytes) else open(source, "rb")) as f:
        first, size = f.read(2), f.seek(0, os.SEEK_END)
        f.seek(0)
        if first == b"PK" or name.endswith(".zip"):
            new_item = _read_zip(f, size)
        else:
            new_item = _read_json(f)
    if not isinstance(new_item, dict) or not isinstance(new_item.get("investimentos"), list):
        raise ValueError(settings.NOT_A_BACKUP)
    with store.LOCK:
        current = store.load()
        before = apps.published_before(current)
        store.store_version("antes-de-importar", force=True)
        d = house.normalize(new_item)
        d["rev"] = current["rev"] + 1
        store.save(d, version=False, on_top=True)
    apps.publish_if_changed(before, d)
    return d


def _read_json(f):
    try:
        return security.external_json(f.read().decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ValueError(settings.NOT_A_BACKUP) from e


def in_parts(action, c, data=b""):
    """O arquivo grande, em partes: começar {tamanho}; parte {id, de} e os bytes; fim {id, tamanho, nome}, que importa; desistir {id}."""
    uid = str(c.get("id") or "")
    if action == "comecar":
        return UPLOADS.start(c.get("tamanho"))
    if action == "parte":
        return UPLOADS.add(uid, int(c.get("de") or 0), data)
    try:
        return do_import(UPLOADS.finished(uid, c.get("tamanho")), str(c.get("nome") or "")) if action == "fim" else {"ok": True}
    finally:
        UPLOADS.drop(uid)


# ---------------------------------------------------------------- fotos dos investimentos

def photos_used(d):
    used = set()
    for inv in d.get("investimentos", []):
        for f in inv.get("fotos") or []:
            if isinstance(f, str) and settings.RE_PHOTO.fullmatch(f):
                used.add(f)
    return used


def save_photo(body):
    b64 = str(body.get("jpg") or "")
    if b64.startswith("data:"):
        b64 = b64.split(",", 1)[-1]
    try:
        raw = base64.b64decode(b64, validate=True)
    except (ValueError, TypeError):
        raise ValueError("Imagem inválida.") from None
    if len(raw) < 200 or raw[:2] != b"\xff\xd8":
        raise ValueError("Envie a imagem em JPG.")
    if len(raw) > 8 * 1024 * 1024:
        raise ValueError("Imagem grande demais.")
    os.makedirs(settings.PHOTOS, exist_ok=True)
    name = f"{datetime.now():%Y%m%d-%H%M%S}-{secrets.token_hex(3)}.jpg"
    tmp = os.path.join(settings.PHOTOS, name + ".tmp")
    with open(tmp, "wb") as f:
        f.write(raw)
    os.replace(tmp, os.path.join(settings.PHOTOS, name))
    return {"arquivo": name}


def clear_photos(d, days=7):
    """Apaga imagens que nenhum investimento usa há mais de uma semana (as versões anteriores podem voltar a usar). A data do arquivo é o último dia em
    que alguém o usou: a de uma imagem em uso anda uma vez por dia."""
    if not os.path.isdir(settings.PHOTOS):
        return
    used, now = photos_used(d), time.time()
    for n in os.listdir(settings.PHOTOS):
        p = os.path.join(settings.PHOTOS, n)
        with contextlib.suppress(OSError):
            age = now - os.path.getmtime(p) if settings.RE_PHOTO.fullmatch(n) else 0
            if n in used and age > 86400:
                os.utime(p)
            elif n not in used and age > days * 86400:
                os.remove(p)
