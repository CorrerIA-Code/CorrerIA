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

VERSAO = "2"
ENDERECO = ""  # o CorrerIA escreve estes dois ao baixar; o código vale uma vez, por 15 minutos
CODIGO = ""
CASA = os.path.join(os.path.expanduser("~"), ".correria-ajudante")
WIN = os.name == "nt"
SEM_JANELA = {"creationflags": 0x08000000} if WIN else {"start_new_session": True}
PARADO, TRABALHANDO = 25, 2          # quanto o CorrerIA segura a resposta, em segundos
LIMITES_CADA, ESPERA_SIM, MAX_TEMPO = 600, 2 * 3600, 3 * 3600
MAX_DIFF, MAX_TEXTO = 200_000, 8000
NOMES = {"claude": "Claude Code", "agy": "Antigravity", "codex": "Codex"}
ENTRAR = {"claude": "claude auth login", "agy": "agy", "codex": "codex login"}
AVISO = ("A pessoa está longe do computador e fala com você pelo CorrerIA. Responda em português, curto. Trabalhe só nesta pasta. "
         "Não faça pergunta no meio: se faltar algo, termine dizendo o que falta. Quando terminar uma mudança e os testes passarem, faça o commit, "
         "sem enviar: o CorrerIA pergunta à pessoa se pode enviar ao GitHub.")
# no Claude Code, tudo que muda algo passa pelo precisa_do_sim, mesmo o que as configurações da pessoa já liberam: a regra «ask» vence a
# «allow». O modo acceptEdits não serve: nele o rm e o Remove-Item dentro do projeto saem sem perguntar
PERGUNTE = json.dumps({"permissions": {"ask": ["Bash", "PowerShell", "Edit", "Write", "NotebookEdit", "mcp__*"]}})
ENVIE = "A pessoa disse Sim. Envie para o GitHub agora, do jeito deste projeto, e diga em uma linha o que deu."
FORA_DO_AMBIENTE = re.compile(r"CLAUDECODE|CLAUDE_CODE_\w+|CLAUDE_AGENT_\w+|ANTHROPIC_(API_KEY|AUTH_TOKEN)|OPENAI_API_KEY|CODEX_API_KEY|GEMINI_API_KEY|GOOGLE_API_KEY")
SEGREDO = re.compile(r"\b(sk-[\w-]{12,}|gh[pousr]_\w{16,}|github_pat_\w{16,}|AI[z]a[\w-]{20,}|xox[abp]-[\w-]{10,}|eyJ[\w-]{16,}\.[\w.-]{10,})|((?:password|senha|token|secret|api_?key)[\"']?\s*[=:]\s*[\"']?)[^\s\"']{6,}", re.I)

# ---------- o que espera o Sim
_CMD = r"(?:^|[\s;&|(\"'`/\\])"
ENVIA = re.compile(_CMD + r"git(?:\.exe)?(?:\s+-[cC]\s+(?:\"[^\"]*\"|'[^']*'|\S+)|\s+--?[\w-]+(?:=\S+)?)*\s+push\b|" + _CMD + r"gh(?:\.exe)?\s+(?!auth\s+status|search\b|[\w-]+\s+(?:list|view|status|diff|checks|watch|download)\b|api\b(?!.*\s(?:-X|--method|-f|-F|--field|--raw-field|--input)\b))|"
                   r"\b(?:nuvem|pronto|publica\w*|deploy\w*|release)\.(?:py|sh|ps1|m?js)\b", re.I)
APAGA = re.compile(_CMD + r"(?:rm|rmdir|del|erase|rd|ri|unlink|shred|Remove-Item|Clear-Content)(?=\s)|\s-delete\b|\.(?:unlink|rmtree|remove|rmdir|rmSync|unlinkSync|rmdirSync|rm)\(|"
                   r"\bgit\b[^|;&\n]*\b(?:reset\s+--hard|clean\b|branch\s+(?:-D|--delete)|filter-(?:branch|repo)|stash\s+(?:drop|clear)|checkout\s+(?:--|\.)|restore\b)", re.I)
PUBLICA = re.compile(r"\b(?:npm|pnpm|yarn|bun|cargo|poetry|twine|gem|nuget|vsce|docker|podman)\b[^|;&\n]*\b(?:publish|push|upload|deploy)\b|"
                     + _CMD + r"(?:vercel|netlify|firebase|wrangler|fly|flyctl|heroku|az|aws|gcloud|kubectl|terraform|helm|ssh|scp|sftp|rsync|ftp)\s|"
                     r"\b(?:curl|wget|Invoke-WebRequest|iwr|Invoke-RestMethod|irm)\b[^|;&\n]*\s(?:-X|--request|-d|--data[\w-]*|--json|-F|--form|-T|--upload-file|--post-\w+|-Method|-Body|-InFile)\b", re.I)
SISTEMA = re.compile(_CMD + r"(?:shutdown|taskkill|Stop-Process|Stop-Computer|Restart-Computer|schtasks|diskpart|format|sudo|runas|Set-ExecutionPolicy|Set-ItemProperty|New-Service|sc)\s|\breg\s+(?:add|delete)|"
                     r"\s-enc\w*\s|\b(?:iex|Invoke-Expression)\b|base64\s+(?:-d|--decode)|\|\s*(?:sh|bash|zsh|pwsh|powershell|python3?|node)\b", re.I)
SENSIVEL = re.compile(r"[\\/](?:\.ssh|\.aws|\.gnupg|\.git[\\/]hooks|\.claude[\\/]settings[^\\/]*|\.correria-ajudante|\.git-credentials|\.netrc)(?:[\\/]|$)|[\\/]\.credentials|[\\/]\.env(?:\.\w+)?$", re.I)


