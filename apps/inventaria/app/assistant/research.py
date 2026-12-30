"""O que a IA pesquisa: preço de mercado, avaliações, recursos, novidades e apps."""

import json
from ai import requests_inventaria as requests
from data import store
from helpers import text_inventaria as text
from integrations import image_search
from services import computer_apps
from services import enabled
from services import features
from services import market_price
from services import news as news_mod
from services import news_batch
from services import opinion
from services import phone_apps
from routes import options
import settings
from services import repair_or_replace as conserto_m
from assistant import values_inventaria as values


def _market_price(a) -> str:
    """Preço de mercado de um item da casa ou de um bem (SerpApi ou IA), fora da trava do Store."""
    with store.STORE.lock:
        it = dict(values._find_item(a.get("id")))
        code_id = store.STORE.tag(it)
    if values._is_cons(it):
        raise values.ToolError(f"{it.get('name')} é um consumível: o Preço de mercado vale para itens da casa e bens.")
    m = {} if a.get("nova") is True else market_price.market_of(it["id"])
    new_item = not m
    if new_item:
        m = market_price.research_market(it["id"])
    out = {"item": it.get("name"), "id": it["id"], "codigo": code_id, "valor_gravado": values._num(it.get("value")),
           "pesquisado_em": (m.get("at") or "")[:10], "novo": new_item,
           **{k: m.get(k) for k in ("produto", "preco_min", "preco_medio", "preco_max", "preco_novo", "resumo", "origem") if m.get(k) not in (None, "")}}
    if m.get("fontes"):
        sources = [f for f in m["fontes"] if isinstance(f, dict) and f.get("url")]
        out["fontes"] = [f["url"] for f in sources]
        if any(f.get("cond") for f in sources):  # Os anúncios, na ordem das fontes, com a condição de cada um
            out["anuncios"] = [{"condicao": f.get("cond"), "preco": values._num(f.get("preco")), "loja": f.get("loja"), "titulo": f.get("titulo")} for f in sources]
    return values._json(out)


def _repair_or_replace(a) -> str:
    """A mesma conta da janela Consertar ou trocar?."""
    it, v = values._find_item(a.get("id")), a.get("preco_conserto")
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 < v <= 100_000_000:
        raise values.ToolError("Diga o preco_conserto em reais, maior que zero.")
    c = market_price.repair_of(it["id"], v)
    out = {"item": it.get("name"), "id": it["id"], "codigo": store.STORE.tag(it), "preco_conserto": values._num(v)}
    if c["usado"]:
        out["vale_usado"] = c["usado"]["valor"]
    if c["novo"]:
        out["um_novo_custa"], out["um_novo_pesquisado_em"] = c["novo"]["valor"], c["novo"]["em"]
    if c["idade"]:
        out["idade"] = ("" if c["idade"]["certa"] else "pelo menos ") + conserto_m.duration(c["idade"]["meses"])
    if c["garantia"]:
        out["garantia_ate"] = c["garantia"]["ate"]
    if c["servico"]:
        out["garantia_do_servico_ate"] = c["servico"]["ate"]
    if c["gasto"]:
        out["ja_gasto_em_consertos"] = c["gasto"]["valor"]
    p = c["palpite"]
    out["palpite"] = {"o_que": p["titulo"], "motivo": p["motivo"].replace("\u00a0", " ")} if p else "Sem o preço de um novo nem o valor do item, não há com o que comparar."
    return values._json(out)


def _quotas() -> str:
    """Cotas das APIs configuradas no InventarIA (sem chaves)."""
    apis = []
    if image_search.vision_key():
        c = image_search.vision_quota()
        apis.append({"nome": "Google Cloud Vision", "periodo": "mes", "usadas": c["usadas"], "limite": c["limite"], "restam": c["restam"], "real": False})
    if image_search.serpapi_key():
        c = None
        try:
            c = image_search.serpapi_account()
        except Exception:  # noqa: BLE001
            c = image_search.serpapi_status().get("cota")
        if isinstance(c, dict) and c.get("mes"):
            apis.append({"nome": "SerpApi", "periodo": "mes", "usadas": c.get("usadas", 0), "limite": c["mes"], "restam": c.get("restam", 0), "real": True})
        else:
            apis.append({"nome": "SerpApi", "periodo": "mes", "usadas": None, "limite": None, "restam": None, "real": True})
    if image_search.si5_key():
        c = image_search.si5_quota() or dict.fromkeys(("usadas", "limite", "restam"))
        apis.append({"nome": "SI5 Global (códigos de barras)", "periodo": "dia", "usadas": c["usadas"], "limite": c["limite"], "restam": c["restam"], "real": True})
    return values._json({"app": "InventarIA", "apis": apis})


