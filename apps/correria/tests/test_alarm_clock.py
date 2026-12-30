"""O Despertador de amanhã. A casa (Ana, Beto, Carla), os celulares, a agenda e o Home Assistant são de mentira."""
import json
import os
import unittest
from datetime import datetime, timedelta, timezone
import unittest.mock as mock

from tests.base import FakeApp
from tests.test_rounds import Base, S
from tests.test_last_one_out import est

D = S.alarm_clock
BRT = timezone(timedelta(hours=-3))
NIGHT = datetime(2026, 11, 2, 21, 0, tzinfo=BRT)
DAY = "2026-11-03"


def ev(title, start, src="casa", **more):
    return {"titulo": title, "data": DAY, "de": src, **({"inicio": start} if start else {"dia_todo": True}), **more}


def utc(time, day=3):
    """A hora da casa (Brasília) como o app do Home Assistant manda: em UTC."""
    h, m = map(int, time.split(":"))
    return datetime(2026, 11, day, h, m, tzinfo=BRT).astimezone(timezone.utc).isoformat()


def home(alarm="unavailable", battery=None, workload="discharging"):
    return [est("person.ana", "home", "Ana", device_trackers=["device_tracker.celular_ana"]), est("person.beto", "home", "Beto", device_trackers=["device_tracker.iphone_beto"]),
            est("person.carla", "home", "Carla"), *([est("sensor.celular_ana_next_alarm", alarm)] if alarm is not None else []),
            *([est("sensor.celular_ana_battery_level", battery), est("sensor.celular_ana_battery_state", workload)] if battery is not None else [])]


class TheRules(unittest.TestCase):
    def ana(self, *a, **k):
        return D.phones(home(*a, **k), NIGHT)["person.ana"]

    def says(self, *a, start="07:30", leeway=30, **k):
        return D.sentence(self.ana(*a, **k), ev("Dentista", start), leeway, NIGHT)

    def test_os_celulares(self):
        c = D.phones(home(utc("08:00"), "12"), NIGHT)
        self.assertEqual(c["person.ana"], {"nome": "Ana", "sabe": True, "certo": True, "alarme": datetime(2026, 11, 3, 8, 0, tzinfo=BRT), "bateria": 12})
        self.assertEqual([c[p]["sabe"] for p in ("person.beto", "person.carla")], [False, False], "o iPhone não conta, e quem não tem celular também não")
        two = home(utc("08:00")) + [est("sensor.tablet_ana_next_alarm", utc("06:00"))]
        two[0]["attributes"]["device_trackers"].append("device_tracker.tablet_ana")
        self.assertEqual(D.phones(two, NIGHT)["person.ana"]["alarme"].hour, 6, "com dois aparelhos, vale o que toca primeiro")

    def test_o_primeiro_compromisso(self):
        evs = [ev("Reunião", "09:00"), ev("Dentista", "07:30", "Ana"), ev("Escola", "07:00", "Beto"), ev("Feriado", ""), ev("Vitamina D", "06:00", "Ana", modelo="remédio"),
               ev("Cinema", "20:00", "Ana"), dict(ev("Ontem", "05:00"), data="2026-11-02"), "ruim", {"data": DAY, "inicio": "05:00"}]
        self.assertEqual([(D.first(evs, n, DAY) or {}).get("titulo") for n in ("Ana", "ana", "Beto", "Carla")], ["Dentista", "Dentista", "Escola", "Reunião"])
        self.assertIsNone(D.first([ev("Almoço", "12:00")], "Ana", DAY), "de tarde, ninguém precisa de despertador")

    def test_o_que_o_aviso_diz(self):
        self.assertEqual(self.says(utc("08:00")), "Dentista às 07:30, e o despertador está para as 08:00.")
        self.assertEqual(self.says(utc("07:30")), "Dentista às 07:30, e o despertador está para as 07:30.")
        self.assertEqual(self.says(utc("07:15")), "Dentista às 07:30, e o despertador toca só 15 minutos antes.")
        self.assertEqual(self.says(utc("06:29"), leeway=120), "Dentista às 07:30, e o despertador toca só 1 hora e 1 minuto antes.")
        self.assertEqual(self.says(), "Dentista às 07:30, e não há despertador.")
        self.assertEqual(self.says(utc("06:00", 4)), "Dentista às 07:30, e não há despertador.", "só depois de amanhã")
        self.assertEqual(self.says(battery="9"), "Dentista às 07:30, e não há despertador. O celular está com 9% de bateria.")
        self.assertEqual(self.says(utc("06:00"), "20"), "Dentista às 07:30, e o celular está com 20% de bateria.")
        self.assertEqual(self.says(None, "5"), "Dentista às 07:30, e o celular está com 5% de bateria.", "no iPhone, só a bateria")

    def test_quando_nao_ha_o_que_dizer(self):
        self.assertEqual(self.says(utc("07:00")), "", "meia hora antes, como pedido")
        self.assertEqual(self.says(utc("06:00"), "9", "charging"), "", "na tomada, amanhece cheio")
        self.assertEqual(self.says(utc("23:00", 2)), "", "um que toca hoje esconde o de amanhã: na dúvida, nada")
        self.assertEqual(self.says(utc("20:00", 2)), "", "um que já tocou é notícia velha")
        self.assertEqual(self.says("unknown"), "", "o Home Assistant acabou de abrir")
        self.assertEqual(self.says(None), "", "o celular que não conta")
        self.assertEqual(D.sentence(self.ana(), None, 30, NIGHT), "", "sem compromisso")

    def test_o_teste(self):
        t = lambda c, e: D.teste(c, e, 30, NIGHT)  # noqa: E731
        self.assertEqual(t(self.ana(), ev("Dentista", "07:30")), "Dentista às 07:30, e não há despertador.")
        self.assertEqual(t(self.ana(), None), "Nenhum compromisso seu amanhã de manhã.")
        self.assertEqual(t(self.ana(None), ev("Dentista", "07:30")), "Dentista às 07:30. Este celular não conta o despertador.")
        self.assertEqual(t(self.ana(utc("06:00")), ev("Dentista", "07:30")), "Dentista às 07:30. O próximo despertador toca às 06:00.")
        self.assertEqual(t(self.ana("unknown"), ev("Dentista", "07:30")), "Dentista às 07:30. O celular não mandou o próximo despertador.")


