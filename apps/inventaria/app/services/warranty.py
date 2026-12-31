"""A garantia dos itens, o prazo de devolver e o aviso."""
import json
import os
import threading
import time
from datetime import date, datetime, timedelta

from services import return_period
from data import files, store
from helpers import dates, text_inventaria as text
from integrations import notify, sensors
from services import enabled, news, news_settings, pending_notices
from services.number_options import number
import settings


def warranty_enabled() -> bool:
    """Controlar garantia, em Opções. Numa
    instalação nova começa desligada (o seed grava); uma casa que já usava, sem a chave gravada, fica como estava, ligada.
    Desligada, a Garantia até some da tela, da IA e do CorrerIA; a data gravada fica guardada."""
    return store.STORE.settings.get("garantia") is not False


def warranty_days(it, today=None):
    """Quantos dias faltam para a garantia acabar (negativo: já acabou); None sem garantia ou com a opção desligada."""
    if not warranty_enabled():
        return None
    w = warranty_until(it)
    try:
        return (date.fromisoformat(w) - (today or news.news_today())).days
    except ValueError:
        return None


def card_on() -> bool:
    """a Garantia do cartão (Integrações › GerencIA), que precisa do Controlar garantia."""
    return warranty_enabled() and store.STORE.settings.get("garantia_cartao") is True


def card_of(it) -> dict:
    """O cartão com garantia a mais em que o item foi comprado; {} sem ele, sem a garantia do fabricante ou com a chave desligada."""
    c = (it or {}).get("card")
    return c if isinstance(c, dict) and c.get("ate") and card_on() else {}


def warranty_until(it) -> str:
    """Até quando vai a garantia do item: a do fabricante ou, com o bilhete emitido, a do cartão."""
    c = card_of(it)
    return c["ate"] if c.get("bilhete") else str((it or {}).get("warranty") or "")


def ticket_missing(it, today=None) -> bool:
    """Dá para emitir o bilhete do cartão (só antes do defeito e com a garantia do fabricante valendo), e ninguém marcou que emitiu."""
    c = card_of(it)
    return bool(c) and not c.get("bilhete") and str(it.get("warranty") or "") >= (today or news.news_today()).isoformat()


def return_due_date(it, today=None):
    """(tipo, até, dias) do prazo que vale agora num item comprado pela internet (devolucao.prazo); None sem ele ou
     com Controlar garantia desligado."""
    return return_period.due_date((it or {}).get("arrived"), it.get("warranty"), today or news.news_today()) if it and warranty_enabled() else None


# Avisar a garantia que vence (Opções › Garantia), sem a IA. Uma conferência por dia, a partir do horário, e uma mensagem só com todas as
# que entraram nos dias de antecedência (garantia_dias). /data/garantias.json guarda o dia da última conferência e a data de cada garantia já avisada: a
# mesma não avisa duas vezes, nem depois de reiniciar (com outra data na ficha, avisa de novo). O Começar do zero não mexe nele: se a versão
# anterior voltar, os mesmos itens não avisam outra vez.
WARRANTIES_FILE = os.path.join(settings.DATA_DIR, "garantias.json")
RETURN_FILE = os.path.join(settings.DATA_DIR, "devolver.json")  # O mesmo, do Avisar o prazo de devolver (a data é o último dia)
WARRANTY_NAMES = 6  # os nomes que cabem na mensagem; o resto vira «mais N»
WARRANTIES_LOCK = threading.Lock()


def warranty_notice_text() -> bool:
    return warranty_enabled() and store.STORE.settings.get("garantia_aviso") is True


def give_back_notice() -> bool:
    return warranty_enabled() and store.STORE.settings.get("devolver_aviso") is True


def warranty_time() -> str:
    return news_settings.time_of("garantia_hora")


def warranty_for() -> list[str]:
    return news_settings.people_of("garantia_para")


