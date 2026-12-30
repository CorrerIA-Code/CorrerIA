"""Onde está o último backup do Home Assistant. O que o canal de dentro dele responde (backup/info), em palavras de casa; sem resposta, com outra
versão dele ou com qualquer dúvida, só a data, sem inventar «Só em casa»."""
import threading
import unittest
from datetime import datetime, timedelta, timezone
import unittest.mock as mock

from tests.base import import_server

S = import_server()
B, Q, Home = S.backup_ha, S, S.house_assist.Home
NOW = datetime(2026, 12, 26, 12, tzinfo=timezone.utc)
HOME, DRIVE, ONE = "hassio.local", "google_drive.conta_da_ana", "onedrive.x1"
NAMES = {"google_drive": "Google Drive", "onedrive": "OneDrive", "onedrive_for_business": "OneDrive for Business", "cloud": "Home Assistant Cloud"}  # como o Home Assistant chama cada uma
SECRET = "chave-inventada-que-nao-sai-daqui"


def iso(hour_list):
    return (NOW - timedelta(hours=hour_list)).isoformat()


def backup(hour_list=3, places=(HOME,), failed=(), auto=True):
    return {"backup_id": f"b{hour_list}", "date": iso(hour_list), "name": "Automatic backup", "with_automatic_settings": auto,
            "agents": {x: {"protected": True, "size": 1} for x in places}, "failed_agent_ids": list(failed)}


def info(*backups, errors=None, keys=None, **more):
    return {"agent_errors": errors or {}, "agent_error_translations": keys or {}, "backups": list(backups), "state": "idle",
            "last_completed_automatic_backup": backups[0]["date"] if backups else None,
            "last_attempted_automatic_backup": backups[0]["date"] if backups else None, **more}


def row(i, chosen=(HOME,), known_items=(HOME, DRIVE, ONE), states=()):
    return B.row(list(states), B.summary(i, lambda: None if chosen is None else list(chosen), lambda: list(known_items), lambda which_ones: {k: v for k, v in NAMES.items() if k in which_ones}), NOW)


def sensor(hour_list, suffix="automatic_backup"):
    return {"entity_id": f"sensor.backup_last_successful_{suffix}", "state": iso(hour_list), "attributes": {}}


class Where(unittest.TestCase):
    def test_so_em_casa(self):
        self.assertEqual(row(info(backup())), {"dia": "hoje", "dias": 0, "onde": "só em casa", "motivos": [], "tom": "atrasado", "tipo": "casa"})
        self.assertEqual(row(info(backup(places=("backup.local",))))["onde"], "só em casa", "sem o Supervisor")

    def test_os_lugares(self):
        for places, sentence in (((HOME, DRIVE), "em casa e no Google Drive"), ((DRIVE,), "no Google Drive"),
                               ((HOME, ONE, DRIVE), "em casa, no Google Drive e no OneDrive"), ((HOME, "cloud.cloud"), "em casa e no Home Assistant Cloud"),
                               ((HOME, "hassio.copia_da_sala"), "em casa e na pasta de rede copia da sala"),
                               ((HOME, ONE, "onedrive_for_business.y"), "em casa, no OneDrive e no OneDrive for Business"), ((HOME, "nuvem_exemplo.z"), "em casa e no Nuvem Exemplo")):
            with self.subTest(lugares=places):
                r = row(info(backup(places=places)))
                self.assertEqual((r["onde"], r["tom"], r["tipo"]), (sentence, "hoje", ""))

    def test_na_duvida_so_a_data(self):
        so_data = {"dia": "hoje", "dias": 0, "onde": "", "motivos": [], "tom": "", "tipo": ""}
        for name, r in (("o Google Drive não respondeu agora", row(info(backup(), errors={DRIVE: "Failed to list backups"}))),
                        ("as escolhas têm um lugar que saiu do ar", row(info(backup()), chosen=(HOME, DRIVE))),
                        ("sem ver as escolhas", row(info(backup()), chosen=None)),
                        ("sem dizer os lugares", row(info(backup(places=())))),
                        ("sem um backup automático na lista", row(info(backup(auto=False))))):
            with self.subTest(name):
                self.assertEqual(r, so_data)
        self.assertEqual(B.row([], B.summary(info(backup())), NOW), so_data, "sem como perguntar")
        self.assertEqual(row(info(backup()), chosen=(HOME,))["onde"], "só em casa", "e aqui não há dúvida")

    def test_o_canal_que_mudou(self):
        for r in (None, [], {}, {"backups": {}}, {"backups": [backup()]}, {"last_completed_automatic_backup": None}):
            self.assertIsNone(B.summary(r))
        self.assertIsNone(B.row([], None), "sem o sensor e sem o canal, sem a linha")
        self.assertEqual(B.row([sensor(50)], None, NOW)["dia"], "há 2 dias")

    def test_ainda_nao_houve(self):
        self.assertEqual(row(info())["dia"], None)
        self.assertEqual(B.row([{"entity_id": "sensor.backup_last_successful_automatic_backup", "state": "unknown"}])["dia"], None)

    def test_a_data(self):
        self.assertEqual([B.day(NOW - timedelta(hours=h), NOW) for h in (-2, 3, 30, 80)], ["hoje", "hoje", "ontem", "há 3 dias"])
        self.assertEqual(B.day(datetime.now(timezone.utc)), "hoje")
        self.assertEqual(B._data("2026-12-01T03:00:00").tzinfo is not None, True)
        self.assertIsNone(B.sensor([sensor(1, "automatic_backup_size")]), "o do tamanho não é a data")
        stale, new_item = info(backup(80)), sensor(3)
        self.assertEqual(row(stale, states=[new_item]), {"dia": "hoje", "dias": 0, "onde": "", "motivos": [], "tom": "", "tipo": ""}, "a leitura é do backup de antes")
        self.assertEqual(row(info(backup(3)), states=[sensor(80)])["dia"], "hoje", "o envio falhou: o sensor ficou no de antes")


