"""O ajudante do CorrerIA: recebe os pedidos de programação e roda o Claude Code, o Antigravity ou o Codex deste computador, com a conta
que já está neles. Só trabalha nas pastas escolhidas aqui. Enviar ao GitHub, apagar e publicar esperam o Sim no CorrerIA.

Dois cliques: escolhe as pastas e fica ligado. --pastas troca as pastas; --desligar tira o ajudante deste computador."""
import hashlib
import hmac
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import contextlib

from integrations.coding_permissions import needs_the_yes, understands  # o arquivo que a pessoa baixa traz esta parte escrita aqui (coding_queue.py)

VERSION = "3"
ADDRESS = ""  # o CorrerIA escreve estes dois ao baixar; o código vale uma vez, por 15 minutos
CODE = ""
HOME = os.path.join(os.path.expanduser("~"), ".correria-ajudante")
WIN = os.name == "nt"
NO_DIALOG = {"creationflags": 0x08000000} if WIN else {"start_new_session": True}
STOPPED, WORKING = 25, 2          # quanto o CorrerIA segura a resposta, em segundos
LIMITS_EVERY, YES_WAIT, MAX_TIME = 600, 2 * 3600, 3 * 3600
MAX_DIFF, MAX_TEXT = 200_000, 8000
NAMES = {"claude": "Claude Code", "agy": "Antigravity", "codex": "Codex"}
ENTER = {"claude": "claude auth login", "agy": "agy", "codex": "codex login"}
NOTICE = ("A pessoa está longe do computador e fala com você pelo CorrerIA. Responda em português, curto. Trabalhe só nesta pasta. "
         "Não faça pergunta no meio: se faltar algo, termine dizendo o que falta. Quando terminar uma mudança e os testes passarem, faça o commit, "
         "sem enviar: o CorrerIA pergunta à pessoa se pode enviar ao GitHub.")
# no Claude Code, tudo que muda algo passa pelo needs_the_yes, mesmo o que as configurações da pessoa já liberam: a regra «ask» vence a
# «allow». O modo acceptEdits não serve: nele o rm e o Remove-Item dentro do projeto saem sem perguntar
ASK_PROMPT = json.dumps({"permissions": {"ask": ["Bash", "PowerShell", "Monitor", "Edit", "Write", "NotebookEdit", "mcp__*"]}})
SEND_IT = "A pessoa disse Sim. Envie para o GitHub agora, do jeito deste projeto, e diga em uma linha o que deu."
OUT_OF_ENV = re.compile(r"CLAUDECODE|CLAUDE_CODE_\w+|CLAUDE_AGENT_\w+|ANTHROPIC_(API_KEY|AUTH_TOKEN)|OPENAI_API_KEY|CODEX_API_KEY|GEMINI_API_KEY|GOOGLE_API_KEY")
SECRET = re.compile(r"\b(sk-[\w-]{12,}|gh[pousr]_\w{16,}|github_pat_\w{16,}|AI[z]a[\w-]{20,}|xox[abp]-[\w-]{10,}|eyJ[\w-]{16,}\.[\w.-]{10,})|((?:password|senha|token|secret|api_?key)[\"']?\s*[=:]\s*[\"']?)[^\s\"']{6,}", re.I)

def cleaned(t, n=MAX_TEXT):
    """O texto sem o que parece chave ou senha, e sem passar do tamanho."""
    t = SECRET.sub(lambda m: (m.group(2) or "") + "••••", str(t or "")).replace("\0", "")
    return t if len(t) <= n else t[:n - 1] + "…"


def simple(t):
    """O texto do programa no jeito da Conversa: *negrito*, sem crase, sem título e sem link para arquivo do computador."""
    t = re.sub(r"\[([^\]\n]+)\]\((https?://[^)\s]+)\)", r"\1 (\2)", str(t or ""))
    t = re.sub(r"\[([^\]\n]+)\]\([^)\n]*\)", r"\1", t)
    t = re.sub(r"(?m)^```.*\n?|`", "", t)
    return re.sub(r"(?m)^#{1,6}\s+(.+)$", r"*\1*", re.sub(r"\*\*([^*\n]+)\*\*", r"*\1*", t)).strip()


# ---------- o git do projeto
def git(folder, *args, input_data=None, environment=None, timeout=60):
    try:
        r = subprocess.run(["git", "-C", folder, *args], input=input_data, capture_output=True, timeout=timeout, env=environment, **NO_DIALOG)
    except (OSError, subprocess.SubprocessError) as e:
        return 1, str(type(e).__name__)
    return r.returncode, (r.stdout if r.returncode == 0 else r.stdout + r.stderr).decode("utf-8", "replace").strip()


def repositories(folder):
    """Os repositórios desta pasta: ela mesma, ou os que estão um nível abaixo."""
    if os.path.exists(os.path.join(folder, ".git")):
        return [folder]
    try:
        return [d.path for d in sorted(os.scandir(folder), key=lambda d: d.name.lower()) if d.is_dir() and os.path.exists(os.path.join(d.path, ".git"))][:40]
    except OSError:
        return []


BLANK = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"  # a árvore vazia do git


def photo(folder):
    """Como cada repositório está agora: o commit, o que já estava mudado (sem mexer em nada) e os arquivos novos."""
    out = {}
    for r in repositories(folder):
        c, h = git(r, "rev-parse", "--verify", "-q", "HEAD")
        h = h if c == 0 else BLANK
        c, s = git(r, "stash", "create") if h != BLANK else (1, "")
        out[r] = {"head": h, "base": s if c == 0 and s else h, "novos": set(git(r, "ls-files", "--others", "--exclude-standard")[1].splitlines())}
    return out


