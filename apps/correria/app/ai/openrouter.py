"""O OpenRouter: um endereço só para os modelos de muitas empresas, no formato da OpenAI (POST /chat/completions). Daqui saem os grátis; os
pagos, só com a opção do cartão ligada. Conferido em openrouter.ai/docs, dezembro de 2026.

- Todo pedido leva data_collection: deny: só vai para a empresa que não guarda nem treina com o que a pessoa escreve. O modelo grátis que só
existe em troca disso responde 404.
- Nada que gasta crédito num modelo grátis é pedido: nem a pesquisa na internet, nem a leitura de PDF.
- Os grátis têm limite por minuto e por dia: os da conta vêm na resposta dele (o GET /key e o cabeçalho da recusa). Sem ela, valem os da tabela (openrouter_limits.py).
  O dia vira à meia-noite de Londres.
- O limite do dia é o único erro que passa para outra IA, e só se a pessoa deixou (fallback).

A conversa com as ferramentas dos apps é do openrouter_chat.py. O provider_apis.py acha este arquivo pelo OTHERS."""
import http.client
import json
import math
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import date, datetime

from ai import answer_care, openrouter_limits, provider_apis as P
from services.number_options import patience
from shared import api_versions, key_domains
from shared.live_tables import bundled

API = os.environ.get("CORRERIA_OPENROUTER_API") or "https://openrouter.ai/api/{v}"  # a versão vem da tabela (shared/api_versions.py); os testes trocam por um OpenRouter de mentira
LIMITS = openrouter_limits.LIMITS
FREE = ""  # o que escolhe um grátis para cada pedido, e só cai em outro grátis: vem da tabela (use_table)
MODELS = []  # [(FREE, "Grátis automático")]
PRIVACY = {"data_collection": "deny"}
DAY_WAIT = 120  # segundos: o limite que só volta depois disso é o do dia, não o do minuto
RETRY = {408, 500, 502, 503, 504}
PLACE = "Configurações › Integrações › OpenRouter"
NO_SEARCH = "O OpenRouter não pesquisa na internet. Escolha outra IA em Configurações › Integrações › IA › Para pesquisar na internet."
NO_PDF = "O OpenRouter não lê PDF. Escolha outra IA em Configurações › Integrações › IA › Para ler fotos e PDFs."
REFUSED = "O modelo do OpenRouter não quis responder a este pedido."
BAD_FORMAT = "O modelo do OpenRouter respondeu fora do formato pedido, também na segunda tentativa."


class OpenRouterError(P.ProviderError):
    """plain: a frase vai para a pessoa como está. limit: "day" (o dos grátis acabou), "minute", "model" (a empresa dele está cheia) ou
    "credit". cap: quantos pedidos o limite dá, quando ele diz."""
    plain = True

    def __init__(self, status, msg, limit="", cap=0, **kw):
        super().__init__(status, msg, **kw)
        self.limit, self.cap = limit, cap


def use_table(data):
    global FREE
    LIMITS.update(data)
    FREE = data["automatico"]
    MODELS[:] = [(FREE, "Grátis automático")]


use_table(bundled(openrouter_limits.TABLE))


def is_free(model):
    return model == FREE or str(model or "").endswith(":free")


def reset_text(timestamp, now=None):
    """hoje às 21:00 · amanhã às 21:00: quando o dia dos grátis recomeça, na hora da casa."""
    when, today = datetime.fromtimestamp(timestamp), datetime.fromtimestamp(now if now is not None else time.time()).date()
    return f"{'hoje' if when.date() == today else 'amanhã'} às {when:%H:%M}"


