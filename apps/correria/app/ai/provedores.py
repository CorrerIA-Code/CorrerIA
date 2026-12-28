"""(; «tem que ter como configurar os dois e em todos os apps… lá nas caixas
de seleção das IAs»; «o correria seja a central dessa configuração»): as IAs chamadas direto, sem o Home Assistant no
meio, com as chaves que ficam só no /data do CorrerIA (config.json, 600). Só biblioteca padrão (urllib).

- Gemini (Google AI Studio): os vetores de sentido (batchEmbedContents), a pergunta com a Busca do Google (generateContent
  com google_search; as fontes do groundingMetadata), o gerar (generateContent, com responseSchema quando há estrutura) e a
  fala em texto (interactions, com o Gemini Transcribe).
- Claude (Anthropic): o gerar (POST /v1/messages, com output_config.format quando há estrutura) e o teste da chave, que
  também traz a lista de modelos (GET /v1/models). Nada de temperature, top_p nem top_k (a versão 2026-10-21 recusa); o
  effort vai sempre escrito; sem o thinking (o adaptativo é o padrão). Todos levam o fallback do servidor (fallbacks:
  default), e a resposta diz qual modelo respondeu.
- ChatGPT: o gerar, com fotos e
  PDFs, a busca na web e o formato (POST /v1/responses, com text.format), a fala em texto (/v1/audio/transcriptions) e a lista
  de modelos, que é também o teste da chave. store: false em todo pedido: a OpenAI não guarda a conversa.
- Os modelos: o que cada chave pode usar vem do Google, da Anthropic e da OpenAI (listar_gemini, listar_claude e
  listar_chatgpt); quem escolhe o que aparece no campo Modelo é o modelos.py.

Nenhum texto sai sem o limpar: o IMEI, o número de série e o telefone viram «[…]» (o áudio da fala vai como veio). Os preços (US$ por milhão de
tokens) ficam num lugar só, o PRECOS, com a data de quando foram conferidos."""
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

# os testes trocam os três: por um Google, uma Anthropic e uma OpenAI de mentira ou, pelo ambiente, por um endereço que não responde
GEMINI_API = os.environ.get("CORRERIA_GEMINI_API") or "https://generativelanguage.googleapis.com/v1beta"
CLAUDE_API = os.environ.get("CORRERIA_CLAUDE_API") or "https://api.anthropic.com"
OPENAI_API = os.environ.get("CORRERIA_OPENAI_API") or "https://api.openai.com"
dormir = time.sleep  # a espera entre as tentativas (os testes trocam)


def ao_sumir(prov):
    """Um pedido respondeu que o modelo não existe (404); o servidor troca esta função pela que lê a lista de novo."""


# ---------------------------------------------------------------- os modelos (a escolha de cada chave): a lista vem do Google e da Anthropic
# (modelos.py). Estas ficam para a ordem, os nomes e a casa sem internet; o padrão é o de uma chave nova. Gemini (aistudio.google.com/docs/models,
# dezembro de 2026)
GEMINI_MODELOS = (("gemini-helium", "Gemini Helium"), ("gemini-4-neon", "Gemini 4 Neon"), ("gemini-4-carbon", "Gemini 4 Carbon"),
                  ("gemini-3.8-flash", "Gemini 3.8 Flash"), ("gemini-3.5-flash-lite", "Gemini 3.5 Flash-Lite"))
GEMINI_PADRAO = "gemini-helium"
# os vetores: o gemini-embedding-001 aceita o taskType (o gemini-embedding-2 pede a tarefa escrita no texto); 768 dimensões
VETOR_MODELO = "gemini-embedding-001"
DIM = 768
TIPOS_VETOR = ("SEMANTIC_SIMILARITY", "RETRIEVAL_QUERY", "RETRIEVAL_DOCUMENT")
# Claude: os ids exatos, sem data no fim (platform.claude.com, dezembro de 2026)
CLAUDE_MODELOS = (("claude-fable-5-2", "Claude Fable 5.2"), ("claude-opus-5-6", "Claude Opus 5.6"), ("claude-sonnet-5-6", "Claude Sonnet 5.6"),
                  ("claude-haiku-5-5", "Claude Haiku 5.5"))
CLAUDE_PADRAO = "claude-opus-5-6"
# ChatGPT (developers.openai.com/api/docs/models, dezembro de 2026)
CHATGPT_MODELOS = (("gpt-6.3-astra", "GPT-6.3 Astra"), ("gpt-6.2-sol", "GPT-6.2 Sol"), ("gpt-6.1-terra", "GPT-6.1 Terra"), ("gpt-6-luna", "GPT-6 Luna"))
CHATGPT_PADRAO = "gpt-6.2-sol"
# A etiqueta Melhor custo-benefício da lista de modelos, um indicado por provedor, a partir de cada dia. A regra, revista a cada versão do app: a
# nota do Artificial Analysis no nível de esforço que o app usa (o médio) contra o preço da tabela PRECOS; quem tira menos da metade da nota do
# melhor não entra (o Haiku 5.5 e o GPT-6 Luna); na dúvida entre dois, o padrão de cima. O 3.8 Flash passa para o Helium no dia em que os dois passam
# a custar o mesmo (PRECOS_2027). A etiqueta não muda o modelo de uma chave nova
INDICADOS = {"claude": ((date(2026, 12, 1), "claude-sonnet-5-6"),),
             "gemini": ((date(2026, 12, 1), "gemini-3.8-flash"), (date(2027, 1, 1), "gemini-helium")),
             "chatgpt": ((date(2026, 12, 1), "gpt-6.1-terra"),)}
CLAUDE_VERSAO = "2026-10-21"
FALLBACK_BETA = "server-side-fallback-2026-07-01"
MAX_TOKENS = 16000
ESFORCO = "medium"  # o effort do Claude e do ChatGPT e o thinkingLevel do Gemini
PAGINAS = 10        # as listas de modelos vêm de mil em mil; mais que isso, algo está errado


def sem_data(modelo):
    """O id sem a data do fim (claude-haiku-4-5-20251001 → claude-haiku-4-5; gpt-6.2-sol-2026-11-17 → gpt-6.2-sol)."""
    return re.sub(r"-\d{4}-?\d{2}-?\d{2}$", "", str(modelo or ""))


def provedor(modelo):
    """De quem é o modelo, pelo id; "" quando não é de nenhum dos três (os embeddings e a fala do Google começam por gemini)."""
    m = str(modelo or "").lower()
    return next((prov for comeco, prov in (("claude", "claude"), ("gemini", "gemini"), ("gpt-", "chatgpt")) if m.startswith(comeco)), "")


def indicado(prov, dia=None):
    """O modelo do melhor custo-benefício neste dia (com o relógio do aparelho atrasado, o primeiro)."""
    dia = dia or date.today()
    return next((m for desde, m in reversed(INDICADOS[prov]) if dia >= desde), INDICADOS[prov][0][1])


