"""Os índices do Banco Central."""
import json
import os
import urllib.request
from datetime import date, timedelta

from data import store, tables
from services import starting_rates
import settings

# ---------------------------------------------------------------- Banco Central

BCB = os.environ.get("GERENCIA_BCB", "")  # só para testes, no lugar do da tabela, com {s} na série
SERIES = {"selic": 432, "cdi": 4389, "ipca": 13522, "tr": 226}
SAVINGS = 195  # quanto rende no mês o depósito de poupança feito desde 04/05/2012, já com a TR


def bcb_last(series):
    hdr = {"User-Agent": "GerencIA/1.0 (Home Assistant)", "Accept": "application/json"}
    data_of = (BCB or tables.address("bcb_series") + "/bcdata.sgs.{s}/dados").format(s=series)
    urls = [data_of + "/ultimos/1?formato=json"]
    end = date.today()
    ini = end - timedelta(days=75)
    urls.append(data_of + f"?formato=json&dataInicial={ini:%d/%m/%Y}&dataFinal={end:%d/%m/%Y}")
    error = None
    for url in urls:
        try:
            req = urllib.request.Request(url, headers=hdr)
            with urllib.request.urlopen(req, timeout=15) as r:
                data = json.loads(r.read().decode("utf-8"))
            if isinstance(data, list) and data:
                last = data[-1]
                return float(str(last["valor"]).replace(",", ".")), last.get("data")
        except Exception as e:  # noqa: BLE001
            error = e
    raise RuntimeError(f"série {series}: {error}")


def refresh_indexes():
    new_ones, dates, failures = {}, {}, []
    for key, series in SERIES.items():
        try:
            v, dt = bcb_last(series)
            new_ones[key] = round(v, 4)
            dates[key] = dt
        except Exception as e:  # noqa: BLE001
            failures.append(key)
            settings.log("Banco Central:", e)
    try:
        v, dates["poupanca"] = bcb_last(SAVINGS)
        new_ones["poupanca"] = round(v, 4)
    except Exception as e:  # noqa: BLE001 (sem ele, vale a conta da lei, com a Selic e a TR)
        settings.log("Banco Central:", e)
    if "cdi" not in new_ones and "selic" in new_ones:
        new_ones["cdi"] = round(new_ones["selic"] - 0.10, 4)
    with store.LOCK:
        d = store.load()
        ind = d["indices"]
        if new_ones:
            ind.pop("mes", None)
            ind.pop("poupanca", None)  # o de outro dia não acompanha a Selic de hoje
            ind.update(new_ones)
            ind["datas"] = {**ind.get("datas", {}), **dates}
            ind["fonte"] = "bcb"
            ind["atualizado_em"] = settings.now_iso()
        else:
            starting_rates.renew(ind)
        ind["erro"] = (
            None if not failures else
            ("Sem resposta do Banco Central" if not new_ones else "Faltou: " + ", ".join(failures))
        )
        store.save(d, version=False)
    return d
