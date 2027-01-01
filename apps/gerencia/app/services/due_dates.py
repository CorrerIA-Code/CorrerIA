"""Os avisos do que vence."""
import json
import os
from datetime import datetime, timedelta

from services import due_notices
from services import investment_offers, savings_tips
import settings
from shared import safe_files

# O aviso da conta que vence e o do investimento que vence (due_notices.py). No horário, uma vez por dia em cada assunto; o que já foi avisado fica
# em /data, para não repetir, também depois de reiniciar o app.
DUE_PATH = os.path.join(settings.DATA_DIR, "vence_aviso.json")  # {assunto: {"dia", "feitas": {"id|vencimento": 1 ou 2}, "tenta_em"?}}
DUE_AGAIN = timedelta(minutes=10)


def due_time(d, now=None):
    """Devolve quantos celulares receberam. O dia fica anotado antes de mandar; quando o Home Assistant recusa, tenta de novo de 10 em 10 minutos."""
    aj, now, sent = d["ajustes"], now or datetime.now(), 0
    for subject, a in due_notices.ALL.items():
        if aj.get(a["on"]) is not True or not aj.get(a["para"]) or not due_notices.immediately(subject, aj, now):
            continue
        try:
            try:
                c = safe_files.read_json(DUE_PATH)
            except (OSError, ValueError):  # ainda sem o arquivo ou estragado
                c = {}
            c = c if isinstance(c, dict) else {}
            this_item, today = c.get(subject) if isinstance(c.get(subject), dict) else {}, now.date()
            if this_item.get("dia") == today.isoformat():
                continue
            until = datetime.fromisoformat(this_item["tenta_em"]) if isinstance(this_item.get("tenta_em"), str) else None
            if until and until - DUE_AGAIN <= now < until:
                continue
            done_list = due_notices.stash(this_item.get("feitas") or {}, today)
            o = due_notices.what_to_notify(subject, d, today, done_list)
            targets = investment_offers._phones_of(aj[a["para"]]) if o else []
            c[subject] = {"dia": today.isoformat(), "feitas": done_list}
            safe_files.write(DUE_PATH, json.dumps(c))
            n = savings_tips.TIP_NOTICES.submit(targets, o[0], a["tag"], group=a["tag"], channel=a["canal"], full_path=a["caminho"]) if targets else 0
            if n:
                done_list.update(o[1])
                safe_files.write(DUE_PATH, json.dumps(c))
            elif targets:
                c[subject] = {"dia": "", "feitas": done_list, "tenta_em": (now + DUE_AGAIN).isoformat()}
                safe_files.write(DUE_PATH, json.dumps(c))
            sent += n
        except Exception as e:  # noqa: BLE001  (sem ver as pessoas da casa: tenta de novo na próxima volta)
            settings.log(f"Aviso ({a['canal']}):", e)
    return sent
