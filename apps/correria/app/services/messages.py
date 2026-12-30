"""As mensagens do WhatsApp e do Telegram: a conversa de cada um e o registro."""
from datetime import datetime, timedelta

from helpers import messengers
from integrations import whatsapp
from data import message_log, store
from services import number_options
from services.number_options import NUMBERS
import settings


# Quem escreve é um endereço: no WhatsApp, o número da pessoa; no Telegram, «tg:» e a conta dela
def channel_of(address):
    """O canal deste endereço: o código e o nome, («whatsapp», «WhatsApp»)."""
    code = "telegram" if messengers.is_telegram(address) else "whatsapp"
    return code, messengers.NAMES[code]


def conversation_key(address):
    """A chave da conversa nas mudanças à espera, nas fotos e nas rondas: «wa:<número>» ou «tg:<conta>»."""
    return address if messengers.is_telegram(address) else "wa:" + whatsapp.canonical(address)


def _place(address):
    """Onde a conversa fica guardada: o mapa e a chave nele."""
    return ("telegram", str(messengers.telegram_account(address))) if messengers.is_telegram(address) else ("conversas", whatsapp.canonical(address))


def sender_key(address):
    """Quem escreve: o número do WhatsApp ou o endereço do Telegram. Guarda a vez de cada pessoa e o último módulo que respondeu a ela."""
    return address if messengers.is_telegram(address) else whatsapp.canonical(address)

# ---------------------------------------------------------------- conversas e registro

def read_conversations():
    c = store.read_json(settings.CONVERSATIONS_FILE)
    return {"conversas": c.get("conversas") if isinstance(c.get("conversas"), dict) else {},
            "telegram": c.get("telegram") if isinstance(c.get("telegram"), dict) else {},
            "ultimo_app": c.get("ultimo_app") if isinstance(c.get("ultimo_app"), dict) else {},
            "vistos": [x for x in c.get("vistos") or [] if isinstance(x, str)][-500:],
            "registro": c.get("registro") if isinstance(c.get("registro"), list) else [],  # este e a tela só têm algo antes de o migrate do message_log.py
            "tela": c.get("tela") if isinstance(c.get("tela"), dict) else {},  # e o do conversation_store.py levarem para o lugar novo
            "pendentes": c.get("pendentes") if isinstance(c.get("pendentes"), dict) else {}}  # mudanças esperando o "sim"


def _write_conversations(c):
    store.write_file(settings.CONVERSATIONS_FILE, c)


def _write_if_opened(c):
    """O WhatsApp e o registro seguem, sem guardar, quando o conversas.json não abriu (a tela conta)."""
    if not store.did_not_open(settings.CONVERSATIONS_FILE):
        _write_conversations(c)


def already_seen(msg_id):
    """A Meta pode mandar a mesma mensagem de novo: cada uma é respondida uma vez só."""
    with settings.LOCK:
        c = read_conversations()
        if msg_id in c["vistos"]:
            return True
        c["vistos"] = (c["vistos"] + [msg_id])[-500:]
        _write_if_opened(c)
        return False


def record(kind, who, text, app="", channel="whatsapp"):
    """O que a tela mostra em Últimas mensagens (aba WhatsApp: recebida, enviada, bloqueada, o número sem cadastro, erro)
    e em Últimas mudanças (aba MCP, canal "mcp": o que as IAs conectadas mudaram). O canal "telegram" aparece no cartão dele. O canal "tela" (os erros da conversa
    da tela, que ela mesma mostra) fica só no arquivo."""
    with settings.LOCK:
        if not store.did_not_open(settings.LOG_FILE):
            message_log.add({"em": settings.now_iso(), "tipo": kind, "quem": str(who or "")[:60], "texto": str(text or "")[:300], "app": app, "canal": channel})


def history_log(number):
    """As últimas mensagens dessa pessoa, para a IA lembrar da conversa: quantas e até quando, a casa escolhe."""
    limit = (datetime.now() - timedelta(hours=number_options.chosen("conversa_horas"))).isoformat(timespec="seconds")
    folder, key = _place(number)
    item_list = read_conversations()[folder].get(key) or []
    return [{"papel": m.get("papel"), "texto": m.get("texto"), **({"usou": m["usou"]} if m.get("usou") else {})}
            for m in item_list if str(m.get("em") or "") >= limit][-number_options.chosen("conversa_mensagens"):]


def store_conversation(number, question, response, app=None, did_use=None):
    """usou: as ferramentas que a resposta chamou (ia.usou_curto), para a continuação («e no mês passado?»)."""
    folder, k = _place(number)
    with settings.LOCK:
        c = read_conversations()
        item_list = c[folder].get(k) or []
        item_list += [{"papel": "eu", "texto": question, "em": settings.now_iso()},
                  {"papel": "ia", "texto": response, "em": settings.now_iso(), **({"usou": did_use} if did_use else {})}]
        c[folder][k] = item_list[-NUMBERS["conversa_mensagens"].high * 2:]  # para quem aumentar o número depois
        if app:
            c["ultimo_app"][sender_key(number)] = app["app"]
        _write_if_opened(c)


def last_app(number):
    return read_conversations()["ultimo_app"].get(sender_key(number))


def forget(address):
    """A conversa guardada deste endereço sai."""
    folder, key = _place(address)
    with settings.LOCK:
        c = read_conversations()
        if c[folder].pop(key, None) is not None or sender_key(address) in c["ultimo_app"]:
            c["ultimo_app"].pop(sender_key(address), None)
            _write_if_opened(c)


def mask(number):
    d = whatsapp.only_digits(number)
    return ("+" + d[:4] + "•••" + d[-4:]) if len(d) > 8 else d
