"""O que fica e o que sai das conversas da tela e das últimas mensagens (conversation_store.py, message_log.py e screen_chat.py): de quem é cada uma, as
que ninguém leu, e o Apagar as paradas há tantos dias, que não pode levar nada a mais. Tudo inventado."""
import unittest
import unittest.mock as mock
from datetime import datetime, timedelta

from tests.base import import_server

S = import_server()
from ai import screen_chat  # noqa: E402
from data import conversation_store as C  # noqa: E402
from data import message_log as L  # noqa: E402
from data import store  # noqa: E402
from services import config, messages  # noqa: E402
import settings  # noqa: E402

LOGINS = ("u-ana", "u-ana2", "u-ana/b", "u-beto")


class Base(unittest.TestCase):
    def setUp(self):
        self.clean()
        self.addCleanup(self.clean)
        self.clock = datetime(2026, 12, 1, 8, 0)
        now = mock.Mock(wraps=datetime, now=lambda *a: self.clock, fromisoformat=datetime.fromisoformat)
        for module in (L, C, screen_chat):
            p = mock.patch.object(module, "datetime", now)
            p.start()
            self.addCleanup(p.stop)

    def clean(self):
        for key in LOGINS:
            C.remove_all(key)
        for channel in L.CHANNELS:
            L.clear(channel)
        store.write_file(settings.CONVERSATIONS_FILE, {})

    def talk(self, key, title, *texts, day=None, opens=False, **marks):
        if day:
            self.clock = datetime(2026, 12, day, 9, 0)
        h = C.new_head(title)
        return C.add(key, h, [{"papel": "eu" if i % 2 == 0 else "ia", "texto": t, **({"nova": marks["nova"]} if marks.get("nova") and i % 2 else {})} for i, t in enumerate(texts)], opens)["id"]

    def titles(self, key):
        return [h["titulo"] for h in C.heads(key)]


class TestConversations(Base):
    def test_cada_login_ve_so_as_suas(self):
        """O login «u-ana» é o começo do «u-ana2» e do «u-ana/b»."""
        for day, key in enumerate(LOGINS, 1):
            self.talk(key, f"de {key}", "oi", "olá", day=day, opens=True)
        self.assertEqual([self.titles(k) for k in LOGINS], [[f"de {k}"] for k in LOGINS])
        C.remove_all("u-ana")
        self.assertEqual([self.titles(k) for k in LOGINS], [[], ["de u-ana2"], ["de u-ana/b"], ["de u-beto"]])
        self.assertEqual([C.opened(k) is None for k in LOGINS], [True, False, False, False])

    def test_a_mais_nova_primeiro_e_as_mensagens_na_ordem(self):
        first = self.talk("u-ana", "Mercado", "um", "dois", day=1)
        second = self.talk("u-ana", "Viagem", "praia", day=2)
        self.assertEqual(self.titles("u-ana"), ["Viagem", "Mercado"])
        self.clock = datetime(2026, 12, 3, 9, 0)
        h = C.add("u-ana", C.head("u-ana", first), [{"papel": "eu", "texto": "três"}])
        self.assertEqual((self.titles("u-ana"), h["quantas"]), (["Mercado", "Viagem"], 3))
        self.assertEqual([m["texto"] for m in C.messages("u-ana", first)], ["um", "dois", "três"])
        self.assertEqual([m["texto"] for m in C.messages("u-ana", first, last=2)], ["dois", "três"])
        self.assertEqual([m["texto"] for m in C.messages("u-ana", first, last=1, until=2)], ["dois"], "a página de antes")
        self.assertEqual([h["titulo"] for h in C.heads("u-ana", "2026-12-03")], ["Mercado"], "só as que mudaram dali para cá")
        C.remove("u-ana", [first])
        self.assertEqual((C.messages("u-ana", first), [m["texto"] for m in C.messages("u-ana", second)]), ([], ["praia"]))

    def test_apagar_a_aberta_comeca_outra_e_apagar_outra_nao_mexe_nela(self):
        first, second = self.talk("u-ana", "Mercado", "um", day=1, opens=True), self.talk("u-ana", "Viagem", "praia", day=2)
        C.remove("u-ana", [second])
        self.assertEqual(C.opened("u-ana"), first)
        C.remove("u-ana", [first])
        self.assertIsNone(C.opened("u-ana"))

    def test_marcar_como_lida_so_as_que_a_pessoa_viu(self):
        cid = self.talk("u-ana", "Avisos", "?", "chegou a conta", nova="n1")
        C.add("u-ana", C.head("u-ana", cid), [{"papel": "ia", "texto": "chegou a encomenda", "nova": "n2"}])
        self.assertEqual(C.head("u-ana", cid)["novas"], ["n1", "n2"])
        self.assertEqual([C.mark_read("u-ana", cid, marks) for marks in (["outra"], ["n1", "outra"], ["n1"])], [False, True, False])
        self.assertEqual((C.head("u-ana", cid)["novas"], [m.get("nova") for m in C.messages("u-ana", cid)]), (["n2"], [None, None, "n2"]))
        self.assertTrue(C.mark_read("u-ana", cid, ["n2"]))
        self.assertNotIn("novas", C.head("u-ana", cid))
        self.assertFalse(C.mark_read("u-ana", "nao-existe", ["n2"]))


