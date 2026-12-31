"""Conferir as novidades de todos, na mão ou sozinho."""
import secrets
import threading
import time
from datetime import datetime, timedelta

from ai import requests_inventaria as requests, usage, web_photos
from data import files, restore, store
from helpers import dates, text_inventaria as text
from integrations import notify, web_pages
from services import computer_apps, features, news, news_settings, pending_notices, phone_apps, recall_alerts
import settings


def news_overview() -> dict:
    """O que a aba Novidades mostra: as categorias, quem a IA escolheu, o que já foi conferido e a conferência em andamento."""
    d = news.news_read()
    ids = {i["id"]: i for i in store.STORE.data["items"]}
    cats = news.news_cats()
    tri = {k: v for k, v in d["triagem"].items() if k in ids and isinstance(v, dict) and v.get("sig") == news.item_sig(ids[k])}
    job = next((dict(id=j, stage=v["stage"], msg=v["msg"], progress=v.get("progress"), summary=v.get("summary"))
                for j, v in web_pages.web_jobs() if v.get("kind") == "lote" and v["stage"] == "busy"), None)
    groups = {i["id"]: news.news_group_key(i) for i in store.STORE.data["items"] if i.get("cat") in cats or i["id"] in d["itens"]}
    return {"cats": cats, "triagem": {k: bool(v.get("conferir")) for k, v in tri.items()}, "grupos": groups,
            "pendentes": sum(1 for i in store.STORE.data["items"] if i.get("cat") in cats and i["id"] not in tri),
            "itens": {k: {"at": v.get("at"), "news": v.get("news")} for k, v in d["itens"].items() if k in ids and isinstance(v, dict)},
            "ultima": d.get("ultima"), "job": job, "apps": phone_apps.apps_overview() if phone_apps.apps_enabled() else None,
            "pc": computer_apps.pc_overview() if computer_apps.pc_enabled() else None, "novas": news.unread_news()}


def triage_prompt(items: list[dict]) -> str:
    cats = store.STORE.cat_map()
    lines = [f"{i['id']}: {i['name']}" + (f" — {' '.join(str(i.get('details') or '').split())[:160]}" if i.get("details") else "")
             + f" [{cats.get(i.get('cat'), 'Outros')}]" for i in items]
    return "\n".join([
        "Você ajuda a acompanhar as novidades dos equipamentos de uma casa no Brasil.",
        ("Para cada item abaixo, diga se vale procurar novidades na internet: atualizações de firmware ou software, modelo novo, "
        "lançamentos, recalls ou fim de suporte."),
        "Vale para eletrônicos, eletrodomésticos, aparelhos conectados, ferramentas elétricas, veículos e equipamentos com marca ou modelo.",
        ("Não vale para móveis (cama, mesa, cadeira, sofá, armário, estante), decoração, quadros, tapetes, roupa de cama, toalhas, "
        "utensílios simples (panelas, pratos, talheres), plantas, livros, roupas e coisas sem marca nem modelo."),
        "",
        "Itens (id: nome — detalhes [categoria]):",
        *lines,
        "",
        'Responda somente com um objeto JSON, sem texto antes ou depois: {"conferir": ["id", "id"]}, só com os ids em que vale procurar.',
    ])


def ai_triage(items: list[dict]) -> set[str]:
    """Os ids em que vale procurar novidades, numa pergunta à IA (sem busca na web) para cada bloco de itens."""
    chosen: set[str] = set()
    entity = requests.chat_entity()
    for k in range(0, len(items), news.TRIAGE_CHUNK):
        part = items[k:k + news.TRIAGE_CHUNK]
        prompt = triage_prompt(part)
        with usage.AiCall("triagem", "ai_task.simulado" if requests.mocked(entity) else entity, prompt) as call:
            if requests.mocked(entity):
                data = {"conferir": [i["id"] for i in part if news.MOCK_TRIAGE.search(text.fold(i["name"]))]}
                call.answer(data)
            else:
                raw = requests.ai_call_text("InventarIA: escolher equipamentos", prompt, entity, timeout=180)
                if raw is None:
                    call.result = "formato"
                    raise settings.ApiError(502, "A IA não devolveu resposta. Tente de novo.")
                call.answer(raw)
                try:
                    data = requests.extract_json(raw)
                except settings.ApiError:
                    call.result = "formato"
                    raise
        got = data.get("conferir") if isinstance(data, dict) else data
        ids = {i["id"] for i in part}
        chosen |= {str(x) for x in (got if isinstance(got, list) else []) if str(x) in ids}
    return chosen


