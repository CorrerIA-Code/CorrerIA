"""O Claude, o Gemini e o ChatGPT respondendo a Conversa direto, com as ferramentas dos apps em tool use de verdade. O que lê, o que espera
o «sim» e as guardas continuam com o ia.Agente: o motor daqui só conversa com o provedor (o HTTP é do provider_apis.py). No Claude:

- As ferramentas vão todas, em ordem fixa, com o nome <app>__<nome>; só o núcleo vai à vista, e as outras com defer_loading, achadas pela
busca do servidor (tool_search_tool_bm25). O cache_control vai na última à vista, no system e no fim da mensagem mais nova.
- Dentro de uma mensagem, a conversa só cresce: o que o Claude devolveu volta igual, com o thinking e os blocos do servidor. Entre
mensagens, vai só o texto: o bloco de thinking só vale na conversa que o produziu.
- As leituras de uma rodada voltam juntas (um tool_result por chamada; o erro do app com is_error). O que grava não roda aqui: vira o
pedido do «sim», e a vez acaba.
- A busca na web só existe na tela (até 3 por mensagem); no WhatsApp, a IA fica nos apps (a regra da Meta), e no Telegram também.
- O Claude pode pedir uma ferramenta daqui com uma busca dele ainda no meio. Até o resultado dela chegar, a mensagem da pessoa só pode
ter resultados de ferramentas: as notas das guardas e o ULTIMA esperam a rodada seguinte (guardadas)."""
import hashlib
import json
import os
import re
import threading
import time

from helpers import messengers
from integrations import apps as A
from ai import tool_scope as E
from data import tables
from ai import ai_correria as ia
from ai import private_numbers
from ai import provider_apis as P
from shared import safe_files

TOOL_SEARCH = {"type": "tool_search_tool_bm25_20251119", "name": "tool_search_tool_bm25"}
WEB_SEARCH = P.WEB_SEARCH
SUMMARY = "resumo_da_mudanca"  # o «resumo» do pedido do sim, que o CorrerIA tira antes de chamar o app
MAX_VIEW = 5                 # as ferramentas à vista (o núcleo); as outras, pela busca de ferramentas
MAX_PAUSES = 3                # o pause_turn do servidor (a busca na web longa): até 3 vezes por rodada
MAX_SOURCES = 8
LAST = ("Agora responda com o que já tem, sem chamar mais ferramentas de leitura. Se algo ficou sem conferir, diga o que você não "
          "chegou a ver; não mande a pessoa procurar.")
NOT_DONE = "Não foi feita agora: veja a nota do CorrerIA."
NO_TEXT = "(Responda à pessoa em texto.)"
TRUNCATED = "A resposta ficou grande demais e foi cortada. Pode pedir de um jeito mais curto?"
CACHE = {"type": "ephemeral"}


def sentence(e):
    """O que a pessoa lê quando a IA direta falha: o que ela arruma (a chave, o arquivo, a pergunta) vai como está; o limite e o resto, com
    as frases da família (o texto do provedor fica no registro)."""
    t = str(e)
    if getattr(e, "plain", False):  # a do OpenRouter já diz o que houve e o que fazer
        return t
    if e.status == 429:
        return A.LIMIT
    return t if e.status == 400 or re.search(r"a chave d|cortada|não quis responder|não aceitou o pedido\. Resposta ", t) else A.OFFLINE


def claude_name(f):
    """O nome da ferramenta no Claude e no ChatGPT: <app>__<nome> (^[a-zA-Z0-9_-]{1,64}$)."""
    raw = f"{(f.get('app') or {}).get('app') or 'app'}__{f.get('nome') or f['id']}"
    return re.sub(r"[^a-zA-Z0-9_-]", "_", raw)[:64]


def description(f):
    """A descrição que o Claude vê: o que ela faz ([lê], [grava] ou [faz na hora]), o app e o arquivo que recebe."""
    brand = "faz na hora; abrir, destrancar e o alarme esperam o sim" if ia.immediately(f) else "grava; o CorrerIA mostra e só faz depois do sim" if f["grava"] else "lê"
    kinds = ", ".join(ia.KIND_NAME.get(t, t) for t in f.get("anexo") or [])
    attachment = (f" Recebe as fotos que a pessoa mandou, se houver ({kinds}; opcional; não vão nos argumentos: o CorrerIA manda junto)." if f.get("anexo_opcional")
             else f" Recebe o arquivo que a pessoa mandou ({kinds}; não vai nos argumentos: o CorrerIA manda junto)." if f.get("anexo") else "")
    return f"[{brand}] {f['app']['nome']}: {f.get('descricao') or f.get('titulo') or ''}{attachment}"


