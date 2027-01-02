"""Criar backup, o Criar backup sozinho e restaurar."""
import json
import os
import re
import shutil
import threading
import time
import zipfile
from datetime import datetime, timedelta

from shared import kept_copies
from services import purchase_photos
from data import config, documents, files as data_files, versions
from services import options
import settings
import state
import contextlib

# ---------- Mais › Configurações › Dados: backup na pasta share, começar do zero e a planilha no Importar ----------
BACKUP_WAIT = int(os.environ.get("OFERTAS_BACKUP_SEG", "60"))  # o primeiro olhar, depois de abrir o app
BACKUP_FREE = os.environ.get("OFERTAS_BACKUP_LIVRE")  # só nos testes: os bytes livres com que o sozinho espera, no lugar do que a casa escolheu
_backup_lock = threading.RLock()  # um backup por vez, o da pessoa ou o sozinho
# o que vai no backup: a configuração (lista, perfil, lojas, ajustes) e o resultado da busca; as chaves das integrações
# (segredos.json) e a do CorrerIA ficam de fora, como nas versões
BACKUP_FILE = ("config.json", "ofertas.json", "comparacoes.json", "precos_dia.json", "pagos.json", "gastos.json", "combustivel_mes.json", "baixou.json")
BACKUP_RE = re.compile(r"^economia-(\d{8})-(\d{6})\.zip$")
ITEM_PHOTOS, PHOTO_IN_BACKUP = os.path.join(settings.DATA, "fotos-item"), re.compile(r"fotos-item/([0-9a-f]{16})\.jpg")
# no Começar do zero ficam só os ajustes (IA, integrações, opções, sensores, a cor); a lista, o perfil, as lojas e o resto saem
STAYS_ON_RESET = ("usar_ia", "ia", "sensores", "correria", "opcoes", "repor", "sync", "cor", "cor_dia",  # repor: as chaves de Opções › Reposição
                "graficos_ordem", "graficos_ocultos", "relatorio_ordem", "relatorio_ocultos")  # a Ordem dos cartões


def _choices():
    return config.load_config().get("opcoes")


def share_ok():
    try:
        os.makedirs(settings.SHARE, exist_ok=True)
        return os.access(settings.SHARE, os.W_OK)
    except OSError:
        return False


def list_backups():
    if not os.path.isdir(settings.SHARE):
        return []
    out = []
    for name in sorted((f for f in os.listdir(settings.SHARE) if BACKUP_RE.match(f)), reverse=True):
        m = BACKUP_RE.match(name)
        try:
            when = datetime.strptime(m.group(1) + m.group(2), "%Y%m%d%H%M%S").isoformat()
        except ValueError:
            continue  # um nome parecido, mas com uma data que não existe
        out.append({"nome": name, "quando": when, "tamanho": os.path.getsize(os.path.join(settings.SHARE, name))})
    return out


def create_backup():
    """share/economia/economia-AAAAMMDD-HHMMSS.zip com a configuração e o resultado da busca; ficam os mais recentes, quantos a casa escolheu."""
    with _backup_lock:
        return _create_backup()


def _create_backup():
    if config.data_did_not_open():  # senão, os backups bons sairiam um a um para dar lugar a cópias vazias
        raise config.UnreadableData()
    if not share_ok():
        raise settings.SearchError(settings.NO_SHARE)
    name = f"economia-{datetime.now().strftime('%Y%m%d-%H%M%S')}.zip"
    final = os.path.join(settings.SHARE, name)
    tmp = final + ".tmp"
    try:
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
            for file in BACKUP_FILE:
                d = data_files.read_json(os.path.join(settings.DATA, file))
                if d is not None:
                    z.writestr(file, data_files.json_bytes(d, 2))
            for fid in sorted(purchase_photos.used(config.raw_config())):  # A foto que a pessoa pôs num item
                d = purchase_photos.opens(ITEM_PHOTOS, fid)
                if d:
                    z.writestr(f"fotos-item/{fid}.jpg", d)
        os.replace(tmp, final)
    except OSError as e:  # sem espaço, a frase para a pessoa, e a metade do .zip sai da pasta
        with contextlib.suppress(OSError):
            os.remove(tmp)
        raise settings.SearchError(settings.with_reason("Não consegui criar o backup. Veja se há espaço livre no Home Assistant e tente de novo.", e)) from e
    for stale in kept_copies.surplus([b["nome"] for b in list_backups()], kept_copies.how_many(_choices(), "backup_guardar", settings.SHARE), made=name):
        with contextlib.suppress(OSError):
            os.remove(os.path.join(settings.SHARE, stale))
    settings.log(f"backup criado: {name}")
    return name


# O Criar backup sozinho (Configurações › Dados; ligado de início: só o desligado fica guardado, em opcoes.backup_auto)
def empty_home(cfg):
    """Uma casa nova, ou depois do Começar do zero: sem o CEP, a lista, as compras, a Reposição, os cupons e os abastecimentos."""
    return not any(cfg.get(k) for k in ("cep", "lista", "historico", "reposicao", "cupons_meus", "abastecimentos"))


