"""Quanto a casa já usou do Google e do TomTom neste mês, por tipo de pedido, e onde o EconomIA para: o limite da tabela (shared/google_limits.py) ou o que a pessoa pôs no
cartão de cada um. O Google conta por SKU, e quem decide o SKU são os campos do pedido: com o site da loja (websiteUri), o grátis é de 1.000 por mês; sem ele, de
5.000. A distância até as lojas conta uma por loja."""
from integrations import keys, quotas
from services import official_tables
import settings
from shared import google_limits

# o tipo: (os serviços da tabela, o contador do cotas_api.json, o nome na tela, o que diz quando para)
KINDS = {
    "lojas": (("lojas_perto", "lojas_texto"), "google_lojas", "Procurar lojas", "As buscas de lojas no Google chegaram ao limite do mês. O mapa continua, e o Google volta no dia 1º."),
    "lugares": (("lugares",), "google_lugar", "Achar endereços", "As consultas de endereço no Google chegaram ao limite do mês. Voltam no dia 1º."),
    "rotas": (("rotas",), "google_transito", "Caminho de carro", "Os caminhos de carro do Google chegaram ao limite do mês. Voltam no dia 1º."),
    "distancias": (("distancias",), "google_distancias", "Distância até as lojas", "As distâncias do Google chegaram ao limite do mês. As novas ficam em linha reta até o dia 1º.")}
TOMTOM_FULL = "As consultas do TomTom chegaram ao limite do mês. Voltam no dia 1º."
TOMTOM = {"tomtom_rotas": (("tomtom_rotas",), "tomtom_rota", "Caminho de carro", TOMTOM_FULL), "tomtom_lugares": (("tomtom_lugares",), "tomtom_lugar", "Achar endereços", TOMTOM_FULL)}
ALL = {**KINDS, **TOMTOM}
OWN = {"google_limites": KINDS, "tomtom_limites": TOMTOM}  # no segredos.json: {tipo: o limite da pessoa}


class LimitReached(settings.SearchError):
    """O limite do mês deste tipo de pedido acabou: nada foi pedido."""


def _table():
    return official_tables.TABLES.data(google_limits.TABLE)


def _own(kind):
    own = keys.secret_keys().get(next(name for name, kinds in OWN.items() if kind in kinds))
    return own.get(kind) if isinstance(own, dict) else None


def state(kind):
    """{usadas, limite, restam, padrao, gratis, proprio?} do tipo, neste mês."""
    services, counter, _, _ = ALL[kind]
    return google_limits.quota(_table(), int((quotas.read_quota(counter) or {}).get("usadas") or 0), _own(kind), *services)


def for_screen(kinds=KINDS):
    """O que o cartão mostra: [{id, nome, …state, parou?}]."""
    out = []
    for kind, (_, _, name, stopped) in kinds.items():
        now = state(kind)
        out.append({"id": kind, "nome": name, **now, **({} if now["restam"] else {"parou": stopped})})
    return out


def card():
    """O cartão do Google Places: {tem_chave, lojas_gratis, cota?, recusada?, limites?}."""
    free = {"lojas_gratis": google_limits.free_cap(_table(), *KINDS["lojas"][0])}  # para o passo de travar a cota no Google, também sem a chave
    if not (keys.secret_keys().get("google") or {}).get("key"):
        return {"tem_chave": False, **free, **keys.key_refusal("google")}
    total = quotas.read_quota("google")
    return {"tem_chave": True, **free, **({"cota": total} if total else {}), **keys.key_refusal("google"), "limites": for_screen()}


def stopped(kind):
    """A frase de quando o limite acabou; "" enquanto há."""
    return "" if state(kind)["restam"] else ALL[kind][3]


def check(kind, amount=1):
    """Antes de pedir: LimitReached se não cabe."""
    if state(kind)["restam"] < amount:
        raise LimitReached(ALL[kind][3])


def count(kind, amount=1):
    """Depois da resposta: o Google só cobra o pedido que deu certo."""
    if kind in KINDS:
        quotas.count_quota("google")
    quotas.count_quota(ALL[kind][1], how_many_of=amount)


def kind_of(fields):
    """O tipo de uma busca de lugares, pelos campos que ela pede."""
    return "lojas" if "websiteUri" in fields else "lugares"


def keep_own(secrets, sent):
    """Os limites da pessoa, se vieram no pedido: {tipo: número, ou None para voltar ao da tabela}. Devolve o que dizer quando não é um limite."""
    return next((wrong for name, kinds in OWN.items() if name in sent and (wrong := _keep(secrets, name, kinds, sent[name]))), "")


def _keep(secrets, name, kinds, new):
    if not isinstance(new, dict) or not set(new) <= set(kinds):
        return "Não entendi o limite."
    own = dict(secrets.get(name) if isinstance(secrets.get(name), dict) else {})
    for kind, value in new.items():
        if value is None:
            own.pop(kind, None)
        elif google_limits.own_limit(value):
            own[kind] = value
        else:
            return google_limits.TOO_FAR
    if own:
        secrets[name] = own
    else:
        secrets.pop(name, None)
    return ""
