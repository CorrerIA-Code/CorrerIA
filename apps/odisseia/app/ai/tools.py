"""As ferramentas que a Conversa e o CorrerIA usam."""
import json
import time
from datetime import date

from ai import tools_odisseia as tools
from ai import ai_odisseia as IA
from services.number_options import NUMBERS
from shared import house_numbers
from services import game_news as NV
from services import title_rules as R
from reports import report_odisseia as report
from services import pace as RT
from services import sagas as SG
from integrations import streaming_services as ST
from data import backup
from data import progress
from data import store
from integrations import catalogs
from integrations import gamerpower
from integrations import correria_odisseia as correria
from integrations import home_assistant
from services import covers
from services import news
from services import options
from services import ratings
from services import search
from services import stats
from services import stores
from services import streaming
from services import titles
import settings
from shared.text import fold_symbols

# O que o + daqui cria, para o Adicionar do CorrerIA (os nomes do R.TIPOS e os ícones da tela, os da família)
NEW_IC = {"filme": "film", "serie": "tv", "jogo": "gamepad", "livro": "book-open"}


def new_ones(d):
    """Os tipos ligados (Opções › O que controlar), na ordem do +, que dá para criar agora: os filmes e as séries com a
    chave do TMDB, os jogos com a conta do IGDB; os livros não pedem conta."""
    has = {"filme": bool(catalogs.tmdb_key()), "serie": bool(catalogs.tmdb_key()), "jogo": bool(catalogs.igdb_account()[0]), "livro": True}
    return [{"tipo": k, "nome": R.KINDS[k], "ic": NEW_IC[k]} for k in R.enabled_kinds(d) if has[k]]


DELETED_ONES = {"em": 0.0, "titulos": []}  # Os títulos apagados pela conversa, para o desfazer_apagar
NO_HISTORY_LEFT = ("Como o Guardar o que foi concluído está desligado, o que foi concluído saiu da lista "
                      "(o desfazer_apagar o traz de volta como estava).")
DELETED_SEC = 30 * 60


