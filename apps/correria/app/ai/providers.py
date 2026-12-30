"""As IAs da casa para os outros apps: as chaves, os modelos e o custo."""
import http.client
import threading
import time
import urllib.request

from ai import central
from ai import gemini_options
from ai import model_list
from ai import openrouter
from ai import prices
from ai import provider_apis
from ai import starting_models
from ai import home_ai
import context
from data import store, tables
from integrations import home_assistant
from services import config, notices, state
import settings
from shared import app_link

# ---------------------------------------------------------------- As IAs direto (o Claude, o Gemini, o ChatGPT e o OpenRouter) e a central dos apps
def record_direct(kind, model, usage_, seconds, error):
    """Uma chamada direta (Claude, Gemini, ChatGPT ou OpenRouter) no Uso da IA e no custo. O usage_estimate.py conta letras e divide por 4: aqui vão os tokens de
    verdade vezes 4. A que deu erro depois de cobrada também entra no custo; sem lugar no disco para as contas, a resposta, já paga,
    segue para quem pediu."""
    u = usage_ or {}
    try:
        store.USAGE.record(kind, (u.get("entrada", 0) + u.get("cache_lida", 0) + u.get("cache_gravada", 0)) * 4, u.get("saida", 0) * 4,
                      seconds, error, ia=model)
        if not error or u.get("entrada") or u.get("saida"):
            context.COSTS.record(kind, model, u)
    except OSError as e:
        settings.log("Uso da IA: não consegui guardar as contas:", e)
HUB_KEYS = (*(f"{q}_{k}" for q in settings.KEY_RE for k in ("chave", "modelo")), "central_apps", "openrouter_pagos")


def publish_central(c=None):
    """O share/correria/central.json, para os outros apps (sem segredo). Sem o config.json abrir, o que está publicado continua valendo."""
    c = c or config.load_config()
    if store.did_not_open(settings.CONFIG_FILE):
        return None
    return context.CENTRAL.publish(dict(c, openrouter_fotos=context.MODELS.reads_photos("openrouter", c["openrouter_modelo"])), *app_link.own_address("CORRERIA_URL_INTERNA", settings.PORT))


def _provider(body):
    prov = body.get("provedor")
    if prov not in model_list.RECURRINGS:
        raise ValueError("Provedor desconhecido.")
    return prov


def hub_key(body):
    """Configurações › Integrações › Gemini, Claude, ChatGPT ou OpenRouter: Salvar e testar (o Gemini faz um vetor; os outros leem a lista de
    modelos, que não gasta) e guarda; vazio apaga. A lista de modelos vem junto; a chave nova começa no modelo padrão."""
    prov = _provider(body)
    v = str(body.get("chave") or "").strip()
    if not v:
        with MODELS_LOCK:
            config.save_config({f"{prov}_chave": ""})
        if prov == "openrouter":
            openrouter.DAY.clear()
        return state.app_state()
    if prov == "chatgpt" and settings.CLAUDE_KEY_RE.match(v):
        raise ValueError("Essa chave é do Claude. A do ChatGPT vem de platform.openai.com.")
    if prov == "chatgpt" and settings.OPENROUTER_CHAVE_RE.match(v):
        raise ValueError("Essa chave é do OpenRouter. A do ChatGPT vem de platform.openai.com.")
    if not settings.KEY_RE[prov].match(v):
        raise ValueError(f"Essa chave parece incompleta. A chave do {central.AI_NAME[prov]} começa com {settings.KEY_STARTS[prov]}.")
    item_list = []
    try:
        if prov == "gemini":
            provider_apis.testar_gemini(v)
        else:
            if prov == "openrouter":
                openrouter.check_key(v)
            item_list = provider_apis.list_items(prov, v)
    except provider_apis.ProviderError as e:
        raise ValueError(str(e)) from None
    if prov == "gemini":
        try:
            item_list = provider_apis.list_gemini(v)
        except provider_apis.ProviderError as e:  # a chave vale (o vetor veio): a lista fica para a próxima hora
            settings.log(f"Modelos: não consegui ler a lista do Gemini agora: {e.technical}")
    with MODELS_LOCK:
        new_one = not config.load_config()[f"{prov}_chave"]
        if item_list:
            context.MODELS.stash(prov, item_list, other_key=config.load_config()[f"{prov}_chave"] != v)
        config.save_config({f"{prov}_chave": v, **({f"{prov}_modelo": context.MODELS.default_value(prov)} if new_one else {})})
    if not new_one:
        _replace_if_left(prov, v)  # a outra chave pode não ter o modelo de antes
    return state.app_state()


