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


class Casa(unittest.TestCase):
    def setUp(self):
        self.a, antes = TK.Amazon(), K.ABRIR
        K.ABRIR = self.a
        self.addCleanup(setattr, K, "ABRIR", antes)
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.arq, self.agora, self.logs, self.moveu = os.path.join(pasta.name, "kindle.json"), 2000.0, [], []
        self.lista = [{"id": "t1", "nome": "O farol inventado", "autores": ["Clara Souza"], "paginas": 321, "pagina": 100},
                      {"id": "t2", "nome": "Receitas de mentira", "autores": ["Rui Prado"], "paginas": None, "pagina": 0}]
        self.k = KC.KindleCasa(self.arq, lambda pid: self.lista if pid == "person.ana" else [], self.mover, lambda *x: self.logs.append(" ".join(map(str, x))), lambda: self.agora)

    def mover(self, tid, n, pid):
        self.moveu.append((tid, n, pid))
        next(t for t in self.lista if t["id"] == tid)["pagina"] = n

    def entrar(self, pid="person.ana"):
        self.k.entrar(pid, "br")
        antes, self.k.atualizar = self.k.atualizar, lambda p: None
        self.k.conectar(pid, TK.FIM)
        self.k.atualizar = antes

    def ler(self, pos=None, pid="person.ana"):
        if pos is not None:
            self.a.ult["B0INVENTA1"] = (pos, 1766800000000 + int(self.agora))
        self.agora += 1900
        self.k.volta()
        return self.k.estado(pid)

    def test_a_pagina_segue_o_kindle(self):
        self.entrar()
        e = self.ler()
        self.assertEqual(self.moveu, [("t1", 160, "person.ana")])
        self.assertEqual((e["conectada"], e["conta"], e["livro"]["nome"], e["livro"]["pagina"], e["livro"]["pct"]), (True, "Ana", "O farol inventado", 160, 50.0))
        self.ler()
        self.assertEqual(len(self.moveu), 1, "parada no Kindle, parada na casa")
        self.ler(600)
        self.ler(550)
        self.assertEqual([n for _, n, _ in self.moveu], [160, 193, 177], "quem pôs a página foi o Kindle: ela o segue também para trás")
        self.lista[0]["pagina"] = 300  # a pessoa marcou à mão, mais adiante
        self.ler(560)
        self.assertEqual(self.lista[0]["pagina"], 300, "a página posta à mão só anda para a frente")
        self.ler(990)
        self.assertEqual(self.lista[0]["pagina"], 318)

    def test_a_primeira_leitura_nao_volta_a_pagina(self):
        self.lista[0]["pagina"] = 250
        self.entrar()
        self.ler()
        self.assertEqual(self.moveu, [])

    def test_meia_hora_e_cada_um_o_seu(self):
        self.entrar()
        self.ler()
        n = len(self.a.pedidos)
        self.agora += 60
        self.k.volta()
        self.assertEqual(len(self.a.pedidos), n, "de meia em meia hora")
        self.assertEqual(self.k.estado("person.beto")["conectada"], False)
        self.assertEqual(self.k.estado(""), {"pessoa": False, "conectada": False})
        for faz in (lambda: self.k.entrar("", "br"), lambda: self.k.conectar("", TK.FIM)):
            self.assertRaisesRegex(ValueError, "não sabe quem é você", faz)
        self.assertNotIn("Atnr", json.dumps(self.k.estado("person.ana")) + " ".join(self.logs), "nenhum código na tela nem no Registro")
        self.assertIsNone(self.k.estado("person.beto")["livro"])

    def test_a_entrada_acabou_e_o_sair(self):
        self.entrar()
        self.a.muda = {"/kindle-library/search": (503, "", b"")}
        e = self.ler()
        self.assertEqual((e["conectada"], e["erro"]), (True, K.SEM_RESPOSTA))
        self.a.muda = {"exchangetoken": (400, "", b"{}"), "/auth/token": (400, "", b'{"error": "invalid_grant"}')}
        self.agora += 5 * 86400
        e = self.ler()
        self.assertEqual((e["conectada"], e["conta"], e["erro"]), (False, "Ana", K.DE_NOVO))
        with open(self.arq, encoding="utf-8") as f:
            self.assertNotIn("Atnr", f.read(), "a entrada que acabou não fica guardada")
        self.a.muda = {}
        self.entrar()
        self.assertEqual(self.k.estado("person.ana")["erro"], "")
        r = self.k.sair("person.ana")
        self.assertEqual((r["conectada"], r["na_amazon"]), (False, True))
        with open(self.arq, encoding="utf-8") as f:
            self.assertEqual(json.load(f), {})
        self.assertFalse(self.k.atualizar("person.ana"))

    def test_saiu_enquanto_lia(self):
        self.entrar()
        normal = K.ler
        self.addCleanup(setattr, K, "ler", normal)

        def ler(*a, **k):
            self.k.sair("person.ana")
            return normal(*a, **k)
        K.ler = ler
        self.assertFalse(self.ler()["conectada"], "o que chegou depois de sair não volta a conta")

    def test_um_erro_de_programa_nao_para_o_laco(self):
        self.entrar()
        self.k.livros = lambda pid: 1 / 0
        self.assertFalse(self.ler()["lendo"])
        self.assertIn("ZeroDivisionError", self.logs[-1])

    def test_arquivo_estragado(self):
        with open(self.arq, "w", encoding="utf-8") as f:
            f.write("{estragado")
        self.assertFalse(self.k.estado("person.ana")["conectada"])
        self.entrar()
        self.assertTrue(self.k.estado("person.ana")["conectada"])


