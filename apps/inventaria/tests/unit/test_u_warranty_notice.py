"""IN-R01: a garantia que vence: a lista dos 30 dias e o aviso no celular (Opções › Garantia), uma conferência por dia, uma mensagem só com todas e a
mesma nunca duas vezes, também depois de reiniciar."""
import json
import os
import unittest
from datetime import date, datetime
import unittest.mock as mock

from _boot import UnitBase, server as S

from ai import tools_inventaria as F
from assistant import values_inventaria as values  # noqa: E402

TODAY = date(2026, 11, 4)
PEOPLE_LIST = [{"id": "person.ana", "name": "Ana", "phones": ["mobile_app_cel_ana"], "user_id": "u1"},
           {"id": "person.beto", "name": "Beto", "phones": ["mobile_app_cel_beto"]}, {"id": "person.carla", "name": "Carla", "phones": []}]


class H:
    def __init__(self, headers=None):
        self.headers, self.out = headers or {}, None

    def send_json(self, obj, status=200):
        self.out = obj


class Base(UnitBase):
    def setUp(self):
        super().setUp()
        self.addCleanup(lambda: os.path.exists(S.WARRANTIES_FILE) and os.remove(S.WARRANTIES_FILE))
        self.store.settings.update(garantia=True, garantia_aviso=True, garantia_para=["person.ana"])
        self.sent = []
        for target, new_item in (("news_people", lambda: PEOPLE_LIST), ("SUPERVISOR_TOKEN", "x"), ("ingress_path", lambda: "/app/a1b2_inventario"),
                           ("ha_request", lambda m, p, body=None, **k: self.sent.append((p.rsplit("/", 1)[1], body)))):
            q = mock.patch.object(S, target, new_item)
            q.start()
            self.addCleanup(q.stop)

    def due(self, iid, day):
        self.item(iid)["warranty"] = day
        return self.item(iid)

    def state(self):
        with open(S.WARRANTIES_FILE, encoding="utf-8") as f:
            return json.load(f)

    def msgs(self):
        return [b["message"] for _p, b in self.sent]


class ItemList(Base):
    def test_de_hoje_a_30_dias_a_que_acaba_primeiro_antes(self):
        a, b, c = self.due("sal-001", "2026-12-04"), self.due("sal-002", "2026-11-04"), self.due("coz-001", "2026-11-20")
        self.due("sal-003", "2026-12-05"), self.due("sal-004", "2026-11-03"), self.due("sal-005", "sem data")
        self.assertEqual([(n, it["id"]) for n, it in S.warranties_logo(TODAY)], [(0, b["id"]), (16, c["id"]), (30, a["id"])],
                         "31 dias, a que já acabou e a sem data ficam de fora")
        S.warranties_logo(TODAY)[0][1]["name"] = "Outro"
        self.assertNotEqual(b["name"], "Outro", "uma cópia: quem lê não muda o item")
        self.assertEqual([x["dias"] for x in S.warranties_state(TODAY)["attributes"]["itens"]], [0, 16, 30], "o sensor lê a mesma")
        self.store.settings["garantia"] = False
        self.assertEqual(S.warranties_logo(TODAY), [])


class Message(Base):
    def test_uma_abre_a_ficha_e_varias_o_agora(self):
        one = lambda name, day, iid="x1": {"id": iid, "name": name, "warranty": day}  # noqa: E731
        n = S.warranty_notice([one("Geladeira", "2026-12-04")], TODAY)
        self.assertEqual((n["title"], n["message"], n["link"]),
                         ("InventarIA · 📅 Garantia", "Geladeira: a garantia acaba em 04/12/2026.", "/app/a1b2_inventario/i/x1"))
        self.assertEqual(S.warranty_notice([one("TV", "2026-11-04")], TODAY)["message"], "TV: a garantia acaba hoje.")
        self.assertEqual(S.warranty_notice([one("TV", "2026-11-05")], TODAY)["message"], "TV: a garantia acaba amanhã.")
        n = S.warranty_notice([one("Fone", "2026-12-04", "a"), one("Fone", "2026-12-04", "b"), one("TV", "2026-12-04", "c")], TODAY)
        self.assertEqual((n["message"], n["link"]), ("3 garantias acabam em 04/12/2026: Fone, Fone e TV.", "/app/a1b2_inventario/agora"),
                         "a mesma data uma vez só; dois itens com o mesmo nome são duas")
        n = S.warranty_notice([one("TV", "2026-11-04"), one("Fone", "2026-11-05", "b"), one("Mesa", "2026-12-04", "c")], TODAY)
        self.assertEqual(n["message"], "3 garantias acabam logo: TV hoje, Fone amanhã e Mesa em 04/12/2026.")
        n = S.warranty_notice([one(f"Item {i}", "2026-12-04", str(i)) for i in range(9)], TODAY)
        self.assertEqual(n["message"], "9 garantias acabam em 04/12/2026: Item 0, Item 1, Item 2, Item 3, Item 4, Item 5 e mais 3.")
        with mock.patch.object(S, "ingress_path", lambda: None):
            self.assertIsNone(S.warranty_notice([one("TV", "2026-11-04")], TODAY)["link"], "fora do Home Assistant, sem link")