# os mesmos arquivos no meio de um comando (o .env.exemplo pode), e o que vai para fora por ele
SENSIVEL_CMD = re.compile(r"(?:^|[\s\"'`=(<>@:,\\/])(?:\.env(?!\.(?:ex|sample|template))(?:\.\w+)?(?![\w-])|\.(?:ssh|aws|gnupg|netrc|git-credentials|correria-ajudante|credentials)(?![\w-])|id_(?:rsa|dsa|ecdsa|ed25519)\b)", re.I)
PARA_FORA = re.compile(_CMD + r"(?:curl|wget|Invoke-WebRequest|iwr|Invoke-RestMethod|irm)(?:\.exe)?\s([^|;&\n]*)", re.I)
DAQUI = re.compile(r"[\"']?https?://(?:localhost|127\.0\.0\.1|\[::1\])(?::\d+)?(?:/[^\s$`]*)?")


def para_fora(c):
    """Este comando fala com um endereço que não é o deste computador?"""
    return any("$" in m.group(1) or "`" in m.group(1) or any("." in x or "://" in x for x in m.group(1).split() if not x.startswith("-") and not DAQUI.fullmatch(x)) or not DAQUI.search(m.group(1))
               for m in PARA_FORA.finditer(c))


def dentro(caminho, pasta):
    """Este arquivo fica na pasta do projeto?"""
    c, p = (os.path.normcase(os.path.realpath(x)) for x in (os.path.join(pasta, caminho), pasta))
    return c == p or c.startswith(p.rstrip(os.sep) + os.sep)


def precisa_do_sim(ferramenta, args, pasta, enviar=False):
    """O que perguntar antes desta ação do Claude Code: (o motivo, o que vai rodar); None quando pode fazer. enviar: a pessoa já disse
    que este pedido pode ir para o GitHub."""
    if ferramenta in ("Bash", "PowerShell"):
        c = str(args.get("command") or "")
        for rx, motivo in ((APAGA, "apagar"), (PUBLICA, "publicar"), (SISTEMA, "mexer no computador"), (ENVIA, "enviar para o GitHub"),
                           (SENSIVEL_CMD, "ler um arquivo protegido")):
            if rx.search(c) and not (enviar and rx is ENVIA):
                return motivo, c
        return ("usar a internet", c) if para_fora(c) else None
    alvo = str(args.get("file_path") or args.get("notebook_path") or args.get("path") or "")
    if ferramenta in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        return ("mudar um arquivo fora do projeto", alvo) if not dentro(alvo, pasta) or SENSIVEL.search(os.path.join(pasta, alvo)) else None
    if ferramenta in ("Read", "Grep", "Glob", "LS"):
        return ("ler um arquivo protegido", alvo) if alvo and SENSIVEL.search(os.path.join(pasta, alvo)) else None
    if ferramenta.startswith("mcp__"):
        return "usar outro serviço", " ".join(ferramenta.split("__")[1:]) + " " + json.dumps(args, ensure_ascii=False)
    return None


def limpo(t, n=MAX_TEXTO):
    """O texto sem o que parece chave ou senha, e sem passar do tamanho."""
    t = SEGREDO.sub(lambda m: (m.group(2) or "") + "••••", str(t or "")).replace("\0", "")
    return t if len(t) <= n else t[:n - 1] + "…"


def simples(t):
    """O texto do programa no jeito da Conversa: *negrito*, sem crase, sem título e sem link para arquivo do computador."""
    t = re.sub(r"\[([^\]\n]+)\]\((https?://[^)\s]+)\)", r"\1 (\2)", str(t or ""))
    t = re.sub(r"\[([^\]\n]+)\]\([^)\n]*\)", r"\1", t)
    t = re.sub(r"(?m)^```.*\n?|`", "", t)
    return re.sub(r"(?m)^#{1,6}\s+(.+)$", r"*\1*", re.sub(r"\*\*([^*\n]+)\*\*", r"*\1*", t)).strip()


# ---------- o git do projeto
def git(pasta, *args, entrada=None, ambiente=None, timeout=60):
    try:
        r = subprocess.run(["git", "-C", pasta, *args], input=entrada, capture_output=True, timeout=timeout, env=ambiente, **SEM_JANELA)
    except (OSError, subprocess.SubprocessError) as e:
        return 1, str(type(e).__name__)
    return r.returncode, (r.stdout if r.returncode == 0 else r.stdout + r.stderr).decode("utf-8", "replace").strip()


def repositorios(pasta):
    """Os repositórios desta pasta: ela mesma, ou os que estão um nível abaixo."""
    if os.path.exists(os.path.join(pasta, ".git")):
        return [pasta]
    try:
        return [d.path for d in sorted(os.scandir(pasta), key=lambda d: d.name.lower()) if d.is_dir() and os.path.exists(os.path.join(d.path, ".git"))][:40]
    except OSError:
        return []


VAZIA = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"  # a árvore vazia do git


def foto(pasta):
    """Como cada repositório está agora: o commit, o que já estava mudado (sem mexer em nada) e os arquivos novos."""
    out = {}
    for r in repositorios(pasta):
        c, h = git(r, "rev-parse", "--verify", "-q", "HEAD")
        h = h if c == 0 else VAZIA
        c, s = git(r, "stash", "create") if h != VAZIA else (1, "")
        out[r] = {"head": h, "base": s if c == 0 and s else h, "novos": set(git(r, "ls-files", "--others", "--exclude-standard")[1].splitlines())}
    return out


def mudou(pasta, antes):
    """(os arquivos que mudaram desde a foto: [{nome, mais, menos}], o texto da diferença)."""
    arqs, texto = [], []
    for r, a in antes.items():
        pre = "" if r == pasta else os.path.basename(r) + "/"
        for linha in git(r, "diff", "--numstat", a["base"])[1].splitlines():
            m = re.fullmatch(r"(\d+|-)\t(\d+|-)\t(.+)", linha)
            if m:
                arqs.append({"nome": pre + m.group(3), "mais": int(m.group(1)) if m.group(1) != "-" else 0, "menos": int(m.group(2)) if m.group(2) != "-" else 0})
        d = git(r, "diff", "--no-color", a["base"])[1]
        if d:
            texto.append(d)
        for n in sorted(set(git(r, "ls-files", "--others", "--exclude-standard")[1].splitlines()) - a["novos"])[:200]:
            try:
                with open(os.path.join(r, n), encoding="utf-8") as f:
                    linhas = f.read(40_000).splitlines()
            except (OSError, UnicodeError):
                linhas = []
            arqs.append({"nome": pre + n, "mais": len(linhas), "menos": 0})
            texto.append(f"diff --git a/{pre}{n} b/{pre}{n}\nnew file\n" + "\n".join("+" + x for x in linhas))
    return arqs[:300], limpo("\n".join(texto), MAX_DIFF)


