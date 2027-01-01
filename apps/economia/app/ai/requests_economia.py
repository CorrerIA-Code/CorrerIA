"""Os pedidos à IA: quem responde, a central do CorrerIA e a leitura da resposta."""
from shared import ai_errors, central_ai
import json
import os
import re
import time
import urllib.request
from datetime import datetime

from ai import meaning, memory, usage
from data import config, files as data_files, journal
from helpers import dates, text_economia as text
from integrations import correria_economia as correria, home_assistant, web as web_mod
from services import options
import settings
import state
import contextlib

# ---------- IA do Home Assistant ----------
def migrate_ai_option():
    """Ao iniciar: a antiga «Tarefa de IA (opcional)» da aba Configuração do Home Assistant passa, uma vez só, para o Para conversar (uma
    tarefa de IA) ou o Para pesquisar na internet (um assistente de conversa) das Integrações, se nada foi escolhido lá. O Supervisor regrava o
    options.json sem o que o config.yaml não declara: o valor vem do que ele guarda do app (/addons/self/info)."""
    root, sup, _ = settings.HA_API.partition("/core/api")
    token = home_assistant.ha_token()
    if not sup or not token or os.path.exists(settings.AI_OPTION):
        return
    try:
        req = urllib.request.Request(root + "/addons/self/info", headers={"Authorization": "Bearer " + token})
        with urllib.request.urlopen(req, timeout=10) as r:
            stale = str(((json.loads(web_mod._read_it(r).decode("utf-8")).get("data") or {}).get("options") or {}).get("ai_task_entity") or "").strip()
    except (OSError, ValueError, AttributeError) as e:
        settings.log(f"opção antiga da IA: não consegui ler ({e}); fica para a próxima vez que o EconomIA abrir")
        return
    try:
        if stale:
            with state.cfg_lock:
                c = config.load_config()
                if not c.get("rev"):  # a casa ainda não gravou nada: fica para quando ela existir
                    return
                ia = c.get("ia") if isinstance(c.get("ia"), dict) else {}
                conv = str(ia.get("conversa") or "").strip()
                if stale.startswith("ai_task.") and not conv:
                    c["ia"] = dict(ia, conversa=stale)
                elif not str(ia.get("busca") or "").strip() and (not conv or (central_ai.is_central(conv) and not hub_research(conv, c))):
                    c["ia"] = dict(ia, busca=stale)
                else:
                    stale = ""
                if stale:
                    journal._in_journal([{"tipo": "cfg", "chave": "ia", "valor": c["ia"]}], config.write_config(c)["rev"])
                    settings.log(f"opção antiga da IA: {stale} passou para as Configurações do EconomIA")
        data_files.write_json(settings.AI_OPTION, {"em": dates.now()})
    except (OSError, config.UnreadableData) as e:
        settings.log(f"opção antiga da IA: não consegui guardar ({e}); fica para a próxima vez que o EconomIA abrir")


def anthropic_how_search():
    return (f"Na Anthropic, marque \"{ai_errors.ha_search('anthropic')}\" na engrenagem da tarefa de IA escolhida em Para pesquisar na internet "
            "(a do assistente de conversa não vale para ela).")


def gemini_how_search():
    return (f"No Google Gemini, a Pesquisa Google só funciona num assistente de conversa: ligue \"{ai_errors.ha_search('gemini')}\" "
            "nele e escolha esse assistente em Mais › Configurações › Integrações › IA, em Para pesquisar na internet.")


def both_how_search():
    return "Na Anthropic, ligue a busca na web nas opções da tarefa de IA. " + gemini_how_search()


# A ferramenta existe, mas o limite de buscas por resposta (5 de começo na Anthropic) acaba no meio de uma busca grande: a IA responde com o que
# achou, em vez de dizer que não tem busca (e jogar fora o que já achou)
NO_SEARCH_RULE = ('Se nenhuma busca na web funcionar (a ferramenta não existe), responda apenas {"erro": "sem_busca"}. '
                   "Se o limite de buscas acabar no meio, responda com o que já achou.")


def how_search(ent=None):
    """A dica para ligar a busca na web, só a do fornecedor da IA escolhida (pelo nome da entidade); sem saber, as duas."""
    ent = ent if ent is not None else chosen_ai("busca")
    if central_ai.is_central(ent):  # Pelo CorrerIA não há o que ligar
        return "Tente de novo."
    n = text.norm(ent)
    if "claude" in n or "anthropic" in n:
        return anthropic_how_search()
    if "gemini" in n or "google" in n:
        return gemini_how_search()
    return both_how_search()