def changed(folder, before):
    """(os arquivos que mudaram desde a foto: [{nome, mais, menos}], o texto da diferença)."""
    file_list, text = [], []
    for r, a in before.items():
        pre = "" if r == folder else os.path.basename(r) + "/"
        for row in git(r, "diff", "--numstat", a["base"])[1].splitlines():
            m = re.fullmatch(r"(\d+|-)\t(\d+|-)\t(.+)", row)
            if m:
                file_list.append({"nome": pre + m.group(3), "mais": int(m.group(1)) if m.group(1) != "-" else 0, "menos": int(m.group(2)) if m.group(2) != "-" else 0})
        d = git(r, "diff", "--no-color", a["base"])[1]
        if d:
            text.append(d)
        for n in sorted(set(git(r, "ls-files", "--others", "--exclude-standard")[1].splitlines()) - a["novos"])[:200]:
            try:
                with open(os.path.join(r, n), encoding="utf-8") as f:
                    rows = f.read(40_000).splitlines()
            except (OSError, UnicodeError):
                rows = []
            file_list.append({"nome": pre + n, "mais": len(rows), "menos": 0})
            text.append(f"diff --git a/{pre}{n} b/{pre}{n}\nnew file\n" + "\n".join("+" + x for x in rows))
    return file_list[:300], cleaned("\n".join(text), MAX_DIFF)


def to_be_sent(before):
    """[(o repositório, quantos commits)] que este pedido fez e que ainda não foram para a internet."""
    out = []
    for r, a in before.items():
        c, h = git(r, "rev-parse", "--verify", "-q", "HEAD")
        if c or h == a["head"]:
            continue
        c, n = git(r, "rev-list", "--count", "@{u}..HEAD")
        if c == 0 and n.isdigit() and int(n):
            out.append((r, int(n)))
    return out


def send_branch(r):
    """Para onde vai o envio: o ramo que o projeto usa para publicar (um fluxo do GitHub que escuta o «pronto») ou o ramo de sempre."""
    folder = os.path.join(r, ".github", "workflows")
    for n in os.listdir(folder) if os.path.isdir(folder) else []:
        try:
            with open(os.path.join(folder, n), encoding="utf-8") as f:
                if re.search(r"branches:\s*(?:\[[^\]]*|\n\s*-\s*)[\"']?pronto\b", f.read(50_000)):
                    return ["origin", "HEAD:pronto"]
        except (OSError, UnicodeError):
            continue
    return []


