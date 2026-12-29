"""Criar backup, na mão ou sozinho, e o Começar do zero dos arquivos à parte."""
import contextlib
import os
import threading
import time

from ai import conversation
from data import bank_notices, exports, store
from integrations import apps, bill_emails
from services import benefits, due_dates
import settings
from shared import safe_files


def fazer_backup():
    """O Backup na pasta share (Mais › Configurações › Dados): o .zip de agora em share/gerencia."""
    with exports.FAZENDO_BACKUP:
        return _gravar_backup(store.ler_certo())


def _gravar_backup(d):
    """O .zip só ganha o nome quando está inteiro (a luz que cai no meio não deixa um pela metade), e saem os mais velhos."""
    nome = exports.nome_arquivo("zip")
    final = os.path.join(settings.SHARE_DIR, nome)
    try:
        os.makedirs(settings.SHARE_DIR, exist_ok=True)
        with open(final + ".tmp", "wb") as f:
            f.write(exports.gerar_zip(d))
        os.replace(final + ".tmp", final)
    except OSError as e:  # A pasta share cheia ou fora
        settings.log("Backup: não gravou na pasta share", e)
        with contextlib.suppress(OSError):
            os.remove(final + ".tmp")  # com a pasta cheia, o que ficou pela metade só ocupa lugar
        raise ValueError(settings.SEM_SHARE) from e
    try:
        exports.podar_backups()
    except OSError as e:
        settings.log("Backup: não apaguei os antigos", e)  # fica para o próximo
    return {"arquivo": nome, "pasta": "share/gerencia"}


def casa_vazia(d):
    """Nada cadastrado (ou só os dados de exemplo): não há o que guardar."""
    return d.get("exemplo") is True or not any(d.get(k) for k in settings.LISTAS if k not in ("categorias", "historico"))


def backup_sozinho(agora=None):
    """Criar backup sozinho: um por semana na pasta share. Nada com a chave desligada, com os dados que não abriram, com a
    casa vazia, com pouco espaço livre nem com outro backup andando. Devolve o nome do que criou, ou None."""
    if not exports.FAZENDO_BACKUP.acquire(blocking=False):
        return None
    try:
        d = store.ler_certo()
        if d["ajustes"].get("backup_auto") is False or casa_vazia(d) or not exports.falta_backup(agora):
            return None
        if exports.sem_espaco():
            settings.log("Backup sozinho: parado, há menos de 2 GB livres na pasta share")
            return None
        nome = _gravar_backup(d)["arquivo"]
        settings.log("Backup sozinho:", nome)
        return nome
    except store.ErroDados:
        return None  # já está no registro
    except Exception as e:  # noqa: BLE001
        settings.log("Backup sozinho:", e)
        return None
    finally:
        exports.FAZENDO_BACKUP.release()


def ligar_backup_sozinho(ligar):
    """A chave pelo CorrerIA. Ligada, se falta o da semana, ele sai já."""
    with store.TRAVA:
        d = store.ler_certo()
        d["ajustes"]["backup_auto"] = ligar
        d["rev"] += 1
        store.salvar(d, versao=False)
    if not ligar:
        return "Criar backup sozinho: desligado."
    if exports.sem_espaco():
        return "Criar backup sozinho: ligado, mas parado: há menos de 2 GB livres no Home Assistant. Libere espaço."
    threading.Thread(target=backup_sozinho, daemon=True).start()
    return f"Criar backup sozinho: ligado. Um por semana na pasta share/gerencia, e ficam os {exports.MAX_BACKUPS} últimos."


def copia_do_dia():
    try:
        store.BANCO.copia_do_dia()
    except (OSError, ValueError) as e:
        settings.log("Cópia do dia do banco:", e)


def laco_backup():
    """O Criar backup sozinho olha 1 minuto depois de abrir e de hora em hora, e a cópia do dia do banco também."""
    time.sleep(60)
    while True:
        backup_sozinho()
        copia_do_dia()
        time.sleep(60 * 60)


# o que não é e-mail: a foto pelo WhatsApp, as compras pelo aviso do banco e o extrato pelo Open Finance
FORA_DO_EMAIL = ("whatsapp", "celular", "banco")
QUE_CRESCEM = ("celular", "banco")  # um item só, que recebe linhas enquanto espera a conferência


def zerar_extras():
    """Começar do zero: também a
    conversa com a IA e as faturas do e-mail guardadas para conferir (com os PDFs); os já recebidos ficam anotados, para o
    mesmo e-mail não voltar."""
    conversation.CHAT.limpar()
    with benefits._trava_achados:  # O que o Procurar de todos achou para conferir
        store.BANCO.apagar("achados")
    safe_files.apagar(due_dates.VENCE_ARQ)  # As contas e os investimentos já avisados
    apps.BENS.esquecer()  # A última leitura do InventarIA
    with bill_emails._trava_emails:
        e = bill_emails.emails_ler()
        for x in e["itens"]:
            bill_emails._email_apagar_pdf(x["id"])
        bill_emails._emails_gravar({"itens": [], "vistos": e["vistos"]})
        bank_notices.forget_pending()  # O que a casa aprendeu com eles é configuração, e fica