class Failed(unittest.TestCase):
    def test_o_motivo(self):
        for error, key, known_items, reason in (
                ("", "", (HOME, DRIVE), "O envio para o Google Drive falhou"), ("", "", (HOME,), "O Google Drive está desconectado"),
                ("Failed", "agent_authentication_failed", (HOME, DRIVE), "O Google Drive pede para entrar de novo"),
                ("Backup operation timed out", "", (HOME, DRIVE), "O Google Drive não respondeu"),
                ("The user's Drive storage quota has been exceeded", "", (HOME, DRIVE), "Falta espaço no Google Drive")):
            with self.subTest(reason):
                r = row(info(backup(failed=(DRIVE,)), errors={DRIVE: error} if error else {}, keys={DRIVE: {"translation_key": key}} if key else {}), known_items=known_items)
                self.assertEqual((r["onde"], r["motivos"], r["tom"], r["tipo"], r["falhou"]), ("só em casa", [reason], "atrasado", "envio", "o Google Drive"))

    def test_um_chegou_e_o_outro_nao(self):
        r = row(info(backup(places=(HOME, ONE), failed=(DRIVE, "cloud.cloud", HOME, ONE))), known_items=(HOME, ONE, DRIVE))
        self.assertEqual((r["onde"], r["falhou"]), ("em casa e no OneDrive", "o Google Drive e o Home Assistant Cloud"))
        self.assertEqual(r["motivos"], ["O envio para o Google Drive falhou", "O Home Assistant Cloud está desconectado"])

    def test_o_de_hoje_nem_comecou(self):
        before = backup(30, (HOME, DRIVE))
        for hour_list, state, reasons in ((2, "idle", ["O de hoje falhou"]), (26, "idle", ["O de ontem falhou"]), (2, "create_backup", []), (29.95, "idle", [])):
            with self.subTest(horas=hour_list, state=state):
                r = row(info(before, state=state, last_attempted_automatic_backup=iso(hour_list)))
                self.assertEqual((r["dia"], r["onde"], r["motivos"], r["tom"], r["tipo"]), ("ontem", "em casa e no Google Drive", reasons, "atrasado" if reasons else "hoje", ""))
        r = row(info(backup(200, (HOME, DRIVE)), last_attempted_automatic_backup=iso(60)))
        self.assertEqual(r["motivos"], ["A última tentativa falhou"])


