"""O Kindle com a Amazon respondendo de outro jeito: o desvio que pede para entrar de novo e o que não pede, o livro que não diz a posição ou o fim, e o que a pessoa vê depois.
A Amazon é a de mentira do test_kindle.py, com o relógio de hoje em dia."""
import io
import json
import os
import tempfile
import unittest
import urllib.error
from unittest import mock

from tests import support  # noqa: F401 (vem antes: põe a pasta do app e a dos dados)
from tests import test_kindle as TK
from integrations import kindle as K, kindle_accounts as KC

NOW = 1_764_000_000  # 24/11/2025
ONE, TWO = "B0INVENTA1", "B0INVENTA2"


def page(**more):
    return json.dumps(more).encode()


class Answers(unittest.TestCase):
    def setUp(self):
        self.a, before = TK.Amazon(), K.OPEN
        K.OPEN = self.a
        self.addCleanup(setattr, K, "OPEN", before)
        self.s = {"pais": "br", "renovar": "Atnr|renova-inventado", "conta": "Ana", "cookies": {"session-id": "135-1"}, "cookies_em": NOW - 86400}

    def error(self, kind, does, where=""):
        with self.assertRaises(K.KindleError, msg=where) as e:
            does()
        self.assertEqual(e.exception.kind, kind, f"{where} {e.exception}")

    def read(self, asin=ONE, **more):
        return K.read({**self.s, **more}, lambda x: x["asin"] == asin, now=NOW)

    def library(self, answer):
        self.a.change = {"/kindle-library/search": answer}
        return lambda: K.read(self.s, lambda _: False, now=NOW)

    def test_o_desvio_que_pede_para_entrar(self):
        for goes in ("https://www.amazon.com.br/ap/cvf/request", "https://www.amazon.com.br/gp/signin", "https://ler.amazon.com.br/landing"):
            self.a.change = {"/kindle-library/search": (302, goes, b"")}
            self.error("sessao", lambda: K.read({**self.s, "cookies_em": NOW}, now=NOW), goes)
        self.a.change = {"/kindle-library/search": (401, "", b"")}
        self.error("sessao", lambda: K.read({**self.s, "cookies_em": NOW}, now=NOW))

    def test_o_desvio_chega_com_o_endereco(self):
        answer = lambda code, hdr: urllib.error.HTTPError("http://x", code, "", hdr, io.BytesIO(b"texto"))  # noqa: E731
        for hdr, goes in (({"Location": "https://www.amazon.com.br/ap/signin"}, "https://www.amazon.com.br/ap/signin"), ({}, "")):
            with mock.patch.object(K._opener, "open", side_effect=answer(302, hdr)):
                self.assertEqual(K._open("GET", "https://ler.amazon.com.br/", {}, None), (302, goes, b"texto"))

    def test_o_que_nao_acaba_com_a_entrada(self):
        self.error("mudou", self.library((302, "https://ler.amazon.com.br/manutencao", b"")))
        self.error("mudou", self.library((402, "", b"")))
        self.a.change = {"startReading": (401, "", b"")}
        self.error("mudou", lambda: self.read())  # a chave do leitor, e não a da conta
        self.error("rede", self.library((500, "", b"")))
        self.a.change = {"exchangetoken": (400, "", b"{}"), "/auth/token": (400, "", b'{"error": "server_busy"}')}
        self.error("rede", lambda: self.read(cookies={}))
        self.a.change["/auth/token"] = (200, "", b"{}")
        self.error("rede", lambda: self.read(cookies={}))

    def test_sem_resposta_pergunta_uma_vez_so(self):
        does = self.library((503, "", b""))
        self.error("rede", does)
        self.assertEqual(len(self.a.requests), 1)

    def test_os_cookies_valem_quatro_dias(self):
        self.read()
        self.assertFalse([u for _, u, _, _ in self.a.requests if "exchangetoken" in u], "de ontem, ainda valem")
        _, s = self.read(cookies_em=NOW - 5 * 86400)
        asked = next((h, b) for _, u, h, b in self.a.requests if "exchangetoken" in u)
        self.assertEqual((asked[0]["Content-Type"], s["cookies_em"]), ("application/x-www-form-urlencoded", NOW))
        self.assertIn("Amazon Alexa", asked[0]["User-Agent"], "o pedido vai em nome do aparelho, e não do navegador")

    def test_a_resposta_embrulhada(self):
        books = {"itemsList": [{"asin": ONE, "title": "O farol inventado", "authors": ["Souza, Clara"], "percentageRead": 7}]}
        self.assertEqual([(x["nome"], x["pct"]) for x in self.library((200, "", page(statusCode=200, headers={}, body=json.dumps(books))))()[0]], [("O farol inventado", 7.0)])

    def test_o_livro_que_nao_comeca_no_zero(self):
        self.a.change = {"amazonaws.com": (200, "", page(startPosition=100, endPosition=1200))}
        self.assertEqual(self.read()[0][0]["pct"], 50.0, "500 depois dos 100 do começo, de 1.200")

    def test_o_fim_que_esta_na_pagina_do_livro(self):
        self.a.change = {"amazonaws.com": (404, "", b""), "/?asin=": (200, "", b'var deviceToken = {"deviceSessionToken":"t1"}; x="{\\x22mostRecentPositionRead\\x22:9,\\x22endReadingPosition\\x22:2000}"')}
        self.assertEqual(self.read()[0][0]["pct"], 25.0, "a posição 500, que a Amazon disse, de 2.000")
        self.a.change = {"startReading": (200, "", page(metadataUrl="https://x.s3.amazonaws.com/a.jsonp")), "/?asin=": self.a.change["/?asin="]}
        self.assertEqual(self.read()[0][0]["pct"], 0.9, "a posição 9, da página, dos 1.000 do arquivo do tamanho")

    def test_a_leitura_mais_nova_entre_os_aparelhos(self):
        reads = [{"position": 700, "syncTime": 1_764_000_000_000}, {"position": 250, "syncTime": 1_765_000_000_000}, {"position": 900}, None]
        self.a.change = {"startReading": (200, "", page(lastPageReadData=reads, metadataUrl="https://x.s3.amazonaws.com/a.jsonp"))}
        self.assertEqual(self.read()[0][0]["pct"], 25.0, "a do último aparelho, também quando ela voltou a página")

    def test_sem_a_posicao_em_lugar_nenhum(self):
        self.a.change = {"startReading": (200, "", page(metadataUrl="https://x.s3.amazonaws.com/a.jsonp"))}
        self.assertEqual(self.read(TWO)[0][1]["pct"], 12.0)

    def test_sem_a_posicao_fica_a_da_biblioteca(self):
        self.a.change = {"amazonaws.com": (404, "", b"")}
        self.assertEqual(self.read(TWO)[0][1]["pct"], 12.0)

    def test_uma_palavra_so_precisa_do_autor_dos_dois(self):
        self.assertFalse(K.same({"nome": "Farol: o começo", "autores": ["Clara Souza"]}, {"nome": "Farol", "autores": []}))
        self.assertTrue(K.same({"nome": "Farol: o começo", "autores": ["Clara Souza"]}, {"nome": "Farol", "autores": ["Clara Souza"]}))
        self.assertTrue(K.same({"nome": "Farol Inventado (edição de luxo)", "autores": []}, {"nome": "Farol Inventado", "autores": []}), "com duas, o nome basta")


