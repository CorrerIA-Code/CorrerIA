"""O ajudante do Programar, no limite: a cota na divisa de 5 horas, a fila cheia, a conversa assinada com o CorrerIA e o relógio errado. Computador e CorrerIA de mentira."""
import contextlib
import hashlib
import hmac
import io
import json
import os
import subprocess
import sys
import unittest
import unittest.mock as mock
import urllib.error

from integrations import coding_helper as A
from tests.base import temp_folder

KEY, NOW = "ab" * 32, 1_800_000_000.0


def signed(*parts):
    """A assinatura, feita à mão: HMAC-SHA256 das partes, uma por linha."""
    return hmac.new(bytes.fromhex(KEY), b"\n".join(p if isinstance(p, bytes) else str(p).encode() for p in parts), hashlib.sha256).hexdigest()


class TheQuota(unittest.TestCase):
    def test_five_hours_or_the_week(self):
        """Sem nome, o que volta em até 5 horas (e um minuto de folga) é o de 5 horas."""
        with mock.patch.object(A.time, "time", lambda: NOW):
            self.assertEqual([A._dialog("", NOW + s) for s in (60, 18060, 18061, 90000)], ["5h", "5h", "semana", "semana"])
            self.assertEqual(A._dialog("", 0), "")
        window = lambda m: list(A.codex_limits({"result": {"rateLimits": {"primary": {"usedPercent": 30, "windowDurationMins": m}}}}))  # noqa: E731
        self.assertEqual([window(m) for m in (300, 600, 601, 10080)], [["5h"], ["5h"], ["semana"], ["semana"]])

    def test_how_much_is_left(self):
        """No meio da conversa o usado vai de 0 a 1; o que passa de 1 já é a porcentagem."""
        left = lambda u: A.event_limit({"rate_limit_info": {"rateLimitType": "five_hour", "utilization": u}})["5h"]["resta"]  # noqa: E731
        self.assertEqual([left(u) for u in (0, .25, 1, 2, 40)], [100, 75, 0, 98, 60])
        both = A.event_limit({"rate_limit_info": {"unifiedWindows": {"five_hour": {"utilization": .9}, "seven_day": {"utilization": .5}, "outra": 3}}})
        self.assertEqual({k: v["resta"] for k, v in both.items()}, {"5h": 10, "semana": 50})
        groups = {"command": {"data": {"groups": [{"buckets": [{"window": "opus", "remaining_fraction": .1}, {"window": "weekly", "remaining_fraction": .6}, {"window": "5h"}]}]}}}
        self.assertEqual({k: v["resta"] for k, v in A.agy_limits(json.dumps(groups)).items()}, {"semana": 60})

    def test_the_hour_in_seconds_or_in_thousandths(self):
        self.assertEqual([A._time(v) for v in (1_800_000_000, 1_800_000_000_000, 5, True)], [1_800_000_000, 1_800_000_000, 0, 0])

    def test_only_its_own_answer(self):
        """A resposta de outra pergunta do Claude Code não é a cota."""
        asked = []
        with mock.patch.object(A, "_ask", lambda cmd, messages, is_answer, *a: asked.append(is_answer)):
            A._claude_quota("claude")
        says = lambda t, i: asked[0]({"type": t, "response": {"request_id": i}})  # noqa: E731
        self.assertEqual([bool(says(*x)) for x in (("control_response", "cota"), ("control_response", "outra"), ("result", "cota"))], [True, False, False])

    def test_how_long_it_waits(self):
        self.assertEqual((A.YES_WAIT, A.MAX_TIME), (7200, 10800))


