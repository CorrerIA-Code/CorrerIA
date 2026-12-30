"""A mudança completa: o app antigo guarda tudo na pasta share, o novo recebe, confere e apaga a cópia. A casa é inventada."""
import io
import json
import os
import shutil
import sqlite3
import stat
import subprocess
import tempfile
import threading
import unittest
from contextlib import closing, suppress
import unittest.mock as mock

import old_app as OLD
from shared import moved_app as M

SHARED = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NODE, OLD_NODE = os.path.join(SHARED, "node", "moved-app.js"), os.path.join(SHARED, "testing", "node", "_old-app.mjs")


def node(code, *args):
    """O mesmo módulo em Node (o ResolvIA, o CronologIA e o MemorIA). Devolve o que ele escreveu, em JSON."""
    prog = f"const get = (p) => import(require('node:url').pathToFileURL(p)); const M = await get(process.argv[1]); const OLD = (await get({json.dumps(OLD_NODE)})).oldApp(M);" + code
    r = subprocess.run(["node", "--no-warnings", "-e", f"(async () => {{ {prog} }})()", NODE, *args], capture_output=True, text=True, encoding="utf-8", timeout=30)
    if r.returncode:
        raise AssertionError(r.stderr[-600:])
    return json.loads(r.stdout)


def writes_text(root, name, text):
    c = os.path.join(root, *name.split("/"))
    os.makedirs(os.path.dirname(c), exist_ok=True)
    with open(c, "wb") as f:
        f.write(text if isinstance(text, bytes) else text.encode())
    return c


def everything(root):
    """{caminho: conteúdo} de uma pasta (o banco, pelas linhas dele)."""
    out = {}
    for folder, _, names in os.walk(root):
        for n in names:
            c = os.path.join(folder, n)
            rel = os.path.relpath(c, root).replace(os.sep, "/")
            if n.endswith(".db"):
                with closing(sqlite3.connect(c)) as b:
                    out[rel] = b.execute("SELECT nome FROM itens ORDER BY nome").fetchall()
            else:
                with open(c, "rb") as f:
                    out[rel] = f.read()
    return out


