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
def registrar_direta(tipo, modelo, uso_, segundos, erro):
    """Uma chamada direta (Claude, Gemini, ChatGPT ou OpenRouter) no Uso da IA e no custo. O usage_estimate.py conta letras e divide por 4: aqui vão os tokens de
    verdade vezes 4. A que deu erro depois de cobrada também entra no custo; sem lugar no disco para as contas, a resposta, já paga,
    segue para quem pediu."""
    u = uso_ or {}
    try:
        store.USO.registrar(tipo, (u.get("entrada", 0) + u.get("cache_lida", 0) + u.get("cache_gravada", 0)) * 4, u.get("saida", 0) * 4,
                      segundos, erro, ia=modelo)
        if not erro or u.get("entrada") or u.get("saida"):
            context.CUSTOS.registrar(tipo, modelo, u)
    except OSError as e:
        settings.log("Uso da IA: não consegui guardar as contas:", e)
CENTRAL_CHAVES = (*(f"{q}_{k}" for q in settings.CHAVE_RE for k in ("chave", "modelo")), "central_apps", "openrouter_pagos")


def publicar_central(c=None):
    """O share/correria/central.json, para os outros apps (sem segredo). Sem o config.json abrir, o que está publicado continua valendo."""
    c = c or config.ler_config()
    if store.nao_abriu(settings.CONFIG_ARQ):
        return None
    return context.CENTRAL.publicar(dict(c, openrouter_fotos=context.MODELOS.reads_photos("openrouter", c["openrouter_modelo"])), *app_link.endereco("CORRERIA_URL_INTERNA", settings.PORTA))


def _provedor(corpo):
    prov = corpo.get("provedor")
    if prov not in model_list.FIXOS:
        raise ValueError("Provedor desconhecido.")
    return prov


def central_chave(corpo):
    """Configurações › Integrações › Gemini, Claude, ChatGPT ou OpenRouter: Salvar e testar (o Gemini faz um vetor; os outros leem a lista de
    modelos, que não gasta) e guarda; vazio apaga. A lista de modelos vem junto; a chave nova começa no modelo padrão."""
    prov = _provedor(corpo)
    v = str(corpo.get("chave") or "").strip()
    if not v:
        with TRAVA_MODELOS:
            config.salvar_config({f"{prov}_chave": ""})
        if prov == "openrouter":
            openrouter.DAY.clear()
        return state.estado()
    if prov == "chatgpt" and settings.CLAUDE_CHAVE_RE.match(v):
        raise ValueError("Essa chave é do Claude. A do ChatGPT vem de platform.openai.com.")
    if prov == "chatgpt" and settings.OPENROUTER_CHAVE_RE.match(v):
        raise ValueError("Essa chave é do OpenRouter. A do ChatGPT vem de platform.openai.com.")
    if not settings.CHAVE_RE[prov].match(v):
        raise ValueError(f"Essa chave parece incompleta. A chave do {central.NOME_IA[prov]} começa com {settings.CHAVE_COMECA[prov]}.")
    lista = []
    try:
        if prov == "gemini":
            provider_apis.testar_gemini(v)
        else:
            if prov == "openrouter":
                openrouter.check_key(v)
            lista = provider_apis.listar(prov, v)
    except provider_apis.ErroProvedor as e:
        raise ValueError(str(e)) from None
    if prov == "gemini":
        try:
            lista = provider_apis.listar_gemini(v)
        except provider_apis.ErroProvedor as e:  # a chave vale (o vetor veio): a lista fica para a próxima hora
            settings.log(f"Modelos: não consegui ler a lista do Gemini agora: {e.tecnico}")
    with TRAVA_MODELOS:
        nova = not config.ler_config()[f"{prov}_chave"]
        if lista:
            context.MODELOS.guardar(prov, lista, outra_chave=config.ler_config()[f"{prov}_chave"] != v)
        config.salvar_config({f"{prov}_chave": v, **({f"{prov}_modelo": context.MODELOS.padrao(prov)} if nova else {})})
    if not nova:
        _trocar_se_saiu(prov, v)  # a outra chave pode não ter o modelo de antes
    return state.estado()


# ---------- O campo Modelo com a lista do Google, da Anthropic e da OpenAI (model_list.py) ----------
TRAVA_MODELOS = threading.Lock()  # quem muda o modelo ou a chave confere e grava aqui; sempre antes da TRAVA e nunca com um pedido no meio
_LENDO_MODELOS = {prov: threading.Lock() for prov in model_list.FIXOS}  # uma leitura de cada vez por provedor
_RELIDO_EM = {}  # provedor → quando um modelo que não existe mandou ler a lista de novo


