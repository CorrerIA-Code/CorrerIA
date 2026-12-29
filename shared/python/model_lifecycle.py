"""O dia em que cada modelo de IA sai do ar e o que entra no lugar, da tabela que o robô do GitHub lê todo dia das páginas oficiais (shared/tables/ai-models.json).

Os modelos que ninguém escolhe na tela (passar a fala para texto e comparar palavras pelo sentido) também saem daqui: no dia em que um deles sai, ou quando a empresa
responde que ele não existe mais, entra o primeiro substituto que serve no mesmo uso."""
import datetime
import re

TABLE, TITLE = "ai-models", "Fim dos modelos de IA"
USES = {"gemini": ("fala", "sentido"), "chatgpt": ("fala",)}
# o que serve em cada uso: a fala e o sentido não aceitam qualquer substituto, e o que é ao vivo tem outro jeito de pedir
FITS = {"fala": re.compile(r"transcribe"), "sentido": re.compile(r"embedding")}
UNFIT = re.compile(r"(?:^|-)(?:live|realtime|preview|exp)(?:-|$)")
MODEL_ID = re.compile(r"[a-z][a-z0-9.-]{1,69}")
DATED = re.compile(r"-(?:\d{8}|\d{4}-\d{2}-\d{2})$")
MAX_ROWS = 2000
_now = {"data": {"usos": {}, "saem": {}, "medidas": {}}}
_gone = set()  # os que a empresa já respondeu que não existem mais


def _is_id(value):
    return isinstance(value, str) and MODEL_ID.fullmatch(value) is not None


def _is_day(value):
    try:
        return isinstance(value, str) and datetime.date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def check_table(data):
    """Confere a tabela inteira; levanta ValueError no primeiro erro."""
    parts = [data.get(k) for k in ("empresas", "usos", "medidas", "saem")] if isinstance(data, dict) else [None]
    if not all(isinstance(p, dict) for p in parts) or len(parts[3]) > MAX_ROWS:
        raise ValueError("os modelos de IA: a forma")
    companies, uses, measures, leaving = parts
    for company in ("claude", "gemini", "chatgpt"):
        row = companies.get(company)
        if not isinstance(row, dict) or not _is_day(row.get("lido")) or not isinstance(row.get("fonte"), str) or not row["fonte"].startswith("https://"):
            raise ValueError(f"os modelos de IA: a página de {company}")
    for company, names in USES.items():
        for use in names:
            model = (uses.get(company) or {}).get(use) if isinstance(uses.get(company), dict) else None
            if not _is_id(model) or not FITS[use].search(model):
                raise ValueError(f"os modelos de IA: {use} do {company}")
    for model, row in measures.items():
        numbers = [row.get(k) for k in ("aceita", "recusa", "margem")] if isinstance(row, dict) else [None]
        if not _is_id(model) or not all(type(n) in (int, float) and 0 < n < 1 for n in numbers) or not numbers[1] < numbers[0]:
            raise ValueError(f"os modelos de IA: as medidas de {model}")
    for model, row in leaving.items():
        if not _is_id(model) or not isinstance(row, dict) or not _is_day(row.get("dia")) or not isinstance(row.get("trocas"), list) or len(row["trocas"]) > 10 or not all(map(_is_id, row["trocas"])):
            raise ValueError(f"os modelos de IA: {model}")


def use_table(data):
    _now["data"] = data


def leaves(model):
    """{dia, trocas} do modelo que tem dia para sair; None sem dia marcado. No Claude, com ou sem a data no fim do nome é o mesmo; nos outros, o nome sem data passa para a
    versão seguinte quando uma versão com data sai, e só vale o nome inteiro."""
    rows, base = _now["data"]["saem"], DATED.sub("", str(model))
    return rows.get(model) or (next((row for name, row in rows.items() if DATED.sub("", name) == base), None) if base.startswith("claude-") else None)


def model_for(company, use, day=None):
    """O modelo deste uso hoje: o da tabela ou, se ele já saiu, o primeiro substituto que serve. Sem um que sirva, fica o próprio, e o erro aparece."""
    day, model, seen = day or datetime.date.today().isoformat(), _now["data"]["usos"][company][use], set()
    while model in _gone or (leaves(model) or {"dia": "9999"})["dia"] <= day:
        seen.add(model)
        following = next((i for i in (leaves(model) or {}).get("trocas", ()) if i not in seen and FITS[use].search(i) and not UNFIT.search(i)), None)
        if not following:
            return model
        model = following
    return model


def is_gone(company, use, model):
    """A empresa respondeu que o modelo não existe mais: daqui em diante vale o substituto. Devolve se há um."""
    _gone.add(model)
    return model_for(company, use) != model


def measures(model):
    """{aceita, recusa, margem}: as medidas do sentido deste modelo; None sem elas."""
    return _now["data"]["medidas"].get(model)


def row_for_screen(table):
    """A linha do cartão Tabelas."""
    return {"nome": TITLE, "conferida": min(c["lido"] for c in table["data"]["empresas"].values()), "fonte": table["source"]}
