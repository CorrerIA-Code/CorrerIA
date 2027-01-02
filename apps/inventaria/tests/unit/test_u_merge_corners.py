"""O Juntar e o que está guardado dos outros itens (as novidades, o aviso de recall), as chaves das pesquisas e os sensores dos apps do celular. Casa de
teste, hoje 04/11/2026; chaves inventadas."""
import unittest
from unittest import mock

from _ask import ask
from _boot import UnitBase

from data import files
from integrations import image_search
from routes import ai as routes_ai
from services import app_sensors, manual_recall, merge, news
import settings

TV, SOUND = "sal-007", "sal-009"


class Merge(UnitBase):
    def setUp(self):
        super().setUp()
        self.store.settings.update(ai=True, news=True)
        self.before = {"fica": self.store.item(TV), "saem": [self.store.item(SOUND)]}

    def test_the_news_of_both(self):
        """As novidades dos dois ficam no que fica: as da conferência mais nova e as que ninguém leu da outra."""
        row = lambda title, day, page: {"titulo": title, "data": day, "nova": True, "fonte": page, "tipo": "versao"}  # noqa: E731
        files.write_json_atomic(settings.NEWS_FILE, {"itens": {TV: {"at": "2026-11-02", "news": {"novidades": [row("Chegou o aplicativo", "2026-11-01", "https://a.exemplo/1")]}},
                                                               SOUND: {"at": "2026-10-01", "news": {"novidades": [row("Troca gratuita da fonte", "2026-09-20", "https://b.exemplo/2")]}}}})
        merge._merge_stored(self.before, self.store.item(TV))
        self.assertEqual([n["titulo"] for n in news.news_read()["itens"][TV]["news"]["novidades"]], ["Chegou o aplicativo", "Troca gratuita da fonte"])

    def test_the_recall_already_told(self):
        """O recall avisado por último vale para o que fica: ele não avisa de novo."""
        rows = {TV: {"em": "2026-08-01T10:00:00", "de": "recall"}, SOUND: {"em": "2026-10-01T10:00:00", "de": "novidades"}}
        for one, other in ((TV, SOUND), (SOUND, TV)):
            files.write_json_atomic(manual_recall.SEARCH_FILE, {"avisos_itens": dict(rows)})
            merge._merge_stored({"fica": self.store.item(one), "saem": [self.store.item(other)]}, self.store.item(one))
            self.assertEqual(manual_recall.search_state()["avisos_itens"][one], rows[SOUND])

    def test_the_purchases_are_of_the_consumables(self):
        """A frase só fala das compras num consumível, com o EconomIA compartilhando."""
        said = []
        with mock.patch.object(merge.merge_rules, "sentence", lambda came, purchases, outside: said.append(purchases) or ""):
            for cons, on in ((True, True), (False, True), (True, False)):
                with mock.patch.object(merge.economia, "economia_on", lambda v=on: v):
                    merge.merge_sentence({}, cons)
        self.assertEqual(said, [True, False, False])


class Keys(UnitBase):
    def put(self, **body):
        with mock.patch.object(routes_ai.enabled, "touches_key", lambda d: False):
            return ask("PUT", "/api/integracoes", body)[0]

    def test_changing_only_the_limit(self):
        """Mudar só o limite guarda a chave; um limite fora do formato é recusado, e a chave fica."""
        self.assertEqual(self.put(vision={"key": "chave inventada"}), 200)
        self.assertEqual(self.put(vision={"limite": 500}), 200)
        self.assertEqual(image_search.read_secrets()["vision"], {"key": "chaveinventada", "limite": 500})
        for bad in (0, -1, "500"):
            self.assertEqual(self.put(vision={"limite": bad}), 400)
        self.assertEqual(image_search.read_secrets()["vision"], {"key": "chaveinventada", "limite": 500})
        self.assertEqual(self.put(vision={"limite": None}), 200)
        self.assertEqual(image_search.read_secrets()["vision"], {"key": "chaveinventada"})

    def test_taking_the_key_out(self):
        """Tirada a chave do SerpApi, a conta dela some, e o resto do que estava guardado fica."""
        self.put(serpapi={"key": "chave"})
        files.write_json_atomic(settings.APIS_CACHE_FILE, {"serpapi_conta": {"mes": 100}, "vision": {"mes": "2026-11"}})
        self.assertEqual(self.put(serpapi=None), 200)
        self.assertEqual((files.read_json(settings.APIS_CACHE_FILE), "serpapi" in image_search.read_secrets()), ({"vision": {"mes": "2026-11"}}, False))

    def test_what_a_text_makes(self):
        """O texto de um item vai para um lado, e a lista falada, para o outro."""
        with mock.patch.object(routes_ai.photo_items, "ai_from_message", lambda b: {"um": 1}), mock.patch.object(routes_ai.speech, "ai_from_speech", lambda b: {"varios": 1}):
            self.assertEqual([ask("POST", "/api/ai/text", {"mode": m})[1] for m in ("single", "list", None)], [{"um": 1}, {"varios": 1}, {"varios": 1}])


class Sensors(UnitBase):
    def test_which_are_sensors(self):
        """Só o que é um sensor, uma vez cada."""
        self.assertEqual(app_sensors.clean_choice(["sensor.celular_app", "qualquer coisa", 5, None, "sensor.celular_app"]), ["sensor.celular_app"])

    def test_the_name_of_the_sensor(self):
        """O nome que o Home Assistant dá ao sensor; sem ele, o endereço."""
        self.store.settings[app_sensors.CHOICE] = ["sensor.a", "sensor.b"]
        states = [{"entity_id": "sensor.a", "state": "x", "attributes": {"friendly_name": "Celular da Ana"}}, {"entity_id": "sensor.b", "state": "x"}]
        with mock.patch.object(app_sensors.home_assistant, "ha_request", lambda *a, **k: states), mock.patch.object(app_sensors.home_assistant, "ha_ws", lambda *a, **k: []):
            self.assertEqual([x["nome"] for x in app_sensors.read_house()[0]], ["Celular da Ana", "sensor.b"])


if __name__ == "__main__":
    unittest.main()
