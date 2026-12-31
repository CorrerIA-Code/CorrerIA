"""Os números que cada casa escolhe nas Configurações (quantos guardar, por quanto tempo, quanto antes avisar): o de início, a faixa que o
campo aceita e, onde vale, o Sem limite, guardado como 0. A tela, a gravação e a IA usam a mesma tabela.

A tabela de cada app: {a chave nos ajustes: Number(início, menor, maior, o que é, unidade, sem_limite)}."""
from typing import NamedTuple


class Number(NamedTuple):
    start: int
    low: int
    high: int
    label: str
    unit: tuple = ("", "")  # («dia», «dias»)
    unlimited: str = ""     # o nome do 0 (Sem limite, Todos, Sempre); vazio: sempre há um limite


def valid(spec, value):
    """O número como fica guardado, ou None quando não vale."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value != value or value != int(value):
        return None
    value = int(value)
    return value if spec.low <= value <= spec.high or (value == 0 and spec.unlimited) else None


def get(table, settings, key):
    """O número em uso: o escolhido ou, sem um que valha, o de início. 0 é sem limite."""
    value = valid(table[key], (settings or {}).get(key))
    return table[key].start if value is None else value


def clean(table, settings):
    """Os ajustes com cada número como vale."""
    for key in table:
        settings[key] = get(table, settings, key)


def _with_unit(spec, value):
    unit = spec.unit[value != 1]
    return f"R$ {value}" if unit == "R$" else f"{value}%" if unit == "%" else f"{value} {unit}".strip()


def text(spec, value):
    """«30 dias», «1 dia», «70%», «R$ 20», «Sem limite»."""
    return spec.unlimited if value == 0 and spec.unlimited else _with_unit(spec, value)


def range_text(spec):
    low = f"R$ {spec.low}" if spec.unit[1] == "R$" else spec.low
    return f"De {low} a {_with_unit(spec, spec.high)}" + (f", ou 0 para «{spec.unlimited}»" if spec.unlimited else "") + "."


def change(table, settings, key, value):
    """A mudança pedida à IA. Devolve a frase da resposta; fora da faixa, um ValueError que diz qual é."""
    if key not in table:
        raise ValueError("Escolha um destes: " + ", ".join(table) + ".")
    spec, new = table[key], valid(table[key], value)
    if new is None:
        raise ValueError(range_text(spec))
    settings[key] = new
    return f"{spec.label}: {text(spec, new)}."


def describe(table, settings):
    """[{qual, o_que_e, valor, aceita}] para a IA."""
    return [{"qual": key, "o_que_e": spec.label, "valor": text(spec, get(table, settings, key)), "aceita": range_text(spec)} for key, spec in table.items()]


def tool_fields(table):
    """Os campos da ferramenta que muda as opções."""
    return {key: {"type": "integer", "description": f"{spec.label}. {range_text(spec)}"} for key, spec in table.items()}


def changes(table, args):
    """O que o pedido muda: [(chave, valor, frase)]; fora da faixa, um ValueError."""
    out = []
    for key, spec in table.items():
        if args.get(key) is not None:
            if valid(spec, args[key]) is None:
                raise ValueError(f"{key}: {range_text(spec).lower()}")
            out.append((key, args[key], f"{spec.label}: {text(spec, args[key])}"))
    return out
