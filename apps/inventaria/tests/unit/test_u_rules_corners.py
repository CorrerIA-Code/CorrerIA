"""Regras no limite: juntar dois itens, os cômodos do sistema, as categorias, os avisos no celular, as opções, quem mexe no que é do GerencIA e a IA que
pesquisa. Casa de teste, hoje 04/11/2026; nada sai do computador."""
import contextlib
import unittest
from datetime import date
from unittest import mock

from _ask import ask
from _boot import UnitBase, server as S

from ai import tools_inventaria as tools, web_photos
from assistant import values_inventaria as values
from integrations import notify
from routes import sold as routes_sold
from services import enabled, merge_rules, touch_tags
import settings

NOTE = {"title": "Novidade", "message": "Chegou", "link": ""}


class Merge(UnitBase):
    def test_the_text_of_the_quantity(self):
        """Dois textos cabem em 30 letras justas; passando, fica o do que fica."""
        self.assertEqual(merge_rules.sum_qty(["a" * 13, "b" * 14]), "a" * 13 + " + " + "b" * 14)
        self.assertEqual(merge_rules.sum_qty(["a" * 14, "b" * 14]), "a" * 14)

    def test_the_manual_of_another_model(self):
        """O manual vem só do mesmo aparelho: a mesma marca e o mesmo modelo; sem marca nenhuma, não vem."""
        for mine, other, comes in (({"brand": "Lua", "model": "A1"}, {"brand": "Lua", "model": "A1"}, True), ({"brand": "Lua", "model": "A1"}, {"brand": "Lua", "model": "B2"}, False),
                                   ({}, {}, False)):
            manual = {"url": "https://exemplo.com.br/manual.pdf"}
            stays, leaves = ({**self.store.item(i), "brand": "", "model": "", "manual": None, **x} for i, x in (("sal-007", mine), ("sal-009", {**other, "manual": manual})))
            new_item, _ = merge_rules.merge(stays, [leaves])
            self.assertEqual(new_item.get("manual") == manual, comes, (mine, other))

    def test_the_day_of_the_added_value(self):
        """R$ 5 de hoje e R$ 5 de um ano atrás, a 10% ao ano, valem R$ 9,50 hoje: R$ 10 de 178 dias atrás."""
        rows = [{"value": 5, "valueAt": "2026-11-04"}, {"value": 5, "valueAt": "2025-11-04"}]
        day = merge_rules.total_day({"value": 10, "valueAt": "2026-11-04"}, rows, lambda it: 10, enabled.today_value, date(2026, 11, 4))
        self.assertEqual(day[:10], "2026-05-10")


class House(UnitBase):
    def test_the_area_with_a_name_already_used(self):
        """A área dos Consumíveis e a dos Bens acham um endereço livre quando um cômodo já usa o delas."""
        self.store.settings.update(consumiveis=True, bens=True)
        for kind in ("consumiveis", "bens"):
            self.store.data["rooms"] = [r for r in self.store.data["rooms"] if r.get("kind") != kind]
            for rid in (kind, f"{kind}-2"):
                self.store.data["rooms"].append({"id": rid, "code": rid[:2].upper() + rid[-1], "name": rid, "order": 1, "photos": []})
            room = self.store.create_room({"kind": kind})
            self.assertEqual((room["kind"], sum(r["id"] == room["id"] for r in self.store.data["rooms"])), (kind, 1))

    def test_a_category_that_looks_like_the_other_kind(self):
        """Uma categoria da casa cujo endereço começa com c- continua sendo da casa: muda e sai sem tocar nas dos consumíveis."""
        before = [c["id"] for c in self.store.cons_cats()]
        cid = self.store.create_cat({"name": "C 3"})["id"]
        self.assertEqual(self.store.update_cat(cid, {"name": "Carrinhos"})["name"], "Carrinhos")
        self.store.item("sal-007")["cat"] = cid
        self.assertEqual(self.store.delete_cat(cid), 1)
        self.assertEqual((self.store.item("sal-007")["cat"], [c["id"] for c in self.store.cons_cats()]), ("outros", before))

    def test_two_consumable_categories_with_the_same_start(self):
        """Duas categorias de mesmo começo têm endereços diferentes, e apagar uma deixa as outras."""
        long = "Produtos para a limpeza pesada de fora"
        made = [self.store.create_cat({"kind": "consumiveis", "name": f"{long} {n}"})["id"] for n in range(3)]
        self.assertEqual(len(set(made)), 3)
        before = [c["id"] for c in self.store.cons_cats()]
        self.store.delete_cat(made[1])
        self.assertEqual([c["id"] for c in self.store.cons_cats()], [c for c in before if c != made[1]])