class Reading(unittest.TestCase):
    def setUp(self):
        self.requests, self.log, self.now = [], [], 100.0
        self.response = {"backup/info": info(backup()), "backup/agents/info": {"agents": [{"agent_id": HOME, "name": "x"}]}, "manifest/list": [{"domain": k, "name": v} for k, v in NAMES.items()],
                         "backup/config/info": {"config": {"create_backup": {"agent_ids": [HOME], "password": SECRET}}}}

        def command(cmd):
            self.requests.append(cmd["type"])
            r = self.response[cmd["type"]]
            if isinstance(r, Exception):
                raise r
            return r
        self.b = B.Backup(command, lambda *a: self.log.append(" ".join(map(str, a))), lambda: self.now)

    def test_guarda_uma_hora_e_le_de_novo_com_um_backup_novo(self):
        self.assertEqual(self.b.view([sensor(30)], wait=5)["fora"], [])
        self.assertEqual(self.requests, ["backup/info", "backup/config/info"], "as escolhas só para confirmar que não há outro lugar")
        self.b.view([sensor(30)], wait=5)
        self.assertEqual(len(self.requests), 2, "guardada")
        self.response["backup/info"] = info(backup(places=(HOME, DRIVE)))
        self.assertEqual(self.b.view([sensor(3)], wait=5)["fora"], [DRIVE], "o sensor mudou")
        self.now += B.VALID_SEC
        self.b.view([sensor(3)], wait=5)
        self.assertEqual(self.requests[2:], ["backup/info", "manifest/list"] * 2, "a hora passou")

    def test_a_chave_que_abre_as_copias_nao_passa(self):
        self.b.view([], wait=5)
        self.assertNotIn(SECRET, repr(vars(self.b)) + " ".join(self.log))

    def test_a_tela_nao_espera(self):
        release = threading.Event()
        correct = self.b.command
        self.b.command = lambda cmd: (release.wait(5), correct(cmd))[1]
        self.assertIsNone(self.b.view([]))
        thread = self.b.thread
        self.assertIsNone(self.b.view([]), "uma leitura por vez")
        self.assertIs(self.b.thread, thread)
        release.set()
        thread.join(5)
        self.assertEqual(self.b.view([])["casa"], True)

    def test_sem_resposta_volta_para_a_data_e_avisa_uma_vez(self):
        self.b.view([], wait=5)
        for r in (OSError("fora do ar"), {"outro": "formato"}, OSError("fora do ar")):
            self.response["backup/info"] = r
            self.now += B.VALID_SEC
            self.assertIsNone(self.b.view([], wait=5))
        self.assertEqual(self.log, ["Backup do Home Assistant: não consegui ver onde ele está: fora do ar"])
        n = len(self.requests)
        self.b.view([], wait=5)
        self.assertEqual(len(self.requests), n, "espera dez minutos para tentar de novo")
        self.response["backup/info"] = info(backup(places=(HOME, DRIVE)))
        self.now += B.RETRY_SEC
        self.assertEqual(self.b.view([], wait=5)["fora"], [DRIVE])

    def test_os_lugares_que_o_home_assistant_nao_diz(self):
        for r in (OSError("caiu " + SECRET), {"config": {}}, None, {"config": {"create_backup": {"agent_ids": "x"}}}):
            with self.subTest(r=str(r)[:20]):
                self.response["backup/config/info"] = r
                self.now += B.VALID_SEC
                self.assertTrue(self.b.view([], wait=5)["duvida"])
        self.assertNotIn(SECRET, " ".join(self.log), "nem no erro")
        self.response.update({"backup/info": info(backup(failed=(DRIVE,)))})
        self.now += B.VALID_SEC
        self.assertEqual(self.b.view([], wait=5)["falhou"], [{"lugar": ("o", "Google Drive"), "motivo": "O Google Drive está desconectado"}])


