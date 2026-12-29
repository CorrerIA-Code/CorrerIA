"""Os avisos do que vence."""
import json
import os
from datetime import datetime

from services import due_notices
from services import investment_offers, savings_tips
import settings
from shared import safe_files

# O aviso da conta que vence e o do investimento que vence (due_notices.py). No horário, uma vez por dia em cada assunto; o que já foi avisado fica
# em /data, para não repetir, também depois de reiniciar o app.
VENCE_ARQ = os.path.join(settings.DATA_DIR, "vence_aviso.json")  # {assunto: {"dia", "feitas": {"id|vencimento": 1 ou 2}}}


def vence_vez(d, agora=None):
    """Devolve quantos celulares receberam. O dia fica anotado antes de mandar (nunca repete no mesmo dia); a conta, só depois de
    entregue: sem celular ou com o Home Assistant recusando, ela vai no aviso do dia seguinte."""
    aj, agora, enviados = d["ajustes"], agora or datetime.now(), 0
    for assunto, a in due_notices.TODOS.items():
        if aj.get(a["on"]) is not True or not aj.get(a["para"]) or not due_notices.na_hora(assunto, aj, agora):
            continue
        try:
            try:
                c = safe_files.ler_json(VENCE_ARQ)
            except (OSError, ValueError):  # ainda sem o arquivo ou estragado
                c = {}
            c = c if isinstance(c, dict) else {}
            este, hoje = c.get(assunto) if isinstance(c.get(assunto), dict) else {}, agora.date()
            if este.get("dia") == hoje.isoformat():
                continue
            feitas = due_notices.guardar(este.get("feitas") or {}, hoje)
            o = due_notices.o_que_avisar(assunto, d, hoje, feitas)
            alvos = investment_offers._celulares_de(aj[a["para"]]) if o else []
            c[assunto] = {"dia": hoje.isoformat(), "feitas": feitas}
            safe_files.gravar(VENCE_ARQ, json.dumps(c))
            n = savings_tips.AVISOS.enviar(alvos, o[0], a["tag"], grupo=a["tag"], canal=a["canal"], caminho=a["caminho"]) if alvos else 0
            if n:
                feitas.update(o[1])
                safe_files.gravar(VENCE_ARQ, json.dumps(c))
            enviados += n
        except Exception as e:  # noqa: BLE001  (sem ver as pessoas da casa: tenta de novo na próxima volta)
            settings.log(f"Aviso ({a['canal']}):", e)
    return enviados