def _rate(a) -> str:
    """O parecer da IA sobre um consumível (o guardado, ou um novo pela busca na web), fora da trava do Store."""
    with store.STORE.lock:
        it = values._find_item(a.get("id"))
    if not values._is_cons(it):
        raise values.ToolError(f"{it.get('name')} não é um consumível: o Avaliar com IA é dos consumíveis.")
    if not requests.ai_enabled():
        raise values.ToolError("A IA do InventarIA está desligada (Mais › Configurações › Integrações › Usar IA). Diga isso à pessoa.")
    p = {} if a.get("nova") is True else opinion.par_of(it["id"])
    new_item = not p
    if new_item:
        p = opinion.rate(it["id"])
    out = {"item": it.get("name"), "id": it["id"], "avaliado_em": (p.get("at") or "")[:10], "novo": new_item,
           **{k: p.get(k) for k in ("produto", "nota", "resumo", "fortes", "fracos", "dicas", "alternativas", "preco") if p.get(k) not in (None, "", [])}}
    if p.get("fontes"):
        out["fontes"] = [f["url"] for f in p["fontes"]]
    return json.dumps(out, ensure_ascii=False)


def _opinions(a) -> str:
    """Os pareceres guardados dos consumíveis (o que a tela Pesquisas da IA › Pareceres mostra), sem chamar a IA."""
    if not requests.ai_enabled():
        raise values.ToolError("A IA do InventarIA está desligada (Mais › Configurações › Integrações › Usar IA). Diga isso à pessoa.")
    if not enabled.consumables_enabled():
        raise values.ToolError("Os consumíveis estão desligados (Mais › Configurações › Opções › Usar consumíveis). Diga isso à pessoa.")
    with_, without = [], []
    for it in store.STORE.sorted_items():
        if not values._is_cons(it):
            continue
        p = opinion.par_of(it["id"])
        if p and (p.get("resumo") or p.get("fortes")):
            with_.append({"id": it["id"], "item": it.get("name"), "nota": p.get("nota"), "resumo": p.get("resumo"), "avaliado_em": (p.get("at") or "")[:10],
                        **({"arquivado": True} if it.get("archived") else {})})  # O parecer de um arquivado fica
        elif not it.get("archived"):
            without.append({"id": it["id"], "item": it.get("name")})
    out = {"sem_parecer": without} if a.get("so_sem") is True else {"com_parecer": sorted(with_, key=lambda x: -(x["nota"] or 0)), "sem_parecer": without}
    return json.dumps(out, ensure_ascii=False)


def _features(a) -> str:
    """Os recursos guardados (o que a tela Pesquisas da IA › Recursos mostra), sem chamar a IA."""
    values._is_ai_enabled()
    if a.get("id"):
        with store.STORE.lock:
            it = values._find_item(a["id"])
        if it.get("cat") not in settings.REC_CATS:
            raise values.ToolError(f"{it.get('name')} não é um eletrônico, uma utilidade nem um veículo: os recursos são deles.")
        r = features.rec_of(it["id"])
        if not r:
            return json.dumps({"item": it.get("name"), "id": it["id"], "recursos": [],
                               "aviso": "Ainda sem os recursos guardados: inventario_buscar_recursos busca."}, ensure_ascii=False)
        return json.dumps({"item": it.get("name"), "id": it["id"], "buscado_em": (r.get("at") or "")[:10], "recursos": r["recursos"],
                           **({"fonte": r["fonte"]} if r.get("fonte") else {})}, ensure_ascii=False)
    groups = {}
    with store.STORE.lock:
        for it in store.STORE.sorted_items():
            if it.get("cat") == features.REC_BATCH_CAT:
                groups.setdefault(news_mod.news_group_key(it), []).append(it)
    with_, without = [], []
    for ms in groups.values():
        rooms = list(dict.fromkeys(values._room_name(m.get("room")) for m in ms))
        base = {"id": ms[0]["id"], "item": ms[0].get("name"), "comodos": rooms}
        r = next((x for x in (features.rec_of(m["id"]) for m in ms) if x), None)
        if r:
            with_.append({**base, "recursos": [x["nome"] for x in r["recursos"]], "buscado_em": (r.get("at") or "")[:10]})
        else:
            without.append(base)
    out = {"sem_recursos": without} if a.get("so_sem") is True else {"com_recursos": with_, "sem_recursos": without}
    job = values._batch_in_progress("lote")
    if job and job.get("so") == "recursos":
        out["buscando_agora"] = job.get("msg") or "Buscando os recursos."
    return json.dumps(out, ensure_ascii=False)


