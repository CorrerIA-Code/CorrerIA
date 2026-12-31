"""O que a tela recebe ao abrir e as opções do app."""
import re
import threading
from datetime import date

from integrations import gamerpower
from integrations import igdb as G
from services.number_options import NUMBERS
from shared import house_numbers
from services import title_rules as R
from services import pace as RT
from integrations import streaming_services as ST
from integrations import tmdb as T
from data import backup
from data import progress
from data import store
from data import tables
from integrations import notify_odisseia as notices
from integrations import catalogs
from integrations import correria_odisseia as correria
from integrations import home_assistant
from integrations import sensors
from services import free_games
from services import news
from services import prices
from services import ratings
from services import stores
from services import streaming
from services import together
import settings


def options_state(user_id=""):
    d = store.read()
    return {"versao": settings.VERSION, "rev": d["rev"], "atalho": notices.app_address(), "nao_abriu": isinstance(d, store._DidNotOpen), "voltou": store.went_back_to(), "sem_banco": bool(store.DATABASE.failed), "titulos": R.visible(d),
            "streamings": ST.all_items(d["ajustes"], d["titulos"]), "historicos": ST.histories(), "idades": tables.age_bands(d["titulos"]),
            "categorias": d["categorias"], "ajustes": d["ajustes"], "hoje": settings.now_iso()[:10],
            "pessoas": home_assistant.screen_people(), "eu": home_assistant.me(user_id), "tmdb": catalogs.tmdb_state(), "igdb": catalogs.igdb_state(), "gb": catalogs.gb_state(),
            "correria": {"ligado": d["ajustes"]["correria"], "ultimo": correria.CORRERIA.last}, "lojas": stores.stores_state(d), "novas": news.news_unread(d), "jogado": stores.library_played(d), "juntos": together.together_screen(d, user_id),
            "ritmo": RT.measure(progress.progress_read(), date.fromisoformat(settings.now_iso()[:10])), "saidas": streaming.outputs_state(), "omdb": ratings.card(), "free": free_games.state(d), "saem": streaming.list_exits(d), "sagas": streaming.new_sagas(d)}