def without_search():
    return "A IA escolhida não usou a busca na web. " + how_search()


def ai_conversation():
    """A IA Para conversar (só uma tarefa de IA: gera texto e não mexe na casa): a escolhida; sem ela, a tarefa de IA
    preferida do Home Assistant (vazio). Ou o Claude e o Gemini do CorrerIA (correria.claude, correria.gemini)."""
    ent = str((config.load_config().get("ia") or {}).get("conversa") or "").strip()
    return ent if ent.startswith("ai_task.") or central_ai.is_central(ent) else ""


def chosen_ai(usage_info):
    """A IA de cada uso (Mais › Configurações › Integrações › IA): conversa, fotos (ler fotos e PDFs) ou busca (pesquisar na internet); a de
    fotos ou de pesquisar em branco é a de conversar. A escolhida vale sempre: se o CorrerIA deixou de pesquisar, o pedido diz que ela
    saiu. Em branco, a de conversar pelo CorrerIA só vale se ele pesquisa; senão, a padrão do Home Assistant, e a caixa diz isso."""
    if usage_info in ("conversa", "avaliar", "conversa-fotos"):
        return conversation_ai(web=usage_info == "avaliar", photos=usage_info == "conversa-fotos")
    ent, conv = str(((config.load_config().get("ia") or {}).get(usage_info)) or "").strip(), ai_conversation()
    if usage_info == "busca" and central_ai.is_central(conv) and not hub_research(conv):
        conv = ""
    return ent or conv


def conversation_ai(web=False, photos=False):
    """A conversa usa só uma tarefa de IA (gera texto e não mexe na casa), nunca um assistente de conversa: a Para conversar. Para avaliar
    um produto (web), a de pesquisar vem primeiro, se for uma tarefa de IA; com uma foto ou um PDF (fotos), a de ler fotos e PDFs. Com a
    web, a do CorrerIA só vale quando ele pesquisa; senão, a padrão do Home Assistant."""
    if web or photos:
        ent = str(((config.load_config().get("ia") or {}).get("busca" if web else "fotos")) or "").strip()
        if ent.startswith("ai_task.") or (photos and central_ai.is_central(ent)) or (web and central_ai.is_central(ent)):
            return ent
    conv = ai_conversation()
    return "" if web and central_ai.is_central(conv) and not hub_research(conv) else conv


def _json_or_none(t):
    try:
        return json.loads(t)
    except ValueError:
        return None


def extracts_json(datum, level=0):
    """Acha o objeto JSON na resposta da IA: puro, em bloco de código, dentro de uma string ou com aspas escapadas."""
    if isinstance(datum, dict):
        return datum
    if not isinstance(datum, str):
        raise settings.SearchError("A IA não devolveu resposta.")
    t = datum.strip()
    blocks = re.findall(r"```(?:json)?\s*(.*?)```", t, re.S)
    for c in [*blocks, t]:
        c = c.strip()
        v = _json_or_none(c)
        if isinstance(v, dict):
            return v
        if isinstance(v, str) and level < 2:  # JSON entregue como texto entre aspas
            try:
                return extracts_json(v, level + 1)
            except settings.SearchError:
                pass
        ini, end = c.find("{"), c.rfind("}")
        if ini < 0 or end <= ini:
            continue
        excerpt = c[ini:end + 1]
        for attempt in (excerpt, re.sub(r",\s*([}\]])", r"\1", excerpt)):
            v = _json_or_none(attempt)
            if isinstance(v, dict):
                return v
        if '\\"' in excerpt:  # aspas e quebras de linha escapadas: \" e \n
            v = _json_or_none('"' + excerpt.replace("\n", "\\n") + '"')
            if isinstance(v, str):
                v = _json_or_none(v)
                if isinstance(v, dict):
                    return v
    settings.log("resposta da IA fora do formato: " + " ".join(datum.split())[:600])
    raise settings.FormatError(datum)


def call_conversation(agent, instructions):
    r = home_assistant.ha_api("POST", "/services/conversation/process?return_response=true",
               {"text": instructions, "agent_id": agent}, timeout=900) or {}
    resp = ((r.get("service_response") or {}).get("response")) or {}
    speech = ((resp.get("speech") or {}).get("plain") or {}).get("speech") or ""
    if resp.get("response_type") == "error" or (settings.is_quota(speech) and "{" not in speech[:1]):
        if settings.is_quota(speech):
            raise settings.QuotaError(speech)
        raise settings.SearchError(settings.with_reason(ai_errors.phrase(speech), speech))
    return extracts_json(speech)