def warranty_notice(items, today, test: bool = False) -> dict:
    """O aviso: "Geladeira: a garantia acaba em 19/01/2027.", que abre a ficha; com mais de uma, "3 garantias acabam logo: …",
    que abre o Agora (as mesmas linhas, no cartão Garantias vencendo)."""
    def when(it):
        n = (date.fromisoformat(it["warranty"]) - today).days
        return "hoje" if n == 0 else "amanhã" if n == 1 else f"em {dates.br_day(it['warranty'])}"
    name = lambda it: " ".join(str(it.get("name") or "").split())[:60] or "Sem nome"  # noqa: E731
    base, n = notify.ingress_path(), len(items)
    if n == 1:
        msg = f"{name(items[0])}: a garantia acaba {when(items[0])}."
    else:
        date_list = {it["warranty"] for it in items}
        names = [name(it) if len(date_list) == 1 else f"{name(it)} {when(it)}" for it in items[:WARRANTY_NAMES]] + ([f"mais {n - WARRANTY_NAMES}"] if n > WARRANTY_NAMES else [])
        # (não o list_e: dois itens com o mesmo nome são duas garantias)
        msg = f"{n} garantias acabam {when(items[0]) if len(date_list) == 1 else 'logo'}: {', '.join(names[:-1])} e {names[-1]}."
    link = f"{base}/i/{items[0]['id']}" if n == 1 and items[0].get("id") else f"{base}/agora"
    return {"title": "InventarIA · 📅 Garantia" + (" (teste)" if test else ""), "message": msg, "link": link if base else None}


def return_logo(today, until_days: int | None = None) -> list[tuple[int, dict]]:
    """[(quantos dias faltam, o item, com o até no devolver)] do que ainda dá para devolver nos próximos dias, o que
     acaba primeiro antes: o aviso no celular (o Agora da tela mostra os 7 dias)."""
    until_days = number("devolver_dias") if until_days is None else until_days
    with store.STORE.lock:
        with_ = [(p[2], {**it, "devolver": p[1]}) for it in enabled.visible_data(consumables=False)[1] for p in [return_due_date(it, today)]
               if p and p[0] == "devolver" and p[2] <= until_days]
        return json.loads(json.dumps(sorted(with_, key=lambda x: (x[0], text.fold(x[1].get("name") or "")))))


def return_notice(items, today, test: bool = False) -> dict:
    """O aviso: "Fone: dá para devolver até amanhã.", que abre a ficha; com mais de um, "Dá para devolver: Fone até hoje e …", que
    abre o Agora."""
    def when(it):
        n = (date.fromisoformat(it["devolver"]) - today).days
        return "até hoje" if n == 0 else "até amanhã" if n == 1 else f"até {dates.br_day(it['devolver'])}"
    name = lambda it: " ".join(str(it.get("name") or "").split())[:60] or "Sem nome"  # noqa: E731
    base, n = notify.ingress_path(), len(items)
    if n == 1:
        msg = f"{name(items[0])}: dá para devolver {when(items[0])}."
    else:
        names = [f"{name(it)} {when(it)}" for it in items[:WARRANTY_NAMES]] + ([f"mais {n - WARRANTY_NAMES}"] if n > WARRANTY_NAMES else [])
        msg = f"Dá para devolver: {', '.join(names[:-1])} e {names[-1]}."
    link = f"{base}/i/{items[0]['id']}" if n == 1 and items[0].get("id") else f"{base}/agora"
    return {"title": "InventarIA · 📦 Devolução" + (" (teste)" if test else ""), "message": msg, "link": link if base else None}


def send_return_notice(items, today, who: str | None = None, test: bool = False) -> int:
    phones = notify.news_phones(who) if who else notify.phones_of(warranty_for())
    data = {"tag": f"inventaria-devolver-{'teste' if test else today.isoformat()}", "group": "inventaria", "channel": "Garantias", "notification_icon": "mdi:tag-outline"}
    return notify.ha_notify(phones, return_notice(items, today, test), data, "aviso de devolução")