def por_enviar(antes):
    """[(o repositório, quantos commits)] que este pedido fez e que ainda não foram para a internet."""
    out = []
    for r, a in antes.items():
        c, h = git(r, "rev-parse", "--verify", "-q", "HEAD")
        if c or h == a["head"]:
            continue
        c, n = git(r, "rev-list", "--count", "@{u}..HEAD")
        if c == 0 and n.isdigit() and int(n):
            out.append((r, int(n)))
    return out


def ramo_de_envio(r):
    """Para onde vai o envio: o ramo que o projeto usa para publicar (um fluxo do GitHub que escuta o «pronto») ou o ramo de sempre."""
    pasta = os.path.join(r, ".github", "workflows")
    for n in os.listdir(pasta) if os.path.isdir(pasta) else []:
        try:
            with open(os.path.join(pasta, n), encoding="utf-8") as f:
                if re.search(r"branches:\s*(?:\[[^\]]*|\n\s*-\s*)[\"']?pronto\b", f.read(50_000)):
                    return ["origin", "HEAD:pronto"]
        except (OSError, UnicodeError):
            continue
    return []


# ---------- os programas
def achar(p):
    """O caminho do programa neste computador, ou ""."""
    casa, local = os.path.expanduser("~"), os.environ.get("LOCALAPPDATA") or ""
    fixos = {"claude": [os.path.join(casa, ".local", "bin", "claude.exe" if WIN else "claude")], "agy": [os.path.join(local, "agy", "bin", "agy.exe"), os.path.join(casa, ".local", "bin", "agy")],
             "codex": [os.path.join(os.environ.get("APPDATA") or "", "npm", "codex.cmd"), os.path.join(casa, ".local", "bin", "codex")]}[p]
    return next((c for c in [shutil.which(p) or "", *fixos] if c and os.path.isfile(c)), "")


def ambiente(trava=False):
    """O ambiente do programa: sem as chaves de API (a conta é a do plano). trava: o git push e o gh não saem (Antigravity e Codex, que
    não perguntam no meio)."""
    env = {k: v for k, v in os.environ.items() if not FORA_DO_AMBIENTE.fullmatch(k)}
    if trava:
        troca = ["https://", "http://", "ssh://", "git@", "git://"]
        env.update({"GIT_CONFIG_COUNT": str(len(troca)), "GH_TOKEN": "bloqueado", "GITHUB_TOKEN": "bloqueado", "GIT_TERMINAL_PROMPT": "0"})
        for i, t in enumerate(troca):
            env[f"GIT_CONFIG_KEY_{i}"], env[f"GIT_CONFIG_VALUE_{i}"] = "url.espera-o-sim://.pushInsteadOf", t
    return env


def _saida(cmd, timeout=45, entrada=None, pasta=None):
    try:
        r = subprocess.run(cmd, input=entrada, stdin=None if entrada is not None else subprocess.DEVNULL, capture_output=True, timeout=timeout, cwd=pasta or CASA_OU_TMP(), env=ambiente(), **SEM_JANELA)
        return r.returncode, r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")
    except (OSError, subprocess.SubprocessError):
        return 1, "", ""


def CASA_OU_TMP():
    return CASA if os.path.isdir(CASA) else os.path.expanduser("~")


def _json(t):
    try:
        v = json.loads(t)
    except ValueError:
        return {}
    return v if isinstance(v, dict) else {}


def _hora(v):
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


def _janela(nome, volta):
    """5h ou semana, pelo nome do limite ou, sem nome, por quando ele volta; "" no que é de um modelo só."""
    n = str(nome or "").lower()
    if re.search(r"opus|sonnet|haiku|overage|spend", n):
        return ""
    if re.search(r"five|5\s*h|session|sess", n):
        return "5h"
    if re.search(r"seven|7\s*d|week|seman", n):
        return "semana"
    return ("5h" if volta - time.time() <= 5 * 3600 + 60 else "semana") if volta else ""


def _limite(usado, volta):
    return {"resta": max(0, min(100, round(100 - usado))), "volta": volta}


def limites_do_claude(texto):
    """O que o /usage do Claude Code respondeu (stream-json): o usage_report dele ou, sem ele, as linhas de texto."""
    out = {}

    def ver(v):
        if isinstance(v, dict):
            usado = next((v[k] for k in ("percent", "used_percentage", "utilization") if isinstance(v.get(k), (int, float)) and not isinstance(v.get(k), bool)), None)
            if usado is not None:
                volta = _hora(v.get("resets_at") or v.get("resetsAt"))
                j = _janela(next((v[k] for k in ("kind", "type", "id", "name", "label", "title", "window") if isinstance(v.get(k), str)), v.get("_")), volta)
                if j:
                    out.setdefault(j, _limite(usado, volta))
            for k, x in v.items():
                ver(dict(x, _=k) if isinstance(x, dict) else x)
        elif isinstance(v, list):
            for x in v:
                ver(x)
    for linha in texto.splitlines():
        m = _json(linha)
        ver(m.get("usage_report") or {})
        for t in ([m["result"]] if isinstance(m.get("result"), str) else []) if not out else []:
            for nome, usado in re.findall(r"(Current session|Current week \(all models\))\D*?(\d+(?:\.\d+)?)\s*%\s*used", t, re.S):
                out[_janela(nome, 0)] = _limite(float(usado), 0)
    return out


