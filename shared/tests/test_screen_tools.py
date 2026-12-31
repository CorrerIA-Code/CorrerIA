"""Os programas que fotografam, medem e comparam as telas (tools/manual_shots.py, measures.py, options_off.py): sem a demonstração, com um nome errado ou com a volta parada no
meio, eles dizem e saem com 1, em vez de parecer que está tudo certo. Sem navegador."""
import contextlib
import io
import subprocess
import sys
import tempfile
import unittest
import unittest.mock as mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import manual_shots  # noqa: E402
import measures  # noqa: E402
import options_off  # noqa: E402


class NothingSeen(unittest.TestCase):
    def quiet(self, action):
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
            code = action()
        return code, out.getvalue()

    def test_sem_a_demonstracao_do_modulo_ninguem_segue(self):
        browser = mock.MagicMock()
        page = browser.new_context.return_value.new_page.return_value
        with mock.patch.object(manual_shots, "house", return_value=""):
            page.goto.return_value.ok = False
            with self.assertRaisesRegex(SystemExit, "não tem a demonstração do memoria"):
                manual_shots.open_app(browser, "http://127.0.0.1:1/apps/", "memoria")
            page.goto.return_value.ok = True
            self.assertIs(manual_shots.open_app(browser, "http://127.0.0.1:1/apps/", "memoria"), page)

    def test_o_nome_errado_de_uma_imagem_aparece(self):
        self.assertEqual(manual_shots.unknown(["gerencia", "gerencia/fluxo", "correria/site-entrar"]), [])
        with mock.patch.object(manual_shots, "shoot", return_value=0), self.assertRaisesRegex(SystemExit, "gerencia/fluxos"):
            manual_shots.main(["pasta", "gerencia/fluxos"])

    def test_a_medida_que_parou_no_meio_nao_e_tela_certa(self):
        with mock.patch.object(measures.subprocess, "run", return_value=subprocess.CompletedProcess([], 1, "", "parou")):
            code, text = self.quiet(lambda: measures.main(["pasta", "memoria"]))
        self.assertEqual((code, "memoria" in text), (1, True))

    def test_a_opcao_que_ninguem_olhou_nao_e_opcao_certa(self):
        with tempfile.TemporaryDirectory() as folder:
            code, text = self.quiet(lambda: options_off.main([folder, "gerencia", "--again"]))
        self.assertEqual((code, "gerencia" in text), (1, True))


if __name__ == "__main__":
    unittest.main()
