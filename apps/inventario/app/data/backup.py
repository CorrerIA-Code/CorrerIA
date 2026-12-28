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
from helpers import dates, text
from routes import options
from services import attachments as services_attachments, devices, enabled, warranty
import settings

# O que cada opção mostra. O backup traz os consumíveis, as garantias e os anexos, e num app novo as opções deles começam desligadas: quem importava
# não via o que tinha vindo
PARTES = (("itens", "os itens da casa"), ("bens", "os bens"), ("consumiveis", "os consumíveis"), ("zones", "as zonas"),
          ("garantia", "a garantia"), ("anexos", "os anexos"), ("pecas", "as peças dos itens"))


def partes_de(data: dict) -> set:
    """As opções que este inventário usa (as chaves do PARTES)."""
    areas = {r.get("id"): r.get("kind") or "itens" for r in data.get("rooms") or []}
    itens = data.get("items") or []
    tem = {areas.get(i.get("room")) for i in itens} & {"itens", "bens", "consumiveis"}
    for opcao, usa in (("zones", lambda i: str(i.get("zone") or "").strip()), ("garantia", lambda i: i.get("warranty") or i.get("arrived") or i.get("card")),
                       ("anexos", lambda i: clean.clean_anexos(i.get("anexos"))), ("pecas", lambda i: i.get("pecas"))):
        if any(usa(i) for i in itens):
            tem.add(opcao)
    return tem


def ligar_partes(antes=()) -> str:
    """Depois de trocar o inventário: liga as opções do que veio e não estava aqui (antes: o partes_de de antes; ao importar,
    nada: liga tudo o que o arquivo usa). Nunca desliga. Devolve a frase para a tela."""
    ligada = {"itens": enabled.itens_enabled, "bens": enabled.bens_enabled, "consumiveis": enabled.consumiveis_enabled, "zones": enabled.zones_enabled,
              "garantia": warranty.garantia_enabled, "anexos": services_attachments.anexos_enabled, "pecas": devices.pecas_on}
    with store.STORE.lock:
        vieram = partes_de(store.STORE.data) - set(antes)
    quais = {k: nome for k, nome in PARTES if k in vieram and not ligada[k]()}
    if not quais:
        return ""
    try:
        options.aplicar_ajustes({k: True for k in quais})
    except settings.ApiError as e:  # as opções não gravaram: o inventário já entrou
        settings.log.warning("Importar: não liguei %s: %s", ", ".join(quais), e.msg)
        return ""
    return f"Liguei {text.lista_e(quais.values())}, que {'veio' if list(quais) == ['garantia'] else 'vieram'} junto."


def com_ligou(out: dict, antes=()) -> dict:
    frase = ligar_partes(antes)
    return dict(out, ligou=frase) if frase else out


# ---------------------------------------------------------------------------
# Exportação e backups


