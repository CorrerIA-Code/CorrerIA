"""As opções das novidades: de quanto em quanto tempo e quem recebe."""
import re

from ai import requests_inventaria as requests
from data import store
from helpers import text_inventaria as text
from integrations import notify
import settings

# -- Novidades nas Configurações (Opções): ligar e desligar, conferir sozinho de tempos em tempos e avisar no celular: a tela mostra 7, 15 e 30 dias
# e o Outro; vale todo número de 1 a EVERY_LIMIT (0 = só quando a pessoa pede)
EVERY_LIMIT = 365
NOTIFY_RE = re.compile(r"mobile_app_[a-z0-9_]+")  # o serviço de um celular (notify.mobile_app_*)
WHO_RE = re.compile(r"todos|person\.[a-z0-9_]+")  # quem recebe o aviso: todos ou uma pessoa do Home Assistant


def news_enabled() -> bool:
    return store.STORE.settings.get("news") is not False


def need_news_on():
    requests.need_ai_on()
    if not news_enabled():
        raise settings.ApiError(409, "As novidades estão desligadas. Para usar, ligue em Mais › Configurações › Opções.")


def news_every() -> int:
    return text.integer_of(store.STORE.settings.get("news_every"), 0, EVERY_LIMIT) or 0


def leeway_days(each: int) -> float:
    """O que foi conferido há menos tempo que isto (em dias) espera a próxima vez: o intervalo menos um dia de folga (a
    conferência de ontem terminou depois do horário); todo dia, meio dia, ou ela pularia um dia sim e outro não."""
    return max(0.5, each - 1)


def news_notify_target() -> str:
    """O jeito antigo de escolher quem recebe o aviso: "todos", "person.<pessoa>" ou "" (não avisar)."""
    t = str(store.STORE.settings.get("news_notify") or "")
    return t if WHO_RE.fullmatch(t) else ""


# o aviso no celular (o mesmo componente dos apps da família): Avisar no celular, o horário (sem AM/PM), a cada quantos
# dias (o da conferência sozinha) e quem recebe (as pessoas da casa, uma ou várias)
PERSON_RE = re.compile(r"person\.[a-z0-9_]+")
TIME_RE = re.compile(r"([01]\d|2[0-3]):[0-5]\d")
NEWS_HOUR = "10:00"


def time_of(k: str) -> str:
    """O horário de um aviso, do ajuste dele (news_hora, recall_hora, garantia_hora); sem ele, o de sempre."""
    v = str(store.STORE.settings.get(k) or "")
    return v if TIME_RE.fullmatch(v) else NEWS_HOUR


def people_of(k: str) -> list[str]:
    """Quem recebe um aviso, do ajuste dele (recall_para, garantia_para): as pessoas escolhidas (person.*), sem repetir."""
    v = store.STORE.settings.get(k)
    return list(dict.fromkeys(x for x in v if isinstance(x, str) and PERSON_RE.fullmatch(x))) if isinstance(v, list) else []


def news_hour() -> str:
    return time_of("news_hora")


def news_notice_text() -> bool:
    """Avisar no celular: ligado ou não (quem vinha do jeito antigo, com alguém escolhido, fica ligado)."""
    v = store.STORE.settings.get("news_aviso")
    return v if isinstance(v, bool) else bool(news_notify_target())


def news_for_saved() -> list[str]:
    """Quem recebe, para a tela (sem perguntar ao Home Assistant): a lista escolhida; do jeito antigo, a pessoa escolhida,
    ou ["todos"] (a tela marca todas as pessoas com celular)."""
    v = store.STORE.settings.get("news_para")
    if isinstance(v, list):
        return list(dict.fromkeys(x for x in v if isinstance(x, str) and PERSON_RE.fullmatch(x)))
    t = news_notify_target()
    return [t] if t else []


def news_for() -> list[str]:
    """Quem recebe: as pessoas escolhidas (person.*). Do jeito antigo, "todos" vira todas as pessoas da casa."""
    v = store.STORE.settings.get("news_para")
    if isinstance(v, list):
        return list(dict.fromkeys(x for x in v if isinstance(x, str) and PERSON_RE.fullmatch(x)))
    t = news_notify_target()
    if t == "todos":
        return [p["id"] for p in notify.news_people()] if settings.SUPERVISOR_TOKEN or settings.AI_MOCK else []
    return [t] if t else []