class InServer(Base):
    FOLKS = [{"id": "person.ana", "nome": "Ana", "usuario": "u-ana", "celulares": ["mobile_app_ana"]}, {"id": "person.beto", "nome": "Beto", "usuario": "u-beto", "celulares": ["mobile_app_beto"]},
             {"id": "person.carla", "nome": "Carla", "usuario": "u-carla", "celulares": []}]

    def setUp(self):
        super().setUp()
        self.sent_posts, self.home_now = [], home(utc("08:00"))
        self.addCleanup(lambda: os.path.exists(S.WAKE_FILE) and os.remove(S.WAKE_FILE))
        for p in (mock.patch.object(S, "TOKEN", "t"), mock.patch.object(S, "people_with_phone", lambda force=False: self.FOLKS), mock.patch.object(S, "shortcut", lambda: "/app/abc"),
                  mock.patch.object(S, "ha_post", lambda c, body, timeout=0: self.sent_posts.append((c, body["message"])) or {}), mock.patch.object(S, "ha_get", self.ha_get),
                  mock.patch.object(S, "board_states", lambda: (self.home_now, {}))):
            p.start()
            self.addCleanup(p.stop)

    def ha_get(self, full_path, *a):
        return self.home_now if full_path == "/states" else []

    def cronologia(self, *events):
        self.calendar = {"eventos": list(events)}
        a = FakeApp("CronologIA", [{"nome": "agenda", "titulo": "Agenda", "descricao": "A agenda", "entrada": {"type": "object"}, "grava": False, "apaga": False}])
        self.requests = []
        self.addCleanup(a.close)
        a.publish(S.SHARE_DIR, "cronologia")
        p = mock.patch.object(S.APPS, "use", lambda app, name, args, *r, **k: self.requests.append((name, args)) or json.dumps(self.calendar))
        p.start()
        self.addCleanup(p.stop)

    def turns_on(self, **more):
        S.save_config({"desp_on": True, "desp_para": ["person.ana", "person.beto", "person.carla"], **more})

    def test_as_opcoes(self):
        c = S.load_config()
        self.assertEqual({k: c[k] for k in c if k.startswith("desp_")}, {"desp_on": False, "desp_para": [], "desp_hora": "21:00", "desp_folga": 30}, "de início, desligado")
        st, e = self.j("/api/config", {"desp_on": True, "desp_para": ["person.ana"], "desp_hora": "22:30", "desp_folga": 0})
        self.assertEqual((st, e["avisos"]["desp"]), (200, {"on": True, "hora": "22:30", "folga": 0, "para": ["person.ana"]}))
        for bad, error in (({"desp_hora": "22:10"}, "O horário vale de meia em meia hora (21:00, 21:30…)."), ({"desp_folga": 241}, "Quanto antes do compromisso: de 0 a 240 minutos."),
                           ({"desp_folga": True}, "Quanto antes do compromisso: de 0 a 240 minutos."), ({"desp_para": ["Ana"]}, "Quem recebe: escolha pessoas da casa.")):
            self.assertEqual(self.j("/api/config", bad), (400, {"erro": error}))
        S.write_config(dict(S.load_config(), desp_hora="25:00", desp_folga="x", desp_para="ana"))
        self.assertEqual([S.load_config()[k] for k in ("desp_hora", "desp_folga", "desp_para")], ["21:00", 30, []])

    def test_pela_conversa(self):
        with mock.patch.object(S, "_people_by_names", lambda v, k: ["person.ana"]), mock.patch.object(S, "_names_of", lambda ids: ["Ana"] if ids else []):
            self.assertEqual(S.change_options({"aviso_despertador": True, "despertador_horario": "20:30", "despertador_antes": 45, "despertador_para": ["Ana"]}),
                             "Opções mudadas: o aviso do despertador ligado; o aviso do despertador às 20:30; o aviso do despertador para Ana; o despertador, pelo menos 45 min antes do compromisso.")
            o = json.loads(S.options_text())
        self.assertEqual([o[k] for k in ("aviso_despertador", "despertador_horario", "despertador_antes", "despertador_para")], [True, "20:30", 45, ["Ana"]])

    def test_na_vespera(self):
        self.cronologia(ev("Dentista", "07:30", "Ana"), ev("Escola", "07:00", "Beto"))
        self.assertIsNone(S.notify_alarm_clock(NIGHT), "desligado")
        self.turns_on()
        self.assertIsNone(S.notify_alarm_clock(NIGHT - timedelta(minutes=1)), "antes da hora")
        self.assertIsNone(S.notify_alarm_clock(NIGHT + timedelta(hours=2)), "tarde demais")
        self.assertEqual(self.requests, [])
        self.assertEqual(S.notify_alarm_clock(NIGHT), 1)
        self.assertEqual(self.sent_posts, [("/services/notify/mobile_app_ana", "Dentista às 07:30, e o despertador está para as 08:00.")], "o do Beto é um iPhone, e a Carla não tem celular")
        self.assertEqual(self.requests, [("agenda", {"de": DAY, "ate": DAY, "limite": 500})])
        self.assertIsNone(S.notify_alarm_clock(NIGHT + timedelta(minutes=30)), "um por noite")
        self.assertEqual(S.notify_alarm_clock(NIGHT + timedelta(days=1)), 0, "na outra noite, olha de novo")
        self.assertEqual(len(self.sent_posts), 1)
        S.save_config({"desp_para": []})
        self.assertIsNone(S.notify_alarm_clock(NIGHT + timedelta(days=2)), "sem ninguém para receber")

    def test_o_que_nao_responde_tenta_de_novo(self):
        self.turns_on()
        self.assertEqual(S.notify_alarm_clock(NIGHT), 0, "sem o CronologIA")
        self.cronologia(ev("Reunião", "07:30"))
        self.assertIsNone(S.notify_alarm_clock(NIGHT + timedelta(minutes=5)), "espera 10 minutos")
        with mock.patch.object(S, "ha_get", side_effect=OSError("fora")):
            self.assertEqual(S.notify_alarm_clock(NIGHT + timedelta(minutes=11)), 0)
        self.home_now = home(utc("08:00")) + [est("sensor.iphone_beto_battery_level", "8")]
        with mock.patch.object(S, "send_notice", lambda cels, *a, **k: int(cels == ["mobile_app_ana"])):
            self.assertEqual(S.notify_alarm_clock(NIGHT + timedelta(minutes=22)), 1, "o do Beto não foi")
        self.assertEqual(S.notify_alarm_clock(NIGHT + timedelta(minutes=33)), 1)
        self.assertEqual(self.sent_posts, [("/services/notify/mobile_app_beto", "Reunião às 07:30, e o celular está com 8% de bateria.")], "a Ana já recebeu")
        self.assertIsNone(S.notify_alarm_clock(NIGHT + timedelta(minutes=44)))

    def test_a_tela(self):
        self.assertEqual(self.j("/api/despertador"), (200, {"sem": ["person.beto", "person.carla"]}))
        self.home_now = []
        self.assertEqual(self.j("/api/despertador"), (502, {"erro": "O Home Assistant não respondeu. Espere um pouco e tente de novo."}))

    def test_testar_no_meu_celular(self):
        self.assertEqual(self.j("/api/despertador/testar", {}), (400, {"erro": "O CronologIA não respondeu. Espere um pouco e tente de novo."}))
        self.cronologia()
        self.assertEqual(self.j("/api/despertador/testar", {}), (200, {"ok": True, "celulares": 1}))
        self.assertEqual(self.sent_posts, [("/services/notify/mobile_app_ana", "Nenhum compromisso seu amanhã de manhã.")])
        with mock.patch.object(S.APPS, "use", side_effect=OSError("fora")):
            self.assertEqual(self.j("/api/despertador/testar", {})[0], 400)
        with mock.patch.object(S, "send_notice", lambda *a, **k: 0):
            self.assertEqual(self.j("/api/despertador/testar", {}), (400, {"erro": "O Home Assistant não aceitou o aviso."}))


del Base

if __name__ == "__main__":
    unittest.main()
