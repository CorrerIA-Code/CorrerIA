"""As IAs chamadas direto (Gemini, Claude e ChatGPT), sem o Home Assistant no meio. As chaves ficam só no /data do CorrerIA (config.json,
600).

- Gemini: os vetores de sentido, a pergunta com a Busca do Google, o gerar e a fala em texto.
- Claude: o gerar, a busca na web e a lista de modelos, que é também o teste da chave. Nada de temperature, top_p nem top_k (a API
recusa); o effort vai sempre escrito, e o fallback do servidor, sempre ligado: a resposta diz qual modelo respondeu.
- ChatGPT: o gerar, a busca na web, a fala em texto e a lista de modelos. store: false em todo pedido, para a OpenAI não guardar a
conversa.

O texto que os apps mandam pela central passa antes pelo private_numbers.py: o IMEI, o número de série e o telefone viram «[…]». O da Conversa e o áudio da
fala vão como vieram. Quem escolhe o que aparece no campo Modelo é o model_list.py."""
import contextlib
import base64
import binascii
import http.client
import json
import math
import os
import re
import struct
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import date

from ai import account_errors, gemini_options, official_prices, optional_parts
from shared import api_versions, model_lifecycle

# os testes trocam os três: por um Google, uma Anthropic e uma OpenAI de mentira ou, pelo ambiente, por um endereço que não responde
GEMINI_API = os.environ.get("CORRERIA_GEMINI_API") or "https://generativelanguage.googleapis.com/{v}"  # a versão vem da tabela (shared/api_versions.py)
CLAUDE_API = os.environ.get("CORRERIA_CLAUDE_API") or "https://api.anthropic.com"
OPENAI_API = os.environ.get("CORRERIA_OPENAI_API") or ""  # só nos testes: vazio, o da tabela service-addresses
snooze = time.sleep  # a espera entre as tentativas (os testes trocam)
OTHERS = {}  # a IA que mora num arquivo só dela (openrouter.py): o nome → o módulo, com list_models, is_up, generate e test_model


def on_disappear(prov):
    """Um pedido respondeu que o modelo não existe (404); o servidor troca esta função pela que lê a lista de novo."""


# ---------------------------------------------------------------- os modelos
# A lista de verdade vem do provedor, pela chave (model_list.py); estas dão a ordem, os nomes e a casa sem internet. O de uma chave nova
# mora na tabela starting-models (starting_models.py). Conferido em aistudio.google.com/docs/models, dezembro de 2026
GEMINI_MODELS = (("gemini-helium", "Gemini Helium"), ("gemini-4-neon", "Gemini 4 Neon"), ("gemini-4-carbon", "Gemini 4 Carbon"),
                  ("gemini-3.8-flash", "Gemini 3.8 Flash"), ("gemini-3.5-flash-lite", "Gemini 3.5 Flash-Lite"))
# os vetores: só o gemini-embedding-001 aceita o taskType; os seguintes pedem a tarefa escrita no texto; 768 dimensões
TAKES_TASK = "gemini-embedding-001"
TASK_TEXT = {"SEMANTIC_SIMILARITY": "task: sentence similarity | query: ", "RETRIEVAL_QUERY": "task: search result | query: ", "RETRIEVAL_DOCUMENT": "title: none | text: "}
DIM = 768
# Claude: os ids exatos, sem data no fim (platform.claude.com, dezembro de 2026)
CLAUDE_MODELS = (("claude-fable-5-2", "Claude Fable 5.2"), ("claude-opus-5-6", "Claude Opus 5.6"), ("claude-sonnet-5-6", "Claude Sonnet 5.6"),
                  ("claude-haiku-5-5", "Claude Haiku 5.5"))
# ChatGPT (developers.openai.com/api/docs/models, dezembro de 2026)
CHATGPT_MODELS = (("gpt-6.3-astra", "GPT-6.3 Astra"), ("gpt-6.2-sol", "GPT-6.2 Sol"), ("gpt-6.1-terra", "GPT-6.1 Terra"), ("gpt-6-luna", "GPT-6 Luna"))
CLAUDE_VERSION = "2026-10-21"
FALLBACK_BETA = "server-side-fallback-2026-07-01"
MAX_TOKENS = 16000
EFFORT = "medium"  # o effort do Claude e do ChatGPT e o thinkingLevel do Gemini
PAGES = 10        # as listas de modelos vêm de mil em mil; mais que isso, algo está errado


def without_date(model):
    """O id sem a data do fim (claude-haiku-4-5-20251001 → claude-haiku-4-5; gpt-6.2-sol-2026-11-17 → gpt-6.2-sol)."""
    return re.sub(r"-\d{4}-?\d{2}-?\d{2}$", "", str(model or ""))


def provider(model):
    """De quem é o modelo, pelo id; "" quando não é de nenhum (os embeddings e a fala do Google começam por gemini; só o id do OpenRouter tem
    a barra, também nos modelos do Google e da OpenAI)."""
    m = str(model or "").lower()
    return "openrouter" if "/" in m else next((prov for beginning, prov in (("claude", "claude"), ("gemini", "gemini"), ("gpt-", "chatgpt")) if m.startswith(beginning)), "")


# ---------------------------------------------------------------- os preços
# Vale a tabela oficial (official_prices.py). O models.dev entra no modelo que ela não tem e, se ela não é lida há mais de 7 dias, em tudo o que ele leu depois dela.
# Um modelo que nenhum dos dois tem conta os tokens, e o Uso da IA diz que o custo dele não está somado
LATEST = {}  # os do models.dev (prices.py): modelo → (os quatro preços, (acima de quantos tokens de entrada, os quatro do pedido grande) ou None)
LATEST_DAY = {"day": ""}  # o dia em que eles foram lidos


def _use_latest(company, day):
    """O models.dev passa na frente da tabela oficial desta empresa?"""
    return official_prices.is_stale(company, day) and LATEST_DAY["day"] > official_prices.read_on(company)


def prices_day(day=None):
    """O dia da leitura mais antiga entre os preços que valem (2026-12-29)."""
    day = day or date.today()
    return min(LATEST_DAY["day"] if _use_latest(company, day) else official_prices.read_on(company) for company in official_prices.COMPANIES)


def _price(model_name, day):
    """(os quatro preços, a faixa de pedido grande ou None) do modelo neste dia; None: não se sabe."""
    model = without_date(model_name)
    official, latest = official_prices.model_price(model, day), LATEST.get(model)
    return latest if latest and (not official or _use_latest(provider(model), day)) else official


def price(model, day=None):
    """(entrada, saída, cache lido, cache gravado) do modelo, com ou sem a data no fim do id, em US$ por milhão de tokens; None: não se sabe."""
    found = _price(model, day or date.today())
    return found[0] if found else None