# ---------- os programas
def _system_path():
    """As pastas de programas que o sistema conhece agora: quem foi instalado com o ajudante já aberto não está no PATH que ele herdou."""
    if WIN:
        import winreg
        found = []
        for root, key in ((winreg.HKEY_CURRENT_USER, "Environment"), (winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment")):
            with contextlib.suppress(OSError), winreg.OpenKey(root, key) as k:
                found.append(os.path.expandvars(winreg.QueryValueEx(k, "Path")[0]))
        return os.pathsep.join(found)
    m = re.search(r"@@(.+)@@", _exit_path([os.environ.get("SHELL") or "/bin/sh", "-ilc", 'printf "\\n@@%s@@\\n" "$PATH"'], 10)[1])
    return m.group(1) if m else ""


def find(p):
    """O caminho do programa neste computador, ou "". A ~/.local/bin é a pasta dos programas da própria pessoa, que nem todo sistema põe no PATH."""
    c = shutil.which(p) or shutil.which(p, path=os.pathsep.join(x for x in (_system_path(), os.path.join(os.path.expanduser("~"), ".local", "bin")) if x)) or ""
    return c if os.path.isfile(c) else ""


def environment(lock=False):
    """O ambiente do programa: sem as chaves de API (a conta é a do plano). trava: o git push e o gh não saem (Antigravity e Codex, que
    não perguntam no meio)."""
    env = {k: v for k, v in os.environ.items() if not OUT_OF_ENV.fullmatch(k)}
    if lock:
        swap = ["https://", "http://", "ssh://", "git@", "git://"]
        env.update({"GIT_CONFIG_COUNT": str(len(swap)), "GH_TOKEN": "bloqueado", "GITHUB_TOKEN": "bloqueado", "GIT_TERMINAL_PROMPT": "0"})
        for i, t in enumerate(swap):
            env[f"GIT_CONFIG_KEY_{i}"], env[f"GIT_CONFIG_VALUE_{i}"] = "url.espera-o-sim://.pushInsteadOf", t
    return env


def _exit_path(cmd, timeout=45, input_data=None, folder=None):
    try:
        r = subprocess.run(cmd, input=input_data, stdin=None if input_data is not None else subprocess.DEVNULL, capture_output=True, timeout=timeout, cwd=folder or HOME_OR_TMP(), env=environment(), **NO_DIALOG)
        return r.returncode, r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")
    except (OSError, subprocess.SubprocessError):
        return 1, "", ""


def HOME_OR_TMP():
    return HOME if os.path.isdir(HOME) else os.path.expanduser("~")


def _json(t):
    try:
        v = json.loads(t)
    except ValueError:
        return {}
    return v if isinstance(v, dict) else {}


def _time(v):
    """O segundo de uma hora em ISO, em segundos ou em milésimos; 0 quando não há (o Antigravity manda 1970)."""
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        n = v / 1000 if v > 1e11 else v
    else:
        try:
            import datetime
            n = datetime.datetime.fromisoformat(str(v).replace("Z", "+00:00")).timestamp()
        except ValueError:
            return 0
    return int(n) if n > 1e9 else 0


def _dialog(name, back):
    """5h ou semana, pelo nome do limite ou, sem nome, por quando ele volta; "" no que é de um modelo só."""
    n = str(name or "").lower()
    if re.search(r"opus|sonnet|haiku|overage|spend", n):
        return ""
    if re.search(r"five|5\s*h|session|sess", n):
        return "5h"
    if re.search(r"seven|7\s*d|week|seman", n):
        return "semana"
    return ("5h" if back - time.time() <= 5 * 3600 + 60 else "semana") if back else ""


def _limit(used, back):
    return {"resta": max(0, min(100, round(100 - used))), "volta": back}


def claude_limits(m):
    """A cota do plano na resposta do Claude Code ao get_usage. Vazia: a conta não tem cota. None: ele não respondeu, ou de um jeito que o ajudante não conhece."""
    said = (m or {}).get("response") or {}
    said = said.get("response") if said.get("subtype") == "success" else None
    if not isinstance(said, dict) or "rate_limits" not in said:
        return None
    windows = said["rate_limits"]
    if said.get("rate_limits_available") is False or windows is None:
        return {}
    return _windows(windows, "resets_at") or None


def _windows(v, when):
    """As duas janelas do Claude Code, pelo nome do campo de cada uma."""
    out = {}
    for j, k in (("5h", "five_hour"), ("semana", "seven_day")):
        x = v.get(k) if isinstance(v, dict) else None
        used = x.get("utilization") if isinstance(x, dict) else None
        if isinstance(used, (int, float)) and not isinstance(used, bool):
            out[j] = _limit(used, _time(x.get(when)))
    return out


def event_limit(m):
    """O rate_limit_event que vem no meio de uma conversa do Claude Code. Nele, o usado vai de 0 a 1."""
    i = m.get("rate_limit_info") or {}
    both = i.get("unifiedWindows")
    if isinstance(both, dict):
        return _windows({k: dict(x, utilization=x["utilization"] * 100) for k, x in both.items() if isinstance(x, dict) and isinstance(x.get("utilization"), (int, float))}, "resetsAt")
    u, back = i.get("utilization"), _time(i.get("resetsAt"))
    if not isinstance(u, (int, float)) or isinstance(u, bool):
        u = 100 if i.get("status") == "rejected" else None
    elif u <= 1:
        u *= 100
    j = _dialog(i.get("rateLimitType"), back)
    return {j: _limit(u, back)} if j and u is not None else {}


def agy_limits(text):
    groups = ((_json(text).get("command") or {}).get("data") or {}).get("groups")
    out = {}
    for b in (groups[0].get("buckets") or []) if isinstance(groups, list) and groups else []:
        j, f = _dialog(b.get("window"), 0), b.get("remaining_fraction")
        if j and isinstance(f, (int, float)):
            out[j] = _limit(100 - f * 100, _time(b.get("reset_time")))
    return out or None


def codex_limits(m):
    result = (m or {}).get("result")
    if not isinstance(result, dict) or "rateLimits" not in result:
        return None
    if result["rateLimits"] is None:  # a conta não tem cota
        return {}
    out = {}
    for k in ("primary", "secondary"):
        x = result["rateLimits"].get(k) or {}
        if isinstance(x.get("usedPercent"), (int, float)):
            out["5h" if (x.get("windowDurationMins") or 0) <= 600 else "semana"] = _limit(x["usedPercent"], _time(x.get("resetsAt")))
    return out or None


def _ask(cmd, messages, is_answer, seconds=45):
    """Abre o programa, manda as mensagens, uma por linha, e devolve a que responde; None sem resposta. Ele não fecha sozinho."""
    try:
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=environment(), cwd=HOME_OR_TMP(), **NO_DIALOG)
    except OSError:
        return None
    end = threading.Timer(seconds, lambda: kill(p))
    end.start()
    try:
        for m in messages:
            p.stdin.write((json.dumps(m) + "\n").encode())
        p.stdin.flush()
        for row in p.stdout:
            m = _json(row.decode("utf-8", "replace"))
            if is_answer(m):
                return m
    except OSError:
        pass  # o programa fechou no meio
    finally:
        end.cancel()
        kill(p)
        with contextlib.suppress(OSError):
            p.stdin.close()
        p.stdout.close()
        p.wait(10)
    return None


def _claude_quota(exe):
    """O get_usage é a pergunta que devolve a cota em campos, sem gastar o plano. O skip_behaviors deixa de fora a leitura das conversas do computador, que passa de um minuto."""
    return claude_limits(_ask([exe, "-p", "--input-format", "stream-json", "--output-format", "stream-json", "--verbose", "--strict-mcp-config"],
                                  [{"type": "control_request", "request_id": "cota", "request": {"subtype": "get_usage", "skip_behaviors": True}}],
                                  lambda m: m.get("type") == "control_response" and (m.get("response") or {}).get("request_id") == "cota"))


def _codex_limits(exe):
    return codex_limits(_ask([exe, "app-server"], [{"id": 1, "method": "initialize", "params": {"clientInfo": {"name": "correria", "title": "CorrerIA", "version": VERSION}}}, {"method": "initialized"},
                                                       {"id": 2, "method": "account/rateLimits/read"}], lambda m: m.get("id") == 2))


def look_at(p):
    """O programa neste computador: {tem, versao, logado, limites} e unread, quando ele não disse a cota de um jeito conhecido. Nada disso gasta o plano."""
    exe = find(p)
    if not exe:
        return {"tem": False}
    v = re.search(r"\d+\.\d+[\w.]*", _exit_path([exe, "--version"])[1])
    out, quota = {"tem": True, "versao": v.group() if v else "", "logado": True, "limites": {}}, {}
    if p == "claude":
        out["logado"] = _json(_exit_path([exe, "auth", "status"])[1]).get("loggedIn") is not False
        if out["logado"]:
            quota = _claude_quota(exe)
    elif p == "agy":
        c, o, e = _exit_path([exe, "-p", "/usage", "--output-format", "json"])
        out["logado"] = not re.search(r"authentication required|not (?:logged|signed) in", o + e, re.I)
        if out["logado"]:
            quota = agy_limits(o)
    else:
        out["logado"] = _exit_path([exe, "login", "status"])[0] == 0
        if out["logado"]:
            quota = _codex_limits(exe)
    return dict(out, unread=True) if quota is None else dict(out, limites=quota)


def kill(p):
    """Para o programa e o que ele abriu (só ele)."""
    if p.poll() is not None:
        return
    try:
        if WIN:
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True, timeout=15, **NO_DIALOG)
        else:
            os.killpg(p.pid, 9)
    except (OSError, subprocess.SubprocessError):
        p.kill()


