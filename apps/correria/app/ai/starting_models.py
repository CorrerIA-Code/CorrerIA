"""O modelo com que uma chave nova começa e o da etiqueta Melhor custo-benefício, da tabela starting-models. O padrão é o de quem está sem a lista da empresa: com ela, o
model_list.py escolhe o mais novo da mesma linha."""
import re
from datetime import date

from shared.live_tables import bundled

TABLE = "starting-models"
STARTS = {"claude": "claude-", "gemini": "gemini-", "chatgpt": "gpt-"}
MODEL_ID = re.compile(r"[a-z0-9.\-]{2,80}")
DEFAULT, RECOMMENDED = {}, {}  # mudam no lugar quando a tabela muda: {ia: modelo} e {ia: [(desde, modelo)]}
GEMINI = {}  # o que a lista do Google não diz: {escondidos: [id], etiquetas: {id: frase}, sem_numero: {id: número}}
HIDDEN, NUMBER = re.compile(r"gemini-[a-z0-9.\-]{1,80}\*?"), re.compile(r"\d{1,3}(?:\.\d{1,3})?")


def _is_model(company, value):
    return isinstance(value, str) and value.startswith(STARTS[company]) and MODEL_ID.fullmatch(value) is not None


def check_table(data):
    """Confere a tabela inteira; levanta ValueError."""
    first, recommended = (data.get("padrao"), data.get("indicados")) if isinstance(data, dict) else (None, None)
    if not isinstance(first, dict) or not isinstance(recommended, dict):
        raise ValueError("os modelos de início: a forma")
    for company in STARTS:
        rows = recommended.get(company)
        if not _is_model(company, first.get(company)) or not isinstance(rows, list) or not rows or not all(isinstance(r, dict) and _is_model(company, r.get("modelo")) for r in rows):
            raise ValueError(f"os modelos de início: {company}")
        days = [date.fromisoformat(str(r.get("desde"))) for r in rows]
        if days != sorted(set(days)):
            raise ValueError(f"os modelos de início: os dias de {company}")


    gemini = data.get("gemini")
    hidden, labels, numbers = (gemini.get(k) for k in ("escondidos", "etiquetas", "sem_numero")) if isinstance(gemini, dict) else (None, None, None)
    if not (isinstance(hidden, list) and all(isinstance(x, str) and HIDDEN.fullmatch(x) for x in hidden)
            and isinstance(labels, dict) and all(_is_model("gemini", k) and isinstance(v, str) and 1 <= len(v) <= 40 and v.isprintable() for k, v in labels.items())
            and isinstance(numbers, dict) and all(_is_model("gemini", k) and isinstance(v, str) and NUMBER.fullmatch(v) for k, v in numbers.items())):
        raise ValueError("os modelos de início: gemini")


def use_table(data):
    GEMINI.update(data["gemini"])
    DEFAULT.update({company: data["padrao"][company] for company in STARTS})
    RECOMMENDED.update({company: [(date.fromisoformat(r["desde"]), r["modelo"]) for r in data["indicados"][company]] for company in STARTS})


use_table(bundled(TABLE))


def is_hidden(model):
    """O Gemini que sai do ar ou tem outro no lugar: não aparece no campo Modelo."""
    return any(model.startswith(x[:-1]) if x.endswith("*") else model == x for x in GEMINI["escondidos"])


def recommended(company, day=None):
    """O modelo do melhor custo-benefício neste dia (com o relógio do aparelho atrasado, o primeiro); "" no OpenRouter, que é grátis."""
    rows, day = RECOMMENDED.get(company), day or date.today()
    return next((model for since, model in reversed(rows) if day >= since), rows[0][1]) if rows else ""