def cost(model, usage, day=None):
    """O custo estimado de um pedido, em US$: uso = {entrada, saida, cache_lida, cache_gravada, buscas}; None: não se sabe o preço do modelo. Acima de tantos
    tokens de entrada (com o cache) num pedido só, ele inteiro sai pelo preço do pedido grande."""
    day = day or date.today()
    found = _price(model, day)
    if found is None:
        return None
    u = {k: int((usage or {}).get(k) or 0) for k in ("entrada", "saida", "cache_lida", "cache_gravada", "buscas")}
    p, big = found
    if big and u["entrada"] + u["cache_lida"] + u["cache_gravada"] > big[0]:
        p = big[1]
    e, s, cl, cg = p
    # a Busca do Google tem algumas grátis por mês; aqui, sempre pelo preço cheio
    search = official_prices.extra_price(provider(model), "busca", day) / 1000
    return round((u["entrada"] * e + u["saida"] * s + u["cache_lida"] * cl + u["cache_gravada"] * cg) / 1e6 + u["buscas"] * search, 6)


def account(model, usage, day=None):
    """(US$, os modelos sem preço na tabela) de uma chamada: a soma dos pedidos dela (o _sum_up do Claude) ou, com um pedido só, o custo pelo modelo
    que respondeu. Sem preço, o custo não vira zero calado."""
    if isinstance((usage or {}).get("usd"), float):
        return usage["usd"], list(usage.get("sem_preco") or [])
    usd = cost(model, usage, day)
    return (0.0, [without_date(model)]) if usd is None else (usd, [])


# ---------------------------------------------------------------- os erros
class ProviderError(Exception):
    """status: 400 (o pedido), 429 (espera: segundos), 502 (recusado ou fora do formato) ou 503 (sem a chave, a chave recusada ou o provedor
    fora do ar). tecnico: o que o provedor disse, só para o registro e o Uso da IA. codigo: o HTTP que veio (0: nenhum). uso: o que já
    foi cobrado antes do erro."""

    def __init__(self, status, msg, waits=0, technical="", code=0, usage=None):
        super().__init__(msg)
        self.status, self.msg, self.waits, self.technical = status, msg, int(waits or 0), technical or msg
        self.code, self.usage = code, usage or {}


def _read_error(body):
    try:
        e = json.loads(body or b"{}").get("error")
    except (ValueError, AttributeError):
        e = None
    return e if isinstance(e, dict) else {}


def _waits_google(err, default_value=60):
    for d in err.get("details") or []:
        m = re.fullmatch(r"(\d+(?:\.\d+)?)s", str((d or {}).get("retryDelay") or "")) if isinstance(d, dict) else None
        if m:
            return max(1, math.ceil(float(m.group(1))))
    return default_value


def google_error(code, body):
    err = _read_error(body)
    msg, status = str(err.get("message") or "")[:200], str(err.get("status") or "")
    if code == 429 or status == "RESOURCE_EXHAUSTED":
        return ProviderError(429, "O Google pediu para esperar (a cota da chave do Gemini).", _waits_google(err), code=code)
    if code in (401, 403) or "API_KEY_INVALID" in json.dumps(err) or status in ("PERMISSION_DENIED", "UNAUTHENTICATED"):
        return ProviderError(503, "O Google recusou a chave do Gemini: confira a chave em Configurações › Integrações › Gemini.", code=code)
    if 400 <= code < 500:
        return ProviderError(502, account_errors.refused("O Google", msg), technical=f"O Google recusou o pedido ({code}): {msg}".rstrip(": "), code=code)
    return ProviderError(503, "O Google não respondeu agora.", technical=f"O Google não respondeu direito ({code}): {msg}".rstrip(": "), code=code)


# ---------------------------------------------------------------- o Gemini
def gemini_request(key, method, full_path, body=None, timeout=60):
    if not key:
        raise ProviderError(503, "Falta a chave do Gemini em Configurações › Integrações › Gemini.")
    data = json.dumps(body, ensure_ascii=False).encode() if body is not None else None
    req = urllib.request.Request(f"{api_versions.address('gemini', GEMINI_API)}/{full_path}", data=data, method=method,
                                 headers={"Content-Type": "application/json", "x-goog-api-key": key})  # a chave nunca no endereço
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            v = json.loads(r.read() or b"{}")
            return v if isinstance(v, dict) else {}
    except urllib.error.HTTPError as e:
        try:
            raw = e.read()
        except (http.client.HTTPException, OSError):  # a recusa que chega cortada: vale o código dela
            raw = b""
        finally:
            e.close()
        raise google_error(e.code, raw) from None
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError):
        raise ProviderError(503, "O Google não respondeu agora.") from None


BASICS_ONLY = set()  # (modelo, os opcionais que ele recusou): não pergunta de novo até o app reiniciar


def gemini_generate(key, model, body, timeout=150):
    """Todo generateContent passa por aqui: a busca, o gerar e a Conversa. Recusado com os opcionais (400), vai uma vez sem eles;
    se assim deu certo, o modelo fica sem eles (um PDF que não abre não tira o esforço dos outros pedidos)."""
    full_path, (with_, brand) = f"models/{model}:generateContent", gemini_options.add(model, body, EFFORT)
    plain = len(brand) == 1 or brand in BASICS_ONLY
    try:
        try:
            return gemini_request(key, "POST", full_path, body if plain else with_, timeout)
        except ProviderError as e:
            if plain or e.code != 400 or e.status != 502:  # o 400 da chave que não vale é 503
                raise
        r = gemini_request(key, "POST", full_path, body, timeout)
        BASICS_ONLY.add(brand)
        return r
    except ProviderError as e:
        if e.code == 404:
            on_disappear("gemini")
        raise


def normalize(v):
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [round(x / n, 6) for x in v]


def vectors(key, texts, kind="SEMANTIC_SIMILARITY", timeout=20):
    """Os vetores de sentido (768, normalizados), na ordem dos textos (já conferidos e limpos por quem chama). O modelo é o embedding_model()."""
    def ask(model):
        name = f"models/{model}"
        one = (lambda t: {"content": {"parts": [{"text": t}]}, "taskType": kind}) if model == TAKES_TASK else (lambda t: {"content": {"parts": [{"text": TASK_TEXT[kind] + t}]}})
        return gemini_request(key, "POST", f"{name}:batchEmbedContents", {"requests": [{"model": name, **one(t), "outputDimensionality": DIM} for t in texts]}, timeout)
    r = _with_current("gemini", "sentido", ask)
    vs = [(e or {}).get("values") if isinstance(e, dict) else None for e in r.get("embeddings") or []]
    if len(vs) != len(texts) or any(not isinstance(v, list) or len(v) != DIM for v in vs):
        raise ProviderError(502, "O Google devolveu os vetores fora do formato.")
    return [normalize(v) for v in vs]


def embedding_model():
    return model_lifecycle.model_for("gemini", "sentido")


def speech_model(prov):
    """O modelo que passa a fala para texto com a chave do Gemini ou do ChatGPT."""
    return model_lifecycle.model_for(prov, "fala")


def _with_current(prov, use, ask):
    """O pedido com o modelo de hoje deste uso. Ele saiu do ar antes do dia marcado: de novo, com o substituto da tabela."""
    model = model_lifecycle.model_for(prov, use)
    try:
        return ask(model)
    except ProviderError as e:
        if e.code != 404 or not model_lifecycle.is_gone(prov, use, model):
            raise
        return ask(model_lifecycle.model_for(prov, use))


