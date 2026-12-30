"""As encomendas acompanhadas pelo código: o que a resposta do PacoteVício muda em cada uma, quando perguntar de novo, a junção com as
encomendas dos e-mails e o aviso de cada mudança. Só as contas, sem rede nem arquivo.

Cada uma tem a forma de uma encomenda de e-mail (parcel_rules.py) e mais: codigo, transportadora, eventos, falta (o porquê de não haver
resposta), lida e proxima (quando perguntou e quando pergunta de novo), vista e avisar (a última situação e a que espera o aviso)."""
import re
import zlib
from datetime import datetime, timedelta

from services import parcel_rules
from services import tracking_codes

MAX_OPEN = 40  # ao mesmo tempo
MAX_EVENTS = 60
QUIET_DAYS = 30  # sem notícia por tantos dias, para de perguntar
KEPT_DAYS = 90  # e a encomenda parada sai da lista
WAKES, SLEEPS = 7, 22  # as horas em que pergunta e avisa
HOURS = 4  # entre uma pergunta e outra: 7h, 11h, 15h e 19h
RESERVE = 100  # as consultas do mês guardadas para o Atualizar agora
MANUAL_GAP = 60  # segundos: dois toques seguidos não gastam duas consultas
SITUATION = {"pending": "comprada", "collected": "a_caminho", "in_transit": "a_caminho", "out_for_delivery": "saiu", "available_for_pickup": "retirar", "tax": "imposto",
             "delivered": "entregue", "exception": "falhou", "returned": "devolvida"}  # o status deles: a situação daqui. Um que não está aqui não muda nada
NOTICES = {"saiu": "Saiu para entrega", "retirar": parcel_rules.STUCK["retirar"], "imposto": parcel_rules.STUCK["imposto"], "falhou": parcel_rules.STUCK["falhou"], "entregue": "Chegou"}
NEEDS_HAND = ("document_required", "multiple_shipments", "courier_not_detected", "invalid_tracking_code", "invalid_document")  # repetir a pergunta não muda a resposta
DAY_RE = re.compile(r"\d{4}-\d\d-\d\d")


def new(parcel_id, code, name, today, from_email=False):
    return {"id": parcel_id, "codigo": code, "numero": code, "de": "", "site": "", "produto": name, "transportadora": "", "transportadora_nome": "", "situacao": "a_caminho", "data": "", "ate": "", "hora": "",
            "saiu": "", "entregue": "", "chegou": "", "tirada": False, "avisou": "", "desde": today, "dia": today, "eventos": [], "falta": "", "lida": 0, "proxima": 0,
            "vista": "", "avisar": "", "do_email": from_email}


# ------------------------------------------------------------ o que a resposta diz
def _text(value, size=200):
    return " ".join(str(value or "").split())[:size]


def local_time(stamp):
    """A hora deles (2026-07-15T13:54:00Z) na hora da casa; None quando não dá para ler."""
    try:
        return datetime.fromisoformat(str(stamp)[:40].replace("Z", "+00:00")).astimezone().replace(tzinfo=None)
    except (ValueError, OverflowError, OSError):
        return None


def _place(where):
    where = where if isinstance(where, dict) else {}
    city = ", ".join(x for x in (_text(where.get("city"), 60), _text(where.get("state"), 30)) if x)
    return " · ".join(x for x in (_text(where.get("facility"), 80), city) if x)


def read_events(answer):
    """[{quando, texto, onde, situacao}], do mais antigo para o mais novo. O primeiro do plano grátis é o crédito deles: fica como veio, só
    com a marca credito. É o único sem nada da transportadora; o que ela disse e eles não traduziram vem com o código dela."""
    events = [e for e in answer.get("events") or [] if isinstance(e, dict) and _text(e.get("description"))] if isinstance(answer.get("events"), list) else []
    if len(events) > MAX_EVENTS:
        events = [events[0], *events[1 - MAX_EVENTS:]]
    out = []
    for i, e in enumerate(events):
        when, credit = local_time(e.get("timestamp")), i == 0 and e.get("status") == "unknown" and not any(e.get(k) for k in ("courier_status_code", "courier_status_label", "location"))
        out.append({"quando": when.isoformat(timespec="minutes") if when else "", "texto": _text(e["description"]), "onde": _place(e.get("location")),
                    "situacao": _text(e.get("status"), 30), **({"credito": True} if credit else {})})
    return out


def moves(parcel):
    """As movimentações da transportadora, sem o crédito do PacoteVício, que não é uma."""
    return [e for e in parcel.get("eventos") or [] if not e.get("credito")]


