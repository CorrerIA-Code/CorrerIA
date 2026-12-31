"""A conferência de recall sozinha, e o aviso."""
import json
import time
from datetime import datetime, timedelta

from ai import web_search
from data import files, store
from integrations import notify
from services import enabled, manual_recall, news_settings, pending_notices
import settings

# -- o aviso de um recall novo, no celular de quem recebe (o componente da família, como o das Novidades). O mesmo item nunca recebe dois:
# nem o mesmo recall duas vezes (busca.recall_novo), nem este e o de um recall das Novidades (avisos_itens no busca.json, RECALL_NOTICE_DAYS)
def recall_notified(src: str, now: datetime | None = None) -> set[str]:
    """Os itens que receberam o aviso de um recall por `de` (recall ou novidades) nos últimos RECALL_NOTICE_DAYS."""
    now = now or datetime.now()
    out = set()
    for iid, v in (manual_recall.search_state().get("avisos_itens") or {}).items():
        q = web_search._when((v or {}).get("em")) if isinstance(v, dict) else None
        if q and v.get("de") == src and now - q <= timedelta(days=manual_recall.RECALL_NOTICE_DAYS):
            out.add(iid)
    return out


def recall_mark_notified(ids, src: str, now: datetime | None = None):
    ids = [str(x) for x in ids if x]
    if not ids:
        return
    at = (now or datetime.now()).isoformat(timespec="seconds")
    with manual_recall.SEARCH_LOCK:
        est = manual_recall.search_state()
        av = est.get("avisos_itens") if isinstance(est.get("avisos_itens"), dict) else {}
        for iid in ids:
            av[iid] = {"em": at, "de": src}
        for stale in sorted(av, key=lambda k: str((av[k] or {}).get("em") or ""))[:-500]:
            del av[stale]
        est["avisos_itens"] = av
        files.write_json_atomic(manual_recall.SEARCH_FILE, est)


def recall_notice(name: str, summary: str, iid: str = "", test: bool = False) -> dict:
    """O aviso: "Geladeira: Risco no compressor…", que abre a página do item (o teste abre os Gráficos, com os Recalls)."""
    base = notify.ingress_path()
    link = (f"{base}/i/{iid}" if iid else f"{base}/graficos") if base else None
    msg = f"{name}: {summary or 'o fabricante chamou este modelo de volta.'}"
    return {"title": "InventarIA · ⚠️ Recall" + (" (teste)" if test else ""), "message": msg[:600], "link": link}


def send_recall_notice(name: str, summary: str, iid: str = "", who: str | None = None, test: bool = False) -> int:
    """Manda o aviso de recall para quem recebe (recall_para) ou, no Testar, para uma pessoa. Devolve quantos celulares."""
    phones = notify.news_phones(who) if who else notify.phones_of(manual_recall.recall_for())
    data = {"tag": f"inventaria-recall-{iid or 'teste'}", "group": "inventaria", "channel": "Recalls", "notification_icon": "mdi:tag-outline"}
    return notify.ha_notify(phones, recall_notice(name, summary, iid, test), data, "aviso de recall")