def schema(f):
    """A entrada da ferramenta (JSON Schema); as que gravam ganham o resumo_da_mudanca (o resumo do pedido do sim)."""
    e = f.get("entrada") if isinstance(f.get("entrada"), dict) else {}
    s = dict(e, type="object")
    props = dict(e["properties"]) if isinstance(e.get("properties"), dict) else {}
    if f.get("grava"):
        props[SUMMARY] = {"type": "string", "description": "O que vai ser feito, numa frase curta para a pessoa (ex.: «Lançar R$ 45,90 de Mercado "
                                                          "hoje»). O CorrerIA mostra no pedido do sim e tira antes de chamar o módulo."}
    s["properties"] = props
    return s


def names(item_list):
    """(of_name: nome do provedor → id, to_name: id → nome do provedor), sempre os mesmos para os mesmos ids."""
    of_name, to_name = {}, {}
    for f in sorted(item_list, key=lambda x: x["id"]):
        n = claude_name(f)
        while n in of_name:  # dois ids que dão o mesmo nome (raro): o segundo ganha um número
            n = n[:58] + f"_{len(of_name) % 1000}"
        of_name[n], to_name[f["id"]] = f["id"], n
    return of_name, to_name


def on_display(item_list, to_name):
    """As ferramentas à vista: o núcleo ou, sem ele, uma só: a leitura curta de um app (o resumo) ou a primeira."""
    sight = [f for f in item_list if f["id"] in E.CORE][:MAX_VIEW]
    if not sight and item_list:
        short = [f for f in item_list if not f["grava"] and f.get("nome") in E.INDEX]
        sight = [min(short or item_list, key=lambda x: to_name[x["id"]])]
    return sight


def tools(item_list, web=False):
    """(tools, of_name: nome do Claude → id, to_name: id → nome do Claude). Ordem fixa (o cache): a busca de ferramentas, a
    busca na web (só na tela), as à vista (o núcleo, ordenadas; a última com o cache_control) e as escondidas (ordenadas)."""
    of_name, to_name = names(item_list)
    sight = on_display(item_list, to_name)
    view_ids = {f["id"] for f in sight}
    defs = lambda fs, postponed: [dict({"name": to_name[f["id"]], "description": description(f), "input_schema": schema(f)},
                                    **({"defer_loading": True} if postponed else {})) for f in sorted(fs, key=lambda x: to_name[x["id"]])]
    cash_price = defs(sight, False)
    if cash_price:
        cash_price[-1]["cache_control"] = CACHE
    tools = [dict(TOOL_SEARCH)] + ([dict(WEB_SEARCH)] if web else []) + cash_price + defs([f for f in item_list if f["id"] not in view_ids], True)
    return tools, of_name, to_name


def messages(history_log, note, replace=lambda t: t):
    """A conversa de antes só em texto (sem thinking), alternando pessoa e IA, e a mensagem de agora com a nota do CorrerIA
    na frente. A primeira é sempre da pessoa; as seguidas do mesmo lado viram uma só (com um bloco cada)."""
    msgs = []
    for m in history_log or []:
        txt = str(m.get("texto") or "").strip()[:4000]
        if not txt:
            continue
        role = "assistant" if m.get("papel") == "ia" else "user"
        if role == "assistant":
            txt = ia.without_yes_request(txt)
        elif m.get("anexo"):
            txt = f"[anexou {m['anexo']}] {txt}"
        block = {"type": "text", "text": replace(txt) if role == "user" else txt}
        if not msgs and role == "assistant":
            continue
        if msgs and msgs[-1]["role"] == role:
            msgs[-1]["content"].append(block)
        else:
            msgs.append({"role": role, "content": [block]})
    note_b = {"type": "text", "text": replace(note)}
    if msgs and msgs[-1]["role"] == "user":
        msgs[-1]["content"].insert(0, note_b)
    else:
        msgs.append({"role": "user", "content": [note_b, {"type": "text", "text": "(sem texto)"}]})
    return msgs


