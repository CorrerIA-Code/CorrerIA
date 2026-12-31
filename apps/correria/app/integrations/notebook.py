"""O Gemini Notebook do Google (notebook.google.com), pela API dele (Public Preview), só para mandar: cada envio é uma fonte nova no
notebook escolhido. A API ainda não troca, não apaga, não lê nem pergunta; a conferência de todo dia (`descobrir`) avisa no cartão quando
isso mudar.

O login é OAuth 2.0 com o cliente «App para computador» que a pessoa cria no Google Cloud: o endereço de retorno é no próprio aparelho
(não abre, e tudo bem), ela cola o endereço final, e o CorrerIA troca o código pelo refresh token. O id, o segredo e os tokens ficam só
no /data (600); para a tela só volta o fim (••••1234).

O que vai: o Resumo do mês (dia 1, às 6 h), o `notebook_guardar` da Conversa e os arquivos que os apps deixam em
`share/<app>/notebook/entrada/<slug>.md|.pdf|.jpg|.png`, com o `<slug>.json` opcional {titulo, app, pedido_em}. O estado vai para
`share/correria/notebook/estado.json` (o contrato no contract-google.md, na skill ai-standards). O mesmo conteúdo com o mesmo título
nunca vai duas vezes (sha256); as criações respeitam o tanto por minuto da tabela e o 429. Quem diz que o notebook está cheio é o Google: o cartão
guarda com quantas fontes foi (cheio_em), e o próximo envio que der certo tira."""
import functools
import glob
import hashlib
import http.client
import json
import os
import re
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
import contextlib

from data import tables
from shared import ai_errors, api_versions, key_domains, safe_files

API = "https://notebook.googleapis.com/{v}"
UPLOAD = "https://notebook.googleapis.com/upload/{v}"
DISCOVERY = "https://notebook.googleapis.com/$discovery/rest?version={v}"
AUTHORIZE = "https://accounts.google.com/o/oauth2/{v}/auth"
TOKEN = "https://oauth2.googleapis.com/token"
SCOPE = "https://www.googleapis.com/auth/notebook"
RETURN_URL = "http://127.0.0.1:8765"  # o retorno no próprio aparelho (cliente «App para computador»): a página não abre, e tudo bem

# O cheio, como o Google diz quando recusa uma fonte nova (um 400 de precondição ou de argumento, sobre as fontes e o limite delas); o 429 continua
# sendo o espere e tente de novo. Cheio, a pasta tenta de novo a cada meia hora.
FULL_STATUS = ("FAILED_PRECONDITION", "INVALID_ARGUMENT")
FULL_RE = re.compile(r"\bsources?\b", re.I)
# e o tamanho de uma fonte: vem antes, porque a frase também fala de fonte e de limite
TAMANHO_RE = re.compile(r"\b(size|bytes|payload|words|too (?:large|long|big))\b", re.I)
LIMIT_RE = re.compile(r"\b(limit|maximum|max|too many|exceed\w*|full)\b", re.I)
FULL_AGAIN = 1800
# os métodos que a API tem hoje; um novo (ler, perguntar, apagar…) aparece no cartão
KNOWN = frozenset({"notebooks.create", "notebooks.get", "notebooks.list", "notebooks.patch",
                        "notebooks.sources.create", "notebooks.sources.get", "notebooks.sources.list", "notebooks.sources.upload"})
KINDS = {".md": "text/markdown", ".pdf": "application/pdf", ".jpg": "image/jpeg", ".png": "image/png"}
SLUG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,120}$")
APP_RE = re.compile(r"^[a-z0-9]{1,20}$")
MAX_LAST = 30
MONTHS = ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro")
# a regra do InventarIA vale aqui: nunca o IMEI, o número de série nem o telefone
SENSITIVE_RE = re.compile(r"(imei|n[uú]mero de s[eé]rie|\bserial\b|\bs/?n\b|telefone|celular\s*:|whats(app)?\s*:|\+?55\s?\(?\d{2}\)?\s?9?\d{4}-?\d{4}|\(\d{2}\)\s?9?\d{4}-?\d{4})", re.I)
FULL = "O notebook está cheio: apague fontes antigas em notebook.google.com ou crie um notebook novo."


