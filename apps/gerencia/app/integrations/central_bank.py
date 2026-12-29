"""Os índices do Banco Central."""
import json
import os
import urllib.request
from datetime import date, timedelta

from data import store
from services import starting_rates
import settings

# ---------------------------------------------------------------- Banco Central

BCB = os.environ.get("GERENCIA_BCB", "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{s}/dados")  # GERENCIA_BCB: só para testes
SERIES = {"selic": 432, "cdi": 4389, "ipca": 13522, "tr": 226}
SAVINGS = 195  # quanto rende no mês o depósito de poupança feito desde 04/05/2012, já com a TR


def bcb_ultimo(serie):
    cab = {"User-Agent": "GerencIA/1.0 (Home Assistant)", "Accept": "application/json"}
    urls = [BCB.format(s=serie) + "/ultimos/1?formato=json"]
    fim = date.today()
    ini = fim - timedelta(days=75)
    urls.append(BCB.format(s=serie) + f"?formato=json&dataInicial={ini:%d/%m/%Y}&dataFinal={fim:%d/%m/%Y}")
    erro = None
    for url in urls:
        try:
            req = urllib.request.Request(url, headers=cab)
            with urllib.request.urlopen(req, timeout=15) as r:
                dados = json.loads(r.read().decode("utf-8"))
            if isinstance(dados, list) and dados:
                ult = dados[-1]
                return float(str(ult["valor"]).replace(",", ".")), ult.get("data")
        except Exception as e:  # noqa: BLE001
            erro = e
    raise RuntimeError(f"série {serie}: {erro}")


def atualizar_indices():
    novos, datas, falhas = {}, {}, []
    for chave, serie in SERIES.items():
        try:
            v, dt = bcb_ultimo(serie)
            novos[chave] = round(v, 4)
            datas[chave] = dt
        except Exception as e:  # noqa: BLE001
            falhas.append(chave)
            settings.log("Banco Central:", e)
    try:
        v, datas["poupanca"] = bcb_ultimo(SAVINGS)
        novos["poupanca"] = round(v, 4)
    except Exception as e:  # noqa: BLE001 (sem ele, vale a conta da lei, com a Selic e a TR)
        settings.log("Banco Central:", e)
    if "cdi" not in novos and "selic" in novos:
        novos["cdi"] = round(novos["selic"] - 0.10, 4)
    with store.TRAVA:
        d = store.ler()
        ind = d["indices"]
        if novos:
            ind.pop("mes", None)
            ind.pop("poupanca", None)  # o de outro dia não acompanha a Selic de hoje
            ind.update(novos)
            ind["datas"] = {**ind.get("datas", {}), **datas}
            ind["fonte"] = "bcb"
            ind["atualizado_em"] = settings.agora_iso()
        else:
            starting_rates.renew(ind)
        ind["erro"] = (
            None if not falhas else
            ("Sem resposta do Banco Central" if not novos else "Faltou: " + ", ".join(falhas))
        )
        store.salvar(d, versao=False)
    return d
