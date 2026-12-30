"""A central do CorrerIA: os outros 7 apps usam as chaves do Gemini, do Claude, do ChatGPT e do OpenRouter daqui sem nunca recebê-las. O CorrerIA publica
share/correria/central.json (sem segredo: o endereço e as rotas) e atende:

- POST /api/central/embeddings {textos, tipo} → {modelo, dim, vetores}: comparar pelo sentido (Gemini).
- POST /api/central/buscar {pergunta, instrucoes, formato, ia?} → {texto, dados?, fontes, modelo}: a busca com fonte.
- POST /api/central/gerar {ia, task_name, instructions, structure?, anexos?} → {data, ia, modelo, uso}: o mesmo pedido do
ai_task.generate_data.
- POST /api/central/transcrever {audio, ia?} → {texto, modelo, uso}: o Falar dos apps; com vozes: true (só o Gemini, até VOZES_S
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
from shared import speech_text as F
from ai import openrouter
from ai import private_numbers
from ai import provider_apis as P
from ai import starting_models

ROTAS = {"/api/central/embeddings": "embeddings", "/api/central/buscar": "buscar", "/api/central/gerar": "gerar",
         "/api/central/transcrever": "transcrever", "/api/central/pagina": "pagina"}
FAMILIA = {k: nome for k, nome, _ in A.FAMILIA}
LIMITES_PADRAO = {"gerar": 200, "buscar": 30, "transcrever": 100, "embeddings": 600, "pagina": 30}  # por app e por dia; embeddings, textos por minuto
LIMITES_OPCOES = {"gerar": (50, 100, 200, 500, 1000), "buscar": (10, 30, 60, 100), "transcrever": (50, 100, 200, 300), "embeddings": (100, 300, 600, 1200), "pagina": (10, 30, 60, 100)}
VOZES_S = 390  # A parte de uma conversa gravada (6 min e meio: em base64, ainda cabe nos 20 MB de um pedido ao Google)
MAX_TEXTOS = 100
MAX_LETRAS = 2000
MAX_PERGUNTA = 2000
MAX_INSTRUCOES = 4000
MAX_INSTRUCTIONS = 200000  # o gerar: o pedido inteiro, como o do ai_task
IAS = {"correria.claude": ("claude", "Claude (pelo CorrerIA)"), "correria.gemini": ("gemini", "Gemini (pelo CorrerIA)"),
       "correria.chatgpt": ("chatgpt", "ChatGPT (pelo CorrerIA)"), "correria.openrouter": ("openrouter", "OpenRouter (pelo CorrerIA)")}
NOME_IA = {"claude": "Claude", "gemini": "Gemini", "chatgpt": "ChatGPT", "openrouter": "OpenRouter"}
# As que pesquisam na internet (o OpenRouter, não). Sem a ia no pedido (o contrato de antes), a busca vai pela primeira destas que tem a chave
ORDEM_BUSCA = ("gemini", "claude", "chatgpt")
DIAS_CUSTO = 120
HERE = "correria"  # a Conversa, as IAs conectadas e o Testar contam no limite do Leitor de página; os assuntos acompanhados, no de pesquisas
PAGE_STATUS = {"link": 400, "desligado": 403, "sem_leitor": 503, "ocupado": 503}  # o resto é do site: 502


def limites(v):
    """Os limites guardados (o que não é uma das opções volta ao padrão)."""
    v = v if isinstance(v, dict) else {}
    return {k: v[k] if v.get(k) in LIMITES_OPCOES[k] else LIMITES_PADRAO[k] for k in LIMITES_PADRAO}


def _gravar_json(arq, d, modo=0o600):
    os.makedirs(os.path.dirname(arq), exist_ok=True)
    tmp = f"{arq}.{os.getpid()}.{threading.get_ident()}.tmp"
    try:
        with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, modo), "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
        os.chmod(tmp, modo)
        os.replace(tmp, arq)
    except BaseException:
        with contextlib.suppress(OSError):  # A que falha não deixa o temporário na pasta
            os.remove(tmp)
        raise


def _ler_json(arq):
    try:
        with open(arq, encoding="utf-8") as f:
            v = json.load(f)
        return v if isinstance(v, dict) else {}
    except (OSError, ValueError):
        return {}


class Recusa(Exception):
    """Uma resposta de erro da central: o status e o corpo."""

    def __init__(self, status, corpo):
        super().__init__(corpo.get("erro") or status)
        self.status, self.corpo = status, corpo
        self.limit = ""  # "day": o limite do dia do OpenRouter acabou (o fallback dele olha)


def _erro(status, msg, **extra):
    return Recusa(status, dict({"erro": msg}, **extra))


def tarefa(app, nome):
    """O que o app pediu, tirado do task_name ("GerencIA: ler holerite" → "ler holerite"), para o Uso da IA dizer o que gasta. Sem o nome do
    app nem o site ou o serviço do fim ("ofertas de x.com" → "ofertas"), em minúsculas, até 40 letras. Vazio: a linha fica com o nome de
    sempre."""
    t = re.sub(r"^[^:·]{1,30}[:·]\s*", "", str(nome or "")).strip()
    m = re.match(r"(.+?)\s+(?:de|da|do|das|dos|na|no|em)\s+(\S.*)$", t)
    if m and ("." in m.group(2) or m.group(2)[:1].isupper()):
        t = m.group(1)
    t = " ".join(re.sub(r"[\W_]+", " ", t.lower()).split())[:40].strip()
    return "" if t.replace(" ", "") in (str(app).lower(), "") else t

class Central:
    def __init__(self, arq, share_dir, log=print, registrar=None, agora=time.time, pages=None):
        """arq: /data/central.json (as contas do dia de cada app e quando cada um usou); registrar(tipo, modelo, uso,
        segundos, erro): o Uso da IA; pages: o Leitor de página (page_reading.PageReading)."""
        self.pages = pages
        self.arq, self.share_dir, self.log, self.agora = arq, share_dir, log, agora
        self.registrar = registrar or (lambda *a, **k: None)
        self.trava = threading.Lock()
        self.minuto = {}  # app -> [(quando, textos)] dos embeddings do último minuto

    # ---------------------------------------------------------------- o central.json
    @property
    def arq_publico(self):
        return os.path.join(self.share_dir, "correria", "central.json")

    @staticmethod
    def info(cfg, url, ip_url, page=False):
        """O que vai no central.json (nenhum segredo). Desligada, só versao, url e ip_url; sem a chave do Gemini, sem
        embeddings nem buscar; em ia, só os provedores com chave (imagens e pesquisar false: o que aquela IA não faz)."""
        out = {"versao": 1, "url": url, "ip_url": ip_url, **({"pagina": {"rota": "/api/central/pagina"}} if page else {})}
        if not cfg.get("central_apps"):
            return out
        if cfg.get("gemini_chave"):
            out["embeddings"] = {"modelo": P.embedding_model(), "dim": P.DIM, "rota": "/api/central/embeddings"}
            out["transcrever"] = {"id": F.GEMINI, "nome": IAS[F.GEMINI][1], "modelo": P.speech_model("gemini"), "rota": "/api/central/transcrever", "vozes": VOZES_S, "aviso": tables.speech_notice(F.GEMINI)}
        # As falas em texto que aceitam a ia no pedido (o transcrever de cima, sem ela, é sempre o Gemini)
        falas = [i for i in (F.GEMINI, F.CHATGPT) if cfg.get(f"{IAS[i][0]}_chave")]
        if falas:
            out["falas"] = {"rota": "/api/central/transcrever", "ia": [{"id": i, "nome": IAS[i][1], "aviso": tables.speech_notice(i)} for i in falas]}
        # A busca com fonte (ia: os que têm chave); o modelo é o de quando o app não diz qual
        busca = [i for i, (prov, _) in IAS.items() if prov in ORDEM_BUSCA and cfg.get(f"{prov}_chave")]
        if busca:
            prov = next(p for p in ORDEM_BUSCA if cfg.get(f"{p}_chave"))
            out["buscar"] = {"modelo": cfg.get(f"{prov}_modelo") or starting_models.DEFAULT.get(prov, openrouter.FREE), "rota": "/api/central/buscar", "ia": busca}
        ias = [{"id": i, "nome": nome, "modelo": cfg.get(f"{prov}_modelo") or "", **({} if prov in ORDEM_BUSCA else {"imagens": cfg.get(f"{prov}_fotos") is not False, "pesquisar": False})}
               for i, (prov, nome) in IAS.items() if cfg.get(f"{prov}_chave")]
        if ias:
            out["gerar"] = {"rota": "/api/central/gerar", "pesquisar": True}  # Aceita o pesquisar
            out["ia"] = ias
        return out

    def publicar(self, cfg, url, ip_url):
        """Grava o central.json (de uma vez: o temporário e o replace); sem chave nenhuma nem o Leitor de página, tira o arquivo."""
        arq, page = self.arq_publico, bool(self.pages and self.pages.is_on(cfg))
        try:
            if not page and not any(cfg.get(f"{prov}_chave") for prov in NOME_IA):
                if os.path.exists(arq):
                    os.remove(arq)
                return None
            d = dict(self.info(cfg, url, ip_url, page), gravado_em=datetime.now().astimezone().isoformat(timespec="seconds"))
            _gravar_json(arq, d, 0o644)
            return d
        except OSError as e:
            self.log("Central: não consegui gravar o central.json:", e)
            return None

    # ---------------------------------------------------------------- quem chama
    def chave_do_app(self, app):
        d = _ler_json(os.path.join(self.share_dir, app, A.ARQUIVO))
        return str(d.get("chave") or "") if str(d.get("app") or app).lower() == app else ""

    def _quem(self, cab):
        app = str(cab.get("X-App") or "").strip().lower()
        dada = re.sub(r"^Bearer\s+", "", str(cab.get("Authorization") or "").strip())
        esperada = self.chave_do_app(app) if app in FAMILIA else ""
        # sempre a comparação inteira (o tempo não diz o quanto da chave acertou)
        if not (hmac.compare_digest(dada.encode(), (esperada or "-").encode()) and esperada and dada):
            raise _erro(401, "A chave não confere: ligue de novo a integração com o CorrerIA no módulo.")
        return app

    # ---------------------------------------------------------------- os limites
    def _estado(self):
        d = _ler_json(self.arq)
        hoje = date.fromtimestamp(self.agora()).isoformat()
        dia = d.get("dia") if isinstance(d.get("dia"), dict) and d["dia"].get("data") == hoje else {"data": hoje, "contas": {}}
        return {"dia": dia, "usado": d.get("usado") if isinstance(d.get("usado"), dict) else {}}

    def _reservar(self, app, servico, n, lim):
        agora = self.agora()
        with self.trava:
            if servico == "embeddings":
                janela = [(t, k) for t, k in self.minuto.get(app, []) if agora - t < 60]
                if sum(k for _, k in janela) + n > lim["embeddings"]:
                    espera = max(1, math.ceil(janela[0][0] + 60 - agora)) if janela else 60
                    raise _erro(429, f"O limite de {lim['embeddings']} textos por minuto deste módulo acabou.", espera=espera)
                self.minuto[app] = [*janela, (agora, n)]
            e = self._estado()
            contas = e["dia"]["contas"].setdefault(app, {})
            if servico != "embeddings" and contas.get(servico, 0) + 1 > lim[servico]:
                fim = datetime.combine(date.fromtimestamp(agora) + timedelta(days=1), datetime.min.time()).timestamp()
                raise _erro(429, f"O limite de {lim[servico]} pedidos por dia deste módulo acabou.", espera=max(1, math.ceil(fim - agora)))
            contas[servico] = contas.get(servico, 0) + (n if servico == "embeddings" else 1)
            e["usado"].setdefault(app, {})[servico] = datetime.fromtimestamp(agora).astimezone().isoformat(timespec="seconds")
            try:
                _gravar_json(self.arq, e)
            except OSError as erro:
                self.log("Central: não consegui guardar as contas:", erro)

    def count_here(self, service, cfg):
        """Mais um pedido do próprio CorrerIA no limite do dia. Recusa no fim do limite."""
        self._reservar(HERE, service, 1, limites(cfg.get("central_limites")))

    def usado(self):
        """Quem usou a central e quando: [{app, nome, servico, quando, hoje}], o mais recente primeiro."""
        e = self._estado()
        names = {**FAMILIA, HERE: "CorrerIA"}
        out = [{"app": a, "nome": names[a], "servico": s, "quando": q, "hoje": (e["dia"]["contas"].get(a) or {}).get(s, 0)}
               for a, srv in e["usado"].items() if a in names and isinstance(srv, dict) for s, q in srv.items() if s in LIMITES_PADRAO]
        return sorted(out, key=lambda x: str(x["quando"]), reverse=True)

    # ---------------------------------------------------------------- as rotas
    def atender(self, rota, cab, corpo, cfg):
        """(status, corpo) de um pedido a /api/central/*; cfg: as chaves, os modelos, central_apps e central_limites."""
        try:
            servico = ROTAS.get(rota)
            if not servico:
                raise _erro(404, "Não achei.")
            app = self._quem(cab)
            if servico != "pagina" and not cfg.get("central_apps"):
                raise _erro(403, "A central está desligada no CorrerIA (Configurações › Integrações › Chaves para os módulos).")
            if not isinstance(corpo, dict):
                raise _erro(400, "Pedido inválido.")
            try:
                pedido = getattr(self, "_conferir_" + servico)(corpo)
            except ValueError as e:
                raise _erro(400, str(e)) from None
            return 200, getattr(self, "_" + servico)(app, pedido, cfg)
        except Recusa as r:
            return r.status, r.corpo

    def _chamar(self, app, tipo, modelo, n, servico, cfg, fazer):
        """Confere o limite, chama o provedor e conta no Uso da IA; os erros do provedor viram as respostas da central."""
        self._reservar(app, servico, n, limites(cfg.get("central_limites")))
        comeco = self.agora()
        try:
            out, uso = fazer()
        except P.ErroProvedor as e:
            self.registrar(tipo, e.uso.get("modelo") or modelo, e.uso, self.agora() - comeco, e.tecnico)
            refusal = _erro(e.status if e.status in (400, 429, 502) else 503, str(e), **({"espera": e.espera or 60} if e.status == 429 else {}))
            refusal.limit = getattr(e, "limit", "")
            raise refusal from None
        self.registrar(tipo, uso.get("modelo") or modelo, uso, self.agora() - comeco, None)  # O que respondeu
        return out

    # embeddings
    @staticmethod
    def _conferir_embeddings(c):
        textos, tipo = c.get("textos"), c.get("tipo") or "SEMANTIC_SIMILARITY"
        if tipo not in P.TASK_TEXT:
            raise ValueError("tipo: " + ", ".join(P.TASK_TEXT) + ".")
        if not isinstance(textos, list) or not 1 <= len(textos) <= MAX_TEXTOS:
            raise ValueError(f"textos: uma lista de 1 a {MAX_TEXTOS} textos.")
        if any(not isinstance(t, str) or not t.strip() or len(t) > MAX_LETRAS for t in textos):
            raise ValueError(f"textos: cada um com 1 a {MAX_LETRAS} letras.")
        return {"textos": [private_numbers.clean(t) for t in textos], "tipo": tipo}

    def _embeddings(self, app, p, cfg):
        if not cfg.get("gemini_chave"):
            raise _erro(503, "O CorrerIA está sem a chave do Gemini.")

        def fazer():
            vs = P.vetores(cfg["gemini_chave"], p["textos"], p["tipo"])
            return vs, {"entrada": math.ceil(sum(len(t) for t in p["textos"]) / 4)}
        vs = self._chamar(app, f"sentido:{app}", P.embedding_model(), len(p["textos"]), "embeddings", cfg, fazer)
        return {"modelo": P.embedding_model(), "dim": P.DIM, "vetores": vs}

    # buscar
    @staticmethod
    def _conferir_buscar(c):
        perg, instr, formato = c.get("pergunta"), c.get("instrucoes") or "", c.get("formato") or "texto"
        if not isinstance(perg, str) or not perg.strip() or len(perg) > MAX_PERGUNTA:
            raise ValueError(f"pergunta: de 1 a {MAX_PERGUNTA} letras.")
        if not isinstance(instr, str) or len(instr) > MAX_INSTRUCOES:
            raise ValueError(f"instrucoes: até {MAX_INSTRUCOES} letras.")
        if formato not in ("texto", "json"):
            raise ValueError("formato: texto ou json.")
        perg = private_numbers.clean(perg)
        if private_numbers.looks_private(perg):  # vai para a Busca do Google: com um IMEI, um número de série ou um telefone, não vai
            raise ValueError("A pergunta tem um IMEI, um número de série ou um telefone: tire e mande de novo.")
        ia = c.get("ia")  # Quem busca; sem ia, o de antes (o Gemini, ou outro quando só ele tem chave)
        if ia is not None and ia not in IAS:
            raise ValueError("ia: " + " ou ".join(IAS) + ".")
        if ia is not None and IAS[ia][0] not in ORDEM_BUSCA:
            raise ValueError(f"O {NOME_IA[IAS[ia][0]]} não pesquisa na internet: escolha outra IA.")
        return {"pergunta": perg, "instrucoes": private_numbers.clean(instr), "formato": formato, "ia": ia}

    def _buscar(self, app, p, cfg):
        prov = IAS[p["ia"]][0] if p["ia"] else next((x for x in ORDEM_BUSCA if cfg.get(f"{x}_chave")), "gemini")
        chave = cfg.get(f"{prov}_chave")
        if not chave:
            raise _erro(503, f"O CorrerIA está sem a chave do {NOME_IA[prov]}.")
        modelo = cfg.get(f"{prov}_modelo") or starting_models.DEFAULT.get(prov, openrouter.FREE)

        def fazer():
            r = P.pesquisar(prov, chave, modelo, p["pergunta"], p["instrucoes"], p["formato"])
            return r, r.pop("uso")
        # Com a IA no nome, para o Agrupar por IA do Uso da IA
        return self._chamar(app, f"busca:{app}:{prov}", modelo, 1, "buscar", cfg, fazer)

    # pagina: o Leitor de página
    @staticmethod
    def _conferir_pagina(c):
        if not isinstance(c.get("url"), str) or not c["url"].strip():
            raise ValueError("url: o endereço da página.")
        return c["url"]

    def _pagina(self, app, url, cfg):
        try:
            return self.read_page(app, url, cfg)
        except Refused as e:
            raise _erro(PAGE_STATUS.get(e.reason, 502), str(e), motivo=e.reason, **({"espera": 30} if e.reason == "ocupado" else {})) from None

    def read_page(self, app, url, cfg):
        """Uma página para um app (ou para a daqui, HERE), contada no limite do dia dele. Refused, ou Recusa no fim do limite."""
        if not self.pages:
            raise Refused("O Leitor de página está desligado no CorrerIA.", "desligado")
        self.pages.check(url, cfg)  # o link errado e o leitor desligado não gastam o limite
        self._reservar(app, "pagina", 1, limites(cfg.get("central_limites")))
        page = self.pages.read(url)
        return {"url": page["url"], "titulo": page["title"], "texto": page["text"], "html": page["html"], "status": page["status"],
                "leitor": page["reader"], "nome": ENGINES[page["reader"]]}

    # transcrever: o áudio do Falar de um app, como o Assist manda (PCM de 16 kHz, 16 bits, mono), em base64
    @staticmethod
    def _conferir_transcrever(c):
        try:
            pcm = base64.b64decode(c["audio"], validate=True)
        except (KeyError, TypeError, ValueError, binascii.Error):
            raise ValueError("audio: o som em base64 (PCM de 16 kHz, 16 bits, mono).") from None
        vozes = c.get("vozes") is True
        if not F.PCM_MIN <= len(pcm) <= (F.PCM_TAXA * 2 * VOZES_S if vozes else F.PCM_MAX):
            raise ValueError("audio: de 0,4 segundo a " + ("6 minutos e meio." if vozes else "2 minutos."))
        ia = c.get("ia") or F.GEMINI
        if ia not in (F.GEMINI, F.CHATGPT):
            raise ValueError(f"ia: {F.GEMINI} ou {F.CHATGPT}.")
        if vozes and ia != F.GEMINI:
            raise ValueError("vozes: só com o Gemini.")
        return {"audio": pcm, "vozes": vozes, "ia": ia}

    def _transcrever(self, app, p, cfg):
        prov = IAS[p["ia"]][0]
        if not cfg.get(f"{prov}_chave"):
            raise _erro(503, f"O CorrerIA está sem a chave do {NOME_IA[prov]}.")
        usado, modelo = {}, P.speech_model("chatgpt" if prov == "chatgpt" else "gemini")

        def fazer():
            if prov == "chatgpt":
                saiu, usado["uso"] = P.transcrever_chatgpt(cfg["chatgpt_chave"], p["audio"])
                return saiu, usado["uso"]
            # A conversa leva mais tempo que uma frase
            saiu, usado["uso"] = P.transcrever(cfg["gemini_chave"], p["audio"], **({"vozes": True, "timeout": 240} if p["vozes"] else {}))
            return saiu, usado["uso"]
        saiu = self._chamar(app, f"fala:{app}:{prov}" + (":escrever a conversa gravada" if p["vozes"] else ""), modelo, 1, "transcrever", cfg, fazer)
        return {**({"texto": "\n".join(v["texto"] for v in saiu), "vozes": saiu} if p["vozes"] else {"texto": saiu}),
                "modelo": modelo, "uso": self._uso(modelo, usado["uso"])}

    @staticmethod
    def _uso(modelo, u):
        """O uso de um pedido, como o app recebe: os tokens e o custo estimado."""
        usd, sem_preco = P.conta(modelo, u)
        return {"entrada": u.get("entrada", 0) + u.get("cache_lida", 0) + u.get("cache_gravada", 0), "saida": u.get("saida", 0),
                "custo_usd": usd,
                # O mês da tabela de preços
                "precos_de": P.prices_day()[:7],
                # Um modelo que a tabela ainda não tem: o custo_usd não conta tudo
                **({"sem_preco": True} if sem_preco else {})}

    # gerar
    @staticmethod
    def _conferir_gerar(c):
        if c.get("ia") not in IAS:
            raise ValueError("ia: " + " ou ".join(IAS) + ".")
        instr = c.get("instructions")
        if not isinstance(instr, str) or not instr.strip() or len(instr) > MAX_INSTRUCTIONS:
            raise ValueError(f"instructions: de 1 a {MAX_INSTRUCTIONS} letras.")
        estrutura = c.get("structure")
        if estrutura not in (None, {}):
            P.esquema(estrutura)  # confere (ValueError: 400)
        # A IA de pesquisar dos apps, com a busca na web (Claude e ChatGPT) ou a Busca do Google (Gemini); sem anexos
        pesquisar = c.get("pesquisar") is True
        anexos = P.conferir_anexos(c.get("anexos"))
        if pesquisar and anexos:
            raise ValueError("anexos: não vão junto com pesquisar.")
        if pesquisar and IAS[c["ia"]][0] not in ORDEM_BUSCA:
            raise ValueError(f"O {NOME_IA[IAS[c['ia']][0]]} não pesquisa na internet: escolha outra IA.")
        return {"ia": c["ia"], "task_name": str(c.get("task_name") or "")[:100], "instructions": private_numbers.clean(instr),
                "structure": estrutura or None, "anexos": anexos, "pesquisar": pesquisar}

    def _gerar(self, app, p, cfg):
        """Pela IA que o app pediu. Só o limite do dia do OpenRouter passa para outra, a que a pessoa deixou no cartão dele; a resposta diz
        quem respondeu."""
        prov = IAS[p["ia"]][0]
        try:
            return self._gerar_por(prov, app, p, cfg)
        except Recusa as r:
            other = openrouter.fallback(cfg, r)
            if other not in NOME_IA:  # sem outra, ou a do Home Assistant, que os apps chamam sozinhos
                raise
            return self._gerar_por(other, app, p, cfg)

    def _gerar_por(self, prov, app, p, cfg):
        chave, modelo = cfg.get(f"{prov}_chave"), cfg.get(f"{prov}_modelo") or starting_models.DEFAULT.get(prov, openrouter.FREE)
        if not chave:
            raise _erro(503, f"O CorrerIA está sem a chave do {NOME_IA[prov]}.")
        usado = {}

        def fazer():
            dados, uso, usado["modelo"] = P.gerar(prov, chave, modelo, p["instructions"], p["structure"], p["anexos"], p["pesquisar"])
            usado["uso"] = uso
            return dados, uso
        t = tarefa(app, p["task_name"])
        dados = self._chamar(app, f"direta:{app}:{prov}" + (f":{t}" if t else ""), modelo, 1, "gerar", cfg, fazer)
        quem = usado.get("modelo") or modelo
        return {"data": dados, "ia": f"correria.{prov}", "modelo": quem, "uso": self._uso(quem, usado["uso"])}


class Custos:
    """O custo estimado das chamadas diretas (a Conversa, a central dos apps e o resto), em /data/custo_ia.json: por dia e por tipo, os
    tokens, as buscas e os US$. sem_preco: os modelos que responderam sem estar na tabela de preços; os tokens deles contam, o custo não."""
    CAMPOS = ("chamadas", "entrada", "saida", "cache_lida", "cache_gravada", "buscas")

    def __init__(self, arq, ler=None, gravar=None):
        """ler(arq) e gravar(arq, dicionário): onde o app guarda (o banco)."""
        self.arq, self.trava, self._ler, self._gravar = arq, threading.Lock(), ler or _ler_json, gravar or _gravar_json

    def registrar(self, tipo, modelo, uso, agora=None):
        agora = agora or datetime.now()
        usd, sem_preco = P.conta(modelo, uso, agora.date())
        with self.trava:
            d = self._ler(self.arq)
            dias = d.get("dias") if isinstance(d.get("dias"), dict) else {}
            t = dias.setdefault(agora.date().isoformat(), {}).setdefault(str(tipo)[:60], {})
            for k in self.CAMPOS:
                t[k] = int(t.get(k) or 0) + (1 if k == "chamadas" else int((uso or {}).get(k) or 0))
            t["usd"] = round(float(t.get("usd") or 0) + usd, 6)
            if sem_preco:
                t["sem_preco"] = sorted({*(t.get("sem_preco") or []), *sem_preco})
            ia = P.provedor(modelo)
            if ia:  # A IA de cada tipo (o Agrupar por IA do Uso da IA)
                t["ia"] = ia
            for velho in sorted(dias)[:-DIAS_CUSTO]:
                del dias[velho]
            self._gravar(self.arq, {"dias": dias})
        return usd

    def resumo(self, hoje=None):
        """{hoje, semana, mes: US$; tipos: [{tipo, chamadas, entrada, saida, cache_lida, cache_gravada, buscas, usd, ia?}] do mês;
        sem_preco: os ids dos modelos do mês que não estão na tabela}."""
        hoje = hoje or date.today()
        dias = self._ler(self.arq).get("dias") or {}
        soma = lambda ks: round(sum(float(t.get("usd") or 0) for k in ks for t in (dias.get(k) or {}).values() if isinstance(t, dict)), 4)
        semana = [(hoje - timedelta(days=i)).isoformat() for i in range(7)]
        mes = [k for k in dias if k[:7] == hoje.isoformat()[:7]]
        tipos, sem_preco = {}, set()
        for k in mes:
            for tipo, t in (dias.get(k) or {}).items():
                if isinstance(t, dict):
                    x = tipos.setdefault(tipo, dict({c: 0 for c in self.CAMPOS}, tipo=tipo, usd=0.0))
                    for c in self.CAMPOS:
                        x[c] += int(t.get(c) or 0)
                    x["usd"] = round(x["usd"] + float(t.get("usd") or 0), 4)
                    if t.get("ia") in NOME_IA:
                        x["ia"] = t["ia"]
                    sem_preco.update(t.get("sem_preco") or [])
        # O custo de cada dia do mês até hoje (o Custo por dia do cartão Uso da IA nos Gráficos)
        return {"hoje": soma([hoje.isoformat()]), "semana": soma(semana), "mes": soma(mes), "precos_de": P.prices_day()[:7], "sem_preco": sorted(sem_preco),
                "tipos": sorted(tipos.values(), key=lambda x: -x["usd"])}
