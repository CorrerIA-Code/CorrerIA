"""A Memória da IA (ai_memory.py, igual nos apps em Python): uma lista só, da casa, na pasta share, que todo app lê e escreve."""
import contextlib
import inspect
import io
import json
import os
import shutil
import tempfile
import unittest
import unittest.mock as mock

from _boot import server as S

M = S.ai_memory
# o ai_memory.py é igual em vários apps: no mais novo, o motivo (o texto do programa) vai só para o Registro; no de antes, fica na frase
IN_REGISTRY = "Veja o motivo no Registro do módulo." in inspect.getsource(M)


class TestMemory(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.file = os.path.join(self.dir, "familia", "memoria_ia.json")
        M._STORED.clear()
        self.addCleanup(M._STORED.clear)

    def refusal(self, does, reason, verb_word="ler", end=" Nada mudou.", did="abri"):
        """A frase inteira que a pessoa lê, e onde o motivo ficou."""
        with contextlib.redirect_stdout(io.StringIO()) as log, self.assertRaises(M.MemoryFailure) as e:
            does()
        if IN_REGISTRY:
            self.assertEqual(str(e.exception), f"Não consegui {verb_word} a memória na pasta share.{end} Veja o motivo no Registro do módulo.")
            self.assertIn(f"[memória da IA] não {did} {self.file}: {reason}", log.getvalue())
        else:
            self.assertEqual(str(e.exception), f"Não consegui {verb_word} a memória na pasta share ({reason}).{end}")

    def test_guardar_ler_apagar_e_o_bloco_da_ia(self):
        self.assertEqual((M.read(self.file), M.to_the_ai(self.file)), ([], ""))
        item_list = M.remember("  Creme é   sempre Higiene ", "InventarIA", "Ana", self.file)
        self.assertEqual([(x["texto"], x["app"], x["quem"]) for x in item_list], [("Creme é sempre Higiene", "InventarIA", "Ana")])
        self.assertRegex(item_list[0]["id"], r"^[0-9a-f]{8}$")
        self.assertRegex(item_list[0]["em"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d{4}$")
        self.assertEqual(len(M.remember("creme é sempre higiene", "ResolvIA", file=self.file)), 1, "a mesma frase não entra duas vezes")
        M.remember("A feira é no sábado", "ResolvIA", file=self.file)
        with open(self.file, encoding="utf-8") as f:
            written = json.load(f)
        self.assertEqual((written["versao"], [x["app"] for x in written["lista"]], "quem" in written["lista"][1]), (1, ["InventarIA", "ResolvIA"], False))
        if os.name != "nt":  # o Windows não guarda o 600
            self.assertEqual(oct(os.stat(self.file).st_mode & 0o777), "0o600")
        self.assertEqual(M.to_the_ai(self.file), M.TITLE + "\n- Creme é sempre Higiene\n- A feira é no sábado")
        self.assertEqual([x["texto"] for x in M.forget(item_list[0]["id"], self.file)], ["A feira é no sábado"])
        self.assertEqual(len(M.forget("nao-existe", self.file)), 1)
        for bad in ("", " a ", None):
            with self.assertRaisesRegex(M.MemoryFailure, "Escreva o que é para lembrar"):
                M.remember(bad, "X", file=self.file)
        with mock.patch.object(M, "MAX_SENTENCES", 1), self.assertRaisesRegex(M.MemoryFailure, "A memória está cheia. Apague alguma frase."):
            M.remember("Mais uma coisa", "X", file=self.file)
        self.assertEqual(len(M.remember("x" * 5000, "X", file=self.file)[-1]["texto"]), 4000)
        for i in range(100):  # a 61ª era recusada
            M.remember(f"Frase inventada {i}", "X", file=self.file)
        self.assertEqual(M.read(self.file)[-1]["texto"], "Frase inventada 99")
        with self.assertRaisesRegex(M.MemoryFailure, "está cheia"):
            for i in range(20):
                M.remember(f"{i}" + "y" * 3990, "X", file=self.file)

    def test_outro_app_escreveu_e_o_arquivo_estragado(self):
        M.remember("A feira é no sábado", "ResolvIA", file=self.file)
        # outro app (outro processo) grava por fora: quem lê vê em até 30 segundos; quem escreve lê de novo antes
        with open(self.file, "w", encoding="utf-8") as f:
            json.dump({"versao": 1, "lista": [{"id": "a1", "texto": "O lixo sai na terça", "app": "CronologIA"}, "x", {"texto": "ab"}, {"id": "a2", "texto": "o lixo sai na TERÇA"}]}, f)
        now = M._STORED[self.file][0]
        self.assertEqual([x["texto"] for x in M.read(self.file, now + 5)], ["A feira é no sábado"], "ainda o que estava guardado")
        self.assertEqual([x["texto"] for x in M.read(self.file, now + 40)], ["O lixo sai na terça"], "relido: só as frases que valem, sem a repetida")
        self.assertEqual([x["texto"] for x in M.remember("Creme é Higiene", "InventarIA", file=self.file)], ["O lixo sai na terça", "Creme é Higiene"])
        M._STORED.clear()
        with open(self.file, "w", encoding="utf-8") as f:
            f.write("{estragado")
        self.assertEqual(M.read(self.file), [])
        with open(self.file, "w", encoding="utf-8") as f:
            f.write('{"lista": "não é lista"}')
        self.assertEqual(M.read(self.file, recent=True), [])
        # a revisão: o arquivo existe e não abre: gravar recusa, e as frases que estão nele ficam (antes, a lista vazia
        # mais a frase nova ia por cima de todas)
        for content in ("{estragado", '{"lista": "não é lista"}', "[1, 2]"):
            with open(self.file, "w", encoding="utf-8") as f:
                f.write(content)
            for writes in (lambda: M.remember("Não grava", "X", file=self.file), lambda: M.forget("a1", self.file),
                          lambda: M.do_merge(["Não grava"], "X", self.file)):
                with self.subTest(conteudo=content):
                    self.refusal(writes, "arquivo estragado")
            with open(self.file, encoding="utf-8") as f:
                self.assertEqual(f.read(), content)
        with mock.patch.object(M, "open", side_effect=PermissionError(13, "Permission denied"), create=True):
            self.refusal(lambda: M.remember("Não grava", "X", file=self.file), "Permission denied")
        os.remove(self.file)
        # a pasta share só para leitura: o erro diz
        with mock.patch.object(M.os, "replace", side_effect=OSError(30, "Read-only file system")):
            self.refusal(lambda: M.remember("Não grava", "X", file=self.file), "Read-only file system", "gravar", "", "gravei")

    def test_juntar_o_que_um_app_guardava_antes(self):
        M.remember("A feira é no sábado", "ResolvIA", file=self.file)
        n = M.do_merge([{"texto": "a feira é no sábado"}, {"texto": "O lixo sai na terça", "em": "2026-11-20T10:00:00-0300", "quem": "Beto"}, "Creme é Higiene", {"texto": ""}], "CorrerIA", self.file)
        self.assertEqual(n, 2)
        self.assertEqual([(x["texto"], x["app"], x.get("quem", "")) for x in M.read(self.file)],
                         [("A feira é no sábado", "ResolvIA", ""), ("O lixo sai na terça", "CorrerIA", "Beto"), ("Creme é Higiene", "CorrerIA", "")])
        self.assertEqual(M.do_merge([], "CorrerIA", self.file), 0)
        self.assertEqual(M.do_merge(None, "CorrerIA", self.file), 0)

    def test_a_pasta_que_nao_existe_nao_prende_o_app(self):
        """O caminho da memória dentro de um arquivo (uma pasta share estragada): diz que não gravou, sem ficar esperando a vez
        para sempre."""
        import time
        os.makedirs(self.dir, exist_ok=True)
        stuck = os.path.join(self.dir, "arquivo.txt")
        with open(stuck, "w") as f:
            f.write("x")
        t0 = time.monotonic()
        with mock.patch.object(M, "WAIT_SEC", 0.2), self.assertRaisesRegex(M.MemoryFailure, "Não consegui gravar a memória na pasta share"):
            M.remember("não tem onde gravar", "CorrerIA", file=os.path.join(stuck, "familia", "memoria_ia.json"))
        self.assertLess(time.monotonic() - t0, 3)

    def test_a_vez_de_gravar_entre_os_apps(self):
        """Dois apps gravando no mesmo instante: cada um espera a vez (a pasta .trava ao lado do arquivo) e nenhuma frase se
        perde. Uma trava que ficou de um app que caiu sai sozinha; sem conseguir a vez, grava assim mesmo."""
        import subprocess
        import sys
        import time
        code = ("import sys; sys.path.insert(0, sys.argv[1]); import ai_memory as M\n"
                  "M.WAIT_SEC = 30  # a máquina lenta do GitHub: a vez demora, mas vem (o que se testa é que nada se perde)\n"
                  "for i in range(15): M.remember(f'frase {sys.argv[3]} número {i}', 'App' + sys.argv[3], file=sys.argv[2])\n")
        folder = os.path.dirname(os.path.abspath(M.__file__))
        ps = [subprocess.Popen([sys.executable, "-c", code, folder, self.file, str(n)]) for n in range(4)]
        self.assertEqual([p.wait(60) for p in ps], [0, 0, 0, 0])
        self.assertEqual(len(M.read(self.file, recent=True)), 60, "as 60 frases dos quatro, nenhuma perdida")
        self.assertEqual(sorted(os.listdir(os.path.dirname(self.file))), ["memoria_ia.json"], "sem trava nem arquivo temporário para trás")
        M.forget(M.read(self.file, recent=True)[0]["id"], self.file)
        # a trava de um app que caiu (velha) sai; a de agora é esperada e, sem a vez, grava assim mesmo
        lock = self.file + ".trava"
        os.mkdir(lock)
        os.utime(lock, (time.time() - 60, time.time() - 60))
        self.assertEqual(len(M.remember("depois da trava velha", "CorrerIA", file=self.file)), 60)
        self.assertFalse(os.path.exists(lock))
        M.forget(M.read(self.file, recent=True)[0]["id"], self.file)
        os.mkdir(lock)
        with mock.patch.object(M, "WAIT_SEC", 0.05):
            self.assertEqual(len(M.remember("sem a vez, grava assim mesmo", "CorrerIA", file=self.file)), 60)
        self.assertTrue(os.path.isdir(lock), "a trava de outro app não é tirada por quem não a pôs")
        os.rmdir(lock)
        # a pasta share que não deixa criar a trava (acesso negado conta como trava ocupada): espera a vez e grava assim mesmo
        M.forget(M.read(self.file, recent=True)[0]["id"], self.file)
        with mock.patch.object(M.os, "mkdir", side_effect=PermissionError("não pode")), mock.patch.object(M, "WAIT_SEC", 0.05):
            self.assertEqual(len(M.remember("sem poder criar a trava", "CorrerIA", file=self.file)), 60)
        # um erro que não é de trava ocupada (a pasta share só para leitura): nem espera
        M.forget(M.read(self.file, recent=True)[0]["id"], self.file)
        t0 = time.monotonic()
        with mock.patch.object(M.os, "mkdir", side_effect=OSError(30, "só leitura")):
            self.assertEqual(len(M.remember("na pasta só para leitura", "CorrerIA", file=self.file)), 60)
        self.assertLess(time.monotonic() - t0, 2)

    def test_a_fila_de_apps_e_a_trava_que_sai_no_windows(self):
        """Vários apps gravando em fila: quem espera recomeça a conta a cada trava nova (até 30 s no todo) e não grava sem
        a vez. No Windows, a trava que outro app acabou de tirar dá «acesso negado» por um instante, e o arquivo que outro
        app está lendo não deixa trocar: os dois contam como «espere um pouco», e não como erro (antes, uma frase se perdia)."""
        import threading
        import time
        M.remember("a primeira frase", "CorrerIA", file=self.file)
        lock, holds, is_ready = self.file + ".trava", [False], threading.Event()

        def other_app():   # pega e solta a vez 8 vezes seguidas, 0,1 s cada: 0,8 s no todo, mais que a espera (0,5 s)
            for _ in range(8):
                while True:
                    try:
                        os.mkdir(lock)
                        break
                    except (FileExistsError, PermissionError):
                        time.sleep(0.001)
                holds[0] = True
                is_ready.set()
                time.sleep(0.1)
                holds[0] = False
                os.rmdir(lock)

        write, saw = M._write, []

        def spy(file, item_list):
            saw.append(holds[0])
            write(file, item_list)
        other = threading.Thread(target=other_app)
        other.start()
        self.assertTrue(is_ready.wait(10))
        with mock.patch.object(M, "WAIT_SEC", 0.5), mock.patch.object(M, "_write", spy):
            self.assertEqual(len(M.remember("depois da fila", "CorrerIA", file=self.file)), 2)
        other.join(10)
        self.assertEqual(saw, [False], "gravou só com a vez, nunca com a trava do outro app")
        # a trava saindo (acesso negado) duas vezes: espera e pega a vez
        mkdir, did_try = os.mkdir, []

        def is_leaving(full_path, *a):
            if full_path == lock:
                did_try.append(full_path)
                if len(did_try) <= 2:
                    raise PermissionError(13, "Acesso negado")
            return mkdir(full_path, *a)
        with mock.patch.object(M.os, "mkdir", is_leaving):
            self.assertEqual(len(M.remember("depois da trava saindo", "CorrerIA", file=self.file)), 3)
        self.assertEqual(len(did_try), 3)
        self.assertFalse(os.path.exists(lock))
        # o arquivo aberto por outro app na hora de trocar: tenta de novo por um instante
        replace, replaced = os.replace, []

        def is_reading(src, to):
            replaced.append(to)
            if len(replaced) <= 2:
                raise PermissionError(13, "Acesso negado")
            return replace(src, to)
        with mock.patch.object(M.os, "replace", is_reading):
            self.assertEqual(len(M.remember("depois do arquivo aberto", "CorrerIA", file=self.file)), 4)
        self.assertEqual(len(replaced), 3)
        # aberto o tempo todo: diz que não gravou, e o temporário não fica para trás
        with mock.patch.object(M.os, "replace", side_effect=PermissionError(13, "Acesso negado")), \
                mock.patch.object(M.time, "sleep"), self.assertRaisesRegex(M.MemoryFailure, "Não consegui gravar"):
            M.remember("nunca troca", "CorrerIA", file=self.file)
        self.assertEqual(sorted(os.listdir(os.path.dirname(self.file))), ["memoria_ia.json"])
        self.assertEqual(len(M.read(self.file, recent=True)), 4)


if __name__ == "__main__":
    unittest.main()