# ---------- O campo Modelo com a lista do Google, da Anthropic e da OpenAI (model_list.py) ----------
MODELS_LOCK = threading.Lock()  # quem muda o modelo ou a chave confere e grava aqui; sempre antes da TRAVA e nunca com um pedido no meio
_READING_MODELS = {prov: threading.Lock() for prov in model_list.RECURRINGS}  # uma leitura de cada vez por provedor
_REREAD_AT = {}  # provedor → quando um modelo que não existe mandou ler a lista de novo


def testar_modelo(prov, key, model):
    """Um pedido de verdade bem pequeno no modelo, com o que os apps pedem; gasta, e entra no Uso da IA. ProviderError: não
    respondeu."""
    beginning = time.time()
    try:
        u = provider_apis.testar_modelo(prov, key, model)
    except provider_apis.ProviderError as e:
        record_direct(f"teste:{prov}", model, e.usage, time.time() - beginning, e.technical)
        raise
    record_direct(f"teste:{prov}", u.get("modelo") or model, u, time.time() - beginning, None)


def _exists(prov, key, model):
    """O modelo responde a um pedido? Só o 404 quer dizer que não; outro erro sobe."""
    try:
        testar_modelo(prov, key, model)
    except provider_apis.ProviderError as e:
        if e.code != 404:
            raise
        return False
    return True


def _replace_if_left(prov, key, disappeared=False):
    """Se o modelo escolhido saiu do ar, entra o da mesma linha ou o padrão, com o aviso embaixo do campo. Na dúvida (sem lista, sem
    resposta), fica o que está. sumiu: um pedido acabou de responder que ele não existe; se a lista ainda o mostra, dois pedidos pequenos
    decidem: ele não responde, e o que vai entrar responde."""
    current = config.load_config()[f"{prov}_modelo"]
    new_item = context.MODELS.successor(prov, current)
    if not new_item:
        return
    try:
        stays = context.MODELS.serve(prov, current) or provider_apis.is_online(prov, key, current)
        if stays and disappeared:
            stays = _exists(prov, key, current) or not _exists(prov, key, new_item)
    except provider_apis.ProviderError as e:
        settings.log(f"Modelos: não consegui conferir o {context.MODELS.name(prov, current)} agora: {e.technical}")
        return
    if stays:
        return
    with MODELS_LOCK:
        c = config.load_config()
        if (c[f"{prov}_chave"], c[f"{prov}_modelo"]) != (key, current):  # a pessoa mudou enquanto isso
            return
        config.save_config({f"{prov}_modelo": new_item})
        context.MODELS.replaced(prov, current, new_item)
    settings.log(f"Modelos: o {context.MODELS.name(prov, current)} saiu do ar, e o {context.MODELS.name(prov, new_item)} entrou no lugar.")


THE_NEWEST = "novo"  # a primeira escolha do campo Modelo, no lugar do id de um modelo


def _upload_newest(prov, key):
    """Com O mais novo ligado, o do mesmo tipo que acabou de sair entra sozinho depois de responder a um teste. Não respondeu: fica o de
    antes, e tenta de novo no dia seguinte."""
    c = config.load_config()
    current = c[f"{prov}_modelo"]
    target = context.MODELS.newest(prov, current) if c[f"{prov}_novo"] else current
    if target == current or not context.MODELS.can_try(prov, target):
        return
    try:
        testar_modelo(prov, key, target)
    except provider_apis.ProviderError as e:
        context.MODELS.did_not_answer(prov, target)
        settings.log(f"Modelos: o {context.MODELS.name(prov, target)} não respondeu ao teste, e fica o {context.MODELS.name(prov, current)}: {e.technical}")
        return
    with MODELS_LOCK:
        c = config.load_config()
        if (c[f"{prov}_chave"], c[f"{prov}_modelo"], c[f"{prov}_novo"]) != (key, current, True):  # a pessoa mudou enquanto isso
            return
        config.save_config({f"{prov}_modelo": target})
        context.MODELS.rose(prov, current, target)
    settings.log(f"Modelos: o {context.MODELS.name(prov, target)} entrou no lugar do {context.MODELS.name(prov, current)} (O mais novo).")