def recall_check(now: datetime | None = None) -> int:
    """A conferência de recall (a cada N dias, no horário): os itens com marca e modelo cuja resposta passou do A cada (ou nunca conferidos), um por
    marca e modelo, até N buscas por mês (as que deram erro também contam). Sem erro, ela fica como feita (recall_ultima); o recall novo vai para
    o celular de quem recebe. Devolve quantas deram certo."""
    if not manual_recall.recall_enabled():
        return 0
    now = now or datetime.now()
    month = now.strftime("%Y-%m")
    with manual_recall.SEARCH_LOCK:
        est = manual_recall.search_state()
    done = int(((est.get("meses") or {}).get(month)) or 0)
    with store.STORE.lock:
        _rooms, pat = enabled.visible_data(consumables=False)
        pat = json.loads(json.dumps([i for i in pat if i.get("brand") and i.get("model")]))
    correct, error, new_ones = 0, False, []
    for it in web_search.to_check(pat, est, now, manual_recall.recall_max() - done, news_settings.leeway_days(manual_recall.recall_every())):
        k = web_search.key_of(it.get("brand"), it.get("model"))
        with manual_recall.SEARCH_LOCK:
            est = manual_recall.search_state()
            before = (est.get("cache") or {}).get(k)
            months = est.setdefault("meses", {})
            months[month] = int(months.get(month) or 0) + 1
            for stale in sorted(months)[:-12]:
                del months[stale]
            files.write_json_atomic(manual_recall.SEARCH_FILE, est)
        try:
            out = manual_recall.search_manual(it, once_more=True, now=now)
        except settings.ApiError as e:
            settings.log.info("conferência de recall: %s", e.msg)
            error = True
            break  # o limite, a central: tenta de novo daqui a 6 horas
        correct += 1
        with manual_recall.SEARCH_LOCK:
            est = manual_recall.search_state()
            if web_search.recall_new(est, k, before, out.get("r") or {}):
                new_ones.append((k, (out.get("r") or {}).get("recall") or {}))
            files.write_json_atomic(manual_recall.SEARCH_FILE, est)
    if not error:
        with manual_recall.SEARCH_LOCK:
            est = manual_recall.search_state()
            est["recall_ultima"] = now.isoformat(timespec="seconds")
            files.write_json_atomic(manual_recall.SEARCH_FILE, est)
    if new_ones and manual_recall.recall_notice_text() and manual_recall.recall_for():
        recall_notify(new_ones, pat, now)
    return correct


def recall_notify(new_ones, items, now: datetime | None = None) -> int:
    """Um aviso por recall novo, com o nome do item (e dos iguais a ele) e o resumo; fica de fora o item que o recall das
    Novidades já avisou. Devolve quantos avisos foram."""
    already = recall_notified("novidades", now)
    n = 0
    for k, rec in new_ones:
        target = [i for i in items if web_search.key_of(i.get("brand"), i.get("model")) == k]
        if not target or all(i["id"] in already for i in target):
            continue
        names = [i["name"] for i in target]
        name = names[0] if len(names) == 1 else f"{', '.join(names[:-1])} e {names[-1]}"
        try:
            send_recall_notice(name, str(rec.get("resumo") or ""), target[0]["id"])
        except settings.ApiError as e:
            settings.log.warning("aviso de recall: %s", e.msg)
            pending_notices.keep_waiting("recall", name, str(rec.get("resumo") or ""), [i["id"] for i in target])
            continue
        recall_mark_notified([i["id"] for i in target], "recall", now)
        n += 1
    return n


def recall_right_away(now: datetime) -> bool:
    """Está na hora da conferência de recall? A cada N dias, no horário (hora local): N dias depois do dia da última que
    terminou, a partir do horário; nunca feita, hoje a partir do horário. Depois de uma tentativa, espera 6 horas."""
    if not manual_recall.recall_enabled() or store.STORE.bad:
        return False
    est = manual_recall.search_state()
    tent = web_search._when(est.get("recall_tentativa"))
    if tent and now - tent < timedelta(hours=6):
        return False
    h, m = (int(x) for x in manual_recall.recall_hour().split(":"))
    last = web_search._when(est.get("recall_ultima"))
    day = (last.date() + timedelta(days=manual_recall.recall_every())) if last else now.date()
    return now >= datetime(day.year, day.month, day.day, h, m)


def recall_tick(now: datetime | None = None) -> int:
    """Na hora: marca a tentativa e confere."""
    now = now or datetime.now()
    if not recall_right_away(now):
        return 0
    with manual_recall.SEARCH_LOCK:
        est = manual_recall.search_state()
        est["recall_tentativa"] = now.isoformat(timespec="seconds")
        files.write_json_atomic(manual_recall.SEARCH_FILE, est)
    return recall_check(now)


def recall_loop():
    while True:
        time.sleep(manual_recall.RECALL_TICK)
        try:
            recall_tick()
        except Exception:  # noqa: BLE001
            settings.log.exception("conferência de recall")
