"""Exportar, backup, importar, restaurar, as versões e começar do zero."""
import os
import shutil
import threading
import time
from datetime import datetime, timedelta

from shared import kept_copies
from services import data_panel as backups
from ai import answer, home_ai, mcp_server, providers
import context
from data import conversation_store, message_log, store, tables
from integrations import alexa_devices, browser_bridge, outside_mcp
from services import config, from_phone, home_alerts, public_door, round_steps, telegram_inbox
import settings
from shared import safe_files
from board import nasa
from board import photos

# Configurações › Dados. O .zip leva tudo de /data (o token da Meta, a chave secreta e as conversas inclusive); os backups ficam em
# share/correria/backups e, antes de trocar ou apagar os dados, uma versão vai para /data/versoes (as 3 últimas).
BACKUPS_DIR = os.path.join(settings.SHARE_DIR, "correria", "backups")
VERSIONS_DIR = os.path.join(settings.DATA_DIR, "versoes")


# Além das de antes de importar, restaurar ou começar do zero, uma cópia a cada 10 minutos de uso (a primeira, 10 minutos depois de o app abrir)
VERSION_INTERVAL = 600
_auto_version = {"t": time.time()}


def automatic_version(now=None):
    now = time.time() if now is None else now
    if kept_copies.is_recent(_auto_version["t"], now, VERSION_INTERVAL):
        return None
    _auto_version["t"] = now
    try:
        z = export_zip(stay=too_heavy())
        return None if store.DID_NOT_OPEN_LIST else backups.stash(VERSIONS_DIR, z, _keep("versoes_guardar", VERSIONS_DIR))  # Nunca a de uma casa vazia
    except OSError as e:
        settings.log(f"Dados: não consegui guardar a versão automática ({e}).")
        return None


BIG_DATABASE = 10_000_000  # bytes: daí em diante, as conversas da tela e as últimas mensagens pesam na cópia de 10 em 10 minutos
GROWING = tuple(os.path.basename(f) for f in (settings.SCREEN_CHATS_FILE, settings.LOG_FILE))


def too_heavy():
    """As conversas da tela e as últimas mensagens, quando já são muitas: a cópia automática sai sem elas, e voltar a ela deixa as duas como estão. O backup,
    o Exportar, a cópia do dia do banco e a versão de antes de apagar conversas levam todas."""
    try:
        return GROWING if os.path.getsize(store.DATABASE.file) > BIG_DATABASE else ()
    except OSError:
        return ()


def kept_ais():
    """Restaurar e importar não trocam as IAs conectadas (o mcp.json): a que alguém desconectou (o celular perdido) voltaria a entrar com a
    chave antiga. Só numa instalação que nunca teve nenhuma vêm as do backup."""
    return os.path.exists(settings.MCP_FILE) and not store.did_not_open(settings.MCP_FILE)


def data_state():
    return {"backups": backups.list_items(BACKUPS_DIR), "versoes": backups.list_items(VERSIONS_DIR), "ias_ficam": kept_ais(), "tables": tables.for_screen(config.load_config()["ia_on"]),
            **({"sem_espaco": True} if without_space() else {})}  # O cartão diz que o backup sozinho parou


def export_zip(stay=()):
    store.check_data(outside=stay)
    return backups.build_zip(settings.DATA_DIR, settings.VERSION, settings.now_iso(), outside=store.DID_NOT_OPEN_LIST, read=store._datum_text, stay=stay)


def export_or_error():
    """O .zip do Exportar e do Criar backup; com um arquivo sem abrir, DataError: ele guardaria uma casa vazia."""
    z = export_zip()
    if store.DID_NOT_OPEN_LIST:
        raise backups.DataError(store.DID_NOT_OPEN_TXT)
    return z


def _keep(key, folder):
    return kept_copies.how_many(config.stored_config(), key, folder)


def make_backup():
    with store.BACKUP_LOCK:
        z = export_or_error()
        try:
            return backups.stash(BACKUPS_DIR, z, _keep("backup_guardar", BACKUPS_DIR))
        except OSError as e:
            raise ValueError(f"Não consegui gravar na pasta share ({e.strerror or e}).") from None


# O Criar backup sozinho. Um minuto depois de abrir e de hora em hora (o sensors_loop), se não há backup dos últimos dias que a casa escolheu, o app cria um,
# pelo mesmo caminho do botão. Ele nunca enche o disco: com menos que o espaço que a casa quer livre, espera; o botão continua valendo


def free_space():
    """Os bytes livres onde ficam os backups."""
    return shutil.disk_usage(settings.SHARE_DIR).free


def without_space():
    """Menos espaço livre na pasta share do que a casa quer deixar. Sem a resposta do sistema, vale que há espaço."""
    try:
        return free_space() < kept_copies.spare(config.load_config())
    except OSError:
        return False


def _has_something(v):
    return any(map(_has_something, v.values())) if isinstance(v, dict) else bool(v)


def empty_home():
    """Nada que valha um backup: as opções como vieram e nenhuma conversa, ronda, IA conectada ou uso."""
    c = store.read_json(settings.CONFIG_FILE)
    return dict(config._config_of(c), verificacao="") == dict(config._config_of({}), verificacao="") \
        and not conversation_store.has_any() and not any(message_log.totals().values()) \
        and not any(_has_something(store.read_json(os.path.join(settings.DATA_DIR, n))) for n in backups.FILES if n not in ("config.json", *GROWING))


def _accepted_folder(folder):
    try:
        os.makedirs(folder, exist_ok=True)
        return os.access(folder, os.W_OK)
    except OSError:
        return False


