"""A central do CorrerIA nos apps em Python: o Claude, o Gemini, o ChatGPT e o OpenRouter de lá nas caixas de seleção das IAs, sem a chave sair do
CorrerIA. O contrato está no contract-central.md, na skill ai-standards; os ids, os textos e os erros são os do correria.js dos apps em
Node.

O app diz onde está o arquivo (arquivo(share do app)), se a opção CorrerIA está ligada nele, a chave do correria.json dele e o id dele.
Qual pedido é uma pesquisa e quais caixas mostram o quê ficam no app.

- "gerar": {"pesquisar": true} no central.json: gerar(... pesquisar=True) pede a busca na web e vai sem anexos (com eles, a central
devolve 400). Sem isso, a IA de pesquisar é uma escolhida que saiu (Erro gone).
- "falas": {"rota", "ia": [{"id", "nome"}]}: quais passam a fala para texto; só então o pedido leva a ia escolhida. Sem o falas (um
CorrerIA antigo), só o Gemini, pelo "transcrever": {"rota", "nome"}.

opcoes(arq): as entradas das caixas de seleção, [{id, nome, imagens, central, modelo, pesquisar?}]
gerar(arq, ia, chave, app, pedido, arquivos, pesquisar=False): o pedido do ai_task.generate_data -> {data, ia, modelo, uso}
fala(arq, ia): o nome do Gemini ou do ChatGPT na fala para texto ("" sem ele)
transcrever(arq, chave, app, pcm, ia): o áudio (PCM de 16 kHz, 16 bits, mono) -> {texto, modelo, uso}"""
import base64
import http.client
import json
import math
import os
import re
import socket
import urllib.error
import urllib.request

from shared import speech_privacy

# os ids das caixas de seleção e os nomes no Uso da IA (iguais nos 8 apps)
AIS = {"correria.claude": "Claude pelo CorrerIA", "correria.gemini": "Gemini pelo CorrerIA", "correria.chatgpt": "ChatGPT pelo CorrerIA",
       "correria.openrouter": "OpenRouter pelo CorrerIA"}
GEMINI, CHATGPT = "correria.gemini", "correria.chatgpt"
SPEECHES = (GEMINI, CHATGPT)  # as que passam a fala para texto
REQUEST_MB = 20  # quanto cabe num pedido com arquivos, no CorrerIA que ainda não diz (o de agora diz, no limites do central.json)
KINDS = ("image/jpeg", "image/png", "image/webp", "image/gif", "application/pdf")
TIME = 120  # segundos: a IA pode levar um tempo para ler um PDF
_OUT, FORMAT = "{} pelo CorrerIA não respondeu. Tente de novo.", "Não deu para ler a resposta da IA. Tente de novo."
OUT_MARK = _OUT.format("A IA")
DENIED = "O CorrerIA não deixou: confira Chaves para os módulos no CorrerIA."
_NO_PROXY = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # a central fica dentro do Home Assistant


# As frases de um CorrerIA de antes do `recusado` para a IA que não quis o pedido. A chave recusada vem com 503 e não é isto
_DECLINED = re.compile(r"(?:não aceitou|recusou) o pedido|não quis responder|não devolveu resposta \((?:SAFETY|RECITATION|BLOCKLIST|PROHIBITED_CONTENT|SPII|IMAGE_SAFETY)\)")


class Err(Exception):
    """codigo: gone (a escolhida saiu do central.json ou a opção CorrerIA foi desligada), cota (429), central_negou
    (401 e 403), central_recusou (400), central_fora (502, 503, outro status, sem resposta, tempo esgotado), formato
    (200 sem data) e invalid_format (os anexos). reason e said: o motivo e a frase do CorrerIA, quando a resposta traz o motivo (o Leitor de
    página, rendered_page.py); no central_fora, o said é o que o CorrerIA contou. declined: a IA viu o pedido e não o quis (o texto ou o
    arquivo dele), e o mesmo pedido de novo não adianta."""

    def __init__(self, code, msg, reason="", said="", declined=False):
        super().__init__(msg)
        self.code, self.reason, self.said, self.declined = code, reason, said, declined


def limit_text(mb):
    return f"Pelo CorrerIA vão fotos e PDFs, até {mb} MB ao todo de cada vez."


def is_central(ident):
    return isinstance(ident, str) and ident in AIS


def file(share_app):
    """share/correria/central.json, ao lado da pasta share do app (share/<app>)."""
    return os.path.join(os.path.dirname(str(share_app).rstrip("/\\")), "correria", "central.json")