def testar_modelo(prov, chave, modelo):
    """Um pedido de verdade bem pequeno no modelo, com o que os apps pedem; gasta, e entra no Uso da IA. ErroProvedor: não
    respondeu."""
    comeco = time.time()
    try:
        u = provider_apis.testar_modelo(prov, chave, modelo)
    except provider_apis.ErroProvedor as e:
        registrar_direta(f"teste:{prov}", modelo, e.uso, time.time() - comeco, e.tecnico)
        raise
    registrar_direta(f"teste:{prov}", u.get("modelo") or modelo, u, time.time() - comeco, None)


def _existe(prov, chave, modelo):
    """O modelo responde a um pedido? Só o 404 quer dizer que não; outro erro sobe."""
    try:
        testar_modelo(prov, chave, modelo)
    except provider_apis.ErroProvedor as e:
        if e.codigo != 404:
            raise
        return False
    return True


def _trocar_se_saiu(prov, chave, sumiu=False):
    """Se o modelo escolhido saiu do ar, entra o da mesma linha ou o padrão, com o aviso embaixo do campo. Na dúvida (sem lista, sem
    resposta), fica o que está. sumiu: um pedido acabou de responder que ele não existe; se a lista ainda o mostra, dois pedidos pequenos
    decidem: ele não responde, e o que vai entrar responde."""
    atual = config.ler_config()[f"{prov}_modelo"]
    novo = context.MODELOS.sucessor(prov, atual)
    if not novo:
        return
    try:
        fica = context.MODELOS.serve(prov, atual) or provider_apis.no_ar(prov, chave, atual)
        if fica and sumiu:
            fica = _existe(prov, chave, atual) or not _existe(prov, chave, novo)
    except provider_apis.ErroProvedor as e:
        settings.log(f"Modelos: não consegui conferir o {context.MODELOS.nome(prov, atual)} agora: {e.tecnico}")
        return
    if fica:
        return
    with TRAVA_MODELOS:
        c = config.ler_config()
        if (c[f"{prov}_chave"], c[f"{prov}_modelo"]) != (chave, atual):  # a pessoa mudou enquanto isso
            return
        config.salvar_config({f"{prov}_modelo": novo})
        context.MODELOS.trocou(prov, atual, novo)
    settings.log(f"Modelos: o {context.MODELOS.nome(prov, atual)} saiu do ar, e o {context.MODELOS.nome(prov, novo)} entrou no lugar.")


O_MAIS_NOVO = "novo"  # a primeira escolha do campo Modelo, no lugar do id de um modelo


def _subir_o_mais_novo(prov, chave):
    """Com O mais novo ligado, o do mesmo tipo que acabou de sair entra sozinho depois de responder a um teste. Não respondeu: fica o de
    antes, e tenta de novo no dia seguinte."""
    c = config.ler_config()
    atual = c[f"{prov}_modelo"]
    alvo = context.MODELOS.mais_novo(prov, atual) if c[f"{prov}_novo"] else atual
    if alvo == atual or not context.MODELOS.pode_tentar(prov, alvo):
        return
    try:
        testar_modelo(prov, chave, alvo)
    except provider_apis.ErroProvedor as e:
        context.MODELOS.nao_respondeu(prov, alvo)
        settings.log(f"Modelos: o {context.MODELOS.nome(prov, alvo)} não respondeu ao teste, e fica o {context.MODELOS.nome(prov, atual)}: {e.tecnico}")
        return
    with TRAVA_MODELOS:
        c = config.ler_config()
        if (c[f"{prov}_chave"], c[f"{prov}_modelo"], c[f"{prov}_novo"]) != (chave, atual, True):  # a pessoa mudou enquanto isso
            return
        config.salvar_config({f"{prov}_modelo": alvo})
        context.MODELOS.subiu(prov, atual, alvo)
    settings.log(f"Modelos: o {context.MODELOS.nome(prov, alvo)} entrou no lugar do {context.MODELOS.nome(prov, atual)} (O mais novo).")


def avisar_modelos():
    """Um aviso só no celular de quem recebe, com o que saiu desde o último. Com o aviso desligado, o que sai conta
    como avisado: ligar depois não conta o que passou. O que o Home Assistant não aceitou fica para a hora seguinte."""
    c = config.ler_config()
    falta = {prov: frases for prov in model_list.FIXOS if (frases := context.MODELOS.linhas(prov, c[f"{prov}_modelo"], por_avisar=True))}
    if falta and settings.TOKEN and c["modelo_aviso"] and c["modelo_para"]:
        try:
            alvos = [cel for p in notices.pessoas_com_celular(True) if p["id"] in c["modelo_para"] for cel in p["celulares"]]
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
            settings.log("Aviso de modelo novo: não consegui ver os celulares das pessoas:", e)
            return
        texto = " ".join(t for frases in falta.values() for t in frases)
        soon = [model_list.leaving_text(x) for prov in falta if (x := context.MODELOS.leaving(prov, c[f"{prov}_modelo"]))]
        title = notices.TITLE_LEAVING if all(t in soon for frases in falta.values() for t in frases) else notices.TITULO_MODELO
        if alvos and not notices.mandar_aviso(list(dict.fromkeys(alvos)), title, texto, "correria-modelo", grupo="correria-modelo", canal="Modelos de IA", abrir=f"/modelos/{next(iter(falta))}"):
            return
    for prov in falta:
        context.MODELOS.avisou(prov, c[f"{prov}_modelo"])


