"""O CDI, a Selic, o IPCA e a TR de partida, até a casa falar com o Banco Central: da tabela de app/tables ou da mais nova que o data/tables.py baixou. A tela diz o mês deles."""
import re

import settings

TABLE = "starting-rates"
MONTH = re.compile(r"20\d\d-(?:0[1-9]|1[0-2])")
LIMITS = {"cdi": (0, 100), "selic": (0, 100), "ipca": (-20, 100), "tr": (0, 10)}


def check_table(data):
    """Confere a tabela ({"mes", "cdi", "selic", "ipca", "tr"}); levanta ValueError."""
    if not isinstance(data, dict) or not isinstance(data.get("mes"), str) or not MONTH.fullmatch(data["mes"]):
        raise ValueError("índices de partida: o mês")
    if not all(type(data.get(k)) in (int, float) and least <= data[k] <= most for k, (least, most) in LIMITS.items()):
        raise ValueError("índices de partida: um número")


def use_table(data):
    settings.DEFAULT_INDICES.update({k: data[k] for k in ("mes", *LIMITS)})


def renew(indices):
    """A casa que nunca falou com o Banco Central fica com os de partida de agora, e não com os do dia em que abriu."""
    if indices.get("fonte") == "padrao":
        indices.update({k: settings.DEFAULT_INDICES[k] for k in ("mes", *LIMITS)})
