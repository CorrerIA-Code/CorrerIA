"""Dois números que mudam toda semana e têm fonte oficial em JSON: a versão estável do Chrome e os índices de partida do GerencIA, do Banco Central."""
import datetime
import json

import fetch

CHROME = "https://versionhistory.googleapis.com/v1/chrome/platforms/linux/channels/stable/versions?pageSize=1"
BANK = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{}/dados/ultimos/1?formato=json"
SERIES = {"cdi": 4389, "selic": 432, "ipca": 13522, "tr": 226}  # as mesmas do GerencIA (integrations/central_bank.py)
LIMITS = {"cdi": (0, 100), "selic": (0, 100), "ipca": (-20, 100), "tr": (0, 10)}


def chrome(download=fetch.download):
    """A versão grande do Chrome de hoje, como texto."""
    try:
        version = str(json.loads(download(CHROME))["versions"][0]["version"]).split(".")[0]
    except (ValueError, LookupError, TypeError) as e:
        raise fetch.WrongPage("a lista de versões do Chrome mudou de forma") from e
    if not version.isdecimal() or not 120 <= int(version) <= 999:
        raise fetch.WrongPage(f"a versão do Chrome não parece certa: {version[:20]}")
    return version


def rates(today, download=fetch.download):
    """{mes, cdi, selic, ipca, tr}, do Banco Central."""
    out = {"mes": today[:7]}
    for name, series_list in SERIES.items():
        try:
            value = round(float(str(json.loads(download(BANK.format(series_list)))[-1]["valor"]).replace(",", ".")), 4)
        except (ValueError, LookupError, TypeError) as e:
            raise fetch.WrongPage(f"a série {series_list} ({name}) do Banco Central mudou de forma") from e
        least, most = LIMITS[name]
        if not least <= value <= most:
            raise fetch.WrongPage(f"{name} fora do esperado: {value}")
        out[name] = value
    return out


def newer(table, data, today):
    """A tabela com o que mudou, ou None. O mês sozinho não conta como mudança."""
    if {**data, "mes": ""} == {**table["data"], "mes": ""}:
        return None
    datetime.date.fromisoformat(today)
    return {**table, "updated": today, "data": data}
