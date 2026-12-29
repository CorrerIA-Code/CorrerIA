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

from shared import moved_app as M

NODE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "node", "moved-app.js")


def node(codigo, *args):
    """O mesmo módulo em Node (o ResolvIA, o CronologIA e o MemorIA). Devolve o que ele escreveu, em JSON."""
    prog = "const M = await import(require('node:url').pathToFileURL(process.argv[1]));" + codigo
    r = subprocess.run(["node", "--no-warnings", "-e", f"(async () => {{ {prog} }})()", NODE, *args], capture_output=True, text=True, encoding="utf-8", timeout=30)
    if r.returncode:
        raise AssertionError(r.stderr[-600:])
    return json.loads(r.stdout)


def escreve(raiz, nome, texto):
    c = os.path.join(raiz, *nome.split("/"))
    os.makedirs(os.path.dirname(c), exist_ok=True)
    with open(c, "wb") as f:
        f.write(texto if isinstance(texto, bytes) else texto.encode())
    return c


def tudo(raiz):
    """{caminho: conteúdo} de uma pasta (o banco, pelas linhas dele)."""
    out = {}
    for pasta, _, nomes in os.walk(raiz):
        for n in nomes:
            c = os.path.join(pasta, n)
            rel = os.path.relpath(c, raiz).replace(os.sep, "/")
            if n.endswith(".db"):
                with closing(sqlite3.connect(c)) as b:
                    out[rel] = b.execute("SELECT nome FROM itens ORDER BY nome").fetchall()
            else:
                with open(c, "rb") as f:
                    out[rel] = f.read()
    return out


