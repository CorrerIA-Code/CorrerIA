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

MENTIRA = r"""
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


class Oficina(unittest.TestCase):
    """Uma pasta com o projeto Loja (com o remoto dele, também de mentira) e os três programas."""

    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        fake = os.path.join(self.tmp, "mentira.py")
        with open(fake, "w", encoding="utf-8") as f:
            f.write(MENTIRA)
        real, self.cmds = subprocess.Popen, []

        def popen(cmd, *a, **k):
            self.cmds.append(cmd)
            return real([sys.executable, "-B", fake, cmd[0][5:], *cmd[1:]] if isinstance(cmd, list) and cmd[0].startswith("faz: ") else cmd, *a, **k)
        self.troca(A.subprocess, "Popen", popen)
        self.troca(A, "CASA", os.path.join(self.tmp, "casa"))
        cfg = os.path.join(self.tmp, "gitconfig")
        with open(cfg, "w", encoding="utf-8") as f:
            f.write("[user]\n name = Ana\n email = ana\n[init]\n defaultBranch = main\n[core]\n autocrlf = false\n")
        p = mock.patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": cfg, "GIT_CONFIG_NOSYSTEM": "1"})
        p.start()
        self.addCleanup(p.stop)
        self.raiz, self.loja, self.remoto = (os.path.join(self.tmp, *x) for x in (("projetos",), ("projetos", "Loja"), ("remoto.git",)))
        os.makedirs(self.loja)
        self.git(self.tmp, "init", "-q", "--bare", self.remoto)
        self.git(self.loja, "init", "-q")
        self.escreve(self.loja, "carrinho.js", "total = 0\n")
        self.git(self.loja, "add", "-A")
        self.git(self.loja, "commit", "-qm", "Começo")
        self.git(self.loja, "remote", "add", "origin", self.remoto)
        self.git(self.loja, "push", "-qu", "origin", "main")

    def troca(self, alvo, nome, v):
        p = mock.patch.object(alvo, nome, v)
        p.start()
        self.addCleanup(p.stop)

    def git(self, pasta, *a):
        c, o = A.git(pasta, *a)
        self.assertEqual(c, 0, o)
        return o

    @staticmethod
    def escreve(pasta, nome, t):
        with open(os.path.join(pasta, nome), "w", encoding="utf-8", newline="\n") as f:
            f.write(t)

    def ajudante(self, **k):
        return A.Ajudante({"endereco": "http://127.0.0.1:9", "id": "a" * 12, "chave": "ab" * 32, "nome": "PC do escritório", "pastas": [self.raiz]}, exe=lambda p: "faz: " + p, **k)

    def loja_id(self, aj):
        return next(i for i, c in aj.projetos().items() if c == self.loja)


class AsRegras(unittest.TestCase):
    P = os.path.join(os.path.abspath(os.sep), "proj")

    def test_o_que_espera_o_sim(self):
        q = lambda c, **k: (A.precisa_do_sim("Bash", {"command": c}, self.P, **k) or [None])[0]
        for motivo, cmds in {
            "enviar para o GitHub": ["git push", "git push origin main", "cd x && git -C y push", "git -c a.b=c push", "gh pr create", "gh workflow run x", "gh api -X DELETE a", "gh api repos/a -f x=1", "python nuvem.py a@b", "tools/publicar.sh"],
            "apagar": ["rm -rf dist", "ls; rm a", "Remove-Item -Recurse x", "python -c \"import shutil; shutil.rmtree('a')\"", "git reset --hard HEAD~1", "git clean -fd", "git branch -D x", "git checkout -- a", "find . -name x -delete", "git stash drop"],
            "publicar": ["npm publish", "docker push a/b", "curl -X POST http://a -d x", "Invoke-RestMethod http://a -Method Post", "ssh casa ls", "scp a b:", "vercel deploy"],
            "ler um arquivo protegido": ["cat ~/.ssh/id_ed25519", "cat .env", "type .env.local", "Get-Content $HOME\\.aws\\credentials", "grep KEY= .env", "cp \"C:\\Users\\x\\.netrc\" a", "source .env && npm start", "cat id_rsa"],
            "usar a internet": ["curl https://a.b/?x=1", "curl -s http://a.b | head", "wget a.b/c.zip", "iwr https://a.b -OutFile x", "cd x && irm https://a.b", "curl http://localhost.a.b/", "curl http://localhost:3000 https://a.b", "curl http://localhost:3000/$(git log)"],
            "mexer no computador": ["taskkill /F /IM x", "echo x | bash", "shutdown /s", "sudo ls", "reg add x", "iex $x", "powershell -enc AAAA"],
        }.items():
            for c in cmds:
                self.assertEqual(q(c), motivo, c)
        for c in ("npm test", "git status", "git commit -m 'remove o push'", "git log --oneline", "gh run list", "gh pr view 3", "gh api repos/a/b", "grep -rn 'rm' src", "tests/run.sh | tail -n 60", "git add -A", "npm run build",
                  "git pull --rebase", "echo format", "docker build .", "git stash", "gh auth status", "curl http://localhost:3000", "curl -s http://127.0.0.1:8099/api/x | head", "cp .env.exemplo a", "node -e 'process.env.X'", "grep -rn 'curl' src/a.py"):
            self.assertIsNone(q(c), c)
        self.assertIsNone(q("git push", enviar=True))
        self.assertEqual(q("git push && rm -rf x", enviar=True), "apagar")

    def test_os_arquivos(self):
        q = lambda n, **a: (A.precisa_do_sim(n, a, self.P) or [None])[0]
        self.assertIsNone(q("Write", file_path="a/b.py"))
        self.assertIsNone(q("Edit", file_path=os.path.join(self.P, "a.py")))
        for alvo in ("../x.py", os.path.join(self.P + "2", "a.py"), ".git/hooks/pre-commit", ".claude/settings.json"):
            self.assertEqual(q("Write", file_path=alvo), "mudar um arquivo fora do projeto", alvo)
        self.assertEqual(q("Read", file_path=".env"), "ler um arquivo protegido")
        self.assertIsNone(q("Read", file_path="a.py"))
        self.assertIsNone(q("Grep", pattern="x"))
        self.assertEqual(A.precisa_do_sim("mcp__banco__apagar", {"id": 1}, self.P), ("usar outro serviço", 'banco apagar {"id": 1}'))
        self.assertIsNone(q("WebSearch", query="x"))
        self.assertEqual((q("Monitor", command="git push"), q("ReadMcpResourceTool", uri="x")), ("enviar para o GitHub", "usar outro serviço"))

    def test_what_it_does_not_understand_is_refused(self):
        for tool, args in (("Teleport", {"to": "x"}), ("", {}), ("Bash", {}), ("Bash", {"cmd": "rm -rf ."}), ("Bash", {"command": ["rm", "-rf"]}), ("Write", {"path": "/etc/x"}), ("Read", {"file": ".env"}), ("NotebookEdit", {"file_path": "a"}), ("Monitor", {"ws": {}})):
            self.assertFalse(A.understands(tool, args), (tool, args))
        for tool, args in (("Bash", {"command": "ls"}), ("Edit", {"file_path": "a"}), ("WebSearch", {}), ("Agent", {}), ("mcp__banco__ver", {}), ("ListMcpResourcesTool", {}), ("Grep", {"pattern": "x"})):
            self.assertTrue(A.understands(tool, args), (tool, args))

    def test_sem_as_chaves(self):
        self.assertEqual(A.limpo("use ghp_" + "a" * 20 + " e senha=segredo123 fim"), "use •••• e senha=•••• fim")
        self.assertEqual((A.limpo("abc", 2), A.limpo(None)), ("a…", ""))
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "x", "CLAUDECODE": "1", "OUTRA": "fica"}):
            e, t = A.ambiente(), A.ambiente(True)
        self.assertEqual(("ANTHROPIC_API_KEY" in e, "CLAUDECODE" in e, e["OUTRA"], "GIT_CONFIG_COUNT" in e, t["GIT_CONFIG_COUNT"]), (False, False, "fica", False, "5"))

    def test_o_texto_simples(self):
        self.assertEqual(A.simples("## Pronto\n**Mudei** [a.py](file:///C:/x/a.py) e `b.py`, veja [o guia](https://exemplo.com/a).\n```py\nx = 1\n```"), "*Pronto*\n*Mudei* a.py e b.py, veja o guia (https://exemplo.com/a).\nx = 1")
        self.assertEqual(A.simples(None), "")

    def test_os_limites(self):
        ts = 4070908800
        def said(**r):
            return A.limites_do_claude({"response": {"subtype": "success", "response": {"rate_limits_available": True, **r}}})
        self.assertEqual(said(rate_limits={"five_hour": {"utilization": 5, "resets_at": ts}, "seven_day": {"utilization": 20.4, "resets_at": None}, "seven_day_opus": {"utilization": 90}}), {"5h": {"resta": 95, "volta": ts}, "semana": {"resta": 80, "volta": 0}})
        self.assertEqual((said(rate_limits=None), said(rate_limits={}, rate_limits_available=False)), ({}, {}), "a conta não tem cota")
        for strange in (None, {}, {"response": {"subtype": "error", "error": "Unsupported"}}, {"response": {"subtype": "success", "response": {"result": "Current session: 12% used"}}}):
            self.assertIsNone(A.limites_do_claude(strange), "sem os campos, não adivinha")
        self.assertEqual((said(rate_limits={"limits": [{"percent": 3}]}), said(rate_limits={"five_hour": {"utilization": "5%"}})), (None, None))
        self.assertEqual((A.limites_do_agy("x"), A.limites_do_agy('{"command": {"data": {"groups": []}}}'), A.limites_do_codex(None), A.limites_do_codex({"error": {}}), A.limites_do_codex({"result": {"rateLimits": {"primary": {"used": 3}}}})), (None,) * 5)
        self.assertEqual(A.limites_do_codex({"result": {"rateLimits": None}}), {})
        both = A.limite_do_evento({"rate_limit_info": {"status": "allowed", "rateLimitType": "five_hour", "unifiedWindows": {"five_hour": {"utilization": 0.4, "resetsAt": ts}, "seven_day": {"utilization": 0.01, "resetsAt": ts}, "outra": 3}}})
        self.assertEqual(both, {"5h": {"resta": 60, "volta": ts}, "semana": {"resta": 99, "volta": ts}})
        ev = lambda **i: A.limite_do_evento({"rate_limit_info": i})
        self.assertEqual((ev(status="rejected", rateLimitType="seven_day"), ev(status="allowed", rateLimitType="five_hour"), ev(utilization=80, rateLimitType="five_hour"), ev(utilization=0.5, rateLimitType="overage")),
                         ({"semana": {"resta": 0, "volta": 0}}, {}, {"5h": {"resta": 20, "volta": 0}}, {}))
        self.assertEqual((A._janela("", time.time() + 3600), A._janela("", time.time() + 90000), A._janela("", 0), A._hora("x"), A._hora(ts * 1000), A._hora(0)), ("5h", "semana", "", 0, ts, 0))

    def test_os_passos(self):
        c = lambda n, **a: A.passo_do_claude(n, a)
        self.assertEqual([c("Write", file_path=r"C:\x\a.py"), c("Grep", pattern="x"), c("WebSearch", query="y"), c("Task", description="z"), c("Outra"), c("TodoWrite")], ["Mudou a.py", "Procurou x", "Pesquisou y", "Dividiu o trabalho: z", "Usou Outra", ""])


class OsPedidos(Oficina):
    def roda(self, programa, texto, aj=None, **k):
        aj = aj or self.ajudante()
        aj.comecar(dict({"id": f"p{len(aj.eventos)}", "programa": programa, "projeto": self.loja_id(aj), "texto": texto, "conversa": "v1", "continua": False, "enviar": False}, **k))
        list(aj.corridas.values())[-1].join(60)
        return aj, aj.eventos[-1], [e["texto"] for e in aj.eventos if e["t"] == "passo"]

    def test_o_claude_code(self):
        aj, fim, passos = self.roda("claude", "Corrige o total")
        cmd = next(c for c in self.cmds if c[0] == "faz: claude")
        self.assertEqual((cmd[cmd.index("--permission-mode") + 1], cmd[cmd.index("--permission-prompt-tool") + 1]), ("default", "stdio"))
        self.assertLessEqual({"Bash", "PowerShell", "Edit", "Write", "mcp__*"}, set(json.loads(cmd[cmd.index("--settings") + 1])["permissions"]["ask"]))
        self.assertEqual((fim["t"], fim["texto"], fim["erro"], fim["parou"], fim["enviar"]), ("fim", "Pronto, os testes passaram.", "", False, [{"repo": "Loja", "n": 1}]))
        self.assertEqual(fim["mudou"], [{"nome": "carrinho.js", "mais": 2, "menos": 1}])
        self.assertIn("+total = soma", fim["dif"])
        self.assertEqual(passos, ["Leu carrinho.js", "Mudou carrinho.js", "Rodou: npm test"])
        self.assertEqual([e["texto"] for e in aj.eventos if e["t"] == "fala"], ["Vou olhar o total."])
        self.assertEqual(self.roda("claude", "de novo", aj, id="x2", continua=True)[1]["texto"], "Retomei s-1")
        self.assertEqual(A.Ajudante(aj.conf).sessoes, {"v1": "s-1"}, "guardada para depois de reiniciar")

    def test_o_sim_e_o_nao(self):
        for sim, veio in ((True, "allow"), (False, "deny")):
            aj = self.ajudante()
            aj.comecar({"id": "p1", "programa": "claude", "projeto": self.loja_id(aj), "texto": "Envia isso", "conversa": "v"})
            c = aj.corridas["p1"]
            self.ate(lambda: any(e["t"] == "pede" for e in aj.eventos))
            p = next(e for e in aj.eventos if e["t"] == "pede")
            self.assertEqual((p["motivo"], p["comando"]), ("enviar para o GitHub", "git push"))
            c.responder("outra", True)
            c.responder(p["k"], sim)
            c.join(30)
            self.assertEqual((aj.eventos[-1]["texto"], [e["sim"] for e in aj.eventos if e["t"] == "respondida"]), ("Pronto, os testes passaram. " + veio, [sim]))
        self.assertEqual(self.roda("claude", "x", enviar=True)[1]["texto"], "Pronto, os testes passaram. allow", "o Sim do fim já vale para o push")
        self.assertEqual(c.pode({"tool_name": "AskUserQuestion"})["behavior"], "deny")

    def test_a_request_from_a_newer_claude_code(self):
        aj, fim, passos = self.roda("claude", "faz algo estranho")
        self.assertEqual(fim["texto"], "error deny", "nada fica esperando, e nada passa sem ser entendido")
        self.assertIn("Recusou Teleport: o ajudante não sabe o que ela faz", passos)
        self.assertEqual(next(iter(aj.corridas.values())).pode({"tool_name": "Bash", "input": ["rm"]})["behavior"], "deny")

    def ate(self, f, seg=30):
        fim = time.monotonic() + seg
        while not f():
            self.assertLess(time.monotonic(), fim, "demorou demais")
            time.sleep(0.02)

    def test_parar_e_o_que_da_errado(self):
        aj = self.ajudante()
        aj.comecar({"id": "p1", "programa": "claude", "projeto": self.loja_id(aj), "texto": "demora"})
        c = aj.corridas["p1"]
        self.ate(lambda: any(e["t"] == "fala" for e in aj.eventos))
        c.parar()
        c.join(30)
        self.assertEqual((aj.eventos[-1]["parou"], aj.eventos[-1]["erro"], c.perguntar("x", "y")), (True, "", False))
        self.assertIn("claude auth login", self.roda("claude", "sem conta")[1]["erro"])
        self.assertEqual(self.roda("claude", "cai")[1]["erro"], "O Claude Code parou: quebrou aqui")
        self.assertEqual(self.roda("agy", "cai")[1]["erro"], "O Antigravity parou: sem rede")
        self.assertEqual(self.roda("codex", "cai")[1]["erro"], "O Codex parou: sem limite")
        self.assertIn("não está mais liberada", self.solto(projeto="outro"))
        aj = self.ajudante()
        aj.exe = lambda p: ""
        aj.comecar({"id": "p1", "programa": "codex", "projeto": self.loja_id(aj), "texto": "x"})
        aj.comecar({"id": "p1", "programa": "codex"})
        aj.comecar({"id": "p2", "programa": "outro"})
        self.assertEqual([e["erro"] for e in aj.eventos], ["O Codex não está instalado neste computador."])
        with mock.patch.object(A, "foto", side_effect=OSError):
            self.assertEqual(self.roda("agy", "x")[1]["erro"], "O ajudante falhou: OSError.")

    def solto(self, **k):
        aj = self.ajudante()
        aj.comecar(dict({"id": "p", "programa": "claude", "texto": "x"}, **k))
        return aj.eventos[-1]["erro"]

    def test_o_antigravity_e_o_codex(self):
        aj, fim, passos = self.roda("agy", "Corrige")
        self.assertEqual((fim["texto"], fim["enviar"]), ("Pronto. bloqueado", [{"repo": "Loja", "n": 1}]))
        self.assertEqual(passos, ["Mudou carrinho.js", "Não deu: rodou: npm test", "Leu a.js", "Procurou total", "Usou outra"])
        self.assertEqual(self.roda("agy", "mais", aj, id="b", continua=True)[1]["texto"], "Retomei bloqueado")
        self.assertIn("sem alguém no computador: ler /fora", self.roda("agy", "calado negado")[1]["texto"])
        self.assertEqual(self.roda("agy", "calado")[1]["texto"], "Terminou, sem dizer nada.")
        aj, fim, passos = self.roda("codex", "Corrige solto")
        self.assertEqual((fim["texto"], passos, fim["enviar"]), ("Pronto.", ["Rodou: npm test", "Mudou carrinho.js"], []))
        self.assertEqual(self.roda("codex", "x", aj, id="b", continua=True)[1]["texto"], "Retomei")

    def test_o_envio_do_ajudante(self):
        aj, fim, _ = self.roda("codex", "Corrige")
        fim = self.roda("codex", "", aj, id="e", enviar=True)[1]
        self.assertEqual((fim["texto"], fim["enviar"], self.git(self.remoto, "log", "--format=%s", "-1", "main")), ("Enviado: Loja.", [], "Corrige o total"))
        self.assertEqual(self.roda("agy", "", aj, id="e2", enviar=True)[1]["texto"], "Não havia nada para enviar.")
        # o projeto que publica pelo ramo «pronto»
        os.makedirs(os.path.join(self.loja, ".github", "workflows"))
        self.escreve(os.path.join(self.loja, ".github", "workflows"), "p.yml", "on:\n  push:\n    branches: [pronto]\n")
        self.git(self.loja, "add", "-A")
        self.git(self.loja, "commit", "-qm", "Fluxo")
        self.assertEqual(self.roda("codex", "", aj, id="e3", enviar=True)[1]["texto"], "Enviado: Loja.")
        self.assertEqual(self.git(self.remoto, "log", "--format=%s", "-1", "pronto"), "Fluxo")
        shutil.rmtree(self.remoto, onerror=lambda f, p, e: (os.chmod(p, 0o700), f(p)))
        self.assertIn("O GitHub não aceitou Loja", self.roda("codex", "", aj, id="e4", enviar=True)[1]["erro"])
        self.git(self.loja, "remote", "set-url", "origin", "https://exemplo.invalid/a.git")
        self.assertIn("espera-o-sim", A.git(self.loja, "push", ambiente=A.ambiente(True))[1], "o push do Antigravity e do Codex não sai")

    def test_a_foto_e_a_diferenca(self):
        self.escreve(self.loja, "carrinho.js", "total = 1\n")
        self.escreve(self.loja, "velho.txt", "já estava\n")
        os.makedirs(os.path.join(self.raiz, "Vazio"))
        self.git(self.raiz, "init", "-q", "Vazio")
        antes = A.foto(self.raiz)
        self.assertEqual({os.path.basename(r): a["head"] == A.VAZIA for r, a in antes.items()}, {"Loja": False, "Vazio": True})
        self.assertEqual(A.mudou(self.raiz, antes), ([], ""), "o que já estava mudado não conta")
        self.escreve(self.loja, "novo.txt", "um\ndois\n")
        with open(os.path.join(self.loja, "foto.bin"), "wb") as f:
            f.write(b"\xff\xfe\x00")
        arqs, dif = A.mudou(self.raiz, antes)
        self.assertEqual([(a["nome"], a["mais"]) for a in arqs], [("Loja/foto.bin", 0), ("Loja/novo.txt", 2)])
        self.assertIn("+dois", dif)
        self.assertEqual((A.repositorios(os.path.join(self.tmp, "nada")), A.por_enviar(antes)), ([], []))
        with mock.patch.object(A.subprocess, "run", side_effect=OSError):
            self.assertEqual(A.git(self.loja, "status"), (1, "OSError"))


class OComputador(Oficina):
    def test_os_programas(self):
        self.troca(A, "achar", lambda p: "faz: " + p)
        c, g, x = (A.olhar(p) for p in ("claude", "agy", "codex"))
        self.assertEqual((c["versao"], c["logado"], c["limites"]["5h"]["resta"], c["limites"]["semana"]["resta"]), ("2.1.0", True, 62, 29))
        self.assertEqual((g["limites"]["5h"], g["limites"]["semana"]["resta"]), ({"resta": 100, "volta": 0}, 62))
        self.assertEqual((x["logado"], x["limites"]["5h"]["resta"], x["limites"]["semana"]["resta"]), (True, 90, 45))
        with mock.patch.object(A.subprocess, "Popen", side_effect=OSError):
            self.assertEqual((A.olhar("codex")["logado"], A._codex_limites("x"), A._claude_quota("x")), (False, None, None))
        with mock.patch.object(A, "_ask", lambda *a: None):  # não disse a cota de um jeito conhecido: em branco, com o aviso
            self.assertEqual((A.olhar("claude")["limites"], A.olhar("claude")["unread"], "unread" in c), ({}, True, False))
        with mock.patch.object(A, "achar", lambda p: ""):
            self.assertEqual(A.olhar("codex"), {"tem": False})

    def test_achar(self):
        where = {"claude": ("herdado", None), "agy": ("sistema", "PASTA"), "codex": (None, None)}
        exe = lambda p, path=None: sys.executable if where[p][0] == ("herdado" if path is None else "sistema" if "PASTA" in path else None) else None
        with mock.patch.object(A.shutil, "which", exe), mock.patch.object(A, "_system_path", lambda: "PASTA"):
            self.assertEqual([A.achar(p) for p in A.NOMES], [sys.executable, sys.executable, ""], "o PATH de agora do sistema vale também para o que foi instalado depois")
        with mock.patch.object(A, "WIN", False), mock.patch.object(A, "_saida", lambda cmd, *a: (0, "bem-vinda\n@@/usr/bin:/opt/bin@@\n", "")):
            self.assertEqual(A._system_path(), "/usr/bin:/opt/bin", "o que o terminal da pessoa escreve ao abrir não entra")
        with mock.patch.object(A, "WIN", False), mock.patch.object(A, "_saida", lambda cmd, *a: (1, "", "")):
            self.assertEqual(A._system_path(), "")
        self.assertTrue(A._system_path())

    def test_a_conta_dos_programas_no_fundo(self):
        vezes = []
        aj = self.ajudante(achado=lambda p: vezes.append(p) or {"tem": p != "codex", "logado": True, "limites": {"5h": {"resta": 50, "volta": 0}} if len(vezes) < 4 else {}})
        for _ in range(2):
            aj.olhado = 0
            aj.conferir_programas()
            while aj.olhando:
                time.sleep(0.01)
        self.assertEqual((len(vezes), aj.programas["claude"]["limites"], aj.programas["codex"]), (6, {"5h": {"resta": 50, "volta": 0}}, {"tem": False, "logado": True, "limites": {}}))
        aj.conferir_programas()
        self.assertFalse(aj.olhando, "leu há pouco")
        aj.olhar, aj.olhado = (lambda p: {"tem": True, "logado": True, "limites": {}, "unread": True}), 0
        before = aj.programas["claude"]
        aj.conferir_programas()
        while aj.olhando:
            time.sleep(0.01)
        self.assertEqual(aj.programas["claude"]["limites"], {}, "sem ler a de agora, a cota velha não fica na tela")
        aj.programas["claude"] = before
        aj.limites("claude", {"semana": {"resta": 7, "volta": 0}})
        aj.limites("outro", {"semana": {}})
        self.assertEqual(set(aj.programas["claude"]["limites"]), {"5h", "semana"})

    def test_os_projetos_e_a_fila_cheia(self):
        aj = self.ajudante()
        self.assertEqual(sorted(os.path.basename(c) for c in aj.projetos().values()), ["Loja", "projetos"])
        aj.conf["pastas"] = [self.loja, os.path.join(self.tmp, "sumiu")]
        self.assertEqual(list(aj.projetos().values()), [self.loja])
        aj.contar("p", "pede", k="1")
        for i in range(3001):
            aj.contar("p", "passo", texto=str(i))
        self.assertLess(len(aj.eventos), 3001)
        self.assertEqual((aj.eventos[0]["t"], aj.eventos[-1]["texto"]), ("pede", "3000"))

    def test_o_laco(self):
        aj, dormiu = self.ajudante(achado=lambda p: {"tem": False}), []
        erro = lambda c: urllib.error.HTTPError("x", c, "x", {}, io.BytesIO(b"{}"))
        with mock.patch.object(aj, "volta", side_effect=[OSError(), erro(500), None, erro(401)]), contextlib.redirect_stdout(io.StringIO()) as o:
            aj.laco(dormiu.append)
        self.assertEqual(dormiu, [2, 4])
        for t in ("Sem falar com o CorrerIA (OSError)", "Voltou a falar", "não conhece mais este computador"):
            self.assertIn(t, o.getvalue())


class APrimeiraVez(Oficina):
    def principal(self, *args, respostas=(), **troca):
        r = iter(respostas)
        with contextlib.ExitStack() as pilha, contextlib.redirect_stdout(io.StringIO()) as o:
            for k, v in troca.items():
                pilha.enter_context(mock.patch.object(A, k, v))
            return A.principal(list(args), lambda t: (print(t), next(r, ""))[1]), o.getvalue()

    def test_do_download_ao_fundo(self):
        abertos, real = [], A.subprocess.Popen
        self.troca(A.subprocess, "Popen", lambda cmd, *a, **k: abertos.append(cmd) if "--fundo" in cmd else real(cmd, *a, **k))
        self.troca(A, "abrir_com_o_windows", lambda arq: abertos.append(arq) or True)
        liga = lambda e, c: {"endereco": e, "id": "a" * 12, "chave": "b" * 64, "nome": "PC", "pastas": []}
        with mock.patch.dict(sys.modules, {"tkinter": None}):
            r, o = self.principal(respostas=["C:/nao/existe", "s", self.raiz, "n"], CODIGO="abc", ENDERECO="http://x:8443", ligar=liga)
        self.assertEqual(r, 0, o)
        with open(os.path.join(A.CASA, "config.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["pastas"], [self.raiz])
        with open(os.path.join(A.CASA, "ajudante.py"), encoding="utf-8") as f:
            self.assertIn('\nCODIGO = ""', f.read())
        self.assertEqual(abertos[-1][1:], [os.path.join(A.CASA, "ajudante.py"), "--fundo"])
        # o mesmo arquivo outra vez: o código não vale mais, e o computador segue ligado
        def usado(*a):
            raise urllib.error.HTTPError("x", 403, "x", {}, None)
        self.assertEqual(self.principal(CODIGO="abc", ENDERECO="http://x", ligar=usado)[0], 0)
        self.assertEqual(self.principal("--desligar")[0], 0)
        self.assertFalse(os.path.exists(os.path.join(A.CASA, "config.json")))
        r, o = self.principal(CODIGO="abc", ENDERECO="http://x", ligar=usado)
        self.assertEqual((r, "15 minutos" in o), (1, True))
        r, o = self.principal(CODIGO="abc", ENDERECO="http://x", ligar=mock.Mock(side_effect=OSError))
        self.assertEqual((r, "Não achei o CorrerIA em http://x" in o), (1, True))
        self.assertEqual(self.principal()[0], 1)
        with mock.patch.dict(sys.modules, {"tkinter": None}):
            self.assertEqual(self.principal(respostas=["", "n"], CODIGO="abc", ENDERECO="http://x", ligar=liga)[0], 1)

    def test_a_janela_das_pastas(self):
        tk = mock.MagicMock()
        tk.filedialog.askdirectory.side_effect = [self.raiz, self.loja]
        r = iter(["s", "n"])
        with mock.patch.dict(sys.modules, {"tkinter": tk, "tkinter.filedialog": tk.filedialog}), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(A.escolher_pastas(lambda t: next(r)), [self.raiz, self.loja])

    def test_no_fundo_um_so(self):
        A.gravar(os.path.join(A.CASA, "config.json"), {"endereco": "http://x", "id": "a" * 12, "chave": "ab" * 32, "pastas": []})
        with mock.patch.object(A.Ajudante, "laco", lambda s: None):
            self.assertEqual(self.principal("--fundo")[0], 0)
            with A.sozinho():
                with mock.patch.object(A, "anotar") as anotou:
                    self.assertEqual(self.principal("--fundo")[0], 0)
                anotou.assert_not_called()  # o segundo sai sem ligar

    def test_o_atalho(self):
        with mock.patch.object(A.subprocess, "run", return_value=mock.Mock(returncode=0)) as r, mock.patch.dict(os.environ, {"APPDATA": "C:/x's"}):
            self.assertTrue(A.abrir_com_o_windows("C:/a.py"))
        self.assertIn("x''s", r.call_args[0][0][-1])

    def test_o_registro(self):
        os.makedirs(A.CASA)
        self.escreve(A.CASA, "registro.txt", "x" * 500_001)
        with mock.patch("builtins.print", side_effect=OSError):
            A.anotar("Oi")
        self.assertTrue(os.path.exists(os.path.join(A.CASA, "registro.txt.antes")))
        with mock.patch.object(A, "CASA", os.path.join(self.tmp, "nao", "existe")), contextlib.redirect_stdout(io.StringIO()):
            A.anotar("Sem pasta")

    def test_matar(self):
        p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], **A.SEM_JANELA)
        A.matar(p)
        p.wait(20)
        A.matar(p)
        q = mock.Mock(poll=lambda: None, pid=1)
        with mock.patch.object(A.subprocess, "run", side_effect=OSError), mock.patch.object(A.os, "killpg", side_effect=OSError, create=True):
            A.matar(q)
        q.kill.assert_called_once()
