"""O salário por hora: o apontamento e o aviso."""
import json
import os
from datetime import date, datetime, timedelta

from integrations import notify_gerencia as notices
from services import hourly_salary
from integrations import shared_data
from data import store
from services import investment_offers, savings_tips
import settings
from shared import safe_files


def hours_on_the_spot(today=None):
    """Põe as horas no salário (horas.aplicar) e grava, se mudou: a previsão muda com o dia útil que passa e, na
    virada do mês, as horas do mês passado vão para o salário deste. True se gravou."""
    with store.LOCK:
        d = store.load()
        if not hourly_salary.apply(d, today or date.today(), shared_data.uid):
            return False
        d["rev"] = d["rev"] + 1  # a tela aberta vê pelo /api/rev
        store.save(d, version=False)
        return True


# Com o Salário por hora ligado, nos dias e no horário escolhidos, se as horas de hoje ainda não foram lançadas, o aviso vai para os celulares de
# Quem recebe; uma vez por dia.
NOTICE_HOURS_FILE = os.path.join(settings.DATA_DIR, "horas_aviso.json")
HOURS_AGAIN = timedelta(minutes=10)
_hours_refusal = {"ate": None}  # O Home Assistant não aceitou o aviso: até quando esperar para tentar de novo


def notice_hours_turn(d, now=None):
    """Devolve quantos celulares receberam. O dia fica anotado mesmo com as horas já lançadas (não avisa mais hoje); Com o Home Assistant recusando o
    aviso, não (o aviso é só de hoje: tenta de novo em 10 minutos)."""
    aj = d["ajustes"]
    now = now or datetime.now()
    if aj.get("hora_on") is not True or aj.get("hora_aviso") is not True or not aj.get("hora_aviso_para"):
        return 0
    if not hourly_salary.is_time_to_notify(aj, now):
        return 0
    today = now.date().isoformat()
    try:
        noted = safe_files.read_json(NOTICE_HOURS_FILE)
    except (OSError, ValueError):  # ainda sem o arquivo (nunca avisou) ou estragado: avisa de novo
        noted = {}
    if isinstance(noted, dict) and noted.get("dia") == today:
        return 0
    until = _hours_refusal["ate"]
    if until and until - HOURS_AGAIN <= now < until:
        return 0
    sent = 0
    if hourly_salary.left_today(d, today):
        try:
            targets = investment_offers._phones_of(aj["hora_aviso_para"])
        except Exception as e:  # noqa: BLE001
            settings.log("Aviso das horas: não consegui ver as pessoas da casa:", e)
            return 0  # tenta de novo na próxima volta
        sent = savings_tips.TIP_NOTICES.submit(targets, notices.hours_text(), "gerencia-horas", group="gerencia-horas", channel="Horas do dia",
                                 full_path="/horas") if targets else 0
        if targets and not sent:
            _hours_refusal["ate"] = now + HOURS_AGAIN
            return 0
    safe_files.write(NOTICE_HOURS_FILE, json.dumps({"dia": today}))
    return sent


def hours_in_new(d):
    """Com o Salário por hora ligado e pronto, as Horas entram no Adicionar do CorrerIA."""
    return hourly_salary.state(d)["pronto"]