class TestOldOnes(Base):
    def log(self, channel, n, src):
        for i in range(n):
            self.clock = src + timedelta(minutes=i)
            L.add({"canal": channel, "texto": f"{channel} {i}", "em": self.clock.isoformat(timespec="seconds"), "tipo": "recebida"})

    def test_as_sessenta_ultimas_de_cada_canal_ficam_mesmo_velhas(self):
        self.log("whatsapp", 70, datetime(2026, 11, 1))
        self.log("telegram", 30, datetime(2026, 11, 1))
        self.assertEqual(L.remove_old("2026-12-01T00:00:00"), 10)
        self.assertEqual(L.totals(), {"whatsapp": 60, "telegram": 30, "mcp": 0})
        self.assertEqual([r["texto"] for r in (L.latest("whatsapp", 1) + L.latest("whatsapp", 60)[-1:])], ["whatsapp 69", "whatsapp 10"], "saíram as dez mais velhas")
        self.assertEqual(L.remove_old("2026-12-01T00:00:00"), 0)

    def test_dentro_do_prazo_nada_sai(self):
        self.log("whatsapp", 70, datetime(2026, 12, 1))
        self.assertEqual(L.remove_old("2026-12-01T00:05:00"), 5, "só as de antes do prazo, e não até as sessenta")
        self.assertEqual(L.totals()["whatsapp"], 65)

    def test_apagar_as_paradas_ha_trinta_dias(self):
        self.talk("u-ana", "Parada", "oi", day=1)
        self.talk("u-beto", "Também parada", "oi", day=1)
        cid = self.talk("u-ana", "De ontem", "oi", day=30)
        store.write_file(settings.CONVERSATIONS_FILE, {"conversas": {"5511999990001": [{"papel": "eu", "texto": "velha", "em": "2026-12-01T08:59:59"}, {"papel": "eu", "texto": "nova", "em": "2026-12-01T09:00:01"}]},
                                                       "telegram": {"501": [{"papel": "eu", "texto": "velha", "em": "2026-11-20T08:00:00"}]}, "vistos": ["wamid.1"]})
        self.clock = datetime(2026, 12, 31, 9, 0, 1)
        with mock.patch.object(config, "load_config", return_value={"apagar_dias": 0}):
            self.assertEqual(screen_chat.clear_stale_conversations(), 0, "desligado, nada sai")
        with mock.patch.object(config, "load_config", return_value={"apagar_dias": 30}):
            self.assertEqual(screen_chat.clear_stale_conversations(), 4, "duas da tela e duas mensagens")
        self.assertEqual((self.titles("u-ana"), self.titles("u-beto"), len(C.messages("u-ana", cid))), (["De ontem"], [], 1))
        kept = messages.read_conversations()
        self.assertEqual(([m["texto"] for m in kept["conversas"]["5511999990001"]], kept["telegram"], kept["vistos"]), (["nova"], {}, ["wamid.1"]))


if __name__ == "__main__":
    unittest.main()
