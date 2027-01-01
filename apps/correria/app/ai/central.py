"""A central do CorrerIA: os outros 7 apps usam as chaves do Gemini, do Claude, do ChatGPT e do OpenRouter daqui sem nunca recebê-las. O CorrerIA publica
share/correria/central.json (sem segredo: o endereço e as rotas) e atende:

- POST /api/central/embeddings {textos, tipo} → {modelo, dim, vetores}: comparar pelo sentido (Gemini).
- POST /api/central/buscar {pergunta, instrucoes, formato, ia?} → {texto, dados?, fontes, modelo}: a busca com fonte.
- POST /api/central/gerar {ia, task_name, instructions, structure?, anexos?} → {data, ia, modelo, uso}: o mesmo pedido do
ai_task.generate_data.
- POST /api/central/transcrever {audio, ia?} → {texto, modelo, uso}: o Falar dos apps; com vozes: true (só o Gemini, até voices_seconds()
segundos), também vozes: [{voz, texto}].
- POST /api/central/pagina {url} → {url, titulo, texto, html, status, leitor, nome}: uma página que só se monta num navegador, pelo Leitor de página
(page_reading.py). Não usa chave de IA: vale com ele ligado, mesmo sem dividir as chaves.

Cada pedido leva Authorization: Bearer <a chave do correria.json do app> (comparada em tempo constante) e X-App: <o id do app>. 401: a
chave não confere; 403: «Os apps podem usar estas chaves» está desligada; 429 {espera}: o limite do dia ou do minuto do app; 503: sem a
chave ou o provedor fora; 502: o provedor recusou ou respondeu fora do formato; 400: o pedido. O contrato inteiro está no
contract-central.md, na skill ai-standards."""
import base64
import binascii
import contextlib
import hmac
import json
import math
import os
import re
import threading
import time
from datetime import date, datetime, timedelta

from data import tables
from integrations import apps as A
from integrations.page_reader import Refused
from services.page_reading import ENGINES
from shared import kept_copies, safe_files, speech_text as F
from ai import ai_files, openrouter
from ai import private_numbers
from ai import provider_apis as P
from ai import starting_models

ROUTE_LIST = {"/api/central/embeddings": "embeddings", "/api/central/buscar": "buscar", "/api/central/gerar": "gerar",
         "/api/central/transcrever": "transcrever", "/api/central/pagina": "pagina"}
FAMILY = {k: name for k, name, _ in A.FAMILY}
DEFAULT_LIMITS = {"gerar": 200, "buscar": 30, "transcrever": 100, "embeddings": 600, "pagina": 30}  # por app e por dia; embeddings, textos por minuto
LIMIT_OPTIONS = {"gerar": (50, 100, 200, 500, 1000), "buscar": (10, 30, 60, 100), "transcrever": (50, 100, 200, 300), "embeddings": (100, 300, 600, 1200), "pagina": (10, 30, 60, 100)}
MAX_LETTERS = 2000
MAX_QUESTION = 100_000
INSTRUCTIONS_LIMIT = 4000
MAX_INSTRUCTIONS = 200000  # o gerar: o pedido inteiro, como o do ai_task
AIS = {"correria.claude": ("claude", "Claude (pelo CorrerIA)"), "correria.gemini": ("gemini", "Gemini (pelo CorrerIA)"),
       "correria.chatgpt": ("chatgpt", "ChatGPT (pelo CorrerIA)"), "correria.openrouter": ("openrouter", "OpenRouter (pelo CorrerIA)")}
AI_NAME = {"claude": "Claude", "gemini": "Gemini", "chatgpt": "ChatGPT", "openrouter": "OpenRouter"}
# As que pesquisam na internet (o OpenRouter, não). Sem a ia no pedido (o contrato de antes), a busca vai pela primeira destas que tem a chave
SEARCH_ORDER = ("gemini", "claude", "chatgpt")
HERE = "correria"  # a Conversa, as IAs conectadas e o Testar contam no limite do Leitor de página; os assuntos acompanhados, no de pesquisas
PAGE_STATUS = {"link": 400, "desligado": 403, "sem_leitor": 503, "ocupado": 503}  # o resto é do site: 502


