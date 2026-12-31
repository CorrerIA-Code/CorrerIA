"""Configurações › Dados › Criar backup sozinho: o app cria o mesmo backup do Criar backup quando não há nenhum dos últimos 7 dias. Ligado de início;
nada é criado com o arquivo dos dados estragado, com a casa vazia, sem a pasta share, com pouco espaço livre nem dois ao mesmo tempo. O dia vem no
pedido: nada depende do relógio nem do disco deste computador."""
import os
import threading
import unittest
import unittest.mock
import zipfile
from datetime import datetime, timedelta

from support import Scenario, spoils

TODAY = datetime(2026, 12, 25, 10, 0, 0)


class AutoBackup(Scenario):
    def setUp(self):
        super().setUp()
        self.config(lista=[{"produto": "Café Serra Azul"}])

    def put(self, when):
        """Um backup deste dia na pasta share."""
        os.makedirs(self.S.SHARE, exist_ok=True)
        with zipfile.ZipFile(os.path.join(self.S.SHARE, f"economia-{when:%Y%m%d-%H%M%S}.zip"), "w") as z:
            z.writestr("config.json", "{}")

    def test_um_por_semana(self):
        S = self.S
        self.assertTrue(S.missing_backup(TODAY), "nenhum ainda")
        self.put(TODAY - timedelta(days=7))
        self.assertTrue(S.missing_backup(TODAY), "o de sete dias já conta como velho")
        self.put(TODAY - timedelta(days=6, hours=23, minutes=59))
        self.assertFalse(S.missing_backup(TODAY), "o de menos de sete dias, seja da pessoa ou o sozinho")
        self.assertTrue(S.missing_backup(TODAY + timedelta(minutes=1)), "um minuto depois, faz falta de novo")
        self.assertTrue(S.missing_backup(TODAY - timedelta(days=30)), "os com a data no futuro (o relógio estava errado) não contam")

    def test_o_novo_fica_mesmo_com_os_outros_no_futuro(self):
        S = self.S
        self.config(lista=[{"produto": "Café Serra Azul"}], opcoes={"backup_guardar": 1})
        self.put(datetime(2099, 1, 1))  # o relógio estava adiantado quando ele foi feito
        self.assertEqual([S.create_backup()], [b["nome"] for b in S.list_backups()])

    def test_as_versoes_novas_ficam_mesmo_com_as_outras_no_futuro(self):
        S = self.S
        os.makedirs(S.VERSIONS, exist_ok=True)
        for f in os.listdir(S.VERSIONS):
            os.remove(os.path.join(S.VERSIONS, f))
        for day in range(1, 4):
            with open(os.path.join(S.VERSIONS, f"config-2099010{day}-120000-auto.json"), "w", encoding="utf-8") as f:
                f.write("{}")
        with unittest.mock.patch.dict(S._version, ultima=S.time.time() + 400 * 86400):  # a última foi feita com o relógio adiantado
            name = S.store_version("auto")
            self.assertTrue(name, "a próxima não espera o relógio chegar lá")
            self.assertIn(name, os.listdir(S.VERSIONS))
        self.assertEqual(len(os.listdir(S.VERSIONS)), 3)

    def test_cria_o_mesmo_do_criar_backup(self):
        S = self.S
        name = S.auto_backup()
        self.assertEqual([b["nome"] for b in S.list_backups()], [name])
        with zipfile.ZipFile(os.path.join(S.SHARE, name)) as z:
            self.assertIn("Café Serra Azul", z.read("config.json").decode())
        self.assertIsNone(S.auto_backup(), "já há um desta semana")
        self.assertEqual(len(S.list_backups()), 1)

    def test_desligado_vazia_ou_com_o_arquivo_estragado_nada_e_criado(self):
        S = self.S
        self.config(lista=[{"produto": "Café Serra Azul"}], opcoes={"backup_auto": False})
        self.assertIsNone(S.auto_backup())
        self.config(cep="", lista=[])
        self.assertTrue(S.empty_home(S.load_config()))
        self.assertIsNone(S.auto_backup(), "a casa vazia")
        for field in ({"cep": "01001-000"}, {"lista": ["Café"]}, {"historico": [{"produto": "Café"}]}, {"reposicao": [{"nome": "Filtro"}]}, {"cupons_meus": [{"id": "c1"}]}):
            self.assertFalse(S.empty_home(field), field)
        self.config(lista=[{"produto": "Café Serra Azul"}])
        spoils(S, S.CONFIG)
        for v in os.listdir(S.VERSIONS) if os.path.isdir(S.VERSIONS) else []:
            os.remove(os.path.join(S.VERSIONS, v))
        self.assertTrue(S.data_did_not_open())
        self.assertIsNone(S.auto_backup(), "senão, os bons sairiam um a um")
        self.assertEqual(S.list_backups(), [])

    def test_sem_a_pasta_share(self):
        S = self.S
        with unittest.mock.patch.object(S, "share_ok", return_value=False):
            self.assertIsNone(S.auto_backup())

    def test_com_pouco_espaco_livre_ele_espera(self):
        S = self.S
        self.assertNotIn("sem_espaco", S.screen_backups(), "com espaço, a tela nem fica sabendo")
        disco = unittest.mock.Mock(free=1_999_999_999)
        with unittest.mock.patch.object(S, "BACKUP_FREE", 2_000_000_000), unittest.mock.patch.object(S.shutil, "disk_usage", return_value=disco) as question:
            self.assertIsNone(S.auto_backup())
            question.assert_called_with(S.SHARE)
            self.assertEqual(S.list_backups(), [])
            self.assertTrue(any("falta espaço livre" in m for m in self.log), self.log)
            self.assertEqual(S.screen_backups(), {"disponivel": True, "backups": [], "sem_espaco": True})
            self.assertTrue(S.create_backup(), "o Criar backup continua valendo")
            disco.free = 2_000_000_000
            self.assertFalse(S.without_space())
            self.assertNotIn("sem_espaco", S.screen_backups())
            question.side_effect = OSError("a pasta que não existe")
            self.assertFalse(S.without_space(), "sem como perguntar, vale como tem espaço")

    def test_nunca_dois_ao_mesmo_tempo(self):
        S = self.S
        is_ready, release, r = threading.Event(), threading.Event(), []

        def delay_time():
            is_ready.set()
            release.wait(10)
            return "economia-20261225-100000.zip"
        with unittest.mock.patch.object(S, "_create_backup", side_effect=delay_time) as creates:
            t = threading.Thread(target=lambda: r.append(S.create_backup()))
            t.start()
            self.assertTrue(is_ready.wait(10))
            self.assertIsNone(S.auto_backup(), "a pessoa está criando um agora")
            release.set()
            t.join(10)
        self.assertEqual((r, creates.call_count), (["economia-20261225-100000.zip"], 1))
        self.assertTrue(S.auto_backup(), "acabou: agora pode")

    def test_olha_um_minuto_depois_de_abrir_e_de_hora_em_hora(self):
        S = self.S
        wait_list = []

        def sleeps(s):
            wait_list.append(s)
            if len(wait_list) == 4:
                raise SystemExit
        S.BACKUP_WAIT = 60
        with unittest.mock.patch.object(S.time, "sleep", side_effect=sleeps), \
                unittest.mock.patch.object(S, "auto_backup", side_effect=[None, S.SearchError("sem espaço"), None]) as look:
            with self.assertRaises(SystemExit):
                S.backup_loop()
        self.assertEqual((wait_list, look.call_count), ([60, 3600, 3600, 3600], 3))
        self.assertTrue(any("backup sozinho: sem espaço" in m for m in self.log), "o erro fica no registro, e ele tenta de novo dali a uma hora")

    def test_o_comecar_do_zero_guarda_a_escolha(self):
        S = self.S
        self.config(lista=[{"produto": "Café Serra Azul"}], opcoes={"backup_auto": False})
        S.reset()
        self.assertFalse(S.option("backup_auto"))


if __name__ == "__main__":
    unittest.main()