# ---------------------------------------------------------------- os preços (preços de 2026-12)
PRECOS_DE = "2026-12"
# US$ por milhão de tokens: (entrada, saída, cache lido, cache gravado de 5 min). Claude: platform.claude.com (o cache
# gravado é 1,25 × a entrada), com os modelos que respondem no lugar do escolhido (o fallback). Gemini:
# aistudio.google.com/docs/models (a saída conta o pensamento; o cache do Gemini vem dentro da entrada e é cobrado como ela,
# uma estimativa por cima). ChatGPT: developers.openai.com/api/docs/pricing (o cache gravado é o de 30 min). As listas de modelos não trazem o preço: o que não está aqui conta os tokens, e o Uso da IA diz
# que o custo dele não está somado
PRECOS = {
    "claude-fable-5-2": (8.00, 40.00, 0.20, 10.00),
    "claude-mythos-5-2": (8.00, 40.00, 0.20, 10.00),
    "claude-fable-5-1": (10.00, 50.00, 0.25, 12.50),
    "claude-opus-5-6": (4.00, 20.00, 0.20, 5.00),
    "claude-opus-5-5": (4.00, 20.00, 0.20, 5.00),
    "claude-opus-5": (5.00, 25.00, 0.50, 6.25),
    "claude-opus-4-8": (5.00, 25.00, 0.50, 6.25),
    "claude-opus-4-7": (5.00, 25.00, 0.50, 6.25),
    "claude-opus-4-6": (5.00, 25.00, 0.50, 6.25),
    "claude-sonnet-5-6": (2.00, 10.00, 0.10, 2.50),
    "claude-sonnet-5-5": (2.00, 10.00, 0.10, 2.50),
    "claude-sonnet-5": (2.00, 10.00, 0.20, 2.50),
    "claude-sonnet-4-6": (3.00, 15.00, 0.30, 3.75),
    "claude-haiku-5-5": (0.10, 0.50, 0.01, 0.125),
    "claude-haiku-4-5": (1.00, 5.00, 0.10, 1.25),
    "gemini-helium": (1.50, 7.50, 0.0, 0.0),
    "gemini-4-neon": (3.00, 15.00, 0.0, 0.0),
    "gemini-4-carbon": (4.00, 20.00, 0.0, 0.0),
    "gemini-4-hydrogen": (1.50, 7.50, 0.0, 0.0),
    "gemini-3.8-flash": (0.75, 3.75, 0.0, 0.0),
    "gemini-3.5-flash-lite": (0.30, 2.50, 0.0, 0.0),
    "gemini-embedding-001": (0.15, 0.0, 0.0, 0.0),
    "gemini-transcribe-1": (1.25, 7.50, 0.0, 0.0),
    "gpt-6.3-astra": (8.00, 40.00, 0.40, 10.00),
    "gpt-6.2-astra": (8.00, 40.00, 0.40, 10.00),
    "gpt-6-astra": (10.00, 50.00, 1.00, 12.50),
    "gpt-6.2-sol": (2.00, 10.00, 0.10, 2.50),
    "gpt-6.1-sol": (2.00, 10.00, 0.10, 2.50),
    "gpt-6-sol": (2.00, 10.00, 0.20, 2.50),
    "gpt-5.6-sol": (5.00, 30.00, 0.50, 6.25),
    "gpt-6.1-terra": (1.00, 5.00, 0.05, 1.25),
    "gpt-5.6-terra": (2.00, 12.00, 0.20, 2.50),
    "gpt-6-luna": (0.10, 0.50, 0.01, 0.125),
    "gpt-5.6-luna": (0.20, 1.20, 0.02, 0.25),
}
PRECOS_2027 = {"gemini-3.8-flash": (1.50, 7.50, 0.0, 0.0)}  # o Google dobra o 3.8 Flash em 1º de janeiro de 2027
# o pedido grande: acima de tantos tokens de entrada (com o cache) num pedido só, ele inteiro sai por este preço
PRECOS_GRANDE = {"claude-haiku-5-5": (100_000, (0.50, 2.50, 0.05, 0.625)),
                 "gpt-6.3-astra": (272_000, (16.00, 60.00, 0.80, 20.00)), "gpt-6.2-sol": (272_000, (4.00, 15.00, 0.20, 5.00)),
                 "gpt-6.1-terra": (272_000, (2.00, 7.50, 0.10, 2.50)), "gpt-6-luna": (272_000, (0.20, 0.75, 0.02, 0.25))}
BUSCA_CLAUDE = 10.00 / 1000  # a busca na web do Claude, por busca
BUSCA_GEMINI = 14.00 / 1000  # a Busca do Google, por consulta, depois das 5.000 grátis do mês (aqui, sempre pelo preço cheio)
BUSCA_CHATGPT = 10.00 / 1000  # a busca na web do ChatGPT, por busca
FALA_CHATGPT_MIN = 0.0045     # a fala em texto do ChatGPT, por minuto de áudio


def preco(modelo, dia=None):
    """O preço do modelo (com ou sem a data no fim do id); None: não está na tabela."""
    dia, m = dia or date.today(), sem_data(modelo)
    if dia >= date(2027, 1, 1) and m in PRECOS_2027:
        return PRECOS_2027[m]
    return PRECOS.get(m)


def custo(modelo, uso, dia=None):
    """O custo estimado de um pedido, em US$: uso = {entrada, saida, cache_lida, cache_gravada, buscas}; None: o modelo não está
    na tabela."""
    p = preco(modelo, dia)
    if p is None:
        return None
    u = {k: int((uso or {}).get(k) or 0) for k in ("entrada", "saida", "cache_lida", "cache_gravada", "buscas")}
    grande = PRECOS_GRANDE.get(sem_data(modelo))
    if grande and u["entrada"] + u["cache_lida"] + u["cache_gravada"] > grande[0]:
        p = grande[1]
    e, s, cl, cg = p
    busca = {"claude": BUSCA_CLAUDE, "chatgpt": BUSCA_CHATGPT}.get(provedor(modelo), BUSCA_GEMINI)
    return round((u["entrada"] * e + u["saida"] * s + u["cache_lida"] * cl + u["cache_gravada"] * cg) / 1e6 + u["buscas"] * busca, 6)


def conta(modelo, uso, dia=None):
    """(US$, os modelos sem preço na tabela) de uma chamada: a soma dos pedidos dela (o _somar do Claude) ou, com um pedido só, o custo pelo modelo
    que respondeu. Sem preço, o custo não vira zero calado."""
    if isinstance((uso or {}).get("usd"), float):
        return uso["usd"], list(uso.get("sem_preco") or [])
    usd = custo(modelo, uso, dia)
    return (0.0, [sem_data(modelo)]) if usd is None else (usd, [])


# ---------------------------------------------------------------- o que nunca sai daqui
TIRADO = "[…]"
# o rótulo com o código («IMEI: 35…», «nº de série ABC123»): fica o rótulo, sai o código
ROTULO_RE = re.compile(r"\b(imei|n[uú]mero de s[eé]rie|n[ºo°]\.? de s[eé]rie|s[eé]rie|serial|s/n|sn)\s*[:#nº°.]*\s*(?=[A-Za-z0-9-]*\d)[A-Za-z0-9][A-Za-z0-9-]{4,}", re.I)
# o telefone (com o DDD, com ou sem o +55) e os números longos (11 a 17 dígitos: o IMEI, o celular sem espaço)
FONE_RE = re.compile(r"(?:\+?55[\s.-]?)?\(?\b\d{2}\)?[\s.-]?9?\d{4}[\s.-]\d{4}\b|\b\d{11,17}\b")
DATA_RE = re.compile(r"\b\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}\b|\b\d{1,2}:\d{2}(?::\d{2})?\b")
# o que sobra parecido com um deles: o rótulo de novo ou 9 dígitos seguidos (com espaço, ponto ou traço entre eles)
SOBRA_RE = re.compile(r"\b(?:imei|n[uú]mero de s[eé]rie|serial|s/n)\b|\d(?:[\s.-]?\d){8,}", re.I)


def limpar(texto):
    """O texto sem o IMEI, o número de série e o telefone (no lugar, «[…]»)."""
    t = ROTULO_RE.sub(lambda m: m.group(1) + " " + TIRADO, str(texto or ""))
    return FONE_RE.sub(TIRADO, t)


def sobra(texto):
    """Ainda parece ter um IMEI, um número de série ou um telefone (as datas e as horas não contam)."""
    return bool(SOBRA_RE.search(DATA_RE.sub(" ", str(texto or ""))))


# ---------------------------------------------------------------- os erros
class ErroProvedor(Exception):
    """status: 400 (o pedido), 429 (espera: segundos), 502 (o provedor recusou ou respondeu fora do formato) ou 503 (sem a chave, a chave recusada ou
    o provedor fora do ar). tecnico: o que o provedor disse (em inglês), só para o registro e o Uso da IA. Codigo, o HTTP que veio (0: nenhum), e
    uso, o que já foi cobrado antes do erro."""

    def __init__(self, status, msg, espera=0, tecnico="", codigo=0, uso=None):
        super().__init__(msg)
        self.status, self.msg, self.espera, self.tecnico = status, msg, int(espera or 0), tecnico or msg
        self.codigo, self.uso = codigo, uso or {}


def _ler_erro(corpo):
    try:
        e = json.loads(corpo or b"{}").get("error")
    except (ValueError, AttributeError):
        e = None
    return e if isinstance(e, dict) else {}