def voices_seconds():
    """A parte de uma conversa gravada que cabe, em base64, num pedido ao Google: 6 min e meio nos 20 MB de hoje."""
    return int(ai_files.attachments_mb() * 19.5) // 30 * 30


def limits(v):
    """Os limites guardados (o que não é uma das opções volta ao padrão)."""
    v = v if isinstance(v, dict) else {}
    return {k: v[k] if v.get(k) in LIMIT_OPTIONS[k] else DEFAULT_LIMITS[k] for k in DEFAULT_LIMITS}


def _write_json(file, d, mode=0o600):
    os.makedirs(os.path.dirname(file), exist_ok=True)
    tmp = f"{file}.{os.getpid()}.{threading.get_ident()}.tmp"
    try:
        with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode), "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
        os.chmod(tmp, mode)
        os.replace(tmp, file)
    except BaseException:
        with contextlib.suppress(OSError):  # A que falha não deixa o temporário na pasta
            os.remove(tmp)
        raise


class Refusal(Exception):
    """Uma resposta de erro da central: o status e o corpo."""

    def __init__(self, status, body):
        super().__init__(body.get("erro") or status)
        self.status, self.body = status, body
        self.limit = ""  # "day": o limite do dia do OpenRouter acabou (o fallback dele olha)


def _error(status, msg, **extra):
    return Refusal(status, dict({"erro": msg}, **extra))


def task(app, name):
    """O que o app pediu, tirado do task_name ("GerencIA: ler holerite" → "ler holerite"), para o Uso da IA dizer o que gasta. Sem o nome do
    app nem o site ou o serviço do fim ("ofertas de x.com" → "ofertas"), em minúsculas, até 40 letras. Vazio: a linha fica com o nome de
    sempre."""
    t = re.sub(r"^[^:·]{1,30}[:·]\s*", "", str(name or "")).strip()
    m = re.match(r"(.+?)\s+(?:de|da|do|das|dos|na|no|em)\s+(\S.*)$", t)
    if m and ("." in m.group(2) or m.group(2)[:1].isupper()):
        t = m.group(1)
    t = " ".join(re.sub(r"[\W_]+", " ", t.lower()).split())[:40].strip()
    return "" if t.replace(" ", "") in (str(app).lower(), "") else t

