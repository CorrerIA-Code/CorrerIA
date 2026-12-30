"""O leitor de página: abre um link num Chrome escondido e devolve o que a página mostra, também a que só se monta com JavaScript. É o Chrome que já vem na
imagem do Intel/AMD (o do Chrome virtual), mas outro processo: um perfil vazio, que se apaga no fim, sem os logins de ninguém e sem mexer na tela.

A página é de fora e pode ser má. O que ela não consegue:
- chegar à rede da casa ou a outra porta: a única saída é o Gate (page_gate.py);
- ler os dados: o processo roda com um usuário só dele, sem as variáveis do app e, no Home Assistant, num perfil do AppArmor que não vê /data, /share nem /ssl;
- ficar: uma página por vez, com hora para acabar, limite de memória e de disco, e no fim morrem todos os processos do usuário e some a pasta;
- enganar quem lê: o que ela diz é medido de um mundo à parte (createIsolatedWorld), que os scripts dela não alcançam.
Download, janela nova, câmera e o DevTools para outro site ficam fechados. Uma verificação de robô não se contorna: quem confere é o page_reading.py."""
import contextlib
import glob
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.parse

from integrations.devtools import DevTools
from integrations.page_gate import PORTS, Gate
from services import number_options
from shared import internet

# O programa em si, e não o /usr/bin/google-chrome: aquele é um script, e o perfil do AppArmor não deixa rodar um terminal
PROGRAM = "/opt/google/chrome/chrome"
USER = "reader"  # criado no Dockerfile.amd64; o do Chrome virtual (neko) lê a pasta com o login do Google
PREFIX = "reader-"  # a pasta de passagem, também no apparmor.txt
MAX_ADDRESS = 2000
MAX_HTML = 2_000_000
MAX_TEXT = 200_000
LAST_CALL = 6  # segundos guardados para trazer o que já apareceu
BUSY_WAIT = 20
QUIET, SETTLED = 0.7, 4  # a página parou de mudar: sem pedido em andamento, ou com um que não acaba
MAX_MEMORY = 3000  # MB somados dos processos do Chrome: cada um conta de novo o que divide com os outros
MAX_DISK = 300  # MB na pasta de passagem
LEFTOVER = 600
WORLD = "reader"
FLAGS = ("--headless=new", "--no-sandbox",  # o contêiner não deixa o Chrome montar a caixa dele; quem fecha é o usuário à parte e o AppArmor
         "--js-flags=--jitless",  # o JavaScript mais devagar, sem o compilador de onde vêm quase todas as falhas graves
         "--disable-gpu", "--disable-dev-shm-usage", "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--disable-component-update",
         "--disable-background-networking", "--disable-sync", "--disable-default-apps", "--disable-breakpad", "--disable-crash-reporter", "--disable-domain-reliability",
         "--no-pings", "--mute-audio", "--password-store=basic", "--deny-permission-prompts", "--block-new-web-contents", "--renderer-process-limit=4", "--lang=pt-BR",
         "--window-size=1280,2400", "--disable-features=Translate,OptimizationHints,MediaRouter,HttpsFirstBalancedModeAutoEnable", "--disable-quic", "--proxy-bypass-list=<-loopback>",
         # o WebRTC e os nomes também não saem por fora do Gate
         "--force-webrtc-ip-handling-policy=disable_non_proxied_udp", "--webrtc-ip-handling-policy=disable_non_proxied_udp",
         "--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1", "--remote-debugging-port=0", "--remote-debugging-address=127.0.0.1")
STATE = """(() => { const n = performance.getEntriesByType('navigation')[0] || {}, d = document, b = d.body;
  return { ready: d.readyState, size: d.getElementsByTagName('*').length + (b ? b.textContent.length : 0), status: n.responseStatus || 0, url: location.href }; })()"""
CONTENT = f"""(() => {{ const d = document, r = d.documentElement, b = d.body;
  return {{ title: String(d.title).slice(0, 300), text: String(b ? b.innerText : '').slice(0, {MAX_TEXT}), html: String(r ? r.outerHTML : '').slice(0, {MAX_HTML}) }}; }})()"""
LINK = "Esse link não é de uma página da internet."
NOT_FOUND = "Não achei essa página. Confira o link."
NOT_OPEN = "Essa página não abriu. Confira o link e tente de novo."
IS_FILE = "Esse link é de um arquivo, não de uma página."
FAILED = "Não consegui ler essa página agora. Tente de novo."
SLOW = "Essa página demorou demais para abrir. Tente de novo."
TOO_BIG = "Essa página é grande demais para o leitor."
BUSY = "O leitor está ocupado com outra página. Tente de novo."


class Refused(ValueError):
    """O que a tela diz quando a leitura não dá. reason: o motivo da rota da Central (contract-central.md)."""

    def __init__(self, text, reason="nao_abriu"):
        super().__init__(text)
        self.reason = reason