def _espera_google(err, padrao=60):
    for d in err.get("details") or []:
        m = re.fullmatch(r"(\d+(?:\.\d+)?)s", str((d or {}).get("retryDelay") or "")) if isinstance(d, dict) else None
        if m:
            return max(1, math.ceil(float(m.group(1))))
    return padrao


def erro_google(code, corpo):
    err = _ler_erro(corpo)
    msg, status = str(err.get("message") or "")[:200], str(err.get("status") or "")
    if code == 429 or status == "RESOURCE_EXHAUSTED":
        return ErroProvedor(429, "O Google pediu para esperar (a cota da chave do Gemini).", _espera_google(err), codigo=code)
    if code in (401, 403) or "API_KEY_INVALID" in json.dumps(err) or status in ("PERMISSION_DENIED", "UNAUTHENTICATED"):
        return ErroProvedor(503, "O Google recusou a chave do Gemini: confira a chave em Configurações › Integrações › Gemini.", codigo=code)
    if 400 <= code < 500:
        return ErroProvedor(502, "O Google não aceitou o pedido.", tecnico=f"O Google recusou o pedido ({code}): {msg}".rstrip(": "), codigo=code)
    return ErroProvedor(503, "O Google não respondeu agora.", tecnico=f"O Google não respondeu direito ({code}): {msg}".rstrip(": "), codigo=code)


# ---------------------------------------------------------------- o Gemini
def gemini_pedir(chave, metodo, caminho, corpo=None, timeout=60):
    if not chave:
        raise ErroProvedor(503, "Falta a chave do Gemini em Configurações › Integrações › Gemini.")
    dados = json.dumps(corpo, ensure_ascii=False).encode() if corpo is not None else None
    req = urllib.request.Request(f"{GEMINI_API}/{caminho}", data=dados, method=metodo,
                                 headers={"Content-Type": "application/json", "x-goog-api-key": chave})  # a chave nunca no endereço
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            v = json.loads(r.read() or b"{}")
            return v if isinstance(v, dict) else {}
    except urllib.error.HTTPError as e:
        try:
            bruto = e.read()
        except (http.client.HTTPException, OSError):  # a recusa que chega cortada: vale o código dela
            bruto = b""
        finally:
            e.close()
        raise erro_google(e.code, bruto) from None
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError):
        raise ErroProvedor(503, "O Google não respondeu agora.") from None


# O que nem todo modelo do Gemini aceita (o Google muda isso a cada família)
SEM_PENSAR_RE = re.compile(r"^gemini-2(?:[.-]|$)|-lite(?:-|$)")        # os 2.x não têm o thinkingLevel; os Flash-Lite, o deles é o mínimo
PDF_COM_TEXTO_RE = re.compile(r"^gemini-(?:[23](?:[.-]|$)|4-)")        # estes leem o texto do PDF sozinhos
SO_O_BASICO = set()  # (modelo, os opcionais que ele recusou): não pergunta de novo até o app reiniciar


def _opcionais(modelo, corpo):
    """(o corpo com os opcionais, a marca deles): o thinkingLevel escrito (sem ele, cada modelo tem o seu, e os novos gastam o
    máximo) e o texto do PDF (o Helium só vê a imagem das páginas). Sem nenhum dos dois, o corpo como veio e None."""
    pdf = lambda p: (p.get("inline_data") or {}).get("mime_type") == "application/pdf"
    novo, quais = dict(corpo), []
    if not SEM_PENSAR_RE.search(modelo):
        quais.append("esforço")
        novo["generationConfig"] = dict(corpo.get("generationConfig") or {}, thinkingConfig={"thinkingLevel": ESFORCO})
    if not PDF_COM_TEXTO_RE.match(modelo) and any(pdf(p) for m in corpo["contents"] for p in m["parts"]):
        quais.append("PDF")
        novo["contents"] = [dict(m, parts=[dict(p, documentMetadata={"contentLayers": ["PAGE_IMAGE", "PAGE_TEXT"]}) if pdf(p) else p for p in m["parts"]])
                            for m in corpo["contents"]]
    marca = (modelo, *quais)
    return (novo, marca) if quais and marca not in SO_O_BASICO else (corpo, None)


def gemini_gerar(chave, modelo, corpo, timeout=150):
    """Todo generateContent passa por aqui: a busca, o gerar e a Conversa. Recusado com os opcionais (400), vai uma vez sem eles;
    se assim deu certo, o modelo fica sem eles (um PDF que não abre não tira o esforço dos outros pedidos)."""
    caminho, (com, marca) = f"models/{modelo}:generateContent", _opcionais(modelo, corpo)
    try:
        try:
            return gemini_pedir(chave, "POST", caminho, com, timeout)
        except ErroProvedor as e:
            if marca is None or e.codigo != 400 or e.status != 502:  # o 400 da chave que não vale é 503
                raise
        r = gemini_pedir(chave, "POST", caminho, corpo, timeout)
        SO_O_BASICO.add(marca)
        return r
    except ErroProvedor as e:
        if e.codigo == 404:
            ao_sumir("gemini")
        raise


def normalizar(v):
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [round(x / n, 6) for x in v]


def vetores(chave, textos, tipo="SEMANTIC_SIMILARITY", timeout=20):
    """Os vetores de sentido (768, normalizados), na ordem dos textos (já conferidos e limpos por quem chama)."""
    modelo = f"models/{VETOR_MODELO}"
    r = gemini_pedir(chave, "POST", f"{modelo}:batchEmbedContents",
                     {"requests": [{"model": modelo, "content": {"parts": [{"text": t}]}, "taskType": tipo, "outputDimensionality": DIM}
                                   for t in textos]}, timeout)
    vs = [(e or {}).get("values") if isinstance(e, dict) else None for e in r.get("embeddings") or []]
    if len(vs) != len(textos) or any(not isinstance(v, list) or len(v) != DIM for v in vs):
        raise ErroProvedor(502, "O Google devolveu os vetores fora do formato.")
    return [normalizar(v) for v in vs]


def testar_gemini(chave):
    """O Salvar e testar: um vetor só."""
    vetores(chave, ["teste da chave"])


def _itens(v):
    return [x for x in v if isinstance(x, dict)] if isinstance(v, list) else []


def listar_gemini(chave):
    """Os modelos que a chave pode usar, como o Google manda (GET /v1beta/models, todas as páginas)."""
    out, pagina = [], ""
    for _ in range(PAGINAS):
        r = gemini_pedir(chave, "GET", "models?pageSize=1000" + (f"&pageToken={urllib.parse.quote(pagina, safe='')}" if pagina else ""), timeout=20)
        out += _itens(r.get("models"))
        pagina = str(r.get("nextPageToken") or "")
        if not pagina:
            return out
    raise ErroProvedor(502, "O Google não terminou de mandar a lista de modelos.")


# A fala em texto pelo Gemini
FALA_MODELO = "gemini-transcribe-1"


def wav(pcm, taxa=16000):
    """O PCM do microfone (16 bits, mono) com o cabeçalho de um .wav, que é o que o Google aceita."""
    return b"RIFF" + struct.pack("<I", 36 + len(pcm)) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 1, taxa, taxa * 2, 2, 16) + b"data" + struct.pack("<I", len(pcm)) + pcm


def _vozes(partes):
    """[{voz, texto}] de uma conversa: cada trecho (word_info) diz quem falou (spk:0, spk:1…). Os trechos seguidos da
    mesma voz viram um só; sem os trechos, uma voz com o texto inteiro."""
    out = []
    for p in partes:
        info = [a for a in p.get("annotations") or [] if isinstance(a, dict) and a.get("type") == "word_info" and str(a.get("text") or "").strip()]
        for a in info or [{"speaker": "", "text": p.get("text")}]:
            m, txt = re.search(r"\d+", str(a.get("speaker") or "")), str(a.get("text") or "").strip()
            voz = int(m.group()) if m else 0
            if txt and out and out[-1]["voz"] == voz:
                out[-1]["texto"] += " " + txt
            elif txt:
                out.append({"voz": voz, "texto": txt})
    return out


