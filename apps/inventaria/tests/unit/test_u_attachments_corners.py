"""Os Anexos no limite: o dia 30 dos soltos, os 15 MB justos, a cópia menor da nota, o arquivo que sumiu do disco, as sugestões da IA e a limpeza de
uma vez por dia. Casa de teste, hoje 04/11/2026; documentos inventados."""
import os
import unittest
from datetime import date
from unittest import mock

from _ask import ask
from _boot import UnitBase, helpers, server as S

from ai import usage
from services import attachments
import settings

PDF = b"%PDF-1.4\n% nota inventada\n%%EOF\n"
NOW = 1_793_800_000  # em 2026
LIMIT = 30 * 24 * 3600


class Stop(Exception):
    """Para o laço do teste."""


class Base(UnitBase):
    def setUp(self):
        super().setUp()
        self.store.settings["anexos"] = True

    def path(self, name):
        return os.path.join(settings.ATTACHMENTS_DIR, name)

    def keep(self, iid="sal-007", datum=PDF, name="nota.pdf"):
        return attachments.attachment_store(iid, datum, name)["anexos"][-1]["file"]


class Files(Base):
    def test_items_or_assets(self):
        """Com só os itens ou só os bens ligados, os anexos valem."""
        for on in ({"itens": True, "bens": False}, {"itens": False, "bens": True}):
            self.store.settings.update(consumiveis=True, **on)
            self.assertTrue(attachments.attachments_enabled(), on)

    def test_thirty_days(self):
        """Um anexo sem dono fica 30 dias justos; um segundo a mais, sai."""
        names = [f"{k}" * 24 + ".pdf" for k in "ab"]
        for name, age in zip(names, (LIMIT, LIMIT + 1)):
            helpers.write_file(self.path(name), "x")
            os.utime(self.path(name), (NOW - age, NOW - age))
        self.assertEqual(attachments.attachments_sweep(NOW), 1)
        self.assertEqual([os.path.exists(self.path(n)) for n in names], [True, False])

    def test_a_loose_photo_after_thirty_days(self):
        """A foto sem dono espera 30 dias desde que foi vista solta; uma data torta (0) recomeça a contagem."""
        names = ["20261104-100000-aaaaaa.jpg", "20261104-100000-bbbbbb.jpg", "20261104-100000-cccccc.jpg", "20261104-100000-dddddd.jpg"]
        for n in names:
            helpers.write_file(os.path.join(settings.PHOTOS_DIR, n), "x")
        with mock.patch.object(attachments.files_mod, "read_json_ok", lambda *a: dict(zip(names, (NOW - LIMIT, NOW - LIMIT - 1, 0, 1)))):
            self.assertEqual(attachments.sweep_photos(NOW), 2)
        self.assertEqual([os.path.exists(os.path.join(settings.PHOTOS_DIR, n)) for n in names], [True, False, True, False])

    def test_fifteen_megabytes(self):
        """15 MB justos entram."""
        datum = PDF + b"0" * (15 * 1024 * 1024 - len(PDF))
        self.assertEqual(os.path.getsize(self.path(self.keep(datum=datum))), 15 * 1024 * 1024)

    def test_the_smaller_copy_of_the_receipt(self):
        """A cópia menor de uma nota em imagem vai até 1,5 MB justo."""
        photo = helpers.fixture_photo("sala-1.jpg")
        url = f"/api/items/sal-007/anexos/{self.keep(datum=photo, name='nota.jpg')}/menor"
        limit = 1_572_864
        self.assertEqual([ask("POST", url, raw=photo + b"\0" * (n - len(photo)))[0] for n in (limit, limit + 1)], [201, 413])

    def test_the_file_is_gone(self):
        """Anexo de outro item, ou que sumiu do disco: diz que não existe mais, e não quebra."""
        name = self.keep()
        self.assertApiError(404, attachments.attachment_find, "sal-008", name, msg_part="não existe mais")
        self.assertEqual(attachments.attachment_find("sal-007", name)[0]["id"], "sal-007")
        os.unlink(self.path(name))
        self.assertApiError(404, attachments.attachment_find, "sal-007", name, msg_part="não existe mais")

    def test_once_a_day(self):
        """O laço de hora em hora só limpa quando o dia vira."""
        days = iter([date(2026, 11, 4), date(2026, 11, 4), date(2026, 11, 5), date(2026, 11, 5), date(2026, 11, 5)])
        clean = mock.Mock()
        with mock.patch.object(attachments, "date", mock.Mock(today=lambda: next(days))), mock.patch.object(attachments, "housekeeping", clean), \
                mock.patch.object(S.DATABASE, "daily_backup"), mock.patch.object(attachments.time, "sleep", side_effect=[None, None, None, Stop()]):
            self.assertRaises(Stop, attachments.cleanup_loop)
        self.assertEqual(clean.call_count, 1)


