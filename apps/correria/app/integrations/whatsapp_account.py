"""A conta do WhatsApp: o número de cada pessoa e a conferência com a Meta."""

from integrations import whatsapp
from services import config
import settings


def salvar_pessoa(pid, numero):
    pid = str(pid or "")
    if not settings.PESSOA_RE.match(pid):
        raise ValueError("Pessoa inválida.")
    n = whatsapp.so_digitos(numero)
    if n and not 10 <= len(n) <= 15:
        raise ValueError("Número inválido. Use o código do país e o DDD: 55 11 99999-0000.")
    if n and len(n) in (10, 11):
        n = "55" + n  # sem o código do país: Brasil
    with settings.TRAVA:
        c = config.ler_config()
        outro = next((k for k, v in c["pessoas"].items() if k != pid and whatsapp.mesmo_numero(v, n)), None)
        if n and outro:
            raise ValueError("Esse número já é de outra pessoa.")
        if n:
            c["pessoas"][pid] = n
        else:
            c["pessoas"].pop(pid, None)
        config.gravar_config(c)


def conta(c=None):
    c = c or config.ler_config()
    return whatsapp.WhatsApp(c["numero_id"], c["token"], settings.GRAPH)


def conferir_conta():
    """Confere o ID, o token e a chave secreta na Meta: o número e o nome que aparecem no WhatsApp."""
    c = config.ler_config()
    try:
        r = conta(c).conferir(c["segredo"])
    except whatsapp.ErroWhatsApp as e:
        settings.log("WhatsApp (conferir):", e.tecnico)
        settings.ESTADO.update(conta=None, conta_erro=str(e), conta_em=settings.agora_iso())
        raise
    settings.ESTADO.update(conta=r, conta_erro="", conta_em=settings.agora_iso())
    return r
