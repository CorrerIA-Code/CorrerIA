"""As peças das linhas do quadro: cortar, juntar, contar e dizer que não há nada."""

import datetime
from services import indicators
from integrations.house_assist import _num
from board import catalog


def _nothing(text):
    """A linha que só diz que não há nada (Nenhuma promoção agora, Tudo em dia…). A Prévia do quadro com só essas
    linhas mostra o exemplo (a casa inventada), como o quadro sem nenhuma linha."""
    return {"nome": text, "valor": "", "nada": True}


def only_nothing(page):
    """A página que só tem as linhas do _nothing (para a Prévia trocar pelo exemplo)."""
    ls = (page or {}).get("linhas") or []
    return bool(ls) and not (page or {}).get("placar") and all(isinstance(l, dict) and l.get("nada") for l in ls)


def did_not_answer(names):
    """«O GerencIA não respondeu agora»; «CronologIA e GerencIA não responderam agora» (o porques dos indicadores)."""
    return f"O {names[0]} não respondeu agora" if len(names) == 1 else f"{indicators.do_merge(names)} não responderam agora"


def _did_cut(v, late=False):
    """O app diz que tem mais linhas do que mandou. As notas por lançar e as novidades do InventarIA não contam: vão no outros. atrasadas:
    só se pode haver uma atrasada entre as que não vieram; elas vêm na frente, então a última que veio é uma."""
    ls = [l for l in v.get("linhas") or [] if isinstance(l, dict) and not (v.get("outros") and l.get("tipo") in ("nota", "novidade", "recall"))]
    missing = (v.get("total") or 0) - (v.get("outros") or 0) - len(ls)
    return missing > 0 and (not late or bool(ls) and ls[-1].get("tom") == "atrasado")


def _with_more(rows):
    """Até MAX_SENSORS linhas; com mais, a última diz quantas ficaram de fora."""
    missing = len(rows) - catalog.MAX_SENSORS
    return [*rows[:catalog.MAX_SENSORS - 1], {"nome": f"E mais {missing + 1}", "valor": ""}] if missing > 0 else rows


def _brl(v):
    n = _num(v)
    if n is None:
        return ""
    integer, _, cent = f"{abs(n):,.2f}".partition(".")
    return ("-" if n < 0 else "") + "R$ " + integer.replace(",", ".") + "," + cent


def _short_day(ymd, today=None):
    try:
        d = datetime.date.fromisoformat(str(ymd)[:10])
    except ValueError:
        return ""
    today = today or datetime.date.today()
    k = (d - today).days
    return "hoje" if k == 0 else "amanhã" if k == 1 else f"{catalog.SHORT_DAYS[d.weekday()].lower()} {d:%d/%m}" if 0 < k < 7 else f"{d:%d/%m}"


def _without_these(names):
    """A linha de quem não respondeu nos quadros dos números da casa (indicadores.mudos), ou nenhuma."""
    return [_nothing(did_not_answer(names))] if names else []


# ---------- Os quadros dos números de cada app (o
# indicadores, a mesma leitura guardada dos Gráficos da casa, em apps["correria:casa"]) e os de duas ferramentas novas
def _home_apps(t):
    return [a for a in (t or {}).get("apps") or [] if isinstance(a, dict)] if isinstance(t, dict) else None


# ---------- Os quatro novos (os textos das ferramentas como cada app devolve; o bom com o tom «hoje», o verde do
# desenho estado, e o ruim com «atrasado»)
BRL = r"R\$ ?[\d.]+,\d{2}"


def _brl_n(s):
    """«R$ 1.234,56» → 1234.56."""
    try:
        return float(str(s).replace("R$", "").replace(" ", "").replace(".", "").replace(",", "."))
    except ValueError:
        return None


def _num_int(n):
    return f"{int(n):,}".replace(",", ".")
