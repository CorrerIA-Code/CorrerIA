"""Exportar, Criar backup e o Criar backup sozinho."""
import csv
import io
import json
import os
import re
import shutil
import threading
import time
import zipfile
from datetime import datetime

from data import clean, restore, store
from helpers import dates, text_inventaria as text
from routes import options
from shared import kept_copies
from services import attachments as services_attachments, devices, enabled, warranty
import settings
import contextlib

# O que cada opção mostra. O backup traz os consumíveis, as garantias e os anexos, e num app novo as opções deles começam desligadas: quem
# importa precisa ver o que veio
PARTS = (("itens", "os itens da casa"), ("bens", "os bens"), ("consumiveis", "os consumíveis"), ("zones", "as zonas"),
          ("garantia", "a garantia"), ("anexos", "os anexos"), ("pecas", "as peças dos itens"))


def parts_of(data: dict) -> set:
    """As opções que este inventário usa (as chaves do PARTES)."""
    areas = {r.get("id"): r.get("kind") or "itens" for r in data.get("rooms") or []}
    items = data.get("items") or []
    has = {areas.get(i.get("room")) for i in items} & {"itens", "bens", "consumiveis"}
    for option, uses in (("zones", lambda i: str(i.get("zone") or "").strip()), ("garantia", lambda i: i.get("warranty") or i.get("arrived") or i.get("card")),
                       ("anexos", lambda i: clean.clean_attachments(i.get("anexos"))), ("pecas", lambda i: i.get("pecas"))):
        if any(uses(i) for i in items):
            has.add(option)
    return has


def link_parts(before=()) -> str:
    """Depois de trocar o inventário: liga as opções do que veio e não estava aqui (antes: o parts_of anterior; ao importar, nada: liga
    tudo o que o arquivo usa). Nunca desliga. Devolve a frase para a tela."""
    is_enabled = {"itens": enabled.items_enabled, "bens": enabled.assets_enabled, "consumiveis": enabled.consumables_enabled, "zones": enabled.zones_enabled,
              "garantia": warranty.warranty_enabled, "anexos": services_attachments.attachments_enabled, "pecas": devices.parts_on}
    with store.STORE.lock:
        came_list = parts_of(store.STORE.data) - set(before)
    which_ones = {k: name for k, name in PARTS if k in came_list and not is_enabled[k]()}
    if not which_ones:
        return ""
    try:
        options.apply_settings({k: True for k in which_ones})
    except settings.ApiError as e:  # as opções não gravaram: o inventário já entrou
        settings.log.warning("Importar: não liguei %s: %s", ", ".join(which_ones), e.msg)
        return ""
    return f"Liguei {text.list_e(which_ones.values())}, que {'veio' if list(which_ones) == ['garantia'] else 'vieram'} junto."


def with_enabled(out: dict, before=()) -> dict:
    sentence = link_parts(before)
    return dict(out, ligou=sentence) if sentence else out


# ---------------------------------------------------------------------------
# Exportação e backups


def export_csv_bytes() -> bytes:
    out = io.StringIO()
    w = csv.writer(out, delimiter=";", lineterminator="\r\n")
    with store.STORE.lock:
        # Marca e Modelo depois do Item (vazias no item sem elas). A Validade e o Lote dos consumíveis. No fim, e só com algum emprestado, com quem
        # está
        is_lent = any(it.get("lentTo") for it in store.STORE.data["items"])
        uses = any(it.get("pecas") for it in store.STORE.data["items"])
        w.writerow(["Código", "Cômodo", "Zona", "Item", "Marca", "Modelo", "Detalhes", "Categoria", "Quantidade", "Valor (R$)", "Fotos", "Criado em",
                    "Atualizado em", "Validade", "Lote", *(["Emprestado para", "Emprestado desde"] if is_lent else []), *(["O que ele usa"] if uses else [])])
        for it in store.STORE.sorted_items():
            room = store.STORE.room(it["room"]) or {}
            try:
                v = float(it.get("value") or 0)
            except (TypeError, ValueError):
                v = 0.0
            w.writerow([
                store.STORE.tag(it), room.get("name", it["room"]), it.get("zone", ""), it.get("name", ""), it.get("brand") or "", it.get("model") or "",
                it.get("details", ""), store.STORE.cat_of(it), it.get("qty", "1"),
                f"{v:.2f}".replace(".", ","), ", ".join(it.get("photos") or []),
                it.get("createdAt") or "", it.get("updatedAt") or "", dates.br_day(dates.validity_of(it)), it.get("lote") or "",
                *([it.get("lentTo") or "", dates.br_day(it.get("lentAt"))] if is_lent else []),
                *(["; ".join(devices.part_txt(p) for p in it.get("pecas") or [])] if uses else []),
            ])
    return ("﻿" + out.getvalue()).encode("utf-8")