def send_warranty_notice(items, today, who: str | None = None, test: bool = False) -> int:
    """Manda para quem recebe (garantia_para) ou, no Testar, para uma pessoa. Devolve quantos celulares."""
    phones = notify.news_phones(who) if who else notify.phones_of(warranty_for())
    # uma mensagem por dia no celular: a de hoje não apaga a de ontem
    data = {"tag": f"inventaria-garantias-{'teste' if test else today.isoformat()}", "group": "inventaria", "channel": "Garantias", "notification_icon": "mdi:tag-outline"}
    return notify.ha_notify(phones, warranty_notice(items, today, test), data, "aviso de garantia")


def r_warranties_notify_test(h, query):
    """Testar no meu celular, embaixo do Avisar a garantia que vence e do Avisar o prazo de devolver (só com ele, o dele)."""
    today = news.news_today()
    if give_back_notice() and not warranty_notice_text():
        example = {"id": "", "name": "Fone de exemplo", "devolver": (today + timedelta(days=number("devolver_dias"))).isoformat()}
        h.send_json({"ok": True, "sent": send_return_notice([example], today, who=notify.screen_person(h)["id"], test=True)})
        return
    example = {"id": "", "name": "Geladeira de exemplo", "warranty": (today + timedelta(days=number("garantia_dias"))).isoformat()}
    h.send_json({"ok": True, "sent": send_warranty_notice([example], today, who=notify.screen_person(h)["id"], test=True)})


def _once_a_day(file, logo, until, send, now) -> int:
    """Uma vez por dia, a partir do horário: os itens do logo(hoje) que ninguém avisou, numa mensagem só (manda). Sem mandar (o Home
    Assistant fora do ar), nada é marcado, e o próximo tique tenta de novo. Devolve quantos foram na mensagem."""
    if not warranty_for() or store.STORE.bad or now.strftime("%H:%M") < warranty_time():
        return 0
    today, day = now.date(), now.date().isoformat()
    est = files.read_json_ok(file, {})
    if isinstance(est, dict) and est.get("dia") == day:
        return 0

    def notified(est):
        return est["avisadas"] if isinstance(est, dict) and isinstance(est.get("avisadas"), dict) else {}
    new_list = [it for _n, it in logo(today) if notified(est).get(it["id"]) != it[until]]
    if new_list:
        send(new_list, today)
    with WARRANTIES_LOCK:
        already = {k: v for k, v in notified(files.read_json_ok(file, {})).items() if isinstance(v, str) and v >= day}  # a que já acabou não volta para a lista
        files.write_json_atomic(file, {"dia": day, "avisadas": {**already, **{it["id"]: it[until] for it in new_list}}})
    return len(new_list)


def warranties_tick(now: datetime | None = None) -> int:
    """As garantias que entraram nos dias de antecedência que a casa escolheu."""
    now = now or datetime.combine(news.news_today(), datetime.now().time())
    return _once_a_day(WARRANTIES_FILE, lambda day: sensors.warranties_logo(day, number("garantia_dias")), "warranty", send_warranty_notice, now) if warranty_notice_text() else 0


def return_tick(now: datetime | None = None) -> int:
    """O que só dá para devolver nos próximos dias que a casa escolheu."""
    now = now or datetime.combine(news.news_today(), datetime.now().time())
    return _once_a_day(RETURN_FILE, return_logo, "devolver", send_return_notice, now) if give_back_notice() else 0


def warranties_loop():
    while True:
        time.sleep(settings.NEWS_TICK)
        for tick, name in ((warranties_tick, "garantia"), (return_tick, "devolução"), (pending_notices.waiting_tick, "recall e novidades")):
            try:
                tick()
            except settings.ApiError as e:
                settings.log.info("aviso de %s: %s", name, e.msg)
            except Exception:  # noqa: BLE001
                settings.log.exception("aviso de %s", name)