# ---------- os passos, em poucas palavras
def _name(c):
    return re.split(r"[\\/]", str(c or "").rstrip("\\/"))[-1]


def claude_step(n, a):
    target = _name(a.get("file_path") or a.get("notebook_path") or a.get("path"))
    if n in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        return f"Mudou {target}"
    if n in ("Bash", "PowerShell"):
        return "Rodou: " + cleaned(a.get("command"), 160).replace("\n", " ")
    if n == "Read":
        return f"Leu {target}"
    if n in ("Grep", "Glob"):
        return "Procurou " + cleaned(a.get("pattern"), 80)
    if n in ("WebFetch", "WebSearch"):
        return "Pesquisou " + cleaned(a.get("query") or a.get("url"), 100)
    if n in ("Task", "Agent"):
        return "Dividiu o trabalho: " + cleaned(a.get("description"), 80)
    return "" if n in ("TodoWrite", "TaskCreate", "TaskUpdate", "ToolSearch") else f"Usou {n}"


def agy_step(i):
    n, a = str(i.get("name") or ""), i.get("parameters") or {}
    target = _name(next((a[k] for k in ("TargetFile", "Path", "AbsolutePath", "File") if a.get(k)), ""))
    if n == "run_command":
        return "Rodou: " + cleaned(a.get("CommandLine"), 160).replace("\n", " ")
    if re.search(r"write|replace|edit|create_file", n):
        return f"Mudou {target}"
    if n in ("view_file", "read_file"):
        return f"Leu {target}"
    if re.search(r"search|find|grep", n):
        return "Procurou " + cleaned(a.get("Query") or a.get("Pattern") or a.get("query"), 80)
    return "" if re.search(r"task|status|permission|list_dir|finish", n) else f"Usou {n}"