def limite_do_evento(m):
    """O rate_limit_event que vem no meio de uma conversa do Claude Code."""
    i = m.get("rate_limit_info") or {}
    u, volta = i.get("utilization"), _hora(i.get("resetsAt"))
    if not isinstance(u, (int, float)) or isinstance(u, bool):
        u = 100 if i.get("status") == "rejected" else None
    elif u <= 1:
        u *= 100
    j = _janela(i.get("rateLimitType"), volta)
    return {j: _limite(u, volta)} if j and u is not None else {}


def limites_do_agy(texto):
    grupos = ((_json(texto).get("command") or {}).get("data") or {}).get("groups") or []
    out = {}
    for b in (grupos[0].get("buckets") or []) if grupos else []:
        j, f = _janela(b.get("window"), 0), b.get("remaining_fraction")
        if j and isinstance(f, (int, float)):
            out[j] = _limite(100 - f * 100, _hora(b.get("reset_time")))
    return out


def limites_do_codex(texto):
    out = {}
    for linha in texto.splitlines():
        r = (_json(linha).get("result") or {}).get("rateLimits") or {}
        for k in ("primary", "secondary"):
            x = r.get(k) or {}
            if isinstance(x.get("usedPercent"), (int, float)):
                out["5h" if (x.get("windowDurationMins") or 0) <= 600 else "semana"] = _limite(x["usedPercent"], _hora(x.get("resetsAt")))
    return out


def _codex_limites(exe):
    """O codex app-server responde por linhas; ele não fecha sozinho."""
    try:
        p = subprocess.Popen([exe, "app-server"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=ambiente(), cwd=CASA_OU_TMP(), **SEM_JANELA)
    except OSError:
        return {}
    fim = threading.Timer(30, lambda: matar(p))
    fim.start()
    try:
        for m in ({"id": 1, "method": "initialize", "params": {"clientInfo": {"name": "correria", "title": "CorrerIA", "version": VERSAO}}}, {"method": "initialized"}, {"id": 2, "method": "account/rateLimits/read"}):
            p.stdin.write((json.dumps(m) + "\n").encode())
        p.stdin.flush()
        for linha in p.stdout:
            if _json(linha.decode("utf-8", "replace")).get("id") == 2:
                return limites_do_codex(linha.decode("utf-8", "replace"))
    except OSError:
        pass  # o programa não está instalado aqui
    finally:
        fim.cancel()
        matar(p)
        p.stdin.close()
        p.stdout.close()
        p.wait(10)
    return {}


def olhar(p):
    """O programa neste computador: {tem, versao, logado, limites}. Nada disso gasta o plano."""
    exe = achar(p)
    if not exe:
        return {"tem": False}
    v = re.search(r"\d+\.\d+[\w.]*", _saida([exe, "--version"])[1])
    out = {"tem": True, "versao": v.group() if v else "", "logado": True, "limites": {}}
    if p == "claude":
        out["logado"] = _json(_saida([exe, "auth", "status"])[1]).get("loggedIn") is not False
        if out["logado"]:
            out["limites"] = limites_do_claude(_saida([exe, "-p", "/usage", "--output-format", "stream-json", "--verbose"])[1])
    elif p == "agy":
        c, o, e = _saida([exe, "-p", "/usage", "--output-format", "json"])
        out["logado"] = not re.search(r"authentication required|not (?:logged|signed) in", o + e, re.I)
        out["limites"] = limites_do_agy(o)
    else:
        out["logado"] = _saida([exe, "login", "status"])[0] == 0
        if out["logado"]:
            out["limites"] = _codex_limites(exe)
    return out


def matar(p):
    """Para o programa e o que ele abriu (só ele)."""
    if p.poll() is not None:
        return
    try:
        if WIN:
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True, timeout=15, **SEM_JANELA)
        else:
            os.killpg(p.pid, 9)
    except (OSError, subprocess.SubprocessError):
        p.kill()


# ---------- os passos, em poucas palavras
def _nome(c):
    return re.split(r"[\\/]", str(c or "").rstrip("\\/"))[-1]


def passo_do_claude(n, a):
    alvo = _nome(a.get("file_path") or a.get("notebook_path") or a.get("path"))
    if n in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        return f"Mudou {alvo}"
    if n in ("Bash", "PowerShell"):
        return "Rodou: " + limpo(a.get("command"), 160).replace("\n", " ")
    if n == "Read":
        return f"Leu {alvo}"
    if n in ("Grep", "Glob"):
        return "Procurou " + limpo(a.get("pattern"), 80)
    if n in ("WebFetch", "WebSearch"):
        return "Pesquisou " + limpo(a.get("query") or a.get("url"), 100)
    if n in ("Task", "Agent"):
        return "Dividiu o trabalho: " + limpo(a.get("description"), 80)
    return "" if n in ("TodoWrite", "TaskCreate", "TaskUpdate", "ToolSearch") else f"Usou {n}"


def passo_do_agy(i):
    n, a = str(i.get("name") or ""), i.get("parameters") or {}
    alvo = _nome(next((a[k] for k in ("TargetFile", "Path", "AbsolutePath", "File") if a.get(k)), ""))
    if n == "run_command":
        return "Rodou: " + limpo(a.get("CommandLine"), 160).replace("\n", " ")
    if re.search(r"write|replace|edit|create_file", n):
        return f"Mudou {alvo}"
    if n in ("view_file", "read_file"):
        return f"Leu {alvo}"
    if re.search(r"search|find|grep", n):
        return "Procurou " + limpo(a.get("Query") or a.get("Pattern") or a.get("query"), 80)
    return "" if re.search(r"task|status|permission|list_dir|finish", n) else f"Usou {n}"