def _forecast(answer):
    """(o primeiro dia, o último) da entrega prevista; o último, vazio num dia só."""
    window = answer.get("estimated_delivery") if isinstance(answer.get("estimated_delivery"), dict) else {}
    day = lambda v: str(v)[:10] if DAY_RE.fullmatch(str(v or "")[:10]) else ""
    first, last = day(window.get("from_date") or answer.get("estimated_delivery_date")), day(window.get("to_date"))
    return first or last, last if first and last > first else ""


def apply(parcel, answer, now):
    """Põe na encomenda o que a resposta diz. now: a hora da casa. Devolve True quando a situação mudou."""
    events = read_events(answer)
    parcel.update(eventos=events or parcel["eventos"], falta="", transportadora=_text(answer.get("courier"), 30).lower() or parcel["transportadora"])
    known = moves(parcel)
    status = "delivered" if answer.get("delivered_at") else answer.get("status")
    if status not in SITUATION:  # um status que o PacoteVício não traduziu: vale o último que se entende
        status = next((e["situacao"] for e in reversed(known) if e["situacao"] in SITUATION), "")
    before, situation = parcel["situacao"], SITUATION.get(status, parcel["situacao"])
    when = local_time(answer.get("delivered_at") if situation == "entregue" and answer.get("delivered_at") else answer.get("status_updated_at"))
    last = (when.date().isoformat() if when else known[-1]["quando"][:10] if known else "") or now.date().isoformat()
    parcel["data"], parcel["ate"] = _forecast(answer)
    parcel.update(situacao=situation, saiu=last if situation == "saiu" else "", dia=max(parcel["desde"], last if known else ""))
    if situation == "entregue" and before != "entregue":  # a que a pessoa disse que não chegou continua assim
        parcel["entregue"] = last
    seen = f"saiu {last}" if situation == "saiu" else situation
    if seen == parcel["vista"]:
        return False
    parcel.update(avisar=situation if parcel["vista"] and situation in NOTICES else "", vista=seen)  # na primeira resposta, quem pediu está na tela
    return True


def miss(parcel, code, courier=""):
    """A consulta que não trouxe resposta: o porquê fica na encomenda, com o que já se sabia dela."""
    parcel.update(falta=code, transportadora=courier or parcel["transportadora"])
    if code == "tracking_not_found":
        parcel["vista"] = parcel["vista"] or "nada"  # a primeira notícia, quando vier, já é uma mudança


def tidy(parcels, today):
    return parcel_rules.arrumar(parcels, today, KEPT_DAYS)


# ------------------------------------------------------------ quando perguntar de novo
def is_quiet(parcel, today):
    """Sem notícia há tempo demais."""
    return parcel["dia"] < (today - timedelta(days=QUIET_DAYS)).isoformat()


def is_followed(parcel, today):
    """Vale a pena perguntar sozinho por ela? A que esperava pelo CPF volta a perguntar quando ele chega (proxima vai a zero)."""
    stuck = parcel["falta"] in NEEDS_HAND and parcel["proxima"]
    return parcel_rules.aberta(parcel) and parcel["situacao"] not in ("entregue", "devolvida") and not stuck and not is_quiet(parcel, today)