class Central:
    def __init__(self, file, share_dir, log=print, record=None, now=time.time, pages=None):
        """arq: /data/central.json (as contas do dia de cada app e quando cada um usou); record(tipo, modelo, uso,
        segundos, erro): o Uso da IA; pages: o Leitor de página (page_reading.PageReading)."""
        self.pages = pages
        self.file, self.share_dir, self.log, self.now = file, share_dir, log, now
        self.record = record or (lambda *a, **k: None)
        self.lock = threading.Lock()
        self.minute = {}  # app -> [(quando, textos)] dos embeddings do último minuto

    # ---------------------------------------------------------------- o central.json
    @property
    def public_file(self):
        return os.path.join(self.share_dir, "correria", "central.json")

    @staticmethod
    def info(cfg, url, ip_url, page=False):
        """O que vai no central.json (nenhum segredo). Desligada, só versao, url e ip_url; sem a chave do Gemini, sem
        embeddings nem buscar; em ia, só os provedores com chave (imagens e pesquisar false: o que aquela IA não faz)."""
        out = {"versao": 1, "url": url, "ip_url": ip_url, **({"pagina": {"rota": "/api/central/pagina"}} if page else {})}
        if not cfg.get("central_apps"):
            return out
        out["limites"] = {"pedido_mb": ai_files.attachments_mb(), "textos_por_pedido": tables.service_limit("gemini", "textos_por_pedido")}
        if cfg.get("gemini_chave"):
            out["embeddings"] = {"modelo": P.embedding_model(), "dim": P.DIM, "rota": "/api/central/embeddings"}
            out["transcrever"] = {"id": F.GEMINI, "nome": AIS[F.GEMINI][1], "modelo": P.speech_model("gemini"), "rota": "/api/central/transcrever", "vozes": voices_seconds(), "aviso": tables.speech_notice(F.GEMINI)}
        # As falas em texto que aceitam a ia no pedido (o transcrever de cima, sem ela, é sempre o Gemini)
        speeches = [i for i in (F.GEMINI, F.CHATGPT) if cfg.get(f"{AIS[i][0]}_chave")]
        if speeches:
            out["falas"] = {"rota": "/api/central/transcrever", "ia": [{"id": i, "nome": AIS[i][1], "aviso": tables.speech_notice(i)} for i in speeches]}
        # A busca com fonte (ia: os que têm chave); o modelo é o de quando o app não diz qual
        search = [i for i, (prov, _) in AIS.items() if prov in SEARCH_ORDER and cfg.get(f"{prov}_chave")]
        if search:
            prov = next(p for p in SEARCH_ORDER if cfg.get(f"{p}_chave"))
            out["buscar"] = {"modelo": cfg.get(f"{prov}_modelo") or starting_models.DEFAULT.get(prov, openrouter.FREE), "rota": "/api/central/buscar", "ia": search}
        ais = [{"id": i, "nome": name, "modelo": cfg.get(f"{prov}_modelo") or "", **({} if prov in SEARCH_ORDER else {"imagens": cfg.get(f"{prov}_fotos") is not False, "pesquisar": False})}
               for i, (prov, name) in AIS.items() if cfg.get(f"{prov}_chave")]
        if ais:
            out["gerar"] = {"rota": "/api/central/gerar", "pesquisar": True}  # Aceita o pesquisar
            out["ia"] = ais
        return out

    def publish(self, cfg, url, ip_url):
        """Grava o central.json (de uma vez: o temporário e o replace); sem chave nenhuma nem o Leitor de página, tira o arquivo."""
        file, page = self.public_file, bool(self.pages and self.pages.is_on(cfg))
        try:
            if not page and not any(cfg.get(f"{prov}_chave") for prov in AI_NAME):
                if os.path.exists(file):
                    os.remove(file)
                return None
            d = dict(self.info(cfg, url, ip_url, page), gravado_em=datetime.now().astimezone().isoformat(timespec="seconds"))
            _write_json(file, d, 0o644)
            return d
        except OSError as e:
            self.log("Central: não consegui gravar o central.json:", e)
            return None

    # ---------------------------------------------------------------- quem chama
    def app_key(self, app):
        d = safe_files.read_dict(os.path.join(self.share_dir, app, A.ARCHIVE_FILE))
        return str(d.get("chave") or "") if str(d.get("app") or app).lower() == app else ""

    def _who(self, hdr):
        app = str(hdr.get("X-App") or "").strip().lower()
        given = re.sub(r"^Bearer\s+", "", str(hdr.get("Authorization") or "").strip())
        expected = self.app_key(app) if app in FAMILY else ""
        # sempre a comparação inteira (o tempo não diz o quanto da chave acertou)
        if not (hmac.compare_digest(given.encode(), (expected or "-").encode()) and expected and given):
            raise _error(401, "A chave não confere: ligue de novo a integração com o CorrerIA no módulo.")
        return app

    # ---------------------------------------------------------------- os limites
    def _state(self):
        d = safe_files.read_dict(self.file)
        today = date.fromtimestamp(self.now()).isoformat()
        day = d.get("dia") if isinstance(d.get("dia"), dict) and d["dia"].get("data") == today else {"data": today, "contas": {}}
        return {"dia": day, "usado": d.get("usado") if isinstance(d.get("usado"), dict) else {}}

    def _reserve_slot(self, app, service, n, lim):
        now = self.now()
        with self.lock:
            if service == "embeddings":
                dialog = [(t, k) for t, k in self.minute.get(app, []) if now - t < 60]
                if sum(k for _, k in dialog) + n > lim["embeddings"]:
                    waits = max(1, math.ceil(dialog[0][0] + 60 - now)) if dialog else 60
                    raise _error(429, f"O limite de {lim['embeddings']} textos por minuto deste módulo acabou.", espera=waits)
                self.minute[app] = [*dialog, (now, n)]
            e = self._state()
            accounts = e["dia"]["contas"].setdefault(app, {})
            if service != "embeddings" and accounts.get(service, 0) + 1 > lim[service]:
                end = datetime.combine(date.fromtimestamp(now) + timedelta(days=1), datetime.min.time()).timestamp()
                raise _error(429, f"O limite de {lim[service]} pedidos por dia deste módulo acabou.", espera=max(1, math.ceil(end - now)))
            accounts[service] = accounts.get(service, 0) + (n if service == "embeddings" else 1)
            e["usado"].setdefault(app, {})[service] = datetime.fromtimestamp(now).astimezone().isoformat(timespec="seconds")
            try:
                _write_json(self.file, e)
            except OSError as error:
                self.log("Central: não consegui guardar as contas:", error)

    def count_here(self, service, cfg):
        """Mais um pedido do próprio CorrerIA no limite do dia. Recusa no fim do limite."""
        self._reserve_slot(HERE, service, 1, limits(cfg.get("central_limites")))

    def used(self):
        """Quem usou a central e quando: [{app, nome, servico, quando, hoje}], o mais recente primeiro."""
        e = self._state()
        names = {**FAMILY, HERE: "CorrerIA"}
        out = [{"app": a, "nome": names[a], "servico": s, "quando": q, "hoje": (e["dia"]["contas"].get(a) or {}).get(s, 0)}
               for a, srv in e["usado"].items() if a in names and isinstance(srv, dict) for s, q in srv.items() if s in DEFAULT_LIMITS]
        return sorted(out, key=lambda x: str(x["quando"]), reverse=True)

    # ---------------------------------------------------------------- as rotas
    def serve(self, route, hdr, body, cfg):
        """(status, corpo) de um pedido a /api/central/*; cfg: as chaves, os modelos, central_apps e central_limites."""
        try:
            service = ROUTE_LIST.get(route)
            if not service:
                raise _error(404, "Não achei.")
            app = self._who(hdr)
            if service != "pagina" and not cfg.get("central_apps"):
                raise _error(403, "A opção Dividir com os outros módulos está desligada no CorrerIA (Mais › Configurações › Integrações › Chaves para os módulos).")
            if not isinstance(body, dict):
                raise _error(400, "Pedido inválido.")
            try:
                request = {"embeddings": self._check_embeddings, "buscar": self._check_search, "pagina": self._conferir_pagina, "transcrever": self._check_transcribe, "gerar": self._check_generate}[service](body)
            except ValueError as e:
                raise _error(400, str(e)) from None
            return 200, {"embeddings": self._embeddings, "buscar": self._fetch, "pagina": self._page, "transcrever": self._transcribe, "gerar": self._generate}[service](app, request, cfg)
        except Refusal as r:
            return r.status, r.body

    def _call(self, app, kind, model, n, service, cfg, make):
        """Confere o limite, chama o provedor e conta no Uso da IA; os erros do provedor viram as respostas da central."""
        self._reserve_slot(app, service, n, limits(cfg.get("central_limites")))
        beginning = self.now()
        try:
            out, usage = make()
        except P.ProviderError as e:
            self.record(kind, e.usage.get("modelo") or model, e.usage, self.now() - beginning, e.technical)
            refusal = _error(e.status if e.status in (400, 429, 502) else 503, str(e), recusado=e.declined, **({"espera": e.waits or 60} if e.status == 429 else {}))
            refusal.limit = getattr(e, "limit", "")
            raise refusal from None
        self.record(kind, usage.get("modelo") or model, usage, self.now() - beginning, None)  # O que respondeu
        return out

    # embeddings
    @staticmethod
    def _check_embeddings(c):
        texts, kind = c.get("textos"), c.get("tipo") or "SEMANTIC_SIMILARITY"
        if kind not in P.TASK_TEXT:
            raise ValueError("tipo: " + ", ".join(P.TASK_TEXT) + ".")
        most = tables.service_limit("gemini", "textos_por_pedido")
        if not isinstance(texts, list) or not 1 <= len(texts) <= most:
            raise ValueError(f"textos: uma lista de 1 a {most} textos.")
        if any(not isinstance(t, str) or not t.strip() or len(t) > MAX_LETTERS for t in texts):
            raise ValueError(f"textos: cada um com 1 a {MAX_LETTERS} letras.")
        return {"textos": [private_numbers.clean(t) for t in texts], "tipo": kind}

    def _embeddings(self, app, p, cfg):
        if not cfg.get("gemini_chave"):
            raise _error(503, "O CorrerIA está sem a chave do Gemini.")

        def make():
            vs = P.vectors(cfg["gemini_chave"], p["textos"], p["tipo"])
            return vs, {"entrada": math.ceil(sum(len(t) for t in p["textos"]) / 4)}
        vs = self._call(app, f"sentido:{app}", P.embedding_model(), len(p["textos"]), "embeddings", cfg, make)
        return {"modelo": P.embedding_model(), "dim": P.DIM, "vetores": vs}

    # buscar
    @staticmethod
    def _check_search(c):
        qst, instr, fmt_kind = c.get("pergunta"), c.get("instrucoes") or "", c.get("formato") or "texto"
        if not isinstance(qst, str) or not qst.strip() or len(qst) > MAX_QUESTION:
            raise ValueError(f"pergunta: de 1 a {MAX_QUESTION} letras.")
        if not isinstance(instr, str) or len(instr) > INSTRUCTIONS_LIMIT:
            raise ValueError(f"instrucoes: até {INSTRUCTIONS_LIMIT} letras.")
        if fmt_kind not in ("texto", "json"):
            raise ValueError("formato: texto ou json.")
        qst = private_numbers.clean(qst)
        if private_numbers.looks_private(qst):  # vai para a Busca do Google: com um IMEI, um número de série ou um telefone, não vai
            raise ValueError("A pergunta tem um IMEI, um número de série ou um telefone: tire e mande de novo.")
        ia = c.get("ia")  # Quem busca; sem ia, o de antes (o Gemini, ou outro quando só ele tem chave)
        if ia is not None and ia not in AIS:
            raise ValueError("ia: " + " ou ".join(AIS) + ".")
        if ia is not None and AIS[ia][0] not in SEARCH_ORDER:
            raise ValueError(f"O {AI_NAME[AIS[ia][0]]} não pesquisa na internet: escolha outra IA.")
        return {"pergunta": qst, "instrucoes": private_numbers.clean(instr), "formato": fmt_kind, "ia": ia}

    def _fetch(self, app, p, cfg):
        prov = AIS[p["ia"]][0] if p["ia"] else next((x for x in SEARCH_ORDER if cfg.get(f"{x}_chave")), "gemini")
        key = cfg.get(f"{prov}_chave")
        if not key:
            raise _error(503, f"O CorrerIA está sem a chave do {AI_NAME[prov]}.")
        model = cfg.get(f"{prov}_modelo") or starting_models.DEFAULT.get(prov, openrouter.FREE)

        def make():
            r = P.do_research(prov, key, model, p["pergunta"], p["instrucoes"], p["formato"])
            return r, r.pop("uso")
        # Com a IA no nome, para o Agrupar por IA do Uso da IA
        return self._call(app, f"busca:{app}:{prov}", model, 1, "buscar", cfg, make)

    # pagina: o Leitor de página
    @staticmethod
    def _conferir_pagina(c):
        if not isinstance(c.get("url"), str) or not c["url"].strip():
            raise ValueError("url: o endereço da página.")
        return c["url"]

    def _page(self, app, url, cfg):
        try:
            return self.read_page(app, url, cfg)
        except Refused as e:
            raise _error(PAGE_STATUS.get(e.reason, 502), str(e), motivo=e.reason, **({"espera": 30} if e.reason == "ocupado" else {})) from None

    def read_page(self, app, url, cfg):
        """Uma página para um app (ou para a daqui, HERE), contada no limite do dia dele. Refused, ou Recusa no fim do limite."""
        if not self.pages:
            raise Refused("O Leitor de página está desligado no CorrerIA.", "desligado")
        self.pages.check(url, cfg)  # o link errado e o leitor desligado não gastam o limite
        self._reserve_slot(app, "pagina", 1, limits(cfg.get("central_limites")))
        page = self.pages.read(url)
        return {"url": page["url"], "titulo": page["title"], "texto": page["text"], "html": page["html"], "status": page["status"],
                "leitor": page["reader"], "nome": ENGINES[page["reader"]]}

    # transcrever: o áudio do Falar de um app, como o Assist manda (PCM de 16 kHz, 16 bits, mono), em base64
    @staticmethod
    def _check_transcribe(c):
        try:
            pcm = base64.b64decode(c["audio"], validate=True)
        except (KeyError, TypeError, ValueError, binascii.Error):
            raise ValueError("audio: o som em base64 (PCM de 16 kHz, 16 bits, mono).") from None
        voices = c.get("vozes") is True
        if not F.PCM_MIN <= len(pcm) <= (F.PCM_RATE * 2 * voices_seconds() if voices else F.PCM_MAX):
            raise ValueError("audio: de 0,4 segundo a " + (f"{voices_seconds() / 60:g}".replace(".", ",") + " minutos." if voices else "5 minutos."))
        ia = c.get("ia") or F.GEMINI
        if ia not in (F.GEMINI, F.CHATGPT):
            raise ValueError(f"ia: {F.GEMINI} ou {F.CHATGPT}.")
        if voices and ia != F.GEMINI:
            raise ValueError("vozes: só com o Gemini.")
        return {"audio": pcm, "vozes": voices, "ia": ia}

    def _transcribe(self, app, p, cfg):
        prov = AIS[p["ia"]][0]
        if not cfg.get(f"{prov}_chave"):
            raise _error(503, f"O CorrerIA está sem a chave do {AI_NAME[prov]}.")
        used, model = {}, P.speech_model("chatgpt" if prov == "chatgpt" else "gemini")

        def make():
            if prov == "chatgpt":
                has_left, used["uso"] = P.transcribe_chatgpt(cfg["chatgpt_chave"], p["audio"])
                return has_left, used["uso"]
            # A conversa leva mais tempo que uma frase
            has_left, used["uso"] = P.transcribe(cfg["gemini_chave"], p["audio"], **({"voices": True, "timeout": 240} if p["vozes"] else {}))
            return has_left, used["uso"]
        has_left = self._call(app, f"fala:{app}:{prov}" + (":escrever a conversa gravada" if p["vozes"] else ""), model, 1, "transcrever", cfg, make)
        return {**({"texto": "\n".join(v["texto"] for v in has_left), "vozes": has_left} if p["vozes"] else {"texto": has_left}),
                "modelo": model, "uso": self._usage(model, used["uso"])}

    @staticmethod
    def _usage(model, u):
        """O uso de um pedido, como o app recebe: os tokens e o custo estimado."""
        usd, no_price = P.account(model, u)
        return {"entrada": u.get("entrada", 0) + u.get("cache_lida", 0) + u.get("cache_gravada", 0), "saida": u.get("saida", 0),
                "custo_usd": usd,
                # O mês da tabela de preços
                "precos_de": P.prices_day()[:7],
                # Um modelo que a tabela ainda não tem: o custo_usd não conta tudo
                **({"sem_preco": True} if no_price else {})}

    # gerar
    @staticmethod
    def _check_generate(c):
        if c.get("ia") not in AIS:
            raise ValueError("ia: " + " ou ".join(AIS) + ".")
        instr = c.get("instructions")
        if not isinstance(instr, str) or not instr.strip() or len(instr) > MAX_INSTRUCTIONS:
            raise ValueError(f"instructions: de 1 a {MAX_INSTRUCTIONS} letras.")
        structure = c.get("structure")
        if structure not in (None, {}):
            P.schema(structure)  # confere (ValueError: 400)
        # A IA de pesquisar dos apps, com a busca na web (Claude e ChatGPT) ou a Busca do Google (Gemini); sem anexos
        do_research = c.get("pesquisar") is True
        attachments = ai_files.check_attachments(c.get("anexos"))
        if do_research and attachments:
            raise ValueError("anexos: não vão junto com pesquisar.")
        if do_research and AIS[c["ia"]][0] not in SEARCH_ORDER:
            raise ValueError(f"O {AI_NAME[AIS[c['ia']][0]]} não pesquisa na internet: escolha outra IA.")
        return {"ia": c["ia"], "task_name": str(c.get("task_name") or "")[:100], "instructions": private_numbers.clean(instr),
                "structure": structure or None, "anexos": attachments, "pesquisar": do_research}

    def _generate(self, app, p, cfg):
        """Pela IA que o app pediu. Só o limite do dia do OpenRouter passa para outra, a que a pessoa deixou no cartão dele; a resposta diz
        quem respondeu."""
        prov = AIS[p["ia"]][0]
        try:
            return self._gerar_por(prov, app, p, cfg)
        except Refusal as r:
            other = openrouter.fallback(cfg, r)
            if other not in AI_NAME:  # sem outra, ou a do Home Assistant, que os apps chamam sozinhos
                raise
            return self._gerar_por(other, app, p, cfg)

    def _gerar_por(self, prov, app, p, cfg):
        key, model = cfg.get(f"{prov}_chave"), cfg.get(f"{prov}_modelo") or starting_models.DEFAULT.get(prov, openrouter.FREE)
        if not key:
            raise _error(503, f"O CorrerIA está sem a chave do {AI_NAME[prov]}.")
        used = {}

        def make():
            data, usage, used["modelo"] = P.generate(prov, key, model, p["instructions"], p["structure"], p["anexos"], p["pesquisar"])
            used["uso"] = usage
            return data, usage
        t = task(app, p["task_name"])
        data = self._call(app, f"direta:{app}:{prov}" + (f":{t}" if t else ""), model, 1, "gerar", cfg, make)
        who = used.get("modelo") or model
        return {"data": data, "ia": f"correria.{prov}", "modelo": who, "uso": self._usage(who, used["uso"])}


