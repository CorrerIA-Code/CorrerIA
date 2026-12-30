"""O Rastreio de encomendas: a chave e as escolhas na tela, a volta de minuto em minuto, o aviso de cada mudança e a ferramenta da IA."""
import re
import time
from datetime import datetime

from integrations import pacotevicio
from services import parcel_rules
from services import scam_signs
from services import tracking
import context
from services import config, notices, parcels, state
import settings

NAME = "Rastreio de encomendas"
SOURCE = f"{pacotevicio.CREDIT} ({pacotevicio.SITE})"  # o crédito que o plano grátis pede, onde não há como pôr um link
TOLD_EVENTS = 10  # as movimentações que a IA lê; o histórico inteiro fica na tela
_notice = {"again": 0.0}  # o aviso que o Home Assistant não aceitou: de novo depois desta hora


def _date(seconds):
    return f"{datetime.fromtimestamp(seconds):%d/%m/%Y}"


# ------------------------------------------------------------ a tela
def on_screen():
    """O que o /api/estado diz do rastreio. Da chave e do CPF, só o fim."""
    t, now = context.TRACKED, context.TRACKED.now()
    a, quota = t.account(), t.quota()
    ended = tracking.has_ended(quota, now)
    return {**t.choices(), "chave": config._end(a["chave"]), "documento": config._end(a["documento"]), "erro": tracking.explain(a["erro"]) if a["erro"] else "",
            "transportadoras": sorted(a["nomes"].values(), key=str.casefold), "pedem_cpf": None if a["pedem_cpf"] is None else [a["nomes"].get(slug, slug.title()) for slug in a["pedem_cpf"]],
            "cota": {"limite": quota["limite"], "usado": quota["limite"] - quota["resta"], "volta": _date(quota["volta"])} if quota else None,
            "parou": f"As consultas do mês estão no fim. Até {_date(quota['volta'])}, as encomendas só mudam quando você toca em Atualizar agora." if ended else ""}


def courier_name(parcel):
    slug = parcel["transportadora"]
    return context.TRACKED.account()["nomes"].get(slug) or parcel["transportadora_nome"] or slug.title()


def why_silent(parcel):
    """O porquê de não haver notícia, com o que fazer; vazio quando há."""
    maybe_document = parcel["falta"] == "tracking_not_found" and context.TRACKED.asks_document(parcel["transportadora"])
    return (tracking.explain(parcel["falta"]) if parcel["falta"] else "") + (" Nessa transportadora, o CPF tem de ser o de quem comprou." if maybe_document else "")


def details(parcel):
    """O rastreio de uma encomenda, para a tela: o código, a transportadora, a última movimentação e o histórico inteiro, com o crédito do
    PacoteVício como veio."""
    moves = tracking.moves(parcel)
    return {"codigo": parcel["codigo"], "transportadora": courier_name(parcel), "ultima": moves[-1] if moves else None,
            "eventos": parcel["eventos"], "porque": why_silent(parcel), "vista_em": datetime.fromtimestamp(parcel["lida"]).isoformat(timespec="minutes") if parcel["lida"] else ""}


def _document(text):
    digits = re.sub(r"\D", "", str(text or ""))
    if digits and not (len(digits) == 11 and scam_signs._cpf(digits) or len(digits) == 14 and scam_signs._cnpj(digits)):
        raise ValueError("Esse CPF tem um número trocado. Confira e escreva de novo.")
    return digits


def _save_key(text):
    key = "".join(str(text or "").split())
    if not key:
        context.TRACKED.forget()
        return
    if not pacotevicio.KEY_RE.fullmatch(key):
        raise ValueError("Essa chave parece incompleta. A chave do PacoteVício começa com pv1_.")
    try:
        context.TRACKED.save_key(key)
    except pacotevicio.TrackingError as e:
        raise ValueError(tracking.explain(e.code)) from None


def _test_notice(user_id):
    me = notices._my_phone(user_id)
    if not notices.send_notice(me["celulares"], "📦 " + parcel_rules.TITLE, "Teste: é assim que chega o aviso de uma encomenda.", "correria-rastreio-teste", group="correria-encomendas",
                                channel=parcel_rules.TITLE, open_="/encomendas"):
        raise ValueError("O Home Assistant não aceitou o aviso.")


