"""O teste grátis acaba amanhã.

O teste é um gasto fixo que ainda não cobrou nada: a primeira vez dele é o dia em que o teste acaba. O fixo guarda o `gratis`: {"link": a página para
cancelar, ou ""}. O Cancelei apaga o fixo; o Vou ficar só tira o `gratis`. De 3 dias antes até uma semana depois, o Agora (e o celular, com o aviso
das contas ligado) pergunta o que fazer; passada a semana, é um fixo como os outros. As contas do acabaGratis e do gratisAbertos do home.js. Só
biblioteca padrão do Python."""
from datetime import date

from services import calc
from services import oportunidades

DIAS, FICA = 3, 7  # quantos dias antes começa a avisar; quantos dias depois de acabar ainda pergunta


def link(v):
    """O endereço da página para cancelar, com o https:// quando falta; vazio se não é um."""
    s = str(v or "").strip()
    return oportunidades.limpar_url("https://" + s if "://" not in s and "." in s.split("/")[0] else s)


def acaba(r):
    """O dia em que o teste acaba (a primeira cobrança), ou None sem um começo que dê para ler."""
    try:
        return date.fromisoformat(str(calc.data_fixo_ym(r, r["inicio"]))[:10])
    except (KeyError, TypeError, ValueError):
        return None


def abertos(d, hoje, dias=DIAS):
    """[{id, nome, valor, cada, dia, faltam, link}] dos testes que acabam em até `dias` dias (ou acabaram há pouco), por dia."""
    out = []
    for r in d.get("recorrencias") or []:
        if not isinstance(r, dict) or not isinstance(r.get("gratis"), dict) or r.get("tipo") == "receita" or r.get("fim"):
            continue
        dia = acaba(r)
        if dia and -FICA <= (dia - hoje).days <= dias:
            out.append({"id": r.get("id"), "nome": str(r.get("descricao") or "Assinatura"), "valor": calc.num(r.get("valor")), "cada": calc.cada_meses(calc.meses_fixo(r)),
                        "dia": dia, "faltam": (dia - hoje).days, "link": link(r["gratis"].get("link"))})
    return sorted(out, key=lambda x: (x["dia"], x["nome"]))


def quando(n):
    """acabou, acaba hoje, acaba amanhã ou acaba em 3 dias"""
    return "acabou" if n < 0 else "acaba hoje" if n == 0 else "acaba amanhã" if n == 1 else f"acaba em {n} dias"
