"""As versões anteriores."""
from shared import database
from shared import kept_copies
import os
import re
import time
from datetime import datetime

from data import config, documents, files as data_files
import settings
import state
import contextlib

# ---------- versões anteriores do config.json ----------
_version = {"ultima": 0.0}
VERSION_REASONS = {"auto": "automática", "importar": "antes de importar", "restaurar": "antes de restaurar", "limpar": "antes de limpar a lista",
                  "zerar": "antes de começar do zero", "antiga": "de quando o EconomIA estava numa versão antiga"}


# os arquivos que o Começar do zero e o restaurar apagam ou trocam vão junto na versão feita antes deles, em "_dados"
BACKUP_DATA = ("ofertas.json", "comparacoes.json", "precos_dia.json", "pagos.json", "gastos.json", "combustivel_mes.json", "baixou.json")
# A nota das lojas e as que não respondem saem junto, sem ir na cópia: o app volta a saber sozinho. E o que o InventarIA disse por último,
# com o que espera por ele; E desde quando existe o site de cada loja
OUT_AT_ZERO = ("reclame_aqui.json", "sites_desde.json", "mudas.json", "vezes.json", "avisos_pendentes.json", "inventario-lido.json", "inventario-fila.json", "inventario-feitos.json", "alergenos.json", "cmed.db", "cmed.json")


def store_version(reason="auto", force=False):
    if not documents.DATABASE.exists("config") or (not force and kept_copies.is_recent(_version["ultima"], time.time(), settings.VERSION_INTERVAL)):
        return None
    if config.data_did_not_open():  # a cópia do que não abre já está ao lado dele; aqui, ela seria uma versão que também não abre
        for file in (["economia.db"] if os.path.exists(documents.DATABASE.file) else BACKUP_DATA) if reason in ("zerar", "restaurar") else ():
            if os.path.exists(os.path.join(settings.DATA, file)):  # os outros, que vão ser trocados, também ao lado
                config._store_bad(os.path.join(settings.DATA, file), "vai ser trocado, sem uma versão de antes")
        return None
    reason = reason if reason in VERSION_REASONS else "auto"
    os.makedirs(settings.VERSIONS, exist_ok=True)
    name = f"config-{datetime.now().strftime('%Y%m%d-%H%M%S')}-{reason}.json"
    cfg = config._open_config()
    if reason in ("zerar", "restaurar"):
        cfg["_dados"] = {file: data_files.read_json(os.path.join(settings.DATA, file)) for file in BACKUP_DATA}
    data_files.write_json(os.path.join(settings.VERSIONS, name), cfg)
    _version["ultima"] = time.time()
    # As automáticas, as de antes de uma mudança e as de antes de limpar a lista contam à parte, quantas a casa quiser de cada: uma automática nunca
    # tira a de antes de importar, restaurar ou começar do zero. Limpar a lista não pede quem administra: junto, três seguidas tirariam
    # essas
    group = next((g for g in ("-auto.json", "-limpar.json") if name.endswith(g)), "")
    keep = kept_copies.how_many(cfg.get("opcoes"), "versoes_guardar", settings.VERSIONS)
    for stale in kept_copies.surplus(sorted((f for f in os.listdir(settings.VERSIONS) if f.endswith(".json")
                                             and (f.endswith(group) if group else not f.endswith(("-auto.json", "-limpar.json")))), reverse=True), keep, made=name):
        with contextlib.suppress(OSError):
            os.remove(os.path.join(settings.VERSIONS, stale))
    return name


def list_versions():
    if not os.path.isdir(settings.VERSIONS):
        return []
    out = []
    for name in sorted((f for f in os.listdir(settings.VERSIONS) if re.match(r"^config-\d{8}-\d{6}-[a-z]+\.json$", f)), reverse=True):
        d = data_files.read_json(os.path.join(settings.VERSIONS, name))
        if not isinstance(d, dict):  # a que não abre não serve para voltar
            continue
        m = re.match(r"^config-(\d{8})-(\d{6})-([a-z]+)\.json$", name)
        when = datetime.strptime(m.group(1) + m.group(2), "%Y%m%d%H%M%S").isoformat()
        out.append({"nome": name, "quando": when, "motivo": VERSION_REASONS.get(m.group(3), m.group(3)),
                    "itens": len([i for i in (d.get("lista") or []) if config.name_of_item(i)]), "cep": d.get("cep")})
    return out


def write_keeping_last(cfg, by=None, note="", swap=False):
    """Com a cfg_lock: guarda a versão de antes, grava a configuração com a revisão nova e anota no registro o que mudou. Sem espaço para a cópia, grava assim mesmo."""
    try:
        store_version("auto")
    except OSError as e:
        settings.log(f"versão anterior: {e}")
    new_item = config.write_config(cfg, by=by, swap=swap)
    if note:
        settings.log(note)
    return new_item


def restore_version(name):
    if not re.match(r"^config-\d{8}-\d{6}-[a-z]+\.json$", str(name or "")):
        raise settings.SearchError("Versão não encontrada.")
    d = data_files.read_json(os.path.join(settings.VERSIONS, name))
    if not isinstance(d, dict):
        raise settings.SearchError("Versão não encontrada.")
    data = d.pop("_dados", None)  # a versão de antes do Começar do zero ou de restaurar: os outros dados voltam como eram
    with state.cfg_lock:
        store_version("restaurar", force=True)
        d["rev"] = config._current_rev()
        new_item = _restore(d, {file: data.get(file) for file in BACKUP_DATA} if isinstance(data, dict) else None)
    settings.log(f"versão restaurada: {name}")
    return new_item


def _restore(cfg, data):
    try:
        return config.write_config(cfg, swap=True, data=data)
    except (OSError, database.DatabaseDamaged) as e:
        raise settings.SearchError(settings.with_reason(settings.NO_RESTORE, e)) from e


def photo_ids():
    """As fotos de item de que alguma versão guardada precisa."""
    found = set()
    for name in os.listdir(settings.VERSIONS) if os.path.isdir(settings.VERSIONS) else []:
        with contextlib.suppress(OSError), open(os.path.join(settings.VERSIONS, name), encoding="utf-8", errors="ignore") as f:
            found |= set(re.findall(r'"foto":\s*"([0-9a-f]{16})"', f.read()))
    return found