def testar_gemini(key):
    """O Salvar e testar: um vetor só."""
    vectors(key, ["teste da chave"])


def _items(v):
    return [x for x in v if isinstance(x, dict)] if isinstance(v, list) else []


def list_gemini(key):
    """Os modelos que a chave pode usar, como o Google manda (GET /models, todas as páginas)."""
    out, page = [], ""
    for _ in range(PAGES):
        r = gemini_request(key, "GET", "models?pageSize=1000" + (f"&pageToken={urllib.parse.quote(page, safe='')}" if page else ""), timeout=20)
        out += _items(r.get("models"))
        page = str(r.get("nextPageToken") or "")
        if not page:
            return out
    raise ProviderError(502, "O Google não terminou de mandar a lista de modelos.")


def wav(pcm, rate=16000):
    """O PCM do microfone (16 bits, mono) com o cabeçalho de um .wav, que é o que o Google aceita."""
    return b"RIFF" + struct.pack("<I", 36 + len(pcm)) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 1, rate, rate * 2, 2, 16) + b"data" + struct.pack("<I", len(pcm)) + pcm


def _voices(parts):
    """[{voz, texto}] de uma conversa: cada trecho (word_info) diz quem falou (spk:0, spk:1…). Os trechos seguidos da
    mesma voz viram um só; sem os trechos, uma voz com o texto inteiro."""
    out = []
    for p in parts:
        info = [a for a in p.get("annotations") or [] if isinstance(a, dict) and a.get("type") == "word_info" and str(a.get("text") or "").strip()]
        for a in info or [{"speaker": "", "text": p.get("text")}]:
            m, txt = re.search(r"\d+", str(a.get("speaker") or "")), str(a.get("text") or "").strip()
            speech_voice = int(m.group()) if m else 0
            if txt and out and out[-1]["voz"] == speech_voice:
                out[-1]["texto"] += " " + txt
            elif txt:
                out.append({"voz": speech_voice, "texto": txt})
    return out


def transcribe(key, audio, fmt_kind="wav", timeout=90, voices=False):
    """(o texto, o uso) do que foi dito, no PCM do microfone ("wav") ou no áudio do WhatsApp ("ogg"); vazio se nada foi entendido. Com
    vozes, a lista de quem falou o quê (até 8 vozes, em trechos de até 15 minutos). store: False: o Google não guarda a conversa."""
    datum, kind = (audio, "audio/ogg") if fmt_kind == "ogg" else (wav(audio), "audio/wav")
    r = _with_current("gemini", "fala", lambda model: gemini_request(key, "POST", "interactions", {
        "model": model, "input": [{"type": "audio", "data": base64.b64encode(datum).decode("ascii"), "mime_type": kind}],
        "generation_config": {"transcription_config": {"language_codes": ["pt-BR"], "mode": {"type": "verbatim", "diarization_mode": "speaker"} if voices else "smart"}}, "store": False}, timeout))
    u = r.get("usage") if isinstance(r.get("usage"), dict) else {}
    usage = {"entrada": int(u.get("total_input_tokens") or 0), "saida": int(u.get("total_output_tokens") or 0)}
    if r.get("status") != "completed":
        raise ProviderError(502, "O Google não passou a fala para texto. Tente de novo.", technical=f"a fala ficou em {str(r.get('status'))[:40]}", usage=usage)
    parts = [p for s in r.get("steps") or [] if isinstance(s, dict) and s.get("type") == "model_output" for p in s.get("content") or []]
    parts = [p for p in parts if isinstance(p, dict) and p.get("type") == "text"]
    return _voices(parts) if voices else "".join(str(p.get("text") or "") for p in parts).strip(), usage


def _gemini_usage(r):
    u = r.get("usageMetadata") if isinstance(r.get("usageMetadata"), dict) else {}
    return {"entrada": int(u.get("promptTokenCount") or 0), "saida": int(u.get("candidatesTokenCount") or 0) + int(u.get("thoughtsTokenCount") or 0)}


def _candidate(r):
    cand = next((c for c in r.get("candidates") or [] if isinstance(c, dict)), {})
    parts = (cand.get("content") or {}).get("parts") if isinstance(cand.get("content"), dict) else None
    text = "".join(str(p.get("text") or "") for p in parts or [] if isinstance(p, dict) and not p.get("thought")).strip()
    return cand, text


def json_from_text(text):
    """O primeiro objeto JSON do texto (com ou sem a cerca de código em volta); None se não há."""
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", str(text or "").strip())
    with contextlib.suppress(ValueError):
        v = json.loads(t)
        return v if isinstance(v, (dict, list)) else None
    m = re.search(r"\{.*\}", t, re.S)
    try:
        return json.loads(m.group(0)) if m else None
    except ValueError:
        return None


def fetch(key, model, question, instructions="", fmt_kind="texto", timeout=90):
    """A pergunta com a Busca do Google: {texto, fontes: [{titulo, url}], modelo, dados?, uso}."""
    if fmt_kind == "json":
        instructions = (instructions + "\n" if instructions else "") + "Responda só com um objeto JSON válido, sem texto em volta."
    body = {"contents": [{"role": "user", "parts": [{"text": question}]}], "tools": [{"google_search": {}}]}
    if instructions:
        body["systemInstruction"] = {"parts": [{"text": instructions}]}
    r = gemini_generate(key, model, body, timeout)
    cand, text = _candidate(r)
    if not text:
        raise ProviderError(502, "O Gemini não devolveu resposta.", usage=_gemini_usage(r))
    meta = cand.get("groundingMetadata") if isinstance(cand.get("groundingMetadata"), dict) else {}
    sources, sights = [], set()
    for ch in meta.get("groundingChunks") or []:
        web = ch.get("web") if isinstance(ch, dict) and isinstance(ch.get("web"), dict) else {}
        url = str(web.get("uri") or "")
        if url.startswith(("https://", "http://")) and url not in sights:
            sights.add(url)
            sources.append({"titulo": str(web.get("title") or "")[:200], "url": url[:2000]})
    usage = dict(_gemini_usage(r), buscas=len(meta.get("webSearchQueries") or []) or (1 if sources else 0))
    out = {"texto": text, "fontes": sources[:20], "modelo": model, "uso": usage}
    if fmt_kind == "json":
        data = json_from_text(text)
        if isinstance(data, dict):
            out["dados"] = data
    return out


# ---------------------------------------------------------------- a estrutura do ai_task em JSON Schema
FREE = "Um objeto JSON escrito como texto."


def schema(structure):
    """O structure do ai_task.generate_data em JSON Schema, e os caminhos dos objetos livres (o object sem fields): eles vão como texto
    JSON, porque a saída estruturada exige additionalProperties false, e voltam a ser objeto no restaurar. ValueError: um seletor
    desconhecido."""
    if not isinstance(structure, dict) or not structure or len(structure) > 60:
        raise ValueError("structure: um objeto com os campos (como o do ai_task.generate_data).")
    free_list = []
    return _object(structure, [], free_list, 0), free_list


