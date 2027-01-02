"""O horário de uma loja: ler o do mapa, o do Google e o que a pessoa escreve, e dizer se ela está aberta agora.

O horário é {dia: "08:00-12:00,13:30-18:00"}, com os dias dom, seg… sab e fer (feriado): "" é fechada, e o dia que falta é o que ninguém sabe.
A irmã da tela é o web/helpers/opening-hours.js: mudou uma, mude a outra (o tests/test_opening_hours.py compara as duas)."""
import re
import unicodedata
from datetime import timedelta

DAYS = ("dom", "seg", "ter", "qua", "qui", "sex", "sab")
WEEK = ("seg", "ter", "qua", "qui", "sex")
HOLIDAY = "fer"
DAY_NAMES = {"dom": "domingo", "seg": "segunda", "ter": "terça", "qua": "quarta", "qui": "quinta", "sex": "sexta", "sab": "sábado", HOLIDAY: "feriado"}
ALL_DAY, CLOSED = "00:00-24:00", ""
DAY_MINUTES = 24 * 60
CLOSING_SOON = 90  # minutos: quem sai de casa agora ainda chega

_SPAN = re.compile(r"([01]\d|2[0-3]):([0-5]\d)-([01]\d|2[0-4]):([0-5]\d)")
_MAP_DAYS = {"Su": "dom", "Mo": "seg", "Tu": "ter", "We": "qua", "Th": "qui", "Fr": "sex", "Sa": "sab", "PH": HOLIDAY}
_DAY = r"(?:Mo|Tu|We|Th|Fr|Sa|Su|PH)"
_TIME = r"\d{1,2}:[0-5]\d\s*-\s*\d{1,2}:[0-5]\d"
# uma regra do mapa: «Mo-Fr 08:00-12:00,13:30-18:00», «Su,PH off», «24/7»
_RULE = re.compile(rf"\s*(?P<days>{_DAY}(?:\s*-\s*{_DAY})?(?:\s*,\s*{_DAY}(?:\s*-\s*{_DAY})?)*)?\s*:?\s*(?P<times>24/7|off|closed|{_TIME}(?:\s*,\s*{_TIME})*)\s*(?P<next>[;,]|$)")
_SAID = re.compile(r"(\d{1,2})(?:\s*(?:h(?:oras?)?|:)\s*(\d{2})?)?\s*(?:-|–|ate as|ate|as|a)\s*(\d{1,2})(?:\s*(?:h(?:oras?)?|:)\s*(\d{2})?)?")


def _minutes(t):
    h, m = t.split(":")
    return int(h) * 60 + int(m)


def _clock(minutes):
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def _span(opens, closes):
    """«08:00-20:00» de dois números de minutos; None quando não é um horário."""
    if not (0 <= opens < DAY_MINUTES and 0 <= closes <= 2 * DAY_MINUTES):
        return None
    if opens == closes or (opens, closes) == (0, DAY_MINUTES):
        return ALL_DAY
    return f"{_clock(opens)}-{_clock(closes if closes <= DAY_MINUTES else closes - DAY_MINUTES)}"


def is_spans(value):
    return isinstance(value, str) and len(value) <= 60 and (value == CLOSED or all(_SPAN.fullmatch(s) for s in value.split(",")))


def checked(hours):
    """Só os dias e os horários que fazem sentido; {} sem nenhum."""
    return {d: hours[d] for d in (*DAYS, HOLIDAY) if is_spans(hours.get(d))} if isinstance(hours, dict) else {}


def _days_of(said):
    out = []
    for part in re.split(r"\s*,\s*", said):
        ends = [_MAP_DAYS[d] for d in re.split(r"\s*-\s*", part)]
        if len(ends) == 1:
            out.append(ends[0])
        elif HOLIDAY in ends:
            return None
        else:
            first, last = DAYS.index(ends[0]), DAYS.index(ends[1])
            out += [DAYS[(first + i) % 7] for i in range((last - first) % 7 + 1)]
    return out


def from_map(said):
    """O opening_hours do mapa aberto; {} no que passa do simples (mês, pôr do sol, recado): na dúvida, nada. O feriado só entra quando está escrito."""
    said, at, out, adds = str(said or "").strip()[:255], 0, {}, False
    while at < len(said):
        rule = _RULE.match(said, at)
        if not rule:
            return {}
        days, times = _days_of(rule["days"]) if rule["days"] else list(DAYS), rule["times"]
        if not days:
            return {}
        if times == "24/7":
            spans, days = ALL_DAY, [*days, HOLIDAY]
        elif times in ("off", "closed"):
            spans = CLOSED
        else:
            ends = [[_minutes(t) for t in re.split(r"\s*-\s*", s)] for s in re.split(r"\s*,\s*", times)]
            read = [_span(a, b) for a, b in ends]
            if None in read:
                return {}
            spans = ",".join(read)
        for d in days:
            out[d] = f"{out[d]},{spans}" if adds and out.get(d) and spans else spans
        adds, at = rule["next"] == ",", rule.end()
        if rule["next"] == "" and at < len(said):
            return {}
    if not out:
        return {}
    return checked({**dict.fromkeys(DAYS, CLOSED), **out})


