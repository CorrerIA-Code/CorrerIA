"""As horas em que a casa dorme (quiet_hours.py) e o que fica de cada conversa do WhatsApp e do Telegram (messages.py): a mensagem que chega duas vezes,
quanto a IA lembra e de quem é cada conversa. Os horários são feitos à mão, dos dois lados de cada limite. Tudo inventado."""
import unittest
import unittest.mock as mock
from datetime import datetime, timedelta

from tests.base import import_server

S = import_server()
from data import store  # noqa: E402
from services import config, messages, number_options, quiet_hours  # noqa: E402
import settings  # noqa: E402


def at(text):
    return datetime.fromisoformat(text)


class TestQuietHours(unittest.TestCase):
    def house(self, src, until):
        p = mock.patch.object(config, "load_config", return_value={"quieto_de": src, "quieto_ate": until})
        p.start()
        self.addCleanup(p.stop)

    def test_de_uma_noite_para_a_outra(self):
        self.house("22:30", "06:15")
        for moment, wakes in (("2026-12-30T22:29", None), ("2026-12-30T22:30", "2026-12-31T06:15"), ("2026-12-31T23:59", "2027-01-01T06:15"), ("2026-12-31T00:00", "2026-12-31T06:15"),
                              ("2026-12-31T06:14", "2026-12-31T06:15"), ("2026-12-31T06:15", None), ("2026-12-31T12:00", None)):
            self.assertEqual((quiet_hours.is_quiet(at(moment)), quiet_hours.next_awake(at(moment))), (wakes is not None, at(wakes or moment)), moment)
        self.assertEqual(quiet_hours.next_awake(at("2026-12-31T02:10:45")), at("2026-12-31T06:15"), "na hora cheia, sem os segundos")
        self.assertEqual(quiet_hours.awake_hours(), 24 - 7.75)

    def test_quem_dorme_de_dia(self):
        self.house("08:00", "16:00")
        self.assertEqual([quiet_hours.next_awake(at(f"2026-12-31T{h}")) for h in ("07:59", "08:00", "15:59", "16:00")],
                         [at(f"2026-12-31T{h}") for h in ("07:59", "16:00", "16:00", "16:00")])
        self.assertEqual(quiet_hours.awake_hours(), 16)

    def test_sem_silencio_avisa_a_qualquer_hora(self):
        self.house("", "")
        self.assertEqual((quiet_hours.is_quiet(at("2026-12-31T03:00")), quiet_hours.next_awake(at("2026-12-31T03:00")), quiet_hours.awake_hours()), (False, at("2026-12-31T03:00"), 24))


class TestConversations(unittest.TestCase):
    ANA, BETO = "+55 11 99999-0001", "tg:501"

    def setUp(self):
        store.write_file(settings.CONVERSATIONS_FILE, {})
        self.addCleanup(store.write_file, settings.CONVERSATIONS_FILE, {})

    def chosen(self, **values):
        p = mock.patch.object(number_options, "chosen", side_effect=lambda k: values[k])
        p.start()
        self.addCleanup(p.stop)

    def test_a_mesma_mensagem_e_respondida_uma_vez(self):
        self.assertEqual([messages.already_seen(x) for x in ("wamid.1", "wamid.2", "wamid.1", "tg:9:1")], [False, False, True, False])
        for n in range(499):
            messages.already_seen(f"cheia.{n}")
        self.assertEqual(len(messages.read_conversations()["vistos"]), 500)
        self.assertEqual([messages.already_seen(x) for x in ("tg:9:1", "cheia.0", "cheia.498")], [True, True, True], "as 500 mais novas continuam vistas")
        self.assertFalse(messages.already_seen("wamid.2"), "a mais antiga que isso já saiu da lista")

    def test_cada_pessoa_lembra_a_sua(self):
        self.chosen(conversa_horas=24, conversa_mensagens=20)
        messages.store_conversation(self.ANA, "quanto gastei?", "R$ 120,00", {"app": "gerencia"}, did_use=["gerencia_resumo"])
        messages.store_conversation(self.BETO, "e a lista?", "Falta leite.", {"app": "economia"})
        self.assertEqual(messages.history_log("5511999990001"), [{"papel": "eu", "texto": "quanto gastei?"}, {"papel": "ia", "texto": "R$ 120,00", "usou": ["gerencia_resumo"]}], "o número, escrito de qualquer jeito")
        self.assertEqual([m["texto"] for m in messages.history_log(self.BETO)], ["e a lista?", "Falta leite."])
        self.assertEqual([messages.last_app(x) for x in (self.ANA, self.BETO, "+55 11 99999-0009")], ["gerencia", "economia", None])
        messages.forget(self.BETO)
        self.assertEqual((messages.history_log(self.BETO), messages.last_app(self.BETO), len(messages.history_log(self.ANA))), ([], None, 2))

    def test_ate_quando_e_quantas(self):
        now = datetime.now()
        rows = [{"papel": "eu", "texto": f"há {h} horas", "em": (now - timedelta(hours=h, minutes=m)).isoformat(timespec="seconds")} for h, m in ((7, 0), (6, 5), (5, 55), (2, 0), (0, 1))]
        store.write_file(settings.CONVERSATIONS_FILE, {"telegram": {"501": rows}})
        self.chosen(conversa_horas=6, conversa_mensagens=20)
        self.assertEqual([m["texto"] for m in messages.history_log(self.BETO)], ["há 5 horas", "há 2 horas", "há 0 horas"])
        number_options.chosen.side_effect = lambda k: {"conversa_horas": 6, "conversa_mensagens": 2}[k]
        self.assertEqual([m["texto"] for m in messages.history_log(self.BETO)], ["há 2 horas", "há 0 horas"], "as mais novas")

    def test_o_numero_na_tela_nao_aparece_inteiro(self):
        self.assertEqual([messages.mask(x) for x in ("+55 11 99999-0001", "12345678")], ["+5511•••0001", "12345678"])


if __name__ == "__main__":
    unittest.main()