def reserve_of(quota):
    return min(RESERVE, quota["limite"] // 10)


def has_ended(quota, now):
    """As consultas de perguntar sozinho acabaram? now: em segundos. Passou do dia em que a cota volta, vale perguntar."""
    return bool(quota) and quota["resta"] <= reserve_of(quota) and not (quota["volta"] and now >= quota["volta"])


def hours_between(followed, quota, now):
    """De quantas em quantas horas: 4 ou, com encomendas demais para o que resta da cota, o bastante para chegar ao fim do mês."""
    if not quota or not quota["volta"] or now >= quota["volta"]:
        return HOURS
    a_day = max(1, (quota["resta"] - reserve_of(quota)) / max(1, (quota["volta"] - now) / 86400))
    return min(24, max(HOURS, (SLEEPS - WAKES) * followed / a_day))


def next_time(parcel, now, hours=HOURS):
    """A próxima pergunta: a que saiu para entrega, em uma hora; as outras, em `hours`. De noite, fica para a manhã seguinte, com alguns
    minutos de diferença entre as encomendas."""
    when = now + timedelta(hours=1 if parcel["situacao"] == "saiu" and parcel["saiu"] == now.date().isoformat() else hours)
    if WAKES <= when.hour < SLEEPS:
        return when
    return (when + timedelta(days=1 if when.hour >= SLEEPS else 0)).replace(hour=WAKES, minute=zlib.crc32(parcel["id"].encode()) % 40, second=0, microsecond=0)


def is_awake(now):
    return WAKES <= now.hour < SLEEPS


# ------------------------------------------------------------ junto com as dos e-mails
def same(email_parcel, tracked):
    """A encomenda do e-mail é a deste código?"""
    code = tracking_codes.bare(tracked["codigo"])
    return code in (email_parcel.get("rastreio"), email_parcel.get("numero"))


def join(from_emails, tracked):
    """As duas listas numa só. A encomenda que está nas duas é uma: o nome e a loja do e-mail, e a situação da transportadora."""
    out = [p for p in from_emails if not any(same(p, t) for t in tracked)]
    for t in tracked:
        emails = [p for p in from_emails if same(p, t)]
        out.append(_joined(t, emails[-1]) if emails else t)
    return out


def _joined(tracked, email):
    either = lambda k: tracked.get(k) or email.get(k) or ""
    both = {**tracked, "produto": either("produto"), "de": email["de"], "site": email.get("site") or "", "chegou": either("chegou"), "guardado": either("guardado"),
            "avisou": max(tracked["avisou"], email.get("avisou") or ""), "tirada": tracked["tirada"] or bool(email.get("tirada")), "email_saiu": email.get("saiu") or ""}
    if not moves(tracked):  # a transportadora não disse nada: vale o que a loja escreveu
        both.update({k: email.get(k) or "" for k in ("situacao", "data", "ate", "hora", "saiu")}, falta="")
        both.update(pela_loja=True, entregue=both["entregue"] or email.get("entregue") or "")
    elif not tracked["data"]:
        both.update({k: email.get(k) or "" for k in ("data", "ate", "hora")})
    return both


# ------------------------------------------------------------ os avisos
def notices(parcels, today):
    """[{titulo, texto, ids}] das mudanças que esperam o aviso, uma por situação; sem o texto, a que não vai: o «saiu para entrega» que o
    e-mail da loja já avisou hoje."""
    day, out = today.isoformat(), []
    for situation, title in NOTICES.items():
        waiting = [p for p in parcels if p.get("avisar") == situation and parcel_rules.aberta(p)]
        told = [p for p in waiting if situation == "saiu" and p["avisou"] == day and p.get("email_saiu") == day]
        for group, text in (([p for p in waiting if p not in told], " ".join(_named(p, situation) for p in waiting if p not in told)), (told, "")):
            if group:
                out.append({"titulo": "📦 " + title, "texto": text, "ids": [p["id"] for p in group]})
    return out


def _named(parcel, situation):
    last = moves(parcel)[-1:] if situation == "retirar" else []
    return f"{parcel_rules.nome(parcel)}{', em ' + last[0]['onde'] if last and last[0]['onde'] else ''}."


# ------------------------------------------------------------ o que dizer de cada recusa
WHERE = "Mais › Configurações › Integrações › Rastreio de encomendas"
ACCOUNT_ERRORS = ("missing_api_key", "invalid_api_key", "subscription_inactive", "account_suspended", "phone_verification_required")  # a conta inteira, não uma encomenda
REFUSED = ("courier_not_detected", "invalid_tracking_code", "courier_not_supported", "multiple_shipments")  # o código que nem entra na lista
_BAD_KEY = f"O PacoteVício não aceitou a chave. Crie outra lá e cole em {WHERE}."
_BAD_CODE = "Nenhuma transportadora conhece esse código. Confira e cole de novo."
_NO_ANSWER = "O PacoteVício não respondeu. Tente de novo daqui a pouco."
MESSAGES = {
    "missing_api_key": _BAD_KEY, "invalid_api_key": _BAD_KEY,
    "subscription_inactive": "A conta do PacoteVício está sem plano. Escolha um plano no site do PacoteVício.",
    "account_suspended": "O PacoteVício suspendeu a conta. Fale com o suporte do PacoteVício.",
    "phone_verification_required": "Falta confirmar o telefone no site do PacoteVício.",
    "quota_exceeded": "As consultas do mês acabaram.", "rate_limit_exceeded": "Foram muitas consultas seguidas. Espere um minuto e tente de novo.",
    "courier_unavailable": "A transportadora não respondeu. Tente de novo mais tarde.", "courier_timeout": "A transportadora não respondeu. Tente de novo mais tarde.",
    "courier_not_detected": _BAD_CODE, "invalid_tracking_code": _BAD_CODE, "courier_not_supported": _BAD_CODE,
    "document_required": f"A transportadora só responde com o CPF de quem recebe. Escreva o CPF em {WHERE}.", "invalid_document": f"A transportadora não aceitou o CPF de quem recebe. Confira o CPF em {WHERE}.",
    "multiple_shipments": "Esse código vale por várias encomendas. Acompanhe cada uma pelo código dela",
    "tracking_not_found": "A transportadora não conhece este código. Confira o código ou espere a loja postar.",
    "sem_resposta": "O CorrerIA pergunta de novo sozinho.",
}


def explain(code, shipments=()):
    """A frase para a pessoa, com o que fazer."""
    return MESSAGES.get(code, _NO_ANSWER) + (f": {', '.join(shipments)}." if shipments else "." if code == "multiple_shipments" else "")
