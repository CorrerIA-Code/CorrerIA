"""Limites do servidor: o aviso de recall, o número que não volta, a etiqueta, o tamanho de um pedido e o que o app lê ao abrir. Casa de teste, hoje
04/11/2026."""
import json
import os
import runpy
import subprocess
import sys
import unittest
from datetime import datetime, timedelta
from unittest import mock

from _ask import ask
from _boot import UnitBase, helpers, server as S

from data import files
from helpers import text_inventaria as text
from integrations import notify
from services import manual_recall, recall_alerts
import settings
from shared import moved_app

TV, SOUND = "sal-007", "sal-009"
NOW = datetime(2026, 11, 4, 10, 0)
SERIAL = "IMEI 490154203237518"


class Stop(Exception):
    """Para o servidor do teste."""


class Recall(UnitBase):
    def setUp(self):
        super().setUp()
        for p in (mock.patch.object(manual_recall, "recall_enabled", lambda: True), mock.patch.object(manual_recall, "recall_every", lambda: 1),
                  mock.patch.object(manual_recall, "recall_hour", lambda: "08:00")):
            p.start()
            self.addCleanup(p.stop)

    def test_who_was_told(self):
        """Quem recebeu o aviso conta até o último dia do prazo, com ele."""
        days = timedelta(days=manual_recall.RECALL_NOTICE_DAYS)
        recall_alerts.recall_mark_notified([TV], "recall", NOW - days)
        recall_alerts.recall_mark_notified([SOUND], "recall", NOW - days - timedelta(seconds=1))
        self.assertEqual(recall_alerts.recall_notified("recall", NOW), {TV})

    def test_the_oldest_notices_leave(self):
        """Ficam os 500 avisos mais novos; sai o mais antigo."""
        old = {f"i{n:03d}": {"em": (NOW + timedelta(seconds=n)).isoformat(), "de": "recall"} for n in range(499, -1, -1)}
        files.write_json_atomic(manual_recall.SEARCH_FILE, {"avisos_itens": old})
        recall_alerts.recall_mark_notified([TV], "recall", NOW + timedelta(days=1))
        kept = manual_recall.search_state()["avisos_itens"]
        self.assertEqual((len(kept), "i000" in kept, "i499" in kept, TV in kept), (500, False, True, True))

    def test_which_items_are_checked(self):
        """Só o que tem marca e modelo gasta uma busca."""
        for iid, more in ((TV, {"brand": "Lua", "model": "LU50"}), (SOUND, {"brand": "Lua", "model": ""}), ("sal-001", {"brand": "", "model": "X1"})):
            self.store.item(iid).update(more)
        asked = []
        with mock.patch.object(recall_alerts.web_search, "to_check", lambda items, *a: asked.extend(i["id"] for i in items) or []):
            recall_alerts.recall_check(NOW)
        mine = {TV, SOUND, "sal-001"}
        self.assertEqual([i for i in asked if i in mine], [TV])

    def test_six_hours_after_a_try(self):
        """Depois de uma tentativa que falhou, espera 6 horas justas."""
        for hours, go in ((timedelta(hours=6), True), (timedelta(hours=5, minutes=59), False)):
            with mock.patch.object(manual_recall, "search_state", lambda h=hours: {"recall_tentativa": (NOW - h).isoformat()}):
                self.assertEqual(recall_alerts.recall_right_away(NOW), go)


class Text(unittest.TestCase):
    def test_the_last_number(self):
        """O maior número já usado num cômodo é um inteiro de 1 em diante: perdido, o número de um item apagado voltaria."""
        self.assertEqual([text.num_pos(v) for v in (1, 42, 0, -3, True, "5", None)], [1, 42, 0, 0, 0, 0, 0])

    def test_the_note_of_a_sale(self):
        """O número de série sai da observação da venda só quando a pessoa mexe nela."""
        for before, kept in (({"sale": {"note": SERIAL}}, True), ({"sale": {"note": "Outra"}}, False), ({}, False), (None, False)):
            body = {"name": "TV", "sale": {"note": SERIAL}}
            text.remove_ids([body], before)
            self.assertEqual("490154203237518" in body["sale"]["note"], kept, before)