def next_utc_day(now):
    """O começo do próximo dia de Londres (UTC), em segundos."""
    return (int(now) // 86400 + 1) * 86400


class DayUsage:
    """Os pedidos grátis de hoje, como o OpenRouter conta (GET /key): valem para a conta inteira, também fora do CorrerIA. Só na memória."""

    def __init__(self, now=time.time):
        self.now, self.lock = now, threading.Lock()
        self.clear()

    def clear(self):
        self.used, self.limit, self.day, self.asked_at, self.per_minute = 0, 0, 0, None, 0  # limit 0: não há o que mostrar

    def _today(self):
        return int(self.now()) // 86400

    def _used_today(self):
        return self.used if self.day == self._today() else 0

    def save(self, info):
        """O que veio do GET /key. Sem o número, a conta que nunca comprou crédito fica com o da tabela e com o que se contou aqui; as outras, sem nenhum."""
        d = info.get("free_model_daily_requests")
        good = isinstance(d, dict) and all(isinstance(d.get(k), int) for k in ("used", "limit"))
        with self.lock:
            if good:
                self.used, self.limit, self.day = max(0, d["used"]), max(0, d["limit"]), self._today()
            else:
                self.used, self.limit, self.day = (self._used_today(), LIMITS["por_dia"], self._today()) if info.get("is_free_tier") is True else (0, 0, 0)
            self.asked_at = self.now()

    def add(self, full=False, cap=0):
        """Mais um pedido grátis saiu; full: o OpenRouter respondeu que o limite de hoje acabou, e cap é ele, quando veio na resposta."""
        with self.lock:
            used = self._used_today() + 1
            self.limit = cap if full and cap else self.limit
            self.used, self.day = max(used, self.limit) if full else used, self._today()

    def ask(self, seconds):
        """Está na hora de ler de novo? O sim já conta como lido: a leitura que falha espera a próxima vez."""
        with self.lock:
            due = self.asked_at is None or not 0 <= self.now() - self.asked_at < seconds
            if due:
                self.asked_at = self.now()
            return due

    def show(self):
        """{usados, limite, vira: a hora em que recomeça, minuto: quantos por minuto}; None: não veio, ou a conta não tem esse limite."""
        with self.lock:
            if not self.limit:
                return None
            return {"usados": min(self._used_today(), self.limit), "limite": self.limit, "vira": f"{datetime.fromtimestamp(next_utc_day(self.now())):%H:%M}", "minuto": self.per_minute or LIMITS["por_minuto"]}


DAY = DayUsage()


def _number(v):
    try:
        n = float(v)
    except (TypeError, ValueError):
        return None
    return n if math.isfinite(n) else None


def _limit_error(message, headers, meta, detail, code, free):
    """O 429. O do OpenRouter diz quando volta (X-RateLimit-Reset, em milésimos de segundo); sem isso, quem está cheia é a empresa do modelo."""
    inside = meta["headers"] if isinstance(meta.get("headers"), dict) else {}
    reset, now = _number(headers.get("x-ratelimit-reset") or inside.get("X-RateLimit-Reset")), time.time()
    cap = max(0, int(_number(headers.get("x-ratelimit-limit") or inside.get("X-RateLimit-Limit")) or 0))
    wait = max(1, math.ceil(reset / 1000 - now)) if reset else 0
    if wait > DAY_WAIT or not reset and "per-day" in message:
        end = now + wait if wait else next_utc_day(now)
        return OpenRouterError(429, f"O limite de pedidos grátis do OpenRouter acabou. Recomeça {reset_text(end, now)}.", "day", cap, waits=math.ceil(end - now), technical=detail, code=code)
    if reset or "per-min" in message:
        DAY.per_minute = cap if free and cap else DAY.per_minute
        text = f"O OpenRouter aceita {cap or LIMITS['por_minuto']} pedidos grátis por minuto." if free else "O OpenRouter recebeu pedidos demais de uma vez."
        return OpenRouterError(429, text + " Espere um minuto e tente de novo.", "minute", cap, waits=wait or 60, technical=detail, code=code)
    return OpenRouterError(429, "Esse modelo está cheio agora. Tente de novo daqui a pouco ou escolha outro no cartão OpenRouter.", "model",
                           waits=math.ceil(_number(headers.get("retry-after")) or 60), technical=detail, code=code)


def error_from(code, body, headers=None, model=""):
    """A recusa do OpenRouter com a frase para a pessoa; o que ele disse fica no registro e no Uso da IA."""
    err, headers = P._read_error(body), {k.lower(): v for k, v in (headers or {}).items()}
    meta = err["metadata"] if isinstance(err.get("metadata"), dict) else {}
    message = " ".join(str(err.get("message") or "").split())[:200]
    detail = f"O OpenRouter recusou o pedido ({code}): {message}".rstrip(": ")
    make = lambda status, msg, limit="", declined=False: OpenRouterError(status, msg, limit, technical=detail, code=code, declined=declined)  # noqa: E731
    if code == 429:
        return _limit_error(message, headers, meta, detail, code, is_free(model))
    if code == 401:
        return make(503, f"O OpenRouter recusou a chave: confira em {PLACE}.")
    if code == 402:
        return make(503, "O saldo da sua conta no OpenRouter está negativo, e isso para até os modelos grátis. Ponha crédito em openrouter.ai/credits." if is_free(model)
                    else "Acabou o crédito da sua conta no OpenRouter. Ponha mais em openrouter.ai/credits ou escolha um modelo grátis.", "credit")
    if code == 403:
        return make(502, "O limite de gasto da chave do OpenRouter acabou: mude em openrouter.ai/keys." if meta.get("limit_source") else REFUSED if meta.get("reasons")
                    else "As regras da sua conta no OpenRouter barraram este pedido.", declined=bool(meta.get("reasons")))
    if code == 404 or code == 400 and "valid model" in message:
        return OpenRouterError(502, "Nenhuma empresa oferece esse modelo agora sem guardar ou treinar com o que você escreve.", technical=detail, code=404,
                               declined="image input" in message)  # o modelo não lê fotos: a mesma foto não passa
    if 400 <= code < 500 and code != 408:
        too_long = "context_length" in str(meta.get("error_type")) or "context length" in message
        return make(502, "O pedido ficou grande demais para esse modelo. Escolha outro no cartão OpenRouter." if too_long else "O OpenRouter não aceitou o pedido.", declined=True)
    return make(503, "O modelo do OpenRouter está fora do ar agora. Tente de novo daqui a pouco.")


def request(key, method, path, body=None, timeout=20, model=""):
    """Um pedido ao OpenRouter, uma vez só. O erro também pode vir com o 200, dentro da resposta."""
    if not key:
        raise OpenRouterError(503, f"Falta a chave do OpenRouter em {PLACE}.")
    data = json.dumps(body, ensure_ascii=False).encode() if body is not None else None
    req = urllib.request.Request(api_versions.address("openrouter", API) + path, data=data, method=method, headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    try:
        with key_domains.open_with_key("openrouter", req, timeout=patience(timeout)) as r:
            v = json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        raw = b""
        try:
            raw = e.read()
        except (http.client.HTTPException, OSError):
            pass  # a recusa chegou cortada: vale só o número dela
        finally:
            e.close()
        raise error_from(e.code, raw, e.headers, model) from None
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError):
        raise OpenRouterError(503, "O OpenRouter não respondeu agora.") from None
    v = v if isinstance(v, dict) else {}
    failed = v.get("error") or next(iter(P._items(v.get("choices"))), {}).get("error")  # caiu antes de responder ou no meio da resposta
    if isinstance(failed, dict):
        raise error_from(int(_number(failed.get("code")) or 502), json.dumps({"error": failed}), model=model)
    return v


def check_key(key):
    """O Salvar e testar: a chave vale? Não gasta nenhum dos pedidos do dia, e traz quantos já foram."""
    info = request(key, "GET", "/key").get("data")
    info = info if isinstance(info, dict) else {}
    if info.get("is_management_key") is True:
        raise OpenRouterError(503, "Essa chave só administra a conta. Crie uma chave comum em openrouter.ai/keys.")
    DAY.save(info)


def list_models(key):
    """Os modelos que a chave pode usar, já sem os que as escolhas de privacidade da conta tiram."""
    return P._items(request(key, "GET", "/models/user").get("data"))


def is_up(key, model):
    return any(m.get("id") == model for m in list_models(key))


def chat(key, model, messages, tools=None, timeout=150, retries=1, testing=False):
    """Todo /chat/completions passa por aqui. A tentativa recusada também pode contar no dia: só a queda da empresa do modelo tenta de novo,
    uma vez. No automático, a segunda tentativa vai para outro modelo; por isso o 404 dele também tenta. testing: quem testa um modelo
    já trata o 404 dele, sem ler a lista de novo (o que gastaria mais pedidos)."""
    body = {"model": model, "messages": messages, "max_tokens": P.max_tokens(), "reasoning": {"effort": answer_care.CARES[answer_care.care()][1]}, "provider": dict(PRIVACY)}
    if tools:
        body["tools"] = tools
    for attempt in range(retries + 1):
        try:
            answer = request(key, "POST", "/chat/completions", body, timeout, model)
        except OpenRouterError as e:
            if is_free(model) and e.code:
                DAY.add(full=e.limit == "day", cap=e.cap)
            again = e.limit == "model" or e.code in RETRY or e.code == 404 and model == FREE
            if again and attempt < retries:
                P.snooze(min(30, max(2, e.waits if e.waits < 60 else 2)))
                continue
            if e.code == 404 and model != FREE and not testing:
                P.on_disappear("openrouter")
            raise
        if is_free(model):
            DAY.add()
        return answer
    raise OpenRouterError(503, "O OpenRouter não respondeu agora.")  # pragma: no cover (o laço sempre devolve ou levanta)


def usage(answer, model):
    """Os tokens e o custo de uma resposta. O custo é o que o OpenRouter cobrou (zero nos grátis), nunca uma conta daqui."""
    u = answer["usage"] if isinstance(answer.get("usage"), dict) else {}
    details = u["prompt_tokens_details"] if isinstance(u.get("prompt_tokens_details"), dict) else {}
    cached, cost = int(details.get("cached_tokens") or 0), _number(u.get("cost"))
    out = {"entrada": max(0, int(u.get("prompt_tokens") or 0) - cached), "saida": int(u.get("completion_tokens") or 0), "cache_lida": cached,
           "modelo": str(answer.get("model") or model)}
    if cost is not None or is_free(model):
        out["usd"] = round(cost or 0.0, 6)
    return out


def read_answer(answer):
    """(o texto, os pedidos de ferramenta, por que parou) da primeira escolha."""
    choice = next(iter(P._items(answer.get("choices"))), {})
    message = choice["message"] if isinstance(choice.get("message"), dict) else {}
    content = message.get("content")
    if isinstance(content, list):
        content = "".join(str(p.get("text") or "") for p in P._items(content))
    stop = "content_filter" if message.get("refusal") else str(choice.get("finish_reason") or "")
    return str(content or "").strip(), P._items(message.get("tool_calls")), stop


def _sum(a, b):
    out = dict(b, **{k: a.get(k, 0) + b.get(k, 0) for k in ("entrada", "saida", "cache_lida")})
    if "usd" in a or "usd" in b:
        out["usd"] = round(a.get("usd", 0.0) + b.get("usd", 0.0), 6)
    return out


def generate(key, model, instructions, structure=None, attachments=(), search=False, timeout=150, retries=1, testing=False):
    """O generate_data pelo OpenRouter: (data: texto, ou o objeto quando há estrutura; uso; o modelo que respondeu). O formato vai escrito no
    pedido, porque nem todo grátis aceita o formato à parte; a resposta torta tenta de novo, uma vez."""
    if search:
        raise OpenRouterError(400, NO_SEARCH)
    if any(a["tipo"] == "application/pdf" for a in attachments or []):
        raise OpenRouterError(400, NO_PDF)
    schema, loose = P.schema(structure) if structure else ({"required": []}, [])
    if structure:
        instructions = P._in_text(instructions, schema)
    images = [{"type": "image_url", "image_url": {"url": f"data:{a['tipo']};base64,{a['base64']}"}} for a in attachments or []]
    content, spent = [{"type": "text", "text": instructions}, *images] if images else instructions, {}
    for _ in range(2):
        try:
            answer = chat(key, model, [{"role": "user", "content": content}], timeout=timeout, retries=retries, testing=testing)
        except OpenRouterError as e:
            e.usage = spent
            raise
        spent = _sum(spent, usage(answer, model))
        text, _, stop = read_answer(answer)
        if stop == "content_filter":
            raise OpenRouterError(502, REFUSED, usage=spent, declined=True)
        if stop == "length":
            raise OpenRouterError(502, "A resposta do modelo do OpenRouter ficou grande demais e foi cortada.", usage=spent)
        data = P.json_from_text(text) if structure else text
        if data and (not structure or isinstance(data, dict) and set(schema["required"]) <= set(data)):
            return P.restore(data, loose) if structure else data, spent, spent["modelo"]
    raise OpenRouterError(502, BAD_FORMAT, usage=spent)


def test_model(key, model):
    """O modelo escolhido no campo Modelo, num pedido de verdade bem pequeno: conta como um dos pedidos do dia."""
    return generate(key, model, "Teste do modelo: responda com ok verdadeiro.", {"ok": {"required": True, "selector": {"boolean": {}}}}, timeout=60, retries=0, testing=True)[1]


def is_model_id(model):
    """O id tem o formato do OpenRouter: empresa/modelo, com o :free no fim nos grátis."""
    return isinstance(model, str) and re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,60}/[a-z0-9][a-z0-9._-]{0,90}(?::[a-z]{1,12})?", model) is not None


