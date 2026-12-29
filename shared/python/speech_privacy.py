"""Para onde vai o áudio de cada fala para texto de fora: a frase que a tela mostra embaixo da escolha, da tabela speech-privacy. O CorrerIA baixa a tabela e põe a
frase no central.json; os outros módulos mostram a que veio nele ou, com um CorrerIA antigo, a que veio com o módulo."""
import json
import os

TABLE, TITLE = "speech-privacy", "Para onde vai o áudio do Falar"
COMPANIES = ("gemini", "chatgpt")


def is_notice(value):
    return isinstance(value, str) and 10 <= len(value) <= 240 and value.isprintable() and "<" not in value


def check_table(data):
    """Confere a tabela ({"gemini": a frase, "chatgpt": a frase}); levanta ValueError."""
    if not isinstance(data, dict) or not all(is_notice(data.get(company)) for company in COMPANIES):
        raise ValueError("a frase do áudio")


def notice(ia, said=None):
    """A frase da ia (correria.gemini, correria.chatgpt): a que o CorrerIA mandou ou a que veio com o módulo."""
    if is_notice(said):
        return said
    with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tables", f"{TABLE}.json"), encoding="utf-8") as f:
        return json.load(f)["data"].get(str(ia).removeprefix("correria."), "")