def renovar_modelos(prov, sumiu=False):
    """Lê a lista de modelos de novo. Sem internet, com a chave recusada ou com a lista vazia, fica a de antes. sumiu: um
    pedido respondeu que o modelo escolhido não existe."""
    if not _LENDO_MODELOS[prov].acquire(blocking=False):
        return
    try:
        chave = config.ler_config()[f"{prov}_chave"]
        if not chave:
            return
        lista = provider_apis.listar(prov, chave)
        with TRAVA_MODELOS:
            if config.ler_config()[f"{prov}_chave"] != chave or not context.MODELOS.guardar(prov, lista):
                return
        _subir_o_mais_novo(prov, chave)
        _trocar_se_saiu(prov, chave, sumiu)
    except provider_apis.ErroProvedor as e:
        settings.log(f"Modelos: não consegui ler a lista do {central.NOME_IA[prov]} agora: {e.tecnico}")
    except Exception as e:  # noqa: BLE001
        settings.log("Modelos:", e)
    finally:
        _LENDO_MODELOS[prov].release()


DAY_USAGE_AGE = 120  # segundos: com a tela aberta, o uso do dia do OpenRouter é lido de novo depois disso


def refresh_day_usage(c, wait=False):
    """O uso do dia do OpenRouter, lido em segundo plano quando o que está na memória é velho. A falha fica para a próxima vez."""
    key = c["openrouter_chave"]
    if not key or not openrouter.DAY.ask(DAY_USAGE_AGE):
        return

    def read():
        try:
            openrouter.check_key(key)
        except provider_apis.ErroProvedor as e:
            settings.log(f"OpenRouter: não consegui ler o uso do dia: {e.tecnico}")
    if wait:
        read()
    else:
        threading.Thread(target=read, daemon=True, name="openrouter-day").start()


def conferir_modelos(ao_ligar=False):
    """Ao ligar o app e de hora em hora: os preços, uma vez por dia e só com uma chave que gasta (os oficiais e, para o que falta neles, os do
    models.dev); a lista de cada chave, quando a guardada tem mais de 12 horas; e o aviso do que saiu."""
    c = config.ler_config()
    companies = [prov for prov, _ in prices.SOURCES.values() if c[f"{prov}_chave"]]
    if companies:
        tables.TABLES.refresh()
        if prices.is_needed(companies, [x["id"] for prov in companies for x in context.MODELOS.lista(prov, c[f"{prov}_modelo"])]):
            context.PRICES.refresh()
    for prov in model_list.FIXOS:
        if ao_ligar or context.MODELOS.velha(prov):
            renovar_modelos(prov)
    publish_new_models()
    refresh_day_usage(config.ler_config(), wait=True)
    avisar_modelos()


_PUBLISHED = {"modelos": None}


def publish_new_models():
    """O modelo de fala ou o de sentido trocou sozinho: o central.json diz o novo aos outros módulos."""
    now = (provider_apis.embedding_model(), provider_apis.speech_model("gemini"), provider_apis.speech_model("chatgpt"))
    if _PUBLISHED["modelos"] not in (None, now):
        publicar_central()
    _PUBLISHED["modelos"] = now


def modelo_sumiu(prov):
    """Um pedido respondeu que o modelo não existe: lê a lista na hora, sem segurar a resposta, no máximo uma vez por minuto.
    Com uma leitura no meio, nada: os pedidos pequenos dela também passam por aqui, e o minuto fica para o próximo que falhar."""
    agora = time.time()
    if agora - _RELIDO_EM.get(prov, 0) >= 60 and not _LENDO_MODELOS[prov].locked():
        _RELIDO_EM[prov] = agora
        threading.Thread(target=renovar_modelos, args=(prov, True), daemon=True).start()


provider_apis.ao_sumir = modelo_sumiu
gemini_options.thinks = lambda model: context.MODELOS.thinks(model)


