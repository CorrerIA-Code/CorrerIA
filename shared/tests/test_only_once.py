"""O only_once.py: um pedido que demora (a IA) acontece uma vez só, mesmo que a tela mande de novo. Igual nos apps que têm o arquivo."""
import threading
import time
import unittest

from shared import only_once as U


class TestOnce(unittest.TestCase):
    def setUp(self):
        self.done_list = []
        self.u = U.Once(waits=20)

    def ask_for(self, number, who="ana", value="oi", u=None):
        return (u or self.u).make(who, number, lambda: self.done_list.append(value) or "feito", lambda: f"agora {len(self.done_list)}")

    def test_o_mesmo_numero_so_faz_uma_vez(self):
        self.assertEqual(self.ask_for("n1"), "feito")
        self.assertEqual([self.ask_for("n1"), self.ask_for("n1")], ["agora 1", "agora 1"])
        self.assertEqual(self.done_list, ["oi"])

    def test_numeros_e_pessoas_diferentes_sao_pedidos_diferentes(self):
        self.assertEqual([self.ask_for("n1"), self.ask_for("n2"), self.ask_for("n1", who="beto")], ["feito"] * 3)
        self.assertEqual(len(self.done_list), 3)

    def test_sem_numero_faz_sempre(self):
        self.assertEqual([self.ask_for(None), self.ask_for(""), self.ask_for(None)], ["feito"] * 3)

    def test_o_segundo_espera_o_primeiro_acabar(self):
        started, release, responses = threading.Event(), threading.Event(), []

        def delay_time():
            started.set()
            release.wait(20)
            self.done_list.append("oi")
            return "feito"
        t1 = threading.Thread(target=lambda: responses.append(self.u.make("ana", "n1", delay_time, lambda: "agora")))
        t1.start()
        self.assertTrue(started.wait(20))
        t2 = threading.Thread(target=lambda: responses.append(self.u.make("ana", "n1", delay_time, lambda: f"agora {len(self.done_list)}")))
        t2.start()
        time.sleep(0.1)
        self.assertEqual(responses, [])  # nenhum dos dois respondeu antes da hora
        release.set()
        t1.join(20)
        t2.join(20)
        self.assertEqual((sorted(responses), self.done_list), (["agora 1", "feito"], ["oi"]))

    def test_o_erro_vale_para_os_dois_e_da_para_tentar_de_novo(self):
        started, release, errors = threading.Event(), threading.Event(), []

        def line_break():
            started.set()
            release.wait(20)
            raise ValueError("A IA está fora do ar.")

        def attempt_to():
            try:
                self.u.make("ana", "n1", line_break, lambda: "agora")
            except ValueError as e:
                errors.append(str(e))
        t1 = threading.Thread(target=attempt_to)
        t1.start()
        self.assertTrue(started.wait(20))
        t2 = threading.Thread(target=attempt_to)
        t2.start()
        time.sleep(0.1)
        release.set()
        t1.join(20)
        t2.join(20)
        self.assertEqual(errors, ["A IA está fora do ar."] * 2)
        self.assertEqual(self.ask_for("n1"), "feito")  # o mesmo número, outra vez: faz

    def test_quem_espera_demais_le_o_que_fazer(self):
        u, release = U.Once(waits=0.05), threading.Event()
        t = threading.Thread(target=lambda: u.make("ana", "n1", lambda: release.wait(20), lambda: "agora"))
        t.start()
        try:
            while not u._requests:
                time.sleep(0.01)
            with self.assertRaisesRegex(ValueError, "demorando"):
                self.ask_for("n1", u=u)
        finally:
            release.set()
            t.join(20)
        self.assertEqual(self.done_list, [])

    def test_o_que_acabou_ha_muito_tempo_sai_da_memoria(self):
        hour = [0.0]
        u = U.Once(stashes=100, clock=lambda: hour[0])
        self.ask_for("n1", u=u)
        hour[0] = 99
        self.assertEqual(self.ask_for("n1", u=u), "agora 1")
        hour[0] = 101
        self.assertEqual(self.ask_for("n2", u=u), "feito")
        self.assertEqual(list(u._requests), [("ana", "n2")])
