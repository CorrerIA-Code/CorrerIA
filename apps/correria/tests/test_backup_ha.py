"""Onde está o último backup do Home Assistant. O que o canal de dentro dele responde (backup/info), em palavras de casa; sem resposta, com outra
versão dele ou com qualquer dúvida, só a data, sem inventar «Só em casa»."""
import threading
import unittest
from datetime import datetime, timedelta, timezone
import unittest.mock as mock

from tests.base import importar_servidor

S = importar_servidor()
B, Q, Casa = S.backup_ha, S, S.house_assist.Casa
AGORA = datetime(2026, 12, 26, 12, tzinfo=timezone.utc)
CASA, DRIVE, ONE = "hassio.local", "google_drive.conta_da_ana", "onedrive.x1"
NAMES = {"google_drive": "Google Drive", "onedrive": "OneDrive", "onedrive_for_business": "OneDrive for Business", "cloud": "Home Assistant Cloud"}  # como o Home Assistant chama cada uma
SEGREDO = "chave-inventada-que-nao-sai-daqui"


def iso(horas):
    return (AGORA - timedelta(hours=horas)).isoformat()


def copia(horas=3, lugares=(CASA,), falhou=(), auto=True):
    return {"backup_id": f"b{horas}", "date": iso(horas), "name": "Automatic backup", "with_automatic_settings": auto,
            "agents": {x: {"protected": True, "size": 1} for x in lugares}, "failed_agent_ids": list(falhou)}


def info(*copias, erros=None, chaves=None, **mais):
    return {"agent_errors": erros or {}, "agent_error_translations": chaves or {}, "backups": list(copias), "state": "idle",
            "last_completed_automatic_backup": copias[0]["date"] if copias else None,
            "last_attempted_automatic_backup": copias[0]["date"] if copias else None, **mais}


def linha(i, escolhidos=(CASA,), conhecidos=(CASA, DRIVE, ONE), estados=()):
    return B.linha(list(estados), B.resumo(i, lambda: None if escolhidos is None else list(escolhidos), lambda: list(conhecidos), lambda quais: {k: v for k, v in NAMES.items() if k in quais}), AGORA)


def sensor(horas, sufixo="automatic_backup"):
    return {"entity_id": f"sensor.backup_last_successful_{sufixo}", "state": iso(horas), "attributes": {}}


class Onde(unittest.TestCase):
    def test_so_em_casa(self):
        self.assertEqual(linha(info(copia())), {"dia": "hoje", "dias": 0, "onde": "só em casa", "motivos": [], "tom": "atrasado", "tipo": "casa"})
        self.assertEqual(linha(info(copia(lugares=("backup.local",))))["onde"], "só em casa", "sem o Supervisor")

    def test_os_lugares(self):
        for lugares, frase in (((CASA, DRIVE), "em casa e no Google Drive"), ((DRIVE,), "no Google Drive"),
                               ((CASA, ONE, DRIVE), "em casa, no Google Drive e no OneDrive"), ((CASA, "cloud.cloud"), "em casa e no Home Assistant Cloud"),
                               ((CASA, "hassio.copia_da_sala"), "em casa e na pasta de rede copia da sala"),
                               ((CASA, ONE, "onedrive_for_business.y"), "em casa, no OneDrive e no OneDrive for Business"), ((CASA, "nuvem_exemplo.z"), "em casa e no Nuvem Exemplo")):
            with self.subTest(lugares=lugares):
                r = linha(info(copia(lugares=lugares)))
                self.assertEqual((r["onde"], r["tom"], r["tipo"]), (frase, "hoje", ""))

    def test_na_duvida_so_a_data(self):
        so_data = {"dia": "hoje", "dias": 0, "onde": "", "motivos": [], "tom": "", "tipo": ""}
        for nome, r in (("o Google Drive não respondeu agora", linha(info(copia(), erros={DRIVE: "Failed to list backups"}))),
                        ("as escolhas têm um lugar que saiu do ar", linha(info(copia()), escolhidos=(CASA, DRIVE))),
                        ("sem ver as escolhas", linha(info(copia()), escolhidos=None)),
                        ("sem dizer os lugares", linha(info(copia(lugares=())))),
                        ("sem um backup automático na lista", linha(info(copia(auto=False))))):
            with self.subTest(nome):
                self.assertEqual(r, so_data)
        self.assertEqual(B.linha([], B.resumo(info(copia())), AGORA), so_data, "sem como perguntar")
        self.assertEqual(linha(info(copia()), escolhidos=(CASA,))["onde"], "só em casa", "e aqui não há dúvida")

    def test_o_canal_que_mudou(self):
        for r in (None, [], {}, {"backups": {}}, {"backups": [copia()]}, {"last_completed_automatic_backup": None}):
            self.assertIsNone(B.resumo(r))
        self.assertIsNone(B.linha([], None), "sem o sensor e sem o canal, sem a linha")
        self.assertEqual(B.linha([sensor(50)], None, AGORA)["dia"], "há 2 dias")

    def test_ainda_nao_houve(self):
        self.assertEqual(linha(info())["dia"], None)
        self.assertEqual(B.linha([{"entity_id": "sensor.backup_last_successful_automatic_backup", "state": "unknown"}])["dia"], None)

    def test_a_data(self):
        self.assertEqual([B.dia(AGORA - timedelta(hours=h), AGORA) for h in (-2, 3, 30, 80)], ["hoje", "hoje", "ontem", "há 3 dias"])
        self.assertEqual(B.dia(datetime.now(timezone.utc)), "hoje")
        self.assertEqual(B._data("2026-12-01T03:00:00").tzinfo is not None, True)
        self.assertIsNone(B.sensor([sensor(1, "automatic_backup_size")]), "o do tamanho não é a data")
        velho, novo = info(copia(80)), sensor(3)
        self.assertEqual(linha(velho, estados=[novo]), {"dia": "hoje", "dias": 0, "onde": "", "motivos": [], "tom": "", "tipo": ""}, "a leitura é do backup de antes")
        self.assertEqual(linha(info(copia(3)), estados=[sensor(80)])["dia"], "hoje", "o envio falhou: o sensor ficou no de antes")