def server_tool(name, args):
    """As ferramentas que rodam aqui (as opções, o Atualizar, o desfazer o apagar e o backup)."""
    a = tools.check(name, args)
    if name == "buscar_livro":  # Procurar um livro sem pôr na lista
        try:
            R.check_kind(store.read(), "livro")
            return tools.books_text(search.mark_already(catalogs.search_books(a["nome"])))
        except (*covers.ERRORS, ValueError) as e:
            raise tools.ToolError(str(e)) from e
    if name == "novidades":  # O que a IA achou dos jogos (só lê; com buscar, um jogo agora)
        try:
            return news.news_text(a)
        except (ValueError, R.RuleError, IA.AiError) as e:
            raise tools.ToolError(str(e)) from e
    if name == "biblioteca":  # Os jogos das lojas (só lê o que já foi lido)
        return stores.library_text(a)
    if name == "continuacoes":  # A parte nova das sagas que a casa já viu (só lê o que já foi conferido)
        xs, today = streaming.new_sagas(store.read()), settings.now_iso()[:10]
        return "\n".join(f"{x['nome']}: {SG.row(x, today)} ({x['tipo']}, {x['saga']})." for x in xs) or "Nenhuma continuação do que a casa já viu."
    if name == "precos":  # O menor preço e o Grátis na Epic (só lê o que já foi conferido)
        return stores.prices_text(a)
    if name == "graficos":  # A tela Gráficos (e o Relatório) para o CorrerIA
        # Só com as datas, sem o período, é o Outro
        per = a.get("periodo") or ("outro" if a.get("de") or a.get("ate") else "")
        try:
            return report.text(stats.charts({"periodo": [per], "tipo": [a.get("tipo") or ""], "de": [a.get("de") or ""], "ate": [a.get("ate") or ""]}))
        except ValueError as e:
            raise tools.ToolError(str(e)) from e
    if name == "indicadores":
        return stats.indicators(a)
    if name == "cotas":
        apis = []
        gb = catalogs.gb_state()
        if gb.get("tem"):
            c = gb.get("cota") or catalogs.gb_quota()
            apis.append({"nome": "Google Books", "periodo": "dia", "usadas": c["usadas"], "limite": c["limite"], "restam": c["restam"], "real": False})
        omdb_card = ratings.card()
        if omdb_card["chave"]:
            apis.append(dict(omdb_card["cota"], nome="OMDb", periodo="dia", real=False))
        return json.dumps({"app": "OdisseIA", "apis": apis}, ensure_ascii=False, separators=(",", ":"))
    if name == "como_usar":  # O que o manual diz, com o que está ligado
        question = str(a.get("pergunta") or "").strip()[:500]
        if not question:
            raise tools.ToolError("pergunta: o que a pessoa quer saber fazer no OdisseIA.")
        return tools.MANUAL.response(question, use_tool({"nome": "opcoes"})["texto"])
    if name == "opcoes":
        d = store.read()
        aj = d["ajustes"]
        tl = R.enabled_kinds(d)
        return json.dumps({"filmes": "filme" in tl, "series": "serie" in tl, "jogos": "jogo" in tl, "livros": "livro" in tl,
                           "categorias_unicas": aj.get("cat_unicas") is True, "marcar_quem_ve": aj.get("quem") is not False,
                           "sensores": aj.get("sensores") is True, "usar_ia": aj.get("ia") is not False,
                           "guardar_concluidos": R.store_completed(d), "novidades_dos_jogos": aj.get("novidades") is True,
                           "novidades_a_cada": aj["nov_cada"], "menor_preco_a_cada": aj["pre_cada"],  # Em dias (0: só quando pedir)
                           "lojas": {x["id"]: {"ligada": x["ligada"], "conectada": x["conectada"]} for x in stores.stores_state(d)["lojas"]},
                           "menor_preco": aj.get("precos") is True, "gratis_na_epic": aj.get("gratis") is True, "jogos_gratis": aj["free_games"], "lojas_dos_gratis": aj["free_stores"], "avisar_o_que_sai": aj["sai_aviso"],
                           "streamings_da_casa": ST.of_home(aj), "streamings_do_gerencia": aj["servicos_gerencia"], "avisar_quando_entra": aj["ser_aviso"], "avisar_antes_de_sair": aj["ser_saida"], "continuacao_das_sagas": aj["sagas"], "sagas_sem_acompanhar": [x["nome"] for x in aj["sagas_fora"]],
                           "backup_sozinho": aj["backup_auto"], **{key: aj[key] for key in NUMBERS}, "cor": aj["cor"], "cor_do_dia": aj.get("cor_dia") is not False,
                           "tmdb": catalogs.tmdb_state()["chave"], "igdb": catalogs.igdb_state()["chave"]}, ensure_ascii=False)
    if name == "mudar_opcoes":
        body, mud, sg = {}, [], []
        kinds = {t: a[k] for k, t in (("filmes", "filme"), ("series", "serie"), ("jogos", "jogo"), ("livros", "livro")) if k in a}
        if kinds:
            body["tipos"] = kinds
            mud += [f"{R.PLURALS[t].lower()} {'ligados' if v else 'desligados'}" for t, v in kinds.items()]
        for k, c, label_text in (("categorias_unicas", "cat_unicas", "categorias únicas"), ("marcar_quem_ve", "quem", "marcar quem vê"), ("sensores", "sensores", "sensores"),
                          ("guardar_concluidos", "historico", "guardar o que foi concluído"), ("novidades_dos_jogos", "novidades", "novidades dos jogos"),
                          ("menor_preco", "precos", "menor preço"), ("gratis_na_epic", "gratis", "grátis na Epic"), ("jogos_gratis", "free_games", "jogos grátis"),
                          ("avisar_o_que_sai", "sai_aviso", "aviso do que sai"), ("avisar_quando_entra", "ser_aviso", "aviso de quando entra num streaming da casa"), ("avisar_antes_de_sair", "ser_saida", "aviso do que vai sair dos streamings da casa"), ("continuacao_das_sagas", "sagas", "continuação de uma saga"), ("backup_sozinho", "backup_auto", "backup sozinho")):
            if k in a:
                body[c] = a[k]
                mud.append(f"{label_text} {'ligado' if a[k] else 'desligado'}")
        try:
            for key, value, sentence in house_numbers.changes(NUMBERS, a):
                body[key] = value
                mud.append(sentence)
        except ValueError as e:
            raise tools.ToolError(str(e)) from e
        if "lojas_dos_gratis" in a:
            body["free_stores"] = gamerpower.chosen_stores(a["lojas_dos_gratis"])
            mud.append("lojas dos jogos grátis: " + (", ".join(gamerpower.store_name(k) for k in body["free_stores"]) or "nenhuma"))
        for k, c, label_text in (("novidades_a_cada", "nov_cada", "as novidades dos jogos"), ("menor_preco_a_cada", "pre_cada", "os preços")):
            if k in a:
                body[c] = a[k]
                mud.append(f"conferir {label_text} {NV.each_name(a[k]).lower() if a[k] else 'só quando pedir'}")
        for k, action in (("parar_saga", "parar"), ("voltar_saga", "voltar")):
            if a.get(k):
                d = store.read()
                has = {(t["tipo"], t["colecao"]["id"]): t["colecao"]["nome"] for t in R.visible(d) if t.get("colecao")} if action == "parar" else {(x["tipo"], x["id"]): x["nome"] for x in d["ajustes"]["sagas_fora"]}
                target = fold_symbols(a[k])
                r = next((q for is_equal in (True, False) for q, v in has.items() if (fold_symbols(v) == target if is_equal else target and target in fold_symbols(v))), None)
                if not r:
                    raise tools.ToolError(f"Não achei a saga «{a[k]}» {'nos títulos da lista' if action == 'parar' else 'entre as que a casa parou de acompanhar'}.")
                streaming.sagas_change({"acao": action, "tipo": r[0], "id": r[1]})
                sg.append(f"{has[r]} {'sem acompanhar' if action == 'parar' else 'de volta às continuações'}")
        for k, on in (("marcar_streamings", True), ("desmarcar_streamings", False)):
            for x in a.get(k) or []:
                n = tools.streaming_of(store.read(), x)
                body.setdefault("servicos", {})[n] = on
                mud.append(f"{n} {'marcado' if on else 'desmarcado'} nos streamings da casa")
        if "cor" in a:  # A cor do app (Aparência), da paleta da família; escolher uma desliga a Cor do dia
            body["cor"] = a["cor"]
            mud.append(f"cor do módulo {a['cor']}")
        if "cor_do_dia" in a:
            body["cor_dia"] = a["cor_do_dia"]
            mud.append(f"cor do dia {'ligada' if a['cor_do_dia'] else 'desligada'}")
        if not body and not sg:
            raise tools.ToolError("Nada a mudar: mande ao menos uma opção. As de agora estão em odisseia_opcoes.")
        try:
            options.change_settings(body)
        except ValueError as e:
            raise tools.ToolError(str(e)) from e
        return "Opções mudadas: " + "; ".join(mud + sg) + "."
    if name == "atualizar_titulo":
        try:
            t = R.find(store.read(), a["titulo"])
            t = titles.refresh_titles(t["id"])
        except (*covers.ERRORS, ValueError) as e:
            raise tools.ToolError(str(e)) from e
        nxt = t.get("proximo") or {}
        return f"Atualizado: {t['nome']}." + (f" Próximo episódio: T{nxt.get('temp')}E{nxt.get('ep')} em {R.br_date(nxt['data'])}." if nxt.get("data") else "")
    if name == "desfazer_apagar":
        if not DELETED_ONES["titulos"] or time.time() - DELETED_ONES["em"] > DELETED_SEC:
            raise tools.ToolError("Não há títulos apagados pela conversa nos últimos 30 minutos para trazer de volta.")
        try:
            r = titles.restore_titles({"titulos": DELETED_ONES["titulos"]})
        except ValueError as e:
            raise tools.ToolError(str(e)) from e
        DELETED_ONES.update(em=0.0, titulos=[])
        if not r["titulos"]:
            return "Esses títulos já estavam de volta na lista."
        return "\n".join([f"{'Voltou' if len(r['titulos']) == 1 else 'Voltaram'} {len(r['titulos'])}:"] + ["- " + t["nome"] for t in r["titulos"]])
    try:
        zip_name_ = backup.make_backup()
    except ValueError as e:  # O NO_SHARE, o mesmo da tela
        raise tools.ToolError(str(e)) from e
    return f"Backup salvo em share/odisseia/backups/{zip_name_}."


