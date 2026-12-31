"""As chaves dos serviços grátis de fora (Configurações › Integrações), cada uma num campo do config.json (600). Um serviço novo entra em SERVICES."""
from helpers.key_shape import ANY_KEY
from integrations import crawl4ai, safe_browsing, tavily

# o id na tela -> (o campo no config.json, quem testa: devolve a chave ou ValueError com o que fazer)
SERVICES = {"safe_browsing": ("safe_browsing_key", safe_browsing.test_key),
            "tavily": ("tavily_key", tavily.test_key),
            "crawl4ai": ("crawl4ai_key", crawl4ai.test_key)}
FIELDS = tuple(field for field, _ in SERVICES.values())


def saved(config):
    """As chaves guardadas, só as de formato certo."""
    return {field: value if ANY_KEY.match(value) else "" for field, _ in SERVICES.values() for value in [str(config.get(field) or "")]}


def changes(body):
    """O que um pedido muda; ValueError numa chave cortada."""
    out = {}
    for field, _ in SERVICES.values():
        if field in body:
            value = str(body.get(field) or "")
            if value and not ANY_KEY.match(value):
                raise ValueError("Cole a chave inteira, sem espaço no meio.")
            out[field] = value
    return out


def tested(body):
    """A mudança para o salvar_config, com a chave já conferida no serviço."""
    if body.get("service") not in SERVICES:
        raise ValueError("Serviço desconhecido.")
    field, test = SERVICES[body["service"]]
    key = "".join(str(body.get("key") or "").split())
    return {field: test(key) if key else ""}


def card(config, stopped=()):
    """Para os cartões: só o fim de cada chave. stopped: os serviços que saíram do ar."""
    return {name: {"key": ("••••" + config[field][-4:]) if config[field] else "", **({"stopped": True} if name in stopped and config[field] else {})} for name, (field, _) in SERVICES.items()}
