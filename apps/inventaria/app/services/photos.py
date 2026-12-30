"""Guardar a foto de um item."""
import base64
import os
import secrets
from datetime import datetime

import settings
from shared import safe_files


def save_photo(body: dict) -> dict:
    try:
        full = base64.b64decode(body.get("full") or "", validate=True)
        thumb = base64.b64decode(body.get("thumb") or "", validate=True) if body.get("thumb") else None
    except (ValueError, TypeError):
        raise settings.ApiError(400, "Foto inválida.") from None
    if len(full) < 100 or full[:2] != b"\xff\xd8":
        raise settings.ApiError(400, "Envie a foto em JPG.")
    if thumb is not None and thumb[:2] != b"\xff\xd8":
        thumb = None
    name = f"{datetime.now().strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(3)}.jpg"
    try:
        for d, content in ((settings.PHOTOS_DIR, full), (settings.THUMBS_DIR, thumb or full)):
            with open(os.path.join(d, name + ".tmp"), "wb") as f:
                f.write(content)
            os.replace(os.path.join(d, name + ".tmp"), os.path.join(d, name))
    except OSError as e:  # sem espaço: a foto pela metade não fica
        for d in (settings.PHOTOS_DIR, settings.THUMBS_DIR):
            safe_files.delete(os.path.join(d, name + ".tmp")), safe_files.delete(os.path.join(d, name))
        raise settings.did_not_write(e) from e
    return {"file": name}


def photo_path(name) -> str | None:
    """O arquivo da foto de um relatório: a miniatura ou, sem ela, a foto (até 8 MB)."""
    if name and settings.SAFE_FILE.fullmatch(name):
        for folder in (settings.THUMBS_DIR, settings.PHOTOS_DIR):
            p = os.path.join(folder, name)
            if os.path.isfile(p) and os.path.getsize(p) <= 8 * 1024 * 1024:
                return p
    return None
