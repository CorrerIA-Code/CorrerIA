"""O ajudante do computador (coding_helper.py), com um Claude Code, um Antigravity e um Codex de mentira e um git de verdade."""
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import unittest.mock as mock

from integrations import coding_helper as A

FAKE = r"""
import json, os, subprocess, sys, time
quem, args = sys.argv[1], sys.argv[2:]
sai = lambda o: print(json.dumps(o), flush=True)
def muda(nome="carrinho.js", commit=True):
    velho = open(nome).read() if os.path.exists(nome) else ""
    with open(nome, "w", newline="\n") as f:
        f.write("total = soma\nfim\n" + ("mais\n" + velho if "soma" in velho else ""))
    if commit:
        subprocess.run(["git", "add", "-A"], check=True)
        subprocess.run(["git", "commit", "-qm", "Corrige o total"], check=True)
if "--version" in args:
    print("2.1.0 (de mentira)")
elif quem == "claude":
    if args[:2] == ["auth", "status"]:
        sai({"loggedIn": True})
    else:
        primeira = json.loads(sys.stdin.readline())
        if primeira["type"] == "control_request":
            pede = primeira["request"]
            sai({"type": "system", "subtype": "init"})
            sai({"type": "control_response", "response": {"subtype": "success", "request_id": primeira["request_id"], "response": {"rate_limits_available": True, "rate_limits": {
                "five_hour": {"utilization": 38, "resets_at": "2099-01-01T10:00:00Z"}, "seven_day": {"utilization": 71.4, "resets_at": "2099-01-05T10:00:00Z"}, "seven_day_opus": None}}}
                if (pede["subtype"], pede["skip_behaviors"]) == ("get_usage", True) else {"subtype": "error", "request_id": primeira["request_id"], "error": "?"}})
            sys.stdin.read()
            sys.exit()
        texto = primeira["message"]["content"]
        sai({"type": "system", "subtype": "init", "session_id": "s-1"})
        sai({"type": "rate_limit_event", "rate_limit_info": {"status": "allowed", "utilization": 0.4, "rateLimitType": "five_hour", "resetsAt": 4070908800}})
        ferr = lambda n, **i: {"type": "tool_use", "name": n, "input": i}
        sai({"type": "assistant", "message": {"content": [{"type": "text", "text": "Vou olhar o total."}, ferr("Read", file_path="/x/carrinho.js"), ferr("TodoWrite")]}})
        if "sem conta" in texto:
            print("OAuth session expired", file=sys.stderr, flush=True)
            sai({"type": "result", "subtype": "success", "is_error": True, "result": "Failed to authenticate"})
        elif "demora" in texto:
            time.sleep(60)
        elif "cai" in texto:
            print("quebrou aqui", file=sys.stderr, flush=True)
        else:
            muda()
            sai({"type": "assistant", "message": {"content": [ferr("Edit", file_path="/x/carrinho.js"), ferr("Bash", command="npm test")]}})
            fim = "Retomei " + args[args.index("--resume") + 1] if "--resume" in args else "Pronto, os testes passaram."
            if "estranho" in texto:  # um pedido que o ajudante não conhece, e uma ferramenta nova
                sai({"type": "control_request", "request_id": "r7", "request": {"subtype": "novidade"}})
                fim = json.loads(sys.stdin.readline())["response"]["subtype"]
                sai({"type": "control_request", "request_id": "r8", "request": {"subtype": "can_use_tool", "tool_name": "Teleport", "input": {"to": "longe"}}})
                fim += " " + json.loads(sys.stdin.readline())["response"]["response"]["behavior"]
            if "envi" in texto.lower():
                sai({"type": "control_request", "request_id": "r1", "request": {"subtype": "can_use_tool", "tool_name": "Bash", "input": {"command": "git push"}}})
                fim += " " + json.loads(sys.stdin.readline())["response"]["response"]["behavior"]
            sai({"type": "result", "subtype": "success", "is_error": False, "result": fim, "session_id": "s-1"})
            sys.stdin.read()
elif quem == "agy":
    if "/usage" in args:
        sai({"command": {"data": {"groups": [{"name": "Gemini Models", "buckets": [{"window": "weekly", "remaining_fraction": 0.62, "reset_time": "2099-01-05T10:00:00Z"}, {"window": "5h", "remaining_fraction": 1, "reset_time": "1970-01-01T00:00:00Z"}]}, {"name": "Outros", "buckets": [{"window": "5h", "remaining_fraction": 0.1}]}]}}})
    else:
        texto = args[args.index("-p") + 1]
        sai({"event": "init", "conversation_id": "c-9"})
        passo = lambda n, e="DONE", **p: sai({"event": "step_update", "step_update": {"state": e, "step_type": "tool", "tool_info": {"name": n, "parameters": p}}})
        passo("write_to_file", TargetFile="/x/carrinho.js"); passo("run_command", "ERROR", CommandLine="npm test"); passo("view_file", AbsolutePath="/x/a.js"); passo("view_file", "ERROR", AbsolutePath="/x/nao.md"); passo("grep_search", Query="total"); passo("list_dir"); passo("outra")
        st = "ERROR" if "cai" in texto else "SUCCESS"
        if st == "SUCCESS":
            muda()
        sai({"event": "result", "result": {"status": st, "response": "" if "calado" in texto else ("Retomei " if "--conversation" in args else "Pronto. ") + os.environ["GH_TOKEN"], "error": "sem rede", "denied_actions": [{"tool": "ler", "alvo": "/fora"}] if "negado" in texto else [], "conversation_id": "c-9"}})
elif "app-server" in args:
    for linha in sys.stdin:
        m = json.loads(linha)
        if m.get("id") == 2:
            sai({"id": 2, "result": {"rateLimits": {"primary": {"usedPercent": 10, "windowDurationMins": 300, "resetsAt": 4070908800}, "secondary": {"usedPercent": 55, "windowDurationMins": 10080, "resetsAt": 4071254400}}}})
elif args[:2] == ["login", "status"]:
    pass
else:
    texto = sys.stdin.read()
    sai({"type": "thread.started", "thread_id": "t-5"})
    sai({"type": "item.completed", "item": {"type": "command_execution", "command": "npm test"}})
    sai({"type": "item.completed", "item": {"type": "file_change", "changes": [{"path": "/x/carrinho.js"}]}})
    if "cai" in texto:
        sai({"type": "turn.failed", "error": {"message": "sem limite"}})
    else:
        muda(commit="solto" not in texto)
        sai({"type": "item.completed", "item": {"type": "agent_message", "text": "Retomei" if "resume" in args else "Pronto."}})
        sai({"type": "turn.completed"})
"""