def _object(fields, full_path, free_list, background):
    props, req = {}, []
    for name, field in fields.items():
        if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_]{1,64}", name) or not isinstance(field, dict):
            raise ValueError(f"structure: o campo «{str(name)[:40]}» não serve.")
        props[name] = _field(field, [*full_path, name], free_list, background)
        if field.get("required") is True:
            req.append(name)
    return {"type": "object", "properties": props, "required": req, "additionalProperties": False}


def _field(field, full_path, free_list, background):
    if background > 5:
        raise ValueError("structure: fundo demais.")
    sel = field.get("selector") if isinstance(field.get("selector"), dict) else {}
    kind, cfg = next(iter(sel.items()), ("text", {}))
    cfg = cfg if isinstance(cfg, dict) else {}
    multiple = cfg.get("multiple") is True
    if kind == "number":
        s = {"type": "number"}
    elif kind == "boolean":
        s = {"type": "boolean"}
    elif kind == "select":
        ops = [str(o.get("value") if isinstance(o, dict) else o) for o in cfg.get("options") or []]
        if not ops:
            raise ValueError("structure: um select sem options.")
        s = {"type": "string", "enum": ops}
    elif kind == "object" and isinstance(cfg.get("fields"), dict) and cfg["fields"]:
        s = _object(cfg["fields"], full_path + (["[]"] if multiple else []), free_list, background + 1)
    elif kind == "object":
        s = {"type": "string", "description": FREE}
        free_list.append(full_path + (["[]"] if multiple else []))
    else:  # text e o resto (o texto é o que sempre serve)
        s = {"type": "string"}
    if multiple and kind in ("select", "object", "text"):
        s = {"type": "array", "items": s}
    d = str(field.get("description") or field.get("label") or "")[:500]
    if d and "description" not in s:
        s["description"] = d
    elif d:
        s["description"] = d + " " + s["description"]
    return s


def restore(data, free_list):
    """Os objetos livres, que vieram como texto JSON, voltam a ser objeto (o que não abre vira {})."""
    def object_(x):
        if isinstance(x, str):
            try:
                x = json.loads(x) if x.strip() else {}
            except ValueError:
                x = {}
        return x if isinstance(x, dict) else {}

    def go_to(v, full_path):
        if not full_path:
            return object_(v)
        k, rest = full_path[0], full_path[1:]
        if k == "[]":
            return [go_to(x, rest) for x in v] if isinstance(v, list) else v
        if isinstance(v, dict) and k in v:
            v[k] = go_to(v[k], rest)
        return v
    for c in free_list:
        data = go_to(data, c)
    return data


def to_gemini(s):
    """O JSON Schema no formato do responseSchema do Gemini (o Schema da OpenAPI: os tipos em maiúsculas, sem o
    additionalProperties)."""
    out = {}
    for k, v in s.items():
        if k == "type":
            out[k] = str(v).upper()
        elif k == "properties":
            out[k] = {n: to_gemini(x) for n, x in v.items()}
            out["propertyOrdering"] = list(v)
        elif k == "items":
            out[k] = to_gemini(v)
        elif k in ("required", "enum", "description"):
            out[k] = v
    return out


# ---------------------------------------------------------------- os anexos (fotos e PDFs)
ATTACHMENT_KINDS = ("image/jpeg", "image/png", "image/webp", "image/gif", "application/pdf")
MAX_ATTACHMENTS = 5
MAX_ATTACHMENTS_BYTES = 20 * 1024 * 1024


def check_attachments(attachments):
    """[{nome, tipo, base64}] → [{nome, tipo, base64}] conferidos (até 5, 20 MB ao todo, os tipos que as três IAs leem)."""
    if attachments in (None, []):
        return []
    if not isinstance(attachments, list) or len(attachments) > MAX_ATTACHMENTS:
        raise ValueError(f"anexos: uma lista de até {MAX_ATTACHMENTS} arquivos.")
    out, total = [], 0
    for a in attachments:
        if not isinstance(a, dict) or a.get("tipo") not in ATTACHMENT_KINDS:
            raise ValueError("anexos: cada arquivo com tipo " + ", ".join(ATTACHMENT_KINDS) + ".")
        b64 = str(a.get("base64") or "").split(",")[-1].strip()
        try:
            n = len(base64.b64decode(b64, validate=True))
        except (binascii.Error, ValueError):
            raise ValueError("anexos: o base64 de um arquivo não abre.") from None
        total += n
        if not n or total > MAX_ATTACHMENTS_BYTES:
            raise ValueError("anexos: até 20 MB ao todo, e nenhum vazio.")
        out.append({"nome": str(a.get("nome") or "arquivo")[:120], "tipo": a["tipo"], "base64": b64})
    return out


def generate_gemini(key, model, instructions, structure=None, attachments=(), timeout=150):
    """O generate_data pelo Gemini: (data: texto, ou o objeto quando há estrutura; uso)."""
    parts = [{"inline_data": {"mime_type": a["tipo"], "data": a["base64"]}} for a in attachments or []] + [{"text": instructions}]
    body = {"contents": [{"role": "user", "parts": parts}]}
    free_list = []
    if structure:
        s, free_list = schema(structure)
        body["generationConfig"] = {"responseMimeType": "application/json", "responseSchema": to_gemini(s)}
    r = gemini_generate(key, model, body, timeout)
    cand, text = _candidate(r)
    if not text:
        reason = str(cand.get("finishReason") or (r.get("promptFeedback") or {}).get("blockReason") or "")
        raise ProviderError(502, "O Gemini não devolveu resposta" + (f" ({reason})." if reason else "."), usage=_gemini_usage(r))
    if not structure:
        return text, _gemini_usage(r)
    data = json_from_text(text)
    if not isinstance(data, dict):
        raise ProviderError(502, "O Gemini respondeu fora do formato pedido.", usage=_gemini_usage(r))
    return restore(data, free_list), _gemini_usage(r)


