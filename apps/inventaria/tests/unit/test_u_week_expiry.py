"""O Vencimento dos consumíveis por semana, nas ferramentas do CorrerIA: o buscar_itens filtra por um grupo (vencimento) e cada consumível diz o
dele, como a tela agrupa: Já acabou, Esta semana (até o domingo, com o de hoje), Semana que vem (de segunda a domingo), Este mês (o resto do mês),
Mês que vem, Depois e Sem duração. O dia fixo (INV_HOJE) e os consumíveis inventados."""
import json
import os
import unittest
from datetime import date
import unittest.mock as mock

from _boot import UnitBase

from ai import tools_inventaria as F
from assistant import definitions_inventaria as definitions  # noqa: E402
from assistant import values_inventaria as values  # noqa: E402

ANA = {"id": "person.ana", "nome": "Ana"}
TODAY = "2026-11-11"  # uma quarta-feira: a semana vai até o domingo, 15; a que vem, de 16 a 22


class Group(unittest.TestCase):
    def g(self, end, today):
        return definitions.due_group(end, date.fromisoformat(today))

    def test_numa_quarta(self):
        cases = {"": "sem_duracao", None: "sem_duracao", "2026-11-10": "acabou", "2026-11-11": "esta_semana", "2026-11-15": "esta_semana",
                 "2026-11-16": "semana_que_vem", "2026-11-22": "semana_que_vem", "2026-11-23": "este_mes", "2026-11-30": "este_mes",
                 "2026-12-01": "mes_que_vem", "2026-12-31": "mes_que_vem", "2027-01-01": "depois"}
        self.assertEqual({k: self.g(k, TODAY) for k in cases}, cases)

    def test_no_domingo_e_na_segunda(self):
        # domingo: a semana é só hoje; a que vem começa amanhã
        self.assertEqual([self.g(d, "2026-11-15") for d in ("2026-11-15", "2026-11-16", "2026-11-22", "2026-11-23")],
                         ["esta_semana", "semana_que_vem", "semana_que_vem", "este_mes"])
        # segunda: a semana inteira pela frente
        self.assertEqual([self.g(d, "2026-11-09") for d in ("2026-11-15", "2026-11-16", "2026-11-22", "2026-11-23")],
                         ["esta_semana", "semana_que_vem", "semana_que_vem", "este_mes"])

    def test_a_semana_que_passa_do_mes_e_do_ano(self):
        # segunda, 28/12: esta semana vai até 03/01 e a que vem até 10/01, antes do Mês que vem
        self.assertEqual([self.g(d, "2026-12-28") for d in ("2026-12-31", "2027-01-03", "2027-01-04", "2027-01-10", "2027-01-11", "2027-02-01")],
                         ["esta_semana", "esta_semana", "semana_que_vem", "semana_que_vem", "mes_que_vem", "depois"])


class InTools(UnitBase):
    def setUp(self):
        super().setUp()
        self.store.settings["consumiveis"] = True
        area = self.store.create_room({"kind": "consumiveis"})
        items = [("Pilhas velhas", 5), ("Detergente", 10), ("Esponja", 14), ("Sabão em pó", 15), ("Filtro de café", 21),
                 ("Amaciante", 22), ("Pasta de polir", 45), ("Fita isolante", 120), ("Lâmpada reserva", 0)]
        self.ids = {}
        for name, days in items:
            it = self.store.create_items([{"room": area["id"], "name": name, **({"dur": days} if days else {})}], "Ana")[0]
            self.store.item(it["id"])["durAt"] = "2026-11-01T08:00:00"  # dura até 1º/11 mais os dias
            self.ids[name] = it["id"]
        env = mock.patch.dict(os.environ, {"INV_HOJE": TODAY})
        env.start()
        self.addCleanup(env.stop)

    def json(self, name, args):
        return json.loads(F.call_fn(name, args, ANA, "Claude"))

    def names(self, due_date):
        return [i["nome"] for i in self.json("buscar_itens", {"vencimento": due_date})["itens"]]

    def test_cada_grupo_o_que_acaba_antes_primeiro(self):
        self.assertEqual(self.names("acabou"), ["Pilhas velhas"])
        self.assertEqual(self.names("esta_semana"), ["Detergente", "Esponja"], "hoje e o domingo")
        self.assertEqual(self.names("semana_que_vem"), ["Sabão em pó", "Filtro de café"], "de segunda a domingo")
        self.assertEqual(self.names("este_mes"), ["Amaciante"], "o resto do mês, depois da semana que vem")
        self.assertEqual(self.names("mes_que_vem"), ["Pasta de polir"])
        self.assertEqual(self.names("depois"), ["Fita isolante"])
        self.assertEqual(self.names("sem_duracao"), ["Lâmpada reserva"])

    def test_cada_consumivel_diz_o_grupo_dele(self):
        r = self.json("buscar_itens", {"comodo": "Consumíveis", "limite": 50})
        groups = {i["nome"]: i["vencimento"] for i in r["itens"]}
        self.assertEqual(groups, {"Pilhas velhas": "Já acabou", "Detergente": "Esta semana", "Esponja": "Esta semana",
                                  "Sabão em pó": "Semana que vem", "Filtro de café": "Semana que vem", "Amaciante": "Este mês",
                                  "Pasta de polir": "Mês que vem", "Fita isolante": "Depois", "Lâmpada reserva": "Sem duração"})
        soap = self.json("ver_item", {"id": self.ids["Sabão em pó"]})
        self.assertEqual((soap["dura_ate"], soap["vencimento"]), ("2026-11-16", "Semana que vem"))

    def test_os_itens_da_casa_ficam_de_fora(self):
        self.assertNotIn("vencimento", self.json("buscar_itens", {"texto": "Sofá"})["itens"][0])
        all_items = self.json("buscar_itens", {"vencimento": "sem_duracao", "limite": 50})["itens"]
        self.assertEqual([i["nome"] for i in all_items], ["Lâmpada reserva"], "só os consumíveis")

    def test_um_grupo_que_nao_existe_diz_os_que_valem(self):
        with self.assertRaises(values.ToolError) as cm:
            F.call_fn("buscar_itens", {"vencimento": "proxima_semana"}, ANA, "Claude")
        self.assertEqual(str(cm.exception), "vencimento: acabou, esta_semana, semana_que_vem, este_mes, mes_que_vem, depois, sem_duracao.")
        input_data = next(f for f in definitions.item_list() if f["nome"] == "buscar_itens")["entrada"]["properties"]["vencimento"]
        self.assertEqual(input_data["enum"], ["acabou", "esta_semana", "semana_que_vem", "este_mes", "mes_que_vem", "depois", "sem_duracao"])


if __name__ == "__main__":
    unittest.main()
