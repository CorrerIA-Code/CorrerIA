"""As últimas mensagens do WhatsApp e do Telegram e as últimas mudanças do conector, cada uma numa linha do banco: o dia de muito uso de um canal não
tira nada do outro."""
import secrets
from datetime import datetime

import settings
from data import store

FILE = settings.LOG_FILE
CHANNELS = ("whatsapp", "telegram", "mcp", "tela")
ALWAYS = 60  # as últimas de cada canal ficam mesmo mais velhas que o prazo das conversas


def _channel_for(row):
    """O canal de uma linha gravada; as mais antigas não têm: pelo tipo."""
    return row.get("canal") or ("mcp" if row.get("tipo") == "mcp" else "whatsapp")


def add(row):
    at = datetime.now().isoformat(timespec="microseconds")
    store.change_rows(FILE, {"linhas": {f"{row['canal']}/{at}-{secrets.token_hex(2)}": row}})


def latest(channel, how_many):
    """As últimas do canal, a mais nova primeiro."""
    return [r for _, r in reversed(store.read_rows(FILE, "linhas", channel + "/", how_many))]


def totals():
    return {c: store.count_rows(FILE, "linhas", c + "/") for c in CHANNELS[:3]}


def clear(channel):
    store.change_rows(FILE, None, {"linhas": [channel + "/"]})


def remove_old(since):
    """Tira as de antes de since (AAAA-MM-DDTHH:MM:SS), menos as ALWAYS últimas de cada canal. Devolve quantas saíram."""
    ranges, n = [], 0
    for channel in CHANNELS:
        start = channel + "/"
        kept = store.read_rows(FILE, "linhas", start, ALWAYS, path="$.em")
        end = min(start + since, kept[0][0]) if len(kept) == ALWAYS else ""
        old = store.count_rows(FILE, "linhas", start, end) if end else 0
        if old:
            ranges.append((start, end))
            n += old
    if n:
        store.change_rows(FILE, None, {"linhas": ranges})
    return n


def migrate():
    """As que ainda estão no conversas.json (de uma versão de antes, ou de um backup dela) passam para cá."""
    with settings.LOCK:
        before = store.read_json(settings.CONVERSATIONS_FILE)
        rows = [r for r in before.get("registro") or [] if isinstance(r, dict)] if isinstance(before.get("registro"), list) else []
        if not rows:
            return 0
        store.change_rows(FILE, {"linhas": {f"{_channel_for(r)}/{str(r.get('em') or '')[:19]}.{len(rows) - i:06d}": {**r, "canal": _channel_for(r)} for i, r in enumerate(rows)}})
        store.write_file(settings.CONVERSATIONS_FILE, {**before, "registro": []})
    return len(rows)
