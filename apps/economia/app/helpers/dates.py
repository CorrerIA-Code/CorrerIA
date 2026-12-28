"""Datas: agora, hoje e escrever o dia."""
import re
from datetime import datetime, timedelta, timezone
from functools import lru_cache

from flyers import aggregators


def agora():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def hoje_br():
    return (datetime.now(timezone.utc) - timedelta(hours=3)).date().isoformat()


def data_ok(v):
    """A data AAAA-MM-DD, se ela existe (2027-02-31 passava), ou None."""
    return v if isinstance(v, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", v) and _data_existe(v) else None


@lru_cache(maxsize=4096)
def _data_existe(v):
    try:
        return bool(datetime.strptime(v, "%Y-%m-%d"))
    except ValueError:
        return False


def _quando(iso):
    """Um instante ISO 8601 (com fuso ou Z) em segundos; None se não for um."""
    try:
        d = datetime.fromisoformat(str(iso or "").replace("Z", "+00:00"))
        return d.timestamp() if d.tzinfo else None
    except ValueError:
        return None


def _mes_br():
    return hoje_br()[:7]
MESES = {"jan": 1, "fev": 2, "mar": 3, "abr": 4, "mai": 5, "jun": 6, "jul": 7, "ago": 8, "set": 9, "out": 10, "nov": 11, "dez": 12}


def data_iso(txt):
    """"29/10/2026", "29/10/26" ou "29/10" (ano de hoje) → "2026-10-29"."""
    m = aggregators.DATA_BR.search(str(txt or ""))
    if not m:
        return None
    ano = m.group(3)
    a = (int(ano) + (2000 if len(ano) == 2 else 0)) if ano else int(hoje_br()[:4])
    try:
        return datetime(a, int(m.group(2)), int(m.group(1))).date().isoformat()
    except ValueError:
        return None


def visto_txt(p, antes=", "):
    """«, visto em 21/12» do preço que não veio na última busca; "" no de agora."""
    return f'{antes}visto em {br_data(p["visto"])[:5]}' if p.get("visto") else ""


def br_data(iso):
    return f"{iso[8:10]}/{iso[5:7]}/{iso[0:4]}"


def _quando_busca(of):
    """«da busca de 12/12/2026»: o dia dos preços da última busca ("" sem ele)."""
    d = str((of or {}).get("gerado_em") or "")[:10]
    return f"da busca de {br_data(d)}" if data_ok(d) else ""