def auto_backup(now=None):
    """O backup da semana, se falta. Devolve o nome dele, ou None: desligado, já há um recente, a casa vazia, um arquivo dos
    dados que não abre, a pasta share que não deixa gravar ou sem espaço, ou outro backup sendo feito agora."""
    if not store.BACKUP_LOCK.acquire(blocking=False):
        return None
    try:
        if not config.load_config()["backup_auto"] or not _accepted_folder(BACKUPS_DIR):
            return None
        when, lasts = datetime.fromtimestamp(time.time() if now is None else now), timedelta(days=kept_copies.days(config.load_config()))
        if any(abs(when - datetime.fromisoformat(x["em"])) < lasts for x in backups.list_items(BACKUPS_DIR)):  # um de data no futuro (o relógio errado) não conta
            return None
        store.check_data()
        if store.DID_NOT_OPEN_LIST or empty_home():
            return None
        if without_space():
            settings.log("Dados: o backup da semana está parado: falta espaço livre na pasta share.")
            return None
        name = make_backup()
        settings.log(f"Dados: o backup da semana ficou em share/correria/backups/{name}.")
        return name
    except (OSError, ValueError) as e:
        settings.log("Dados: não consegui criar o backup da semana.", e)
        return None
    finally:
        store.BACKUP_LOCK.release()


def _swapped_data():
    """Depois de importar, restaurar ou começar do zero: nada do que estava na memória vale mais."""
    round_steps.finish_rounds()
    for d in (answer.PHOTOS, answer.DONE_ONES, answer.STEPS):
        d.clear()
    photos.PHOTO_ALBUM.wakes.set()  # O quadro que voltou pode ser de outro álbum
    nasa.PHOTO.wake.set()
    outside_mcp.MCPS.wakes.set()
    telegram_inbox.INBOX.restart()  # A chave que voltou pode ser outra
    alexa_devices.ALEXA.wakes.set()
    home_ai.NO_STRUCTURE.clear()
    store.forget_return()
    config.migrate_options()
    store.move_to_rows()  # um backup de antes traz as conversas da tela e as últimas mensagens no conversas.json
    config.migrate_memories()  # um backup de antes traz as lembranças em /data
    round_steps.build_rounds()
    c = config.load_config()  # A porta do túnel e o que os outros apps leem seguem as configurações que voltaram, sem reiniciar
    public_door.start_tunnel(c["tunel"])
    providers.publish_central(c)
    browser_bridge.publish_chrome(c)
    context.PLAN.ask_for()  # As listas que voltaram marcadas vão agora, e não só no próximo horário
    threading.Thread(target=lambda: mcp_server._try(context.CALENDARS.forget), daemon=True).start()  # As que voltaram, ou nenhuma


def _previous_version(reason):
    """A versão do que há agora, antes de trocar ou apagar os dados. Com o config.json sem abrir não há o que guardar: a cópia dele já está ao lado."""
    z = export_zip()
    if not store.did_not_open(settings.CONFIG_FILE):
        backups.stash(VERSIONS_DIR, z, _keep("versoes_guardar", VERSIONS_DIR), reason=reason)
    _auto_version["t"] = time.time()  # a versão de agora já foi; nenhuma automática no meio da troca


def version_before(reason):
    """Uma versão inteira antes de apagar muito, com a permissão de seguir mesmo sem ela: a pessoa pediu para apagar."""
    try:
        _previous_version(reason)
    except OSError as e:
        settings.log(f"Dados: não consegui guardar a versão de antes ({e}).")


def replace_data(zip_bytes, reason, ours=False):
    """Importar ou restaurar: confere o .zip, guarda uma versão do que há agora e troca tudo pelo que veio."""
    files, man = backups.read_zip(zip_bytes, ours)
    with settings.LOCK:
        _previous_version(reason)
        they_stay = (*(("mcp.json",) if kept_ais() else ()), *(n for n in GROWING if man.get("ficam") == list(GROWING) and not store.did_not_open(n)))
        store._whole_database()
        store.DID_NOT_OPEN_LIST.clear()  # o que não abriu dá lugar ao que veio
        backups.apply(settings.DATA_DIR, files, store.write_file, they_stay, store._remove_datum)
    _swapped_data()
    settings.log(f"Dados: {backups.REASONS[reason].replace('antes de ', '')} um backup da versão {man.get('versao') or '?'}.")


def restore_data(origin, name):
    replace_data(backups.open_(BACKUPS_DIR if origin == "backup" else VERSIONS_DIR, name), "restaurar", ours=True)


def start_from_scratch():
    with settings.LOCK:
        _previous_version("zero")
        store._whole_database()
        for name in store.DID_NOT_OPEN_LIST:  # As configurações ficam, menos as que não abrem
            store._remove_datum(os.path.join(settings.DATA_DIR, name))
        store.DID_NOT_OPEN_LIST.clear()
        backups.reset(settings.DATA_DIR, store._remove_datum)
    context.MICROSOFT.forget()
    context.GOOGLE.forget()  # O login do Google e as escolhas; as planilhas continuam no Drive
    context.SPOTIFY.forget()
    context.PLAN.forget()
    context.EMAILS.forget()  # O que chegou do governo; as escolhas saíram com os dados
    context.TRACKED.forget()  # A chave do rastreio e o CPF; a lista saiu com os dados
    home_alerts.BUTTONS.forget()
    mcp_server.ACCESSES.forget()
    safe_files.delete(from_phone.PHONE_FILE)
    config.save_config({"planilhas_on": False})
    _swapped_data()
    settings.log("Dados: começou do zero (as configurações ficam).")
