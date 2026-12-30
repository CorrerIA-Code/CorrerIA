"""O Kindle de cada pessoa da casa (kindle_accounts.py e as rotas): quem entra vê só o seu, a página da lista segue o Kindle, e a entrada que acabou pede
para entrar de novo. A Amazon é a de mentira do test_kindle.py; os livros, inventados."""
import json
import os
import tempfile
import time
import unittest

from tests import support
from tests import test_kindle as TK
from tests.support import S

from integrations import kindle as K  # noqa: E402 (o caminho é o do test_kindle)
from integrations import kindle_accounts as KC  # noqa: E402


class Home(unittest.TestCase):
    def setUp(self):
        self.a, before = TK.Amazon(), K.OPEN
        K.OPEN = self.a
        self.addCleanup(setattr, K, "OPEN", before)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file, self.now, self.logs, self.has_moved = os.path.join(folder.name, "kindle.json"), 2000.0, [], []
        self.item_list = [{"id": "t1", "nome": "O farol inventado", "autores": ["Clara Souza"], "paginas": 321, "pagina": 100},
                      {"id": "t2", "nome": "Receitas de mentira", "autores": ["Rui Prado"], "paginas": None, "pagina": 0}]
        self.k = KC.HomeKindle(self.file, lambda pid: self.item_list if pid == "person.ana" else [], self.move, lambda *x: self.logs.append(" ".join(map(str, x))), lambda: self.now)

    def move(self, tid, n, pid):
        self.has_moved.append((tid, n, pid))
        next(t for t in self.item_list if t["id"] == tid)["pagina"] = n

    def enter(self, pid="person.ana"):
        self.k.enter(pid, "br")
        before, self.k.refresh = self.k.refresh, lambda p: None
        self.k.connect(pid, TK.END)
        self.k.refresh = before

    def read(self, pos=None, pid="person.ana"):
        if pos is not None:
            self.a.last["B0INVENTA1"] = (pos, 1766800000000 + int(self.now))
        self.now += 1900
        self.k.back()
        return self.k.state(pid)

    def test_a_pagina_segue_o_kindle(self):
        self.enter()
        e = self.read()
        self.assertEqual(self.has_moved, [("t1", 160, "person.ana")])
        self.assertEqual((e["conectada"], e["conta"], e["livro"]["nome"], e["livro"]["pagina"], e["livro"]["pct"]), (True, "Ana", "O farol inventado", 160, 50.0))
        self.read()
        self.assertEqual(len(self.has_moved), 1, "parada no Kindle, parada na casa")
        self.read(600)
        self.read(550)
        self.assertEqual([n for _, n, _ in self.has_moved], [160, 193, 177], "quem pôs a página foi o Kindle: ela o segue também para trás")
        self.item_list[0]["pagina"] = 300  # a pessoa marcou à mão, mais adiante
        self.read(560)
        self.assertEqual(self.item_list[0]["pagina"], 300, "a página posta à mão só anda para a frente")
        self.read(990)
        self.assertEqual(self.item_list[0]["pagina"], 318)

    def test_a_primeira_leitura_nao_volta_a_pagina(self):
        self.item_list[0]["pagina"] = 250
        self.enter()
        self.read()
        self.assertEqual(self.has_moved, [])

    def test_meia_hora_e_cada_um_o_seu(self):
        self.enter()
        self.read()
        n = len(self.a.requests)
        self.now += 60
        self.k.back()
        self.assertEqual(len(self.a.requests), n, "de meia em meia hora")
        self.assertEqual(self.k.state("person.beto")["conectada"], False)
        self.assertEqual(self.k.state(""), {"pessoa": False, "conectada": False})
        for does in (lambda: self.k.enter("", "br"), lambda: self.k.connect("", TK.END)):
            self.assertRaisesRegex(ValueError, "não sabe quem é você", does)
        self.assertNotIn("Atnr", json.dumps(self.k.state("person.ana")) + " ".join(self.logs), "nenhum código na tela nem no Registro")
        self.assertIsNone(self.k.state("person.beto")["livro"])

    def test_a_entrada_acabou_e_o_sair(self):
        self.enter()
        self.a.change = {"/kindle-library/search": (503, "", b"")}
        e = self.read()
        self.assertEqual((e["conectada"], e["erro"]), (True, K.NO_ANSWER))
        self.a.change = {"exchangetoken": (400, "", b"{}"), "/auth/token": (400, "", b'{"error": "invalid_grant"}')}
        self.now += 5 * 86400
        e = self.read()
        self.assertEqual((e["conectada"], e["conta"], e["erro"]), (False, "Ana", K.AGAIN))
        with open(self.file, encoding="utf-8") as f:
            self.assertNotIn("Atnr", f.read(), "a entrada que acabou não fica guardada")
        self.a.change = {}
        self.enter()
        self.assertEqual(self.k.state("person.ana")["erro"], "")
        r = self.k.leave("person.ana")
        self.assertEqual((r["conectada"], r["na_amazon"]), (False, True))
        with open(self.file, encoding="utf-8") as f:
            self.assertEqual(json.load(f), {})
        self.assertFalse(self.k.refresh("person.ana"))

    def test_saiu_enquanto_lia(self):
        self.enter()
        normal = K.read
        self.addCleanup(setattr, K, "read", normal)

        def read(*a, **k):
            self.k.leave("person.ana")
            return normal(*a, **k)
        K.read = read
        self.assertFalse(self.read()["conectada"], "o que chegou depois de sair não volta a conta")

    def test_um_erro_de_programa_nao_para_o_laco(self):
        self.enter()
        self.k.books = lambda pid: 1 / 0
        self.assertFalse(self.read()["lendo"])
        self.assertIn("ZeroDivisionError", self.logs[-1])

    def test_arquivo_estragado(self):
        with open(self.file, "w", encoding="utf-8") as f:
            f.write("{estragado")
        self.assertFalse(self.k.state("person.ana")["conectada"])
        self.enter()
        self.assertTrue(self.k.state("person.ana")["conectada"])


