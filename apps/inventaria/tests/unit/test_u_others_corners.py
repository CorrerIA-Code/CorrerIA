"""O que vem de fora e o que vai para outro módulo: o ResolvIA, o EconomIA, o MemorIA, a Tabela FIPE, as peças e os aparelhos do Home Assistant, no limite de cada regra. Dados inventados."""
import contextlib
import io
import json
import unittest
import unittest.mock as mock
import urllib.error

from _boot import UnitBase

from data import files
from integrations import apps as integrations_apps, barcodes, economia as E, fipe, ha_devices as H, memoria, resolvia as R
from services import spare_parts as parts
import settings

LIST, TV = "todo.casa", "sal-007"
LINK = {"url": "http://a.exemplo/", "ip_url": "http://b.exemplo", "compras": "/api/integracao/compras", "chave": "k"}


class Tasks(UnitBase):
    def info(self, **more):
        p = mock.patch.object(R, "resolvia_info", lambda: {"equipamentos": {}, **more})
        p.start()
        self.addCleanup(p.stop)

    def test_the_screen(self):
        self.info(tela="/api/hassio_ingress/abcdefgh")
        self.assertEqual(R.resolvia_screen(), "/api/hassio_ingress/abcdefgh")
        with mock.patch.object(R, "resolvia_info", lambda: {"tela": "/api/hassio_ingress/abcdefgh"}):
            self.assertIsNone(R.resolvia_screen(), "com Usar equipamentos desligado lá")

    def test_two_hundred_lists(self):
        self.info(listas=[{"id": f"todo.l{n}"} for n in range(201)])
        self.assertEqual(len(R.resolvia_lists()), 200)

    def test_what_it_published_crooked(self):
        """Um arquivo torto do ResolvIA vale como nada, sem derrubar a ficha."""
        self.info(equipamentos={"tarefas": {LIST: "torto"}}, prazos_app=["torto"])
        self.assertEqual(R._of_resolvia(LIST, "trocar o filtro"), ([], ""))

    def enable(self, **ev):
        return R._enable([(LIST, "trocar", {"entity_id": LIST, "tarefa": "Trocar", **ev})])

    def test_the_deadline_changed_twice(self):
        """O prazo mudado de novo antes de o primeiro chegar: o primeiro que chega não faz o segundo se perder."""
        self.info()
        with mock.patch.object(R.home_assistant, "ha_request"):
            self.enable(prazo="2026-11-10")
            self.enable(prazo="2026-11-12")
        self.info(prazos_app={LIST: {"trocar": "2026-11-10"}})
        self.assertEqual(R._missing(R._link_queue()[0]).get("prazo"), "2026-11-12")
        self.info(prazos_app={LIST: {"trocar": "2026-11-20"}})
        self.assertEqual(R._missing(R._link_queue()[0]), {}, "o que alguém pôs lá depois fica")

    def test_it_waits_for_the_answer(self):
        """Ao criar a tarefa, espera até quatro segundos pela confirmação; sem ela, diz que não."""
        self.info()
        for answers_at, ok in ((3, True), (99, False)):
            clock = [0.0]
            with mock.patch.object(R.home_assistant, "ha_request"), mock.patch.object(R, "time", mock.Mock(monotonic=lambda: clock[0], sleep=lambda s: clock.__setitem__(0, clock[0] + 1))), \
                    mock.patch.object(R, "_linked", lambda x, answers_at=answers_at: clock[0] >= answers_at):
                self.assertEqual(R._enable([(LIST, "trocar", {"entity_id": LIST, "equipamento": TV})], 4), ok)
                self.assertEqual(clock[0], 3 if ok else 4)

    def test_thirty_days_in_the_queue(self):
        """A ligação de trinta dias ainda espera; a de trinta e um sai."""
        self.info()
        files.write_json_atomic(R.LINK_FILE, [{"ev": {"entity_id": LIST, "equipamento": TV}, "chave": day, "em": day} for day in ("2026-10-05", "2026-10-04")])
        self.assertEqual(R._link_remove(), 1)
        self.assertEqual([x["chave"] for x in R._link_queue()], ["2026-10-05"])

    def test_two_with_the_same_name(self):
        """Duas tarefas de mesmo nome são uma, com o prazo mais perto; a sem prazo não apaga o da outra."""
        self.info(equipamentos={"tarefas": {LIST: {"trocar": TV}}})
        for dues, due in ((["2026-11-20", None], "2026-11-20"), ([None, "2026-11-20"], "2026-11-20"), (["2026-11-20", "2026-11-10"], "2026-11-10"), (["2026-11-10", "2026-11-20"], "2026-11-10")):
            with mock.patch.object(R, "_open_ones", lambda eid, dues=dues: [{"summary": "Trocar", "due": d} for d in dues]), mock.patch.object(R, "lists_from_ha", lambda states=None: []):
                t, = R.resolvia_tasks(TV)
            self.assertEqual((t["iguais"], t["prazo"]), (2, due), dues)

    def test_who_fixed_it(self):
        """O conserto de R$ 1 tem valor e o de zero não; o telefone só ganha o 55 com até onze números."""
        job = lambda **b: {"itens": [TV], "data": "2026-10-01", **b}  # noqa: E731
        self.info(consertos=[job(valor=1, fone="11987654321"), job(valor=0, fone="551198765432"), job(valor=0.5)])
        self.assertEqual([(x["valor"], x["zap"]) for x in R.resolvia_repairs(TV)], [(1, "5511987654321"), (None, "551198765432"), (0.5, "")])
        with mock.patch.object(R, "resolvia_info", lambda: {"consertos": [job()]}):
            self.assertEqual(R.resolvia_repairs(TV), [], "com Usar equipamentos desligado lá")

    def test_closing_the_right_one(self):
        """Com o uid de outra, a de mesmo nome não é concluída no lugar dela."""
        self.info()
        tasks = [{"lista": LIST, "nome_lista": "Casa", "tarefa": "Trocar", "uid": "u1", "prazo": ""}]
        with mock.patch.object(R, "resolvia_tasks", lambda item: tasks), mock.patch.object(R.home_assistant, "ha_request") as sent:
            self.assertApiError(404, R.resolvia_complete, {"item": TV, "lista": LIST, "uid": "u9", "tarefa": "Trocar"})
            self.assertApiError(404, R.resolvia_complete, {"item": TV, "lista": LIST, "tarefa": "Outra"})
            self.assertFalse(sent.called)
            for by in ({"uid": "u1"}, {"tarefa": "Trocar"}):
                self.assertTrue(R.resolvia_complete({"item": TV, "lista": LIST, **by})["ok"])