class Run(threading.Thread):
    """Um pedido em andamento. aj.contar(pedido, tipo, **dados) guarda o que o CorrerIA precisa saber."""

    def __init__(self, aj, p, folder, exe):
        super().__init__(daemon=True)
        self.aj, self.p, self.folder, self.exe, self.proc, self.has_stopped, self.yeses, self.errors = aj, p, folder, exe, None, False, {}, ""
        self.lock = threading.Lock()

    def account(self, kind, **d):
        self.aj.count(self.p["id"], kind, **d)

    def step(self, t):
        if t:
            self.account("passo", texto=cleaned(t, 300))

    def run(self):
        before = {}
        try:
            before = photo(self.folder)
            text, error = self.submission() if self.p.get("enviar") and self.p["programa"] != "claude" else getattr(self, self.p["programa"])()
        except Exception as e:  # noqa: BLE001  (um pedido que quebra não derruba o ajudante)
            text, error = "", f"O ajudante falhou: {type(e).__name__}."
        finally:
            if self.proc:
                kill(self.proc)
        file_list, diff = changed(self.folder, before) if before else ([], "")
        env = [] if self.p.get("enviar") or error or self.has_stopped else [{"repo": os.path.basename(r), "n": n} for r, n in to_be_sent(before)]
        self.account("fim", texto=cleaned(simple(text)), erro=cleaned(error, 600), parou=self.has_stopped, mudou=file_list, dif=diff, enviar=env)

    def open_(self, cmd, env, input_data=None):
        """Abre o programa e devolve as linhas dele. O que vai para o erro padrão fica guardado, para o fim."""
        with self.lock:
            if self.has_stopped:
                return
            self.proc = p = subprocess.Popen(cmd, cwd=self.folder, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, **NO_DIALOG)

        def errors():
            for row in p.stderr:
                self.errors = (self.errors + row.decode("utf-8", "replace"))[-4000:]
        t = threading.Thread(target=errors, daemon=True)
        t.start()
        end = threading.Timer(MAX_TIME, self.stop)
        end.daemon = True
        end.start()
        try:
            if input_data is not None:
                p.stdin.write(input_data.encode())
                p.stdin.close()
            for row in p.stdout:
                m = _json(row.decode("utf-8", "replace"))
                if m:
                    yield m
            p.wait(30)
            t.join(5)
        except (OSError, subprocess.SubprocessError):
            pass  # o programa já tinha saído
        finally:
            end.cancel()

    def stop(self):
        with self.lock:
            self.has_stopped = True
            for k in list(self.yeses):
                self.yeses[k].set()
            if self.proc:
                kill(self.proc)

    def _error(self, default_value):
        name = NAMES[self.p["programa"]]
        if re.search(r"authenticat|not logged|login|unauthorized|401", self.errors + default_value, re.I):
            return f"O {name} pediu para entrar na conta. No computador, abra o terminal e rode: {ENTER[self.p['programa']]}"
        last = [x.strip() for x in (default_value or self.errors).strip().splitlines() if x.strip()]
        return f"O {name} parou: {last[-1] if last else 'sem dizer o motivo'}"

    # o Claude Code pergunta aqui antes de cada ação que o modo dele não libera
    def claude(self):
        session = self.aj.session(self.p)
        cmd = [self.exe, "-p", "--output-format", "stream-json", "--input-format", "stream-json", "--verbose", "--permission-mode", "default",
               "--settings", ASK_PROMPT, "--permission-prompt-tool", "stdio", "--append-system-prompt", NOTICE] + (["--resume", session] if session else [])
        send, text, error = threading.Lock(), "", None

        def say(o):
            with send:
                with contextlib.suppress(OSError, ValueError):
                    self.proc.stdin.write((json.dumps(o) + "\n").encode())
                    self.proc.stdin.flush()
        rows = self.open_(cmd, environment())
        first = {"type": "user", "message": {"role": "user", "content": SEND_IT if self.p.get("enviar") else self.p["texto"]}}

        def starts():
            while not self.proc and not self.has_stopped:
                time.sleep(0.02)
            if self.proc:
                say(first)
        threading.Thread(target=starts, daemon=True).start()
        for m in rows:
            t = m.get("type")
            if m.get("session_id"):
                self.aj.store_session(self.p, m["session_id"])
            if t == "control_request" and (m.get("request") or {}).get("subtype") == "can_use_tool":
                threading.Thread(target=lambda m=m: say({"type": "control_response", "response": {"subtype": "success", "request_id": m.get("request_id"), "response": self.can(m["request"])}}), daemon=True).start()
            elif t == "control_request":  # sem resposta, ele esperaria para sempre
                say({"type": "control_response", "response": {"subtype": "error", "request_id": m.get("request_id"), "error": "O ajudante do CorrerIA não sabe responder a isso."}})
            elif t == "rate_limit_event":
                self.aj.limits("claude", event_limit(m))
            elif t == "assistant" and not m.get("parent_tool_use_id"):
                for b in (m.get("message") or {}).get("content") or []:
                    if b.get("type") == "tool_use":
                        self.step(claude_step(b.get("name") or "", b.get("input") or {}))
                    elif b.get("type") == "text" and b.get("text", "").strip():
                        self.account("fala", texto=cleaned(simple(b["text"]), 1200))
            elif t == "result":
                text = str(m.get("result") or "")
                error = self._error(text) if m.get("is_error") or m.get("subtype") != "success" else ""
                with contextlib.suppress(OSError):
                    self.proc.stdin.close()
        return (text if not error else ""), (error if error is not None else "" if self.has_stopped else self._error(""))

    def can(self, r):
        """A resposta a um pedido de permissão do Claude Code. O que o ajudante não entende é recusado."""
        n, a = str(r.get("tool_name") or ""), r.get("input") if isinstance(r.get("input"), dict) else {}
        if n == "AskUserQuestion":
            return {"behavior": "deny", "message": "Ninguém está no computador. Siga pelo que for mais simples ou termine dizendo o que falta decidir."}
        if not understands(n, a):
            self.step(f"Recusou {n or 'uma ação'}: o ajudante não sabe o que ela faz")
            return {"behavior": "deny", "message": "O ajudante do CorrerIA não conhece esta ação e não tem como conferir o que ela faz. Siga sem ela ou termine dizendo o que falta."}
        q = needs_the_yes(n, a, self.folder, bool(self.p.get("enviar")))
        if not q or self.ask(*q):
            return {"behavior": "allow", "updatedInput": a}
        return {"behavior": "deny", "message": "A pessoa disse não. Não tente de outro jeito: siga sem isso ou termine."}

    def ask(self, reason, command):
        with self.lock:
            if self.has_stopped:
                return False
            k = f"{self.p['id']}-{len(self.yeses) + 1}"
            self.yeses[k] = ev = threading.Event()
        self.account("pede", k=k, motivo=reason, comando=cleaned(command, 1500))
        ev.wait(YES_WAIT)
        yes = getattr(ev, "yes", False) and not self.has_stopped
        self.account("respondida", k=k, sim=yes)
        return yes

    def answer(self, k, yes):
        ev = self.yeses.get(k)
        if ev and not ev.is_set():
            ev.yes = yes is True
            ev.set()

    def agy(self):
        session, text, error = self.aj.session(self.p), "", None
        cmd = [self.exe, "-p", self.p["texto"] if session else NOTICE + "\n\nO pedido: " + self.p["texto"], "--output-format", "stream-json", "--add-dir", self.folder] + (["--conversation", session] if session else [])
        for m in self.open_(cmd, environment(True), ""):
            if m.get("conversation_id"):
                self.aj.store_session(self.p, m["conversation_id"])
            s = m.get("step_update") or {}
            if s.get("step_type") == "tool" and s.get("state") in ("DONE", "ERROR"):
                t = agy_step(s.get("tool_info") or {})
                if s["state"] == "DONE":
                    self.step(t)
                elif re.match("Rodou|Mudou", t):  # ler um arquivo que não existe não conta
                    self.step("Não deu: " + t[0].lower() + t[1:])
            r = m.get("result")
            if isinstance(r, dict):
                text = str(r.get("response") or "")
                if r.get("conversation_id"):
                    self.aj.store_session(self.p, r["conversation_id"])
                error = "" if r.get("status") == "SUCCESS" else self._error(str(r.get("error") or ""))
                if not error and not text.strip():
                    neg = [" ".join(map(str, x.values())) if isinstance(x, dict) else str(x) for x in r.get("denied_actions") or []]
                    text = f"O Antigravity parou numa ação que ele não faz sem alguém no computador: {cleaned(neg[-1], 300)}" if neg else "Terminou, sem dizer nada."
        return text, (error if error is not None else "" if self.has_stopped else self._error(""))

    def codex(self):
        session, text, error = self.aj.session(self.p), "", None
        cmd = [self.exe, "exec", "--json", "--sandbox", "workspace-write", "--skip-git-repo-check", "-C", self.folder] + (["resume", session, "-"] if session else ["-"])
        for m in self.open_(cmd, environment(True), self.p["texto"] if session else NOTICE + "\n\nO pedido: " + self.p["texto"]):
            t, i = m.get("type"), m.get("item") or {}
            if m.get("thread_id"):
                self.aj.store_session(self.p, m["thread_id"])
            if t == "item.completed":
                if i.get("type") == "agent_message":
                    text = str(i.get("text") or "")
                    self.account("fala", texto=cleaned(simple(text), 1200))
                elif i.get("type") == "command_execution":
                    self.step("Rodou: " + cleaned(i.get("command"), 160).replace("\n", " "))
                elif i.get("type") == "file_change":
                    for c in (i.get("changes") or [])[:20]:
                        self.step(f"Mudou {_name(c.get('path'))}")
            elif t == "turn.completed":
                error = ""
            elif t in ("turn.failed", "error"):
                error = self._error(str((m.get("error") or {}).get("message") if isinstance(m.get("error"), dict) else m.get("message") or ""))
        return text, (error if error is not None else "" if self.has_stopped else self._error(""))

    def submission(self):
        """O Sim do fim, no Antigravity e no Codex: quem envia é o ajudante."""
        done = []
        for r in repositories(self.folder):
            c, n = git(r, "rev-list", "--count", "@{u}..HEAD")
            if c or not n.isdigit() or not int(n):
                continue
            self.step(f"Enviando {os.path.basename(r)}")
            c, o = git(r, "push", *send_branch(r), timeout=300)
            if c:
                return "", f"O GitHub não aceitou {os.path.basename(r)}: {cleaned(o.splitlines()[-1] if o else '', 300)}"
            done.append(os.path.basename(r))
        return ("Enviado: " + ", ".join(done) + ".") if done else "Não havia nada para enviar.", ""


