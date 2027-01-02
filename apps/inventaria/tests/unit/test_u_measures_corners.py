"""O prazo justo de cada coisa: os Apagados, a Tabela FIPE e a luz de cada item; e o que o CorrerIA fica sabendo que está ligado. Casa de teste, hoje
04/11/2026."""
import unittest
from datetime import date, datetime, timedelta
from unittest import mock

from _boot import UnitBase

from data import files
from integrations import apps, vehicle_prices
from services import card_warranty, devices, item_energy, numbers
import settings

NOW = 1_793_800_000
DAY = 24 * 3600


class Deleted(UnitBase):
    def put(self, **dado):
        return {"id": "a1", "em": NOW - 30 * DAY, "tipo": "item", "comodo": "Sala", "dado": {"id": "x", "name": "TV", **dado}}

    def test_the_last_day(self):
        """Passados os 30 dias justos, o apagado já saiu do prazo; um segundo antes, ainda volta."""
        self.store.settings["apagados_dias"] = 30
        self.store.deleted.items = [self.put()]
        self.assertEqual([len(self.store.deleted.outside(NOW + s)) for s in (-1, 0)], [1, 0])

    def test_a_torn_attachment(self):
        """Um anexo torto não esconde os outros: perdido, a faxina apagaria o arquivo."""
        self.store.settings["apagados_dias"] = 0
        self.store.deleted.items = [self.put(anexos=["torto", {"nome": "sem arquivo"}, {"file": "a" * 24 + ".pdf"}])]
        self.assertEqual(self.store.deleted.attachments(NOW), {"a" * 24 + ".pdf"})


class Fipe(UnitBase):
    ROW = {"ano": 2020, "valor": 50_000, "marca": "Lua", "modelo": "Lua 1.0", "mes": "novembro de 2026"}
    HERE = datetime(2026, 11, 4, 10, 0)

    def setUp(self):
        super().setUp()
        self.asked = []
        clock = mock.Mock(wraps=datetime)
        clock.now = lambda: self.HERE
        for p in (mock.patch.object(vehicle_prices, "datetime", clock), mock.patch.object(vehicle_prices.fipe, "query", lambda code: self.asked.append(code) or [self.ROW]),
                  mock.patch.object(vehicle_prices.fipe, "choose", lambda *a: self.asked.append(a) or [{"id": "1"}]), mock.patch.dict(vehicle_prices._lists, clear=True)):
            p.start()
            self.addCleanup(p.stop)

    def kept(self, age, **more):
        files.write_json_atomic(settings.FIPE_FILE, {"001234-5": {"em": (self.HERE - age).isoformat(), "linhas": [self.ROW], "anos": [2020], **more}})

    def test_until_when_a_price_is_good(self):
        """O preço guardado e as listas valem até o prazo; no dia justo, pergunta de novo."""
        limit = timedelta(days=settings.FIPE_DAYS)
        for age, times in ((limit - timedelta(seconds=1), 0), (limit, 1)):
            self.asked.clear()
            self.kept(age)
            vehicle_prices.fipe_rows("001234-5", 2020)
            self.assertEqual(len(self.asked), times)
            self.asked.clear()
            vehicle_prices._lists[("carros",)] = (self.HERE - age, [])
            vehicle_prices.choose("carros")
            self.assertEqual(len(self.asked), times)

    def test_a_year_the_table_does_not_have(self):
        """Com a resposta da segunda fonte guardada, um ano que o carro não tem não pergunta de novo a cada vez."""
        self.kept(timedelta(days=1), reserva=True, dias={"2020": (self.HERE - timedelta(days=1)).isoformat()})
        self.assertEqual(vehicle_prices.fipe_rows("001234-5", 1999)["anos"], [2020])
        self.assertEqual(self.asked, [])

    def test_sixty_codes(self):
        """Ficam os 60 códigos lidos por último; sai o mais antigo."""
        old = {f"{n:06d}-0": {"em": (self.HERE - timedelta(days=n + 100)).isoformat(), "linhas": [self.ROW], "anos": [2020]} for n in range(60)}
        files.write_json_atomic(settings.FIPE_FILE, old)
        vehicle_prices.fipe_rows("001234-5", 2020)
        kept = files.read_json(settings.FIPE_FILE)
        self.assertEqual((len(kept), "000059-0" in kept, "000000-0" in kept, "001234-5" in kept), (60, False, True, True))