def transcrever(chave, audio, formato="wav", timeout=90, vozes=False):
    """(o texto, o uso) do que foi dito: o PCM do microfone ("wav") ou o áudio do WhatsApp ("ogg"). store: False: o Google não guarda a conversa. Sem
    nada entendido, o texto vem vazio. Com vozes, no lugar do texto, a lista de quem falou o quê (o Google separa até 8 vozes, em trechos de até
    15 minutos, e só no modo palavra por palavra)."""
    dado, tipo = (audio, "audio/ogg") if formato == "ogg" else (wav(audio), "audio/wav")
    r = gemini_pedir(chave, "POST", "interactions", {
        "model": FALA_MODELO, "input": [{"type": "audio", "data": base64.b64encode(dado).decode("ascii"), "mime_type": tipo}],
        "generation_config": {"transcription_config": {"language_codes": ["pt-BR"], "mode": {"type": "verbatim", "diarization_mode": "speaker"} if vozes else "smart"}}, "store": False}, timeout)
    u = r.get("usage") if isinstance(r.get("usage"), dict) else {}
    uso = {"entrada": int(u.get("total_input_tokens") or 0), "saida": int(u.get("total_output_tokens") or 0)}
    if r.get("status") != "completed":
        raise ErroProvedor(502, "O Google não passou a fala para texto. Tente de novo.", tecnico=f"a fala ficou em {str(r.get('status'))[:40]}", uso=uso)
    partes = [p for s in r.get("steps") or [] if isinstance(s, dict) and s.get("type") == "model_output" for p in s.get("content") or []]
    partes = [p for p in partes if isinstance(p, dict) and p.get("type") == "text"]
    return _vozes(partes) if vozes else "".join(str(p.get("text") or "") for p in partes).strip(), uso


def _uso_gemini(r):
    u = r.get("usageMetadata") if isinstance(r.get("usageMetadata"), dict) else {}
    return {"entrada": int(u.get("promptTokenCount") or 0), "saida": int(u.get("candidatesTokenCount") or 0) + int(u.get("thoughtsTokenCount") or 0)}


def _candidato(r):
    cand = next((c for c in r.get("candidates") or [] if isinstance(c, dict)), {})
    partes = (cand.get("content") or {}).get("parts") if isinstance(cand.get("content"), dict) else None
    texto = "".join(str(p.get("text") or "") for p in partes or [] if isinstance(p, dict) and not p.get("thought")).strip()
    return cand, texto


def json_do_texto(texto):
    """O primeiro objeto JSON do texto (com ou sem a cerca de código em volta); None se não há."""
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", str(texto or "").strip())
    try:
        v = json.loads(t)
        return v if isinstance(v, (dict, list)) else None
    except ValueError:
        pass
    m = re.search(r"\{.*\}", t, re.S)
    try:
        return json.loads(m.group(0)) if m else None
    except ValueError:
        return None


def buscar(chave, modelo, pergunta, instrucoes="", formato="texto", timeout=90):
    """A pergunta com a Busca do Google: {texto, fontes: [{titulo, url}], modelo, dados?, uso}."""
    if formato == "json":
        instrucoes = (instrucoes + "\n" if instrucoes else "") + "Responda só com um objeto JSON válido, sem texto em volta."
    corpo = {"contents": [{"role": "user", "parts": [{"text": pergunta}]}], "tools": [{"google_search": {}}]}
    if instrucoes:
        corpo["systemInstruction"] = {"parts": [{"text": instrucoes}]}
    r = gemini_gerar(chave, modelo, corpo, timeout)
    cand, texto = _candidato(r)
    if not texto:
        raise ErroProvedor(502, "O Gemini não devolveu resposta.", uso=_uso_gemini(r))
    meta = cand.get("groundingMetadata") if isinstance(cand.get("groundingMetadata"), dict) else {}
    fontes, vistas = [], set()
    for ch in meta.get("groundingChunks") or []:
        web = ch.get("web") if isinstance(ch, dict) and isinstance(ch.get("web"), dict) else {}
        url = str(web.get("uri") or "")
        if url.startswith(("https://", "http://")) and url not in vistas:
            vistas.add(url)
            fontes.append({"titulo": str(web.get("title") or "")[:200], "url": url[:2000]})
    uso = dict(_uso_gemini(r), buscas=len(meta.get("webSearchQueries") or []) or (1 if fontes else 0))
    out = {"texto": texto, "fontes": fontes[:20], "modelo": modelo, "uso": uso}
    if formato == "json":
        dados = json_do_texto(texto)
        if isinstance(dados, dict):
            out["dados"] = dados
    return out


# ---------------------------------------------------------------- a estrutura do ai_task em JSON Schema
LIVRE = "Um objeto JSON escrito como texto."


def esquema(estrutura):
    """O structure do ai_task.generate_data (os seletores do Home Assistant: text, number, boolean, select e object com fields ou multiple) em JSON
    Schema, e os caminhos dos objetos livres (o object sem fields), que vão como texto JSON (a saída estruturada exige additionalProperties false)
    e voltam a ser objeto no restaurar. ValueError: estranha."""
    if not isinstance(estrutura, dict) or not estrutura or len(estrutura) > 60:
        raise ValueError("structure: um objeto com os campos (como o do ai_task.generate_data).")
    livres = []
    return _objeto(estrutura, [], livres, 0), livres


def _objeto(campos, caminho, livres, fundo):
    props, req = {}, []
    for nome, campo in campos.items():
        if not isinstance(nome, str) or not re.fullmatch(r"[A-Za-z0-9_]{1,64}", nome) or not isinstance(campo, dict):
            raise ValueError(f"structure: o campo «{str(nome)[:40]}» não serve.")
        props[nome] = _campo(campo, [*caminho, nome], livres, fundo)
        if campo.get("required") is True:
            req.append(nome)
    return {"type": "object", "properties": props, "required": req, "additionalProperties": False}


def _campo(campo, caminho, livres, fundo):
    if fundo > 5:
        raise ValueError("structure: fundo demais.")
    sel = campo.get("selector") if isinstance(campo.get("selector"), dict) else {}
    tipo, cfg = next(iter(sel.items()), ("text", {}))
    cfg = cfg if isinstance(cfg, dict) else {}
    multiplo = cfg.get("multiple") is True
    if tipo == "number":
        s = {"type": "number"}
    elif tipo == "boolean":
        s = {"type": "boolean"}
    elif tipo == "select":
        ops = [str(o.get("value") if isinstance(o, dict) else o) for o in cfg.get("options") or []]
        if not ops:
            raise ValueError("structure: um select sem options.")
        s = {"type": "string", "enum": ops}
    elif tipo == "object" and isinstance(cfg.get("fields"), dict) and cfg["fields"]:
        s = _objeto(cfg["fields"], caminho + (["[]"] if multiplo else []), livres, fundo + 1)
    elif tipo == "object":
        s = {"type": "string", "description": LIVRE}
        livres.append(caminho + (["[]"] if multiplo else []))
    else:  # text e o resto (o texto é o que sempre serve)
        s = {"type": "string"}
    if multiplo and tipo in ("select", "object", "text"):
        s = {"type": "array", "items": s}
    d = str(campo.get("description") or campo.get("label") or "")[:500]
    if d and "description" not in s:
        s["description"] = d
    elif d:
        s["description"] = d + " " + s["description"]
    return s


def restaurar(dados, livres):
    """Os objetos livres, que vieram como texto JSON, voltam a ser objeto (o que não abre vira {})."""
    def objeto(x):
        if isinstance(x, str):
            try:
                x = json.loads(x) if x.strip() else {}
            except ValueError:
                x = {}
        return x if isinstance(x, dict) else {}

    def ir(v, caminho):
        if not caminho:
            return objeto(v)
        k, resto = caminho[0], caminho[1:]
        if k == "[]":
            return [ir(x, resto) for x in v] if isinstance(v, list) else v
        if isinstance(v, dict) and k in v:
            v[k] = ir(v[k], resto)
        return v
    for c in livres:
        dados = ir(dados, c)
    return dados


def para_gemini(s):
    """O JSON Schema no formato do responseSchema do Gemini (o Schema da OpenAPI: os tipos em maiúsculas, sem o
    additionalProperties)."""
    out = {}
    for k, v in s.items():
        if k == "type":
            out[k] = str(v).upper()
        elif k == "properties":
            out[k] = {n: para_gemini(x) for n, x in v.items()}
            out["propertyOrdering"] = list(v)
        elif k == "items":
            out[k] = para_gemini(v)
        elif k in ("required", "enum", "description"):
            out[k] = v
    return out