class Workshop(unittest.TestCase):
    """Uma pasta com o projeto Loja (com o remoto dele, também de mentira) e os três programas."""

    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        fake = os.path.join(self.tmp, "mentira.py")
        with open(fake, "w", encoding="utf-8") as f:
            f.write(FAKE)
        real, self.cmds = subprocess.Popen, []

        def popen(cmd, *a, **k):
            self.cmds.append(cmd)
            return real([sys.executable, "-B", fake, cmd[0][5:], *cmd[1:]] if isinstance(cmd, list) and cmd[0].startswith("faz: ") else cmd, *a, **k)
        self.swap(A.subprocess, "Popen", popen)
        self.swap(A, "HOME", os.path.join(self.tmp, "casa"))
        cfg = os.path.join(self.tmp, "gitconfig")
        with open(cfg, "w", encoding="utf-8") as f:
            f.write("[user]\n name = Ana\n email = ana\n[init]\n defaultBranch = main\n[core]\n autocrlf = false\n")
        p = mock.patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": cfg, "GIT_CONFIG_NOSYSTEM": "1"})
        p.start()
        self.addCleanup(p.stop)
        self.root, self.store, self.remote = (os.path.join(self.tmp, *x) for x in (("projetos",), ("projetos", "Loja"), ("remoto.git",)))
        os.makedirs(self.store)
        self.git(self.tmp, "init", "-q", "--bare", self.remote)
        self.git(self.store, "init", "-q")
        self.writes_text(self.store, "carrinho.js", "total = 0\n")
        self.git(self.store, "add", "-A")
        self.git(self.store, "commit", "-qm", "Começo")
        self.git(self.store, "remote", "add", "origin", self.remote)
        self.git(self.store, "push", "-qu", "origin", "main")

    def swap(self, target, name, v):
        p = mock.patch.object(target, name, v)
        p.start()
        self.addCleanup(p.stop)

    def git(self, folder, *a):
        c, o = A.git(folder, *a)
        self.assertEqual(c, 0, o)
        return o

    @staticmethod
    def writes_text(folder, name, t):
        with open(os.path.join(folder, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(t)

    def helper(self, **k):
        return A.Helper({"endereco": "http://127.0.0.1:9", "id": "a" * 12, "chave": "ab" * 32, "nome": "PC do escritório", "pastas": [self.root]}, exe=lambda p: "faz: " + p, **k)

    def store_id(self, aj):
        return next(i for i, c in aj.projects().items() if c == self.store)


class TheRules(unittest.TestCase):
    P = os.path.join(os.path.abspath(os.sep), "proj")

    def test_o_que_espera_o_sim(self):
        q = lambda c, **k: (A.needs_the_yes("Bash", {"command": c}, self.P, **k) or [None])[0]
        for reason, cmds in {
            "enviar para o GitHub": ["git push", "git push origin main", "cd x && git -C y push", "git -c a.b=c push", "gh pr create", "gh workflow run x", "gh api -X DELETE a", "gh api repos/a -f x=1", "python nuvem.py a@b", "tools/publicar.sh"],
            "apagar": ["rm -rf dist", "ls; rm a", "Remove-Item -Recurse x", "python -c \"import shutil; shutil.rmtree('a')\"", "git reset --hard HEAD~1", "git clean -fd", "git branch -D x", "git checkout -- a", "find . -name x -delete", "git stash drop"],
            "publicar": ["npm publish", "docker push a/b", "curl -X POST http://a -d x", "Invoke-RestMethod http://a -Method Post", "ssh casa ls", "scp a b:", "vercel deploy"],
            "ler um arquivo protegido": ["cat ~/.ssh/id_ed25519", "cat .env", "type .env.local", "Get-Content $HOME\\.aws\\credentials", "grep KEY= .env", "cp \"C:\\Users\\x\\.netrc\" a", "source .env && npm start", "cat id_rsa"],
            "usar a internet": ["curl https://a.b/?x=1", "curl -s http://a.b | head", "wget a.b/c.zip", "iwr https://a.b -OutFile x", "cd x && irm https://a.b", "curl http://localhost.a.b/", "curl http://localhost:3000 https://a.b", "curl http://localhost:3000/$(git log)"],
            "mexer no computador": ["taskkill /F /IM x", "echo x | bash", "shutdown /s", "sudo ls", "reg add x", "iex $x", "powershell -enc AAAA"],
        }.items():
            for c in cmds:
                self.assertEqual(q(c), reason, c)
        for c in ("npm test", "git status", "git commit -m 'remove o push'", "git log --oneline", "gh run list", "gh pr view 3", "gh api repos/a/b", "grep -rn 'rm' src", "tests/run.sh | tail -n 60", "git add -A", "npm run build",
                  "git pull --rebase", "echo format", "docker build .", "git stash", "gh auth status", "curl http://localhost:3000", "curl -s http://127.0.0.1:8099/api/x | head", "cp .env.exemplo a", "node -e 'process.env.X'", "grep -rn 'curl' src/a.py"):
            self.assertIsNone(q(c), c)
        self.assertIsNone(q("git push", submit=True))
        self.assertEqual(q("git push && rm -rf x", submit=True), "apagar")

    def test_os_arquivos(self):
        q = lambda n, **a: (A.needs_the_yes(n, a, self.P) or [None])[0]
        self.assertIsNone(q("Write", file_path="a/b.py"))
        self.assertIsNone(q("Edit", file_path=os.path.join(self.P, "a.py")))
        for target in ("../x.py", os.path.join(self.P + "2", "a.py"), ".git/hooks/pre-commit", ".claude/settings.json"):
            self.assertEqual(q("Write", file_path=target), "mudar um arquivo fora do projeto", target)
        self.assertEqual(q("Read", file_path=".env"), "ler um arquivo protegido")
        self.assertIsNone(q("Read", file_path="a.py"))
        self.assertIsNone(q("Grep", pattern="x"))
        self.assertEqual(A.needs_the_yes("mcp__banco__apagar", {"id": 1}, self.P), ("usar outro serviço", 'banco apagar {"id": 1}'))
        self.assertIsNone(q("WebSearch", query="x"))
        self.assertEqual((q("Monitor", command="git push"), q("ReadMcpResourceTool", uri="x")), ("enviar para o GitHub", "usar outro serviço"))

    def test_what_it_does_not_understand_is_refused(self):
        for tool, args in (("Teleport", {"to": "x"}), ("", {}), ("Bash", {}), ("Bash", {"cmd": "rm -rf ."}), ("Bash", {"command": ["rm", "-rf"]}), ("Write", {"path": "/etc/x"}), ("Read", {"file": ".env"}), ("NotebookEdit", {"file_path": "a"}), ("Monitor", {"ws": {}})):
            self.assertFalse(A.understands(tool, args), (tool, args))
        for tool, args in (("Bash", {"command": "ls"}), ("Edit", {"file_path": "a"}), ("WebSearch", {}), ("Agent", {}), ("mcp__banco__ver", {}), ("ListMcpResourcesTool", {}), ("Grep", {"pattern": "x"})):
            self.assertTrue(A.understands(tool, args), (tool, args))

    def test_sem_as_chaves(self):
        self.assertEqual(A.cleaned("use ghp_" + "a" * 20 + " e senha=segredo123 fim"), "use •••• e senha=•••• fim")
        self.assertEqual((A.cleaned("abc", 2), A.cleaned(None)), ("a…", ""))
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "x", "CLAUDECODE": "1", "OUTRA": "fica"}):
            e, t = A.environment(), A.environment(True)
        self.assertEqual(("ANTHROPIC_API_KEY" in e, "CLAUDECODE" in e, e["OUTRA"], "GIT_CONFIG_COUNT" in e, t["GIT_CONFIG_COUNT"]), (False, False, "fica", False, "5"))

    def test_o_texto_simples(self):
        self.assertEqual(A.simple("## Pronto\n**Mudei** [a.py](file:///C:/x/a.py) e `b.py`, veja [o guia](https://exemplo.com/a).\n```py\nx = 1\n```"), "*Pronto*\n*Mudei* a.py e b.py, veja o guia (https://exemplo.com/a).\nx = 1")
        self.assertEqual(A.simple(None), "")

    def test_os_limites(self):
        ts = 4070908800
        def said(**r):
            return A.claude_limits({"response": {"subtype": "success", "response": {"rate_limits_available": True, **r}}})
        self.assertEqual(said(rate_limits={"five_hour": {"utilization": 5, "resets_at": ts}, "seven_day": {"utilization": 20.4, "resets_at": None}, "seven_day_opus": {"utilization": 90}}), {"5h": {"resta": 95, "volta": ts}, "semana": {"resta": 80, "volta": 0}})
        self.assertEqual((said(rate_limits=None), said(rate_limits={}, rate_limits_available=False)), ({}, {}), "a conta não tem cota")
        for strange in (None, {}, {"response": {"subtype": "error", "error": "Unsupported"}}, {"response": {"subtype": "success", "response": {"result": "Current session: 12% used"}}}):
            self.assertIsNone(A.claude_limits(strange), "sem os campos, não adivinha")
        self.assertEqual((said(rate_limits={"limits": [{"percent": 3}]}), said(rate_limits={"five_hour": {"utilization": "5%"}})), (None, None))
        self.assertEqual((A.agy_limits("x"), A.agy_limits('{"command": {"data": {"groups": []}}}'), A.codex_limits(None), A.codex_limits({"error": {}}), A.codex_limits({"result": {"rateLimits": {"primary": {"used": 3}}}})), (None,) * 5)
        self.assertEqual(A.codex_limits({"result": {"rateLimits": None}}), {})
        both = A.event_limit({"rate_limit_info": {"status": "allowed", "rateLimitType": "five_hour", "unifiedWindows": {"five_hour": {"utilization": 0.4, "resetsAt": ts}, "seven_day": {"utilization": 0.01, "resetsAt": ts}, "outra": 3}}})
        self.assertEqual(both, {"5h": {"resta": 60, "volta": ts}, "semana": {"resta": 99, "volta": ts}})
        ev = lambda **i: A.event_limit({"rate_limit_info": i})
        self.assertEqual((ev(status="rejected", rateLimitType="seven_day"), ev(status="allowed", rateLimitType="five_hour"), ev(utilization=80, rateLimitType="five_hour"), ev(utilization=0.5, rateLimitType="overage")),
                         ({"semana": {"resta": 0, "volta": 0}}, {}, {"5h": {"resta": 20, "volta": 0}}, {}))
        self.assertEqual((A._dialog("", time.time() + 3600), A._dialog("", time.time() + 90000), A._dialog("", 0), A._time("x"), A._time(ts * 1000), A._time(0)), ("5h", "semana", "", 0, ts, 0))

    def test_os_passos(self):
        c = lambda n, **a: A.claude_step(n, a)
        self.assertEqual([c("Write", file_path=r"C:\x\a.py"), c("Grep", pattern="x"), c("WebSearch", query="y"), c("Task", description="z"), c("Outra"), c("TodoWrite")], ["Mudou a.py", "Procurou x", "Pesquisou y", "Dividiu o trabalho: z", "Usou Outra", ""])