README_ZIP = """InventarIA: cópia completa do inventário da casa
================================================

inventario.json  cômodos e itens (JSON). Cada item tem room (cômodo), zone (zona), name, details,
                 cat (categoria), qty (quantidade), value (valor total em reais), photos (arquivos em photos/) e, quando
                 há, brand (marca), model (modelo), lentTo (emprestado para), lentAt (emprestado desde),
                 pecas (o que ele usa: nome, codigo, cada em dias e url) e joined (os itens que o Juntar pôs neste); num consumível, validade (AAAA-MM-DD) e lote.
inventario.csv   a mesma lista em planilha (abre no Excel: separador ponto e vírgula, UTF-8).
photos/          fotos em tamanho cheio (JPG).
thumbs/          miniaturas (JPG).
anexos/          os anexos dos itens (PDF e fotos), quando há.

Para restaurar: no InventarIA, abra Mais › Configurações › Dados › Importar e escolha este .zip.
As chaves das Integrações não vão junto: em outro Home Assistant, cole cada uma de novo em Configurações › Integrações.
"""


def write_zip(fileobj) -> None:
    with store.STORE.lock:
        data = json.dumps(store.STORE.data, ensure_ascii=False, indent=1).encode("utf-8")
        used = sorted(p for p in {p for i in store.STORE.data["items"] + store.STORE.sold() for p in i.get("photos") or []} |
                      {p.get("file") for r in store.STORE.data["rooms"] for p in r.get("photos") or [] if isinstance(p, dict)}
                      if isinstance(p, str) and settings.SAFE_FILE.fullmatch(p))  # nada de fora de photos/ (nome vindo de um .json importado)
        attachments = sorted(store.STORE.attachments_in_use())
    csv_bytes = export_csv_bytes()
    with zipfile.ZipFile(fileobj, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("inventario.json", data)
        z.writestr("inventario.csv", csv_bytes)
        z.writestr("README.txt", README_ZIP)
        for name in used:
            for sub, d in (("photos", settings.PHOTOS_DIR), ("thumbs", settings.THUMBS_DIR)):
                p = os.path.join(d, name)
                if os.path.isfile(p):
                    z.write(p, f"{sub}/{name}", compress_type=zipfile.ZIP_STORED)
        for name in attachments:
            p = os.path.join(settings.ATTACHMENTS_DIR, name)
            if os.path.isfile(p):
                z.write(p, f"anexos/{name}", compress_type=zipfile.ZIP_DEFLATED if name.endswith(".pdf") else zipfile.ZIP_STORED)


def backups_list(notifies=False):
    """Os .zip da pasta share, do mais novo ao mais velho. avisa (o Ver backups): a pasta que está lá e não abre é um erro, não
    uma lista vazia."""
    try:
        names = [n for n in os.listdir(settings.SHARE_DIR) if settings.BACKUP_NAME.fullmatch(n) and os.path.isfile(os.path.join(settings.SHARE_DIR, n))]
    except (FileNotFoundError, NotADirectoryError):  # não existe, ou o caminho é um arquivo: sem backups
        return []
    except OSError as e:
        settings.log.warning("Backups: não li a pasta share: %s", e)
        if notifies:
            raise settings.ApiError(500, "Não consegui ler a pasta dos backups. Tente de novo.") from None
        return []
    out = []
    for n in names:
        p = os.path.join(settings.SHARE_DIR, n)
        try:
            out.append({"name": n, "size": os.path.getsize(p),
                        "date": datetime.fromtimestamp(os.path.getmtime(p)).astimezone().isoformat(timespec="seconds")})
        except OSError:  # Um velho saiu agora mesmo (o prune_backups)
            continue
    return sorted(out, key=lambda b: b["date"], reverse=True)


def require_data():
    """Com os dados sem abrir, um backup, uma exportação ou o relatório sairia com a casa vazia, e a IA da Conversa
    diria que não há nada nela."""
    if store.STORE.bad:
        raise settings.ApiError(409, settings.DID_NOT_OPEN)


BACKUP_DO_APP = re.compile(r"inventario-\d{4}-\d{2}-\d{2}-\d{4}(?:-\d+)?\.zip")  # o nome que o Criar backup dá
BACKUP_TICK = 3600  # o Criar backup sozinho olha de hora em hora (s)
BACKUP_WAIT = max(1, int(os.environ.get("INV_BACKUP_ESPERA") or 60))  # e a primeira vez, 1 minuto depois de abrir
BACKUP_LOCK = threading.RLock()  # um por vez: dois no mesmo minuto escreviam no mesmo arquivo


def app_backups() -> list:
    """Os que o Criar backup fez. Não contam a cópia de antes de importar ou de restaurar nem um .zip que a pessoa pôs na pasta."""
    return [b for b in backups_list() if BACKUP_DO_APP.fullmatch(b["name"])]


def prune_backups(new_item: str):
    """Ficam os últimos do Criar backup, quantos a casa escolheu, contando o novo (que fica mesmo com o relógio trocado)."""
    keep = kept_copies.how_many(store.STORE.settings, "backup_guardar", settings.SHARE_DIR)
    for b in [b for b in app_backups() if b["name"] != new_item][keep - 1:] if keep else ():
        try:
            os.unlink(os.path.join(settings.SHARE_DIR, b["name"]))
        except OSError as e:  # sai no próximo
            settings.log.warning("Backup: não apaguei o %s: %s", b["name"], e)


def create_backup(prefix="inventario") -> dict:
    require_data()
    if not share_available():
        raise settings.ApiError(500, restore.NO_SHARE)
    with BACKUP_LOCK:
        os.makedirs(settings.SHARE_DIR, exist_ok=True)
        name = f"{prefix}-{dates.stamp()}.zip"
        n = 2
        while os.path.exists(os.path.join(settings.SHARE_DIR, name)):
            name = f"{prefix}-{dates.stamp()}-{n}.zip"
            n += 1
        tmp = os.path.join(settings.SHARE_DIR, f".{name}.tmp")
        try:
            with open(tmp, "wb") as f:
                write_zip(f)
            os.replace(tmp, os.path.join(settings.SHARE_DIR, name))
        except BaseException as e:
            with contextlib.suppress(OSError):
                os.unlink(tmp)
            if isinstance(e, OSError):  # A pasta share cheia ou fora: o texto da família
                settings.log.warning("Backup: não gravou na pasta share: %s", e)
                raise settings.ApiError(500, restore.NO_SHARE) from None
            raise
        if prefix == "inventario":
            prune_backups(name)
        return next(b for b in backups_list() if b["name"] == name)


def share_available() -> bool:
    return os.path.isdir(os.path.dirname(settings.SHARE_DIR.rstrip("/"))) and (not os.path.lexists(settings.SHARE_DIR) or os.path.isdir(settings.SHARE_DIR))


# ---- Criar backup sozinho (Configurações › Dados; o do ResolvIA): um por semana, o mesmo arquivo do Criar backup
def backup_auto() -> bool:
    """Ligado de início: só o desligado fica gravado."""
    return store.STORE.settings.get("backup_auto") is not False


def share_folder() -> str:
    """Onde o próximo backup vai: a share/inventario ou, antes do primeiro, a share."""
    return settings.SHARE_DIR if os.path.isdir(settings.SHARE_DIR) else os.path.dirname(settings.SHARE_DIR.rstrip("/"))


def free_space() -> int:
    """Quantos bytes livres há na pasta share (os testes trocam esta função)."""
    return shutil.disk_usage(share_folder()).free


def without_space() -> bool:
    """Menos espaço livre do que a casa quer deixar: o backup sozinho espera (cada um leva as fotos). Sem como perguntar, vale como tem espaço."""
    try:
        return free_space() < kept_copies.spare(store.STORE.settings)
    except OSError:
        return False


def backup_missing(now: float | None = None) -> bool:
    """A pasta share deixa gravar e não há nenhum backup dos últimos dias que a casa escolheu. Um com a data no futuro (o relógio estava errado) não conta."""
    if not share_available() or not os.access(share_folder(), os.W_OK):
        return False
    now = time.time() if now is None else now
    return not any(kept_copies.is_recent(datetime.fromisoformat(b["date"]).timestamp(), now, kept_copies.days(store.STORE.settings) * 86400) for b in app_backups())


def auto_backup(now: float | None = None):
    """O backup da semana, se falta. Com os dados sem abrir, a casa vazia ou o disco quase cheio, nada. Devolve o backup, ou None."""
    with BACKUP_LOCK:  # um que alguém está criando agora já vale
        if not backup_auto() or store.STORE.bad or not store.STORE.has_data() or not backup_missing(now):
            return None
        if without_space():
            settings.log.warning("Backup sozinho: não criei, falta espaço livre na pasta share")
            return None
        new_item = create_backup()
    settings.log.info("Backup sozinho: %s", new_item["name"])
    return new_item


def backup_look():
    try:
        auto_backup()
    except settings.ApiError as e:
        settings.log.warning("Backup sozinho: %s", e.msg)
    except Exception:  # noqa: BLE001
        settings.log.exception("Backup sozinho")


def backup_loop():
    time.sleep(BACKUP_WAIT)
    while True:
        backup_look()
        time.sleep(BACKUP_TICK)


def safety_backup(prefix):
    """Antes de trocar o inventário, guarda uma cópia do atual (se houver o que guardar)."""
    with store.STORE.lock:
        store.STORE.snapshot_if_due(force=True, reason="import" if "importar" in prefix else "restore")
        has = store.STORE.has_data()
    if has and share_available():
        return create_backup(prefix)
    return None
