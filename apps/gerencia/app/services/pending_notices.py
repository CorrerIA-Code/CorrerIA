"""O aviso que nenhum celular recebeu, como com o Home Assistant reiniciando: espera aqui e vai de novo de 10 em 10 minutos, por até 3 dias. Só os que não dá para
escrever de novo depois (a fatura do e-mail, os benefícios achados e o preço da luz). A dica, a oportunidade e a promoção ficam sem a marca de avisadas, e a
próxima tentativa leva o que vale na hora."""
import json
import os
import threading
from datetime import datetime, timedelta

from data import store
from integrations import bill_emails
from services import investment_offers, savings_tips
import settings
from shared import safe_files

WAITING_FILE = os.path.join(settings.DATA_DIR, "avisos_pendentes.json")  # {a marca do aviso: {desde, on, to, text, group, channel, full_path}}
KEEP_WAITING, TRY_EVERY = timedelta(days=3), timedelta(minutes=10)
STATEMENT = "gerencia-email-"  # e o id do e-mail
_waiting_lock = threading.Lock()
_last_try = {"at": None}


def _deliver(aj, on, to, text, tag, group, channel, full_path):
    """Quantos celulares receberam; None quando ninguém mais recebe esse aviso (a chave desligada ou ninguém escolhido)."""
    if aj.get(on) is not True or not aj.get(to):
        return None
    try:
        targets = investment_offers._phones_of(aj[to])
    except Exception as e:  # noqa: BLE001
        settings.log(f"Aviso ({channel}): não consegui ver as pessoas da casa:", e)
        return 0
    return savings_tips.TIP_NOTICES.submit(targets, text, tag, group=group, channel=channel, **({"full_path": full_path} if full_path else {})) if targets else 0


def _write(waiting):
    if waiting:
        safe_files.write(WAITING_FILE, json.dumps(waiting, ensure_ascii=False, indent=1), 0o600)
    else:
        safe_files.delete(WAITING_FILE)


def send_or_wait(on, to, text, tag, group, channel, full_path=""):
    """Manda o aviso ({title, message}) a quem recebe (on e to: a chave e o Quem recebe, nos ajustes) e devolve quantos celulares receberam. Com nenhum, ele espera."""
    n = _deliver(store.load()["ajustes"], on, to, text, tag, group, channel, full_path)
    with _waiting_lock:
        waiting = safe_files.read_dict(WAITING_FILE)
        old = waiting.pop(tag, None)
        if n == 0:
            waiting[tag] = {"desde": settings.now_iso(), "on": on, "to": to, "text": text, "group": group, "channel": channel, "full_path": full_path}
            _last_try["at"] = datetime.now()
        if old or n == 0:
            _write(waiting)
    return n or 0


def _still_counts(tag, x, now):
    """Dentro do prazo e, na fatura do e-mail, com ela ainda para conferir."""
    if now - datetime.fromisoformat(x["desde"]) >= KEEP_WAITING:
        return False
    return not tag.startswith(STATEMENT) or any(STATEMENT + str(it.get("id")) == tag and it.get("estado") == "conferir" for it in bill_emails.read_emails()["itens"])


def retry_waiting(now=None):
    """Na rotina de minuto em minuto: o que ainda espera vai de novo."""
    now = now or datetime.now()
    if not os.path.exists(WAITING_FILE) or _last_try["at"] and _last_try["at"] <= now < _last_try["at"] + TRY_EVERY:
        return 0
    _last_try["at"], sent = now, 0
    with _waiting_lock:
        aj, waiting = store.read_correctly()["ajustes"], safe_files.read_dict(WAITING_FILE)
        for tag, x in list(waiting.items()):
            n = _deliver(aj, x["on"], x["to"], x["text"], tag, x["group"], x["channel"], x["full_path"]) if _still_counts(tag, x, now) else None
            if n != 0:
                del waiting[tag]
            sent += n or 0
        _write(waiting)
    return sent


def forget_waiting():
    """O Começar do zero."""
    with _waiting_lock:
        safe_files.delete(WAITING_FILE)