class Reading(Base):
    def test_what_the_ai_is_told(self):
        """O pedido diz «bem» só para um bem; um item sem cômodo também se lê."""
        say = lambda room: attachments.attachment_prompt({"name": "Carro"}, room).split("«")[0]  # noqa: E731
        self.assertEqual([say(r).split()[-1] for r in ({"kind": "bens"}, {"kind": ""}, {}, None)], ["bem", "item", "item", "item"])

    def test_the_suggestions(self):
        """Comprado hoje vale; amanhã, não. De um centavo a um bilhão; a loja tem de ter uma letra."""
        give = attachments.attachment_suggestions
        self.assertEqual([give({"comprado_em": d}) for d in ("2026-11-04", "2026-11-05")], [{"comprado_em": "2026-11-04"}, {}])
        self.assertEqual([give({"valor": v}) for v in (0, 0.5, 1, 1e9, 1e9 + 1)], [{}, {"valor": 0.5}, {"valor": 1}, {"valor": 1e9}, {}])
        self.assertEqual([give({"loja": s}) for s in ("Loja Lua", "123", "")], [{"loja": "Loja Lua"}, {}, {}])

    def read(self, iid, answer='{"valor": 10}', **patches):
        name, calls = self.keep(iid), []
        real = usage.AiCall
        with mock.patch.object(attachments.usage, "AiCall", lambda kind, *a, **k: (calls.append(kind), real(kind, *a, **k))[1]), \
                mock.patch.object(attachments.conversation, "chat_with_files", lambda *a, **k: answer):
            out = attachments.ai_read_attachment(iid, name)
        return calls, out

    def test_whose_reading_it_is(self):
        """O Uso da IA separa os anexos dos itens dos anexos dos bens; sem escolher a IA, a resposta diz que foi a do Home Assistant."""
        self.fake_ha()
        room = self.store.create_room({"kind": "bens"})["id"]
        asset = self.store.create_items([{"room": room, "name": "Carro", "value": 100}], "Ana")[0]["id"]
        kinds, out = self.read("sal-007")
        self.assertEqual((kinds, out["sugestoes"], out["entity"]), (["anexo"], {"valor": 10}, "padrão do Home Assistant"))
        self.assertEqual(self.read(asset)[0], ["anexo_bem"])
        self.store.item("sal-007")["room"] = "sumiu"
        self.assertEqual(self.read("sal-007")[0], ["anexo"])

    def test_the_house_without_home_assistant(self):
        """Sem o Home Assistant, a IA da Central lê; sem nenhuma das duas, diz por quê."""
        with mock.patch.object(attachments.central_ai, "is_central", lambda e: True), mock.patch.object(attachments.requests, "need_ai_on"), \
                mock.patch.object(attachments.requests, "photo_entity", lambda: "central.ia"), mock.patch.object(attachments.requests, "mocked", lambda e: False):
            self.assertEqual(self.read("sal-007")[1], {"sugestoes": {"valor": 10}, "entity": "central.ia"})
            with mock.patch.object(attachments.central_ai, "is_central", lambda e: False):
                self.assertApiError(503, self.read, "sal-007")


if __name__ == "__main__":
    unittest.main()