# ---------------------------------------------------------------- o Claude
def claude_ask(key, method, full_path, body=None, beta=None, timeout=120, attempts=3):
    """Um pedido à API do Claude; o 429, o 529 e os 5xx tentam de novo até 3 vezes (com o retry-after, até 30 s)."""
    if not key:
        raise ProviderError(503, "Falta a chave do Claude em Configurações › Integrações › Claude.")
    hdr = {"x-api-key": key, "anthropic-version": CLAUDE_VERSION, "content-type": "application/json"}
    if beta:
        hdr["anthropic-beta"] = beta
    data = json.dumps(body, ensure_ascii=False).encode() if body is not None else None
    for occasion in range(attempts + 1):
        req = urllib.request.Request(f"{CLAUDE_API}/{api_versions.version('anthropic')}{full_path}", data=data, method=method, headers=hdr)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                v = json.loads(r.read() or b"{}")
                return v if isinstance(v, dict) else {}
        except urllib.error.HTTPError as e:
            raw, after = b"", e.headers.get("retry-after") if e.headers else None
            try:
                raw = e.read()
            except (http.client.HTTPException, OSError):
                pass  # o erro veio sem corpo: vale só o número dele
            finally:
                e.close()
            err = _read_error(raw)
            try:
                waits = max(1, min(30, math.ceil(float(after)))) if after else 2 ** occasion
            except ValueError:
                waits = 2 ** occasion
            if (e.code in (429, 529) or e.code >= 500) and occasion < attempts:
                snooze(waits)
                continue
            msg = str(err.get("message") or "")[:200]
            if account := account_errors.account("claude", e.code, msg, err.get("type")):
                raise ProviderError(503, account, technical=f"A Anthropic recusou o pedido ({e.code}): {msg}", code=e.code) from None
            if e.code == 429:
                raise ProviderError(429, "A Anthropic pediu para esperar (o limite da chave do Claude).", waits, code=e.code) from None
            if e.code in (401, 403):
                raise ProviderError(503, "A Anthropic recusou a chave do Claude: confira em Configurações › Integrações › Claude.", code=e.code) from None
            if 400 <= e.code < 500:
                if e.code == 404 and full_path == "/messages":  # O modelo saiu do ar
                    on_disappear("claude")
                raise ProviderError(502, account_errors.refused("A Anthropic", msg), technical=f"A Anthropic recusou o pedido ({e.code}): {msg}".rstrip(": "), code=e.code) from None
            raise ProviderError(503, "O Claude está fora do ar ou sobrecarregado agora.", technical=f"O Claude não respondeu direito ({e.code}): {msg}".rstrip(": "), code=e.code) from None
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError):
            raise ProviderError(503, "A Anthropic não respondeu agora.") from None
    raise ProviderError(503, "O Claude está fora do ar agora.")  # pragma: no cover (o laço sempre devolve ou levanta)


def list_claude(key):
    """Os modelos que a chave pode usar, como a Anthropic manda, do mais novo para o mais velho (GET /models, todas as
    páginas). É também o teste da chave no Salvar e testar (não gasta tokens)."""
    out, after = [], ""
    for _ in range(PAGES):
        r = claude_ask(key, "GET", "/models?limit=1000" + (f"&after_id={urllib.parse.quote(after, safe='')}" if after else ""), attempts=1, timeout=20)
        out += _items(r.get("data"))
        after = str(r.get("last_id") or "") if r.get("has_more") else ""
        if not after:
            return out
    raise ProviderError(502, "A Anthropic não terminou de mandar a lista de modelos.")


def is_online(prov, key, model):
    """O modelo que não veio na lista ainda responde? A lista pode vir pela metade, e o apelido sem a data não está nela.
    Só o 404 (ou, no Claude, o retired) quer dizer que ele saiu; outro erro sobe."""
    if prov in OTHERS:
        return OTHERS[prov].is_up(key, model)
    m = urllib.parse.quote(model, safe="")
    try:
        r = (claude_ask(key, "GET", "/models/" + m, attempts=1, timeout=20) if prov == "claude"
             else openai_request(key, "GET", "/models/" + m, attempts=1, timeout=20) if prov == "chatgpt"
             else gemini_request(key, "GET", "models/" + m, timeout=20))
    except ProviderError as e:
        if e.code == 404:
            return False
        raise
    return r.get("lifecycle") != "retired"


def usage_claude(r):
    u = r.get("usage") if isinstance(r.get("usage"), dict) else {}
    st = u.get("server_tool_use") if isinstance(u.get("server_tool_use"), dict) else {}
    return {"entrada": int(u.get("input_tokens") or 0), "saida": int(u.get("output_tokens") or 0),
            "cache_lida": int(u.get("cache_read_input_tokens") or 0), "cache_gravada": int(u.get("cache_creation_input_tokens") or 0),
            "buscas": int(st.get("web_search_requests") or 0)}


def _sum_up(usage, r, model):
    """O uso de uma chamada com mais de um pedido (a busca longa, o formato que falhou): os tokens somados e o custo de cada pedido
    pelo modelo que respondeu (com o fallback, pode ser outro)."""
    u, who = usage_claude(r), str(r.get("model") or model)
    usd = cost(who, u)
    out = {k: usage.get(k, 0) + v for k, v in u.items()}
    out.update(usd=round(usage.get("usd", 0.0) + (usd or 0.0), 6), modelo=who,
               sem_preco=sorted({*usage.get("sem_preco", ()), *([without_date(who)] if usd is None else [])}))
    return out


def claude_body(model, messages, **extra):
    """O corpo do /messages, sem temperatura nem thinking, com o effort escrito e o fallback do servidor; e o beta dele."""
    body = {"model": model, "max_tokens": MAX_TOKENS, "messages": messages, "output_config": {"effort": EFFORT}, "fallbacks": "default"}
    for k, v in extra.items():
        if k == "formato" and v:
            body["output_config"]["format"] = v
        elif v is not None and k != "formato":
            body[k] = v
    return body, FALLBACK_BETA


def without_test_parts(who, body, send, beta=None, keep_search=False):
    """Manda o pedido ao Claude ou ao ChatGPT e, recusado, vai de novo sem as partes de teste (optional_parts.py). keep_search: sem a busca, a resposta não serve."""
    return optional_parts.send_without_test_parts(who, body, send, beta, lambda e: isinstance(e, ProviderError) and e.code == 400, BASICS_ONLY, keep_search)


def claude_message(key, body, beta, timeout=120, retries=3, keep_search=False):
    """Todo /messages passa por aqui."""
    return without_test_parts("claude", body, lambda now, header: claude_ask(key, "POST", "/messages", now, beta=header, timeout=timeout, attempts=retries), beta, keep_search)


def refusal(r):
    """O motivo da recusa do Claude (stop_reason refusal), com a categoria do stop_details; "" quando não recusou."""
    if r.get("stop_reason") != "refusal":
        return ""
    det = r.get("stop_details") if isinstance(r.get("stop_details"), dict) else {}
    cat = str(det.get("category") or "")
    return "O Claude não quis responder a este pedido" + (f" ({cat})." if cat else ".")


# A busca na web do Claude (a Conversa do CorrerIA e a IA de pesquisar dos apps pela central)
WEB_SEARCH = {"type": "web_search_20260318", "name": "web_search", "max_uses": 3, "user_location": {"type": "approximate", "country": "BR"}}
SO_JSON = "Responda só com um objeto JSON válido, sem texto em volta."
PAUSES = 3  # o pause_turn do servidor (uma busca longa): até 3 voltas


def _in_text(instructions, s):
    """O formato escrito no pedido (com a busca na web, o Claude e o Gemini não aceitam o formato à parte)."""
    return f"{instructions}\n\n{SO_JSON} Siga este JSON Schema: {json.dumps(s, ensure_ascii=False)}"


def _final_text(content):
    """O texto depois da última busca (o «vou pesquisar…» de antes fica de fora)."""
    i = max((k for k, b in enumerate(content) if b.get("type") == "web_search_tool_result"), default=-1)
    return "".join(str(b.get("text") or "") for b in content[i + 1:] if b.get("type") == "text").strip()


BAD_FORMAT = "O Claude respondeu fora do formato pedido."