class TestChange(unittest.TestCase):
    def setUp(self):
        self.old, self.new_item, self.share = (tempfile.mkdtemp(prefix="mudanca-teste-") for _ in range(3))
        for p in (self.old, self.new_item, self.share):
            self.addCleanup(shutil.rmtree, p, ignore_errors=True)
        self.says = []
        self.bank = sqlite3.connect(os.path.join(self.old, "casa.db"))
        self.addCleanup(self.bank.close)
        self.bank.execute("PRAGMA journal_mode=WAL")
        self.bank.execute("CREATE TABLE itens (nome TEXT)")
        self.bank.executemany("INSERT INTO itens VALUES (?)", [("Cafeteira da Ana",), ("Bicicleta do Beto",)])
        self.bank.commit()  # aberto e com o -wal cheio, como no app em uso
        writes_text(self.old, "segredos.json", '{"chave": "inventada"}')
        writes_text(self.old, "fotos/a/cão.jpg", b"\xff\xd8" + bytes(range(256)) * 300)
        writes_text(self.old, "vazio.txt", "")
        writes_text(self.old, "options.json", '{"do": "Home Assistant antigo"}')
        writes_text(self.old, "x.json.tmp", "pela metade")
        writes_text(self.new_item, "options.json", '{"do": "Home Assistant novo"}')
        self.awaited = {k: v for k, v in everything(self.old).items() if k not in ("options.json", "x.json.tmp") and not k.endswith(("-wal", "-shm"))}

    def receive(self, app="casa"):
        return M.receive(self.new_item, self.share, app, self.says.append)

    def in_new(self):
        return {k: v for k, v in everything(self.new_item).items() if k not in ("options.json", "mudanca-recebida.json") and not k.startswith(M.STORES)}

    def test_tudo_chega_igual_e_a_copia_sai(self):
        r = OLD.prepare(self.old, self.share, "casa", "1.2.3")
        self.assertEqual(r["arquivos"], len(self.awaited))
        self.assertEqual({k: v for k, v in OLD.stored(self.share).items() if k != "em"}, {"versao": "1.2.3", **r})
        if os.name != "nt":
            for c in ("mudanca", "mudanca/mudanca.json", "mudanca/dados/segredos.json"):
                self.assertEqual(stat.S_IMODE(os.stat(os.path.join(self.share, c)).st_mode) & 0o077, 0, f"só o app lê: {c}")
        self.assertEqual(self.receive()["versao"], "1.2.3")
        self.assertEqual(self.in_new(), self.awaited, "os dados, as fotos e as chaves, iguais")
        with open(os.path.join(self.new_item, "options.json"), encoding="utf-8") as f:
            self.assertIn("novo", f.read(), "as opções do Home Assistant são as do app novo")
        self.assertEqual((os.listdir(self.share), OLD.stored(self.share)), ([], None), "a cópia com as chaves não fica para trás")
        self.assertIsNone(self.receive(), "de novo: nada a receber")
        self.assertEqual(everything(self.old)["segredos.json"], self.awaited["segredos.json"], "o antigo fica como estava")

    def test_o_que_o_novo_ja_tinha_fica_ao_lado(self):
        writes_text(self.new_item, "casa.json", "aberto antes da hora")
        OLD.prepare(self.old, self.share, "casa", "1")
        self.assertTrue(self.receive())
        self.assertEqual(self.in_new(), self.awaited)
        side = [n for n in os.listdir(self.new_item) if n.startswith(M.STORES)]
        self.assertEqual([everything(os.path.join(self.new_item, n)) for n in side], [{"casa.json": b"aberto antes da hora"}])

    def test_o_sino_avisa_quando_os_dados_nao_chegam(self):
        requests, was_done = [], threading.Event()

        def open_(request, timeout):
            requests.append((request.full_url.rsplit("/", 1)[1], json.loads(request.data)))
            was_done.set()
            return io.BytesIO()
        with mock.patch.dict(os.environ, {"SUPERVISOR_TOKEN": "x"}), mock.patch.object(M.urllib.request, "urlopen", open_):
            os.makedirs(os.path.join(self.share, "mudanca"))
            with open(os.path.join(self.share, "mudanca", "mudanca.json"), "w", encoding="utf-8") as f:
                f.write("{}")
            self.assertIsNone(M.receive(self.new_item, self.share, "teste", lambda *a: None))
            self.assertTrue(was_done.wait(5))
        self.assertEqual((requests[0][0], requests[0][1]["notification_id"]), ("create", "mudanca-teste"))
        self.assertIn("Nada se perdeu", requests[0][1]["message"])

    def test_uma_copia_estragada_nao_entra_e_nao_some(self):
        OLD.prepare(self.old, self.share, "casa", "1")
        c = os.path.join(self.share, "mudanca", "dados", "segredos.json")
        for text in (b'{"chave": "trocada!!!"}', b""):
            with self.subTest(text), open(c, "wb") as f:
                f.write(text)
            self.assertIsNone(self.receive())
            self.assertEqual(self.in_new(), {}, "nada pela metade")
            self.assertIn("segredos.json não confere", self.says[-1])
            self.assertTrue(OLD.stored(self.share), "a cópia continua lá")
        os.remove(c)
        self.assertIsNone(self.receive())
        self.assertEqual(os.listdir(self.new_item), ["options.json"])

    def test_de_outro_app_ou_com_caminho_para_fora(self):
        OLD.prepare(self.old, self.share, "casa", "1")
        self.assertIsNone(self.receive("outro"))
        self.assertIn("a cópia é do casa", self.says[-1])
        file = os.path.join(self.share, "mudanca", "mudanca.json")
        with open(file, encoding="utf-8") as f:
            info_card = json.load(f)
        for bad in ("../fora.txt", "/etc/passwd", "a/../../b", "C:/x", "a\\b", ""):
            with self.subTest(bad):
                with open(file, "w", encoding="utf-8") as f:
                    json.dump({**info_card, "arquivos": {bad: {"tamanho": 0, "sha256": ""}}}, f)
                self.assertIsNone(self.receive())
                self.assertIn("nome de arquivo estranho", self.says[-1])
        for text in ("{", "[]", '{"app": "casa"}'):
            with self.subTest(text):
                with open(file, "w", encoding="utf-8") as f:
                    f.write(text)
                self.assertIsNone(self.receive())

    def test_a_luz_que_cai_no_meio_da_troca(self):
        """Depois de conferida, a troca continua de onde parou, em qualquer ponto."""
        real = os.rename
        for cuts in range(1, 8):
            with self.subTest(corta=cuts):
                shutil.rmtree(self.new_item)
                os.makedirs(self.new_item)
                writes_text(self.new_item, "velho.json", "do novo")
                OLD.prepare(self.old, self.share, "casa", "1")
                times = []

                def falls(a, b):
                    times.append(a)
                    if len(times) == cuts:
                        raise KeyboardInterrupt
                    return real(a, b)
                with mock.patch.object(M.os, "rename", falls):
                    with suppress(KeyboardInterrupt):
                        self.receive()
                self.receive()
                self.assertEqual(self.in_new(), self.awaited)
                self.assertEqual(os.listdir(self.share), [])
                sides = [everything(os.path.join(self.new_item, n)) for n in os.listdir(self.new_item) if n.startswith(M.STORES)]
                self.assertIn({"velho.json": b"do novo"}, sides)

    def test_sem_espaco_sem_dados_e_o_disco_que_falha(self):
        with mock.patch.object(M.shutil, "disk_usage", return_value=mock.Mock(free=1024)), self.assertRaisesRegex(M.ChangeError, r"^Falta espaço no Home Assistant: a cópia precisa de \d+ MB, e há 0 MB livres\.$"):
            OLD.prepare(self.old, self.share, "casa", "1")
        with self.assertRaisesRegex(M.ChangeError, "ainda não tem dados"):
            OLD.prepare(self.new_item, self.share, "casa", "1")
        OLD.prepare(self.old, self.share, "casa", "1")
        with mock.patch.object(M, "_copy", side_effect=OSError("cheio")), self.assertRaisesRegex(M.ChangeError, "Nada mudou neste módulo"):
            OLD.prepare(self.old, self.share, "casa", "2")
        self.assertEqual((os.listdir(self.share), OLD.stored(self.share)["versao"]), (["mudanca"], "1"), "a de antes continua inteira")
        OLD.give_up(self.share)
        self.assertEqual(os.listdir(self.share), [])


