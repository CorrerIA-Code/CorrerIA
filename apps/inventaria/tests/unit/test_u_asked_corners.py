"""O que a IA e o CorrerIA perguntam do inventário, no limite de cada filtro e de cada ordem. Casa de teste, hoje 04/11/2026 (quarta-feira)."""
import json
import unittest
import unittest.mock as mock

from _boot import UnitBase, server as S

from assistant import consumables as C, overview as O, rooms as R, sales as V, values_inventaria as values
from services import news

TV, SOUND, RACK = "sal-007", "sal-009", "sal-008"


class Base(UnitBase):
    def setUp(self):
        super().setUp()
        self.store.settings.update(garantia=True, consumiveis=True, zones=True, news=True, ai=True, garantia_dias=30)

    def consumables(self, *bodies):
        """Consumíveis novos, com o que a tela grava: {name, dur, durAt, validade}."""
        room = self.store.create_room({"kind": "consumiveis"})
        made = self.store.create_items([{"room": room["id"], "name": b["name"]} for b in bodies], None)
        for it, b in zip(made, bodies, strict=True):
            it.update(b)
        return made

    def found(self, **args):
        return [x["id"] for x in json.loads(O._fetch({"limite": 200, **args}))["itens"]]

    def refused(self, part, **args):
        with self.assertRaises(values.ToolError) as e:
            O._fetch(args)
        self.assertIn(part, str(e.exception))


class Now(Base):
    def test_what_ends_within_a_week(self):
        """O consumível que acaba em sete dias entra; em oito, não."""
        self.consumables({"name": "Café", "validade": "2026-11-11"}, {"name": "Sal", "validade": "2026-11-12"})
        rows = [x for x in json.loads(O._now())["linhas"] if x["tipo"] == "consumivel"]
        self.assertEqual([(x["texto"], x["detalhe"]) for x in rows], [("Café", "vence em 7 dias")])

    def test_when_it_can_be_returned(self):
        """Comprado pela internet, dá para devolver até o sétimo dia: hoje, amanhã ou a data."""
        for arrived, until in (("2026-10-28", "hoje"), ("2026-10-29", "amanhã"), ("2026-10-30", "06/11/2026")):
            self.item(TV)["arrived"] = arrived
            rows = [x["detalhe"] for x in json.loads(O._now())["linhas"] if x["texto"] == self.item(TV)["name"]]
            self.assertEqual(rows, ["dá para devolver até " + until])


class Summary(Base):
    def summary(self):
        return json.loads(O._summary())

    def test_the_order(self):
        """As zonas pelo número do item, os últimos cadastrados pelo dia e os consumíveis pelo número, trinta no máximo."""
        living = self.items_in("sala")
        for it in self.store.data["items"]:
            it["zone"], it["createdAt"] = "", "2026-01-01T10:00:00-03:00"
        living[0].update(zone="Zona do um", seq=9, createdAt="2026-02-02T10:00:00-03:00")
        living[1].update(zone="Zona do dois", seq=3, createdAt="2026-03-03T10:00:00-03:00")
        living[2].update(zone="Sem número", seq=None, createdAt=None)
        made = self.consumables(*[{"name": f"Coisa {n}", "seq": 100 - n} for n in range(31)])
        d = self.summary()
        room = next(r for r in d["comodos"] if r["id"] == "sala")
        self.assertEqual(room["zonas"], ["Sem número", "Zona do dois", "Zona do um"])
        self.assertEqual([(x["id"], x["cadastrado_em"]) for x in d["ultimos_cadastrados"] if x["id"] in (living[0]["id"], living[1]["id"])], [(living[1]["id"], "2026-03-03"), (living[0]["id"], "2026-02-02")])
        self.assertEqual([x["id"] for x in d["consumiveis"]["lista"]], [i["id"] for i in reversed(made)][:30])

    def test_the_newest_first(self):
        every = self.store.data["items"]
        for n, it in enumerate(every):
            it["createdAt"] = f"2026-{1 + n // 28:02d}-{1 + n % 28:02d}T10:00:00-03:00"
        self.assertEqual([x["id"] for x in self.summary()["ultimos_cadastrados"]], [i["id"] for i in every[::-1][:10]])


