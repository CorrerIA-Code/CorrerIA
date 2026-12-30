"""Quem responde na Conversa, no WhatsApp e no Telegram, e o Sim que faz a mudança."""
import json
import os
import re
import secrets
import threading
import time
from shared import usage_estimate
from collections import deque
from datetime import datetime, timedelta

from helpers import messengers
from integrations import apps
from ai import direct
from ai import ai_correria as ia
from ai import openrouter
from ai import openrouter_chat
from ai import ai_files, provider_apis
from services import rounds
from ai import app_tools, memory, providers
import context
from integrations import home_assistant
from services import config, messages, round_steps
import settings
from shared.text import fold_keep_spaces

# O que a IA está fazendo agora em cada conversa da tela («Consultando o InventarIA…»), para a tela mostrar
STEPS = {}
# O que o último sim fez em cada conversa (por 10 minutos), para o Desfazer
DONE_ONES = {}
UNDO_SEC = 10 * 60


def _pending_valid(p):
    return isinstance(p, dict) and isinstance(p.get("acoes"), list) and str(p.get("em") or "") >= (datetime.now() - timedelta(seconds=settings.PENDING_VALID)).isoformat(timespec="seconds")


def grab_pending(key, change_info=""):
    """A mudança que espera o "sim" dessa conversa (sai da lista: vale uma resposta só). mudanca: o código da que a pessoa está lendo; se a que
    espera já é outra, ela fica, e aqui não vem nada."""
    with settings.LOCK:
        c = messages.read_conversations()
        p = c["pendentes"].get(key)
        if p is None or (change_info and p.get("id") and p["id"] != change_info):
            return None
        c["pendentes"].pop(key)
        messages._write_conversations(c)
    return p["acoes"] if _pending_valid(p) else None


def store_pending(key, actions):
    """Guarda (ou, sem acoes, tira) a mudança que espera o sim. Devolve o código dela (vai no Sim e no Não)."""
    code_id = secrets.token_hex(4) if actions else None
    with settings.LOCK:
        c = messages.read_conversations()
        if actions:
            c["pendentes"][key] = {"id": code_id, "em": settings.now_iso(), "acoes": actions}
        else:
            c["pendentes"].pop(key, None)
        messages._write_conversations(c)
    return code_id


def pending_id(key):
    """O código da mudança que espera o sim agora nessa conversa, ou None."""
    p = messages.read_conversations()["pendentes"].get(key)
    return p.get("id") if _pending_valid(p) else None


# O «Sim» só vale para a mudança que está em cima dele: quando ela já foi trocada por outra, nada é feito
SWAPPED = "Essa mudança já foi trocada por outra. Confira a de agora."
NO_WAIT = "Essa mudança não espera mais o Sim. Veja como ficou."


# As últimas fotos que cada conversa mandou, para a ferramenta que recebe foto. Só na memória, por 30 minutos: não ficam em disco nem nas
# conversas guardadas. Todas as que chegam juntas (várias na mesma mensagem, o álbum do WhatsApp); a mensagem seguinte com foto é
# outro assunto e troca as de antes.
PHOTOS = {}
PHOTOS_LOCK = threading.RLock()  # o webhook e a tela mexem no FOTOS ao mesmo tempo
PHOTO_SEC = 30 * 60
MINI_RE = re.compile(r"^data:image/jpeg;base64,[A-Za-z0-9+/]+=*$")


def store_photo(key, attachment, do_merge=False):
    """anexo: uma foto ({tipo, nome, b64}), uma lista delas ou None (tira as fotos da conversa). juntar: junta às de antes
    (a próxima foto do mesmo álbum); sem ele, troca."""
    now = time.time()
    with PHOTOS_LOCK:
        for k in [k for k, v in list(PHOTOS.items()) if now - v["em"] > PHOTO_SEC]:
            PHOTOS.pop(k, None)
        new_list = [a for a in (attachment if isinstance(attachment, list) else [attachment]) if isinstance(a, dict)]
        if not new_list:
            PHOTOS.pop(key, None)
            return
        while len(PHOTOS) >= 20 and key not in PHOTOS:
            PHOTOS.pop(min(PHOTOS, key=lambda k: PHOTOS[k]["em"]))
        before = PHOTOS.get(key)
        item_list = (before["anexos"] if before and do_merge else []) + new_list
        PHOTOS[key] = {"em": now, "anexos": item_list, "lido": {}}