def _news_batch_run(jid: str):
    job = web_pages.WEB_JOBS[jid]
    done = found = errors = 0
    new_ones = []  # equipamentos com alguma novidade que não estava guardada (para o aviso): (nome, ids, só recall, com recall)
    so = job.get("so") or ""  # "itens" (Só equipamentos), "apps" (Só apps) ou "" (Todas as novidades)
    # "recursos" (Só eletrônicos): os recursos dos eletrônicos que ainda não têm; Todas as novidades (não a sozinha) busca os recursos também, depois
    # das novidades
    gen = dict(news.NEWS_GEN)
    rec_done = 0
    try:
        cats = news.news_cats()
        cands = [i for i in store.STORE.sorted_items() if i.get("cat") in cats] if so in ("", "itens") else []
        d = news.news_read()
        todo_tri = [i for i in cands if (d["triagem"].get(i["id"]) or {}).get("sig") != news.item_sig(i)]
        if todo_tri:
            job["msg"] = "A IA está escolhendo os equipamentos…"
            chosen = ai_triage(todo_tri)
            if job.get("cleared"):
                return
            with news.NEWS_LOCK:
                d = news.news_read()
                for i in todo_tri:
                    d["triagem"][i["id"]] = {"sig": news.item_sig(i), "conferir": i["id"] in chosen}
                files.write_json_atomic(settings.NEWS_FILE, d)
        # sozinho, de tempos em tempos: confere de novo o que tem mais tempo que o intervalo (menos um dia de folga)
        fresh = time.time() - (news_settings.leeway_days(news_settings.news_every()) if job.get("auto") else news.NEWS_FRESH_DAYS) * 86400
        if job.get("todos"):  # O Todos confere de novo também os de há pouco
            fresh = time.time() + 1
        # os que a IA escolheu e os que a pessoa conferiu (um deixado de fora conferido pela ficha passa a ser conferido também)
        sel = [i for i in cands if (d["triagem"].get(i["id"]) or {}).get("conferir") or i["id"] in d["itens"]]

        def checked_at(i):
            at = (d["itens"].get(i["id"]) or {}).get("at")
            try:
                return datetime.fromisoformat(at).timestamp() if at else 0.0
            except (TypeError, ValueError):
                return 0.0
        groups = {}  # o mesmo equipamento em vários cômodos: uma busca só
        for i in sel:
            groups.setdefault(news.news_group_key(i), []).append(i)
        todo = []
        for members in groups.values():
            best = max(members, key=checked_at)
            if checked_at(best) < fresh:
                todo.append(members)
                continue
            late = [m for m in members if checked_at(m) < fresh]  # um já conferido na semana: os outros ganham o mesmo resultado
            if late:
                with news.NEWS_LOCK:
                    d2 = news.news_read()
                    src = d2["itens"].get(best["id"])
                    for m in late:
                        if src:
                            d2["itens"][m["id"]] = {**src, "sig": news.item_sig(m)}
                    files.write_json_atomic(settings.NEWS_FILE, d2)
        todo.sort(key=lambda ms: max(checked_at(m) for m in ms))
        # os apps do celular (com a opção ligada): lê o histórico dos sensores, a IA escolhe os que ainda não viu e entram
        # na mesma conferência, depois dos equipamentos, com o mesmo intervalo
        sel_apps, apps_todo, apps = [], [], {}
        if phone_apps.apps_enabled() and so in ("", "apps"):
            job["msg"] = "Lendo os apps dos celulares…"
            try:
                phone_apps.apps_collect(force=True)
            except settings.ApiError as e:
                settings.log.info("apps do celular: %s", e.msg)
            phone_apps.apps_triage_pending(job)
            phone_apps.apps_dedupe()  # Com os nomes da IA, dois pacotes do mesmo app viram um (uma busca só)
            if job.get("cleared"):
                return
            apps, d = phone_apps.apps_read()["apps"], news.news_read()
            tri_a = d["apps_triagem"]
            sel_apps = phone_apps.apps_selected(d, apps)
            app_at = lambda p: phone_apps._ts((d["apps"].get(p) or {}).get("at"))  # noqa: E731
            apps_todo = sorted((p for p in sel_apps if app_at(p) < fresh), key=app_at)
        # Os apps do computador (com a opção ligada), depois dos do celular, com o mesmo intervalo; no Escolher quais (so "pc" com os ids), os
        # escolhidos, também os conferidos há pouco
        sel_pc, pc_all, pcs = [], [], {}
        if computer_apps.pc_enabled() and so in ("", "apps", "pc"):
            pcs, dp = computer_apps.pc_read()["apps"], news.news_read()
            esc_pc = job.get("itens") if so == "pc" else None
            sel_pc = [p for p in pcs if esc_pc is None or p in esc_pc]
            pc_at = lambda p: phone_apps._ts((dp["apps"].get(p) or {}).get("at"))  # noqa: E731
            pc_all = sorted((p for p in sel_pc if esc_pc is not None or pc_at(p) < fresh), key=pc_at)
        chosen_ones = job.get("itens")
        rec_all = (features.rec_chosen(chosen_ones) if chosen_ones is not None else features.rec_pending()) if so == "recursos" \
            else features.rec_pending() if so == "" and not job.get("auto") else []
        total = len(todo) + len(apps_todo) + len(pc_all) + len(rec_all)
        job["progress"] = {"feitos": 0, "total": total, "atual": ""}
        entity = web_photos.search_entity()
        new_apps = []
        queue = [("item", ms) for ms in todo] + [("app", p) for p in apps_todo] + [("pc", p) for p in pc_all] + [("rec", ms) for ms in rec_all]
        for n, (kind, target) in enumerate(queue):
            if job.get("cancelled"):
                break
            requests.need_ai_on()
            if kind in ("item", "rec"):
                it = min(target, key=lambda m: (len(m["name"]), m["name"]))  # o nome mais curto: "Lâmpada", não "Lâmpadas"
                name = it["name"]
            elif kind == "app":
                name = phone_apps.app_name(target, apps, tri_a, d["apps_nomes"])
            else:
                name = pcs[target]["nome"]
            job["progress"] = {"feitos": n, "total": total, "atual": name}
            job["msg"] = f"Conferindo {n + 1} de {total}: {name}"
            try:
                if kind == "item":
                    res = news.ai_find_news(it["name"], " ".join(str(it.get("details") or "").split())[:300], entity)
                elif kind == "rec":
                    res = features.ai_find_rec(it["name"], " ".join(str(it.get("details") or "").split())[:300], entity)
                else:
                    res = phone_apps.ai_find_app_news(name, target, entity)
            except settings.ApiError as e:
                if usage.ai_stopped(e):
                    raise  # a cota acabou, a IA não busca na web ou a IA foi desligada: as próximas também não vão
                errors += 1
                continue
            if job.get("cleared"):  # Limpar novidades no meio: nada mais é gravado
                return
            if kind == "rec":
                if job.get("cancelled"):
                    break
                for m in target:
                    if chosen_ones is not None or not features.rec_of(m["id"]):  # os escolhidos: de novo, também os que já tinham
                        features.rec_save(m["id"], res)
                rec_done += 1
                continue
            if kind == "item":
                ids = [m["id"] for m in target]
                res = news.news_mark(news.news_before(ids), res, outside=news.news_excluded(ids))
                if res.get("novas_agora"):
                    new_ones.append((name, ids, res.get("novas_recall") == res["novas_agora"], bool(res.get("novas_recall"))))
                for m in target:
                    news.news_save_result(m["id"], res, gen["itens"])
            else:
                res = news.news_mark((news.news_read()["apps"].get(target) or {}).get("news"), res, outside=news.app_news_excluded(target))
                if res.get("novas_agora"):
                    new_apps.append(name)
                phone_apps.app_news_save(target, res, gen["apps"])
            done += 1
            found += 1 if res["novidades"] else 0
        summary = {"selecionados": len(groups) + len(sel_apps) + len(sel_pc), "conferidos": done, "com_novidades": found,
                   "em_dia": len(groups) - len(todo) + len(sel_apps) - len(apps_todo) + len(sel_pc) - len(pc_all), "erros": errors,
                   "novos": len(new_ones) + len(new_apps),
                   "recursos": rec_done, "recursos_total": len(rec_all)}
        if job.get("cleared"):
            return
        if so != "recursos":  # Só eletrônicos não é uma conferência das novidades: o Conferido de antes fica
            with news.NEWS_LOCK:
                d = news.news_read()
                d["ultima"] = {"at": dates.now_iso(), **summary}
                files.write_json_atomic(settings.NEWS_FILE, d)
        job.update(stage="done", msg="", summary=summary, progress={"feitos": done, "total": total, "atual": ""})
        if job.get("auto") and (new_ones or new_apps) and news_settings.news_notice_text() and news_settings.news_for():
            # O item que só tem recall novo e cujo recall a conferência de recall já avisou não conta de novo
            already = recall_alerts.recall_notified("recall")
            alert = [x for x in new_ones if not (x[2] and all(i in already for i in x[1]))]
            with_recall = [i for x in alert if x[3] for i in x[1]]
            try:
                if alert or new_apps:
                    notify.send_news_notice(len(alert), apps=len(new_apps))
                    recall_alerts.recall_mark_notified(with_recall, "novidades")
            except settings.ApiError as e:
                settings.log.warning("aviso das novidades: %s", e.msg)
                pending_notices.keep_waiting("novidades", len(alert), len(new_apps), with_recall)
    except settings.ApiError as e:
        msg = e.msg
        if done + rec_done:
            msg += f" O que já foi conferido ({done + rec_done}) ficou salvo."
        job.update(stage="error", msg=msg, summary={"conferidos": done, "com_novidades": found, "recursos": rec_done})
    except Exception:  # noqa: BLE001
        settings.log.exception("novidades de todos")
        job.update(stage="error", msg="Não consegui conferir agora. Tente de novo em instantes.")


