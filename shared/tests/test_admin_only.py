"""admin_only.py (igual nos cinco apps em Python): só quem administra o Home Assistant importa, restaura e apaga tudo."""
import unittest

from shared import admin_only as A

HOME = [{"id": "u-ana", "is_owner": True, "group_ids": ["system-admin"]},
        {"id": "u-carla", "is_owner": False, "group_ids": ["system-admin"]},
        {"id": "u-beto", "is_owner": False, "group_ids": ["system-users"]},
        {"id": "u-davi"}, "lixo"]


class AdminsOnly(unittest.TestCase):
    def setUp(self):
        self.requests = []

    def ws(self, command):
        self.requests.append(command)
        return HOME

    def fell(self, command):
        raise OSError("caiu")

    def test_o_dono_e_os_administradores_podem_e_os_outros_nao(self):
        self.assertIs(A.manages(self.ws, "u-ana"), True)
        self.assertIs(A.manages(self.ws, "u-carla"), True)
        self.assertIs(A.manages(self.ws, "u-beto"), False)
        self.assertIs(A.manages(self.ws, "u-davi"), False)
        self.assertIs(A.manages(self.ws, "u-que-saiu"), False)
        self.assertEqual(self.requests[0], {"type": "config/auth/list"})

    def test_sem_ninguem_identificado_so_no_modo_de_desenvolvimento(self):
        self.assertIs(A.manages(self.ws, ""), False)
        self.assertIs(A.manages(self.ws, None, dev=True), True)
        self.assertEqual(self.requests, [])
        self.assertIs(A.manages(self.ws, "u-beto", dev=True), False)

    def test_sem_a_resposta_ninguem_apaga_na_duvida(self):
        self.assertIsNone(A.manages(self.fell, "u-ana"))
        self.assertIsNone(A.manages(lambda c: None, "u-ana"))
        self.assertEqual(A.refusal(self.fell, "u-ana", "zerar"), (503, A.DONT_KNOW))

    def test_a_recusa_diz_o_que_so_quem_administra_faz(self):
        self.assertIsNone(A.refusal(self.ws, "u-ana", "zerar"))
        for action, sentence in (("importar", "Só quem administra importa dados."),
                            ("restaurar", "Só quem administra restaura uma cópia."),
                            ("zerar", "Só quem administra apaga tudo.")):
            self.assertEqual(A.refusal(self.ws, "u-beto", action), (403, sentence))