def name_from_id(model):
    return MODELS[0][1] if model == FREE else re.sub(r":free$", "", str(model)).split("/")[-1]


def _price_per_million(m):
    """[entrada, saída] em US$ por milhão de tokens: a lista traz o preço de um token, em texto."""
    p = m["pricing"] if isinstance(m.get("pricing"), dict) else {}
    return [round((_number(p.get(k)) or 0) * 1e6, 4) for k in ("prompt", "completion")]


def read_models(raw, today=None):
    """(a lista do campo: o automático, os grátis e os pagos; tudo o que responde). Só entram os que usam ferramentas e respondem em texto. O
    apelido (~z-ai/glm-latest) é outro nome de um que já está na lista."""
    today, good = (today or date.today()).isoformat(), [m for m in raw if is_model_id(m.get("id"))]
    out = []
    for m in good:
        i, arch = m["id"], m["architecture"] if isinstance(m.get("architecture"), dict) else {}
        if not is_free(i) and (":" in i or i.startswith("openrouter/")):  # as variantes e os que escolhem sozinhos entre os pagos
            continue
        if "tools" not in (m.get("supported_parameters") or []) or "text" not in (arch.get("output_modalities") or []) or str(m.get("expiration_date") or "9") <= today:
            continue
        name = " ".join(re.sub(r"\(free\)\s*$", "", str(m.get("name") or "")).split())[:60]
        out.append({"id": i, "nome": MODELS[0][1] if i == FREE else name or name_from_id(i), **({"fotos": True} if "image" in (arch.get("input_modalities") or []) else {}),
                    **({} if is_free(i) else {"pago": True, "preco": _price_per_million(m)})})
    out.sort(key=lambda x: (x["id"] != FREE, bool(x.get("pago")), x["nome"].lower()))
    return out, [m["id"] for m in good]


def fallback(cfg, error):
    """A outra IA que a pessoa deixou responder quando o limite do dia acaba; "" se ela não deixou, se a chave saiu ou se o erro é outro."""
    other = cfg.get("openrouter_reserva") or ""
    if getattr(error, "limit", "") != "day" or not other:
        return ""
    return other if other == "ha" or cfg.get(f"{other}_chave") else ""


# o provider_apis.py (listar, gerar…) chama este arquivo pelo nome da IA, sem conhecer nada dele
P.OTHERS["openrouter"] = sys.modules[__name__]