def _fetch_resources(a) -> str:
    """O Os que faltam (sem ids) e o Escolher quais (com ids) de Recursos, em segundo plano, pelo news_batch_start."""
    values._is_ai_enabled()
    ids = values._item_ids(a.get("ids"))
    if ids is not None:
        outside = [store.STORE.item(i).get("name") for i in ids if (store.STORE.item(i) or {}).get("cat") != features.REC_BATCH_CAT]
        if outside:
            raise values.ToolError(f"Não são eletrônicos: {', '.join(outside)}. Os recursos em lote são dos eletrônicos.")
        n = len(features.rec_chosen(ids))
    else:
        n = len(json.loads(_features({"so_sem": True}))["sem_recursos"])
        if not n:
            raise values.ToolError("Todos os eletrônicos já têm os recursos. Para buscar de novo, mande os ids.")
    if values._batch_in_progress("lote"):
        raise values.ToolError("Já tem uma conferência das Pesquisas da IA andando: espere terminar (Mais › Pesquisas da IA).")
    news_batch.news_batch_start(so="recursos", items=ids)
    return json.dumps({"comecou": True, "equipamentos": n, "aviso": "Roda em segundo plano, cerca de um minuto por equipamento. "
                       "O que achar fica guardado: inventario_recursos mostra."}, ensure_ascii=False)


def _rate_many(a) -> str:
    """O Avaliar consumíveis de Pareceres (os sem parecer, ou os escolhidos), em segundo plano, pelo par_batch_start."""
    values._is_ai_enabled()
    if not enabled.consumables_enabled():
        raise values.ToolError("Os consumíveis estão desligados (Mais › Configurações › Opções › Usar consumíveis). Diga isso à pessoa.")
    ids = values._item_ids(a.get("ids"))
    if ids is not None:
        outside = [store.STORE.item(i).get("name") for i in ids if not values._is_cons(store.STORE.item(i))]
        if outside:
            raise values.ToolError(f"Não são consumíveis: {', '.join(outside)}. O Avaliar com IA é dos consumíveis.")
        n = len(ids)
    else:
        n = len(json.loads(_opinions({"so_sem": True}))["sem_parecer"])
        if not n:
            raise values.ToolError("Todos os consumíveis já têm parecer. Para avaliar de novo, mande os ids.")
    if values._batch_in_progress("par-lote"):
        raise values.ToolError("Já tem uma avaliação de consumíveis andando: espere terminar (Mais › Pesquisas da IA › Pareceres).")
    opinion.par_batch_start({"itens": ids} if ids is not None else {})
    return json.dumps({"comecou": True, "consumiveis": n, "aviso": "Roda em segundo plano, cerca de um minuto cada. "
                       "Os pareceres ficam guardados: inventario_pareceres mostra."}, ensure_ascii=False)


def _check_news(a) -> str:
    """O Conferir novidades da tela (os que a IA acompanha) ou o de um item (o da ficha), em segundo plano."""
    values._is_ai_enabled()
    if a.get("id"):
        with store.STORE.lock:
            it = values._find_item(a["id"])
        news_mod.news_job_start({"item": it["id"]})
        return json.dumps({"comecou": True, "item": it.get("name"), "aviso": "Roda em segundo plano, cerca de um minuto. Depois, inventario_novidades mostra."}, ensure_ascii=False)
    if values._batch_in_progress("lote"):
        raise values.ToolError("Já tem uma conferência das Pesquisas da IA andando: espere terminar (Mais › Pesquisas da IA).")
    so = {None: "itens", "equipamentos": "itens", "apps": "apps", "tudo": ""}.get(a.get("o_que"))  # Os apps, os dois tipos
    if so is None:
        raise values.ToolError("o_que: equipamentos, apps ou tudo.")
    news_batch.news_batch_start(so=so)
    return json.dumps({"comecou": True, "aviso": "Roda em segundo plano, cerca de um minuto por equipamento ou app. O que achar fica guardado: "
                       "inventario_novidades mostra" + (" (os apps do computador, inventario_apps_computador)." if so != "itens" else ".")},
                      ensure_ascii=False)


