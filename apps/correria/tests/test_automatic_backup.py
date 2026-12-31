"""O Criar backup sozinho. Um por semana, na pasta share, com a mesma função do Criar backup; não com a casa vazia, com um arquivo dos dados que não
abre, sem espaço, nem dois ao mesmo tempo. A hora é sempre dita pelo teste, e o espaço livre também (o import_server troca o free_space)."""
import io
import json
import os
import shutil
import threading
import unittest
import zipfile
from datetime import datetime, timedelta
import unittest.mock as mock

from tests.base import spoil, remove
from tests.test_rounds import Base, S

TODAY = datetime(2026, 12, 25, 10, 0, 0)


class AutoBackup(Base):
    def setUp(self):
        super().setUp()
        self.clear()
        self.addCleanup(self.clear)
        S.write_config({})
        S.save_config({"endereco": "https://casa-exemplo.duckdns.org:8443"})  # uma casa com algo guardado

    def clear(self):
        shutil.rmtree(S.BACKUPS_DIR, True)
        for n in os.listdir(S.DATA_DIR):
            if n in S.backups.FILES or ".ruim-" in n:
                remove(os.path.join(S.DATA_DIR, n))
        S.DID_NOT_OPEN_LIST.clear()

    def test_the_ten_minute_copy_inside_a_first_save(self):
        """A casa sem o token de verificação (a primeira vez, ou o Começar do zero), com o app aberto há mais de 10 minutos: criar o token grava, gravar faz a cópia, e a cópia
        pergunta quantas guardar. Ela não pode esperar pela gravação que está no meio."""
        from data import backup
        S.write_config({"endereco": "https://casa-exemplo.duckdns.org:8443"})
        backup._auto_version["t"] = 0
        self.addCleanup(backup._auto_version.update, t=backup.time.time())
        got = []
        t = threading.Thread(target=lambda: got.append(S.load_config()), daemon=True)
        t.start()
        t.join(20)
        self.assertEqual([len(c["verificacao"]) >= 16 for c in got], [True], "parou esperando por si mesma")

    def names(self):
        return [b["nome"] for b in S.backups.list_items(S.BACKUPS_DIR)]

    def have(self, *ages):
        """Backups com tantas horas em HOJE."""
        os.makedirs(S.BACKUPS_DIR, exist_ok=True)
        for h in ages:
            with open(os.path.join(S.BACKUPS_DIR, f"correria-{TODAY - timedelta(hours=h):%Y-%m-%d-%H%M%S}.zip"), "wb") as f:
                f.write(b"x")

    def run_it(self, when=TODAY):
        return S.auto_backup(when.timestamp())

    def test_sem_nenhum_cria_e_e_o_mesmo_do_botao(self):
        name = self.run_it()
        self.assertEqual(self.names(), [name])
        with open(os.path.join(S.BACKUPS_DIR, name), "rb") as f:
            z = zipfile.ZipFile(io.BytesIO(f.read()))
        self.assertIn("casa-exemplo", json.loads(z.read("config.json"))["endereco"])

    def test_um_por_semana(self):
        self.have(24 * 7 - 1)
        self.assertIsNone(self.run_it(), "o de menos de 7 dias vale")
        self.assertEqual(len(self.names()), 1)
        self.assertIsNotNone(self.run_it(TODAY + timedelta(hours=2)), "passou dos 7 dias")

    def test_o_relogio_que_estava_adiantado(self):
        self.have(-24 * 400)
        name = self.run_it()
        self.assertTrue(name, "um com a data no futuro não conta")
        S.backups.stash(S.BACKUPS_DIR, b"x", 1, now=TODAY.timestamp())
        self.assertEqual(self.names(), [f"correria-{TODAY:%Y-%m-%d-%H%M%S}.zip"], "o novo nunca é o que sai")

    def test_ficam_os_dez_ultimos(self):
        self.have(*(24 * 8 * n for n in range(1, 11)))
        stale = self.names()[-1]
        name = self.run_it()
        self.assertEqual((len(self.names()), name in self.names(), stale in self.names()), (10, True, False))

    def test_a_chave_desliga(self):
        self.assertTrue(S.app_state()["backup_auto"], "ligado de início")
        S.save_config({"backup_auto": False})
        self.assertFalse(S.app_state()["backup_auto"])
        self.assertIsNone(self.run_it())
        self.assertEqual(self.names(), [])
        S.save_config({"backup_auto": True})
        self.assertIsNotNone(self.run_it())
        with self.assertRaisesRegex(ValueError, "Ligado ou desligado"):
            S.save_config({"backup_auto": "sim"})

    def test_a_casa_vazia_nao_tem_o_que_guardar(self):
        self.clear()
        self.assertTrue(S.empty_home())
        self.assertIsNone(self.run_it())
        S.write_config(S.load_config())  # o app regrava as opções como vieram ao abrir: continua vazia
        self.assertTrue(S.empty_home())
        for file, content in (("rondas.json", {"historico": [{"ronda": "casa"}]}), ("mcp.json", {"conexoes": {"a": {"nome": "Claude"}}}),
                              ("conversas.json", {"registro": [{"tipo": "recebida"}]})):
            S._write(os.path.join(S.DATA_DIR, file), json.dumps(content))
            self.assertFalse(S.empty_home(), file)
            S._remove_datum(os.path.join(S.DATA_DIR, file))
        S._write(S.ROUNDS_FILE, {"historico": [], "avisos": {}})
        self.assertTrue(S.empty_home(), "um arquivo sem nada dentro")

    def test_com_um_arquivo_que_nao_abre_nada(self):
        """Um backup de agora empurraria para fora um dos bons."""
        S.store_conversation("5511999990000", "bom dia", "bom dia")
        spoil(S, "conversas.json")
        self.addCleanup(remove, S.CONVERSATIONS_FILE)
        self.addCleanup(S.DID_NOT_OPEN_LIST.clear)
        self.assertIsNone(self.run_it())
        self.assertEqual(self.names(), [])

    def test_a_pasta_que_nao_deixa_gravar(self):
        with mock.patch.object(S, "BACKUPS_DIR", os.path.join(S.CONFIG_FILE, "backups")):  # embaixo de um arquivo: não dá para criar
            self.assertIsNone(self.run_it())
        spoken_list = []
        with mock.patch.object(S.backups, "stash", side_effect=OSError(28, "No space left on device")), mock.patch.object(S, "log", lambda *a: spoken_list.append(" ".join(map(str, a)))):
            self.assertIsNone(self.run_it())
        self.assertTrue(any("não consegui criar o backup da semana" in d and "No space left" in d for d in spoken_list), spoken_list)

    def test_nunca_enche_o_disco(self):
        """Com menos de 2 GB livres na pasta share, o sozinho espera e diz no Registro; o botão continua valendo, e a aba Dados sabe."""
        spoken_list = []
        with mock.patch.object(S, "free_space", return_value=1_999_999_999), mock.patch.object(S, "log", lambda *a: spoken_list.append(" ".join(map(str, a)))):
            self.assertIsNone(self.run_it())
            self.assertEqual((self.names(), spoken_list), ([], ["Dados: o backup da semana está parado: falta espaço livre na pasta share."]))
            self.assertIs(S.data_state()["sem_espaco"], True)
            name = S.make_backup()
            self.assertEqual(self.names(), [name], "o Criar backup, sim")
            self.assertIsNone(self.run_it(datetime.now()), "com um desta semana, nem olha o espaço")
            self.assertEqual(len(spoken_list), 1)
        shutil.rmtree(S.BACKUPS_DIR)
        with mock.patch.object(S, "free_space", return_value=2_000_000_000):
            self.assertNotIn("sem_espaco", S.data_state(), "com espaço, a tela nem fica sabendo")
            self.assertIsNotNone(self.run_it(), "com 2 GB, cria")
        shutil.rmtree(S.BACKUPS_DIR)
        with mock.patch.object(S, "free_space", side_effect=OSError("sem resposta")):
            self.assertIsNotNone(self.run_it(), "sem a resposta do sistema, vale que há espaço")
        with mock.patch.object(S.shutil, "disk_usage", return_value=mock.Mock(free=123)) as disco:
            self.assertEqual(S.REAL_SPACE(), 123)
        disco.assert_called_once_with(S.SHARE_DIR)

    def test_nunca_dois_ao_mesmo_tempo(self):
        """Com o Criar backup da tela no meio, o da semana fica para a hora seguinte."""
        entered, leaves = threading.Event(), threading.Event()

        def slowly(*a, **k):
            entered.set()
            leaves.wait(10)
            return "correria-2026-12-25-100000.zip"
        with mock.patch.object(S.backups, "stash", side_effect=slowly) as stash:
            t = threading.Thread(target=S.make_backup, daemon=True)
            t.start()
            self.assertTrue(entered.wait(10))
            self.assertIsNone(self.run_it())
            leaves.set()
            t.join(10)
            self.assertEqual(stash.call_count, 1)

    def test_o_laco_chama_um_minuto_depois_de_abrir_e_de_hora_em_hora(self):
        class End(Exception):
            pass
        laps, calls = [], []

        def snooze(_s):
            laps.append(1)
            if len(laps) >= 63:
                raise End
        other_ones = ("sensors_iteration", "notify_rounds", "notify_summary", "check_rounds", "check_models", "clear_stale_conversations")
        with mock.patch.multiple(S, **{n: mock.Mock() for n in other_ones}), mock.patch.object(S.time, "sleep", snooze), \
                mock.patch.object(S, "auto_backup", side_effect=lambda: calls.append(len(laps)) or 1 / 0), mock.patch.object(S, "log"):
            with self.assertRaises(End):
                S.sensors_loop()
        self.assertEqual(calls, [1, 61], "e um erro dele não para o laço")

    def test_pela_conversa(self):
        """O que a tela faz, o CorrerIA também faz: a chave nas opções."""
        self.assertIs(json.loads(S.options_text())["backup_sozinho"], True)
        self.assertIn("backup", S.change_options({"backup_sozinho": False}))
        self.assertIs(json.loads(S.options_text())["backup_sozinho"], False)
        self.assertIsNone(self.run_it())


if __name__ == "__main__":
    unittest.main()