class TheComputer(unittest.TestCase):
    def setUp(self):
        self.folder = temp_folder()
        p = mock.patch.object(A, "HOME", os.path.join(self.folder, "casa"))
        p.start()
        self.addCleanup(p.stop)
        os.makedirs(A.HOME)

    def test_git_says(self):
        """Quando dá certo, só a resposta; quando falha, também o motivo."""
        for code, says in ((0, "feito"), (1, "feitonegado")):
            with mock.patch.object(A.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, code, b"feito", b"negado")):
                self.assertEqual(A.git(self.folder, "x"), (code, says))

    def test_the_repositories(self):
        for p in ("Loja/.git", "Fotos", "anotar"):
            os.makedirs(os.path.join(self.folder, p)) if p != "anotar" else open(os.path.join(self.folder, p), "w").close()
        self.assertEqual([os.path.basename(r) for r in A.repositories(self.folder)], ["Loja"])

    @unittest.skipIf(os.name == "nt", "no Windows, o caminho vem do registro dele")
    def test_the_path_of_the_shell(self):
        ran = []
        with mock.patch.object(A, "_exit_path", lambda cmd, *a: ran.append(cmd[0]) or (0, "x\n@@/opt/a:/opt/b@@\n", "")):
            for shell in ("/bin/zsh", ""):
                with mock.patch.dict(os.environ, {"SHELL": shell}):
                    self.assertEqual(A._system_path(), "/opt/a:/opt/b")
        self.assertEqual(ran, ["/bin/zsh", "/bin/sh"])

    def test_the_folder_of_a_command(self):
        ran = []
        with mock.patch.object(A.subprocess, "run", lambda cmd, **k: ran.append(k["cwd"]) or subprocess.CompletedProcess(cmd, 0, b"", b"")):
            A._exit_path(["x"], folder=self.folder)
            A._exit_path(["x"])
        self.assertEqual(ran, [self.folder, A.HOME_OR_TMP()])

    def test_the_log_starts_again_when_it_is_big(self):
        file = os.path.join(A.HOME, "registro.txt")
        with contextlib.redirect_stdout(io.StringIO()):
            A.note_down("primeira")
            self.assertTrue(os.path.exists(file))
            for size, old in ((500_000, False), (500_001, True)):
                with open(file, "w", encoding="utf-8") as f:
                    f.write("x" * size)
                A.note_down("outra")
                self.assertEqual(os.path.exists(file + ".antes"), old)

    def test_the_folders_that_were_chosen(self):
        """A que não existe não conta; «sem uma pasta» só aparece enquanto não há nenhuma."""
        def choose(*answers):
            r = iter(answers)
            with mock.patch.dict(sys.modules, {"tkinter": None}), contextlib.redirect_stdout(io.StringIO()) as out:
                return A.choose_folders(lambda t: next(r)), "Sem uma pasta" in out.getvalue()
        other, mine = temp_folder(), os.path.abspath(self.folder)
        self.assertEqual(choose(self.folder, "s", other, "n"), ([mine, os.path.abspath(other)], False))
        self.assertEqual(choose(self.folder, "s", "", "n"), ([mine], False))
        self.assertEqual(choose("", "s", self.folder, "n"), ([mine], True))

    def test_downloaded_again(self):
        """Quem baixa o ajudante de novo não escolhe as pastas outra vez."""
        new = {"endereco": "http://x:8443", "id": "a" * 12, "chave": KEY, "nome": "PC", "pastas": []}
        A.write(os.path.join(A.HOME, "config.json"), {**new, "chave": "00", "pastas": [self.folder]})
        with mock.patch.object(A, "CODE", "abc"), mock.patch.object(A, "ADDRESS", "http://x:8443"), mock.patch.object(A, "enable", lambda *a: dict(new)), mock.patch.object(A, "open_with_windows", lambda f: True), \
                mock.patch.object(A.subprocess, "Popen", mock.Mock()), mock.patch.object(A, "choose_folders", mock.Mock(return_value=[])), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(A.main([], lambda t: ""), 0)
        with open(os.path.join(A.HOME, "config.json"), encoding="utf-8") as f:
            kept = json.load(f)
        self.assertEqual((kept["pastas"], kept["chave"]), ([self.folder], KEY))