def news_auto_due(now: float) -> bool:
    """Está na hora de conferir sozinho? A cada N dias, no horário (hora local): N dias depois do dia da última
    conferência que terminou, a partir do horário; nunca conferido, hoje a partir do horário. Depois de uma tentativa
    que deu erro, espera 6 horas para não gastar a IA à toa."""
    every = news_settings.news_every()
    if not every or not news_settings.news_enabled() or not requests.ai_enabled() or store.STORE.bad:  # Sem os dados, ficaria como feita sem ver nada
        return False
    d = news.news_read()

    def ts(v):
        try:
            return datetime.fromisoformat(v).timestamp() if v else 0.0
        except (TypeError, ValueError):
            return 0.0
    if now - ts(d.get("auto_tentativa")) < 6 * 3600:
        return False
    h, m = (int(x) for x in news_settings.news_hour().split(":"))
    current = datetime.fromtimestamp(now)
    last = ts((d.get("ultima") or {}).get("at") or d.get("ultima_at"))  # Limpar novidades guarda o ultima_at
    day = (datetime.fromtimestamp(last).date() + timedelta(days=every)) if last else current.date()
    return current >= datetime(day.year, day.month, day.day, h, m)


def news_auto_loop():
    while True:
        time.sleep(settings.NEWS_TICK)
        try:
            if (settings.SUPERVISOR_TOKEN or settings.AI_MOCK) and news_auto_due(time.time()):
                with news.NEWS_LOCK:
                    d = news.news_read()
                    d["auto_tentativa"] = dates.now_iso()
                    files.write_json_atomic(settings.NEWS_FILE, d)
                news_batch_start(auto=True)
        except settings.ApiError as e:
            settings.log.info("novidades sozinho: %s", e.msg)
        except Exception:  # noqa: BLE001
            settings.log.exception("novidades sozinho")