class Seen(unittest.TestCase):
    """O que a pessoa vê depois de cada leitura."""

    def setUp(self):
        self.a, before = TK.Amazon(), K.OPEN
        K.OPEN = self.a
        self.addCleanup(setattr, K, "OPEN", before)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.now, self.has_moved = float(NOW), []
        self.book = {"id": "t1", "nome": "O farol inventado", "autores": ["Clara Souza"], "paginas": 10, "pagina": 0}
        self.k = KC.HomeKindle(os.path.join(folder.name, "kindle.json"), lambda _: [self.book], self.move, clock=lambda: self.now)
        self.k._store("person.ana", {"sessao": {"pais": "us", "renovar": "Atnr|renova", "conta": "Ana", "cookies": {"session-id": "1"}, "cookies_em": NOW}})

    def move(self, tid, n, pid):
        self.has_moved.append(n)
        self.book["pagina"] = n

    def read(self, pos):
        self.a.last[ONE] = (pos, 1766800000000)
        self.now += 1900
        self.k.back()
        return self.k.state("person.ana")

    def test_o_pais_e_a_hora_da_leitura(self):
        e = self.read(500)
        self.assertEqual((e["pais"], e["em"]), ("us", "2025-11-24T16:31:40+00:00"))
        self.a.change = {"/kindle-library/search": (403, "", b""), "exchangetoken": (400, "", b"{}"), "/auth/token": (400, "", b'{"error": "invalid_grant"}')}
        e = self.read(500)
        self.assertEqual((e["conectada"], e["pais"], e["conta"]), (False, "us", "Ana"), "para entrar de novo, na conta do mesmo país")

    def test_a_mesma_pagina_nao_conta_como_lida(self):
        self.read(500)
        self.read(520)
        self.assertEqual(self.has_moved, [5], "52% de 10 páginas ainda é a página 5")

    def test_sair_tira_o_aparelho_da_conta(self):
        self.assertTrue(self.k.leave("person.ana")["na_amazon"])
        self.assertTrue([u for _, u, _, _ in self.a.requests if u.endswith("/auth/deregister")])


if __name__ == "__main__":
    unittest.main()