# ---------------------------------------------------------------- os anexos (fotos e PDFs)
TIPOS_ANEXO = ("image/jpeg", "image/png", "image/webp", "image/gif", "application/pdf")
MAX_ANEXOS = 5
MAX_ANEXOS_BYTES = 20 * 1024 * 1024


def conferir_anexos(anexos):
    """[{nome, tipo, base64}] → [{nome, tipo, base64}] conferidos (até 5, 20 MB ao todo, os tipos que as três IAs leem)."""
    if anexos in (None, []):
        return []
    if not isinstance(anexos, list) or len(anexos) > MAX_ANEXOS:
        raise ValueError(f"anexos: uma lista de até {MAX_ANEXOS} arquivos.")
    out, total = [], 0
    for a in anexos:
        if not isinstance(a, dict) or a.get("tipo") not in TIPOS_ANEXO:
            raise ValueError("anexos: cada arquivo com tipo " + ", ".join(TIPOS_ANEXO) + ".")
        b64 = str(a.get("base64") or "").split(",")[-1].strip()
        try:
            n = len(base64.b64decode(b64, validate=True))
        except (binascii.Error, ValueError):
            raise ValueError("anexos: o base64 de um arquivo não abre.") from None
        total += n
        if not n or total > MAX_ANEXOS_BYTES:
            raise ValueError("anexos: até 20 MB ao todo, e nenhum vazio.")
        out.append({"nome": str(a.get("nome") or "arquivo")[:120], "tipo": a["tipo"], "base64": b64})
    return out


def gerar_gemini(chave, modelo, instrucoes, estrutura=None, anexos=(), timeout=150):
    """O generate_data pelo Gemini: (data: texto, ou o objeto quando há estrutura; uso)."""
    partes = [{"inline_data": {"mime_type": a["tipo"], "data": a["base64"]}} for a in anexos or []] + [{"text": instrucoes}]
    corpo = {"contents": [{"role": "user", "parts": partes}]}
    livres = []
    if estrutura:
        s, livres = esquema(estrutura)
        corpo["generationConfig"] = {"responseMimeType": "application/json", "responseSchema": para_gemini(s)}
    r = gemini_gerar(chave, modelo, corpo, timeout)
    cand, texto = _candidato(r)
    if not texto:
        motivo = str(cand.get("finishReason") or (r.get("promptFeedback") or {}).get("blockReason") or "")
        raise ErroProvedor(502, "O Gemini não devolveu resposta" + (f" ({motivo})." if motivo else "."), uso=_uso_gemini(r))
    if not estrutura:
        return texto, _uso_gemini(r)
    dados = json_do_texto(texto)
    if not isinstance(dados, dict):
        raise ErroProvedor(502, "O Gemini respondeu fora do formato pedido.", uso=_uso_gemini(r))
    return restaurar(dados, livres), _uso_gemini(r)


# ---------------------------------------------------------------- o Claude
def claude_pedir(chave, metodo, caminho, corpo=None, beta=None, timeout=120, tentativas=3):
    """Um pedido à API do Claude; o 429, o 529 e os 5xx tentam de novo até 3 vezes (com o retry-after, até 30 s)."""
    if not chave:
        raise ErroProvedor(503, "Falta a chave do Claude em Configurações › Integrações › Claude.")
    cab = {"x-api-key": chave, "anthropic-version": CLAUDE_VERSAO, "content-type": "application/json"}
    if beta:
        cab["anthropic-beta"] = beta
    dados = json.dumps(corpo, ensure_ascii=False).encode() if corpo is not None else None
    for vez in range(tentativas + 1):
        req = urllib.request.Request(CLAUDE_API + caminho, data=dados, method=metodo, headers=cab)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                v = json.loads(r.read() or b"{}")
                return v if isinstance(v, dict) else {}
        except urllib.error.HTTPError as e:
            bruto, depois = b"", e.headers.get("retry-after") if e.headers else None
            try:
                bruto = e.read()
            except (http.client.HTTPException, OSError):
                pass
            finally:
                e.close()
            err = _ler_erro(bruto)
            try:
                espera = max(1, min(30, math.ceil(float(depois)))) if depois else 2 ** vez
            except ValueError:
                espera = 2 ** vez
            if (e.code in (429, 529) or e.code >= 500) and vez < tentativas:
                dormir(espera)
                continue
            msg = str(err.get("message") or "")[:200]
            if e.code == 429:
                raise ErroProvedor(429, "A Anthropic pediu para esperar (o limite da chave do Claude).", espera, codigo=e.code) from None
            if e.code in (401, 403):
                raise ErroProvedor(503, "A Anthropic recusou a chave do Claude: confira em Configurações › Integrações › Claude.", codigo=e.code) from None
            if 400 <= e.code < 500:
                if e.code == 404 and caminho == "/v1/messages":  # O modelo saiu do ar
                    ao_sumir("claude")
                raise ErroProvedor(502, "A Anthropic não aceitou o pedido.", tecnico=f"A Anthropic recusou o pedido ({e.code}): {msg}".rstrip(": "), codigo=e.code) from None
            raise ErroProvedor(503, "O Claude está fora do ar ou sobrecarregado agora.", tecnico=f"O Claude não respondeu direito ({e.code}): {msg}".rstrip(": "), codigo=e.code) from None
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError):
            raise ErroProvedor(503, "A Anthropic não respondeu agora.") from None
    raise ErroProvedor(503, "O Claude está fora do ar agora.")  # pragma: no cover (o laço sempre devolve ou levanta)


def listar_claude(chave):
    """Os modelos que a chave pode usar, como a Anthropic manda, do mais novo para o mais velho (GET /v1/models, todas as
    páginas). É também o teste da chave no Salvar e testar (não gasta tokens)."""
    out, depois = [], ""
    for _ in range(PAGINAS):
        r = claude_pedir(chave, "GET", "/v1/models?limit=1000" + (f"&after_id={urllib.parse.quote(depois, safe='')}" if depois else ""), tentativas=1, timeout=20)
        out += _itens(r.get("data"))
        depois = str(r.get("last_id") or "") if r.get("has_more") else ""
        if not depois:
            return out
    raise ErroProvedor(502, "A Anthropic não terminou de mandar a lista de modelos.")


def no_ar(prov, chave, modelo):
    """O modelo que não veio na lista ainda responde? A lista pode vir pela metade, e o apelido sem a data não está nela.
    Só o 404 (ou, no Claude, o retired) quer dizer que ele saiu; outro erro sobe."""
    m = urllib.parse.quote(modelo, safe="")
    try:
        r = (claude_pedir(chave, "GET", "/v1/models/" + m, tentativas=1, timeout=20) if prov == "claude"
             else openai_pedir(chave, "GET", "/v1/models/" + m, tentativas=1, timeout=20) if prov == "chatgpt"
             else gemini_pedir(chave, "GET", "models/" + m, timeout=20))
    except ErroProvedor as e:
        if e.codigo == 404:
            return False
        raise
    return r.get("lifecycle") != "retired"


def uso_claude(r):
    u = r.get("usage") if isinstance(r.get("usage"), dict) else {}
    st = u.get("server_tool_use") if isinstance(u.get("server_tool_use"), dict) else {}
    return {"entrada": int(u.get("input_tokens") or 0), "saida": int(u.get("output_tokens") or 0),
            "cache_lida": int(u.get("cache_read_input_tokens") or 0), "cache_gravada": int(u.get("cache_creation_input_tokens") or 0),
            "buscas": int(st.get("web_search_requests") or 0)}


def _somar(uso, r, modelo):
    """O uso de uma chamada com mais de um pedido (a busca longa, o formato que falhou): os tokens somados e o custo de cada pedido
    pelo modelo que respondeu (com o fallback, pode ser outro)."""
    u, quem = uso_claude(r), str(r.get("model") or modelo)
    usd = custo(quem, u)
    out = {k: uso.get(k, 0) + v for k, v in u.items()}
    out.update(usd=round(uso.get("usd", 0.0) + (usd or 0.0), 6), modelo=quem,
               sem_preco=sorted({*uso.get("sem_preco", ()), *([sem_data(quem)] if usd is None else [])}))
    return out