class Falhou(unittest.TestCase):
    def test_o_motivo(self):
        for erro, chave, conhecidos, motivo in (
                ("", "", (CASA, DRIVE), "O envio para o Google Drive falhou"), ("", "", (CASA,), "O Google Drive está desconectado"),
                ("Failed", "agent_authentication_failed", (CASA, DRIVE), "O Google Drive pede para entrar de novo"),
                ("Backup operation timed out", "", (CASA, DRIVE), "O Google Drive não respondeu"),
                ("The user's Drive storage quota has been exceeded", "", (CASA, DRIVE), "Falta espaço no Google Drive")):
            with self.subTest(motivo):
                r = linha(info(copia(falhou=(DRIVE,)), erros={DRIVE: erro} if erro else {}, chaves={DRIVE: {"translation_key": chave}} if chave else {}), conhecidos=conhecidos)
                self.assertEqual((r["onde"], r["motivos"], r["tom"], r["tipo"], r["falhou"]), ("só em casa", [motivo], "atrasado", "envio", "o Google Drive"))

    def test_um_chegou_e_o_outro_nao(self):
        r = linha(info(copia(lugares=(CASA, ONE), falhou=(DRIVE, "cloud.cloud", CASA, ONE))), conhecidos=(CASA, ONE, DRIVE))
        self.assertEqual((r["onde"], r["falhou"]), ("em casa e no OneDrive", "o Google Drive e o Home Assistant Cloud"))
        self.assertEqual(r["motivos"], ["O envio para o Google Drive falhou", "O Home Assistant Cloud está desconectado"])

    def test_o_de_hoje_nem_comecou(self):
        antes = copia(30, (CASA, DRIVE))
        for horas, state, motivos in ((2, "idle", ["O de hoje falhou"]), (26, "idle", ["O de ontem falhou"]), (2, "create_backup", []), (29.95, "idle", [])):
            with self.subTest(horas=horas, state=state):
                r = linha(info(antes, state=state, last_attempted_automatic_backup=iso(horas)))
                self.assertEqual((r["dia"], r["onde"], r["motivos"], r["tom"], r["tipo"]), ("ontem", "em casa e no Google Drive", motivos, "atrasado" if motivos else "hoje", ""))
        r = linha(info(copia(200, (CASA, DRIVE)), last_attempted_automatic_backup=iso(60)))
        self.assertEqual(r["motivos"], ["A última tentativa falhou"])