class Rotas(unittest.TestCase):
    """Pela porta do app: a Ana entra, o livro dela em Lendo anda, e o Beto não vê nada disso."""

    def setUp(self):
        support.limpar()
        self.base = support.Servidor.subir()
        S.mudar_ajustes({"tipos": {"livro": True}})
        self.a, antes = TK.Amazon(), K.ABRIR
        K.ABRIR = self.a
        self.addCleanup(setattr, K, "ABRIR", antes)
        self.addCleanup(lambda: os.path.exists(S.KINDLE.arquivo) and os.remove(S.KINDLE.arquivo))

    def como(self, quem, corpo=None):
        return support.pedir(self.base, "POST" if corpo else "GET", "/api/kindle", corpo, {"X-Remote-User-Id": quem})

    def livro(self, nome, quem):
        st, r = support.pedir(self.base, "POST", "/api/titulo", {"acao": "escrever", "tipo": "livro", "nome": nome}, {"X-Remote-User-Id": quem})
        self.assertEqual(st, 200, r)
        return r["titulo"]["id"]

    def test_pelas_rotas(self):
        t = self.livro("O farol inventado", "u-ana")
        S.mudar_titulo({"acao": "mudar", "id": t, "campos": {"paginas": 200, "pagina": 10}})
        st, r = self.como("u-ana", {"acao": "entrar", "pais": "br"})
        self.assertEqual((st, r["url"][:33]), (200, "https://www.amazon.com/ap/signin?"))
        self.assertEqual(self.como("u-ana", {"acao": "conectar", "endereco": "oi"})[0], 400)
        self.assertEqual(self.como("u-beto", {"acao": "conectar", "endereco": TK.FIM})[0], 400, "o Beto não termina a entrada da Ana")
        st, r = self.como("u-ana", {"acao": "conectar", "endereco": TK.FIM})
        self.assertEqual((st, r["conectada"]), (200, True))
        for _ in range(200):
            if not self.como("u-ana")[1]["lendo"]:
                break
            time.sleep(0.02)
        r = self.como("u-ana")[1]
        self.assertEqual((r["erro"], r["livro"]["pagina"]), ("", 100))
        self.assertEqual(next(x for x in S.ler()["titulos"] if x["id"] == t)["pagina"], 100)
        self.assertFalse(self.como("u-beto")[1]["conectada"])
        self.assertEqual(self.como("u-ninguem")[1], {"pessoa": False, "conectada": False})
        self.assertEqual(self.como("u-ana", {"acao": "outra"})[0], 400)
        self.assertFalse(self.como("u-ana", {"acao": "sair"})[1]["conectada"])

    def test_so_os_livros_da_pessoa(self):
        a, b = self.livro("Um", "u-ana"), self.livro("Dois", "u-beto")
        S.mudar_titulo({"acao": "mudar", "id": b, "campos": {"quem": ["person.beto"]}})
        ids = [x["id"] for x in S.kindle_livros("person.ana")]
        self.assertIn(a, ids)
        self.assertNotIn(b, ids)
        S.mudar_ajustes({"tipos": {"livro": False, "filme": True}})
        self.assertEqual(S.kindle_livros("person.ana"), [])


if __name__ == "__main__":
    unittest.main()
