"""Os números que a casa escolhe nas Configurações do CorrerIA: o que cada um é, o de início e a faixa. O shared/house_numbers.py diz como se guardam; ficam em
"numeros", no config.json. O que os outros módulos também seguem vai no share/correria/casa.json, sem segredo."""
import json
import os
from datetime import datetime

import settings
from shared import safe_files
from shared.house_numbers import Number

PERCENT = ("%", "%")
NUMBERS = {
    "bateria_fraca": Number(20, 5, 50, "Avisar a bateria com", PERCENT),
}
SHARED = ("bateria_fraca",)  # os que os outros módulos leem


def chosen(key):
    """O número em uso."""
    from services import config  # aqui dentro: o config usa a tabela daqui
    return config.load_config()["numeros"][key]


def publish(c):
    """O share/correria/casa.json, para os outros módulos seguirem a mesma escolha."""
    file = os.path.join(settings.SHARE_DIR, "correria", "casa.json")
    now = {key: c["numeros"][key] for key in SHARED}
    was = safe_files.read_dict(file)
    if {k: v for k, v in was.items() if k != "gravado_em"} == now:
        return
    try:
        os.makedirs(os.path.dirname(file), exist_ok=True)
        safe_files.write(file, json.dumps({**now, "gravado_em": datetime.now().astimezone().isoformat(timespec="seconds")}, ensure_ascii=False), 0o644)
    except OSError as e:
        settings.log("As escolhas da casa não foram para os outros módulos:", e)