def claude_corpo(modelo, mensagens, **extra):
    """O corpo do /v1/messages, sem temperatura nem thinking, com o effort escrito e o fallback do servidor; e o beta dele."""
    corpo = {"model": modelo, "max_tokens": MAX_TOKENS, "messages": mensagens, "output_config": {"effort": ESFORCO}, "fallbacks": "default"}
    for k, v in extra.items():
        if k == "formato" and v:
            corpo["output_config"]["format"] = v
        elif v is not None and k != "formato":
            corpo[k] = v
    return corpo, FALLBACK_BETA


def recusa(r):
    """O motivo da recusa do Claude (stop_reason refusal), com a categoria do stop_details; "" quando não recusou."""
    if r.get("stop_reason") != "refusal":
        return ""
    det = r.get("stop_details") if isinstance(r.get("stop_details"), dict) else {}
    cat = str(det.get("category") or "")
    return "O Claude não quis responder a este pedido" + (f" ({cat})." if cat else ".")


# A busca na web do Claude (a Conversa do CorrerIA e a IA de pesquisar dos apps pela central)
BUSCA_WEB = {"type": "web_search_20260318", "name": "web_search", "max_uses": 3, "user_location": {"type": "approximate", "country": "BR"}}
SO_JSON = "Responda só com um objeto JSON válido, sem texto em volta."
PAUSAS = 3  # o pause_turn do servidor (uma busca longa): até 3 voltas


def _no_texto(instrucoes, s):
    """O formato escrito no pedido (com a busca na web, o Claude e o Gemini não aceitam o formato à parte)."""
    return f"{instrucoes}\n\n{SO_JSON} Siga este JSON Schema: {json.dumps(s, ensure_ascii=False)}"


def _texto_final(conteudo):
    """O texto depois da última busca (o «vou pesquisar…» de antes fica de fora)."""
    i = max((k for k, b in enumerate(conteudo) if b.get("type") == "web_search_tool_result"), default=-1)
    return "".join(str(b.get("text") or "") for b in conteudo[i + 1:] if b.get("type") == "text").strip()


FORA_DO_FORMATO = "O Claude respondeu fora do formato pedido."


def _claude_pausas(chave, corpo, msgs, beta, timeout, tentativas=3):
    """O pedido ao Claude com as voltas do pause_turn (uma busca longa): (o conteúdo de todas as voltas, o uso somado, a última resposta). A recusa,
    a resposta cortada e a que não seguiu o formato (o schema_enforcement_failed, que vai fora e pede uma vez de novo) viram ErroProvedor 502, com
    o que já foi cobrado."""
    conteudo, uso, pausas, falhou = [], {}, 0, False
    while True:
        try:
            r = claude_pedir(chave, "POST", "/v1/messages", corpo, beta=beta, timeout=timeout, tentativas=tentativas)
        except ErroProvedor as e:
            e.uso = uso
            raise
        uso, parada = _somar(uso, r, corpo["model"]), r.get("stop_reason")
        if parada == "schema_enforcement_failed":
            if falhou:
                raise ErroProvedor(502, FORA_DO_FORMATO, uso=uso)
            falhou = True
            continue
        blocos = _itens(r.get("content"))
        conteudo += blocos
        if parada != "pause_turn" or pausas == PAUSAS:
            break
        pausas += 1
        msgs.append({"role": "assistant", "content": blocos})  # o servidor parou no meio da busca: volta igual
    if recusa(r):
        raise ErroProvedor(502, recusa(r), uso=uso)
    if parada == "max_tokens":
        raise ErroProvedor(502, "A resposta do Claude ficou grande demais e foi cortada.", uso=uso)
    return conteudo, uso, r


def _fontes_claude(conteudo):
    """As páginas da resposta: as citadas no texto ou, sem nenhuma citada (a resposta em JSON), as 8 primeiras que a busca
    achou; sem repetir, só http e https, até 20."""
    citadas, achadas = [], []
    for b in conteudo:
        if b.get("type") == "text":
            citadas += [c for c in b.get("citations") or [] if isinstance(c, dict) and c.get("type") == "web_search_result_location"]
        elif b.get("type") == "web_search_tool_result" and isinstance(b.get("content"), list):
            achadas += [x for x in b["content"] if isinstance(x, dict) and x.get("type") == "web_search_result"]
    fontes, vistas = [], set()
    for f in citadas or achadas[:8]:
        url = str(f.get("url") or "")
        if url.startswith(("https://", "http://")) and url not in vistas:
            vistas.add(url)
            fontes.append({"titulo": str(f.get("title") or "")[:200], "url": url[:2000]})
    return fontes[:20]


def buscar_claude(chave, modelo, pergunta, instrucoes="", formato="texto", timeout=120):
    """A pergunta com a busca na web do Claude, no formato do
    buscar do Gemini: {texto, fontes: [{titulo, url}], modelo, dados?, uso}."""
    if formato == "json":
        instrucoes = (instrucoes + "\n" if instrucoes else "") + SO_JSON
    msgs = [{"role": "user", "content": [{"type": "text", "text": pergunta}]}]
    corpo, beta = claude_corpo(modelo, msgs, tools=[dict(BUSCA_WEB)], system=instrucoes or None)
    conteudo, uso, r = _claude_pausas(chave, corpo, msgs, beta, timeout)
    texto = _texto_final(conteudo)
    if not texto:
        raise ErroProvedor(502, "O Claude não devolveu resposta.", uso=uso)
    out = {"texto": texto, "fontes": _fontes_claude(conteudo), "modelo": str(r.get("model") or modelo), "uso": uso}
    if formato == "json":
        dados = json_do_texto(texto)
        if isinstance(dados, dict):
            out["dados"] = dados
    return out


def gerar_claude(chave, modelo, instrucoes, estrutura=None, anexos=(), timeout=150, pesquisar=False, tentativas=3):
    """O generate_data pelo Claude: (data: texto, ou o objeto quando há estrutura; uso; o modelo que respondeu). Pesquisar liga a busca na web; o
    formato vai escrito no pedido (as citações da busca não andam com o output_config.format)."""
    blocos = [{"type": "document" if a["tipo"] == "application/pdf" else "image",
               "source": {"type": "base64", "media_type": a["tipo"], "data": a["base64"]}} for a in anexos or []]
    livres, formato = [], None
    if estrutura:
        s, livres = esquema(estrutura)
        if pesquisar:
            instrucoes = _no_texto(instrucoes, s)
        else:
            formato = {"type": "json_schema", "schema": s}
    msgs = [{"role": "user", "content": [*blocos, {"type": "text", "text": instrucoes}]}]
    corpo, beta = claude_corpo(modelo, msgs, formato=formato, tools=[dict(BUSCA_WEB)] if pesquisar else None)
    conteudo, uso, r = _claude_pausas(chave, corpo, msgs, beta, timeout, tentativas)
    texto = _texto_final(conteudo)
    if not texto:
        raise ErroProvedor(502, "O Claude não devolveu resposta.", uso=uso)
    usado = str(r.get("model") or modelo)
    if not estrutura:
        return texto, uso, usado
    dados = json_do_texto(texto)
    if not isinstance(dados, dict):
        raise ErroProvedor(502, FORA_DO_FORMATO, uso=uso)
    return restaurar(dados, livres), uso, usado


def pesquisar_gemini(chave, modelo, instrucoes, estrutura=None, timeout=90):
    """O generate_data com a Busca do Google (a IA de pesquisar dos apps pelo CorrerIA): (data, uso). A Busca e o
    responseSchema juntos não estão no generateContent: o formato vai escrito no pedido."""
    livres, extra = [], ""
    if estrutura:
        s, livres = esquema(estrutura)
        extra = f"Siga este JSON Schema: {json.dumps(s, ensure_ascii=False)}"
    r = buscar(chave, modelo, instrucoes, extra, "json" if estrutura else "texto", timeout)
    if not estrutura:
        return r["texto"], r["uso"]
    if not isinstance(r.get("dados"), dict):
        raise ErroProvedor(502, "O Gemini respondeu fora do formato pedido.", uso=r["uso"])
    return restaurar(r["dados"], livres), r["uso"]


