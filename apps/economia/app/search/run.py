"""Uma busca inteira, do começo ao fim."""
import time

from ai import requests_economia as requests, search_prompts, usage
from data import config, files as data_files
from flyers import store_site, weekly
from helpers import dates, text_economia as text
from matching import vocabulary
from search import focused, merge, queue, results, silent_stores, without_ai
from services import options, price_drop, shopping_list
import settings
import state
from stores import find, map as map_mod, names, region, site_age, sites as sites_mod, turns
import contextlib


def fetch():
    cfg = config.raw_config()
    cats = [c for c in (cfg.get("categorias") or list(settings.CATEGORIES)) if c in settings.CATEGORIES]
    my_own = state.SEARCH.get("vez")  # A vez desta busca (a que passou do tempo não solta a da seguinte)
    state.SEARCH.update({"rodando": True, "erro": None, "avisos": [], "atual": 0, "total": len(cats), "etapa": None, "chamadas_ia": None})
    right = False
    try:
        if not cfg.get("cep"):
            raise settings.SearchError("Salve o CEP em Configurações › Casa antes de buscar.")
        if search_prompts.no_place_to_fetch(cfg):
            raise settings.SearchError(search_prompts.NO_ONLINE_STORE)
        with merge._blend_lock:  # daqui em diante, o encarte por foto juntado fica anotado para o fim da busca
            merge._BLENDS_IN_SEARCH.clear()
            previous = data_files.read_json(settings.OFFERS, {}) or {}
        old = {c.get("id"): c for c in (previous.get("categorias") or []) if isinstance(c, dict)}
        new_list, partials, failures = [], [], []
        report = {"categorias": {}, "sem_preco": [], "falhas": []}
        usage._local_usage.calls = 0
        silent_stores.reset_query()
        had = any(isinstance(i, dict) and i.get("precos") for i in previous.get("lista") or [])
        ia = options.is_ai_enabled(cfg)
        # primeiro o que não gasta IA: site das lojas, Shopee e folhetos guardados
        state.SEARCH.update({"etapa": "mercados da região", "total": 0})
        try:
            region.region_groceries(cfg)
        except Exception as e:  # noqa: BLE001
            settings.log(f"mercados da região: {e}")
        state.SEARCH.update({"etapa": "lojas no mapa", "total": 0})  # antes dos sites: na primeira busca, é o mapa que diz de quais lojas
        try:
            map_data = map_mod.map_stores(cfg, cats)
        except Exception as e:  # noqa: BLE001
            map_data = {}
            settings.log(f"mapa: {e}")
        map_notice = map_mod.silent_notice(cfg, cats, map_data)
        state.SEARCH.update({"etapa": "sites das lojas", "total": 0})
        scripts, rel_s, already = without_ai.search_scripts(cfg, cats, read_flyers=ia)
        report.update(rel_s)
        if not ia:  # sem IA: junta o que veio dos sites e o mapa ao resultado anterior
            if silent_stores._nobody_replied(scripts):  # Nada a trocar, e a data da última busca continua a de antes
                raise settings.SearchError("As lojas não responderam. Os preços de antes continuam." if had else queue.DID_NOT_REPLY)
            merge.blend_result(scripts, cfg, report, map_data, full=True)
            state.SEARCH["chamadas_ia"] = 0
            state.SEARCH["avisos"] = silent_stores._silent_notice(had) + turns.notice() + map_notice
            if not scripts:
                state.SEARCH["avisos"] = ["Nenhum site trouxe preço agora" + ("; as lojas foram atualizadas pelo mapa." if map_data and not map_notice else "."), *map_notice]
            settings.log("busca sem IA: " + (", ".join(rel_s) or "nenhum site trouxe preço") + (", mapa atualizado" if map_data and not map_notice else ""))
            right = True
            return
        cfg_ia = dict(cfg, _ja_tenho=already, _mapa=map_data)
        state.SEARCH["total"] = len(cats)
        teste_web = []  # O teste rápido da busca na web, uma vez só, quando a IA diz que não buscou
        for i, cat_id in enumerate(cats, 1):
            state.SEARCH.update({"atual": i, "etapa": settings.CATEGORIES[cat_id]["nome"].lower()})
            if cat_id == "online" and not search_prompts.online_via_ai(cfg):
                continue  # nenhuma loja marcada, ou só as que já vieram pela API
            settings.log(f"buscando {cat_id}")
            try:
                try:
                    cat, partial = results.normalize(cat_id, requests.call_ai_task(usage.task_ai("busca"), search_prompts.instructions_for(cat_id, cfg_ia)), cfg)
                except settings.QuotaError:
                    state.SEARCH["etapa"] = settings.CATEGORIES[cat_id]["nome"].lower() + " (a IA pediu uma pausa, tentando de novo em 1 minuto)"
                    settings.log("cota da IA: esperando 60 s")
                    time.sleep(settings.QUOTA_WAIT)
                    state.SEARCH["etapa"] = settings.CATEGORIES[cat_id]["nome"].lower()
                    cat, partial = results.normalize(cat_id, requests.call_ai_task(usage.task_ai("busca"), search_prompts.instructions_for(cat_id, cfg_ia)), cfg)
            except settings.SearchError as e:
                if isinstance(e, settings.QuotaError):
                    raise
                error, once_more = str(e), None
                if "não usou a busca na web" in error:
                    # a IA disse que não tem busca: o teste rápido confirma. Com a busca funcionando, pergunta de novo uma
                    # vez; sem resposta outra vez, fica o resultado anterior desta categoria. Sem a busca, para com o aviso
                    if not teste_web:
                        teste_web.append(requests.testar_ia("busca").get("ok") is True)
                    if not teste_web[0]:
                        raise
                    settings.log(f"{cat_id}: a IA respondeu que não buscou, mas o teste da busca na web passou; pergunto de novo")
                    try:
                        once_more = results.normalize(cat_id, requests.call_ai_task(usage.task_ai("busca"), search_prompts.instructions_for(cat_id, cfg_ia)), cfg)
                    except settings.QuotaError:
                        raise
                    except settings.SearchError:
                        error = "a IA não trouxe nada da busca na web desta vez"
                elif any(t in error for t in ("Falta uma IA", "não tem acesso", "não tem permissão", "assistente de conversa")):
                    raise
                if once_more is None:
                    failures.append(f"{settings.CATEGORIES[cat_id]['nome']}: {error}")
                    report["categorias"][cat_id] = {"ok": False, "erro": error[:200]}
                    if cat_id in old:
                        new_list.append(old[cat_id])
                    continue
                cat, partial = once_more
            new_list.append(cat)
            partials.append(partial)
            report["categorias"][cat_id] = {"ok": True, "ofertas": len(cat["ofertas"]), "lojas": len(cat["lojas"]),
                                               "precos": sum(len(v["precos"]) for v in partial.values())}
        all_failed = not new_list or len(failures) == len(cats)
        # O que não deu para conferir agora (a loja que não respondeu, a categoria em que a IA falhou) continua como estava
        no_ai = [c for c, r in report["categorias"].items() if not r["ok"]]
        stays, stale_items = merge._what_stays(previous, old, cats, no_ai, set(shopping_list.list_names(cfg)))
        partials.insert(0, stays)
        if scripts:  # por último: o preço do site da loja vale mais que o que a busca na web achou
            all_failed = all_failed and silent_stores._nobody_replied(scripts)
            focused.merge_focused(new_list, partials, scripts)
        focused.merge_focused(new_list, partials, stale_items)
        if map_data:
            find.apply_map(new_list, map_data, cfg)
        # lojas que a busca acabou de achar (ainda não estavam no resultado anterior): o folheto delas também
        already_seen_list = {text.norm(x["loja"]) for x in report.get("folhetos") or []}
        new_stores = [l for l in weekly.flyer_stores(cfg, cats, new_list, already) if text.norm(l["nome"]) not in already_seen_list]
        if new_stores:
            try:
                fo2, st2 = weekly.search_flyers(cfg, new_stores)
            except Exception as e:  # noqa: BLE001
                fo2, st2 = [], {}
                settings.log(f"folhetos: {e}")
            if fo2:
                focused.merge_focused(new_list, partials, fo2)
                all_failed = False
            weekly.merge_flyer_status(report, st2)
        flyer = {text.norm(x["loja"]) for x in report.get("folhetos") or [] if x.get("ofertas")} | {text.norm(n) for v in already.values() for n in v}
        ignore_ids = set((cfg.get("lojas") or {}).get("ignorar") or [])
        sites = [a for a in ((cfg.get("lojas") or {}).get("adicionar") or [])
                 if isinstance(a, dict) and text.url_ok(a.get("site")) and a.get("categoria") in cats and text.clipped_text(a.get("nome"), 60)
                 and text.norm(text.clipped_text(a["nome"], 60).split(",")[0]) not in flyer and not names.ignored_store(a["nome"], a["categoria"], ignore_ids)]
        state.SEARCH["total"] = len(cats) + len(sites)
        for j, store in enumerate(sites, 1):
            store = {"nome": text.clipped_text(store["nome"], 60).split(",")[0].strip(), "site": store["site"], "categoria": store["categoria"]}
            state.SEARCH.update({"atual": len(cats) + j, "etapa": "encarte de " + store["nome"]})
            try:
                cat_e, partial_e = store_site.read_flyer(store, cfg)
            except settings.SearchError as e:
                failures.append(f"Encarte de {store['nome']}: {e}")
                continue
            target = next((c for c in new_list if c.get("id") == cat_e["id"]), None)
            if target is None:
                new_list.append(cat_e)
            else:
                store_site.merge_category(target, cat_e)
            partials.append(partial_e)
            all_failed = False
        # lojas do raio que a busca achou com site, mas sem nenhum preço: tenta ler o encarte do site
        with_price = {r for partial in partials for ent in partial.values() for r in list(ent["precos"]) + [t["rede"] for t in ent["tamanhos"]]}
        manuals = {text.norm(l["nome"]) for l in sites} | flyer
        ignore = set((cfg.get("lojas") or {}).get("ignorar") or [])
        try:
            radius = float(cfg.get("raio_km") or 2)
        except (TypeError, ValueError):
            radius = 2.0
        auto = []
        for c in new_list:
            if c.get("id") not in cats or c.get("id") == "online":
                continue
            name_list = {r["id"]: r["nome"] for r in c.get("redes") or []}
            offered = {o["rede"] for o in c.get("ofertas") or []}
            for l in c.get("lojas") or []:
                rid = l.get("rede")
                d = l.get("distancia_km")
                if (text.url_ok(l.get("site")) and rid not in offered and rid not in with_price and rid not in ignore
                        and (d is None or d <= radius) and text.norm(name_list.get(rid, "")) not in manuals):
                    auto.append((c, l, name_list.get(rid, rid)))
        for c, l, name in auto[:options.read_limit("encartes_busca", cfg) or None if options.option("encartes_auto", cfg) else 0]:
            state.SEARCH.update({"etapa": "encarte de " + name})
            try:
                cat_e, partial_e = store_site.read_flyer({"nome": name, "site": l["site"], "categoria": c["id"]}, cfg)
            except settings.SearchError as e:
                l["site_sem_encarte"] = True
                settings.log(f"encarte automático de {name}: {e}")
                continue
            if not cat_e["ofertas"] and not partial_e:
                l["site_sem_encarte"] = True
                continue
            store_site.merge_category(c, cat_e)
            partials.append(partial_e)
            l["encarte_auto"] = True
            l["fontes"] = sorted(set(l.get("fontes") or []) | {"Encarte"})
        item_list = results.merge_categories(partials, results.list_departments(cfg))
        if all_failed:
            if silent_stores.SILENT_STORES and failures:
                raise settings.SearchError("As lojas e a IA não responderam. " + ("Os preços de antes continuam." if had else "Tente de novo."))
            raise settings.SearchError(failures[0] if failures else "A busca não trouxe resultados.")
        # itens que ninguém achou: uma pergunta só sobre eles
        still_missing, left_out = [n for n in shopping_list.list_names(cfg) if n not in item_list], []
        if still_missing and options.option("itens_sem_preco", cfg):
            state.SEARCH.update({"etapa": f"{len(still_missing)} item(ns) sem preço"})
            try:
                focused.merge_focused(new_list, partials, focused.focused_search(cfg, still_missing, cats))
                item_list = results.merge_categories(partials, results.list_departments(cfg))
                left_out = focused.left_out_notice(cfg, still_missing, cats)
            except settings.SearchError as e:
                settings.log(f"busca dos itens sem preço: {e}")
        with merge._blend_lock:
            # o encarte por foto lido enquanto a busca rodava (já gravado pelo blend_result) entra também: senão, o resultado dela
            # apagaria o dele
            if merge._BLENDS_IN_SEARCH:
                focused.merge_focused(new_list, partials, merge._BLENDS_IN_SEARCH)
                merge._BLENDS_IN_SEARCH.clear()
                item_list = results.merge_categories(partials, results.list_departments(cfg))
            report["sem_preco"] = [n for n in shopping_list.list_names(cfg) if n not in item_list]
            report["sugestoes"] = vocabulary.suggestions_for(report["sem_preco"])
            report["falhas"] = failures
            report["chamadas_ia"] = usage._local_usage.calls
            state.SEARCH["chamadas_ia"] = usage._local_usage.calls
            sites_mod.mark_sources(new_list)
            usual = results.usual_prices()
            offer_items = [results.item_offers(p, v, usual) for p, v in item_list.items()]
            results.save_similar_items(offer_items)
            data_files.write_json(settings.OFFERS, {
                "versao": 2, "gerado_em": dates.now(), "origem": "ia_home_assistant",
                "lista": offer_items,
                "categorias": new_list,
                "relatorio": report,
            })
        state.SEARCH["avisos"] = (["Algumas buscas falharam e mantive o resultado anterior: " + " | ".join(failures)] if failures else []) + silent_stores._silent_notice(had) + turns.notice() + left_out + map_notice
        settings.log(f"busca concluída com {usage._local_usage.calls} chamada(s) de IA" + (f"; sem preço: {', '.join(report['sem_preco'])}" if report["sem_preco"] else ""))
        right = True
    except settings.SearchError as e:
        state.SEARCH["erro"] = str(e)
        settings.log(f"busca falhou: {e}")
    except Exception as e:  # noqa: BLE001
        state.SEARCH["erro"] = settings.with_reason(settings.SEARCH_FAILED, e)
    finally:
        with merge._blend_lock:
            merge._BLENDS_IN_SEARCH.clear()
        with contextlib.suppress(OSError):
            vocabulary.write_vocab()
        if right:
            _search_sites()
        queue._release(my_own)
        if right:
            try:
                price_drop.notify_what_dropped()
            except Exception as e:  # noqa: BLE001  (o aviso nunca atrapalha a busca)
                settings.log(f"Aviso do que baixou de preço: {e}")


def _search_sites(items=None):
    """No fim da busca, antes de a página ler o resultado e do aviso do que baixou: desde quando existe o site de cada loja
    da internet que apareceu (com `itens`, só os deles)."""
    try:
        site_age.check_sites(items=items)
    except Exception as e:  # noqa: BLE001  (nunca atrapalha a busca)
        settings.log(f"sites das lojas: {e}")