class Claude:
    """O motor do ia.Agente para o Claude direto. comecar uma vez por mensagem; rodada a cada ida e volta."""
    name = "o Claude API"  # O nome da tela
    reason = "todas (Claude direto)"

    def __init__(self, key, model, record=None, log=print, kind="conversa:claude"):
        self.key, self.model, self.kind = key, model, kind
        self.record = record or (lambda *a: None)
        self.log = log
        self.sources, self.letters, self.msgs, self.ids, self.iterations = [], 0, [], [], 0
        self.tools, self.system, self.of_name, self.to_name = [], [], {}, {}
        self.open_ones, self.stored_list, self.readings = [], [], set()  # as buscas do Claude sem resultado, os textos que esperam e o que só lê

    def web_search(self, channel):
        return channel not in messengers.NAMES

    def choose(self, every_one, history_log, attachment, focus):
        """Todas: as que não estão no núcleo vão escondidas, e o Claude acha pela busca de ferramentas."""
        return {"ids": {f["id"] for f in every_one}, "apps": {f["app"]["app"] for f in every_one}, "filtrou": False, "motivo": self.reason}

    def replace(self, text):
        """Os ids das ferramentas no texto (as regras, as notas) com o nome que o Claude vê (gerencia_lancar → gerencia__lancar)."""
        if not self.to_name:
            return text
        rx = re.compile(r"\b(" + "|".join(re.escape(i) for i in sorted(self.to_name, key=len, reverse=True)) + r")\b")
        return rx.sub(lambda m: self.to_name[m.group(1)], str(text or "")).replace("<app>_ler_arquivo", "<app>__ler_arquivo").replace("<app>_como_usar", "<app>__como_usar")

    def start(self, item_list, history_log, system, note, channel="correria"):
        self.tools, self.of_name, self.to_name = tools(item_list, web=self.web_search(channel))
        self.system = [{"type": "text", "text": self.replace(system), "cache_control": CACHE}]
        self.msgs = messages(history_log, note, self.replace)
        self.ids, self.iterations, self.sources = [], 0, []
        self.open_ones, self.stored_list, self.readings = [], [], {f["id"] for f in item_list if not f["grava"]}

    def _with_mark(self):
        """As mensagens com o cache_control no último bloco da mensagem da pessoa mais nova (a pergunta ou os resultados)."""
        msgs = list(self.msgs)
        for i in range(len(msgs) - 1, -1, -1):
            if msgs[i]["role"] == "user" and msgs[i]["content"]:
                blocks = list(msgs[i]["content"])
                blocks[-1] = dict(blocks[-1], cache_control=CACHE)
                msgs[i] = dict(msgs[i], content=blocks)
                break
        return msgs

    def _ask_for(self):
        body, beta = P.claude_body(self.model, self._with_mark(), system=self.system, tools=self.tools)
        self.letters = len(json.dumps(body, ensure_ascii=False))
        beginning = time.time()
        try:
            r = P.claude_message(self.key, body, beta, 150)
        except P.ProviderError as e:
            self.record(self.kind, self.model, {}, time.time() - beginning, e.technical)
            raise
        u = P.usage_claude(r)
        model = str(r.get("model") or self.model)
        self.record(self.kind, model, u, time.time() - beginning, None)
        self.log(f"Claude direto ({model}): {u['entrada']} tokens de entrada, {u['cache_lida']} lidos do cache, {u['cache_gravada']} "
                 f"gravados no cache, {u['saida']} de saída" + (f", {u['buscas']} buscas na web" if u["buscas"] else "") + ".")
        return r

    def _merge_all(self, give_back):
        """({id: [texto, erro]} das chamadas da resposta anterior, as notas gerais das guardas)."""
        by_id, notes_list = {}, []
        for c, text, error in give_back:
            i = (c or {}).get("_id") if isinstance(c, dict) else None
            if i in self.ids:
                x = by_id.setdefault(i, ["", False])
                x[0] = (x[0] + "\n" if x[0] else "") + str(text)
                x[1] = x[1] or bool(error)
            else:
                notes_list.append(str(text))
        return {i: by_id.get(i) or [NOT_DONE, True] for i in self.ids}, notes_list

    def _results(self, give_back, last):
        """A mensagem da pessoa com um tool_result para cada chamada da resposta anterior (as notas das guardas depois)."""
        by_id, notes_list = self._merge_all(give_back)
        blocks = [{"type": "tool_result", "tool_use_id": i, "content": by_id[i][0] or "(vazio)", "is_error": by_id[i][1]} for i in self.ids]
        self.stored_list += [self.replace(n) for n in notes_list]
        if last and LAST not in self.stored_list:
            self.stored_list.append(LAST)
        if self.open_ones:
            return blocks
        blocks += [{"type": "text", "text": t} for t in self.stored_list]
        self.stored_list = []
        return blocks or [{"type": "text", "text": NO_TEXT}]

    def _store(self, r):
        """A resposta entra na conversa, igual, e as buscas do Claude que ela deixou sem resultado ficam em abertas. Cortada no meio
        de uma busca (max_tokens), ela fica fora: o Claude recusaria a conversa."""
        blocks = [b for b in r.get("content") or [] if isinstance(b, dict)]
        open_ones = list(self.open_ones)
        for b in blocks:
            if b.get("type") in ("server_tool_use", "mcp_tool_use"):
                open_ones.append(b.get("id"))
            elif b.get("tool_use_id") in open_ones:
                open_ones.remove(b["tool_use_id"])
        if not open_ones or r.get("stop_reason") in ("tool_use", "pause_turn"):
            self.open_ones = open_ones
            self.msgs.append({"role": "assistant", "content": r.get("content") if isinstance(r.get("content"), list) else []})
        return blocks

    def iteration(self, give_back, last):
        """Uma ida e volta: manda o que a rodada anterior devolveu e volta {chamar, resposta}, como o JSON da IA do Home Assistant (cada
        chamada com o _id do tool_use)."""
        if self.iterations:
            blocks = self._results(give_back, last)
            if blocks:  # só com uma busca deles aberta e nada a devolver, vai como no pause_turn: sem mensagem nova
                self.msgs.append({"role": "user", "content": blocks})
        elif last:
            self.msgs[-1]["content"].append({"type": "text", "text": LAST})
        self.iterations += 1
        content = []
        for _ in range(MAX_PAUSES + 1):
            r = self._ask_for()
            content += self._store(r)
            if r.get("stop_reason") != "pause_turn":  # o servidor parou no meio (a busca): volta igual, sem mensagem nova
                break
        exit_ = self._read(r, content)
        if last and self.stored_list and not self.open_ones and exit_["chamar"] and all(c["ferramenta"] in self.readings for c in exit_["chamar"]):
            return self.iteration([], True)  # o ULTIMA esperava a busca, e o Claude quis ler mais: agora ele vai
        return exit_

    def _read(self, r, content):
        self.ids = []
        stop_point = r.get("stop_reason")
        if stop_point == "refusal":
            det = r.get("stop_details") if isinstance(r.get("stop_details"), dict) else {}
            self.log(f"Claude direto: recusou ({det.get('category') or 'sem categoria'}).")
            return {"chamar": [], "resposta": ia.without_ids(P.refusal(r)) + " Tente perguntar de outro jeito."}
        texts, call_fn = [], []
        for b in content:
            t = b.get("type")
            if t == "text":
                texts.append(str(b.get("text") or ""))
                for c in b.get("citations") or []:
                    url = str((c or {}).get("url") or "") if isinstance(c, dict) else ""
                    if url.startswith(("https://", "http://")) and url not in {x["url"] for x in self.sources} and len(self.sources) < MAX_SOURCES:
                        self.sources.append({"titulo": str(c.get("title") or url)[:200], "url": url[:2000]})
            elif t == "tool_use" and stop_point != "max_tokens":  # cortada, a chamada pode ter vindo pela metade
                args = dict(b.get("input")) if isinstance(b.get("input"), dict) else {}
                summary = str(args.pop(SUMMARY, "") or "").strip()
                call_fn.append({"ferramenta": self.of_name.get(str(b.get("name") or ""), str(b.get("name") or "")), "argumentos": args,
                               "resumo": summary, "_id": str(b.get("id") or "")})
                self.ids.append(str(b.get("id") or ""))
            elif t == "web_search_tool_result" and isinstance(b.get("content"), dict):  # o erro da busca vem com 200
                self.log(f"Claude direto: a busca na web não deu certo ({b['content'].get('error_code') or 'erro'}).")
        text = "".join(texts).strip()
        if stop_point == "max_tokens":
            return {"chamar": [], "resposta": text + ("\n\n(A resposta foi cortada: era grande demais.)" if text else TRUNCATED)}
        return {"chamar": call_fn, "resposta": text}