class OncePerDay(Base):
    def test_todas_do_dia_juntas_e_nunca_duas_vezes(self):
        a, b = self.due("sal-001", "2026-12-04"), self.due("coz-001", "2026-11-20")
        self.assertEqual(S.warranties_tick(datetime(2026, 11, 4, 9, 59)), 0, "antes do horário")
        self.assertEqual((self.sent, os.path.exists(S.WARRANTIES_FILE)), ([], False))
        self.assertEqual(S.warranties_tick(datetime(2026, 11, 4, 10, 0)), 2)
        self.assertEqual(len(self.sent), 1, "uma mensagem só")
        who, body = self.sent[0]
        self.assertEqual((who, body["message"]), ("mobile_app_cel_ana", f"2 garantias acabam logo: {b['name']} em 20/11/2026 e {a['name']} em 04/12/2026."))
        self.assertEqual((body["data"]["tag"], body["data"]["channel"], body["data"]["url"]), ("inventaria-garantias-2026-11-04", "Garantias", "/app/a1b2_inventario/agora"))
        self.assertEqual(self.state(), {"dia": "2026-11-04", "avisadas": {b["id"]: "2026-11-20", a["id"]: "2026-12-04"}})
        self.due("sal-002", "2026-11-30")
        self.assertEqual(S.warranties_tick(datetime(2026, 11, 4, 18, 0)), 0, "o mesmo dia: a cadastrada à tarde espera a mensagem de amanhã")
        # o dia seguinte, com o app reiniciado (o estado vem do arquivo): só a nova
        self.assertEqual(S.warranties_tick(datetime(2026, 11, 5, 10, 30)), 1)
        self.assertEqual(self.msgs()[1:], [f"{self.item('sal-002')['name']}: a garantia acaba em 30/11/2026."])
        self.assertEqual(self.sent[-1][1]["data"]["url"], "/app/a1b2_inventario/i/sal-002")
        self.assertEqual(S.warranties_tick(datetime(2026, 11, 6, 10, 30)), 0)
        self.assertEqual(self.state()["dia"], "2026-11-06", "o dia sem nada também conta como conferido")
        # outra data na ficha: avisa de novo; a que já acabou sai do arquivo
        self.due("sal-001", "2026-12-10")
        self.assertEqual(S.warranties_tick(datetime(2026, 11, 21, 10, 0)), 1)
        self.assertEqual(self.state()["avisadas"], {"sal-001": "2026-12-10", "sal-002": "2026-11-30"})
        self.assertEqual(len(self.sent), 3)

    def test_o_horario_e_quem_recebe(self):
        self.due("sal-001", "2026-12-04")
        S.apply_settings({"garantia_hora": "18:30", "garantia_para": ["person.beto", "person.ana", "person.beto", "person.carla"]})
        self.assertEqual(S.warranties_tick(datetime(2026, 11, 4, 18, 0)), 0)
        self.assertEqual(S.warranties_tick(datetime(2026, 11, 4, 18, 30)), 1)
        self.assertEqual([p for p, _b in self.sent], ["mobile_app_cel_beto", "mobile_app_cel_ana"], "cada celular uma vez; quem não tem fica de fora")

    def test_sem_mandar_nada_e_marcado(self):
        self.due("sal-001", "2026-12-04")
        with mock.patch.object(S, "ha_request", side_effect=S.ApiError(502, "O Home Assistant não respondeu.")):
            self.assertApiError(502, S.warranties_tick, datetime(2026, 11, 4, 10, 0))
        self.assertFalse(os.path.exists(S.WARRANTIES_FILE))
        self.assertEqual(S.warranties_tick(datetime(2026, 11, 4, 10, 30)), 1, "o próximo tique manda")
        self.store.settings["garantia_para"] = ["person.carla"]
        self.assertApiError(400, S.warranties_tick, datetime(2026, 12, 4, 10, 0) if self.due("sal-002", "2026-12-20") else None, msg_part="Ninguém escolhido tem celular")

    def test_desligado_sem_ninguem_ou_sem_os_dados(self):
        self.due("sal-001", "2026-12-04")
        ten = datetime(2026, 11, 4, 10, 0)
        for change in ({"garantia_aviso": False}, {"garantia_aviso": "sim"}, {"garantia": False}, {"garantia_para": []}, {"garantia_para": "person.ana"}):
            with self.subTest(muda=change), mock.patch.dict(self.store.settings, change):
                self.assertEqual(S.warranties_tick(ten), 0)
        with mock.patch.object(self.store, "bad", True):
            self.assertEqual(S.warranties_tick(ten), 0, "sem os dados, ninguém é marcado como avisado")
        self.assertEqual((self.sent, os.path.exists(S.WARRANTIES_FILE)), ([], False))
        for garbage in ("[]", "{", '{"dia": 5, "avisadas": ["x"]}'):
            with self.subTest(lixo=garbage):
                self.sent.clear()
                with open(S.WARRANTIES_FILE, "w", encoding="utf-8") as f:
                    f.write(garbage)
                self.assertEqual(S.warranties_tick(ten), 1, "um arquivo estragado não cala o aviso")

    def test_o_laco_continua_depois_de_um_erro(self):
        with mock.patch.object(S, "warranties_tick", side_effect=[S.ApiError(400, "x"), RuntimeError("y"), KeyboardInterrupt]) as t, mock.patch.object(S.time, "sleep"):
            with self.assertRaises(KeyboardInterrupt):
                S.warranties_loop()
        self.assertEqual(t.call_count, 3)

    def test_o_hoje_dos_testes(self):
        self.due("sal-001", "2026-12-04")
        self.store.settings["garantia_hora"] = "00:00"
        with mock.patch.dict(os.environ, {"INV_HOJE": "2026-11-04"}):
            self.assertEqual(S.warranties_tick(), 1)