def central_modelo(corpo):
    """O campo Modelo: um pedido bem pequeno no escolhido e, se ele responde, fica; senão, continua o de antes (a conta pode não ter aquele
    modelo, ou a chave grátis pode não valer nele). O mais novo troca sozinho daí em diante; escolher um modelo desliga."""
    prov, modelo = _provedor(corpo), corpo.get("modelo")
    c = config.ler_config()
    chave, atual = c[f"{prov}_chave"], c[f"{prov}_modelo"]
    if not chave:
        raise ValueError(home_ai.falta_chave(prov))
    if (novo := modelo == O_MAIS_NOVO and prov != "openrouter"):
        modelo = context.MODELOS.mais_novo(prov, atual)
    elif modelo not in [m["id"] for m in context.MODELOS.lista(prov, atual, c["openrouter_pagos"])]:
        raise ValueError("Modelo desconhecido.")
    if modelo != atual:
        try:
            testar_modelo(prov, chave, modelo)
        except provider_apis.ErroProvedor as e:
            settings.log(f"Modelos: o {context.MODELOS.nome(prov, modelo)} não respondeu ao teste: {e.tecnico}")
            porque = f"O {context.MODELOS.nome(prov, modelo)} não funcionou com esta chave." if e.codigo in (400, 404) and not getattr(e, "plain", False) else str(e)
            raise ValueError(f"{porque} Continua o {context.MODELOS.nome(prov, atual)}.") from None
    with TRAVA_MODELOS:
        if config.ler_config()[f"{prov}_chave"] != chave:
            raise ValueError(f"A chave do {central.NOME_IA[prov]} mudou. Escolha o modelo de novo.")
        config.salvar_config({f"{prov}_modelo": modelo, f"{prov}_novo": novo})
    return state.estado()


def central_vistos(corpo):
    """Alguém abriu a lista de modelos: o que saiu e a troca do O mais novo já foram vistos."""
    prov = _provedor(corpo)
    context.MODELOS.viu(prov, config.ler_config()[f"{prov}_modelo"])
    return state.estado()


def openrouter_state(c):
    """O que só o cartão do OpenRouter mostra: os pagos na lista, a outra IA do limite do dia (e as que podem ser) e os pedidos grátis de hoje; sem
    a chave, quantos o OpenRouter dá (da tabela)."""
    refresh_day_usage(c)
    others = [{"id": q, "nome": n} for q, n in settings.QUEM_RESPONDE.items() if (q != "openrouter" and c[f"{q}_chave"] if q != "ha" else home_assistant.ias_ha())]
    return {"pagos": c["openrouter_pagos"], "reserva": c["openrouter_reserva"], "reservas": others, "hoje": openrouter.DAY.show(), **({} if c["openrouter_chave"] else {"limites": dict(openrouter.LIMITS)})}


def central_estado(c):
    """O que a tela vê da central: só o fim das chaves, os modelos, a chave dos apps, os limites e quem usou; e, do campo Modelo, O mais
    novo (novo: ligado; mais_novo: qual é), o indicado de cada provedor e as linhas de um modelo que saiu, até alguém abrir a lista."""
    def cartao(prov):
        m, indicado = c[f"{prov}_modelo"], starting_models.recommended(prov)
        saiu, linhas, soon = context.MODELOS.saiu(prov, m), context.MODELOS.linhas(prov, m), context.MODELOS.leaving(prov, m)
        extra = openrouter_state(c) if prov == "openrouter" else {}
        priced = lambda x: dict(x, preco=list(row[:2])) if "preco" not in x and (row := provider_apis.preco(x["id"])) else x  # noqa: E731
        return {**extra, "chave": config._fim(c[f"{prov}_chave"]), "modelo": m, "novo": c[f"{prov}_novo"], "mais_novo": context.MODELOS.mais_novo(prov, m),
                "modelos": [dict(priced(x), indicado=True) if provider_apis.sem_data(x["id"]) == indicado else priced(x) for x in context.MODELOS.lista(prov, m, c["openrouter_pagos"])],
                **({"saiu": saiu} if saiu else {}), **({"vai_sair": model_list.leaving_text(soon)} if soon else {}), **({"linhas": linhas} if linhas else {})}
    return {**{prov: cartao(prov) for prov in model_list.FIXOS},
            "apps": c["central_apps"], "limites": c["central_limites"], "opcoes": {k: list(v) for k, v in central.LIMITES_OPCOES.items()},
            "usado": context.CENTRAL.usado()}


def custo_estado():
    """O custo do mês para a tela, com o nome dos modelos que ainda não estão na tabela de preços."""
    r = context.CUSTOS.resumo()
    return dict(r, precos_em=provider_apis.prices_day(), sem_preco=[context.MODELOS.nome(provider_apis.provedor(m) or "gemini", m) for m in r["sem_preco"]])