def _claude_pauses(key, body, msgs, beta, timeout, attempts=3, as_is=False):
    """O pedido ao Claude com as voltas do pause_turn (uma busca longa): (o conteúdo de todas as voltas, o uso somado, a última resposta). A
    recusa, a resposta cortada e a que não seguiu o formato (depois de uma nova tentativa) viram ProviderError 502, com o que já foi
    cobrado. as_is: a cortada volta como veio, e a busca nunca sai do pedido."""
    content, usage, pauses, failed = [], {}, 0, False
    while True:
        try:
            r = claude_message(key, body, beta, timeout, attempts, as_is)
        except ProviderError as e:
            e.usage = usage
            raise
        usage, stop_point = _sum_up(usage, r, body["model"]), r.get("stop_reason")
        if stop_point == "schema_enforcement_failed":
            if failed:
                raise ProviderError(502, BAD_FORMAT, usage=usage)
            failed = True
            continue
        blocks = _items(r.get("content"))
        content += blocks
        if stop_point != "pause_turn" or pauses == PAUSES:
            break
        pauses += 1
        msgs.append({"role": "assistant", "content": blocks})  # o servidor parou no meio da busca: volta igual
    if refusal(r):
        raise ProviderError(502, refusal(r), usage=usage)
    if stop_point == "max_tokens" and not as_is:
        raise ProviderError(502, "A resposta do Claude ficou grande demais e foi cortada.", usage=usage)
    return content, usage, r


def _claude_sources(content):
    """As páginas da resposta: as citadas no texto ou, sem nenhuma citada (a resposta em JSON), as 8 primeiras que a busca
    achou; sem repetir, só http e https, até 20."""
    cited, found = [], []
    for b in content:
        if b.get("type") == "text":
            cited += [c for c in b.get("citations") or [] if isinstance(c, dict) and c.get("type") == "web_search_result_location"]
        elif b.get("type") == "web_search_tool_result" and isinstance(b.get("content"), list):
            found += [x for x in b["content"] if isinstance(x, dict) and x.get("type") == "web_search_result"]
    sources, sights = [], set()
    for f in cited or found[:8]:
        url = str(f.get("url") or "")
        if url.startswith(("https://", "http://")) and url not in sights:
            sights.add(url)
            sources.append({"titulo": str(f.get("title") or "")[:200], "url": url[:2000]})
    return sources[:20]


def search_claude(key, model, question, instructions="", fmt_kind="texto", timeout=120):
    """A pergunta com a busca na web do Claude, no formato do
    buscar do Gemini: {texto, fontes: [{titulo, url}], modelo, dados?, uso}."""
    if fmt_kind == "json":
        instructions = (instructions + "\n" if instructions else "") + SO_JSON
    msgs = [{"role": "user", "content": [{"type": "text", "text": question}]}]
    body, beta = claude_body(model, msgs, tools=[dict(WEB_SEARCH)], system=instructions or None)
    content, usage, r = _claude_pauses(key, body, msgs, beta, timeout)
    text = _final_text(content)
    if not text:
        raise ProviderError(502, "O Claude não devolveu resposta.", usage=usage)
    out = {"texto": text, "fontes": _claude_sources(content), "modelo": str(r.get("model") or model), "uso": usage}
    if fmt_kind == "json":
        data = json_from_text(text)
        if isinstance(data, dict):
            out["dados"] = data
    return out


def generate_claude(key, model, instructions, structure=None, attachments=(), timeout=150, do_research=False, attempts=3):
    """O generate_data pelo Claude: (data: texto, ou o objeto quando há estrutura; uso; o modelo que respondeu). Pesquisar liga a busca na web; o
    formato vai escrito no pedido (as citações da busca não andam com o output_config.format)."""
    blocks = [{"type": "document" if a["tipo"] == "application/pdf" else "image",
               "source": {"type": "base64", "media_type": a["tipo"], "data": a["base64"]}} for a in attachments or []]
    free_list, fmt_kind = [], None
    if structure:
        s, free_list = schema(structure)
        if do_research:
            instructions = _in_text(instructions, s)
        else:
            fmt_kind = {"type": "json_schema", "schema": s}
    msgs = [{"role": "user", "content": [*blocks, {"type": "text", "text": instructions}]}]
    body, beta = claude_body(model, msgs, formato=fmt_kind, tools=[dict(WEB_SEARCH)] if do_research else None)
    content, usage, r = _claude_pauses(key, body, msgs, beta, timeout, attempts)
    text = _final_text(content)
    if not text:
        raise ProviderError(502, "O Claude não devolveu resposta.", usage=usage)
    used = str(r.get("model") or model)
    if not structure:
        return text, usage, used
    data = json_from_text(text)
    if not isinstance(data, dict):
        raise ProviderError(502, BAD_FORMAT, usage=usage)
    return restore(data, free_list), usage, used


def research_gemini(key, model, instructions, structure=None, timeout=90):
    """O generate_data com a Busca do Google (a IA de pesquisar dos apps pelo CorrerIA): (data, uso). A Busca e o
    responseSchema juntos não estão no generateContent: o formato vai escrito no pedido."""
    free_list, extra = [], ""
    if structure:
        s, free_list = schema(structure)
        extra = f"Siga este JSON Schema: {json.dumps(s, ensure_ascii=False)}"
    r = fetch(key, model, instructions, extra, "json" if structure else "texto", timeout)
    if not structure:
        return r["texto"], r["uso"]
    if not isinstance(r.get("dados"), dict):
        raise ProviderError(502, "O Gemini respondeu fora do formato pedido.", usage=r["uso"])
    return restore(r["dados"], free_list), r["uso"]


CHATGPT_WEB_SEARCH = {"type": "web_search", "user_location": {"type": "approximate", "country": "BR"}}
MAX_SEARCHES = 3
BAD_FORMAT_CHATGPT = "O ChatGPT respondeu fora do formato pedido."


def openai_error(code, body, waits, full_path):
    err = _read_error(body)
    code_text, msg = f"{err.get('code') or ''} {err.get('type') or ''}".strip(), str(err.get("message") or "")[:200]
    technical = f"A OpenAI recusou o pedido ({code}{', ' + code_text if code_text else ''}): {msg}".rstrip(": ")
    if account := account_errors.account("chatgpt", code, msg, err.get("code"), err.get("type")):
        return ProviderError(503, account, technical=technical, code=code)
    if code == 429:
        return ProviderError(429, "A OpenAI pediu para esperar (o limite da chave do ChatGPT).", waits, code=code)
    if code in (401, 403):
        return ProviderError(503, "A OpenAI recusou a chave do ChatGPT: confira em Configurações › Integrações › ChatGPT.", code=code)
    if 400 <= code < 500:
        if code == 404 and full_path == "/responses":  # o modelo saiu do ar
            on_disappear("chatgpt")
        return ProviderError(502, account_errors.refused("A OpenAI", msg), technical=technical, code=code)
    return ProviderError(503, "O ChatGPT está fora do ar ou sobrecarregado agora.", technical=technical.replace("recusou o pedido", "não respondeu direito"), code=code)


