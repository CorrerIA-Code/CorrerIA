"""A volta de quinze em quinze minutos, os endereços que respondem, o que se importa e se restaura, e o desenho do cartão do alto do Relatório. Casa inventada."""
import base64
import contextlib
import json
import os
import time
import unittest
from datetime import date, datetime, timedelta
from unittest import mock

from tests.base import import_server
from tests.pdf_measure import drawn
S = import_server()
import server  # noqa: E402
from data import imports  # noqa: E402
from reports import common  # noqa: E402
from shared import pdf  # noqa: E402
import settings  # noqa: E402

Requests = next(v for v in vars(server).values() if isinstance(v, type) and hasattr(v, "do_GET") and hasattr(v, "restore"))
JPG = b"\xff\xd8" + b"0" * 198


class Enough(Exception):
    """A primeira volta acabou."""


class Routine(unittest.TestCase):
    def turn(self, **change):
        """Uma volta com a casa d: o que ela chamou, na ordem."""
        d = {**S.empty(), **change}
        called = []

        def part(name, answer=None):
            return lambda *a, **k: called.append(name) or answer
        quiet = {server.energy: ("live_energy", "energy_live_price", "_energy_read", "energy_live_hour", "tariff_is_due"), server.work_hours: ("hours_on_the_spot",), server.quotes: ("live_quotes", "brasilapi_refresh"), server.fund_quotas: ("is_due",),
                 server.imports: ("clear_photos",), server.apps: ("publish_integration", "publish_to_correria"), server.savings_tips: ("tips_state", "notify_tips"), server.usage: ("publish_usage_of_sensor",), server.card_limit: ("record_card_usage",),
                 server.sensors: ("publish_sensors_async",), server.central_bank: ("refresh_indexes",), server.open_finance: ("banks_without_error",), server.unread_purchases: ("tidy_quietly",)}
        patches = [mock.patch.object(thing, name, part(name, {"_energy_read": {}, "refresh_indexes": d}.get(name))) for thing, names in quiet.items() for name in names]
        patches += [mock.patch.object(server.store, "read_correctly", lambda: d), mock.patch.object(server.store, "load", lambda: d), mock.patch.object(server.store, "save", part("save")), mock.patch.object(server.tables, "TABLES"),
                    mock.patch.object(server.open_finance.BANKS_OPEN_FINANCE, "immediately", part("immediately", True)), mock.patch.object(server.time, "sleep", mock.Mock(side_effect=Enough)), mock.patch.object(settings, "log")]
        with contextlib.ExitStack() as all_of_them:
            for p in patches:
                all_of_them.enter_context(p)
            with self.assertRaises(Enough):
                server.routine()
            self.waited = server.time.sleep.call_args[0][0]
            self.assertEqual(settings.log.call_args_list, [], "nada deu errado na volta")
        return called

    def indexes(self, **more):
        return {**S.empty()["indices"], "auto": True, "fonte": "bcb", "atualizado_em": datetime.now().isoformat(), **more}

    def test_the_indexes_twice_a_day(self):
        old = lambda h: (datetime.now() - timedelta(hours=h)).isoformat()  # noqa: E731
        for more, asks in (({}, False), ({"atualizado_em": old(11)}, False), ({"atualizado_em": old(13)}, True), ({"atualizado_em": ""}, True), ({"fonte": "padrao"}, True), ({"auto": False, "atualizado_em": ""}, False)):
            self.assertEqual("refresh_indexes" in self.turn(indices=self.indexes(**more)), asks, more)
        self.assertEqual(self.waited, 900, "a próxima, em quinze minutos")

    def test_the_point_of_the_day(self):
        """Um ponto do patrimônio por dia: só de quem tem investimento e ainda não tem o de hoje. Nas outras voltas, os sensores."""
        today, ago = date.today().isoformat(), (date.today() - timedelta(days=1)).isoformat()
        inv = [{"id": "i", "nome": "CDB", "valor": 1}]
        for invs, points, saves in ((inv, [], True), (inv, [{"d": ago}], True), (inv, [{"d": ago}, {"d": today}], False), ([], [], False)):
            called = self.turn(indices=self.indexes(), investimentos=invs, historico=points)
            self.assertEqual(("save" in called, "publish_sensors_async" in called), (saves, not saves), (invs, points))

    def test_the_statement_of_the_banks_only_when_on(self):
        for on in (True, False):
            d = S.empty()["ajustes"] | {"openfinance": on}
            self.assertEqual("banks_without_error" in self.turn(indices=self.indexes(), ajustes=d), on)


