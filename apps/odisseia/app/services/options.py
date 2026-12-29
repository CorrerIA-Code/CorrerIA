"""O que a tela recebe ao abrir e as opções do app."""
import re
import threading
from datetime import date

from integrations import gamerpower
from integrations import igdb as G
from services import title_rules as R
from services import pace as RT
from integrations import streaming_services as ST
from integrations import tmdb as T
from data import backup
from data import progress
from data import store
from data import tables
from integrations import notify_odisseia as avisos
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


def estado(usuario=""):
    d = store.ler()
    return {"versao": settings.VERSAO, "rev": d["rev"], "atalho": avisos.endereco_app(), "nao_abriu": isinstance(d, store._NaoAbriu), "voltou": store.voltou_a(), "sem_banco": bool(store.BANCO.falhou), "titulos": R.visiveis(d),
            "streamings": ST.todos(d["ajustes"], d["titulos"]), "idades": tables.age_bands(d["titulos"]),
            "categorias": d["categorias"], "ajustes": d["ajustes"], "hoje": settings.agora_iso()[:10],
            "pessoas": home_assistant.pessoas_tela(), "eu": home_assistant.eu(usuario), "tmdb": catalogs.estado_tmdb(), "igdb": catalogs.estado_igdb(), "gb": catalogs.estado_gb(),
            "correria": {"ligado": d["ajustes"]["correria"], "ultimo": correria.CORRERIA.ultimo}, "lojas": stores.estado_lojas(d), "novas": news.nov_novas(d), "jogado": stores.bib_jogado(d), "juntos": together.juntos_tela(d, usuario),
            "ritmo": RT.medir(progress.prog_ler(), date.fromisoformat(settings.agora_iso()[:10])), "saidas": streaming.estado_saidas(), "omdb": ratings.card(), "free": free_games.state(d), "saem": streaming.saidas_da_lista(d), "sagas": streaming.sagas_novas(d)}


def mudar_ajustes(corpo):
    with settings.TRAVA:
        d = store.ler()
        a = d["ajustes"]
        if "cor" in corpo:
            if not isinstance(corpo["cor"], str) or not re.match(r"^[a-z]{2,12}$", corpo["cor"]):
                raise ValueError("Cor desconhecida.")
            a["cor"], a["cor_dia"] = corpo["cor"], False
        for k in ("cor_dia", "quem", "correria", "ia", "sensores", "historico", "novidades", "nov_aviso", "nov_grandes", "sai_aviso", "ser_aviso", "ser_saida", "sagas", "backup_auto",
                  *("loja_" + x for x in R.LOJAS), "precos", "pre_aviso", "gratis", "gra_aviso", "free_games"):
            if k in corpo:
                if not isinstance(corpo[k], bool):
                    raise ValueError(f"{k}: ligado ou desligado.")
                a[k] = corpo[k]
        # As Novidades dos jogos: o Conferir a cada, o Horário e Quem recebe
        for k in ("nov_cada", "pre_cada"):  # Qualquer número de dias (o Outro da tela)
            if k in corpo:
                if not R.cada_vale(corpo[k]):
                    raise ValueError(f"{k}: de 1 a {R.CADA_MAX} dias (0: só quando pedir).")
                a[k] = corpo[k]
        for k in ("nov_hora", "pre_hora", "sai_hora", "ser_hora"):
            if k in corpo:
                if not isinstance(corpo[k], str) or not R.NOV_HORA_RE.match(corpo[k]):
                    raise ValueError(f"{k}: de meia em meia hora, como 10:00 ou 10:30.")
                a[k] = corpo[k]
        for k in ("nov_para", "pre_para", "gra_para", "sai_para", "ser_para"):  # Quem recebe do Menor preço e do Grátis na Epic; E do que sai
            if k in corpo:
                p = corpo[k]
                if not isinstance(p, list) or R.pessoas_validas(p) != list(dict.fromkeys(p)):
                    raise ValueError(f"{k}: as pessoas do Home Assistant (person.…).")
                a[k] = R.pessoas_validas(p)
        if "free_stores" in corpo:  # As lojas dos Jogos grátis
            if gamerpower.chosen_stores(corpo["free_stores"]) != corpo["free_stores"]:
                raise ValueError("free_stores: as lojas da tela, na ordem dela.")
            a["free_stores"] = corpo["free_stores"]
        if "servicos" in corpo:  # Só o que a pessoa tocou; igual ao que o GerencIA diz, a decisão sai (a assinatura cancelada lá sai daqui)
            p = corpo["servicos"]
            if not isinstance(p, dict) or not p or any(not isinstance(v, bool) or not str(k).strip() for k, v in p.items()):
                raise ValueError("servicos: o nome do streaming, marcado ou não.")
            for n, on in ST.limpar_decisoes(p).items():
                a["servicos"].pop(n, None)
                if on != (n in a["servicos_gerencia"]):
                    a["servicos"][n] = on
        for k in ("ia_conversa", "ia_fotos", "ia_pesquisa"):  # A IA de cada uso
            if k in corpo:
                # O Claude e o Gemini do CorrerIA para conversar e para ler fotos; Também para pesquisar
                if not isinstance(corpo[k], str) or not R.IA_CENTRAL_RE.match(corpo[k]):
                    raise ValueError(f"{k}: uma tarefa de IA do Home Assistant (ai_task.…), ou o Claude, o Gemini ou o ChatGPT pelo CorrerIA "
                                     "(correria.claude, correria.gemini, correria.chatgpt), ou vazio.")
                a[k] = corpo[k]
        if "fala" in corpo:  # A Fala para texto
            if not isinstance(corpo["fala"], str) or not R.STT_RE.match(corpo["fala"]):
                raise ValueError("fala: uma fala para texto do Home Assistant (stt.…), o Gemini ou o ChatGPT pelo CorrerIA (correria.gemini, correria.chatgpt) ou vazio.")
            a["fala"] = corpo["fala"]
        if "cat_unicas" in corpo:  # Uma lista de categorias para todos os tipos
            if not isinstance(corpo["cat_unicas"], bool):
                raise ValueError("cat_unicas: ligado ou desligado.")
            R.categorias_unicas(d, corpo["cat_unicas"])
        if "tipos" in corpo:
            t = corpo["tipos"]
            if not isinstance(t, dict) or any(k not in R.TIPOS or not isinstance(v, bool) for k, v in t.items()):
                raise ValueError("tipos: filme, serie, jogo e livro, ligado ou desligado.")
            novos = dict(a["tipos"], **t)
            if not any(novos.values()):
                raise ValueError("Deixe pelo menos um ligado.")
            a["tipos"] = novos
        # A Ordem dos cartões (e a do Agora; E a do Relatório, que vale também no PDF)
        for k in ("graficos_ordem", "graficos_ocultos", "agora_ordem", "agora_ocultos", "relatorio_ordem", "relatorio_ocultos"):
            if k in corpo:
                if not isinstance(corpo[k], list) or len(corpo[k]) > R.MAX_CARTOES or R.cartoes(corpo[k]) != corpo[k]:
                    raise ValueError("Essa ordem dos cartões não vale.")
                a[k] = corpo[k]
        store.salvar_titulos(d)
    # O que o + cria (os novos do correria.json) segue os tipos ligados; O recursos, também o histórico e a IA
    if any(k in corpo for k in ("correria", "tipos", "historico", "ia", "novidades", "precos", "gratis", "free_games", "free_stores", "sagas", *("loja_" + x for x in R.LOJAS))):
        correria.publicar_correria()
    # Ligou uma loja já conectada, lê de novo; ligou o Grátis na Epic, olha já
    for x in R.LOJAS:
        if corpo.get("loja_" + x) is True and (stores.lojas_sessoes().get(x) or {}).get("ok") is True:
            stores.loja_atualizar(x)
    if corpo.get("sagas") is True:  # Ligou as Continuações: a primeira leitura é já
        threading.Thread(target=streaming.sagas_ja, daemon=True).start()
    if corpo.get("gratis") is True:
        threading.Thread(target=prices.gratis_atualizar, daemon=True).start()
    if corpo.get("free_games") is True or corpo.get("free_stores"):
        threading.Thread(target=free_games.refresh, daemon=True).start()
    if corpo.get("backup_auto") is True:  # Ligou, olha já se falta um
        threading.Thread(target=backup.backup_sozinho, daemon=True).start()
    if "sensores" in corpo:  # Ligou, publica já; desligou, tira do Home Assistant
        threading.Thread(target=sensors.publicar_sensores if a["sensores"] else sensors.remover_sensores, kwargs={"forcar": True} if a["sensores"] else {}, daemon=True).start()
    elif ("historico" in corpo or "tipos" in corpo or "precos" in corpo) and a["sensores"]:
        # Sem guardar o que foi concluído, o sensor dos concluídos sai; Um tipo desligado, os dele (o sensores_fora, no publicar_sensores); O Menor
        # preço, o da promoção
        threading.Thread(target=sensors.publicar_sensores, kwargs={"forcar": True}, daemon=True).start()
    return a


