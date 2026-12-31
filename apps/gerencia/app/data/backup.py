"""Criar backup, na mão ou sozinho, e o Começar do zero dos arquivos à parte."""
import contextlib
import os
import threading
import time

from ai import conversation
from shared import kept_copies
from data import bank_notices, exports, store
from integrations import apps, bill_emails
from services import benefits, due_dates, pending_notices
import settings
from shared import safe_files


def make_backup():
    """O Backup na pasta share (Mais › Configurações › Dados): o .zip de agora em share/gerencia."""
    with exports.DOING_BACKUP:
        return _write_backup(store.read_correctly())


def _write_backup(d):
    """O .zip só ganha o nome quando está inteiro (a luz que cai no meio não deixa um pela metade), e saem os mais velhos."""
    name = exports.file_name("zip")
    final = os.path.join(settings.SHARE_DIR, name)
    try:
        os.makedirs(settings.SHARE_DIR, exist_ok=True)
        with open(final + ".tmp", "wb") as f:
            f.write(exports.generate_zip(d))
        os.replace(final + ".tmp", final)
    except OSError as e:  # A pasta share cheia ou fora
        settings.log("Backup: não gravou na pasta share", e)
        with contextlib.suppress(OSError):
            os.remove(final + ".tmp")  # com a pasta cheia, o que ficou pela metade só ocupa lugar
        raise ValueError(settings.NO_SHARE) from e
    try:
        exports.prune_backups(name)
    except OSError as e:
        settings.log("Backup: não apaguei os antigos", e)  # fica para o próximo
    return {"arquivo": name, "pasta": "share/gerencia"}


def empty_home(d):
    """Nada cadastrado (ou só os dados de exemplo): não há o que guardar."""
    return d.get("exemplo") is True or not any(d.get(k) for k in settings.ALL_LISTS if k not in ("categorias", "historico"))


def auto_backup(now=None):
    """Criar backup sozinho: um por semana na pasta share. Nada com a chave desligada, com os dados que não abriram, com a
    casa vazia, com pouco espaço livre nem com outro backup andando. Devolve o nome do que criou, ou None."""
    if not exports.DOING_BACKUP.acquire(blocking=False):
        return None
    try:
        d = store.read_correctly()
        if d["ajustes"].get("backup_auto") is False or empty_home(d) or not exports.missing_backup(now):
            return None
        if exports.without_space():
            settings.log("Backup sozinho: parado, falta espaço livre na pasta share")
            return None
        name = _write_backup(d)["arquivo"]
        settings.log("Backup sozinho:", name)
        return name
    except store.DataError:
        return None  # já está no registro
    except Exception as e:  # noqa: BLE001
        settings.log("Backup sozinho:", e)
        return None
    finally:
        exports.DOING_BACKUP.release()


def enable_auto_backup(enable):
    """A chave pelo CorrerIA. Ligada, se falta o da semana, ele sai já."""
    with store.LOCK:
        d = store.read_correctly()
        d["ajustes"]["backup_auto"] = enable
        d["rev"] += 1
        store.save(d, version=False)
    if not enable:
        return "Criar backup sozinho: desligado."
    if exports.without_space():
        return "Criar backup sozinho: ligado, mas parado: falta espaço livre no Home Assistant. Libere espaço."
    threading.Thread(target=auto_backup, daemon=True).start()
    days = kept_copies.days(store.load()["ajustes"])
    every = {1: "Um por dia", 7: "Um por semana"}.get(days, f"Um a cada {days} dias")
    return f"Criar backup sozinho: ligado. {every}, na pasta share/gerencia."


def daily_backup():
    try:
        store.DATABASE.daily_backup()
    except (OSError, ValueError) as e:
        settings.log("Cópia do dia do banco:", e)


def backup_loop():
    """O Criar backup sozinho olha 1 minuto depois de abrir e de hora em hora, e a cópia do dia do banco também."""
    time.sleep(60)
    while True:
        auto_backup()
        daily_backup()
        time.sleep(60 * 60)


# o que não é e-mail: a foto pelo WhatsApp, as compras pelo aviso do banco e o extrato pelo Open Finance
OUTSIDE_EMAIL = ("whatsapp", "celular", "banco")
THAT_GROW = ("celular", "banco")  # um item só, que recebe linhas enquanto espera a conferência


def reset_extras():
    """Começar do zero: também a
    conversa com a IA e as faturas do e-mail guardadas para conferir (com os PDFs); os já recebidos ficam anotados, para o
    mesmo e-mail não voltar."""
    conversation.CHAT.clear()
    with benefits._found_lock:  # O que o Procurar de todos achou para conferir
        store.DATABASE.delete("achados")
    safe_files.delete(due_dates.DUE_PATH)  # As contas e os investimentos já avisados
    pending_notices.forget_waiting()  # Os avisos que esperavam um celular
    apps.ASSETS.forget()  # A última leitura do InventarIA
    with bill_emails._emails_lock:
        e = bill_emails.read_emails()
        for x in e["itens"]:
            bill_emails._email_delete_pdf(x["id"])
        bill_emails._write_emails({"itens": [], "vistos": e["vistos"]})
        bank_notices.forget_pending()  # O que a casa aprendeu com eles é configuração, e fica