def openai_request(key, method, full_path, body=None, timeout=120, attempts=3, kind="application/json"):
    """Um pedido à API da OpenAI; o 429 de pressa (não o do crédito nem o do gasto) e os 5xx tentam de novo até 3 vezes, em até 30 s. body: um objeto ou, na fala, os bytes prontos."""
    if not key:
        raise ProviderError(503, "Falta a chave do ChatGPT em Configurações › Integrações › ChatGPT.")
    from data import tables  # aqui dentro: o tables lê o openrouter.py, que lê este arquivo
    data = body if body is None or isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
    for occasion in range(attempts + 1):
        req = urllib.request.Request(f"{OPENAI_API or tables.address('openai')}/{api_versions.version('openai')}{full_path}", data=data, method=method, headers={"Authorization": "Bearer " + key, "Content-Type": kind})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                v = json.loads(r.read() or b"{}")
                return v if isinstance(v, dict) else {}
        except urllib.error.HTTPError as e:
            raw, hdr = b"", e.headers or {}
            try:
                raw = e.read()
            except (http.client.HTTPException, OSError):
                pass  # o erro veio sem corpo: vale só o número dele
            finally:
                e.close()
            try:
                waits = max(1, min(30, math.ceil(float(hdr.get("retry-after") or 2 ** occasion))))
            except ValueError:
                waits = 2 ** occasion
            err = openai_error(e.code, raw, waits, full_path)
            if (err.status == 429 or e.code >= 500) and occasion < attempts and hdr.get("x-should-retry") != "false":
                snooze(waits)
                continue
            raise err from None
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError):
            raise ProviderError(503, "A OpenAI não respondeu agora.") from None
    raise ProviderError(503, "O ChatGPT está fora do ar agora.")  # pragma: no cover (o laço sempre devolve ou levanta)


def list_chatgpt(key):
    """Os modelos que a chave pode usar, como a OpenAI manda (GET /models, todas as páginas). É também o teste da chave no
    Salvar e testar (não gasta tokens)."""
    out, after = [], ""
    for _ in range(PAGES):
        r = openai_request(key, "GET", "/models" + (f"?after={urllib.parse.quote(after, safe='')}" if after else ""), attempts=1, timeout=20)
        out += _items(r.get("data"))
        after = str(r.get("last_id") or "") if r.get("has_more") else ""
        if not after:
            return out
    raise ProviderError(502, "A OpenAI não terminou de mandar a lista de modelos.")


def usage_chatgpt(r):
    """Os tokens de uma resposta: a entrada sem o que veio do cache e o que foi gravado nele (cada um tem o seu preço)."""
    u = r.get("usage") if isinstance(r.get("usage"), dict) else {}
    det = u.get("input_tokens_details") if isinstance(u.get("input_tokens_details"), dict) else {}
    read, written = int(det.get("cached_tokens") or 0), int(det.get("cache_write_tokens") or 0)
    searches = [x for x in _items(r.get("output")) if x.get("type") == "web_search_call" and isinstance(x.get("action"), dict) and x["action"].get("type") == "search"]
    return {"entrada": max(0, int(u.get("input_tokens") or 0) - read - written), "saida": int(u.get("output_tokens") or 0),
            "cache_lida": read, "cache_gravada": written, "buscas": len(searches)}


def openai_answer(key, body, timeout=150, attempts=3, keep_search=False):
    """Todo /responses passa por aqui (o gerar, a busca e a Conversa): sem guardar nada na OpenAI, com o esforço escrito. A
    resposta que falhou no caminho (status failed) vira ProviderError."""
    whole = dict({"store": False, "reasoning": {"effort": EFFORT}, "max_output_tokens": MAX_TOKENS}, **body)
    r = without_test_parts("chatgpt", whole, lambda now, _: openai_request(key, "POST", "/responses", now, timeout, attempts), None, keep_search)
    if r.get("status") == "failed":
        e = r["error"] if isinstance(r.get("error"), dict) else {}
        raise ProviderError(503, "O ChatGPT não conseguiu responder agora.", technical=f"A resposta do ChatGPT falhou: {str(e.get('code') or '')} {str(e.get('message') or '')[:200]}".strip(),
                           usage=usage_chatgpt(r))
    return r


def _strip_citation(text, quotations):
    """O texto sem os links que o ChatGPT põe no meio dele: as fontes vão à parte, embaixo da resposta."""
    for c in sorted((c for c in quotations if isinstance(c.get("start_index"), int) and isinstance(c.get("end_index"), int)), key=lambda c: -c["start_index"]):
        i, f = c["start_index"], c["end_index"]
        if 0 <= i < f <= len(text) and "](" in text[i:f]:
            text = text[:i].rstrip(" ") + text[f:]
    return text


def chatgpt_parts(r):
    """(o texto, as fontes citadas: [{titulo, url}], a recusa) de uma resposta. O que ele conta no meio do caminho (commentary)
    só vale quando não há resposta final."""
    msgs = [m for m in _items(r.get("output")) if m.get("type") == "message"]
    msgs = [m for m in msgs if m.get("phase") != "commentary"] or msgs
    texts, sources, sights, refused = [], [], set(), ""
    for p in [p for m in msgs for p in _items(m.get("content"))]:
        if p.get("type") == "refusal":
            refused = str(p.get("refusal") or "sem motivo")
        elif p.get("type") == "output_text":
            citations = [c for c in _items(p.get("annotations")) if c.get("type") == "url_citation"]
            texts.append(_strip_citation(str(p.get("text") or ""), citations))
            for c in citations:
                url = str(c.get("url") or "")
                if url.startswith(("https://", "http://")) and url not in sights:
                    sights.add(url)
                    sources.append({"titulo": str(c.get("title") or "")[:200], "url": url[:2000]})
    return "".join(texts).strip(), sources[:20], refused


CHATGPT_REFUSAL = "O ChatGPT não quis responder a este pedido."


def chatgpt_stop(r):
    """Por que a resposta parou antes do fim: "max_output_tokens" (cortada), "content_filter" ou ""."""
    det = r.get("incomplete_details") if isinstance(r.get("incomplete_details"), dict) else {}
    return str(det.get("reason") or "incompleta") if r.get("status") == "incomplete" else ""


def _require(s):
    """O JSON Schema no formato rígido da OpenAI: todos os campos obrigatórios; o que era opcional aceita null."""
    out = dict(s)
    if s.get("type") == "object":
        req = set(s.get("required") or [])
        out["properties"] = {}
        for k, v in s["properties"].items():
            v = _require(v)
            if k not in req:
                v = dict(v, type=[v["type"], "null"], **({"enum": [*v["enum"], None]} if "enum" in v else {}))
            out["properties"][k] = v
        out["required"] = list(s["properties"])
    elif s.get("type") == "array":
        out["items"] = _require(s["items"])
    return out


def _strip_nulls(v):
    """Os campos opcionais que voltaram null saem, como nas outras IAs."""
    if isinstance(v, dict):
        return {k: _strip_nulls(x) for k, x in v.items() if x is not None}
    return [_strip_nulls(x) for x in v] if isinstance(v, list) else v