class TheRequests(Workshop):
    def runs(self, program, text, aj=None, **k):
        aj = aj or self.helper()
        aj.start(dict({"id": f"p{len(aj.events)}", "programa": program, "projeto": self.store_id(aj), "texto": text, "conversa": "v1", "continua": False, "enviar": False}, **k))
        list(aj.run_list.values())[-1].join(60)
        return aj, aj.events[-1], [e["texto"] for e in aj.events if e["t"] == "passo"]

    def test_o_claude_code(self):
        aj, end, steps = self.runs("claude", "Corrige o total")
        cmd = next(c for c in self.cmds if c[0] == "faz: claude")
        self.assertEqual((cmd[cmd.index("--permission-mode") + 1], cmd[cmd.index("--permission-prompt-tool") + 1]), ("default", "stdio"))
        self.assertLessEqual({"Bash", "PowerShell", "Edit", "Write", "mcp__*"}, set(json.loads(cmd[cmd.index("--settings") + 1])["permissions"]["ask"]))
        self.assertEqual((end["t"], end["texto"], end["erro"], end["parou"], end["enviar"]), ("fim", "Pronto, os testes passaram.", "", False, [{"repo": "Loja", "n": 1}]))
        self.assertEqual(end["mudou"], [{"nome": "carrinho.js", "mais": 2, "menos": 1}])
        self.assertIn("+total = soma", end["dif"])
        self.assertEqual(steps, ["Leu carrinho.js", "Mudou carrinho.js", "Rodou: npm test"])
        self.assertEqual([e["texto"] for e in aj.events if e["t"] == "fala"], ["Vou olhar o total."])
        self.assertEqual(self.runs("claude", "de novo", aj, id="x2", continua=True)[1]["texto"], "Retomei s-1")
        self.assertEqual(A.Helper(aj.conf).sessions, {"v1": "s-1"}, "guardada para depois de reiniciar")

    def test_o_sim_e_o_nao(self):
        for yes, came in ((True, "allow"), (False, "deny")):
            aj = self.helper()
            aj.start({"id": "p1", "programa": "claude", "projeto": self.store_id(aj), "texto": "Envia isso", "conversa": "v"})
            c = aj.run_list["p1"]
            self.until(lambda: any(e["t"] == "pede" for e in aj.events))
            p = next(e for e in aj.events if e["t"] == "pede")
            self.assertEqual((p["motivo"], p["comando"]), ("enviar para o GitHub", "git push"))
            c.answer("outra", True)
            c.answer(p["k"], yes)
            c.join(30)
            self.assertEqual((aj.events[-1]["texto"], [e["sim"] for e in aj.events if e["t"] == "respondida"]), ("Pronto, os testes passaram. " + came, [yes]))
        self.assertEqual(self.runs("claude", "x", enviar=True)[1]["texto"], "Pronto, os testes passaram. allow", "o Sim do fim já vale para o push")
        self.assertEqual(c.can({"tool_name": "AskUserQuestion"})["behavior"], "deny")

    def test_a_request_from_a_newer_claude_code(self):
        aj, end, steps = self.runs("claude", "faz algo estranho")
        self.assertEqual(end["texto"], "error deny", "nada fica esperando, e nada passa sem ser entendido")
        self.assertIn("Recusou Teleport: o ajudante não sabe o que ela faz", steps)
        self.assertEqual(next(iter(aj.run_list.values())).can({"tool_name": "Bash", "input": ["rm"]})["behavior"], "deny")

    def until(self, f, sec=30):
        end = time.monotonic() + sec
        while not f():
            self.assertLess(time.monotonic(), end, "demorou demais")
            time.sleep(0.02)

    def test_parar_e_o_que_da_errado(self):
        aj = self.helper()
        aj.start({"id": "p1", "programa": "claude", "projeto": self.store_id(aj), "texto": "demora"})
        c = aj.run_list["p1"]
        self.until(lambda: any(e["t"] == "fala" for e in aj.events))
        c.stop()
        c.join(30)
        self.assertEqual((aj.events[-1]["parou"], aj.events[-1]["erro"], c.ask("x", "y")), (True, "", False))
        self.assertIn("claude auth login", self.runs("claude", "sem conta")[1]["erro"])
        self.assertEqual(self.runs("claude", "cai")[1]["erro"], "O Claude Code parou: quebrou aqui")
        self.assertEqual(self.runs("agy", "cai")[1]["erro"], "O Antigravity parou: sem rede")
        self.assertEqual(self.runs("codex", "cai")[1]["erro"], "O Codex parou: sem limite")
        self.assertIn("não está mais liberada", self.loose(projeto="outro"))
        aj = self.helper()
        aj.exe = lambda p: ""
        aj.start({"id": "p1", "programa": "codex", "projeto": self.store_id(aj), "texto": "x"})
        aj.start({"id": "p1", "programa": "codex"})
        aj.start({"id": "p2", "programa": "outro"})
        self.assertEqual([e["erro"] for e in aj.events], ["O Codex não está instalado neste computador."])
        with mock.patch.object(A, "photo", side_effect=OSError):
            self.assertEqual(self.runs("agy", "x")[1]["erro"], "O ajudante falhou: OSError.")

    def loose(self, **k):
        aj = self.helper()
        aj.start(dict({"id": "p", "programa": "claude", "texto": "x"}, **k))
        return aj.events[-1]["erro"]

    def test_o_antigravity_e_o_codex(self):
        aj, end, steps = self.runs("agy", "Corrige")
        self.assertEqual((end["texto"], end["enviar"]), ("Pronto. bloqueado", [{"repo": "Loja", "n": 1}]))
        self.assertEqual(steps, ["Mudou carrinho.js", "Não deu: rodou: npm test", "Leu a.js", "Procurou total", "Usou outra"])
        self.assertEqual(self.runs("agy", "mais", aj, id="b", continua=True)[1]["texto"], "Retomei bloqueado")
        self.assertIn("sem alguém no computador: ler /fora", self.runs("agy", "calado negado")[1]["texto"])
        self.assertEqual(self.runs("agy", "calado")[1]["texto"], "Terminou, sem dizer nada.")
        aj, end, steps = self.runs("codex", "Corrige solto")
        self.assertEqual((end["texto"], steps, end["enviar"]), ("Pronto.", ["Rodou: npm test", "Mudou carrinho.js"], []))
        self.assertEqual(self.runs("codex", "x", aj, id="b", continua=True)[1]["texto"], "Retomei")

    def test_o_envio_do_ajudante(self):
        aj, end, _ = self.runs("codex", "Corrige")
        end = self.runs("codex", "", aj, id="e", enviar=True)[1]
        self.assertEqual((end["texto"], end["enviar"], self.git(self.remote, "log", "--format=%s", "-1", "main")), ("Enviado: Loja.", [], "Corrige o total"))
        self.assertEqual(self.runs("agy", "", aj, id="e2", enviar=True)[1]["texto"], "Não havia nada para enviar.")
        # o projeto que publica pelo ramo «pronto»
        os.makedirs(os.path.join(self.store, ".github", "workflows"))
        self.writes_text(os.path.join(self.store, ".github", "workflows"), "p.yml", "on:\n  push:\n    branches: [pronto]\n")
        self.git(self.store, "add", "-A")
        self.git(self.store, "commit", "-qm", "Fluxo")
        self.assertEqual(self.runs("codex", "", aj, id="e3", enviar=True)[1]["texto"], "Enviado: Loja.")
        self.assertEqual(self.git(self.remote, "log", "--format=%s", "-1", "pronto"), "Fluxo")
        shutil.rmtree(self.remote, onerror=lambda f, p, e: (os.chmod(p, 0o700), f(p)))
        self.assertIn("O GitHub não aceitou Loja", self.runs("codex", "", aj, id="e4", enviar=True)[1]["erro"])
        self.git(self.store, "remote", "set-url", "origin", "https://exemplo.invalid/a.git")
        self.assertIn("espera-o-sim", A.git(self.store, "push", environment=A.environment(True))[1], "o push do Antigravity e do Codex não sai")

    def test_a_foto_e_a_diferenca(self):
        self.writes_text(self.store, "carrinho.js", "total = 1\n")
        self.writes_text(self.store, "velho.txt", "já estava\n")
        os.makedirs(os.path.join(self.root, "Vazio"))
        self.git(self.root, "init", "-q", "Vazio")
        before = A.photo(self.root)
        self.assertEqual({os.path.basename(r): a["head"] == A.BLANK for r, a in before.items()}, {"Loja": False, "Vazio": True})
        self.assertEqual(A.changed(self.root, before), ([], ""), "o que já estava mudado não conta")
        self.writes_text(self.store, "novo.txt", "um\ndois\n")
        with open(os.path.join(self.store, "foto.bin"), "wb") as f:
            f.write(b"\xff\xfe\x00")
        file_list, diff = A.changed(self.root, before)
        self.assertEqual([(a["nome"], a["mais"]) for a in file_list], [("Loja/foto.bin", 0), ("Loja/novo.txt", 2)])
        self.assertIn("+dois", diff)
        self.assertEqual((A.repositories(os.path.join(self.tmp, "nada")), A.to_be_sent(before)), ([], []))
        with mock.patch.object(A.subprocess, "run", side_effect=OSError):
            self.assertEqual(A.git(self.store, "status"), (1, "OSError"))