class Energy(unittest.TestCase):
    def test_how_it_is_written(self):
        """De 10 em diante, sem as casas; um dia no singular."""
        say = lambda **g: item_energy.txt({"kwh": None, "reais": None, "dias": 1, **g}).replace("\u00a0", " ")  # noqa: E731
        self.assertEqual([say(kwh=5, reais=v) for v in (9.99, 10, 10.5)], ["R$ 9,99 por mês", "R$ 10 por mês", "R$ 10 por mês"])
        self.assertEqual([say(kwh=v) for v in (9.9, 10, 58.4)], ["9,9 kWh por mês", "10 kWh por mês", "58 kWh por mês"])
        self.assertEqual([say(dias=d) for d in (1, 2)], ["medindo há 1 dia", "medindo há 2 dias"])


class Correria(UnitBase):
    def news(self, ai=False, **kinds):
        self.store.settings.update({"itens": False, "bens": False, "consumiveis": False, **kinds})
        with mock.patch.object(apps.requests, "ai_enabled", lambda: ai):
            return [x["tipo"] for x in apps.correria_new()], apps.correria_resources()

    def test_what_can_be_created(self):
        """O + do CorrerIA mostra só o que o tipo ligado aceita."""
        self.assertEqual(self.news(itens=True)[0], ["item", "comodo", "categoria", "venda", "cupom"])
        self.assertEqual(self.news(itens=True, ai=True)[0], ["item", "catalog", "comodo", "categoria", "venda", "cupom"])
        self.assertEqual(self.news(bens=True, ai=True)[0], ["bem", "categoria", "venda"])
        self.assertEqual(self.news(consumiveis=True, ai=True)[0], ["consumivel", "categoria", "gosto", "cupom"])

    def test_what_is_on(self):
        """As zonas são dos itens da casa; a garantia, dos itens ou dos bens."""
        self.store.settings.update(garantia=True)
        for zones, kinds, want in ((True, {"itens": True}, (True, True)), (False, {"itens": True}, (False, True)), (True, {"bens": True}, (False, True)), (True, {"consumiveis": True}, (False, False))):
            self.store.settings["zones"] = zones
            out = self.news(**kinds)[1]
            self.assertEqual((out["zonas"], out["garantia"]), want, (zones, kinds))

    def test_every_fifteen_minutes(self):
        """O arquivo da ligação é gravado de novo a cada 15 minutos."""
        waits = []

        def sleep(s):
            waits.append(s)
            raise InterruptedError
        with mock.patch.object(apps, "CONNECTION"), mock.patch.object(apps, "correria_publish"), mock.patch.object(apps.time, "sleep", sleep):
            self.assertRaises(InterruptedError, apps.connection_loop)
        self.assertEqual(waits, [900])


class Numbers(UnitBase):
    def setUp(self):
        super().setUp()
        self.store.settings.update(garantia=True, consumiveis=True, bens=True)
        self.area = self.store.create_room({"kind": "bens"})["id"]

    def ctx(self, **more):
        self.store.settings.update(more)
        with mock.patch.object(numbers.gerencia, "gerencia_rates", lambda: {"veiculos": 20, "outros": 0}), mock.patch.object(numbers.enabled, "deprec_enabled", lambda: True):
            return numbers.charts_ctx(date(2026, 11, 4))

    def test_the_warranties_chart(self):
        """O gráfico das garantias vale com os itens ou com os bens, e só com Controlar garantia ligado."""
        self.store.item("sal-007")["warranty"] = "2026-11-20"
        self.store.create_items([{"room": self.area, "name": "Carro", "value": 1000, "cat": "veiculos"}], "Ana")[0]["warranty"] = "2026-12-01"
        names = lambda **m: [x["nome"] for x in (self.ctx(**m)["garantias"] or {"linhas": []})["linhas"]]  # noqa: E731
        self.assertEqual(len(names()), 2)
        self.assertEqual(names(itens=False), ["Carro"])
        self.assertEqual(len(names(itens=True, bens=False)), 1)
        self.assertEqual(names(garantia=False), [])

    def test_the_loss_of_each_kind(self):
        """Cada bem perde a taxa da categoria dele: um carro de R$ 1.000 a 20% ao ano vale R$ 800 daqui a um ano."""
        self.store.create_items([{"room": self.area, "name": "Carro", "value": 1000, "cat": "veiculos"}], "Ana")[0].update(valueAt="2026-11-04")
        self.assertAlmostEqual(self.ctx()["deprec"]["ano"], 800, delta=1)

    def test_what_was_sold_in_the_year(self):
        """O ano da casa conta os vendidos com os itens ou com os bens ligados; só com os consumíveis, não."""
        for kinds, n in (({"itens": True, "bens": False}, 1), ({"itens": False, "bens": True}, 1), ({"itens": False, "bens": False}, 0)):
            self.store.settings.update(kinds)
            with mock.patch.object(type(self.store), "sold", lambda s: ["vendido"]), mock.patch.object(numbers.year, "of_home", lambda r, i, sold, *a: len(sold)):
                self.assertEqual(numbers.home_year(2026), n, kinds)

    def test_once_an_hour(self):
        """Os números do mês são guardados ao abrir e, depois, de hora em hora."""
        with mock.patch.object(numbers, "_indicators_at", [0.0]), mock.patch.object(numbers.threading, "Thread") as thread:
            for now, times in ((100.0, 1), (3699.0, 1), (3700.0, 2)):
                with mock.patch.object(numbers.time, "monotonic", lambda n=now: n):
                    numbers.maybe_indicators()
                self.assertEqual(thread.call_count, times, now)

    def test_the_months_of_a_card(self):
        """Um cartão que estende a garantia por um mês também vale."""
        rows = [{"id": f"c{n}", "nome": "Banco Azul", "meses": n} for n in (0, 1, 12)]
        self.assertEqual([c["meses"] for c in card_warranty.card_list(rows)], [1, 12])


