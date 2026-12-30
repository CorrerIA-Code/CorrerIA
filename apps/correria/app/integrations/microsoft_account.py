"""A conta da Microsoft da casa, para a agenda do Outlook no site do CorrerIA (cloud_calendars.py).

O login é o do código: a pessoa cola o código na página da Microsoft e aceita, e daqui se pergunta de tempos em tempos se já entrou
(https://learn.microsoft.com/entra/identity-platform/v2-oauth2-device-code). O aplicativo é um registro da própria pessoa no Microsoft
Entra, sem chave secreta: só o ID dele fica aqui. O registrado só para contas pessoais precisa do endereço /consumers; os outros usam o
/common.

A permissão é uma só, a de ler e mudar os compromissos (Calendars.ReadWrite), com a de renovar o acesso e as que dizem quem entrou. O
acesso duradouro vale 90 dias sem uso, e cada renovação traz outro no lugar. Tudo fica em /data/microsoft.json (600), fora do Exportar e
do backup; o código do login, só na memória. Um login vencido não tenta mais nada até a pessoa entrar de novo.

Os erros saem como GoogleError, com os mesmos campos e a frase para a pessoa."""
import hashlib
import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from integrations import notebook
from services import service_errors
from integrations.google_account import NO_ANSWER, GoogleError, _inner, mask
import contextlib

LOGIN = "https://login.microsoftonline.com"
GRAPH = "https://graph.microsoft.com/{v}"  # a versão vem da tabela (shared/api_versions.py)
CALENDAR = "Calendars.ReadWrite"
SCOPE = f"offline_access openid email https://graph.microsoft.com/{CALENDAR}"
PAGE = "https://www.microsoft.com/link"
EXPIRED = "O login do Outlook venceu. Entre com o Outlook de novo."
WAS_MISSING = "Faltou permitir a agenda. Entre com o Outlook de novo e toque em Aceitar."
OFFLINE = "A Microsoft não respondeu agora. Tente de novo."
NOT_AN_ID = "Esse não é o ID do aplicativo: ele tem 36 letras e números, com traços."