class Leitura(unittest.TestCase):
    def setUp(self):
        self.pedidos, self.log, self.agora = [], [], 100.0
        self.resposta = {"backup/info": info(copia()), "backup/agents/info": {"agents": [{"agent_id": CASA, "name": "x"}]}, "manifest/list": [{"domain": k, "name": v} for k, v in NAMES.items()],
                         "backup/config/info": {"config": {"create_backup": {"agent_ids": [CASA], "password": SEGREDO}}}}

        def comando(cmd):
            self.pedidos.append(cmd["type"])
            r = self.resposta[cmd["type"]]
            if isinstance(r, Exception):
                raise r
            return r
        self.b = B.Backup(comando, lambda *a: self.log.append(" ".join(map(str, a))), lambda: self.agora)

    def test_guarda_uma_hora_e_le_de_novo_com_um_backup_novo(self):
        self.assertEqual(self.b.ver([sensor(30)], esperar=5)["fora"], [])
        self.assertEqual(self.pedidos, ["backup/info", "backup/config/info"], "as escolhas só para confirmar que não há outro lugar")
        self.b.ver([sensor(30)], esperar=5)
        self.assertEqual(len(self.pedidos), 2, "guardada")
        self.resposta["backup/info"] = info(copia(lugares=(CASA, DRIVE)))
        self.assertEqual(self.b.ver([sensor(3)], esperar=5)["fora"], [DRIVE], "o sensor mudou")
        self.agora += B.VALE_SEG
        self.b.ver([sensor(3)], esperar=5)
        self.assertEqual(self.pedidos[2:], ["backup/info", "manifest/list"] * 2, "a hora passou")

    def test_a_chave_que_abre_as_copias_nao_passa(self):
        self.b.ver([], esperar=5)
        self.assertNotIn(SEGREDO, repr(vars(self.b)) + " ".join(self.log))

    def test_a_tela_nao_espera(self):
        solta = threading.Event()
        certo = self.b.comando
        self.b.comando = lambda cmd: (solta.wait(5), certo(cmd))[1]
        self.assertIsNone(self.b.ver([]))
        fio = self.b.fio
        self.assertIsNone(self.b.ver([]), "uma leitura por vez")
        self.assertIs(self.b.fio, fio)
        solta.set()
        fio.join(5)
        self.assertEqual(self.b.ver([])["casa"], True)

    def test_sem_resposta_volta_para_a_data_e_avisa_uma_vez(self):
        self.b.ver([], esperar=5)
        for r in (OSError("fora do ar"), {"outro": "formato"}, OSError("fora do ar")):
            self.resposta["backup/info"] = r
            self.agora += B.VALE_SEG
            self.assertIsNone(self.b.ver([], esperar=5))
        self.assertEqual(self.log, ["Backup do Home Assistant: não consegui ver onde ele está: fora do ar"])
        n = len(self.pedidos)
        self.b.ver([], esperar=5)
        self.assertEqual(len(self.pedidos), n, "espera dez minutos para tentar de novo")
        self.resposta["backup/info"] = info(copia(lugares=(CASA, DRIVE)))
        self.agora += B.TENTAR_SEG
        self.assertEqual(self.b.ver([], esperar=5)["fora"], [DRIVE])

    def test_os_lugares_que_o_home_assistant_nao_diz(self):
        for r in (OSError("caiu " + SEGREDO), {"config": {}}, None, {"config": {"create_backup": {"agent_ids": "x"}}}):
            with self.subTest(r=str(r)[:20]):
                self.resposta["backup/config/info"] = r
                self.agora += B.VALE_SEG
                self.assertTrue(self.b.ver([], esperar=5)["duvida"])
        self.assertNotIn(SEGREDO, " ".join(self.log), "nem no erro")
        self.resposta.update({"backup/info": info(copia(falhou=(DRIVE,)))})
        self.agora += B.VALE_SEG
        self.assertEqual(self.b.ver([], esperar=5)["falhou"], [{"lugar": ("o", "Google Drive"), "motivo": "O Google Drive está desconectado"}])