class Search(Base):
    def test_the_value(self):
        """De 650 a 650 acha os de 650 justos; o maior abaixo do menor é recusado."""
        self.assertEqual(self.found(valor_min=650, valor_max=650), [SOUND, "coz-001"])
        self.refused("valor_max é menor", valor_min=650, valor_max=649)

    def test_the_zone(self):
        self.assertEqual(self.found(zona="geladeira"), ["coz-004"])

    def test_the_numbers_it_accepts(self):
        for field, part in (("garantia_em_dias", "garantia_em_dias"), ("acaba_em_dias", "acaba_em_dias")):
            self.assertEqual(self.found(**{field: 3650}), [])
            for bad in (True, "7", 3651, -1, 1.5):
                self.refused(part, **{field: bad})
        for bad in (True, "7", 0, 201):
            self.refused("limite: de 1 a 200", limite=bad)
            with self.assertRaises(values.ToolError):
                O._news_items({"limite": bad})

    def test_the_warranty(self):
        """A que acaba hoje ainda vale; na ordem da garantia, quem não tem fica no fim."""
        self.item(TV)["warranty"], self.item(SOUND)["warranty"], self.item(RACK)["warranty"] = "2026-11-20", "2026-11-04", "2026-11-03"
        self.assertEqual(self.found(garantia_em_dias=16), [SOUND, TV])
        self.assertEqual(self.found(garantia_em_dias=15), [SOUND])
        self.assertEqual(self.found(ordem="garantia", comodo="sala")[:4], [RACK, SOUND, TV, "sal-001"])

    def test_what_runs_out(self):
        coffee, salt = self.consumables({"name": "Café", "validade": "2026-11-09"}, {"name": "Sal", "validade": "2026-11-10"})
        self.assertEqual(self.found(acaba_em_dias=5), [coffee["id"]])
        self.assertEqual(self.found(acaba_em_dias=6), [coffee["id"], salt["id"]])
        self.assertEqual(self.found(acaba_de="2026-11-10", acaba_ate="2026-11-10"), [salt["id"]])

    def test_the_order_of_the_code(self):
        """Pelo número dentro do cômodo, e não pela ordem em que entrou."""
        living = self.items_in("sala")
        living[0]["seq"], living[3]["seq"] = 40, None
        ids = self.found(comodo="sala")
        self.assertEqual((ids[0], ids[-1]), (living[3]["id"], living[0]["id"]))


class News(Base):
    def test_the_newest_first(self):
        """As novas antes; entre iguais, a de data mais nova, e a sem data no fim."""
        rows = [{"titulo": t, "fonte": f"https://f.exemplo/{t}", "data": d, **({"nova": True} if n else {})} for t, d, n in (("sem data", "", False), ("velha", "2026-02-05", False), ("recente", "2026-10-20", False), ("nova", "2026-01-10", True))]
        S.write_json_atomic(S.NEWS_FILE, {"itens": {TV: {"at": "2026-11-01", "news": {"novidades": rows}}}})
        self.assertEqual([x["titulo"] for x in json.loads(O._news_items({}))["novidades"]], ["nova", "recente", "velha", "sem data"])


