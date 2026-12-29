"""O que falta na conta da pessoa na Anthropic ou na OpenAI: o crédito que acabou e o limite de gasto. Esperar não resolve, e a frase diz onde mexer."""
from shared import ai_errors

_WHERE = {"claude": ("do Claude", "platform.claude.com"), "chatgpt": ("do ChatGPT", "platform.openai.com")}


def account(company, status, message, *codes):
    """A frase, quando a recusa é da conta; vazio no resto. codes: o error.code e o error.type."""
    why = ai_errors.kind(message, *codes) if status in (400, 402, 403, 429) else ""
    name, site = _WHERE[company]
    return {ai_errors.CREDIT: f"Acabou o crédito da chave {name}: ponha mais em {site}, em Billing.",
            ai_errors.SPEND: f"O limite de gasto da chave {name} acabou: mude em {site}, em Limits."}.get(why, "")


def refused(who, message):
    """A recusa que não tem uma frase nossa, com a resposta da própria empresa."""
    return f"{who} não aceitou o pedido.{ai_errors.reply(message, 'dele' if who.startswith('O ') else 'dela')}"