def has_left(ident):
    """A escolhida não está mais no central.json (a chave saiu do CorrerIA, ou a opção CorrerIA foi desligada aqui)."""
    return f"O {AIS.get(ident, 'CorrerIA')} não está mais disponível. Ligue em Mais › Configurações › Integrações › CorrerIA e confira as Chaves para os módulos no CorrerIA."


def wait_text(seconds):
    """45 s, 12 min, 3 h 20 min: quanto falta para o CorrerIA aceitar de novo (o espera de um 429, em segundos)."""
    try:
        n = math.ceil(float(seconds))
    except (TypeError, ValueError, OverflowError):
        return ""
    if n <= 0:
        return ""
    if n < 60:
        return f"{n} s"
    if n < 3600:
        return f"{math.ceil(n / 60)} min"
    m = (n % 3600) // 60
    return f"{n // 3600} h" + (f" {m} min" if m else "")


def _url(u):
    return u.rstrip("/") if isinstance(u, str) and re.fullmatch(r"https?://\S+", u, re.I) else ""


def _route(x):
    r = x.get("rota") if isinstance(x, dict) else None
    return r if isinstance(r, str) and re.fullmatch(r"/[A-Za-z0-9/_-]*", r) else ""


def _name(x, ident):
    return " ".join(x["nome"].split())[:60] if isinstance(x.get("nome"), str) and x["nome"].strip() else AIS[ident]


def read(file):
    """O central.json conferido: {url, ip_url, rota, ia: [{id, nome, modelo, imagens?, pesquisar?}], pesquisar?: True, falas: {id: {rota, nome, escolhe, aviso}}}, ou
    None sem o arquivo (o CorrerIA sem chave nenhuma, ou não instalado). page: a rota do Leitor de página, só com ele ligado. ia: vazia sem gerar ou sem endereço; falas: as que passam a fala
    para texto; escolhe: o pedido diz qual; aviso: para onde o áudio vai. imagens e pesquisar de cada ia só vêm False: o que aquela não faz."""
    try:
        with open(file, encoding="utf-8") as f:
            c = json.load(f)
    except (OSError, ValueError, TypeError):
        return None
    if not isinstance(c, dict):
        return None
    url, ip_url = _url(c.get("url")), _url(c.get("ip_url"))
    g = c.get("gerar") if isinstance(c.get("gerar"), dict) else {}
    route, t = _route(g), c.get("transcrever")
    ia = []
    for x in c.get("ia") if isinstance(c.get("ia"), list) and route and (url or ip_url) else []:
        if not isinstance(x, dict) or not is_central(x.get("id")) or any(y["id"] == x["id"] for y in ia):
            continue
        ia.append({"id": x["id"], "nome": _name(x, x["id"]), "modelo": x["modelo"][:80] if isinstance(x.get("modelo"), str) else "",
                   **{k: False for k in ("imagens", "pesquisar") if x.get(k) is False}})
    f = c.get("falas") if isinstance(c.get("falas"), dict) else {}
    speeches = {}
    if (url or ip_url) and _route(f):
        speeches = {x["id"]: {"rota": _route(f), "nome": _name(x, x["id"]), "escolhe": True, "aviso": speech_privacy.notice(x["id"], x.get("aviso"))}
                 for x in (f["ia"] if isinstance(f.get("ia"), list) else []) if isinstance(x, dict) and x.get("id") in SPEECHES}
    elif (url or ip_url) and _route(t):
        speeches = {GEMINI: {"rota": _route(t), "nome": _name(t, GEMINI), "escolhe": False, "aviso": speech_privacy.notice(GEMINI, t.get("aviso"))}}
    page = _route(c.get("pagina")) if url or ip_url else ""
    mb = c["limites"].get("pedido_mb") if isinstance(c.get("limites"), dict) else None
    return {"pedido_mb": mb if type(mb) is int and mb > 0 else REQUEST_MB, "url": url, "ip_url": ip_url, "rota": route, "ia": ia, "falas": speeches, **({"page": page} if page else {}), **({"pesquisar": True} if g.get("pesquisar") is True else {})}


def options(file):
    """As IAs do CorrerIA para as caixas de seleção, ao lado das tarefas de IA do Home Assistant: só o que o central.json lista. Quem chama
    confere antes a opção CorrerIA do app (desligada: arq None, nada). pesquisar: True quando a caixa de pesquisar do app também as
    mostra."""
    c = read(file) if file else None
    search = bool((c or {}).get("pesquisar"))
    return [{"id": x["id"], "nome": x["nome"], "imagens": x.get("imagens", True), "central": True, "modelo": x["modelo"], **({"pesquisar": True} if search and x.get("pesquisar", True) else {})}
            for x in (c or {}).get("ia", [])]