class TheComputer(Workshop):
    def test_os_programas(self):
        self.swap(A, "find", lambda p: "faz: " + p)
        c, g, x = (A.look_at(p) for p in ("claude", "agy", "codex"))
        self.assertEqual((c["versao"], c["logado"], c["limites"]["5h"]["resta"], c["limites"]["semana"]["resta"]), ("2.1.0", True, 62, 29))
        self.assertEqual((g["limites"]["5h"], g["limites"]["semana"]["resta"]), ({"resta": 100, "volta": 0}, 62))
        self.assertEqual((x["logado"], x["limites"]["5h"]["resta"], x["limites"]["semana"]["resta"]), (True, 90, 45))
        with mock.patch.object(A.subprocess, "Popen", side_effect=OSError):
            self.assertEqual((A.look_at("codex")["logado"], A._codex_limits("x"), A._claude_quota("x")), (False, None, None))
        with mock.patch.object(A, "_ask", lambda *a: None):  # não disse a cota de um jeito conhecido: em branco, com o aviso
            self.assertEqual((A.look_at("claude")["limites"], A.look_at("claude")["unread"], "unread" in c), ({}, True, False))
        with mock.patch.object(A, "find", lambda p: ""):
            self.assertEqual(A.look_at("codex"), {"tem": False})

    def test_achar(self):
        where = {"claude": ("herdado", None), "agy": ("sistema", "PASTA"), "codex": (None, None)}
        exe = lambda p, path=None: sys.executable if where[p][0] == ("herdado" if path is None else "sistema" if "PASTA" in path else None) else None
        with mock.patch.object(A.shutil, "which", exe), mock.patch.object(A, "_system_path", lambda: "PASTA"):
            self.assertEqual([A.find(p) for p in A.NAMES], [sys.executable, sys.executable, ""], "o PATH de agora do sistema vale também para o que foi instalado depois")
        with mock.patch.object(A, "WIN", False), mock.patch.object(A, "_exit_path", lambda cmd, *a: (0, "bem-vinda\n@@/usr/bin:/opt/bin@@\n", "")):
            self.assertEqual(A._system_path(), "/usr/bin:/opt/bin", "o que o terminal da pessoa escreve ao abrir não entra")
        with mock.patch.object(A, "WIN", False), mock.patch.object(A, "_exit_path", lambda cmd, *a: (1, "", "")):
            self.assertEqual(A._system_path(), "")
        self.assertTrue(A._system_path())

    def test_a_conta_dos_programas_no_fundo(self):
        times = []
        aj = self.helper(found=lambda p: times.append(p) or {"tem": p != "codex", "logado": True, "limites": {"5h": {"resta": 50, "volta": 0}} if len(times) < 4 else {}})
        for _ in range(2):
            aj.looked_at = 0
            aj.check_programs()
            while aj.looking:
                time.sleep(0.01)
        self.assertEqual((len(times), aj.programs["claude"]["limites"], aj.programs["codex"]), (6, {"5h": {"resta": 50, "volta": 0}}, {"tem": False, "logado": True, "limites": {}}))
        aj.check_programs()
        self.assertFalse(aj.looking, "leu há pouco")
        aj.look_at, aj.looked_at = (lambda p: {"tem": True, "logado": True, "limites": {}, "unread": True}), 0
        before = aj.programs["claude"]
        aj.check_programs()
        while aj.looking:
            time.sleep(0.01)
        self.assertEqual(aj.programs["claude"]["limites"], {}, "sem ler a de agora, a cota velha não fica na tela")
        aj.programs["claude"] = before
        aj.limits("claude", {"semana": {"resta": 7, "volta": 0}})
        aj.limits("outro", {"semana": {}})
        self.assertEqual(set(aj.programs["claude"]["limites"]), {"5h", "semana"})

    def test_os_projetos_e_a_fila_cheia(self):
        aj = self.helper()
        self.assertEqual(sorted(os.path.basename(c) for c in aj.projects().values()), ["Loja", "projetos"])
        aj.conf["pastas"] = [self.store, os.path.join(self.tmp, "sumiu")]
        self.assertEqual(list(aj.projects().values()), [self.store])
        aj.count("p", "pede", k="1")
        for i in range(3001):
            aj.count("p", "passo", texto=str(i))
        self.assertLess(len(aj.events), 3001)
        self.assertEqual((aj.events[0]["t"], aj.events[-1]["texto"]), ("pede", "3000"))

    def test_o_laco(self):
        aj, slept = self.helper(found=lambda p: {"tem": False}), []
        error = lambda c: urllib.error.HTTPError("x", c, "x", {}, io.BytesIO(b"{}"))
        with mock.patch.object(aj, "back", side_effect=[OSError(), error(500), None, error(401)]), contextlib.redirect_stdout(io.StringIO()) as o:
            aj.loop(slept.append)
        self.assertEqual(slept, [2, 4])
        for t in ("Sem falar com o CorrerIA (OSError)", "Voltou a falar", "não conhece mais este computador"):
            self.assertIn(t, o.getvalue())