class Settings(Base):
    def test_o_que_a_tela_grava(self):
        self.store.settings.clear()
        self.assertEqual((S.warranty_notice_text(), S.warranty_time(), S.warranty_for()), (False, "10:00", []), "desligado de início")
        S.apply_settings({"garantia_aviso": True, "garantia_hora": "08:30", "garantia_para": ["person.ana", "person.ana"]})
        self.assertEqual((S.warranty_notice_text(), S.warranty_time(), S.warranty_for()), (True, "08:30", ["person.ana"]))
        for bad in ({"garantia_aviso": "sim"}, {"garantia_hora": "8h"}, {"garantia_hora": None}, {"garantia_para": "person.ana"}, {"garantia_para": ["todos"]}):
            with self.subTest(ruim=bad):
                self.assertApiError(400, S.apply_settings, bad)
        self.store.settings["garantia"] = False
        self.assertFalse(S.warranty_notice_text(), "sem o Controlar garantia, nada avisa")

    def test_testar_no_meu_celular(self):
        h = H({"X-Remote-User-Id": "u1"})
        with mock.patch.dict(os.environ, {"INV_HOJE": "2026-11-04"}):
            S.r_warranties_notify_test(h, {})
        self.assertEqual(h.out, {"ok": True, "sent": 1})
        who, body = self.sent[0]
        self.assertEqual((who, body["title"], body["message"], body["data"]["tag"]),
                         ("mobile_app_cel_ana", "InventarIA · 📅 Garantia (teste)", "Geladeira de exemplo: a garantia acaba em 04/12/2026.", "inventaria-garantias-teste"))
        self.assertFalse(os.path.exists(S.WARRANTIES_FILE), "o teste não conta como o aviso do dia")
        self.assertApiError(400, S.r_warranties_notify_test, H(), {}, msg_part="não está ligada a uma pessoa")

    def test_pelo_correria(self):
        self.store.settings.clear()
        call_fn = lambda name, args=None: F.call_fn(name, args or {}, {"nome": "Ana"}, "Conversa")  # noqa: E731
        o = json.loads(call_fn("opcoes"))
        self.assertEqual((o["avisar_garantia"], o["garantia_horario"], o["garantia_para"]), (False, "10:00", []))
        self.assertEqual(call_fn("mudar_opcoes", {"avisar_garantia": True}),
                         "Opções mudadas: avisar garantia ligado; falta dizer quem recebe o aviso da garantia (garantia_para).")
        self.assertEqual(call_fn("mudar_opcoes", {"garantia_para": ["ana", "Beto"], "garantia_horario": "18:30"}),
                         "Opções mudadas: o aviso da garantia às 18:30; o aviso da garantia vai para Ana, Beto.")
        o = json.loads(call_fn("opcoes"))
        self.assertEqual((o["avisar_garantia"], o["garantia_horario"], o["garantia_para"]), (True, "18:30", ["Ana", "Beto"]))
        self.assertEqual(call_fn("mudar_opcoes", {"avisar_garantia": True}), "Opções mudadas: avisar garantia ligado.", "já tem quem receba")
        for args, part in (({"garantia_horario": "18:15"}, "de meia em meia hora"), ({"garantia_para": ["Caio"]}, "Caio não é uma pessoa da casa"),
                            ({"garantia_para": "Ana"}, "a lista das pessoas"), ({"avisar_garantia": "sim"}, "true ou false")):
            with self.subTest(args=args), self.assertRaises(values.ToolError) as cm:
                call_fn("mudar_opcoes", args)
            self.assertIn(part, str(cm.exception))


if __name__ == "__main__":
    unittest.main()
