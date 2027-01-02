"""O que se pede de um item pelo CorrerIA, no limite de cada regra: a ficha inteira, a FIPE sem o valor da casa, o que muda num item, mover, juntar,
os dias a mais e as fotos que saem. Casa de teste."""
import json
import unittest
from unittest import mock

from _boot import server as S
from test_u_tools import Base

from assistant import items


class TheWholeSheet(Base):
    def test_every_field_of_one_item(self):
        """A ficha de dois criados-mudos de R$ 360, campo por campo, com a observação e quem cadastrou."""
        it = self.store.item("qua-003")
        it.update(flag="Pé solto", createdBy="Ana", updatedAt=it["createdAt"], details="", source=None)
        self.assertEqual(self.json("ver_item", {"id": "qua-003"}), {
            "id": "qua-003", "codigo": "QUA-003", "nome": "Criado-mudo de madeira", "comodo": {"id": "quarto", "codigo": "QUA", "nome": "Quarto"},
            "categoria": {"id": "moveis", "nome": "Móveis"}, "quantidade": "2", "valor": 360.0, "valor_de_cada": 180.0, "valor_desde": "2026-10-08", "detalhes": "",
            "observacao": "Pé solto", "fotos": 1, "origem": "cadastro manual", "cadastrado": {"em": "2026-10-08 09:00", "por": "Ana"}})

    def test_the_battery_only_with_the_devices_on(self):
        self.store.item("sal-007")["pilha"] = {"tipo": "AA", "n": 2}
        self.assertNotIn("pilha", self.json("ver_item", {"id": "sal-007"}))
        self.store.settings["aparelhos"] = True
        self.assertEqual(self.json("ver_item", {"id": "sal-007"})["pilha"], "2 AA")
        self.assertNotIn("pilha", self.json("ver_item", {"id": "sal-009"}))

    def test_when_the_ai_opinion_was_given(self):
        self.store.settings["consumiveis"] = True
        self.call_fn("cadastrar_itens", {"comodo": "Consumíveis", "itens": [{"nome": "Sabão em pó"}]})
        soap = next(i for i in self.store.data["items"] if i["name"] == "Sabão em pó")
        with mock.patch.object(items.requests, "ai_enabled", lambda: True), mock.patch.object(items.opinion, "par_of", lambda iid: {"nota": 7, "resumo": "Rende", "at": "2026-11-01T10:00:00-03:00"}):
            self.assertEqual(self.json("ver_item", {"id": soap["id"]})["parecer"], {"nota": 7, "resumo": "Rende", "em": "2026-11-01"})


class Fipe(Base):
    def ask(self, args, value=50000.0):
        answer = {"codigo": "001234-5", "ano": 2020, "marca": "Marca", "modelo": "Modelo", "mes": "novembro de 2026", "valor": value, "combustivel": "", "anos": [2019], "lido": ""}
        with mock.patch.object(items.vehicle_prices, "fipe_of", side_effect=lambda code, year: answer) as asked:
            return json.loads(items._fipe(args)), asked

    def test_a_car_without_a_value_has_no_difference(self):
        """Um carro sem valor gravado não «subiu» o preço inteiro; com o valor, a conta é a da tabela menos a da casa."""
        self.store.item("var-002").update(fipe="001234-5", fipeYear=2020, value=0)
        r, _ = self.ask({"id": "var-002"})
        self.assertEqual((r["item"], r["id"], r["valor_gravado"], r["valor_fipe"]), ("Bicicleta aro 29", "var-002", 0, 50000.0))
        self.assertNotIn("diferenca", r)
        self.store.item("var-002")["value"] = 52000
        self.assertEqual(self.ask({"id": "var-002"})[0]["diferenca"], -2000.0)

    def test_the_code_without_the_year_asks_nothing(self):
        for args in ({"codigo": "001234-5"}, {"ano": 2020}):
            with self.assertRaises(items.values.ToolError), mock.patch.object(items.vehicle_prices, "fipe_of", side_effect=AssertionError("perguntou sem o que precisa")):
                items._fipe(args)


class ResolviaTasks(Base):
    def test_whose_tasks_they_are(self):
        with mock.patch.object(items.resolvia, "resolvia_on", lambda: True), mock.patch.object(items.resolvia, "resolvia_tasks", lambda iid: []), mock.patch.object(items.resolvia, "resolvia_lists", lambda: []):
            self.assertEqual(json.loads(items._item_tasks({"id": "sal-007"})), {"item": "Smart TV 55 polegadas", "id": "sal-007", "tarefas": [], "listas": []})


