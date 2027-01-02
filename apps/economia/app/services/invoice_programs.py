"""O CPF na nota: o que o estado da casa devolve a quem o pede. Os programas vêm da tabela invoice-programs; o EconomIA não guarda o CPF nem entra na conta de ninguém."""
import re
import threading
import time

from integrations import postal_code
from shared import live_tables

TABLE, TITLE = "invoice-programs", "CPF na nota por estado"
HIDDEN = "sem_cpf_nota"  # em opcoes: a casa escondeu a linha de vez
STATES = frozenset("AC AL AM AP BA CE DF ES GO MA MG MS MT PA PB PE PI PR RJ RN RO RR RS SC SE SP TO".split())
ASK_AGAIN = 600
_now = {"programs": {}, "asked": 0.0}


def check_table(data):
    """Confere a tabela ({"programas": [{uf, nome, volta, pagina}]}); levanta ValueError."""
    rows = data.get("programas") if isinstance(data, dict) else None
    if not isinstance(rows, list) or not 1 <= len(rows) <= len(STATES):
        raise ValueError("os programas do CPF na nota")
    for row in rows:
        if not isinstance(row, dict) or row.get("uf") not in STATES or not all(isinstance(row.get(k), str) and 3 <= len(row[k].strip()) <= 120 and not re.search(r"[<>\x00-\x1f]", row[k]) for k in ("nome", "volta")):
            raise ValueError("um programa do CPF na nota")
        if not live_tables.is_page(row.get("pagina"), "gov.br"):
            raise ValueError(f"a página do programa: {row['uf']}")
    if len({row["uf"] for row in rows}) != len(rows):
        raise ValueError("um estado repetido no CPF na nota")


def use_table(data):
    _now["programs"] = {row["uf"]: row for row in data["programas"]}


def _state_of(cfg):
    """O estado do CEP salvo, sem esperar pela internet: o que ninguém perguntou ainda é perguntado à parte, e vale na próxima vez."""
    cep = cfg.get("cep")
    uf = str((postal_code.cep_address(cep, network=False) or {}).get("uf") or "").upper() if cep else ""
    if cep and not uf and time.time() - _now["asked"] > ASK_AGAIN:
        _now["asked"] = time.time()
        threading.Thread(target=postal_code.cep_address, args=(cep,), daemon=True).start()
    return uf


def of_house(cfg):
    """{uf, nome, volta, pagina} do programa do estado da casa; None sem um, ou com a linha escondida."""
    cfg = cfg or {}
    return None if (cfg.get("opcoes") or {}).get(HIDDEN) is True else _now["programs"].get(_state_of(cfg))


def rows_txt(cfg):
    """[a linha do Roteiro para a IA]."""
    p = of_house(cfg)
    return [f"Peça o CPF na nota: no estado da casa, {p['volta']} ({p['nome']}, {p['pagina']})."] if p else []