def news_batch_start(auto: bool = False, so: str = "", items=None, all_items: bool = False) -> dict:
    """A conferência de todos (so ""), só dos equipamentos ("itens") ou só dos apps ("apps", os do celular e os do computador); em Recursos
    ("recursos"), os que faltam ou, com `itens` (ids), os escolhidos. Só dos apps do computador ("pc"), todos ou, com `itens`, os escolhidos."""
    if so == "recursos":  # Pesquisas da IA › Recursos, também com as Novidades desligadas
        requests.need_ai_on()
    else:
        news_settings.need_news_on()
    if so not in ("", "itens", "apps", "pc", "recursos"):
        raise settings.ApiError(400, "Escolha o que conferir: todas as novidades, só os equipamentos, só os apps ou só os eletrônicos.")
    if so == "apps" and not phone_apps.apps_enabled() and not computer_apps.pc_enabled():
        raise settings.ApiError(409, "Ligue Apps do celular ou Apps do computador em Mais › Configurações › Opções.")
    if so == "pc" and not computer_apps.pc_enabled():
        raise settings.ApiError(409, "Ligue Apps do computador em Mais › Configurações › Opções.")
    if items is not None:
        rec = so == "recursos"
        if not rec and so != "pc":
            raise settings.ApiError(400, "Escolher quais vale só para os recursos e os apps do computador.")
        if not isinstance(items, list) or not all(isinstance(i, str) for i in items) or len(items) > 2000:
            raise settings.ApiError(400, "Mande os ids dos eletrônicos numa lista." if rec else "Mande os ids dos apps numa lista.")
        valid_items = {it["id"] for it in store.STORE.data["items"] if it.get("cat") == features.REC_BATCH_CAT} if rec else set(computer_apps.pc_read()["apps"])
        items = [i for i in dict.fromkeys(items) if i in valid_items]
        if not items:
            raise settings.ApiError(400, "Escolha pelo menos um eletrônico." if rec else "Escolha pelo menos um app.")
    if not settings.SUPERVISOR_TOKEN and not settings.AI_MOCK:
        raise settings.ApiError(503, restore.NO_API)
    with web_pages.WEB_LOCK:
        if web_pages.running_batch("lote"):
            return {"id": web_pages.running_batch("lote")}  # já tem uma conferência andando: acompanha a mesma
    web_pages.web_jobs_cleanup()
    jid = secrets.token_hex(8)
    with web_pages.WEB_LOCK:
        if web_pages.running_batch("lote"):
            return {"id": web_pages.running_batch("lote")}
        web_pages.WEB_JOBS[jid] = {"stage": "busy", "msg": "Começando…", "results": [], "at": time.time(), "kind": "lote", "auto": auto, "so": so,
                         "progress": {"feitos": 0, "total": 0, "atual": ""}, **({"itens": items} if items is not None else {}),
                         **({"todos": True} if all_items and not auto else {})}
    threading.Thread(target=_news_batch_run, args=(jid,), daemon=True).start()
    return {"id": jid}
