"""Quanto a casa já usou do Google neste mês, por tipo de pedido, e onde o EconomIA para: o limite da tabela (shared/google_limits.py) ou o que a pessoa pôs no cartão
do Google Places. O Google conta por SKU, e quem decide o SKU são os campos do pedido: com o site da loja (websiteUri), o grátis é de 1.000 por mês; sem ele, de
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
OWN = "google_limites"  # no segredos.json: {tipo: o limite da pessoa}


class LimitReached(settings.ErroBusca):
    """O limite do mês deste tipo de pedido acabou: nada foi pedido ao Google."""


def _table():
    return official_tables.TABLES.data(google_limits.TABLE)


def _own():
    own = keys.segredos().get(OWN)
    return own if isinstance(own, dict) else {}


def state(kind):
    """{usadas, limite, restam, padrao, gratis, proprio?} do tipo, neste mês."""
    services, counter, _, _ = KINDS[kind]
    return google_limits.quota(_table(), int((quotas.cota_ler(counter) or {}).get("usadas") or 0), _own().get(kind), *services)


def for_screen():
    """O que o cartão mostra: [{id, nome, …state, parou?}]."""
    out = []
    for kind, (_, _, name, stopped) in KINDS.items():
        now = state(kind)
        out.append({"id": kind, "nome": name, **now, **({} if now["restam"] else {"parou": stopped})})
    return out


def card():
    """O cartão do Google Places: {tem_chave, cota?, recusada?, limites?}."""
    if not (keys.segredos().get("google") or {}).get("key"):
        return {"tem_chave": False, **keys.recusa_da_chave("google")}
    total = quotas.cota_ler("google")
    return {"tem_chave": True, **({"cota": total} if total else {}), **keys.recusa_da_chave("google"), "limites": for_screen()}


def stopped(kind):
    """A frase de quando o limite acabou; "" enquanto há."""
    return "" if state(kind)["restam"] else KINDS[kind][3]


def check(kind, amount=1):
    """Antes de pedir: LimitReached se não cabe."""
    if state(kind)["restam"] < amount:
        raise LimitReached(KINDS[kind][3])


def count(kind, amount=1):
    """Depois da resposta: o Google só cobra o pedido que deu certo."""
    quotas.cota_contar("google")
    quotas.cota_contar(KINDS[kind][1], quantas=amount)


def kind_of(fields):
    """O tipo de uma busca de lugares, pelos campos que ela pede."""
    return "lojas" if "websiteUri" in fields else "lugares"


def keep_own(secrets, sent):
    """Os limites da pessoa, se vieram no pedido: {tipo: número, ou None para voltar ao da tabela}. Devolve o que dizer quando não é um limite."""
    if OWN not in sent:
        return ""
    new = sent[OWN]
    if not isinstance(new, dict) or not set(new) <= set(KINDS):
        return "Não entendi o limite."
    own = dict(secrets.get(OWN) if isinstance(secrets.get(OWN), dict) else {})
    for kind, value in new.items():
        if value is None:
            own.pop(kind, None)
        elif google_limits.own_limit(value):
            own[kind] = value
        else:
            return google_limits.TOO_FAR
    if own:
        secrets[OWN] = own
    else:
        secrets.pop(OWN, None)
    return ""