def notify_models():
    """Um aviso só no celular de quem recebe, com o que saiu desde o último. Com o aviso desligado, o que sai conta
    como avisado: ligar depois não conta o que passou. O que o Home Assistant não aceitou fica para a hora seguinte."""
    c = config.load_config()
    missing = {prov: sentences for prov in model_list.RECURRINGS if (sentences := context.MODELS.rows(prov, c[f"{prov}_modelo"], to_be_notified=True))}
    if missing and settings.TOKEN and c["modelo_aviso"] and c["modelo_para"]:
        try:
            targets = [cel for p in notices.people_with_phone(True) if p["id"] in c["modelo_para"] for cel in p["celulares"]]
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
            settings.log("Aviso de modelo novo: não consegui ver os celulares das pessoas:", e)
            return
        text = " ".join(t for sentences in missing.values() for t in sentences)
        soon = [model_list.leaving_text(x) for prov in missing if (x := context.MODELS.leaving(prov, c[f"{prov}_modelo"]))]
        title = notices.TITLE_LEAVING if all(t in soon for sentences in missing.values() for t in sentences) else notices.TITLE_MODEL
        if targets and not notices.send_notice(list(dict.fromkeys(targets)), title, text, "correria-modelo", group="correria-modelo", channel="Modelos de IA", open_=f"/modelos/{next(iter(missing))}"):
            return
    for prov in missing:
        context.MODELS.did_notify(prov, c[f"{prov}_modelo"])


def renew_models(prov, disappeared=False):
    """Lê a lista de modelos de novo. Sem internet, com a chave recusada ou com a lista vazia, fica a de antes. sumiu: um
    pedido respondeu que o modelo escolhido não existe."""
    if not _READING_MODELS[prov].acquire(blocking=False):
        return
    try:
        key = config.load_config()[f"{prov}_chave"]
        if not key:
            return
        item_list = provider_apis.list_items(prov, key)
        with MODELS_LOCK:
            if config.load_config()[f"{prov}_chave"] != key or not context.MODELS.stash(prov, item_list):
                return
        _upload_newest(prov, key)
        _replace_if_left(prov, key, disappeared)
    except provider_apis.ProviderError as e:
        settings.log(f"Modelos: não consegui ler a lista do {central.AI_NAME[prov]} agora: {e.technical}")
    except Exception as e:  # noqa: BLE001
        settings.log("Modelos:", e)
    finally:
        _READING_MODELS[prov].release()


DAY_USAGE_AGE = 120  # segundos: com a tela aberta, o uso do dia do OpenRouter é lido de novo depois disso


def refresh_day_usage(c, wait=False):
    """O uso do dia do OpenRouter, lido em segundo plano quando o que está na memória é velho. A falha fica para a próxima vez."""
    key = c["openrouter_chave"]
    if not key or not openrouter.DAY.ask(DAY_USAGE_AGE):
        return

    def read():
        try:
            openrouter.check_key(key)
        except provider_apis.ProviderError as e:
            settings.log(f"OpenRouter: não consegui ler o uso do dia: {e.technical}")
    if wait:
        read()
    else:
        threading.Thread(target=read, daemon=True, name="openrouter-day").start()


def check_models(on_enable=False):
    """Ao ligar o app e de hora em hora: os preços, uma vez por dia e só com uma chave que gasta (os oficiais e, para o que falta neles, os do
    models.dev); a lista de cada chave, quando a guardada tem mais de 12 horas; e o aviso do que saiu."""
    c = config.load_config()
    companies = [prov for prov, _ in prices.SOURCES.values() if c[f"{prov}_chave"]]
    if companies:
        tables.TABLES.refresh()
        if prices.is_needed(companies, [x["id"] for prov in companies for x in context.MODELS.item_list(prov, c[f"{prov}_modelo"])]):
            context.PRICES.refresh()
    for prov in model_list.RECURRINGS:
        if on_enable or context.MODELS.stale(prov):
            renew_models(prov)
    publish_new_models()
    refresh_day_usage(config.load_config(), wait=True)
    notify_models()


_PUBLISHED = {"modelos": None}


def publish_new_models():
    """O modelo de fala ou o de sentido trocou sozinho: o central.json diz o novo aos outros módulos."""
    now = (provider_apis.embedding_model(), provider_apis.speech_model("gemini"), provider_apis.speech_model("chatgpt"))
    if _PUBLISHED["modelos"] not in (None, now):
        publish_central()
    _PUBLISHED["modelos"] = now


def model_gone(prov):
    """Um pedido respondeu que o modelo não existe: lê a lista na hora, sem segurar a resposta, no máximo uma vez por minuto.
    Com uma leitura no meio, nada: os pedidos pequenos dela também passam por aqui, e o minuto fica para o próximo que falhar."""
    now = time.time()
    if now - _REREAD_AT.get(prov, 0) >= 60 and not _READING_MODELS[prov].locked():
        _REREAD_AT[prov] = now
        threading.Thread(target=renew_models, args=(prov, True), daemon=True).start()


provider_apis.on_disappear = model_gone
gemini_options.thinks = lambda model: context.MODELS.thinks(model)