def read_of(key):
    """O que as ferramentas já leram do arquivo desta conversa ({chamada: texto}); vai embora com o arquivo."""
    v = PHOTOS.get(key)
    return v.setdefault("lido", {}) if v and time.time() - v["em"] <= PHOTO_SEC else {}


# O erro de um app, na tela, é a primeira frase dele, sem os ids nem a lista técnica (essa parte é para a IA)
def error_for_humans(text):
    t = " ".join(str(text or "").split())
    t = re.sub(r"\s*\((?:[a-z]+[-_.:])+[a-z0-9_.:|-]*\)", "", t)  # (c-limpeza), (todo.lista:abc)
    m = re.match(r"(.{12,}?[.!?])(?:\s|$)", t)
    t = ia.what_to_do((m.group(1) if m else t)[:220].strip())
    return t or "o módulo não aceitou."


def photos_of(key):
    """As fotos (e o arquivo) à mão nesta conversa, da mais antiga à mais nova; [] sem nenhuma."""
    v = PHOTOS.get(key)
    return list(v["anexos"]) if v and time.time() - v["em"] <= PHOTO_SEC else []


def photo_of(key):
    """O último arquivo à mão (o que as ferramentas de ler recebem); None sem nenhum."""
    fs = photos_of(key)
    return fs[-1] if fs else None


def photo_txt(photos):
    """O que a IA sabe do arquivo à mão: «foto, foto JPG» ou «3 fotos (foto JPG)»."""
    f = photos[-1]
    kind = ia.KIND_NAME.get(f.get("tipo"), f.get("tipo") or "arquivo")
    return f"{f.get('nome') or 'arquivo'}, {kind}" if len(photos) == 1 else f"{len(photos)} fotos ({kind})"


NOTE_RE = re.compile(r"\b(nota fiscal|notinha|nota d[aeo] (compra|mercado|supermercado|farmacia|loja|pet ?shop)|cupom fiscal|recibo d[aeo] (compra|mercado))\b")


# Um saldo, crédito, vale ou cupom para usar depois é um benefício, não um lançamento
BENEF_RE = re.compile(r"\b(beneficios?|saldo|creditos?|vale(s| presente| compras?)?|cupo(m|ns)|voucher|gift ?card|cashback|milhas|pontos)\b")


def photo_for_tool(text, kind, last=None, recents=(), read=False):
    """A foto vai para a IA com as ferramentas (e não para o app que lê fotos com a IA dele) quando algum app tem ferramenta que recebe esse
    tipo e nenhum app lê esse tipo, ou a legenda fala mais do assunto do app da ferramenta (tarefa, lista) do que do app que leria
    (fatura, conta). ler (só na tela): a arquivo_ler daqui lê esse tipo; sem app que receba a foto, ela vai para a IA do mesmo jeito."""
    owners = context.TOOL_DEF.they_receive(kind) if context.TOOL_DEF.has() else set()
    if not owners and not (read and context.TOOL_DEF.has() and kind in ia.READING["anexo"]):
        return False
    # A nota de compra é dos dois (o gasto no GerencIA e os itens no EconomIA): com o EconomIA lendo a nota, vai para a IA
    if "economia" in owners and NOTE_RE.search(fold_keep_spaces(text)) and any(f["id"] == "economia_comprei" for f in context.TOOL_DEF.every_one()):
        return True
    # O pedido fala de um benefício (um saldo, um crédito, um vale) e o GerencIA sabe cadastrar e ler o arquivo: vai para a IA com as ferramentas
    # (gerencia_novo_beneficio), não para o leitor de gastos dele
    if "gerencia" in owners and BENEF_RE.search(fold_keep_spaces(text)) and any(f["id"] == "gerencia_novo_beneficio" for f in context.TOOL_DEF.every_one()):
        return True
    reader = context.APPS.choose(text, last, kind=kind)
    if not reader:
        return True
    best = max((context.APPS.point_list(a, text) for a in context.APPS.item_list() if a["app"] in owners), default=0)
    of_reader = context.APPS.point_list(reader, text)
    if best > 0 and best > of_reader:
        return True
    if of_reader > 0:
        return False  # a legenda fala do assunto de quem lê (uma conta, uma fatura): vai para ele
    # Uma legenda que não fala do assunto de quem leria: vai para a IA com as ferramentas, que escolhe o app pelo pedido (ou pergunta). A
    # foto sem legenda vai para quem lê, a não ser que a conversa viesse de outro app que recebe a foto.
    if re.search(r"[a-zà-ú]{3,}", str(text or "").lower()):
        return True
    return bool(set(recents) & owners) and reader["app"] not in set(recents)