def check_form(url):
    """(o endereço, as partes dele, a porta), se ele está escrito como o de uma página. Não pergunta nada a ninguém, nem ao DNS."""
    address = str(url or "").strip()
    try:
        part = urllib.parse.urlsplit(address)
        port = part.port
    except ValueError:
        raise Refused(LINK, "link") from None
    if part.scheme.lower() not in ("http", "https") or not part.hostname or "@" in part.netloc or len(address) > MAX_ADDRESS or re.search(r"[\s\\\x00-\x1f]", address):
        raise Refused(LINK, "link")
    if port not in (None, *PORTS) and not internet.LOCAL_TEST_NETWORK:
        raise Refused(LINK, "link")
    return address, part, port


def patience():
    """Os segundos para a página inteira: a casa escolhe."""
    return number_options.chosen("leitor_espera")


def check_address(url):
    """O endereço, se é de uma página da internet: http ou https, na porta de sempre, sem usuário e senha, e nada da rede da casa."""
    address, part, port = check_form(url)
    if internet.LOCAL_TEST_NETWORK:
        return address
    try:
        internet.checked_ips(part.hostname, port or 443)
    except (internet.BlockedAddress, ValueError):
        raise Refused(NOT_FOUND, "link") from None
    return address


def _processes(root="/proc"):
    """[(o número, o grupo, a memória em MB)] do que está rodando (vazio fora do Linux)."""
    found = []
    for path in glob.glob(f"{root}/[0-9]*/stat"):
        with contextlib.suppress(OSError, ValueError, IndexError), open(path, encoding="utf-8", errors="replace") as f:
            fields = f.read().rsplit(")", 1)[1].split()
            found.append((int(os.path.basename(os.path.dirname(path))), int(fields[2]), int(fields[21]) * 4096 // 1_000_000))
    return found


def _folder_size(folder):
    """Quantos MB há na pasta, sem seguir atalho."""
    total = 0
    for base, _, names in os.walk(folder):
        for name in names:
            with contextlib.suppress(OSError):
                total += os.lstat(os.path.join(base, name)).st_size
    return total // 1_000_000


class PageReader:
    def __init__(self, log, program=PROGRAM, user=USER):
        self.log, self.program, self.user = log, program, user

    def available(self):
        return os.path.exists(self.program)

    # ---- o processo
    def _account(self):
        """(uid, gid) do usuário do leitor; None fora do contêiner. Sem o usuário, não abre: como root, nunca."""
        if not hasattr(os, "geteuid") or os.geteuid() != 0:
            return None
        import pwd  # só existe no Linux
        try:
            found = pwd.getpwnam(self.user)
        except KeyError:
            raise OSError("falta o usuário do leitor na imagem") from None
        return found.pw_uid, found.pw_gid

    def _new_profile(self):
        """A pasta vazia desta página. A que ficou de uma vez em que o app caiu no meio sai aqui."""
        for old in glob.glob(os.path.join(tempfile.gettempdir(), PREFIX + "*")):
            with contextlib.suppress(OSError):
                if time.time() - os.lstat(old).st_mtime > LEFTOVER:
                    shutil.rmtree(old, ignore_errors=True)
        return tempfile.mkdtemp(prefix=PREFIX)

    def _start(self, profile, gate, account):
        args = [self.program, *FLAGS, f"--user-data-dir={profile}", f"--proxy-server=http://127.0.0.1:{gate.server_address[1]}", "about:blank"]
        env = {k: v for k, v in os.environ.items() if k in ("PATH", "LANG", "TZ", "SYSTEMROOT")} | dict.fromkeys(("HOME", "TMPDIR", "TEMP", "TMP", "XDG_RUNTIME_DIR"), profile)
        extra = {}
        if account:
            shutil.chown(profile, *account)
            extra = {"user": account[0], "group": account[1], "extra_groups": []}
        return subprocess.Popen(args, env=env, cwd=profile, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=sys.platform != "win32", **extra)

    @staticmethod
    def _door(profile, process, until):
        """(a porta, o caminho) do DevTools, que o Chrome escreve ao abrir."""
        path = os.path.join(profile, "DevToolsActivePort")
        while time.monotonic() < until and process.poll() is None:
            with contextlib.suppress(OSError, ValueError), open(path, encoding="ascii") as f:
                port, where = f.read().split()
                return int(port), where
            time.sleep(0.05)
        raise OSError("o Chrome não abriu")

    def _too_heavy(self, process, profile):
        memory = sum(size for _, group, size in _processes() if group == process.pid)
        return memory > MAX_MEMORY or _folder_size(profile) > MAX_DISK

    @staticmethod
    def _belong_to(user):
        found = []
        for pid, _, _ in _processes():
            with contextlib.suppress(OSError):
                if os.stat(f"/proc/{pid}").st_uid == user:
                    found.append(pid)
        return found

    def _stop(self, process, account):
        """O Chrome, os processos dele e o que tenha saído do grupo: tudo o que roda com o usuário do leitor."""
        with contextlib.suppress(OSError):
            if hasattr(os, "killpg"):
                os.killpg(process.pid, 9)
            else:  # no Windows, só para quem mexe no código: a página presa num laço continuaria rodando sem o principal
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True, check=False)
        for _ in range(5 if account else 0):  # o que se multiplica nasce entre a lista e o fim dela
            left = self._belong_to(account[0])
            for pid in left:
                with contextlib.suppress(OSError):
                    os.kill(pid, 9)
            if not left:
                break
        try:
            process.wait(5 if hasattr(os, "killpg") else 40)  # o Windows demora a soltar um Chrome que morreu
        except subprocess.TimeoutExpired:
            self.log("Leitor de página: o Chrome não fechou")

    def _erase(self, profile):
        for _ in range(20):  # o que acabou de morrer ainda segura um arquivo por um instante
            shutil.rmtree(profile, ignore_errors=True)
            if not os.path.exists(profile):
                return
            time.sleep(0.1)
        self.log("Leitor de página: a pasta de passagem não saiu inteira; sai numa próxima leitura")

    # ---- a página
    @staticmethod
    def _open_tab(tools):
        """A aba num contexto só dela (nada vai para o disco), com o download fechado antes de abrir qualquer endereço."""
        context = tools.call("Target.createBrowserContext", {"disposeOnDetach": True})["browserContextId"]
        tools.call("Browser.setDownloadBehavior", {"behavior": "deny", "browserContextId": context})
        target = tools.call("Target.createTarget", {"url": "about:blank", "browserContextId": context})["targetId"]
        tab = tools.call("Target.attachToTarget", {"targetId": target, "flatten": True})["sessionId"]
        tools.call("Page.enable", tab=tab)
        tools.call("Page.setLifecycleEventsEnabled", {"enabled": True}, tab)
        return tab

    @staticmethod
    def _run(tools, tab, frame, expression):
        world = tools.call("Page.createIsolatedWorld", {"frameId": frame, "worldName": WORLD}, tab)["executionContextId"]
        got = tools.call("Runtime.evaluate", {"expression": expression, "contextId": world, "returnByValue": True, "timeout": 5000}, tab)
        value = (got.get("result") or {}).get("value")
        return value if isinstance(value, dict) else {}

    def _wait(self, tools, tab, frame, until, heavy):
        """Espera a página abrir e parar de crescer; no fim do tempo, vale o que já apareceu."""
        size, since, weighed, state = -1, time.monotonic(), 0, {}
        while (now := time.monotonic()) < until - LAST_CALL:
            with contextlib.suppress(ValueError):  # a página trocou de endereço no meio da pergunta
                state = self._run(tools, tab, frame, STATE)
            if state.get("size") != size or state.get("ready") != "complete":
                size, since = state.get("size"), now
            elif now - since >= (QUIET if frame in tools.idle else SETTLED):
                break
            if now - weighed > 1:
                weighed = now
                if heavy():
                    raise Refused(TOO_BIG)
            time.sleep(0.2)
        return state

    def _visit(self, tools, address, until, heavy):
        tab = self._open_tab(tools)
        went = tools.call("Page.navigate", {"url": address}, tab)
        if went.get("isDownload") or went.get("errorText") == "net::ERR_ABORTED":
            raise Refused(IS_FILE, "arquivo")
        if went.get("errorText"):
            raise Refused(NOT_OPEN)
        state = self._wait(tools, tab, went["frameId"], until, heavy)
        page = self._run(tools, tab, went["frameId"], CONTENT)
        final, status = str(state.get("url") or ""), state.get("status")
        if not final.startswith(("http://", "https://")) or not page.get("html"):
            raise Refused(NOT_OPEN)
        return {"url": check_address(final), "status": status if isinstance(status, int) else 0, **{k: str(page.get(k) or "") for k in ("title", "text", "html")}}

    def read(self, url):
        """{url, title, text, html, status} do que a página mostra depois de pronta. Uma por vez: quem chama (page_reading.py) espera a de antes."""
        address = check_address(url)
        if not self.available():
            raise Refused("O Chrome do leitor só existe em computadores Intel/AMD.", "sem_leitor")
        profile = process = gate = tools = account = None
        try:
            until = time.monotonic() + patience()
            account = self._account()
            profile, gate = self._new_profile(), Gate()
            process = self._start(profile, gate, account)
            tools = DevTools(*self._door(profile, process, until), until)
            return self._visit(tools, address, until, lambda: self._too_heavy(process, profile))
        except Refused:
            raise
        except TimeoutError:
            raise Refused(SLOW) from None
        except (OSError, ValueError, KeyError, subprocess.SubprocessError) as e:
            self.log("Leitor de página:", type(e).__name__, e)
            raise Refused(FAILED) from e
        finally:
            if tools:
                tools.close()
            if process:
                self._stop(process, account)
            if gate:
                gate.close()
            if profile:
                self._erase(profile)