# ---------------------------------------------------------------- As ferramentas pelo sentido e o Gemini direto
K_DIRECTION = 12      # as ferramentas mais perto da pergunta, além das do escopo, do núcleo e da resposta anterior
VECTOR_BATCH = 100  # o batchEmbedContents aceita até 100 textos por pedido
LOCK = threading.Lock()       # o arquivo dos vetores
DOING = threading.Lock()     # os vetores que faltam, em segundo plano (um de cada vez)
GEMINI_REFUSAL = {"SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST", "SPII", "RECITATION", "IMAGE_SAFETY"}
GEMINI_RESEARCH = ("Pesquise e responda em português do Brasil, curto, com os números, as datas e os nomes das lojas ou dos sites. "
                   "Sem os endereços na resposta: o CorrerIA mostra as fontes.")


def tool_text(f):
    """O texto de uma ferramenta que vira vetor: o app, o título e a descrição (sem IMEI, série e telefone)."""
    return private_numbers.clean(f"{f['app']['nome']}: {f.get('titulo') or f.get('nome') or ''}. {f.get('descricao') or ''}".strip())[:2000]


def vector_key(text):
    """A chave do vetor guardado: o sha256 do modelo, da dimensão e do texto (mudou um deles, o vetor é outro)."""
    return hashlib.sha256(f"{P.embedding_model()}|{P.DIM}|{text}".encode()).hexdigest()


def question_from(history_log):
    """O pedido desta vez (as mensagens da pessoa depois da última resposta da IA), sem IMEI, série e telefone."""
    hist = [m for m in history_log or [] if isinstance(m, dict)]
    last = max((i for i, m in enumerate(hist) if m.get("papel") == "ia"), default=-1)
    return private_numbers.clean(" \n".join(str(m.get("texto") or "") for m in hist[last + 1:]).strip())[:2000]


def from_previous_answer(history_log, every_one):
    """As ferramentas que a resposta anterior da IA usou (o «usou» dela)."""
    last = next((m for m in reversed(history_log or []) if isinstance(m, dict) and m.get("papel") == "ia"), {})
    return {str(u.get("ferramenta")) for u in last.get("usou") or [] if isinstance(u, dict)} & {f["id"] for f in every_one}