def execute(actions, person, client, key=None, failures=None):
    """O "sim": faz cada mudança proposta, pelas ferramentas dos apps. Devolve (texto, nomes dos apps).
     falhas (uma lista): ganha (ação, o erro inteiro do app) de cada mudança que o app recusou."""
    item_list, rows, names = context.TOOL_DEF.every_one(), [], []
    done = []
    settings.CHANNEL.done_list = done
    # As fotos valem para todas as mudanças deste sim que as pedem (cada cadastro pela foto leva as dele) e saem da conversa só no fim; a que só
    # aceita (anexo_opcional) leva só a primeira vez
    used_photos = optional_used = False
    for a in actions:
        if a.get("ferramenta") == ia.REMEMBER["id"]:  # A lembrança da casa é daqui, não de um app
            try:
                rows.append(f"- Vou lembrar: {memory.remember((a.get('argumentos') or {}).get('fato'), person)}")
            except ValueError as e:
                rows.append(f"- Não deu: {e}")
            names += [] if "CorrerIA" in names else ["CorrerIA"]
            continue
        f = context.TOOL_DEF.find(str(a.get("ferramenta") or ""), item_list)
        if not f:
            is_muted, summary = ia.what_to_do(context.TOOL_DEF.is_muted(str(a.get("ferramenta") or "")) or ""), a.get("resumo") or a.get("ferramenta")
            rows.append(f"- Não deu: {str(summary).rstrip('. ')}. {is_muted}" if is_muted else f"- Não deu: {summary} (o módulo não está mais ligado).")
            continue
        refusal = []
        if key and key.startswith("tela:"):
            STEPS[key] = f"Fazendo no {f['app']['nome']}…"
        photos = photos_of(key) if key and f.get("anexo") and not (f.get("anexo_opcional") and optional_used) else []
        text, error = context.TOOL_DEF.use(f, a.get("argumentos") or {}, person, client, attachment=photos or None, refusal=refusal)
        if photos and not error:
            used_photos = True
            optional_used = optional_used or bool(f.get("anexo_opcional"))
        if error:
            rows.append(f"- Não deu: {str(a.get('resumo') or f['titulo']).rstrip('. ')}. {error_for_humans(text)}")
            if failures is not None and refusal:
                failures.append((a, text))
        else:
            # Sem o id que é para a IA; O MCP de fora responde em inglês ou em código: vale o que a pessoa confirmou
            rows.append(f"- {a.get('resumo') or f['titulo']}" if f["app"].get("mcp") else f"- {ia.without_ids(text.splitlines()[0]) if text else 'feito.'}")
            done.append({"ferramenta": f["id"], "argumentos": a.get("argumentos") or {}, "resumo": a.get("resumo") or f["titulo"], "resultado": str(text or "")[:600]})
            if photos:
                settings.CHANNEL.file = True
        if f["app"]["nome"] not in names:
            names.append(f["app"]["nome"])
        if error:
            messages.record("erro", f["app"]["nome"], text, channel=next((code for code, name in messengers.NAMES.items() if name == client), "tela"))
    if used_photos:
        store_photo(key, None)  # as fotos foram para o lugar delas: não vão duas vezes
    ok = all(not x.startswith("- Não deu") for x in rows)
    return ("Feito!\n" if ok else "") + "\n".join(rows), names


# O tamanho dos últimos pedidos à IA (as letras de cada rodada, quantas ferramentas foram), na memória: o registro e o Uso da IA mostram (o usage_estimate.py é
# igual ao do OdisseIA e conta só as chamadas)
AI_REQUESTS = deque(maxlen=30)


def note_request(info):
    """Guarda e registra o que foi para a IA numa pergunta (o info do ia.Agente.responder)."""
    letters = [int(x) for x in (info or {}).get("letras") or []]
    if not letters:
        return
    AI_REQUESTS.append({"letras": letters, "ferramentas": int(info.get("ferramentas") or 0), "todas": int(info.get("todas") or 0)})
    media = round(sum(letters) / len(letters))
    settings.log(f"IA: {len(letters)} {'rodada' if len(letters) == 1 else 'rodadas'}, {media} letras por rodada (≈ {round(media / 4)} tokens), "
        f"{info.get('ferramentas')} de {info.get('todas')} ferramentas ({', '.join(info.get('apps') or []) or 'só o núcleo'}; {info.get('motivo')})")


