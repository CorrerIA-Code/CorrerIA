"""O Limite por mês da categoria do mercado, que o GerencIA 1.216.0 responde.

limpa(resposta): as categorias com limite, só o nome, o gasto do mês e o limite; escolhe(limites, nome): a que a pessoa escolheu nas Opções ou, sem
escolha, a que tem nome de mercado; texto(lim, ate): a frase do Roteiro pelo CorrerIA."""
import re
import unicodedata

MAIS = 60
# sem escolha, a primeira que casar, nesta ordem: Mercado, Compras do mês, Feira, Alimentação
DE_MERCADO = tuple(re.compile(p) for p in (r"\b(?:super|hiper)?mercados?\b", r"\bcompras? (?:do mes|da casa)\b", r"\bfeira\b", r"\balimentacao\b"))


def _simples(nome):
    s = unicodedata.normalize("NFD", str(nome or "").lower())
    return " ".join("".join(c for c in s if unicodedata.category(c) != "Mn").split())


def _num(v):
    return round(float(v), 2) if isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v <= 1e10 else None


def limpa(resposta):
    """[{"nome", "gasto", "limite"}] do que o GerencIA respondeu; o que veio torto fica de fora."""
    out = []
    for x in (resposta.get("limites") if isinstance(resposta, dict) and isinstance(resposta.get("limites"), list) else [])[:MAIS]:
        if not isinstance(x, dict):
            continue
        nome, gasto, lim = " ".join(str(x.get("nome") or "").split())[:60], _num(x.get("gasto")), _num(x.get("limite"))
        if nome and gasto is not None and lim:
            out.append({"nome": nome, "gasto": gasto, "limite": lim})
    return sorted(out, key=lambda x: _simples(x["nome"]))


def escolhe(limites, nome=""):
    """A categoria escolhida (pelo nome); sem escolha, ou com a escolhida fora da lista, a que tem nome de mercado; None se nenhuma."""
    for x in limites:
        if nome and _simples(x["nome"]) == _simples(nome):
            return x
    return next((x for p in DE_MERCADO for x in limites if p.search(_simples(x["nome"]))), None)


def texto(lim, ate, reais):
    """A linha do Roteiro das ferramentas: quanto sobra (ou passou) do limite, até o dia em que o mês fecha."""
    sobra = round(lim["limite"] - lim["gasto"], 2)
    fim = f'até {ate[8:10]}/{ate[5:7]}'
    return (f'Limite por mês no GerencIA ({lim["nome"]}): {reais(lim["gasto"])} de {reais(lim["limite"])}; '
            + (f"sobram {reais(sobra)} {fim}." if sobra > 0 else f"já passou {reais(-sobra)}, e o mês vai {fim}." if sobra < 0 else f"acabou, e o mês vai {fim}."))
