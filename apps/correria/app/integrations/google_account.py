"""A conta do Google da casa: o login e os pedidos às APIs, para as planilhas e os documentos (google_sheets.py), os e-mails do governo
(gov_mailbox.py) e, no site do CorrerIA, o Google Agenda e o Google Tasks (cloud_calendars.py).

O login é OAuth 2.0 com o cliente «App para computador» que a pessoa cria no Google Cloud, com PKCE (S256) e o state sempre conferido. O
endereço de retorno é no próprio aparelho: a página não abre, e tudo bem, a pessoa cola o endereço final. Se o Gemini Notebook já tem o
ID e a chave secreta, valem os mesmos.

As permissões: a drive.file (o CorrerIA só vê e só muda os arquivos que ele mesmo criou); a de ler o Gmail, só com os E-mails do governo
ligados; nas agendas, a de ver quais há e a de ler e mudar os compromissos, nunca a de criar ou apagar uma agenda. Num cliente de
computador, o Google não junta permissões aos poucos: vão todas no mesmo pedido, e a pessoa pode desmarcar uma. Por isso o scope da
resposta é conferido (`escopos`), e o cartão diz o que falta.

Tudo fica em /data/google.json (600), fora do Exportar e do backup; para a tela só volta o fim da chave secreta. Um login vencido não
tenta mais nada até a pessoa entrar de novo. Sair da conta só esquece o login aqui: tirar a permissão no Google tiraria também a do
Gemini Notebook, que usa o mesmo cliente."""
import base64
import hashlib
import http.client
import json
import os
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from integrations import notebook
from services import service_errors
from shared import ai_errors
import contextlib

DRIVE_FILE = "https://www.googleapis.com/auth/drive.file"
SCOPE = f"{DRIVE_FILE} openid email"
E_MAIL = ("email", "https://www.googleapis.com/auth/userinfo.email")  # pedido como email, volta com o nome inteiro
ACTIVATE = "https://console.cloud.google.com/flows/enableapi?apiid="
APIS = {"sheets.googleapis.com": "Google Planilhas", "drive.googleapis.com": "Google Drive", "gmail.googleapis.com": "Gmail",
        "calendar-json.googleapis.com": "Google Agenda", "tasks.googleapis.com": "Google Tasks"}
# Https://developers.google.com/workspace/calendar/api/auth e https://developers.google.com/workspace/tasks/auth
CALENDAR = ("https://www.googleapis.com/auth/calendar.calendarlist.readonly", "https://www.googleapis.com/auth/calendar.events")
TASKS = ("https://www.googleapis.com/auth/tasks",)
ALLOW_CALENDAR = "Falta permitir o Google Agenda. Entre com o Google de novo e marque as duas caixas da agenda."
ALLOW_TASKS = "Falta permitir o Google Tasks. Entre com o Google de novo e marque a caixa das tarefas."
MAX_TIMEOUT = 120
# o http.client.HTTPException é a resposta cortada no meio (IncompleteRead), que não é OSError
NO_ANSWER = (urllib.error.URLError, OSError, http.client.HTTPException, ValueError)
EXPIRED = "O login do Google venceu. Entre com o Google de novo."
WAS_MISSING = "Faltou a permissão de criar planilhas e documentos. Entre com o Google de novo e marque todas as caixas."
PASTE_IT = "Cole o endereço inteiro que apareceu no navegador (começa com http://127.0.0.1)."


class GoogleError(ValueError):
    """Uma falha com a frase para a pessoa. link: o próximo passo, (o rótulo, o endereço); depois: vale tentar de novo sozinho (a rede, o
    429, o Google fora do ar); login: só entrando de novo; cliente: o Google não reconhece o ID ou a chave secreta; codigo: o do Google."""

    def __init__(self, text, link=None, after=False, login=False, client=False, code=0):
        super().__init__(text)
        self.link, self.after, self.login, self.client, self.code = link, after, login, client, code


def mask(email):
    """ana@exemplo.com vira a…@exemplo.com."""
    name, _, home = str(email or "").partition("@")
    return f"{name[:1]}…@{home}" if name and home else ""