class SemanticSearch:
    """As ferramentas pelo sentido da pergunta: compara o vetor dela com o de cada ferramenta (feito uma vez e guardado em /data) e manda as
    K mais perto, junto das do tool_scope.py, do núcleo e da resposta anterior. Quando tudo cabe, nada vai ao Google; com qualquer erro, vale
    o escopo sozinho."""

    def __init__(self, key, file, log=print, timeout=20, k=K_DIRECTION, record=None, wait=True):
        self.key, self.file, self.log, self.timeout, self.k = key, file, log, timeout, k
        self.record = record or (lambda *a: None)
        self.wait = wait  # False (a IA do Home Assistant, 3 s): os vetores que faltam vêm em segundo plano
        self.thread, self.sizes = None, None

    def _read(self):
        return safe_files.read_dict(self.file)

    def _vectors(self, texts, kind):
        beginning = time.time()
        try:
            vs = P.vectors(self.key, texts, kind, self.timeout)
        except P.ProviderError as e:
            self.record("ferramentas:sentido", P.embedding_model(), {}, time.time() - beginning, e.technical)
            raise
        self.record("ferramentas:sentido", P.embedding_model(), {"entrada": sum(len(t) for t in texts) // 4}, time.time() - beginning, None)
        return vs

    def documents(self, every_one):
        """{id: vetor} de todas; as que faltam no arquivo vão ao Google (em lotes) e ficam guardadas."""
        texts = {f["id"]: tool_text(f) for f in every_one}
        keys = {i: vector_key(t) for i, t in texts.items()}
        with LOCK:
            cache = self._read()
        still_missing = [i for i in sorted(texts) if not isinstance(cache.get(keys[i]), list)]
        if still_missing and not self.wait:
            self._in_background(every_one)
            raise P.ProviderError(503, f"os vetores de {len(still_missing)} ferramentas ainda estão sendo feitos")
        for n in range(0, len(still_missing), VECTOR_BATCH):
            batch = still_missing[n:n + VECTOR_BATCH]
            cache.update({keys[i]: v for i, v in zip(batch, self._vectors([texts[i] for i in batch], "RETRIEVAL_DOCUMENT"))})
        if still_missing:
            with LOCK:
                current = self._read()
                current.update({keys[i]: cache[keys[i]] for i in texts})
                alive = set(keys.values())
                if len(current) > 2 * len(alive) + 100:  # ferramentas que mudaram de texto: os vetores velhos saem
                    current = {k: v for k, v in current.items() if k in alive}
                tmp = self.file + ".tmp"
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(current, f)
                os.replace(tmp, self.file)
        return {i: cache[keys[i]] for i in texts}

    def _in_background(self, every_one):
        if not DOING.acquire(blocking=False):
            return

        def make():
            try:
                SemanticSearch(self.key, self.file, self.log, timeout=60, k=self.k, record=self.record).documents(every_one)
            except P.ProviderError as e:
                self.log(f"IA: os vetores das ferramentas não vieram ({e}).")
            finally:
                DOING.release()
        self.thread = threading.Thread(target=make, daemon=True, name="vetores")
        self.thread.start()

    def best(self, every_one, history_log):
        """Os ids das K ferramentas mais perto da pergunta (o produto escalar: os vetores já vêm normalizados)."""
        question = question_from(history_log)
        if not question:
            return []
        docs = self.documents(every_one)
        q = self._vectors([question], "RETRIEVAL_QUERY")[0]
        notes_list = sorted(((-sum(a * b for a, b in zip(q, v)), i) for i, v in docs.items()))
        return [i for _, i in notes_list[:self.k]]

    def choose(self, every_one, history_log, attachment=None, focus=()):
        base = E.choose(every_one, history_log, attachment=attachment, focus=focus)
        if not base["filtrou"]:
            return base
        try:
            top = self.best(every_one, history_log)
        except P.ProviderError as e:
            self.log(f"IA: as ferramentas pelo sentido não vieram ({e}); vai a escolha pelas palavras.")
            return base
        there_are = {f["id"] for f in every_one}
        goes = lambda ids: [f for f in every_one if f["id"] in ids or f["app"]["app"] in base["apps"]]
        ids = base["ids"] | set(top) | (set(E.CORE) & there_are) | from_previous_answer(history_log, every_one)
        before, after = goes(base["ids"]), goes(ids)
        self.sizes = (sum(E.dimension(f) for f in before), sum(E.dimension(f) for f in after))
        self.log(f"IA: ferramentas pelo sentido: {len(before)} → {len(after)} ferramentas, {self.sizes[0]} → {self.sizes[1]} letras.")
        return dict(base, ids=ids, filtrou=len(after) < len(every_one), motivo=f"{base['motivo']}; sentido: +{len(after) - len(before)}")


def gemini_schema(s):
    """O JSON Schema de uma entrada no Schema do Gemini (o da OpenAPI: os tipos em maiúsculas; o null vira nullable)."""
    if not isinstance(s, dict):
        return {"type": "STRING"}
    if "type" not in s and isinstance(s.get("anyOf"), list):
        op = next((x for x in s["anyOf"] if isinstance(x, dict) and x.get("type") != "null"), {})
        return dict(gemini_schema(op), nullable=True)
    t, null_value = s.get("type") or "string", False
    if isinstance(t, list):
        null_value, t = "null" in t, next((x for x in t if x != "null"), "string")
    out = {"type": str(t).upper()}
    if s.get("description"):
        out["description"] = str(s["description"])
    if null_value:
        out["nullable"] = True
    if out["type"] == "STRING" and isinstance(s.get("enum"), list):
        out["enum"] = [str(x) for x in s["enum"]]
    if out["type"] == "OBJECT" and isinstance(s.get("properties"), dict) and s["properties"]:
        out["properties"] = {k: gemini_schema(v) for k, v in s["properties"].items()}
        req = [r for r in s.get("required") or [] if r in out["properties"]]
        if req:
            out["required"] = req
    if out["type"] == "ARRAY":
        out["items"] = gemini_schema(s.get("items") or {})
    return out


def declarations(item_list, to_name):
    """As functionDeclarations, em ordem; sem argumentos, sem o parameters (o Gemini recusa o objeto vazio)."""
    out = []
    for f in sorted(item_list, key=lambda x: to_name[x["id"]]):
        d = {"name": to_name[f["id"]], "description": description(f)}
        s = gemini_schema(schema(f))
        if s.get("properties"):
            d["parameters"] = s
        out.append(d)
    return out


class Gemini(Claude):
    """O motor do Gemini: o generateContent com as ferramentas escolhidas pelo sentido (o Sentido). A Busca do Google junto das
    functionDeclarations só existe na Interactions API, não no generateContent: a pesquisa na internet vai pela internet_pesquisar, numa
    chamada à parte."""
    name = "o Gemini API"
    about_tools = ia.DIRECT_GEMINI

    def __init__(self, key, model, direction=None, record=None, log=print, kind="conversa:gemini"):
        super().__init__(key, model, record=record, log=log, kind=kind)
        self.direction, self.decl, self.calls, self.near = direction, [], [], set(E.CORE)

    def web_search(self, channel):
        return False

    def choose(self, every_one, history_log, attachment, focus):
        chosen = self.direction.choose(every_one, history_log, attachment, focus) if self.direction else None
        self.near = {*E.CORE, *(chosen or {}).get("ids", ())}
        return chosen

    def do_research(self, question):
        """A internet_pesquisar: a busca com fonte do Google; as fontes viram os links embaixo da resposta."""
        beginning = time.time()
        try:
            r = P.fetch(self.key, self.model, private_numbers.clean(question), instructions=GEMINI_RESEARCH)
        except P.ProviderError as e:
            self.record("pesquisa:gemini", self.model, e.usage, time.time() - beginning, e.technical)
            raise ia.AiError(sentence(e), e.technical) from None
        self.record("pesquisa:gemini", self.model, r["uso"], time.time() - beginning, None)
        for x in r["fontes"]:
            if x["url"] not in {y["url"] for y in self.sources} and len(self.sources) < MAX_SOURCES:
                self.sources.append(x)
        return r["texto"]

    def refresh(self, item_list):
        """As ferramentas desta rodada (o correria_mais_ferramentas pode ter trazido as de outro app). Passando do que o Gemini aceita, as mais perto da pergunta
        entram primeiro."""
        most = tables.service_limit("gemini", "ferramentas")
        if len(item_list) > most:
            self.log(f"IA: são {len(item_list)} ferramentas, e o Gemini aceita {most} por pedido: vão as mais perto da pergunta.")
            item_list = sorted(item_list, key=lambda f: f["id"] not in self.near and f["id"] != ia.MORE_ID)[:most]
        self.of_name, self.to_name = names(item_list)
        self.decl = declarations(item_list, self.to_name)

    def start(self, item_list, history_log, system, note, channel="correria"):
        self.refresh(item_list)
        self.system = self.replace(system)
        self.msgs = [{"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": b["text"]} for b in m["content"]]}
                     for m in messages(history_log, note, self.replace)]
        self.ids, self.calls, self.iterations, self.sources = [], [], 0, []

    def _ask_for(self):
        body = {"systemInstruction": {"parts": [{"text": self.system}]}, "contents": self.msgs,
                 "generationConfig": {"maxOutputTokens": P.MAX_TOKENS}}
        if self.decl:
            body["tools"] = [{"functionDeclarations": self.decl}]
        self.letters = len(json.dumps(body, ensure_ascii=False))
        beginning = time.time()
        try:
            r = P.gemini_generate(self.key, self.model, body, timeout=150)
        except P.ProviderError as e:
            self.record(self.kind, self.model, {}, time.time() - beginning, e.technical)
            raise
        u = P._gemini_usage(r)
        self.record(self.kind, self.model, u, time.time() - beginning, None)
        cache = int(((r.get("usageMetadata") or {}) if isinstance(r.get("usageMetadata"), dict) else {}).get("cachedContentTokenCount") or 0)
        self.log(f"Gemini direto ({self.model}): {u['entrada']} tokens de entrada ({cache} do cache), {u['saida']} de saída, "
                 f"{len(self.decl)} ferramentas.")
        return r

    def _results(self, give_back, last):
        """Um functionResponse para cada functionCall da resposta anterior, na mesma ordem (as notas depois)."""
        by_id, notes_list = self._merge_all(give_back)
        parts = [{"functionResponse": dict({"name": name, "response": {"erro" if by_id[i][1] else "resultado": by_id[i][0] or "(vazio)"}},
                                            **({"id": i} if with_id else {}))} for i, name, with_id in self.calls]
        parts += [{"text": self.replace(n)} for n in notes_list]
        if last:
            parts.append({"text": LAST})
        return parts or [{"text": NO_TEXT}]

    def iteration(self, give_back, last):
        if self.iterations:
            self.msgs.append({"role": "user", "parts": self._results(give_back, last)})
        elif last:
            self.msgs[-1]["parts"].append({"text": LAST})
        self.iterations += 1
        r = self._ask_for()
        cand = next((c for c in r.get("candidates") or [] if isinstance(c, dict)), {})
        content = cand.get("content") if isinstance(cand.get("content"), dict) else {}
        parts = [p for p in content.get("parts") or [] if isinstance(p, dict)]
        if parts:  # volta igual (o thoughtSignature junto)
            self.msgs.append({"role": "model", "parts": parts})
        fb = r.get("promptFeedback") if isinstance(r.get("promptFeedback"), dict) else {}
        return self._read_gemini(fb.get("blockReason"), cand.get("finishReason"), parts)

    def _read_gemini(self, blocking, stop_point, parts):
        self.ids, self.calls = [], []
        if blocking or stop_point in GEMINI_REFUSAL:
            self.log(f"Gemini direto: recusou ({blocking or stop_point}).")
            return {"chamar": [], "resposta": "O Gemini não quis responder a isso. Tente perguntar de outro jeito."}
        texts, call_fn = [], []
        for n, p in enumerate(parts):
            if p.get("thought"):
                continue
            if p.get("text"):
                texts.append(str(p["text"]))
            fc = p.get("functionCall")
            if isinstance(fc, dict) and stop_point != "MAX_TOKENS":
                name = str(fc.get("name") or "")
                i = str(fc.get("id") or f"chamada_{self.iterations}_{n}")
                args = dict(fc.get("args")) if isinstance(fc.get("args"), dict) else {}
                summary = str(args.pop(SUMMARY, "") or "").strip()
                call_fn.append({"ferramenta": self.of_name.get(name, name), "argumentos": args, "resumo": summary, "_id": i})
                self.ids.append(i)
                self.calls.append((i, name, bool(fc.get("id"))))
        text = "".join(texts).strip()
        if stop_point == "MAX_TOKENS":
            return {"chamar": [], "resposta": text + ("\n\n(A resposta foi cortada: era grande demais.)" if text else TRUNCATED)}
        return {"chamar": call_fn, "resposta": text}


