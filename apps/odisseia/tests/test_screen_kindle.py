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
    setUpClass = classmethod(T.TestTela.setUpClass.__func__)
    tearDownClass = classmethod(T.TestTela.tearDownClass.__func__)
    padrao = T.TestTela.padrao

    def setUp(self):
        T.TestTela.setUp(self)
        self.a, antes = TK.Amazon(), K.ABRIR
        K.ABRIR = self.a
        self.addCleanup(setattr, K, "ABRIR", antes)
        self.addCleanup(self.parar)
        S.mudar_ajustes({"tipos": {"filme": True, "serie": True, "jogo": True, "livro": True}})
        r = support.pedir(self.base, "POST", "/api/titulo", {"acao": "escrever", "tipo": "livro", "nome": "O farol inventado", "autores": "Clara Souza", "paginas": 321})[1]
        self.livro = r["titulo"]["id"]

    def parar(self):
        for _ in range(300):
            if not S.KINDLE._lendo:
                break
            time.sleep(0.01)
        if os.path.exists(S.KINDLE.arquivo):
            os.remove(S.KINDLE.arquivo)

    def abrir(self, largura=390, tema="dark"):
        pg = T.TestTela.abrir(self, largura, tema)
        self.addCleanup(lambda: self.assertEqual(self.erros, [], "nenhum erro na página"))
        pg.click("#nav [data-v=mais]" if largura < 1000 else "#lado [data-v=mais]")
        pg.click("[data-a=ir-config]")
        pg.click("[data-a=aba][data-v=integracoes]")
        pg.wait_for_selector("#correria")
        if pg.locator("#kindle").count() and not pg.locator("#kindle [data-a^=ki-]").count():
            pg.click("#kindle h2")
        return pg

    def ver(self, pg, texto):
        for _ in range(160):
            if texto in pg.inner_text("#kindle").replace("\xa0", " "):
                return
            time.sleep(0.05)
        self.fail(f"{texto!r} não apareceu: {pg.inner_text('#kindle')}")

    def test_entrar_ver_a_pagina_e_sair(self):
        pg = self.abrir()
        self.ver(pg, "Entrar na Amazon")
        self.assertEqual(pg.locator("#kindle .escolha.on").inner_text().strip(), "Brasil")
        pg.click("#kindle [data-a=ki-pais][data-v=us]")
        self.assertEqual(pg.locator("#kindle .escolha.on").inner_text().strip(), "Estados Unidos")
        pg.click("#kindle [data-a=ki-pais][data-v=br]")
        self.padrao(pg, "o Kindle sem a conta")
        self.foto(pg, "entrar")
        pg.click("#kindle [data-a=ki-conectar]")
        self.assertIn("Cole o endereço da Amazon", pg.inner_text("#toast"))
        pg.context.route("https://www.amazon.com/**", lambda r: r.fulfill(body="a Amazon de mentira"))
        with pg.context.expect_page() as nova:
            pg.click("#kindle [data-a=ki-entrar]")
        nova.value.wait_for_url("https://www.amazon.com/ap/signin**")
        nova.value.close()
        pg.fill("#f-kindle", TK.FIM)
        pg.click("#kindle [data-a=ki-conectar]")
        self.ver(pg, "O farol inventado: página 160 de 321 (50%).")
        self.ver(pg, "Conectado como Ana")
        self.padrao(pg, "o Kindle conectado")
        self.foto(pg, "conectado")
        self.assertEqual(next(t for t in S.ler()["titulos"] if t["id"] == self.livro)["pagina"], 160)
        self.a.ult["B0INVENTA1"] = (750, 1766900000000)
        pg.click("#kindle [data-a=ki-ler]")
        self.ver(pg, "página 241 de 321 (75%)")
        pg.click("#kindle [data-a=ki-sair]")
        self.ver(pg, "Entrar na Amazon")
        self.assertIn("Kindle desconectado.", pg.inner_text("#toast"))

    def test_sem_o_total_e_a_entrada_que_acabou(self):
        with S.TRAVA:
            d = S.ler()
            next(t for t in d["titulos"] if t["id"] == self.livro)["paginas"] = None
            S.salvar_titulos(d)
        S.KINDLE.entrar("person.ana", "br")
        S.KINDLE.conectar("person.ana", TK.FIM)
        pg = self.abrir(1200, "light")
        self.ver(pg, "Para marcar a página, ponha o total de páginas na ficha do livro.")
        self.a.muda = {"/kindle-library/search": (302, "https://www.amazon.com.br/ap/signin", b""), "exchangetoken": (400, "", b"{}"), "/auth/token": (400, "", b'{"error": "invalid_grant"}')}
        pg.click("#kindle [data-a=ki-ler]")
        self.ver(pg, K.DE_NOVO)
        self.assertTrue(pg.locator("#f-kindle").is_visible())
        self.foto(pg, "de-novo")

    def test_sem_os_livros_o_cartao_some(self):
        S.mudar_ajustes({"tipos": {"livro": False}})
        self.assertEqual(self.abrir().locator("#kindle").count(), 0)

    def foto(self, pg, nome):
        pasta = os.environ.get("ODISSEIA_FOTOS")
        if pasta:
            pg.locator("#kindle").screenshot(path=os.path.join(pasta, f"kindle-{nome}.png"))


if __name__ == "__main__":
    unittest.main()