class Helper:
    def __init__(self, conf, found=look_at, exe=find):
        self.conf, self.look_at, self.exe = conf, found, exe
        self.lock, self.run_list, self.events, self.n, self.adjustment, self.end = threading.RLock(), {}, [], 0, 0, False
        self.programs, self.looked_at, self.looking = {}, 0, False
        self.sessions_file = os.path.join(HOME, "sessoes.json")
        try:
            with open(self.sessions_file, encoding="utf-8") as f:
                self.sessions = json.load(f)
        except (OSError, ValueError):
            self.sessions = {}

    # ---------- os projetos: as pastas escolhidas aqui, e só elas
    def projects(self):
        out = {}
        for root in self.conf["pastas"]:
            if not os.path.isdir(root):
                continue
            for c in [root] + ([r for r in repositories(root)] if not os.path.exists(os.path.join(root, ".git")) else []):
                out[hashlib.sha256(os.path.normcase(os.path.abspath(c)).encode()).hexdigest()[:12]] = c
        return out

    # ---------- o que contar ao CorrerIA
    def count(self, request, kind, **d):
        with self.lock:
            self.n += 1
            self.events.append(dict(d, id=request, n=self.n, t=kind, em=int(time.time())))
            if len(self.events) > 3000:  # sem o CorrerIA por muito tempo: os passos mais velhos saem; o que decide fica
                stays = [e for e in self.events if e["t"] not in ("passo", "fala")]
                self.events = sorted(stays + [e for e in self.events if e["t"] in ("passo", "fala")][-500:], key=lambda e: e["n"])

    def limits(self, program, new_ones):
        with self.lock:
            if program in self.programs and new_ones:
                self.programs[program] = dict(self.programs[program], limites={**self.programs[program].get("limites", {}), **new_ones})

    def session(self, p):
        return self.sessions.get(p.get("conversa") or "", "") if p.get("continua") else ""

    def store_session(self, p, s):
        with self.lock:
            if self.sessions.get(p["conversa"]) == s:
                return
            self.sessions[p["conversa"]] = s
            self.sessions = dict(list(self.sessions.items())[-200:])
            write(self.sessions_file, self.sessions)

    def check_programs(self, now=False):
        """Lê os programas e os limites, sem segurar o resto."""
        if self.looking or not (now or time.time() - self.looked_at > LIMITS_EVERY):
            return

        def read():
            try:
                for p in NAMES:
                    x = self.look_at(p)
                    with self.lock:
                        before = self.programs.get(p) or {}
                        self.programs[p] = dict(x, limites=x.get("limites") or (not x.get("unread") and before.get("limites")) or {}) if x.get("tem") else x
            finally:
                self.looked_at, self.looking = time.time(), False
        self.looking = True
        threading.Thread(target=read, daemon=True).start()

    # ---------- a conversa com o CorrerIA: cada lado assina o que manda
    def ask_for(self, route, body, waits=0):
        n = int(time.time() * 1000) + self.adjustment
        data, key = json.dumps(body, ensure_ascii=False).encode(), bytes.fromhex(self.conf["chave"])
        req = urllib.request.Request(f"{self.conf['endereco']}/ajudante/{route}", data=data, method="POST", headers={
            "Content-Type": "application/json", "User-Agent": f"CorrerIA-ajudante/{VERSION}", "X-Ajudante": f"{self.conf['id']}.{n}.{sign(key, 'pedido', route, n, data)}"})
        try:
            with urllib.request.urlopen(req, timeout=waits + 30) as r:
                resp, sig = r.read(8_000_000), r.headers.get("X-Ajudante") or ""
        except urllib.error.HTTPError as e:
            r = _json(e.read(4000).decode("utf-8", "replace"))
            if e.code == 409 and isinstance(r.get("agora"), int):  # o relógio de um dos dois está errado
                self.adjustment = r["agora"] - int(time.time() * 1000)
            raise
        if not hmac.compare_digest(sig, sign(key, "resposta", route, n, resp)):
            raise ValueError("a resposta não é do CorrerIA")
        return json.loads(resp)

    def back(self):
        """Uma ida ao CorrerIA: leva o que aconteceu e traz o que fazer."""
        with self.lock:
            takes_along, alive_items = list(self.events[:200]), [i for i, c in self.run_list.items() if c.is_alive()]
            waits = 0 if len(self.events) > 200 else WORKING if alive_items or self.looking else STOPPED
            body = {"v": VERSION, "nome": self.conf.get("nome") or platform.node() or "Computador", "espera": waits, "tenho": list(self.run_list), "eventos": takes_along,
                     "programas": dict(self.programs), "projetos": [{"id": i, "nome": os.path.basename(c.rstrip("\\/")) or c} for i, c in self.projects().items()]}
        r = self.ask_for("vez", body, waits)
        ids = {e["n"] for e in takes_along}
        with self.lock:
            self.events = [e for e in self.events if e["n"] not in ids]
            for i in [i for i, c in self.run_list.items() if not c.is_alive() and not any(e["id"] == i for e in self.events)]:
                del self.run_list[i]
                self.looked_at = 0  # um pedido acabou: os limites mudaram
        for p in r.get("fazer") or []:
            self.start(p)
        for x in r.get("dizer") or []:
            c = self.run_list.get(x.get("id"))
            if c:
                c.answer(x.get("k"), x.get("sim"))
        for i in r.get("parar") or []:
            if i in self.run_list:
                threading.Thread(target=self.run_list[i].stop, daemon=True).start()
        if r.get("limites"):
            self.check_programs(True)

    def start(self, p):
        if p.get("id") in self.run_list or p.get("programa") not in NAMES:
            return
        folder, exe = self.projects().get(p.get("projeto")), self.exe(p["programa"])
        c = Run(self, dict(p, texto=str(p.get("texto") or "")[:MAX_TEXT], conversa=str(p.get("conversa") or p["id"])), folder or "", exe)
        with self.lock:
            self.run_list[p["id"]] = c
        if not folder or not exe:
            self.count(p["id"], "fim", texto="", erro="Essa pasta não está mais liberada neste computador." if not folder else f"O {NAMES[p['programa']]} não está instalado neste computador.", parou=False, mudou=[], dif="", enviar=[])
            return
        c.start()

    def loop(self, snooze=time.sleep):
        failures = 0
        while not self.end:
            self.check_programs()
            try:
                self.back()
                if failures:
                    note_down("Voltou a falar com o CorrerIA.")
                failures = 0
            except urllib.error.HTTPError as e:
                if e.code == 401:
                    note_down("O CorrerIA não conhece mais este computador. Baixe o ajudante de novo em Configurações › Programar.")
                    return
                failures += 1
            except Exception as e:  # noqa: BLE001  (sem rede, o CorrerIA reiniciando: tenta de novo)
                failures += 1
                if failures == 1:
                    note_down(f"Sem falar com o CorrerIA ({type(e).__name__}). Tentando de novo.")
            if failures:
                snooze(min(60, 2 ** min(failures, 6)))


