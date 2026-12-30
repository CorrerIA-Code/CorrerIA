"""Rotas: as novidades e as pesquisas da IA."""
from shared import people_colors

from ai import requests_inventaria as requests, web_photos
from integrations import notify, web_pages
from services import computer_apps, features, market_price, news, news_batch, news_settings, opinion, phone_apps
import settings


def r_news_start(h, query):
    h.send_json(news.news_job_start(h.read_body()), 202)


def r_news_status(h, jid, query):
    job = web_photos.web_job(jid)
    h.send_json({"stage": job["stage"], "msg": job["msg"], "news": job.get("news"), "progress": job.get("progress"), "summary": job.get("summary")})


def r_news_overview(h, query):
    news_settings.need_news_on()
    iid, pkg = (query.get("item") or [""])[0], (query.get("pacote") or [""])[0]  # Pacote, as de um app só
    h.send_json(news.news_of(iid) if iid else news.app_news_of(pkg) if pkg else news_batch.news_overview())


def r_news_clear(h, query):
    iid = (query.get("item") or [""])[0]  # As de um equipamento só (Apagar, na janela dele)
    pkg = (query.get("pacote") or [""])[0]  # As de um app só
    if pkg:
        return h.send_json(news.app_news_dismiss(pkg))
    h.send_json(news.news_dismiss(iid) if iid else news.news_clear((query.get("so") or [""])[0]))  # So=itens ou so=apps
    return None


def r_news_all(h, query):
    body = h.read_body()
    h.send_json(news_batch.news_batch_start(so=str(body.get("so") or ""), items=body.get("itens"), all_items=body.get("todos") is True), 202)


def r_news_people(h, query):
    me = notify.my_person(h.headers.get("X-Remote-User-Id") or "")
    # A cor de cada pessoa vem do CronologIA (o `pessoas` do integracao.json de lá), achada pelo nome; sem achar, sem cor
    colors = people_colors.read(settings.CRONOLOGIA_FILE)
    h.send_json({"people": [{"id": p["id"], "name": p["name"], "phone": bool(p["phones"]), "eu": bool(me and me["id"] == p["id"]),
                             **({"cor": c} if (c := people_colors.color_of(p["name"], colors)) else {})} for p in notify.news_people()]})


def r_news_notify_test(h, query):
    body = h.read_body()
    who = str(body.get("who") or news_settings.news_notify_target())
    if who == "eu":  # Testar no meu celular: o de quem está na tela
        who = notify.screen_person(h)["id"]
    if not news_settings.WHO_RE.fullmatch(who):
        raise settings.ApiError(400, "Escolha quem avisar.")
    h.send_json({"ok": True, "sent": notify.send_news_notice(2, who, test=True)})


def r_rec_get(h, query):
    requests.need_ai_on()
    h.send_json(features.rec_of((query.get("item") or [""])[0]))


def r_rec_start(h, query):
    h.send_json(features.rec_job_start(h.read_body()), 202)


def r_rec_status(h, jid, query):
    job = web_photos.web_job(jid)
    h.send_json({"stage": job["stage"], "msg": job["msg"], "rec": job.get("rec"), "progress": job.get("progress"), "summary": job.get("summary")})


def r_par_get(h, query):
    h.send_json(opinion.par_of(opinion.par_item((query.get("item") or [""])[0])["id"]))


def r_par_start(h, query):
    h.send_json(opinion.par_job_start(h.read_body()), 202)


def r_par_status(h, jid, query):
    job = web_photos.web_job(jid)
    h.send_json({"stage": job["stage"], "msg": job["msg"], "parecer": job.get("parecer"), "progress": job.get("progress"), "summary": job.get("summary")})


def r_par_all(h, query):
    h.send_json(opinion.par_overview())


def r_par_batch(h, query):
    h.send_json(opinion.par_batch_start(h.read_body()), 202)


def r_rec_del(h, query):
    # ?todos=1: os de todos os eletrônicos; senão, os do item
    h.send_json(features.rec_clear() if (query.get("todos") or [""])[0] == "1" else features.rec_dismiss((query.get("item") or [""])[0]))


def r_par_del(h, query):
    h.send_json(opinion.par_clear() if (query.get("todos") or [""])[0] == "1" else opinion.par_dismiss((query.get("item") or [""])[0]))


def r_rec_all_get(h, query):
    h.send_json(features.rec_overview())


def r_grocery_get(h, query):
    h.send_json(market_price.market_of(market_price.market_item((query.get("item") or [""])[0])["id"]))


def r_grocery_start(h, query):
    h.send_json(market_price.market_job_start(h.read_body()), 202)


def r_grocery_status(h, jid, query):
    job = web_photos.web_job(jid)
    h.send_json({"stage": job["stage"], "msg": job["msg"], "mercado": job.get("mercado"), "progress": job.get("progress"), "summary": job.get("summary")})


def r_grocery_all(h, query):
    h.send_json(market_price.market_overview())


def r_grocery_batch(h, query):
    h.send_json(market_price.market_batch_start(h.read_body()), 202)


def r_grocery_del(h, query):
    h.send_json(market_price.market_clear() if (query.get("todos") or [""])[0] == "1" else market_price.market_dismiss((query.get("item") or [""])[0]))


def r_news_app_start(h, query):
    h.send_json(phone_apps.app_news_job_start(h.read_body()), 202)


def r_news_seen(h, query):
    h.send_json(news.news_seen(h.read_body()))


def r_news_app_remove(h, query):
    h.send_json(phone_apps.app_remove((query.get("pacote") or [""])[0]))


def r_news_app_rename(h, query):
    h.send_json(phone_apps.app_rename(h.read_body()))


def r_news_app_choice(h, query):
    h.send_json(phone_apps.app_choice(h.read_body()))


def r_news_apps_read(h, query):
    h.send_json(phone_apps.read_phone_apps(h.read_body()))


def r_news_apps_add(h, query):
    h.send_json(phone_apps.apps_add(h.read_body(), h.headers.get("X-Remote-User-Id") or ""))


def r_news_pc_add(h, query):
    h.send_json(computer_apps.pc_new(h.read_body()))


def r_news_pc_read(h, query):
    h.send_json(computer_apps.read_pc(h.read_body()))


def r_news_pc_append(h, query):
    h.send_json(computer_apps.pc_add(h.read_body()))


def r_news_cancel(h, jid, query):
    job = web_pages.WEB_JOBS.get(jid)
    if job:
        job["cancelled"] = True
        web_pages.WEB_JOBS.pop(jid, None)
    h.send_json({"ok": True})