class TestMudanca(unittest.TestCase):
    def setUp(self):
        self.antigo, self.novo, self.share = (tempfile.mkdtemp(prefix="mudanca-teste-") for _ in range(3))
        for p in (self.antigo, self.novo, self.share):
            self.addCleanup(shutil.rmtree, p, ignore_errors=True)
        self.diz = []
        self.banco = sqlite3.connect(os.path.join(self.antigo, "casa.db"))
        self.addCleanup(self.banco.close)
        self.banco.execute("PRAGMA journal_mode=WAL")
        self.banco.execute("CREATE TABLE itens (nome TEXT)")
        self.banco.executemany("INSERT INTO itens VALUES (?)", [("Cafeteira da Ana",), ("Bicicleta do Beto",)])
        self.banco.commit()  # aberto e com o -wal cheio, como no app em uso
        escreve(self.antigo, "segredos.json", '{"chave": "inventada"}')
        escreve(self.antigo, "fotos/a/cão.jpg", b"\xff\xd8" + bytes(range(256)) * 300)
        escreve(self.antigo, "vazio.txt", "")
        escreve(self.antigo, "options.json", '{"do": "Home Assistant antigo"}')
        escreve(self.antigo, "x.json.tmp", "pela metade")
        escreve(self.novo, "options.json", '{"do": "Home Assistant novo"}')
        self.esperado = {k: v for k, v in tudo(self.antigo).items() if k not in ("options.json", "x.json.tmp") and not k.endswith(("-wal", "-shm"))}

    def receber(self, app="casa"):
        return M.receber(self.novo, self.share, app, self.diz.append)

    def no_novo(self):
        return {k: v for k, v in tudo(self.novo).items() if k not in ("options.json", "mudanca-recebida.json") and not k.startswith(M.GUARDA)}

    def test_tudo_chega_igual_e_a_copia_sai(self):
        r = M.preparar(self.antigo, self.share, "casa", "1.2.3")
        self.assertEqual(r["arquivos"], len(self.esperado))
        self.assertEqual({k: v for k, v in M.guardada(self.share).items() if k != "em"}, {"versao": "1.2.3", **r})
        if os.name != "nt":
            for c in ("mudanca", "mudanca/mudanca.json", "mudanca/dados/segredos.json"):
                self.assertEqual(stat.S_IMODE(os.stat(os.path.join(self.share, c)).st_mode) & 0o077, 0, f"só o app lê: {c}")
        self.assertEqual(self.receber()["versao"], "1.2.3")
        self.assertEqual(self.no_novo(), self.esperado, "os dados, as fotos e as chaves, iguais")
        with open(os.path.join(self.novo, "options.json"), encoding="utf-8") as f:
            self.assertIn("novo", f.read(), "as opções do Home Assistant são as do app novo")
        self.assertEqual((os.listdir(self.share), M.guardada(self.share)), ([], None), "a cópia com as chaves não fica para trás")
        self.assertIsNone(self.receber(), "de novo: nada a receber")
        self.assertEqual(tudo(self.antigo)["segredos.json"], self.esperado["segredos.json"], "o antigo fica como estava")

    def test_o_que_o_novo_ja_tinha_fica_ao_lado(self):
        escreve(self.novo, "casa.json", "aberto antes da hora")
        M.preparar(self.antigo, self.share, "casa", "1")
        self.assertTrue(self.receber())
        self.assertEqual(self.no_novo(), self.esperado)
        lado = [n for n in os.listdir(self.novo) if n.startswith(M.GUARDA)]
        self.assertEqual([tudo(os.path.join(self.novo, n)) for n in lado], [{"casa.json": b"aberto antes da hora"}])

    def test_o_sino_avisa_quando_os_dados_nao_chegam(self):
        pedidos, foi = [], threading.Event()

        def abrir(pedido, timeout):
            pedidos.append((pedido.full_url.rsplit("/", 1)[1], json.loads(pedido.data)))
            foi.set()
            return io.BytesIO()
        with mock.patch.dict(os.environ, {"SUPERVISOR_TOKEN": "x"}), mock.patch.object(M.urllib.request, "urlopen", abrir):
            os.makedirs(os.path.join(self.share, "mudanca"))
            with open(os.path.join(self.share, "mudanca", "mudanca.json"), "w", encoding="utf-8") as f:
                f.write("{}")
            self.assertIsNone(M.receber(self.novo, self.share, "teste", lambda *a: None))
            self.assertTrue(foi.wait(5))
        self.assertEqual((pedidos[0][0], pedidos[0][1]["notification_id"]), ("create", "mudanca-teste"))
        self.assertIn("Nada se perdeu", pedidos[0][1]["message"])

    def test_uma_copia_estragada_nao_entra_e_nao_some(self):
        M.preparar(self.antigo, self.share, "casa", "1")
        c = os.path.join(self.share, "mudanca", "dados", "segredos.json")
        for texto in (b'{"chave": "trocada!!!"}', b""):
            with self.subTest(texto), open(c, "wb") as f:
                f.write(texto)
            self.assertIsNone(self.receber())
            self.assertEqual(self.no_novo(), {}, "nada pela metade")
            self.assertIn("segredos.json não confere", self.diz[-1])
            self.assertTrue(M.guardada(self.share), "a cópia continua lá")
        os.remove(c)
        self.assertIsNone(self.receber())
        self.assertEqual(os.listdir(self.novo), ["options.json"])

    def test_de_outro_app_ou_com_caminho_para_fora(self):
        M.preparar(self.antigo, self.share, "casa", "1")
        self.assertIsNone(self.receber("outro"))
        self.assertIn("a cópia é do casa", self.diz[-1])
        arq = os.path.join(self.share, "mudanca", "mudanca.json")
        with open(arq, encoding="utf-8") as f:
            ficha = json.load(f)
        for ruim in ("../fora.txt", "/etc/passwd", "a/../../b", "C:/x", "a\\b", ""):
            with self.subTest(ruim):
                with open(arq, "w", encoding="utf-8") as f:
                    json.dump({**ficha, "arquivos": {ruim: {"tamanho": 0, "sha256": ""}}}, f)
                self.assertIsNone(self.receber())
                self.assertIn("nome de arquivo estranho", self.diz[-1])
        for texto in ("{", "[]", '{"app": "casa"}'):
            with self.subTest(texto):
                with open(arq, "w", encoding="utf-8") as f:
                    f.write(texto)
                self.assertIsNone(self.receber())

    def test_a_luz_que_cai_no_meio_da_troca(self):
        """Depois de conferida, a troca continua de onde parou, em qualquer ponto."""
        real = os.rename
        for corta in range(1, 8):
            with self.subTest(corta=corta):
                shutil.rmtree(self.novo)
                os.makedirs(self.novo)
                escreve(self.novo, "velho.json", "do novo")
                M.preparar(self.antigo, self.share, "casa", "1")
                vezes = []

                def cai(a, b):
                    vezes.append(a)
                    if len(vezes) == corta:
                        raise KeyboardInterrupt
                    return real(a, b)
                with mock.patch.object(M.os, "rename", cai):
                    with suppress(KeyboardInterrupt):
                        self.receber()
                self.receber()
                self.assertEqual(self.no_novo(), self.esperado)
                self.assertEqual(os.listdir(self.share), [])
                lados = [tudo(os.path.join(self.novo, n)) for n in os.listdir(self.novo) if n.startswith(M.GUARDA)]
                self.assertIn({"velho.json": b"do novo"}, lados)

    def test_sem_espaco_sem_dados_e_o_disco_que_falha(self):
        with mock.patch.object(M.shutil, "disk_usage", return_value=mock.Mock(free=1024)), self.assertRaisesRegex(M.ErroMudanca, r"^Falta espaço no Home Assistant: a cópia precisa de \d+ MB, e há 0 MB livres\.$"):
            M.preparar(self.antigo, self.share, "casa", "1")
        with self.assertRaisesRegex(M.ErroMudanca, "ainda não tem dados"):
            M.preparar(self.novo, self.share, "casa", "1")
        M.preparar(self.antigo, self.share, "casa", "1")
        with mock.patch.object(M, "_copiar", side_effect=OSError("cheio")), self.assertRaisesRegex(M.ErroMudanca, "Nada mudou neste módulo"):
            M.preparar(self.antigo, self.share, "casa", "2")
        self.assertEqual((os.listdir(self.share), M.guardada(self.share)["versao"]), (["mudanca"], "1"), "a de antes continua inteira")
        M.desistir(self.share)
        self.assertEqual(os.listdir(self.share), [])


