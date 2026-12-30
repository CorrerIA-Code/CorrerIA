"""O notice_buttons.py, os botões dos avisos no celular que esperam a resposta por dias: o segredo de cada um, o login de quem toca, uma resposta só, o que
venceu, o app que reinicia e o Home Assistant que cai. Tudo inventado."""
import json
import os
import threading
import time
import unittest

from tests.base import temp_folder
from services import notice_buttons as B

ANA, BETO = {"id": "person.ana", "nome": "Ana"}, {"id": "person.beto", "nome": "Beto"}


class Base(unittest.TestCase):
    def setUp(self):
        self.file = os.path.join(temp_folder(self), "botoes.json")
        self.time, self.log, self.done, self.fallen, self.open_ones, self.end = 1000.0, [], [], 0, 0, threading.Event()
        self.done_here = []
        self.addCleanup(self.stop)
        self.b = self.new_item()

    def stop(self):
        """A escuta de um teste não segue nos outros: ela só acaba quando não há mais botão esperando."""
        self.end.set()
        for b in self.done_here:
            b.forget()
            row = b.row
            if row:
                row.join(3)

    def new_item(self):
        b = B.Buttons(self.file, listen=self.listen, log=lambda *a: self.log.append(" ".join(map(str, a))), now=lambda: self.time, snooze=lambda s: time.sleep(0.01))
        b.make["agenda"] = lambda *a: self.done.append(a)
        self.done_here.append(b)
        return b

    def listen(self, is_ready, arrived, follows):
        self.open_ones += 1
        if self.fallen:
            self.fallen -= 1
            raise OSError("caiu")
        is_ready()
        while follows() and not self.end.is_set():
            time.sleep(0.01)

    def ask_for(self, datum="a1", logins=None, until=2000):
        return self.b.new_ones("agenda", datum, {"sim": "Sim", "nao": "Não"}, {"u-ana": ANA} if logins is None else logins, until)

    def tap(self, action, login="u-ana", b=None):
        was_done = (b or self.b).answer({"data": {"action": action}, "context": {"user_id": login}})
        end = time.monotonic() + 3
        while was_done and not self.done and time.monotonic() < end:
            time.sleep(0.01)
        return was_done


class TheButtons(Base):
    def test_cada_um_com_o_seu_segredo(self):
        a, b = self.ask_for(), self.ask_for()
        self.assertEqual([x["title"] for x in a], ["Sim", "Não"])
        self.assertEqual(len({x["action"] for x in a + b}), 4)
        self.assertTrue(all(B.ACTION.fullmatch(x["action"]) for x in a + b))
        self.assertEqual(self.ask_for(logins={}), [], "sem login, ninguém responderia")
        with open(self.file, encoding="utf-8") as f:
            self.assertEqual({x["dado"] for x in json.load(f).values()}, {"a1"})

    def test_uma_resposta_so(self):
        ana, beto = self.ask_for(), self.ask_for(logins={"u-beto": BETO})
        other = self.ask_for("a2")
        self.assertTrue(self.tap(ana[0]["action"]))
        self.assertEqual(self.done, [("a1", "sim", ANA)])
        for action, login in ((ana[0], "u-ana"), (ana[1], "u-ana"), (beto[0], "u-beto")):
            self.assertFalse(self.tap(action["action"], login))
        self.done.clear()
        self.assertTrue(self.tap(other[1]["action"]))
        self.assertEqual(self.done, [("a2", "nao", ANA)])

    def test_o_toque_que_nao_vale(self):
        a = self.ask_for()
        for action, login in ((a[0]["action"], "u-beto"), (a[0]["action"], ""), (a[0]["action"], None), ("CORRERIA_BOTAO_" + "0" * 32, "u-ana"), ("CORRERIA_SIM_" + "0" * 32, "u-ana"), ("", "u-ana")):
            self.assertFalse(self.tap(action, login))
        for bad in ({}, {"data": None, "context": 3}, {"data": {"action": a[0]["action"]}}):
            self.assertFalse(self.b.answer(bad))
        self.assertIn("outro login", " ".join(self.log))
        self.assertNotIn(a[0]["action"][-32:], " ".join(self.log), "o segredo não vai para o registro")
        self.time = 2000
        self.assertFalse(self.tap(a[0]["action"]), "venceu")
        self.assertEqual(self.done, [])

    def test_tirar_e_esquecer(self):
        a, b = self.ask_for(), self.ask_for("a2")
        self.b.remove("agenda", "a1")
        self.assertFalse(self.tap(a[0]["action"]))
        self.assertEqual({x["dado"] for x in self.b.data().values()}, {"a2"})
        self.b.forget()
        self.assertFalse(self.tap(b[0]["action"]))

    def test_o_que_da_errado_fica_no_registro(self):
        self.b.make["agenda"] = lambda *a: 1 / 0
        self.assertTrue(self.b.answer({"data": {"action": self.ask_for()[0]["action"]}, "context": {"user_id": "u-ana"}}))
        end = time.monotonic() + 3
        while not self.log and time.monotonic() < end:
            time.sleep(0.01)
        self.assertIn("ZeroDivisionError", self.log[0])


class TheListening(Base):
    def waits(self, cond):
        end = time.monotonic() + 3
        while not cond() and time.monotonic() < end:
            time.sleep(0.01)
        self.assertTrue(cond())

    def test_so_enquanto_ha_botao(self):
        self.b.resume()
        self.assertEqual(self.open_ones, 0)
        self.ask_for()
        self.assertEqual(self.open_ones, 1)
        self.b.resume()
        self.assertEqual(self.open_ones, 1)
        self.b.remove("agenda", "a1")
        self.waits(lambda: self.b.row is None)

    def test_o_app_reiniciou(self):
        a = self.ask_for()
        self.end.set()
        new_item = self.new_item()
        self.end = threading.Event()
        self.addCleanup(self.end.set)
        before = self.open_ones
        new_item.resume()
        self.waits(lambda: self.open_ones > before)
        self.assertTrue(self.tap(a[0]["action"], b=new_item))
        self.assertEqual(self.done, [("a1", "sim", ANA)])

    def test_o_home_assistant_caiu(self):
        self.fallen = 3
        self.ask_for()
        self.assertEqual(self.open_ones, 4)
        self.assertEqual(sum("caiu" in x for x in self.log), 1, "uma linha por queda")

    def test_o_arquivo_estragado(self):
        for bad in ("[1]", "{", '{"x": 3, "y": {"ate": "z"}, "w": {"ate": 5000, "assunto": "nada", "logins": {}}, "v": {"ate": 5000, "assunto": "agenda", "logins": 3}}'):
            with open(self.file, "w", encoding="utf-8") as f:
                f.write(bad)
            self.assertEqual(self.new_item().data(), {})

    def test_sem_onde_guardar(self):
        import unittest.mock as mock
        with mock.patch.object(B.notebook, "write_owner_only", side_effect=OSError("cheio")):
            a = self.ask_for()
        self.assertIn("não consegui guardar", self.log[0])
        self.assertTrue(self.tap(a[0]["action"]), "vale até reiniciar")


if __name__ == "__main__":
    unittest.main()
