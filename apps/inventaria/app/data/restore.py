"""Importar e restaurar: o que vem num .zip ou num .json."""
import json
import os
import re
import shutil
import threading
import time
import zipfile
import zlib

from data import backup, files, store
import settings
from shared import safe_files
import contextlib


def _media_entries(z: zipfile.ZipFile):
    """Fotos e miniaturas dentro do zip (pastas photos/ e thumbs/, em qualquer nível); E os anexos (anexos/)."""
    for info in z.infolist():
        if info.is_dir() or "__MACOSX" in info.filename:
            continue
        parts = info.filename.split("/")
        if len(parts) >= 2 and parts[-2] in ("photos", "thumbs") and settings.SAFE_FILE.fullmatch(parts[-1]):
            yield info, parts[-2], parts[-1]
        elif len(parts) >= 2 and parts[-2] == "anexos" and settings.ANEXO_FILE.fullmatch(parts[-1]):
            yield info, "anexos", parts[-1]


MAX_INVENTORY = 60 * 1024 * 1024  # Um arquivo de poucos KB pode crescer mil vezes ao abrir e encher a memória


def _zip_inventory(z: zipfile.ZipFile):
    cands = sorted((n for n in z.namelist() if n.split("/")[-1] == "inventario.json" and "__MACOSX" not in n),
                   key=lambda n: n.count("/"))
    if not cands:
        return None
    if z.getinfo(cands[0]).file_size > MAX_INVENTORY:  # visto antes de ler
        raise settings.ApiError(400, f"O inventário do arquivo passa de {MAX_INVENTORY // 1048576} MB, o máximo para importar.")
    try:
        return store.STORE.check_inventory(json.loads(z.read(cands[0]).decode("utf-8-sig")))
    except NotImplementedError:  # antes do RuntimeError, que é a classe dele
        raise settings.ApiError(400, COMPACTADO) from None
    except RuntimeError:  # o zipfile pede a senha
        raise settings.ApiError(400, COM_SENHA) from None
    except (UnicodeDecodeError, ValueError, zipfile.BadZipFile, zlib.error, EOFError):
        raise settings.ApiError(400, DANIFICADO) from None


def _extract_media(z: zipfile.ZipFile) -> int:
    added, total = 0, 0
    for info, kind, name in _media_entries(z):
        if info.file_size > 60 * 1024 * 1024:
            continue
        total += info.file_size
        if total > 8 * 1024 ** 3:
            raise settings.ApiError(400, "As fotos e os anexos do arquivo passam de 8 GB, o máximo para importar.")
        dst = os.path.join(settings.DATA_DIR, kind, name)
        if kind == "anexos":
            os.makedirs(settings.ANEXOS_DIR, exist_ok=True)
        if not os.path.exists(dst):
            try:
                with z.open(info) as src, open(dst + ".tmp", "wb") as out:
                    shutil.copyfileobj(src, out)
            except OSError as e:  # o disco cheio: a foto pela metade não fica
                safe_files.apagar(dst + ".tmp")
                raise settings.nao_gravou(e) from e
            except (zipfile.BadZipFile, zlib.error, EOFError, RuntimeError) as e:  # RuntimeError: a senha e o NotImplementedError
                safe_files.apagar(dst + ".tmp")
                settings.log.warning("Importar: %s %s não abre: %s", "o anexo" if kind == "anexos" else "a foto", name, e)
                raise settings.ApiError(400, COMPACTADO if isinstance(e, NotImplementedError) else COM_SENHA if isinstance(e, RuntimeError) else DANIFICADO) from None
            if kind == "anexos":
                os.chmod(dst + ".tmp", 0o600)
            os.replace(dst + ".tmp", dst)
            if kind == "photos":
                added += 1
    return added


def _open_zip(path):
    try:
        return zipfile.ZipFile(path)
    except (zipfile.BadZipFile, OSError):
        raise settings.ApiError(400, INCOMPLETO) from None


def inspect_file(path: str) -> dict:
    """O que tem no arquivo enviado: inventário completo, só fotos (parte de um backup) ou JSON."""
    if zipfile.is_zipfile(path):
        with _open_zip(path) as z:
            data = _zip_inventory(z)
            media = list(_media_entries(z))
            photos = sum(1 for _, kind, _ in media if kind == "photos")
            if data is not None:
                return {"kind": "backup", "hasData": True, "items": len(data["items"]), "rooms": len(data["rooms"]), "photos": photos}
            if media:
                return {"kind": "photos", "hasData": False, "items": 0, "rooms": 0, "photos": photos}
        raise settings.ApiError(400, NAO_E_BACKUP)
    data = _json_inventory(path)
    return {"kind": "json", "hasData": True, "items": len(data["items"]), "rooms": len(data["rooms"]), "photos": 0}