class Rooms(Base):
    def said(self, fn, **args):
        return fn(args, "Ana")

    def error(self, fn, **args):
        with self.assertRaises(values.ToolError) as e:
            fn(args, "Ana")
        return str(e.exception)

    def test_the_kind_of_an_asset(self):
        """Outro guarda a categoria do bem que já era outro; do carro, tira; e a garantia que é a mesma não grava de novo."""
        room = self.store.create_room({"kind": "bens"})
        car, boat = self.store.create_items([{"room": room["id"], "name": "Carro", "cat": "veiculos"}, {"room": room["id"], "name": "Barco", "cat": "moveis", "warranty": "2027-01-10"}], None)
        self.assertEqual(R._update_assets([car, boat], {"tipo": "outro"}, "Ana"), "2 bens alterados (tipo Outro).")
        self.assertEqual((car["cat"], boat["cat"]), ("outros", "moveis"))
        with mock.patch.object(self.store, "update_items") as saved:
            self.assertEqual(R._update_assets([boat], {"garantia": "2027-01-10"}, "Ana"), "1 bem alterado (garantia até 10/01/2027).")
            R._update_assets([boat], {"tipo": "outro"}, "Ana")
            self.assertFalse(saved.called, "nada mudou")
            R._update_assets([boat], {"garantia": "2027-01-11"}, "Ana")
            self.assertEqual(saved.call_args[0][0], [{"warranty": "2027-01-11", "id": boat["id"]}])

    def test_the_place_of_a_room(self):
        for bad in (True, 0, -1, "2", None, 1.0):
            self.assertIn("posicao", self.error(R._sort_rooms, comodo="varanda", posicao=bad))
        self.assertIn("Varanda agora é o 1º. A ordem: Varanda, Sala", self.said(R._sort_rooms, comodo="varanda", posicao=1))

    def test_checking_a_room(self):
        """O emprestado é dito; o de outro cômodo diz onde está."""
        self.item(TV)["lentTo"], self.item("coz-001")["lentTo"] = "Beto", "Beto"
        self.assertIn("está emprestado", self.error(R._check_room, comodo="sala", aqui=[TV]))
        for other in ("coz-001", "coz-002"):
            self.assertIn("está em Cozinha", self.error(R._check_room, comodo="sala", aqui=[other]))

    def test_one_or_many(self):
        """O plural de cada frase: um item, dois itens; um ano, dois anos."""
        living = self.items_in("varanda")
        for n in (3, 2, 1):
            for it in living[n:]:
                it["room"] = "sala"
            self.assertIn(f"Varanda tem {n} {'item' if n == 1 else 'itens'}: mova", self.error(R._edit_room, comodo="varanda", apagar=True))
        for name, how_many, sentence in (("Uma", 1, " 1 item foi para Outros."), ("Duas", 2, " 2 itens foram para Outros."), ("Nenhuma", 0, "")):
            cat = self.store.create_cat({"name": name})["id"]
            for it in self.items_in("sala")[:how_many]:
                it["cat"] = cat
            self.assertEqual(self.said(R._category, acao="apagar", nome=name), f"Categoria apagada: {name}.{sentence}")
        self.assertTrue(self.said(R._category, acao="mudar", nome="moveis", anos=1).endswith(" Dura 1 ano."))
        self.assertTrue(self.said(R._category, acao="mudar", nome="moveis", anos=2).endswith(" Dura 2 anos."))


