"""As pesquisas da IA no limite de cada regra: o que se guarda, o que se apaga, o preço de mercado, o consertar ou trocar e de quais celulares vêm os apps. Casa de teste, hoje 04/11/2026."""
import unittest
import unittest.mock as mock

from _boot import UnitBase, server as S

from assistant import research as A, values_inventaria as values
import settings

TV, SOUND = "sal-007", "sal-009"


class Base(UnitBase):
    def setUp(self):
        super().setUp()
        self.store.settings.update(ai=True, news=True, consumiveis=True, garantia=True)

    def refused(self, part, fn, *a):
        with self.assertRaises(values.ToolError) as e:
            fn(*a)
        self.assertIn(part, str(e.exception))


class Asked(Base):
    def test_nothing_to_delete(self):
        """Sem novidade guardada, ou com a lista vazia, diz que não há o que apagar."""
        for kept in ({}, {TV: {"at": "2026-11-01", "news": {"novidades": []}}}):
            S.write_json_atomic(settings.NEWS_FILE, {"itens": kept})
            self.refused("não tem novidades para apagar", A._delete_research, {"o_que": "novidades", "id": TV})
        S.write_json_atomic(settings.NEWS_FILE, {"itens": {TV: {"at": "2026-11-01", "news": {"novidades": [{"titulo": "Nova"}]}}}})
        self.assertIn('"apagado": "novidades"', A._delete_research({"o_que": "novidades", "id": TV}))

    PHONES = ({"entity": "sensor.a", "nome": "Celular da Ana", "on": True}, {"entity": "sensor.b", "nome": "Celular do Beto", "on": True}, {"entity": "sensor.c", "nome": None, "on": False})

    def phones(self, house=PHONES, **a):
        """(a resposta, o que foi gravado)."""
        saved = []
        with mock.patch.object(A.phone_apps, "apps_collect", lambda force: {"celulares": house and list(house)} if force else self.fail("lê a casa na hora")), mock.patch.object(A.options, "apply_settings", saved.append):
            return A._app_sensors(a), saved

    def test_which_phones(self):
        ana, beto, other = (f"{x['nome']} ({x['entity']})" for x in self.PHONES)
        self.assertEqual(self.phones(acao="sensores")[0], f"Os apps vêm de: {ana}; {beto}. Também dizem o app aberto: {other}.")
        self.assertEqual(self.phones(self.PHONES[:1], acao="sensores")[0], f"Os apps vêm de: {ana}.")
        self.assertEqual(self.phones(None, acao="sensores")[0], "Nenhum celular ligado.")

    def test_turning_one_on(self):
        """Ligar e desligar um mexe só nele, achado pelo sensor ou pelo nome."""
        for who in ("SENSOR.B", "celular do beto"):
            self.assertEqual(self.phones(acao="tirar_sensor", sensor=who), ("Celular do Beto: os apps dele não entram mais nas Novidades.", [{"news_sensores": ["sensor.a"]}]))
        self.assertEqual(self.phones(acao="usar_sensor", sensor="sensor.c")[1], [{"news_sensores": ["sensor.a", "sensor.b", "sensor.c"]}])
        self.assertEqual(self.phones(acao="usar_sensor", sensor="sensor.a")[1], [{"news_sensores": ["sensor.b", "sensor.a"]}], "ligar de novo não repete")
        self.refused("Sensor não encontrado: x. Os que dizem o app aberto: Celular da Ana (sensor.a); ".replace("; ", ", "), self.phones_error, "x")
        self.refused("Sensor não encontrado: (vazio).", self.phones_error, "")
        self.refused("Os que dizem o app aberto: nenhum.", self.phones_error, "x", None)

    def phones_error(self, who, house=PHONES):
        self.phones(house, acao="usar_sensor", sensor=who)


if __name__ == "__main__":
    unittest.main()