class Addresses(unittest.TestCase):
    """Cada endereço responde o que é dele."""

    def get(self, path, allowed=True):
        sent = []
        r = object.__new__(Requests)
        r.path, r.headers = path, {}
        r.is_allowed = lambda: allowed
        r.full_path = lambda: path.split("?")[0]
        r.submit = lambda code, body: sent.append((code, body))
        r.download = lambda raw, kind, name: sent.append((kind, name))
        r.refused = lambda *a: False
        r.who_uses = lambda: "Ana"
        with mock.patch.object(server.store, "read_correctly", S.empty), mock.patch.object(server.store, "load", S.empty), mock.patch.object(server.store.DATABASE, "download", lambda: b"banco"), \
                mock.patch.object(server.apps, "assets_state", lambda d: {}), mock.patch.object(settings, "log"):
            r.do_GET()
        return sent[0]

    def test_what_goes_to_the_other_modules(self):
        self.assertIn("contas", self.get("/api/integracao/contas")[1])
        self.assertEqual(self.get("/api/integracao/assinaturas")[1]["assinaturas"], [])
        self.assertIn("limites", json.dumps(self.get("/api/integracao/limites")[1]))

    def test_what_is_downloaded(self):
        for path, kind, end in (("/api/export/json", "application/json", ".json"), ("/api/export/csv", "text/csv; charset=utf-8", ".csv"), ("/api/export/lancamentos", "text/csv; charset=utf-8", ".csv"), ("/api/export/zip", "application/zip", ".zip"),
                                ("/api/export/banco", "application/vnd.sqlite3", ".db"), ("/relatorio.pdf", "application/pdf", ".pdf"), ("/relatorio-oportunidades.pdf", "application/pdf", ".pdf"), ("/relatorio-graficos.pdf", "application/pdf", ".pdf")):
            got = self.get(path)
            self.assertEqual((got[0], os.path.splitext(got[1])[1]), (kind, end), path)
        self.assertEqual(len({self.get(p)[1] for p in ("/relatorio.pdf", "/relatorio-oportunidades.pdf", "/relatorio-graficos.pdf", "/api/export/csv", "/api/export/lancamentos")}), 5, "cada um com o nome dele")

    def test_only_from_home_assistant(self):
        for dev, src, ok in ((False, "172.30.32.2", True), (False, "::ffff:172.30.32.2", True), (False, "10.0.0.9", False), (True, "10.0.0.9", True)):
            r = object.__new__(Requests)
            r.client_address, r.headers, r.full_path, r.is_released, refused = (src, 1), {}, lambda: "/api/state", lambda: True, []
            r.send_error = lambda *a, refused=refused: refused.append(a[0])
            with mock.patch.object(settings, "DEV", dev), mock.patch.object(settings, "ALLOWED", {"172.30.32.2"}), mock.patch.object(server.apps, "note_screen", lambda h: None):
                self.assertEqual((bool(r.is_allowed()), refused), (ok, [] if ok else [403]), (dev, src))


