"""O notice_buttons.py, os botões dos avisos no celular que esperam a resposta por dias: o segredo de cada um, o login de quem toca, uma resposta só, o que
venceu, o app que reinicia e o Home Assistant que cai. Tudo inventado."""
import json
import os
import threading
import time
import unittest

from tests.base import pasta_temp
from services import notice_buttons as B

ANA, BETO = {"id": "person.ana", "nome": "Ana"}, {"id": "person.beto", "nome": "Beto"}


class Base(unittest.TestCase):
    def setUp(self):
        self.arq = os.path.join(pasta_temp(self), "botoes.json")
        self.hora, self.registro, self.feito, self.caidas, self.abertas, self.fim = 1000.0, [], [], 0, 0, threading.Event()
        self.feitos_aqui = []
        self.addCleanup(self.parar)
        self.b = self.novo()

    def parar(self):
        """A escuta de um teste não segue nos outros: ela só acaba quando não há mais botão esperando."""
        self.fim.set()
        for b in self.feitos_aqui:
            b.esquecer()
            linha = b.linha
            if linha:
                linha.join(3)

    def novo(self):
        b = B.Botoes(self.arq, ouvir=self.ouvir, log=lambda *a: self.registro.append(" ".join(map(str, a))), agora=lambda: self.hora, dormir=lambda s: time.sleep(0.01))
        b.fazer["agenda"] = lambda *a: self.feito.append(a)
        self.feitos_aqui.append(b)
        return b

    def ouvir(self, pronto, chegou, segue):
        self.abertas += 1
        if self.caidas:
            self.caidas -= 1
            raise OSError("caiu")
        pronto()
        while segue() and not self.fim.is_set():
            time.sleep(0.01)

    def pedir(self, dado="a1", logins=None, ate=2000):
        return self.b.novos("agenda", dado, {"sim": "Sim", "nao": "Não"}, {"u-ana": ANA} if logins is None else logins, ate)

    def toque(self, acao, login="u-ana", b=None):
        foi = (b or self.b).responder({"data": {"action": acao}, "context": {"user_id": login}})
        fim = time.monotonic() + 3
        while foi and not self.feito and time.monotonic() < fim:
            time.sleep(0.01)
        return foi


class OsBotoes(Base):
    def test_cada_um_com_o_seu_segredo(self):
        a, b = self.pedir(), self.pedir()
        self.assertEqual([x["title"] for x in a], ["Sim", "Não"])
        self.assertEqual(len({x["action"] for x in a + b}), 4)
        self.assertTrue(all(B.ACAO.fullmatch(x["action"]) for x in a + b))
        self.assertEqual(self.pedir(logins={}), [], "sem login, ninguém responderia")
        with open(self.arq, encoding="utf-8") as f:
            self.assertEqual({x["dado"] for x in json.load(f).values()}, {"a1"})

    def test_uma_resposta_so(self):
        ana, beto = self.pedir(), self.pedir(logins={"u-beto": BETO})
        outro = self.pedir("a2")
        self.assertTrue(self.toque(ana[0]["action"]))
        self.assertEqual(self.feito, [("a1", "sim", ANA)])
        for acao, login in ((ana[0], "u-ana"), (ana[1], "u-ana"), (beto[0], "u-beto")):
            self.assertFalse(self.toque(acao["action"], login))
        self.feito.clear()
        self.assertTrue(self.toque(outro[1]["action"]))
        self.assertEqual(self.feito, [("a2", "nao", ANA)])

    def test_o_toque_que_nao_vale(self):
        a = self.pedir()
        for acao, login in ((a[0]["action"], "u-beto"), (a[0]["action"], ""), (a[0]["action"], None), ("CORRERIA_BOTAO_" + "0" * 32, "u-ana"), ("CORRERIA_SIM_" + "0" * 32, "u-ana"), ("", "u-ana")):
            self.assertFalse(self.toque(acao, login))
        for ruim in ({}, {"data": None, "context": 3}, {"data": {"action": a[0]["action"]}}):
            self.assertFalse(self.b.responder(ruim))
        self.assertIn("outro login", " ".join(self.registro))
        self.assertNotIn(a[0]["action"][-32:], " ".join(self.registro), "o segredo não vai para o registro")
        self.hora = 2000
        self.assertFalse(self.toque(a[0]["action"]), "venceu")
        self.assertEqual(self.feito, [])

    def test_tirar_e_esquecer(self):
        a, b = self.pedir(), self.pedir("a2")
        self.b.tirar("agenda", "a1")
        self.assertFalse(self.toque(a[0]["action"]))
        self.assertEqual({x["dado"] for x in self.b.dados().values()}, {"a2"})
        self.b.esquecer()
        self.assertFalse(self.toque(b[0]["action"]))

    def test_o_que_da_errado_fica_no_registro(self):
        self.b.fazer["agenda"] = lambda *a: 1 / 0
        self.assertTrue(self.b.responder({"data": {"action": self.pedir()[0]["action"]}, "context": {"user_id": "u-ana"}}))
        fim = time.monotonic() + 3
        while not self.registro and time.monotonic() < fim:
            time.sleep(0.01)
        self.assertIn("ZeroDivisionError", self.registro[0])


class AEscuta(Base):
    def espera(self, cond):
        fim = time.monotonic() + 3
        while not cond() and time.monotonic() < fim:
            time.sleep(0.01)
        self.assertTrue(cond())

    def test_so_enquanto_ha_botao(self):
        self.b.retomar()
        self.assertEqual(self.abertas, 0)
        self.pedir()
        self.assertEqual(self.abertas, 1)
        self.b.retomar()
        self.assertEqual(self.abertas, 1)
        self.b.tirar("agenda", "a1")
        self.espera(lambda: self.b.linha is None)

    def test_o_app_reiniciou(self):
        a = self.pedir()
        self.fim.set()
        novo = self.novo()
        self.fim = threading.Event()
        self.addCleanup(self.fim.set)
        antes = self.abertas
        novo.retomar()
        self.espera(lambda: self.abertas > antes)
        self.assertTrue(self.toque(a[0]["action"], b=novo))
        self.assertEqual(self.feito, [("a1", "sim", ANA)])

    def test_o_home_assistant_caiu(self):
        self.caidas = 3
        self.pedir()
        self.assertEqual(self.abertas, 4)
        self.assertEqual(sum("caiu" in x for x in self.registro), 1, "uma linha por queda")

    def test_o_arquivo_estragado(self):
        for ruim in ("[1]", "{", '{"x": 3, "y": {"ate": "z"}, "w": {"ate": 5000, "assunto": "nada", "logins": {}}, "v": {"ate": 5000, "assunto": "agenda", "logins": 3}}'):
            with open(self.arq, "w", encoding="utf-8") as f:
                f.write(ruim)
            self.assertEqual(self.novo().dados(), {})

    def test_sem_onde_guardar(self):
        import unittest.mock as mock
        with mock.patch.object(B.notebook, "gravar_so_dono", side_effect=OSError("cheio")):
            a = self.pedir()
        self.assertIn("não consegui guardar", self.registro[0])
        self.assertTrue(self.toque(a[0]["action"]), "vale até reiniciar")


if __name__ == "__main__":
    unittest.main()