class TheFirstTime(Workshop):
    def main(self, *args, responses=(), **swap):
        r = iter(responses)
        with contextlib.ExitStack() as battery, contextlib.redirect_stdout(io.StringIO()) as o:
            for k, v in swap.items():
                battery.enter_context(mock.patch.object(A, k, v))
            return A.main(list(args), lambda t: (print(t), next(r, ""))[1]), o.getvalue()

    def test_do_download_ao_fundo(self):
        open_items, real = [], A.subprocess.Popen
        self.swap(A.subprocess, "Popen", lambda cmd, *a, **k: open_items.append(cmd) if "--fundo" in cmd else real(cmd, *a, **k))
        self.swap(A, "open_with_windows", lambda file: open_items.append(file) or True)
        turns_on = lambda e, c: {"endereco": e, "id": "a" * 12, "chave": "b" * 64, "nome": "PC", "pastas": []}
        with mock.patch.dict(sys.modules, {"tkinter": None}):
            r, o = self.main(responses=[os.path.join(self.root, "nao-existe"), "s", self.root, "n"], CODE="abc", ADDRESS="http://x:8443", enable=turns_on)
        self.assertEqual(r, 0, o)
        with open(os.path.join(A.HOME, "config.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["pastas"], [self.root])
        with open(os.path.join(A.HOME, "ajudante.py"), encoding="utf-8") as f:
            self.assertIn('\nCODE = ""', f.read())
        self.assertEqual(open_items[-1][1:], [os.path.join(A.HOME, "ajudante.py"), "--fundo"])
        # o mesmo arquivo outra vez: o código não vale mais, e o computador segue ligado
        def used(*a):
            raise urllib.error.HTTPError("x", 403, "x", {}, None)
        self.assertEqual(self.main(CODE="abc", ADDRESS="http://x", enable=used)[0], 0)
        self.assertEqual(self.main("--desligar")[0], 0)
        self.assertFalse(os.path.exists(os.path.join(A.HOME, "config.json")))
        r, o = self.main(CODE="abc", ADDRESS="http://x", enable=used)
        self.assertEqual((r, "15 minutos" in o), (1, True))
        r, o = self.main(CODE="abc", ADDRESS="http://x", enable=mock.Mock(side_effect=OSError))
        self.assertEqual((r, "Não achei o CorrerIA em http://x" in o), (1, True))
        self.assertEqual(self.main()[0], 1)
        with mock.patch.dict(sys.modules, {"tkinter": None}):
            self.assertEqual(self.main(responses=["", "n"], CODE="abc", ADDRESS="http://x", enable=turns_on)[0], 1)

    def test_a_janela_das_pastas(self):
        tk = mock.MagicMock()
        tk.filedialog.askdirectory.side_effect = [self.root, self.store]
        r = iter(["s", "n"])
        with mock.patch.dict(sys.modules, {"tkinter": tk, "tkinter.filedialog": tk.filedialog}), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(A.choose_folders(lambda t: next(r)), [self.root, self.store])

    def test_no_fundo_um_so(self):
        A.write(os.path.join(A.HOME, "config.json"), {"endereco": "http://x", "id": "a" * 12, "chave": "ab" * 32, "pastas": []})
        with mock.patch.object(A.Helper, "loop", lambda s: None):
            self.assertEqual(self.main("--fundo")[0], 0)
            with A.alone():
                with mock.patch.object(A, "note_down") as did_note:
                    self.assertEqual(self.main("--fundo")[0], 0)
                did_note.assert_not_called()  # o segundo sai sem ligar

    def test_o_atalho(self):
        with mock.patch.object(A.subprocess, "run", return_value=mock.Mock(returncode=0)) as r, mock.patch.dict(os.environ, {"APPDATA": "C:/x's"}):
            self.assertTrue(A.open_with_windows("C:/a.py"))
        self.assertIn("x''s", r.call_args[0][0][-1])

    def test_o_registro(self):
        os.makedirs(A.HOME)
        self.writes_text(A.HOME, "registro.txt", "x" * 500_001)
        with mock.patch("builtins.print", side_effect=OSError):
            A.note_down("Oi")
        self.assertTrue(os.path.exists(os.path.join(A.HOME, "registro.txt.antes")))
        with mock.patch.object(A, "HOME", os.path.join(self.tmp, "nao", "existe")), contextlib.redirect_stdout(io.StringIO()):
            A.note_down("Sem pasta")

    def test_matar(self):
        p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], **A.NO_DIALOG)
        A.kill(p)
        p.wait(20)
        A.kill(p)
        q = mock.Mock(poll=lambda: None, pid=1)
        with mock.patch.object(A.subprocess, "run", side_effect=OSError), mock.patch.object(A.os, "killpg", side_effect=OSError, create=True):
            A.kill(q)
        q.kill.assert_called_once()
