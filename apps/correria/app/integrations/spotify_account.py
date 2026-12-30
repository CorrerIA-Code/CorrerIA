"""As contas do Spotify da casa, para a música da Tela cheia (spotify_player.py): o login de cada pessoa e os pedidos à Web API.

O login é o Authorization Code com PKCE (https://developer.spotify.com/documentation/web-api/tutorials/code-pkce-flow), com o Client ID que
a casa cria no Spotify e sem chave secreta. O Spotify só devolve a pessoa a um endereço https ou ao 127.0.0.1 da própria máquina: no
primeiro, a tela recebe o código sozinha; no segundo, a página não abre, e a pessoa cola aqui o endereço final. O state e o verificador
ficam só na memória, por dez minutos, e valem uma vez e só para quem começou.

Tudo fica em /data/spotify.json (600), fora do Exportar e do backup: o Client ID, de quem é a conta da casa e, de cada login daqui, o
acesso e o nome que a pessoa tem no CorrerIA. Nada do Spotify é guardado (nem o nome da conta, nem uma música): as regras dele não deixam
(https://developer.spotify.com/terms, «Storing Spotify Content»). Desligar apaga na hora.

Os erros saem como SpotifyError: a frase para a pessoa e um código, que é o que a tela compara."""
import base64
import contextlib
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

from integrations import notebook
from shared import api_versions

LOGIN = os.environ.get("CORRERIA_SPOTIFY_LOGIN", "https://accounts.spotify.com")
API = os.environ.get("CORRERIA_SPOTIFY_API", "https://api.spotify.com/{v}")
# As três primeiras são as que o tocador do navegador pede; as outras leem e mandam no que está tocando e leem as playlists
SCOPES = "streaming user-read-email user-read-private user-read-playback-state user-modify-playback-state playlist-read-private"
CLIENT_ID_RE = re.compile(r"[0-9a-f]{32}")
LOOPBACK = "http://127.0.0.1:8099/spotify"
RETURN_RE = re.compile(r"https://[A-Za-z0-9.-]+(?::\d{1,5})?(?:/[A-Za-z0-9_-]+){1,3}/spotify")
LOGIN_LASTS = 600
TIMEOUT = 8
SAID_LONGEST = 160
MAX_BODY = 2 * 1024 * 1024
NO_ANSWER = (urllib.error.URLError, OSError, http.client.HTTPException, ValueError)
WHERE = "Mais › Configurações › Integrações › Spotify"

MESSAGES = {
    "no_client": f"Falta o Client ID do Spotify. Cole em {WHERE}.",
    "no_account": f"Falta entrar com o Spotify. Entre em {WHERE}.",
    "expired": f"O acesso ao Spotify venceu. Entre de novo em {WHERE}.",
    "bad_client": f"O Spotify não reconhece o Client ID. Confira em {WHERE}.",
    "not_listed": "O Spotify não liberou esta conta. No site do Spotify, ponha o e-mail dela em User Management.",
    "free": "O Spotify não deixa esta conta tocar por aqui.",
    "no_device": "Esse aparelho saiu do ar. Abra o Spotify nele ou escolha outro em Onde tocar.",
    "restricted": "O Spotify não deixa fazer isso com o que está tocando.",
    "busy": "O Spotify pediu para esperar um pouco. Tente de novo em {wait}.",
    "offline": "O Spotify não respondeu. Tente de novo.",
    "declined": "O acesso não foi permitido. Entre de novo e toque em Agree.",
    "bad_return": "Esse endereço não é o do fim do login. Copie o endereço inteiro da barra do navegador.",
    "stale_login": "Este login não vale mais. Toque em Entrar com o Spotify de novo.",
}


