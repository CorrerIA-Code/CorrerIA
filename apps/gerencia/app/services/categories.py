"""As categorias: as que já vêm no app, a do salário e a que ele aprende com o que a pessoa já lançou."""
import re
import unicodedata

from services.purchase_parts import merge_purchase

DEFAULT_CATEGORIES = [
    ("c-moradia", "Moradia", "despesa", "#62B5FF"),
    ("c-mercado", "Mercado", "despesa", "#4ED3A6"),
    ("c-restaurantes", "Restaurantes", "despesa", "#FFA23E"),
    ("c-transporte", "Transporte", "despesa", "#B99BFF"),
    ("c-contas", "Contas da casa", "despesa", "#F2C14E"),
    ("c-saude", "Saúde", "despesa", "#FF77A9"),
    ("c-educacao", "Educação", "despesa", "#FF8A65"),
    ("c-lazer", "Lazer", "despesa", "#3CCBDA"),
    ("c-assinaturas", "Assinaturas", "despesa", "#FF5A4F"),
    ("c-compras", "Compras", "despesa", "#B5B9C2"),
    ("c-pets", "Pets", "despesa", "#8BD45F"),
    ("c-impostos", "Impostos e taxas", "despesa", "#FFA23E"),
    ("c-outros-gastos", "Outros gastos", "despesa", "#B5B9C2"),
    ("c-investimentos", "Investimentos", "despesa", "#8F9BFF"),
    ("c-salario", "Salário", "receita", "#4ED3A6"),
    ("c-freelance", "Freelance", "receita", "#62B5FF"),
    ("c-rendimentos", "Rendimentos", "receita", "#B99BFF"),
    ("c-vendas", "Vendas", "receita", "#FFA23E"),
    ("c-reembolso", "Reembolso", "receita", "#F2C14E"),
    ("c-outros-receb", "Outros recebimentos", "receita", "#B5B9C2"),
]


def default_categories():
    return [{"id": i, "nome": n, "tipo": t, "cor": c} for i, n, t, c in DEFAULT_CATEGORIES]


# A categoria Salário sempre existe, com esse nome; só a cor muda
SALARY = "c-salario"


def recurring_salary(cats):
    """Põe o Salário de volta (antes do primeiro recebimento) ou o nome e o tipo dele; mexe na lista e a devolve."""
    salt = next((c for c in cats if isinstance(c, dict) and c.get("id") == SALARY), None)
    if salt is None:
        default_value = next(c for c in default_categories() if c["id"] == SALARY)
        k = next((n for n, c in enumerate(cats) if isinstance(c, dict) and c.get("tipo") == "receita"), len(cats))
        cats.insert(k, default_value)
    else:
        salt.update(nome="Salário", tipo="receita")
    return cats


# O que o app aprende com o uso, sem a IA.
_MONTH_DESC_RE = re.compile(r"\b(?:de |do |da )?(?:janeiro|fevereiro|marco|abril|maio|junho|julho|agosto|setembro|outubro|novembro|dezembro)\b")
LEARN_LAST, LEARN_MIN, LEARN_PART = 12, 3, 0.8


def description_key(text):
    """A descrição sem o que muda de um mês para outro: os acentos, o mês, os números (a parcela 3/10, o ano) e a pontuação.
    A mesma conta do description_key da tela."""
    t = "".join(c for c in unicodedata.normalize("NFD", str(text or "")) if unicodedata.category(c) != "Mn").lower().strip()
    return " ".join(re.sub(r"[^a-z ]+", " ", _MONTH_DESC_RE.sub(" ", t)).split())


def _most_common(cats):
    account = {}
    for i, c in enumerate(cats):
        n, _ = account.get(c, (0, 0))
        account[c] = (n + 1, i)
    c = max(account, key=lambda k: account[k])  # a mais usada; no empate, a usada por último
    return c, account[c][0]


def learned_category(data, kind, description):
    """A categoria que a casa costuma dar a um lançamento com esta descrição ("" sem costume): a mais usada nos 12 últimos com a mesma
    chave; sem nenhum, a dos que começam pela mesma palavra (4 letras ou mais), se pelo menos 3 e 80% deles concordam. Os Outros (o
    padrão de quem não escolheu) e os ajustes não ensinam nada. Igual ao learned_category da tela."""
    k = description_key(description)
    if not k:
        return ""
    default_value = "c-outros-receb" if kind == "receita" else "c-outros-gastos"
    cats = {c.get("id") for c in data.get("categorias", []) if c.get("tipo", "despesa") == kind}
    used_items = [(description_key(l.get("descricao")), l.get("categoria")) for l in merge_purchase(data.get("lancamentos", []))
              if l.get("tipo", "despesa") == kind and not l.get("ajuste") and l.get("categoria") in cats and l.get("categoria") != default_value]
    equal = [c for ch, c in used_items if ch == k][-LEARN_LAST:]
    if equal:
        return _most_common(equal)[0]
    p = k.split()[0]
    if len(p) < 4:
        return ""
    similars = [c for ch, c in used_items if ch.split()[:1] == [p]][-LEARN_LAST:]
    if len(similars) >= LEARN_MIN:
        c, n = _most_common(similars)
        if n / len(similars) >= LEARN_PART:
            return c
    return ""
