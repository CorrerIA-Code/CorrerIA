"""A cidade dos aeroportos e os limites do ar e da terra: vêm da tabela, que muda sem versão nova, e a pessoa põe o número dela no quadro."""
import copy
import json
import os
import unittest
from datetime import date, datetime, timedelta
import unittest.mock as mock

from tests.base import BOARD as Q, FakeServer, remove
from tests.test_rounds import Base, S
from tests.test_screen_report_filters_and_order import Base as ScreenBase
from board import catalog, flights
from data import tables
from services import scam_signs
from shared import model_lifecycle
from shared import internet, receipt_portals

AIR = [{"entity_id": "sensor.co2_sala", "state": "900", "attributes": {"device_class": "carbon_dioxide", "friendly_name": "Sala"}},
       {"entity_id": "sensor.pm_quarto", "state": "10", "attributes": {"device_class": "pm25", "friendly_name": "Quarto"}}]
SOIL = [{"entity_id": "sensor.solo_cacto", "state": "20", "attributes": {"device_class": "moisture", "friendly_name": "Cacto"}}]


def board(kind, **more):
    return {"ligado": True, "listas": [{"id": kind, "pronta": kind, "ligada": True, "bloco": "esq_baixo", "sensores": [], **more}]}


def rows(q, states):
    return [(r["nome"], r["valor"]) for p in Q.board_pages(q, states) for r in p.get("linhas", [])]