def attachments(files, mb=REQUEST_MB):
    """Os arquivos de um pedido, [(conteúdo, mime)] ou [(conteúdo, mime, nome)] (o conteúdo em bytes ou em base64, com ou sem o começo
    data:…;base64,), como a central recebe: [{nome, tipo, base64}], conferidos."""
    item_list = list(files or [])
    exit_, total = [], 0
    for i, a in enumerate(item_list):
        content = a[0]
        kind = str(a[1] if len(a) > 1 and a[1] else "image/jpeg").lower()
        if kind not in KINDS:
            raise Err("invalid_format", limit_text(mb))
        if isinstance(content, (bytes, bytearray)):
            b64, total = base64.b64encode(bytes(content)).decode("ascii"), total + len(content)
        else:
            b64 = re.sub(r"\s+", "", re.sub(r"^data:[^,]*,", "", str(content or "")))
            total += len(b64) * 3 // 4
        ext = "pdf" if kind == "application/pdf" else kind[6:].replace("jpeg", "jpg")
        name = " ".join(str(a[2] if len(a) > 2 and a[2] else "").split())[:80] or f"arquivo-{i + 1}.{ext}"
        exit_.append({"nome": name, "tipo": kind, "base64": b64})
    if total > mb * 1024 * 1024:
        raise Err("invalid_format", limit_text(mb))
    return exit_


def _number(v):
    try:
        n = float(v)
    except (TypeError, ValueError):
        return 0
    return n if math.isfinite(n) and n > 0 else 0


def _usage(u):
    """{entrada, saida, custo_usd} da resposta, em números (0 quando falta), e o precos_de (o mês da tabela de preços do
     CorrerIA, «2026-11») quando vem e vale."""
    u = u if isinstance(u, dict) else {}
    out = {"entrada": round(_number(u.get("entrada"))), "saida": round(_number(u.get("saida"))), "custo_usd": _number(u.get("custo_usd"))}
    if isinstance(u.get("precos_de"), str) and re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])", u["precos_de"]):
        out["precos_de"] = u["precos_de"]
    return out


def _timed_out(e):
    r = getattr(e, "reason", e)
    return isinstance(r, (TimeoutError, socket.timeout)) or "timed out" in str(r)


def patience(file, seconds):
    """Quanto esperar a IA: o tempo daquele pedido ou, se for maior, o que a casa escolheu no CorrerIA (Esperar a IA por até), com a folga da volta. file: o
    central.json; a escolha mora ao lado, no casa.json, e vale também para a IA do Home Assistant."""
    try:
        with open(os.path.join(os.path.dirname(str(file)), "casa.json"), encoding="utf-8") as f:
            minutes = json.load(f).get("ia_espera")
    except (OSError, ValueError, AttributeError):
        return seconds
    return max(seconds, minutes * 60 + 30) if type(minutes) is int and 0 < minutes <= 15 else seconds


def generate(file, ia, key, app, request, files=(), timeout=TIME, log=None, do_research=False):
    """Um pedido à central -> {data, ia, modelo, uso: {entrada, saida, custo_usd}}. pedido: o mesmo do ai_task.generate_data ({task_name,
    instructions, structure?}); arquivos: os de anexos. arq None: a opção CorrerIA desligada no app. pesquisar: com a busca na web, sem
    os arquivos. Nunca outra IA no lugar da escolhida: o que falha é um Erro, com o texto para a pessoa."""
    c = read(file) if file else None
    if not c or not any(x["id"] == ia for x in c["ia"]) or (do_research and not c.get("pesquisar")):
        raise Err("gone", has_left(ia))
    body = {"ia": ia, "task_name": str(request.get("task_name") or ""), "instructions": str(request.get("instructions") or "")}
    if request.get("structure"):
        body["structure"] = request["structure"]
    if do_research:  # GerencIA: a busca na web do Claude e do ChatGPT ou a Busca do Google do Gemini; anexos não vão junto
        body["pesquisar"] = True
    item_list = [] if do_research else attachments(files, c["pedido_mb"])
    if item_list:
        body["anexos"] = item_list
    out = _ask_for(c, c["rota"], body, key, app, patience(file, timeout), log)
    if "data" not in out:
        raise Err("formato", FORMAT)
    return {"data": out["data"], "ia": out["ia"] if isinstance(out.get("ia"), str) else ia,
            "modelo": out["modelo"] if isinstance(out.get("modelo"), str) else "", "uso": _usage(out.get("uso"))}


