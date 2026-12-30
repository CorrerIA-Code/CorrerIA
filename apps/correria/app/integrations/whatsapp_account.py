"""A conta do WhatsApp: o número de cada pessoa e a conferência com a Meta."""

from integrations import whatsapp
from services import config
import settings


def save_person(pid, number):
    pid = str(pid or "")
    if not settings.PERSON_RE.match(pid):
        raise ValueError("Pessoa inválida.")
    n = whatsapp.only_digits(number)
    if n and not 10 <= len(n) <= 15:
        raise ValueError("Número inválido. Use o código do país e o DDD: 55 11 99999-0000.")
    if n and len(n) in (10, 11):
        n = "55" + n  # sem o código do país: Brasil
    with settings.LOCK:
        c = config.load_config()
        other = next((k for k, v in c["pessoas"].items() if k != pid and whatsapp.same_number(v, n)), None)
        if n and other:
            raise ValueError("Esse número já é de outra pessoa.")
        if n:
            c["pessoas"][pid] = n
        else:
            c["pessoas"].pop(pid, None)
        config.write_config(c)


def account(c=None):
    c = c or config.load_config()
    return whatsapp.WhatsApp(c["numero_id"], c["token"], settings.GRAPH)


def check_account():
    """Confere o ID, o token e a chave secreta na Meta: o número e o nome que aparecem no WhatsApp."""
    c = config.load_config()
    try:
        r = account(c).check(c["segredo"])
    except whatsapp.WhatsAppError as e:
        settings.log("WhatsApp (conferir):", e.technical)
        settings.STATE.update(conta=None, conta_erro=str(e), conta_em=settings.now_iso())
        raise
    settings.STATE.update(conta=r, conta_erro="", conta_em=settings.now_iso())
    return r