class Devices(UnitBase):
    def setUp(self):
        super().setUp()
        self.store.settings.update(aparelhos=True, luz=True)
        for p in (mock.patch.dict(devices._devices, em=None, v=[], luz=[]), mock.patch.dict(devices._light, em=None, de=None, r={}), mock.patch.object(settings, "SUPERVISOR_TOKEN", "x")):
            p.start()
            self.addCleanup(p.stop)

    def at(self, now, fn):
        with mock.patch.object(devices.time, "monotonic", lambda: now):
            return fn()

    def test_two_minutes(self):
        """O que o Home Assistant conhece vale dois minutos; no segundo 120, pergunta de novo."""
        asked = []
        with mock.patch.object(devices.home_assistant, "ha_ws", lambda c: asked.append(c["type"]) or []), mock.patch.object(devices.home_assistant, "ha_request", lambda *a, **k: []):
            for now, times in ((1000.0, 3), (1119.0, 3), (1120.0, 6)):
                self.at(now, devices.read_devices)
                self.assertEqual(len(asked), times, now)

    def test_why_it_did_not_answer(self):
        """O Registro diz o motivo: o que o Home Assistant deu ou o da conexão."""
        log = []
        with mock.patch.object(devices.home_assistant, "ha_ws", side_effect=OSError("sem resposta")), mock.patch.object(devices.home_assistant, "ha_request", lambda *a, **k: []), \
                mock.patch.object(settings.log, "warning", lambda t, *a: log.append(t % a)):
            self.assertApiError(502, devices.read_devices)
        self.assertEqual(log, ["aparelhos do Home Assistant: não vieram (sem resposta)"])

    def test_two_weak_batteries(self):
        """Com a mesma carga, a ordem é a do nome."""
        for iid, name in (("sal-007", "Sensor da porta"), ("sal-009", "Campainha")):
            self.store.item(iid)["name"] = name
        with mock.patch.object(devices, "read_devices"), mock.patch.object(devices, "item_battery", lambda it: {"tipo": "AA"}), \
                mock.patch.object(devices, "item_devices", lambda it: [{"bateria": 5}] if it["id"] in ("sal-007", "sal-009") else []), \
                mock.patch.multiple(devices.ha_devices, purchase_of=lambda p: "Pilha AA", battery_txt=lambda p: "AA", battery_label=lambda n: f"{n}%"):
            self.assertEqual([x["id"] for x in devices.low_batteries()], ["sal-009", "sal-007"])

    def test_the_price_of_the_light(self):
        """O preço do kWh vai até R$ 20."""
        for price, want in ((20, 20.0), (20.5, None), (0, None), (True, None), (0.95, 0.95)):
            with mock.patch.object(devices.safe_files, "read_dict", lambda f, p=price: {"kwh_preco": p}):
                self.assertEqual(devices.gerencia_kwh(), want)

    def test_an_hour_of_light(self):
        """O gasto de luz lido vale uma hora justa."""
        asked = []
        with mock.patch.object(devices, "read_devices"), mock.patch.object(devices.item_energy, "of_items", lambda *a: {"sal-007": ["sensor.tomada"]}), \
                mock.patch.object(devices.home_assistant, "ha_ws", lambda *a, **k: asked.append(1) or {}):
            for now, times in ((1000.0, 1), (4600.0, 1), (4601.0, 2)):
                self.at(now, devices.read_electricity)
                self.assertEqual(len(asked), times, now)


if __name__ == "__main__":
    unittest.main()
