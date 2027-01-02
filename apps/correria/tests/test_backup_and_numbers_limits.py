"""O backup da semana na hora exata, o banco pesado e o número de quem conversa pelo WhatsApp, no limite. Casa inventada (Ana, Beto)."""
import contextlib
import unittest
import unittest.mock as mock
from datetime import datetime, timedelta

from tests.base import import_server
import_server()
from data import backup  # noqa: E402
from integrations import whatsapp_account as W  # noqa: E402


class TheBackup(unittest.TestCase):
    def test_the_day_of_the_next_one(self):
        """Sete dias depois do último, em ponto, sai outro; um segundo antes, não. O do relógio errado, no futuro, não segura para sempre."""
        now = datetime(2026, 11, 9, 3, 0)
        for age, made in ((timedelta(days=7), True), (timedelta(days=7) - timedelta(seconds=1), False), (timedelta(days=-6), False), (timedelta(days=-400), True)):
            with contextlib.ExitStack() as s:
                for where, name, new in ((backup.config, "load_config", lambda: {"backup_auto": True}), (backup, "_accepted_folder", lambda f: True), (backup.kept_copies, "days", lambda c: 7), (backup, "empty_home", lambda: False),
                                         (backup, "without_space", lambda: False), (backup, "make_backup", lambda: "novo.zip"), (backup.backups, "list_items", lambda d, age=age: [{"em": (now - age).isoformat()}]), (backup.store, "check_data", lambda: None)):
                    s.enter_context(mock.patch.object(where, name, new))
                self.assertEqual(backup.auto_backup(now.timestamp()), "novo.zip" if made else None, age)

    def test_when_the_database_is_heavy(self):
        """Mais de 10 milhões de bytes: a cópia de dez em dez minutos sai sem as conversas."""
        says = []
        for size in (10_000_000, 10_000_001):
            with mock.patch.object(backup.os.path, "getsize", lambda f, size=size: size):
                says.append(backup.too_heavy())
        self.assertEqual(says, [(), backup.GROWING])

    def test_the_version_that_came_back(self):
        """O registro diz de que versão era o backup."""
        logs = []
        with contextlib.ExitStack() as s:
            for where, name, new in ((backup.settings, "log", lambda *a: logs.append(" ".join(a))), (backup, "_previous_version", lambda r: None), (backup, "_swapped_data", lambda: None), (backup.store, "_whole_database", lambda: None),
                                     (backup.backups, "apply", lambda *a: None)):
                s.enter_context(mock.patch.object(where, name, new))
            for man in ({"versao": "1.2.3"}, {}):
                with mock.patch.object(backup.backups, "read_zip", lambda z, ours, man=man: ({}, man)):
                    backup.replace_data(b"", "importar")
        self.assertEqual([t.rsplit(" ", 1)[1] for t in logs], ["1.2.3.", "?."])


class TheNumber(unittest.TestCase):
    def save(self, number, house="55"):
        """O que ficou guardado, ou None quando recusou. O número já vem inteiro."""
        kept = {"pessoas": {}}
        with mock.patch.object(W.config, "load_config", lambda: kept), mock.patch.object(W.config, "write_config", lambda c: None), mock.patch.object(W.home_country, "code", lambda: "BR"), \
                mock.patch.object(W.phone_codes, "set_country", lambda c: None), mock.patch.object(W.phone_codes, "house_dial", lambda: house), mock.patch.object(W.phone_codes, "whole_phone", lambda n: "".join(c for c in str(n or "") if c.isdigit())):
            try:
                W.save_person("person.ana", number)
            except ValueError as e:
                self.assertIn("Número inválido", str(e))
                return None
        return kept["pessoas"].get("person.ana", "")

    def test_how_many_digits(self):
        """No Brasil, de 10 a 15 números; com o + ou numa casa de outro país, de 8 a 15."""
        nine, ten, fifteen = "5" * 9, "5" * 10, "5" * 15
        self.assertEqual([self.save(n) for n in (nine, ten, fifteen, fifteen + "5")], [None, ten, fifteen, None])
        self.assertEqual([self.save("+" + n) for n in ("5" * 7, "5" * 8, fifteen, fifteen + "5")], [None, "5" * 8, fifteen, None])
        self.assertEqual([self.save(n, house="351") for n in ("5" * 7, "5" * 8)], [None, "5" * 8])
        self.assertEqual(self.save(None), "")

    def test_the_account_that_was_asked(self):
        """A conferência usa o que acabou de ser digitado, antes de guardar."""
        typed, saved = ({"numero_id": n, "token": "inventado"} for n in ("111", "222"))
        with mock.patch.object(W.config, "load_config", lambda: saved), mock.patch.object(W.whatsapp, "WhatsApp", lambda number, token, address: number):
            self.assertEqual([W.account(typed), W.account()], ["111", "222"])