def missing_backup(when=None):
    """Nenhum backup dos últimos dias que a casa escolheu, o da pessoa ou o sozinho. Um com a data no futuro (o relógio estava errado) não conta."""
    when = when or datetime.now()
    return not any(when - timedelta(days=kept_copies.days(_choices())) < datetime.fromisoformat(b["quando"]) <= when for b in list_backups())


def without_space():
    """Menos espaço livre na pasta share do que a casa quer deixar: o sozinho nunca enche o disco (o Criar backup continua valendo). Sem como perguntar,
    vale como tem espaço."""
    try:
        return shutil.disk_usage(settings.SHARE).free < (kept_copies.spare(_choices()) if BACKUP_FREE is None else int(BACKUP_FREE))
    except OSError:
        return False


def auto_backup(when=None):
    """O mesmo backup do Criar backup, se faz falta. Nada é criado com o arquivo dos dados estragado, com a casa vazia, sem a
    pasta share, com pouco espaço livre nem enquanto outro está sendo criado. Devolve o nome do arquivo, ou None."""
    if config.data_did_not_open():
        return None
    cfg = config.load_config()
    if not options.option("backup_auto", cfg) or empty_home(cfg) or not share_ok() or not _backup_lock.acquire(blocking=False):
        return None
    try:
        if not missing_backup(when):
            return None
        if without_space():
            settings.log("backup sozinho: parado, falta espaço livre na pasta share")
            return None
        return _create_backup()
    finally:
        _backup_lock.release()


def screen_backups():
    """O que o cartão Backup na pasta share mostra. O `sem_espaco` só vai quando falta espaço: o cartão diz que o sozinho parou."""
    return {"disponivel": share_ok(), "backups": list_backups(), **({"sem_espaco": True} if without_space() else {})}


def backup_loop():
    """Um minuto depois de abrir e, dali em diante, de hora em hora."""
    waits = BACKUP_WAIT
    while True:
        time.sleep(waits)
        waits = 3600
        try:
            documents.DATABASE.daily_backup()
        except Exception as e:  # noqa: BLE001
            settings.log(f"Banco: sem a cópia do dia ({e})")
        try:
            auto_backup()
        except Exception as e:  # noqa: BLE001 (sem espaço, por exemplo: tenta de novo dali a uma hora)
            settings.log(f"backup sozinho: {e}")


def _do_backup(file, raw):
    """Um dos outros dados do .zip; None quando ele não veio ou não abre (recomeça vazio)."""
    try:
        d = json.loads(raw.decode("utf-8")) if raw else None
    except ValueError as e:
        return settings.log(f"backup: o {file} não abriu e ficou de fora ({e})")
    return d if isinstance(d, dict) else None


def restore_backup(name):
    """Volta a configuração e o resultado da busca de um backup da pasta share."""
    if not BACKUP_RE.match(str(name or "")) or not os.path.exists(os.path.join(settings.SHARE, name)):
        raise settings.SearchError("Backup não encontrado.")
    try:
        with zipfile.ZipFile(os.path.join(settings.SHARE, name)) as z:
            inside = [file for file in z.namelist() if file in BACKUP_FILE or PHOTO_IN_BACKUP.fullmatch(file)]
            if sum(z.getinfo(file).file_size for file in inside) > settings.MAX_BACKUP:  # visto antes de ler
                raise settings.SearchError(f"O backup passa de {settings.MAX_BACKUP // 1048576} MB depois de aberto, o máximo para restaurar. Escolha outro backup.")
            data = {file: z.read(file) for file in inside}
        cfg = json.loads(data["config.json"].decode("utf-8"))
    except (zipfile.BadZipFile, KeyError, ValueError, OSError):
        raise settings.SearchError(settings.NOT_A_BACKUP) from None
    if not isinstance(cfg, dict):
        raise settings.SearchError(settings.NOT_A_BACKUP)
    with state.cfg_lock:
        versions.store_version("restaurar", force=True)
        cfg["rev"] = config._current_rev()
        # cada um inteiro, tudo ou nada, e o que o backup não tem sai (a versão feita antes guarda tudo)
        new_item = versions._restore(cfg, {file: _do_backup(file, data.get(file)) for file in versions.BACKUP_DATA})
    try:
        os.makedirs(ITEM_PHOTOS, exist_ok=True)
        for file, d in data.items():
            m = PHOTO_IN_BACKUP.fullmatch(file)
            if m and d[:3] == b"\xff\xd8\xff" and len(d) <= purchase_photos.MAX:
                purchase_photos.writes(ITEM_PHOTOS, m[1], d)
    except OSError as e:  # a lista voltou; o item fica sem a foto
        settings.log(f"backup restaurado sem as fotos dos itens: {e}")
    settings.log(f"backup restaurado: {name}")
    return new_item
