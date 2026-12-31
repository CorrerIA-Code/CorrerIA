"""O aviso que nenhum celular recebeu, como com o Home Assistant reiniciando: o do recall e o das novidades esperam aqui e vão na volta seguinte, por até 3 dias. O da
garantia e o da devolução não precisam: sem mandar, ficam sem a marca, e a próxima volta já tenta de novo."""
import contextlib
import os
import threading
from datetime import datetime, timedelta

from data import files, store
from integrations import notify
from services import manual_recall, news_settings, recall_alerts
import settings

WAITING_FILE = os.path.join(settings.DATA_DIR, "avisos_pendentes.json")  # [{desde, kind, args}]
KEEP_WAITING = timedelta(days=3)
_WAITING_LOCK = threading.Lock()


def _read():
    d = files.read_json_ok(WAITING_FILE, [])
    return [x for x in d if isinstance(x, dict)] if isinstance(d, list) else []


def send_recall(name, summary, ids):
    recall_alerts.send_recall_notice(name, summary, ids[0])
    recall_alerts.recall_mark_notified(ids, "recall")


def send_news(items, apps, recall_ids):
    notify.send_news_notice(items, apps=apps)
    recall_alerts.recall_mark_notified(recall_ids, "novidades")


# o aviso: (quem manda, se ele ainda está ligado e com quem receba)
KINDS = {"recall": (send_recall, lambda: manual_recall.recall_notice_text() and manual_recall.recall_for()),
         "novidades": (send_news, lambda: news_settings.news_notice_text() and news_settings.news_for())}


def keep_waiting(kind, *args):
    """Guarda o aviso que o Home Assistant recusou (args: os do send_recall ou os do send_news)."""
    with _WAITING_LOCK:
        files.write_json_atomic(WAITING_FILE, [*_read(), {"desde": datetime.now().isoformat(timespec="seconds"), "kind": kind, "args": list(args)}])


def forget_waiting():
    """O Começar do zero."""
    with _WAITING_LOCK, contextlib.suppress(FileNotFoundError):
        os.remove(WAITING_FILE)


def waiting_tick(now: datetime | None = None) -> int:
    """O que ainda espera vai de novo; devolve quantos avisos foram. O recall que o aviso das Novidades já contou não vai mais."""
    now, sent, left = now or datetime.now(), 0, []
    if not os.path.exists(WAITING_FILE) or store.STORE.bad:
        return 0
    here = {i["id"] for i in store.STORE.data["items"]}
    with _WAITING_LOCK:
        for x in _read():
            send, is_on = KINDS[x["kind"]]
            if now - datetime.fromisoformat(x["desde"]) >= KEEP_WAITING or not is_on():
                continue
            if x["kind"] == "recall":
                x["args"][2] = [i for i in x["args"][2] if i in here]  # o item que saiu da casa não tem mais o que avisar
                if all(i in recall_alerts.recall_notified("novidades") for i in x["args"][2]):
                    continue
            try:
                send(*x["args"])
                sent += 1
            except settings.ApiError as e:
                settings.log.info("aviso (%s): %s", x["kind"], e.msg)
                left.append(x)
        if left:
            files.write_json_atomic(WAITING_FILE, left)
        else:
            os.remove(WAITING_FILE)
    return sent