def _delete_research(a) -> str:
    """Apagar as novidades, os recursos ou o parecer de um item (o Apagar da ficha), fora da trava do Store."""
    the_what = a.get("o_que")
    if the_what not in ("novidades", "recursos", "parecer"):
        raise values.ToolError("o_que: novidades, recursos ou parecer.")
    if a.get("todos") is True:  # Os de todos, como o Apagar pesquisas da tela
        if the_what == "novidades":
            raise values.ToolError("As novidades de todos se apagam em Mais › Pesquisas da IA › Novidades › Apagar pesquisas. Aqui, com todos, recursos ou parecer.")
        (features.rec_clear if the_what == "recursos" else opinion.par_clear)()
        return json.dumps({"apagado": the_what, "todos": True}, ensure_ascii=False)
    if not a.get("id"):
        raise values.ToolError("Diga o id do item (ou todos: true para os recursos ou os pareceres de todos).")
    with store.STORE.lock:
        it = values._find_item(a.get("id"))
    if the_what == "novidades":
        r = news_mod.news_of(it["id"])
        if not ((r.get("news") or {}).get("novidades")):
            raise values.ToolError(f"{it.get('name')} não tem novidades para apagar.")
        news_mod.news_dismiss(it["id"])
    elif the_what == "recursos":
        if not features.rec_of(it["id"]):
            raise values.ToolError(f"{it.get('name')} não tem recursos guardados.")
        features.rec_dismiss(it["id"])
    else:
        if not values._is_cons(it):
            raise values.ToolError(f"{it.get('name')} não é um consumível: o parecer é dos consumíveis.")
        if not opinion.par_of(it["id"]):
            raise values.ToolError(f"{it.get('name')} não tem parecer para apagar.")
        opinion.par_dismiss(it["id"])
    return json.dumps({"item": it.get("name"), "id": it["id"], "apagado": the_what}, ensure_ascii=False)


def _app_sensors(a) -> str:
    """De quais celulares vêm os apps: lista, liga ou desliga um sensor."""
    house = phone_apps.apps_collect(force=True).get("celulares") or []
    show = lambda x: f"{x.get('nome')} ({x.get('entity')})"  # noqa: E731
    if a["acao"] == "sensores":
        on, off = [show(x) for x in house if x.get("on")], [show(x) for x in house if not x.get("on")]
        return ("Os apps vêm de: " + "; ".join(on) if on else "Nenhum celular ligado") + ("." if not off else ". Também dizem o app aberto: " + "; ".join(off) + ".")
    v = str(a.get("sensor") or "").strip()
    x = next((x for x in house if x.get("entity") == v.lower() or text.fold(str(x.get("nome") or "")) == text.fold(v)), None) if v else None
    if not x:
        raise values.ToolError(f"Sensor não encontrado: {v or '(vazio)'}. Os que dizem o app aberto: {', '.join(show(x) for x in house) or 'nenhum'}.")
    on = a["acao"] == "usar_sensor"
    options.apply_settings({"news_sensores": [y["entity"] for y in house if y.get("on") and y is not x] + ([x["entity"]] if on else [])})
    return f"{x['nome']}: {'os apps dele entram' if on else 'os apps dele não entram mais'} nas Novidades."