def export_csv_bytes() -> bytes:
    out = io.StringIO()
    w = csv.writer(out, delimiter=";", lineterminator="\r\n")
    with store.STORE.lock:
        # Marca e Modelo depois do Item (vazias no item sem elas). A Validade e o Lote dos consumíveis. No fim, e só com algum emprestado, com quem
        # está
        emp = any(it.get("lentTo") for it in store.STORE.data["items"])
        usa = any(it.get("pecas") for it in store.STORE.data["items"])
        w.writerow(["Código", "Cômodo", "Zona", "Item", "Marca", "Modelo", "Detalhes", "Categoria", "Quantidade", "Valor (R$)", "Fotos", "Criado em",
                    "Atualizado em", "Validade", "Lote", *(["Emprestado para", "Emprestado desde"] if emp else []), *(["O que ele usa"] if usa else [])])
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
                it.get("createdAt") or "", it.get("updatedAt") or "", dates.dia_br(dates.validade_de(it)), it.get("lote") or "",
                *([it.get("lentTo") or "", dates.dia_br(it.get("lentAt"))] if emp else []),
                *(["; ".join(devices.peca_txt(p) for p in it.get("pecas") or [])] if usa else []),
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
        used = sorted(p for p in {p for i in store.STORE.data["items"] for p in i.get("photos") or []} |
                      {p.get("file") for r in store.STORE.data["rooms"] for p in r.get("photos") or [] if isinstance(p, dict)}
                      if isinstance(p, str) and settings.SAFE_FILE.fullmatch(p))  # nada de fora de photos/ (nome vindo de um .json importado)
        anexos = sorted(store.STORE.anexos_em_uso())
    csv_bytes = export_csv_bytes()
    with zipfile.ZipFile(fileobj, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("inventario.json", data)
        z.writestr("inventario.csv", csv_bytes)
        z.writestr("LEIA-ME.txt", README_ZIP)
        for name in used:
            for sub, d in (("photos", settings.PHOTOS_DIR), ("thumbs", settings.THUMBS_DIR)):
                p = os.path.join(d, name)
                if os.path.isfile(p):
                    z.write(p, f"{sub}/{name}", compress_type=zipfile.ZIP_STORED)
        for name in anexos:
            p = os.path.join(settings.ANEXOS_DIR, name)
            if os.path.isfile(p):
                z.write(p, f"anexos/{name}", compress_type=zipfile.ZIP_DEFLATED if name.endswith(".pdf") else zipfile.ZIP_STORED)


def backups_list(avisa=False):
    """Os .zip da pasta share, do mais novo ao mais velho. avisa (o Ver backups): a pasta que está lá e não abre é um erro, não
    uma lista vazia."""
    try:
        names = [n for n in os.listdir(settings.SHARE_DIR) if settings.BACKUP_NAME.fullmatch(n) and os.path.isfile(os.path.join(settings.SHARE_DIR, n))]
    except (FileNotFoundError, NotADirectoryError):  # não existe, ou o caminho é um arquivo: sem backups
        return []
    except OSError as e:
        settings.log.warning("Backups: não li a pasta share: %s", e)
        if avisa:
            raise settings.ApiError(500, "Não consegui ler a pasta dos backups. Tente de novo.") from None
        return []
    out = []
    for n in names:
        p = os.path.join(settings.SHARE_DIR, n)
        try:
            out.append({"name": n, "size": os.path.getsize(p),
                        "date": datetime.fromtimestamp(os.path.getmtime(p)).astimezone().isoformat(timespec="seconds")})
        except OSError:  # Um velho saiu agora mesmo (o podar_backups)
            continue
    return sorted(out, key=lambda b: b["date"], reverse=True)


def exigir_dados():
    """Com os dados sem abrir, um backup, uma exportação ou o relatório sairia com a casa vazia, e a IA da Conversa
    diria que não há nada nela."""
    if store.STORE.ruim:
        raise settings.ApiError(409, settings.NAO_ABRIU)


BACKUPS_MAX = 10  # Ficam os últimos; os mais velhos saem (cada um leva as fotos: a pasta share enchia)
BACKUP_DO_APP = re.compile(r"inventario-\d{4}-\d{2}-\d{2}-\d{4}(?:-\d+)?\.zip")  # o nome que o Criar backup dá
BACKUP_CADA = 7 * 86400
BACKUP_TICK = 3600  # o Criar backup sozinho olha de hora em hora (s)
BACKUP_ESPERA = max(1, int(os.environ.get("INV_BACKUP_ESPERA") or 60))  # e a primeira vez, 1 minuto depois de abrir
BACKUP_LIVRE = 2_000_000_000  # o sozinho nunca enche o disco: com menos que isto livre (2 GB) na pasta share, ele espera
BACKUP_LOCK = threading.RLock()  # um por vez: dois no mesmo minuto escreviam no mesmo arquivo


def backups_do_app() -> list:
    """Os que o Criar backup fez. Não contam a cópia de antes de importar ou de restaurar nem um .zip que a pessoa pôs na pasta."""
    return [b for b in backups_list() if BACKUP_DO_APP.fullmatch(b["name"])]


def podar_backups(novo: str):
    """Ficam os BACKUPS_MAX últimos do Criar backup, contando o novo (que fica mesmo com o relógio trocado)."""
    for b in [b for b in backups_do_app() if b["name"] != novo][BACKUPS_MAX - 1:]:
        try:
            os.unlink(os.path.join(settings.SHARE_DIR, b["name"]))
        except OSError as e:  # sai no próximo
            settings.log.warning("Backup: não apaguei o %s: %s", b["name"], e)


def create_backup(prefix="inventario") -> dict:
    exigir_dados()
    if not share_available():
        raise settings.ApiError(500, restore.SEM_SHARE)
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
            try:
                os.unlink(tmp)
            except OSError:
                pass
            if isinstance(e, OSError):  # A pasta share cheia ou fora (antes, o erro do sistema): o texto da família
                settings.log.warning("Backup: não gravou na pasta share: %s", e)
                raise settings.ApiError(500, restore.SEM_SHARE) from None
            raise
        if prefix == "inventario":
            podar_backups(name)
        return next(b for b in backups_list() if b["name"] == name)


def share_available() -> bool:
    return os.path.isdir(os.path.dirname(settings.SHARE_DIR.rstrip("/"))) and (not os.path.lexists(settings.SHARE_DIR) or os.path.isdir(settings.SHARE_DIR))


# ---- Criar backup sozinho (Configurações › Dados; o do ResolvIA): um por semana, o mesmo arquivo do Criar backup
def backup_auto() -> bool:
    """Ligado de início: só o desligado fica gravado."""
    return store.STORE.settings.get("backup_auto") is not False


def pasta_share() -> str:
    """Onde o próximo backup vai: a share/inventario ou, antes do primeiro, a share."""
    return settings.SHARE_DIR if os.path.isdir(settings.SHARE_DIR) else os.path.dirname(settings.SHARE_DIR.rstrip("/"))


def espaco_livre() -> int:
    """Quantos bytes livres há na pasta share (os testes trocam esta função)."""
    return shutil.disk_usage(pasta_share()).free


def sem_espaco() -> bool:
    """Menos de 2 GB livres: o backup sozinho espera (cada um leva as fotos). Sem como perguntar, vale como tem espaço."""
    try:
        return espaco_livre() < BACKUP_LIVRE
    except OSError:
        return False


def backup_falta(agora: float | None = None) -> bool:
    """A pasta share deixa gravar e não há nenhum backup dos últimos 7 dias."""
    if not share_available() or not os.access(pasta_share(), os.W_OK):
        return False
    agora = time.time() if agora is None else agora
    return not any(agora - datetime.fromisoformat(b["date"]).timestamp() < BACKUP_CADA for b in backups_do_app())


def backup_sozinho(agora: float | None = None):
    """O backup da semana, se falta. Com os dados sem abrir, a casa vazia ou o disco quase cheio, nada. Devolve o backup, ou None."""
    with BACKUP_LOCK:  # um que alguém está criando agora já vale
        if not backup_auto() or store.STORE.ruim or not store.STORE.has_data() or not backup_falta(agora):
            return None
        if sem_espaco():
            settings.log.warning("Backup sozinho: não criei, há menos de 2 GB livres na pasta share")
            return None
        novo = create_backup()
    settings.log.info("Backup sozinho: %s", novo["name"])
    return novo


def backup_olhar():
    try:
        backup_sozinho()
    except settings.ApiError as e:
        settings.log.warning("Backup sozinho: %s", e.msg)
    except Exception:  # noqa: BLE001
        settings.log.exception("Backup sozinho")


def backup_loop():
    time.sleep(BACKUP_ESPERA)
    while True:
        backup_olhar()
        time.sleep(BACKUP_TICK)


def safety_backup(prefix):
    """Antes de trocar o inventário, guarda uma cópia do atual (se houver o que guardar)."""
    with store.STORE.lock:
        store.STORE.snapshot_if_due(force=True, reason="import" if "importar" in prefix else "restore")
        has = store.STORE.has_data()
    if has and share_available():
        return create_backup(prefix)
    return None