def speech(file, ia=GEMINI):
    """O nome do Gemini ou do ChatGPT do CorrerIA para a lista da fala para texto, ou "" sem ele. Quem chama confere antes a
    opção CorrerIA do app (desligada: arq None)."""
    c = read(file) if file else None
    return c["falas"][ia]["nome"] if c and ia in c["falas"] else ""


def with_notice(file, options, field="aviso"):
    """A lista da fala para texto, com a frase de para onde o áudio vai nas que são do CorrerIA."""
    speeches = (read(file) or {}).get("falas") or {}
    return [{**o, field: speeches[o["id"]]["aviso"]} if o["id"] in speeches else o for o in options]


def transcribe(file, key, app, pcm, ia=GEMINI, timeout=TIME, log=None):
    """Falar pelo Gemini ou pelo ChatGPT do CorrerIA: o áudio (PCM cru de 16 kHz, 16 bits, mono) em texto -> {texto, modelo, uso}, com o texto ""
    quando não deu para entender. Os erros são os do gerar."""
    c, who = read(file) if file else None, "O " + AIS[ia].split()[0]
    f = c["falas"].get(ia) if c else None
    if not f:
        raise Err("gone", has_left(ia))
    body = {"audio": base64.b64encode(bytes(pcm)).decode("ascii"), **({"ia": ia} if f["escolhe"] else {})}
    out = _ask_for(c, f["rota"], body, key, app, patience(file, timeout), log, who)
    if not isinstance(out.get("texto"), str):
        raise Err("formato", FORMAT)
    return {"texto": out["texto"].strip(), "modelo": out["modelo"] if isinstance(out.get("modelo"), str) else "", "uso": _usage(out.get("uso"))}


def _ask_for(c, route, body, key, app, timeout, log, who="A IA"):
    """POST <url><rota> (o ip_url só quando o url não atende; num tempo esgotado, não: o CorrerIA pode já estar gerando) ->
    o que veio com o 200, um dicionário. O log diz o status e o erro do CorrerIA, nunca a chave."""
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    hdr = {"Authorization": "Bearer " + str(key or ""), "X-App": str(app), "Content-Type": "application/json"}
    status, resp, after, failure = None, b"", None, None
    for base in dict.fromkeys(b for b in (c["url"], c["ip_url"]) if b):
        try:
            with _NO_PROXY.open(urllib.request.Request(base + route, data=data, method="POST", headers=hdr), timeout=timeout) as r:
                status, resp = r.status, r.read()
            break
        except urllib.error.HTTPError as e:
            status, after = e.code, e.headers.get("Retry-After")
            try:
                resp = e.read()
            except (http.client.HTTPException, OSError):
                resp = b""  # a explicação veio cortada: fica só o código
            finally:
                e.close()
            break
        except (urllib.error.URLError, http.client.HTTPException, OSError) as e:
            failure = e
            if _timed_out(e) or isinstance(e, http.client.IncompleteRead):
                break  # já foi pedido (ou respondido, e a resposta veio cortada): pelo outro endereço, não
    if status is None:
        if log:
            log(f"CorrerIA: a central não respondeu ({failure})")
        raise Err("central_fora", _OUT.format(who))
    try:
        out = json.loads(resp.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        out = None
    out = out if isinstance(out, dict) else {}
    if status == 200:
        return out
    error = re.sub(r"[.!]+$", "", " ".join(out["erro"].split()))[:200] if isinstance(out.get("erro"), str) else ""
    if log:
        log(f"CorrerIA: a central respondeu {status}" + (f" ({error})" if error else ""))
    if isinstance(out.get("motivo"), str):
        raise Err("page", error, out["motivo"][:20], error)
    if status == 429:
        when = wait_text(out["espera"] if out.get("espera") is not None else after)
        raise Err("cota", f"O limite do dia no CorrerIA acabou. Tente de novo {'em ' + when if when else 'mais tarde'}.")
    if status in (401, 403):
        raise Err("central_negou", DENIED)
    if status == 400:
        raise Err("central_recusou", f"O CorrerIA recusou o pedido{': ' + error if error else ''}.")
    declined = out["recusado"] if isinstance(out.get("recusado"), bool) else status == 502 and bool(_DECLINED.search(error))
    raise Err("central_fora", _OUT.format(who), said=error, declined=declined)