class TheRequest(unittest.TestCase):
    def run_it(self, program, rows, **p):
        told = []
        aj = mock.Mock(count=lambda i, kind, **d: told.append((kind, d)), session=lambda p: "s1")
        run = A.Run(aj, {"id": 7, "programa": program, "texto": "Arrume", **p}, "/projetos/Loja", program)
        run.proc = mock.Mock()
        run.open_ = lambda *a: iter(rows)
        return run, told

    def test_what_it_says_on_the_way(self):
        run, told = self.run_it("claude", [{"type": "assistant", "message": {"content": [{"type": "text", "text": "  "}, {"type": "thinking", "text": "hum"}, {"type": "text", "text": "Achei"}]}},
                                           {"type": "result", "subtype": "success", "result": "Pronto"}])
        self.assertEqual(run.claude(), ("Pronto", ""))
        self.assertEqual([d["texto"] for k, d in told if k == "fala"], ["Achei"])

    def test_a_step_counts_when_it_ends(self):
        step = lambda state, kind="tool": {"step_update": {"step_type": kind, "state": state, "tool_info": {"name": "run_command", "parameters": {"CommandLine": "npm test"}}}}  # noqa: E731
        run, told = self.run_it("agy", [step("RUNNING"), step("DONE"), step("DONE", "thinking"), {"result": {"status": "SUCCESS", "response": "Feito"}}])
        with mock.patch.object(A, "agy_step", lambda t: "Rodou: npm test"):
            self.assertEqual(run.agy(), ("Feito", ""))
        self.assertEqual([d["texto"] for k, d in told], ["Rodou: npm test"])

    def test_why_codex_stopped(self):
        for m, says in (({"type": "error", "message": "acabou a cota"}, "acabou a cota"), ({"type": "turn.failed", "error": {"message": "caiu"}}, "caiu"), ({"type": "error"}, "sem dizer o motivo")):
            self.assertEqual(self.run_it("codex", [m])[0].codex(), ("", f"O Codex parou: {says}"))

    def test_what_is_left_to_send(self):
        """Só o pedido que acabou bem propõe enviar; o que falhou e o próprio envio, não."""
        for p, result, n in (({}, ("Feito", ""), 1), ({}, ("", "caiu"), 0), ({"enviar": True}, ("Enviado", ""), 0)):
            run, told = self.run_it("codex", [], **p)
            run.codex = run.submission = lambda result=result: result
            with mock.patch.object(A, "photo", lambda f: {"/projetos/Loja": {"head": "a"}}), mock.patch.object(A, "changed", lambda *a: ([], "")), mock.patch.object(A, "to_be_sent", lambda b: [("/projetos/Loja", 2)]), mock.patch.object(A, "kill", lambda p: None):
                run.run()
            self.assertEqual(told[-1][1]["enviar"], [{"repo": "Loja", "n": 2}] * n)


