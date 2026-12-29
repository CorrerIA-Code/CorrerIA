"""O salário por hora: o apontamento e o aviso."""
import json
import os
from datetime import date, datetime, timedelta

from integrations import notify_gerencia as avisos
from services import hourly_salary
from integrations import shared_data
from data import store
from services import investment_offers, savings_tips
import settings
from shared import safe_files


def horas_na_hora(hoje=None):
    """Põe as horas no salário (horas.aplicar) e grava, se mudou: a previsão muda com o dia útil que passa e, na
    virada do mês, as horas do mês passado vão para o salário deste. True se gravou."""
    with store.TRAVA:
        d = store.ler()
        if not hourly_salary.aplicar(d, hoje or date.today(), shared_data.uid):
            return False
        d["rev"] = d["rev"] + 1  # a tela aberta vê pelo /api/rev
        store.salvar(d, versao=False)
        return True


# Com o Salário por hora ligado, nos dias e no horário escolhidos, se as horas de hoje ainda não foram lançadas, o aviso vai para os celulares de
# Quem recebe; uma vez por dia.
HORAS_AVISO_ARQ = os.path.join(settings.DATA_DIR, "horas_aviso.json")
HORAS_DE_NOVO = timedelta(minutes=10)
_horas_recusa = {"ate": None}  # O Home Assistant não aceitou o aviso: até quando esperar para tentar de novo


def horas_aviso_vez(d, agora=None):
    """Devolve quantos celulares receberam. O dia fica anotado mesmo com as horas já lançadas (não avisa mais hoje); Com o Home Assistant recusando o
    aviso, não (o aviso é só de hoje: tenta de novo em 10 minutos)."""
    aj = d["ajustes"]
    agora = agora or datetime.now()
    if aj.get("hora_on") is not True or aj.get("hora_aviso") is not True or not aj.get("hora_aviso_para"):
        return 0
    if not hourly_salary.hora_de_avisar(aj, agora):
        return 0
    hoje = agora.date().isoformat()
    try:
        anotado = safe_files.ler_json(HORAS_AVISO_ARQ)
    except (OSError, ValueError):  # ainda sem o arquivo (nunca avisou) ou estragado: avisa de novo
        anotado = {}
    if isinstance(anotado, dict) and anotado.get("dia") == hoje:
        return 0
    ate = _horas_recusa["ate"]
    if ate and ate - HORAS_DE_NOVO <= agora < ate:
        return 0
    enviados = 0
    if hourly_salary.falta_hoje(d, hoje):
        try:
            alvos = investment_offers._celulares_de(aj["hora_aviso_para"])
        except Exception as e:  # noqa: BLE001
            settings.log("Aviso das horas: não consegui ver as pessoas da casa:", e)
            return 0  # tenta de novo na próxima volta
        enviados = savings_tips.AVISOS.enviar(alvos, avisos.texto_horas(), "gerencia-horas", grupo="gerencia-horas", canal="Horas do dia",
                                 caminho="/horas") if alvos else 0
        if alvos and not enviados:
            _horas_recusa["ate"] = agora + HORAS_DE_NOVO
            return 0
    safe_files.gravar(HORAS_AVISO_ARQ, json.dumps({"dia": hoje}))
    return enviados


def horas_no_novo(d):
    """Com o Salário por hora ligado e pronto, as Horas entram no Adicionar do CorrerIA."""
    return hourly_salary.estado(d)["pronto"]