def _inner(jwt):
    """O que o id_token diz (quem entrou). Ele vem direto do Google, na resposta do token, por https: dispensa conferir a assinatura."""
    try:
        p = str(jwt or "").split(".")[1]
        v = json.loads(base64.urlsafe_b64decode(p + "=" * (-len(p) % 4)))
        return v if isinstance(v, dict) else {}
    except (IndexError, ValueError):
        return {}


def _from_refusal(e):
    """O «error» que veio com a recusa, ou None: o corpo pode vir vazio, em HTML ou cortado no meio."""
    try:
        return json.loads(e.read() or b"{}").get("error")
    except (*NO_ANSWER, AttributeError):
        return None
    finally:
        e.close()


def _api(url):
    """Qual das APIS é a do endereço. O caminho também diz: o do Gmail e o das planilhas são só deles."""
    u = urllib.parse.urlparse(url)
    where = f"{u.hostname or ''}{u.path}"
    if "/calendar/v" in where or "/tasks/v" in where:
        return "calendar-json.googleapis.com" if "/calendar/v" in where else "tasks.googleapis.com"
    return "gmail.googleapis.com" if "gmail" in where else "sheets.googleapis.com" if "sheets" in where or "/spreadsheets" in where else "drive.googleapis.com"


def _reasons(err):
    """Os motivos de um erro do Google, juntos: o status, o errors[].reason (Drive) e o details[].reason (Planilhas)."""
    out = {str(err.get("status") or "")}
    for k in ("errors", "details"):
        for x in err.get(k) if isinstance(err.get(k), list) else []:
            if isinstance(x, dict) and x.get("reason"):
                out.add(str(x["reason"]))
    return out