def _apps_news(a) -> str:
    phone_apps.need_apps_on()
    apps = phone_apps.apps_read()["apps"]
    if a.get("acao") in ("sensores", "usar_sensor", "tirar_sensor"):
        return _app_sensors(a)
    n = news_mod.news_read()
    names = {p: phone_apps.app_name(p, apps, n.get("apps_triagem"), n.get("apps_nomes")) for p in apps}
    if a.get("acao") == "listar":
        return ("Apps acompanhados: " + "; ".join(f"{v} ({p})" for p, v in sorted(names.items(), key=lambda x: text.fold(x[1])))) if names else "Nenhum app acompanhado ainda."
    v = str(a.get("app") or "").strip()
    pkg = v if v in apps else next((p for p, nm in names.items() if text.fold(nm) == text.fold(v)), None)
    if not pkg:
        raise values.ToolError(f"App não encontrado: {v or '(vazio)'}. Os apps: {', '.join(sorted(names.values())) or 'nenhum'}.")
    if a.get("acao") == "apagar":
        phone_apps.app_remove(pkg)
        return f"App tirado das novidades: {names[pkg]}. Volta se for usado de novo no celular."
    if a.get("acao") != "renomear":
        raise values.ToolError("acao: listar, renomear, apagar, sensores, usar_sensor ou tirar_sensor.")
    phone_apps.app_rename({"pacote": pkg, "nome": a.get("novo_nome") or ""})
    new_item = " ".join(str(a.get("novo_nome") or "").split())
    return f"{names[pkg]} agora se chama {new_item}." if new_item else f"{names[pkg]} volta ao nome de antes."


def _computer_apps(a) -> str:
    """Os apps do computador pelo CorrerIA: o Novo app, o Renomear, o Apagar e o Conferir da tela."""
    computer_apps.need_pc_on()
    action = a.get("acao")
    if action == "adicionar":
        names = a.get("nomes")
        if isinstance(names, str):
            names = [names]
        if not isinstance(names, list) or not names:
            raise values.ToolError("nomes: a lista dos programas para adicionar.")
        cleaned_list = [computer_apps.pc_name(v) for v in names]
        ids = computer_apps._pc_add(cleaned_list, "manual")
        pcs = computer_apps.pc_read()["apps"]
        new_ones = [pcs[i]["nome"] for i in ids]
        already = [n for n in cleaned_list if text.fold(n) not in {text.fold(x) for x in new_ones}]
        return ((f"Adicionado: {', '.join(new_ones)}." if new_ones else "Nada novo.") + (f" Já estavam na lista: {', '.join(dict.fromkeys(already))}." if already else ""))
    item_list = computer_apps.pc_overview()["lista"]
    if action == "listar":
        if not item_list:
            return "Nenhum app do computador ainda (adicionar põe na lista)."
        out = []
        for x in item_list:
            r = x.get("res") or {}
            nov = (r.get("news") or {}).get("novidades") or []
            out.append({"id": x["pacote"], "nome": x["nome"], "conferido_em": (r.get("at") or "")[:10] or None,
                        "novidades": [{k: n.get(k) or "" for k in ("titulo", "resumo", "data", "fonte")} for n in nov[:5]]})
        return json.dumps({"total": len(out), "apps": out}, ensure_ascii=False)
    if action not in ("renomear", "apagar", "conferir"):
        raise values.ToolError("acao: listar, adicionar, renomear, apagar ou conferir.")

    def find(v):
        v = str(v or "").strip()
        a_ = next((x for x in item_list if x["pacote"] == v or text.fold(x["nome"]) == text.fold(v)), None)
        if not a_:
            raise values.ToolError(f"App não encontrado: {v or '(vazio)'}. Os apps: {', '.join(x['nome'] for x in item_list) or 'nenhum'}.")
        return a_
    if action == "conferir":
        if values._batch_in_progress("lote"):
            raise values.ToolError("Já tem uma conferência das Pesquisas da IA andando: espere terminar (Mais › Pesquisas da IA).")
        if a.get("app"):
            x = find(a["app"])
            phone_apps.app_news_job_start({"pacote": x["pacote"]})
            return f"Conferindo {x['nome']} em segundo plano, cerca de um minuto. Depois, listar mostra."
        if not item_list:
            raise values.ToolError("Nenhum app do computador para conferir: adicione antes.")
        esc = [find(v) for v in a["apps"]] if isinstance(a.get("apps"), list) and a["apps"] else None
        news_batch.news_batch_start(so="pc", items=[x["pacote"] for x in esc] if esc else None)
        n = len(esc) if esc else len(item_list)
        return f"Conferindo {n} {'app' if n == 1 else 'apps'} do computador em segundo plano, cerca de um minuto cada. Depois, listar mostra."
    x = find(a.get("app"))
    if action == "apagar":
        computer_apps.pc_remove(x["pacote"])
        return f"App tirado da lista: {x['nome']}, com as novidades achadas."
    computer_apps.pc_rename(x["pacote"], {"nome": a.get("novo_nome")})
    return f"{x['nome']} agora se chama {' '.join(str(a.get('novo_nome')).split())}."