class Corrida(threading.Thread):
    """Um pedido em andamento. aj.contar(pedido, tipo, **dados) guarda o que o CorrerIA precisa saber."""

    def __init__(self, aj, p, pasta, exe):
        super().__init__(daemon=True)
        self.aj, self.p, self.pasta, self.exe, self.proc, self.parou, self.sims, self.erros = aj, p, pasta, exe, None, False, {}, ""
        self.trava = threading.Lock()

    def conta(self, tipo, **d):
        self.aj.contar(self.p["id"], tipo, **d)

    def passo(self, t):
        if t:
            self.conta("passo", texto=limpo(t, 300))

    def run(self):
        antes = {}
        try:
            antes = foto(self.pasta)
            texto, erro = self.envio() if self.p.get("enviar") and self.p["programa"] != "claude" else getattr(self, self.p["programa"])()
        except Exception as e:  # noqa: BLE001  (um pedido que quebra não derruba o ajudante)
            texto, erro = "", f"O ajudante falhou: {type(e).__name__}."
        finally:
            if self.proc:
                matar(self.proc)
        arqs, dif = mudou(self.pasta, antes) if antes else ([], "")
        env = [] if self.p.get("enviar") or erro or self.parou else [{"repo": os.path.basename(r), "n": n} for r, n in por_enviar(antes)]
        self.conta("fim", texto=limpo(simples(texto)), erro=limpo(erro, 600), parou=self.parou, mudou=arqs, dif=dif, enviar=env)

    def abrir(self, cmd, env, entrada=None):
        """Abre o programa e devolve as linhas dele. O que vai para o erro padrão fica guardado, para o fim."""
        with self.trava:
            if self.parou:
                return
            self.proc = p = subprocess.Popen(cmd, cwd=self.pasta, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, **SEM_JANELA)

        def erros():
            for linha in p.stderr:
                self.erros = (self.erros + linha.decode("utf-8", "replace"))[-4000:]
        t = threading.Thread(target=erros, daemon=True)
        t.start()
        fim = threading.Timer(MAX_TEMPO, self.parar)
        fim.daemon = True
        fim.start()
        try:
            if entrada is not None:
                p.stdin.write(entrada.encode())
                p.stdin.close()
            for linha in p.stdout:
                m = _json(linha.decode("utf-8", "replace"))
                if m:
                    yield m
            p.wait(30)
            t.join(5)
        except (OSError, subprocess.SubprocessError):
            pass  # o programa já tinha saído
        finally:
            fim.cancel()

    def parar(self):
        with self.trava:
            self.parou = True
            for k in list(self.sims):
                self.sims[k].set()
            if self.proc:
                matar(self.proc)

    def _erro(self, padrao):
        nome = NOMES[self.p["programa"]]
        if re.search(r"authenticat|not logged|login|unauthorized|401", self.erros + padrao, re.I):
            return f"O {nome} pediu para entrar na conta. No computador, abra o terminal e rode: {ENTRAR[self.p['programa']]}"
        ult = [x.strip() for x in (padrao or self.erros).strip().splitlines() if x.strip()]
        return f"O {nome} parou: {ult[-1] if ult else 'sem dizer o motivo'}"

    # o Claude Code pergunta aqui antes de cada ação que o modo dele não libera
    def claude(self):
        sessao = self.aj.sessao(self.p)
        cmd = [self.exe, "-p", "--output-format", "stream-json", "--input-format", "stream-json", "--verbose", "--permission-mode", "default",
               "--settings", PERGUNTE, "--permission-prompt-tool", "stdio", "--append-system-prompt", AVISO] + (["--resume", sessao] if sessao else [])
        manda, texto, erro = threading.Lock(), "", None

        def dizer(o):
            with manda:
                with contextlib.suppress(OSError, ValueError):
                    self.proc.stdin.write((json.dumps(o) + "\n").encode())
                    self.proc.stdin.flush()
        linhas = self.abrir(cmd, ambiente())
        primeira = {"type": "user", "message": {"role": "user", "content": ENVIE if self.p.get("enviar") else self.p["texto"]}}

        def comeca():
            while not self.proc and not self.parou:
                time.sleep(0.02)
            if self.proc:
                dizer(primeira)
        threading.Thread(target=comeca, daemon=True).start()
        for m in linhas:
            t = m.get("type")
            if m.get("session_id"):
                self.aj.guardar_sessao(self.p, m["session_id"])
            if t == "control_request" and (m.get("request") or {}).get("subtype") == "can_use_tool":
                threading.Thread(target=lambda m=m: dizer({"type": "control_response", "response": {"subtype": "success", "request_id": m["request_id"], "response": self.pode(m["request"])}}), daemon=True).start()
            elif t == "rate_limit_event":
                self.aj.limites("claude", limite_do_evento(m))
            elif t == "assistant" and not m.get("parent_tool_use_id"):
                for b in (m.get("message") or {}).get("content") or []:
                    if b.get("type") == "tool_use":
                        self.passo(passo_do_claude(b.get("name") or "", b.get("input") or {}))
                    elif b.get("type") == "text" and b.get("text", "").strip():
                        self.conta("fala", texto=limpo(simples(b["text"]), 1200))
            elif t == "result":
                texto = str(m.get("result") or "")
                erro = self._erro(texto) if m.get("is_error") or m.get("subtype") != "success" else ""
                with contextlib.suppress(OSError):
                    self.proc.stdin.close()
        return (texto if not erro else ""), (erro if erro is not None else "" if self.parou else self._erro(""))

    def pode(self, r):
        """A resposta a um pedido de permissão do Claude Code."""
        n, a = str(r.get("tool_name") or ""), r.get("input") or {}
        if n == "AskUserQuestion":
            return {"behavior": "deny", "message": "Ninguém está no computador. Siga pelo que for mais simples ou termine dizendo o que falta decidir."}
        q = precisa_do_sim(n, a, self.pasta, bool(self.p.get("enviar")))
        if not q or self.perguntar(*q):
            return {"behavior": "allow", "updatedInput": a}
        return {"behavior": "deny", "message": "A pessoa disse não. Não tente de outro jeito: siga sem isso ou termine."}

    def perguntar(self, motivo, comando):
        with self.trava:
            if self.parou:
                return False
            k = f"{self.p['id']}-{len(self.sims) + 1}"
            self.sims[k] = ev = threading.Event()
        self.conta("pede", k=k, motivo=motivo, comando=limpo(comando, 1500))
        ev.wait(ESPERA_SIM)
        sim = getattr(ev, "sim", False) and not self.parou
        self.conta("respondida", k=k, sim=sim)
        return sim

    def responder(self, k, sim):
        ev = self.sims.get(k)
        if ev and not ev.is_set():
            ev.sim = sim is True
            ev.set()

    def agy(self):
        sessao, texto, erro = self.aj.sessao(self.p), "", None
        cmd = [self.exe, "-p", self.p["texto"] if sessao else AVISO + "\n\nO pedido: " + self.p["texto"], "--output-format", "stream-json", "--add-dir", self.pasta] + (["--conversation", sessao] if sessao else [])
        for m in self.abrir(cmd, ambiente(True), ""):
            if m.get("conversation_id"):
                self.aj.guardar_sessao(self.p, m["conversation_id"])
            s = m.get("step_update") or {}
            if s.get("step_type") == "tool" and s.get("state") in ("DONE", "ERROR"):
                t = passo_do_agy(s.get("tool_info") or {})
                if s["state"] == "DONE":
                    self.passo(t)
                elif re.match("Rodou|Mudou", t):  # ler um arquivo que não existe não conta
                    self.passo("Não deu: " + t[0].lower() + t[1:])
            r = m.get("result")
            if isinstance(r, dict):
                texto = str(r.get("response") or "")
                if r.get("conversation_id"):
                    self.aj.guardar_sessao(self.p, r["conversation_id"])
                erro = "" if r.get("status") == "SUCCESS" else self._erro(str(r.get("error") or ""))
                if not erro and not texto.strip():
                    neg = [" ".join(map(str, x.values())) if isinstance(x, dict) else str(x) for x in r.get("denied_actions") or []]
                    texto = f"O Antigravity parou numa ação que ele não faz sem alguém no computador: {limpo(neg[-1], 300)}" if neg else "Terminou, sem dizer nada."
        return texto, (erro if erro is not None else "" if self.parou else self._erro(""))

    def codex(self):
        sessao, texto, erro = self.aj.sessao(self.p), "", None
        cmd = [self.exe, "exec", "--json", "--sandbox", "workspace-write", "--skip-git-repo-check", "-C", self.pasta] + (["resume", sessao, "-"] if sessao else ["-"])
        for m in self.abrir(cmd, ambiente(True), self.p["texto"] if sessao else AVISO + "\n\nO pedido: " + self.p["texto"]):
            t, i = m.get("type"), m.get("item") or {}
            if m.get("thread_id"):
                self.aj.guardar_sessao(self.p, m["thread_id"])
            if t == "item.completed":
                if i.get("type") == "agent_message":
                    texto = str(i.get("text") or "")
                    self.conta("fala", texto=limpo(simples(texto), 1200))
                elif i.get("type") == "command_execution":
                    self.passo("Rodou: " + limpo(i.get("command"), 160).replace("\n", " "))
                elif i.get("type") == "file_change":
                    for c in (i.get("changes") or [])[:20]:
                        self.passo(f"Mudou {_nome(c.get('path'))}")
            elif t == "turn.completed":
                erro = ""
            elif t in ("turn.failed", "error"):
                erro = self._erro(str((m.get("error") or {}).get("message") if isinstance(m.get("error"), dict) else m.get("message") or ""))
        return texto, (erro if erro is not None else "" if self.parou else self._erro(""))

    def envio(self):
        """O Sim do fim, no Antigravity e no Codex: quem envia é o ajudante."""
        feitos = []
        for r in repositorios(self.pasta):
            c, n = git(r, "rev-list", "--count", "@{u}..HEAD")
            if c or not n.isdigit() or not int(n):
                continue
            self.passo(f"Enviando {os.path.basename(r)}")
            c, o = git(r, "push", *ramo_de_envio(r), timeout=300)
            if c:
                return "", f"O GitHub não aceitou {os.path.basename(r)}: {limpo(o.splitlines()[-1] if o else '', 300)}"
            feitos.append(os.path.basename(r))
        return ("Enviado: " + ", ".join(feitos) + ".") if feitos else "Não havia nada para enviar.", ""