class Account:
    def __init__(self, file, lent=None, log=print, open_=None, now=time.time, snooze=time.sleep, token=notebook.TOKEN):
        self.file, self.log = file, log
        self.lent = lent or (lambda: ("", ""))  # o ID e a chave secreta que o Gemini Notebook já tem
        self.open_ = open_ or urllib.request.urlopen
        self.now, self.snooze, self.token_url = now, snooze, token
        self.lock = threading.RLock()

    # ---- o arquivo (só no /data, 600)
    def read(self):
        try:
            with open(self.file, encoding="utf-8") as f:
                d = json.load(f)
            return d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            return {}

    def write(self, d):
        notebook.write_owner_only(self.file, json.dumps(d, ensure_ascii=False))

    def client(self, d=None):
        """(o ID, a chave secreta, se são os do Gemini Notebook): os que a pessoa escreveu aqui ou, sem eles, os de lá."""
        d = self.read() if d is None else d
        if d.get("client_id") and not d.get("do_notebook"):
            return d["client_id"], d.get("client_secret") or "", False
        if d.get("outro"):
            return "", "", False
        cid, sec = self.lent()
        if not (cid and sec):  # saíram do Gemini Notebook depois de a pessoa entrar aqui com eles
            cid, sec = d.get("client_id") or "", d.get("client_secret") or ""
        return cid, sec, bool(cid and sec)

    def is_connected(self, d=None):
        d = self.read() if d is None else d
        return bool(d.get("refresh_token") and not d.get("vencido"))

    def allows(self, scope):
        """Se o login de agora deu esta permissão. O de antes não guardou quais: só tem as das planilhas."""
        d = self.read()
        return self.is_connected(d) and scope in (d.get("escopos") or SCOPE.split())

    def who(self):
        """De quem é a conta: um código que só muda quando a conta muda (o e-mail não sai do google.json)."""
        d = self.read()
        s = str(d.get("sub") or d.get("email") or "")
        return hashlib.sha256(s.encode()).hexdigest()[:16] if s else ""

    def public_item(self):
        """O que a tela vê: nenhum segredo."""
        d = self.read()
        _, sec, do_nb = self.client(d)
        return {"cliente": notebook.end(sec), "do_notebook": do_nb, "tem_notebook": bool(all(self.lent())), "conectado": self.is_connected(d),
                "vencido": str(d.get("vencido") or ""), "email": mask(d.get("email"))}

    # ---- o login
    def save_client(self, client_id, client_secret):
        cid, sec = notebook.check_client(client_id, client_secret)
        with self.lock:
            d = self.read()
            if d.get("client_id") != cid:  # outro cliente: o login de antes não vale
                d = {}
            d.update(client_id=cid, client_secret=sec)
            d.pop("do_notebook", None)
            d.pop("outro", None)
            self.write(d)

    def use_other(self, other):
        """outro: pedir um ID só daqui; sem ele, voltar ao do Gemini Notebook."""
        with self.lock:
            d = self.read()
            if other:
                d["outro"] = True
            else:
                d.pop("outro", None)
                if not d.get("do_notebook"):
                    d = {}
            self.write(d)

    def login_address(self, more=()):
        """O endereço do consentimento, com o state e o desafio do PKCE deste login. mais: as permissões além das de sempre."""
        scope = " ".join((SCOPE, *more))
        with self.lock:
            d = self.read()
            cid, _, _ = self.client(d)
            if not cid:
                raise GoogleError("Primeiro o ID e a chave secreta do cliente.")
            d["estado"], d["verificador"], d["pedido"] = secrets.token_urlsafe(24), secrets.token_urlsafe(64), scope
            self.write(d)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(d["verificador"].encode()).digest()).rstrip(b"=").decode()
        return notebook.AUTHORIZE + "?" + urllib.parse.urlencode({
            "client_id": cid, "redirect_uri": notebook.RETURN_URL, "response_type": "code", "scope": scope, "access_type": "offline",
            "prompt": "consent", "state": d["estado"], "code_challenge": challenge, "code_challenge_method": "S256"})

    def complete_login(self, pasted):
        """O endereço que o navegador mostrou depois do consentimento: o código vira o acesso duradouro."""
        q = urllib.parse.parse_qs(urllib.parse.urlparse(str(pasted or "").strip()).query)
        d = self.read()
        state, came = str(d.get("estado") or ""), (q.get("state") or [""])[0]
        if not q.get("code") and not q.get("error"):
            raise GoogleError(PASTE_IT)
        if not state or not secrets.compare_digest(state.encode(), came.encode()):
            raise GoogleError("Esse endereço é de um login antigo: toque em Entrar com o Google de novo.")
        if q.get("error"):
            raise GoogleError("O Google não deu a permissão. Tente de novo e toque em Continuar.")
        cid, sec, do_nb = self.client(d)
        if not cid:
            raise GoogleError("Primeiro o ID e a chave secreta do cliente.")
        r = self._token({"code": q["code"][0], "client_id": cid, "client_secret": sec, "redirect_uri": notebook.RETURN_URL,
                         "grant_type": "authorization_code", "code_verifier": d.get("verificador") or ""}, is_entering=True)
        gave = str(r.get("scope") or d.get("pedido") or SCOPE).split()  # sem o scope na resposta, é o que foi pedido
        if DRIVE_FILE not in gave:
            raise GoogleError(WAS_MISSING)
        if not set(E_MAIL) & set(gave):
            raise GoogleError("Faltou a permissão de ver o seu e-mail. Entre com o Google de novo e marque todas as caixas.")
        if not r.get("refresh_token"):
            raise GoogleError("O Google não mandou o acesso duradouro. Entre com o Google de novo.")
        who = _inner(r.get("id_token"))
        with self.lock:
            d = self.read()
            for k in ("estado", "verificador", "pedido", "vencido", "outro"):
                d.pop(k, None)
            d.update(client_id=cid, client_secret=sec, do_notebook=do_nb, refresh_token=r["refresh_token"], access_token=r.get("access_token") or "",
                     expira=self.now() + int(r.get("expires_in") or 3600) - 60, email=str(who.get("email") or ""), sub=str(who.get("sub") or ""),
                     escopos=sorted(gave))
            self.write(d)

    def leave(self):
        """Esquece o login e quem entrou. O ID e a chave secreta ficam, para entrar de novo."""
        with self.lock:
            d = self.read()
            self.write({k: d[k] for k in ("client_id", "client_secret", "do_notebook") if d.get(k)})

    def forget(self):
        """Tudo, com o ID e a chave secreta escritos aqui (o Começar do zero)."""
        with self.lock:
            with contextlib.suppress(OSError):
                os.remove(self.file)

    def _expired(self, text=EXPIRED):
        """O login não vale mais (venceu, foi tirado ou veio sem a permissão): nada tenta até a pessoa entrar de novo."""
        with self.lock:
            d = self.read()
            for k in ("refresh_token", "access_token", "expira"):
                d.pop(k, None)
            d["vencido"] = text
            self.write(d)
        self.log("Conta do Google: o login não vale mais; nada é lido nem gravado até entrar de novo.")
        return GoogleError(text, login=True, code=401)

    def _without(self, *scopes):
        """O Google recusou esta permissão: o login continua valendo para o resto."""
        with self.lock:
            d = self.read()
            d["escopos"] = [e for e in d.get("escopos") or SCOPE.split() if e not in scopes]
            self.write(d)

    def _token(self, fields, is_entering=False):
        req = urllib.request.Request(self.token_url, data=urllib.parse.urlencode(fields).encode(), method="POST",
                                     headers={"Content-Type": "application/x-www-form-urlencoded"})
        try:
            with self.open_(req, timeout=20) as r:
                v = json.loads(r.read() or b"{}")
            return v if isinstance(v, dict) else {}
        except urllib.error.HTTPError as e:
            err = _from_refusal(e)
            if err == "invalid_grant" and is_entering:
                raise GoogleError("Esse endereço já foi usado ou venceu: toque em Entrar com o Google de novo.") from e
            if err == "invalid_grant":
                raise self._expired() from e
            if err in ("invalid_client", "unauthorized_client", "deleted_client", "disabled_client"):  # a chave secreta errada ou trocada, ou o cliente apagado
                c = self.public_item()
                raise GoogleError("O Google não reconheceu o cliente. " + (
                    "Confira o cartão do Gemini Notebook e entre com o Google de novo." if c["do_notebook"] and c["tem_notebook"]
                    # com a conta dentro, falta só permitir o Gmail: o Apagar o ID do cliente aparece depois de sair
                    else ("Toque em Sair da conta, depois em Apagar o ID do cliente, e cole" if is_entering and c["conectado"] else "Toque em Apagar o ID do cliente e cole")
                    + " o ID e a chave secreta do Google Cloud."), client=True) from e
            if e.code == 429 or e.code >= 500:
                raise GoogleError("O Google não respondeu agora. Tente de novo.", after=True, code=e.code) from e
            raise GoogleError(f"O Google recusou o login ({e.code}).", code=e.code) from e
        except NO_ANSWER as e:
            raise GoogleError("Não consegui falar com o Google agora.", after=True) from e

    def _renew(self, d):
        """O acesso novo. Se o Google não reconhece mais a chave secreta guardada, vale a de agora do Gemini Notebook, que a pessoa
        pode ter trocado lá; sem outra, nada tenta até ela entrar de novo."""
        cid, sec = self.lent()
        keys = [d["client_secret"]] + ([sec] if d.get("do_notebook") and cid == d["client_id"] and sec not in ("", d["client_secret"]) else [])
        for n, key in enumerate(keys, 1):
            try:
                r = self._token({"refresh_token": d["refresh_token"], "client_id": d["client_id"], "client_secret": key, "grant_type": "refresh_token"})
            except GoogleError as e:
                if e.client and n == len(keys):
                    raise self._expired(str(e)) from e
                if not e.client:
                    raise
            else:
                d["client_secret"] = key
                return r
        return None

    def access(self, new_item=False):
        """O acesso de agora (vale uma hora). novo: renova mesmo que pareça valer."""
        with self.lock:
            d = self.read()
            if d.get("vencido"):
                raise GoogleError(d["vencido"], login=True, code=401)
            if not d.get("refresh_token"):
                raise GoogleError("Entre com o Google em Mais › Configurações › Integrações › Conta do Google.", login=True)
            if not new_item and d.get("access_token") and float(d.get("expira") or 0) > self.now():
                return d["access_token"]
            r = self._renew(d)
            d.update(access_token=r.get("access_token") or "", expira=self.now() + int(r.get("expires_in") or 3600) - 60)
            self.write(d)
            return d["access_token"]

    def access_until(self, new_item=False):
        """(o acesso, até quando vale, em segundos): para a ponte do site, que fala com o Google por conta dela. Com menos de 5 minutos, outro."""
        with self.lock:
            access = self.access(new_item or float(self.read().get("expira") or 0) < self.now() + 300)
            return access, float(self.read().get("expira") or 0)

    # ---- as APIs
    def ask_for(self, method, url, body=None, raw=None, kind="application/json", attempts=3):
        """Um pedido às APIs do Google com o acesso da conta. O 429 espera e tenta de novo; o 401 renova o acesso uma vez."""
        data = raw if raw is not None else json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8", "ignore") if body is not None else None
        new_item, n = False, 0
        while True:
            req = urllib.request.Request(url, data=data, method=method,
                                         headers={"Authorization": f"Bearer {self.access(new_item)}", **({"Content-Type": kind} if data is not None else {})})
            try:
                with self.open_(req, timeout=MAX_TIMEOUT) as r:
                    v = json.loads(r.read() or b"{}")
                return v if isinstance(v, dict) else {}
            except urllib.error.HTTPError as e:
                err = _from_refusal(e)
                err = err if isinstance(err, dict) else {"message": str(err or "")}
                reasons = _reasons(err)
                if e.code == 401 and not new_item:
                    new_item = True
                    continue
                if (e.code == 429 or reasons & service_errors.GOOGLE["limite"]) and n < attempts - 1:
                    self.snooze(min(60, 5 * 2 ** n))
                    n += 1
                    continue
                raise self._error(e.code, err, reasons, url) from e
            except NO_ANSWER as e:
                raise GoogleError("Não consegui falar com o Google agora.", after=True) from e

    def _error(self, code, err, reasons, url):
        """A frase de cada recusa, com o próximo passo."""
        from integrations import gov_mailbox  # aqui: ele importa este módulo
        msg, api = str(err.get("message") or ""), _api(url)
        gmail = api == "gmail.googleapis.com"
        # as permissões que só uma parte usa: sem elas, o resto continua
        only_hers = {"gmail.googleapis.com": ((gov_mailbox.READ,), gov_mailbox.ALLOW), "calendar-json.googleapis.com": (CALENDAR, ALLOW_CALENDAR),
                   "tasks.googleapis.com": (TASKS, ALLOW_TASKS)}.get(api)
        self.log(f"Conta do Google: {code} {' '.join(sorted(r for r in reasons if r))} {msg[:200]}".rstrip())
        if code == 401:
            return self._expired()
        if code == 429 or reasons & service_errors.GOOGLE["limite"]:
            return GoogleError("O Google pediu para esperar um pouco.", after=True, code=code)
        if code == 403 and (reasons & service_errors.GOOGLE["desligada"] or "has not been used in project" in msg):
            return GoogleError(f"Falta ativar a API do {APIS[api]}. Depois de ativar, espere alguns minutos e toque em {'Conferir' if gmail else 'Atualizar'} agora.",
                              link=("Ativar a API", ACTIVATE + api), code=code)
        if code == 403 and reasons & service_errors.GOOGLE["permissao"]:
            if not only_hers:
                return self._expired(WAS_MISSING)
            self._without(*only_hers[0])
            return GoogleError(only_hers[1], login=True, code=code)
        if code == 403 and reasons & service_errors.GOOGLE["cheio"]:
            return GoogleError("O seu Google Drive está cheio. Libere espaço e toque em Atualizar agora.", code=code)
        if code == 413:
            return GoogleError("Ficou grande demais para o Google: desmarque esta lista ou este bloco.", code=code)
        if code >= 500:
            return GoogleError("O Google não respondeu agora.", after=True, code=code)
        if gmail and "mail service not enabled" in msg.lower():
            return GoogleError("Essa conta do Google não tem o Gmail. Entre com a conta que recebe os e-mails.", code=code)
        if code == 403:
            return GoogleError(f"O Google não deixou ler o {APIS[api]}. Toque em {'Conferir' if gmail else 'Atualizar'} agora para tentar de novo." if only_hers else
                              "O Google não deixou mudar este arquivo. Confira no Google Drive se você pode editar e toque em Atualizar agora.", code=code)
        spoken = ai_errors.reply(msg, "dele", code)
        return GoogleError(f"O Google recusou{'.' + spoken if spoken else f' ({code}).'} Toque em {'Conferir' if gmail else 'Atualizar'} agora para tentar de novo.", code=code)