def answer(path, body, person, user_id):
    """Configurações › Integrações › Rastreio de encomendas. A chave e o CPF são só de quem administra (access.SO_ADMIN)."""
    if path == "/api/rastreio/mudar":
        context.TRACKED.change(**{k: body[k] for k in ("ligado", "avisos") if isinstance(body.get(k), bool)})
        if body.get("ligado") is True and person["id"] and not context.EMAILS.choices()["recebe"]:  # começa com quem ligou
            context.EMAILS.do_change({"recebe": [person["id"]]})
    elif path == "/api/rastreio/chave":
        _save_key(body.get("chave"))
    elif path == "/api/rastreio/documento":
        context.TRACKED.save_document(_document(body.get("documento")))
    elif path == "/api/rastreio/testar":
        _test_notice(user_id)
        return {"ok": True}
    else:
        raise LookupError("Não achei.")
    return state.app_state(user_id or "_")


# ------------------------------------------------------------ a ferramenta
def follow_by_tool(args, person):
    """correria_acompanhar_encomenda."""
    parcel = context.TRACKED.add(args.get("codigo"), args.get("nome"))
    today = context.EMAILS.today()
    of = ", ".join(x for x in (courier_name(parcel), parcel["codigo"]) if x)
    said = " ".join(x for x in (parcel_rules.sentence(parcel, today) + ".", why_silent(parcel), SOURCE + ".") if x)
    return (f"Acompanhando {parcel_rules.name(parcel)} ({of}): {said} "
            f"Para tirar da lista: correria_mudar_encomenda, id {parcel['id']}, acao tirar.")


def for_ai(parcel):
    """O rastreio de uma encomenda, para a correria_encomendas: as últimas movimentações, sempre com o crédito na frente."""
    credit, moves = [e for e in parcel["eventos"] if e.get("credito")], tracking.moves(parcel)
    history = [{"quando": e["quando"], "o_que": e["texto"], **({"onde": e["onde"]} if e["onde"] else {})} for e in [*credit, *moves[-TOLD_EVENTS:]]]
    return {"codigo": parcel["codigo"], **({"transportadora": courier_name(parcel)} if parcel["transportadora"] else {}), **({"historico": history} if history else {}),
            **({"porque": why_silent(parcel)} if parcel["falta"] else {})}


# ------------------------------------------------------------ de minuto em minuto
def notify(moment=None):
    """O aviso do que mudou, uma vez cada mudança, de dia. Sem ninguém para receber, a mudança não espera."""
    t, moment = context.TRACKED, moment or datetime.now()
    changed = [p for p in t.parcels() if p["avisar"]]
    if not changed:
        return
    people = context.EMAILS.choices()["recebe"]
    if not (settings.TOKEN and people and t.choices()["avisos"]):
        t.mark([p["id"] for p in changed], avisar="")
        return
    if not tracking.is_awake(moment) or moment.timestamp() < _notice["again"]:
        return
    phones = list(dict.fromkeys(x for p in notices.people_with_phone(True) if p["id"] in people for x in p["celulares"]))
    day = moment.date()
    for n in tracking.notices(parcels.everything(), day):
        text = f"{n['texto']}\n{pacotevicio.CREDIT}"
        if n["texto"] and phones and not notices.send_notice(phones, n["titulo"], text, f"correria-rastreio-{n['ids'][0]}", group="correria-encomendas", channel=parcel_rules.TITLE, open_="/encomendas"):
            _notice["again"] = moment.timestamp() + notices.AGAIN_EVERY
            return
        t.mark(n["ids"], avisar="", avisou=day.isoformat())
    t.mark([p["id"] for p in changed if not parcel_rules.opened(p)], avisar="")  # a que a pessoa já marcou não avisa mais


def tick():
    t = context.TRACKED
    if not t.is_ready():
        return
    t.adopt(parcel_rules.tidy(context.EMAILS.state()["encomendas"], context.EMAILS.today()) if context.EMAILS.read_deliveries() else [])
    t.read_catalog()
    t.round()
    notify()


def loop():
    while True:
        try:
            tick()
        except Exception as e:  # noqa: BLE001
            settings.log(NAME + ":", type(e).__name__)
        time.sleep(60)