class TestWeeklyTables(Base):
    def setUp(self):
        super().setUp()
        self.updated, self.limits, self.airports = (date.today() + timedelta(days=1)).isoformat(), {**tables.OTHERS.data("home-limits"), "terra_seca": 15}, {"XYZ": "Cidade Nova"}
        self.addresses = {"nasa_photo": "https://novo.nasa.gov/fotos"}
        answer = lambda name, data: lambda h, c: (200, {"name": name, "updated": self.updated, "source": "https://exemplo.test/", "data": data()})  # noqa: E731
        others = {name: copy.deepcopy(tables.OTHERS.table(name)) for name in tables.OTHERS.valid}  # as outras chegam como estão
        self.site = FakeServer({**{f"/{name}.json": lambda h, c, table=table: (200, table) for name, table in others.items()}, "/airports.json": answer("airports", lambda: self.airports), "/home-limits.json": answer("home-limits", lambda: self.limits),
                                   "/service-addresses.json": answer("service-addresses", lambda: self.addresses),
                                   "/scam-signs.json": answer("scam-signs", lambda: self.scam), "/whatsapp-price.json": answer("whatsapp-price", lambda: self.price),
                                   "/amazon-app.json": answer("amazon-app", lambda: self.amazon), "/google-limits.json": lambda h, c: (200, self.google),
                                    "/ai-models.json": lambda h, c: (200, self.models), "/receipt-portals.json": answer("receipt-portals", lambda: self.portals)})
        self.portals = copy.deepcopy(tables.OTHERS.data("receipt-portals"))
        self.portals["estados"]["SC"]["consulta"] = "https://nota.sef.sc.gov.br/nova"
        self.addCleanup(receipt_portals.use_table, copy.deepcopy(tables.OTHERS.data("receipt-portals")))
        self.models = copy.deepcopy(tables.OTHERS.table("ai-models"))
        self.scam, self.price, self.amazon = copy.deepcopy(tables.OTHERS.data("scam-signs")), {"gratis_por_mes": 500, "dolar_por_resposta": 0.01}, {**tables.amazon(), "versao": "9.9.9.0"}
        self.scam["encurtadores"].append("curtinho.ly")
        self.google = copy.deepcopy(tables.OTHERS.table("google-limits"))
        self.addCleanup(self.site.close)
        for target, name, value in ((tables.OTHERS, "base", self.site.url), (internet, "LOCAL_TEST_NETWORK", True)):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.addCleanup(self.forget)

    @staticmethod
    def forget():
        for name in tables.OTHERS.valid:
            remove(os.path.join(tables.OTHERS.saved, f"{name}.json"))
        tables.OTHERS._tables.clear()
        tables.OTHERS._tried.clear()
        scam_signs.use_table(tables.OTHERS.data("scam-signs"))

    def flight(self, origin, target):
        at = datetime(2026, 12, 29, 12, 0).astimezone()
        return flights._flight(json.dumps({"tem_chave": True, "voos": [{"codigo": "LA0001", "ativo": True, "data": "2026-12-30", "status": {"situacao": "scheduled", "origem": origin, "destino": target}}]}), now=at)

    def test_the_city_of_any_airport(self):
        for code, city in (("GRU", "São Paulo"), ("LHR", "Londres"), ("YXU", "London"), ("PMW", "Palmas"), ("DPS", "Bali"), ("QQQ", "")):
            with self.subTest(code):
                self.assertEqual(tables.airport_city(code), city)
        self.assertGreater(len(tables.OTHERS.data("airports")), 4000)
        trip = self.flight("JOI", "PRG")[0]["voo"]
        self.assertEqual((trip["origem_nome"], trip["destino_nome"]), ("Joinville", "Praga"))

    def test_a_new_table_arrives_without_a_new_version(self):
        self.assertEqual(rows(board("plantas"), SOIL)[0], ("Pedem água", "1 de 1"))
        r = self.j("/api/tables/refresh", {})[1]
        self.assertEqual(r["changed"], ["Cidades dos aeroportos", "Limites do ar e da terra", "Sites oficiais, para o É golpe?", "Preço do WhatsApp", "Entrada na Amazon, para a Alexa", "Consulta da nota em cada estado"])
        self.assertEqual(receipt_portals.of_state("42"), "https://nota.sef.sc.gov.br/nova")
        self.assertEqual((tables.airport_city("XYZ"), rows(board("plantas"), SOIL)[0]), ("Cidade Nova", ("Pedem água", "nenhuma")))
        self.assertIn("curtinho.ly", scam_signs.SHORTENERS)
        self.assertEqual((self.j("/api/estado")[1]["preco_whatsapp"], tables.amazon()["versao"]), ({"gratis": 500, "dolar": 0.01}, "9.9.9.0"))
        self.assertEqual(tables.address("nasa_photo"), "https://novo.nasa.gov/fotos")
        self.assertEqual(tables.address("telegram"), "https://api.telegram.org", "o que a tabela não tem é o que veio com o módulo")

    def test_the_youtube_limit(self):
        refresh = lambda: self.j("/api/tables/refresh", {})[1]["changed"]  # noqa: E731
        refresh()
        self.google["updated"] = self.updated
        self.google["data"]["servicos"]["fotos"]["gratis"] = 10
        self.assertEqual((refresh(), tables.searches(3, None)["restam"]), ([], 97), "relida com o mesmo número: não é tabela nova")
        self.google["updated"] = (date.today() + timedelta(days=2)).isoformat()
        self.google["data"]["servicos"]["videos"]["gratis"] = 50
        self.assertEqual((refresh(), tables.searches(3, None)["restam"]), (["Limites do Google"], 47))

    def test_the_end_of_the_models(self):
        refresh = lambda: self.j("/api/tables/refresh", {})[1]["changed"]  # noqa: E731
        refresh()
        self.addCleanup(lambda: model_lifecycle.use_table(tables.OTHERS.data("ai-models")))
        self.models["updated"] = self.updated
        self.assertEqual(refresh(), [], "só o dia da leitura andou")
        self.models["updated"] = (date.today() + timedelta(days=2)).isoformat()
        self.models["data"]["saem"]["claude-opus-5-6"] = {"empresa": "claude", "dia": "2030-01-01", "trocas": []}
        self.assertEqual((refresh(), model_lifecycle.leaves("claude-opus-5-6")["dia"]), (["Fim dos modelos de IA"], "2030-01-01"))

    def test_a_wrong_table_changes_nothing(self):
        for airports, limits in (({"XYZ": ""}, {**self.limits, "terra_seca": 0}), ({"xy": "Cidade"}, {**self.limits, "co2_bom": 2000}), ([], {"terra_seca": 20}), ({}, [])):
            with self.subTest(airports=airports, limits=limits):
                self.airports = airports
                self.limits = limits
                self.addresses = {"nasa_photo": "https://nasa.gov.exemplo.com/fotos"}
                self.scam["encurtadores"].append("sem ponto")
                self.portals["estados"]["SC"]["consulta"] = "https://nota.exemplo.com/"
                self.price, self.amazon = {"gratis_por_mes": 1000, "dolar_por_resposta": 2}, {**self.amazon, "versao": "9.9\r\nX: 1"}
                self.assertEqual(tables.OTHERS.refresh(force=True), {"changed": [], "failed": ["airports", "home-limits", "service-addresses", "scam-signs", "whatsapp-price", "amazon-app", "receipt-portals"]})
                self.assertEqual((tables.airport_city("GRU"), tables.limits()["terra_seca"]), ("São Paulo", 25))

    def test_the_price_of_a_reply(self):
        tables.check_whatsapp_price({"gratis_por_mes": 0, "dolar_por_resposta": 0})
        for free, price in ((-1, 0.01), (True, 0.01), ("1000", 0.01), (1000.5, 0.01), (1000, "0.01"), (1000, True), (1000, float("nan")), (1000, 1.5), (1000, -0.1), (1000, None)):
            with self.subTest(free=free, price=price), self.assertRaises(ValueError):
                tables.check_whatsapp_price({"gratis_por_mes": free, "dolar_por_resposta": price})
        with self.assertRaises(ValueError):
            tables.check_whatsapp_price([])

    def test_the_number_of_the_person_wins(self):
        self.assertEqual(rows(board("ar_casa"), AIR), [("Quarto", "PM2,5 10 µg/m³ · médio"), ("Sala", "CO₂ 900 ppm · médio")])
        self.assertEqual(rows(board("ar_casa", limites={"co2_bom": 1000, "pm25_bom": 5, "pm25_medio": 8}), AIR), [("Quarto", "PM2,5 10 µg/m³ · ruim"), ("Sala", "CO₂ 900 ppm · bom")])
        self.assertEqual(rows(board("plantas", limites={"terra_seca": 10}), SOIL), [("Pedem água", "nenhuma"), ("Cacto", "20%")])

    def test_what_is_kept_and_what_is_refused(self):
        kept = lambda kind, limits: Q.clear(board(kind, limites=limits))["listas"][0].get("limites")  # noqa: E731
        self.assertEqual(kept("plantas", {"terra_seca": 30, "co2_bom": 700}), {"terra_seca": 30})
        for wrong in ({"terra_seca": 0}, {"terra_seca": True}, {"terra_seca": "30"}, [], None):
            with self.subTest(wrong=wrong):
                self.assertIsNone(kept("plantas", wrong))
        for wrong, said in (({"terra_seca": 100}, "de 1 a 99"), ({"co2_bom": 1200}, "precisa ser menor"), ({"outro": 1}, "não existe"), ("30", "não existe")):
            with self.subTest(wrong=wrong), self.assertRaisesRegex(ValueError, said):
                Q.check(board("ar_casa", limites=wrong))

    def test_the_ai_changes_it_too(self):
        q, said = Q.do_change(board("plantas"), {"lista": "Plantas", "limites": {"terra_seca": 30}}, [])
        self.assertEqual((q["listas"][0]["limites"], said), ({"terra_seca": 30}, "Quadro: «Plantas»: Pede água abaixo de (%) 30."))
        q, said = Q.do_change(q, {"lista": "Plantas", "limites": {"terra_seca": None}}, [])
        self.assertEqual((q["listas"][0].get("limites"), said), (None, "Quadro: «Plantas»: Pede água abaixo de (%) 25."))
        for name, limits in (("Plantas", {"co2_bom": 900}), ("Placar", {"terra_seca": 20}), ("Plantas", {"terra_seca": 0})):
            with self.subTest(name=name, limits=limits), self.assertRaises(ValueError):
                Q.do_change(board("plantas"), {"lista": name, "limites": limits}, [])

    def test_the_screen_gets_the_numbers_of_the_table(self):
        fields = self.j("/api/estado")[1]["quadro"]["limites"]
        self.assertEqual(fields["plantas"], [{"k": "terra_seca", "nome": "Pede água abaixo de (%)", "valor": 25}])
        self.assertEqual({k: [f["k"] for f in v] for k, v in fields.items()}, {k: list(v) for k, v in catalog.LIMITS.items()})