# ----------------------------------------------------------------
SEM_CREDITO_RE = re.compile(r"credit|insufficient_quota|billing", re.I)
SEM_LIMITE_RE = re.compile(r"(?:spend|usage)_limit", re.I)  # o limite de gasto da conta, do projeto ou da chave: esperar não resolve
BUSCA_WEB_CHATGPT = {"type": "web_search", "user_location": {"type": "approximate", "country": "BR"}}
MAX_BUSCAS = 3
FALA_CHATGPT = "gpt-transcribe"
FORA_DO_FORMATO_CHATGPT = "O ChatGPT respondeu fora do formato pedido."


def erro_openai(code, corpo, espera, caminho):
    err = _ler_erro(corpo)
    codigo, msg = f"{err.get('code') or ''} {err.get('type') or ''}".strip(), str(err.get("message") or "")[:200]
    tecnico = f"A OpenAI recusou o pedido ({code}{', ' + codigo if codigo else ''}): {msg}".rstrip(": ")
    if code == 429 and SEM_LIMITE_RE.search(codigo):
        return ErroProvedor(503, "O limite de gasto da chave do ChatGPT acabou: mude em platform.openai.com, em Limits.", tecnico=tecnico, codigo=code)
    if code == 429 and SEM_CREDITO_RE.search(codigo):
        return ErroProvedor(503, "Acabou o crédito da chave do ChatGPT: ponha mais em platform.openai.com, em Billing.", tecnico=tecnico, codigo=code)
    if code == 429:
        return ErroProvedor(429, "A OpenAI pediu para esperar (o limite da chave do ChatGPT).", espera, codigo=code)
    if code in (401, 403):
        return ErroProvedor(503, "A OpenAI recusou a chave do ChatGPT: confira em Configurações › Integrações › ChatGPT.", codigo=code)
    if 400 <= code < 500:
        if code == 404 and caminho == "/v1/responses":  # o modelo saiu do ar
            ao_sumir("chatgpt")
        return ErroProvedor(502, "A OpenAI não aceitou o pedido.", tecnico=tecnico, codigo=code)
    return ErroProvedor(503, "O ChatGPT está fora do ar ou sobrecarregado agora.", tecnico=tecnico.replace("recusou o pedido", "não respondeu direito"), codigo=code)


def openai_pedir(chave, metodo, caminho, corpo=None, timeout=120, tentativas=3, tipo="application/json"):
    """Um pedido à API da OpenAI; o 429 de pressa (não o do crédito nem o do limite de gasto) e os 5xx tentam de novo até 3 vezes
    (com o retry-after, até 30 s). corpo: um objeto ou, na fala, os bytes prontos com o tipo deles."""
    if not chave:
        raise ErroProvedor(503, "Falta a chave do ChatGPT em Configurações › Integrações › ChatGPT.")
    dados = corpo if corpo is None or isinstance(corpo, bytes) else json.dumps(corpo, ensure_ascii=False).encode()
    for vez in range(tentativas + 1):
        req = urllib.request.Request(OPENAI_API + caminho, data=dados, method=metodo, headers={"Authorization": "Bearer " + chave, "Content-Type": tipo})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                v = json.loads(r.read() or b"{}")
                return v if isinstance(v, dict) else {}
        except urllib.error.HTTPError as e:
            bruto, cab = b"", e.headers or {}
            try:
                bruto = e.read()
            except (http.client.HTTPException, OSError):
                pass
            finally:
                e.close()
            try:
                espera = max(1, min(30, math.ceil(float(cab.get("retry-after") or 2 ** vez))))
            except ValueError:
                espera = 2 ** vez
            err = erro_openai(e.code, bruto, espera, caminho)
            if (err.status == 429 or e.code >= 500) and vez < tentativas and cab.get("x-should-retry") != "false":
                dormir(espera)
                continue
            raise err from None
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError):
            raise ErroProvedor(503, "A OpenAI não respondeu agora.") from None
    raise ErroProvedor(503, "O ChatGPT está fora do ar agora.")  # pragma: no cover (o laço sempre devolve ou levanta)


def listar_chatgpt(chave):
    """Os modelos que a chave pode usar, como a OpenAI manda (GET /v1/models, todas as páginas). É também o teste da chave no
    Salvar e testar (não gasta tokens)."""
    out, depois = [], ""
    for _ in range(PAGINAS):
        r = openai_pedir(chave, "GET", "/v1/models" + (f"?after={urllib.parse.quote(depois, safe='')}" if depois else ""), tentativas=1, timeout=20)
        out += _itens(r.get("data"))
        depois = str(r.get("last_id") or "") if r.get("has_more") else ""
        if not depois:
            return out
    raise ErroProvedor(502, "A OpenAI não terminou de mandar a lista de modelos.")


def uso_chatgpt(r):
    """Os tokens de uma resposta: a entrada sem o que veio do cache e o que foi gravado nele (cada um tem o seu preço)."""
    u = r.get("usage") if isinstance(r.get("usage"), dict) else {}
    det = u.get("input_tokens_details") if isinstance(u.get("input_tokens_details"), dict) else {}
    lida, gravada = int(det.get("cached_tokens") or 0), int(det.get("cache_write_tokens") or 0)
    buscas = [x for x in _itens(r.get("output")) if x.get("type") == "web_search_call" and isinstance(x.get("action"), dict) and x["action"].get("type") == "search"]
    return {"entrada": max(0, int(u.get("input_tokens") or 0) - lida - gravada), "saida": int(u.get("output_tokens") or 0),
            "cache_lida": lida, "cache_gravada": gravada, "buscas": len(buscas)}


def openai_responder(chave, corpo, timeout=150, tentativas=3):
    """Todo /v1/responses passa por aqui (o gerar, a busca e a Conversa): sem guardar nada na OpenAI, com o esforço escrito. A
    resposta que falhou no caminho (status failed) vira ErroProvedor."""
    r = openai_pedir(chave, "POST", "/v1/responses", dict({"store": False, "reasoning": {"effort": ESFORCO}, "max_output_tokens": MAX_TOKENS}, **corpo), timeout, tentativas)
    if r.get("status") == "failed":
        e = r["error"] if isinstance(r.get("error"), dict) else {}
        raise ErroProvedor(503, "O ChatGPT não conseguiu responder agora.", tecnico=f"A resposta do ChatGPT falhou: {str(e.get('code') or '')} {str(e.get('message') or '')[:200]}".strip(),
                           uso=uso_chatgpt(r))
    return r


def _sem_citacao(texto, citacoes):
    """O texto sem os links que o ChatGPT põe no meio dele: as fontes vão à parte, embaixo da resposta."""
    for c in sorted((c for c in citacoes if isinstance(c.get("start_index"), int) and isinstance(c.get("end_index"), int)), key=lambda c: -c["start_index"]):
        i, f = c["start_index"], c["end_index"]
        if 0 <= i < f <= len(texto) and "](" in texto[i:f]:
            texto = texto[:i].rstrip(" ") + texto[f:]
    return texto


def partes_chatgpt(r):
    """(o texto, as fontes citadas: [{titulo, url}], a recusa) de uma resposta. O que ele conta no meio do caminho (commentary)
    só vale quando não há resposta final."""
    msgs = [m for m in _itens(r.get("output")) if m.get("type") == "message"]
    msgs = [m for m in msgs if m.get("phase") != "commentary"] or msgs
    textos, fontes, vistas, recusou = [], [], set(), ""
    for p in [p for m in msgs for p in _itens(m.get("content"))]:
        if p.get("type") == "refusal":
            recusou = str(p.get("refusal") or "sem motivo")
        elif p.get("type") == "output_text":
            citas = [c for c in _itens(p.get("annotations")) if c.get("type") == "url_citation"]
            textos.append(_sem_citacao(str(p.get("text") or ""), citas))
            for c in citas:
                url = str(c.get("url") or "")
                if url.startswith(("https://", "http://")) and url not in vistas:
                    vistas.add(url)
                    fontes.append({"titulo": str(c.get("title") or "")[:200], "url": url[:2000]})
    return "".join(textos).strip(), fontes[:20], recusou


RECUSA_CHATGPT = "O ChatGPT não quis responder a este pedido."


def parada_chatgpt(r):
    """Por que a resposta parou antes do fim: "max_output_tokens" (cortada), "content_filter" ou ""."""
    det = r.get("incomplete_details") if isinstance(r.get("incomplete_details"), dict) else {}
    return str(det.get("reason") or "incompleta") if r.get("status") == "incomplete" else ""


