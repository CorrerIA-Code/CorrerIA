"""Datas e durações: escrever, comparar e contar dias."""
import re
from datetime import date, datetime, timedelta

from data import clean
from services import news
import settings


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def com_menos_de_um_dia(quando) -> bool:
    """A data (como o now_iso grava) é de menos de 24 horas atrás. Sem ela, ou sem o fuso, não."""
    try:
        return datetime.fromisoformat(now_iso()) - datetime.fromisoformat(quando) < timedelta(days=1)
    except (TypeError, ValueError):
        return False


def history_order(name: str):
    """A ordem das versões: a data e a hora do nome e, no mesmo segundo, o número (sem número, a primeira)."""
    m = settings.HISTORY_NAME.fullmatch(name)
    return m.group(1), int(m.group(2) or 1)


def stamp() -> str:
    return datetime.now().strftime("%Y-%m-%d-%H%M")


def dur_text(dias) -> str:
    """7 → "1 semana"; fora dos atalhos, "45 dias" ou, numa conta redonda (a duração escolhida à mão), "2 anos", "4 meses", "3 semanas". A mesma
    regra do durText do constants.js."""
    n = clean.clean_dur(dias)
    if not n or dict(settings.DURACOES).get(n):
        return dict(settings.DURACOES).get(n) or ""
    for tam, um, varios in ((365, "ano", "anos"), (30, "mês", "meses"), (7, "semana", "semanas")):
        if n % tam == 0:
            return f"{n // tam} {um if n // tam == 1 else varios}"
    return f"{n} dias" if n > 1 else "1 dia"


def dur_until(it) -> str:
    """Até quando um consumível dura (AAAA-MM-DD): a duração estimada contada do dia em que foi informada (durAt;
    num de antes, o do cadastro). Sem duração ou sem data, vazio."""
    n = clean.clean_dur((it or {}).get("dur"))
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", str((it or {}).get("durAt") or (it or {}).get("createdAt") or ""))
    if not n or not m:
        return ""
    try:
        return (date(int(m[1]), int(m[2]), int(m[3])) + timedelta(days=n)).isoformat()
    except (ValueError, OverflowError):
        return ""


def validade_de(it) -> str:
    """a validade de um consumível (AAAA-MM-DD); sem ela, ou com uma estragada num arquivo importado, vazio."""
    return clean.anexo_dia((it or {}).get("validade"))


def fim_de(it) -> str:
    """O dia em que um consumível pede outro: o Dura até ou a validade, o que vem antes. É a data do Vencimento da
    tela (o fimData do constants.js), do Agora, dos Gráficos e do sensor."""
    return min((x for x in (dur_until(it), validade_de(it)) if x), default="")


def pela_validade(it) -> bool:
    """A data do fim_de é a da validade (no mesmo dia, vale o Dura até)."""
    return bool(validade_de(it)) and fim_de(it) != dur_until(it)


def fim_txt(it) -> str:
    """A data do fim_de como o Relatório da tela escreve (o fimRel do report.js): «até 05/01», «acabou em 20/12», «vence em
    05/01/2028», «venceu em 20/12»; o ano só quando não é este. Sem data, vazio."""
    f, hoje = fim_de(it), news.news_today().isoformat()
    if not f:
        return ""
    como = ("venceu em" if f < hoje else "vence em") if pela_validade(it) else "acabou em" if f < hoje else "até"
    return f"{como} {dia_br(f)[:5 if f[:4] == hoje[:4] else 10]}"


def dur_desde(dias, ate) -> str:
    """O contrário do dur_until: de que dia (AAAA-MM-DD) contar para a duração acabar em ate. "" sem duração ou com uma
    data errada."""
    n = clean.clean_dur(dias)
    if not n or not isinstance(ate, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", ate):
        return ""
    try:
        return (date.fromisoformat(ate) - timedelta(days=n)).isoformat()
    except (ValueError, OverflowError):
        return ""


def dia_br(iso) -> str:
    """2027-11-21 → 21/11/2027."""
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", str(iso or ""))
    return f"{m[3]}/{m[2]}/{m[1]}" if m else ""