class Consumables(Base):
    def setUp(self):
        super().setUp()
        self.old, self.coffee, self.salt = self.consumables({"name": "Café", "archived": "2026-10-01"}, {"name": "Café"}, {"name": "Sal"})

    def test_finding_one(self):
        """Pelo id sem ligar para a maiúscula, pelo código e pelo nome, o que está em uso antes do arquivado."""
        self.salt["id"] = "sal-fino"
        self.assertEqual([C._cons_by(v)["id"] for v in ("SAL-FINO", "sal-fino", self.store.tag(self.salt), "cafe")], ["sal-fino"] * 3 + [self.coffee["id"]])

    def test_the_photo_of_the_new_one(self):
        """A categoria e os detalhes que a IA leu na foto vão para o que entra."""
        read = {"items": [{"name": "Café gelado", "details": "Lata de 300 ml", "cat": "c-limpeza"}]}
        with mock.patch.object(C.files, "_attachment_photos", lambda *a: list(self.item(TV)["photos"])), mock.patch.object(C.photo_items, "ai_identify", lambda body: read):
            self.assertIn("Café gelado", C._replace_with_photo({"antigo": self.coffee["id"]}, "Ana", {"b64": "x"}))
        new = next(i for i in self.store.data["items"] if i["name"] == "Café gelado")
        self.assertEqual((new["cat"], new["details"]), ("c-limpeza", "Lata de 300 ml"))

    def test_why_they_like_it(self):
        """De um só, o porquê é o que ficou nele; de vários, o que a pessoa disse agora; só de um se pede."""
        say = lambda **a: C._taste({"gosto": "amei", **a}, "Ana")  # noqa: E731
        self.assertTrue(say(id=self.salt["id"]).endswith("guarde em por_que."))
        self.assertEqual(say(id=self.salt["id"], por_que="não empedra"), "Amados: Sal (por quê: não empedra).")
        self.assertEqual(say(id=self.salt["id"]), "Amados: Sal (por quê: não empedra).")
        self.assertEqual(say(ids=[self.salt["id"], self.coffee["id"]]), "Amados: Sal, Café.")
        self.assertEqual(say(ids=[self.salt["id"], self.coffee["id"]], por_que="bons"), "Amados: Sal, Café (por quê: bons).")

    def test_what_spends_the_most(self):
        spent = {"gastos": [{"id": TV, "kwh": 12, "dias": 30, "reais": 9.6}], "preco": 0.8, "medidores": []}
        with mock.patch.object(C.devices, "read_electricity", lambda: spent), mock.patch.object(C.luz_m, "txt", lambda g: "R$ 9,60"):
            self.assertEqual(json.loads(C._electricity_expense({}))["itens"][0], {"id": TV, "codigo": "SAL-007", "nome": "Smart TV 55 polegadas", "comodo": "Sala de estar", "por_mes": "R$ 9,60", "kwh_por_mes": 12, "dias_medidos": 30})

    def test_the_weak_batteries(self):
        """A de 20% já é fraca com o limite em 20, e o cômodo é o do item ligado."""
        battery = {"tipo": "AAA", "qtd": 2}
        self.item(TV)["ha"] = ["sensor.tv"]
        devices = [{"ids": ["sensor.tv"], "nome": "Controle", "area": "Área", "pilha": battery, "bateria": n, "sensores": []} for n in (21, 20)]
        with mock.patch.object(C.devices, "read_devices", lambda: devices), mock.patch.object(C.devices, "weak_one", lambda: 20), mock.patch.object(C.aparelhos_m, "battery_txt", lambda p: "2 AAA"), mock.patch.object(C.devices, "item_battery", lambda it: battery):
            rows = json.loads(C._batteries())["aparelhos"]
        self.assertEqual([(x["fraca"], x["comodo"], x["nome"]) for x in rows], [(True, "Sala de estar", "Smart TV 55 polegadas"), (False, "Sala de estar", "Smart TV 55 polegadas")])

    def test_taking_a_disliked_one_off(self):
        """Pelo nome, e pelo tipo quando ele é dito: a marca Rex e o produto Rex são dois."""
        for kind in ("marca", "produto"):
            self.store.add_disliked({"tipo": kind, "nome": "Rex"}, "Ana")
        self.store.add_disliked({"tipo": "produto", "nome": "Lux"}, "Ana")
        left = lambda: [(o["tipo"], o["nome"]) for o in self.store.disliked()]  # noqa: E731
        C._dislike_brand({"tirar": True, "nome": "rex", "tipo": "produto"}, "Ana")
        self.assertEqual(left(), [("marca", "Rex"), ("produto", "Lux")])
        for wrong in ({"nome": "Lux", "tipo": "marca"}, {"nome": "Outra"}, {}):
            with self.assertRaises(values.ToolError):
                C._dislike_brand({"tirar": True, **wrong}, "Ana")
        C._dislike_brand({"tirar": True, "nome": "lux"}, "Ana")
        self.assertEqual(left(), [("marca", "Rex")], "sem dizer o tipo, qualquer um")


