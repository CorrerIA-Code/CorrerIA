"""Na tela: o cartão Kindle em Integrações: o país, entrar na Amazon numa aba nova, colar o endereço, a página que anda e o Desconectar. A Amazon de
mentira do test_kindle.py; livro inventado."""
import os
import time
import unittest

from tests import support
from tests import test_kindle as TK
from tests import test_screen as T
from tests.support import S

from integrations import kindle as K  # noqa: E402 (o caminho é o do test_kindle)


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class Kindle(unittest.TestCase):
    setUpClass = classmethod(T.TestScreen.setUpClass.__func__)
    tearDownClass = classmethod(T.TestScreen.tearDownClass.__func__)
    default_value = T.TestScreen.default_value

    def setUp(self):
        T.TestScreen.setUp(self)
        self.a, before = TK.Amazon(), K.OPEN
        K.OPEN = self.a
        self.addCleanup(setattr, K, "OPEN", before)
        self.addCleanup(self.stop)
        S.change_settings({"tipos": {"filme": True, "serie": True, "jogo": True, "livro": True}})
        r = support.ask_for(self.base, "POST", "/api/titulo", {"acao": "escrever", "tipo": "livro", "nome": "O farol inventado", "autores": "Clara Souza", "paginas": 321})[1]
        self.book = r["titulo"]["id"]

    def stop(self):
        for _ in range(300):
            if not S.KINDLE._is_reading:
                break
            time.sleep(0.01)
        if os.path.exists(S.KINDLE.file):
            os.remove(S.KINDLE.file)

    def open_(self, width=390, theme_name="dark"):
        pg = T.TestScreen.open_(self, width, theme_name)
        self.addCleanup(lambda: self.assertEqual(self.errors, [], "nenhum erro na página"))
        pg.click("#nav [data-v=mais]" if width < 1000 else "#sidebar [data-v=mais]")
        pg.click("[data-a=ir-config]")
        pg.click("[data-a=aba][data-v=integracoes]")
        pg.wait_for_selector("#correria")
        if pg.locator("#kindle").count() and not pg.locator("#kindle [data-a^=ki-]").count():
            pg.click("#kindle h2")
        return pg

    def view(self, pg, text):
        for _ in range(160):
            if text in pg.inner_text("#kindle").replace("\xa0", " "):
                return
            time.sleep(0.05)
        self.fail(f"{text!r} não apareceu: {pg.inner_text('#kindle')}")

    def test_entrar_ver_a_pagina_e_sair(self):
        pg = self.open_()
        self.view(pg, "Entrar na Amazon")
        self.assertEqual(pg.locator("#kindle .choice.on").inner_text().strip(), "Brasil")
        pg.click("#kindle [data-a=ki-pais][data-v=us]")
        self.assertEqual(pg.locator("#kindle .choice.on").inner_text().strip(), "Estados Unidos")
        pg.click("#kindle [data-a=ki-pais][data-v=br]")
        self.default_value(pg, "o Kindle sem a conta")
        self.photo(pg, "entrar")
        pg.click("#kindle [data-a=ki-conectar]")
        self.assertIn("Cole o endereço da Amazon", pg.inner_text("#toast"))
        pg.context.route("https://www.amazon.com/**", lambda r: r.fulfill(body="a Amazon de mentira"))
        with pg.context.expect_page() as new_one:
            pg.click("#kindle [data-a=ki-entrar]")
        new_one.value.wait_for_url("https://www.amazon.com/ap/signin**")
        new_one.value.close()
        pg.fill("#f-kindle", TK.END)
        pg.click("#kindle [data-a=ki-conectar]")
        self.view(pg, "O farol inventado: página 160 de 321 (50%).")
        self.view(pg, "Conectado como Ana")
        self.default_value(pg, "o Kindle conectado")
        self.photo(pg, "conectado")
        self.assertEqual(next(t for t in S.read()["titulos"] if t["id"] == self.book)["pagina"], 160)
        self.a.last["B0INVENTA1"] = (750, 1766900000000)
        pg.click("#kindle [data-a=ki-ler]")
        self.view(pg, "página 241 de 321 (75%)")
        pg.click("#kindle [data-a=ki-sair]")
        self.view(pg, "Entrar na Amazon")
        self.assertIn("Kindle desconectado.", pg.inner_text("#toast"))

    def test_sem_o_total_e_a_entrada_que_acabou(self):
        with S.LOCK:
            d = S.read()
            next(t for t in d["titulos"] if t["id"] == self.book)["paginas"] = None
            S.save_titles(d)
        S.KINDLE.enter("person.ana", "br")
        S.KINDLE.connect("person.ana", TK.END)
        pg = self.open_(1200, "light")
        self.view(pg, "Para marcar a página, ponha o total de páginas na ficha do livro.")
        self.a.change = {"/kindle-library/search": (302, "https://www.amazon.com.br/ap/signin", b""), "exchangetoken": (400, "", b"{}"), "/auth/token": (400, "", b'{"error": "invalid_grant"}')}
        pg.click("#kindle [data-a=ki-ler]")
        self.view(pg, K.AGAIN)
        self.assertTrue(pg.locator("#f-kindle").is_visible())
        self.photo(pg, "de-novo")

    def test_sem_os_livros_o_cartao_some(self):
        S.change_settings({"tipos": {"livro": False}})
        self.assertEqual(self.open_().locator("#kindle").count(), 0)

    def photo(self, pg, name):
        folder = os.environ.get("ODISSEIA_FOTOS")
        if folder:
            pg.locator("#kindle").screenshot(path=os.path.join(folder, f"kindle-{name}.png"))


if __name__ == "__main__":
    unittest.main()
