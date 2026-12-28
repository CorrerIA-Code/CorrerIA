"""As peças das linhas do quadro: cortar, juntar, contar e dizer que não há nada."""

import datetime
from services import indicadores
from integrations.casa import _num
from board import catalog


def _nada(texto):
    """A linha que só diz que não há nada (Nenhuma promoção agora, Tudo em dia…). A Prévia do quadro com só essas
    linhas mostra o exemplo (a casa inventada), como o quadro sem nenhuma linha."""
    return {"nome": texto, "valor": "", "nada": True}


def so_nada(pagina):
    """A página que só tem as linhas do _nada (para a Prévia trocar pelo exemplo)."""
    ls = (pagina or {}).get("linhas") or []
    return bool(ls) and not (pagina or {}).get("placar") and all(isinstance(l, dict) and l.get("nada") for l in ls)


def nao_respondeu(nomes):
    """«O GerencIA não respondeu agora»; «CronologIA e GerencIA não responderam agora» (o porques dos indicadores)."""
    return f"O {nomes[0]} não respondeu agora" if len(nomes) == 1 else f"{indicadores.juntar(nomes)} não responderam agora"


def _cortou(v, atrasadas=False):
    """O app diz que tem mais linhas do que mandou (um de antes manda só as 8 primeiras). As notas por lançar e as
    novidades do InventarIA não contam: vão no outros. atrasadas: só se pode haver uma atrasada entre as que não vieram; elas
    vêm na frente, então a última que veio é uma."""
    ls = [l for l in v.get("linhas") or [] if isinstance(l, dict) and not (v.get("outros") and l.get("tipo") in ("nota", "novidade", "recall"))]
    falta = (v.get("total") or 0) - (v.get("outros") or 0) - len(ls)
    return falta > 0 and (not atrasadas or bool(ls) and ls[-1].get("tom") == "atrasado")


def _com_mais(linhas):
    """Até MAX_SENSORES linhas; com mais, a última diz quantas ficaram de fora."""
    falta = len(linhas) - catalog.MAX_SENSORES
    return [*linhas[:catalog.MAX_SENSORES - 1], {"nome": f"E mais {falta + 1}", "valor": ""}] if falta > 0 else linhas


def _reais(v):
    n = _num(v)
    if n is None:
        return ""
    inteiro, _, cent = f"{abs(n):,.2f}".partition(".")
    return ("-" if n < 0 else "") + "R$ " + inteiro.replace(",", ".") + "," + cent


def _dia_curto(ymd, hoje=None):
    try:
        d = datetime.date.fromisoformat(str(ymd)[:10])
    except ValueError:
        return ""
    hoje = hoje or datetime.date.today()
    k = (d - hoje).days
    return "hoje" if k == 0 else "amanhã" if k == 1 else f"{catalog.DIAS_CURTOS[d.weekday()].lower()} {d:%d/%m}" if 0 < k < 7 else f"{d:%d/%m}"


def _sem_estes(nomes):
    """A linha de quem não respondeu nos quadros dos números da casa (indicadores.mudos), ou nenhuma."""
    return [_nada(nao_respondeu(nomes))] if nomes else []


# ---------- Os quadros dos números de cada app (o
# indicadores, a mesma leitura guardada dos Gráficos da casa, em apps["correria:casa"]) e os de duas ferramentas novas
def _casa_apps(t):
    return [a for a in (t or {}).get("apps") or [] if isinstance(a, dict)] if isinstance(t, dict) else None


# ---------- Os quatro novos (os textos das ferramentas como cada app devolve; o bom com o tom «hoje», o verde do
# desenho estado, e o ruim com «atrasado»)
_BRL = r"R\$ ?[\d.]+,\d{2}"


def _brl_n(s):
    """«R$ 1.234,56» → 1234.56."""
    try:
        return float(str(s).replace("R$", "").replace(" ", "").replace(".", "").replace(",", "."))
    except ValueError:
        return None


def _num_int(n):
    return f"{int(n):,}".replace(",", ".")