class NotebookError(ValueError):
    """Uma falha com a frase para a pessoa (um ValueError: o servidor responde 400 com ela, e a ferramenta devolve como erro)."""


class FullError(NotebookError):
    """O Google recusou a fonte nova porque o notebook está cheio."""

    def __init__(self):
        super().__init__(FULL)


class RetryError(NotebookError):
    """Uma falha de agora (a rede, o 429, o Google fora): o arquivo fica para a próxima vez."""


def end(s):
    """Só o fim de um segredo: ••••1234."""
    s = str(s or "")
    return f"••••{s[-4:]}" if len(s) >= 8 else ("••••" if s else "")


def check_client(client_id, client_secret):
    """O ID e a chave secreta do cliente do Google Cloud, sem espaços; NotebookError quando não parecem certos."""
    cid, sec = str(client_id or "").strip(), str(client_secret or "").strip()
    if not re.fullmatch(r"[0-9]{6,30}-[a-z0-9]{10,64}\.apps\.googleusercontent\.com", cid):
        raise NotebookError("O ID do cliente termina em .apps.googleusercontent.com: copie de novo do Google Cloud.")
    if not re.fullmatch(r"[A-Za-z0-9_-]{10,80}", sec):
        raise NotebookError("A chave secreta do cliente não parece certa: copie de novo do Google Cloud.")
    return cid, sec


def without_sensitive(text):
    """Tira as linhas com IMEI, número de série ou telefone (a regra do InventarIA)."""
    return "\n".join(l for l in str(text or "").split("\n") if not SENSITIVE_RE.search(l))


def now_iso(t=None):
    """ISO 8601 com o fuso (2026-12-13T21:40:00-03:00)."""
    return datetime.fromtimestamp(t if t is not None else time.time()).astimezone().isoformat(timespec="seconds")


def last_month(today):
    a, m = (today.year, today.month - 1) if today.month > 1 else (today.year - 1, 12)
    return a, m


def month_title(a, m):
    return f"Casa — {MONTHS[m - 1]} de {a}"


def json_to_md(v, level=0, limit=400):
    """Um JSON qualquer (o indicadores de um app) em linhas de Markdown, até limite linhas."""
    out = []

    def advances(x, n, name=""):
        if len(out) >= limit:
            return
        pre = "  " * n + "- "
        if isinstance(x, dict):
            if name:
                out.append(f"{pre}{name}:")
                n += 1
            for k, y in x.items():
                advances(y, n, str(k))
        elif isinstance(x, list):
            if name:
                out.append(f"{pre}{name}:")
                n += 1
            for y in x:
                advances(y, n)
        else:
            out.append(f"{pre}{name + ': ' if name else ''}{x}")
    advances(v, level)
    return "\n".join(out)


def methods(doc):
    """Os ids dos métodos do documento de descoberta (notebooks.sources.create…)."""
    out = set()

    def advances(r):
        if not isinstance(r, dict):
            return
        for m in (r.get("methods") or {}).values():
            if isinstance(m, dict) and isinstance(m.get("id"), str):
                out.add(m["id"])
        for sub in (r.get("resources") or {}).values():
            advances(sub)
    advances(doc)
    return out


