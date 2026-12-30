"""Gravar um arquivo (o safe_files.py): o temporário que não sobra, o arquivo aberto em outro lugar, a pasta no cartão e a cópia do que não abre."""
import os
import shutil
import tempfile
import unittest
import unittest.mock as mock

from shared import safe_files as A


class TestFiles(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp(prefix="arquivos-teste-")
        self.addCleanup(shutil.rmtree, self.folder, ignore_errors=True)
        self.file = os.path.join(self.folder, "x.json")

    def test_texto_bytes_e_a_pasta_que_ainda_nao_existe(self):
        background = os.path.join(self.folder, "a", "b", "x.json")
        A.write(background, '{"a": "é"}\n')
        with open(background, "rb") as f:
            self.assertEqual(f.read(), '{"a": "é"}\n'.encode(), "nem o Windows troca o fim da linha")
        A.write(background, b'{"a": 2}')
        self.assertEqual(A.read_json(background), {"a": 2})

    def test_a_gravacao_que_falha_nao_deixa_o_temporario(self):
        A.write(self.file, '{"a": 1}')
        with mock.patch.object(A.os, "replace", side_effect=OSError("cheio")), self.assertRaises(OSError):
            A.write(self.file, '{"a": 2}')
        self.assertEqual(os.listdir(self.folder), ["x.json"], "nenhum .tmp sobra")
        self.assertEqual(A.read_json(self.file), {"a": 1}, "o de antes fica inteiro")

    @unittest.skipIf(os.name == "nt", "o Windows não tem o 600")
    def test_so_o_app_le(self):
        A.write(self.file, "chave", 0o600)
        self.assertEqual(os.stat(self.file).st_mode & 0o777, 0o600)

    def test_arquivo_aberto_em_outro_lugar_espera_e_troca(self):
        """No Windows, trocar o arquivo que alguém está lendo dá «Acesso negado» por um instante."""
        A.write(self.file, '{"a": 1}')
        denied, replace = PermissionError(13, "Acesso negado"), os.replace
        with mock.patch.object(A.os, "replace", side_effect=[denied, denied, mock.DEFAULT], wraps=replace) as swap, mock.patch.object(A.time, "sleep") as snooze:
            A.write(self.file, '{"a": 2}')
        self.assertEqual((swap.call_count, snooze.call_count), (3, 2))
        self.assertEqual(A.read_json(self.file), {"a": 2})
        with mock.patch.object(A.os, "replace", side_effect=denied), mock.patch.object(A.time, "sleep"), self.assertRaises(PermissionError):
            A.write(self.file, '{"a": 3}')
        self.assertEqual(os.listdir(self.folder), ["x.json"], "preso de vez: desiste, sem deixar o temporário")

    def test_ler_no_instante_da_troca_espera(self):
        A.write(self.file, '{"a": 1}')
        denied = PermissionError(13, "Acesso negado")
        with open(self.file, encoding="utf-8") as bom, mock.patch("builtins.open", side_effect=[denied, denied, bom]), mock.patch.object(A.time, "sleep") as snooze:
            self.assertEqual(A.read_json(self.file), {"a": 1})
        self.assertEqual(snooze.call_count, 2)
        with mock.patch("builtins.open", side_effect=denied), mock.patch.object(A.time, "sleep"), self.assertRaises(PermissionError):
            A.read_json(self.file)

    def test_reads_an_object_or_nothing(self):
        self.assertEqual(A.read_dict(self.file), {}, "sem o arquivo")
        for text, expected in (('{"a": 1}', {"a": 1}), ("[1]", {}), ("null", {}), ("{clipped", {})):
            with self.subTest(text=text):
                A.write(self.file, text)
                self.assertEqual(A.read_dict(self.file), expected)
        with open(self.file, "wb") as f:
            f.write(b'{"a": "\xe7"}')
        self.assertEqual(A.read_dict(self.file), {}, "não é UTF-8")

    def test_uma_trava_por_arquivo(self):
        a = A.lock(self.file)
        self.assertIs(a, A.lock(os.path.join(self.folder, ".", "x.json")))
        self.assertIsNot(a, A.lock(os.path.join(self.folder, "y.json")))

    def test_firmar_a_pasta_nunca_derruba(self):
        with mock.patch.object(A.os, "open", side_effect=OSError("pasta")):
            self.assertIsNone(A.persist_folder(self.folder))
        with mock.patch.object(A.os, "open", return_value=99), mock.patch.object(A.os, "fsync", side_effect=OSError("x")), mock.patch.object(A.os, "close") as close:
            A.persist_folder(self.folder)
        close.assert_called_once_with(99)

    def test_a_copia_do_que_nao_abre_uma_por_arquivo_estragado(self):
        says = []
        A.write(self.file, "{clipped")
        name = A.store_bad(self.file, "não abriu (x)", says.append)
        self.assertRegex(name, r"^x\.json\.ruim-\d{8}-\d{6}$")
        self.assertEqual(A.store_bad(self.file, log=says.append), name, "o mesmo arquivo não faz outra")
        self.assertEqual(says, [f"Dados: o x.json não abriu (x). A cópia dele ficou em {name}."])
        A.write(self.file, "{other")
        self.assertNotEqual(A.store_bad(self.file, log=says.append), name, "outro estrago, outra cópia, mesmo no mesmo segundo")
        self.assertEqual(len(os.listdir(self.folder)), 3)
        self.assertEqual(A.store_bad(os.path.join(self.folder, "sumiu.json"), log=says.append), "")
        self.assertIn("não consegui guardar a cópia", says[-1])


if __name__ == "__main__":
    unittest.main()