class Ajudante:
    def __init__(self, conf, achado=olhar, exe=achar):
        self.conf, self.olhar, self.exe = conf, achado, exe
        self.trava, self.corridas, self.eventos, self.n, self.acerto, self.fim = threading.RLock(), {}, [], 0, 0, False
        self.programas, self.olhado, self.olhando = {}, 0, False
        self.arq_sessoes = os.path.join(CASA, "sessoes.json")
        try:
            with open(self.arq_sessoes, encoding="utf-8") as f:
                self.sessoes = json.load(f)
        except (OSError, ValueError):
            self.sessoes = {}

    # ---------- os projetos: as pastas escolhidas aqui, e só elas
    def projetos(self):
        out = {}
        for raiz in self.conf["pastas"]:
            if not os.path.isdir(raiz):
                continue
            for c in [raiz] + ([r for r in repositorios(raiz)] if not os.path.exists(os.path.join(raiz, ".git")) else []):
                out[hashlib.sha256(os.path.normcase(os.path.abspath(c)).encode()).hexdigest()[:12]] = c
        return out

    # ---------- o que contar ao CorrerIA
    def contar(self, pedido, tipo, **d):
        with self.trava:
            self.n += 1
            self.eventos.append(dict(d, id=pedido, n=self.n, t=tipo, em=int(time.time())))
            if len(self.eventos) > 3000:  # sem o CorrerIA por muito tempo: os passos mais velhos saem; o que decide fica
                fica = [e for e in self.eventos if e["t"] not in ("passo", "fala")]
                self.eventos = sorted(fica + [e for e in self.eventos if e["t"] in ("passo", "fala")][-500:], key=lambda e: e["n"])

    def limites(self, programa, novos):
        with self.trava:
            if programa in self.programas and novos:
                self.programas[programa] = dict(self.programas[programa], limites={**self.programas[programa].get("limites", {}), **novos})

    def sessao(self, p):
        return self.sessoes.get(p.get("conversa") or "", "") if p.get("continua") else ""

    def guardar_sessao(self, p, s):
        with self.trava:
            if self.sessoes.get(p["conversa"]) == s:
                return
            self.sessoes[p["conversa"]] = s
            self.sessoes = dict(list(self.sessoes.items())[-200:])
            gravar(self.arq_sessoes, self.sessoes)

    def conferir_programas(self, agora=False):
        """Lê os programas e os limites, sem segurar o resto."""
        if self.olhando or not (agora or time.time() - self.olhado > LIMITES_CADA):
            return

        def ler():
            try:
                for p in NOMES:
                    x = self.olhar(p)
                    with self.trava:
                        antes = self.programas.get(p) or {}
                        self.programas[p] = dict(x, limites=x.get("limites") or antes.get("limites") or {}) if x.get("tem") else x
            finally:
                self.olhado, self.olhando = time.time(), False
        self.olhando = True
        threading.Thread(target=ler, daemon=True).start()

    # ---------- a conversa com o CorrerIA: cada lado assina o que manda
    def pedir(self, rota, corpo, espera=0):
        n = int(time.time() * 1000) + self.acerto
        dados, chave = json.dumps(corpo, ensure_ascii=False).encode(), bytes.fromhex(self.conf["chave"])
        req = urllib.request.Request(f"{self.conf['endereco']}/ajudante/{rota}", data=dados, method="POST", headers={
            "Content-Type": "application/json", "User-Agent": f"CorrerIA-ajudante/{VERSAO}", "X-Ajudante": f"{self.conf['id']}.{n}.{assinar(chave, 'pedido', rota, n, dados)}"})
        try:
            with urllib.request.urlopen(req, timeout=espera + 30) as r:
                resp, ass = r.read(8_000_000), r.headers.get("X-Ajudante") or ""
        except urllib.error.HTTPError as e:
            r = _json(e.read(4000).decode("utf-8", "replace"))
            if e.code == 409 and isinstance(r.get("agora"), int):  # o relógio de um dos dois está errado
                self.acerto = r["agora"] - int(time.time() * 1000)
            raise
        if not hmac.compare_digest(ass, assinar(chave, "resposta", rota, n, resp)):
            raise ValueError("a resposta não é do CorrerIA")
        return json.loads(resp)

    def volta(self):
        """Uma ida ao CorrerIA: leva o que aconteceu e traz o que fazer."""
        with self.trava:
            levo, vivos = list(self.eventos[:200]), [i for i, c in self.corridas.items() if c.is_alive()]
            espera = 0 if len(self.eventos) > 200 else TRABALHANDO if vivos or self.olhando else PARADO
            corpo = {"v": VERSAO, "nome": self.conf.get("nome") or platform.node() or "Computador", "espera": espera, "tenho": list(self.corridas), "eventos": levo,
                     "programas": dict(self.programas), "projetos": [{"id": i, "nome": os.path.basename(c.rstrip("\\/")) or c} for i, c in self.projetos().items()]}
        r = self.pedir("vez", corpo, espera)
        ids = {e["n"] for e in levo}
        with self.trava:
            self.eventos = [e for e in self.eventos if e["n"] not in ids]
            for i in [i for i, c in self.corridas.items() if not c.is_alive() and not any(e["id"] == i for e in self.eventos)]:
                del self.corridas[i]
                self.olhado = 0  # um pedido acabou: os limites mudaram
        for p in r.get("fazer") or []:
            self.comecar(p)
        for x in r.get("dizer") or []:
            c = self.corridas.get(x.get("id"))
            if c:
                c.responder(x.get("k"), x.get("sim"))
        for i in r.get("parar") or []:
            if i in self.corridas:
                threading.Thread(target=self.corridas[i].parar, daemon=True).start()
        if r.get("limites"):
            self.conferir_programas(True)

    def comecar(self, p):
        if p.get("id") in self.corridas or p.get("programa") not in NOMES:
            return
        pasta, exe = self.projetos().get(p.get("projeto")), self.exe(p["programa"])
        c = Corrida(self, dict(p, texto=str(p.get("texto") or "")[:MAX_TEXTO], conversa=str(p.get("conversa") or p["id"])), pasta or "", exe)
        with self.trava:
            self.corridas[p["id"]] = c
        if not pasta or not exe:
            self.contar(p["id"], "fim", texto="", erro="Essa pasta não está mais liberada neste computador." if not pasta else f"O {NOMES[p['programa']]} não está instalado neste computador.", parou=False, mudou=[], dif="", enviar=[])
            return
        c.start()

    def laco(self, dormir=time.sleep):
        falhas = 0
        while not self.fim:
            self.conferir_programas()
            try:
                self.volta()
                if falhas:
                    anotar("Voltou a falar com o CorrerIA.")
                falhas = 0
            except urllib.error.HTTPError as e:
                if e.code == 401:
                    anotar("O CorrerIA não conhece mais este computador. Baixe o ajudante de novo em Configurações › Programar.")
                    return
                falhas += 1
            except Exception as e:  # noqa: BLE001  (sem rede, o CorrerIA reiniciando: tenta de novo)
                falhas += 1
                if falhas == 1:
                    anotar(f"Sem falar com o CorrerIA ({type(e).__name__}). Tentando de novo.")
            if falhas:
                dormir(min(60, 2 ** min(falhas, 6)))