def _json_inventory(path: str):
    """O inventário de um .json exportado. Um .zip sem o fim (começa com PK, mas o zipfile não abre) é o INCOMPLETO; o resto que não é um inventário,
    o NAO_E_BACKUP (os textos da família)."""
    with open(path, "rb") as f:
        if f.read(2) == b"PK":
            raise settings.ApiError(400, INCOMPLETO)
    try:
        with open(path, encoding="utf-8-sig") as f:
            return store.STORE.check_inventory(json.load(f))
    except (UnicodeDecodeError, ValueError):
        raise settings.ApiError(400, NAO_E_BACKUP) from None


MIDIA_LOCK = threading.Lock()  # A faxina e o importar, um de cada vez


def restore_zip(path: str, prefix: str):
    """Restaura um .zip: com inventario.json troca o inventário e traz as fotos; sem ele (parte só de fotos)
    apenas acrescenta as fotos, sem mexer nos itens. Devolve (backup de segurança, fotos novas, trocou dados)."""
    with MIDIA_LOCK:
        return _restore_zip(path, prefix)


def _restore_zip(path: str, prefix: str):
    with _open_zip(path) as z:
        data = _zip_inventory(z)
        if data is None:
            if not any(True for _ in _media_entries(z)):
                raise settings.ApiError(400, NAO_E_BACKUP)
            return None, _extract_media(z), False
        safety = backup.safety_backup(prefix)
        added = _extract_media(z)
    store.STORE.replace_all(data, "import" if "importar" in prefix else "restore")
    return safety, added, True


def restore_backup(name: str):
    if not settings.BACKUP_NAME.fullmatch(name or ""):
        raise settings.ApiError(400, "Nome de backup inválido.")
    path = os.path.join(settings.SHARE_DIR, name)
    if not os.path.isfile(path):
        raise settings.ApiError(404, "Backup não encontrado na pasta share/inventario.")
    return restore_zip(path, "antes-de-restaurar")[0]


# -- envio de arquivos grandes em partes (o Ingress do Home Assistant limita cada pedido a 16 MB)
UPLOAD_ID = re.compile(r"[a-f0-9]{16}")
UPLOAD_CHUNK = 4 * 1024 * 1024
UPLOAD_MAX = 4 * 1024 ** 3
# Os erros do Importar e das pastas do Home Assistant, iguais nos 8 apps; o detalhe vai para o registro
NO_API = ("O InventarIA não consegue falar com o Home Assistant. Reinicie o InventarIA em Configurações › Aplicativos do Home "
          "Assistant.")
GRANDE_IMPORTAR = f"O arquivo passa de {UPLOAD_MAX // 1048576} MB, o máximo para importar."
NAO_E_BACKUP = "Este arquivo não é um backup do InventarIA. Escolha o arquivo de um Exportar ou de um backup."
DANIFICADO = "O arquivo está danificado. Exporte de novo e tente outra vez."
INCOMPLETO = "O arquivo está incompleto ou não é um backup. Baixe de novo e tente outra vez."
COMPACTADO = "O arquivo foi compactado de um jeito que o InventarIA não lê. Use o arquivo do Exportar como veio."
COM_SENHA = "O .zip tem senha. Use um backup sem senha."
SEM_MIDIA = ("O InventarIA não consegue gravar na pasta de mídia do Home Assistant, por onde os arquivos vão à IA. Confira se há "
             "espaço livre e reinicie o InventarIA em Configurações › Aplicativos do Home Assistant.")
SEM_SHARE = ("O InventarIA não consegue gravar na pasta do Home Assistant onde ficam os backups. Confira se há espaço livre e "
             "reinicie o InventarIA em Configurações › Aplicativos do Home Assistant.")


def upload_paths(uid: str):
    if not UPLOAD_ID.fullmatch(uid or ""):
        raise settings.ApiError(404, "Envio não encontrado.")
    base = os.path.join(settings.TMP_DIR, f"upload-{uid}")
    return base + ".part", base + ".json"


def upload_meta(uid: str):
    part, meta = upload_paths(uid)
    m = files.read_json(meta)
    if m is None or not os.path.exists(part):
        raise settings.ApiError(404, "Este envio expirou. Comece de novo.")
    return part, meta, m


def cleanup_uploads(max_age=24 * 3600):
    with contextlib.suppress(OSError):
        for n in os.listdir(settings.TMP_DIR):
            p = os.path.join(settings.TMP_DIR, n)
            if n.startswith("upload-") and time.time() - os.path.getmtime(p) > max_age:
                os.unlink(p)


def drop_upload(uid: str):
    for p in upload_paths(uid):
        with contextlib.suppress(OSError):
            os.unlink(p)
