"""O teste grátis que está acabando. O teste é um gasto fixo que ainda não cobrou nada: a primeira vez dele é o dia em que acaba. O fixo
guarda o `gratis`: {"link": a página para cancelar, ou ""}. O Cancelei apaga o fixo; o Vou ficar só tira o `gratis`. De alguns dias antes
(teste_dias, nas Opções) até uma semana depois, o Agora (e o celular, com o aviso das contas ligado) pergunta o que fazer; passada a semana, é um fixo como os outros.
As contas do free_ends e do free_open da tela."""
from datetime import date

from services import calc
from services import rate_opportunities
from services.number_options import NUMBERS
from shared import house_numbers

STAYS = 7  # quantos dias depois de acabar ainda pergunta


def link(v):
    """O endereço da página para cancelar, com o https:// quando falta; vazio se não é um."""
    s = str(v or "").strip()
    return rate_opportunities.clean_url("https://" + s if "://" not in s and "." in s.split("/")[0] else s)


def runs_out(r):
    """O dia em que o teste acaba (a primeira cobrança), ou None sem um começo que dê para ler."""
    try:
        return date.fromisoformat(str(calc.recurring_date_ym(r, r["inicio"]))[:10])
    except (KeyError, TypeError, ValueError):
        return None


def open_items(d, today, days=None):
    """[{id, nome, valor, cada, dia, faltam, link}] dos testes que acabam em até `days` dias (o das Opções) ou acabaram há pouco, por dia."""
    days = house_numbers.get(NUMBERS, d.get("ajustes"), "teste_dias") if days is None else days
    out = []
    for r in d.get("recorrencias") or []:
        if not isinstance(r, dict) or not isinstance(r.get("gratis"), dict) or r.get("tipo") == "receita" or r.get("fim"):
            continue
        day = runs_out(r)
        if day and -STAYS <= (day - today).days <= days:
            out.append({"id": r.get("id"), "nome": str(r.get("descricao") or "Assinatura"), "valor": calc.num(r.get("valor")), "cada": calc.every_months(calc.months_recurring(r)),
                        "dia": day, "faltam": (day - today).days, "link": link(r["gratis"].get("link"))})
    return sorted(out, key=lambda x: (x["dia"], x["nome"]))


def when(n):
    """acabou, acaba hoje, acaba amanhã ou acaba em 3 dias"""
    return "acabou" if n < 0 else "acaba hoje" if n == 0 else "acaba amanhã" if n == 1 else f"acaba em {n} dias"