def assinar(chave, *partes):
    return hmac.new(chave, b"\n".join(p if isinstance(p, bytes) else str(p).encode() for p in partes), hashlib.sha256).hexdigest()


def gravar(arq, v):
    os.makedirs(os.path.dirname(arq), exist_ok=True)
    tmp = arq + ".tmp"
    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
        json.dump(v, f, ensure_ascii=False)
    os.replace(tmp, arq)


def anotar(t):
    linha = f"{time.strftime('%d/%m/%Y %H:%M:%S')} {t}"
    try:
        print(linha, flush=True)
    except (OSError, ValueError, AttributeError):  # o pythonw não tem onde escrever
        pass
    with contextlib.suppress(OSError):
        arq = os.path.join(CASA, "registro.txt")
        if os.path.exists(arq) and os.path.getsize(arq) > 500_000:
            os.replace(arq, arq + ".antes")
        with open(arq, "a", encoding="utf-8") as f:
            f.write(linha + "\n")


# ---------- a primeira vez, com a pessoa no computador
def ligar(endereco, codigo):
    """Troca o código (uma vez só) pela chave deste computador."""
    req = urllib.request.Request(f"{endereco}/ajudante/entrar", data=json.dumps({"codigo": codigo, "nome": platform.node()}).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "User-Agent": f"CorrerIA-ajudante/{VERSAO}"})
    with urllib.request.urlopen(req, timeout=30) as r:
        v = json.loads(r.read(10_000))
    return {"endereco": endereco, "id": v["id"], "chave": v["chave"], "nome": platform.node(), "pastas": []}


