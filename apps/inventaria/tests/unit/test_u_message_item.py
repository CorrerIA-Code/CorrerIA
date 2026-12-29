"""O Colar mensagem do Novo item (ai_from_message, a rota /api/ai/text com mode single): a mensagem vira um item, com o valor, o cômodo, o dia em que
chegou e a garantia que ela diz. Não grava nada."""
import json
import os
from unittest import mock

from _boot import UnitBase, server as S

TEXT = "chegou a cafeteira, 350 reais, na cozinha"
READ = {"items": [{"name": "Cafeteira elétrica", "details": "Cafeteira de filtro.", "cat": "cozinha", "qty": "1", "value": 350, "room": "cozinha",
                   "arrived": "2026-11-04", "warranty": "04/11/2027", "existing": "", "confidence": "alta"}]}


class Base(UnitBase):
    def setUp(self):
        super().setUp()
        self.store.settings["garantia"] = True
        patch = mock.patch.dict(os.environ, {"INV_HOJE": "2026-11-04"})
        patch.start()
        self.addCleanup(patch.stop)

    def read(self, answer=READ, **body):
        ha = self.fake_ha()
        ha.ai_reply = lambda kind, payload: answer
        out = S.ai_from_message({"text": TEXT, "room": "sala", "mode": "single", **body})
        return out, ha.calls("POST", "/core/api/services/ai_task")[-1]["body"]


class Message(Base):
    def test_the_message_becomes_one_item(self):
        before = len(self.store.data["items"])
        self.store.settings["ai_entity"] = "ai_task.google_ai_task"
        self.store.settings["ai_chat"] = "ai_task.texto_apenas"
        out, sent = self.read()
        it = out["items"][0]
        self.assertEqual((it["name"], it["details"], it["cat"], it["qty"], it["value"]), ("Cafeteira elétrica", "Cafeteira de filtro.", "cozinha", "1", 350))
        self.assertEqual((it["room"], out["room"]), ("cozinha", "cozinha"), "o cômodo que a mensagem diz, e não o de onde abriu")
        self.assertEqual((it["arrived"], it["warranty"]), ("2026-11-04", "2027-11-04"))
        self.assertEqual((sent["entity_id"], sent["task_name"]), ("ai_task.texto_apenas", "InventarIA: ler a mensagem"), "sem foto, a IA para conversar")
        self.assertEqual(len(self.store.data["items"]), before, "ler não grava nada")
        recent = S.usage_summary()["recent"][0]
        self.assertEqual((recent["kind"], recent["images"]), ("mensagem", 0), "no Uso da IA")

    def test_what_the_ai_is_told(self):
        _, sent = self.read()
        p = sent["instructions"]
        for part in ("devolva exatamente 1 item", f"A mensagem que a pessoa colou:\n{TEXT}", "use exatamente esse valor", "Hoje é 2026-11-04.",
                     "Cômodos da casa (id = nome): sala = Sala de estar;", 'se ela não disse, "".', "Cômodo: Sala de estar."):
            self.assertIn(part, p)
        self.assertNotIn("Itens já cadastrados", p)
        line = next(ln for ln in p.splitlines() if ln.startswith('{"items":'))
        self.assertEqual(list(json.loads(line)["items"][0]), ["name", "details", "cat", "qty", "value", "room", "arrived", "warranty", "existing", "confidence"])

    def test_without_a_room_in_the_message_the_chosen_one_stays(self):
        out, _ = self.read({"items": [{"name": "Cafeteira", "room": "varanda gourmet"}]})
        self.assertEqual(out["items"][0]["room"], "sala")

    def test_a_date_that_is_not_valid_is_left_empty(self):
        out, _ = self.read({"items": [{"name": "Cafeteira", "arrived": "2031-01-01", "warranty": "um ano"}]})
        self.assertEqual((out["items"][0]["arrived"], out["items"][0]["warranty"]), ("", ""), "chegar no futuro e o que não é data")

    def test_with_the_warranty_off_no_dates(self):
        self.store.settings["garantia"] = False
        out, sent = self.read()
        self.assertNotIn("arrived", out["items"][0])
        self.assertNotIn('"arrived"', sent["instructions"])

    def test_a_consumable(self):
        self.store.settings["consumiveis"] = True
        area = self.store.create_room({"kind": "consumiveis"})
        out, sent = self.read({"items": [{"name": "Sabonete Lírio 90 g", "details": "Para o banho.", "cat": "c-higiene", "dur": 30, "value": 5}]},
                              room=area["id"], consumivel=True)
        it = out["items"][0]
        self.assertEqual((it["cat"], it["dur"], it["value"], it["room"]), ("c-higiene", 30, 0, ""))
        self.assertNotIn("arrived", it)
        self.assertIn("Este item é um consumível", sent["instructions"])
        self.assertNotIn("Cômodos da casa", sent["instructions"])

    def test_an_asset_has_no_room(self):
        area = self.store.create_room({"kind": "bens"})
        out, sent = self.read(room=area["id"])
        self.assertEqual(out["items"][0]["room"], "", "um bem não vai para um cômodo")
        self.assertNotIn("Cômodos da casa", sent["instructions"])

    def test_what_is_refused(self):
        self.assertApiError(400, S.ai_from_message, {}, msg_part="Preencha o campo mensagem")
        self.assertApiError(400, S.ai_from_message, {"text": "x" * 4001}, msg_part="limite")
        for answer in ({"items": []}, "não é JSON"):
            with self.subTest(answer=answer):
                self.fake_ha().ai_reply = lambda kind, payload, a=answer: a
                self.assertApiError(422, S.ai_from_message, {"text": "bom dia"}, msg_part="Não achei um item nessa mensagem.")
        self.store.settings["ai"] = False
        self.assertApiError(409, S.ai_from_message, {"text": TEXT}, msg_part="A IA está desligada")

    def test_the_example_without_home_assistant(self):
        with mock.patch.object(S, "AI_MOCK", True), mock.patch.object(S.time, "sleep"):
            it = S.ai_from_message({"text": TEXT, "room": "sala"})["items"][0]
        self.assertEqual((it["name"], it["value"], it["room"], it["arrived"]), ("Cafeteira elétrica", 350, "cozinha", "2026-11-04"))