class TestNode(TestChange):
    """Os mesmos casos com o shared/node/moved-app.js, que guarda e recebe no mesmo formato."""

    def setUp(self):
        super().setUp()
        for t in (mock.patch.object(OLD, "prepare", self.store_in_node), mock.patch.object(M, "receive", self.receive_on_node)):
            t.start()
            self.addCleanup(t.stop)

    @staticmethod
    def store_in_node(*args):
        r = node("try { console.log(JSON.stringify(OLD.prepare(...process.argv.slice(2)))) } catch (e) { console.log(JSON.stringify({ erro: e.message })) }", *args)
        if "erro" in r:
            raise M.ChangeError(r["erro"])
        return r

    @staticmethod
    def receive_on_node(data, share, app, log):
        r = node("const diz = []; const r = M.receive(...process.argv.slice(2), (t) => diz.push(t)); console.log(JSON.stringify({ r, diz, guardada: OLD.stored(process.argv[3]) }))", data, share, app)
        for t in r["diz"]:
            log(t)
        return r["r"]

    def test_o_sino_avisa_quando_os_dados_nao_chegam(self):
        os.makedirs(os.path.join(self.share, "mudanca"))
        with open(os.path.join(self.share, "mudanca", "mudanca.json"), "w", encoding="utf-8") as f:
            f.write("{}")
        r = node("process.env.SUPERVISOR_TOKEN = 'x'; const foi = []; globalThis.fetch = (u, o) => { foi.push([u.split('/').pop(), JSON.parse(o.body)]); return Promise.resolve({}); };"
                 "M.receive(...process.argv.slice(2), () => {}); console.log(JSON.stringify(foi))", self.new_item, self.share, "teste")
        self.assertEqual((r[0][0], r[0][1]["notification_id"]), ("create", "mudanca-teste"))
        self.assertIn("Nada se perdeu", r[0][1]["message"])

    def test_a_luz_que_cai_no_meio_da_troca(self):
        """A troca que o Python começou, o Node termina (o formato do meio do caminho é o mesmo)."""
        real, times = os.rename, []
        writes_text(self.new_item, "velho.json", "do novo")
        OLD.prepare(self.old, self.share, "casa", "1")

        def falls(a, b):
            times.append(a)
            if len(times) == 4:
                raise KeyboardInterrupt
            return real(a, b)
        with mock.patch.object(M.os, "rename", falls), self.assertRaises(KeyboardInterrupt):
            PY_RECEIVE(self.new_item, self.share, "casa", self.says.append)
        self.assertTrue(self.receive_on_node(self.new_item, self.share, "casa", self.says.append))
        self.assertEqual((self.in_new(), os.listdir(self.share)), (self.awaited, []))

    def test_sem_espaco_sem_dados_e_o_disco_que_falha(self):
        with self.assertRaisesRegex(M.ChangeError, "ainda não tem dados"):
            OLD.prepare(self.new_item, self.share, "casa", "1")

    def test_o_python_guarda_e_o_node_recebe(self):
        PY_PREPARE(self.old, self.share, "casa", "7")
        self.assertEqual(self.receive()["versao"], "7")
        self.assertEqual(self.in_new(), self.awaited)


PY_PREPARE, PY_RECEIVE = OLD.prepare, M.receive


if __name__ == "__main__":
    unittest.main()
