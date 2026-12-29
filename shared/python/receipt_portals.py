"""Onde se consulta a nota do consumidor (NFC-e) pela chave em cada estado, da tabela que fica no GitHub (shared/tables/receipt-portals.json). O robô a põe em dia pela
lista do ENCAT, o encontro das secretarias da Fazenda. A página abre no Chrome virtual da casa: só vale um endereço do governo do próprio estado."""
from shared.live_tables import is_page

TABLE, TITLE = "receipt-portals", "Consulta da nota em cada estado"
# o começo da chave de acesso é o código do IBGE do estado
STATES = {"11": "RO", "12": "AC", "13": "AM", "14": "RR", "15": "PA", "16": "AP", "17": "TO", "21": "MA", "22": "PI", "23": "CE", "24": "RN", "25": "PB", "26": "PE", "27": "AL", "28": "SE", "29": "BA",
          "31": "MG", "32": "ES", "33": "RJ", "35": "SP", "41": "PR", "42": "SC", "43": "RS", "50": "MS", "51": "MT", "52": "GO", "53": "DF"}
_now = {"nacional": "", "estados": {}}


def check_table(data):
    """Confere a tabela inteira; levanta ValueError no primeiro erro."""
    states = data.get("estados") if isinstance(data, dict) else None
    if not isinstance(states, dict) or set(states) != set(STATES.values()) or not is_page(data.get("nacional"), "nfe.fazenda.gov.br"):
        raise ValueError("a consulta da nota: a forma")
    for state, row in states.items():
        if not isinstance(row, dict) or not is_page(row.get("consulta"), f"{state.lower()}.gov.br", ("https", "http")):
            raise ValueError(f"a consulta da nota: o endereço de {state}")


def use_table(data):
    global _now
    _now = data


def national():
    """A consulta da NF-e, que é uma só; serve também para a nota de um estado que a chave não diz qual é."""
    return _now["nacional"]


def of_state(code):
    """A consulta da NFC-e do estado, pelo código do IBGE."""
    row = _now["estados"].get(STATES.get(code))
    return row["consulta"] if row else national()