class Account:
    def __init__(self, file, log=print, open_=None, now=time.time, snooze=time.sleep, login=LOGIN):
        self.file, self.log, self.login = file, log, login
        self.open_ = open_ or urllib.request.urlopen
        self.now, self.snooze = now, snooze
        self.lock = threading.RLock()
        self.request, self.error = None, ""  # o código à espera da pessoa, e o que deu errado no último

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

    def is_connected(self):
        d = self.read()
        return bool(d.get("refresh_token") and not d.get("vencido"))

    def allows(self, scope):
        return self.is_connected() and scope in (self.read().get("escopos") or [])

    def who(self):
        """De quem é a conta: um código que só muda quando a conta muda."""
        d = self.read()
        s = str(d.get("sub") or d.get("email") or "")
        return hashlib.sha256(s.encode()).hexdigest()[:16] if s else ""

    def public_item(self):
        """O que a tela vê: o fim do ID, o começo do e-mail e o código que a pessoa cola na página da Microsoft."""
        d, p = self.read(), self.request
        return {"cliente": notebook.end(d.get("client_id")), "conectado": self.is_connected(), "vencido": str(d.get("vencido") or ""), "email": mask(d.get("email")),
                "codigo": p["codigo"] if p else "", "pagina": p["pagina"] if p else "", "erro": self.error}

    # ---- o login
    def save_client(self, client_id):
        cid = str(client_id or "").strip().lower()
        if not cid:
            raise GoogleError("Cole o ID do aplicativo.")
        if not re.fullmatch(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}", cid):
            raise GoogleError(NOT_AN_ID)
        with self.lock:
            self.request, self.error = None, ""
            if self.read().get("client_id") != cid:  # outro aplicativo: o login de antes não vale
                self.write({"client_id": cid})

    def _speak(self, where, full_path, fields):
        """(se deu certo, a resposta)."""
        req = urllib.request.Request(f"{self.login}/{where}/oauth2/v2.0/{full_path}", data=urllib.parse.urlencode(fields).encode(), method="POST",
                                     headers={"Content-Type": "application/x-www-form-urlencoded"})
        try:
            with self.open_(req, timeout=20) as r:
                d = json.loads(r.read() or b"{}")
            return True, d if isinstance(d, dict) else {}
        except urllib.error.HTTPError as e:
            try:
                d = json.loads(e.read() or b"{}")
            except NO_ANSWER:
                d = {}
            finally:
                e.close()
            if e.code == 429 or e.code >= 500:
                raise GoogleError(OFFLINE, after=True, code=e.code) from e
            d = d if isinstance(d, dict) else {}
            if d.get("error") != "authorization_pending":
                self.log(f"Conta do Outlook: {e.code} {str(d.get('error') or '')[:40]} {' '.join(re.findall(r'AADSTS[0-9]+', str(d.get('error_description') or ''))[:1])}".rstrip())
            return False, d
        except NO_ANSWER as e:
            raise GoogleError("Não consegui falar com a Microsoft agora.", after=True) from e

    def ask_code(self):
        """Um código novo, que vale 15 minutos. Devolve o pedido, para o esperar."""
        cid = self.read().get("client_id")
        if not cid:
            raise GoogleError("Primeiro o ID do aplicativo.")
        refusal = None
        for where in ("common", "consumers"):  # o registro só para contas pessoais recusa o /common
            correct, r = self._speak(where, "devicecode", {"client_id": cid, "scope": SCOPE})
            if correct and r.get("device_code") and r.get("user_code"):
                break
            refusal = refusal or r
        else:
            raise GoogleError(service_errors.of_microsoft(refusal))
        u = urllib.parse.urlparse(str(r.get("verification_uri") or ""))
        page = u.geturl() if u.scheme == "https" and re.search(r"(^|\.)microsoft(online)?\.com$", u.hostname or "") else PAGE
        p = {"onde": where, "cliente": cid, "segredo": str(r["device_code"]), "codigo": str(r["user_code"]), "pagina": page, "ate": self.now() + int(r.get("expires_in") or 900),
             "cada": max(1, int(r.get("interval") or 5))}
        with self.lock:
            self.request, self.error = p, ""
        return p

    def cancel(self):
        with self.lock:
            self.request, self.error = None, ""

    def _runs_out(self, p, error=""):
        with self.lock:
            if self.request is p:
                self.request, self.error = None, error

    def wait(self, p, entered=lambda: None):
        """Pergunta de tempos em tempos se a pessoa já entrou. Acaba quando entra, quando o código vence ou quando ela pede outro."""
        while self.request is p:
            self.snooze(p["cada"])
            if self.request is p and self.check(p):
                entered()

    def check(self, p):
        """Uma pergunta: True quando a pessoa entrou."""
        if self.now() >= p["ate"]:
            return self._runs_out(p, "O código venceu. Toque em Entrar com o Outlook de novo.")
        try:
            correct, r = self._speak(p["onde"], "token", {"grant_type": "urn:ietf:params:oauth:grant-type:device_code", "client_id": p["cliente"], "device_code": p["segredo"]})
        except GoogleError:  # a rede ou a Microsoft fora do ar por um instante: o código continua valendo
            return False
        if not correct:
            error = r.get("error")
            if error == "slow_down":
                p["cada"] += 5
            if error not in ("authorization_pending", "slow_down"):
                self._runs_out(p, {"authorization_declined": "A permissão não foi dada. Entre com o Outlook de novo e toque em Aceitar.", "access_denied": WAS_MISSING,
                                "expired_token": "O código venceu. Toque em Entrar com o Outlook de novo."}.get(error) or service_errors.of_microsoft(r))
            return False
        gave = [x.rsplit("/", 1)[-1] for x in str(r.get("scope") or "").split()]
        if CALENDAR not in gave or not r.get("refresh_token"):
            return self._runs_out(p, WAS_MISSING)
        who = _inner(r.get("id_token"))
        with self.lock:
            if self.request is not p:  # cancelou, saiu ou trocou o ID no meio
                return False
            self.write({"client_id": p["cliente"], "onde": p["onde"], "refresh_token": r["refresh_token"], "access_token": r.get("access_token") or "", "escopos": sorted(gave),
                         "expira": self.now() + int(r.get("expires_in") or 3600) - 60, "email": str(who.get("email") or ""), "sub": str(who.get("sub") or "")})
            self.request, self.error = None, ""
        return True

    def leave(self):
        """Esquece o login e quem entrou. O ID do aplicativo fica, para entrar de novo."""
        with self.lock:
            self.request, self.error = None, ""
            d = self.read()
            self.write({"client_id": d["client_id"]} if d.get("client_id") else {})

    def forget(self):
        """Tudo, com o ID do aplicativo (o Começar do zero)."""
        with self.lock:
            self.request, self.error = None, ""
            with contextlib.suppress(OSError):
                os.remove(self.file)

    def _expired(self, text=EXPIRED):
        with self.lock:
            d = self.read()
            for k in ("refresh_token", "access_token", "expira"):
                d.pop(k, None)
            d["vencido"] = text
            self.write(d)
        self.log("Conta do Outlook: o login não vale mais; nada é lido nem gravado até entrar de novo.")
        return GoogleError(text, login=True, code=401)

    def access(self, new_item=False):
        """O acesso de agora (vale cerca de uma hora). novo: renova mesmo que pareça valer."""
        with self.lock:
            d = self.read()
            if d.get("vencido"):
                raise GoogleError(d["vencido"], login=True, code=401)
            if not d.get("refresh_token"):
                raise GoogleError("Entre com o Outlook em Mais › Configurações › Integrações › Conta do Outlook.", login=True)
            if not new_item and d.get("access_token") and float(d.get("expira") or 0) > self.now():
                return d["access_token"]
            correct, r = self._speak(d.get("onde") or "common", "token", {"grant_type": "refresh_token", "client_id": d["client_id"], "refresh_token": d["refresh_token"], "scope": SCOPE})
            if not correct:
                raise self._expired(EXPIRED if r.get("error") in ("invalid_grant", "interaction_required") else service_errors.of_microsoft(r))
            d.update(access_token=r.get("access_token") or "", expira=self.now() + int(r.get("expires_in") or 3600) - 60, refresh_token=r.get("refresh_token") or d["refresh_token"])
            self.write(d)
            return d["access_token"]

    def access_until(self, new_item=False):
        """(o acesso, até quando vale, em segundos), para a ponte do site. Com menos de 5 minutos, outro."""
        with self.lock:
            access = self.access(new_item or float(self.read().get("expira") or 0) < self.now() + 300)
            return access, float(self.read().get("expira") or 0)

    def ask_for(self, url):
        """Uma leitura no Microsoft Graph com o acesso da conta. O 401 renova o acesso uma vez."""
        for new_item in (False, True):
            req = urllib.request.Request(url, headers={"Authorization": f"Bearer {self.access(new_item)}"})
            try:
                with self.open_(req, timeout=30) as r:
                    v = json.loads(r.read() or b"{}")
                return v if isinstance(v, dict) else {}
            except urllib.error.HTTPError as e:
                e.close()
                if e.code == 401 and not new_item:
                    continue
                self.log(f"Conta do Outlook: o Graph voltou {e.code}")
                if e.code == 401:
                    raise self._expired() from e
                if e.code == 429 or e.code >= 500:
                    raise GoogleError(OFFLINE, after=True, code=e.code) from e
                raise GoogleError("O Outlook não deixou ver as agendas. Toque em Atualizar agora para tentar de novo.", code=e.code) from e
            except NO_ANSWER as e:
                raise GoogleError("Não consegui falar com a Microsoft agora.", after=True) from e
        return None