class Notebook:
    def __init__(self, file, share_dir, log=print, open_=None, now=time.time, snooze=time.sleep, api=API, upload=UPLOAD,
                 token=TOKEN, discovery=DISCOVERY, is_enabled=None):
        self.file, self.share_dir, self.log = file, share_dir, log
        self.is_enabled = is_enabled or (lambda: True)  # a chave do cartão (no servidor, o notebook_on do config)
        self.open_ = open_ or functools.partial(key_domains.open_with_key, "google")
        self.now, self.snooze = now, snooze
        self.api, self.upload, self.token_url, self.discovery = api, upload, token, discovery
        self.lock = threading.RLock()
        self._created = []  # quando foi cada criação de fonte (os 20 por minuto)

    def _url(self, which, rest=""):
        return api_versions.address("gemini_notebook", {"api": self.api, "upload": self.upload, "descoberta": self.discovery}[which]) + rest

    # ---- o arquivo (só no /data, 600)
    def read(self):
        return safe_files.read_dict(self.file)

    def write(self, d):
        d.pop("plano", None)  # O Plano do Google saiu; o de antes some na próxima gravação
        write_owner_only(self.file, json.dumps(d, ensure_ascii=False))

    def do_change(self, **k):
        with self.lock:
            d = self.read()
            d.update(k)
            self.write(d)
            return d

    def is_connected(self, d=None):
        d = self.read() if d is None else d
        return bool(d.get("refresh_token") and d.get("client_id") and d.get("client_secret"))

    def is_ready(self, d=None):
        """Conectado e com um notebook escolhido: dá para mandar."""
        d = self.read() if d is None else d
        return self.is_connected(d) and bool((d.get("notebook") or {}).get("id"))

    def send_on(self, item, d=None):
        """As chaves do cartão: resumo (de início ligado), guardar e pasta (ligados)."""
        d = self.read() if d is None else d
        return (d.get("enviar") or {}).get(item, True) is not False

    def public_item(self):
        """O que a tela vê (sem os segredos, só o fim)."""
        d = self.read()
        used, full_in = int(d.get("fontes") or 0), int(d.get("cheio_em") or 0)
        nb = d.get("notebook") or {}
        return {"cliente": end(d.get("client_id")), "tem_segredo": bool(d.get("client_secret")), "conectado": self.is_connected(d),
                "notebook": {"id": nb.get("id") or "", "nome": nb.get("nome") or ""},
                "fontes": used, "cheio": bool(full_in), "cheio_em": full_in,
                "enviar": {k: self.send_on(k, d) for k in ("resumo", "guardar", "pasta")},
                "ultimos": (d.get("ultimos") or [])[:10], "erro": d.get("erro") or "",
                "novidades": sorted(d.get("novidades") or [])}  # os métodos novos, só no registro

    # ---- o login
    def save_client(self, client_id, client_secret):
        cid, sec = check_client(client_id, client_secret)
        with self.lock:
            d = self.read()
            if d.get("client_id") != cid:  # outro cliente: o login de antes não vale
                for k in ("refresh_token", "access_token", "expira"):
                    d.pop(k, None)
            d.update(client_id=cid, client_secret=sec, erro="")
            self.write(d)

    def login_address(self):
        d = self.read()
        if not d.get("client_id"):
            raise NotebookError("Primeiro o ID e a chave secreta do cliente.")
        state = secrets.token_urlsafe(16)
        self.do_change(estado=state)
        return api_versions.address("google_login", AUTHORIZE) + "?" + urllib.parse.urlencode({
            "client_id": d["client_id"], "redirect_uri": RETURN_URL, "response_type": "code", "scope": SCOPE,
            "access_type": "offline", "prompt": "consent", "state": state})

    def complete_login(self, pasted):
        """O endereço que o navegador mostrou depois do consentimento (a página não abre), ou só o código, como no Mercado
        Livre do EconomIA: o code vai para o token. Com o endereço inteiro, o state tem de ser o deste login."""
        t = str(pasted or "").strip()
        q = urllib.parse.parse_qs(urllib.parse.urlparse(t).query) if "?" in t else {}
        if q.get("error"):
            raise NotebookError("O Google não deu a permissão. Tente de novo e toque em Continuar.")
        code = (q.get("code") or [""])[0] if q else (t if re.fullmatch(r"[\w./-]{10,600}", t) else "")
        d = self.read()
        if not code:
            raise NotebookError("Cole o endereço inteiro que apareceu no navegador (começa com http://127.0.0.1).")
        if q and (not d.get("estado") or (q.get("state") or [""])[0] != d.get("estado")):
            raise NotebookError("Esse endereço é de um login antigo: toque em Entrar com o Google de novo.")
        if not d.get("client_id"):
            raise NotebookError("Primeiro o ID e a chave secreta do cliente.")
        r = self._token({"code": code, "client_id": d["client_id"], "client_secret": d["client_secret"], "redirect_uri": RETURN_URL,
                         "grant_type": "authorization_code"})
        if not r.get("refresh_token"):
            raise NotebookError("O Google não mandou o acesso duradouro. Tente de novo (o endereço pede o consentimento de novo).")
        with self.lock:
            d = self.read()
            d.update(refresh_token=r["refresh_token"], access_token=r.get("access_token") or "",
                     expira=self.now() + int(r.get("expires_in") or 3600) - 60, erro="")
            d.pop("estado", None)
            self.write(d)

    def disconnect(self):
        """Esquece o login e o notebook (o id e o segredo do cliente ficam, para entrar de novo)."""
        with self.lock:
            d = self.read()
            for k in ("refresh_token", "access_token", "expira", "notebook", "fontes", "estado", "erro"):
                d.pop(k, None)
            self.write(d)
        self.write_state()

    def forget_client(self):
        with self.lock:
            self.write({k: v for k, v in self.read().items() if k not in ("client_id", "client_secret", "refresh_token", "access_token", "expira", "estado")})
        self.write_state()

    def _token(self, fields):
        req = urllib.request.Request(self.token_url, data=urllib.parse.urlencode(fields).encode(), method="POST",
                                     headers={"Content-Type": "application/x-www-form-urlencoded"})
        try:
            with self.open_(req, timeout=20) as r:
                return json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            try:
                err = json.loads(e.read() or b"{}").get("error")
            except (ValueError, http.client.HTTPException, OSError):
                err = ""
            finally:
                e.close()
            if err == "invalid_grant":
                raise NotebookError("O login do Google venceu ou foi tirado. Entre com o Google de novo.") from e
            if err == "invalid_client":
                raise NotebookError("O Google não reconheceu o cliente: confira o ID e a chave secreta.") from e
            raise NotebookError(f"O Google recusou o login ({e.code}).") from e
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
            raise RetryError("Não consegui falar com o Google agora.") from e

    def _access(self):
        with self.lock:
            d = self.read()
            if not self.is_connected(d):
                raise NotebookError("O Gemini Notebook não está conectado.")
            if d.get("access_token") and float(d.get("expira") or 0) > self.now():
                return d["access_token"]
            r = self._token({"refresh_token": d["refresh_token"], "client_id": d["client_id"], "client_secret": d["client_secret"],
                             "grant_type": "refresh_token"})
            d.update(access_token=r.get("access_token") or "", expira=self.now() + int(r.get("expires_in") or 3600) - 60)
            self.write(d)
            return d["access_token"]

    # ---- a API
    def _ask_for(self, method, url, body=None, raw=None, kind="application/json", attempts=3):
        for n in range(attempts):
            data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
            req = urllib.request.Request(url, data=data, method=method,
                                         headers={"Authorization": f"Bearer {self._access()}", **({"Content-Type": kind} if data is not None else {})})
            try:
                with self.open_(req, timeout=120) as r:
                    return json.loads(r.read() or b"{}")
            except urllib.error.HTTPError as e:
                try:
                    err = (json.loads(e.read() or b"{}").get("error") or {})
                except (ValueError, http.client.HTTPException, OSError):
                    err = {}
                finally:
                    e.close()
                err = err if isinstance(err, dict) else {"message": str(err)}
                txt = json.dumps(err)
                if e.code == 429 and n < attempts - 1:  # RESOURCE_EXHAUSTED: espera e tenta de novo
                    self.snooze(min(60, 5 * 2 ** n))
                    continue
                if e.code == 429:
                    raise RetryError("O Google pediu para esperar (muitos envios em pouco tempo): vai de novo daqui a pouco.") from e
                if e.code == 401:
                    self.do_change(access_token="", expira=0)
                    raise NotebookError("O Google recusou o acesso: entre com o Google de novo.") from e
                if e.code == 403 and "WORKSPACE_ACCOUNT_NOT_SUPPORTED" in txt:
                    raise NotebookError("Conta do Google de empresa ou de escola não funciona com o Gemini Notebook: entre com uma conta pessoal.") from e
                if e.code == 403:
                    raise NotebookError("O Google negou: confira se a API do Gemini Notebook está ativada no projeto do Google Cloud.") from e
                if e.code == 404 and "account not found" in txt.lower():
                    raise NotebookError("Abra o notebook.google.com uma vez com essa conta do Google e tente de novo.") from e
                if e.code == 404:
                    raise NotebookError("O notebook não foi achado: ele foi apagado? Escolha outro ou crie um.") from e
                if e.code >= 500:
                    raise RetryError(f"O Google não respondeu direito agora ({e.code}).") from e
                msg = str(err.get("message") or "")
                if e.code == 413 or e.code == 400 and TAMANHO_RE.search(msg):
                    raise NotebookError(f"O Google não aceitou: o conteúdo é grande demais. Mande um menor.{ai_errors.reply(msg, 'dele')}") from e
                if e.code == 400 and err.get("status") in FULL_STATUS and FULL_RE.search(msg) and LIMIT_RE.search(msg):
                    raise FullError() from e
                raise NotebookError(f"O Google recusou.{ai_errors.reply(msg, 'dele', e.code)}" if ai_errors.said(msg) else f"O Google recusou ({e.code}).") from e
            except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
                raise RetryError("Não consegui falar com o Google agora.") from e
        raise RetryError("O Google não respondeu.")  # pragma: no cover (o laço sempre volta ou levanta)

    def notebooks(self):
        """Os notebooks da pessoa (só os dela): [{id, nome}]."""
        out, page = [], ""
        for _ in range(10):
            q = {"pageSize": tables.per_page("notebook"), "filter": "notebook.is_owner = true", **({"pageToken": page} if page else {})}
            r = self._ask_for("GET", self._url("api", f"/notebooks?{urllib.parse.urlencode(q)}"))
            out += [{"id": _id(n.get("name")), "nome": str(n.get("displayName") or n.get("display_name") or "Sem nome")}
                    for n in r.get("notebooks") or [] if isinstance(n, dict) and _id(n.get("name"))]
            page = r.get("nextPageToken") or ""
            if not page:
                break
        return out

    def create_notebook(self, name="Casa"):
        name = " ".join(str(name or "Casa").split())[:80] or "Casa"
        r = self._ask_for("POST", self._url("api", "/notebooks"), {"display_name": name})
        nb = {"id": _id(r.get("name")), "nome": str(r.get("displayName") or r.get("display_name") or name)}
        if not nb["id"]:
            raise NotebookError("O Google não devolveu o notebook criado.")
        self.do_change(notebook=nb, fontes=0, erro="", cheio_em=0)
        self.write_state()
        return nb

    def choose(self, nid):
        nb = next((n for n in self.notebooks() if n["id"] == nid), None)
        if not nb:
            raise NotebookError("Esse notebook não está mais na sua conta.")
        self.do_change(notebook=nb, erro="", cheio_em=0)
        self.count_sources()
        return nb

    def count_sources(self):
        d = self.read()
        nid = (d.get("notebook") or {}).get("id")
        if not nid:
            return 0
        n, page = 0, ""
        for _ in range(20):
            q = {"pageSize": tables.per_page("notebook"), **({"pageToken": page} if page else {})}
            r = self._ask_for("GET", self._url("api", f"/notebooks/{nid}/sources?{urllib.parse.urlencode(q)}"))
            n += len([s for s in r.get("sources") or [] if isinstance(s, dict) and s.get("state") != "DELETING"])
            page = r.get("nextPageToken") or ""
            if not page:
                break
        self.do_change(fontes=n)
        self.write_state()
        return n

    def enable(self, item, on):
        if item not in ("resumo", "guardar", "pasta"):
            raise NotebookError("Opção desconhecida.")
        with self.lock:
            d = self.read()
            d["enviar"] = dict(d.get("enviar") or {}, **{item: bool(on)})
            self.write(d)

    # ---- mandar
    def _turn(self):
        """Quantas fontes o Google aceita por minuto: espera a vez de criar."""
        while True:
            t = self.now()
            self._created = [x for x in self._created if t - x < 60]
            if len(self._created) < tables.service_limit("notebook", "por_minuto"):
                self._created.append(t)
                return
            self.snooze(max(1.0, 60 - (t - self._created[0])))

    def _wait(self, nid, sid, times=20):
        """Espera a fonte ficar pronta (ACTIVE) ou falhar (FAILED); devolve o estado."""
        st = "PROCESSING"
        for n in range(times):
            r = self._ask_for("GET", self._url("api", f"/notebooks/{nid}/sources/{sid}"))
            st = str(r.get("state") or "")
            if st in ("ACTIVE", "FAILED"):
                return st
            self.snooze(min(10, 1 + n))
        return st

    def do_send(self, title, content, kind="text/markdown", origin="correria"):
        """Manda uma fonte: o texto (Markdown) ou o arquivo (bytes). Devolve {estado: enviado|repetido, fonte_id, em};
        NotebookError com a frase quando não dá."""
        from integrations.sheet_rows import strip_numbers  # aqui dentro: o planilhas_ler importa os meses daqui
        title = " ".join(strip_numbers(title).split())[:200] or "Sem título"
        text = isinstance(content, str)
        if text:
            content = strip_numbers(without_sensitive(content)).strip()  # O telefone sem o DDD e a metade de um emoji também saem
            if not content:
                raise NotebookError("Nada para mandar.")
            raw = content.encode("utf-8")
            if len(raw) > (most := tables.service_limit("notebook", "texto_bytes")):
                raise NotebookError(f"O texto passa de {f'{most / 1e6:g}'.replace('.', ',')} MB, o limite de uma fonte.")
        else:
            raw = bytes(content or b"")
            if not raw:
                raise NotebookError("O arquivo está vazio.")
            if len(raw) > (most := tables.service_limit("notebook", "arquivo_mb")) * 1024 * 1024:
                raise NotebookError(f"O arquivo passa de {most} MB, o limite de uma fonte.")
        with self.lock:
            d = self.read()
            if not self.is_ready(d):
                raise NotebookError("O Gemini Notebook não está conectado, ou falta escolher o notebook.")
            used = int(d.get("fontes") or 0)
            h = hashlib.sha256(raw).hexdigest()
            if h in (d.get("hashes") or {}).get(title, []):
                return self.note_down(title, origin, "repetido", "", "O mesmo conteúdo com o mesmo título já foi.")
            nid = d["notebook"]["id"]
        self._turn()
        try:
            if text:
                r = self._ask_for("POST", self._url("api", f"/notebooks/{nid}/sources"),
                                {"display_name": title, "mime_type": "text/markdown", "text_content": {"content": content}})
            else:
                q = urllib.parse.urlencode({"uploadType": "media", "source.displayName": title})
                r = self._ask_for("POST", self._url("upload", f"/notebooks/{nid}/sources:upload?{q}"), raw=raw, kind=kind)
        except FullError:  # O Google disse que está cheio: com quantas fontes foi
            self.do_change(cheio_em=max(1, used), cheio_tentou=self.now())
            self.write_state()
            raise
        sid = _id(r.get("name")) or _id((r.get("source") or {}).get("name"))
        state = self._wait(nid, sid) if sid else "ACTIVE"
        with self.lock:
            d = self.read()
            hs = d.get("hashes") if isinstance(d.get("hashes"), dict) else {}
            if state != "FAILED":  # o que o Google não leu pode ir de novo
                hs[title] = [*(hs.get(title) or [])[-19:], h]
            d["hashes"] = dict(list(hs.items())[-2000:])
            d["fontes"] = int(d.get("fontes") or 0) + 1
            d.pop("cheio_em", None)  # Deu certo (apagaram fontes, ou o plano cresceu): não está mais cheio
            self.write(d)
        if state == "FAILED":
            return self.note_down(title, origin, "erro", sid, "O Google não conseguiu ler essa fonte.")
        return self.note_down(title, origin, "enviado", sid, "")

    def note_down(self, title, origin, state, source_id, reason):
        r = {"titulo": title, "origem": origin, "estado": state, "em": now_iso(self.now()), "fonte_id": source_id, "motivo": reason}
        with self.lock:
            d = self.read()
            d["ultimos"] = ([r] + [x for x in d.get("ultimos") or [] if isinstance(x, dict)])[:MAX_LAST]
            self.write(d)
        self.write_state()
        return r

    def stash(self, title, text, who=""):
        """A ferramenta notebook_guardar (o pedido da pessoa na Conversa)."""
        if not self.send_on("guardar"):
            raise NotebookError("O Guardar pela Conversa está desligado no cartão do Gemini Notebook.")
        r = self.do_send(title, str(text or ""), origin=f"conversa{(' ' + who) if who else ''}")
        return {"enviado": f"Guardado no notebook «{self.read().get('notebook', {}).get('nome', '')}» como «{r['titulo']}».",
                "repetido": "Esse mesmo texto já está no notebook com esse título.",
                "erro": "O Google recebeu, mas não conseguiu ler esse texto."}[r["estado"]]

    # ---- a pasta de entrada dos apps
    def scan(self, enabled_apps):
        """Manda os arquivos das pastas de entrada dos apps ligados (share/<app>/notebook/entrada/); o mandado (ou o
        repetido, ou o que nunca vai dar) é apagado, o app guarda a cópia dele. Devolve quantos foram."""
        if not (self.is_ready() and self.send_on("pasta")):
            return 0
        d = self.read()
        if d.get("cheio_em") and self.now() - float(d.get("cheio_tentou") or 0) < FULL_AGAIN:
            return 0  # Cheio, a pasta espera meia hora para tentar de novo
        n = 0
        for app in sorted(set(enabled_apps)):
            if not APP_RE.fullmatch(app):
                continue
            folder = os.path.join(self.share_dir, app, "notebook", "entrada")
            for file in sorted(glob.glob(os.path.join(folder, "*"))):
                base, ext = os.path.splitext(os.path.basename(file))
                if ext.lower() not in KINDS or not SLUG_RE.fullmatch(base) or not os.path.isfile(file):
                    continue
                key = f"{app}/{base}"
                meta = _read_meta(os.path.join(folder, base + ".json"))
                title = meta.get("titulo") or base
                try:
                    with open(file, "rb") as f:
                        raw = f.read(tables.service_limit("notebook", "arquivo_mb") * 1024 * 1024 + 1)
                    content = raw.decode("utf-8", "replace") if ext.lower() == ".md" else raw
                    r = self.do_send(title, content, KINDS[ext.lower()], origin=key)
                    self._last(key, r["estado"], r["fonte_id"], r["motivo"])
                    n += r["estado"] == "enviado"
                except RetryError as e:  # de novo na próxima volta
                    self._last(key, "erro", "", str(e))
                    return n
                except NotebookError as e:
                    self._last(key, "erro", "", str(e))
                    if isinstance(e, FullError):
                        return n  # cheio: fica na pasta até haver lugar
                except OSError as e:
                    self._last(key, "erro", "", f"Não consegui ler o arquivo ({e.__class__.__name__}).")
                for x in (file, os.path.join(folder, base + ".json")):
                    with contextlib.suppress(OSError):
                        os.remove(x)
        return n

    def _last(self, key, state, source_id, reason):
        with self.lock:
            d = self.read()
            u = d.get("ultimo_por") if isinstance(d.get("ultimo_por"), dict) else {}
            u[key] = {"estado": state, "em": now_iso(self.now()), "fonte_id": source_id, "motivo": reason}
            d["ultimo_por"] = dict(list(u.items())[-500:])
            self.write(d)
        self.write_state()

    def write_state(self):
        """share/correria/notebook/estado.json, que os apps leem: {conectado, notebook, fontes_usadas, cheio, ultimo}."""
        d = self.read()
        v = {"conectado": self.is_ready(d) and bool(self.is_enabled()), "notebook": (d.get("notebook") or {}).get("nome") or "", "fontes_usadas": int(d.get("fontes") or 0),
             "cheio": bool(d.get("cheio_em")), "ultimo": d.get("ultimo_por") if isinstance(d.get("ultimo_por"), dict) else {}}
        try:
            write_owner_only(os.path.join(self.share_dir, "correria", "notebook", "estado.json"), json.dumps(v, ensure_ascii=False))
        except OSError as e:
            self.log("Gemini Notebook: não consegui gravar o estado.json", e)

    # ---- o Resumo do mês
    def summary_right_away(self, today):
        """Dia 1, a partir das 6 h, uma vez por mês: o título do mês passado; None fora da hora ou já feito."""
        if not (self.is_ready() and self.send_on("resumo")) or today.day != 1 or today.hour < 6:
            return None
        a, m = last_month(today)
        if self.read().get("resumo_feito") == f"{a}-{m:02d}":
            return None
        return month_title(a, m)

    def done_summary(self, today):
        a, m = last_month(today)
        self.do_change(resumo_feito=f"{a}-{m:02d}")

    # ---- «uma hora vai»: o Google liberou a leitura?
    def discover(self):
        """Uma vez por dia: os métodos da API, comparados com os de hoje. Os novos vão para o cartão."""
        d = self.read()
        if self.now() - float(d.get("descoberta_em") or 0) < 86400:
            return sorted(d.get("novidades") or [])
        try:
            with self.open_(urllib.request.Request(self._url("descoberta")), timeout=20) as r:
                doc = json.loads(r.read() or b"{}")
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError):
            return sorted(d.get("novidades") or [])
        new_ones = sorted(methods(doc) - KNOWN)
        if new_ones and new_ones != sorted(d.get("novidades") or []):
            self.log("Gemini Notebook: métodos novos na API:", ", ".join(new_ones))
        self.do_change(descoberta_em=self.now(), novidades=new_ones)
        return new_ones


def _id(name):
    """notebooks/abc/sources/xyz -> xyz; notebooks/abc -> abc."""
    s = str(name or "").rstrip("/")
    return s.rsplit("/", 1)[-1] if s else ""


def _read_meta(file):
    try:
        with open(file, encoding="utf-8") as f:
            m = json.load(f)
    except (OSError, ValueError):
        return {}
    if not isinstance(m, dict):
        return {}
    t = " ".join(str(m.get("titulo") or "").split())[:200]
    return {"titulo": t, "app": str(m.get("app") or ""), "pedido_em": str(m.get("pedido_em") or "")}


def write_owner_only(full_path, text):
    """Inteiro, de uma vez, 600."""
    os.makedirs(os.path.dirname(full_path), exist_ok=True)
    tmp = f"{full_path}.{os.getpid()}.{secrets.token_hex(3)}.tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(text)
        os.chmod(tmp, 0o600)
        os.replace(tmp, full_path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