class Shopping(UnitBase):
    def ask(self, *answers, **link):
        """Um pedido ao EconomIA, com o que cada endereço responde: (a resposta, os endereços chamados)."""
        calls, todo = [], iter(answers)

        def opened(req, timeout):
            calls.append((req.full_url, req.get_method(), req.data))
            a = next(todo)
            if isinstance(a, int) or isinstance(a, tuple):
                code, body = a if isinstance(a, tuple) else (a, b"")
                raise urllib.error.HTTPError(req.full_url, code, "x", {}, io.BytesIO(body))
            if isinstance(a, Exception):
                raise a
            return contextlib.closing(io.BytesIO(json.dumps(a).encode()))
        with mock.patch.object(E, "economia_info", lambda: {**LINK, **link}), mock.patch.object(E.urllib.request, "build_opener", lambda *a: mock.Mock(open=opened)):
            try:
                return E.economia_request("POST", "?x=1", {"a": 1}), calls
            except settings.ApiError as e:
                return (e.status, e.msg), calls

    def test_the_two_addresses(self):
        """Pelo nome e, sem resposta, pelo número; o endereço que falta é pulado."""
        r, calls = self.ask({"ok": 1})
        self.assertEqual((r, calls), ({"ok": 1}, [("http://a.exemplo/api/integracao/compras?x=1", "POST", b'{"a": 1}')]))
        r, calls = self.ask(OSError("fechado"), {"ok": 2})
        self.assertEqual((r, [c[0] for c in calls]), ({"ok": 2}, ["http://a.exemplo/api/integracao/compras?x=1", "http://b.exemplo/api/integracao/compras?x=1"]))
        self.assertEqual(len(self.ask({"ok": 3}, url=None)[1]), 1)

    def test_what_it_refuses(self):
        """O que ele explica chega à pessoa; a chave velha diz onde ligar; o resto pede para atualizar."""
        self.assertEqual(self.ask((400, b'{"erro": "Diga o item."}'))[0], (400, "Diga o item."))
        self.assertEqual(self.ask((401, b"{}"))[0][0], 409)
        for odd in ((400, b"{}"), (400, b"null"), (400, b"<html>"), (500, b'{"erro": "x"}')):
            r, calls = self.ask(odd, odd)
            self.assertEqual((r, len(calls)), ((502, "O EconomIA não aceitou o pedido. Atualize o EconomIA."), 2), odd)
        self.assertEqual(self.ask(OSError(), OSError())[0], (502, "O EconomIA não respondeu."))

    def test_the_photo_of_a_barcode(self):
        cache = settings.EAN_CACHE_FILE
        files.write_json_atomic(cache, {"7891000100103": {"info": {"imagem_url": "https://images.openfoodfacts.org/a.jpg"}}})
        with mock.patch.object(barcodes, "image_url", lambda u: u):
            self.assertEqual([barcodes.ean_photo(*a) for a in (("7891000100103", cache), ("123", cache), ("7891000100103", None))], ["https://images.openfoodfacts.org/a.jpg", "", ""])

    def test_the_notes_screen(self):
        for info, screen in (({"tela": "/api/hassio_ingress/abcdefgh"}, "/api/hassio_ingress/abcdefgh"), ({"tela": "https://x.exemplo"}, None), ({}, None)):
            with mock.patch.object(memoria, "memoria_on", lambda: True), mock.patch.object(memoria, "memoria_info", lambda info=info: info):
                self.assertEqual(memoria.memoria_screen(), screen)

    def test_it_says_it_is_alive(self):
        """O arquivo para os outros módulos é gravado de novo a cada quinze minutos."""
        with mock.patch.object(integrations_apps.CONNECTION, "publish"), mock.patch.object(integrations_apps, "correria_publish"), mock.patch.object(integrations_apps.time, "sleep", side_effect=KeyboardInterrupt) as waited, \
                contextlib.suppress(KeyboardInterrupt):
            integrations_apps.connection_loop()
        waited.assert_called_once_with(900)