class ComingBack(unittest.TestCase):
    """O arquivo importado e a versão restaurada."""

    def setUp(self):
        self.saved = []
        for thing, name, new in ((imports.store, "load", lambda: {**S.empty(), "rev": 7}), (imports.store, "save", lambda d, **k: self.saved.append(d["rev"])), (imports.store, "store_version", lambda *a, **k: None),
                                 (imports.apps, "published_before", lambda d: None), (imports.apps, "publish_if_changed", lambda *a: None)):
            p = mock.patch.object(thing, name, new)
            p.start()
            self.addCleanup(p.stop)

    def test_the_revision_goes_on(self):
        raw = json.dumps({**S.empty(), "rev": 90}).encode()
        imports.do_import(raw, "casa.json")
        os.makedirs(settings.VERSIONS, exist_ok=True)
        path = os.path.join(settings.VERSIONS, "gerencia-2026-06-20-teste.json")
        with open(path, "wb") as f:
            f.write(raw)
        self.addCleanup(os.remove, path)
        r = object.__new__(Requests)
        r.submit = lambda code, body: None
        r.restore("gerencia-2026-06-20-teste.json")
        self.assertEqual(self.saved, [8, 8], "uma a mais que a de agora, e não a do arquivo: as telas abertas percebem")

    def test_what_is_not_a_backup(self):
        for raw in (b"[]", b"{}", b'{"investimentos": {}}', b"torto"):
            with self.assertRaises(ValueError, msg=raw):
                imports.do_import(raw, "casa.json")
        with mock.patch.object(imports, "_read_zip", lambda f, size: {**S.empty(), "nome": size}):
            imports.do_import(b"PKxx", "casa.json")
            imports.do_import(b"xxxx", "CASA.ZIP")
        self.assertEqual(self.saved, [8, 8])

    def photo(self, raw):
        return imports.save_photo({"jpg": base64.b64encode(raw).decode()})

    def test_the_photo(self):
        self.assertTrue(self.photo(JPG))
        for bad in (JPG[:199], b"\x89P" + b"0" * 500, b""):
            with self.assertRaisesRegex(ValueError, "em JPG"):
                self.photo(bad)
        with self.assertRaisesRegex(ValueError, "grande demais"):
            self.photo(JPG + b"0" * (8 * 1024 * 1024 - 199))
        big = self.photo(JPG + b"0" * (8 * 1024 * 1024 - 200))
        self.assertTrue(big)

    def test_the_photos_nobody_uses(self):
        """A que ninguém usa sai depois de sete dias; a que se usa fica com a data de hoje depois de um dia."""
        name = self.photo(JPG)["arquivo"]
        used = {"investimentos": [{"fotos": [name]}]}
        path = os.path.join(settings.PHOTOS, name)
        now = time.time()
        for d, age, there, touched in ((used, 86400, True, False), (used, 86401, True, True), ({}, 7 * 86400, True, False), ({}, 7 * 86400 + 1, False, False)):
            os.utime(path, (now - age, now - age))
            with mock.patch.object(imports.time, "time", lambda: now):
                imports.clear_photos(d)
            self.assertEqual(os.path.exists(path), there, age)
            if there:
                self.assertEqual(abs(os.path.getmtime(path) - (now - age)) > 1, touched, age)


class TopCard(unittest.TestCase):
    """O ícone do GerencIA no Relatório: duas plaquinhas, a linha no meio e as letras R$, do tamanho que se pede."""

    def test_the_icon_of_any_size(self):
        for x, y, size in ((0, 0, 64), (100, 50, 32)):
            pieces = drawn(lambda x=x, y=y, size=size: common._pdf_icon(pdf.Document("x"), x, y, size, (1, 0, 0)))[0].inside
            s = size / 64
            rects = [(round((p.x - x) / s, 3), round((p.y - y) / s, 3), round(p.w / s, 3), round(p.h / s, 3), round(p.radius / s, 3)) for p in pieces if p.kind == "rect"]
            self.assertEqual(rects, [(0, 0, 64, 64, 14), (10, 17, 21, 30, 3), (10, 17, 21, 15, 3), (33, 17, 21, 30, 3), (33, 17, 21, 15, 3), (10, 31.3, 44, 1.4, 0)])
            letters = [(p.text, round((p.x + p.r) / 2 - x, 3) / s, round((p.base - y) / s, 3), p.size / s) for p in pieces if p.kind == "text"]
            self.assertEqual(letters, [("R", 20.5, 41, 23), ("$", 43.5, 41, 23)])

    def test_the_numbers_of_the_summary(self):
        self.assertEqual([common._brl_sign(v) for v in (0, 0.004, -0.004, 0.01, 0.5)], ["—", "—", "—", "R$ 0,01", "R$ 0,50"])
        self.assertEqual(["class=long" in common.board_summary("x", v) for v in ("a" * 14, "a" * 15)], [False, True])

    def test_the_ring_of_how_many(self):
        """O raio é 15: a volta inteira tem 94,25; três de quatro, 70,69."""
        ring = common.ring_rel(3, 4)
        self.assertIn('stroke-dasharray="70.69 94.25"', ring)
        self.assertEqual([("a-fg" in common.ring_rel(a, b), " ok" in common.ring_rel(a, b), " long" in common.ring_rel(a, b)) for a, b in ((0, 4), (1, 4), (4, 4), (0, 0), (10, 12), (10, 120))],
                         [(False, False, False), (True, False, False), (True, True, False), (True, True, False), (True, False, False), (True, False, True)])


if __name__ == "__main__":
    unittest.main()
