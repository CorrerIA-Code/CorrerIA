"""No servidor: o Criar backup sozinho dos Dados (um por semana na pasta share, sem ninguém tocar, ligado de início) e a rota do Novidades da versão,
que o Sobre mostra. O TMDB de mentira; títulos inventados."""
import json
import os
import threading
import unittest
import zipfile
from datetime import datetime, timedelta
import unittest.mock as mock

from tests import support
from tests.support import S, ask_for


class TestAutoBackup(unittest.TestCase):
    def setUp(self):
        support.clear()
        support.pin_today(self)
        self.base = support.Server.do_upload()
        S.store_key(support.KEY)
        S.add({"tipo": "filme", "tmdb": 101, "situacao": "quero"}, "person.ana")

    def old(self, name, **ha):
        """Um backup que já estava na pasta, feito há tanto tempo."""
        os.makedirs(S.BACKUPS, exist_ok=True)
        file = os.path.join(S.BACKUPS, name)
        with open(file, "wb") as f:
            f.write(b"PK")
        at = (datetime.now() - timedelta(**ha)).timestamp()
        os.utime(file, (at, at))

    def names(self):
        return [b["nome"] for b in S.backups()]

    def test_um_por_semana(self):
        self.assertTrue(S.read()["ajustes"]["backup_auto"], "ligado de início")
        self.assertTrue(S.missing_backup(), "nenhum backup: falta um")
        name = S.auto_backup()
        self.assertEqual(self.names(), [name])
        with zipfile.ZipFile(os.path.join(S.BACKUPS, name)) as z:  # o mesmo arquivo do Criar backup
            self.assertEqual(json.loads(z.read("odisseia.json"))["titulos"][0]["nome"], "A Grande Viagem")
        self.assertEqual((S.auto_backup(), self.names()), ("", [name]), "na mesma semana, nada")
        # o que a pessoa criou também conta; passada a semana, outro
        os.remove(os.path.join(S.BACKUPS, name))
        self.old("odisseia-2026-11-01-100000.zip", days=6, hours=20)
        self.assertEqual(S.auto_backup(), "", "há 6 dias e pouco: não falta")
        self.old("odisseia-2026-11-01-100000.zip", days=7, minutes=5)
        self.assertTrue(S.auto_backup(), "há 7 dias: outro")
        self.assertEqual(len(self.names()), 2)

    def test_o_relogio_que_estava_adiantado(self):
        self.old("odisseia-2099-01-01-100000.zip", days=-400)
        self.assertTrue(S.missing_backup(), "um com a data no futuro não conta")
        with mock.patch.dict(S._choices(), backup_guardar=1), mock.patch.object(S.kept_copies, "how_many", return_value=1):
            name = S.make_backup()
        self.assertEqual(self.names(), [name], "o novo fica, e sai o do futuro")
        os.makedirs(S.VERSIONS, exist_ok=True)
        for day in range(1, 4):
            with open(os.path.join(S.VERSIONS, f"odisseia-2099010{day}-120000-automatica.json"), "w", encoding="utf-8") as f:
                f.write("{}")
        S.store_version("automatica")
        now = [v["nome"] for v in S.versions() if "-2099" not in v["nome"]]
        self.assertEqual((len(now), len([v for v in S.versions() if v["motivo"] == "automática"])), (1, 3), "a versão de agora também fica")
        with mock.patch.dict(S._auto_version, em=datetime.now().timestamp() + 400 * 86400), mock.patch.object(S.store if hasattr(S, "store") else S, "store_version") as made:
            S.save_titles(S.read())
        made.assert_called_once_with("automatica")

    def test_ficam_os_10_ultimos(self):
        for day in range(1, 11):
            self.old(f"odisseia-2026-09-{day:02d}-100000.zip", days=60 - day)
        new_item = S.auto_backup()
        self.assertEqual((len(self.names()), self.names()[0], self.names()[-1]), (10, new_item, "odisseia-2026-09-02-100000.zip"), "sai o mais velho")
        os.utime(os.path.join(S.BACKUPS, new_item), (1, 1))
        with mock.patch.object(S.os, "remove", side_effect=OSError("em uso")), mock.patch.object(S, "zip_name", return_value="odisseia-2099-01-01-100000.zip"):
            S.auto_backup()
        self.assertEqual((len(self.names()), self.names()[0]), (11, "odisseia-2099-01-01-100000.zip"), "um que não sai não impede o novo")

    def test_quando_nao_cria(self):
        def nothing_val(why):
            self.assertEqual((S.auto_backup(), self.names()), ("", []), why)
        S.change_settings({"backup_auto": False})
        nothing_val("desligado")
        with mock.patch.object(S.threading, "Thread"):
            S.change_settings({"backup_auto": True})
        with mock.patch.object(S, "read", return_value=S._DidNotOpen(S.R.clear_data({}))):
            nothing_val("os dados que não abriram")
        with mock.patch.object(S, "read", return_value=S.R.clear_data({})):
            nothing_val("a casa vazia")
        with mock.patch.object(S.os, "access", return_value=False):
            nothing_val("a pasta share só de leitura")
        with mock.patch.object(S.os, "makedirs", side_effect=OSError("sem a pasta")):
            nothing_val("sem a pasta share")
        with mock.patch.object(S.safe_files, "write", side_effect=OSError("cheio")), mock.patch.object(S, "log") as log:
            nothing_val("a pasta share cheia")
        self.assertIn(S.NO_SHARE, str(log.call_args[0][1]), "o motivo no Registro")
        # um de cada vez: com o da pessoa no meio, o sozinho não começa outro
        done, release = threading.Event(), threading.Event()

        def of_person():
            with S.BACKUP_LOCK:
                done.set()
                release.wait(10)
        t = threading.Thread(target=of_person)
        t.start()
        try:
            self.assertTrue(done.wait(10))
            nothing_val("outro backup no meio")
        finally:
            release.set()
            t.join(10)
        self.assertTrue(S.auto_backup(), "e depois dele, sim")

    def test_nunca_enche_o_disco(self):
        """Com menos de 2 GB livres o sozinho espera e avisa no Registro; o botão continua valendo, e a aba Dados sabe."""
        with mock.patch.object(S, "free_space", return_value=1_999_999_999), mock.patch.object(S, "log") as log:
            self.assertEqual((S.auto_backup(), self.names()), ("", []))
            self.assertEqual([c[0][0] for c in log.call_args_list], ["Backup sozinho: parado, falta espaço livre na pasta share."])
            self.assertIs(ask_for(self.base, "GET", "/api/dados")[1]["sem_espaco"], True)
            st, r = ask_for(self.base, "POST", "/api/dados/backup", {})
            self.assertEqual((st, self.names()), (200, [r["nome"]]), "o Criar backup, sim")
        for b in self.names():
            os.remove(os.path.join(S.BACKUPS, b))
        with mock.patch.object(S, "free_space", return_value=2_000_000_000):
            self.assertIs(ask_for(self.base, "GET", "/api/dados")[1]["sem_espaco"], False)
            self.assertTrue(S.auto_backup(), "com 2 GB, cria")
        os.remove(os.path.join(S.BACKUPS, self.names()[0]))
        with mock.patch.object(S, "free_space", side_effect=OSError("sem resposta")):
            self.assertTrue(S.auto_backup(), "sem a resposta do disco, há espaço")
        with mock.patch.object(S.shutil, "disk_usage", return_value=mock.Mock(free=123)) as disco:
            self.assertEqual(support.FREE_SPACE(), 123)
        disco.assert_called_once_with(S.BACKUPS)

    def test_ligar_ja_cria_e_a_chave_fica_guardada(self):
        run_list = []
        with mock.patch.object(S.threading, "Thread", lambda target, **k: mock.Mock(start=lambda: run_list.append(target))):
            S.change_settings({"backup_auto": False})
            self.assertFalse(S.read()["ajustes"]["backup_auto"])
            S.change_settings({"cor": "azul"})
            self.assertEqual(run_list, [], "desligar e as outras opções não olham o backup")
            S.change_settings({"backup_auto": True})
        self.assertEqual(run_list, [S.auto_backup], "ligou, olha já se falta um")
        st, _r = ask_for(self.base, "POST", "/api/ajustes", {"backup_auto": "sim"})
        self.assertEqual(st, 400, "só ligado ou desligado")
        self.assertTrue(S.read()["ajustes"]["backup_auto"])

    def test_o_laco_nao_para(self):
        class Stop(BaseException):
            pass
        with mock.patch.object(S.time, "sleep", side_effect=[None, None, Stop()]) as sleeps, \
                mock.patch.object(S, "auto_backup", side_effect=[RuntimeError("falhou"), ""]) as b, mock.patch.object(S, "log") as log:
            with self.assertRaises(Stop):
                S.backup_loop()
        self.assertEqual((b.call_count, log.call_count), (2, 1), "o erro de uma volta não para o laço")
        self.assertEqual([c[0][0] for c in sleeps.call_args_list], [60, 3600, 3600], "um minuto depois de abrir e, daí, de hora em hora")

    def test_pelo_correria(self):
        uses = lambda name, a=None: S.use_tool({"nome": name, "argumentos": a or {}, "pessoa": {"nome": "Ana"}, "cliente": "Claude"})["texto"]  # noqa: E731
        self.assertIs(json.loads(uses("opcoes"))["backup_sozinho"], True)
        self.assertEqual(uses("mudar_opcoes", {"backup_sozinho": False}), "Opções mudadas: backup sozinho desligado.")
        self.assertIs(json.loads(uses("opcoes"))["backup_sozinho"], False)
        self.assertFalse(S.read()["ajustes"]["backup_auto"])


class TestVersionNews(unittest.TestCase):
    def setUp(self):
        support.clear()
        self.base = support.Server.do_upload()

    def test_a_rota(self):
        """A versão que está rodando primeiro e, no máximo, as cinco de antes, do CHANGELOG.md do app."""
        st, r = ask_for(self.base, "GET", "/api/novidades/versao")
        self.assertEqual((st, r["versoes"][0]["versao"]), (200, S.VERSION))
        self.assertTrue(1 < len(r["versoes"]) <= 6)
        for v in r["versoes"]:
            self.assertTrue(v["itens"] and all(isinstance(i, str) and i for i in v["itens"]), v["versao"])
        with open(os.path.join(support.ROOT, "Dockerfile"), encoding="utf-8") as f:
            self.assertIn("COPY CHANGELOG.md /app/CHANGELOG.md", f.read(), "no app instalado, o arquivo vai junto")


if __name__ == "__main__":
    unittest.main()