class Names(unittest.TestCase):
    def test_o_nome_vem_do_home_assistant(self):
        asked = []

        def command(cmd):
            asked.append(cmd)
            if cmd["type"] == "manifest/list":
                if isinstance(self.manifests, Exception):
                    raise self.manifests
                return self.manifests
            return info(copia(lugares=(CASA, "servico_novo.conta_da_ana", "hassio.sala")))
        self.manifests = [{"domain": "servico_novo", "name": "  Serviço   Novo "}, {"domain": "outra", "name": "Outra"}, "lixo"]
        b = B.Backup(command, lambda *a: None)
        b.ler(())
        self.assertEqual(asked[-1], {"type": "manifest/list", "integrations": ["servico_novo"]}, "só as integrações dos lugares, sem a conta")
        self.assertEqual(B.linha([], b.v, AGORA)["onde"], "em casa, no Serviço Novo e na pasta de rede sala")
        self.manifests = OSError("fora do ar")
        b.ler(())
        self.assertEqual(B.linha([], b.v, AGORA)["onde"], "em casa, no Servico Novo e na pasta de rede sala", "sem o nome, o código dela em palavras")


class NasTelas(unittest.TestCase):
    def test_o_casa_em_dia(self):
        L = lambda i, **kw: Q._casa_em_dia([], AGORA, B.resumo(i, lambda: [CASA], lambda: [CASA, DRIVE], **kw))[-1]  # noqa: E731
        self.assertEqual(L(info(copia())), {"nome": "Último backup", "valor": "hoje · Só em casa", "tom": "atrasado", "backup": {"tipo": "casa", "lugar": "", "motivo": ""}})
        self.assertEqual(L(info(copia(lugares=(CASA, DRIVE)))), {"nome": "Último backup", "valor": "hoje · Em casa e no Google Drive", "tom": "hoje"})
        self.assertEqual(L(info(copia(falhou=(DRIVE,)))), {"nome": "Último backup", "valor": "hoje · Só em casa · O envio para o Google Drive falhou", "tom": "atrasado",
                                                         "backup": {"tipo": "envio", "lugar": "o Google Drive", "motivo": "O envio para o Google Drive falhou"}})
        self.assertEqual(L(info()), {"nome": "Último backup", "valor": "ainda não houve"})
        com = Q.linhas_modelo("casa_em_dia", [], {}, {"casa:backup": dict(S.QUADRO_BACKUP_EXEMPLO, quando=datetime.now(timezone.utc))})
        self.assertEqual(com[-1]["valor"], "hoje · Em casa e no Google Drive")

    def test_o_casa_manutencao(self):
        def diz(i):
            c = Casa(lambda x: [], None, lambda *a: None, backup=lambda est: B.resumo(i, lambda: [CASA], lambda: [CASA, DRIVE]) if i else None)
            return c.manutencao(AGORA).splitlines()[-1]
        self.assertEqual(diz(info(copia())), "Último backup do Home Assistant: hoje, só em casa.")
        self.assertEqual(diz(info(copia(200, (CASA, DRIVE)))), "Último backup do Home Assistant: há 8 dias, em casa e no Google Drive: faz mais de uma semana.")
        self.assertEqual(diz(info(copia(falhou=(DRIVE,)))), "Último backup do Home Assistant: hoje, só em casa. O envio para o Google Drive falhou.")
        self.assertEqual(diz(info()), "Ainda não há um backup automático feito.")
        self.assertIn("Não sei do último backup", diz(None))

    def test_no_servidor(self):
        lido = B.resumo(info(copia(lugares=(CASA, DRIVE))))
        with mock.patch.object(S, "TOKEN", ""), mock.patch.object(S, "DEV", False):
            self.assertIsNone(S.quadro_backup())
        with mock.patch.object(S, "TOKEN", ""), mock.patch.object(S, "DEV", True):
            self.assertEqual(S.quadro_backup()["fora"], ["google_drive.exemplo"])
        with mock.patch.object(S, "TOKEN", "t"), mock.patch.object(S, "quadro_estados", lambda: ([sensor(3)], {})), \
                mock.patch.object(S.ws_ha, "perguntar", side_effect=lambda url, token, cmd, timeout: info(copia(lugares=(CASA, DRIVE)))) as ws:
            S.BACKUP.vale = 0
            self.addCleanup(setattr, S.BACKUP, "vale", 0)
            self.assertIn("casa:backup", S._leituras_do_quadro(lambda *p: "casa_em_dia" in p))
            S.BACKUP.fio.join(5)
            self.assertEqual(S.quadro_backup(), lido)
            self.assertEqual(S.CASA.backup([sensor(3)]), lido)
        self.assertEqual(ws.call_count, 2, "as cópias e os nomes dos lugares")
        self.assertEqual(ws.call_args.kwargs, {"timeout": S.BACKUP_WS_SEG})


if __name__ == "__main__":
    unittest.main()