class TheConversation(unittest.TestCase):
    """O que o ajudante manda ao CorrerIA e o que aceita de volta."""

    def setUp(self):
        self.time, self.sent, self.answer, self.looks = [NOW], [], {}, []
        for thing, name, new in ((A.time, "time", lambda: self.time[0]), (A.urllib.request, "urlopen", self.urlopen), (A.threading, "Thread", self.thread), (A, "HOME", temp_folder())):
            p = mock.patch.object(thing, name, new)
            p.start()
            self.addCleanup(p.stop)
        self.h = A.Helper({"endereco": "http://x:8443", "id": "m1", "chave": KEY, "pastas": []}, found=lambda p: {"tem": False})

    def thread(self, target, **k):
        self.looks.append(target)
        return mock.Mock()

    def urlopen(self, req, timeout):
        """O CorrerIA de mentira: confere a assinatura à mão e assina a resposta."""
        machine, n, sig = req.get_header("X-ajudante").split(".")
        self.assertEqual((machine, sig), ("m1", signed("pedido", "vez", n, req.data)))
        self.sent.append((int(n), timeout, json.loads(req.data)))
        if isinstance(self.answer, Exception):
            raise self.answer
        body = json.dumps(self.answer).encode()
        resp = mock.MagicMock(read=lambda *a: body, headers={"X-Ajudante": signed("resposta", "vez", n, body)})
        resp.__enter__.return_value = resp
        return resp

    def events(self, n, kind="passo"):
        for _ in range(n):
            self.h.count(7, kind)

    def test_signed_with_the_hour(self):
        self.answer = {"ok": 1}
        self.assertEqual(self.h.ask_for("vez", {}, 25), {"ok": 1})
        self.assertEqual(self.sent[0][:2], (1_800_000_000_000, 55), "o milésimo de agora; espera os 25 segundos e mais 30 de folga")

    def test_an_answer_that_is_not_signed(self):
        for sig in ("", "0" * 64, None):
            resp = mock.MagicMock(read=lambda *a: b"{}", headers={"X-Ajudante": sig} if sig is not None else {})
            resp.__enter__.return_value = resp
            with mock.patch.object(A.urllib.request, "urlopen", lambda *a, **k: resp), self.assertRaisesRegex(ValueError, "não é do CorrerIA"):
                self.h.ask_for("vez", {})

    def test_the_wrong_clock(self):
        """O CorrerIA diz a hora dele (409): o pedido seguinte já vai com ela; outro erro não mexe no relógio."""
        def refuse(code, body):
            self.answer = urllib.error.HTTPError("x", code, "x", {}, io.BytesIO(json.dumps(body).encode()))
            with self.assertRaises(urllib.error.HTTPError):
                self.h.ask_for("vez", {})
        refuse(403, {"agora": 5})
        refuse(409, {})
        self.assertEqual(self.h.adjustment, 0)
        refuse(409, {"agora": 1_800_000_060_000})
        self.answer = {}
        self.h.ask_for("vez", {})
        self.assertEqual(self.sent[-1][0], 1_800_000_060_000)

    def test_how_long_the_answer_waits(self):
        """Parado, segura 25 segundos; com um pedido andando ou lendo os programas, 2; com mais de 200 eventos na fila, nada."""
        self.h.back()
        self.h.looking = True
        self.h.back()
        self.h.looking, self.h.run_list = False, {7: mock.Mock(is_alive=lambda: True)}
        self.h.back()
        self.events(200)
        self.h.back()
        self.events(201)
        self.h.back()
        self.assertEqual([(s[2]["espera"], s[1], len(s[2]["eventos"])) for s in self.sent], [(25, 55, 0), (2, 32, 0), (2, 32, 0), (2, 32, 200), (0, 30, 200)])
        self.assertEqual(len(self.h.events), 1, "o que foi saiu da fila, e o que não coube fica")

    def test_who_it_is(self):
        folder = temp_folder()
        os.makedirs(os.path.join(folder, ".git"))
        with mock.patch.object(A.platform, "node", lambda: "PC-DA-SALA"):
            self.h.conf["pastas"] = [folder + os.sep]
            self.h.back()
            self.h.conf["nome"] = "Notebook"
            self.h.back()
        self.assertEqual([s[2]["nome"] for s in self.sent], ["PC-DA-SALA", "Notebook"])
        self.assertEqual([p["nome"] for p in self.sent[0][2]["projetos"]], [os.path.basename(folder)])

    def test_a_request_that_ended(self):
        """Sai da lista só depois que o último evento dele foi entregue; aí os limites são lidos de novo."""
        self.h.run_list, self.h.looked_at = {7: mock.Mock(is_alive=lambda: False), 8: mock.Mock(is_alive=lambda: True)}, 55
        self.events(201)
        self.h.back()
        self.assertEqual((sorted(self.h.run_list), self.h.looked_at), ([7, 8], 55))
        self.h.back()
        self.assertEqual((sorted(self.h.run_list), self.h.looked_at), ([8], 0))

    def test_what_it_is_told_to_do(self):
        run = mock.Mock(is_alive=lambda: True)
        self.h.run_list, self.h.start = {7: run}, mock.Mock()
        self.answer = {"fazer": [{"id": 9}], "dizer": [{"id": 7, "k": "k1", "sim": True}, {"id": 1}], "parar": [7, 1]}
        self.h.back()
        self.h.start.assert_called_once_with({"id": 9})
        run.answer.assert_called_once_with("k1", True)
        self.assertEqual(self.looks, [run.stop])

    def test_the_long_queue(self):
        """Até 3 mil eventos ficam todos; depois saem os passos velhos, nunca o que decide."""
        self.events(1, "fim")
        self.events(2999)
        self.assertEqual(len(self.h.events), 3000)
        self.events(1)
        self.assertEqual(([e["t"] for e in self.h.events[:2]], len(self.h.events), self.h.events[-1]["n"]), (["fim", "passo"], 501, 3001))

    def test_the_programs_every_ten_minutes(self):
        self.h.looked_at = NOW - 600
        self.h.check_programs()
        self.assertEqual(len(self.looks), 0)
        self.h.looked_at = NOW - 601
        self.h.check_programs()
        self.assertEqual((len(self.looks), self.h.looking), (1, True))
        self.h.check_programs(now=True)
        self.assertEqual(len(self.looks), 1, "já está lendo")
        self.looks.pop()()
        self.h.check_programs(now=True)
        self.assertEqual(len(self.looks), 1)