def hub_model(body):
    """O campo Modelo: um pedido bem pequeno no escolhido e, se ele responde, fica; senão, continua o de antes (a conta pode não ter aquele
    modelo, ou a chave grátis pode não valer nele). O mais novo troca sozinho daí em diante; escolher um modelo desliga."""
    prov, model = _provider(body), body.get("modelo")
    c = config.load_config()
    key, current = c[f"{prov}_chave"], c[f"{prov}_modelo"]
    if not key:
        raise ValueError(home_ai.missing_key(prov))
    if (new_item := model == THE_NEWEST and prov != "openrouter"):
        model = context.MODELS.newest(prov, current)
    elif model not in [m["id"] for m in context.MODELS.item_list(prov, current, c["openrouter_pagos"])]:
        raise ValueError("Modelo desconhecido.")
    if model != current:
        try:
            testar_modelo(prov, key, model)
        except provider_apis.ProviderError as e:
            settings.log(f"Modelos: o {context.MODELS.name(prov, model)} não respondeu ao teste: {e.technical}")
            why = f"O {context.MODELS.name(prov, model)} não funcionou com esta chave." if e.code in (400, 404) and not getattr(e, "plain", False) else str(e)
            raise ValueError(f"{why} Continua o {context.MODELS.name(prov, current)}.") from None
    with MODELS_LOCK:
        if config.load_config()[f"{prov}_chave"] != key:
            raise ValueError(f"A chave do {central.AI_NAME[prov]} mudou. Escolha o modelo de novo.")
        config.save_config({f"{prov}_modelo": model, f"{prov}_novo": new_item})
    return state.app_state()


def hub_seen(body):
    """Alguém abriu a lista de modelos: o que saiu e a troca do O mais novo já foram vistos."""
    prov = _provider(body)
    context.MODELS.saw(prov, config.load_config()[f"{prov}_modelo"])
    return state.app_state()


def openrouter_state(c):
    """O que só o cartão do OpenRouter mostra: os pagos na lista, a outra IA do limite do dia (e as que podem ser) e os pedidos grátis de hoje; sem
    a chave, quantos o OpenRouter dá (da tabela)."""
    refresh_day_usage(c)
    others = [{"id": q, "nome": n} for q, n in settings.WHO_ANSWERS.items() if (q != "openrouter" and c[f"{q}_chave"] if q != "ha" else home_assistant.ha_ais())]
    return {"pagos": c["openrouter_pagos"], "reserva": c["openrouter_reserva"], "reservas": others, "hoje": openrouter.DAY.show(), **({} if c["openrouter_chave"] else {"limites": dict(openrouter.LIMITS)})}


def hub_state(c):
    """O que a tela vê da central: só o fim das chaves, os modelos, a chave dos apps, os limites e quem usou; e, do campo Modelo, O mais
    novo (novo: ligado; mais_novo: qual é), o indicado de cada provedor e as linhas de um modelo que saiu, até alguém abrir a lista."""
    def card(prov):
        m, recommended = c[f"{prov}_modelo"], starting_models.recommended(prov)
        has_left, rows, soon = context.MODELS.has_left(prov, m), context.MODELS.rows(prov, m), context.MODELS.leaving(prov, m)
        extra = openrouter_state(c) if prov == "openrouter" else {}
        priced = lambda x: dict(x, preco=list(row[:2])) if "preco" not in x and (row := provider_apis.price(x["id"])) else x  # noqa: E731
        return {**extra, "chave": config._end(c[f"{prov}_chave"]), "modelo": m, "novo": c[f"{prov}_novo"], "mais_novo": context.MODELS.newest(prov, m),
                "modelos": [dict(priced(x), indicado=True) if provider_apis.without_date(x["id"]) == recommended else priced(x) for x in context.MODELS.item_list(prov, m, c["openrouter_pagos"])],
                **({"saiu": has_left} if has_left else {}), **({"vai_sair": model_list.leaving_text(soon)} if soon else {}), **({"linhas": rows} if rows else {})}
    return {**{prov: card(prov) for prov in model_list.RECURRINGS},
            "apps": c["central_apps"], "limites": c["central_limites"], "opcoes": {k: list(v) for k, v in central.LIMIT_OPTIONS.items()},
            "usado": context.CENTRAL.used()}


def state_cost():
    """O custo do mês para a tela, com o nome dos modelos que ainda não estão na tabela de preços."""
    r = context.COSTS.summary()
    return dict(r, precos_em=provider_apis.prices_day(), sem_preco=[context.MODELS.name(provider_apis.provider(m) or "gemini", m) for m in r["sem_preco"]])