class Label(UnitBase):
    def setUp(self):
        super().setUp()
        self.store.settings["zones"] = True
        self.store.item(TV)["zone"], self.store.item("coz-001")["zone"] = "Estante", "Pia"

    def label(self, query):
        """(o status, o nome do arquivo)."""
        sent = []
        real = S.Handler.send_header
        with mock.patch.object(notify, "ingress_path", lambda: "/inventaria"), \
                mock.patch.object(S.Handler, "send_header", lambda h, k, v: sent.append(v) if k == "Content-Disposition" else real(h, k, v)):
            status = ask("GET", f"/api/etiqueta.pdf?comodo=sala&endereco=http://casa.exemplo:8123{query}")[0]
        return status, sent[0].split('"')[1] if sent else ""

    def test_the_zones_of_the_room(self):
        """A zona de outro cômodo não existe neste; o arquivo leva o nome da zona ou, com várias, o do cômodo."""
        self.assertEqual(self.label("&zona=Pia")[0], 404)
        self.store.item(SOUND)["zone"] = "Rack"
        room = text.fold(self.store.room("sala")["name"]).replace(" ", "-")
        self.assertEqual([self.label(q) for q in ("&zona=Estante", "&zona=Estante&zona=Rack", "")], [(200, "etiqueta-estante.pdf"), (200, f"etiqueta-{room}.pdf"), (200, f"etiqueta-{room}.pdf")])


class Requests(UnitBase):
    def test_a_request_without_a_body(self):
        """Um pedido sem corpo nenhum não é um erro de leitura: a rota diz o que falta."""
        status, said = ask("POST", "/api/rooms", raw=b"")
        self.assertEqual(status, 400)
        self.assertNotIn("Pedido inválido", str(said))

    def test_starting_over_needs_a_yes(self):
        """O Começar do zero só com o sim: um corpo torto, vazio ou sem ele não apaga nada."""
        for body in ([1], {}, {"confirm": "sim"}, {"confirm": 1}):
            self.assertEqual(ask("POST", "/api/erase", body)[0], 400, body)
        self.assertEqual(len(self.store.data["items"]), 38)


class Opening(unittest.TestCase):
    def house(self, **env):
        """As configurações que o app lê ao abrir, num processo à parte."""
        keys = ("CORRERIA_HOUSE_FILE", "SUPERVISOR_TOKEN", "AI_MOCK", "MAX_BODY", "HISTORY_EVERY", "ATTACHMENT_MAX")
        clean = {k: v for k, v in os.environ.items() if not k.startswith("INV_") and k not in ("SUPERVISOR_TOKEN", "HASSIO_TOKEN")}
        out = subprocess.run([sys.executable, "-c", f"import json, settings as s; print(json.dumps([getattr(s, k) for k in {keys}]))"], cwd=helpers.APP, capture_output=True, text=True, check=True,
                             env={**clean, "INV_DATA": S.DATA_DIR, "INV_SHARE": "/tmp/casa/share/inventario", **env})
        return dict(zip(keys, json.loads(out.stdout), strict=True))

    def test_what_the_app_reads(self):
        """A chave do Home Assistant com os dois nomes, a demonstração só quando pedida, e os tamanhos."""
        plain = self.house()
        self.assertEqual(plain, {"CORRERIA_HOUSE_FILE": os.path.join("/tmp/casa/share", "correria", "casa.json"), "SUPERVISOR_TOKEN": None, "AI_MOCK": False, "MAX_BODY": 31_457_280,
                                 "HISTORY_EVERY": 600, "ATTACHMENT_MAX": 15_728_640})
        other = self.house(INV_CASA_CORRERIA="/x/casa.json", HASSIO_TOKEN="velha", INV_AI_MOCK="1")
        self.assertEqual([other[k] for k in ("CORRERIA_HOUSE_FILE", "SUPERVISOR_TOKEN", "AI_MOCK")], ["/x/casa.json", "velha", True])
        self.assertEqual(self.house(SUPERVISOR_TOKEN="nova", HASSIO_TOKEN="velha")["SUPERVISOR_TOKEN"], "nova")

    def test_the_data_of_the_old_app_first(self):
        """Ao ligar, os dados do app de antes chegam antes de qualquer outra coisa; carregar o servidor num teste não mexe neles."""
        with mock.patch.object(moved_app, "receive", side_effect=Stop) as receive:
            runpy.run_path(os.path.join(helpers.APP, "server.py"), run_name="servidor")
            self.assertFalse(receive.called)
            self.assertRaises(Stop, runpy.run_path, os.path.join(helpers.APP, "server.py"), run_name="__main__")
        self.assertEqual(receive.call_args.args[:3], (settings.DATA_DIR, settings.SHARE_DIR, "inventario"))


if __name__ == "__main__":
    unittest.main()
