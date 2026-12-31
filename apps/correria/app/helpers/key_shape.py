"""O jeito das chaves de cada serviço. Quem decide se uma chave vale é o Salvar e testar: a empresa pode mudar o começo ou o tamanho delas. A que não tem o jeito de
sempre só ganha uma dica na frase, quando o teste não aceita. A que é claramente de outro serviço não sai daqui."""
import contextlib
import re

ANY_KEY = re.compile(r"^[!-~]{8,1000}$")  # uma palavra só, sem espaço nem acento
OWNERS = (("sk-ant-", "Claude"), ("sk-or-", "OpenRouter"), ("tvly-", "Tavily"), ("sk_live_", "Crawl4AI"), ("pv1_", "PacoteVício"), ("AIza", "Google"))
GOOGLE = ("Google", "Gemini", "YouTube")


def owner(key):
    """De que serviço é esta chave, pelo começo; "" quando não dá para saber."""
    return next((name for start, name in OWNERS if key.startswith(start)), "")


def check(key, service):
    """ValueError quando não é uma chave, ou quando é a de outro serviço."""
    if not ANY_KEY.match(key):
        raise ValueError("Cole a chave inteira, sem espaço no meio.")
    whose = owner(key)
    if whose and whose != service and not (whose == "Google" and service in GOOGLE):
        raise ValueError(f"Essa chave é do {whose}. Cole a do {service}.")


@contextlib.contextmanager
def tested(key, service, looks, start):
    """Em volta do teste: o erro dele ganha a dica quando a chave não tem o jeito de sempre."""
    check(key, service)
    try:
        yield
    except ValueError as e:
        if looks.match(key):
            raise
        raise ValueError(f"{e} A chave também parece diferente das que o {service} costuma dar, que começam com {start}: confira se você copiou inteira.") from None