class TestNode(TestMudanca):
    """Os mesmos casos com o shared/node/moved-app.js, que guarda e recebe no mesmo formato."""

    def setUp(self):
        super().setUp()
        t = mock.patch.multiple(M, preparar=self.guardar_no_node, receber=self.receber_no_node)
        t.start()
        self.addCleanup(t.stop)

    @staticmethod
    def guardar_no_node(*args):
        r = node("try { console.log(JSON.stringify(M.preparar(...process.argv.slice(2)))) } catch (e) { console.log(JSON.stringify({ erro: e.message })) }", *args)
        if "erro" in r:
            raise M.ErroMudanca(r["erro"])
        return r

    @staticmethod
    def receber_no_node(dados, share, app, log):
        r = node("const diz = []; const r = M.receber(...process.argv.slice(2), (t) => diz.push(t)); console.log(JSON.stringify({ r, diz, guardada: M.guardada(process.argv[3]) }))", dados, share, app)
        for t in r["diz"]:
            log(t)
        return r["r"]

    def test_o_sino_avisa_quando_os_dados_nao_chegam(self):
        os.makedirs(os.path.join(self.share, "mudanca"))
        with open(os.path.join(self.share, "mudanca", "mudanca.json"), "w", encoding="utf-8") as f:
            f.write("{}")
        r = node("process.env.SUPERVISOR_TOKEN = 'x'; const foi = []; globalThis.fetch = (u, o) => { foi.push([u.split('/').pop(), JSON.parse(o.body)]); return Promise.resolve({}); };"
                 "M.receber(...process.argv.slice(2), () => {}); console.log(JSON.stringify(foi))", self.novo, self.share, "teste")
        self.assertEqual((r[0][0], r[0][1]["notification_id"]), ("create", "mudanca-teste"))
        self.assertIn("Nada se perdeu", r[0][1]["message"])

    def test_a_luz_que_cai_no_meio_da_troca(self):
        """A troca que o Python começou, o Node termina (o formato do meio do caminho é o mesmo)."""
        real, vezes = os.rename, []
        escreve(self.novo, "velho.json", "do novo")
        M.preparar(self.antigo, self.share, "casa", "1")

        def cai(a, b):
            vezes.append(a)
            if len(vezes) == 4:
                raise KeyboardInterrupt
            return real(a, b)
        with mock.patch.object(M.os, "rename", cai), self.assertRaises(KeyboardInterrupt):
            PY_RECEBER(self.novo, self.share, "casa", self.diz.append)
        self.assertTrue(self.receber_no_node(self.novo, self.share, "casa", self.diz.append))
        self.assertEqual((self.no_novo(), os.listdir(self.share)), (self.esperado, []))

    def test_sem_espaco_sem_dados_e_o_disco_que_falha(self):
        with self.assertRaisesRegex(M.ErroMudanca, "ainda não tem dados"):
            M.preparar(self.novo, self.share, "casa", "1")

    def test_o_python_guarda_e_o_node_recebe(self):
        PY_PREPARAR(self.antigo, self.share, "casa", "7")
        self.assertEqual(self.receber()["versao"], "7")
        self.assertEqual(self.no_novo(), self.esperado)


PY_PREPARAR, PY_RECEBER = M.preparar, M.receber


if __name__ == "__main__":
    unittest.main()
