"""As pesquisas da IA no limite de cada regra: o que se guarda, o que se apaga, o preço de mercado, o consertar ou trocar e de quais celulares vêm os apps. Casa de teste, hoje 04/11/2026."""
import json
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


class Said(Base):
    """O que as ferramentas de pesquisa contam para quem perguntou."""

    def consumables(self, *names):
        area = self.store.create_room({"kind": "consumiveis"})["id"]
        return [it["id"] for it in self.store.create_items([{"room": area, "name": n} for n in names], "Ana")]

    def test_the_market_price(self):
        """O dia da pesquisa, e só as fontes que têm endereço."""
        kept = {"at": "2026-11-01T10:00:00-03:00", "preco_medio": 900, "fontes": [{"url": "https://loja.exemplo/a"}, "torto", {"site": "loja.exemplo"}]}
        for m, day in ((kept, "2026-11-01"), ({**kept, "at": None}, "")):
            with mock.patch.object(A.market_price, "market_of", lambda iid, m=m: m):
                out = json.loads(A._market_price({"id": TV}))
            self.assertEqual((out["pesquisado_em"], out["fontes"], out["novo"]), (day, ["https://loja.exemplo/a"], False))

    def test_the_price_of_the_repair(self):
        """De R$ 1 (ou menos) a R$ 100 milhões; zero, um texto ou mais que isso, não."""
        for v in (0.5, 1, 100_000_000):
            self.assertEqual(json.loads(A._repair_or_replace({"id": TV, "preco_conserto": v}))["preco_conserto"], v)
        for v in (0, -1, 100_000_001, "100", True, None):
            self.refused("maior que zero", A._repair_or_replace, {"id": TV, "preco_conserto": v})

    def test_the_quota_of_the_search(self):
        """Sem o limite do mês, a cota é dita como desconhecida, e não como zero."""
        row = lambda c: next(x for x in json.loads(self.quotas(c))["apis"] if x["nome"] == "SerpApi")  # noqa: E731
        self.assertEqual(row({"mes": 100, "usadas": 3, "restam": 97})["restam"], 97)
        for c in (None, {"usadas": 3}, "torto"):
            self.assertIsNone(row(c)["usadas"], c)

    def quotas(self, c):
        with mock.patch.object(A.image_search, "serpapi_key", lambda: "chave"), mock.patch.object(A.image_search, "serpapi_account", lambda: c):
            return A._quotas()

    def test_the_opinions(self):
        """Os pareceres, a maior nota primeiro, com o dia; um parecer vazio é o mesmo que nenhum."""
        ids = self.consumables("Café", "Arroz", "Vela", "Sal")
        said = dict(zip(ids, ({"nota": 3, "resumo": "Amargo.", "at": "2026-11-01T10:00"}, {"nota": 4.5, "fortes": ["Rende"]}, {"nota": 5}, {}), strict=True))
        with mock.patch.object(A.opinion, "par_of", lambda i: said[i]):
            out = json.loads(A._opinions({}))
            one = [json.loads(A._rate({"id": i})).get("avaliado_em") for i in ids[:2]]
        self.assertEqual([(x["item"], x["nota"], x["avaliado_em"]) for x in out["com_parecer"]], [("Arroz", 4.5, ""), ("Café", 3, "2026-11-01")])
        self.assertEqual([x["item"] for x in out["sem_parecer"]], ["Vela", "Sal"])
        self.assertEqual(one, ["2026-11-01", ""])

    def test_the_features(self):
        """Os recursos guardados, com o dia da busca, e a busca que está andando."""
        rec = {"recursos": [{"nome": "HDMI"}], "at": "2026-11-01T10:00"}
        self.store.item(TV)["cat"] = A.features.REC_BATCH_CAT
        for msg, want in (("3 de 9", "3 de 9"), (None, "Buscando os recursos.")):
            with mock.patch.object(A.features, "rec_of", lambda i: rec if i == TV else {}), mock.patch.object(values, "_batch_in_progress", lambda kind, m=msg: {"so": "recursos", "msg": m}):
                one, every = json.loads(A._features({"id": TV})), json.loads(A._features({}))
            self.assertEqual((one["buscado_em"], [x["buscado_em"] for x in every["com_recursos"]], every["buscando_agora"]), ("2026-11-01", ["2026-11-01"], want))

    def test_the_phone_app_that_does_not_exist(self):
        """Diz quais são os apps acompanhados, ou que não há nenhum."""
        for apps, want in (({"com.lua": {}, "com.ar": {}}, "Os apps: Ar, Lua."), ({}, "Os apps: nenhum.")):
            with mock.patch.object(A.phone_apps, "need_apps_on"), mock.patch.object(A.phone_apps, "apps_read", lambda a=apps: {"apps": a}), \
                    mock.patch.object(A.phone_apps, "app_name", lambda p, *a: p[4:].capitalize()):
                self.refused(want, A._apps_news, {"acao": "apagar", "app": "Sol"})

    def test_the_computer_apps(self):
        """Sem nenhum programa, pede a lista; as novidades vêm com o que se sabe, e vazio no que falta."""
        with mock.patch.object(A.computer_apps, "need_pc_on"):
            for bad in (None, [], 5, {}):
                self.refused("a lista dos programas", A._computer_apps, {"acao": "adicionar", "nomes": bad})
            row = {"pacote": "pc-1", "nome": "Editor", "res": {"at": "2026-11-01T10:00", "news": {"novidades": [{"titulo": "Versão 2", "data": None}]}}}
            with mock.patch.object(A.computer_apps, "pc_overview", lambda: {"lista": [row]}):
                out = json.loads(A._computer_apps({"acao": "listar"}))["apps"][0]
        self.assertEqual((out["conferido_em"], out["novidades"]), ("2026-11-01", [{"titulo": "Versão 2", "resumo": "", "data": "", "fonte": ""}]))


if __name__ == "__main__":
    unittest.main()