def _check_chatgpt(r, model):
    """(o texto, as fontes, o uso, o modelo que respondeu); a recusa, a resposta cortada e a vazia viram ProviderError 502, com o que
    já foi cobrado."""
    who = str(r.get("model") or model)
    usage = dict(usage_chatgpt(r), modelo=who)
    text, sources, refused = chatgpt_parts(r)
    has_stopped = chatgpt_stop(r)
    if refused or has_stopped == "content_filter":
        raise ProviderError(502, CHATGPT_REFUSAL, technical=f"{CHATGPT_REFUSAL} ({(refused or has_stopped)[:200]})", usage=usage)
    if has_stopped:
        raise ProviderError(502, "A resposta do ChatGPT ficou grande demais e foi cortada.", usage=usage)
    if not text:
        raise ProviderError(502, "O ChatGPT não devolveu resposta.", usage=usage)
    return text, sources, usage, who


def _chatgpt_attachment(a):
    datum = f"data:{a['tipo']};base64,{a['base64']}"
    if a["tipo"] == "application/pdf":
        return {"type": "input_file", "filename": a["nome"] if a["nome"].lower().endswith(".pdf") else a["nome"] + ".pdf", "file_data": datum}
    return {"type": "input_image", "image_url": datum}


def search_chatgpt(key, model, question, instructions="", fmt_kind="texto", timeout=150):
    """A pergunta com a busca na web do ChatGPT, no formato do buscar do Gemini: {texto, fontes, modelo, dados?, uso}."""
    if fmt_kind == "json":
        instructions = (instructions + "\n" if instructions else "") + SO_JSON
    r = openai_answer(key, dict({"model": model, "input": question, "tools": [dict(CHATGPT_WEB_SEARCH)], "max_tool_calls": MAX_SEARCHES},
                                     **({"instructions": instructions} if instructions else {})), timeout)
    text, sources, usage, who = _check_chatgpt(r, model)
    out = {"texto": text, "fontes": sources, "modelo": who, "uso": usage}
    if fmt_kind == "json":
        data = json_from_text(text)
        if isinstance(data, dict):
            out["dados"] = data
    return out


def generate_chatgpt(key, model, instructions, structure=None, attachments=(), timeout=150, do_research=False, attempts=3):
    """O generate_data pelo ChatGPT: (data: texto, ou o objeto quando há estrutura; uso; o modelo que respondeu). pesquisar liga a
    busca na web, com o formato escrito no pedido, como no Claude e no Gemini."""
    free_list, body = [], {"model": model}
    if structure:
        s, free_list = schema(structure)
        if do_research:
            instructions = _in_text(instructions, s)
        else:
            body["text"] = {"format": {"type": "json_schema", "name": "resposta", "schema": _require(s), "strict": True}}
    if do_research:
        body.update(tools=[dict(CHATGPT_WEB_SEARCH)], max_tool_calls=MAX_SEARCHES)
    body["input"] = [{"role": "user", "content": [_chatgpt_attachment(a) for a in attachments or []] + [{"type": "input_text", "text": instructions}]}]
    text, _, usage, who = _check_chatgpt(openai_answer(key, body, timeout, attempts), model)
    if not structure:
        return text, usage, who
    data = json_from_text(text)
    if not isinstance(data, dict):
        raise ProviderError(502, BAD_FORMAT_CHATGPT, usage=usage)
    return restore(_strip_nulls(data), free_list), usage, who


def transcribe_chatgpt(key, audio, fmt_kind="wav", timeout=90):
    """(o texto, o uso) do que foi dito, como no transcrever do Gemini. A OpenAI cobra pelo tempo do áudio: o uso já vem em US$."""
    datum, name, kind = (audio, "fala.ogg", "audio/ogg") if fmt_kind == "ogg" else (wav(audio), "fala.wav", "audio/wav")
    brand = "correria" + uuid.uuid4().hex
    field = lambda n, v: f'--{brand}\r\nContent-Disposition: form-data; name="{n}"\r\n\r\n{v}\r\n'.encode()  # noqa: E731
    rest = field("languages[]", "pt") + field("response_format", "json") \
        + f'--{brand}\r\nContent-Disposition: form-data; name="file"; filename="{name}"\r\nContent-Type: {kind}\r\n\r\n'.encode() + datum + f"\r\n--{brand}--\r\n".encode()
    r = _with_current("chatgpt", "fala", lambda model: openai_request(key, "POST", "/audio/transcriptions", field("model", model) + rest, timeout, kind=f"multipart/form-data; boundary={brand}"))
    u = r.get("usage") if isinstance(r.get("usage"), dict) else {}
    try:
        seconds = float(u.get("seconds") or 0)
    except (TypeError, ValueError):
        seconds = 0.0
    seconds = seconds or (0.0 if fmt_kind == "ogg" else len(audio) / 32000)
    usage = {"usd": round(seconds / 60 * official_prices.extra_price("chatgpt", "fala", date.today()), 6), "modelo": speech_model("chatgpt")}
    if not isinstance(r.get("text"), str):
        raise ProviderError(502, "A OpenAI não passou a fala para texto. Tente de novo.", usage=usage)
    return r["text"].strip(), usage


# ---------------------------------------------------------------- pelo provedor escolhido
def list_items(prov, key):
    """Os modelos que a chave pode usar, como o provedor manda."""
    return OTHERS[prov].list_models(key) if prov in OTHERS else {"claude": list_claude, "chatgpt": list_chatgpt, "gemini": list_gemini}[prov](key)


def do_research(prov, key, model, question, instructions="", fmt_kind="texto"):
    """A pergunta com a busca na web: {texto, fontes, modelo, dados?, uso}."""
    if prov in OTHERS:
        raise ProviderError(400, OTHERS[prov].NO_SEARCH)
    return {"claude": search_claude, "chatgpt": search_chatgpt, "gemini": fetch}[prov](key, model, question, instructions, fmt_kind)


def generate(prov, key, model, instructions, structure=None, attachments=(), do_research=False):
    """O generate_data: (data: texto, ou o objeto quando há estrutura; uso; o modelo que respondeu)."""
    if prov in OTHERS:
        return OTHERS[prov].generate(key, model, instructions, structure, attachments, do_research)
    if prov != "gemini":
        return (generate_claude if prov == "claude" else generate_chatgpt)(key, model, instructions, structure=structure, attachments=attachments, do_research=do_research)
    data, usage = research_gemini(key, model, instructions, structure) if do_research else generate_gemini(key, model, instructions, structure=structure, attachments=attachments)
    return data, usage, model


def testar_modelo(prov, key, model):
    """O modelo escolhido no campo Modelo, num pedido de verdade bem pequeno, com o que os apps pedem (o formato, o esforço
    e, no Claude, o fallback): devolve o uso ou levanta ProviderError."""
    if prov in OTHERS:
        return OTHERS[prov].test_model(key, model)
    request, structure = "Teste do modelo: responda com ok verdadeiro.", {"ok": {"selector": {"boolean": {}}}}
    if prov in ("claude", "chatgpt"):
        return (generate_claude if prov == "claude" else generate_chatgpt)(key, model, request, structure, timeout=60, attempts=1)[1]
    return generate_gemini(key, model, request, structure, timeout=60)[1]