# ---------------------------------------------------------------- O ChatGPT direto
CHATGPT_REFUSAL = P.CHATGPT_REFUSAL + " Tente perguntar de outro jeito."


def chatgpt_tools(item_list, web=False):
    """(tools, of_name, to_name), em ordem fixa (o cache da OpenAI é pelo começo do pedido): as buscas, as ferramentas à vista e as outras
    em grupos por app (namespace), que o ChatGPT só abre quando procura. A descrição do grupo diz o que há nele: é por ela que a busca
    acha."""
    of_name, to_name = names(item_list)
    sight = {f["id"] for f in on_display(item_list, to_name)}
    # strict: false: a entrada de cada ferramenta é a do app, com campos opcionais
    defs = lambda fs, postponed: [dict({"type": "function", "name": to_name[f["id"]], "description": description(f), "parameters": schema(f), "strict": False},
                                    **({"defer_loading": True} if postponed else {})) for f in fs]
    order = sorted(item_list, key=lambda f: to_name[f["id"]])
    by_app = {}
    for f in order:
        if f["id"] not in sight:
            by_app.setdefault(f["app"]["app"], []).append(f)
    groups, by_group = [], tables.service_limit("chatgpt", "ferramentas_por_grupo")
    for app, fs in by_app.items():
        for n in range(0, len(fs), by_group):
            batch = fs[n:n + by_group]
            groups.append({"type": "namespace", "name": re.sub(r"[^a-zA-Z0-9_-]", "_", app)[:50] + (f"_{n // by_group + 1}" if n else ""),
                           "description": f"{batch[0]['app']['nome']}: " + "; ".join(str(f.get("titulo") or f.get("nome") or f["id"])[:60] for f in batch) + ".",
                           "tools": defs(batch, True)})
    return [{"type": "tool_search"}] + ([dict(P.CHATGPT_WEB_SEARCH)] if web else []) + defs([f for f in order if f["id"] in sight], False) + groups, of_name, to_name