class Fipe(unittest.TestCase):
    def test_the_year_and_the_value(self):
        self.assertEqual([fipe.year(y) for y in (1949, 1950, 2100, 2101, 32000, "2020", None)], [0, 1950, 2100, 0, 32000, 2020, 0])
        for v, n in ((0, 0), (1, 1), (0.5, 0.5), (1e9, 0), (999_999_999, 999_999_999), ("R$ 0,50", 0.5), ("1", 1), ("R$ 1.000.000.000", 0), ("45.900,00", 45900), (True, 0)):
            self.assertEqual(fipe._value(v), n, v)

    def test_the_detail_of_the_other_source(self):
        """O combustível vem das duas fontes; sem o código ou sem o valor, a resposta não serve."""
        base = {"codeFipe": "001234-5", "modelYear": 2020, "price": "R$ 45.900,00"}
        self.assertEqual([fipe._detail({**base, **f})["combustivel"] for f in ({"fuel": "Flex"}, {"combustivel": "Diesel"}, {})], ["Flex", "Diesel", ""])
        for missing in ("codeFipe", "price"):
            with self.assertRaises(fipe.NoResponse):
                fipe._detail({k: v for k, v in base.items() if k != missing})


class Parts(unittest.TestCase):
    def test_how_often(self):
        """Quatro semanas contam como um mês, e vinte e sete dias não."""
        self.assertEqual([parts.each_of_page(n) for n in (27, 28, 29, 182, 365, 1)], [27, 30, 30, 180, 365, 1])

    def test_what_the_person_writes(self):
        """O nome e o código até o limite, e de um dia em diante."""
        name, code = "N" * parts.NAME_MAX, "C" * parts.CODE_MAX
        self.assertEqual(parts.writing({"nome": name, "codigo": code, "cada": 1}), {"nome": name, "codigo": code, "cada": 1})
        for bad in ({"nome": name + "N"}, {"nome": "Filtro", "codigo": code + "C"}, {"nome": "Filtro", "cada": 3651}, {"nome": "Filtro", "cada": True}, {"nome": "Filtro", "cada": -1}):
            with self.assertRaises(parts.Err):
                parts.writing(bad)

    def test_what_the_search_found(self):
        """A página sem endereço de verdade não prova nada; o nome e o código no limite entram."""
        pages = parts.sources_of([{"url": "https://loja.exemplo/filtro"}, {"url": "javascript:x"}, {}, "torto"])
        self.assertEqual([p["url"] for p in pages], ["https://loja.exemplo/filtro"])
        name, code = "N" * parts.NAME_MAX, "C" * parts.CODE_MAX
        ask = lambda n, c: len(parts.found("", {"pecas": [{"nome": n, "codigo": c, "url": pages[0]["url"]}]}, pages))  # noqa: E731
        with mock.patch.object(parts.strip_ids, "without_ids", lambda v: (v, [])):
            self.assertEqual([ask(name, code), ask(name + "N", code), ask(name, code + "C")], [1, 0, 0])