class SpotifyError(ValueError):
    """code: uma chave de MESSAGES; wait: quantos segundos o Spotify pediu para esperar; said: o motivo, nas palavras do Spotify."""

    def __init__(self, code, wait=0, said=""):
        minutes, said = -(-int(wait) // 60), " ".join(str(said or "").split())[:SAID_LONGEST]
        super().__init__(MESSAGES[code].format(wait="1 minuto" if minutes <= 1 else f"{minutes} minutos") + (f" Resposta do Spotify: «{said}»." if said else ""))
        self.code, self.wait = code, int(wait)


def _json_of(response):
    """O corpo de uma resposta, ou {}: o Spotify responde sem corpo, e um erro no caminho vem em HTML."""
    try:
        data = json.loads(response.read(MAX_BODY) or b"{}")
        return data if isinstance(data, dict) else {}
    except NO_ANSWER:
        return {}


def _denied(error, body):
    """O SpotifyError de uma recusa da Web API. Vale o status e o reason; a frase deles separa a conta que falta liberar e diz à pessoa o motivo de uma recusa: a regra
    de que conta pode tocar é do Spotify, e muda."""
    detail = body.get("error") if isinstance(body.get("error"), dict) else {}
    reason, said = str(detail.get("reason") or ""), str(detail.get("message") or "")
    if error.code == 429:
        with contextlib.suppress(TypeError, ValueError):
            return SpotifyError("busy", min(86400, max(1, int(error.headers.get("Retry-After")))))
        return SpotifyError("busy", 5)
    if error.code == 403:
        if reason == "PREMIUM_REQUIRED":
            return SpotifyError("free", said=said)
        return SpotifyError("not_listed") if "not registered" in said.lower() else SpotifyError("restricted", said=said)
    if error.code == 404:
        return SpotifyError("no_device")
    return SpotifyError("offline" if error.code >= 500 else "restricted")


class SpotifyAccounts:
    def __init__(self, path, log=print, opener=None, now=time.time):
        self.path, self.log, self.now = path, log, now
        self.opener = opener or urllib.request.urlopen
        self.lock = threading.RLock()
        self.pending = {}  # state: {verifier, redirect, login, name, until}
        self.wait_until = {}  # login: até quando o Spotify pediu para não perguntar

    # ---- o arquivo (só no /data, 600)
    def _read(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            data = {}
        data = data if isinstance(data, dict) else {}
        accounts = data.get("accounts")
        return {"client_id": str(data.get("client_id") or ""), "house": str(data.get("house") or ""), "accounts": accounts if isinstance(accounts, dict) else {}}

    def _write(self, data):
        notebook.write_owner_only(self.path, json.dumps(data, ensure_ascii=False))

    def forget(self):
        """Tudo: o Client ID e o acesso de todos (o Apagar o Client ID e o Começar do zero)."""
        with self.lock:
            self.pending.clear()
            self.wait_until.clear()
            with contextlib.suppress(FileNotFoundError):
                os.remove(self.path)

    # ---- de quem é a conta
    def active(self, login):
        """O login da conta que toca na Tela cheia: a de quem ligou para a casa ou, sem ela, a da própria pessoa; "" sem nenhuma."""
        data = self._read()
        return next((who for who in (data["house"], login) if who and who in data["accounts"]), "")

    def status(self, login):
        """O que a tela vê: o fim do Client ID, a conta de quem está na tela e o nome, no CorrerIA, de quem toca na casa. Nenhum acesso."""
        data = self._read()
        mine, playing = data["accounts"].get(login) or {}, data["accounts"].get(self.active(login)) or {}
        return {"client": notebook.end(data["client_id"]), "linked": bool(mine), "expired": bool(mine.get("expired")), "house": bool(mine) and data["house"] == login,
                "house_name": str((data["accounts"].get(data["house"]) or {}).get("name") or ""), "playing_name": str(playing.get("name") or ""), "loopback": LOOPBACK}

    def share(self, login, on):
        """A conta desta pessoa passa a ser (ou deixa de ser) a que toca para a casa."""
        with self.lock:
            data = self._read()
            if login not in data["accounts"]:
                raise SpotifyError("no_account")
            if on:
                data["house"] = login
            elif data["house"] == login:
                data["house"] = ""
            self._write(data)

    def unlink(self, login):
        with self.lock:
            data = self._read()
            data["accounts"].pop(login, None)
            if data["house"] == login:
                data["house"] = ""
            self.wait_until.pop(login, None)
            self.pending = {k: p for k, p in self.pending.items() if p["login"] != login}
            self._write(data)

    # ---- o login
    def set_client(self, client_id):
        value = str(client_id or "").strip().lower()
        if not CLIENT_ID_RE.fullmatch(value):
            raise ValueError("Esse não é o Client ID: ele tem 32 letras e números.")
        with self.lock:
            if self._read()["client_id"] != value:  # o acesso é dado a um Client ID: com outro, o de antes não vale
                self.pending.clear()
                self._write({"client_id": value, "house": "", "accounts": {}})

    def login_url(self, login, name, redirect):
        """O endereço da página do Spotify em que a pessoa entra e permite."""
        client = self._read()["client_id"]
        if not client:
            raise SpotifyError("no_client")
        redirect = str(redirect or "") or LOOPBACK
        if redirect != LOOPBACK and not RETURN_RE.fullmatch(redirect):
            raise ValueError("Abra o CorrerIA pelo endereço que começa com https e tente de novo.")
        state, verifier = secrets.token_urlsafe(24), secrets.token_urlsafe(64)
        with self.lock:
            self.pending = {k: p for k, p in self.pending.items() if p["until"] > self.now() and p["login"] != login}
            self.pending[state] = {"verifier": verifier, "redirect": redirect, "login": login, "name": str(name or ""), "until": self.now() + LOGIN_LASTS}
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        return f"{LOGIN}/authorize?" + urllib.parse.urlencode({"client_id": client, "response_type": "code", "redirect_uri": redirect, "state": state,
                                                               "scope": SCOPES, "code_challenge_method": "S256", "code_challenge": challenge})

    def finish(self, login, address):
        """O endereço em que o Spotify deixou a pessoa (com o code e o state, ou com o error): troca pelo acesso e guarda."""
        query = urllib.parse.parse_qs(urllib.parse.urlsplit(str(address or "").strip()[:4000]).query)
        state, code = (query.get("state") or [""])[0], (query.get("code") or [""])[0]
        if not state or not (code or query.get("error")):
            raise SpotifyError("bad_return")
        with self.lock:
            pending = self.pending.get(state)
            if not pending or pending["login"] != login or pending["until"] <= self.now():
                raise SpotifyError("stale_login")
            del self.pending[state]
        if not code:
            raise SpotifyError("declined" if query["error"][0] == "access_denied" else "offline")
        client = self._read()["client_id"]
        ok, answer = self._ask_token({"grant_type": "authorization_code", "code": code, "redirect_uri": pending["redirect"], "client_id": client, "code_verifier": pending["verifier"]})
        if not ok:
            raise SpotifyError("bad_client" if answer.get("error") == "invalid_client" else "stale_login")
        if not answer.get("refresh_token") or not set(SCOPES.split()) <= set(str(answer.get("scope") or SCOPES).split()):
            raise SpotifyError("declined")
        with self.lock:
            data = self._read()
            if data["client_id"] != client:
                raise SpotifyError("stale_login")
            data["accounts"][login] = {"name": pending["name"], **self._access(answer)}
            data["house"] = data["house"] or login  # a primeira conta já toca para a casa; a pessoa desliga ali mesmo
            self._write(data)

    def _access(self, answer):
        return {"refresh_token": str(answer["refresh_token"]), "access_token": str(answer.get("access_token") or ""),
                "expires_at": self.now() + int(answer.get("expires_in") or 3600) - 60}

    def _ask_token(self, fields):
        """(se deu certo, a resposta). A rede, o limite e o Spotify fora do ar não dizem nada do acesso guardado: viram erro para tentar depois."""
        request = urllib.request.Request(f"{LOGIN}/api/token", data=urllib.parse.urlencode(fields).encode(), method="POST",
                                         headers={"Content-Type": "application/x-www-form-urlencoded"})
        try:
            with self.opener(request, timeout=TIMEOUT) as response:
                return True, _json_of(response)
        except urllib.error.HTTPError as e:
            with e:
                body = _json_of(e)
            self.log(f"Spotify: o login voltou {e.code} {re.sub(r'[^a-z_]', '', str(body.get('error') or ''))[:40]}".rstrip())
            if e.code == 429 or e.code >= 500:
                raise SpotifyError("offline") from None
            return False, body
        except NO_ANSWER:
            raise SpotifyError("offline") from None

    # ---- o acesso
    def access(self, who, renew=False):
        """(o acesso de agora, em quantos segundos vence). renew: outro, mesmo que este pareça valer."""
        with self.lock:
            data = self._read()
            account = data["accounts"].get(who)
            if not account:
                raise SpotifyError("no_account" if data["client_id"] else "no_client")
            if account.get("expired"):
                raise SpotifyError("expired")
            left = float(account.get("expires_at") or 0) - self.now()
            if account.get("access_token") and left > 0 and not renew:
                return account["access_token"], int(left)
            ok, answer = self._ask_token({"grant_type": "refresh_token", "refresh_token": account["refresh_token"], "client_id": data["client_id"]})
            if not ok:
                if answer.get("error") == "invalid_client":
                    raise SpotifyError("bad_client")
                raise self._expire(who)
            # o Spotify troca o acesso duradouro quando quer: o de antes para de valer
            account.update(self._access({"refresh_token": account["refresh_token"], **{k: v for k, v in answer.items() if v}}))
            self._write(data)
            return account["access_token"], int(account["expires_at"] - self.now())

    def _expire(self, who):
        """O acesso vale no máximo seis meses, e a pessoa pode tirar no Spotify: os dois acabam aqui, e nada mais é pedido até ela entrar de novo."""
        data = self._read()
        data["accounts"][who] = {"name": data["accounts"][who].get("name") or "", "expired": True}
        self._write(data)
        self.log("Spotify: o acesso de uma conta venceu; é preciso entrar de novo.")
        return SpotifyError("expired")

    def call(self, who, method, path, query=None, body=None):
        """Um pedido à Web API com a conta de who. {} quando não há corpo. O 401 renova o acesso uma vez."""
        left = self.wait_until.get(who, 0) - self.now()
        if left > 0:
            raise SpotifyError("busy", left)
        url = api_versions.address("spotify", API) + path + ("?" + urllib.parse.urlencode(query) if query else "")
        for renew in (False, True):
            request = urllib.request.Request(url, method=method, data=json.dumps(body or {}).encode() if method != "GET" else None,
                                             headers={"Authorization": f"Bearer {self.access(who, renew)[0]}", "Content-Type": "application/json"})
            try:
                with self.opener(request, timeout=TIMEOUT) as response:
                    return _json_of(response)
            except urllib.error.HTTPError as e:
                with e:
                    answer = _json_of(e)
                if e.code == 401 and not renew:
                    continue
                if e.code == 401:
                    with self.lock:
                        raise self._expire(who) from None
                error = _denied(e, answer)
                if error.code == "busy":
                    self.wait_until[who] = self.now() + error.wait
                self.log(f"Spotify: {method} {path.split('?')[0]} voltou {e.code}")
                raise error from None
            except NO_ANSWER:
                raise SpotifyError("offline") from None
        return None