class RouteList(unittest.TestCase):
    """Pela porta do app: a Ana entra, o livro dela em Lendo anda, e o Beto não vê nada disso."""

    def setUp(self):
        support.clear()
        self.base = support.Server.do_upload()
        S.change_settings({"tipos": {"livro": True}})
        self.a, before = TK.Amazon(), K.OPEN
        K.OPEN = self.a
        self.addCleanup(setattr, K, "OPEN", before)
        self.addCleanup(lambda: os.path.exists(S.KINDLE.file) and os.remove(S.KINDLE.file))

    def how(self, who, body=None):
        return support.ask_for(self.base, "POST" if body else "GET", "/api/kindle", body, {"X-Remote-User-Id": who})

    def book(self, name, who):
        st, r = support.ask_for(self.base, "POST", "/api/titulo", {"acao": "escrever", "tipo": "livro", "nome": name}, {"X-Remote-User-Id": who})
        self.assertEqual(st, 200, r)
        return r["titulo"]["id"]

    def test_pelas_rotas(self):
        t = self.book("O farol inventado", "u-ana")
        S.change_title({"acao": "mudar", "id": t, "campos": {"paginas": 200, "pagina": 10}})
        st, r = self.how("u-ana", {"acao": "entrar", "pais": "br"})
        self.assertEqual((st, r["url"][:33]), (200, "https://www.amazon.com/ap/signin?"))
        self.assertEqual(self.how("u-ana", {"acao": "conectar", "endereco": "oi"})[0], 400)
        self.assertEqual(self.how("u-beto", {"acao": "conectar", "endereco": TK.END})[0], 400, "o Beto não termina a entrada da Ana")
        st, r = self.how("u-ana", {"acao": "conectar", "endereco": TK.END})
        self.assertEqual((st, r["conectada"]), (200, True))
        for _ in range(200):
            if not self.how("u-ana")[1]["lendo"]:
                break
            time.sleep(0.02)
        r = self.how("u-ana")[1]
        self.assertEqual((r["erro"], r["livro"]["pagina"]), ("", 100))
        self.assertEqual(next(x for x in S.read()["titulos"] if x["id"] == t)["pagina"], 100)
        self.assertFalse(self.how("u-beto")[1]["conectada"])
        self.assertEqual(self.how("u-ninguem")[1], {"pessoa": False, "conectada": False})
        self.assertEqual(self.how("u-ana", {"acao": "outra"})[0], 400)
        self.assertFalse(self.how("u-ana", {"acao": "sair"})[1]["conectada"])

    def test_so_os_livros_da_pessoa(self):
        a, b = self.book("Um", "u-ana"), self.book("Dois", "u-beto")
        S.change_title({"acao": "mudar", "id": b, "campos": {"quem": ["person.beto"]}})
        ids = [x["id"] for x in S.kindle_books("person.ana")]
        self.assertIn(a, ids)
        self.assertNotIn(b, ids)
        S.change_settings({"tipos": {"livro": False, "filme": True}})
        self.assertEqual(S.kindle_books("person.ana"), [])


if __name__ == "__main__":
    unittest.main()