def use_tool(body):
    name = str(body.get("nome") or "")
    if name not in tools.BY_NAME_MAP:
        raise KeyError(name)
    if store.did_not_open_list():  # O CorrerIA e a Conversa recebem o porquê, e não «nenhum título na lista»
        raise tools.ToolError(store.DID_NOT_OPEN)
    if not tools.is_enabled(name, store.read()):  # A ferramenta de um tipo desligado (fora da lista) não pede nada lá fora
        raise tools.ToolError(tools.disabled(name))
    if name in tools.SERVER_ONLY:
        text = server_tool(name, body.get("argumentos") if isinstance(body.get("argumentos"), dict) else {})
        if body.get("cliente") != "OdisseIA":
            correria.CORRERIA.last = {"app": str(body.get("cliente") or "CorrerIA")[:40], "em": settings.now_iso(), "nome": name}
        if tools.BY_NAME_MAP[name]["grava"]:
            settings.log(f"{body.get('cliente') or 'CorrerIA'}:", name, "→", text.split("\n")[0][:160])
        return {"texto": text}
    args = body.get("argumentos") if isinstance(body.get("argumentos"), dict) else {}
    # A Conversa daqui não conta como uso do CorrerIA; Nem o agora (o Agora do CorrerIA pede a cada minuto)
    from_outside = body.get("cliente") != "OdisseIA" and name != "agora"
    p = body.get("pessoa") if isinstance(body.get("pessoa"), dict) else {}
    ps = [{"id": x["id"], "nome": x["nome"]} for x in home_assistant.people_list()]
    pid = str(p.get("id") or "") if str(p.get("id") or "").startswith("person.") else next(
        (x["id"] for x in ps if fold_symbols(x["nome"]) == fold_symbols(p.get("nome"))), "")
    det, capa = None, None
    if name == "lista_pronta":
        a = tools.check(name, args)
        try:
            r = search.ready_list(a["lista"], a.get("tipo") or "")
        except (*covers.ERRORS, R.RuleError) as e:
            raise tools.ToolError(str(e)) from e
        if from_outside:
            correria.CORRERIA.last = {"app": str(body.get("cliente") or "CorrerIA")[:40], "em": settings.now_iso(), "nome": name}
        return {"texto": tools.list_text(a["lista"], r["resultados"], search.search_type(a.get("tipo") or ""))}
    if name == "adicionar_colecao":
        a = tools.check(name, args)
        kind = a.get("tipo") or "filme"
        try:
            R.check_kind(store.read(), kind)
            if kind == "jogo":
                col = tools.best([r for r in catalogs.igdb_did(catalogs.igdb_client().fetch, a["nome"]) if r["tipo"] == "colecao_jogos"], a["nome"])
            else:
                col = tools.best(catalogs.tmdb_did(catalogs.client().collections, a["nome"]), a["nome"])
            if not col:
                raise tools.ToolError(f"Não achei a coleção «{a['nome']}» no {'IGDB' if kind == 'jogo' else 'TMDB'}.")
            extra = {"categoria": R.find_category(store.read(), kind, a["categoria"])} if "categoria" in a else {}
            res = search.add_collection(dict({"colecao": col[R.source(kind)], "tipo": kind, "situacao": a.get("situacao") or "quero"}, **extra), pid)
        except (*covers.ERRORS, ValueError) as e:  # R.ErroRegra também é um ValueError
            raise tools.ToolError(str(e)) from e
        text = tools.collection_text(res, a.get("situacao") or "quero")
        if res.get("concluidos") is not None and a.get("situacao") == "visto" and not R.store_completed(store.read()):
            DELETED_ONES.update(em=time.time(), titulos=res["concluidos"])  # O desfazer_apagar os traz de volta
            text += "\n" + NO_HISTORY_LEFT
        if from_outside:
            correria.CORRERIA.last = {"app": str(body.get("cliente") or "CorrerIA")[:40], "em": settings.now_iso(), "nome": name}
        settings.log(f"{body.get('cliente') or 'CorrerIA'}:", name, "→", text)
        return {"texto": text}
    enabled = R.enabled_kinds(store.read())
    if name == "adicionar":
        tools.check(name, args)
        kind = args.get("tipo") or (enabled[0] if len(enabled) == 1 else None)
        try:
            R.check_kind(store.read(), kind)
        except R.RuleError as e:
            raise tools.ToolError(str(e)) from e
        try:
            # sem tipo, procura nos dois (os filmes e as séries no TMDB, os jogos no IGDB): o nome igual decide
            did_find = tools.best([r for r in search.fetch(args["nome"], kind or "") if r["tipo"] in R.KINDS], args["nome"], kind, args.get("ano"))
            if did_find:
                with settings.LOCK:
                    already = R.already_in_list(store.read(), did_find)
                if not already:
                    det = search.details(did_find["tipo"], R.ref(did_find))
                    capa = covers.download_cover(did_find["tipo"], det.get("capa"))
                else:
                    det = dict({k: already.get(k) for k in ("ol", "gb", "isbn") if already.get(k)} if already["tipo"] == "livro" else {R.source(already["tipo"]): R.ref(already)}, tipo=already["tipo"])
        except covers.ERRORS as e:
            raise tools.ToolError(str(e)) from e
    with settings.LOCK:
        d = store.read()
        came_back = False
        if name == "adicionar" and det and not R.store_completed(d):
            already = R.already_in_list(d, det)
            if already and already["situacao"] == "visto" and args.get("situacao") != "visto":
                R.do_change(already, {"situacao": "quero"}, None, settings.now_iso())  # O concluído escondido volta para o Quero ver (como na tela)
                came_back = True
        # o que está desligado em Opções › O que controlar (e, sem guardar o que foi concluído, o concluído) fica fora do
        # que o CorrerIA vê, e volta inteiro ao gravar
        vis = {t["id"] for t in R.visible(d)}
        outside = [t for t in d["titulos"] if t["id"] not in vis]
        d["titulos"] = [t for t in d["titulos"] if t["id"] in vis]
        before = titles.copies(d)
        text, changed = tools.call_fn(name, args, d, ps, pid, det, settings.now_iso(), news.news_unread(d) if name == "agora" else None,
                                         RT.measure(progress.progress_read(), date.fromisoformat(settings.now_iso()[:10])) if name in ("ver", "lendo") else None, streaming.list_exits(d) if name in ("ver", "sugerir", "agora") else None,
                                         streaming.new_sagas(d) if name == "agora" else None)
        changed = changed or came_back
        completed = titles.remove_completed(d, before) if changed else []
        if completed:  # Concluído sem guardar o que foi concluído: sai da lista; o desfazer_apagar o traz de volta
            DELETED_ONES.update(em=time.time(), titulos=completed)
            text += "\n" + NO_HISTORY_LEFT
        d["titulos"] += outside
        if changed:
            if name == "adicionar" and capa:
                covers.write_cover(d["titulos"][0], capa)
            if name in ("apagar", "apagar_varios"):
                they_stay = {t["id"] for t in d["titulos"]}
                they_leave = [t for t in store.read()["titulos"] if t["id"] not in they_stay]
                DELETED_ONES.update(em=time.time(), titulos=[dict(t) for t in they_leave])  # Para o desfazer_apagar
                titles.covers_to_trash(they_leave, d)  # como no Apagar do Selecionar: o desfazer traz a capa de volta
            store.save_titles(d)
    if name == "ver":  # fora da trava: pode esperar a internet
        text = "\n".join(filter(None, (text, ratings.for_ai(R.find(d, args.get("titulo"))))))
    if from_outside:
        correria.CORRERIA.last = {"app": str(body.get("cliente") or "CorrerIA")[:40], "em": settings.now_iso(), "nome": name}
    if changed:
        settings.log(f"{body.get('cliente') or 'CorrerIA'}:", name, "→", text.split("\n")[0][:160])
    return {"texto": text}
