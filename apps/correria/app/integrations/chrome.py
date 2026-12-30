"""O Chrome virtual dentro do CorrerIA: o Chrome do neko (github.com/m1k1o/neko, Apache-2.0), que vem na imagem só no amd64.

Com a opção «Chrome virtual» desligada (o padrão), nada dele roda. Ligada, a Tela cheia pede (`ligar`), e o CorrerIA liga tudo pelo
supervisord do neko; depois de `MINUTOS` sem ninguém vendo (nenhum WebSocket aberto), desliga de novo.

O neko escuta só na própria máquina (48080), e a tela dele passa pelo ingress do CorrerIA (/chrome/, `encaminhar`, também o WebSocket). A
entrada sem o token faz o login no neko (um nome novo por vez) e volta para «./?token=…», que o cliente dele usa. O vídeo vai pelo WebRTC
numa porta só (`WEBRTC_PORT`, UDP e TCP), com o endereço do servidor na rede de casa.

As senhas do neko são aleatórias, em /data (600), e nunca aparecem. O perfil do Chrome (com o login do Google, que a pessoa digita lá
dentro) fica em /data/chrome (700)."""
import base64
import glob
import hashlib
import http.client
import json
import math
import os
import re
import secrets
import shlex
import socket
import struct
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import contextlib

NEKO = ("127.0.0.1", 48080)
CDP_PORT = 9222  # CDP só em 127.0.0.1, para abrir link do cupom e ler a página aberta pelo usuário
WEBRTC_PORT = 52000   # a mesma no config.yaml (52000/udp e 52000/tcp): não mude a porta do lado do servidor
READY_WAIT = 120    # segundos para o neko responder depois de ligar
NEKO_BIN = "/usr/bin/neko"
SUPERVISORD = "/usr/bin/supervisord"
CONF = "/etc/correria/chrome/supervisord.conf"
CHROME_CONF = "/etc/neko/supervisord/google-chrome.conf"
PAGE = "https://www.youtube.com/"
IP_RE = re.compile(r"^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$")
# os cabeçalhos de uma conexão só (o pedido vai ao neko com Connection: close, menos o WebSocket)
SKIPPED_HEADERS = ("connection", "keep-alive", "proxy-connection", "transfer-encoding", "te", "trailer", "upgrade")
WAITING = ('<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="2"><title>Chrome virtual</title>'
          '<body style="margin:0;display:grid;place-items:center;height:100vh;background:#202124;color:#e8eaed;'
          'font:16px system-ui,sans-serif">O Chrome virtual está abrindo…</body>').encode()
AMD64_ONLY = "O Chrome virtual só existe em computadores Intel/AMD."
# A tela virtual no formato do lugar do Chrome na Tela cheia; o lado maior até SCREEN_MAX (o vídeo da Intel e o WebRTC), os lados em múltiplos de 8
SCREEN_MAX = 1920
SCREEN_MIN = (320, 240)
ERROR_SCREEN = "O tamanho da tela não vale."


_NOTE_DETAIL_RE = re.compile(r"(detalhecert|nfe_detalhe|consultacompleta)", re.I)
_JS_READ_TAB = (
    "(function(){var hs=[document.documentElement?document.documentElement.outerHTML:''];"
    "try{var fs=document.querySelectorAll('iframe');for(var i=0;i<fs.length;i++){"
    "try{var d=fs[i].contentDocument;if(d&&d.documentElement)hs.push(d.documentElement.outerHTML);}catch(e){}"
    "}}catch(e){}"
    "return {url:location.href||'',title:document.title||'',html:hs.join('\\n')};})()"
)
_JS_OPEN_DETAIL = (
    "(function(){if(!document.querySelector('#tabResult,table[id*=\"tabResult\"]')||document.getElementById('Prod'))return false;"
    "var el=document.getElementById('Body_conFooter_btnVerDetalhe');"
    "if(!el){var cs=document.querySelectorAll('a,button,input[type=\"button\"],input[type=\"submit\"]');"
    "for(var i=0;i<cs.length;i++){var t=((cs[i].textContent||cs[i].value||'')+'').trim().toLowerCase();"
    "if(t.indexOf('ver nfc-e detalhada')>=0||t.indexOf('ver nfce detalhada')>=0){el=cs[i];break;}}}"
    "if(!el)return false;el.click();return true;})()"
)


def _choose_tab(tabs, preferred_url="", choose=None):
    host_pref = urllib.parse.urlparse(str(preferred_url or "")).hostname or ""
    candidate = []
    if host_pref:
        candidate = [a for a in tabs if urllib.parse.urlparse(str(a.get("url") or "")).hostname == host_pref]
    if not candidate and callable(choose):
        candidate = [a for a in tabs if choose(str(a.get("url") or ""))]
    if candidate:
        det = next((a for a in reversed(candidate) if _NOTE_DETAIL_RE.search(str(a.get("url") or ""))), None)
        return det or candidate[-1]
    return next((a for a in reversed(tabs) if not str(a.get("url") or "").startswith("https://www.youtube.com/")), tabs[-1])


def _has_detailed_prod(html):
    return 'id="Prod"' in html or "id='Prod'" in html or "fixo-prod-serv-descricao" in html


