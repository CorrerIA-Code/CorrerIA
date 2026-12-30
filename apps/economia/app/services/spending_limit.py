"""O Limite por mês da categoria do mercado, que o GerencIA responde: as categorias com limite, só com o nome, o gasto do mês e o limite; a
que vale é a escolhida nas Opções ou, sem escolha, a que tem nome de mercado; e a frase do Roteiro pelo CorrerIA."""
import re
import unicodedata

MORE = 60
# sem escolha, a primeira que casar, nesta ordem: Mercado, Compras do mês, Feira, Alimentação
GROCERY_ONES = tuple(re.compile(p) for p in (r"\b(?:super|hiper)?mercados?\b", r"\bcompras? (?:do mes|da casa)\b", r"\bfeira\b", r"\balimentacao\b"))


def _plain(name):
    s = unicodedata.normalize("NFD", str(name or "").lower())
    return " ".join("".join(c for c in s if unicodedata.category(c) != "Mn").split())


def _num(v):
    return round(float(v), 2) if isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v <= 1e10 else None


def clean(response):
    """[{"nome", "gasto", "limite"}] do que o GerencIA respondeu; o que veio torto fica de fora."""
    out = []
    for x in (response.get("limites") if isinstance(response, dict) and isinstance(response.get("limites"), list) else [])[:MORE]:
        if not isinstance(x, dict):
            continue
        name, expense, lim = " ".join(str(x.get("nome") or "").split())[:60], _num(x.get("gasto")), _num(x.get("limite"))
        if name and expense is not None and lim:
            out.append({"nome": name, "gasto": expense, "limite": lim})
    return sorted(out, key=lambda x: _plain(x["nome"]))


def chooses(limits, name=""):
    """A categoria escolhida (pelo nome); sem escolha, ou com a escolhida fora da lista, a que tem nome de mercado; None se nenhuma."""
    for x in limits:
        if name and _plain(x["nome"]) == _plain(name):
            return x
    return next((x for p in GROCERY_ONES for x in limits if p.search(_plain(x["nome"]))), None)


def text(lim, until, brl):
    """A linha do Roteiro das ferramentas: quanto sobra (ou passou) do limite, até o dia em que o mês fecha."""
    leftover = round(lim["limite"] - lim["gasto"], 2)
    end = f'até {until[8:10]}/{until[5:7]}'
    return (f'Limite por mês no GerencIA ({lim["nome"]}): {brl(lim["gasto"])} de {brl(lim["limite"])}; '
            + (f"sobram {brl(leftover)} {end}." if leftover > 0 else f"já passou {brl(-leftover)}, e o mês vai {end}." if leftover < 0 else f"acabou, e o mês vai {end}."))