class Notices(UnitBase):
    def setUp(self):
        super().setUp()
        self.sent, self.down = [], ()

    def notify(self, *phones, token="x", mocked=False):
        def request(_method, path, *a, **k):
            phone = path.rsplit("/", 1)[-1]
            if token is None or phone in self.down:
                raise settings.ApiError(502, "não deu")
            self.sent.append(phone)
        self.sent.clear()
        with mock.patch.object(settings, "SUPERVISOR_TOKEN", token), mock.patch.object(settings, "AI_MOCK", mocked), mock.patch.object(notify.home_assistant, "ha_request", request):
            return notify.ha_notify(phones, NOTE, {}, "aviso")

    def test_who_got_it(self):
        """Um celular que falha não esconde o que recebeu; nenhum recebendo, o erro."""
        self.down = ("b",)
        self.assertEqual((self.notify("a", "b"), self.sent), (1, ["a"]))
        self.assertApiError(502, self.notify, "b")

    def test_the_demonstration_sends_nothing(self):
        """Só a demonstração sem Home Assistant finge mandar; uma casa sem ele não diz que mandou."""
        self.assertEqual((self.notify("a", "b", token=None, mocked=True), self.sent), (2, []))
        self.assertEqual((self.notify("a", mocked=True), self.sent), (1, ["a"]))
        self.assertEqual((self.notify("a"), self.sent), (1, ["a"]))
        self.assertApiError(502, self.notify, "a", token=None)

    def test_the_people_for_a_minute(self):
        """As pessoas da casa valem 60 segundos; depois, pergunta de novo."""
        asked = []
        with mock.patch.object(settings, "SUPERVISOR_TOKEN", "x"), mock.patch.object(notify.home_assistant, "ha_request", lambda *a, **k: asked.append(a[1]) or []), \
                mock.patch.object(notify.home_assistant, "ha_ws", lambda *a, **k: []):
            for when, times in ((1000.0, 2), (1059.0, 2), (1060.0, 4)):
                with mock.patch.object(notify.time, "time", lambda w=when: w):
                    notify.news_people()
                self.assertEqual(len(asked), times, when)

    def test_who_is_on_the_screen(self):
        """O Testar no meu celular vai para quem está na tela, e para mais ninguém."""
        people = [{"id": "person.ana", "user_id": "u1"}, {"id": "person.beto", "user_id": "u2"}, {"id": "person.davi", "user_id": ""}]
        with mock.patch.object(notify, "news_people", lambda: people):
            for token, mocked, user, want in (("x", False, "u2", "person.beto"), ("x", False, "u9", None), ("x", False, "", None), (None, False, "u9", None), ("x", True, "u2", "person.beto"),
                                              (None, True, "u2", "person.ana")):
                with mock.patch.object(settings, "SUPERVISOR_TOKEN", token), mock.patch.object(settings, "AI_MOCK", mocked):
                    who = notify.my_person(user)
                self.assertEqual(who and who["id"], want, (token, mocked, user))


class Options(UnitBase):
    def put(self, **body):
        return ask("PUT", "/api/settings", body)[0]

    def test_who_receives(self):
        """Até 50 pessoas da casa, numa lista; outra coisa é recusada e nada muda."""
        people = [f"person.p{n}" for n in range(51)]
        self.assertEqual(self.put(garantia_para=people[:50]), 200)
        for bad in (people, "person.ana", {"person.ana": 1}, [5], ["ana"]):
            self.assertEqual(self.put(garantia_para=bad), 400, bad)
        self.assertEqual(self.store.settings["garantia_para"], people[:50])

    def test_who_gets_the_news(self):
        """Uma pessoa da casa ou ninguém."""
        self.assertEqual([self.put(news_notify=v) for v in ("person.ana", "qualquer um", "")], [200, 400, 200])
        self.assertEqual(self.store.settings["news_notify"], "")

    def test_the_list_of_cards(self):
        """A ordem dos cartões aceita até 50 nomes."""
        self.assertEqual([self.put(graficos_ordem=["luz"] * n) for n in (50, 51)], [200, 400])

    def test_which_sensors(self):
        """Os sensores dos apps do celular vêm numa lista."""
        self.assertEqual([self.put(news_sensores=v) for v in ("sensor.a", [])], [400, 200])


class Gerencia(UnitBase):
    def test_only_who_opens_the_gerencia(self):
        """Os gastos fixos de um item vendido só aparecem, e só param, para quem abre o GerencIA."""
        seen = lambda: {"itens": [{"id": "gerencia|1"}, {"id": "resolvia|2"}]}  # noqa: E731
        stopped = []
        needs = mock.Mock(side_effect=settings.ApiError(403, "não"))
        for opens, want in ((True, ["gerencia|1", "resolvia|2"]), (False, ["resolvia|2"])):
            with mock.patch.object(routes_sold.access, "opens_gerencia", lambda u, o=opens: o), mock.patch.object(routes_sold.sale, "sale_view", lambda iid: seen()):
                self.assertEqual([x["id"] for x in ask("GET", "/api/items/sal-007/ficou")[1]["itens"]], want)
        with mock.patch.object(routes_sold.access, "needs_gerencia", needs), mock.patch.object(routes_sold.sale, "sale_stop", lambda iid, ids: stopped.append(ids) or {}):
            self.assertEqual([ask("POST", "/api/sold/v1/parar", {"ids": ids})[0] for ids in (["resolvia|2"], ["resolvia|2", "gerencia|1"])], [200, 403])
        self.assertEqual(stopped, [["resolvia|2"]])


