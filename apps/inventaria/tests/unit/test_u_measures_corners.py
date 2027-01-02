"""O prazo justo de cada coisa: os Apagados, a Tabela FIPE e a luz de cada item; e o que o CorrerIA fica sabendo que está ligado. Casa de teste, hoje
04/11/2026."""
import unittest
from datetime import datetime, timedelta
from unittest import mock

from _boot import UnitBase

from data import files
from integrations import apps, vehicle_prices
from services import item_energy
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


if __name__ == "__main__":
    unittest.main()
