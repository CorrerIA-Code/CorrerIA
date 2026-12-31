"""Carrega o server.py uma vez, com pastas temporárias, para os testes unitários.

Cada teste (UnitBase) começa da casa de teste fictícia, sem configurações, sem uso de IA e sem Home Assistant; quem precisa do Home Assistant usa
self.fake_ha, que liga o Home Assistant simulado só durante o teste."""
from __future__ import annotations

import contextlib
import logging
import os
import shutil
import sqlite3
import sys
import tempfile
import unittest
import unittest.mock as mock

TESTS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if TESTS not in sys.path:
    sys.path.insert(0, TESTS)
import support as helpers  # noqa: E402

TMP = tempfile.mkdtemp(prefix="inventaria-unit-")
for k in ("SUPERVISOR_TOKEN", "HASSIO_TOKEN", "INV_AI_MOCK", "INV_HA_API", "INV_HA_WS", "INV_MOCK_SEARCH", "INV_WEB_ALLOW_LOCAL", "INV_ALLOW"):
    os.environ.pop(k, None)
os.environ.update({
    "INV_HOJE": "2026-11-04",  # as novidades de exemplo são de 2026: os testes não envelhecem
    "INV_DATA": os.path.join(TMP, "data"), "INV_SHARE": os.path.join(TMP, "share"), "INV_MEDIA": os.path.join(TMP, "media"),
    "INV_SEED": helpers.FIXTURE, "INV_WEB": helpers.WEB, "INV_DEV": "1", "TABELAS_URL": "http://127.0.0.1:9/tables",
})
if helpers.APP not in sys.path:
    sys.path.insert(0, helpers.APP)
import facade  # noqa: E402
import server  # noqa: E402

# onde moram as funções do servidor: os testes usam tudo pelo nome server (o facade.py)
SERVER_MODULES = """ai.conversation ai.photo_items ai.requests_inventaria ai.speech ai.usage ai.web_photos data.backup data.clean data.files data.restore data.store
data.store_attachments data.store_categories data.store_history data.store_items data.store_merge data.store_queries data.store_restore
data.store_rooms data.store_sold data.store_tastes helpers.dates helpers.text_inventaria integrations.apps integrations.correria_browser
integrations.cronologia integrations.economia integrations.gerencia integrations.home_assistant integrations.image_search
integrations.memoria integrations.notebook integrations.notify integrations.resolvia integrations.sensors integrations.vehicle_prices
integrations.web_pages routes.ai routes.apps routes.attachments routes.data routes.family routes.items routes.manual routes.merge
routes.options routes.receipts routes.reports routes.research routes.sold routes.table services.access services.app_sensors services.attachments
services.computer_apps services.deleted services.devices services.email_receipt services.enabled services.features services.manual_recall
services.market_price services.merge services.news services.news_batch services.news_settings services.numbers services.opinion services.pending_notices
services.phone_apps services.photos services.recall_alerts services.receipts services.sale services.warranty settings assistant.consumables assistant.definitions_inventaria assistant.files assistant.items assistant.options assistant.overview assistant.research assistant.rooms assistant.sales assistant.values_inventaria services.jobs ai.web_answer shared.usage_days shared.app_link shared.http_app"""
facade.install(server, SERVER_MODULES)

logging.getLogger("inventaria").setLevel(logging.CRITICAL)


def reset_store():
    """Pasta de dados nova, com a casa de teste, e tudo o que fica na memória do servidor zerado."""
    for d in (server.DATA_DIR, server.SHARE_DIR, server.MEDIA_ROOT):
        shutil.rmtree(d, ignore_errors=True)
    server.DATABASE.forget()  # O banco saiu com a pasta
    os.makedirs(server.SHARE_DIR, exist_ok=True)
    os.makedirs(server.MEDIA_ROOT, exist_ok=True)
    server.STORE = server.Store()
    server.STORE.load()
    server._voice_cache.update(at=0.0, value=None)
    server._voice_cache.pop("engines", None)
    server._voice_cache.pop("missing", None)
    server._people_cache.update(at=0.0, value=None)
    server.WEB_JOBS.clear()
    server._usage_sensor.update(day=None, checked=0.0)
    server._recall_sensor.update(sig=None, at=0.0)
    for st in server._more_sensors.values():  # Os consumíveis e as garantias
        st.update(sig=None, at=0.0)
    server._restore_sensors.update(limpo=False, sem_ia=False, visto=0.0)
    server.CONNECTION = server.Connection()
    server.CORRERIA = server.correria_connection()


def spoil(doc):
    """Um documento do banco que não abre (um pedaço dele virou outra coisa)."""
    server.DATABASE.write(doc, {"x": 1})
    with contextlib.closing(sqlite3.connect(server.DATABASE.file)) as c, c:
        c.execute("UPDATE geral SET dados = '[1' WHERE doc = ?", (doc,))


class UnitBase(unittest.TestCase):
    """Um teste unitário do servidor: a casa de teste carregada, sem Home Assistant e sem IA simulada."""

    def setUp(self):
        reset_store()
        self.S = server
        self.store = server.STORE
        self._patches = [mock.patch.object(server, "SUPERVISOR_TOKEN", None), mock.patch.object(server, "AI_MOCK", False)]
        for p in self._patches:
            p.start()
        self.addCleanup(lambda: [p.stop() for p in self._patches])

    def fake_ha(self) -> helpers.FakeHA:
        """Liga o Home Assistant simulado só neste teste."""
        ha = helpers.FakeHA(media_root=server.MEDIA_ROOT)
        for p in (mock.patch.object(server, "SUPERVISOR_TOKEN", ha.token), mock.patch.object(server, "HA_API", ha.api), mock.patch.object(server, "HA_WS", ha.ws)):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(ha.stop)
        return ha

    def item(self, iid):
        return self.store.item(iid)

    def items_in(self, rid):
        return [i for i in self.store.data["items"] if i["room"] == rid]

    def assertApiError(self, status, fn, *a, msg_part=None, **k):
        with self.assertRaises(server.ApiError) as cm:
            fn(*a, **k)
        self.assertEqual(cm.exception.status, status, cm.exception.msg)
        if msg_part:
            self.assertIn(msg_part, cm.exception.msg)
        return cm.exception