class WhatChanges(Base):
    def test_one_item_has_no_total(self):
        self.assertNotIn("Total", self.call_fn("cadastrar_itens", {"comodo": "Sala", "itens": [{"nome": "Abajur azul", "valor": 120}]}))
        self.assertIn("Total: R$ 150.", self.call_fn("cadastrar_itens", {"comodo": "Sala", "itens": [{"nome": "Vela azul", "valor": 50}, {"nome": "Vela verde", "valor": 100}]}))

    def test_the_battery_and_the_meter(self):
        """A mudança diz como estava e como ficou: «(sem)» e «o do aparelho associado» para o que estava vazio."""
        self.assertIn("pilha: (sem) → 2 AA.", self.call_fn("editar_item", {"id": "sal-009", "pilha": {"tipo": "AA", "n": 2}}))
        self.assertIn("pilha: 2 AA → (sem).", self.call_fn("editar_item", {"id": "sal-009", "pilha": ""}))
        with mock.patch.object(items.consumables, "_light_of", lambda: {"gastos": [], "medidores": [{"id": "sensor.tv_energia"}]}):
            self.assertIn("medidor de luz: o do aparelho associado → sensor.tv_energia.", self.call_fn("editar_item", {"id": "sal-009", "medidor_de_luz": "sensor.tv_energia"}))

    def test_the_details_in_80_letters(self):
        """Os detalhes vêm numa linha só, com 80 letras; só o que passa disso ganha as reticências."""
        self.store.item("qua-006")["details"] = ""
        self.assertIn(f"detalhes: (vazio) → \"{'a' * 39} {'b' * 40}\".", self.call_fn("editar_item", {"id": "qua-006", "detalhes": "a" * 39 + "\n" + "b" * 40}))
        self.assertIn(f"→ \"{'c' * 80}…\".", self.call_fn("editar_item", {"id": "qua-006", "detalhes": "c" * 81}))
        self.assertIn("…\" → (vazio).", self.call_fn("editar_item", {"id": "qua-006", "detalhes": ""}))

    def test_moving_to_where_it_is(self):
        self.store.settings["zones"] = True
        self.error("mover_itens", {"ids": {"sal-007": True}, "comodo": "Quarto"}, "numa lista")
        self.assertEqual(self.call_fn("mover_itens", {"ids": ["sal-007"], "comodo": "Sala", "zona": "Rack"}).split(":")[0], "Já estava lá")
        self.assertEqual(self.call_fn("mover_itens", {"ids": ["sal-007", "sal-008"], "comodo": "Sala", "zona": "Rack"}).split(":")[0], "Já estavam lá")
        self.assertEqual(self.call_fn("mover_itens", {"ids": ["sal-007"], "comodo": "Quarto"}), "Movido para Quarto: Smart TV 55 polegadas (SAL-007 → QUA-007, id sal-007).")
        self.assertEqual(self.call_fn("mover_itens", {"ids": ["sal-007"], "comodo": "Quarto", "zona": "Parede"}), "Movido para Quarto: Smart TV 55 polegadas (QUA-007 → QUA-007, zona Parede, id sal-007).")

    def test_merging_says_how_to_undo(self):
        self.assertNotIn("devolve os outros", self.call_fn("juntar_itens", {"ids": ["esc-001", "esc-002"]}))
        self.assertIn("devolve os outros (sal-009, sal-010).", self.call_fn("juntar_itens", {"ids": ["sal-007", "sal-009", "sal-010"], "fica": "sal-007"}))

    def test_up_to_ten_years_more(self):
        self.store.settings["consumiveis"] = True
        self.call_fn("cadastrar_itens", {"comodo": "Consumíveis", "itens": [{"nome": "Filtro de água", "duracao_dias": 1}]})
        water = next(i for i in self.store.data["items"] if i["name"] == "Filtro de água")
        self.error("alterar_itens", {"ids": [water["id"]], "mais_dias": 3651}, "mais_dias: um número inteiro")
        self.assertIn("duração +7 dias", self.call_fn("alterar_itens", {"ids": [water["id"]], "mais_dias": 7}))
        self.assertEqual(self.store.item(water["id"])["dur"], 8)


class RemovePhotos(Base):
    def test_which_photos_go(self):
        """Um «sim» no lugar do número não é a foto 1, e quem tem uma foto só lê «1 foto»."""
        before = list(self.store.item("sal-007")["photos"])
        self.error("tirar_fotos", {"id": "sal-007", "quais": [True]}, "Diga quais")
        self.assertEqual(self.store.item("sal-007")["photos"], before)
        self.error("tirar_fotos", {"id": "sal-007", "quais": [2]}, "tem 1 foto: a 2 não existe")
        self.store.item("sal-009")["photos"] = ["a.jpg", "b.jpg"]
        self.error("tirar_fotos", {"id": "sal-009", "quais": [3]}, "tem 2 fotos: a 3 não existe")


if __name__ == "__main__":
    unittest.main()