def usage_request():
    """O tamanho médio dos últimos pedidos à IA, para o Uso da IA: {perguntas, rodadas, letras e tokens por rodada, ferramentas, todas}."""
    item_list = list(AI_REQUESTS)
    if not item_list:
        return None
    iterations = sum(len(p["letras"]) for p in item_list)
    letters = sum(sum(p["letras"]) for p in item_list) / iterations
    return {"perguntas": len(item_list), "rodadas": round(iterations / len(item_list), 1), "letras": round(letters), "tokens": round(letters / 4),
            "ferramentas": round(sum(p["ferramentas"] for p in item_list) / len(item_list)), "todas": round(sum(p["todas"] for p in item_list) / len(item_list))}


VECTORS_PATH = os.path.join(settings.DATA_DIR, "vetores_ferramentas.json")  # Os vetores das ferramentas (o Sentido)


def who_answers(c=None):
    """Quem responde na Conversa agora: o escolhido, se a chave dele ainda está aqui; senão, a IA do Home Assistant."""
    c = c or config.load_config()
    q = c["conversa_ia"]
    return q if q == "ha" or c[f"{q}_chave"] else "ha"


def file_mb(c):
    """O maior arquivo que a Conversa aceita, em MB: o que cabe num pedido da IA que lê fotos e PDFs e numa mensagem da tela."""
    return min(ai_files.attachments_fit(ai_of(c, "fotos")[0]) // 1024 // 1024, 55)


def ai_of(c, usage):
    """Quem faz o uso («fotos» ou «pesquisa»): ("claude" | "gemini" | "chatgpt" | "openrouter", "") ou ("ha", a entidade; "" é a padrão).
    Vazia, ou com uma delas sem a chave, é igual à de conversar."""
    v = c[f"ia_{usage}"]
    if v in settings.KEY_RE and not c[f"{v}_chave"]:
        v = ""
    if not v:
        q = who_answers(c)
        return (q, "") if q != "ha" else ("ha", c["ia_entidade"])
    return (v, "") if v in settings.KEY_RE else ("ha", v)


def conversation_engine(channel, c=None):
    """O motor da Conversa (o Claude, o Gemini, o ChatGPT ou o OpenRouter direto, com a chave e o modelo daqui) ou None (a IA do Home
    Assistant)."""
    c = c or config.load_config()
    kind = (channel if channel in messengers.NAMES or channel == "resumo" else "conversa") + ":"
    q, pq = who_answers(c), "tavily" if context.TAVILY.ready() else ai_of(c, "pesquisa")[0]
    if q in ("claude", "chatgpt"):
        m = (direct.Claude if q == "claude" else direct.ChatGPT)(c[f"{q}_chave"], c[f"{q}_modelo"], record=providers.record_direct, log=settings.log, kind=kind + q)
        if pq != q:  # Outra IA pesquisa (a internet_pesquisar), não a busca na web desta
            m.web_search = lambda channel: False
        return m
    if q == "openrouter":
        return openrouter_chat.OpenRouter(c["openrouter_chave"], c["openrouter_modelo"], record=providers.record_direct, log=settings.log, kind=kind + q)
    if q == "gemini":  # As ferramentas pelo sentido (os vetores guardados em /data)
        m = direct.Gemini(c["gemini_chave"], c["gemini_modelo"], record=providers.record_direct, log=settings.log, kind=kind + "gemini",
                          direction=direct.SemanticSearch(c["gemini_chave"], VECTORS_PATH, log=settings.log, record=providers.record_direct))
        if pq != "gemini":  # Outra IA pesquisa, pelo research_internet
            m.do_research = None
        return m
    return None


def uses_google(c):
    """A Conversa já usa o Google (a IA do Home Assistant que conversa é do Google ou do Gemini)."""
    return bool(re.search(r"google|gemini", f"{c['ia_entidade']} {home_assistant.ai_name(c)}", re.I))


def semantic_enabled(c):
    """As ferramentas pelo sentido na IA do Home Assistant: só com a chave do Gemini; de início, só se a Conversa
    já usa o Google."""
    return bool(c["gemini_chave"]) and (c["sentido"] if c["sentido"] is not None else uses_google(c))


def semantic_ha(c):
    """O Sentido do caminho da IA do Home Assistant (3 s; os vetores que faltam em segundo plano) ou None."""
    return (direct.SemanticSearch(c["gemini_chave"], VECTORS_PATH, log=settings.log, record=providers.record_direct, timeout=3, wait=False)
            if semantic_enabled(c) else None)


class DirectError(ia.AiError):
    """A IA direta não respondeu; a frase vai para a pessoa como está."""


def agent_answer(hist, person, channel, client, info, c=None, **kw):
    """A pergunta pelo motor escolhido. Se ele falhar, o erro volta para a pessoa (DirectError): a mensagem não vai por outra IA no lugar. A
    exceção é o limite do dia do OpenRouter, quando a pessoa deixou outra responder; a resposta começa dizendo quem respondeu."""
    c = c or config.load_config()
    engine = conversation_engine(channel, c)
    if engine:
        try:
            r = context.AGENT.answer(hist, person, channel, client, info=info, engine=engine, **kw)
        except provider_apis.ProviderError as e:
            other = openrouter.fallback(c, e)
            if other and not _changed_something(info):
                r = agent_answer(hist, person, channel, client, info, dict(c, conversa_ia=other), **kw)
                return dict(r, resposta=f"{fallback_note(other)}\n\n{r['resposta']}")
            raise DirectError(direct.sentence(e), f"{engine.name} não respondeu: {e.technical}") from e
        settings.CHANNEL.sources = engine.sources
        return r
    return context.AGENT.answer(hist, person, channel, client, info=info, direction=semantic_ha(c), **kw)


def fallback_note(other):
    return f"{ia.LIMIT_REACHED} Quem respondeu foi {'a' if other == 'ha' else 'o'} {settings.WHO_ANSWERS[other]}."


def _changed_something(info):
    """A pergunta que parou no limite já tinha feito algo na hora (acender a luz, criar a tarefa)? Então outra IA não a repete."""
    used = {u.get("ferramenta") for u in info.get("usou") or []}
    return any(f["grava"] for f in context.TOOL_DEF.every_one() if f["id"] in used)


def answer_ai(key, text, hist, person, channel, client, focus=(), change_info=""):
    """A pergunta pela IA do Home Assistant com as ferramentas dos apps: (resposta, nomes dos apps, espera o sim), ou None sem nenhum app
    com ferramentas ou com a IA fora do ar e um app que responde sozinho. foco: os apps que estão na tela. mudanca: o código da mudança
    que a pessoa está lendo. CANAL.usou ganha as ferramentas da resposta; CANAL.mudanca, o código da que ela propõe."""
    settings.CHANNEL.did_use = settings.CHANNEL.sources = settings.CHANNEL.change_info = settings.CHANNEL.screen_list = None
    pend = grab_pending(key, change_info)
    if pend:
        if app_tools.YES_RE.match(text):
            failures = []
            done, names = execute(pend, person, client, key, failures)
            # O que o app recusou volta para a IA, com o erro inteiro, para ela corrigir e propor de novo (uma vez só por mudança); sem conserto,
            # fica o «Não deu» com a frase do app
            once_more = [(a, e) for a, e in failures if not a.get("corrigida")]
            if once_more and context.TOOL_DEF.has():
                note = ("(Eu disse sim. O módulo respondeu:\n" + done + "\nO erro inteiro de cada mudança que não deu:\n"
                        + "\n".join(f"- {a.get('ferramenta')}({json.dumps(a.get('argumentos') or {}, ensure_ascii=False)}) → {e}" for a, e in once_more)
                        + "\nCorrija os argumentos pelo que o erro diz e chame de novo só as que não deram; se faltar um dado que só eu sei, "
                          "pergunte uma coisa só. Não repita as que já foram feitas.)")
                info = {}
                try:
                    photos = photos_of(key)
                    r = agent_answer([*hist, {"papel": "eu", "texto": note}], person, channel, client, info,
                                         **({"photo": photo_txt(photos), "attachment": photos, "read_data": read_of(key)} if photos else {}),
                                         step=(lambda t: STEPS.__setitem__(key, t)) if key.startswith("tela:") else None,
                                         focus=focus)
                except ia.AiError as e:
                    settings.log("IA:", e.technical)
                    r = None
                note_request(info)
                settings.CHANNEL.did_use = ia.used_short(info.get("usou"))
                if r and r["pendente"]:
                    for p in r["pendente"]:
                        p["corrigida"] = True
                    settings.CHANNEL.change_info = store_pending(key, r["pendente"])
                    block = ia.SIM_BLOCK_RE.search(r["resposta"])
                    return (done + "\n\nCorrigi o que não deu. " + (block.group(0) if block else r["resposta"]),
                            sorted(set(names) | set(r["apps"])), True)
                if r and r["resposta"] and not r["resposta"].startswith("Não consegui"):
                    return done + "\n\n" + r["resposta"], names, False
            return done, names, False
        if app_tools.NO_RE.match(text):
            if app_tools.NOT_ONLY_RE.match(text):
                return "Tudo bem, não mudei nada.", [], False
            text = f"{text}\n(Não fiz a mudança que você propôs. Refaça pelo que eu disse; se precisar, leia o arquivo de novo.)"
    if not context.TOOL_DEF.has():
        return None
    settings.CHANNEL.kind = channel if channel in messengers.NAMES else "conversa"
    info = {}
    try:
        photos = photos_of(key)
        r = agent_answer([*hist, {"papel": "eu", "texto": text}], person, channel, client, info,
                             **({"photo": photo_txt(photos), "attachment": photos, "read_data": read_of(key)} if photos else {}),
                             step=(lambda t: STEPS.__setitem__(key, t)) if key.startswith("tela:") else None, focus=focus)
    except ia.AiError as e:
        note_request(info)
        settings.log("IA:", e.technical)
        # O Claude ou o Gemini direto não tem reserva. Fora do ar, sobrecarregada ou sem cota, a mesma IA não responde pelo app: diz logo. Só a
        # frase; o que o provedor disse fica no registro e no Uso da IA
        transient = isinstance(e, DirectError) or apps.raw_error(e.technical) or usage_estimate.result(e.technical) == "cota"
        if not transient and any(a["rota"] for a in context.APPS.item_list()):
            return None
        return str(e), [], False
    note_request(info)
    settings.CHANNEL.did_use = ia.used_short(info.get("usou"))
    if r["pendente"]:
        settings.CHANNEL.change_info = store_pending(key, r["pendente"])
    if r.get("fotos_usadas"):
        store_photo(key, None)  # A criação feita na hora levou as fotos: não vão duas vezes
    if r.get("arquivo"):
        settings.CHANNEL.file = True  # A resposta usou o arquivo da conversa: a tela mostra qual
    done_ones = [x for x in r.get("feitos") or [] if not x.get("erro")]
    if done_ones:  # A casa fez na hora, sem o sim: o Desfazer vale como depois de um sim
        settings.CHANNEL.done_list = [{k: x[k] for k in ("ferramenta", "argumentos", "resumo", "resultado")} for x in done_ones]
    settings.CHANNEL.screen_list = r.get("telas")
    return r["resposta"], r["apps"], bool(r["pendente"])


def answer_question(text, person, number=None, confirm=None, change_info=""):
    """A pergunta do WhatsApp ou do Telegram (o numero diz qual), pela IA com as ferramentas ou, sem elas, pelo app do assunto que responde com a IA dele: (resposta, app).
    confirmar (uma lista) ganha True quando a resposta espera o «sim» e vai com os botões."""
    settings.CHANNEL.did_use = None
    (channel, client), key = messages.channel_of(number), messages.conversation_key(number or "")
    hist = messages.history_log(number) if number else []
    rd = round_steps.ACTIVE_ROUNDS.get(key) if number else None
    if rd:  # No meio de uma ronda por aqui, a resposta é da etapa (como na tela)
        hist = [*hist, {"papel": "eu", "texto": rounds.context(rd["id"], rd["etapas"][rd["i"]], rd["onde"])}]
    focus = {rounds.stage_of(rd["id"], rd["etapas"][rd["i"]])["app"]} if rd else ()
    r = answer_ai(key, text, hist, person, channel, client, focus=focus, change_info=change_info)
    if r is not None:
        if confirm is not None and r[2]:
            confirm.append(True)
        return r[0], {"app": "_ia", "nome": ", ".join(r[1]) or "CorrerIA"}
    app = context.APPS.choose(text, messages.last_app(number) if number else None)
    if not app:
        return app_tools.NO_APP, None
    try:
        return context.APPS.ask(app, text, hist, person), app  # o canal «whatsapp» do contrato vale para os dois: o módulo só separa a mensagem da tela
    except apps.AppError as e:
        messages.record("erro", app["nome"], str(e), channel=channel)
        settings.log("CorrerIA:", e)
        return f"Não consegui falar com o {app['nome']} agora. Tente de novo daqui a pouco.", app


def yes_no():
    """O Sim e o Não em botões. Com o código da mudança, para o de uma mensagem antiga não confirmar outra."""
    code_id = getattr(settings.CHANNEL, "change_info", None)
    return tuple((i + (f":{code_id}" if code_id else ""), t) for i, t in (("sim", "Sim"), ("nao", "Não")))
