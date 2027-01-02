"""O que o EconomIA diz das compras, no limite de cada regra: o que se aceita da resposta, quando pergunta de novo e de qual consumível ele fala. Casa de
teste, hoje 04/11/2026; nenhum pedido sai do computador."""
import unittest
from unittest import mock

from _boot import UnitBase

from data import files
from integrations import apps, economia


class Shopping(UnitBase):
    def setUp(self):
        super().setUp()
        self.store.settings.update(consumiveis=True)
        area = self.store.create_room({"kind": "consumiveis"})["id"]
        self.cons = self.store.create_items([{"room": area, "name": n} for n in ("Café", "Arroz")], "Ana")

    def test_what_the_answer_says(self):
        """Só entra na tela o que veio do jeito certo; o resto fica vazio."""
        full = {"vezes": 3, "reposicao": {"texto": "A cada 30 dias"}, "listas": ["Semanal", 5, " ", "Da  praia"], "lista_padrao": " Semanal ", "texto": "Comprado 3 vezes."}
        out = economia.economia_purchases(full)
        self.assertEqual([out[k] for k in ("vezes", "listas", "lista_padrao", "texto")], [3, ["Semanal", "Da praia"], "Semanal", "Comprado 3 vezes."])
        self.assertEqual(out["reposicao"]["texto"], "A cada 30 dias")
        bad = economia.economia_purchases({"vezes": "3", "reposicao": {"na_hora": True}, "listas": "Semanal", "lista_padrao": 5})
        self.assertEqual([bad[k] for k in ("vezes", "listas", "lista_padrao", "texto", "reposicao")], [0, [], "", "", {"texto": "", "proxima": "", "na_hora": True}])
        self.assertEqual(economia.economia_purchases({"vezes": True})["vezes"], 0)

    def test_what_goes_to_the_list(self):
        """Vai para a lista um consumível, com o EconomIA compartilhando; um item da casa, não."""
        iid = self.cons[0]["id"]
        with mock.patch.object(economia, "economia_on", lambda: True):
            self.assertEqual(economia.economia_consumable(iid)["name"], "Café")
            for bad in ("sal-007", "sumiu"):
                self.assertApiError(404, economia.economia_consumable, bad)
        with mock.patch.object(economia, "economia_on", lambda: False):
            self.assertApiError(404, economia.economia_consumable, iid)

    def test_when_it_asks_again(self):
        """Uma resposta vale 180 segundos justos; sem resposta, só pergunta de novo depois de 60."""
        coffee = self.cons[0]
        ask = lambda now: bool(self.at(now, lambda: economia._list_missing([coffee])))  # noqa: E731
        with mock.patch.object(economia, "economia_info", lambda: {"compras": "/c"}), mock.patch.dict(economia._item_list, clear=True), \
                mock.patch.object(economia, "_is_list_silent", [None]):
            self.assertTrue(ask(1000.0))
            economia._item_list[coffee["id"]] = ("Café", True, 1000.0)
            self.assertEqual([ask(1000.0 + s) for s in (180, 181)], [False, True])
            economia._is_list_silent[0] = 5000.0
            self.assertEqual([ask(5000.0 + s) for s in (59, 60)], [False, True])

    @staticmethod
    def at(now, fn):
        with mock.patch.object(economia.time, "monotonic", lambda: now):
            return fn()

    def test_which_one_by_the_name(self):
        """O consumível com aquele nome, o que está em uso primeiro; nunca um item da casa."""
        old, new = self.store.create_items([{"room": self.cons[0]["room"], "name": "Vela"} for _ in range(2)], "Ana")
        self.store.item(old["id"])["archived"] = True
        self.assertEqual(economia._consumable_by_name("vela")["id"], new["id"])
        self.store.item(new["id"])["archived"] = True
        self.assertEqual(economia._consumable_by_name("vela")["id"], old["id"])
        self.store.item("sal-007")["name"] = "Açúcar"
        self.assertApiError(404, economia._consumable_by_name, "Açúcar")
        self.store.settings["consumiveis"] = False
        self.assertApiError(404, economia._consumable_by_name, "vela")

    def test_until_when_it_can_be_undone(self):
        """A compra guardada para o Desfazer vale até o último dia do prazo, com ele."""
        row = lambda day: {"dia": day, "antes": {}, "dela": []}  # noqa: E731
        with mock.patch.object(apps, "ECO_SHOPPING_DAYS", 3):
            files.write_json_atomic(apps.ECO_SHOPPING_FILE, {"a": row("2026-11-01"), "b": row("2026-10-31"), "c": row(None), "d": "torto"})
            self.assertEqual(list(economia._economia_purchases()), ["a"])

    def test_the_day_of_a_late_purchase(self):
        """A compra de ontem leva o dia dela; a de hoje, não precisa."""
        with mock.patch.object(economia.dates, "now_iso", lambda: "2026-11-04T10:00:00-03:00"):
            self.assertEqual([economia._notice_day({"em": d}) for d in ("2026-11-03", "2026-11-04", "2026-11-05", None)], ["2026-11-03", "", "", ""])


if __name__ == "__main__":
    unittest.main()