def salvar_chave(corpo):
    chave = " ".join(str(corpo.get("chave") or "").split())
    if not chave:
        catalogs.guardar_chave("")
        catalogs.ESTADO_TMDB.update(erro="", em="")
        correria.publicar_correria()
        return catalogs.estado_tmdb()
    if len(chave) > 600 or not re.match(r"^[A-Za-z0-9._-]+$", chave):
        raise ValueError("Essa chave não parece do TMDB: copie a «Chave da API» ou o «Token de leitura da API».")
    T.TMDB(chave, settings.TMDB_API, settings.TMDB_IMG).testar()
    catalogs.guardar_chave(chave)
    catalogs.ESTADO_TMDB.update(erro="", em=settings.agora_iso())
    correria.publicar_correria()  # Com a chave, os filmes e as séries entram nos novos do correria.json
    return catalogs.estado_tmdb()


def salvar_igdb(corpo):
    """A conta do IGDB: o Client ID e o Client Secret do app da casa no Twitch Developers (testados antes de guardar)."""
    cid, seg = (" ".join(str(corpo.get(k) or "").split()) for k in ("cliente", "segredo"))
    if not cid and not seg:
        catalogs.guardar_igdb("", "")
        catalogs.ESTADO_IGDB.update(erro="", em="")
        correria.publicar_correria()
        return catalogs.estado_igdb()
    if not re.match(r"^[A-Za-z0-9]{10,60}$", cid) or not re.match(r"^[A-Za-z0-9]{10,60}$", seg):
        raise ValueError("Copie o Client ID e o Client Secret do app no Twitch Developers.")
    G.IGDB(cid, seg, settings.IGDB_API, settings.IGDB_TOKEN, settings.IGDB_IMG).testar()
    catalogs.guardar_igdb(cid, seg)
    catalogs.ESTADO_IGDB.update(erro="", em=settings.agora_iso())
    correria.publicar_correria()  # Com a conta, os jogos entram nos novos do correria.json
    return catalogs.estado_igdb()