def sign(key, *parts):
    return hmac.new(key, b"\n".join(p if isinstance(p, bytes) else str(p).encode() for p in parts), hashlib.sha256).hexdigest()


def write(file, v):
    os.makedirs(os.path.dirname(file), exist_ok=True)
    tmp = file + ".tmp"
    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
        json.dump(v, f, ensure_ascii=False)
    os.replace(tmp, file)


def note_down(t):
    row = f"{time.strftime('%d/%m/%Y %H:%M:%S')} {t}"
    try:
        print(row, flush=True)
    except (OSError, ValueError, AttributeError):  # o pythonw não tem onde escrever
        pass
    with contextlib.suppress(OSError):
        file = os.path.join(HOME, "registro.txt")
        if os.path.exists(file) and os.path.getsize(file) > 500_000:
            os.replace(file, file + ".antes")
        with open(file, "a", encoding="utf-8") as f:
            f.write(row + "\n")


# ---------- a primeira vez, com a pessoa no computador
def enable(address, code):
    """Troca o código (uma vez só) pela chave deste computador."""
    req = urllib.request.Request(f"{address}/ajudante/entrar", data=json.dumps({"codigo": code, "nome": platform.node()}).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "User-Agent": f"CorrerIA-ajudante/{VERSION}"})
    with urllib.request.urlopen(req, timeout=30) as r:
        v = json.loads(r.read(10_000))
    return {"endereco": address, "id": v["id"], "chave": v["chave"], "nome": platform.node(), "pastas": []}