class ChatGPT(Claude):
    """O motor do ia.Agente para o ChatGPT direto (POST /responses). A conversa vai inteira a cada pedido (store: false), e
    dentro de uma mensagem o que ele devolveu volta igual, com o raciocínio cifrado e as buscas."""
    name = "o ChatGPT API"
    reason = "todas (ChatGPT direto)"
    about_tools = ia.DIRECT_CHATGPT

    def __init__(self, key, model, record=None, log=print, kind="conversa:chatgpt"):
        super().__init__(key, model, record=record, log=log, kind=kind)

    def start(self, item_list, history_log, system, note, channel="correria"):
        self.tools, self.of_name, self.to_name = chatgpt_tools(item_list, web=self.web_search(channel))
        self.system = self.replace(system)
        self.msgs = [{"role": m["role"], "content": "\n".join(b["text"] for b in m["content"])} for m in messages(history_log, note, self.replace)]
        self.ids, self.iterations, self.sources = [], 0, []

    def _ask_for(self):
        body = {"model": self.model, "instructions": self.system, "input": self.msgs, "tools": self.tools}
        self.letters = len(json.dumps(body, ensure_ascii=False))
        beginning = time.time()
        try:
            r = P.openai_answer(self.key, body, timeout=150)
        except P.ProviderError as e:
            self.record(self.kind, self.model, e.usage, time.time() - beginning, e.technical)
            raise
        u, model = P.usage_chatgpt(r), str(r.get("model") or self.model)
        self.record(self.kind, model, u, time.time() - beginning, None)
        self.log(f"ChatGPT direto ({model}): {u['entrada']} tokens de entrada, {u['cache_lida']} lidos do cache, {u['cache_gravada']} "
                 f"gravados no cache, {u['saida']} de saída" + (f", {u['buscas']} buscas na web" if u["buscas"] else "") + ".")
        return r

    def _results(self, give_back, last):
        """Um function_call_output para cada chamada da resposta anterior, e as notas das guardas numa mensagem depois."""
        by_id, notes_list = self._merge_all(give_back)
        out = [{"type": "function_call_output", "call_id": i, "output": ("Erro: " if by_id[i][1] else "") + (by_id[i][0] or "(vazio)")} for i in self.ids]
        notes_list = [self.replace(n) for n in notes_list] + ([LAST] if last else [])
        return out + ([{"role": "user", "content": "\n".join(notes_list)}] if notes_list else []) or [{"role": "user", "content": NO_TEXT}]

    def iteration(self, give_back, last):
        if self.iterations:
            self.msgs += self._results(give_back, last)
        elif last:
            self.msgs.append({"role": "user", "content": LAST})
        self.iterations += 1
        r = self._ask_for()
        items = P._items(r.get("output"))
        self.msgs += items
        return self._read_chatgpt(r, items)

    def _read_chatgpt(self, r, items):
        self.ids = []
        text, sources, refused = P.chatgpt_parts(r)
        has_stopped = P.chatgpt_stop(r)
        if refused or has_stopped == "content_filter":
            self.log(f"ChatGPT direto: recusou ({has_stopped or 'recusa'}).")
            return {"chamar": [], "resposta": CHATGPT_REFUSAL}
        for x in sources:
            if x["url"] not in {y["url"] for y in self.sources} and len(self.sources) < MAX_SOURCES:
                self.sources.append(dict(x, titulo=x["titulo"] or x["url"]))
        if has_stopped:  # cortada: a chamada pode ter vindo pela metade
            return {"chamar": [], "resposta": text + ("\n\n(A resposta foi cortada: era grande demais.)" if text else TRUNCATED)}
        call_fn = []
        for b in items:
            if b.get("type") == "function_call":
                try:
                    args = json.loads(b.get("arguments") or "{}")
                except (TypeError, ValueError):
                    args = {}
                args = args if isinstance(args, dict) else {}
                name, i = str(b.get("name") or ""), str(b.get("call_id") or "")
                call_fn.append({"ferramenta": self.of_name.get(name, name), "resumo": str(args.pop(SUMMARY, "") or "").strip(), "argumentos": args, "_id": i})
                self.ids.append(i)
            elif b.get("type") == "web_search_call" and b.get("status") == "failed":
                self.log("ChatGPT direto: a busca na web não deu certo.")
        return {"chamar": call_fn, "resposta": text}