class Names(unittest.TestCase):
    def test_o_nome_vem_do_home_assistant(self):
        asked = []

        def command(cmd):
            asked.append(cmd)
            if cmd["type"] == "manifest/list":
                if isinstance(self.manifests, Exception):
                    raise self.manifests
                return self.manifests
            return info(backup(places=(HOME, "servico_novo.conta_da_ana", "hassio.sala")))
        self.manifests = [{"domain": "servico_novo", "name": "  Serviço   Novo "}, {"domain": "outra", "name": "Outra"}, "lixo"]
        b = B.Backup(command, lambda *a: None)
        b.read(())
        self.assertEqual(asked[-1], {"type": "manifest/list", "integrations": ["servico_novo"]}, "só as integrações dos lugares, sem a conta")
        self.assertEqual(B.row([], b.v, NOW)["onde"], "em casa, no Serviço Novo e na pasta de rede sala")
        self.manifests = OSError("fora do ar")
        b.read(())
        self.assertEqual(B.row([], b.v, NOW)["onde"], "em casa, no Servico Novo e na pasta de rede sala", "sem o nome, o código dela em palavras")


class InScreens(unittest.TestCase):
    def test_o_casa_em_dia(self):
        L = lambda i, **kw: Q._home_up_to_date([], NOW, B.summary(i, lambda: [HOME], lambda: [HOME, DRIVE], **kw))[-1]  # noqa: E731
        self.assertEqual(L(info(backup())), {"nome": "Último backup", "valor": "hoje · Só em casa", "tom": "atrasado", "backup": {"tipo": "casa", "lugar": "", "motivo": ""}})
        self.assertEqual(L(info(backup(places=(HOME, DRIVE)))), {"nome": "Último backup", "valor": "hoje · Em casa e no Google Drive", "tom": "hoje"})
        self.assertEqual(L(info(backup(failed=(DRIVE,)))), {"nome": "Último backup", "valor": "hoje · Só em casa · O envio para o Google Drive falhou", "tom": "atrasado",
                                                         "backup": {"tipo": "envio", "lugar": "o Google Drive", "motivo": "O envio para o Google Drive falhou"}})
        self.assertEqual(L(info()), {"nome": "Último backup", "valor": "ainda não houve"})
        with_ = Q.model_rows("casa_em_dia", [], {}, {"casa:backup": dict(S.BACKUP_BOARD_SAMPLE, quando=datetime.now(timezone.utc))})
        self.assertEqual(with_[-1]["valor"], "hoje · Em casa e no Google Drive")

    def test_o_casa_manutencao(self):
        def says(i):
            c = Home(lambda x: [], None, lambda *a: None, backup=lambda est: B.summary(i, lambda: [HOME], lambda: [HOME, DRIVE]) if i else None)
            return c.upkeep(NOW).splitlines()[-1]
        self.assertEqual(says(info(backup())), "Último backup do Home Assistant: hoje, só em casa.")
        self.assertEqual(says(info(backup(200, (HOME, DRIVE)))), "Último backup do Home Assistant: há 8 dias, em casa e no Google Drive: faz mais de uma semana.")
        self.assertEqual(says(info(backup(failed=(DRIVE,)))), "Último backup do Home Assistant: hoje, só em casa. O envio para o Google Drive falhou.")
        self.assertEqual(says(info()), "Ainda não há um backup automático feito.")
        self.assertIn("Não sei do último backup", says(None))

    def test_no_servidor(self):
        read_data = B.summary(info(backup(places=(HOME, DRIVE))))
        with mock.patch.object(S, "TOKEN", ""), mock.patch.object(S, "DEV", False):
            self.assertIsNone(S.backup_board())
        with mock.patch.object(S, "TOKEN", ""), mock.patch.object(S, "DEV", True):
            self.assertEqual(S.backup_board()["fora"], ["google_drive.exemplo"])
        with mock.patch.object(S, "TOKEN", "t"), mock.patch.object(S, "board_states", lambda: ([sensor(3)], {})), \
                mock.patch.object(S.ws_ha, "ask", side_effect=lambda url, token, cmd, timeout: info(backup(places=(HOME, DRIVE)))) as ws:
            S.BACKUP.is_valid = 0
            self.addCleanup(setattr, S.BACKUP, "is_valid", 0)
            self.assertIn("casa:backup", S._board_readings(lambda *p: "casa_em_dia" in p))
            S.BACKUP.thread.join(5)
            self.assertEqual(S.backup_board(), read_data)
            self.assertEqual(S.HOME.backup([sensor(3)]), read_data)
        self.assertEqual(ws.call_count, 2, "as cópias e os nomes dos lugares")
        self.assertEqual(ws.call_args.kwargs, {"timeout": S.BACKUP_WS_SEC})


if __name__ == "__main__":
    unittest.main()
