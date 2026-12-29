"""Os avisos no celular: as pessoas, os celulares e o envio."""
import time

from shared import aviso_celular
from integrations import home_assistant
from services import news_settings
import settings


def ingress_path() -> str | None:
    return aviso_celular.endereco_app("inventario", "INV_HOST")


def news_notice(n: int, test: bool = False, apps: int = 0) -> dict:
    """O aviso: "Novidades em 3 itens e 1 app. Toque para abrir.", que abre o InventarIA em Novidades (o Home Assistant
    passa o "/novidades" para a tela por mensagem, e a tela vai para #/novidades)."""
    link = f"{ingress_path()}/novidades" if ingress_path() else None
    partes = ([f"{n} {'item' if n == 1 else 'itens'}"] if n else []) + ([f"{apps} {'app' if apps == 1 else 'apps'}"] if apps else [])
    msg = f"Novidades em {' e '.join(partes) or '0 itens'}. Toque para abrir."
    # como em todos os apps da família, o título começa pelo nome do app (no celular, todos chegam como Home Assistant)
    return {"title": "InventarIA · 🆕 Novidades" + (" (teste)" if test else ""), "message": msg, "link": link}


def send_news_notice(n: int, who: str | None = None, test: bool = False, apps: int = 0) -> int:
    """Manda o aviso para os celulares de quem recebe: as pessoas escolhidas em Quem recebe (sem who) ou, no Testar,
    todos ou uma pessoa. Quem não tem celular fica de fora. Devolve quantos celulares receberam."""
    if who:
        if not news_settings.WHO_RE.fullmatch(who):
            raise settings.ApiError(400, "Escolha quem avisar.")
        phones = news_phones(who)
    else:
        phones = celulares_de(news_settings.news_para())
    data = {"tag": "inventaria-novidades", "group": "inventaria", "channel": "Novidades", "notification_icon": "mdi:tag-outline"}  # o ícone do app
    return ha_notify(phones, news_notice(n, test, apps), data, "aviso das novidades")


def celulares_de(para: list[str]) -> list[str]:
    """Os celulares das pessoas escolhidas em Quem recebe; ninguém escolhido, ou ninguém com celular, é um erro."""
    if not para:
        raise settings.ApiError(400, "Escolha quem avisar.")
    people = {p["id"]: p for p in news_people()}
    phones = list(dict.fromkeys(ph for x in para for ph in (people.get(x) or {}).get("phones", [])))
    if not phones:
        raise settings.ApiError(400, "Ninguém escolhido tem celular ligado.")
    return phones


def ha_notify(phones, note: dict, data: dict, rotulo: str) -> int:
    """Manda o aviso (title, message, link) a cada celular (notify.mobile_app_*). Devolve quantos receberam; nenhum, o erro."""
    if settings.AI_MOCK and not settings.SUPERVISOR_TOKEN:
        settings.log.info("aviso simulado para %s: %s", ", ".join(phones), note["message"])  # dev/run.sh: sem Home Assistant
        return len(phones)
    data = dict(data)
    if note["link"]:
        data.update(url=note["link"], clickAction=note["link"])
    sent, err = 0, None
    for ph in phones:
        try:
            home_assistant.ha_request("POST", f"/services/notify/{ph}", {"title": note["title"], "message": note["message"], "data": data}, timeout=15)
            sent += 1
        except settings.ApiError as e:
            settings.log.warning("%s para %s: %s", rotulo, ph, e.msg)
            err = e
    if not sent and err:
        raise err
    return sent


# -- as pessoas que recebem avisos (shared/aviso_celular.py)
_people_cache = {"at": 0.0, "value": None}


def news_people() -> list[dict]:
    """As pessoas da casa no Home Assistant e os celulares de cada uma: [{id, name, phones}], por nome (cache de 60 s)."""
    if settings.AI_MOCK and not settings.SUPERVISOR_TOKEN:
        return [{"id": "person.pessoa_de_teste", "name": "Pessoa de Teste", "user_id": "", "phones": ["mobile_app_celular_de_teste"]}]
    if not settings.SUPERVISOR_TOKEN:
        return []
    if _people_cache["value"] is not None and time.time() - _people_cache["at"] < 60:
        return _people_cache["value"]
    states, services = (home_assistant.ha_request("GET", p, timeout=15) for p in ("/states", "/services"))
    try:
        devices = aviso_celular.aparelhos(home_assistant.ha_ws({"type": "config/entity_registry/list_for_display"}),
                                          home_assistant.ha_ws({"type": "config/device_registry/list"}))
    except (settings.ApiError, OSError, ValueError):  # sem os registros: pelo id do rastreador
        devices = None
    out = [{"id": p["id"], "name": p["nome"], "user_id": p["user_id"], "phones": p["celulares"]} for p in aviso_celular.dos_estados(states, services, devices)]
    _people_cache.update(at=time.time(), value=out)
    return out


def my_person(user_id: str):
    """A pessoa do Home Assistant de quem está na tela (o X-Remote-User-Id do Ingress é o user_id dela), para o Testar no
    meu celular. Sem Home Assistant (dev/run.sh), a pessoa de teste."""
    people = news_people()
    if settings.AI_MOCK and not settings.SUPERVISOR_TOKEN:
        return people[0] if people else None
    return next((p for p in people if user_id and p.get("user_id") == user_id), None)


def pessoa_da_tela(h) -> dict:
    """O Testar no meu celular: a pessoa do Home Assistant de quem está na tela; sem ela, o porquê."""
    me = my_person(h.headers.get("X-Remote-User-Id") or "")
    if not me:
        raise settings.ApiError(400, "Sua conta não está ligada a uma pessoa no Home Assistant (Configurações › Pessoas).")
    return me


def news_phones(who: str) -> list[str]:
    """Os celulares de quem recebe: de todas as pessoas ou de uma."""
    people = news_people()
    if who == "todos":
        phones = list(dict.fromkeys(ph for p in people for ph in p["phones"]))
        if not phones:
            raise settings.ApiError(400, "Ninguém da casa tem celular ligado.")
        return phones
    p = next((x for x in people if x["id"] == who), None)
    if not p:
        raise settings.ApiError(400, "Essa pessoa não está mais no Home Assistant. Escolha outra em Avisar.")
    if not p["phones"]:
        raise settings.ApiError(400, f"{p['name']} não tem celular ligado.")
    return p["phones"]