class Costs:
    """O custo estimado das chamadas diretas (a Conversa, a central dos apps e o resto), em /data/custo_ia.json: por dia e por tipo, os
    tokens, as buscas e os US$. sem_preco: os modelos que responderam sem estar na tabela de preços; os tokens deles contam, o custo não."""
    FIELDS = ("chamadas", "entrada", "saida", "cache_lida", "cache_gravada", "buscas")

    def __init__(self, file, read=None, write=None):
        """ler(arq) e gravar(arq, dicionário): onde o app guarda (o banco)."""
        self.options = dict  # as opções da casa: por quantos dias guardar
        self.file, self.lock, self._read, self._write = file, threading.Lock(), read or safe_files.read_dict, write or _write_json

    def record(self, kind, model, usage, now=None):
        now, keep = now or datetime.now(), kept_copies.usage_days(self.options())
        usd, no_price = P.account(model, usage, now.date())
        with self.lock:
            d = self._read(self.file)
            days = d.get("dias") if isinstance(d.get("dias"), dict) else {}
            t = days.setdefault(now.date().isoformat(), {}).setdefault(str(kind)[:60], {})
            for k in self.FIELDS:
                t[k] = int(t.get(k) or 0) + (1 if k == "chamadas" else int((usage or {}).get(k) or 0))
            t["usd"] = round(float(t.get("usd") or 0) + usd, 6)
            if no_price:
                t["sem_preco"] = sorted({*(t.get("sem_preco") or []), *no_price})
            ia = P.provider(model)
            if ia:  # A IA de cada tipo (o Agrupar por IA do Uso da IA)
                t["ia"] = ia
            for stale in kept_copies.surplus(sorted(days, reverse=True), keep):
                del days[stale]
            self._write(self.file, {"dias": days})
        return usd

    def summary(self, today=None):
        """{hoje, semana, mes: US$; tipos: [{tipo, chamadas, entrada, saida, cache_lida, cache_gravada, buscas, usd, ia?}] do mês;
        sem_preco: os ids dos modelos do mês que não estão na tabela}."""
        today = today or date.today()
        days = self._read(self.file).get("dias") or {}
        total = lambda ks: round(sum(float(t.get("usd") or 0) for k in ks for t in (days.get(k) or {}).values() if isinstance(t, dict)), 4)
        week = [(today - timedelta(days=i)).isoformat() for i in range(7)]
        month = [k for k in days if k[:7] == today.isoformat()[:7]]
        kinds, no_price = {}, set()
        for k in month:
            for kind, t in (days.get(k) or {}).items():
                if isinstance(t, dict):
                    x = kinds.setdefault(kind, dict({c: 0 for c in self.FIELDS}, tipo=kind, usd=0.0))
                    for c in self.FIELDS:
                        x[c] += int(t.get(c) or 0)
                    x["usd"] = round(x["usd"] + float(t.get("usd") or 0), 4)
                    if t.get("ia") in AI_NAME:
                        x["ia"] = t["ia"]
                    no_price.update(t.get("sem_preco") or [])
        # O custo de cada dia do mês até hoje (o Custo por dia do cartão Uso da IA nos Gráficos)
        return {"hoje": total([today.isoformat()]), "semana": total(week), "mes": total(month), "precos_de": P.prices_day()[:7], "sem_preco": sorted(no_price),
                "tipos": sorted(kinds.values(), key=lambda x: -x["usd"])}
