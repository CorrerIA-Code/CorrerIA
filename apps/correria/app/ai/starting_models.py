"""O modelo com que uma chave nova começa e o da etiqueta Melhor custo-benefício, da tabela starting-models. O padrão é o de quem está sem a lista da empresa: com ela, o
model_list.py escolhe o mais novo da mesma linha."""
import json
import os
import re
from datetime import date

TABLE = "starting-models"
STARTS = {"claude": "claude-", "gemini": "gemini-", "chatgpt": "gpt-"}
MODEL_ID = re.compile(r"[a-z0-9.\-]{2,80}")
DEFAULT, RECOMMENDED = {}, {}  # mudam no lugar quando a tabela muda: {ia: modelo} e {ia: [(desde, modelo)]}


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


def use_table(data):
    DEFAULT.update({company: data["padrao"][company] for company in STARTS})
    RECOMMENDED.update({company: [(date.fromisoformat(r["desde"]), r["modelo"]) for r in data["indicados"][company]] for company in STARTS})


def _bundled():
    with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tables", f"{TABLE}.json"), encoding="utf-8") as f:
        return json.load(f)["data"]


use_table(_bundled())


def recommended(company, day=None):
    """O modelo do melhor custo-benefício neste dia (com o relógio do aparelho atrasado, o primeiro); "" no OpenRouter, que é grátis."""
    rows, day = RECOMMENDED.get(company), day or date.today()
    return next((model for since, model in reversed(rows) if day >= since), rows[0][1]) if rows else ""