def choose_folders(ask=input):
    """As pastas dos projetos, na janela do sistema ou, sem ela, escritas."""
    folders = []
    while True:
        try:
            import tkinter
            from tkinter import filedialog
            root = tkinter.Tk()
            root.withdraw()
            root.attributes("-topmost", True)
            c = filedialog.askdirectory(title="CorrerIA: a pasta dos seus projetos")
            root.destroy()
        except Exception:  # noqa: BLE001  (sem o tkinter ou sem tela)
            c = ask("A pasta dos seus projetos: ").strip().strip('"')
        if c and os.path.isdir(c):
            folders.append(os.path.abspath(c))
            print("  Liberada:", folders[-1])
        elif not folders:
            print("  Sem uma pasta, o ajudante não tem onde trabalhar.")
            if ask("Tentar de novo? (S/n) ").strip().lower().startswith("n"):
                return []
            continue
        if not ask("Outra pasta? (s/N) ").strip().lower().startswith("s"):
            return folders


def _shortcut():
    return os.path.join(os.environ.get("APPDATA") or "", "Microsoft", "Windows", "Start Menu", "Programs", "Startup", "CorrerIA ajudante.lnk")


def _without_console():
    exe = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    return exe if WIN and os.path.exists(exe) else sys.executable


def open_with_windows(file):
    """Um atalho na pasta Inicializar da pessoa."""
    q = lambda t: "'" + t.replace("'", "''") + "'"
    ps = f"$a=(New-Object -ComObject WScript.Shell).CreateShortcut({q(_shortcut())}); $a.TargetPath={q(_without_console())}; $a.Arguments={q(chr(34) + file + chr(34) + ' --fundo')}; $a.Save()"
    return subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, timeout=60, **NO_DIALOG).returncode == 0


def alone():
    """Um ajudante por computador: o arquivo que só um consegue travar."""
    os.makedirs(HOME, exist_ok=True)
    f = open(os.path.join(HOME, "aberto"), "a+")  # noqa: SIM115  (fica aberto enquanto o ajudante roda)
    try:
        if WIN:
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        f.close()
        return None
    return f


def main(args, ask=input):
    file, here = os.path.join(HOME, "config.json"), os.path.join(HOME, "ajudante.py")
    try:
        with open(file, encoding="utf-8") as f:
            conf = json.load(f)
    except (OSError, ValueError):
        conf = None
    if "--desligar" in args:
        for a in ([_shortcut()] if WIN else []) + [file]:
            if os.path.exists(a):
                os.remove(a)
        print("Pronto. O ajudante não abre mais neste computador. Se ele estiver aberto, para no próximo reinício.")
        return 0
    if "--fundo" in args and conf:
        lock = alone()
        if not lock:
            return 0
        with lock:
            note_down(f"Ajudante {VERSION} ligado.")
            Helper(conf).loop()
        return 0
    print("CorrerIA: o ajudante deste computador\n")
    if CODE and ADDRESS:
        try:
            new_item = enable(ADDRESS, CODE)
        except urllib.error.HTTPError:
            new_item = None
        except (OSError, ValueError, KeyError) as e:
            ask(f"Não achei o CorrerIA em {ADDRESS} ({type(e).__name__}). Confira o endereço e baixe de novo. Enter para sair.")
            return 1
        if not new_item and not conf:
            ask("Este arquivo já foi usado ou passou de 15 minutos. Baixe outro em Configurações › Programar. Enter para sair.")
            return 1
        if new_item:
            conf = dict(new_item, pastas=(conf or {}).get("pastas") or [])
    if not conf:
        ask("Baixe o ajudante pelo CorrerIA, em Configurações › Programar. Enter para sair.")
        return 1
    if "--pastas" in args or not conf["pastas"]:
        conf["pastas"] = choose_folders(ask) or conf["pastas"]
        if not conf["pastas"]:
            return 1
    write(file, conf)
    with open(os.path.abspath(__file__), encoding="utf-8") as f:
        me = re.sub(r'(?m)^(ADDRESS|CODE) = ".*?"', r'\1 = ""', f.read())
    with open(here, "w", encoding="utf-8") as f:
        f.write(me)
    if WIN and not ask("Abrir junto com o Windows? (S/n) ").strip().lower().startswith("n"):
        print("  Certo." if open_with_windows(here) else "  Não consegui criar o atalho. Abra este arquivo quando quiser usar.")
    subprocess.Popen([_without_console(), here, "--fundo"], cwd=HOME, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True,
                     **({"creationflags": 0x00000008} if WIN else {"start_new_session": True}))
    ask("\nPronto: o computador aparece no CorrerIA em alguns segundos. Pode fechar esta janela (Enter).")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