class TestBoardWindow(ScreenBase):
    """A janela do quadro que avisa a partir de um número: em branco, o da tabela."""
    def open_board(self, kind):
        self.pg.click(f'.board-list[data-qd="{kind}"] [data-a="qd-editar"]')
        self.pg.wait_for_selector("#qd-editor")

    def save(self):
        self.pg.click('[data-a="qd-salvar"]')

    def kept(self, kind):
        return next(b for b in S.load_config()["quadro"]["listas"] if b.get("pronta") == kind).get("limites")

    def test_the_numbers_of_a_board(self):
        self.open_(width=390, height=844)
        for kind in ("plantas", "ar_casa"):
            S.save_config({"quadro_mudar": {"lista": {"id": kind, "pronta": kind, "ligada": True, "sensores": []}}})
        self.pg.evaluate("CORRERIA_TESTE.carregar()")
        self.go_to("quadros")
        self.open_board("plantas")
        fields = lambda: self.pg.evaluate("() => [...document.querySelectorAll('[data-qd-limit]')].map((i) => [i.dataset.qdLimit, i.placeholder, i.value])")  # noqa: E731
        self.assertEqual(fields(), [["terra_seca", "25", ""]])
        self.pg.fill("#board-lim-terra_seca", "3x0")
        self.save()
        self.pg.wait_for_selector("#qd-editor", state="detached")
        self.assertEqual(self.kept("plantas"), {"terra_seca": 30})
        self.open_board("plantas")
        self.assertEqual(fields(), [["terra_seca", "25", "30"]])
        self.pg.fill("#board-lim-terra_seca", "")
        self.save()
        self.pg.wait_for_selector("#qd-editor", state="detached")
        self.assertIsNone(self.kept("plantas"), "em branco, volta ao da tabela")
        self.open_board("ar_casa")
        self.assertEqual([f[:2] for f in fields()], [["co2_bom", "800"], ["co2_medio", "1200"], ["pm25_bom", "9"], ["pm25_medio", "35"]])
        self.pg.fill("#board-lim-co2_bom", "1300")
        self.save()
        self.saw("«CO₂ bom até (ppm)» precisa ser menor que «CO₂ médio até (ppm)».")
        self.pg.fill("#board-lim-co2_medio", "1600")
        self.save()
        self.pg.wait_for_selector("#qd-editor", state="detached")
        self.assertEqual(self.kept("ar_casa"), {"co2_bom": 1300, "co2_medio": 1600})


if __name__ == "__main__":
    unittest.main()