class Search(UnitBase):
    def test_the_ai_that_searches(self):
        """A IA da Central só pesquisa se ela mesma oferece a busca; a de outra não serve."""
        entity = next(iter(web_photos.central_ai.AIS))
        for hubs, ok in (([{"id": entity, "pesquisar": True}], True), ([{"id": entity}, {"id": "outra", "pesquisar": True}], False)):
            with mock.patch.object(web_photos.requests, "chat_entity", lambda: entity), mock.patch.object(web_photos.requests, "ai_hubs", lambda h=hubs: h):
                if ok:
                    self.assertEqual(web_photos.search_entity(), entity)
                else:
                    self.assertApiError(409, web_photos.search_entity)

    def test_what_the_search_cost(self):
        """O Uso da IA conta a resposta que veio, também a que não serviu."""
        said, log = [], []
        call = mock.MagicMock()
        call.return_value.__enter__.return_value.answer = said.append
        call.return_value.__exit__.return_value = False
        with mock.patch.object(web_photos.usage, "AiCall", call), mock.patch.object(web_photos.requests, "mocked", lambda e: False), \
                mock.patch.object(settings.log, "info", lambda t, *a: log.append(t % a)):
            for answer in ('{"paginas": []}', "não sei", None):
                with mock.patch.object(web_photos.requests, "ai_call_text", lambda *a, r=answer, **k: r), contextlib.suppress(settings.ApiError):
                    web_photos.ai_find_pages("TV", "", "ai_task.x")
        self.assertEqual(said, ['{"paginas": []}', "não sei", ""])
        self.assertTrue(log[0].endswith(": não sei"), log)

    def test_the_year_of_the_numbers(self):
        """O ano da casa vai de 2000 a 2100."""
        with mock.patch.object(tools.numbers, "home_year", lambda year, money: {"ano": year}):
            self.assertEqual([S.json.loads(tools.call_fn("indicadores", {"ano": y}))["ano"] for y in (2000, 2100)], [2000, 2100])
            for bad in (1999, 2101):
                self.assertRaises(values.ToolError, tools.call_fn, "indicadores", {"ano": bad})

    def test_how_to_use(self):
        """A pergunta sobre o app sem o texto dela diz o que falta."""
        for bad in (None, {}, {"pergunta": "  "}, "x"):
            self.assertRaises(values.ToolError, tools.call_fn, "como_usar", bad)
        self.assertIn("item", tools.call_fn("como_usar", {"pergunta": "Como cadastro um item?"}).lower())


class Keys(unittest.TestCase):
    def test_what_touches_a_key_of_the_house(self):
        """Gravar, trocar ou apagar uma chave é só de quem administra; ligar e desligar o uso do SerpApi, sozinho, não mexe nela."""
        touches = ({"vision": "x"}, {"si5": ""}, {"serpapi": ""}, {"serpapi": None}, {"serpapi": "chave"}, {"serpapi": {"key": "x"}}, {"serpapi": {"key": "", "fotos": True}})
        leaves = ({}, {"accent": "ouro"}, {"serpapi": {"fotos": True}}, {"serpapi": {"mercado": False}})
        self.assertEqual([enabled.touches_key(d) for d in touches], [True] * len(touches))
        self.assertEqual([enabled.touches_key(d) for d in leaves], [False] * len(leaves))


class Tags(unittest.TestCase):
    CODE = "A" * 22

    def rooms(self, zone="Estante"):
        return [{"id": "sala", "name": "Sala", "etiquetas": [{"codigo": self.CODE, "zona": zone}]}, {"id": "cozinha", "name": "Cozinha"}]

    def test_where_the_tag_opens(self):
        """A zona que acabou neste cômodo abre o cômodo todo, mesmo que outro cômodo tenha uma de mesmo nome."""
        items = lambda room: [{"room": room, "zone": "ESTANTE"}]  # noqa: E731
        self.assertEqual([touch_tags.find_place(self.rooms(), items(r), self.CODE)[1] for r in ("sala", "cozinha")], ["ESTANTE", ""])

    def test_who_had_the_tag(self):
        """A etiqueta que muda de lugar diz de onde saiu: de outro cômodo ou de outra zona do mesmo; gravada de novo no mesmo lugar, nada."""
        said = []
        for room, zone in (("sala", "Estante"), ("sala", ""), ("cozinha", "Estante"), ("cozinha", "")):
            rooms = self.rooms()
            said.append(touch_tags.link(rooms, next(r for r in rooms if r["id"] == room), zone, self.CODE))
        self.assertEqual(said, ["", *["Estante, em Sala"] * 3])


if __name__ == "__main__":
    unittest.main()