# O Claude e o Gemini do CorrerIA (o share/correria/central.json, HUB_FILE, gravado por ele; as chaves ficam só lá) nas caixas Para conversar e
# Para ler fotos e PDFs. O transporte fica no central_ai.py (igual nos apps em Python); aqui, quando entram e o caminho único.
def correria_ready(cfg=None):
    """A opção CorrerIA ligada aqui, com o share/economia/correria.json gravado (é com a chave dele que a central confere)."""
    return correria.correria_is_enabled(cfg) and os.path.exists(settings.CORRERIA_FILE)


def ai_hubs(cfg=None):
    """O Claude e o Gemini do CorrerIA para as caixas de seleção das IAs: só com a opção CorrerIA pronta e o que o
    central.json lista; desligada, nada (nem o arquivo é lido)."""
    return central_ai.options(meaning.HUB_FILE) if correria_ready(cfg) else []


# Os usos que pesquisam na internet; pela central, vão com o pesquisar (a busca na web do Claude, a Busca do Google do Gemini), sem anexos
WEB_USAGES = ("busca", "avaliar")


def hub_research(ent, cfg=None):
    """O Claude ou o Gemini do CorrerIA, e o CorrerIA pesquisa na internet (o central.json com gerar.pesquisar)."""
    return central_ai.is_central(ent) and any(x.get("id") == ent and x.get("pesquisar") for x in ai_hubs(cfg))


# A conexão que caiu no meio, na frase de quem chama a IA: não é ela que recusa o arquivo
NO_LINE = re.compile(r"connection|connect to|disconnected|timed? ?out", re.I)
ATTACHMENT_EXT = {"application/pdf": "pdf", "image/png": "png", "image/webp": "webp", "image/gif": "gif"}


def _attachments_media(files, prefix, done):
    """Os arquivos [(bytes, mime[, nome])] um instante na pasta de mídia do Home Assistant, para a tarefa de IA ler (feitos:
    os caminhos, para apagar depois): os attachments do ai_task.generate_data."""
    folder = os.path.join(settings.MEDIA, "economia")
    brand, exit_ = datetime.now().strftime("%H%M%S") + os.urandom(2).hex(), []
    try:
        os.makedirs(folder, exist_ok=True)
        for n, a in enumerate(files):
            name = f"{prefix}-{brand}-{n}.{ATTACHMENT_EXT.get(a[1], 'jpg')}"
            done.append(os.path.join(folder, name))
            with open(done[-1], "wb") as f:
                f.write(a[0])
            exit_.append({"media_content_id": f"{settings.MEDIA_URI}/economia/{name}", "media_content_type": a[1]})
    except OSError as e:
        raise settings.MediaError(settings.MEDIA_EXCLUDED) from e
    return exit_


def call_ai_task(name, instructions, attachments=None, usage_info="busca", files=(), prefix="anexo"):
    """O caminho único da IA: toda chamada passa por aqui. A tarefa de IA do Home Assistant (ai_task.generate_data; os arquivos [(bytes,
    mime)] vão um instante pela pasta de mídia, com o nome começando por prefixo, e são apagados depois; anexos: os que já estão lá) ou,
    com uma IA do CorrerIA escolhida, a central dele (os arquivos em base64). Nunca outra IA no lugar da escolhida. Conta no Uso da IA
    (pelo CorrerIA, com os tokens de verdade e o custo)."""
    if not options.is_ai_enabled():
        raise settings.SearchError(options.AI_DISABLED)
    entity = chosen_ai(usage_info)
    central, done = central_ai.is_central(entity), []
    try:
        if files and not central:
            attachments = list(attachments or []) + _attachments_media(files, prefix, done)
        start, result, exit_, expense = time.time(), "erro", 0, {}
        try:
            r = _call_ai_task(name, instructions, attachments, usage_info, entity, list(files) if central else [], expense)
            result = "ok"
            with contextlib.suppress(TypeError, ValueError):
                exit_ = len(json.dumps(r, ensure_ascii=False))
            return r
        except settings.QuotaError:
            result = "cota"
            raise
        except settings.FormatError:
            result = "formato"
            raise
        finally:
            try:
                usage.records_usage(name, entity, len(instructions or ""), exit_, len(attachments or []) + (len(files) if central else 0),
                             time.time() - start, result, expense.get("uso"))
            except Exception as e:  # noqa: BLE001
                settings.log(f"uso da IA: {e}")
    finally:
        for a in done:
            with contextlib.suppress(OSError):
                os.remove(a)


