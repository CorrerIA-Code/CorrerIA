"""As mensagens do WhatsApp e do Telegram: a conversa de cada um e o registro."""
from datetime import datetime, timedelta

from helpers import messengers
from integrations import whatsapp
from data import store
import settings


# Quem escreve é um endereço: no WhatsApp, o número da pessoa; no Telegram, «tg:» e a conta dela
def channel_of(address):
    """O canal deste endereço: o código e o nome, («whatsapp», «WhatsApp»)."""
    code = "telegram" if messengers.is_telegram(address) else "whatsapp"
    return code, messengers.NAMES[code]


def conversation_key(address):
    """A chave da conversa nas mudanças à espera, nas fotos e nas rondas: «wa:<número>» ou «tg:<conta>»."""
    return address if messengers.is_telegram(address) else "wa:" + whatsapp.canonico(address)


def _place(address):
    """Onde a conversa fica guardada: o mapa e a chave nele."""
    return ("telegram", str(messengers.telegram_account(address))) if messengers.is_telegram(address) else ("conversas", whatsapp.canonico(address))


def sender_key(address):
    """Quem escreve: o número do WhatsApp ou o endereço do Telegram. Guarda a vez de cada pessoa e o último módulo que respondeu a ela."""
    return address if messengers.is_telegram(address) else whatsapp.canonico(address)

# ---------------------------------------------------------------- conversas e registro

def ler_conversas():
    c = store.ler_json(settings.CONVERSAS_ARQ)
    return {"conversas": c.get("conversas") if isinstance(c.get("conversas"), dict) else {},
            "telegram": c.get("telegram") if isinstance(c.get("telegram"), dict) else {},
            "ultimo_app": c.get("ultimo_app") if isinstance(c.get("ultimo_app"), dict) else {},
            "vistos": [x for x in c.get("vistos") or [] if isinstance(x, str)][-500:],
            "registro": [x for x in c.get("registro") or [] if isinstance(x, dict)][:settings.MAX_REGISTRO],
            "tela": c.get("tela") if isinstance(c.get("tela"), dict) else {},  # a conversa da tela, de cada login
            "pendentes": c.get("pendentes") if isinstance(c.get("pendentes"), dict) else {}}  # mudanças esperando o "sim"


def _gravar_conversas(c):
    store.gravar_arquivo(settings.CONVERSAS_ARQ, c)


def _gravar_se_abriu(c):
    """O WhatsApp e o registro seguem, sem guardar, quando o conversas.json não abriu (a tela conta)."""
    if not store.nao_abriu(settings.CONVERSAS_ARQ):
        _gravar_conversas(c)


def ja_vista(msg_id):
    """A Meta pode mandar a mesma mensagem de novo: cada uma é respondida uma vez só."""
    with settings.TRAVA:
        c = ler_conversas()
        if msg_id in c["vistos"]:
            return True
        c["vistos"] = (c["vistos"] + [msg_id])[-500:]
        _gravar_se_abriu(c)
        return False


def registrar(tipo, quem, texto, app="", canal="whatsapp"):
    """O que a tela mostra em Últimas mensagens (aba WhatsApp: recebida, enviada, bloqueada, o número sem cadastro, erro)
    e em Últimas mudanças (aba MCP, canal "mcp": o que as IAs conectadas mudaram). O canal "telegram" aparece no cartão dele. O canal "tela" (os erros da conversa
    da tela, que ela mesma mostra) fica só no arquivo."""
    with settings.TRAVA:
        c = ler_conversas()
        c["registro"].insert(0, {"em": settings.agora_iso(), "tipo": tipo, "quem": str(quem or "")[:60], "texto": str(texto or "")[:300], "app": app, "canal": canal})
        c["registro"] = c["registro"][:settings.MAX_REGISTRO]
        _gravar_se_abriu(c)


def canal_de(r):
    """O canal de uma linha do registro; as de antes não têm: pelo tipo."""
    return r.get("canal") or ("mcp" if r.get("tipo") == "mcp" else "whatsapp")


def historico(numero):
    """As últimas mensagens dessa pessoa (de até 12 horas atrás), para a IA lembrar da conversa."""
    limite = (datetime.now() - timedelta(hours=settings.HORAS_CONVERSA)).isoformat(timespec="seconds")
    folder, key = _place(numero)
    lista = ler_conversas()[folder].get(key) or []
    return [{"papel": m.get("papel"), "texto": m.get("texto"), **({"usou": m["usou"]} if m.get("usou") else {})}
            for m in lista if str(m.get("em") or "") >= limite][-settings.MAX_HISTORICO:]


def guardar_conversa(numero, pergunta, resposta, app=None, usou=None):
    """usou: as ferramentas que a resposta chamou (ia.usou_curto), para a continuação («e no mês passado?»)."""
    folder, k = _place(numero)
    with settings.TRAVA:
        c = ler_conversas()
        lista = c[folder].get(k) or []
        lista += [{"papel": "eu", "texto": pergunta[:2000], "em": settings.agora_iso()},
                  {"papel": "ia", "texto": resposta[:4000], "em": settings.agora_iso(), **({"usou": usou} if usou else {})}]
        c[folder][k] = lista[-settings.MAX_HISTORICO * 2:]
        if app:
            c["ultimo_app"][sender_key(numero)] = app["app"]
        _gravar_se_abriu(c)


def ultimo_app(numero):
    return ler_conversas()["ultimo_app"].get(sender_key(numero))


def forget(address):
    """A conversa guardada deste endereço sai."""
    folder, key = _place(address)
    with settings.TRAVA:
        c = ler_conversas()
        if c[folder].pop(key, None) is not None or sender_key(address) in c["ultimo_app"]:
            c["ultimo_app"].pop(sender_key(address), None)
            _gravar_se_abriu(c)


def mascarar(numero):
    d = whatsapp.so_digitos(numero)
    return ("+" + d[:4] + "•••" + d[-4:]) if len(d) > 8 else d