class Sales(Base):
    def error(self, part, fn, *a):
        with self.assertRaises(values.ToolError) as e:
            fn(*a)
        self.assertIn(part, str(e.exception))

    def test_the_sales_in_order(self):
        """À venda e vendidos, o mais novo primeiro; no mesmo dia de venda, o da hora mais nova."""
        for iid, at in ((TV, "2026-10-01"), (SOUND, "2026-11-01")):
            self.item(iid)["sale"] = {"at": at, "price": 100}
        self.store.data["sold"] = [{"id": f"v{n}", "name": name, "soldAt": day, "soldTs": ts, "soldValue": 10, "soldRoom": room} for n, (name, day, ts, room) in enumerate(
            (("Um", "2026-10-02", "2026-10-02T09:00", "Sala"), ("Dois", "2026-10-02", "2026-10-02T10:00", None), (None, "2026-10-03", None, "Sala"), ("Quatro", "2026-10-01", "2026-10-09", "Sala")))]
        d = json.loads(V._sales())
        self.assertEqual([x["id"] for x in d["a_venda"]], [SOUND, TV])
        self.assertEqual([(x["nome"], x["comodo"]) for x in d["vendidos"]], [("", "Sala"), ("Dois", ""), ("Um", "Sala"), ("Quatro", "Sala")])
        self.assertEqual((d["soma_pedida"], d["soma_vendida"]), (200, 40))

    def sell(self, *ids, **a):
        return V._put_on_sale({"ids": list(ids), **a}, "Ana")

    def test_many_at_once(self):
        """Vários de uma vez, sem preço; e fora da venda, com o nome de cada um."""
        for bad in ("x", [], {"a": 1}, None):
            self.error("Falta: ids", V._put_on_sale, {"ids": bad}, "Ana")
        self.assertEqual(self.sell(TV, SOUND), "2 itens à venda: Smart TV 55 polegadas, Soundbar.")
        self.assertTrue(self.item(TV)["sale"])
        self.sell(TV, SOUND, observacao="retirar aqui")
        self.assertEqual(self.item(SOUND)["sale"]["note"], "retirar aqui")
        self.assertEqual(self.sell(TV, SOUND, tirar=True), "Fora da venda: Smart TV 55 polegadas, Soundbar.")

    def test_the_price_it_suggests(self):
        """Sem dizer o preço, vai o valor do item, também o de R$ 1; o sem valor vai sem preço, e o que já tem preço fica com o dele."""
        for value, price in ((1, 1), (0.5, 0.5), (0, None)):
            self.item(TV).update(value=value)
            self.item(TV).pop("sale", None)
            self.sell(TV)
            self.assertEqual(self.item(TV)["sale"].get("price"), price)
        self.item(SOUND)["sale"] = {"at": "2026-10-01", "price": 70}
        self.sell(SOUND)
        self.assertEqual(self.item(SOUND)["sale"]["price"], 70)

    def test_a_percentage_of_the_value(self):
        """Vinte por cento abaixo de R$ 2.300 são R$ 1.840; o sem valor fica sem preço."""
        self.item(SOUND)["value"] = 0
        self.assertEqual(self.sell(TV, SOUND, percentual=-20), "À venda (-20% sobre o valor): Smart TV 55 polegadas: R$ 1840,00; Soundbar: sem preço (sem valor).")
        self.item(SOUND)["value"] = 1
        self.assertEqual(self.sell(TV, SOUND, percentual=10), "À venda (+10% sobre o valor): Smart TV 55 polegadas: R$ 2530,00; Soundbar: R$ 1,10.")
        self.assertIn("(0% sobre o valor): Soundbar: R$ 1,00", self.sell(SOUND, percentual=0))
        self.assertIn("(+1% sobre o valor)", self.sell(SOUND, percentual=1))
        for pct, price in ((500, 6), (-99, 0.01)):
            self.sell(SOUND, percentual=pct)
            self.assertEqual(self.item(SOUND)["sale"]["price"], price)
        for bad in (501, -100):
            self.error("percentual: de -99 a 500", V._put_on_sale, {"ids": [SOUND], "percentual": bad}, "Ana")

    def test_what_it_says_about_the_money(self):
        """Com o GerencIA ligado, a venda com valor lembra de lançar o recebimento; a sem valor e a casa sem o GerencIA, não."""
        for on, value, reminds in ((True, 100, True), (True, 0, False), (False, 100, False)):
            sold = {"sold": {"id": "x", "name": "TV", "soldValue": value, "soldAt": "2026-11-01"}, "recebido": False, "erro_gerencia": ""}
            with mock.patch.object(V.gerencia, "sell", lambda *a, sold=sold, **k: sold), mock.patch.object(V.gerencia, "gerencia_receives", lambda on=on: {} if on else None):
                self.assertEqual("não foi lançado" in V._mark_sold({"id": TV, "valor": value}, "Ana"), reminds, (on, value))


if __name__ == "__main__":
    unittest.main()
