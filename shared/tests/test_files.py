"""Gravar um arquivo (o safe_files.py): o temporário que não sobra, o arquivo aberto em outro lugar, a pasta no cartão e a cópia do que não abre."""
import os
import shutil
import tempfile
import unittest
import unittest.mock as mock

from shared import safe_files as A


class TestArquivos(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.mkdtemp(prefix="arquivos-teste-")
        self.addCleanup(shutil.rmtree, self.pasta, ignore_errors=True)
        self.arq = os.path.join(self.pasta, "x.json")

    def test_texto_bytes_e_a_pasta_que_ainda_nao_existe(self):
        fundo = os.path.join(self.pasta, "a", "b", "x.json")
        A.gravar(fundo, '{"a": "é"}\n')
        with open(fundo, "rb") as f:
            self.assertEqual(f.read(), '{"a": "é"}\n'.encode(), "nem o Windows troca o fim da linha")
        A.gravar(fundo, b'{"a": 2}')
        self.assertEqual(A.ler_json(fundo), {"a": 2})

    def test_a_gravacao_que_falha_nao_deixa_o_temporario(self):
        A.gravar(self.arq, '{"a": 1}')
        with mock.patch.object(A.os, "replace", side_effect=OSError("cheio")), self.assertRaises(OSError):
            A.gravar(self.arq, '{"a": 2}')
        self.assertEqual(os.listdir(self.pasta), ["x.json"], "nenhum .tmp sobra")
        self.assertEqual(A.ler_json(self.arq), {"a": 1}, "o de antes fica inteiro")

    @unittest.skipIf(os.name == "nt", "o Windows não tem o 600")
    def test_so_o_app_le(self):
        A.gravar(self.arq, "chave", 0o600)
        self.assertEqual(os.stat(self.arq).st_mode & 0o777, 0o600)

    def test_arquivo_aberto_em_outro_lugar_espera_e_troca(self):
        """No Windows, trocar o arquivo que alguém está lendo dá «Acesso negado» por um instante."""
        A.gravar(self.arq, '{"a": 1}')
        negado, trocar = PermissionError(13, "Acesso negado"), os.replace
        with mock.patch.object(A.os, "replace", side_effect=[negado, negado, mock.DEFAULT], wraps=trocar) as troca, mock.patch.object(A.time, "sleep") as dormir:
            A.gravar(self.arq, '{"a": 2}')
        self.assertEqual((troca.call_count, dormir.call_count), (3, 2))
        self.assertEqual(A.ler_json(self.arq), {"a": 2})
        with mock.patch.object(A.os, "replace", side_effect=negado), mock.patch.object(A.time, "sleep"), self.assertRaises(PermissionError):
            A.gravar(self.arq, '{"a": 3}')
        self.assertEqual(os.listdir(self.pasta), ["x.json"], "preso de vez: desiste, sem deixar o temporário")

    def test_ler_no_instante_da_troca_espera(self):
        A.gravar(self.arq, '{"a": 1}')
        negado = PermissionError(13, "Acesso negado")
        with open(self.arq, encoding="utf-8") as bom, mock.patch("builtins.open", side_effect=[negado, negado, bom]), mock.patch.object(A.time, "sleep") as dormir:
            self.assertEqual(A.ler_json(self.arq), {"a": 1})
        self.assertEqual(dormir.call_count, 2)
        with mock.patch("builtins.open", side_effect=negado), mock.patch.object(A.time, "sleep"), self.assertRaises(PermissionError):
            A.ler_json(self.arq)

    def test_uma_trava_por_arquivo(self):
        a = A.trava(self.arq)
        self.assertIs(a, A.trava(os.path.join(self.pasta, ".", "x.json")))
        self.assertIsNot(a, A.trava(os.path.join(self.pasta, "y.json")))

    def test_firmar_a_pasta_nunca_derruba(self):
        with mock.patch.object(A.os, "open", side_effect=OSError("pasta")):
            self.assertIsNone(A.firmar_pasta(self.pasta))
        with mock.patch.object(A.os, "open", return_value=99), mock.patch.object(A.os, "fsync", side_effect=OSError("x")), mock.patch.object(A.os, "close") as fechar:
            A.firmar_pasta(self.pasta)
        fechar.assert_called_once_with(99)

    def test_a_copia_do_que_nao_abre_uma_por_arquivo_estragado(self):
        diz = []
        A.gravar(self.arq, "{cortado")
        nome = A.guardar_ruim(self.arq, "não abriu (x)", diz.append)
        self.assertRegex(nome, r"^x\.json\.ruim-\d{8}-\d{6}$")
        self.assertEqual(A.guardar_ruim(self.arq, log=diz.append), nome, "o mesmo arquivo não faz outra")
        self.assertEqual(diz, [f"Dados: o x.json não abriu (x). A cópia dele ficou em {nome}."])
        A.gravar(self.arq, "{outro")
        self.assertNotEqual(A.guardar_ruim(self.arq, log=diz.append), nome, "outro estrago, outra cópia, mesmo no mesmo segundo")
        self.assertEqual(len(os.listdir(self.pasta)), 3)
        self.assertEqual(A.guardar_ruim(os.path.join(self.pasta, "sumiu.json"), log=diz.append), "")
        self.assertIn("não consegui guardar a cópia", diz[-1])


if __name__ == "__main__":
    unittest.main()