def from_google(periods):
    """O regularOpeningHours.periods de um lugar do Google; {} sem ele. Um período só, sem o close, é aberta sempre."""
    rows = [p for p in periods or [] if isinstance(p, dict) and isinstance(p.get("open"), dict)] if isinstance(periods, list) else []
    if not rows:
        return {}
    if len(rows) == 1 and not rows[0].get("close"):
        return dict.fromkeys((*DAYS, HOLIDAY), ALL_DAY)
    out = {d: [] for d in DAYS}
    for p in rows:
        o, c = p["open"], p.get("close")
        try:
            span = _span(int(o.get("hour") or 0) * 60 + int(o.get("minute") or 0), int(c.get("hour") or 0) * 60 + int(c.get("minute") or 0))
            day = DAYS[int(o.get("day") or 0)]
        except (AttributeError, TypeError, ValueError, IndexError):
            return {}
        if not span:
            return {}
        out[day].append(span)
    return checked({d: ",".join(spans) for d, spans in out.items()})


def read_said(said):
    """O que a pessoa escreve num dia: «8h às 20h», «8:30-12h e 13h30-18h», «fechada», «24 horas». None quando não se entende."""
    clean = " ".join(re.sub("[\u0300-\u036f]", "", unicodedata.normalize("NFD", str(said or ""))).lower().split())
    if re.fullmatch(r"(?:fechad[ao]|nao abre|fecha)", clean):
        return CLOSED
    if re.fullmatch(r"(?:aberta )?(?:24 ?h(?:oras)?|o dia todo|dia todo|sempre)", clean):
        return ALL_DAY
    spans, rest = [], clean
    for m in _SAID.finditer(clean):
        opens, closes = int(m[1]) * 60 + int(m[2] or 0), int(m[3]) * 60 + int(m[4] or 0)
        span = _span(opens, closes) if closes <= DAY_MINUTES and int(m[2] or 0) < 60 and int(m[4] or 0) < 60 else None
        if not span:
            return None
        spans.append(span)
        rest = rest.replace(m[0], " ", 1)
    return ",".join(spans) if spans and re.fullmatch(r"(?:\s|,|;|/|\be\b|\bdas?\b|\bde\b)*", rest) else None


def state_at(hours, moment, is_holiday=lambda day: ""):
    """Como a loja está neste momento (a hora da casa): {"aberta": True, False ou None (não se sabe), "faltam": os minutos até mudar, "hora": a hora em que muda,
    "dias": daqui a quantos dias, "feriado": o nome do de hoje}."""
    hours = checked(hours)
    today, now = moment.date(), moment.hour * 60 + moment.minute

    def key(ahead):
        day = today + timedelta(days=ahead)
        return HOLIDAY if is_holiday(day.isoformat()) else DAYS[(day.weekday() + 1) % 7]

    here = {"aberta": None, "faltam": None, "hora": "", "dias": 0, "feriado": is_holiday(today.isoformat()) or ""}
    if key(0) not in hours:
        return here
    spans = []
    for ahead in range(-1, 8):
        for s in filter(None, (hours.get(key(ahead)) or "").split(",")):
            opens, closes = (_minutes(t) for t in s.split("-"))
            opens, closes = ahead * DAY_MINUTES + opens, ahead * DAY_MINUTES + (closes if closes > opens else closes + DAY_MINUTES)
            if spans and opens <= spans[-1][1]:
                spans[-1][1] = max(spans[-1][1], closes)
            else:
                spans.append([opens, closes])
    inside = next((s for s in spans if s[0] <= now < s[1]), None)
    ahead = inside[1] if inside else next((s[0] for s in spans if s[0] > now), None)
    here["aberta"] = bool(inside)
    known = inside or ahead is None or all(key(d) in hours for d in range(ahead // DAY_MINUTES + 1))
    if ahead is not None and known and not (inside and ahead - now > DAY_MINUTES):
        here.update(faltam=ahead - now, hora=_clock(ahead % DAY_MINUTES), dias=ahead // DAY_MINUTES)
    return here


def hour_txt(clock):
    """«20h», «8h30»."""
    h, m = clock.split(":")
    return f"{int(h)}h" + (m if m != "00" else "")


def state_txt(state, moment):
    """«Aberta, fecha às 20h»; "" quando não se sabe."""
    if state["aberta"] is None:
        return "Hoje é feriado: confira o horário" if state["feriado"] else ""
    at = "à" if state["hora"][:2] == "01" else "às"
    if state["aberta"]:
        return f"Aberta, fecha {at} {hour_txt(state['hora'])}" if state["hora"] else "Aberta 24 horas"
    if not state["hora"]:
        return "Fechada"
    day = {0: "", 1: "amanhã "}.get(state["dias"])
    if day is None:
        day = DAY_NAMES[DAYS[((moment.date() + timedelta(days=state["dias"])).weekday() + 1) % 7]] + " "
    return f"Fechada, abre {day}{at} {hour_txt(state['hora'])}"
