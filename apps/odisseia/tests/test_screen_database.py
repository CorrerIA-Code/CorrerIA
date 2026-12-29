"""OdisseIA 0.105.0: o banco na aba Dados, no navegador de verdade: o Baixar banco (de quem administra; o test_who_is_admin.py confere que os outros não veem) e o aviso de quando os dados não
passaram para o banco. A casa é inventada e o hoje é 24/11/2026."""
import os
import unittest
import unittest.mock as mock

from tests import test_screen as T, test_screen_ticket as I, test_screen_more as M
from tests.support import S


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class OBanco(unittest.TestCase):
    setUpClass = classmethod(T.TestTela.setUpClass.__func__)
    tearDownClass = classmethod(T.TestTela.tearDownClass.__func__)
    setUp = I.Ingresso.setUp
    casa = I.Ingresso.casa
    abrir = M.Mais.abrir
    padrao = T.TestTela.padrao

    def dados(self, largura, tema="dark"):
        pg = self.abrir(largura, tema)
        pg.click(f"{'#nav' if largura < 1000 else '#lado'} [data-v=mais]")
        pg.click("[data-a=ir-config]")
        pg.click("[data-a=aba][data-v=dados]")
        pg.wait_for_selector("#exportar .exp-linha >> nth=1")
        return pg

    def foto(self, pg, nome):
        if os.environ.get("ODISSEIA_FOTOS"):
            pg.screenshot(path=os.path.join(os.environ["ODISSEIA_FOTOS"], nome + ".png"))

    def test_baixar_o_banco(self):
        self.casa(I.filme(1, "Rio Lua"))
        for largura, tema in ((390, "dark"), (320, "light"), (1280, "light")):
            with self.subTest(largura=largura):
                pg = self.dados(largura, tema)
                self.assertEqual(pg.inner_text("#exportar .exp-linha >> nth=2 >> b"), "Banco de dados (SQLite)")
                self.assertEqual(pg.locator("#sem-banco").count(), 0)
                with pg.expect_download() as dl:
                    pg.click("#exportar a:has-text('Baixar banco')")
                self.assertEqual(dl.value.suggested_filename, "odisseia-2026-11-24.db")
                with open(dl.value.path(), "rb") as f:
                    self.assertEqual(f.read(15), b"SQLite format 3")
                caixas = pg.evaluate("() => [...document.querySelectorAll('#exportar .exp-linha .btn')].map(b => { const r = b.getBoundingClientRect(); return [Math.round(r.left), Math.round(r.width), Math.round(r.height)]; })")
                self.assertEqual(len({tuple(c) for c in caixas}), 1, f"os três botões iguais e alinhados: {caixas}")
                self.padrao(pg, "Dados")
                self.foto(pg, f"dados-{largura}-{tema}")
                pg.close()

    def test_os_dados_que_nao_passaram(self):
        self.casa(I.filme(1, "Rio Lua"))
        for largura in (390, 1280):
            with mock.patch.object(S.BANCO, "falhou", "sem espaço"):
                pg = self.dados(largura)
                self.assertIn("Nada se perdeu", pg.inner_text("#sem-banco"))
                self.padrao(pg, "Dados sem o banco")
                self.foto(pg, f"sem-banco-{largura}")
                pg.close()


if __name__ == "__main__":
    unittest.main()