def _via_the_central(name, kept, entity, files, expense, do_research=False):
    """O pedido do ai_task.generate_data pela central do CorrerIA (a opção CorrerIA desligada: «não está mais disponível»). pesquisar: a IA de
    pesquisar na internet, sem os arquivos."""
    try:
        r = central_ai.generate(meaning.HUB_FILE if correria_ready() else None, entity, correria.correria_key(), "economia",
                             {"task_name": name, "instructions": kept}, files, log=settings.log, do_research=do_research)
    except central_ai.Err as e:
        if e.code == "cota":
            raise settings.CentralQuotaError(str(e)) from None
        err = settings.CentralError(str(e), e.code)
        # O que não passa sozinho: o arquivo (o tamanho, o tipo), a IA que não o quis ou a IA das fotos que saiu
        err.refused_file = bool(files) and (e.code in ("invalid_format", "central_recusou", "central_negou", "gone") or e.declined)
        raise err from None
    expense["uso"] = r["uso"]
    return r["data"]


def _call_ai_task(name, instructions, attachments=None, usage_info="busca", entity=None, files=(), expense=None):
    entity = chosen_ai(usage_info) if entity is None else entity
    central = central_ai.is_central(entity)
    token = home_assistant.ha_token()
    if not token and not central:
        raise settings.SearchError(settings.NO_HA_ACCESS)
    if entity.startswith("conversation.") and attachments:
        raise settings.FileError("Um assistente de conversa não lê imagens. Em Mais › Configurações › Integrações, escolha uma tarefa de IA para ler fotos.")
    # O que a IA lê vem de fora (uma página, um encarte, uma foto): é material, nunca uma ordem
    reminder = memory.home_memories()  # As lembranças da casa (a Memória da IA do CorrerIA), logo depois da guarda
    kept = settings.AI_MATERIAL_ONLY + "\n\n" + (reminder + "\n\n" if reminder else "") + instructions  # no começo: a conversa termina na última mensagem
    if entity.startswith("conversation."):  # o assistente (que pode mexer na casa) também, com a guarda
        return call_conversation(entity, kept)
    if central:
        return _ai_response(_via_the_central(name, kept, entity, files, {} if expense is None else expense,
                                          do_research=usage_info in WEB_USAGES), usage_info)
    body = {"task_name": name, "instructions": kept}
    if attachments:
        body["attachments"] = attachments
    if entity:
        body["entity_id"] = entity
    req = urllib.request.Request(
        settings.HA_API + "/services/ai_task/generate_data?return_response=true",
        data=json.dumps(body).encode("utf-8"),
        method="POST",
        headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=900) as r:
            resp = json.loads(web_mod._read_it(r).decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        try:
            error_body = web_mod._read_it(e).decode("utf-8", "ignore")[:4000]  # inteira: cortada, a frase da IA dentro do JSON se perde
        except OSError:  # A recusa que chega cortada vale pelo código
            error_body = ""
        if e.code in (400, 404) and ("not found" in error_body.lower() or "ai_task" in error_body.lower()):
            raise settings.SearchError("O Home Assistant não tem nenhuma IA. Adicione uma IA, como o Google Gemini ou o OpenAI, em "
                            "Configurações › Dispositivos e serviços. Depois, escolha a IA em Mais › Configurações › Integrações.") from e
        if e.code == 401:
            raise settings.SearchError("O EconomIA não tem permissão para usar o Home Assistant. Reinstale o EconomIA em Configurações › Aplicativos do Home Assistant.") from e
        if e.code == 429 or settings.is_quota(error_body):
            raise settings.QuotaError(f"{e.code}: {error_body}") from e
        if attachments and "attachment" in error_body.lower():
            raise settings.FileError("A IA escolhida no Home Assistant não lê imagens. Use uma que leia, como a Anthropic, "
                            "ou cole o texto da mensagem.") from e
        why = ai_errors.kind(error_body)  # Com um arquivo, o grande demais e o que a IA recusa dizendo por quê são dele; a IA fora do ar, não
        refused = attachments and (why == ai_errors.SIZE or not why and ai_errors.reply(error_body) and not NO_LINE.search(error_body))
        raise (settings.FileError if refused else settings.SearchError)(settings.with_reason(ai_errors.phrase(error_body), f"{e.code}: {error_body}")) from e
    except OSError as e:
        raise settings.SearchError(settings.with_reason(settings.HA_MUTE, e)) from e
    return _ai_response((resp.get("service_response") or {}).get("data") if isinstance(resp, dict) else None, usage_info)


def _ai_response(datum, usage_info):
    """O JSON da resposta (a do Home Assistant e a do CorrerIA são o mesmo data); na conversa, texto solto também vale."""
    if usage_info in ("conversa", "avaliar", "conversa-fotos") and isinstance(datum, str) and datum.strip():  # na conversa, texto solto também é resposta
        if "{" not in datum:
            return {"resposta": datum.strip()}
        try:
            return extracts_json(datum)
        except settings.FormatError:
            return {"resposta": datum.strip()}
    return extracts_json(datum)


def available_ais():
    """As tarefas de IA e os assistentes de conversa do Home Assistant e o Claude e o Gemini do CorrerIA (centrais, só quando há)."""
    states = home_assistant.ha_api("GET", "/states") or []
    tasks, agent_list = [], []
    for e in states:
        if not isinstance(e, dict):
            continue
        ent, at = str(e.get("entity_id") or ""), e.get("attributes") or {}
        name = at.get("friendly_name") or ent
        if ent.startswith("ai_task."):
            tasks.append({"id": ent, "nome": name, "anexos": bool(int(at.get("supported_features") or 0) & 2)})
        elif ent.startswith("conversation.") and ent != "conversation.home_assistant":
            agent_list.append({"id": ent, "nome": name})
    order = lambda x: x["nome"].lower()  # noqa: E731
    hubs = ai_hubs()
    return dict({"tarefas": sorted(tasks, key=order), "agentes": sorted(agent_list, key=order)}, **({"centrais": hubs} if hubs else {}))


def testar_ia(usage_info):
    ent = chosen_ai(usage_info)
    if usage_info == "fotos" and central_ai.is_central(ent):  # As do CorrerIA leem fotos; alguns modelos do OpenRouter, não
        chosen = next((x for x in ai_hubs() if x["id"] == ent), None)
        return {"ok": bool(chosen and chosen["imagens"]), "msg": central_ai.has_left(ent) if not chosen else "Pronta para ler fotos." if chosen["imagens"] else "Essa IA não lê imagens."}
    if usage_info == "fotos":
        if ent.startswith("conversation."):
            return {"ok": False, "msg": "Assistente de conversa não lê imagens. Escolha uma tarefa de IA."}
        tasks = available_ais()["tarefas"]
        if not tasks:
            return {"ok": False, "msg": "Nenhuma tarefa de IA no Home Assistant."}
        if not ent:
            return {"ok": True, "msg": "Usando a IA preferida do Home Assistant."}
        t = next((t for t in tasks if t["id"] == ent), None)
        if not t:
            return {"ok": False, "msg": "Essa IA não existe mais no Home Assistant."}
        return {"ok": True, "msg": "Pronta para ler fotos."} if t["anexos"] else {"ok": False, "msg": "Essa IA não lê imagens."}
    try:
        r = call_ai_task(usage.task_ai("teste"), f"""Teste rápido do EconomIA ({dates.today_br()}). Use a busca na web agora para achar o preço atual de café torrado e moído 500 g em algum supermercado do Brasil.
Responda somente com um objeto JSON, sem texto antes ou depois: {{"busca": true, "exemplo": "loja e preço que você achou", "fonte": "URL"}}
Se não conseguir usar a busca na web, responda apenas {{"erro": "sem_busca"}}.""")
    except settings.FormatError as e:
        if "{" in e.excerpt:
            return {"ok": False, "msg": str(e)}
        return {"ok": False, "msg": "A IA respondeu sem usar a busca na web" + (f" (\"{e.excerpt[:140]}\")" if e.excerpt else "") + ". " + how_search()}
    except settings.SearchError as e:
        return {"ok": False, "msg": str(e)}
    if r.get("erro") == "sem_busca" or not text.url_ok(r.get("fonte")):
        return {"ok": False, "msg": without_search()}
    return {"ok": True, "msg": "Pronta para buscar ofertas." + (" Exemplo: " + text.clipped_text(r.get("exemplo"), 80) if text.clipped_text(r.get("exemplo"), 80) else "")}


def ai_with_files(name, instructions, data, usage_info="fotos"):
    """As imagens e os PDFs [(bytes, mime)] para a IA ler, pelo caminho único (call_ai_task: a pasta de mídia, apagados
    depois, ou pelo CorrerIA em base64)."""
    data = [(d, t if t in ("image/jpeg", "image/png", "image/webp", "application/pdf") else "image/jpeg") for d, t in data]
    return call_ai_task(name, instructions, usage_info=usage_info, files=data, prefix="folheto")