def escolher_pastas(perguntar=input):
    """As pastas dos projetos, na janela do sistema ou, sem ela, escritas."""
    pastas = []
    while True:
        try:
            import tkinter
            from tkinter import filedialog
            raiz = tkinter.Tk()
            raiz.withdraw()
            raiz.attributes("-topmost", True)
            c = filedialog.askdirectory(title="CorrerIA: a pasta dos seus projetos")
            raiz.destroy()
        except Exception:  # noqa: BLE001  (sem o tkinter ou sem tela)
            c = perguntar("A pasta dos seus projetos: ").strip().strip('"')
        if c and os.path.isdir(c):
            pastas.append(os.path.abspath(c))
            print("  Liberada:", pastas[-1])
        elif not pastas:
            print("  Sem uma pasta, o ajudante não tem onde trabalhar.")
            if perguntar("Tentar de novo? (S/n) ").strip().lower().startswith("n"):
                return []
            continue
        if not perguntar("Outra pasta? (s/N) ").strip().lower().startswith("s"):
            return pastas


def _atalho():
    return os.path.join(os.environ.get("APPDATA") or "", "Microsoft", "Windows", "Start Menu", "Programs", "Startup", "CorrerIA ajudante.lnk")


def _sem_console():
    exe = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    return exe if WIN and os.path.exists(exe) else sys.executable


def abrir_com_o_windows(arq):
    """Um atalho na pasta Inicializar da pessoa."""
    q = lambda t: "'" + t.replace("'", "''") + "'"
    ps = f"$a=(New-Object -ComObject WScript.Shell).CreateShortcut({q(_atalho())}); $a.TargetPath={q(_sem_console())}; $a.Arguments={q(chr(34) + arq + chr(34) + ' --fundo')}; $a.Save()"
    return subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, timeout=60, **SEM_JANELA).returncode == 0


def sozinho():
    """Um ajudante por computador: o arquivo que só um consegue travar."""
    os.makedirs(CASA, exist_ok=True)
    f = open(os.path.join(CASA, "aberto"), "a+")  # noqa: SIM115  (fica aberto enquanto o ajudante roda)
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


def principal(args, perguntar=input):
    arq, aqui = os.path.join(CASA, "config.json"), os.path.join(CASA, "ajudante.py")
    try:
        with open(arq, encoding="utf-8") as f:
            conf = json.load(f)
    except (OSError, ValueError):
        conf = None
    if "--desligar" in args:
        for a in ([_atalho()] if WIN else []) + [arq]:
            if os.path.exists(a):
                os.remove(a)
        print("Pronto. O ajudante não abre mais neste computador. Se ele estiver aberto, para no próximo reinício.")
        return 0
    if "--fundo" in args and conf:
        trava = sozinho()
        if not trava:
            return 0
        with trava:
            anotar(f"Ajudante {VERSAO} ligado.")
            Ajudante(conf).laco()
        return 0
    print("CorrerIA: o ajudante deste computador\n")
    if CODIGO and ENDERECO:
        try:
            novo = ligar(ENDERECO, CODIGO)
        except urllib.error.HTTPError:
            novo = None
        except (OSError, ValueError, KeyError) as e:
            perguntar(f"Não achei o CorrerIA em {ENDERECO} ({type(e).__name__}). Confira o endereço e baixe de novo. Enter para sair.")
            return 1
        if not novo and not conf:
            perguntar("Este arquivo já foi usado ou passou de 15 minutos. Baixe outro em Configurações › Programar. Enter para sair.")
            return 1
        if novo:
            conf = dict(novo, pastas=(conf or {}).get("pastas") or [])
    if not conf:
        perguntar("Baixe o ajudante pelo CorrerIA, em Configurações › Programar. Enter para sair.")
        return 1
    if "--pastas" in args or not conf["pastas"]:
        conf["pastas"] = escolher_pastas(perguntar) or conf["pastas"]
        if not conf["pastas"]:
            return 1
    gravar(arq, conf)
    with open(os.path.abspath(__file__), encoding="utf-8") as f:
        eu = re.sub(r'(?m)^(ENDERECO|CODIGO) = ".*?"', r'\1 = ""', f.read())
    with open(aqui, "w", encoding="utf-8") as f:
        f.write(eu)
    if WIN and not perguntar("Abrir junto com o Windows? (S/n) ").strip().lower().startswith("n"):
        print("  Certo." if abrir_com_o_windows(aqui) else "  Não consegui criar o atalho. Abra este arquivo quando quiser usar.")
    subprocess.Popen([_sem_console(), aqui, "--fundo"], cwd=CASA, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True,
                     **({"creationflags": 0x00000008} if WIN else {"start_new_session": True}))
    perguntar("\nPronto: o computador aparece no CorrerIA em alguns segundos. Pode fechar esta janela (Enter).")
    return 0


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))
