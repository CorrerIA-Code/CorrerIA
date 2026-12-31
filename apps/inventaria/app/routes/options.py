"""Rotas: as opções do app."""
import re
import threading

from services import charts_inventaria as charts
from shared import nfce
from ai import speech
from data import backup, store
from helpers import text_inventaria as text
from integrations import apps as integrations_apps, sensors
from services import app_sensors, enabled, manual_recall, news_settings, phone_apps
from services.number_options import NUMBERS
from shared import house_numbers
import settings
from shared.card_order import chart_cards, order_to_store


def r_settings_get(h, query):
    h.send_json(store.STORE.settings)


def apply_settings(body) -> dict:
    """Mais › Configurações (e as ferramentas do CorrerIA): confere, grava e põe para andar o que cada opção liga."""
    if not isinstance(body, dict):
        raise settings.ApiError(400, "Pedido inválido.")
    upd = {}  # confere tudo antes: um campo ruim não deixa os outros valendo pela metade
    # O Claude e o Gemini do CorrerIA para conversar e para ler fotos; Também para pesquisar (o CorrerIA que pesquisa); A busca com fonte usa a de
    # pesquisar (o busca_ia saiu)
    for key, rx, msg in (("ai_entity", r"ai_task\.[a-z0-9_]+|correria\.(claude|gemini|chatgpt)", "Entidade de IA inválida."),
                         ("ai_chat", r"ai_task\.[a-z0-9_]+|correria\.(claude|gemini|chatgpt)", "Entidade de IA inválida."),
                         ("ai_search", r"(ai_task|conversation)\.[a-z0-9_]+|correria\.(claude|gemini|chatgpt)", "Entidade de IA inválida."),
                         ("voice_stt", r"stt\.[a-z0-9_]+|correria\.(gemini|chatgpt)", "Fala para texto inválida.")):
        if key in body:
            e = str(body.get(key) or "")
            if e and not re.fullmatch(rx, e):
                raise settings.ApiError(400, msg)
            upd[key] = e
    for key in ("ai", "zones", "ha_sensors", "news", "news_apps", "news_pc", "bens", "itens", "consumiveis", "cons_comodo", "correria", "deprec", "garantia", "memoria", "anexos",
                "aparelhos", "luz", "backup_auto", "devolver_aviso", "garantia_cartao", "venda_apps", "nota_email", "nota_separada", "pecas"):
        if key in body:
            if not isinstance(body[key], bool):
                raise settings.ApiError(400, "Use verdadeiro ou falso nesta opção.")
            upd[key] = body[key]
    if app_sensors.CHOICE in body:
        if not isinstance(body[app_sensors.CHOICE], list):
            raise settings.ApiError(400, "Escolha os sensores da lista.")
        upd[app_sensors.CHOICE] = app_sensors.clean_choice(body[app_sensors.CHOICE])
    elif upd.get("news_apps") and store.STORE.settings.get("news_apps") is not True and app_sensors.CHOICE not in store.STORE.settings:
        upd[app_sensors.CHOICE] = []  # quem liga agora escolhe na tela; só quem já usava recebe os que eram achados pelo nome
    # Itens da casa, bens e consumíveis: cada um com a sua chave, e pelo menos um fica ligado
    kinds = {"itens": enabled.items_enabled(), "bens": enabled.assets_enabled(), "consumiveis": enabled.consumables_enabled(), **{k: upd[k] for k in ("itens", "bens", "consumiveis") if k in upd}}
    if not any(kinds.values()):
        raise settings.ApiError(409, "Pelo menos um fica ligado: itens da casa, bens ou consumíveis.")
    if "news_every" in body:
        upd["news_every"] = text.integer_of(body["news_every"], 0, news_settings.EVERY_LIMIT)
        if upd["news_every"] is None:
            raise settings.ApiError(400, f"Escolha de 1 a {news_settings.EVERY_LIMIT} dias.")
    for key, spec in NUMBERS.items():
        if key in body:
            upd[key] = house_numbers.valid(spec, body[key])
            if upd[key] is None:
                raise settings.ApiError(400, house_numbers.range_text(spec))
    if "news_notify" in body:
        t = str(body.get("news_notify") or "")
        if t and not news_settings.WHO_RE.fullmatch(t):
            raise settings.ApiError(400, "Escolha quem avisar.")
        upd["news_notify"] = t
    # os três avisos no celular: o das Novidades, o da conferência de recall e o da garantia que vence, cada um com o horário, a chave e quem recebe
    for k in ("news", "recall", "garantia"):
        if f"{k}_hora" in body:
            if not isinstance(body[f"{k}_hora"], str) or not news_settings.TIME_RE.fullmatch(body[f"{k}_hora"]):
                raise settings.ApiError(400, "Escolha o horário (como 09:30).")
            upd[f"{k}_hora"] = body[f"{k}_hora"]
        if f"{k}_aviso" in body:
            if not isinstance(body[f"{k}_aviso"], bool):
                raise settings.ApiError(400, "Use verdadeiro ou falso nesta opção.")
            upd[f"{k}_aviso"] = body[f"{k}_aviso"]
        if f"{k}_para" in body:
            v = body[f"{k}_para"]
            if not isinstance(v, list) or len(v) > 50 or not all(isinstance(x, str) and news_settings.PERSON_RE.fullmatch(x) for x in v):
                raise settings.ApiError(400, "Escolha quem recebe entre as pessoas da casa.")
            upd[f"{k}_para"] = list(dict.fromkeys(v))
    if "busca" in body:  # A busca com fonte; Só Pelo CorrerIA ou Desligado (a chave própria saiu)
        if body["busca"] not in manual_recall.SEARCH_MODES:
            raise settings.ApiError(400, "Ligue ou desligue a busca com fonte.")
        if body["busca"] == "correria" and not manual_recall.hub_search():
            raise settings.ApiError(409, manual_recall.search_reason())
        upd["busca"] = body["busca"]
    # A conferência de recall com o componente da família (a cada quantos dias; o horário e o aviso, em cima)
    if "recall_every" in body:
        upd["recall_every"] = text.integer_of(body["recall_every"], 0, news_settings.EVERY_LIMIT)
        if upd["recall_every"] is None:
            raise settings.ApiError(400, f"Escolha de 1 a {news_settings.EVERY_LIMIT} dias.")
    if "recall_max" in body:
        upd["recall_max"] = text.integer_of(body["recall_max"], 1, manual_recall.RECALL_MAX)
        if upd["recall_max"] is None:
            raise settings.ApiError(400, f"Escolha de 1 a {manual_recall.RECALL_MAX} itens por mês.")
    # Ordem dos cartões (a ordem e os escondidos, para todos da casa) dos Gráficos, do Agora e do Relatório: só os cartões que existem; a ordem de
    # sempre fica vazia
    for screen, all_items in charts.SORT_ORDERS.items():
        for key, account in ((f"{screen}_ordem", order_to_store), (f"{screen}_ocultos", chart_cards)):
            if key in body:
                if not isinstance(body[key], list) or len(body[key]) > 50:
                    raise settings.ApiError(400, "Pedido inválido.")
                upd[key] = account(body[key], all_items)
    if "nfce_ignorar" in body:  # Nota fiscal › Nunca controlar (o NCM ou um pedaço do nome)
        if not isinstance(body["nfce_ignorar"], list):
            raise settings.ApiError(400, "Pedido inválido.")
        upd["nfce_ignorar"] = nfce.ignore_rules(body["nfce_ignorar"])
    if "accent" in body:
        if body["accent"] not in settings.ACCENTS:
            raise settings.ApiError(400, "Escolha uma das cores do módulo.")
        upd["accent"] = body["accent"]
    if "accent_daily" in body:
        if not isinstance(body["accent_daily"], bool):
            raise settings.ApiError(400, "Use verdadeiro ou falso nesta opção.")
        upd["accent_daily"] = body["accent_daily"]
    with store.STORE.lock:
        store.STORE.settings.update(upd)
        if upd.get("backup_auto"):
            store.STORE.settings.pop("backup_auto")
        store.STORE.save_settings()
    if upd.get("backup_auto"):  # ligou: se falta o desta semana, sai agora
        threading.Thread(target=backup.backup_look, daemon=True).start()
    if "voice_stt" in upd:
        speech._voice_cache["at"] = 0.0
    # grava ou apaga share/inventario/correria.json na hora (os novos; O App do computador; O recursos)
    if upd.keys() & {"correria", "itens", "bens", "consumiveis", "news", "news_pc", "ai", "deprec", "zones", "garantia", "garantia_cartao", "anexos", "pecas"}:
        integrations_apps.correria_publish()
    if app_sensors.CHOICE in upd:
        phone_apps.read_again()
    # cria ou tira os sensores na hora (os consumíveis e as garantias, que não dependem da IA)
    if upd.keys() & {"ha_sensors", "ai", "news", "bens", "itens", "consumiveis", "cons_comodo", "garantia", "garantia_cartao"}:
        threading.Thread(target=sensors.publish_sensors if enabled.sensors_enabled() else sensors.remove_sensors, daemon=True).start()
    return store.STORE.settings


def r_settings_put(h, query):
    h.send_json(apply_settings(h.read_body()))