def change_settings(body):
    with settings.LOCK:
        d = store.read()
        a = d["ajustes"]
        if "cor" in body:
            if not isinstance(body["cor"], str) or not re.match(r"^[a-z]{2,12}$", body["cor"]):
                raise ValueError("Cor desconhecida.")
            a["cor"], a["cor_dia"] = body["cor"], False
        for k in ("cor_dia", "quem", "correria", "ia", "sensores", "historico", "novidades", "nov_aviso", "nov_grandes", "sai_aviso", "ser_aviso", "ser_saida", "sagas", "backup_auto",
                  *("loja_" + x for x in R.STORES), "precos", "pre_aviso", "gratis", "gra_aviso", "free_games"):
            if k in body:
                if not isinstance(body[k], bool):
                    raise ValueError(f"{k}: ligado ou desligado.")
                a[k] = body[k]
        for k, spec in NUMBERS.items():
            if k in body:
                if house_numbers.valid(spec, body[k]) is None:
                    raise ValueError(house_numbers.range_text(spec))
                a[k] = body[k]
        # As Novidades dos jogos: o Conferir a cada, o Horário e Quem recebe
        for k in ("nov_cada", "pre_cada"):  # Qualquer número de dias (o Outro da tela)
            if k in body:
                if not R.each_valid(body[k]):
                    raise ValueError(f"{k}: de 1 a {R.EVERY_LIMIT} dias (0: só quando pedir).")
                a[k] = body[k]
        for k in ("nov_hora", "pre_hora", "sai_hora", "ser_hora"):
            if k in body:
                if not isinstance(body[k], str) or not R.NEWS_HOUR_RE.match(body[k]):
                    raise ValueError(f"{k}: de meia em meia hora, como 10:00 ou 10:30.")
                a[k] = body[k]
        for k in ("nov_para", "pre_para", "gra_para", "sai_para", "ser_para"):  # Quem recebe do Menor preço e do Grátis na Epic; E do que sai
            if k in body:
                p = body[k]
                if not isinstance(p, list) or R.valid_people(p) != list(dict.fromkeys(p)):
                    raise ValueError(f"{k}: as pessoas do Home Assistant (person.…).")
                a[k] = R.valid_people(p)
        if "free_stores" in body:  # As lojas dos Jogos grátis
            if gamerpower.chosen_stores(body["free_stores"]) != body["free_stores"]:
                raise ValueError("free_stores: as lojas da tela, na ordem dela.")
            a["free_stores"] = body["free_stores"]
        if "servicos" in body:  # Só o que a pessoa tocou; igual ao que o GerencIA diz, a decisão sai (a assinatura cancelada lá sai daqui)
            p = body["servicos"]
            if not isinstance(p, dict) or not p or any(not isinstance(v, bool) or not str(k).strip() for k, v in p.items()):
                raise ValueError("servicos: o nome do streaming, marcado ou não.")
            for n, on in ST.clear_decisions(p).items():
                a["servicos"].pop(n, None)
                if on != (n in a["servicos_gerencia"]):
                    a["servicos"][n] = on
        for k in ("ia_conversa", "ia_fotos", "ia_pesquisa"):  # A IA de cada uso
            if k in body:
                # O Claude e o Gemini do CorrerIA para conversar e para ler fotos; Também para pesquisar
                if not isinstance(body[k], str) or not R.IA_CENTRAL_RE.match(body[k]):
                    raise ValueError(f"{k}: uma tarefa de IA do Home Assistant (ai_task.…), ou o Claude, o Gemini ou o ChatGPT pelo CorrerIA "
                                     "(correria.claude, correria.gemini, correria.chatgpt), ou vazio.")
                a[k] = body[k]
        if "fala" in body:  # A fala para texto
            if not isinstance(body["fala"], str) or not R.STT_RE.match(body["fala"]):
                raise ValueError("fala: uma fala para texto do Home Assistant (stt.…), o Gemini ou o ChatGPT pelo CorrerIA (correria.gemini, correria.chatgpt) ou vazio.")
            a["fala"] = body["fala"]
        if "cat_unicas" in body:  # Uma lista de categorias para todos os tipos
            if not isinstance(body["cat_unicas"], bool):
                raise ValueError("cat_unicas: ligado ou desligado.")
            R.unique_categories(d, body["cat_unicas"])
        if "tipos" in body:
            t = body["tipos"]
            if not isinstance(t, dict) or any(k not in R.KINDS or not isinstance(v, bool) for k, v in t.items()):
                raise ValueError("tipos: filme, serie, jogo e livro, ligado ou desligado.")
            new_ones = dict(a["tipos"], **t)
            if not any(new_ones.values()):
                raise ValueError("Deixe pelo menos um ligado.")
            a["tipos"] = new_ones
        # A Ordem dos cartões (e a do Agora; E a do Relatório, que vale também no PDF)
        for k in ("graficos_ordem", "graficos_ocultos", "agora_ordem", "agora_ocultos", "relatorio_ordem", "relatorio_ocultos"):
            if k in body:
                if not isinstance(body[k], list) or len(body[k]) > R.MAX_CARDS or R.card_list(body[k]) != body[k]:
                    raise ValueError("Essa ordem dos cartões não vale.")
                a[k] = body[k]
        store.save_titles(d)
    # O que o + cria (os novos do correria.json) segue os tipos ligados; O recursos, também o histórico e a IA
    if any(k in body for k in ("correria", "tipos", "historico", "ia", "novidades", "precos", "gratis", "free_games", "free_stores", "sagas", *("loja_" + x for x in R.STORES))):
        correria.publish_to_correria()
    # Ligou uma loja já conectada, lê de novo; ligou o Grátis na Epic, olha já
    for x in R.STORES:
        if body.get("loja_" + x) is True and (stores.store_sessions().get(x) or {}).get("ok") is True:
            stores.store_refresh(x)
    if body.get("sagas") is True:  # Ligou as Continuações: a primeira leitura é já
        threading.Thread(target=streaming.sagas_already, daemon=True).start()
    if body.get("gratis") is True:
        threading.Thread(target=prices.free_refresh, daemon=True).start()
    if body.get("free_games") is True or body.get("free_stores"):
        threading.Thread(target=free_games.refresh, daemon=True).start()
    if body.get("backup_auto") is True:  # Ligou, olha já se falta um
        threading.Thread(target=backup.auto_backup, daemon=True).start()
    if "sensores" in body:  # Ligou, publica já; desligou, tira do Home Assistant
        threading.Thread(target=sensors.publish_app_sensors if a["sensores"] else sensors.remove_app_sensors, kwargs={"force": True} if a["sensores"] else {}, daemon=True).start()
    elif ("historico" in body or "tipos" in body or "precos" in body) and a["sensores"]:
        # Sem guardar o que foi concluído, o sensor dos concluídos sai; Um tipo desligado, os dele (o outside_sensors, no publish_app_sensors); O Menor
        # preço, o da promoção
        threading.Thread(target=sensors.publish_app_sensors, kwargs={"force": True}, daemon=True).start()
    return a


def save_key(body):
    key = " ".join(str(body.get("chave") or "").split())
    if not key:
        catalogs.store_key("")
        catalogs.TMDB_STATE.update(erro="", em="")
        correria.publish_to_correria()
        return catalogs.tmdb_state()
    if len(key) > 600 or not re.match(r"^[A-Za-z0-9._-]+$", key):
        raise ValueError("Essa chave não parece do TMDB: copie a «Chave da API» ou o «Token de leitura da API».")
    T.TMDB(key, settings.TMDB_API, settings.TMDB_IMG).testar()
    catalogs.store_key(key)
    catalogs.TMDB_STATE.update(erro="", em=settings.now_iso())
    correria.publish_to_correria()  # Com a chave, os filmes e as séries entram nos novos do correria.json
    return catalogs.tmdb_state()


def save_igdb(body):
    """A conta do IGDB: o Client ID e o Client Secret do app da casa no Twitch Developers (testados antes de guardar)."""
    cid, sec = (" ".join(str(body.get(k) or "").split()) for k in ("cliente", "segredo"))
    if not cid and not sec:
        catalogs.store_igdb("", "")
        catalogs.IGDB_STATE.update(erro="", em="")
        correria.publish_to_correria()
        return catalogs.igdb_state()
    if not re.match(r"^[A-Za-z0-9]{10,60}$", cid) or not re.match(r"^[A-Za-z0-9]{10,60}$", sec):
        raise ValueError("Copie o Client ID e o Client Secret do app no Twitch Developers.")
    G.IGDB(cid, sec, settings.IGDB_API, settings.IGDB_TOKEN, settings.IGDB_IMG).testar()
    catalogs.store_igdb(cid, sec)
    catalogs.IGDB_STATE.update(erro="", em=settings.now_iso())
    correria.publish_to_correria()  # Com a conta, os jogos entram nos novos do correria.json
    return catalogs.igdb_state()