def _obrigar(s):
    """O JSON Schema no formato rígido da OpenAI: todos os campos obrigatórios; o que era opcional aceita null."""
    out = dict(s)
    if s.get("type") == "object":
        req = set(s.get("required") or [])
        out["properties"] = {}
        for k, v in s["properties"].items():
            v = _obrigar(v)
            if k not in req:
                v = dict(v, type=[v["type"], "null"], **({"enum": [*v["enum"], None]} if "enum" in v else {}))
            out["properties"][k] = v
        out["required"] = list(s["properties"])
    elif s.get("type") == "array":
        out["items"] = _obrigar(s["items"])
    return out


def _sem_nulos(v):
    """Os campos opcionais que voltaram null saem, como nas outras IAs."""
    if isinstance(v, dict):
        return {k: _sem_nulos(x) for k, x in v.items() if x is not None}
    return [_sem_nulos(x) for x in v] if isinstance(v, list) else v


def _conferir_chatgpt(r, modelo):
    """(o texto, as fontes, o uso, o modelo que respondeu); a recusa, a resposta cortada e a vazia viram ErroProvedor 502, com o que
    já foi cobrado."""
    quem = str(r.get("model") or modelo)
    uso = dict(uso_chatgpt(r), modelo=quem)
    texto, fontes, recusou = partes_chatgpt(r)
    parou = parada_chatgpt(r)
    if recusou or parou == "content_filter":
        raise ErroProvedor(502, RECUSA_CHATGPT, tecnico=f"{RECUSA_CHATGPT} ({(recusou or parou)[:200]})", uso=uso)
    if parou:
        raise ErroProvedor(502, "A resposta do ChatGPT ficou grande demais e foi cortada.", uso=uso)
    if not texto:
        raise ErroProvedor(502, "O ChatGPT não devolveu resposta.", uso=uso)
    return texto, fontes, uso, quem


def _anexo_chatgpt(a):
    dado = f"data:{a['tipo']};base64,{a['base64']}"
    if a["tipo"] == "application/pdf":
        return {"type": "input_file", "filename": a["nome"] if a["nome"].lower().endswith(".pdf") else a["nome"] + ".pdf", "file_data": dado}
    return {"type": "input_image", "image_url": dado}


def buscar_chatgpt(chave, modelo, pergunta, instrucoes="", formato="texto", timeout=150):
    """A pergunta com a busca na web do ChatGPT, no formato do buscar do Gemini: {texto, fontes, modelo, dados?, uso}."""
    if formato == "json":
        instrucoes = (instrucoes + "\n" if instrucoes else "") + SO_JSON
    r = openai_responder(chave, dict({"model": modelo, "input": pergunta, "tools": [dict(BUSCA_WEB_CHATGPT)], "max_tool_calls": MAX_BUSCAS},
                                     **({"instructions": instrucoes} if instrucoes else {})), timeout)
    texto, fontes, uso, quem = _conferir_chatgpt(r, modelo)
    out = {"texto": texto, "fontes": fontes, "modelo": quem, "uso": uso}
    if formato == "json":
        dados = json_do_texto(texto)
        if isinstance(dados, dict):
            out["dados"] = dados
    return out


def gerar_chatgpt(chave, modelo, instrucoes, estrutura=None, anexos=(), timeout=150, pesquisar=False, tentativas=3):
    """O generate_data pelo ChatGPT: (data: texto, ou o objeto quando há estrutura; uso; o modelo que respondeu). pesquisar liga a
    busca na web, com o formato escrito no pedido, como no Claude e no Gemini."""
    livres, corpo = [], {"model": modelo}
    if estrutura:
        s, livres = esquema(estrutura)
        if pesquisar:
            instrucoes = _no_texto(instrucoes, s)
        else:
            corpo["text"] = {"format": {"type": "json_schema", "name": "resposta", "schema": _obrigar(s), "strict": True}}
    if pesquisar:
        corpo.update(tools=[dict(BUSCA_WEB_CHATGPT)], max_tool_calls=MAX_BUSCAS)
    corpo["input"] = [{"role": "user", "content": [_anexo_chatgpt(a) for a in anexos or []] + [{"type": "input_text", "text": instrucoes}]}]
    texto, _, uso, quem = _conferir_chatgpt(openai_responder(chave, corpo, timeout, tentativas), modelo)
    if not estrutura:
        return texto, uso, quem
    dados = json_do_texto(texto)
    if not isinstance(dados, dict):
        raise ErroProvedor(502, FORA_DO_FORMATO_CHATGPT, uso=uso)
    return restaurar(_sem_nulos(dados), livres), uso, quem


def transcrever_chatgpt(chave, audio, formato="wav", timeout=90):
    """(o texto, o uso) do que foi dito, como no transcrever do Gemini. A OpenAI cobra pelo tempo do áudio: o uso já vem em US$."""
    dado, nome, tipo = (audio, "fala.ogg", "audio/ogg") if formato == "ogg" else (wav(audio), "fala.wav", "audio/wav")
    marca = "correria" + uuid.uuid4().hex
    campo = lambda n, v: f'--{marca}\r\nContent-Disposition: form-data; name="{n}"\r\n\r\n{v}\r\n'.encode()  # noqa: E731
    corpo = campo("model", FALA_CHATGPT) + campo("languages[]", "pt") + campo("response_format", "json") \
        + f'--{marca}\r\nContent-Disposition: form-data; name="file"; filename="{nome}"\r\nContent-Type: {tipo}\r\n\r\n'.encode() + dado + f"\r\n--{marca}--\r\n".encode()
    r = openai_pedir(chave, "POST", "/v1/audio/transcriptions", corpo, timeout, tipo=f"multipart/form-data; boundary={marca}")
    u = r.get("usage") if isinstance(r.get("usage"), dict) else {}
    try:
        segundos = float(u.get("seconds") or 0)
    except (TypeError, ValueError):
        segundos = 0.0
    segundos = segundos or (0.0 if formato == "ogg" else len(audio) / 32000)
    uso = {"usd": round(segundos / 60 * FALA_CHATGPT_MIN, 6), "modelo": FALA_CHATGPT}
    if not isinstance(r.get("text"), str):
        raise ErroProvedor(502, "A OpenAI não passou a fala para texto. Tente de novo.", uso=uso)
    return r["text"].strip(), uso


# ---------------------------------------------------------------- por qualquer uma das três
def listar(prov, chave):
    """Os modelos que a chave pode usar, como o provedor manda."""
    return {"claude": listar_claude, "chatgpt": listar_chatgpt, "gemini": listar_gemini}[prov](chave)


def pesquisar(prov, chave, modelo, pergunta, instrucoes="", formato="texto"):
    """A pergunta com a busca na web: {texto, fontes, modelo, dados?, uso}."""
    return {"claude": buscar_claude, "chatgpt": buscar_chatgpt, "gemini": buscar}[prov](chave, modelo, pergunta, instrucoes, formato)


def gerar(prov, chave, modelo, instrucoes, estrutura=None, anexos=(), pesquisar=False):
    """O generate_data: (data: texto, ou o objeto quando há estrutura; uso; o modelo que respondeu)."""
    if prov != "gemini":
        return (gerar_claude if prov == "claude" else gerar_chatgpt)(chave, modelo, instrucoes, estrutura=estrutura, anexos=anexos, pesquisar=pesquisar)
    dados, uso = pesquisar_gemini(chave, modelo, instrucoes, estrutura) if pesquisar else gerar_gemini(chave, modelo, instrucoes, estrutura=estrutura, anexos=anexos)
    return dados, uso, modelo


def testar_modelo(prov, chave, modelo):
    """O modelo escolhido no campo Modelo, num pedido de verdade bem pequeno, com o que os apps pedem (o formato, o esforço
    e, no Claude, o fallback): devolve o uso ou levanta ErroProvedor."""
    pedido, estrutura = "Teste do modelo: responda com ok verdadeiro.", {"ok": {"selector": {"boolean": {}}}}
    if prov in ("claude", "chatgpt"):
        return (gerar_claude if prov == "claude" else gerar_chatgpt)(chave, modelo, pedido, estrutura, timeout=60, tentativas=1)[1]
    return gerar_gemini(chave, modelo, pedido, estrutura, timeout=60)[1]