class Devices(unittest.TestCase):
    def test_the_weak_battery(self):
        self.assertEqual([H.weak_one({"bateria_fraca": n}) for n in (4, 5, 50, 51, True, None)], [20, 5, 50, 20, 20, 20])
        self.assertEqual([H.battery_label(n) for n in (None, -1, 0, 1)], ["", "fraca", "0%", "1%"])

    def test_the_battery_that_says_nothing(self):
        """O sensor de bateria fora do ar não conta como boa."""
        state = lambda st, kind="battery": {"state": st, "attributes": {"device_class": kind, "unit_of_measurement": "%"}}  # noqa: E731
        self.assertEqual([H._battery("binary_sensor.x", state(s)) for s in ("on", "off", "unavailable", "unknown")], [-1, 100, None, None])
        self.assertIsNone(H._battery("sensor.x", state("50", "humidity")))

    def test_the_brand_and_the_model(self):
        """O mesmo aparelho em duas integrações: fica a marca da primeira, a não ser que só a segunda diga o modelo."""
        def build(*pairs):
            devs = [{"id": f"d{n}", "name": "TV", **({"manufacturer": b} if b else {}), **({"model": m} if m else {})} for n, (b, m) in enumerate(pairs)]
            x, = H.build(devs, [{"device_id": d["id"], "entity_id": f"media_player.{d['id']}"} for d in devs], [], [])
            return x["marca"], x["modelo"]
        for pairs, want in (([("Orion", "X1"), ("Lua", "Y2")], ("Orion", "X1")), ([("Orion", None), ("Lua", "Y2")], ("Lua", "Y2")), ([("Orion", None), ("Lua", None)], ("Orion", "")),
                            ([(None, None), ("Lua", None)], ("Lua", "")), ([("Orion", None), (None, "Y2")], ("Orion", "Y2")),
                            ([("Orion", "X1"), (None, "Y2")], ("Orion", "X1")), ([("Orion", "X1"), (None, None)], ("Orion", "X1")), ([(None, None), (None, "Y2")], ("", "Y2"))):
            self.assertEqual(build(*pairs), want, pairs)


if __name__ == "__main__":
    unittest.main()