def _has_nfce_detail_button(html):
    if _has_detailed_prod(html) or "tabResult" not in html:
        return False
    low = html.lower()
    return "btnverdetalhe" in low or "ver nfc-e detalhada" in low or "ver nfce detalhada" in low


def screen_size(width, height, maximum=SCREEN_MAX):
    """O tamanho da tela virtual para um lugar de largura x altura (px da tela): o mesmo formato, o lado maior até `maximo`
    e os lados em múltiplos de 8 (o neko arredonda a largura; o H.264 quer os dois pares)."""
    try:
        l, a = float(width), float(height)
    except (TypeError, ValueError):
        raise ValueError(ERROR_SCREEN) from None
    if not (100 <= l <= 20000 and 100 <= a <= 20000):  # o NaN também não passa
        raise ValueError(ERROR_SCREEN)
    f = min(1.0, maximum / max(l, a))
    return max(SCREEN_MIN[0], int(l * f) // 8 * 8), max(SCREEN_MIN[1], int(a * f) // 8 * 8)


def clean_profile(profile):
    """O Chrome desligado pelo CorrerIA (sem ninguém vendo) fecha sem avisar e, na volta, pergunta «Restaurar
    páginas?». Antes de ligar, o perfil diz que ele fechou direito (o Default/Preferences)."""
    file = os.path.join(profile, "Default", "Preferences")
    try:
        with open(file, encoding="utf-8") as f:
            pref = json.load(f)
    except (OSError, ValueError):
        return False
    if not isinstance(pref, dict):
        return False
    p = pref.get("profile") if isinstance(pref.get("profile"), dict) else {}
    if p.get("exit_type") == "Normal" and p.get("exited_cleanly") is True:
        return False
    pref["profile"] = {**p, "exit_type": "Normal", "exited_cleanly": True}
    with open(file, "w", encoding="utf-8") as f:
        json.dump(pref, f, ensure_ascii=False)
    return True


def valid_ip(t):
    m = IP_RE.match(str(t or "").strip())
    return bool(m) and all(int(x) <= 255 for x in m.groups())


def has_vaapi(run_it=subprocess.run, find=glob.glob):
    """A Intel codifica H.264 (VAEntrypointEncSlice no vainfo de algum /dev/dri/renderD*)? O dispositivo, ou ""."""
    for dev in sorted(find("/dev/dri/renderD*")):
        try:
            r = run_it(["vainfo", "--display", "drm", "--device", dev], capture_output=True, text=True, timeout=20)
        except (OSError, subprocess.SubprocessError):
            continue
        if re.search(r"VAProfileH264\w*\s*:\s*VAEntrypointEncSlice", (r.stdout or "") + (r.stderr or "")):
            return dev
    return ""


def chrome_conf_get(profile, cdp_port=CDP_PORT):
    """O programa do Chrome (e do openbox) no supervisord do neko: o perfil em /data/chrome, sem o sandbox (no contêiner),
    sem o /dev/shm (pequeno), o YouTube na abertura e CDP local em 127.0.0.1 para abrir e ler a aba de cupom fiscal."""
    args = ["/usr/bin/google-chrome", "--no-sandbox", "--disable-dev-shm-usage", "--window-position=0,0",
            "--display=%(ENV_DISPLAY)s", f"--user-data-dir={profile}", "--no-first-run", "--no-default-browser-check",
            "--start-maximized", "--disable-gpu", "--disable-software-rasterizer", "--autoplay-policy=no-user-gesture-required",
            "--password-store=basic", "--lang=pt-BR", "--disable-features=Translate",
            f"--remote-debugging-port={cdp_port}", "--remote-debugging-address=127.0.0.1", "--remote-allow-origins=*",
            PAGE]
    cmd = " ".join(shlex.quote(a) if " " in a else a for a in args)
    return f"""[program:google-chrome]
environment=HOME="/home/%(ENV_USER)s",USER="%(ENV_USER)s",DISPLAY="%(ENV_DISPLAY)s"
command={cmd}
stopsignal=INT
autorestart=true
priority=800
user=%(ENV_USER)s
stdout_logfile=/var/log/neko/google-chrome.log
stdout_logfile_maxbytes=10MB
stdout_logfile_backups=2
redirect_stderr=true

[program:openbox]
environment=HOME="/home/%(ENV_USER)s",USER="%(ENV_USER)s",DISPLAY="%(ENV_DISPLAY)s"
command=/usr/bin/openbox --config-file /etc/neko/openbox.xml
autorestart=true
priority=300
user=%(ENV_USER)s
stdout_logfile=/var/log/neko/openbox.log
stdout_logfile_maxbytes=10MB
stdout_logfile_backups=2
redirect_stderr=true
"""


class Chrome:
    def __init__(self, data_dir, log, supervisor="http://supervisor", token="", is_enabled=None, is_available=None, open_=None,
                 vaapi=None, now=time.time, neko=NEKO, conf=CONF, chrome_conf=CHROME_CONF, minutes=lambda: 20, verify=30,
                 prepare_profile=None, snooze=time.sleep, cdp_port=CDP_PORT):
        self.data, self.log, self.sup, self.token = data_dir, log, supervisor, token
        self.is_enabled = is_enabled or (lambda: False)       # a opção «Chrome virtual» (o chrome_on do config)
        self._disp = is_available                       # None: o neko e o supervisord na imagem (só no amd64)
        self.open_ = open_ or subprocess.Popen        # liga o supervisord (os testes trocam)
        self.vaapi = vaapi if vaapi is not None else has_vaapi
        self.now, self.neko, self.conf, self.chrome_conf = now, neko, conf, chrome_conf
        self.cdp_port = cdp_port
        self.minutes, self.verify, self.snooze = minutes, verify, snooze  # minutes(): sem ninguém vendo, desliga depois disso; 0 é nunca
        self.prepare_profile = prepare_profile or self._profile
        self.proc = None
        self.is_ready = False
        self.connecting = False
        self.error = ""
        self.actives = 0          # os WebSocket do neko abertos agora (gente vendo)
        self.last = now()
        self.lock = threading.RLock()
        self.lock_screen = threading.Lock()
        self._screen = None  # O último tamanho pedido ao neko (com ele ligado)
        self._token_admin = ""   # o login de admin no neko (só o admin muda a tela)
        self.end = threading.Event()
        self._watcher = None

    # ---- o que a tela vê
    def is_available(self):
        if self._disp is not None:
            return bool(self._disp() if callable(self._disp) else self._disp)
        return os.path.exists(NEKO_BIN) and os.path.exists(SUPERVISORD)

    def is_running(self):
        return self.proc is not None and self.proc.poll() is None

    def state(self):
        """{disponivel, ligado (a opção), rodando, pronto, ligando, erro, motivo (sem o amd64)}."""
        d = self.is_available()
        return {"disponivel": d, "ligado": bool(self.is_enabled()) and d, "rodando": self.is_running(), "pronto": self.is_ready and self.is_running(),
                "ligando": self.connecting, "erro": self.error, "motivo": "" if d else AMD64_ONLY, "minutos": self.minutes()}

    # ---- ligar
    def password(self, name):
        """A senha do neko (admin ou usuario): criada uma vez, aleatória, só em /data (600). Nunca vai para a tela nem para o log."""
        file = os.path.join(self.data, f"neko-{name}")
        with contextlib.suppress(OSError):
            with open(file, encoding="utf-8") as f:
                s = f.read().strip()
            if len(s) >= 24:
                return s
        s = secrets.token_urlsafe(24)
        fd = os.open(file, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(s)
        os.chmod(file, 0o600)
        return s

    def _supervisor(self, full_path, timeout=10):
        req = urllib.request.Request(self.sup + full_path, headers={"Authorization": f"Bearer {self.token}"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                d = json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            e.close()
            raise ValueError(f"o Supervisor respondeu {e.code}") from None
        return d.get("data") if isinstance(d, dict) and isinstance(d.get("data"), dict) else {}

    def home_ip(self):
        """O endereço do servidor na rede de casa, que vai no WebRTC (o vídeo vai direto para a TV): o da interface principal
        do Home Assistant (o /network/info, que o papel padrão do app já lê)."""
        try:
            for i in self._supervisor("/network/info").get("interfaces") or []:
                if not i.get("primary"):
                    continue
                for a in ((i.get("ipv4") or {}).get("address") or []):
                    ip = str(a).split("/")[0]
                    if valid_ip(ip):
                        return ip
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
            self.log("Chrome virtual: não consegui o endereço da casa no Supervisor:", e)
        return ""

    def environment(self, ip, vaapi_dev):
        """As variáveis do neko (v3)."""
        e = {
            "NEKO_SERVER_BIND": f"{self.neko[0]}:{self.neko[1]}",
            "NEKO_DESKTOP_SCREEN": "1920x1080@30",
            "NEKO_MEMBER_PROVIDER": "multiuser",
            "NEKO_MEMBER_MULTIUSER_ADMIN_PASSWORD": self.password("admin"),
            "NEKO_MEMBER_MULTIUSER_USER_PASSWORD": self.password("usuario"),
            "NEKO_SESSION_IMPLICIT_HOSTING": "true",
            "NEKO_SESSION_COOKIE_ENABLED": "false",  # o login devolve o token (o encaminhar passa para o cliente)
            "NEKO_SESSION_MERCIFUL_RECONNECT": "true",
            "NEKO_WEBRTC_UDPMUX": str(WEBRTC_PORT),
            "NEKO_WEBRTC_TCPMUX": str(WEBRTC_PORT),
            "NEKO_WEBRTC_ICELITE": "true",
            "NEKO_CAPTURE_VIDEO_CODEC": "h264",  # a Intel 12ª codifica H.264
            "NEKO_VIDEO_BITRATE": "6000",
            "NEKO_MAX_FPS": "30",
            "NEKO_HWENC": "vaapi" if vaapi_dev else "none",
            "LIBVA_DRIVER_NAME": "iHD",
            "CORRERIA_VAAPI": vaapi_dev,
        }
        if ip:
            e["NEKO_WEBRTC_NAT1TO1"] = ip
        return e

    def _profile(self, profile, vaapi_dev):
        """O perfil do Chrome (700, do usuário do neko, sem a trava de outro contêiner) e o neko no grupo da placa."""
        os.makedirs(profile, mode=0o700, exist_ok=True)
        os.chmod(profile, 0o700)
        for x in ("SingletonLock", "SingletonSocket", "SingletonCookie"):
            with contextlib.suppress(OSError):
                os.remove(os.path.join(profile, x))
        clean_profile(profile)
        subprocess.run(["chown", "-R", "neko:neko", profile], check=False, timeout=120)
        if vaapi_dev:  # o usuário do neko entra no grupo da placa (o número do /dev/dri/renderD* do servidor)
            gid = str(os.stat(vaapi_dev).st_gid)
            subprocess.run(["/usr/bin/add-render-group.sh"], env=dict(os.environ, RENDER_GID=gid), check=False, timeout=30)

    def enable(self):
        """Liga o Chrome virtual (se não está). Devolve o estado; a tela pergunta até ficar pronto."""
        if not self.is_available():
            raise ValueError(AMD64_ONLY)
        if not self.is_enabled():
            raise ValueError("Ligue o Chrome virtual em Mais › Configurações › Opções › Tela cheia.")
        with self.lock:
            self.play()
            if self.is_running() or self.connecting:
                return self.state()
            self.connecting, self.is_ready, self.error = True, False, ""
        threading.Thread(target=self._enable, daemon=True).start()
        return self.state()

    def _enable(self):
        try:
            vaapi_dev = self.vaapi()
            ip = self.home_ip()
            profile = os.path.join(self.data, "chrome")
            self.prepare_profile(profile, vaapi_dev)
            with open(self.chrome_conf, "w", encoding="utf-8") as f:
                f.write(chrome_conf_get(profile, self.cdp_port))
            env = dict(os.environ, **self.environment(ip, vaapi_dev))
            self.log(f"Chrome virtual: codificação: {'Intel (VAAPI, ' + vaapi_dev + ')' if vaapi_dev else 'processador'}; "
                     f"WebRTC na porta {WEBRTC_PORT}{' (' + ip + ')' if ip else ' (sem o endereço da casa)'}; {f'desliga depois de {self.minutes()} min sem ninguém' if self.minutes() else 'não desliga sozinho'}")
            with self.lock:
                self.proc = self.open_([SUPERVISORD, "-c", self.conf], env=env)
            self._watch()
            until = self.now() + READY_WAIT
            while self.now() < until and self.is_running():
                if self.healthy():
                    self.is_ready = True
                    return
                self.snooze(1)
            self.error = "O Chrome virtual não respondeu." if self.is_running() else "O Chrome virtual não ligou."
            self.log("Chrome virtual:", self.error)
            self.stop()
        except (OSError, ValueError, subprocess.SubprocessError) as e:
            self.error = "O Chrome virtual não ligou."
            self.log("Chrome virtual: não ligou:", e)
        finally:
            self.connecting = False

    def stop(self, reason=""):
        """Desliga tudo (o supervisord desliga o neko, o Chrome, o som e a tela virtual)."""
        with self.lock:
            p, self.proc, self.is_ready = self.proc, None, False
            self._screen, self._token_admin = None, ""  # o neko de novo volta à tela de sempre e esquece os logins
        if p is None or p.poll() is not None:
            return False
        if reason:
            self.log(f"Chrome virtual: {reason}")
        p.terminate()
        try:
            p.wait(timeout=20)
        except subprocess.TimeoutExpired:
            p.kill()
        return True

    # ---- quem está vendo
    def play(self):
        self.last = self.now()

    def stopped(self):
        most = self.minutes()
        return bool(most) and self.actives == 0 and self.now() - self.last >= most * 60

    def playing(self):
        """Um vídeo ou um som tocando numa aba do Chrome virtual (a tela pergunta antes de fechar por falta de uso:
        quem assiste um filme não mexe no mouse). Sem resposta do navegador, não está."""
        try:
            tabs = self.tabs()
        except ValueError:
            return False
        for tab in tabs:
            try:
                r = _cdp_command(tab["webSocketDebuggerUrl"], "Runtime.evaluate", {"expression": _JS_PLAYING, "returnByValue": True}, timeout=4)
            except (OSError, ValueError, KeyError) as e:
                self.log("Chrome virtual: não consegui ver se a aba toca:", e)
                continue
            if ((r or {}).get("result") or {}).get("value") is True:
                return True
        return False

    def no_usage(self):
        """A tela ficou `minutos` sem ninguém mexer e fechou o Chrome virtual; desliga na hora, sem esperar a vigia."""
        self.stop(f"{self.minutes()} minutos sem uso na tela: desligando")
        return self.state()

    def check(self):
        """Uma volta da vigia: a opção desligada, ou ninguém vendo há `minutos`, desliga."""
        if not self.is_running():
            return False
        if not self.is_enabled():
            return self.stop("a opção foi desligada: desligando")
        if self.stopped():
            return self.stop(f"{self.minutes()} minutos sem ninguém: desligando")
        return False

    def _watch(self):
        if self._watcher and self._watcher.is_alive():
            return

        def watchman():
            while not self.end.wait(self.verify):
                try:
                    self.check()
                except Exception as e:  # noqa: BLE001
                    self.log("Chrome virtual:", e)
                if not self.is_running():
                    return
        self._watcher = threading.Thread(target=watchman, daemon=True)
        self._watcher.start()

    # ---- o neko
    def _neko(self, method, full_path, body=None, timeout=5, token=""):
        hdr = {"Content-Type": "application/json", **({"Authorization": f"Bearer {token}"} if token else {})}
        req = urllib.request.Request(f"http://{self.neko[0]}:{self.neko[1]}{full_path}", method=method,
                                     data=json.dumps(body).encode() if body is not None else None, headers=hdr)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            try:
                return e.code, e.read()
            finally:
                e.close()

    def healthy(self):
        try:
            return self._neko("GET", "/health")[0] == 200
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError):
            return False

    # ---- A tela no formato do lugar
    def screen(self, width, height):
        """A tela virtual no formato do lugar do Chrome na Tela cheia. Só o admin do neko muda a tela: o CorrerIA entra como admin e pede o
        tamanho (POST /api/room/screen). Recusou: o modo pronto de formato mais parecido."""
        target = screen_size(width, height)
        if not (self.is_running() and self.is_ready):
            return {"ok": False}
        with self.lock_screen:
            if self._screen and self._screen[0] == target:
                return {"ok": True, "largura": self._screen[1][0], "altura": self._screen[1][1]}
            try:
                done = self._request_screen(target)
            except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
                self.log("Chrome virtual: o neko não mudou a tela:", e)
                return {"ok": False}
            self._screen = (target, done)
        return {"ok": True, "largura": done[0], "altura": done[1]}

    def _admin(self, new_item=False):
        if new_item or not self._token_admin:
            st, body = self._neko("POST", "/api/login", {"username": "correria-" + secrets.token_hex(3), "password": self.password("admin")})
            if st != 200:
                raise ValueError(f"o neko respondeu {st} ao login")
            self._token_admin = str(json.loads(body).get("token") or "")
            if not self._token_admin:
                raise ValueError("o neko não mandou o token")
        return self._token_admin

    def _as_admin(self, method, full_path, body=None):
        st, r = self._neko(method, full_path, body, token=self._admin())
        if st == 401:  # o login venceu: entra de novo
            st, r = self._neko(method, full_path, body, token=self._admin(new_item=True))
        return st, r

    def _request_screen(self, target):
        st, _ = self._as_admin("POST", "/api/room/screen", {"width": target[0], "height": target[1], "rate": 30})
        if st == 200:
            return target
        st, r = self._as_admin("GET", "/api/room/screen/configurations")
        if st != 200:
            raise ValueError(f"o neko respondeu {st}")
        modes_list = json.loads(r or b"[]")
        modes_list = [m for m in modes_list if isinstance(m, dict) and isinstance(m.get("width"), int) and isinstance(m.get("height"), int)
                 and m["width"] > 0 and m["height"] > 0] if isinstance(modes_list, list) else []
        if not modes_list:
            raise ValueError("o neko não tem outro tamanho")
        fmt_kind = target[0] / target[1]
        m = min(modes_list, key=lambda m: (round(abs(math.log(m["width"] / m["height"] / fmt_kind)), 3), abs(m["width"] - target[0])))
        st, _ = self._as_admin("POST", "/api/room/screen", {"width": m["width"], "height": m["height"], "rate": m.get("rate") or 30})
        if st != 200:
            raise ValueError(f"o neko respondeu {st}")
        return m["width"], m["height"]

    def enter(self):
        """O login no neko com a senha de usuário (um nome novo por vez: o mesmo nome conectado em outra tela recusa)."""
        st, body = self._neko("POST", "/api/login", {"username": "casa-" + secrets.token_hex(3), "password": self.password("usuario")})
        if st != 200:
            raise ValueError(f"o neko respondeu {st}")
        return str(json.loads(body).get("token") or "")

    # ---- Controle local do Chrome virtual (CDP em 127.0.0.1) para abrir e ler a aba do cupom fiscal
    def _cdp_http(self, method, full_path, timeout=8):
        req = urllib.request.Request(f"http://127.0.0.1:{self.cdp_port}{full_path}", method=method)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read(4_000_000).decode("utf-8", "replace") or "null")

    def tabs(self):
        """Lista as abas (type == 'page') abertas no Chrome virtual via CDP local."""
        if not (self.is_running() and self.is_ready):
            raise ValueError("O Chrome virtual ainda não está pronto.")
        try:
            item_list = self._cdp_http("GET", "/json/list")
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
            raise ValueError("Não consegui falar com o navegador do Chrome virtual agora.") from e
        if not isinstance(item_list, list):
            return []
        return [a for a in item_list if isinstance(a, dict) and a.get("type") == "page" and a.get("webSocketDebuggerUrl")]

    def _cdp_browser_ws(self):
        view = self._cdp_http("GET", "/json/version")
        return str((view or {}).get("webSocketDebuggerUrl") or "") if isinstance(view, dict) else ""

    def set_full_screen(self, active=True, target_id=""):
        """Coloca ou tira a janela do Chrome virtual da tela cheia (esconde barra de abas e endereço durante a nota fiscal)."""
        if not (self.is_running() and self.is_ready):
            return False
        try:
            ws_b = self._cdp_browser_ws()
            if not ws_b:
                return False
            params = {"targetId": target_id} if target_id else {}
            win = _cdp_command(ws_b, "Browser.getWindowForTarget", params)
            wid = (win or {}).get("windowId")
            if wid is None:
                return False
            state = "fullscreen" if active else "maximized"
            if not active:
                with contextlib.suppress(OSError, ValueError):
                    _cdp_command(ws_b, "Browser.setWindowBounds", {"windowId": wid, "bounds": {"windowState": "normal"}})
            _cdp_command(ws_b, "Browser.setWindowBounds", {"windowId": wid, "bounds": {"windowState": state}})
            return True
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError):
            return False

    def restore_window(self, close_notes=None):
        """Sai da tela cheia do Chrome virtual e fecha abas temporárias de nota fiscal (mantendo ao menos uma aba aberta)."""
        if not (self.is_running() and self.is_ready):
            return {"ok": True, "fechadas": 0}
        self.set_full_screen(False)
        closed_list = 0
        if callable(close_notes):
            try:
                tabs = self.tabs()
            except ValueError:
                tabs = []
            notes_list = [a for a in tabs if close_notes(str(a.get("url") or ""))]
            other_ones = [a for a in tabs if a not in notes_list]
            if other_ones:
                for a in notes_list:
                    aid = str(a.get("id") or "")
                    if not aid:
                        continue
                    with contextlib.suppress(urllib.error.URLError, http.client.HTTPException, OSError, ValueError):
                        self._cdp_http("GET", "/json/close/" + urllib.parse.quote(aid, safe=""))
                        closed_list += 1
                with contextlib.suppress(OSError, ValueError):
                    _cdp_command(other_ones[0]["webSocketDebuggerUrl"], "Page.bringToFront")
        return {"ok": True, "fechadas": closed_list}

    def open_url(self, url, full_screen=False):
        """Abre um endereço http(s) em uma nova aba do Chrome virtual (ou traz a aba existente para frente)."""
        u = str(url or "").strip()
        if not u.startswith(("http://", "https://")):
            raise ValueError("Endereço inválido.")
        self.play()
        tabs = self.tabs()
        # se já houver uma aba aberta exatamente com a mesma URL, só traz para frente
        for a in tabs:
            if str(a.get("url") or "") == u:
                with contextlib.suppress(OSError):
                    _cdp_command(a["webSocketDebuggerUrl"], "Page.bringToFront")
                aid = a.get("id") or ""
                if full_screen:
                    self.set_full_screen(True, target_id=aid)
                return {"ok": True, "url": u, "aba": aid}
        # cria nova aba via PUT /json/new?<url> (Chrome 111+); fallback via Page.navigate na primeira aba
        with contextlib.suppress(urllib.error.URLError, http.client.HTTPException, OSError, ValueError):
            new_one = self._cdp_http("PUT", "/json/new?" + urllib.parse.quote(u, safe=""))
            if isinstance(new_one, dict) and new_one.get("webSocketDebuggerUrl"):
                with contextlib.suppress(OSError):
                    _cdp_command(new_one["webSocketDebuggerUrl"], "Page.bringToFront")
                aid = new_one.get("id") or ""
                if full_screen:
                    self.set_full_screen(True, target_id=aid)
                return {"ok": True, "url": u, "aba": aid}
        if not tabs:
            raise ValueError("Nenhuma aba aberta no Chrome virtual.")
        _cdp_command(tabs[0]["webSocketDebuggerUrl"], "Page.navigate", {"url": u})
        _cdp_command(tabs[0]["webSocketDebuggerUrl"], "Page.bringToFront")
        aid = tabs[0].get("id") or ""
        if full_screen:
            self.set_full_screen(True, target_id=aid)
        return {"ok": True, "url": u, "aba": aid}

    def _read_tab(self, tab):
        res = _cdp_command(tab["webSocketDebuggerUrl"], "Runtime.evaluate", {"expression": _JS_READ_TAB, "returnByValue": True})
        val = ((res or {}).get("result") or {}).get("value")
        if not isinstance(val, dict):
            raise ValueError("Não consegui ler o conteúdo da aba aberta no Chrome virtual.")
        return {"url": str(val.get("url") or tab.get("url") or ""), "titulo": str(val.get("title") or tab.get("title") or ""), "html": str(val.get("html") or "")}

    def _open_nfce_detail(self, tab, read_data, tabs_before, waits=5.5, step=0.35):
        """Quando a NFC-e resumida já está aberta (pós-verificação), abre 'Ver NFC-e detalhada' para ler os EANs."""
        if not _has_nfce_detail_button(read_data.get("html") or ""):
            return read_data
        ids_before = {a.get("id") for a in tabs_before if a.get("id")}
        target_host = urllib.parse.urlparse(read_data.get("url") or "").hostname or ""
        try:
            clicked = _cdp_command(
                tab["webSocketDebuggerUrl"],
                "Runtime.evaluate",
                {"expression": _JS_OPEN_DETAIL, "returnByValue": True, "userGesture": True},
            )
            if not ((clicked or {}).get("result") or {}).get("value"):
                return read_data
        except (OSError, ValueError):
            return read_data
        end = time.monotonic() + max(0.2, float(waits))
        while time.monotonic() < end:
            time.sleep(step)
            try:
                current = self.tabs()
            except ValueError:
                continue
            cand = next((a for a in reversed(current) if _NOTE_DETAIL_RE.search(str(a.get("url") or ""))), None)
            if cand is None and target_host:
                cand = next(
                    (a for a in reversed(current) if a.get("id") not in ids_before and urllib.parse.urlparse(str(a.get("url") or "")).hostname == target_host),
                    None,
                )
            if cand is None:
                continue
            try:
                det = self._read_tab(cand)
            except (OSError, ValueError):
                continue
            if _has_detailed_prod(det.get("html") or ""):
                return det
        return read_data

    def read_html(self, preferred_url="", choose=None, wait_detail=5.5, step_detail=0.35):
        """Lê o HTML renderizado da aba de cupom fiscal aberta no Chrome virtual (incluindo iframes da mesma origem)."""
        self.play()
        tabs = self.tabs()
        if not tabs:
            raise ValueError("Nenhuma aba aberta no Chrome virtual.")
        target = _choose_tab(tabs, preferred_url=preferred_url, choose=choose)
        read_data = self._read_tab(target)
        return self._open_nfce_detail(target, read_data, tabs, waits=wait_detail, step=step_detail)

    def forward(self, h, prefix="/chrome"):
        """O pedido da tela (h: o BaseHTTPRequestHandler do servidor da tela) para o neko, sem o prefixo; o WebSocket fica
        aberto nos dois sentidos. A conexão fecha no fim (uma por pedido)."""
        h.close_connection = True
        target = h.path[len(prefix):] or "/"  # o Tela.chrome só manda o /chrome/…
        full_path, _, search = target.partition("?")
        self.play()
        if not self.is_running():
            _response(h, 503, WAITING, ("Content-Type: text/html; charset=utf-8",))
            return
        if h.command == "GET" and full_path in ("/", "/index.html") and not re.search(r"(^|&)token=", search):
            try:
                token = self.enter()
            except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
                self.log("Chrome virtual: o neko ainda não aceitou o login:", e)
                token = ""
            if not token:
                _response(h, 503, WAITING, ("Content-Type: text/html; charset=utf-8",))
                return
            embed = "embed=1&" if re.search(r"(^|&)embed=1(&|$)", search) else ""  # O neko sem a barra dele
            _response(h, 302, b"", (f"Location: ./?{embed}token={token}",))
            return
        ws = "websocket" in str(h.headers.get("Upgrade") or "").lower()
        hdr = [f"{k}: {v}" for k, v in h.headers.items() if k.lower() not in SKIPPED_HEADERS]
        if ws:
            hdr += ["Connection: Upgrade", f"Upgrade: {h.headers.get('Upgrade')}"]
        else:
            hdr.append("Connection: close")
        n = int(h.headers.get("Content-Length") or 0) if not ws else 0
        body = h.rfile.read(n) if n > 0 else b""
        try:
            destination = socket.create_connection(self.neko, timeout=10)
        except OSError:
            _response(h, 503, WAITING, ("Content-Type: text/html; charset=utf-8",))
            return
        seeing = ws and full_path.endswith("/api/ws")
        if seeing:
            with self.lock:
                self.actives += 1
        try:
            destination.sendall((f"{h.command} {target} HTTP/1.1\r\n" + "\r\n".join(hdr) + "\r\n\r\n").encode("latin-1") + body)
            h.connection.settimeout(None)
            destination.settimeout(None)
            _pipes(h, destination)
        except OSError:
            pass  # a pessoa fechou a tela no meio
        finally:
            if seeing:
                with self.lock:
                    self.actives -= 1
            self.play()
            destination.close()


def _response(h, status, body=b"", extra=()):
    reason = {200: "OK", 302: "Found", 404: "Not Found", 503: "Service Unavailable"}.get(status, "OK")
    rows = [f"HTTP/1.1 {status} {reason}", f"Content-Length: {len(body)}", "Cache-Control: no-store", "Connection: close", *extra]
    with contextlib.suppress(OSError):
        h.connection.sendall(("\r\n".join(rows) + "\r\n\r\n").encode("latin-1") + body)


def _pipes(h, neko):
    """Os dois sentidos. O neko fechou (a resposta acabou, ou o WebSocket): fecha o cliente também; o cliente fechou: avisa
    o neko. Do cliente, lê pelo rfile (o que já veio junto com o pedido está guardado nele)."""
    def of_neko():
        with contextlib.suppress(OSError):
            while True:
                d = neko.recv(65536)
                if not d:
                    break
                h.connection.sendall(d)
        with contextlib.suppress(OSError):
            h.connection.shutdown(socket.SHUT_RDWR)
    t = threading.Thread(target=of_neko, daemon=True)
    t.start()
    with contextlib.suppress(OSError, ValueError):
        while True:
            d = h.rfile.read1(65536)
            if not d:
                break
            neko.sendall(d)
    with contextlib.suppress(OSError):
        neko.shutdown(socket.SHUT_WR)
    t.join(10)
    if t.is_alive():  # o neko não fechou do lado dele: fecha os dois sentidos
        with contextlib.suppress(OSError):
            neko.shutdown(socket.SHUT_RDWR)
        t.join()


def _ws_send(sock, opcode, data):
    hdr = bytearray([0x80 | opcode])
    n = len(data)
    if n < 126:
        hdr.append(0x80 | n)
    elif n < 65536:
        hdr.append(0x80 | 126)
        hdr.extend(struct.pack("!H", n))
    else:
        hdr.append(0x80 | 127)
        hdr.extend(struct.pack("!Q", n))
    mask = secrets.token_bytes(4)
    hdr.extend(mask)
    masked = bytes(b ^ mask[i & 3] for i, b in enumerate(data))
    sock.sendall(bytes(hdr) + masked)


def _ws_read_exact(sock, n, buf):
    while len(buf) < n:
        chunk = sock.recv(max(4096, n - len(buf)))
        if not chunk:
            raise OSError("conexão CDP encerrada")
        buf.extend(chunk)
    out = bytes(buf[:n])
    del buf[:n]
    return out


def _ws_read_message(sock, buf, maximum=None):
    """Uma mensagem inteira. maximo: a que passa disso (em bytes) derruba a ligação, em vez de encher a memória."""
    parts, total = [], 0
    while True:
        b1, b2 = _ws_read_exact(sock, 2, buf)
        fin = bool(b1 & 0x80)
        op = b1 & 0x0F
        masked = bool(b2 & 0x80)
        ln = b2 & 0x7F
        if ln == 126:
            ln = struct.unpack("!H", _ws_read_exact(sock, 2, buf))[0]
        elif ln == 127:
            ln = struct.unpack("!Q", _ws_read_exact(sock, 8, buf))[0]
        total += ln
        if maximum and total > maximum:
            raise OSError("resposta grande demais do navegador")
        mask = _ws_read_exact(sock, 4, buf) if masked else b""
        workload = _ws_read_exact(sock, ln, buf) if ln else b""
        if masked:
            workload = bytes(b ^ mask[i & 3] for i, b in enumerate(workload))
        if op == 8:
            raise OSError("conexão CDP fechada pelo navegador")
        if op == 9:
            _ws_send(sock, 10, workload)
            continue
        if op == 10:
            continue
        parts.append(workload)
        if fin:
            return b"".join(parts)


# Um vídeo ou um som tocando agora na aba (também nos quadros da mesma origem)
_JS_PLAYING = """(() => { const docs = [document]; for (const f of document.querySelectorAll('iframe')) { try { if (f.contentDocument) docs.push(f.contentDocument); } catch (e) {} }
  return docs.some(d => [...d.querySelectorAll('video, audio')].some(m => !m.paused && !m.ended && m.readyState > 2)); })()"""


def _cdp_ligar(ws_url, timeout):
    """A ligação com o DevTools, só na própria máquina: (o soquete, o que já chegou)."""
    p = urllib.parse.urlparse(str(ws_url or ""))
    if p.scheme != "ws" or p.hostname not in ("127.0.0.1", "localhost") or not p.port:
        raise ValueError("Endereço CDP inválido.")
    full_path = p.path + (f"?{p.query}" if p.query else "")
    key = base64.b64encode(secrets.token_bytes(16)).decode("ascii")
    awaited = base64.b64encode(hashlib.sha1((key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode("ascii")).digest()).decode("ascii")
    sock = socket.create_connection((p.hostname, p.port), timeout=timeout)
    try:
        sock.settimeout(timeout)
        req = (f"GET {full_path or '/'} HTTP/1.1\r\nHost: {p.hostname}:{p.port}\r\nUpgrade: websocket\r\n"
               f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n")
        sock.sendall(req.encode("ascii"))
        buf = bytearray()
        while b"\r\n\r\n" not in buf:
            d = sock.recv(4096)
            if not d:
                raise OSError("sem resposta no handshake CDP")
            buf.extend(d)
        idx = buf.index(b"\r\n\r\n")
        hdr = bytes(buf[:idx]).decode("latin-1")
        del buf[:idx + 4]
        if " 101 " not in hdr.splitlines()[0] or awaited not in hdr:
            raise ValueError("handshake CDP recusado pelo navegador.")
        return sock, buf
    except BaseException:
        sock.close()
        raise


def _cdp_command(ws_url, method, params=None, timeout=12):
    """Envia um comando CDP via WebSocket estritamente local e devolve o campo 'result'."""
    sock, buf = _cdp_ligar(ws_url, timeout)
    with sock:
        payload = json.dumps({"id": 1, "method": method, "params": params or {}}).encode("utf-8")
        _ws_send(sock, 1, payload)
        for _ in range(40):
            raw = _ws_read_message(sock, buf)
            try:
                msg = json.loads(raw.decode("utf-8", "replace"))
            except ValueError:
                continue
            if isinstance(msg, dict) and msg.get("id") == 1:
                if "error" in msg:
                    raise ValueError(str((msg["error"] or {}).get("message") or "erro no comando do navegador"))
                return msg.get("result")
        raise ValueError("o navegador demorou demais para responder.")
